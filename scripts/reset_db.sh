#!/usr/bin/env bash
# shellcheck disable=SC2016  # single-quoted $VARS expand inside the db container
# Start fresh on the server: a new database with only the academy's first data.
#
#   scripts/reset_db.sh ~/dvf/data/private/academy.json
#
# Never empties the live database:
#   1. checks the setup file and makes a backup;
#   2. builds a NEW database (migrations + bootstrap_academy);
#   3. only if that worked: stops api and web, renames the live database to
#      <name>_before_<time> (kept, not deleted) and the new one to <name>.
# Asks for the users' first password and for confirmation. For scripts set
# BOOTSTRAP_PASSWORD and RESET_CONFIRM=yes.

source "$(dirname "$0")/lib.sh"

file="${1:-}"
[ -n "$file" ] || die "usage: scripts/reset_db.sh <setup file>"
[ -f "$file" ] || die "no such file: $file"
db_is_running || die "the db container is not running (docker compose up -d db)"

manage() { docker compose run --rm --no-deps -T "${@}"; }

log "checking the setup file"
manage api python manage.py bootstrap_academy --file - --check < "$file" || die "fix the setup file first"

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
db_name="$(db_sh 'printf %s "$POSTGRES_DB"')"
staging="${db_name}_fresh_${stamp}"

cat <<EOF
This replaces database "$db_name" with a new one that has only the data from
  $file
EVERYTHING entered in the application so far, all accounts included, will no
longer be there. The current database is backed up and kept as
"${db_name}_before_${stamp}".
EOF
if [ "${RESET_CONFIRM:-}" != "yes" ]; then
  read -r -p 'Type "fresh" to continue: ' answer
  [ "$answer" = "fresh" ] || die "cancelled"
fi
if [ -z "${BOOTSTRAP_PASSWORD:-}" ]; then
  read -r -s -p 'First password for all users: ' BOOTSTRAP_PASSWORD; echo
  read -r -s -p 'Password (again): ' again; echo
  [ "$BOOTSTRAP_PASSWORD" = "$again" ] || die "passwords do not match"
fi
export BOOTSTRAP_PASSWORD # passed on by name, so it never shows in the process list

scripts/backup_db.sh

log "building new database $staging"
db_sh "createdb -U \"\$POSTGRES_USER\" -T template0 \"$staging\""
discard() {
  db_sh "dropdb -U \"\$POSTGRES_USER\" \"$staging\"" || true
  die "$1; the live database was not touched"
}
db_sh "psql -U \"\$POSTGRES_USER\" -d \"$staging\" -v ON_ERROR_STOP=1 -qc 'CREATE SCHEMA app'" \
  || discard "could not create the schema"
manage -e POSTGRES_DB="$staging" api python manage.py migrate --noinput --verbosity 0 < /dev/null \
  || discard "migration failed"
manage -e POSTGRES_DB="$staging" -e BOOTSTRAP_PASSWORD api python manage.py bootstrap_academy --file - < "$file" \
  || discard "setup failed"

swap_database "$staging" "${db_name}_before_${stamp}"
log "done. Previous database kept as \"${db_name}_before_${stamp}\"."
