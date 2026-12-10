from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class Payment(TimeStampedModel):
    class Status(models.TextChoices):
        REQUIRES_PAYMENT = "requires_payment", "Requiere pago"
        PROCESSING = "processing", "En proceso"
        SUCCEEDED = "succeeded", "Completado"
        FAILED = "failed", "Fallido"
        CANCELED = "canceled", "Cancelado"

    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=10, default="stripe")
    stripe_payment_intent_id = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUIRES_PAYMENT, db_index=True)
    fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)  # Stripe processing fee
    card_brand = models.CharField(max_length=20, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    failure_message = models.CharField(max_length=255, blank=True)
    succeeded_at = models.DateTimeField(null=True, blank=True)
    livemode = models.BooleanField(default=False)


class PaymentEvent(models.Model):
    """Every Stripe webhook event, stored once (idempotency by event id)."""

    stripe_event_id = models.CharField(max_length=80, unique=True)
    type = models.CharField(max_length=80, db_index=True)
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.SET_NULL, related_name="events")
    livemode = models.BooleanField(default=False)
    stripe_created = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=120, blank=True)
    payload = models.JSONField(default=dict)


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        SUCCEEDED = "succeeded", "Completado"
        FAILED = "failed", "Fallido"
        CANCELED = "canceled", "Cancelado"

    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="refunds")
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    stripe_refund_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255)
    restock = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    succeeded_at = models.DateTimeField(null=True, blank=True)
