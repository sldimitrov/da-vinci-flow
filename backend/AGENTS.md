# backend/AGENTS.md

Rules for Django backend code. They add to the root `AGENTS.md` and ADR-0001; they never weaken them.

The style follows the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide). Our adoption, reasons and deviations are in `docs/guides/django-styleguide.md`. Read it before adding a new app, API or service.

## Layers

| Put it in | When |
|---|---|
| `<app>/domain/` | Pure rule or calculation. No ORM, no request, no settings lookups beyond what is passed in. |
| `<app>/services/` | Anything that writes: validation that needs the DB, `transaction.atomic`, `select_for_update`, audit, `DomainError`. |
| `<app>/selectors/` | Anything that reads: company-scoped querysets, filters, `select_related`/`prefetch_related`, read models. |
| `<app>/api/` | HTTP only: permissions, input parsing, calling one service/selector, output serialization. |
| `<app>/models/` | Fields, `Meta.constraints` with explicit names, simple properties on the model's own fields. |

Never put business logic in views, serializers, `Model.save()`, managers, signals or the admin.

## New code must

- **Services and selectors:** functions named `<entity>_<action>` (`enrollment_activate`, `course_list`), keyword-only arguments after `*`, full type hints, return model instances or dataclasses.
- **APIs:** one `APIView` per operation, named `<Entity><Action>Api`, with nested `InputSerializer` / `OutputSerializer` / `FilterSerializer` (plain `Serializer`, explicit fields). Reuse serializers as little as possible. Complex payloads (`allowed_actions`, blockers, balances) come from a `<entity>_<view>_serialize` function, not from the view body.
- **URLs:** one path per API, grouped as `<entity>_patterns`; paths exactly as in spec 08. When operations share a path, route them with `shared.api.routing.method_router(get=..., post=...)`.
- **OpenAPI names:** every nested serializer gets `class Meta: ref_name = '<Entity><Purpose>'` (e.g. `TrainerDetail`), or drf-spectacular reports a collision.
- **Updates:** use `shared.services.model_update` for plain field changes; the service adds audit and `lock_version`.
- **Errors:** raise `DomainError(code, message, details=..., http_status=...)`. The shared handler renders the spec 06 envelope. Do not invent other error shapes.
- **Lists:** use the shared `StandardPagination` envelope (spec 08), not `LimitOffsetPagination`.
- **Tests:** test services hardest (they hit the DB); API tests cover status codes, permissions and response shape only. New test files go under `tests/<layer>/test_<thing>.py` with classes named `<Thing>Tests`. Build data with the factory/helper functions in `tests/helpers.py` (factory_boy is not installed yet).
- **Background jobs** (spec 14, no Celery): a handler loads data and calls a service; no business logic in the handler.

## Keep (project rules that override the styleguide)

- `domain/` stays: legal and financial rules are pure and deterministic (spec 11).
- Status fields change only in service commands inside `transaction.atomic()`, with an `AuditEvent` written in the same transaction (ADR-0001 §5).
- `select_for_update()` for state transitions; with an outer `select_related`, lock only the main row: `select_for_update(of=('self',))`.
- Money is `Decimal` / `DecimalField(max_digits=18, decimal_places=2)`.
- Every constraint/index has an explicit `name=` (Django limits index names to 30 characters).

## Reference

`backend/trainers/` is the reference app for this style. Copy its shape.

## Existing code

Older modules still use verb-first names (`create_course`), multi-operation views (`CourseListCreateView`) and shared `api/serializers.py`. Do **not** rename or restructure them as part of a feature. Follow the guide for the code you add, and leave alignment to dedicated refactor PRs that the user asks for.

## Checks

Run from `backend/` (see the root `README.md`):

| Check | Command |
|---|---|
| System check | `python manage.py check` |
| Missing migrations | `python manage.py makemigrations --check --dry-run` |
| Tests | `python manage.py test` |
| OpenAPI up to date | `python manage.py spectacular --file openapi/schema.yaml --validate --fail-on-warn` |

After changing an API, regenerate the OpenAPI file and the frontend types (`npm run api:generate` in `frontend/`).
