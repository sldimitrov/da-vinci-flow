#!/usr/bin/env bash
# Smoke test through Caddy, the way a browser reaches the app (spec 16 §17).
# Checks the HTTPS certificate against Caddy's own root certificate.
# Run by deploy.sh and rollback.sh; safe to run alone.

source "$(dirname "$0")/lib.sh"

site="$(env_value SITE_ADDRESS)"; site="${site:-localhost}"
port="$(env_value CADDY_HTTPS_PORT)"; port="${port:-443}"
bind="$(env_value CADDY_BIND_ADDRESS)"; bind="${bind:-127.0.0.1}"
[ "$bind" != "0.0.0.0" ] || bind=127.0.0.1
base="https://${site}:${port}"

ca="$(mktemp)"; trap 'rm -f "$ca"' EXIT
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt "$ca" >/dev/null 2>&1 \
  || die "could not read Caddy's root certificate (is caddy running?)"

failed=0
expect() { # expect <status> <path> [<text the body must contain>]
  local body status
  body="$(mktemp)"
  status="$(curl -sS -o "$body" -w '%{http_code}' --max-time 10 --cacert "$ca" \
    --resolve "${site}:${port}:${bind}" "${base}$2" || true)"
  if [ "$status" = "$1" ] && { [ -z "${3:-}" ] || grep -q "$3" "$body"; }; then
    log "ok: $2 -> $status"
  else
    log "FAIL: $2 -> ${status:-no answer} (expected $1${3:+ containing \"$3\"})"
    failed=1
  fi
  rm -f "$body"
}

# Retry the first check briefly: Caddy may still be getting its certificate.
for _ in 1 2 3 4 5 6 7 8 9 10; do
  curl -s -o /dev/null --max-time 5 --cacert "$ca" --resolve "${site}:${port}:${bind}" \
    "${base}/api/v1/health/live" && break
  sleep 2
done

expect 200 /api/v1/health/ready '"status": *"ok"'
expect 401 /api/v1/auth/me          # API reachable, sign-in enforced
expect 200 /                        # Next.js renders

# The admin is routed through Caddy; Django serves it only when DJANGO_ADMIN_ENABLED is on (ADR-0005).
admin_on="$(docker compose exec -T api python manage.py shell -c \
  'from django.conf import settings; print(settings.ADMIN_ENABLED)' 2>/dev/null | tail -n 1 || true)"
if [ "$admin_on" = "True" ]; then
  expect 302 /admin/                # redirects to the admin sign-in page
else
  expect 404 /admin/
fi

[ "$failed" = 0 ] || die "smoke test failed"
log "smoke test passed for $base"
