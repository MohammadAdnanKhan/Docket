# Architecture

## The moving pieces

```
 Browser (React SPA)  ──HTTPS + JSON, Bearer token──▶  API (FastAPI)  ──SQL──▶  Postgres
   Vercel, static                                       Render, Python 3.12          Neon
```

There are three pieces and one network hop between each pair. Nothing else runs: there are no
queues, caches, background workers or websockets.

**Frontend** (`frontend/`). A single-page app built with Vite. It holds no business rules. It shows
what the API returns: the moves a task offers come from the server (`moves` on the task detail),
and the list it shows is one server-filtered page. TanStack Query caches responses and refetches
after every mutation. Filters live in the URL query string, so a filtered view can be reloaded or
shared, and the CSV export uses exactly the same parameters.

**API** (`backend/app/`). FastAPI with SQLAlchemy 2. The code is layered so that each rule has one home:

| Layer | Files | Job |
|---|---|---|
| Routes | `routers/*.py` | Parse the request, call a service, commit, serialise. No rules. |
| Services | `services/*.py` | Every rule and every write: visibility, membership, blockers, archived projects, timeline entries. |
| Lifecycle | `lifecycle.py` | The state machine as pure functions, with no database. Unit-tested in isolation. |
| Models | `models.py`, `db.py` | Tables, database-level constraints, the append-only triggers. |

Services raise domain errors (`errors.py`) rather than HTTP exceptions, and one handler in
`main.py` turns them into `{"detail": "..."}` with the right status. That is what makes bulk
actions straightforward: the bulk route calls the same service functions as the single-task
routes, catches the same errors per task, and reports them.

**Database.** Postgres in production, SQLite locally and in tests by default. The whole test suite
also runs against Postgres (`TEST_DATABASE_URL`). Tables are created on boot with
`create_all`, and two triggers make `task_events` refuse UPDATE and DELETE.

**Auth.** Email and password, hashed with bcrypt. Login returns a signed JWT (HS256, 12 hour
expiry) that the browser keeps in `localStorage` and sends as `Authorization: Bearer`. Every route
depends on `current_user`; manager-only routes depend on `manager_only`. See decision 3 for why
this isn't a cookie.

## Where each piece runs

| Piece | Host | Config |
|---|---|---|
| Frontend | Vercel (static) | `VITE_API_URL` at build time |
| API | Render free web service | `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `SEED_IF_EMPTY` |
| Database | Neon free Postgres | direct (unpooled) connection string, SSL required |

Locally all three collapse to `uvicorn` + `vite` + a SQLite file.

## One request, end to end: a member clicks "Mark done"

1. The task drawer shows the buttons from `task.moves`, which the API computed. If a blocking task
   is unfinished, "Mark done" isn't in that list at all, and the drawer says which task is holding
   it. Say it is offered, and the member clicks it.
2. The browser sends `POST /api/tasks/42/move` with body `{"to": "done"}` and the Bearer token.
3. `deps.current_user` decodes the JWT and loads the user. If the token is bad or expired, the
   response is 401 and the app signs out.
4. `services.access.task_for` loads task 42 only if it isn't deleted and its project is visible to
   this user. For a member, that means a `project_members` row exists. Otherwise the response is
   404, not 403, so the API doesn't confirm the task exists.
5. `services.tasks.move_task`:
   - refuses if the project is archived (409);
   - collects unfinished blockers;
   - calls `lifecycle.check_move("in_review", None, "done", unfinished)`, which raises with a
     specific reason for an illegal jump ("A task has to pass through In Review...") or an
     unfinished blocker;
   - sets `status`, clears `blocked_from`, stamps `completed_at` and `updated_at`;
   - appends a `task_events` row: `changed / status / In Review → Done`, with the actor.
6. The route commits. Both the change and its timeline row are in one transaction, so there is
   never a change without history.
7. The response is the full task detail: the new `moves` (now just "Reopen"), timeline included.
   The drawer puts it straight into the cache and invalidates the other queries, so the list,
   dashboard and alert badge refetch.

A rejected move returns 409 with `{"detail": "<reason>"}`, which the drawer shows inline.

## What I decided not to build

- **Sign-up, password reset and user admin.** The brief asks for sign-in and roles, not account
  management. People are seeded. A manager-only "add person" endpoint is the obvious next step.
- **Real-time updates** (websockets or polling of lists). Lists refetch on focus and after your own
  changes, and the alert badge polls every 60 seconds. For an internal tool with a dozen projects,
  slightly stale is fine.
- **Migrations (Alembic).** The schema is created with `create_all`. That's fine for a fresh
  deploy and wrong the first time a column changes on a live database, which is the first thing
  I'd add before any second deploy with real data.
- **Refresh tokens and token revocation.** A 12 hour JWT is the whole session. Signing out
  forgets the token in the browser but doesn't invalidate it on the server.
- **Per-user time zones.** Overdue and "this week" are computed in UTC (decision 6).
- **Most stretch goals.** I built two cheap ones because they fell out of the core work: cycle
  detection across dependency chains (`services/tasks.py::_blocking_tasks`), and minimal keyboard
  support (`/` focuses search, `Esc` closes the drawer, `Ctrl+Enter` posts a comment). The project
  page shows tasks in status lanes, but they aren't drag-and-drop: dragging would have to
  re-implement "only legal moves" in the UI, and the drawer already does that.
