# ADR-0005 — Django admin on the server, reachable over the VPN

**Status:** Proposed
**Date:** 2026-11-25 (amended 2026-12-06: routed through Caddy instead of SSH tunnel only; 2026-12-22: audited
edits of master data)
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
- **Amended 2026-12-06:** Caddy routes `/admin` and `/static/*` to Django, so the admin is at
  `https://<SITE_ADDRESS>/admin/` for anyone who can reach the site, i.e. everyone on the VPN. The
  SSH tunnel to `127.0.0.1:8000` still works. The original rule (proxy never routes the admin; SSH
  tunnel only) was relaxed by the developer's decision to make testing and debugging faster.
- Accepted risks of the amendment: every VPN user (including testers) can load the admin sign-in page;
  the admin sign-in has **no lockout** (unlike `/api/v1/auth/login`), so ADMIN-role users need strong
  passwords; only ADMIN-role users can sign in.
- Before any data fix through the admin or `manage.py shell`, take a database backup.
- **Amended 2026-12-22:** the admin may be used to **correct mistakes in master data**: company, users,
  courses, participants, payers, enrollments, trainers and assignments (developer's decision, because
  the application has no edit screens for most of them). Every add and edit there writes an
  `audit_events` record in the same transaction, with the changed field names and `via: django_admin`;
  values are recorded only for fields that are not personal data.
- Still never editable in the admin: statuses, codes, enrollment prices, payment plans and payments,
  declarations, acceptances, fee calculations, contracts, payment and D1/D6 marks, audit events. An
  assignment's period and fee share lock once its fee is approved. These change only through the
  application (AGENTS.md rule 4).
- Moving a course's dates in the admin also moves its DRAFT assignments that start or end with the course
  (unless they already have a declaration). A change that would leave an assignment outside the course is
  refused.
- `manage.py shell` and SQL still bypass commands and audit: last resort only.

## 3. Consequences

- Spec 09 and ADR-0001 §9 keep their rule for any installation that does not set the flag.
- Revisit once user management and correction workflows exist: then the flag should be switched off on
  the server. To go back to SSH-only before that, restore the `respond 404` block for `/admin` and
  `/static/*` in `infra/caddy/Caddyfile`.
