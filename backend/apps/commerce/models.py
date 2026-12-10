from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel


class StoreSettings(TimeStampedModel):
    """Singleton commercial configuration (taxes, delivery, pickup). Editable by SUPER_ADMIN."""

    singleton = models.BooleanField(default=True, unique=True, editable=False)
    store_name = models.CharField(max_length=80, default="Yalinnette Beauty")
    support_email = models.EmailField(default="hello@yalinnettebeauty.com")
    support_phone = models.CharField(max_length=20, blank=True)
    # Taxes — IVU requirements must be validated with a tax professional before real sales.
    tax_enabled = models.BooleanField(default=False)
    tax_label = models.CharField(max_length=20, default="IVU")
    tax_rate_percent = models.DecimalField(
        max_digits=5, decimal_places=3, default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("30"))],
    )
    tax_applies_to_shipping = models.BooleanField(default=False)
    # Delivery
    pickup_enabled = models.BooleanField(default=True)
    pickup_instructions = models.CharField(max_length=300, blank=True, default="Recogido en Caguas, PR. Te avisaremos por correo cuando tu orden esté lista.")
    shipping_enabled = models.BooleanField(default=True)
    shipping_flat_fee = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("8.00"), validators=[MinValueValidator(Decimal("0"))])
    free_shipping_threshold = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    # Inventory / notifications
    low_stock_default = models.PositiveIntegerField(default=5)
    admin_notification_email = models.EmailField(blank=True)

    @classmethod
    def load(cls) -> "StoreSettings":
        obj, _ = cls.objects.get_or_create(singleton=True)
        return obj
