# The Browser Act Script

How Friday does a web task from start to finish. The code is
`act_scripts/browser.py`, running on the shared engine in
`act_scripts/engine.py`. Friday starts it with the `browser_run_task` tool.

## Four kinds of task

Friday decides which kind a task is, and how much effort it needs.

| Kind | Where it runs | Usual effort |
|---|---|---|
| **Look up**: one fact or answer | Hidden browser (nothing opens) | Quick |
| **Research and compare**: several sources, cited | Hidden browser | Deep |
| **Do on a site**: sign in, fill a form, create, post… | The Browser panel, where you can watch | Guided |
| **Check a web page**: does it load and work, console errors | The Browser panel | Guided |

**You can override the effort.** Say "go deep" (or "be thorough") to get
Deep. Say "just do it quickly" to get Quick.

## Effort levels

- **Quick:** one lookup or one action. No plan is shown, but the page is
  still checked.
- **Guided:** a short plan, a check after every step, and the ask-first
  rule. Research reads at least 2 sources.
- **Deep:** everything in Guided, plus wider research (3 or more sources,
  with disagreements and how recent each source is). A **different
  model** reviews the final report.

## The steps

1. **Understand:** work out the kind, the effort, and what "done" will
   look like on the page. If something essential is missing, ask one
   question.
2. **Plan:** list numbered steps, each with what the page should show
   after it. The plan appears in the progress messages.
3. **Act:** do one action at a time, such as open a page, click, type,
   choose an option or press a key.
4. **Check:** after each action, read the page (address, title, text) and
   compare it with what was expected.
5. **Recover:** if a step fails, try up to 2 more times: wait, try another
   button, or go back. If it still fails, stop. Friday says where it got
   stuck and leaves the page open so you can see it.
6. **Ask first:** pause for your OK before any of the actions listed
   under "What Friday always asks about first".
7. **Report:** say what was done and give the proof (the confirmation
   text on the page, the final address, a screenshot). Also list the
   sources read and anything left to do.

**Step limit:** a task can take up to **30 steps**. After that, Friday
asks whether to continue.

## What Friday always asks about first

- Submitting **any** form.
- Paying or buying.
- Sending a message or an email.
- Posting anything publicly.
- Deleting something.
- Changing account settings.
- Accepting terms.

**One exception: a site's own search box.** Searching sends nothing
about you, so Friday doesn't ask first. The report says when this
happened, and you can tell Friday to ask for searches too.

**Cookie banners:** Friday picks "Reject" or "Necessary only" when
offered. If the only choice is "Accept", he asks you.

**How your answer is used:** when Friday pauses, he tells you exactly
what he's about to do (for example: click "Create repository" on
github.com, which would submit a form). Saying "yes" lets that one step
go ahead. "No" skips it. Anything else you say is taken as an
instruction.

## Rules Friday never breaks

- **Signing in:** only with the logins saved in Settings › Profile › Web
  passwords. Friday never types a password, never fills a password field
  and never asks for a password in chat. Captchas and 2-step codes are
  handed to you.
- **Research:** every fact comes from a page he actually read. Search
  snippets don't count. Any link in an answer that he didn't read is
  flagged.
- **Proof:** Friday never says "submitted", "booked" or "sent" unless the
  page on screen shows it. A "done" needs text copied from that page.
- **Where he reads:** reading happens in the hidden browser. The Browser
  panel opens only when a task needs hands on a page.
- **Staying on task:** he stays on the sites the task needs, and nothing
  is downloaded unexpectedly.
- **Permissions:** if Browser control, Web research or Sign in to
  websites is switched off in Settings › Permissions, Friday stops and
  says which switch is off.
- **Stopping:** pressing Stop on the "Friday is browsing" badge ends the
  task.

## Models

The script never names a model. Each step states what it needs, and
Friday's router picks the best fit from Settings › Keys & Connect:

| Step | What it needs |
|---|---|
| Understand | A fast model |
| Plan | A strong model |
| Browse (each action) | A strong model that's good at exact, tool-style answers |
| Report | A writing model |
| Review (Deep only) | A strong model, different from the one that wrote the report |

If a model fails, Friday moves to the next best one and notes it in the
progress messages. If only one model is set up, the review isn't
independent, and the report says so.

## Adding an Act Script for another panel

1. Subclass `engine.ActScript` and fill in these hooks: `kinds`,
   `blocked`, `understand`, `plan`, `observe`, `decide`,
   `ask_first_reason`, `execute`, `check`, `accept_done`, `report` and
   `review`.
2. Call `engine.run_task(script, ...)` from a tool.
3. Pausing, resuming, the 30-step cap, recovery, progress messages and
   model routing are already handled by the engine.
