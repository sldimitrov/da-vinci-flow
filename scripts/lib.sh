# shellcheck shell=bash
# Shared helpers for the server scripts in this folder. Sourced, not run.
#
# Every script works from the repository root, so `docker compose` picks up
# compose.yaml and the root .env (which chooses the overlay, see .env.example).

set -euo pipefail
umask 077 # backups and logs are readable by the owner only

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

log() { printf '%s  %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { log "ERROR: $*" >&2; exit 1; }

# Who ran the script (the real user behind sudo), for the deploy log.
operator() { printf '%s' "${SUDO_USER:-$(id -un)}"; }

# Value of KEY from the root .env (empty if unset). Read, not sourced, so the
# file never runs as shell code.
env_value() {
  [ -f .env ] || { printf ''; return; }
  sed -n "s/^[[:space:]]*$1=//p" .env | tail -n 1 | sed -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/"
}

BACKUP_DIR="$(env_value BACKUP_DIR)"
BACKUP_DIR="${BACKUP_DIR:-/srv/da-vinci-flow/backups}"
STATE_DIR="$(env_value STATE_DIR)"
STATE_DIR="${STATE_DIR:-/srv/da-vinci-flow}"

# Runs a shell command inside the db container, where POSTGRES_USER and
# POSTGRES_DB are set (so no password or user name is handled out here).
db_sh() { docker compose exec -T db sh -c "$1"; }

# swap_database <new database> <name to keep the current one under>
# Puts the new database in place of the live one; the application is down for
# a few seconds. Nothing may be connected to a database while it is renamed.
swap_database() {
  local staging="$1" previous="$2" db_name
  # shellcheck disable=SC2016  # expands inside the db container
  db_name="$(db_sh 'printf %s "$POSTGRES_DB"')"
  log "stopping api and web"
  docker compose stop api web
  log "swapping databases ($db_name -> $previous, $staging -> $db_name)"
  db_sh "psql -U \"\$POSTGRES_USER\" -d postgres -v ON_ERROR_STOP=1 -q" <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
 WHERE datname IN ('$db_name', '$staging') AND pid <> pg_backend_pid();
ALTER DATABASE "$db_name" RENAME TO "$previous";
ALTER DATABASE "$staging" RENAME TO "$db_name";
SQL
  log "starting api and web"
  docker compose up -d --no-build --wait api web
}

db_is_running() {
  [ -n "$(docker compose ps --status running --quiet db 2>/dev/null)" ]
}
