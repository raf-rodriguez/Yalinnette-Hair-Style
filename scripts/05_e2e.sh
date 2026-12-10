#!/usr/bin/env bash
# Stage 05 — Playwright E2E + axe accessibility against running local servers (backend :8000 DEBUG, frontend :3000).
# Creates local-only E2E accounts. Never point this at production.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
: "${E2E_PASSWORD:?export E2E_PASSWORD (12+ chars, local test value)}"
(cd "$ROOT/backend" && .venv/bin/python manage.py seed_dev_catalog && .venv/bin/python manage.py create_e2e_users)
cd "$ROOT/frontend" && npx playwright test | tee ../evidence/frontend-e2e.txt
