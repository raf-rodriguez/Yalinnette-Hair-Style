#!/usr/bin/env bash
# Stage 07 — local container builds (no push, no deploy). Requires a running Docker daemon.
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null 2>&1 || { echo "Docker daemon is not running — start Docker Desktop and retry."; exit 1; }
docker build -t yalinnette-backend:local backend
docker build -t yalinnette-frontend:local frontend
echo "Images built locally. Nothing was pushed or deployed."
