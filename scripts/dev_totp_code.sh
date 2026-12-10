#!/usr/bin/env bash
# DEV ONLY: prints the current 6-digit MFA code for a local test account whose TOTP secret is in backend/var/dev-test-accounts.txt.
# Usage: scripts/dev_totp_code.sh [admin.demo]
set -euo pipefail
cd "$(dirname "$0")/../backend"
WHO="${1:-admin.demo}"
SECRET="$(grep -E "^${WHO} totp_secret: " var/dev-test-accounts.txt | tail -1 | sed -E 's/^.*: //')"
[ -n "$SECRET" ] || { echo "No TOTP secret for ${WHO} in var/dev-test-accounts.txt"; exit 1; }
.venv/bin/python -c "import pyotp,sys,time;t=pyotp.TOTP(sys.argv[1]);print(t.now(), f'(valid ~{30-int(time.time())%30}s)')" "$SECRET"
