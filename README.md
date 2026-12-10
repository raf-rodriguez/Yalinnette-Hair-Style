# Yalinnette Beauty — *Your Beauty. Your Essence.*

Plataforma de comercio electrónico de productos de belleza (Puerto Rico, USD) con dos portales:

- **Yalinnette Beauty** — tienda para clientas: catálogo, carrito, checkout con Stripe, órdenes, solicitudes de productos agotados, perfil, direcciones, métodos de pago y centro de seguridad (passkeys, TOTP).
- **Yalinnette Beauty Admin** (`/admin`) — órdenes, reembolsos, productos, categorías, inventario (ledger inmutable), solicitudes, clientas, gastos, 19 reportes con exportación PDF/XLSX, ajustes, usuarios, auditoría. MFA obligatoria.

> Estado: **desarrollo verificado localmente; no autorizado para producción.** Ver `docs/FINAL_CERTIFICATION.md`.

## Stack
Backend: Django 5.2 LTS · DRF · PostgreSQL 17 · Stripe · WebAuthn/TOTP · ReportLab · OpenPyXL
Frontend: Next.js 16 · React 19 · TypeScript estricto · Tailwind v4 · Radix/shadcn · Zustand · React Hook Form + Zod · Recharts
Calidad: pytest · Playwright + axe-core · ruff · bandit · pip-audit · npm audit · GitHub Actions

## Desarrollo local
Requisitos: Python 3.12+, Node 22, PostgreSQL 17.

```bash
cp backend/.env.example backend/.env      # completa DJANGO_SECRET_KEY y FIELD_ENCRYPTION_KEY (comandos en el archivo)
cp frontend/.env.example frontend/.env.local
createdb yalinnette_beauty
./scripts/02_backend_setup.sh
```

```bash
backend/.venv/bin/python backend/manage.py create_superadmin --email you@example.com --first-name Nombre --last-name Apellido
```

```bash
backend/.venv/bin/python backend/manage.py runserver 127.0.0.1:8000
```

```bash
npm --prefix frontend install && npm --prefix frontend run dev
```

Tienda: http://localhost:3000 · Admin: http://localhost:3000/admin/login (el primer inicio pide enrolar MFA).
Catálogo de ejemplo (solo DEBUG): `manage.py seed_dev_catalog`. Reservas vencidas: `manage.py expire_reservations` (programar cada 5 min).

Docker (solo desarrollo, requiere Docker Desktop): `POSTGRES_PASSWORD=<local> docker compose up --build`.

## Verificación
`./scripts/run_all_local_checks.sh` — lint, seguridad, auditoría de dependencias, pruebas backend con cobertura, build del frontend, escaneo de secretos (y E2E si `E2E_PASSWORD` está definido).

## Documentación
`docs/` — auditoría, eliminación, arquitectura, esquema, API, seguridad, Stripe, MFA, inventario, finanzas, pruebas, AWS, respaldos, certificación. Evidencia de ejecuciones en `evidence/`. Política de seguridad: `SECURITY.md`. Cambios: `CHANGELOG.md`.
