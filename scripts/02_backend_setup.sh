#!/usr/bin/env bash
# Stage 02 — backend virtualenv, dependencies, migrations, cache table. Requires backend/.env (see backend/.env.example).
set -euo pipefail
cd "$(dirname "$0")/../backend"
[ -f .env ] || { echo "Create backend/.env from .env.example first"; exit 1; }
python3 -m venv .venv
.venv/bin/pip install -q -r requirements/dev.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py createcachetable
echo "Backend ready. Create the first super admin with:"
echo "  .venv/bin/python manage.py create_superadmin --email you@example.com --first-name Name --last-name Last"
