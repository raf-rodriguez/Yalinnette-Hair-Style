"""Thin Stripe gateway. All Stripe calls go through here (single place to audit, mock and harden).
Card data never touches our servers: cards are collected by Stripe.js / Payment Element."""
import stripe
from django.conf import settings

from apps.common.exceptions import DomainError
from apps.common.money import to_cents


def _d(obj) -> dict:
    """Stripe SDK objects are not dicts (no .get()): convert recursively to plain data."""
    return obj.to_dict() if hasattr(obj, "to_dict") else obj


def _key() -> str:
    key = settings.STRIPE_SECRET_KEY
    if not key:
        raise DomainError("Los pagos no están configurados.", code="payments_not_configured", status_code=503)
    if key.startswith(("sk_live_", "rk_live_")) and not settings.STRIPE_ALLOW_LIVE_MODE:
        raise DomainError("Los pagos reales no están autorizados en este ambiente.", code="live_mode_blocked", status_code=503)
    return key


def mode() -> str:
    key = settings.STRIPE_SECRET_KEY
    if not key:
        return "not_configured"
    return "live" if "_live_" in key else "test"


def ensure_customer(user) -> str:
    from apps.accounts.models import CustomerProfile

    profile, _ = CustomerProfile.objects.get_or_create(user=user)
    if profile.stripe_customer_id:
        return profile.stripe_customer_id
    customer = _d(stripe.Customer.create(
        api_key=_key(),
        email=user.email,
        name=user.full_name,
        metadata={"user_public_id": str(user.public_id)},
        idempotency_key=f"customer-{user.public_id}",
    ))
    profile.stripe_customer_id = customer["id"]
    profile.save(update_fields=["stripe_customer_id", "updated_at"])
    return customer["id"]


def create_payment_intent(order, customer_id: str):
    return _d(stripe.PaymentIntent.create(
        api_key=_key(),
        amount=to_cents(order.total),
        currency="usd",
        customer=customer_id,
        automatic_payment_methods={"enabled": True},  # cards, Apple Pay, Google Pay as enabled in the account
        description=f"Orden {order.number} de Yalinnette Beauty",
        receipt_email=order.customer_email,
        metadata={"order_public_id": str(order.public_id), "order_number": order.number},
        idempotency_key=f"pi-{order.public_id}",
    ))


def cancel_payment_intent(pi_id: str):
    return _d(stripe.PaymentIntent.cancel(pi_id, api_key=_key()))


def retrieve_payment_intent(pi_id: str):
    return _d(stripe.PaymentIntent.retrieve(pi_id, api_key=_key(), expand=["latest_charge.balance_transaction"]))


def create_setup_intent(customer_id: str):
    return _d(stripe.SetupIntent.create(
        api_key=_key(), customer=customer_id, automatic_payment_methods={"enabled": True}, usage="off_session"
    ))


def list_payment_methods(customer_id: str):
    return _d(stripe.Customer.list_payment_methods(customer_id, api_key=_key(), type="card", limit=20))


def retrieve_customer(customer_id: str):
    return _d(stripe.Customer.retrieve(customer_id, api_key=_key()))


def set_default_payment_method(customer_id: str, pm_id: str):
    return _d(stripe.Customer.modify(customer_id, api_key=_key(), invoice_settings={"default_payment_method": pm_id}))


def retrieve_payment_method(pm_id: str):
    return _d(stripe.PaymentMethod.retrieve(pm_id, api_key=_key()))


def detach_payment_method(pm_id: str):
    return _d(stripe.PaymentMethod.detach(pm_id, api_key=_key()))


def create_refund(pi_id: str, amount, refund_key: str):
    return _d(stripe.Refund.create(
        api_key=_key(), payment_intent=pi_id, amount=to_cents(amount), reason="requested_by_customer", idempotency_key=refund_key
    ))


def construct_event(payload: bytes, signature: str):
    secret = settings.STRIPE_WEBHOOK_SECRET
    if not secret:
        raise DomainError("El secreto del webhook no está configurado.", code="webhook_not_configured", status_code=503)
    return _d(stripe.Webhook.construct_event(payload, signature, secret))
