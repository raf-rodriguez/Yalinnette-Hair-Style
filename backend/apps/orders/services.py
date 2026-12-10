"""Checkout, payment confirmation, cancellation, expiry and fulfilment."""
import logging
import secrets

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Address
from apps.audit.services import audit
from apps.cart.models import Cart, CartItem
from apps.common.exceptions import DomainError
from apps.common.money import ZERO, from_cents, q, to_cents
from apps.inventory import services as stock
from apps.inventory.models import InventoryReservation
from apps.notifications.services import send_email
from apps.payments import gateway
from apps.payments.models import Payment

from .models import Order, OrderItem, OrderStatusHistory
from .pricing import build_quote

logger = logging.getLogger(__name__)
PS, FS = Order.PaymentStatus, Order.FulfillmentStatus
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_order_number() -> str:
    while True:
        number = "YB-" + timezone.localdate().strftime("%y%m%d") + "-" + "".join(secrets.choice(_ALPHABET) for _ in range(5))
        if not Order.objects.filter(number=number).exists():
            return number


def money(v) -> str:
    return f"${q(v):,.2f}"


def _history(order, field, old, new, note="", actor=None):
    OrderStatusHistory.objects.create(order=order, field=field, from_value=old or "", to_value=new, note=note[:255], actor=actor)


def cart_lines(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    items = list(CartItem.objects.filter(cart=cart).select_related("product__category", "product__inventory"))
    return cart, items


def _address_snapshot(user, address_id) -> dict:
    address = Address.objects.filter(user=user, pk=address_id).first()  # ownership check
    if not address:
        raise DomainError("Elige una dirección de envío válida.", code="invalid_address")
    return {
        "recipient_name": address.recipient_name or user.full_name, "line1": address.line1, "line2": address.line2,
        "urbanization": address.urbanization, "city": address.city, "state": address.state,
        "postal_code": address.postal_code, "country": address.country, "phone": address.phone,
    }


def cancel_pending_orders(user, reason: str):
    for order in Order.objects.filter(customer=user, payment_status__in=[PS.PENDING, PS.FAILED]):
        cancel_unpaid_order(order, reason=reason)


def checkout(user, *, delivery_method: str, address_id=None, request=None) -> dict:
    expire_due_orders()
    cart, items = cart_lines(user)
    if not items:
        raise DomainError("Tu carrito está vacío.", code="cart_empty")
    quote = build_quote([(i.product, i.quantity) for i in items], delivery_method)
    if quote.problems:
        raise DomainError(" ".join(quote.problems), code="cart_invalid", status_code=409)
    shipping_address = _address_snapshot(user, address_id) if delivery_method == "shipping" else {}

    cancel_pending_orders(user, reason="Reemplazada por una orden nueva")  # one open checkout per customer

    with transaction.atomic():
        order = Order.objects.create(
            number=new_order_number(), customer=user, customer_email=user.email, customer_name=user.full_name,
            delivery_method=delivery_method, shipping_address=shipping_address,
            subtotal=quote.subtotal, discount_total=quote.discount_total, shipping_total=quote.shipping_total,
            tax_total=quote.tax_total, tax_rate_percent=quote.tax_rate_percent, total=quote.total,
        )
        OrderItem.objects.bulk_create([
            OrderItem(
                order=order, product=ln.product, product_name=ln.product.name, sku=ln.product.sku, brand=ln.product.brand,
                category_name=ln.product.category.name, unit_cost=ln.product.unit_cost, unit_price=ln.unit_price,
                quantity=ln.quantity, taxable=ln.product.taxable, line_subtotal=ln.line_subtotal, line_tax=ln.line_tax,
            )
            for ln in quote.lines
        ])
        stock.reserve_for_order(order, [(ln.product, ln.quantity) for ln in quote.lines])  # 409 rolls everything back
        _history(order, "payment_status", "", PS.PENDING, "Orden creada")

    try:
        customer_id = gateway.ensure_customer(user)
        intent = gateway.create_payment_intent(order, customer_id)
    except Exception as exc:
        logger.warning("payment intent creation failed for %s: %s", order.number, type(exc).__name__)
        cancel_unpaid_order(order, reason="El procesador de pagos no está disponible", cancel_intent=False)
        if isinstance(exc, DomainError):
            raise
        raise DomainError("No pudimos iniciar el pago. Inténtalo de nuevo.", code="payment_provider_error", status_code=502) from None

    Payment.objects.create(order=order, stripe_payment_intent_id=intent["id"], amount=order.total, livemode=bool(intent.get("livemode")))
    audit("order.created", request=request, actor=user, resource=order, changes={"number": order.number, "total": order.total})
    send_email("order_confirmation", user.email, {"first_name": user.first_name, "order_number": order.number,
               "total": money(order.total), "order_id": order.public_id}, user=user, dedupe_key=f"order_confirmation:{order.pk}")
    return {"order": order, "client_secret": intent["client_secret"]}


def cancel_unpaid_order(order, *, reason: str, actor=None, cancel_intent=True):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.payment_status not in (PS.PENDING, PS.FAILED):
            return order
        if cancel_intent:
            for payment in order.payments.filter(status__in=[Payment.Status.REQUIRES_PAYMENT, Payment.Status.FAILED]):
                try:
                    gateway.cancel_payment_intent(payment.stripe_payment_intent_id)
                    payment.status = Payment.Status.CANCELED
                    payment.save(update_fields=["status", "updated_at"])
                except Exception:
                    # Possibly already succeeded/processing: keep the order; the webhook decides.
                    logger.warning("could not cancel intent for %s", order.number)
                    return order
        stock.release_reservations(order, reason=reason)
        old = order.payment_status
        order.payment_status, order.fulfillment_status, order.cancelled_at = PS.CANCELLED, FS.CANCELLED, timezone.now()
        order.save(update_fields=["payment_status", "fulfillment_status", "cancelled_at", "updated_at"])
        _history(order, "payment_status", old, PS.CANCELLED, reason, actor)
    return order


def expire_due_orders() -> int:
    due = (
        Order.objects.filter(payment_status__in=[PS.PENDING, PS.FAILED], reservations__status=InventoryReservation.Status.ACTIVE,
                             reservations__expires_at__lte=timezone.now()).distinct()
    )
    n = 0
    for order in due:
        cancel_unpaid_order(order, reason="La reserva venció")
        n += 1
    return n


def _charge_details(pi_id: str) -> dict:
    out = {}
    try:
        pi = gateway.retrieve_payment_intent(pi_id)
        charge = pi.get("latest_charge") or {}
        if isinstance(charge, dict) or hasattr(charge, "get"):
            card = ((charge.get("payment_method_details") or {}).get("card") or {})
            out["card_brand"] = (card.get("brand") or "")[:20]
            out["card_last4"] = (card.get("last4") or "")[:4]
            bt = charge.get("balance_transaction")
            if bt and hasattr(bt, "get") and bt.get("fee") is not None:
                out["fee"] = from_cents(bt["fee"])
    except Exception:
        logger.warning("could not fetch charge details for %s", pi_id)
    return out


def mark_paid(payment: Payment, intent) -> str:
    """Idempotent: safe for duplicate or out-of-order webhook deliveries."""
    from apps.payments.models import Refund

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if payment.status == Payment.Status.SUCCEEDED:
            return "duplicate"
        if intent.get("amount_received") != to_cents(order.total) or str(intent.get("currency", "")).lower() != "usd":
            order.requires_attention = True
            order.save(update_fields=["requires_attention", "updated_at"])
            payment.failure_message = "El monto o la moneda no coinciden"
            payment.save(update_fields=["failure_message", "updated_at"])
            return "amount_mismatch"
        payment.status, payment.succeeded_at = Payment.Status.SUCCEEDED, timezone.now()
        payment.livemode = bool(intent.get("livemode"))
        for k, v in _charge_details(payment.stripe_payment_intent_id).items():
            setattr(payment, k, v)
        payment.save()

        oversold = False
        if not stock.consume_reservations(order):
            try:
                with transaction.atomic():
                    stock.sell_without_reservation(order)
            except DomainError:
                oversold = True

        old = order.payment_status
        order.payment_status, order.paid_at = PS.PAID, timezone.now()
        order.fulfillment_status = FS.PROCESSING
        order.cancelled_at = None
        order.requires_attention = oversold
        order.save()
        _history(order, "payment_status", old, PS.PAID, "Pago confirmado por Stripe")
        _history(order, "fulfillment_status", FS.UNFULFILLED, FS.PROCESSING)

        purchased = {i.product_id: i.quantity for i in order.items.all()}
        for ci in CartItem.objects.filter(cart__user=order.customer, product_id__in=purchased):
            remaining = ci.quantity - purchased[ci.product_id]
            if remaining > 0:
                ci.quantity = remaining
                ci.save(update_fields=["quantity", "updated_at"])
            else:
                ci.delete()

    audit("payment.succeeded", actor=None, resource=order, changes={"amount": order.total, "payment_intent": payment.stripe_payment_intent_id})
    send_email("payment_confirmation", order.customer_email, {"first_name": order.customer.first_name, "order_number": order.number,
               "total": money(order.total), "order_id": order.public_id}, user=order.customer, dedupe_key=f"payment_confirmation:{order.pk}")
    if oversold:
        # Paid after stock ran out (reservation expired and was sold): refund automatically.
        refund = Refund.objects.create(order=order, payment=payment, amount=order.total, reason="Sin existencias tras un pago tardío")
        issue_refund(refund)
    return "paid"


def issue_refund(refund) -> None:
    from apps.payments.models import Refund

    try:
        stripe_refund = gateway.create_refund(refund.payment.stripe_payment_intent_id, refund.amount, f"refund-{refund.pk}")
    except Exception:
        refund.status = Refund.Status.FAILED
        refund.save(update_fields=["status", "updated_at"])
        raise DomainError("Stripe no pudo procesar el reembolso.", code="refund_failed", status_code=502) from None
    refund.stripe_refund_id = stripe_refund["id"]
    refund.status = {"succeeded": "succeeded", "failed": "failed", "canceled": "canceled"}.get(stripe_refund.get("status"), "pending")
    if refund.status == Refund.Status.SUCCEEDED:
        refund.succeeded_at = timezone.now()
    refund.save()
    sync_refund_totals(refund.order_id)


def sync_refund_totals(order_id):
    from django.db.models import Sum

    from apps.payments.models import Refund

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        total = order.refunds.filter(status=Refund.Status.SUCCEEDED).aggregate(s=Sum("amount"))["s"] or ZERO
        if total == order.refunded_total:
            return order
        old, old_fulfillment = order.payment_status, order.fulfillment_status
        order.refunded_total = q(total)
        if total >= order.total:
            order.payment_status = PS.REFUNDED
            if order.fulfillment_status not in (FS.DELIVERED, FS.SHIPPED):
                order.fulfillment_status = FS.CANCELLED
        elif total > 0:
            order.payment_status = PS.PARTIALLY_REFUNDED
        order.save()
        if old != order.payment_status:
            _history(order, "payment_status", old, order.payment_status, f"Reembolsado {money(total)}")
        if old_fulfillment != order.fulfillment_status:
            _history(order, "fulfillment_status", old_fulfillment, order.fulfillment_status, "Reembolso completo")
    send_email("refund", order.customer_email, {"first_name": order.customer.first_name, "order_number": order.number,
               "amount": money(total), "order_id": order.public_id}, user=order.customer, dedupe_key=f"refund:{order.pk}:{total}")
    return order


FULFILLMENT_FLOW = {
    Order.Delivery.PICKUP: {FS.PROCESSING: {FS.READY_FOR_PICKUP}, FS.READY_FOR_PICKUP: {FS.DELIVERED}},
    Order.Delivery.SHIPPING: {FS.PROCESSING: {FS.SHIPPED}, FS.SHIPPED: {FS.DELIVERED}},
}


def update_fulfillment(order, new_status: str, *, actor, tracking_number: str = "", note: str = "", request=None):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.payment_status not in (PS.PAID, PS.PARTIALLY_REFUNDED):
            raise DomainError("Solo se pueden preparar órdenes pagadas.", code="order_not_paid", status_code=409)
        allowed = FULFILLMENT_FLOW[order.delivery_method].get(order.fulfillment_status, set())
        if new_status not in allowed:
            raise DomainError(f"No se puede cambiar de «{order.get_fulfillment_status_display()}» a ese estado.", code="invalid_transition", status_code=409)
        old = order.fulfillment_status
        order.fulfillment_status = new_status
        if tracking_number:
            order.tracking_number = tracking_number[:80]
        order.save()
        _history(order, "fulfillment_status", old, new_status, note, actor)
    audit("order.fulfillment_updated", request=request, resource=order, changes={"fulfillment_status": {"from": old, "to": new_status}})
    send_email("order_update", order.customer_email, {"first_name": order.customer.first_name, "order_number": order.number,
               "status": order.get_fulfillment_status_display(), "order_id": order.public_id}, user=order.customer,
               dedupe_key=f"order_update:{order.pk}:{new_status}")
    return order
