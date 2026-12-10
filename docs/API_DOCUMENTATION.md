# API Documentation — Yalinnette Beauty

Base path: `/api/` (served by Django; the Next.js frontend proxies `/api/*` on the same origin).

## Conventions

- **Authentication:** HttpOnly session cookie `yb_session` (SameSite=Lax; Secure in production). No bearer tokens; nothing is stored in `localStorage`.
- **CSRF:** every unsafe request (POST/PUT/PATCH/DELETE) — including anonymous ones such as login and registration — must send the `X-CSRFToken` header with the value of the `yb_csrftoken` cookie. Obtain the cookie with `GET /api/auth/csrf/`. The Stripe webhook is the only exempt endpoint (it is authenticated by Stripe's signature instead).
- **Errors:** JSON. Domain errors: `{"detail": "...", "code": "..."}`. Validation errors: `{"field": ["message", ...]}`. Notable codes: `mfa_enrollment_required` (403, admin without MFA), `reauth_required` (403, sensitive action needs `POST /api/auth/reauth/`), `email_not_verified`, `payment_provider_error` (502), `invalid_transition` (409), `throttled` (429).
- **Pagination:** `?page=N` (24 per page, `page_size` up to 100) → `{count, next, previous, results}`.
- **Money:** decimal strings in USD (e.g. `"18.50"`). Totals are always computed by the server; client-sent prices are ignored.
- **Time:** ISO-8601 UTC timestamps; business dates and report periods use America/Puerto_Rico.
- **Role model:** `CUSTOMER`, `ADMIN`, `SUPER_ADMIN`. Staff endpoints (`/api/admin/*`) require `ADMIN`/`SUPER_ADMIN` **with MFA enrolled** (`IsStaffRole`); some require `SUPER_ADMIN`.
- **Throttling (per scope):** login 10/min, register 5/h, password_reset 5/h, mfa 10/min, export 30/h, plus email verification and product request limits.

## Endpoint reference

Generated from the URL configuration and view permission classes on 2026-12-08.

| Path | Methods | Permission | Throttle scope |
|---|---|---|---|
| `/api/health/` | GET | Public (liveness only, returns {"status":"ok"}) | |
| `/api/auth/csrf/` | GET | AllowAny |  |
| `/api/auth/register/` | POST | AllowAny | register |
| `/api/auth/verify-email/` | POST | AllowAny | email_verify |
| `/api/auth/resend-verification/` | POST | AllowAny | email_verify |
| `/api/auth/login/` | POST | AllowAny | login |
| `/api/auth/mfa/verify/` | POST | AllowAny | mfa |
| `/api/auth/mfa/webauthn/begin/` | POST | AllowAny | mfa |
| `/api/auth/mfa/webauthn/complete/` | POST | AllowAny | mfa |
| `/api/auth/passkey/begin/` | POST | AllowAny | login |
| `/api/auth/passkey/complete/` | POST | AllowAny | login |
| `/api/auth/logout/` | POST | AllowAny |  |
| `/api/auth/me/` | GET | IsAuthenticated |  |
| `/api/auth/password/forgot/` | POST | AllowAny | password_reset |
| `/api/auth/password/reset/` | POST | AllowAny | password_reset |
| `/api/auth/password/change/` | POST | IsAuthenticated |  |
| `/api/auth/reauth/` | POST | IsAuthenticated | mfa |
| `/api/auth/invite/accept/` | POST | AllowAny | password_reset |
| `/api/account/profile/` | GET, PATCH | IsAuthenticated |  |
| `/api/account/avatar/` | POST, DELETE | IsAuthenticated |  |
| `/api/account/email/change/` | POST | IsAuthenticated | email_verify |
| `/api/account/email/confirm/` | POST | AllowAny | email_verify |
| `/api/account/addresses/` | GET, POST | IsAuthenticated |  |
| `/api/account/addresses/<int:pk>/` | GET, PUT, PATCH, DELETE | IsAuthenticated |  |
| `/api/account/sessions/` | GET | IsAuthenticated |  |
| `/api/account/sessions/revoke-others/` | POST | IsAuthenticated |  |
| `/api/account/sessions/<uuid:public_id>/` | DELETE | IsAuthenticated |  |
| `/api/account/security-history/` | GET | IsAuthenticated |  |
| `/api/security/mfa/` | GET | IsAuthenticated |  |
| `/api/security/totp/setup/` | POST | IsAuthenticated |  |
| `/api/security/totp/confirm/` | POST | IsAuthenticated | mfa |
| `/api/security/totp/disable/` | POST | IsAuthenticated |  |
| `/api/security/recovery-codes/` | POST | IsAuthenticated |  |
| `/api/security/webauthn/register/begin/` | POST | IsAuthenticated |  |
| `/api/security/webauthn/register/complete/` | POST | IsAuthenticated | mfa |
| `/api/security/webauthn/credentials/<uuid:public_id>/` | PATCH, DELETE | IsAuthenticated |  |
| `/api/store/info/` | GET | AllowAny |  |
| `/api/catalog/home/` | GET | AllowAny |  |
| `/api/catalog/categories/` | GET | AllowAny |  |
| `/api/catalog/products/` | GET | AllowAny |  |
| `/api/catalog/products/<slug:slug>/` | GET | AllowAny |  |
| `/api/cart/` | GET, DELETE | IsCustomer |  |
| `/api/cart/items/` | POST | IsCustomer |  |
| `/api/cart/items/<int:pk>/` | PATCH, DELETE | IsCustomer |  |
| `/api/checkout/` | POST | IsCustomer |  |
| `/api/orders/` | GET | IsCustomer |  |
| `/api/orders/<uuid:public_id>/` | GET | IsCustomer |  |
| `/api/orders/<uuid:public_id>/cancel/` | POST | IsCustomer |  |
| `/api/orders/<uuid:public_id>/receipt/` | GET | IsCustomer |  |
| `/api/product-requests/` | GET, POST | IsCustomer | product_request |
| `/api/product-requests/<int:pk>/cancel/` | POST | IsCustomer |  |
| `/api/payments/config/` | GET | AllowAny |  |
| `/api/payments/methods/` | GET | IsCustomer |  |
| `/api/payments/methods/setup-intent/` | POST | IsCustomer |  |
| `/api/payments/methods/<str:pm_id>/default/` | POST | IsCustomer |  |
| `/api/payments/methods/<str:pm_id>/` | DELETE | IsCustomer |  |
| `/api/payments/stripe/webhook/` | POST | Stripe signature |  |
| `/api/admin/dashboard/` | GET | IsStaffRole |  |
| `/api/admin/categories/` | GET, POST | IsStaffRole |  |
| `/api/admin/categories/<int:pk>/` | GET, PUT, PATCH, DELETE | IsStaffRole |  |
| `/api/admin/categories/<int:pk>/reassign/` | POST | IsStaffRole |  |
| `/api/admin/products/` | GET, POST | IsStaffRole |  |
| `/api/admin/products/<uuid:public_id>/` | GET, PUT, PATCH, DELETE | IsStaffRole |  |
| `/api/admin/products/<uuid:public_id>/images/` | POST, PATCH | IsStaffRole |  |
| `/api/admin/products/<uuid:public_id>/images/<int:image_id>/` | DELETE | IsStaffRole |  |
| `/api/admin/products/<uuid:public_id>/<str:action>/` | POST | IsStaffRole |  |
| `/api/admin/inventory/` | GET | IsStaffRole |  |
| `/api/admin/inventory/export/` | GET | IsStaffRole | export |
| `/api/admin/inventory/movements/` | GET, POST | IsStaffRole |  |
| `/api/admin/orders/` | GET | IsStaffRole |  |
| `/api/admin/orders/<uuid:public_id>/` | GET | IsStaffRole |  |
| `/api/admin/orders/<uuid:public_id>/fulfillment/` | POST | IsStaffRole |  |
| `/api/admin/orders/<uuid:public_id>/cancel/` | POST | IsStaffRole |  |
| `/api/admin/orders/<uuid:public_id>/refund/` | POST | IsStaffRole |  |
| `/api/admin/orders/<uuid:public_id>/receipt/` | GET | IsStaffRole |  |
| `/api/admin/requests/` | GET | IsStaffRole |  |
| `/api/admin/requests/summary/` | GET | IsStaffRole |  |
| `/api/admin/requests/<int:pk>/status/` | POST | IsStaffRole |  |
| `/api/admin/requests/notify/<uuid:product_id>/` | POST | IsStaffRole |  |
| `/api/admin/expenses/` | GET, POST | IsStaffRole |  |
| `/api/admin/expenses/categories/` | GET | IsStaffRole |  |
| `/api/admin/expenses/<uuid:public_id>/` | GET | IsStaffRole |  |
| `/api/admin/expenses/<uuid:public_id>/correct/` | POST | IsStaffRole |  |
| `/api/admin/expenses/<uuid:public_id>/attachment/` | GET | IsStaffRole |  |
| `/api/admin/reports/` | GET | IsStaffRole |  |
| `/api/admin/reports/<str:key>/` | GET | IsStaffRole |  |
| `/api/admin/reports/<str:key>/export/` | GET | IsStaffRole | export |
| `/api/admin/customers/` | GET | IsStaffRole |  |
| `/api/admin/customers/<uuid:public_id>/` | GET | IsStaffRole |  |
| `/api/admin/customers/<uuid:public_id>/<str:action>/` | POST | IsStaffRole |  |
| `/api/admin/users/` | GET, POST | IsSuperAdmin |  |
| `/api/admin/users/<uuid:public_id>/` | PATCH | IsSuperAdmin |  |
| `/api/admin/settings/` | GET, PATCH | IsAuthenticated (per-method) |  |
| `/api/admin/audit/` | GET | IsSuperAdmin |  |
| `/api/schema/` | GET | IsStaffRole |  |
| `/api/docs/` | GET | IsStaffRole |  |

## Key flows

### Customer sign-in
1. `GET /api/auth/csrf/` → sets `yb_csrftoken`.
2. `POST /api/auth/login/` `{email, password, remember_me, portal: "customer"|"admin"}` → `{mfa_required: false, user}` or `{mfa_required: true, methods: [...]}`. Customer credentials on `portal: "admin"` (and vice-versa) return the same generic error as a wrong password.
3. If MFA is required: `POST /api/auth/mfa/verify/` `{method: "totp"|"recovery_code", code}` or `POST /api/auth/mfa/webauthn/begin/` → browser WebAuthn → `POST /api/auth/mfa/webauthn/complete/` `{credential}`.

### Checkout (Stripe Payment Element)
1. `GET /api/cart/?delivery_method=pickup|shipping` → server quote (subtotal, IVU, shipping, total, problems).
2. `POST /api/checkout/` `{delivery_method, address_id?}` → creates a `pending` order, reserves inventory (30-min TTL) and a PaymentIntent → `{order, client_secret, publishable_key, reservation_minutes}`.
3. The browser confirms with Stripe.js. **The order becomes `paid` only when `POST /api/payments/stripe/webhook/` receives a verified `payment_intent.succeeded`.** The order page polls `GET /api/orders/{id}/`.

### Administrative refund
`POST /api/admin/orders/{id}/refund/` `{amount, reason, restock_items: [{order_item_id, quantity}]}` — requires recent re-authentication; the final status arrives via the `refund.*`/`charge.refund.updated` webhooks.

## OpenAPI

`/api/schema/` and `/api/docs/` (staff only) are generated by drf-spectacular. Many views are plain `APIView`s without declared serializers, so the generated schema is **incomplete** (281 schema-inference warnings in `manage.py check --deploy`). This document is the authoritative reference until those views are annotated.
