# AI prompts

The first version of this project was produced in one session with Claude Code (Anthropic's coding
agent), from a single prompt. Below is that prompt, what came back, and every correction made during
the session, including the ones where the output was wrong. Add any later prompts below it, in
order.

## Building the whole first version

### Prompt

> read the files in this folder
> and make complete project!
> UI should not look ai slop type
> but unique, use unique colors, dont overfill content in ui, keep it minimal to the point, dont use
> generic colors, think beyond limits and keep best unique colors, no generic like khaki and red ai
> combination, black and light blue ai combination, no ai slop

### What I got

A FastAPI + SQLAlchemy API and a React + Vite frontend covering all ten goals, with a pytest suite
(41 tests), seed data, deploy config and these docs. The agent first wrote a design plan:

- an aubergine-ink-on-lilac palette, with saffron as the only bright accent;
- status colours from verdigris, pistachio and mulberry;
- Bricolage Grotesque for headings and Instrument Sans for body text;
- one deliberate signature element: the lifecycle rail in the task drawer.

It then built the backend first, tested it, built the frontend, and reviewed real screenshots.

### What went wrong, and what was corrected

1. **The seed script crashed on its first run.** A helper passed `new=`/`old=` straight to the
   `TaskEvent` model, whose columns are `new_value`/`old_value`. The helper was fixed to map its
   arguments explicitly.
2. **The first seed data was unrealistic.** The dashboard showed 30 of 76 open tasks overdue and
   zero completions in the last two weeks. Two causes:
   - due dates were random regardless of status;
   - the status walk put the final move at three quarters of the way to the intended completion
     time, which pushed completions into earlier weeks.

   Both were rewritten so that about one open task in six is late, and completions land on their
   intended date across all eight weeks.
3. **The mobile layout overflowed.** At 390 px the overview panels ran past the screen edge. The
   eight-week chart's labels set a minimum width that the grid honoured. The fix: `min-width: 0` on
   the panels, plus a tighter chart on small screens.
4. **Links between tasks dropped the list's filters.** The drawer's blocker links were
   `<Link to="?task=ID">`, which replaces the whole query string, so filters on the list page were
   lost. They were replaced with a `useOpenTask()` hook that only changes the `task` parameter.
5. **Smaller fixes:**
   - Deleting a task as a non-manager raised a `Conflict` (409) where a `Forbidden` (403) was right.
   - Whitespace-only titles passed the length check because trimming happened after validation.
     The validators now trim first.
6. **Verification:**
   - The tests were also run against a real Postgres instance, not just SQLite. They passed, and
     boot-time seeding against Postgres was smoke-tested.
   - The first attempt at that smoke test failed because the test run had left users in the
     database, so "seed if empty" correctly skipped. Resetting the database fixed it. This was not
     a code bug.

### What I checked myself

> **Fill this in.** Before the review call, walk through at least: `lifecycle.py`,
> `services/tasks.py`, the bulk route in `routers/tasks.py`, `services/queries.py`, the alert
> query in `routers/insights.py`, and `db.py` (triggers and SQLite savepoints). Note anything you
> changed or would explain differently.
