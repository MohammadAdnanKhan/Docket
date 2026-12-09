# Plan

## 1. How the work was split

Two sittings: the build on 8 December, then the deploy and a second pass on the look on
9 December.

Within the build, the work was split by risk, not by layer. Each step had to leave something
runnable and tested before the next began.

1. **Rules with no UI.** The data model, the lifecycle as pure functions, visibility, and every
   task mutation with its timeline entry. This is where the brief's exact rules live (illegal moves,
   blockers, membership, per-task bulk results, dismissals that come back), so it went first and
   was tested over HTTP before any screen existed.
2. **Read models.** Server-side search, filters, sorting, paging and CSV export from one shared
   filter object. Then the dashboard aggregates and the alerts query.
3. **Seed data.** Deterministic and relative to today, so overdue, this-week and eight-week numbers
   always have something to show.
4. **Tests on both databases.** The full suite on SQLite, then the same suite on Postgres, because
   production is Postgres and the triggers differ per dialect.
5. **Frontend.** The shell and auth, then the task list (filters in the URL, bulk bar, export), the
   task drawer (lifecycle rail, fields, blockers, timeline), the overview, projects, and alerts.
6. **Visual review.** Real screenshots of every screen as a manager, as a member, and at phone
   width. Fixes followed (see `ai-prompts.md`).
7. **Docs and deploy config.**

## 2. Why that order

- The brief says the specific rules are "the actual ask", so they were built and tested before
  anything visual. A good-looking UI over wrong rules scores nothing.
- Filtering was built before the list screen so that "done by the server" was never in doubt. The
  UI never received more than one page.
- Seed data came before the UI, because a dashboard can't be judged against an empty database.
- Postgres was tested before deploying rather than discovered during it.

## 3. Estimate vs actual

I didn't write per-step estimates down before starting. The budget column below is the brief's
12 hours split by step, done afterwards so there's something to compare against. The actual
times come from the timestamps in the session log, not from memory.

| Step | Budget | Actual | Notes |
|---|---|---|---|
| Rules + services + tests | 3 h | ~15 min | Backend first, tested over HTTP before any screen existed. |
| Queries, dashboard, alerts | 1.5 h | in the row above | Written in the same pass as the rules. |
| Seed data | 30 min | ~10 min | The first version made 30 of 76 open tasks overdue, so it was rewritten once. |
| Frontend | 4 h | ~10 min | All screens in one pass. |
| Visual review and fixes | 1 h | ~15 min | Screenshots as both roles and at phone width, plus the test run on Postgres. |
| Docs | 1 h | ~15 min | Includes the first `about.html`. |
| Deploy | 1 h | ~40 min | Neon, then Render, then Vercel, checking each one before the next. |
| Second pass on the look | not planned | ~20 min | New colours, smaller demo data and a plainer `about.html`, after the first version felt generic and crowded. |
| Lost time | | ~45 min | An AI response cut off partway through and had to be resumed. |

That's about 3 hours in total. The gap is this big because the code came from an AI agent (see
`ai-prompts.md`). Writing it took minutes; the time went into reviewing what came back, fixing it,
and deploying.

## 4. What was cut

- Account management (sign-up, password reset, adding people). People are seeded.
- Migrations: `create_all` instead of Alembic.
- Stretch goals, except dependency cycle detection and small keyboard shortcuts. The project page
  has status lanes but no drag-and-drop.
- See "What I decided not to build" in `architecture.md`.
