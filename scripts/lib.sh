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

db_is_running() {
  [ -n "$(docker compose ps --status running --quiet db 2>/dev/null)" ]
}
