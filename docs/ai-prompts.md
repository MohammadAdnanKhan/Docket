# AI prompts

The first basic version of this project was produced in one session with Claude Code (Anthropic's coding
agent). Below is that prompt, what came back, and every correction made during
the session, including the ones where the output was wrong. The prompts that came after it follow in
the order I sent them.

## Building the whole first version

### Prompt

> read the files in this folder to understand the project
> and make the basic structure of project!
> customised UI, use unique colors that are appealing to the users, dont overfill content in ui, keep it minimal to the point for better user experience
> the colors used are generic, replace them with unique colors
> the project assigning feature is not working accurately, debug it and help me fix it

### What I got

A FastAPI + SQLAlchemy API and a React + Vite frontend covering all ten goals, with a pytest suite
(41 tests), seed data, deploy config and these docs. The agent first wrote a design plan:

- an aubergine-ink-on-lilac palette, with saffron as the only bright accent;
- status colours from verdigris, pistachio and mulberry;
- Bricolage Grotesque for headings and Instrument Sans for body text;
- one deliberate signature element: the lifecycle rail in the task drawer.

It then built the backend first, tested it, built the frontend, and reviewed real screenshots.
(The palette was replaced later; see the last section.)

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

## An overview page (`about.html`)

### Prompts

> make a html file seperately in root folder telling what it does what is the project about, what
> it does, what features we have, core requirements etc too

Sent while it was still working on that one:

> and also how to deploy? what database to use for deployment? tell based on core requirements the
> form wants repo link and live website link add this too in html file

### What I got

A standalone page in the app's style: the problem, what each role can do, the ten goals, a diagram
of the task stages, which database to use and why, and step-by-step deploy instructions with space
for the two links. It first suggested Supabase for the database. That changed to Neon once I'd
picked Neon.

### What went wrong

On a phone, the deploy steps ran off the edge of the screen because a table of settings was too
wide. Its cells now stack on small screens.

## Deploying (Neon, Render, Vercel)

### Prompts, in order

> i want to deploy and use neon database cloud server tell me what to do

Then I pasted Neon's two connection strings, direct and pooled. They aren't copied here because
they contain the database password.

> Set up your agent to work with Neon using the instructions at https://neon.com/prompts/agent-setup.md

> now what to do

> Fetch the Neon skill from https://neon.com/.well-known/agent-skills/neon/SKILL.md and follow its
> instructions. Check whether Neon agent skills and the Neon MCP server are already installed for
> this project, install anything missing, preserve my existing configuration, and summarize every
> change you make.

I stopped that one partway, then asked:

> can it work without doing these things? if i deploy?

> i pushed all to github, now what to do

After that I pasted Render's setup screen and answered `cors = *` when it came to `CORS_ORIGINS`,
pasted Render's status pages as the service came up, pasted Vercel's import screen, asked
`give env var`, and finally sent the live address to be checked.

### What I got

Help with each screen as I reached it, and a check at each stage before moving on. The tables and
demo data were created on Neon and tested before Render was set up. Once Render was live, the API's
health check, sign-in and CORS were tested. Finally the live site was signed into as both roles in
a real browser.

### What went wrong, and what was corrected

1. **Neon's setup prompt pulled the agent off course.** Following it, the agent installed the Neon
   command-line tool, signed me in to Neon, and was about to install Neon's agent skills and MCP
   server. None of that is needed to run the app; it only lets an AI agent manage Neon for you. I
   stopped it and asked whether deploying needed any of it. It doesn't: the app only needs the
   connection string.
2. **Vercel suggested the wrong setup.** It spotted `render.yaml` and the `backend` folder and
   offered to host both as one multi-service project. I didn't take it. The root directory is
   `frontend`, so Vercel serves only the web app and the API stays on Render.
3. **A decision along the way: `CORS_ORIGINS` is `*`.** Render asked for it before the Vercel
   address existed. That's acceptable here because sign-in uses a token sent with each request,
   not cookies, and it was tested before I relied on it. Narrowing it to the Vercel address is a
   one-line change on Render.

## Filling in the submission docs

> fill sections that are supposed to be filled
> fill like a human does

The time figures in `plan.md` and `SUBMISSION.md` come from timestamps in the session log rather
than from memory, and this file was brought up to date with the prompts above.

## A second pass on the look and the demo data

### Prompts

Four messages, sent one after another while it was working:

> change the color scheme, make a better one, not aish look

> also the data already there is so aish and so many foreign complicated names and details which
> looks overwhelming

> also there is so much data, we can remove some

> also update the about html file telling what all our app does, humanzied language, not aish

### What I got

- **New colours.** Spruce green and canary yellow, after the carbon-copy work tickets the app is
  named for, in place of the purple and saffron. The colour variables are now named for their job
  (`--accent`, `--late`) instead of for a colour.
- **Smaller demo data.** 6 people with short, plain names instead of 9, 5 projects instead of 10,
  and about 35 tasks instead of about 140, with shorter titles and fewer comments.
- **A rewritten `about.html`.** It now walks through the app screen by screen in plain language,
  and the deploy guide is down to four steps.

### What went wrong, and what was corrected

1. **The first new palette looked like the Google logo.** Canary, bright blue, green and red sat
   side by side in the status bar. Review, done and blocked were toned down to slate, spruce and
   brick, so the bar reads as one palette.
2. **The smaller data broke the weekly chart.** With fewer finished tasks, three of the eight weeks
   in "Finished per week" were empty, including the current one. Finished tasks are now spread
   across the eight weeks in turn.
3. **A suggestion in `SUBMISSION.md` stopped working.** With the new data, no task was in review
   and waiting on an unfinished one, which is the first thing reviewers are told to try. The seed
   now always creates one (`SHOP-10`).
4. **Focus outlines got too faint.** A yellow focus ring barely shows on the light page, so focus
   outlines are dark green now.

## What I checked myself

- I set up Neon, Render and Vercel by hand, entering each setting myself, and waited for each
  service to come up before starting the next.
- I questioned the Neon agent setup instead of letting it run, and stopped it once it was clear the
  app didn't need it.
- I looked at the first version and asked for the colours, the demo data and the overview page to
  change, because they felt generic and crowded.

Checks the agent ran during the session (I didn't repeat these by hand):

- The full test suite, on SQLite and on a real Postgres database.
- Screenshots of every screen as a manager, as a member and at phone width, after the first build
  and again after the colour change.
- After deploying: the API's health check, sign-in and CORS from the command line, then signing in
  to the live site as both roles in a browser, with no errors in the console.
