#!/usr/bin/env bash
# Stage 06 — repository secret scan (gitleaks if installed, otherwise a pattern scan) + Django deploy check.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
if command -v gitleaks >/dev/null; then gitleaks detect --no-git -s . --redact; else
  if grep -rInE "(sk_live_[0-9a-zA-Z]{10,}|whsec_[0-9a-zA-Z]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC )?PRIVATE KEY)" \
     --exclude-dir={node_modules,.venv,.next,var,legacy} --exclude=.env . ; then echo "POSSIBLE SECRET FOUND"; exit 1; fi
  echo "pattern scan: no secrets found"
fi
cd backend && DJANGO_SETTINGS_MODULE=config.settings.prod DJANGO_ALLOWED_HOSTS=yalinnettebeauty.com AWS_STORAGE_BUCKET_NAME=placeholder \
  .venv/bin/python manage.py check --deploy --fail-level ERROR | tee ../evidence/django-check-deploy.txt
