"""Stripe webhook: signed, idempotent (event id), tolerant of duplicates and out-of-order delivery.
Orders become 'paid' only here — never because the browser reached a success page."""
import logging
from datetime import UTC, datetime

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.audit.services import audit
from apps.common.money import from_cents
from apps.orders import services as order_services
from apps.orders.models import Order

from . import gateway
from .models import Payment, PaymentEvent, Refund

logger = logging.getLogger(__name__)


@csrf_exempt  # authenticated by Stripe's HMAC signature instead of CSRF
@require_POST
def stripe_webhook(request):
    try:
        event = gateway.construct_event(request.body, request.META.get("HTTP_STRIPE_SIGNATURE", ""))
    except Exception:
        audit("payment.webhook_rejected", request=request, result="denied")
        return HttpResponse(status=400)

    if event.get("livemode") and not settings.STRIPE_ALLOW_LIVE_MODE:
        logger.warning("live-mode webhook ignored (live payments not authorized)")
        return HttpResponse(status=200)

    try:
        with transaction.atomic():
            record = PaymentEvent.objects.create(
                stripe_event_id=event["id"], type=event["type"], livemode=bool(event.get("livemode")),
                stripe_created=datetime.fromtimestamp(event["created"], tz=UTC), payload=event,
            )
    except IntegrityError:
        record = PaymentEvent.objects.get(stripe_event_id=event["id"])
        if record.processed_at:
            return HttpResponse(status=200)  # duplicate delivery

    obj = event["data"]["object"]
    try:
        outcome = dispatch(event["type"], obj, record)
    except Exception:
        logger.exception("webhook processing failed type=%s", event["type"])
        return HttpResponse(status=500)  # Stripe retries with backoff
    record.processed_at, record.outcome = timezone.now(), outcome[:120]
    record.save(update_fields=["processed_at", "outcome", "payment"])
    return HttpResponse(status=200)


def _payment(pi_id):
    return Payment.objects.select_related("order").filter(stripe_payment_intent_id=pi_id).first()


def dispatch(event_type: str, obj, record: PaymentEvent) -> str:
    if event_type.startswith("payment_intent."):
        payment = _payment(obj["id"])
        if not payment:
            return "unknown_payment_intent"
        record.payment = payment
        if event_type == "payment_intent.succeeded":
            return order_services.mark_paid(payment, obj)
        if event_type == "payment_intent.processing":
            with transaction.atomic():
                p = Payment.objects.select_for_update().get(pk=payment.pk)
                if p.status in (Payment.Status.REQUIRES_PAYMENT, Payment.Status.FAILED):
                    p.status = Payment.Status.PROCESSING
                    p.save(update_fields=["status", "updated_at"])
                    Order.objects.filter(pk=p.order_id, payment_status__in=["pending", "failed"]).update(payment_status="processing")
            return "processing"
        if event_type == "payment_intent.payment_failed":
            with transaction.atomic():
                p = Payment.objects.select_for_update().get(pk=payment.pk)
                if p.status == Payment.Status.SUCCEEDED:
                    return "ignored_after_success"  # out-of-order event
                err = obj.get("last_payment_error") or {}
                p.status, p.failure_message = Payment.Status.FAILED, (err.get("message") or "Pago fallido")[:255]
                p.save(update_fields=["status", "failure_message", "updated_at"])
                Order.objects.filter(pk=p.order_id, payment_status__in=["pending", "processing"]).update(payment_status="failed")
            return "failed"
        if event_type == "payment_intent.canceled":
            if payment.status != Payment.Status.SUCCEEDED:
                Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.CANCELED)
                order_services.cancel_unpaid_order(payment.order, reason="Pago cancelado", cancel_intent=False)
            return "canceled"
        return "ignored"

    if event_type in ("charge.refunded", "refund.created", "refund.updated", "charge.refund.updated"):
        refunds = obj.get("refunds", {}).get("data", []) if event_type == "charge.refunded" else [obj]
        touched = set()
        for r in refunds:
            local = Refund.objects.filter(stripe_refund_id=r.get("id")).first()
            if not local:
                pi = r.get("payment_intent")
                payment = _payment(pi) if pi else None
                if not payment:
                    continue
                # Refund created directly in the Stripe Dashboard: record it for reconciliation.
                local = Refund.objects.create(order=payment.order, payment=payment, stripe_refund_id=r["id"],
                                              amount=from_cents(r["amount"]),
                                              reason="Creado en el panel de Stripe")
            status = {"succeeded": "succeeded", "failed": "failed", "canceled": "canceled"}.get(r.get("status"), "pending")
            if local.status != status:
                local.status = status
                local.succeeded_at = timezone.now() if status == "succeeded" else local.succeeded_at
                local.save(update_fields=["status", "succeeded_at", "updated_at"])
            touched.add(local.order_id)
        for order_id in touched:
            order_services.sync_refund_totals(order_id)
        return f"refunds_synced:{len(touched)}"

    return "ignored"
