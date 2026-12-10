# Security Policy — Yalinnette Beauty

## Reporting a vulnerability
Write privately to the project owner (security contact to be defined before launch, e.g. security@yalinnettebeauty.com). Do not open public issues for vulnerabilities. Include steps to reproduce and impact. We aim to acknowledge within 3 business days.

## Rules for contributors
- Never commit secrets. `.env*` (except `.env.example`) and `backend/var/` are gitignored; CI runs gitleaks.
- Stripe: test-mode keys only in development. Live keys are rejected unless `STRIPE_ALLOW_LIVE_MODE=true` is set with the owner's explicit authorization.
- `DEBUG=False` in production (enforced by `config/settings/prod.py`).
- No card numbers or CVV are ever stored or logged; payments go through Stripe Elements.
- Do not weaken security controls (CSRF, throttling, MFA enforcement, CSP) to make tests pass.
- Authentication state lives only in HttpOnly cookies — never in `localStorage`/`sessionStorage`.
- Every new endpoint must declare a permission class (enforced by `test_every_url_declares_authorization`).

## Supported versions
Only the latest `main` is supported.

Details of implemented controls: `docs/SECURITY_REPORT.md`.
