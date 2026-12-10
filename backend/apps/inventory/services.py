"""Transactional stock operations. Every change locks the inventory row (SELECT ... FOR UPDATE)
and writes an immutable ledger entry with before/after quantities."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import DomainError

from .models import Inventory, InventoryMovement, InventoryReservation

T = InventoryMovement.Type


def _locked(product_id) -> Inventory:
    inv = Inventory.objects.select_for_update().filter(product_id=product_id).first()
    if inv is None:
        Inventory.objects.get_or_create(product_id=product_id)
        inv = Inventory.objects.select_for_update().get(product_id=product_id)
    return inv


def _write(inv: Inventory, mtype, qty, on_hand_after, reserved_after, **meta) -> InventoryMovement:
    if on_hand_after < 0 or reserved_after < 0 or reserved_after > on_hand_after:
        raise DomainError("No hay inventario suficiente para esta operación.", code="insufficient_inventory", status_code=409)
    movement = InventoryMovement.objects.create(
        product_id=inv.product_id,
        type=mtype,
        quantity=qty,
        on_hand_before=inv.on_hand,
        on_hand_after=on_hand_after,
        reserved_before=inv.reserved,
        reserved_after=reserved_after,
        **meta,
    )
    inv.on_hand, inv.reserved, inv.last_movement_at = on_hand_after, reserved_after, timezone.now()
    inv.save(update_fields=["on_hand", "reserved", "last_movement_at", "updated_at"])
    return movement


@transaction.atomic
def record_manual_movement(product, mtype: str, quantity: int, *, user, reason: str, reference: str = "", unit_cost=None, order=None):
    """Administrative stock entry/exit. `quantity` is positive except for ADJUSTMENT (signed delta)."""
    if mtype not in InventoryMovement.MANUAL_TYPES:
        raise DomainError("Este tipo de movimiento no se registra manualmente.", code="invalid_movement_type")
    if not reason.strip():
        raise DomainError("Se requiere un motivo.", code="reason_required")
    if mtype == T.ADJUSTMENT:
        if quantity == 0:
            raise DomainError("El ajuste no puede ser cero.", code="invalid_quantity")
        delta = quantity
    else:
        if quantity <= 0:
            raise DomainError("La cantidad debe ser mayor que cero.", code="invalid_quantity")
        delta = quantity if mtype in (T.PURCHASE_IN, T.RETURN_IN) else -quantity
    inv = _locked(product.pk)
    return _write(
        inv, mtype, delta, inv.on_hand + delta, inv.reserved,
        reason=reason.strip()[:255], reference=reference[:80], created_by=user, unit_cost=unit_cost, order=order,
    )


def _sorted_lines(lines):
    return sorted(lines, key=lambda line: line[0].pk)  # consistent lock order → no deadlocks


@transaction.atomic
def reserve_for_order(order, lines) -> None:
    """lines: [(product, qty)]. Raises 409 if any product lacks availability; nothing is reserved then."""
    expires = timezone.now() + timedelta(minutes=settings.RESERVATION_TTL_MINUTES)
    for product, qty in _sorted_lines(lines):
        inv = _locked(product.pk)
        if inv.on_hand - inv.reserved < qty:
            raise DomainError(f"Solo hay {max(inv.on_hand - inv.reserved, 0)} unidad(es) disponible(s) de {product.name}.",
                              code="insufficient_inventory", status_code=409)
        _write(inv, T.RESERVATION, qty, inv.on_hand, inv.reserved + qty, reference=order.number, order=order,
               reason="Reserva al pagar")
        InventoryReservation.objects.create(order=order, product=product, quantity=qty, expires_at=expires)


@transaction.atomic
def consume_reservations(order) -> bool:
    """Payment confirmed: convert active reservations into sales. Returns False if no active reservation existed."""
    reservations = list(
        InventoryReservation.objects.select_for_update().filter(order=order, status=InventoryReservation.Status.ACTIVE).order_by("product_id")
    )
    if not reservations:
        return False
    costs = {i.product_id: i.unit_cost for i in order.items.all()}
    for r in reservations:
        inv = _locked(r.product_id)
        _write(inv, T.SALE_OUT, -r.quantity, inv.on_hand - r.quantity, inv.reserved - r.quantity,
               reference=order.number, order=order, reason="Venta", unit_cost=costs.get(r.product_id))
        r.status, r.resolved_at = InventoryReservation.Status.CONSUMED, timezone.now()
        r.save(update_fields=["status", "resolved_at"])
    return True


@transaction.atomic
def sell_without_reservation(order) -> None:
    """Late payment after the reservation expired: sell directly if stock still allows it (else 409)."""
    for item in sorted(order.items.all(), key=lambda i: i.product_id):
        inv = _locked(item.product_id)
        if inv.on_hand - inv.reserved < item.quantity:
            raise DomainError("Ya no hay existencias.", code="insufficient_inventory", status_code=409)
        _write(inv, T.SALE_OUT, -item.quantity, inv.on_hand - item.quantity, inv.reserved,
               reference=order.number, order=order, reason="Venta (pago tardío)", unit_cost=item.unit_cost)


@transaction.atomic
def release_reservations(order, reason: str) -> int:
    reservations = list(
        InventoryReservation.objects.select_for_update().filter(order=order, status=InventoryReservation.Status.ACTIVE).order_by("product_id")
    )
    for r in reservations:
        inv = _locked(r.product_id)
        _write(inv, T.RESERVATION_RELEASE, -r.quantity, inv.on_hand, inv.reserved - r.quantity,
               reference=order.number, order=order, reason=reason)
        r.status, r.resolved_at = InventoryReservation.Status.RELEASED, timezone.now()
        r.save(update_fields=["status", "resolved_at"])
    return len(reservations)
