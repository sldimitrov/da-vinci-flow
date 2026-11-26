#!/usr/bin/env bash
# shellcheck disable=SC2016  # single-quoted $VARS expand inside the db container
# Restore the database from a backup made by backup_db.sh (spec 17 §5.1, §10).
#
#   scripts/restore_db.sh BACKUP_DIR/db-20261126T020000Z.dump
#
# Never writes over the live database:
#   1. checks the file's checksum and restores it into a NEW database;
#   2. only if that worked: stops api and web, renames the live database to
#      <name>_before_<time> (kept, not deleted) and the new one to <name>;
#   3. starts api and web again and checks the migration state.
# Asks for confirmation; RESTORE_CONFIRM=yes skips the question.

source "$(dirname "$0")/lib.sh"

dump="${1:-}"
[ -n "$dump" ] || die "usage: scripts/restore_db.sh <backup file>"
[ -f "$dump" ] || die "no such file: $dump"
db_is_running || die "the db container is not running (docker compose up -d db)"

if [ -f "$dump.sha256" ]; then
  (cd "$(dirname "$dump")" && sha256sum --check --quiet "$(basename "$dump").sha256") \
    || die "checksum does not match: the backup is damaged"
else
  log "WARNING: no $dump.sha256, cannot check the file is intact"
fi

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
db_name="$(db_sh 'printf %s "$POSTGRES_DB"')"
staging="${db_name}_restore_${stamp}"
previous="${db_name}_before_${stamp}"

cat <<EOF
This replaces database "$db_name" with the contents of
  $dump
The current database is kept as "$previous" (drop it later by hand).
The application is unavailable for a short time while the databases are swapped.
EOF
if [ "${RESTORE_CONFIRM:-}" != "yes" ]; then
  read -r -p 'Type "restore" to continue: ' answer
  [ "$answer" = "restore" ] || die "cancelled"
fi

# 1. Restore into a new, empty database. template0: template1 already has the
#    `app` schema (initdb script), which the dump creates itself.
log "restoring into new database $staging"
db_sh "createdb -U \"\$POSTGRES_USER\" -T template0 \"$staging\""
if ! db_sh "pg_restore -U \"\$POSTGRES_USER\" -d \"$staging\" --no-owner --exit-on-error" < "$dump"; then
  db_sh "dropdb -U \"\$POSTGRES_USER\" \"$staging\"" || true
  die "restore failed; the live database was not touched"
fi

# 2. Swap. Nothing may be connected to a database while it is renamed.
log "stopping api and web"
docker compose stop api web
log "swapping databases ($db_name -> $previous, $staging -> $db_name)"
db_sh "psql -U \"\$POSTGRES_USER\" -d postgres -v ON_ERROR_STOP=1 -q" <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
 WHERE datname IN ('$db_name', '$staging') AND pid <> pg_backend_pid();
ALTER DATABASE "$db_name" RENAME TO "$previous";
ALTER DATABASE "$staging" RENAME TO "$db_name";
SQL

# 3. Start again. Migrations are NOT run: an older backup belongs with the
#    matching application release (spec 17 §17); see the migration list.
log "starting api and web"
docker compose up -d --no-build --wait api web
log "migrations not applied in the restored database (empty = none):"
docker compose exec -T api python manage.py showmigrations --plan | grep -F '[ ]' || true
log "restore done. Previous database kept as \"$previous\"."
