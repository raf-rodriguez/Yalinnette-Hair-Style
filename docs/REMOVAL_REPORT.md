# REMOVAL_REPORT — Eliminación del sistema anterior

Fecha: 2026-12-08. Respaldo previo verificado: `~/Downloads/Yalinnette-Backups/yalinnette-hair-style-pre-v2-20261208T231703Z.tar.gz` (SHA-256 OK, restauración de prueba idéntica — ver `PROJECT_AUDIT.md §1`).

## Eliminado

| Componente | Ruta anterior | Motivo |
|---|---|---|
| App de citas/reservas completa (modelos, vistas, serializers, admin, URLs) | `backend/citas/` | Fuera de alcance: la plataforma deja de ser un salón con citas |
| Bot y webhook de WhatsApp (Twilio) | `backend/citas/whatsapp_*` | Fuera de alcance; además V-07/V-08 (envío abierto, webhook sin firma) |
| Integración Stripe anterior | `backend/citas/stripe_views.py` | Reemplazada; tenía V-09/V-10/V-11 (sobreventa, floats, sin idempotencia) |
| ATH Móvil y PayPal (deep links / paypal.me) | frontend checkout | Solo Stripe en V2.0 |
| Endpoint público de seed | `POST /api/seed/` | V-02 (modificaba la BD sin autenticación) |
| Confirmación manual de pago | `POST /api/ordenes/{id}/confirmar_pago/` | V-03; ahora solo el webhook verificado marca pagado |
| Proyecto Django anterior | `backend/beauty_project/` | Sustituido por `backend/config/` (settings por entorno) |
| Base SQLite | `backend/db.sqlite3` | Contenía 0 registros de negocio y 1 superusuario; incluida en el respaldo. PostgreSQL obligatorio |
| Frontend anterior completo | `frontend/src/` (reservas, `admin/citas`, servicios, WhatsApp, tienda, checkout) | Reescrito en TypeScript estricto con dos portales |
| Configuración obsoleta | `tailwind.config.js`, `postcss.config.js`, `next.config.js`, `package-lock.json` antiguos, `setup.sh`, `.env.example` duplicados, `frontend/.env.local` (placeholder) | Reemplazada por configuración nueva |
| `package.json` en backend | `backend/package.json(+lock)` | Sin uso |

## Conservado como referencia (no ejecutable)

- `docs/legacy/citas_migrations/` — migraciones del modelo anterior, solo para trazabilidad histórica.

## Verificación de ausencia

```bash
grep -rniE "cita|appointment|booking|whatsapp|twilio|athmovil|ath movil|paypal|confirmar_pago|seed/" \
  backend/apps backend/config frontend/src   # → sin resultados de funcionalidad (ver evidencia abajo)
```

**Evidencia:** `evidence/removal-grep.txt` → `(sin coincidencias)` (2026-12-08).
