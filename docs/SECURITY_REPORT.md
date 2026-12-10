# SECURITY_REPORT — Yalinnette Beauty V2.0

Fecha: 2026-12-08. Estado: controles implementados y probados localmente. **No sustituye una prueba de penetración externa** (pendiente antes de producción).

## Resolución de vulnerabilidades de la auditoría

| ID | Hallazgo original | Estado | Control / evidencia |
|---|---|---|---|
| V-01 | APIs públicas (`AllowAny` global) | Resuelto | Default `IsAuthenticated`; cada vista declara permiso. `test_every_url_declares_authorization`, `test_anonymous_denied_everywhere` |
| V-02 | Seed público | Eliminado | Seed solo como comando de gestión con `DEBUG` (`seed_dev_catalog`) |
| V-03 | Confirmación manual de pago | Eliminado | Solo webhook firmado. `test_success_page_alone_never_marks_paid` |
| V-04 | `SECRET_KEY` por defecto | Resuelto | Obligatoria por entorno; prod rechaza claves débiles (<50) |
| V-05 | `ALLOWED_HOSTS=*`, DEBUG | Resuelto | Prod exige hosts explícitos; `DEBUG=False` forzado |
| V-06 | CORS comodín | Resuelto | Sin CORS: arquitectura same-origin |
| V-07/08 | WhatsApp abierto / sin firma | Eliminado | Funcionalidad retirada |
| V-09 | Sobreventa por carrera | Resuelto | `select_for_update`, CHECKs en BD. `test_concurrent_checkouts_never_oversell`, `test_db_constraint_blocks_negative_stock` |
| V-10 | Floats/centavos | Resuelto | `Decimal` + `to_cents`; floats rechazados |
| V-11 | Webhook sin idempotencia | Resuelto | `PaymentEvent` único por id. `test_duplicate_webhook_is_idempotent` |
| V-12 | JWT en sessionStorage | Resuelto | Cookie HttpOnly; verificado en navegador (solo `yb-ui` en localStorage) |
| V-13 | Sin rate limit / lockout | Resuelto | Throttles por scope + bloqueo tras 10 fallos/15 min. `test_rate_limit_login`, `test_lockout_after_repeated_failures` |
| V-14 | Costo expuesto al público | Resuelto | Serializers explícitos. `test_public_card_never_exposes_cost` |
| V-15 | CASCADE borra historial | Resuelto | `PROTECT` + snapshot en `OrderItem`. `test_historical_snapshot_survives_catalog_edits` |
| V-16 | Categorías en localStorage | Resuelto | Modelo `Category` |
| V-17 | PBKDF2 / mín. 8 | Resuelto | Argon2id; 12–256 caracteres, complejidad, comunes, patrones, HIBP k-anonymity |
| V-18/19 | `.env` inconsistentes | Resuelto | Un `.env.example` por servicio; `.env*` en `.gitignore` |

## Controles implementados (OWASP ASVS / Top 10)

- **Autenticación:** Argon2id; verificación de email obligatoria; mensajes genéricos (sin enumeración, con hash señuelo para igualar tiempos); separación de portales; tokens de un solo uso hasheados y con expiración; reset revoca sesiones y **no** desactiva MFA.
- **MFA:** obligatoria para ADMIN/SUPER_ADMIN (código `mfa_enrollment_required`); TOTP con anti-replay; WebAuthn/passkeys; códigos de recuperación Argon2. Ver `MFA_FIDO2_REPORT.md`.
- **Sesiones:** cookie `yb_session` HttpOnly, SameSite=Lax, Secure en prod; registro de sesiones con revocación remota; expiración por rol; re-autenticación reciente (10 min) para acciones sensibles (reembolsos, MFA, ajustes, usuarios).
- **CSRF:** obligatorio también en peticiones anónimas inseguras (login CSRF). `test_login_requires_csrf_token`.
- **Autorización:** RBAC deny-by-default; protección IDOR (`test_customer_cannot_read_other_orders`, `test_addresses_are_private`); sin asignación masiva de rol/estado; último SUPER_ADMIN protegido.
- **Entrada/salida:** ORM parametrizado (`test_sql_injection_in_search_is_parameterised`); JSON inerte (`test_stored_payloads_are_returned_as_inert_json`); neutralización de fórmulas en XLSX; imágenes re-codificadas a WEBP sin EXIF; adjuntos validados por magic bytes y sin JavaScript en PDF.
- **Cabeceras:** CSP estricta en API (`default-src 'none'`) y en frontend (Stripe en lista blanca), `X-Frame-Options: DENY`, `nosniff`, Referrer-Policy, Permissions-Policy, HSTS en prod, sin `X-Powered-By`. Verificado por E2E.
- **Admin de Django:** deshabilitado por defecto y oculto (404) incluso si se habilita para no-superusuarios.
- **Auditoría:** append-only a nivel de BD, con correlation id; nunca almacena contraseñas, tokens, secretos TOTP ni datos de tarjeta (`test_audit_never_stores_secrets`).
- **Pagos:** sin PAN/CVV en el sistema; claves live bloqueadas sin autorización explícita (`test_live_stripe_key_blocked_without_authorization`).

## Resultados de escáneres (2026-12-08)

| Herramienta | Resultado | Evidencia |
|---|---|---|
| ruff (incl. reglas `S` de seguridad) | 0 hallazgos | CI / `scripts/03_backend_verify.sh` |
| bandit | 0 hallazgos (falsos positivos revisados y anotados con `# nosec` justificado) | `evidence/bandit.txt` |
| pip-audit | Sin vulnerabilidades conocidas | `evidence/pip-audit.txt` |
| npm audit (producción) | 0 vulnerabilidades | `evidence/npm-audit.txt` |
| Escaneo de secretos (patrones) | Sin secretos | `scripts/06_security_scan.sh` |
| `manage.py check --deploy` | 0 errores; W021 (HSTS preload, decisión del propietario) + 281 avisos de inferencia OpenAPI | `evidence/django-check-deploy.txt` |
| axe-core (WCAG A/AA) | 0 violaciones en 6 páginas públicas | `evidence/frontend-e2e.txt` |

## Riesgos residuales / pendientes

1. Pentest externo y revisión de código independiente: **PENDIENTE**.
2. CAPTCHA no implementado (mitigado con honeypot + throttling + lockout).
3. Rate limiting depende de la caché en BD; en multi-instancia considerar WAF (AWS WAF) delante del ALB.
4. CSP del frontend usa `'unsafe-inline'` en scripts (requerido por Next.js sin nonces); migrar a nonces es una mejora pendiente.
5. Verificación HIBP depende de un servicio externo (falla abierta con timeout de 3 s).
6. El esquema OpenAPI generado está incompleto (documentación manual en `API_DOCUMENTATION.md`).
