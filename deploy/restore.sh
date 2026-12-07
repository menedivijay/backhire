#!/usr/bin/env bash
# Restore a database backup (and optionally resumes).
#   ./deploy/restore.sh backups/db-2026-12-03_0230.sql.gz [backups/uploads-2026-12-03_0230.tgz]
# Also used to load your laptop's data the first time (see DEPLOY.md).
set -euo pipefail
cd "$(dirname "$0")/.."

DB_FILE="${1:?Give the .sql.gz (or .sql) file to restore}"
UPLOADS_FILE="${2:-}"

docker compose up -d db
echo "Waiting for the database..."
until docker compose exec -T db pg_isready -U hire -d hire >/dev/null 2>&1; do sleep 2; done

echo "Restoring $DB_FILE"
if [[ "$DB_FILE" == *.gz ]]; then
  gunzip -c "$DB_FILE" | docker compose exec -T db psql -v ON_ERROR_STOP=0 -q -U hire -d hire
else
  docker compose exec -T db psql -v ON_ERROR_STOP=0 -q -U hire -d hire < "$DB_FILE"
fi

docker compose up -d api caddy

if [[ -n "$UPLOADS_FILE" ]]; then
  echo "Restoring resumes from $UPLOADS_FILE"
  docker compose exec -T api tar -xzf - -C /app < "$UPLOADS_FILE"
fi

echo "Restore finished."
