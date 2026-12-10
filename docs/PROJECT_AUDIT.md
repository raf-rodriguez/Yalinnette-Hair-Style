# PROJECT_AUDIT — Yalinnette Hair & Style → Yalinnette Beauty Commerce V2.0

Fecha de auditoría: 2026-12-08 (UTC 23:17)
Alcance: todo el árbol `Yalinnette-Hair-Style-main/` (82 archivos, ~7.700 líneas sin lockfiles).

## 1. Respaldo (STAGE 01)

| Elemento | Valor |
|---|---|
| Archivo | `~/Downloads/Yalinnette-Backups/yalinnette-hair-style-pre-v2-20261208T231703Z.tar.gz` |
| Checksum | SHA-256 en el `.sha256` adjunto — verificado `OK` |
| Restauración de prueba | Extraído en un directorio temporal; `diff -rq` contra el original = **IDÉNTICO** |
| Base de datos | `backend/db.sqlite3` incluida en el respaldo |

**Rollback:** `tar -xzf <respaldo> -C ~/Downloads/` restaura el proyecto original completo.

## 2. Línea base técnica encontrada

| Área | Estado encontrado |
|---|---|
| Backend | Django 5.0.6 (fuera de soporte), DRF 3.15, SimpleJWT, una sola app `citas` |
| Frontend | Next.js 14.2.5, React 18, Tailwind 3, Zustand 4, sin TypeScript estricto real (`any` generalizado) |
| Base de datos | SQLite (`db.sqlite3`) |
| Datos en BD | 0 productos, 0 órdenes, 0 citas, 0 clientas, 0 pagos; 1 usuario superusuario (`yalinnette`) |
| Pagos | Stripe parcial + ATH Móvil + PayPal (deep links / paypal.me) |
| Notificaciones | Twilio WhatsApp (bot + webhook) |
| Docker / CI/CD | No existen |
| Pruebas | No existen |
| Git | El directorio no es un repositorio git |

## 3. Vulnerabilidades identificadas

| ID | Severidad | Hallazgo | Ubicación |
|---|---|---|---|
| V-01 | **Crítica** | `DEFAULT_PERMISSION_CLASSES = AllowAny`: todas las APIs (productos, clientas, órdenes, stats, reportes) son de lectura/escritura pública. Cualquiera puede crear/editar/borrar productos, ver datos de clientas y confirmar pagos. | `settings.py`, `citas/views.py` |
| V-02 | **Crítica** | `POST /api/seed/` público: modifica la BD sin autenticación. | `citas/views.py` |
| V-03 | **Crítica** | `POST /api/ordenes/{id}/confirmar_pago/` marca órdenes como pagadas sin verificación. | `citas/views.py` |
| V-04 | Alta | `SECRET_KEY` con valor por defecto codificado en el código. | `settings.py` |
| V-05 | Alta | `ALLOWED_HOSTS = ['*']`; `DEBUG` por defecto `True`. | `settings.py` |
| V-06 | Alta | `CORS_ALLOW_ALL_ORIGINS = DEBUG` (wildcard en desarrollo). | `settings.py` |
| V-07 | Alta | `whatsapp/send/` permite enviar mensajes arbitrarios sin autenticación (abuso / coste). | `whatsapp_views.py` |
| V-08 | Alta | Webhook de WhatsApp sin validar firma de Twilio. | `whatsapp_views.py` |
| V-09 | Alta | Stripe: reserva de stock sin transacción ni bloqueo (`stock -= n; save()`), condición de carrera → sobreventa / stock negativo. | `stripe_views.py` |
| V-10 | Alta | Stripe: conversión a centavos con `int(total*100)`; montos `float` en respuestas. | `stripe_views.py` |
| V-11 | Media | Webhook Stripe sin idempotencia (eventos duplicados reprocesados) y errores tragados silenciosamente. | `stripe_views.py` |
| V-12 | Media | Tokens JWT en `sessionStorage` (accesibles a XSS). | `frontend/src/lib/api.ts` |
| V-13 | Media | Login sin rate limiting ni bloqueo por fuerza bruta. | `auth_views.py` |
| V-14 | Media | `ProductoSerializer` con `fields='__all__'` expone `precio_costo` al público. | `serializers.py` |
| V-15 | Media | `OrdenItem.producto` con `on_delete=CASCADE`: borrar un producto borra historial de ventas. Sin copia histórica de nombre/SKU/costo. | `models.py` |
| V-16 | Media | Categorías guardadas en `localStorage` del navegador (no hay modelo). | `tienda/page.tsx`, `admin/productos/page.tsx` |
| V-17 | Baja | Validadores de contraseña por defecto (mín. 8), hash PBKDF2 en vez de Argon2id. | `settings.py` |
| V-18 | Baja | `.env.local` del frontend fuera del control (contiene solo un placeholder `pk_test_xxxx`, no es secreto real). | `frontend/.env.local` |
| V-19 | Baja | Archivos `.env.example` duplicados e inconsistentes (`backend.env.example`, `frontend.env.example`). | raíz backend/frontend |

No se encontraron secretos reales (claves `sk_live`, `sk_test`, tokens Twilio) en el código.

## 4. Inventario de componentes y clasificación

### Backend

| Componente | Clasificación | Motivo |
|---|---|---|
| `beauty_project/settings.py` | REPLACE + SECURITY_FIX | Configuración insegura (V-01, V-04…V-06); reemplazada por `config/settings` con entornos |
| `beauty_project/urls.py`, `wsgi.py` | REPLACE | Nuevo paquete `config/` |
| `citas/models.py` → `Servicio`, `Cita`, `Bloqueo` | REMOVE | Reservaciones/servicios fuera de alcance |
| `citas/models.py` → `Producto` | REPLACE | Nuevo `catalog.Product` con SKU, slug, estado, categoría FK, imágenes |
| `citas/models.py` → `Clienta` | REPLACE | Clientas pasan a ser usuarios con cuenta (`accounts.User` + `CustomerProfile`) |
| `citas/models.py` → `Orden`, `OrdenItem`, `Pago` | REPLACE | Nuevos `orders.Order/OrderItem`, `payments.Payment/PaymentEvent/Refund` |
| `citas/views.py` (ViewSets, stats, reportes) | REPLACE + SECURITY_FIX | V-01…V-03 |
| `citas/views.py` → `disponibilidad`, `seed_data` | REMOVE | Booking / seed público |
| `citas/auth_views.py` | REPLACE | Autenticación por sesión con cookies HttpOnly, MFA, rate limit |
| `citas/stripe_views.py` | REPLACE | Flujo nuevo con reservas transaccionales, webhooks idempotentes |
| `citas/whatsapp_bot.py`, `whatsapp_views.py` | REMOVE | Twilio / WhatsApp eliminado |
| `citas/serializers.py`, `admin.py` | REPLACE | Serializers con campos explícitos |
| `citas/migrations/0001, 0002` | VALIDATION_REQUIRED → archivadas | Solo aplicadas a la SQLite de desarrollo, que no tiene datos comerciales. Se conservan en el respaldo y en `docs/legacy/`. |
| `db.sqlite3` | REMOVE (tras respaldo) | No se usa SQLite; la BD nueva es PostgreSQL |
| `requirements.txt` | REPLACE | Django 5.2 LTS, sin `twilio`, sin `qrcode` |
| `backend/package.json` | REMOVE | Paquetes npm de Stripe en el backend Python, sin uso |
| `.env.example`, `backend.env.example` | REPLACE | Un único `.env.example` |
| Autenticación | IMPLEMENT | Registro, verificación, recuperación, MFA TOTP, WebAuthn |
| RBAC, auditoría, inventario, solicitudes, gastos, reportes | IMPLEMENT | No existían |

### Frontend

| Componente | Clasificación | Motivo |
|---|---|---|
| `app/booking/page.tsx` | REMOVE | Booking |
| `app/admin/citas`, `admin/servicios`, `admin/whatsapp` | REMOVE | Fuera de alcance |
| `app/page.tsx` (landing salón) | REPLACE | Nueva entrada de Yalinnette Beauty |
| `app/tienda`, `app/checkout` | REPLACE | `/products`, `/cart`, `/checkout` con Stripe |
| `app/admin/*` (dashboard, productos, órdenes, clientas, reportes, login) | REPLACE | Nuevo portal administrativo |
| `components/StripePaymentForm.tsx` | REPLACE | Nuevo flujo con orden creada en el backend |
| `components/shop/*`, `lib/cart.ts` | REPLACE | Carrito persistente por cuenta en el backend |
| `lib/api.ts` | REPLACE + SECURITY_FIX | Sin tokens en storage (V-12); cookies + CSRF |
| `qrcode.react`, `date-fns` | REMOVE | Sin uso tras eliminar booking |
| `tailwind.config.js` (paleta rosa/oro antigua) | REPLACE | Design tokens oficiales |
| `.env.local`, `frontend.env.example` | REMOVE / REPLACE | Un único `.env.example` |

### Raíz

| Componente | Clasificación |
|---|---|
| `README.md` | REPLACE |
| `setup.sh` (ejecuta `makemigrations citas`) | REPLACE por scripts Master |
| `.gitignore` | REFACTOR (añadir `venv`, `__pycache__`, `media`, `.env*`) |
| Docker, CI/CD, pruebas, SECURITY.md, CHANGELOG.md | IMPLEMENT |

## 5. Estrategia de migración de datos

La BD actual no contiene datos comerciales (verificado con `SELECT COUNT(*)` en todas las tablas `citas_*`). El único registro es el superusuario `yalinnette`. Por tanto:

- No hay datos históricos que transformar.
- El esquema nuevo se crea desde cero en PostgreSQL con migraciones nuevas por app.
- La SQLite y las migraciones `citas` quedan preservadas en el respaldo verificado; las migraciones se archivan en `docs/legacy/citas_migrations/` como referencia.
- El administrador se recrea en el sistema nuevo con el comando `create_superadmin` (no se migran hashes PBKDF2 antiguos para forzar contraseña nueva conforme a la política de 12+ caracteres y MFA obligatorio).
