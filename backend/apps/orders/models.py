import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Order(TimeStampedModel):
    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pago pendiente"
        PROCESSING = "processing", "Procesando pago"
        PAID = "paid", "Pagada"
        FAILED = "failed", "Pago fallido"
        CANCELLED = "cancelled", "Cancelada"
        REFUNDED = "refunded", "Reembolsada"
        PARTIALLY_REFUNDED = "partially_refunded", "Reembolso parcial"

    class FulfillmentStatus(models.TextChoices):
        UNFULFILLED = "unfulfilled", "Esperando pago"
        PROCESSING = "processing", "En proceso"
        READY_FOR_PICKUP = "ready_for_pickup", "Lista para recoger"
        SHIPPED = "shipped", "Enviada"
        DELIVERED = "delivered", "Entregada"
        CANCELLED = "cancelled", "Cancelada"

    class Delivery(models.TextChoices):
        PICKUP = "pickup", "Recogido en la tienda"
        SHIPPING = "shipping", "Envío"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    customer_email = models.EmailField()
    customer_name = models.CharField(max_length=170)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING, db_index=True)
    fulfillment_status = models.CharField(max_length=20, choices=FulfillmentStatus.choices, default=FulfillmentStatus.UNFULFILLED, db_index=True)
    delivery_method = models.CharField(max_length=10, choices=Delivery.choices)
    shipping_address = models.JSONField(default=dict, blank=True)  # snapshot at purchase time
    currency = models.CharField(max_length=3, default="USD")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate_percent = models.DecimalField(max_digits=5, decimal_places=3, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    refunded_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_at = models.DateTimeField(null=True, blank=True, db_index=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    requires_attention = models.BooleanField(default=False)  # e.g. paid after stock ran out → refund

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="order_total_non_negative"),
            models.CheckConstraint(condition=Q(refunded_total__gte=0) & Q(refunded_total__lte=models.F("total")), name="order_refund_lte_total"),
        ]

    def __str__(self):
        return self.number

    @property
    def display_status(self) -> str:
        if self.payment_status in (self.PaymentStatus.REFUNDED, self.PaymentStatus.PARTIALLY_REFUNDED, self.PaymentStatus.CANCELLED):
            return self.payment_status
        if self.payment_status != self.PaymentStatus.PAID:
            return "pending_payment"
        return "paid" if self.fulfillment_status == self.FulfillmentStatus.UNFULFILLED else self.fulfillment_status


class OrderItem(models.Model):
    """Historical snapshot: later catalog edits never change sold name/SKU/cost/price."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=140)
    sku = models.CharField(max_length=40)
    brand = models.CharField(max_length=80, blank=True)
    category_name = models.CharField(max_length=80)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    taxable = models.BooleanField(default=True)
    line_subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    line_tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gte=1), name="order_item_quantity_positive")]


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    field = models.CharField(max_length=20)
    from_value = models.CharField(max_length=20, blank=True)
    to_value = models.CharField(max_length=20)
    note = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
