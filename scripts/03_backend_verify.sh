#!/usr/bin/env bash
# Stage 03 — backend quality gate: lint, security lint, dependency audit, migrations, tests with coverage.
set -euo pipefail
cd "$(dirname "$0")/../backend"
mkdir -p ../evidence
.venv/bin/ruff check .
.venv/bin/bandit -q -r apps config -x '*/migrations/*' | tee ../evidence/bandit.txt
.venv/bin/pip-audit -r requirements/base.txt | tee ../evidence/pip-audit.txt
DJANGO_SETTINGS_MODULE=config.settings.test .venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/pytest tests/ -o addopts="" -p no:logging --cov=apps --cov-report=term --cov-fail-under=80 \
    --junitxml=../evidence/backend-junit.xml | tee ../evidence/backend-tests.txt
