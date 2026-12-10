# Manual end-to-end verification — 2026-12-08 (local dev, Stripe NOT configured)

Environment: Django 5.2 dev server (127.0.0.1:8000, PostgreSQL 17), Next.js 16.5.1 dev server (localhost:3000) via same-origin proxy.
Browser: Claude desktop built-in browser (Chromium 156). Test accounts were created locally (`backend/var/dev-test-accounts.txt`, gitignored).

| # | Scenario | Result | Evidence |
|---|----------|--------|----------|
| 1 | API proxy `/api/*` through Next.js | PASS (after fix) | Initial redirect loop (rewrite dropped trailing slash → Django APPEND_SLASH). Fixed in `next.config.ts`; `/api/auth/me/` → 401, `/api/catalog/products/` → 200 |
| 2 | Customer registration with password policy checklist | PASS | "Check your inbox" screen; email written to `backend/var/emails/` |
| 3 | Email verification link (single-use token) | PASS | "Your email is verified. You can sign in now." |
| 4 | Customer sign-in → /dashboard | PASS | Dashboard with categories + products from live API |
| 5 | Add to cart (header counter) | PASS | Counter shows 1; toast confirmation |
| 6 | Out-of-stock product: grayscale + "Request product" | PASS | "Request saved… This is not a purchase." |
| 7 | Checkout without Stripe keys | PASS (graceful) | 502 `payment_provider_error` shown; order auto-cancelled, reservation `released`, reserved units 0 |
| 8 | Customer credentials on /admin/login | PASS (rejected) | Generic "Invalid email or password." |
| 9 | Super-admin first login → forced MFA enrolment | PASS | Redirect to `/admin/settings/security?enrol=1`; nav restricted |
| 10 | TOTP enrolment | PASS | "Two-step verification is on · 10 recovery codes remaining"; audit shows `security.mfa_enabled` |
| 11 | All 15 admin pages render | PASS | No console errors on dashboard, orders, products, categories, inventory, movements, requests, customers, expenses, reports, settings, users, audit, profile |
| 12 | Report exports | PASS | sales.pdf (%PDF, 3369 B), sales.xlsx (PK zip, 6339 B), inventory_valued.xlsx, profitability.pdf, inventory.pdf — all HTTP 200 |
| 13 | No auth tokens in browser storage | PASS | `document.cookie` exposes only `yb_csrftoken` (+ Stripe.js fraud cookies); session cookie is HttpOnly; localStorage contains only `yb-ui` (sidebar state) |

Not verified here: real Stripe payment (no test keys provided), passkey/FIDO2 registration with hardware (needs physical authenticator), SES email delivery.
