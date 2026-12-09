# Schema

Defined in `backend/app/models.py`. There are seven tables. Types below are as they land in Postgres;
`timestamptz` columns are always UTC (`db.UTCDateTime` also makes SQLite behave).

## Tables

### `users`
| Column | Type | Notes |
|---|---|---|
| id | integer PK | |
| email | varchar(255) | **unique**, stored lower-case |
| name | varchar(120) | |
| password_hash | varchar(255) | bcrypt |
| role | varchar(20) | **check** in (`manager`, `member`) |
| created_at | timestamptz | |

### `projects`
| Column | Type | Notes |
|---|---|---|
| id | integer PK | |
| key | varchar(10) | **unique**; format (2–10 chars, A–Z/0–9, starts with a letter) checked in the app |
| name | varchar(120) | |
| description | text | |
| owner_id | integer FK → users | |
| archived_at | timestamptz null | null = active. A timestamp rather than a boolean, because "when" is free and useful. |
| next_task_number | integer | counter behind keys like `SHOP-14` |
| created_at, updated_at | timestamptz | |

### `project_members` (many-to-many users ↔ projects)
| Column | Type | Notes |
|---|---|---|
| project_id | FK → projects | composite **PK** |
| user_id | FK → users | composite **PK**, indexed for "my projects" |
| added_at | timestamptz | |

### `tasks`
| Column | Type | Notes |
|---|---|---|
| id | integer PK | |
| project_id | FK → projects | |
| number | integer | **unique (project_id, number)** |
| title | varchar(200) | |
| description | text | |
| status | varchar(20) | **check** in the five statuses |
| blocked_from | varchar(20) null | **check**: set (to `in_progress` or `in_review`) exactly when status is `blocked` |
| priority | smallint | **check** 0–3 (Low, Medium, High, Urgent); an integer so it sorts in SQL |
| due_date | date null | a calendar day, not a timestamp |
| created_by_id | FK → users | |
| created_at, updated_at | timestamptz | `updated_at` is bumped by services on any change, and sorts "last updated" |
| completed_at | timestamptz null | set on → Done, cleared on reopen |
| deleted_at | timestamptz null | soft delete |

Indexes: `(project_id, status)`, `due_date`, `updated_at`, `completed_at`.

### `task_assignees` (many-to-many users ↔ tasks)
`task_id` FK, `user_id` FK (composite **PK**; `user_id` indexed for "my work"), `assigned_at`.

### `task_dependencies` (many-to-many tasks ↔ tasks, self-referential)
`task_id` (the blocked task) and `blocker_id`, both FK → tasks, composite **PK**, plus
**check** `task_id <> blocker_id`.

### `task_events` (the timeline)
| Column | Type | Notes |
|---|---|---|
| id | integer PK | |
| task_id | FK → tasks | index `(task_id, created_at)` |
| actor_id | FK → users | |
| kind | varchar(30) | `created`, `changed`, `assigned`, `unassigned`, `blocker_added`, `blocker_removed`, `comment`, `deleted` |
| field | varchar(40) null | for `changed`: title, description, priority, due_date, status |
| old_value, new_value | text null | display text as it was at the time ("High", "In Review", "2026-12-08") |
| body | text null | comment text, or the reason for an automatic unassignment |
| created_at | timestamptz | |

**Triggers** (`db.py`) reject every UPDATE and DELETE on this table, in both Postgres and SQLite.

### `alert_dismissals`
`user_id` FK + `task_id` FK (composite **PK**), `due_date` (the task's due date when dismissed),
`dismissed_at`.

## One-to-many vs many-to-many

- **One-to-many:** a project has many tasks; a user owns many projects; a task has many events;
  a user authors many events.
- **Many-to-many:** users ↔ projects (`project_members`); users ↔ tasks (`task_assignees`);
  tasks ↔ tasks (`task_dependencies`, directed); users ↔ tasks for dismissals
  (`alert_dismissals`, which carries a payload).

## What the database enforces, and what the app enforces

**Database:** uniqueness (email, project key, task number per project, every join-table pair),
foreign keys, the enum-like checks (role, status, priority range), the `blocked_from` invariant,
no self-dependency, and the append-only timeline.

**Application** (`services/`):
- the lifecycle transitions;
- assignees must be members of the task's project;
- blockers must be in the same project and must not form a cycle;
- archived projects are read-only;
- removing a member unassigns them;
- who can see what.

The line I drew: **the database guards facts that must never be false in any row**, whoever
writes it. **The app guards rules that depend on other rows or on who is asking.** A row-level
CHECK can't see project membership, and expressing "only legal transitions" as a trigger would put
the most important business rule where it's hardest to read, test and explain. The exception is
the timeline. "Nothing can be edited or deleted, including by managers" is a promise about
history, and an API that simply lacks the routes only protects against my own code. The triggers
also stop a future migration or a stray admin script.

## What I deliberately denormalised

- **`tasks.completed_at`.** It could be derived from the last status event, but the dashboard's
  "completed this week" and the eight-week chart would then scan the event log. The cost: if a task
  is reopened, its earlier completion disappears from the chart. That's arguably right (it wasn't
  really done), but it's a choice.
- **`projects.next_task_number`.** It avoids `max(number)+1`, which races under concurrent creates.
  The project row is locked (`SELECT ... FOR UPDATE`) while a task is numbered.
- **`task_events.old_value / new_value` as display text** rather than ids. History should show what
  people saw at the time. If someone is later renamed, the old entries keep the old name.
- **`tasks.updated_at`** is maintained by the services rather than derived from events, so
  "sort by last updated" is an indexed column.

## What breaks first at 100x the data

At 100x, the data is ~1,000 projects, ~13,000 tasks and ~60,000 events. In order:

1. **Text search.** `lower(title) LIKE '%term%'` can't use a B-tree index, so every search is a
   sequential scan. Fix: a `pg_trgm` GIN index, or a `tsvector` column with full-text search.
2. **The CSV export** builds the whole file in memory in one response. Fine at 13k rows; at 1M it
   needs streaming with a server-side cursor.
3. **`COUNT(*)` for pagination totals** on every page turn. It gets slower as filters get broader.
   An estimate for very large unfiltered counts, or keyset pagination, would follow.
4. **The dashboard** runs about six aggregate queries per load, with no caching. At 100x it's still
   fine with the indexes above. At 10,000x it would want a small materialised summary.
5. **The cycle check** loads one project's dependency edges into memory per change. That stays
   small because it's per project, not global.

`task_events` grows fastest. It's only ever read by `task_id`, which is indexed, so it isn't the
first thing to break.
