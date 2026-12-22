# Plan and Retrospective

## 1. Objective

The goal was to deliver a working task and project tracker that meets the brief's ten goals. It
has two roles, manager and member. The brief allows a 12-hour budget, and the app had to be
deployed so reviewers could use it.

The brief calls its specific rules "the actual ask": illegal lifecycle moves, blockers, membership,
per-task bulk results, and dismissals that come back. Those rules set the priorities below.

## 2. Method

I worked in an agile-inspired, iterative way, and used AI to speed up the implementation. Each
increment went through the same loop:

1. Review the requirements.
2. Prioritise the functionality.
3. Define the expected behaviour.
4. Build a working increment.
5. Review and test it.
6. Find defects and gaps.
7. Fix and refine.
8. Move to the next increment.

I worked alone with an AI coding tool, in two sittings: the build on 8 December, then deployment
and a second pass on the look on 9 December. There were no sprints, ceremonies or formal backlog.
Most of the build happened inside one long AI-assisted session. Each increment had to leave
something runnable and tested before the next one started.

Claude Code did most of the implementation. My time went into setting direction, reviewing the
output, asking for changes where it fell short, and deploying. `ai-prompts.md` describes that
workflow in detail.

## 3. Backlog and priorities

I wrote this backlog afterwards, for this document, from the scope recorded here. Priority follows
the order the work was done in. The acceptance criteria restate the brief's rules and the checks
recorded for the project.

| Priority | Feature area | Expected deliverable | Acceptance criteria |
|---|---|---|---|
| 1 | Core task lifecycle | Lifecycle as pure functions; every task change goes through services | Illegal moves are rejected; rules are tested over HTTP before any UI exists |
| 1 | Role-based access | Visibility rules for managers and members | A non-manager deleting a task gets `Forbidden` (403) |
| 1 | Task assignment | Membership rules | Membership is enforced; the project assignment bug I reported is fixed |
| 1 | Dependencies and blockers | Blocker links between tasks | Blocker rules are enforced; dependency cycles are detected (stretch goal) |
| 1 | Activity timeline | A timeline entry for every change | Every task change writes a timeline entry |
| 1 | Bulk operations | Bulk actions | Each task in a bulk action reports its own result |
| 2 | Search and filtering | Server-side search, filters, sorting and paging from one shared filter object | Filtering is done by the server; the UI never gets more than one page; filters live in the URL and survive moving between tasks |
| 2 | CSV export | Export built from the same filter object | Export follows the list's filters |
| 2 | Dashboard and alerts | Dashboard totals and the alerts query | Overdue, this-week and eight-week figures; dismissals come back as the brief requires |
| 3 | Seed data | Deterministic seed data based on today's date | The dashboard always has something to show; about one open task in six overdue; no empty weeks in the weekly chart; one task in review waiting on an unfinished one |
| 3 | Responsive frontend | Task list, task drawer, overview, projects, alerts | Works for both roles; no overflow at 390 px; focus outlines visible |
| 4 | Deployment | Neon, Render, Vercel | Health check, sign-in and CORS pass; the live site works for both roles with no console errors |
| 4 | Documentation | `about.html`, `plan.md`, `ai-prompts.md`, `SUBMISSION.md` | Time figures come from the session log |

## 4. Increments

These group the actual work, in the order it happened.

### Iteration 1: Core business logic

- **Objective:** get the brief's rules right before building anything visual. A good-looking UI
  over wrong rules scores nothing.
- **Scope:** the data model, the lifecycle as pure functions, visibility, and every task change
  with its timeline entry. This covers illegal moves, blockers, membership, per-task bulk results
  and dismissals that come back.
- **Deliverables:** a FastAPI + SQLAlchemy API with services and tests.
- **Validation:** tested over HTTP before any screen existed.
- **Outcome:** the rules were in place first. Review fixes to permissions, validation and project
  assignment came in Iteration 5.

### Iteration 2: Data retrieval and reporting

- **Objective:** make sure filtering is clearly done on the server.
- **Scope:** server-side search, filters, sorting, paging and CSV export from one shared filter
  object. Then the dashboard totals and the alerts query.
- **Validation:** filtering was built before the list screen, so the UI never received more than
  one page.
- **Outcome:** written in the same pass as the rules.

### Iteration 3: Seed data and database checks

- **Objective:** a dashboard can't be judged against an empty database, and Postgres problems
  should come up before deployment rather than during it.
- **Scope:** deterministic seed data based on today's date. The full suite runs on SQLite, then on
  Postgres, because production is Postgres and the triggers differ between the two databases.
- **Validation:** the full suite passed on both databases, and seeding at startup was smoke-tested
  on Postgres. The first smoke test skipped seeding because the test run had left users in the
  database. Resetting the database fixed it; it wasn't a code bug.
- **Outcome:**
  - The seed script crashed on its first run because field names didn't match the model. This was
    fixed.
  - The first data was unrealistic: 30 of 76 open tasks were overdue and there were no recent
    completions. It was rewritten once, so that about one open task in six is late.

### Iteration 4: Frontend

- **Objective:** a minimal interface with unique colours, as I asked for.
- **Scope:**
  - the app shell and sign-in;
  - the task list, with filters in the URL, the bulk-action bar and export;
  - the task drawer, with the lifecycle rail, fields, blockers and timeline;
  - the overview, projects (with status lanes) and alerts.
- **Validation:** screenshots of every screen as a manager, as a member and at phone width.
- **Outcome:** all screens were built in one pass.

### Iteration 5: Review and refinement (8 December)

- **Functional fixes:**
  - project assignment, which I reported;
  - a non-manager deleting a task now gets 403 instead of 409;
  - titles made only of spaces are now rejected.
- **Responsive design:**
  - overview panels no longer overflow at 390 px;
  - the settings table in `about.html` stacks on phones.
- **Navigation:** links between tasks keep the list's filters, using a `useOpenTask()` hook.
- **Visual:** the colours were replaced when I found them generic.
- **Validation:** the full suite was run on SQLite and Postgres in the same session. Checks for
  individual fixes aren't recorded.

### Iteration 6: Deployment and delivery (9 December)

- **Deployment:** I set up Neon, then Render, then Vercel, by hand, and checked each one before
  starting the next.
  - The database on Neon was tested before Render was set up.
  - The API's health check, sign-in and CORS were tested from the command line.
  - The live site was signed into as both roles in a browser, with no console errors.
  - I turned down the Neon agent tooling and Vercel's multi-service setup. `ai-prompts.md`
    section 6 explains why.
- **Final pass on the look:** I asked for this because the first version felt generic and crowded.
  - A spruce green and canary yellow palette, with the status colours toned down so the status bar
    reads as one palette.
  - Dark-green focus outlines.
  - Smaller demo data: 6 people, 5 projects, about 35 tasks.
  - Finished tasks spread so the weekly chart has no empty weeks.
  - A seeded review-blocker scenario (`SHOP-10`).
  - A plainer `about.html` with a four-step deploy guide.
- **Submission docs:** the time figures come from timestamps in the session log.

## 5. Quality assurance

| Method | What was checked |
|---|---|
| Automated backend tests | A pytest suite of 41 tests |
| Both databases | The full suite on SQLite and on a real Postgres database; it passed on both |
| API-level checks | The business rules, tested over HTTP before any UI existed |
| Seeding on Postgres | A smoke test of seeding at startup |
| Review by role | Screenshots of every screen as a manager and as a member |
| Mobile viewport | Screenshots at phone width (390 px) |
| Dashboard data | Review of the dashboard figures, which exposed unrealistic seed data and, later, empty chart weeks |
| Deployment smoke test | The database tested on Neon; the API's health check, sign-in and CORS from the command line; the live site signed into as both roles with no console errors |

## 6. Time: budget and actual

The brief allows 12 hours. I didn't write down per-step estimates before starting. I split the
12 hours by step afterwards, so the "Budget" column gives something to compare against. It was not
a plan made in advance. The actual times come from timestamps in the session log, not from memory.

| Step | Budget (split afterwards) | Actual | How the time was spent |
|---|---|---|---|
| Rules, services and tests | 3 h | ~15 min | Generated by AI, reviewed by me. Backend first, tested over HTTP |
| Queries, dashboard, alerts | 1.5 h | included in the row above | Generated in the same pass as the rules |
| Seed data | 30 min | ~10 min | Generated by AI. Rewritten once after the overdue numbers came out unrealistic |
| Frontend | 4 h | ~10 min | Generated by AI in one pass |
| Visual review and fixes | 1 h | ~15 min | Screenshots as both roles and at phone width, plus the test run on Postgres |
| Docs | 1 h | ~15 min | Generated by AI, including the first `about.html` |
| Deploy | 1 h | ~40 min | Hands-on: I configured each service, with AI guidance, and checked each before the next |
| Second pass on the look | not planned | ~20 min | Asked for by me; generated by AI; problems found and fixed |
| Lost time | | ~45 min | An AI response cut off partway through and had to be resumed |

In total:

- AI-assisted build session (first six rows): ~65 min.
- Hands-on deployment: ~40 min.
- Second pass: ~20 min.
- Lost time: ~45 min.

That comes to about 3 hours, well under the budget. The build times are short because the code was
generated by AI, not written by hand. They measure generation plus my review during the session,
not manual development. Deployment was the longest single step because it was hands-on.

## 7. Scope and trade-offs

These were deliberate cuts. The reasoning is in "What I decided not to build" in
`architecture.md`.

- **Account management** (sign-up, password reset, adding people) was cut. People are seeded
  instead.
- **Migrations:** the app uses `create_all` instead of Alembic.
- **Stretch goals:** only dependency cycle detection and a few small keyboard shortcuts were
  included. The project page has status lanes but no drag-and-drop.

## 8. Retrospective

- **Rules before UI.** The brief's rules were tested before any screen existed. Most later fixes
  were about presentation and data, with a few functional corrections.
- **Generated code needs review.** The first build had a seed crash, unrealistic data, a wrong
  status code, a validation-order bug and a mobile overflow. The second pass then caused empty chart
  weeks, removed a reviewer scenario and made focus outlines too faint. All of these were found in
  review before submission.
- **Test on the production database.** Running the suite on Postgres before deploying meant
  database differences came up early. The failed seeding smoke test turned out to be leftover data,
  not a bug.
- **Check demo data the way a reviewer would.** The seed data needed two rounds of correction: once
  for realism and once after it was made smaller.
- **Refine the UI over several rounds.** The palette changed twice, and each change needed its own
  check.
- **Avoid unnecessary infrastructure.** Neither the Neon agent tooling nor a multi-service Vercel
  project was needed. The app needs a connection string and a frontend-only project.
- **Keep deployment decisions human.** I configured every service myself and checked each stage
  before relying on it.
- **Long sessions are fragile.** About 45 minutes were lost when an AI response cut off partway
  through.

## 9. Delivery status

Delivered:

- A FastAPI + SQLAlchemy API and a React + Vite frontend covering the brief's ten goals.
- A 41-test pytest suite, run and passed on SQLite and Postgres during the build.
- Deterministic demo data based on today's date: 6 people, 5 projects, about 35 tasks, including
  the `SHOP-10` review-blocker scenario.
- Deployment on Neon (database), Render (API) and Vercel (frontend).
- Documentation: `about.html`, `plan.md`, `ai-prompts.md` and `SUBMISSION.md`.

Verified:

- The database on Neon.
- The API's health check, sign-in and CORS.
- Signing in to the live site as both roles in a browser, with no console errors.
