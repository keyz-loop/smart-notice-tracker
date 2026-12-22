#!/usr/bin/env bash
set -euo pipefail

# PostgreSQL restore script
# Usage: DATABASE_URL=postgresql://... ./scripts/restore_postgres.sh ./backups/snt_backup_xxx.sql.gz
BACKUP_FILE="${1:-}"
if [[ -z "$BACKUP_FILE" || ! -f "$BACKUP_FILE" ]]; then
  echo "Usage: DATABASE_URL=postgresql://... $0 <backup.sql.gz>" >&2
  exit 1
fi
: "${DATABASE_URL:?Set DATABASE_URL before running restore_postgres.sh}"
gunzip -c "$BACKUP_FILE" | psql "$DATABASE_URL"
echo "Restore complete from: $BACKUP_FILE"
