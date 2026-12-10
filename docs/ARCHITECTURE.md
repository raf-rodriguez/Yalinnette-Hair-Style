# ARCHITECTURE — Yalinnette Beauty Commerce V2.0

## Vista general

```
Navegador ──HTTPS──► Next.js 16 (frontend, React 19, TS estricto)
                      │  páginas de dos portales: tienda (/…) y administración (/admin/…)
                      │  rewrites same-origin:  /api/*  /media/*
                      ▼
                    Django 5.2 LTS + DRF (backend, gunicorn)
                      │  sesiones HttpOnly + CSRF, RBAC, MFA, auditoría
                      ├──► PostgreSQL 17 (datos, caché, ledger de inventario, auditoría append-only)
                      ├──► Stripe (PaymentIntents, SetupIntents, Refunds; webhook firmado → backend)
                      ├──► S3 (media de productos/avatares/adjuntos; producción)
                      └──► SES SMTP (correos transaccionales; producción)
```

- **Mismo origen:** el navegador solo habla con el dominio del frontend; Next.js reenvía `/api/*` y `/media/*` a Django. Las cookies de sesión son de primera parte y no hace falta CORS.
- **Fuente de verdad única:** precios, impuestos, envío, stock y estado de pago se calculan y validan en el backend. El frontend solo muestra.

## Backend (`backend/`)

| App | Responsabilidad |
|---|---|
| `common` | Middleware (correlation id, cabeceras de seguridad/CSP, guardia del admin de Django), autenticación CSRF, permisos RBAC, dinero (`Decimal`), imágenes seguras, PDF/XLSX, cifrado de campos |
| `accounts` | Usuarios (rol, verificación, bloqueo), perfiles, direcciones PR, tokens de un solo uso, sesiones registradas y revocables, directorio de clientas, usuarios administrativos |
| `security` | MFA: TOTP (secreto cifrado, anti-replay), códigos de recuperación (Argon2), WebAuthn/passkeys |
| `audit` | `AuditLog` append-only (trigger PostgreSQL) con datos sensibles depurados |
| `notifications` | Envío de correo con plantillas, deduplicación y reintentos |
| `commerce` | `StoreSettings` (IVU configurable, pickup, envío, umbrales) |
| `catalog` | Categorías, productos (estados draft/published/blocked/archived), imágenes, popularidad |
| `inventory` | `Inventory` (on_hand/reserved con CHECKs), ledger `InventoryMovement` inmutable, reservas con TTL |
| `cart` | Carrito persistente por clienta |
| `orders` | Cotización server-side, checkout, órdenes con snapshot histórico, cumplimiento, reembolsos, recibos PDF |
| `payments` | Gateway Stripe (bloqueo de claves live), webhook idempotente, métodos de pago guardados |
| `product_requests` | Solicitudes de productos agotados (nunca crean órdenes ni cargos) |
| `expenses` | Gastos con anulación/corrección (sin borrado), adjuntos validados |
| `reports` | Métricas con fórmulas definidas, 19 reportes, exportación PDF/XLSX auditada |

Settings por entorno: `config/settings/{base,dev,test,prod}.py`; secretos solo por variables de entorno (`django-environ`).

## Frontend (`frontend/`)

- `src/app/(auth)`, `(customer)`, `(legal)`, `admin/(public)`, `admin/(portal)` — grupos de rutas por portal; los layouts protegidos verifican sesión y rol, y el portal admin bloquea todo excepto Seguridad hasta que se registre MFA.
- `src/components/layout/app-shell.tsx` — sidebar colapsable (persistido), tooltips, menú móvil, breadcrumb, cabecera con carrito/cuenta, *skip link*.
- `src/components/ui/*` — componentes estilo shadcn sobre Radix (Dialog, DropdownMenu, Tooltip).
- `src/features/*` — dominios (auth, catalog, checkout, orders, account, admin).
- Estado: Zustand (sesión en memoria, carrito espejo del servidor, preferencias de UI). Formularios: React Hook Form + Zod. Gráficas: Recharts. Pagos: Stripe Payment Element.
- Tokens de diseño en `src/app/globals.css` (paleta de marca; `--yb-gold-ink` #7E5C46 para texto en dorado, que cumple AA).
- Cabeceras de seguridad y CSP en `next.config.ts`.

## Decisiones clave

1. **Sesiones de servidor en vez de JWT en el navegador:** elimina V-12 (tokens accesibles a XSS) y permite revocación remota inmediata.
2. **Ledger de inventario inmutable + `select_for_update` con orden de bloqueo:** sin sobreventa (probado con 10 checkouts concurrentes sobre 3 unidades).
3. **Pagado solo por webhook verificado:** la página de éxito nunca cambia estados.
4. **Zona horaria:** almacenamiento UTC; `TIME_ZONE = America/Puerto_Rico` define el día de negocio (corregido el 2026-12-08 tras detectar que entre 20:00 y 23:59 AST las fechas salían con el día UTC siguiente).
