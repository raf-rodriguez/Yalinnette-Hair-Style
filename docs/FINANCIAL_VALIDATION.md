# FINANCIAL_VALIDATION

Moneda: USD. Aritmética con `Decimal` redondeado a centavos (`ROUND_HALF_UP`); floats rechazados. Día de negocio: America/Puerto_Rico.

## Definiciones (fuente: `backend/apps/reports/metrics.py`)
| Métrica | Fórmula |
|---|---|
| Ventas brutas | Σ subtotales de productos de órdenes con pago capturado (por `paid_at`) |
| Descuentos | Σ descuentos de esas órdenes |
| Reembolsos | Σ reembolsos exitosos del período, sin su parte proporcional de impuesto |
| Ventas netas | ventas brutas − descuentos − reembolsos |
| Envío | Σ envío cobrado |
| Ingresos | ventas netas + envío (**el IVU cobrado es un pasivo, nunca ingreso**) |
| IVU cobrado | Σ impuesto de órdenes capturadas − parte de impuesto reembolsada |
| COGS | Σ costo × cantidad de movimientos de venta − Σ costo × cantidad de devoluciones reingresadas |
| Ganancia bruta | ventas netas − COGS |
| Comisiones | Σ comisiones Stripe de pagos del período |
| Gastos operativos | Σ gastos no anulados **excepto compras de mercancía** (ya entran por COGS; evita doble conteo) |
| Resultado operativo | ganancia bruta + envío − comisiones − gastos operativos |

El costo se toma del snapshot del `OrderItem`/movimiento al momento de la venta; editar el producto después no altera el histórico (`test_historical_snapshot_survives_catalog_edits`).

## Validaciones automatizadas (PASS)
- `test_dashboard_kpis_are_correct` — KPIs contra un escenario calculado a mano.
- `test_tax_is_not_revenue`, `test_tax_and_shipping_server_side`, `test_client_cannot_set_price`.
- `test_refund_reduces_net_sales_and_cogs_on_restock`.
- `test_amount_mismatch_not_marked_paid`.
- `test_all_reports_run` (19 reportes), `test_pdf_export`, `test_xlsx_export_has_formats_filters_totals`, `test_xlsx_formula_injection_neutralised`.
- `test_business_day_is_puerto_rico_not_utc` — regresión del error de fecha corregido el 2026-12-08.

## Pendiente (requiere al propietario / contador)
- **Tasa de IVU:** configurable en Ajustes (actualmente 0 % en desarrollo). La tasa aplicable, si aplica a envío y el tratamiento municipal deben confirmarse con un contador en Puerto Rico antes de producción.
- Conciliación con pagos reales de Stripe: pendiente hasta tener claves de prueba.
