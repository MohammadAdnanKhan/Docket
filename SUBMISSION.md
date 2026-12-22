# Submission

## Links

- **GitHub repository:** https://github.com/MohammadAdnanKhan/Docket
- **Live application:** https://docket-zeta-six.vercel.app

## Notes for the reviewer

- The API runs on Render's free tier, which sleeps after 15 minutes idle. The first request after
  that can take up to a minute; the sign-in page says so if the server doesn't answer. The Neon
  database also sleeps when idle, but wakes in about a second.
- The sign-in page has one-click demo accounts. Both roles share the password below.
- Things worth trying:
  - Open a task that is **In Review** and blocked by an unfinished task: "Mark done" isn't offered,
    and the drawer says why.
  - Select a mix of tasks and bulk "Move to In Review": the result lists each task, changed or
    rejected with the reason.
  - As Tom, dismiss an alert, then (as Sarah) change that task's due date: the alert comes back.
- Run locally without a database server: see [README.md](README.md).

## Demo credentials

| Role | Email | Password |
|------|-------|----------|
| Manager | sarah@example.com | docket-demo |
| Member | tom@example.com | docket-demo |

Other seeded members (same password): emma, jack and lucy `@example.com`. A second manager:
david@example.com. The demo data is small on purpose: 5 projects (one archived) and about 35
tasks, enough to show every feature without burying the reviewer.

## Stack

| Layer | What you used | Why |
|-------|---------------|-----|
| Frontend | React 19, Vite, TypeScript, TanStack Query, hand-written CSS | Small SPA with no UI kit, so the design is its own. Query handles caching and refetch after changes. |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, bcrypt, PyJWT | The rules live here and need to be readable and testable; see decision 1. |
| Database | Postgres (Neon); SQLite locally and in tests | The same suite passes on both. Triggers make the timeline append-only on both. |
| Hosting | Vercel (frontend), Render (API), Neon (database) | Free tiers for all three. Neon hands out a plain Postgres connection string that Render can reach directly. |

## Goal checklist

| # | Goal | Status | Notes |
|---|------|--------|-------|
| 1 | Accounts and roles | Done | Email and password, with manager and member roles. Manager-only routes are enforced server-side (`deps.manager_only`). Members see only their projects; anything else returns 404. No sign-up flow: people are seeded. |
| 2 | Projects | Done | Create and edit (key, name, description, owner), archive and restore. Archived projects leave default views and become read-only. |
| 3 | Tasks inside projects | Done | Title, description, priority, optional due date, and blockers from the same project. Create, edit and delete (soft delete, so history survives). The project page shows tasks in status lanes. |
| 4 | Lifecycle with rules | Done | One rule table in `lifecycle.py`. Illegal moves get 409 with a specific reason. Done is refused while blockers are unfinished. The UI only shows legal moves, computed by the server. |
| 5 | Assignment | Done | Many-to-many, members only. Removing someone from a project unassigns them and logs it. "My work" lists everything assigned to you. |
| 6 | Finding things | Done | Search, the five filters, three sorts, and paging with totals, all in SQL. Filters live in the URL. |
| 7 | Bulk actions + CSV | Done | Status, assign/unassign and due date for selected tasks, with a per-task result. CSV export of the current filters. |
| 8 | Dashboard | Done | Four headline numbers, by status, by assignee (open and overdue), and completions over eight weeks. |
| 9 | Immutable history | Done | Creation, field changes (old → new, by whom), assignments, blockers and comments. No edit or delete routes, plus database triggers. |
| 10 | Overdue alerts | Done | Alerts page and nav badge. Assignees can dismiss; the alert returns when the due date changes. |

Stretch goals: cycle detection across dependency chains, and basic keyboard navigation (`/` to
search, `Esc` to close, `Ctrl+Enter` to comment).

## How much time did you actually spend?

About 3 hours, over two days.

- **8 December, about 2 hours.** The build, a check of every screen from screenshots, the fixes
  that came out of it, and the docs. Around 45 minutes of that was lost to an AI response that
  cut off partway and had to be resumed.
- **9 December, about 1 hour.** Deploying to Neon, Render and Vercel and checking the live site.
  Then a second pass on the look: new colours, smaller demo data and a plainer `about.html`.

That's well under the 12-hour budget. I used Claude Code for most of the code and spent my time
on review, changes and deployment. The breakdown is in `docs/plan.md` and the prompts are in
`docs/ai-prompts.md`.

## What would you do next, with another 12 hours?

- Alembic migrations, before any second deploy with real data.
- Account management: managers adding people, password reset.
- A company time zone setting for "today" (decision 6).
- Trigram or full-text indexes for search (the first thing to break at scale; see `schema.md`).
- Drag-and-drop on the project lanes, reusing the server's `moves`.
- Frontend tests for the drawer and bulk flows.

## What are you least happy with in this codebase, and why?

- **`create_all` instead of migrations.** It works for a fresh deploy and fails on the first schema
  change against a live database.
- **The CSV export builds the whole file in memory.** Fine at this size, but it should stream.
- **`TaskDrawer.tsx` is the largest file in the frontend.** It does display, inline editing and the
  timeline. Splitting the editable fields into their own components would make it easier to follow.
