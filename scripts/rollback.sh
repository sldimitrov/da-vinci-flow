#!/usr/bin/env bash
# Go back to an earlier deployed version (spec 16 §18):
#
#   scripts/rollback.sh                 list the versions you can go back to
#   scripts/rollback.sh <tag>           switch api and web to that version
#
# Only switches the application images; the database stays as it is and NO
# migrations are reversed. That is safe only if the newer release's migrations
# work with the older code. If not, restore the backup taken before the
# deploy instead (scripts/restore_db.sh), then roll back. See the guide §8.

source "$(dirname "$0")/lib.sh"

tag="${1:-}"
if [ -z "$tag" ]; then
  echo "Versions available (newest first); the deploy log is $STATE_DIR/deployments.log:"
  docker image ls da-vinci-flow-api --format '  {{.Tag}}\t{{.CreatedSince}}' | grep -v -E '^\s+(current|local)\s'
  exit 0
fi

for image in da-vinci-flow-api da-vinci-flow-web; do
  docker image inspect "$image:$tag" >/dev/null 2>&1 || die "no image $image:$tag on this server"
done

cat <<EOF
This switches api and web to version $tag. The database is NOT changed.
Continue only if the current release added no migrations that $tag can't work with.
EOF
if [ "${ROLLBACK_CONFIRM:-}" != "yes" ]; then
  read -r -p 'Type "rollback" to continue: ' answer
  [ "$answer" = "rollback" ] || die "cancelled"
fi

for image in da-vinci-flow-api da-vinci-flow-web; do
  docker tag "$image:$tag" "$image:current"
done
docker compose up -d --no-build --wait api web
scripts/smoke.sh

printf '%s rollback %s by %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$tag" "$(operator)" >> "$STATE_DIR/deployments.log"
log "rolled back to $tag"
