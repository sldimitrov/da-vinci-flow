#!/usr/bin/env bash
# shellcheck disable=SC2016  # single-quoted $VARS expand inside the db container
# Database backup: a verified pg_dump of the whole database (spec 17 §5,
# simplified for the first server; see docs/deployment/SERVER_SETUP.md §7).
#
#   scripts/backup_db.sh            make a backup, then prune old ones
#
# Writes BACKUP_DIR/db-<UTC time>.dump (+ .sha256). A backup counts as done
# only after pg_restore can read it back. Old backups are pruned only after a
# new one succeeded, and the newest BACKUP_KEEP_MIN are always kept.
#
# Settings (root .env): BACKUP_DIR (default /srv/da-vinci-flow/backups),
# BACKUP_RETENTION_DAYS (default 14), BACKUP_KEEP_MIN (default 7).

source "$(dirname "$0")/lib.sh"

RETENTION_DAYS="$(env_value BACKUP_RETENTION_DAYS)"; RETENTION_DAYS="${RETENTION_DAYS:-14}"
KEEP_MIN="$(env_value BACKUP_KEEP_MIN)"; KEEP_MIN="${KEEP_MIN:-7}"

db_is_running || die "the db container is not running (docker compose up -d db)"
mkdir -p "$BACKUP_DIR"

# Only one backup at a time (the nightly timer and a deploy could overlap).
exec 9>"$BACKUP_DIR/.lock"
flock -n 9 || die "another backup is running"

name="db-$(date -u +%Y%m%dT%H%M%SZ).dump"
partial="$BACKUP_DIR/.$name.partial"
trap 'rm -f "$partial"' EXIT

log "backing up the database to $BACKUP_DIR/$name"
# Custom format: compressed, and restorable table by table if ever needed.
db_sh 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$partial"

# Verify: the archive must be complete and readable, and contain the app's
# migration table (an empty or wrong database would pass pg_dump too).
toc="$(db_sh 'pg_restore --list' < "$partial")" || die "backup is unreadable; kept nothing"
grep -q 'TABLE DATA app django_migrations' <<<"$toc" || die "backup has no app.django_migrations data; kept nothing"

mv "$partial" "$BACKUP_DIR/$name"
trap - EXIT
(cd "$BACKUP_DIR" && sha256sum "$name" > "$name.sha256")
size="$(du -h "$BACKUP_DIR/$name" | cut -f1)"
log "backup OK ($size)"

# Status for monitoring (spec 17 §19): last successful backup.
printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$name" > "$BACKUP_DIR/last_success"

# Prune: older than RETENTION_DAYS, but never the newest KEEP_MIN.
mapfile -t all < <(cd "$BACKUP_DIR" && printf '%s\n' db-*.dump | sort -r)
for ((i = KEEP_MIN; i < ${#all[@]}; i++)); do
  f="$BACKUP_DIR/${all[$i]}"
  if [ -n "$(find "$f" -mtime +"$RETENTION_DAYS" -print)" ]; then
    rm -f "$f" "$f.sha256"
    log "pruned ${all[$i]}"
  fi
done
