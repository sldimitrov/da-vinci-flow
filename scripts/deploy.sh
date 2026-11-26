#!/usr/bin/env bash
# shellcheck disable=SC2016  # single-quoted $VARS expand inside the db container
# Deploy the checked-out Git commit (spec 16 §14, §17). Run on the server from
# a clean checkout, after `git pull`:
#
#   scripts/deploy.sh
#
# Steps: preflight → build images tagged with the commit → back up the
# database (if it has data) → migrate with the NEW image → switch the running
# containers to it → smoke test → record the release in STATE_DIR/deployments.log.
#
# If the migration fails, the running version is left as it was; nothing is
# restarted against a half-migrated database (spec 16 §14). See the guide §8.

source "$(dirname "$0")/lib.sh"

scripts/preflight.sh

if [ -n "$(git status --porcelain)" ] && [ "${DEPLOY_ALLOW_DIRTY:-}" != "yes" ]; then
  git status --short
  die "the checkout has local changes; a deploy must match a commit (DEPLOY_ALLOW_DIRTY=yes to override)"
fi
sha="$(git rev-parse HEAD)"
tag="${sha:0:12}"
log "deploying $(git log -1 --format='%h %s' HEAD)"

log "building images da-vinci-flow-{api,web}:$tag"
docker compose pull --quiet db caddy
APP_IMAGE_TAG="$tag" GIT_SHA="$sha" \
  BUILD_TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)" docker compose build api web

log "starting the database"
docker compose up -d --wait db

has_data="$(db_sh 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT to_regclass('"'"'app.django_migrations'"'"') IS NOT NULL"')"
if [ "$has_data" = "t" ]; then
  scripts/backup_db.sh
else
  log "empty database (first deploy): no backup needed"
fi

log "applying migrations with the new image"
if ! APP_IMAGE_TAG="$tag" docker compose run --rm --no-deps api python manage.py migrate --noinput; then
  die "migration failed. The previous version is still running. Do not retry blindly: read the error, then fix forward or restore the backup made above (guide §7)."
fi

log "switching to $tag"
for image in da-vinci-flow-api da-vinci-flow-web; do
  docker tag "$image:$tag" "$image:current"
done
docker compose up -d --no-build --wait --remove-orphans

scripts/smoke.sh

mkdir -p "$STATE_DIR"
printf '%s deploy %s by %s api=%s web=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$sha" "$(operator)" \
  "$(docker image inspect --format '{{.Id}}' da-vinci-flow-api:current)" \
  "$(docker image inspect --format '{{.Id}}' da-vinci-flow-web:current)" >> "$STATE_DIR/deployments.log"
log "deployed $tag (recorded in $STATE_DIR/deployments.log)"
