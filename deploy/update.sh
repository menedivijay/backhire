#!/usr/bin/env bash
# Apply a new version of the backend after uploading new code (see DEPLOY.md, "Updating").
set -euo pipefail
cd "$(dirname "$0")/.."

./deploy/backup.sh || echo "Warning: backup failed, continuing"
docker compose up -d --build
docker image prune -f >/dev/null
docker compose ps
echo "Health: $(curl -fsS "https://$(grep '^DOMAIN=' .env | cut -d= -f2)/health" || echo 'not reachable yet')"
