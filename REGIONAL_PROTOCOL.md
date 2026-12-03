# Regional Protocol — What Each Step Does, and the Law It Obeys

This document is the binding contract for Friday's brain. Since
follow-up 31 a **Region** is a *step role* — Voice (chat), Thinking,
Planning, Coding, Verify, Review, Text Generation — not a Settings row.
The user no longer assigns models to jobs: every chat model added in
Settings → Keys & Connect sits in one pool, and `model_router.py` picks
the best fit for each step. The service rows (Research, Embedding, Image,
Video, Audio, Transcription) are still real Settings rows. Everything
below is written from the code as it stands — `model_router.py`,
`act_script.py`'s `region_pool`/`next_provider`/`call_model`, the
Sequential/Debate/Fan-Out pipelines, `agent_overlay.py`'s run loop, and
the panel's own store. If the code and this document ever disagree, the
code is wrong and gets fixed to match — unless the code change was
deliberate, in which case this file gets updated in the same change.

---

## Part I — The Seven Laws That Bind Every Step

### Law 1 — The Settings-Only Law
Settings → Keys & Connect is the **only** source of models and API keys.
There is no `.env` file, no environment-variable key (chat, Tavily or
embeddings) and no built-in model name anywhere — each call uses the
Settings entry's own key and its own model, never a substitute.

### Law 2 — The Router Law (one pool, best fit per step)
Every step draws from **one pool: every callable chat model in
Settings**, whichever storage bucket it was saved in
(`act_script.region_pool(role)`). `model_router.rank` orders that pool
for the step: (1) capability — chat models only, vision models when
images are attached, context length when known; (2) score —
`model_rank` standing, measured beating estimated; (3) health — the last
Check and this session's recent failures; (4) balanced cost/speed per
profile — *fast* for classify and chat replies, *strongest* for
thinking, planning, verify and review, *coding* (strong + tool calling)
for IDE work, *writing* for drafting; (5) independence (Law 6).
Scripts and pipelines name a role, never a model.

### Law 3 — The Honest-Fallback Law
When a model fails, Friday moves on to the **next best model in the
pool** and leaves a short note in the progress messages (*"Gemini Flash
didn't answer (rate limit) — switched to GPT-OSS"*): an IDE progress
line, or the Chat panel's status line. When no model is configured at
all, the run stops **before any call** with *"add a model in Settings →
Keys & Connect"*. When every model fails, the user sees what each one
said.

### Law 4 — The Evidence Law
Acceptance is judged from **real, host-gathered ground truth** (actual
file contents, actual tool exit codes), never from a model's claim that
the work is done. A model's confident prose is *never* evidence.

### Law 5 — The Rotation Law
`next_provider(role, after, exclude)` returns the best model for the step
that is not excluded and, where possible, not `after` (the previous
holder), so repeated steps — e.g. a Sequential run's per-step coder —
alternate between the strongest models instead of hammering one.

### Law 6 — The Separation Law (a Producer Never Judges Its Own Work)
No model may evaluate output it produced. This is enforced
*structurally*, by the scheduler, not by politeness in a prompt: the
Reviewer slot excludes every model that produced a step; Debate's Critic
and Adjudicator exclude the Author's provider (and each other) for the
round; Fan-Out's aggregator and reviewer exclude the workers. When there
are too few models to honor that, the step still runs and the run says
so plainly — and with **only one model**, every Act Script run opens
with *"Only one model is set up in Settings, so the same model reviews
its own work — reviews aren't independent."*

### Law 7 — The Secrecy Law
Credentials are stored encrypted, displayed masked, and **never echoed
into any prompt, log line, evidence record, or error message**. An error
about a key says its *name/label*, never its value.

---

## Part II — The Steps (and Service Rows), One by One

Steps 1–7 are roles the router fills from the one shared pool; "the row"
below means *the step*, and "empty pool" means *no chat model in Settings
at all*. Rows 8–13 are real Settings service rows.

### 1. Voice
**What the Settings row powers:** the floating circle's own chat — spoken
and typed conversation, plus the circle's tool-driven work (opening
panels/apps, environment awareness).

**Task:** be Friday's front door; answer conversationally; call tools
when the reply needs real actions.

**Obedience law:**
- SHALL draw only from Voice's own Settings entries.
- SHALL use its builtin-kind entries (Gemini/Groq/Mistral) for the full
  tool loop; custom (`generic_http`) entries serve as a last-resort
  **plain-text** tier and SHALL NOT pretend to tool capability.
- SHALL recognise instant local commands ("open settings", Ctrl+K,
  right-click quick-open) **before** any model call and open panels with
  zero latency — intelligence is not consumed for local UI acts.
- SHALL NOT answer engineering builds from Voice; those route to the
  pipelines below.

**Fail mode:** if Voice is empty, the circle fails honestly up front
(*"No model configured. Add a model in the Settings panel…"*). No
borrowing.

### 2. Thinking
**What the row powers:** first-touch understanding in every pipeline.
**Task:** hear the request first. In Act Script it returns the
**expanded professional specification** (what a senior engineer would
build before writing a line), the agreement **contract**, and any
**blocking clarifying questions** (clarifying first is mandatory;
assuming silently is forbidden). In the IDE chat it *classifies* each
message (small talk vs multi-step build).

**Obedience law:**
- SHALL expand the request into a concrete spec before any planning
  happens; the spec is what Planning sees verbatim.
- SHALL ask blocking questions *before* any coding (emits the real
  pause control tags when it does); coding must not precede answers.
- SHALL classify honestly — never escalate small talk into a build.
- SHALL NOT write code, touch files, or report results itself.

**Fail mode:** empty pool ⇒ the pipeline stops upfront with the Settings → Keys & Connect message.

### 3. Planning
**What the row powers:** the step table.
**Task:** read Thinking's expanded understanding and break it into
numbered, concrete **steps** (description + file hint), in dependency
order.

**Obedience law:**
- SHALL build steps only from Thinking's expansion — never invent a
  different target.
- SHALL keep steps small and single-purpose, with an honest file hint
  each.
- SHALL NOT embed fake acceptance criteria (the old mechanical
  `verify_command` field is removed); acceptance is the Verify Region's
  judgment of real evidence.
- SHALL NOT write files or execute anything itself.

**Fail mode:** empty pool ⇒ upfront Settings → Keys & Connect stop.

### 4. Coding
**What the row powers:** the per-step builder — and the IDE chat's own
fast loop.
**Task:** execute **one step at a time**, writing real files (whole-file
blocks or anchored `===EDIT:` patches). Its failures are heard as facts,
not prose.

**Obedience law:**
- THAT executing exactly one step per call; no scope creep.
- SHALL produce machine-usable output (`===FILE:`/`===EDIT:` blocks, or
  an explicit `NO_FILE_CHANGES` declaration when the step truly needs
  none); confident prose without blocks is treated as a *failed* step.
- SHALL accept one **bounded fix-forward** retry per failed step —
  exactly one attempt, fed the real failure text — never a silent loop.
- SHALL NOT judge its own step (Verify judges), and SHALL NOT be the
  final Reviewer of the run it coded.
- SHALL serve ordinary IDE chat directly through the shared pool (the fast
  path), with the strict IDE-only tool allow-list.

**Fail mode:** empty pool ⇒ upfront Settings → Keys & Connect stop; zero-write with no
declaration ⇒ step failure before any verify call.

### 5. Verify  *(the newest Region)*
**What the row powers:** per-step acceptance.
**Task:** after each step's execution, read the **host-gathered ground
truth** — the real current file contents written that step, or the
explicit fact that nothing was written — and decide `verified: true|false`
against *this* step's own description, citing one evidence sentence.

**Obedience law:**
- SHALL judge only the evidence in front of it; it receives no chat
  history, no plans beyond the step contract.
- SHALL answer in the expected JSON verdict form; an unusable verdict is
  treated as a failed verification (a pass must be a real, parseable
  verdict — never a default).
- SHALL still defer to host-side execution facts: a write that errored,
  a step that produced no blocks, or an ambiguous edit anchor fails the
  step **before** Verify is consulted — those are tool-recorded facts,
  not judgments.
- SHALL re-verify a step after its one fix-forward, on the freshly
  re-gathered evidence — exactly one retry, in the same step.
- SHALL NOT write files, execute commands, or propose fixes itself —
  it is a judge, not a builder.

**Fail mode:** empty pool ⇒ upfront Settings → Keys & Connect stop (Sequential refuses to
run at all); transport failure ⇒ the step fails honestly.

### 6. Review
**What the row powers:** the final verdict of a run (Sequential), plus
the judgment slots of Debate (Critic, Adjudicator, final cold read) and
Fan-Out aggregation judgment.
**Task:** look at the run's whole evidence log — every step's
description, status, verify verdict *and* the verifier's raw evidence
text, plus the real current file contents of everything written — and
return one verdict (`done | local_bug | needs_more_tools | bad_request`)
with a short report.

**Obedience law:**
- SHALL judge from the same host-provided evidence (real file contents;
  the marker *"(no files were written)"* when a run wrote nothing).
- SHALL respect Law 6: never review what it just coded — the scheduler
  guarantees a different provider; if only one model exists in both
  pools it must still be a *different role/context*, and the run log
  must show it.
- SHALL NOT rewrite the work; a `local_bug` verdict reports what's wrong
  and trusts the next iteration's Coding Region to fix it.
- Since the host **done-veto is removed**, Review's verdict stands — it
  may not be overruled by a code shortcut, and consequently it must be
  faithful to evidence, not to optimism.

**Fail mode:** empty pool ⇒ upfront Settings → Keys & Connect stop; unparseable verdict ⇒
honest neutral result, never a forced pass.

### 7. Text Generation
**What the row powers:** the Debate Author (whole-artifact drafting and
revision).
**Task:** take a brief, draft the complete artifact cold, then revise
*against a Critic's written issue list* — addressing every BLOCKING
issue and either fixing or explicitly declining every MAJOR one.

**Obedience law:**
- SHALL revise against the Critic's real bullet points, never "improve"
  in the abstract.
- SHALL respect Law 6: it never critiques its own draft — the Critic
  is a strong-profile pick that excludes the Author's provider.
- SHALL NOT judge its own revision (the Adjudicator does) and SHALL NOT
  loop — the round cap and the Adjudicator's DONE verdict bound it.

**Fail mode:** draft failure ⇒ honest run abort with the Author's real
error; empty pool ⇒ honest stop.

### 8. Research
**What the row powers:** grounded web search for tools and the Pipeline.
**Task:** return real results with real URLs (Tavily), so claims can be
checked.

**Obedience law:**
- SHALL use the Settings entry for its `tavily` check kind; an
  environmental `TAVILY_API_KEY` seed may prime it (non-model
  convenience), but Settings entries take precedence.
- SHALL return genuine source links; fabricated URLs are the worst
  violation this Region can commit.
- SHALL NOT summarize in place of citing — evidence first.

### 9. Embedding
**What the row powers:** memory recall (semantic search over everything
Friday has remembered).
**Task:** turn text into vectors so `memory.recall` can find semantically
related notes.

**Obedience law:**
- SHALL use only its own Settings entries (Gemini/Mistral embedding
  models); env seeds may prime them, Settings wins.
- SHALL degrade honestly — no embedding backend available means memory
  recall falls back to literal text search (logged as such), never a
  hallucinated match.

### 10. Image Generation  ·  11. Video Generation
**What the rows power:** the local quiet-media renderers (deterministic
Pillow/imageio studies) attached to those panels.
**Obedience law (special):** these renderers are **not** AI providers
and **must never be described as AI image/video generation**. They
produce deterministic local art/motion studies; they claim exactly what
they are, no more.

### 12. Audio Generation
**What the row powers:** Piper local TTS (Friday's spoken replies).
**Obedience law:** SHALL speak exactly the reply text after cue-stripping
(stage directions are timing, not spoken words); SHALL degrade to
silent-text honestly when the voice model is unavailable.

### 13. Transcription
**What the row powers:** faster-whisper local speech-to-text (the
circle's ear).
**Obedience law:** SHALL transcribe exactly what arrived; long or
action-sounding spoken commands go through the spoken-confirm step
before execution; SHALL NOT treat notepad/style dictation artifacts as
keywords invented on the fly.

---

## Part III — Who May Run What (Eligibility, Up Front)

| Pipeline / surface | Needs | Profiles used |
|---|---|---|
| Sequential Rotation | ≥ 1 chat model (≥ 2 for an independent review) | strong (Thinking, Planning, Verify, Review), coding (steps) |
| Fan-Out | ≥ 1 chat model (≥ 2 for independent workers) | strong |
| Debate | ≥ 1 chat model (≥ 3 for a fully independent critic and adjudicator) | strong, writing (Author) |
| Classify (which pipeline) | ≥ 1 chat model | fast |
| IDE chat fast loop | ≥ 1 chat model | coding |
| Circle and Chat panel | ≥ 1 chat model | fast (vision when images are attached) |

With no chat model in Settings, every pipeline stops with the
"add a model in Settings → Keys & Connect" message **before a single call
is spent**.

## Part IV — The Scheduler's Two Structural Guarantees

1. **One pool, ranked per step.** `region_pool(role)` is every callable
   chat model in Settings, ranked by `model_router`; `call_model` tries
   the chosen model first, then the rest in rank order, each with its own
   model only, noting each switch in the progress messages.
2. **Separation is scheduling, not policy.** Producers are excluded from
   the Reviewer slot by provider id; Debate's round Critic excludes the
   Author and the Adjudicator. When the pool is too small, separation
   degrades visibly (the run header and a progress note say so) rather
   than silently breaking.

---

*This protocol is enforced by `model_router.py`, `act_script.py`, `agent_overlay.py`,
`settings_store.py`, `settings_panel.py`, and named in the batteries
(`test_act_script.py` pool/rotation/verify pins, `test_model_router.py`,
`test_instant_panel_open.py`,
`test_settings_panel.py`, `test_settings_panel_calls_work.py`). Behavior
that drifts from this file without updating it is a bug twice: once in
code, once in the record.*
