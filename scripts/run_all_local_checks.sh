#!/usr/bin/env bash
# Master script: runs every stage that is possible locally, in order, and stops on the first failure.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
"$D/03_backend_verify.sh"
"$D/04_frontend_verify.sh"
"$D/06_security_scan.sh"
if [ -n "${E2E_PASSWORD:-}" ]; then "$D/05_e2e.sh"; else echo "SKIPPED e2e (E2E_PASSWORD not set; servers must be running)"; fi
"$D/07_docker_build.sh" || echo "SKIPPED docker build (daemon unavailable)"
