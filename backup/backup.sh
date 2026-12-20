#!/bin/sh
INTERVAL="${BACKUP_INTERVAL_SECONDS:-120}"
mkdir -p /backups
while true; do
  FILE="/backups/backup_$(date +%Y%m%d_%H%M%S).sql"
  pg_dump -h "${DB_HOST:-db}" -p "${DB_PORT:-5432}" -U "$POSTGRES_USER" -d "$POSTGRES_DB" > "$FILE" \
    && echo "[backup] Zapisano $FILE" \
    || { echo "[backup] Błąd tworzenia kopii"; rm -f "$FILE"; }
  sleep "$INTERVAL"
done
