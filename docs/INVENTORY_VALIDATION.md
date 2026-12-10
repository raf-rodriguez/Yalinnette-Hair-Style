# INVENTORY_VALIDATION

## Modelo
- `Inventory(on_hand, reserved, min_stock)`; disponible = `on_hand − reserved`. CHECKs en PostgreSQL: `on_hand ≥ 0`, `reserved ≥ 0`, `reserved ≤ on_hand`.
- Toda variación crea un `InventoryMovement` con valores antes/después, usuario, motivo, referencia y orden. El ledger es **inmutable en la base de datos** (trigger que rechaza UPDATE/DELETE).
- Tipos manuales: compra (entrada, actualiza el costo unitario), devolución, daño, pérdida, ajuste autorizado (±). Tipos de sistema: venta, reserva, liberación de reserva.
- El stock nunca se edita directamente: la vista de inventario es de solo lectura (`test_inventory_view_is_read_only`).

## Reglas de concurrencia
- Bloqueo `SELECT … FOR UPDATE` de las filas de inventario en orden consistente (por id) → sin interbloqueos.
- Reserva al iniciar checkout (TTL 30 min); consumo al confirmarse el pago por webhook; liberación por expiración (`manage.py expire_reservations`), cancelación o fallo definitivo.

## Casos validados (pytest, 2026-12-08 — todos PASS)
| Caso | Prueba |
|---|---|
| 10 checkouts simultáneos sobre 3 unidades → exactamente 3 reservas, nunca negativo | `test_concurrent_checkouts_never_oversell` |
| La BD bloquea stock negativo aun saltando la aplicación | `test_db_constraint_blocks_negative_stock` |
| El ledger no se puede editar ni borrar | `test_ledger_is_immutable_in_database` |
| Movimientos manuales y prohibición de saldo negativo | `test_movements_and_no_negative` |
| No se puede agregar más que el disponible | `test_cannot_exceed_stock` |
| Expiración de reserva libera stock | `test_reservation_expiry_releases_stock` |
| Pago tardío: vende si queda stock / reembolsa si no | `test_late_payment_after_expiry_sells_if_stock_remains`, `test_paid_after_stock_gone_is_auto_refunded` |
| Pago fallido conserva reserva para reintentar | `test_payment_failed_keeps_reservation_for_retry` |
| Reembolso con reingreso a inventario (parcial y total, sin exceder lo vendido) | `test_refund_partial_then_full_with_restock` |
| Reabastecer marca solicitudes como disponibles | `test_restock_marks_requests_available` |
| Exportación respeta filtros | `test_inventory_export_respects_filters` |

## Verificación manual
Checkout sin claves de Stripe (2026-12-08): la orden se canceló automáticamente y la reserva quedó `released` con 0 unidades retenidas (`evidence/manual-e2e-session.md`, caso 7).
