# Backend code style: HackSoft Django Styleguide

**Reference:** [HackSoftware/Django-Styleguide](https://github.com/HackSoftware/Django-Styleguide) (README on `master`, read 2026-10-11).

This guide says **which parts of the styleguide we follow, how they map onto this project, and where we deliberately differ**. It is not a copy of the styleguide: read the original section linked in each heading for the reasoning and full examples.

## Status and scope

- Applies to **new and changed backend code** from now on.
- **No big rewrite.** Existing code is brought in line gradually (see [Migrating existing code](#migrating-existing-code)).
- The specifications in `docs/specs/` and the rules in [ADR-0001 §5](../adr/0001-django-backend-stack.md) still win. This guide decides *how the code is written*; it never changes *what the system does* (API contract, error envelope, audit, transactions, constraints).
- Agents read the short version in [`backend/AGENTS.md`](../../backend/AGENTS.md).

## The core idea

> Business logic lives in **services** (writes) and **selectors** (reads). It does not live in APIs, serializers, model `save()`, custom managers or signals.

| Layer | Holds | Must not hold |
|---|---|---|
| Model | Fields, constraints, simple `@property` / methods on its own fields | Workflow, cross-model logic, audit |
| `domain/` *(our addition)* | Pure rules: state machines, calculations, validation without the DB | DB access, Django request objects |
| Service | One business command: validation, `transaction.atomic`, locking, writes, audit | HTTP concerns, response formatting |
| Selector | One read: filtered/annotated querysets, read models | Writes |
| API | Parse input → call one service/selector → serialize output | Business rules, queries beyond fetching the object |

The payoff: one place to look for each rule, services you can call from APIs, commands, jobs and tests alike, and code you can find with `grep`.

---

## What we adopt

### 1. Services ([styleguide: Services](https://github.com/HackSoftware/Django-Styleguide#services))

- Plain functions. **Keyword-only arguments** (`*`), **type-annotated**, return the model instance (or a result dataclass).
- Named **`<entity>_<action>`**: `course_create`, `course_status_change`, `enrollment_activate`, `enrollment_payments_confirm`.
  *Why:* every operation on an entity sorts together and is greppable (`grep "def enrollment_"`).
- A service owns the transaction (`@transaction.atomic`), locks (`select_for_update`), the `AuditEvent`, and raises `DomainError` for business-rule violations.
- Use a class only for a multi-step flow that shares state (the styleguide's class-based service).
- **Module layout:** `<app>/services/<subdomain>.py` (we already use packages, which the styleguide recommends once `services.py` grows).

```python
@transaction.atomic
def enrollment_activate(*, user: User, enrollment_id: UUID) -> Enrollment:
    enrollment = _enrollment_lock(user=user, enrollment_id=enrollment_id)
    blockers = activation_blockers(...)          # pure rule from domain/
    if blockers:
        raise DomainError('ENROLLMENT_NOT_READY', '...', details={'blockers': blockers})
    ...
    record_audit(actor=user, action='ENROLLMENT_ACTIVATED', resource=enrollment, ...)
    return enrollment
```

### 2. Selectors ([styleguide: Selectors](https://github.com/HackSoftware/Django-Styleguide#selectors))

- Same rules as services, but read-only. Named **`<entity>_<action>`**: `course_list`, `course_get`, `enrollment_payments_get`.
- Selectors always take the `user` (or `company`) so **company scoping happens here**, never in the API.
- Filtering lives in the selector, behind a `filters` argument. `django-filter` `FilterSet` is the styleguide's tool; we adopt it only when a list grows beyond a few simple filters (it is a new dependency).
- Query optimization (`select_related`, `prefetch_related`, annotations) belongs in the selector, so APIs never trigger N+1 queries.

### 3. APIs and serializers ([styleguide: APIs & Serializers](https://github.com/HackSoftware/Django-Styleguide#apis--serializers))

- **One API class per operation**, inheriting `APIView`. A list and a create on the same URL are two classes routed by method (see [URLs](#4-urls)).
- Named **`<Entity><Action>Api`**: `CourseListApi`, `CourseCreateApi`, `CourseDetailApi`, `EnrollmentActivateApi`, `EnrollmentPaymentsConfirmApi`.
- Each API declares its own nested **`InputSerializer`** and **`OutputSerializer`** (and `FilterSerializer` for lists). Plain `serializers.Serializer`, explicit fields.
- **Reuse serializers as little as possible.** Duplicating five fields is cheaper than a shared serializer that every endpoint bends. Shared *nested* shapes use `inline_serializer` or one small module-level serializer when it is truly the same contract (e.g. a money or user reference).
- The API does: permission class → `InputSerializer(data=...).is_valid(raise_exception=True)` → call the service with `**serializer.validated_data` → `OutputSerializer(result).data`.
- drf-spectacular annotations (`@extend_schema`) stay on the API class; the OpenAPI file is part of the contract.

```python
class EnrollmentPaymentsConfirmApi(APIView):
    permission_classes = [Requires(Perm.PAYMENT_ALLOCATE)]

    class InputSerializer(serializers.Serializer):
        installments = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1)
        received_on = serializers.DateField(required=False)

    @extend_schema(request=InputSerializer, responses={201: EnrollmentDetailOutput})
    def post(self, request, enrollment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enrollment = enrollment_payments_confirm(
            user=request.user, enrollment_id=enrollment_id,
            sequence_numbers=serializer.validated_data['installments'],
            received_on=serializer.validated_data.get('received_on'),
        )
        return Response(enrollment_detail_serialize(enrollment, user=request.user), status=201)
```

- **Complex output** (workspace payloads with `allowed_actions`, blockers, derived balances) is built by a **serialize function** (`enrollment_detail_serialize`), as in the styleguide's *Advanced serialization*. It lives in the app's `api/` package, not in the view.

### 4. URLs ([styleguide: Urls](https://github.com/HackSoftware/Django-Styleguide#urls))

- One URL per API, named after the action. Group by entity in `<entity>_patterns` lists, so the URL tree reads like the API catalog in spec 08.
- Paths stay exactly as in spec 08 (`/api/v1/...`, no trailing slash, no undocumented aliases).
- **Where we differ:** the styleguide gives every API its own URL (`/trainers/create/`); spec 08 uses REST paths where several operations share one URL. `shared.api.routing.method_router` keeps one class per operation and dispatches by HTTP method:

  ```python
  trainer_patterns = [
      path('trainers', method_router(get=TrainerListApi, post=TrainerCreateApi), name='trainers'),
      path('trainers/<uuid:trainer_id>', method_router(get=TrainerDetailApi, patch=TrainerUpdateApi),
           name='trainer-detail'),
  ]
  ```

- Nested serializers are all called `InputSerializer`/`OutputSerializer`, so give each one a unique OpenAPI component name with `class Meta: ref_name = 'TrainerDetail'`; otherwise drf-spectacular reports a name collision.

### 5. Models ([styleguide: Models](https://github.com/HackSoftware/Django-Styleguide#models))

- Models describe data. Constraints go in `Meta.constraints` with explicit names (already ADR-0001 §5.7).
- `@property` only for simple values derived from the model's **own** fields. Anything that spans relations or can cause N+1 is a selector.
- `clean()` for simple multi-field validation; services call `full_clean()` before `save()` when a model defines `clean()`.
- Model tests only cover `clean`, properties and methods, ideally without the database.

### 6. Tests ([styleguide: Testing](https://github.com/HackSoftware/Django-Styleguide#testing))

- Split by layer and mirror the code:

  ```text
  <app>/tests/
    factories.py
    domain/     test_installments.py
    services/   test_enrollment_activate.py
    selectors/  test_enrollment_payments_get.py
    apis/       test_enrollment_payments_confirm_api.py
  ```

- File `test_<thing_under_test>.py`, class `<ThingPascalCase>Tests`.
- **Services are tested hardest** (they hold the logic) and hit the database. API tests cover the HTTP contract: status codes, permissions, error envelope, response shape. Do not re-test business rules through the API.
- Test data comes from **factories** (styleguide recommends `factory_boy`). Until it is added, the existing `tests/helpers.py` functions play that role; new helpers go there, named like factories.

### 7. Shared helpers ([styleguide: Cookbook](https://github.com/HackSoftware/Django-Styleguide#cookbook))

- `model_update(instance=..., fields=[...], data=...)` for generic field updates in `shared/services/`, so update services only add their side effects (audit, `lock_version`). Introduce it with the first update service that needs it, with its tests.

---

## Where we deliberately differ

| Styleguide | This project | Why |
|---|---|---|
| Logic in services/selectors only | Also **`domain/`**: pure functions for state machines and calculations | Legal and financial rules must be deterministic and testable without a DB (spec 11, ADR-0001 §4). Services call `domain/`; `domain/` never imports models or the ORM. |
| `ApplicationError` → `{"message", "extra"}` | **`DomainError(code, message, details, http_status)`** → spec 06 envelope `{"error": {code, message, details, field_errors, request_id}}` | The error contract is fixed by spec 06 and consumed by the frontend. Same idea (one app exception + one handler), different shape. |
| `LimitOffsetPagination` + `get_paginated_response` | **`StandardPagination`** → `{items, page, page_size, total, has_next}` | Fixed by spec 08. A `get_paginated_response`-style helper is welcome, with our envelope. |
| Celery `tasks.py` | **PostgreSQL job queue/outbox** (spec 14), no Celery | No new infrastructure (root `AGENTS.md`). The rule carries over: a job handler is an interface that loads data and **calls a service**; no business logic in the handler. |
| `config/django/*` + `config/settings/*`, `django-environ` | Single `davinciflow/settings.py` with `env()` | Small project; split when settings grow. Prefix rule (`DJANGO_` for Django settings) still applies to new variables. |
| `BaseModel` with `created_at`/`updated_at` | Columns per spec 07 (`created_at`, `created_by`, `updated_at`, `updated_by`, `lock_version` where specified) | Spec 07 defines the columns per table. An abstract base model may be added later if it matches spec 07. |
| Services may update freely | **Status fields change only through service commands**, with audit, inside `transaction.atomic` | ADR-0001 §5: financial traceability and audit. |
| Cookiecutter, mypy optional | Not adopted now | Type hints are required on services/selectors; running mypy in CI is a separate decision. |

## Naming cheat sheet

| Thing | Pattern | Example |
|---|---|---|
| Service | `<entity>_<action>` | `enrollment_payments_confirm`, `payment_allocation_reverse` |
| Selector | `<entity>_<action>` | `enrollment_list`, `enrollment_get`, `enrollment_payments_get` |
| Private helper | leading underscore | `_enrollment_lock` |
| Pure domain rule | describes the rule | `activation_blockers`, `payment_state` |
| API class | `<Entity><Action>Api` | `EnrollmentCloseApi` |
| Serialize function | `<entity>_<view>_serialize` | `enrollment_detail_serialize` |
| URL name | `<entity>-<action>` | `enrollment-close` |
| Test file | `test_<thing>.py` | `test_enrollment_close.py` |
| Test class | `<Thing>Tests` | `EnrollmentCloseTests` |

## Reference app

`backend/trainers/` is the first app written to this guide: services, selectors, one API per operation with nested serializers, `method_router` URLs, `model_update`, and tests split into `tests/services`, `tests/selectors` and `tests/apis`. Copy its shape for new apps.

## Migrating existing code

Code written before this guide uses verb-first names (`create_course`, `list_courses`), views that handle several operations (`CourseListCreateView`), shared `api/serializers.py` modules and large test files. That is expected.

1. **New code follows this guide**, even inside an older module.
2. **Do not mix renames into feature PRs.** Alignment happens in dedicated, behavior-free PRs, one app at a time; the test suite and the OpenAPI file must be unchanged (apart from operation IDs, if any) after them.
3. Suggested order when there is time: `courses` (smallest, becomes the reference app) → `participants` → `core` / `audit`.
4. Keep this guide's [deviations](#where-we-deliberately-differ) table current when a new difference is agreed.
