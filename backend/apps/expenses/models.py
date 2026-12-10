import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Expense(TimeStampedModel):
    class Category(models.TextChoices):
        MERCHANDISE = "merchandise", "Compra de mercancía"
        TRANSPORT = "transport", "Transporte"
        PACKAGING = "packaging", "Empaque"
        ADVERTISING = "advertising", "Publicidad"
        INFRASTRUCTURE = "infrastructure", "Infraestructura"
        SOFTWARE = "software", "Software"
        COMMISSIONS = "commissions", "Comisiones"
        OTHER = "other", "Otros gastos"

    # Merchandise purchases become inventory and reach the P&L through COGS → excluded from OPEX.
    NON_OPERATING = {Category.MERCHANDISE}

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    concept = models.CharField(max_length=140)
    category = models.CharField(max_length=20, choices=Category.choices, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField(db_index=True)
    reference = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    attachment = models.FileField(upload_to="expenses/", blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=255, blank=True)
    corrects = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="corrections")

    class Meta:
        ordering = ["-date", "-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="expense_amount_positive")]
