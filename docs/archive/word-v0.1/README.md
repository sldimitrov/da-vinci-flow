# Word originals (v0.1), frozen

These are the original Word documents the project started from. They are kept
for reference only.

**Do not edit these files and do not use them as the current specification.**
The maintained versions are the Markdown files:

| Word original | Maintained version |
|---|---|
| `01_…` – `19_…_v0.1.docx` | `docs/specs/01_…` – `docs/specs/19_….md` |
| `korigiran_cheklist_kurs_EOOD.docx` | `docs/reference/course-checklist.md` |

## How the Markdown differs

The Markdown specifications were converted from these files and then updated
for [ADR-0001](../../adr/0001-django-backend-stack.md): Django + Django REST
Framework replaced FastAPI + SQLAlchemy + Alembic, and Django's built-in auth
replaced the custom `user_credentials` / `user_sessions` tables. The Word files
still describe FastAPI.

Before these files were archived, every paragraph and table cell was compared
against the Markdown. All text is present in the Markdown except the passages
deliberately rewritten for ADR-0001.
