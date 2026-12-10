#!/usr/bin/env bash
# Stage 04 — frontend quality gate: install, lint, strict typecheck, production build, dependency audit.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
mkdir -p ../evidence
npm ci --no-audit --no-fund
npm run lint
npm run typecheck
NEXT_TELEMETRY_DISABLED=1 npm run build | tee ../evidence/frontend-build.txt
npm audit --omit=dev | tee ../evidence/npm-audit.txt
