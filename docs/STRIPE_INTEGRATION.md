# STRIPE_INTEGRATION

## Estado
Implementado y probado con **mocks del SDK** (pytest). **No se ha ejecutado contra Stripe real**: no se proporcionaron claves de modo de prueba (`sk_test_…`, `pk_test_…`, `whsec_…`). Ningún cargo real ni de prueba fue realizado.

## Flujo
1. `POST /api/checkout/` → cotización server-side → orden `pending` + reserva de inventario (TTL 30 min) + `PaymentIntent` (`automatic_payment_methods`, `metadata.order_id`, idempotency key `pi-<order uuid>`, `customer` de Stripe para tarjetas guardadas).
2. El navegador confirma con Stripe.js (Payment Element o tarjeta guardada vía `confirmCardPayment`). 3-D Secure lo gestiona Stripe.
3. `POST /api/payments/stripe/webhook/` (firma verificada con `STRIPE_WEBHOOK_SECRET`):
   - Idempotencia por `event.id` (`PaymentEvent`).
   - `payment_intent.succeeded` → verifica monto y moneda; consume reservas; marca `paid`; correo de confirmación.
   - Monto distinto → no se marca pagado; `requires_attention`.
   - Pago tardío tras expirar la reserva → vende si queda stock; si no, **reembolso automático** y `requires_attention`.
   - `payment_failed` → conserva la reserva para reintento; `canceled` → libera.
   - Eventos fuera de orden tolerados (`test_failed_then_late_success_out_of_order`).
   - `charge.refund.updated` / `refund.*` → sincroniza reembolsos (incluidos los creados en el Dashboard).
4. Comisiones (`fee`) obtenidas del `balance_transaction` para el reporte de comisiones.

## Métodos de pago guardados
SetupIntent + Payment Element; listado/predeterminado/eliminación verificando que el `PaymentMethod` pertenece al `Customer` de la clienta. Solo se muestran marca, últimos 4 y vencimiento.

## Seguridad
- Sin PAN/CVV en el sistema (PCI SAQ-A con Elements).
- Claves `sk_live_`/`rk_live_` rechazadas salvo `STRIPE_ALLOW_LIVE_MODE=true` (autorización explícita del propietario).
- Montos en centavos enteros calculados desde `Decimal`.

## Para validar en modo de prueba (requiere acción del propietario)
1. Crear cuenta Stripe y copiar claves **de prueba** en `backend/.env` (`STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`).
2. `stripe listen --events payment_intent.succeeded,payment_intent.processing,payment_intent.payment_failed,payment_intent.canceled,charge.refunded,refund.created,refund.updated,charge.refund.updated --forward-to localhost:8000/api/payments/stripe/webhook/` (Stripe CLI 1.56+ exige `--events`) → copiar `whsec_…` a `STRIPE_WEBHOOK_SECRET`.
3. Pagar con `4242 4242 4242 4242`, probar 3DS con `4000 0025 0000 3155` y rechazo con `4000 0000 0000 9995`.
4. Emitir reembolso parcial y total desde el portal admin y verificar el webhook.
