# ADR-0005 — Django admin on the server, through an SSH tunnel only

**Status:** Proposed
**Date:** 2026-11-25
**Deviates from:** [ADR-0001](0001-django-backend-stack.md) decision 9, spec 09 (Django admin is not
routed in staging/production).

---

## 1. Context

The first shared installation runs on a university server and holds real data, so it is production
(`DJANGO_DEBUG=False`). Testers work from different cities; the developer works remotely. Until user
management and the data-correction workflows exist in the application, the developer needs a way to
inspect and repair data on that server. Until now the admin was tied to `DEBUG`, so it could not be
switched on there.

## 2. Decision

- New setting `DJANGO_ADMIN_ENABLED` (default: the value of `DJANGO_DEBUG`, so nothing changes where it
  is not set). When on, `/admin/` is routed. Only ACTIVE users with the `USER_ADMIN` permission (the
ADMIN role) can sign in (`core.User.is_staff`); everyone else is refused, also in local development.
- On the server the reverse proxy **never** routes `/admin` or `/static/admin`. Django's port is
  published on the server's `127.0.0.1` only, so the admin is reachable only through an SSH tunnel by
  people who already have SSH access to the server.
- Before any data fix through the admin or `manage.py shell`, take a database backup.
- The admin remains forbidden for routine business changes: it bypasses service commands, audit events
  and idempotency. Fixes made there leave only Django's admin log (`django_admin_log`), not an
  `audit_events` record.

## 3. Consequences

- Spec 09 and ADR-0001 §9 keep their rule for any installation that does not set the flag.
- Revisit once user management and correction workflows exist: then the flag should be switched off on
  the server.
