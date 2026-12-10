from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class ProductRequest(TimeStampedModel):
    """Out-of-stock interest. Not a purchase: no charge, no order, no inventory change."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        AVAILABLE = "available", "Disponible"
        NOTIFIED = "notified", "Notificada"
        CLOSED = "closed", "Cerrada"

    ACTIVE = (Status.PENDING, Status.AVAILABLE)

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="product_requests")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="requests")
    quantity = models.PositiveIntegerField(default=1)
    note = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "product"], condition=Q(status__in=["pending", "available"]), name="one_active_request_per_customer_product"
            ),
            models.CheckConstraint(condition=Q(quantity__gte=1) & Q(quantity__lte=50), name="request_quantity_range"),
        ]
