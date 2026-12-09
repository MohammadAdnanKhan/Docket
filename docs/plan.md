# Plan

> **Fill in before submitting.** Sections 1 and 2 record the build order and the reasoning behind it.
> The time figures in section 3 are yours to record. They describe your sessions, and nobody else
> can write them honestly.

## 1. How the work was split

The work was split by risk, not by layer. Each step had to leave something runnable and tested
before the next began.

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

| Step | Estimated | Actual | Notes |
|---|---|---|---|
| Rules + services + tests | | | |
| Queries, dashboard, alerts | | | |
| Seed data | | | |
| Frontend | | | |
| Visual review and fixes | | | |
| Docs | | | |
| Deploy | | | |

## 4. What was cut

- Account management (sign-up, password reset, adding people). People are seeded.
- Migrations: `create_all` instead of Alembic.
- Stretch goals, except dependency cycle detection and small keyboard shortcuts. The project page
  has status lanes but no drag-and-drop.
- See "What I decided not to build" in `architecture.md`.
