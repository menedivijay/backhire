#!/usr/bin/env bash
# Back up the database and uploaded resumes into ./backups (keeps the last 14 days).
#   Run manually:  ./deploy/backup.sh      (also runs nightly via cron)
set -euo pipefail
cd "$(dirname "$0")/.."

STAMP="$(date +%Y-%m-%d_%H%M)"
mkdir -p backups

docker compose exec -T db pg_dump -U hire -d hire --no-owner --clean --if-exists \
  | gzip > "backups/db-${STAMP}.sql.gz"

docker compose exec -T api tar -czf - -C /app uploads > "backups/uploads-${STAMP}.tgz"

# Delete backups older than 14 days
find backups -name 'db-*.sql.gz' -mtime +14 -delete
find backups -name 'uploads-*.tgz' -mtime +14 -delete

echo "$(date) backup ok: db-${STAMP}.sql.gz uploads-${STAMP}.tgz"
