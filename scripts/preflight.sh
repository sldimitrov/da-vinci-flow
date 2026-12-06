#!/usr/bin/env bash
# Checks before a deploy (spec 16 §17): configuration, secrets file, exposure,
# disk space. Stops at the first problem. Run by deploy.sh; safe to run alone.

source "$(dirname "$0")/lib.sh"

ok() { log "ok: $*"; }

command -v docker >/dev/null || die "docker is not installed"
docker compose version >/dev/null 2>&1 || die "the docker compose plugin is missing"
docker info >/dev/null 2>&1 \
  || die "cannot use Docker as user '$(id -un)': add it to the docker group (sudo usermod -aG docker $(id -un)), then log out and back in"
ok "docker $(docker version --format '{{.Server.Version}}'), $(docker compose version --short)"

[ -f .env ] || die "root .env missing: cp .env.example .env and edit it"
compose_file="$(env_value COMPOSE_FILE)"
[[ "$compose_file" == *compose.production.yaml* ]] \
  || die "root .env must set COMPOSE_FILE=compose.yaml:compose.production.yaml (found: '${compose_file}')"
ok "production overlay selected"

app_env="$(env_value APP_ENV_FILE)"; app_env="${app_env:-backend/.env}"
[ -f "$app_env" ] || die "application env file missing: $app_env (cp backend/.env.example and fill it in)"
perms="$(stat -c %a "$app_env")"
[[ "$perms" == *00 ]] || die "$app_env is readable by others (mode $perms): chmod 600 $app_env"
debug="$(sed -n 's/^[[:space:]]*DJANGO_DEBUG=//p' "$app_env" | tail -n 1 | tr '[:upper:]' '[:lower:]')"
case "$debug" in
  false|0|no|off) ok "$app_env: mode $perms, DJANGO_DEBUG=$debug" ;;
  *) die "$app_env: DJANGO_DEBUG must be False on the server (found: '${debug:-unset}')" ;;
esac

docker compose config --quiet || die "docker compose config failed (missing variable?)"
bind="$(env_value CADDY_BIND_ADDRESS)"; bind="${bind:-127.0.0.1}"
[ "$bind" != "0.0.0.0" ] || log "WARNING: CADDY_BIND_ADDRESS=0.0.0.0 publishes HTTPS on every interface; make sure a firewall restricts it (spec 16 §4)"
log "published ports:"
docker compose config | grep -E '^\s+(host_ip|published):' | paste - - | sed 's/^/    /'
ok "compose configuration renders"

mkdir -p "$BACKUP_DIR" "$STATE_DIR"
free_gb="$(df --output=avail -BG "$BACKUP_DIR" | tail -n 1 | tr -dc '0-9')"
[ "$free_gb" -ge 2 ] || die "only ${free_gb} GB free in $BACKUP_DIR (need at least 2)"
ok "${free_gb} GB free in $BACKUP_DIR"
