#!/usr/bin/env bash
# Stage 01 — verifiable backup of the project tree (excludes dependencies and secrets-bearing runtime dirs).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${BACKUP_DIR:-$HOME/Downloads/Yalinnette-Backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$DEST"
ARCHIVE="$DEST/yalinnette-beauty-$STAMP.tar.gz"
tar -C "$(dirname "$ROOT")" --exclude='node_modules' --exclude='.venv' --exclude='.next' --exclude='var' \
    -czf "$ARCHIVE" "$(basename "$ROOT")"
shasum -a 256 "$ARCHIVE" > "$ARCHIVE.sha256"
shasum -a 256 -c "$ARCHIVE.sha256"
echo "Backup: $ARCHIVE"
