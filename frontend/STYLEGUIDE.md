# Frontend Styleguide

How we write the frontend code. It is a starting point and an evolving document: best practices for
organising files and writing components. If something here doesn't fit, raise it with the team or
change it in a pull request.

Each rule says **why** in a short line. If the reason no longer holds, the rule should go.

---

## Golden rules

1. **The backend owns business logic.** The frontend never calculates taxes, fees, balances, overdue
   amounts, deadlines or what a user may do. It shows what the API returns
   (`allowed_actions`, `blockers`, `paid`, `outstanding` …).
   *Why: one place for the rules, so the screen and the documents can never disagree (root `AGENTS.md`).*
2. **All data goes through the generated API client and TanStack Query** (`api.useQuery`, `api.useMutation`).
   *Why: typed requests and responses from the OpenAPI schema, one cache, consistent loading and errors.*
3. **API types come from `lib/api-client/schema.d.ts`; never hand-write them.**
   Run `npm run api:generate` after a backend API change.
   *Why: a hand-written `interface Course` drifts from the real API silently; the generated one fails the build.*
4. **Show only what the user can do.** Buttons come from `allowed_actions`, never from checking a
   status in TypeScript.
   *Why: permissions and state rules live on the server (spec 12 §2.1).*
5. **UI text is Bulgarian; code, comments and names are English.**

---

## Overall structure

| Folder | Use for | Example |
|---|---|---|
| `app/` | **Routes only**: one thin `page.tsx` per URL, with metadata | `app/(app)/trainers/[id]/page.tsx` |
| `features/<domain>/` | Everything of one business area: its screens, tables, forms, status labels | `features/trainers/TrainerDetail.tsx`, `features/trainers/status.ts` |
| `components/` | Reusable building blocks with **no** business knowledge | `components/forms/Field.tsx`, `components/feedback/Loading.tsx`, `components/shell/` |
| `lib/` | Infrastructure: API client, auth, query client, formatting, navigation | `lib/api-client/`, `lib/formatting.ts` |
| `public/` | Static files | `public/brand/logo.png` |

**Where does a new file go?**
- It knows about trainers, courses, enrollments … → `features/<domain>/`.
- It is used by two features and knows nothing about the business → `components/`.
- It is not a component (helpers, hooks for infrastructure) → `lib/`.
- A feature component needed by another feature (e.g. `AssignmentTable` on the course page) is imported
  from that feature; don't copy it.

**Route files stay thin.** A page only sets metadata and renders a feature component:

```tsx
// app/(app)/trainers/[id]/page.tsx
export const metadata: Metadata = { title: "Обучител" };

export default async function TrainerPage(props: PageProps<"/trainers/[id]">) {
  const { id } = await props.params;
  return <TrainerDetail trainerId={id} />;
}
```

*Why: routes are about URLs; features are about the business. Keeping them apart lets a screen move or
be reused (e.g. `EnrollmentTable` on both the course and the participant page).*

---

## Components

- **One main component per file, named like the file** (`TrainerDetail.tsx` exports `TrainerDetail`).
  Small helpers used only by it stay in the same file, unexported. Closely related exports are fine
  (`TrainerForm` + `toTrainerBody`).
  *Why: you find a component by its name; tiny one-use helpers don't deserve their own file.*
- **Guards first, then one main return.** Handle loading and errors with early returns, then render
  the real screen once:

  ```tsx
  if (isPending) return <Loading page />;
  if (error || !trainer) return <p className="text-danger" role="alert">Обучителят не можа да се зареди.</p>;

  return (/* the screen */);
  ```

  *Why: the happy path isn't nested inside conditions, and TypeScript knows `trainer` is defined below.*
- **Type props inline or as a `type`** next to the component. No `React.FC`.
- **`"use client"` only where needed** (hooks, events). Route files with `metadata` stay server components.
- **`useSearchParams()` needs a `<Suspense>`** around the component in its page.
  *Why: Next.js renders the page without the query string first; without Suspense the build fails.*
- **Reset a form from new server data with `key`**, not with effects:
  `<Workspace key={assignment.lock_version} assignment={assignment} />`.
  *Why: a new key remounts the form with fresh initial state; syncing state in `useEffect` causes stale-data bugs.*
- **Prefer composition over flags.** If a component grows a third boolean prop that changes its layout,
  split it.

---

## Data fetching (instead of a service layer)

We don't wrap queries in a service layer that returns `{data, isLoading, isError}`. The generated hooks
already are the typed service, and a wrapper would hide the `error` object (needed for error messages),
`refetch`, `isFetching` and the mutation API.

**Read data** directly in the feature component:

```tsx
const params = { params: { path: { trainer_id: trainerId } } };
const { data: trainer, error, isPending } = api.useQuery("get", "/api/v1/trainers/{trainer_id}", params);
```

**Change data** with a mutation, then update the cache from the response (the API returns the fresh
object) and invalidate the lists:

```tsx
const update = api.useMutation("patch", "/api/v1/trainers/{trainer_id}");

update.mutate({ ...params, body }, {
  onSuccess: (updated) => {
    queryClient.setQueryData(["get", "/api/v1/trainers/{trainer_id}", params], updated);
    queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainers"] });
  },
});
```

**Extract a hook** into `features/<domain>/queries.ts` only when the same query is used in several
places or needs extra options. Return the **whole** query result:

```ts
export function useTrainer(id: string | null) {
  return api.useQuery("get", "/api/v1/trainers/{trainer_id}",
    { params: { path: { trainer_id: id ?? "" } } }, { enabled: !!id });
}
```

**Errors:** use `apiError(error)` for the code and message, and `fieldErrors(error)` for 422 field errors.
Branch on `error.code`, never on the message text.

**Types:** `type Trainer = components["schemas"]["TrainerDetail"]`. Never redeclare an API type by hand.

**Defaults** (`lib/query/query-client.ts`): data is fresh for 30 s and failed queries retry once. Don't
lower `staleTime` per query without a reason.

---

## Forms

- Use `Field` + `inputClass(error)` from `components/forms/Field` for every input, and `FormError` for
  errors that aren't about one field.
- Add `noValidate` to the `<form>`; **the server validates** and returns field errors (422), which we show
  next to each field.
  *Why: one set of rules, on the server; browser validation messages are inconsistent and not in Bulgarian.*
- Send optional empty fields as `null`, and turn a decimal comma into a dot (`"316,50"` → `"316.50"`)
  before sending money.
- Disable the submit button while `isPending` and change its label ("Запазване…").
- Money is a **string** end to end. `Number(...)` is only allowed for display hints (e.g. a total on a
  button label), never for a value we send or store.

---

## Coding standards and conventions

### Linting and formatting

- `npm run lint` (ESLint with `eslint-config-next`) must pass with **no new warnings**. CI runs it.
- `npm run build` must pass; it includes the TypeScript check.
- Formatting: 2 spaces, double quotes, semicolons, trailing commas, lines up to about 120 characters.
  *(We have no Prettier yet; adding it is an open task. Until then, match the surrounding code.)*
- TypeScript is strict: no `any`; use `as` only when you know more than the compiler and say why in a comment.
- Imports in three groups separated by a blank line: packages, then `@/…`, then relative `./…`.

### Naming conventions

| What | Convention | Example |
|---|---|---|
| Component | PascalCase, noun | `TrainerList`, `AssignmentStatusBadge` |
| Component file | Same as the component | `TrainerList.tsx` |
| Other module | kebab-case | `query-client.ts`, `use-me.ts` |
| Hook | `use` + noun | `useMe`, `useHasPermission`, `useTrainer` |
| Function | camelCase, verb | `formatMoney`, `toTrainerBody` |
| Boolean | `is` / `has` / `can` / `should` + adjective | `isPending`, `canUpdate`, `hasNext` |
| Event handler | `handle…` inside, `on…` as a prop | `handleSubmit`, `onSaved` |
| Constant / lookup map | UPPER_SNAKE_CASE | `PAGE_SIZE`, `TRAINER_STATUS_LABELS` |
| Type | PascalCase, no `I` prefix | `Trainer`, `TrainerValues` |

**Status labels and colours** live in `features/<domain>/status.ts` as `…_LABELS` and `…_TONES` maps
keyed by the API's enum, so a new status is a type error until it gets a label.

---

## Styling and design system

We use **Tailwind CSS v4**. The design tokens are defined once in `app/globals.css` under `@theme`.

| Token | Meaning | Use as |
|---|---|---|
| `primary`, `primary-hover`, `primary-soft` | Brand blue `#003A9C`: navigation, headings, form submits | `bg-primary`, `text-primary`, `bg-primary-soft` |
| `accent`, `accent-hover`, `accent-ink` | Brand gold `#F8B820`: **markers only** — the active menu item and the current step | `bg-accent text-accent-ink` |
| `success` | Completed, validated, **paid** only | `text-success`, `bg-success/5` |
| `warning` | Needs review, not blocking | `text-warning` |
| `danger` | Blockers, destructive actions, overdue | `text-danger`, `border-danger/30` |
| `neutral`, `muted` | Secondary text, inactive states | `text-muted` |
| `canvas`, `surface`, `border`, `text` | Page background, cards, lines, body text | `bg-surface`, `border-border` |

- **Gold is a marker, not a button colour**: it shows where you are (active menu item, current step).
  Buttons stay blue (`bg-primary`), or green (`bg-success`) for confirmations. (Brand colours decided
  2026-10-29, `docs/meetings/`; gold buttons tried and dropped 2026-10-30.)
- **Use the semantic tokens, never raw colours** (`text-danger`, not `text-red-700`).
  *Why: one place to change the palette, and colours keep their meaning across screens.*
- Spacing and type use Tailwind's default scale (`gap-3`, `px-4`, `text-sm`); the base font size is 14px.
- One custom breakpoint: **`shell:`** (1180px) switches the sidebar between icons only and full width.
  Other responsive rules use Tailwind's defaults (`sm:`, `xl:`).
- No inline `style={…}` and no separate CSS files for components; global CSS only for tokens, animations
  and base styles.
- Repeated class lists for the same visual element mean it should be a component (e.g. status badges).
- Motion: use `animate-fade-in` for content that appears and `Spinner`/`Loading` while waiting. Both stop
  for users who prefer reduced motion.

---

## State management and data flow

| Kind of state | Where it lives | Example |
|---|---|---|
| **Server data** | TanStack Query cache (only there) | trainers, enrollments, the signed-in user |
| **Shareable view state** | The URL query string | `/enrollments?overdue=true`, `?status=DRAFT` |
| **Local UI state** | `useState` in the component | an open form, a filter being typed, selected rows |

- **No global store** (Redux, Zustand, Context for data).
  *Why: almost all our state is server data, and the query cache already shares it between screens.*
- **Never copy server data into `useState`** except as a form's initial values (then reset with `key`).
- **Derive, don't store.** If a value can be computed from props or query data during render, compute it.
- Data flows one way: the page loads data → passes it down as props → children report changes with
  `on…` callbacks → the parent runs the mutation.

---

## Text, dates and money

- All visible text is Bulgarian, written for the person using the screen ("Потвърди плащане", not "Submit").
- Show dates with `formatDate` and money with `formatMoney` from `lib/formatting.ts`. They are **display only**.
- Prefer a date field from the API (e.g. `signed_on`) over formatting a timestamp, since timestamps are UTC.
- API error codes are turned into Bulgarian messages in the feature (e.g. `CREATE_ERRORS`), with the
  server message as a fallback.

---

## Testing strategy

*(Not set up yet: Vitest + React Testing Library is #21, Playwright is #16.)*

| Level | Tool | What to test |
|---|---|---|
| Unit | Vitest | Pure helpers: `formatMoney`, `formatDate`, `toTrainerBody`, decimal-comma handling |
| Component | Vitest + React Testing Library | Behaviour, not markup: field errors appear next to fields, buttons follow `allowed_actions`, loading and error states |
| End to end | Playwright | The checklists in `docs/use-cases/` ("Проверка"), against the demo data |

- Test what the user sees and does (`getByRole`, `getByLabelText`), not class names or internal state.
- Mock the API at the network level (e.g. MSW), not by mocking our hooks.

---

## Performance and optimisation

- **Load only what the screen needs**: paginate lists (`page`, `page_size`), and let the server filter.
- **Avoid request waterfalls**: start independent queries in the same component instead of nesting
  components that each wait for the previous one.
- Images go through `next/image` (it serves `webp`/`avif` and the right size); logos and icons are PNG/SVG
  in `public/`. Icons come from `lucide-react`, imported one by one.
- Use `next/dynamic` for heavy components that most users never open (e.g. a future chart or editor).
- Don't add `useMemo`, `useCallback` or `React.memo` by default; add them when profiling shows a problem.
- `next dev` compiles each page on its first visit, which is slow. Judge speed with `npm run build && npm start`.

---

## Accessibility and semantic HTML

- Use semantic HTML: `<button>` for actions, `<a>`/`<Link>` for navigation, `<table>` for tabular data with
  `<th scope="col">`, headings in order.
- **Every input has a label** (`Field` does it). Inputs without a visible label get an `aria-label`
  (e.g. a month row's select).
- Icon-only buttons and links get an `aria-label`; decorative icons get `aria-hidden="true"`; images get a
  meaningful `alt` (or `alt=""` when decorative).
- Loading states use `role="status"` (`Loading` does it); errors use `role="alert"`.
- Colour is never the only signal: badges always contain text ("Просрочено", not just red).
- Keep text contrast at WCAG AA (4.5:1). The tokens are chosen for that; don't put `text-muted` on coloured backgrounds.
- Everything works with the keyboard: Tab order follows the page, focus is visible (global `:focus-visible`
  style), and dialogs and inline forms can be cancelled.

---

## Git and workflow conventions

Follow [`CONTRIBUTING.md`](../CONTRIBUTING.md); in short:

- **Branches:** `<type>/<card-id>-<short-description>`, with type `feature/`, `fix/`, `docs/`, `chore/`
  or `refactor/` (e.g. `feature/38-trainers`).
- **Commits:** imperative subject under ~72 characters (*"Add trainer list and detail"*); one logical
  change per commit; the body explains why.
- **Pull requests:** what and why, screenshots for UI changes, how you tested it, and the linked issue.

### Before opening a PR

- [ ] `npm run lint` passes with no new warnings
- [ ] `npm run build` passes
- [ ] `npm run api:generate` was run if the backend API changed
- [ ] No business calculation added to the frontend
- [ ] New UI text is Bulgarian; every input has a label
- [ ] Screenshots of the changed screens in the PR
