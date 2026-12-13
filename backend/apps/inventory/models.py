import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Inventory(models.Model):
    """Stock of one product. available = on_hand - reserved (never negative; enforced by DB constraints)."""

    product = models.OneToOneField("catalog.Product", on_delete=models.CASCADE, related_name="inventory")
    on_hand = models.IntegerField(default=0)
    reserved = models.IntegerField(default=0)
    min_stock = models.PositiveIntegerField(default=5)
    last_movement_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "inventory"
        constraints = [
            models.CheckConstraint(condition=Q(on_hand__gte=0), name="inventory_on_hand_non_negative"),
            models.CheckConstraint(condition=Q(reserved__gte=0), name="inventory_reserved_non_negative"),
            models.CheckConstraint(condition=Q(reserved__lte=F("on_hand")), name="inventory_reserved_lte_on_hand"),
        ]

    @property
    def available(self) -> int:
        return max(self.on_hand - self.reserved, 0)


class InventoryMovement(models.Model):
    """Append-only stock ledger. Corrections are new ADJUSTMENT movements, never edits."""

    class Type(models.TextChoices):
        PURCHASE_IN = "purchase_in", "Compra (entrada)"
        SALE_OUT = "sale_out", "Venta (salida)"
        # Sold in the salon: lowers stock only. Online sales are SALE_OUT and carry an order.
        SALE_IN_PERSON = "sale_in_person", "Venta en persona (salida)"
        RETURN_IN = "return_in", "Devolución de clienta (entrada)"
        DAMAGE_OUT = "damage_out", "Daño (salida)"
        LOSS_OUT = "loss_out", "Pérdida (salida)"
        ADJUSTMENT = "adjustment", "Ajuste autorizado"
        RESERVATION = "reservation", "Reserva"
        RESERVATION_RELEASE = "reservation_release", "Reserva liberada"

    MANUAL_TYPES = {Type.PURCHASE_IN, Type.SALE_IN_PERSON, Type.RETURN_IN, Type.DAMAGE_OUT, Type.LOSS_OUT, Type.ADJUSTMENT}

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="movements")
    type = models.CharField(max_length=24, choices=Type.choices, db_index=True)
    quantity = models.IntegerField()  # signed change applied to on_hand (or reserved for reservation types)
    on_hand_before = models.IntegerField()
    on_hand_after = models.IntegerField()
    reserved_before = models.IntegerField()
    reserved_after = models.IntegerField()
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    reference = models.CharField(max_length=80, blank=True, db_index=True)
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_movements")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Los movimientos de inventario no se pueden modificar")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Los movimientos de inventario no se pueden borrar")


class InventoryReservation(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Activa"
        CONSUMED = "consumed", "Utilizada"
        RELEASED = "released", "Liberada"

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="reservations")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="reservations")
    quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "product"], name="one_reservation_per_order_product")]
