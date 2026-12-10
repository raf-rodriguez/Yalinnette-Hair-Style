# TEST_REPORT — 2026-12-08

Todas las cifras provienen de ejecuciones reales en esta máquina (macOS, Python 3.14.6, Node 22, PostgreSQL 17). Evidencia en `evidence/`.

## Backend (pytest + pytest-django, PostgreSQL real)
**153 passed, 0 failed — cobertura 84 %** (`evidence/backend-tests.txt`, `evidence/backend-junit.xml`).

| Archivo | Pruebas | Áreas |
|---|---|---|
| `test_auth.py` | 35 | Registro (11), login (6), MFA (6), reset (4), sesiones (3), WebAuthn (3), verificación (2) |
| `test_security.py` | 57 | Matriz RBAC parametrizada, escalada de privilegios (5), IDOR (3), XSS/SQLi (3), CSRF/cookies (3), auditoría (3), cabeceras, secretos |
| `test_commerce.py` | 28 | Checkout y Stripe (16), carrito (6), inventario (5), concurrencia |
| `test_admin_modules.py` | 19 | Reportes (5), financiero (5), gastos (3), ajustes (2), solicitudes (2), clientas (1), zona horaria (1) |
| `test_catalog.py` | 14 | Productos admin (8), tienda (5), categorías (1) |

Un fallo real apareció durante la verificación final (fechas UTC vs. Puerto Rico después de las 20:00 AST); se corrigió en el código y se añadió una prueba de regresión — no se ajustó la prueba para "pasar".

## Frontend
| Verificación | Resultado | Evidencia |
|---|---|---|
| ESLint (next core-web-vitals + typescript + react-hooks) | 0 errores, 0 avisos | `npm run lint` |
| TypeScript `strict` + `noUncheckedIndexedAccess` | 0 errores | `npm run typecheck` |
| `next build` (producción) | OK, todas las rutas requeridas | `evidence/frontend-build.txt` |
| Playwright E2E (Chromium escritorio + Pixel 7) | **22 passed** | `evidence/frontend-e2e.txt`, `evidence/frontend-e2e-junit.xml` |
| axe-core WCAG 2.0/2.1/2.2 A/AA | 0 violaciones en /products, /login, /register, /forgot-password, /admin/login, /terms | incluido en E2E |

Hallazgos de accesibilidad corregidos durante la verificación: contraste del dorado de marca en texto (3.6:1 → nuevo token #7E5C46, ≥5:1), etiquetas accesibles del logotipo, contraste de insignias (4.38:1 → ≥4.5:1).

## Verificación manual en navegador
13 escenarios (registro → verificación → login → carrito → solicitud de producto → checkout sin Stripe → separación de portales → MFA obligatoria → enrolamiento TOTP → 15 páginas admin → exportaciones → almacenamiento del navegador): `evidence/manual-e2e-session.md`.

## No probado (PENDIENTE)
- Pagos contra Stripe (modo prueba) — faltan claves.
- Passkeys con autenticador físico.
- Construcción de imágenes Docker — daemon de Docker no disponible.
- Páginas autenticadas no escaneadas con axe (solo páginas públicas); revisión manual de lector de pantalla pendiente.
- Pipeline de GitHub Actions — el proyecto no está en un repositorio git; el workflow está validado sintácticamente, no ejecutado.
- Pruebas de carga y pentest externo.
