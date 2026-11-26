# Contributing

How we work on Da Vinci Flow. This is a starting point. If something here
slows you down or doesn't fit, raise it with the team and we'll change it.

Setup instructions are in the [README](README.md).

---

## Workflow at a glance

1. Pick a card from **Ready** on the board and assign it to yourself.
2. Create a short-lived branch from an up-to-date `main`.
3. Make small, focused commits.
4. Open a pull request early (as a draft if it isn't finished).
5. Get at least one approving review and a green CI run.
6. **Merge** into `main`, delete the branch, and move the card.

`main` is protected: no direct pushes and no force pushes.

## Branches

We use trunk-based development: branches live for days, not weeks.

```
<type>/<card-id>-<short-description>
```

| Type        | Use for                                   | Example                          |
|-------------|-------------------------------------------|----------------------------------|
| `feature/`  | new functionality                         | `feature/DVF-12-course-model`    |
| `fix/`      | bug fixes                                 | `fix/DVF-31-fee-rounding`        |
| `docs/`     | documentation only                        | `docs/DVF-5-readme-setup`        |
| `chore/`    | tooling, dependencies, CI, config         | `chore/DVF-8-github-actions`     |
| `refactor/` | code changes with no behavior change      | `refactor/DVF-40-split-services` |

Keep your branch current by rebasing onto `main`:

```bash
git fetch origin
git rebase origin/main
```

## Commits

- Write the subject in the imperative mood, under ~72 characters:
  *"Add Course model"*, not *"added course model"* or *"changes"*.
- Keep each commit to one logical change.
- Use the body (see `.gitmessage`) to explain **why**, when it isn't obvious.
- Never commit secrets, `.env` files, real personal data or database dumps.

## Continuous integration

Every pull request and every push to `main` runs
[`.github/workflows/ci.yml`](.github/workflows/ci.yml):

| Job      | Checks                                                                 |
|----------|------------------------------------------------------------------------|
| Backend  | `manage.py check`, missing-migrations check, `migrate`, `manage.py test` against PostgreSQL, the OpenAPI schema is valid and up to date, then a smoke test that starts the server and calls `/api/v1/health/live` and `/api/v1/health/ready` |
| Frontend | `npm ci`, `npm run lint`, generated API types are up to date, `npm run build` (includes the TypeScript check) |
| Compose  | `docker compose config --quiet` validates `compose.yaml` and `infra/docker/*.yaml` |

A PR can't be merged while CI is red. Run the same commands locally before
pushing (see [Common commands](README.md#common-commands)).

## Pull requests

Fill in the [PR template](.github/pull_request_template.md). In particular:

- **Link the card** and the **specification sections** the change implements
  (for example: `docs/.../03_PROCESS_B_TRAINERS.md §4.2`).
- Describe **how to test** it so QA and reviewers can follow the steps.
- Keep PRs small. Around 400 changed lines is a good upper limit. Split
  larger work into several PRs.
- Add screenshots for UI changes.

### Review rules

- At least **one approval** is required before merging.
- Changes to **database models or migrations**, **permissions/security**, or
  **legal and financial calculations** also need a review from more senior
  developer.
- The author resolves review comments. The reviewer resolves the thread.
- Aim to review within one working day. If a PR is blocked, say so on the card.

## Specifications are the contract

The specifications in [`docs/`](docs/) define the intended behavior.

- **Don't invent business rules.** If a legal or financial rule is missing,
  unclear, or two specs disagree, stop and move the card to
  **Needs clarification** with a specific question. Rules are confirmed by the
  accountant, not guessed in code.
- Decisions that change the baseline architecture are recorded as an ADR in
  `docs/.../adr/`.

## Personal data

This system handles personal IDs (EGN), tax and social-security data, and bank
details.

- **Never** use real personal data in development, tests, fixtures, screenshots
  or bug reports. Use made-up or anonymized data.
- Never log personal data or secrets.
- If real data ever ends up in the repository, tell the team immediately. It
  has to be removed from the git history, not only from the latest commit.

## Using AI assistants

AI tools (Claude, Codex, Copilot and similar) are welcome. You are responsible
for everything you commit.

- Give the AI one bounded task with the exact spec references.
- Review the **diff**, not the AI's summary of it.
- Business logic must come with tests in the same PR.
- Legal-rule fixtures, security changes and migrations always get a human
  review.

---

## Board workflow

| Column                  | Meaning                                                          |
|-------------------------|------------------------------------------------------------------|
| **Backlog**             | Ideas and future work, not yet refined                           |
| **Needs clarification** | Blocked on a business or legal question                          |
| **Ready**               | Meets the Definition of Ready, and anyone can pick it up         |
| **In progress**         | Someone is working on it (limit: 2 cards per person)             |
| **In review**           | PR is open and waiting for review                                |
| **QA**                  | Merged or deployed for testing, and QA is verifying it           |
| **Done**                | Meets the Definition of Done                                     |

### Definition of Ready

A card can move to **Ready** when:

- [ ] It has a clear goal, written as a user story or task
- [ ] It links to the relevant specification sections
- [ ] Acceptance criteria are written so QA can test them
      (Given / When / Then)
- [ ] Inputs, outputs, permissions and expected errors are known
- [ ] Financial or legal rules are confirmed by the accountant, when relevant
- [ ] It fits in a few days of work. If it doesn't, split it

### Definition of Done

A card can move to **Done** when:

- [ ] The code is merged into `main` through a reviewed PR with green CI
- [ ] Tests cover the new behavior
- [ ] Migrations are included and reviewed, when models changed
- [ ] No personal data or secrets appear in code, logs or error messages
- [ ] Docs, the README or the specs are updated if behavior or setup changed
- [ ] QA has verified the acceptance criteria

## Reporting bugs

Create a card with the **Bug** label that includes:

1. **Steps to reproduce**: numbered and exact
2. **Expected result**
3. **Actual result**: include screenshots and error messages
4. **Environment**: branch or commit, browser, OS
5. **Severity**: blocker / major / minor / cosmetic

Use made-up data only (see [Personal data](#personal-data)).
