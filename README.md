# Docket

An internal tool for a services company to track client projects and tasks: managers set up projects
and decide who is on them, staff see what's theirs and move it forward, and anyone can see what's
overdue and who's overloaded without asking around.

The assignment brief this answers is in [docs/brief.md](docs/brief.md). Start with
[SUBMISSION.md](SUBMISSION.md). For a visual overview of the project (what it does, the ten
requirements, which database to use and how to deploy), open [about.html](about.html) in a browser.

## Layout

```
backend/    FastAPI + SQLAlchemy API (Python 3.12)
  app/
    lifecycle.py      the task state machine, pure functions
    services/         every rule lives here: access, task changes, queries, projects
    routers/          thin HTTP layer
    seed.py           demo data
  tests/              pytest, runs on SQLite or Postgres
frontend/   React + Vite + TypeScript single-page app
docs/       architecture, schema, plan, decisions, AI prompts
render.yaml Render blueprint for the API
```

## Run it locally

You need Python 3.12 and Node 20+. No database server is needed locally: the API uses a SQLite file
unless `DATABASE_URL` is set.

```bash
# API on http://localhost:8000
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed              # creates docket.db with demo data
uvicorn app.main:app --reload

# App on http://localhost:5173 (second terminal)
cd frontend
npm install
npm run dev
```

Sign in as `sarah@example.com` (manager) or `tom@example.com` (member). The password for both is
`docket-demo`.

## Tests

```bash
cd backend
pytest                                                   # SQLite
TEST_DATABASE_URL=postgresql://user@host/db pytest       # same suite on Postgres
```

The suite covers the lifecycle rules, role enforcement, visibility, archiving, assignment rules,
server-side filtering, bulk results, CSV export, dashboard numbers, timeline immutability (including
the database triggers) and alert dismissal.

## Deploy (free tiers)

1. **Database, Neon.** Create a project in AWS US West 2 (Oregon), next to Render's default region.
   Click **Connect**, turn **Connection pooling** off, and copy the direct connection string (it ends
   in `?sslmode=require&channel_binding=require`). The API keeps its own small connection pool, so it
   doesn't need Neon's pooler, and the pooled string can clash with the driver's prepared statements.
2. **API, Render.** New Blueprint from this repo (it reads `render.yaml`). Set `DATABASE_URL` to the
   Neon string and `CORS_ORIGINS` to the Vercel URL from step 3. `JWT_SECRET` is generated for you.
   On first boot the API creates its tables and, because `SEED_IF_EMPTY=1`, the demo data.
3. **Frontend, Vercel.** Import the repo with root directory `frontend`, and set `VITE_API_URL` to
   the Render URL. `vercel.json` sends every path to `index.html` so deep links work.

Render's free tier sleeps after 15 minutes idle; the first request after that takes up to a minute.
Neon's free database also sleeps when idle, but wakes on the next query in about a second.
