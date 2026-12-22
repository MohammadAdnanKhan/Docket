# AI-Assisted Development Workflow

This file records how I used Claude Code, Anthropic's coding agent, on this project: what I asked
for, what it produced, what was wrong with the output, and what I decided. It groups the work by
theme. `plan.md` covers the same work by build stage, with times.

## 1. Approach

Claude Code was the implementation tool for this project. It generated most of the code, the test
suite and the first drafts of these docs, and it gave step-by-step help during deployment. The first
working version came out of one session on 8 December. Deployment and a second pass on the look
followed on 9 December.

I owned the project. In practice that meant:

- **Scope and priorities.** The brief's ten goals set the scope. The brief calls its specific rules
  "the actual ask", so I kept a build order that put those rules, and their tests, ahead of any
  screen.
- **UI/UX direction.** I asked for a minimal interface with unique colours. I rejected colours that
  looked generic, and I asked for a second pass when the first version felt generic and crowded.
- **Review.** I reviewed what was generated and asked for changes where it fell short. One example
  is a bug in project assignment that I reported.
- **Decisions.** I chose Neon for the database instead of the suggested Supabase. I set up Vercel to
  host only the frontend instead of the multi-service setup it suggested. I turned down the Neon
  agent tooling.
- **Deployment and verification.** I configured Neon, Render and Vercel myself and checked each
  stage before starting the next.
- **Acceptance.** I decided what went into the submission.

## 2. Initial build (8 December)

### Direction

I pointed Claude Code at the project folder and the brief. I asked for the basic structure, then a
customised, minimal UI with unique colours. When the colours came out generic, I asked for them to
be replaced. I also reported that project assignment wasn't working accurately and asked for it to
be fixed. The prompts are quoted exactly in section 8.

### What was produced

- A FastAPI + SQLAlchemy API and a React + Vite frontend, covering all ten goals.
- A pytest suite of 41 tests.
- Deterministic seed data based on today's date.
- Deploy config (including `render.yaml`) and first drafts of the docs, including `about.html`.

The session began with a design plan that Claude Code proposed:

- an aubergine-ink-on-lilac palette, with saffron as the only bright accent;
- status colours from verdigris, pistachio and mulberry;
- Bricolage Grotesque for headings and Instrument Sans for body text;
- one deliberate signature element: the lifecycle rail in the task drawer.

The palette was replaced later (see Iteration 5).

The build order was:

1. The business rules and services, tested over HTTP before any screen existed.
2. Search, filters, the dashboard and alerts.
3. Seed data.
4. The test suite on SQLite and on Postgres.
5. The frontend.
6. Screenshots of every screen as a manager, as a member and at phone width.

`plan.md` explains why this order was kept.

## 3. Review and feedback cycles

These cycles group the work by theme, not by time. If the session record doesn't say who found an
issue, it is described here as found in review.

### Iteration 1: Core functionality and business rules

- **Business rules.** The lifecycle was written as pure functions. Visibility rules were added, and
  every task change writes a timeline entry. All of this was tested over HTTP before any UI
  existed. This covers the brief's specific rules: illegal moves, blockers, membership, per-task
  bulk results and dismissals that come back.
- **Project assignment.** I reported that project assignment wasn't working accurately and asked
  for it to be debugged and fixed. The record doesn't describe the fix itself.
- **Permissions.** When a non-manager tried to delete a task, the API returned `Conflict` (409). The
  correct response is `Forbidden` (403), and it was changed to that.
- **Input validation.** Titles made only of spaces passed the length check, because trimming ran
  after validation. The validators now trim first.

### Iteration 2: Data quality and dashboard accuracy

- **The seed script crashed on its first run.** A helper passed `new=`/`old=` straight to the
  `TaskEvent` model, but its columns are `new_value`/`old_value`. The helper now maps its arguments
  explicitly.
- **The first seed data was unrealistic.** The dashboard showed 30 of 76 open tasks overdue and no
  completions in the last two weeks. There were two causes:
  - due dates were random, whatever the task's status;
  - the status walk made the final move three quarters of the way to the intended completion time,
    which pushed completions into earlier weeks.

  Both were rewritten. Now about one open task in six is late, and completions land on their
  intended date across all eight weeks.
- The demo data was later made smaller, which caused new problems. Those are covered in
  Iteration 5.

### Iteration 3: UI/UX refinement

- **Minimal interface, unique colours.** I set this direction in my first prompts. When the colours
  came out generic, I asked for them to be replaced.
- **Mobile layout.** At 390 px wide, the overview panels ran off the edge of the screen. This was
  found in the phone-width screenshots. The labels on the eight-week chart set a minimum width,
  which the grid kept. The fix was `min-width: 0` on the panels plus a tighter chart on small
  screens.
- **`about.html` on phones.** A table of settings was too wide and pushed the deploy steps off the
  screen. Its cells now stack on small screens.
- **Filters lost when moving between tasks.** Blocker links in the task drawer were
  `<Link to="?task=ID">`. That replaces the whole query string, so the list page's filters were
  lost. A `useOpenTask()` hook replaced the links; it changes only the `task` parameter.

### Iteration 4: Deployment and integration

I deployed in this order: the database on Neon, the API on Render, then the frontend on Vercel.
Each one was checked before the next. Details are in section 6.

### Iteration 5: Final pass and submission (9 December)

The first version felt generic and crowded, so I asked for a second pass on the look. It
produced:

- **New colours.** Spruce green and canary yellow replaced the purple and saffron. They come from
  the carbon-copy work tickets the app is named after. The colour variables are now named for their
  job (`--accent`, `--late`) rather than their colour.
- **Smaller demo data.** 6 people with short, plain names instead of 9. 5 projects instead of 10.
  About 35 tasks instead of about 140, with shorter titles and fewer comments.
- **A rewritten `about.html`.** It now walks through the app screen by screen in plain language,
  and the deploy guide is down to four steps.

The second pass caused problems of its own, and these were fixed:

- **The status bar looked like the Google logo.** Canary, bright blue, green and red sat side by
  side. The colours for review, done and blocked were toned down to slate, spruce and brick, so the
  bar reads as one palette.
- **The weekly chart had gaps.** With fewer finished tasks, three of the eight weeks in "Finished
  per week" were empty, including the current week. Finished tasks are now spread across the eight
  weeks in turn.
- **A reviewer scenario disappeared.** `SUBMISSION.md` tells reviewers to start with a task in
  review that is waiting on an unfinished one. The new data had no such task. The seed now always
  creates one (`SHOP-10`).
- **Focus outlines were too faint.** A yellow focus ring barely shows on the light page. Focus
  outlines are now dark green.

The time figures in `plan.md` and `SUBMISSION.md` come from timestamps in the session log, not
from memory.

## 4. Key decisions

| Decision | Made by | Reason | Outcome |
|---|---|---|---|
| Build the business rules before the UI | First-session build order; I kept it | The brief calls its rules "the actual ask" | Rules tested over HTTP before any screen existed |
| FastAPI + SQLAlchemy API, React + Vite frontend | Proposed in the first build; I kept it | The first build delivered all ten goals on this stack | 41-test suite |
| PostgreSQL in production, with tests on SQLite and Postgres | Part of the first build; I kept it | Production is Postgres, and the triggers differ between the two databases | Full suite passed on both |
| Neon for the database | Me. Supabase was suggested first | The app needs only a Postgres connection string | Tables and demo data created and tested before Render was set up |
| Render for the API | In the generated `render.yaml`; I kept it when Vercel offered to host both | Keeps the API separate from the web app | Health check, sign-in and CORS tested |
| Vercel serves only the frontend (root directory `frontend`) | Me. I turned down Vercel's multi-service suggestion | The API already runs on Render | Live site signed into as both roles |
| Configure each service by hand | Me | Check each service before depending on it | Each service was up and checked before I started the next |
| No Neon CLI, agent skills or MCP server | Me | The app needs only the connection string | Installation stopped (see section 6) |
| `CORS_ORIGINS` set to `*` | Decided during deploy; I accepted it after testing | Render asked for it before the Vercel address existed. Sign-in uses a token sent with each request, not cookies | Tested before I relied on it. Narrowing it to the Vercel address is a one-line change on Render |
| Minimal UI with unique colours | Me | My first prompts | Basis for both palettes |
| Spruce green and canary yellow palette | Came from the second pass I asked for; I accepted it after the status colours were toned down | The first version felt generic | Status bar reads as one palette |
| Smaller demo dataset | Part of the same second pass | The first version felt crowded | 6 people, 5 projects, about 35 tasks |
| Deterministic seed data based on today's date | Part of the first build; I kept it | The overdue, this-week and eight-week figures always have something to show | Rewritten once for realism, then adjusted for the smaller dataset |

## 5. Defects and resolution

| Issue identified | Corrective direction | Resolution | Validation |
|---|---|---|---|
| Project assignment not working accurately (reported by me) | Debug and fix | A fix was requested in the first session; the change itself isn't described | Not recorded |
| Seed script crashed: field names didn't match the `TaskEvent` model | Map the helper's arguments to `new_value`/`old_value` explicitly | Helper fixed | The seed then ran, and its output showed the next issue |
| Unrealistic seed data: 30 of 76 open tasks overdue, no recent completions | Link due dates to status; put completions on their intended date | About 1 in 6 open tasks late; completions across all eight weeks | Not recorded |
| Mobile overflow at 390 px (phone-width screenshots) | Let the panels shrink | `min-width: 0` on panels, tighter chart on small screens | Not recorded |
| `about.html` deploy table too wide on phones | Stack on small screens | Cells stack | Not recorded |
| Filters lost when following blocker links | Change only the `task` parameter | `useOpenTask()` hook | Not recorded |
| Non-manager delete returned 409 | Return 403 | Returns `Forbidden` (403) | Not recorded |
| Titles of only spaces passed validation | Trim before validating | Validators trim first | Not recorded |
| Status colours clashed (looked like the Google logo) | Tone down the status colours | Slate, spruce and brick | Not recorded |
| Empty weeks in "Finished per week" after the data was made smaller | Spread finished tasks across the weeks | Spread across all eight weeks in turn | Not recorded |
| No task in review waiting on an unfinished one | Always seed one | `SHOP-10` | Not recorded |
| Focus outlines too faint | Use a colour that stands out on the light page | Dark green outlines | Not recorded |

"Not recorded" means the session record doesn't mention a check for that specific fix. The full
suite was run on SQLite and Postgres during the first session, and the deployed app was checked as
described in section 6.

## 6. Deployment and verification

I did the deployment by hand and entered every setting myself. Claude Code helped with each screen
as I reached it. I waited for each service to come up before starting the next.

1. **Neon.** The tables and demo data were created on Neon, and I tested the database before
   setting up Render.
2. **Render.** Once the API was live, I tested its health check, sign-in and CORS from the command
   line.
3. **Vercel.** Vercel noticed `render.yaml` and the `backend` folder and suggested hosting both as
   one multi-service project. I didn't take that option. The root directory is `frontend`, so Vercel
   serves only the web app and the API stays on Render.
4. **End to end.** I signed in to the live site as both roles in a browser, and the console showed
   no errors.

**Neon tooling I turned down.** Neon's setup prompt recommends agent tooling. Following that
prompt, Claude Code installed the Neon command-line tool and signed me in to Neon. It was about to
install Neon's agent skills and MCP server when I stopped it and asked whether deploying needed any
of them. It didn't: that tooling is for letting an AI agent manage Neon, and the app only needs the
connection string. I didn't install the rest.

**CORS.** `CORS_ORIGINS` is set to `*` because Render asked for it before the Vercel address
existed. This is acceptable here because sign-in uses a token sent with each request, not cookies,
and it was tested before I relied on it. Narrowing it to the Vercel address is a one-line change on
Render.

## 7. How AI was used

Claude Code did most of the typing on this project. It handled:

- the first implementation and most of the code;
- the test suite;
- debugging the defects listed above;
- UI changes and refactors, such as the `useOpenTask()` hook and the renamed colour variables;
- first drafts of the documentation, including `about.html`;
- guidance on each deployment settings screen.

I set the direction and priorities, decided which changes to accept, made the deployment decisions,
did the deployment, and verified the result.

## 8. Prompt history

These are the prompts recorded word for word, as one block in the order they were sent:

> read the files in this folder to understand the project
> and make the basic structure of project!
> customised UI, use unique colors that are appealing to the users, dont overfill content in ui, keep it minimal to the point for better user experience
> the colors used are generic, replace them with unique colors
> the project assigning feature is not working accurately, debug it and help me fix it

| Prompt | Where it led |
|---|---|
| "read the files … make the basic structure of project!" | Section 2, initial build |
| "customised UI, use unique colors …" | Iteration 3 |
| "the colors used are generic …" | Iteration 3 |
| "the project assigning feature is not working accurately …" | Iteration 1 |

Later requests weren't saved word for word, so they are described above rather than quoted. These
include the second pass on the look, my question about the Neon tooling, and the help I asked for
during deployment.
