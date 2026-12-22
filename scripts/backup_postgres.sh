#!/usr/bin/env bash
set -euo pipefail

# PostgreSQL backup script
# Usage: DATABASE_URL=postgresql://... ./scripts/backup_postgres.sh [output_dir]
OUT_DIR="${1:-./backups}"
mkdir -p "$OUT_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${OUT_DIR}/snt_backup_${STAMP}.sql.gz"

: "${DATABASE_URL:?Set DATABASE_URL before running backup_postgres.sh}"
pg_dump "$DATABASE_URL" | gzip > "$OUT_FILE"
echo "Backup saved to: $OUT_FILE"
