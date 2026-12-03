"""The Act Script engine every panel script runs on.

One task goes through the same seven steps whatever panel it belongs to:

    Understand -> Plan -> Act -> Check -> Recover -> Ask first -> Report

A panel script (act_scripts/browser.py is the first) supplies the parts
that are specific to its panel -- what kinds of task it knows, how to look
at the current state, which actions exist, what counts as risky -- by
subclassing `ActScript`. This module owns everything shared:

* the three effort levels (Quick, Guided, Deep) and the user's override
  ("go deep", "just do it quickly");
* the step loop: one short model call decides ONE action, the script runs
  it, the result is checked, failures get up to MAX_RETRIES recovery tries;
* the 30-step cap, after which the run pauses and asks whether to go on;
* pausing to ask the user (a missing detail, an ask-first action, the cap)
  and resuming the same run with their answer;
* a progress message per step, naming the model that did it;
* model calls through act_script / model_router -- a script states what a
  step NEEDS (a role such as "understand", "planning", "browse"), never
  which model; the router picks, and fails over with a short note.

Nothing here raises to the caller: run_task() always returns plain text
for Friday to relay.
"""
from __future__ import annotations

import itertools
import re
import threading
import time
from dataclasses import dataclass, field

QUICK, GUIDED, DEEP = "quick", "guided", "deep"
LEVELS = (QUICK, GUIDED, DEEP)
LEVEL_LABELS = {QUICK: "Quick", GUIDED: "Guided", DEEP: "Deep"}

MAX_STEPS = 30          # actions per task before asking whether to continue
MAX_RETRIES = 2         # recovery tries after a step fails, then stop
RUN_TTL = 2 * 3600      # a paused run can be resumed for this long
MAX_PLAN_STEPS = 12

# The user's own words beat Friday's pick of effort level.
_DEEP_RE = re.compile(
    r"\b(go deep|deep[- ]dive|dig deep(er)?|be thorough|thoroughly|in[- ]depth|"
    r"take your time|deep research|do it properly|full research)\b", re.I)
_QUICK_RE = re.compile(
    r"\b(just do it quickly|do it quickly|quickly|real quick|quick one|keep it quick|"
    r"be quick|just do it|no need to plan|don'?t overthink)\b", re.I)

_YES_RE = re.compile(
    r"^\s*(y|yes|yeah|yep|yup|ok|okay|sure|go|go ahead|go for it|do it|do that|"
    r"proceed|approved?|confirm(ed)?|continue|carry on|keep going|go on|fine|"
    r"alright|all right|sounds good|please do|yes please|submit it|send it|"
    r"install( it| the framework)?|"
    r"overwrite( it)?|replace( it)?|update( it)?|make the change)\b", re.I)
_NO_RE = re.compile(
    r"^\s*(n|no|nope|nah|don'?t|do not|stop|cancel|abort|never ?mind|wait|hold on|"
    r"leave it|skip( it)?)\b", re.I)


def detect_override(text):
    """"deep" / "quick" when the user asked for that effort, else ""."""
    text = str(text or "")
    if _DEEP_RE.search(text):
        return DEEP
    if _QUICK_RE.search(text):
        return QUICK
    return ""


def is_yes(answer):
    answer = str(answer or "")
    return bool(_YES_RE.search(answer)) and not _NO_RE.search(answer)


def is_no(answer):
    return bool(_NO_RE.search(str(answer or "")))


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
@dataclass
class Action:
    """One step the model wants to take."""
    kind: str
    args: dict = field(default_factory=dict)
    expect: str = ""        # what the page/state should show afterwards
    why: str = ""
    ask_first: str = ""     # the model's own "this needs the user's OK" flag
    plan_step: int = 0
    last_ok: bool | None = None   # the model's verdict on the previous step

    def short(self):
        bits = [f"{k}={str(v)[:60]!r}" for k, v in self.args.items() if v not in ("", None)]
        return f"{self.kind}({', '.join(bits)})"


@dataclass
class Outcome:
    """What running an Action did."""
    ok: bool
    text: str = ""
    stop: str = ""          # non-empty: stop the whole run (user pressed Stop, ...)
    pause: str = ""         # non-empty: pause and ask the user this
    data: dict = field(default_factory=dict)


@dataclass
class Run:
    id: str
    panel: str
    task: str
    kind: str = ""
    level: str = ""
    level_reason: str = ""
    override: str = ""
    done_when: str = ""
    plan: list = field(default_factory=list)
    info: dict = field(default_factory=dict)      # script-specific (start url, sites...)
    steps_used: int = 0
    step_budget: int = MAX_STEPS
    failures: int = 0
    log: list = field(default_factory=list)       # one dict per executed action
    notes: list = field(default_factory=list)     # user answers / engine notes for the model
    sources: list = field(default_factory=list)   # pages actually read (research)
    pending: Action | None = None                 # an action waiting for the user's OK
    pending_reason: str = ""
    approved: Action | None = None                # the action the user just OK'd
    question: str = ""
    status: str = "running"   # running / paused / done / stuck / stopped / failed
    stuck: str = ""
    finish: dict = field(default_factory=dict)    # the model's "done" action args
    models: dict = field(default_factory=dict)    # step name -> model label
    degraded_review: bool = False
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Paused runs, by id
# ---------------------------------------------------------------------------
_RUNS: dict[str, Run] = {}
_RUNS_LOCK = threading.Lock()
_COUNTER = itertools.count(1)


def _new_id(prefix):
    return f"{prefix}-{int(time.time()) % 100000:05d}{next(_COUNTER):02d}"


def _store(run):
    run.updated = time.time()
    with _RUNS_LOCK:
        for rid in [k for k, r in _RUNS.items() if time.time() - r.updated > RUN_TTL]:
            _RUNS.pop(rid, None)
        _RUNS[run.id] = run


def _take(run_id):
    with _RUNS_LOCK:
        run = _RUNS.get(str(run_id or "").strip())
        if run is not None and time.time() - run.updated > RUN_TTL:
            _RUNS.pop(run.id, None)
            return None
        return run


def _drop(run):
    with _RUNS_LOCK:
        _RUNS.pop(run.id, None)


def paused_runs():
    """Ids of runs waiting for an answer (newest first) -- for tests/UI."""
    with _RUNS_LOCK:
        return [r.id for r in sorted(_RUNS.values(), key=lambda r: -r.updated)
                if r.status == "paused"]


# ---------------------------------------------------------------------------
# Models (needs only -- the router picks)
# ---------------------------------------------------------------------------
def _act():
    import act_script  # lazy: heavy, and imports settings_store
    return act_script


def ask_model(run, step, role, system, user, exclude=None, max_tokens=None):
    """One short model call for `step` (a display name like "Plan"), by
    `role` (what the step needs). Returns act_script.CallResult; records
    which model did the step for the report. max_tokens: an explicit
    output cap for steps whose reply carries whole-file content."""
    act = _act()
    provider, degraded = act.next_provider(role, exclude=exclude)
    if provider is None:
        return act.CallResult(ok=False, error=act._NO_PROVIDER_MSG)
    res = act.call_model(role, provider, system, user, exclude=exclude,
                         max_tokens=max_tokens)
    if res.ok:
        run.models[step] = act.provider_label(role, res.provider)
        if degraded and exclude:
            run.degraded_review = True
    return res


def ask_json(run, step, role, system, user, exclude=None, max_tokens=None):
    """ask_model, parsed as JSON; retries with stricter JSON nudges (and
    rotates away from a broken/truncating provider if another is available).
    Returns (dict_or_None, CallResult)."""
    act = _act()
    res = ask_model(run, step, role, system, user, exclude=exclude,
                    max_tokens=max_tokens)
    run.info["_last_raw_reply"] = res.text if res else ""
    if not res.ok:
        return None, res
    data = act._extract_json(res.text)
    if isinstance(data, dict):
        return data, res
    if stop_requested():
        return None, act.CallResult(ok=False, error="stopped by the user")
    strict_nudge = (
        "\n\nYour last reply wasn't valid JSON (or was truncated mid-string). "
        "Reply with ONLY a single valid JSON object -- properly escape all "
        "quotes/newlines inside strings, no markdown fences, no commentary."
    )
    retry = ask_model(run, step, role, system, user + strict_nudge,
                      exclude=exclude, max_tokens=max_tokens)
    run.info["_last_raw_reply"] = retry.text if retry else ""
    if not retry.ok:
        return None, retry
    data = act._extract_json(retry.text)
    if isinstance(data, dict):
        return data, retry
    if stop_requested():
        return None, act.CallResult(ok=False, error="stopped by the user")
    # Third chance on a different provider when available (avoids aborting a
    # multi-step build because one provider truncated or mangled JSON).
    if retry.provider:
        alt_excl = set(exclude or ()) | {retry.provider}
        alt = ask_model(run, step, role, system, user + strict_nudge,
                        exclude=alt_excl, max_tokens=max_tokens)
        if alt.ok:
            run.info["_last_raw_reply"] = alt.text or ""
            alt_data = act._extract_json(alt.text)
            if isinstance(alt_data, dict):
                return alt_data, alt
    return None, retry


_MANUAL_STOP = threading.Event()


def request_stop():
    """Signal active ActScript runs (including direct modal resumes) to stop."""
    _MANUAL_STOP.set()


def clear_stop():
    _MANUAL_STOP.clear()


def stop_requested():
    if _MANUAL_STOP.is_set():
        return True
    try:
        return _act()._stop_requested()
    except Exception:  # noqa: BLE001
        return False


def progress(run, text, step=""):
    """One progress message (the Chat panel's status line or the IDE chat),
    with the model that did `step` when there was one. Never raises, and
    stays silent once the user has clicked Stop."""
    if stop_requested():
        return
    text = str(text or "").strip().replace("\n", " ")
    if not text:
        return
    who = run.models.get(step, "") if step else ""
    line = f"{text[:140]} · {who}" if who else text[:170]
    try:
        _act().note_route(line)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# What a panel script provides
# ---------------------------------------------------------------------------
class ActScript:
    """Subclass per panel. Every hook gets the Run; none should raise
    (the engine guards them anyway)."""
    panel = "panel"
    tool_name = "run_task"          # the tool Friday calls, for resume hints
    kinds: dict = {}                # kind -> {"label": ..., "level": default level}

    # -- gates --------------------------------------------------------------
    def blocked(self, run):
        """A clear stop message when a needed permission is off, else ""."""
        return ""

    # -- Understand / Plan ---------------------------------------------------
    def understand(self, run):
        """Set run.kind, run.level (+reason), run.done_when, run.info; set
        run.question to ask one essential question first. Return "" or an
        error message that ends the run."""
        raise NotImplementedError

    def plan(self, run):
        """A list of {"do": ..., "expect": ...} for Guided/Deep runs."""
        return []

    def on_understand_answer(self, run, question, answer):
        """Optional hook called when the user answers an understand-stage
        clarification modal before planning begins."""
        return ""

    def build_modal(self, run, question, pending=None, reason=""):
        """Optional hook returning a structured Pop Modal dict for IDE chat
        when this script pauses (clarification, framework install, or choice)."""
        return None

    # -- the loop -------------------------------------------------------------
    def observe(self, run):
        """The current state, as a dict the other hooks understand."""
        return {}

    def decide(self, run, state):
        """The next Action (one model call)."""
        raise NotImplementedError

    def ask_first_reason(self, run, action, state):
        """Why `action` needs the user's OK first ("" when it doesn't)."""
        return ""

    def ask_first_question(self, run, action, reason, state):
        return f"May I {reason}?"

    def execute(self, run, action):
        """Run `action`; an Outcome."""
        raise NotImplementedError

    def check(self, run, action, outcome, state):
        """(ok, note) -- does the state after the action look right?"""
        return outcome.ok, ""

    def accept_done(self, run, action, state):
        """(ok, why_not) for a "done" action: is there real evidence?"""
        return True, ""

    # -- Report -----------------------------------------------------------------
    def report(self, run, state):
        raise NotImplementedError

    def review(self, run, report_text):
        """Deep only: (report_text, review_line) after a different model's
        review."""
        return report_text, ""


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------
def run_task(script, task="", effort="auto", resume_id="", answer=""):
    """Start a task, or resume a paused one with the user's answer."""
    clear_stop()
    try:
        if str(resume_id or "").strip():
            return _resume(script, resume_id, answer)
        return _start(script, task, effort)
    except Exception as exc:  # noqa: BLE001 -- a tool never raises
        return f"{script.panel.title()} task error: {exc}"


_EMPTY_TASK_PROMPTS = {
    "browser": "Tell me what to do on the web (the task, in full).",
    "dev": "Tell me what to build in the workspace (the task, in full).",
    "ide": "Tell me what to do in the workspace (the task, in full).",
    "todo": "Tell me what to do with your tasks (the task, in full).",
}


def _start(script, task, effort):
    task = str(task or "").strip()
    if not task:
        return _EMPTY_TASK_PROMPTS.get(
            getattr(script, "panel", ""),
            f"Tell me what to do in {getattr(script, 'panel', 'this panel')} (the task, in full).",
        )
    run = Run(id=_new_id(script.panel[:1] or "t"), panel=script.panel, task=task)
    effort = str(effort or "auto").strip().lower()
    run.override = detect_override(task) or (effort if effort in LEVELS else "")

    stop = script.blocked(run)
    if stop:
        return stop

    err = script.understand(run)
    if err:
        return err
    if stop_requested():
        return "Stopped: you pressed Stop."
    if run.override:
        run.level = run.override
        run.level_reason = "you asked for it"
    if run.level not in LEVELS:
        run.level = script.kinds.get(run.kind, {}).get("level", GUIDED)
    stop = script.blocked(run)          # now that the kind is known
    if stop:
        return stop

    if run.question and run.info.get("defer_understood_until_clarified"):
        progress(
            run,
            "Analysed request — opening clarification modal to confirm scope, design vibe & stack",
            "Understand",
        )
        return _pause(script, run, run.question)

    label = script.kinds.get(run.kind, {}).get("label", run.kind)
    progress(run, f"Understood: {label}, {LEVEL_LABELS[run.level]} — "
                  f"done when {run.done_when or 'the task is finished'}", "Understand")
    if run.question:
        return _pause(script, run, run.question)
    _make_plan(script, run)
    if stop_requested():
        return "Stopped: you pressed Stop."
    return _drive(script, run)


def _make_plan(script, run):
    if run.level == QUICK or run.plan or stop_requested():
        return
    try:
        steps = script.plan(run) or []
    except Exception:  # noqa: BLE001
        steps = []
    if stop_requested():
        return
    run.plan = steps[:MAX_PLAN_STEPS]
    if run.plan:
        listed = "; ".join(f"{i}. {s.get('do', '')}" for i, s in enumerate(run.plan, 1))
        progress(run, f"Plan: {listed}", "Plan")


def _resume(script, resume_id, answer):
    run = _take(resume_id)
    if run is None:
        return (f"There's no paused {script.panel} task with id {resume_id!r} (it finished "
                "or expired). Start it again with the full task.")
    answer = str(answer or "").strip()
    if not answer:
        return f"Still waiting on: {run.question}\nPass the user's answer as `answer`."
    stop = script.blocked(run)
    if stop:
        _drop(run)
        return stop
    run.status = "running"
    question, run.question = run.question, ""
    run.notes.append(f"You asked the user: {question} -- they answered: {answer}")

    if run.pending is not None:                       # an ask-first action
        action, run.pending = run.pending, None
        reason, run.pending_reason = run.pending_reason, ""
        if is_yes(answer):
            run.approved = action
            progress(run, f"OK'd by you — going ahead: {reason}")
        else:
            run.notes.append(f"The user did NOT approve this ({reason}): {action.short()}. "
                             "Don't do it. Follow what they said instead, or finish.")
            if is_no(answer) and len(answer.split()) <= 3:
                run.status = "stopped"
                run.stuck = f"you said not to {reason}"
                return _finish(script, run)
    elif run.info.pop("_cap_question", False):        # the 30-step cap
        if is_yes(answer):
            run.step_budget = run.steps_used + MAX_STEPS
            progress(run, f"Continuing — up to {MAX_STEPS} more steps")
        else:
            run.status = "stopped"
            run.stuck = f"stopped at the {run.steps_used}-step limit, as you asked"
            return _finish(script, run)
    elif run.info.pop("_understand_question", False):  # a missing detail
        run.task = f"{run.task}\n(The user added: {answer})"
        hook_err = _guard(lambda: script.on_understand_answer(run, question, answer), "")
        if hook_err:
            _drop(run)
            return hook_err
        if stop_requested():
            _drop(run)
            return "Stopped: you pressed Stop."
        err = script.understand(run) if not run.kind else ""
        if err:
            _drop(run)
            return err
        if stop_requested():
            _drop(run)
            return "Stopped: you pressed Stop."
        if run.override:
            run.level = run.override
        if run.question:                               # still missing something
            return _pause(script, run, run.question)
        _make_plan(script, run)
        if stop_requested():
            _drop(run)
            return "Stopped: you pressed Stop."
    return _drive(script, run)


def _pause(script, run, question, pending=None, reason=""):
    run.status = "paused"
    run.question = str(question).strip()
    run.pending = pending
    run.pending_reason = reason
    if pending is None and not run.steps_used and not run.plan:
        run.info["_understand_question"] = True
    _store(run)
    modal = _guard(
        lambda: script.build_modal(run, run.question, pending=pending, reason=reason),
        None,
    )
    if isinstance(modal, dict):
        try:
            import ide_build_notes
            ide_build_notes.set_pending_modal(modal)
        except Exception:  # noqa: BLE001
            pass
    what = "Before going on I need the user's OK." if pending is not None else "I need to ask the user."
    return (f"PAUSED ({script.panel} task {run.id}, {run.steps_used} steps so far). {what}\n"
            f"Ask the user: {run.question}\n"
            f"When they answer, call {script.tool_name}(resume_id=\"{run.id}\", "
            f"answer=\"<their exact words>\"). Don't do this step any other way.")


def _drive(script, run):
    retries_note = ""
    next_state = None           # the page read during Check doubles as the next state
    while True:
        if stop_requested():
            run.status, run.stuck = "stopped", "you pressed Stop"
            break
        if run.steps_used >= run.step_budget:
            run.info["_cap_question"] = True
            return _pause(script, run,
                          f"I've used {run.steps_used} steps on this and it isn't finished yet "
                          f"({_where(run)}). Keep going for up to {MAX_STEPS} more steps?")

        state = next_state if next_state is not None else _guard(lambda: script.observe(run), {})
        next_state = None
        if run.approved is not None:                  # the user just OK'd this one
            action, run.approved = run.approved, None
            approved = True
        else:
            approved = False
            action = _guard(lambda: script.decide(run, state), None)
            if action is None:
                run.status = "failed"
                run.stuck = run.info.pop("_decide_error", "") or "no model could decide the next step"
                break

        # The model's verdict on the previous step is part of Check.
        # A "done" claim never resets the recovery counter: otherwise a
        # model that keeps re-claiming done while the evidence gate keeps
        # refusing would spin forever (each claim cancels the refusal
        # count, and refusals burn no steps).
        if action.last_ok is False and run.log and run.log[-1].get("ok"):
            run.log[-1]["ok"] = False
            run.log[-1]["note"] = "the page didn't show what was expected"
            run.failures += 1
        elif (action.last_ok is True and action.kind != "done"
              and run.log and run.log[-1].get("ok")):
            run.failures = 0
        if run.failures > MAX_RETRIES:
            run.status = "stuck"
            run.stuck = run.log[-1].get("note") or run.log[-1].get("result", "")[:200]
            break

        if action.kind == "ask":
            question = str(action.args.get("question") or "").strip() or "How should I go on?"
            return _pause(script, run, question)
        if action.kind == "stuck":
            run.status = "stuck"
            run.stuck = str(action.args.get("reason") or "couldn't find a way forward")
            break
        if action.kind == "done":
            ok, why_not = _guard(lambda: script.accept_done(run, action, state), (False, "check failed"))
            if ok:
                run.status = "done"
                run.finish = dict(action.args)
                break
            run.failures += 1
            run.notes.append(f"You said the task was done, but: {why_not}. Look again.")
            progress(run, f"Not done yet — {why_not}")
            if run.failures > MAX_RETRIES:
                run.status, run.stuck = "stuck", f"couldn't show proof it was done ({why_not})"
                break
            continue

        if not approved:
            reason = _guard(lambda: script.ask_first_reason(run, action, state), "")
            if reason:
                question = _guard(lambda: script.ask_first_question(run, action, reason, state),
                                  f"May I {reason}?")
                progress(run, f"Waiting for your OK: {reason}")
                return _pause(script, run, question, pending=action, reason=reason)

        if run.plan and run.level != QUICK and action.plan_step:
            progress(run, f"Step {action.plan_step}/{len(run.plan)}: {action.why or action.short()}",
                     "Browse")
        else:
            progress(run, action.why or action.short(), "Browse")

        outcome = _guard(lambda: script.execute(run, action), Outcome(False, "the step crashed"))
        run.steps_used += 1
        entry = {"n": run.steps_used, "action": action.short(), "kind": action.kind,
                 "expect": action.expect, "result": str(outcome.text)[:600], "ok": outcome.ok,
                 "approved": approved}
        run.log.append(entry)
        if outcome.stop:
            run.status, run.stuck = "stopped", outcome.stop
            break
        if outcome.pause:
            return _pause(script, run, outcome.pause)

        after = _guard(lambda: script.observe(run), {}) if outcome.ok else state
        ok, note = _guard(lambda: script.check(run, action, outcome, after), (outcome.ok, ""))
        entry["ok"] = bool(ok)
        next_state = after if outcome.ok else None
        if note:
            entry["note"] = note
        if ok:
            run.failures = 0 if action.expect == "" else run.failures
        else:
            run.failures += 1
            retries_note = (f"recovery try {run.failures} of {MAX_RETRIES}"
                            if run.failures <= MAX_RETRIES else "out of retries")
            progress(run, f"That didn't work ({note or outcome.text[:80]}) — {retries_note}")
            if run.failures > MAX_RETRIES:
                run.status = "stuck"
                run.stuck = note or str(outcome.text)[:200]
                break
    return _finish(script, run)


def _guard(fn, fallback):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        if fallback is None:
            return None
        if isinstance(fallback, Outcome):
            return Outcome(False, f"{fallback.text}: {exc}")
        return fallback


def _where(run):
    last = run.log[-1]["action"] if run.log else "nothing yet"
    return f"last step: {last}"


def _finish(script, run):
    _drop(run)
    state = _guard(lambda: script.observe(run), {})
    text = _guard(lambda: script.report(run, state), "") or "(no report)"
    review_line = ""
    if run.level == DEEP and run.status == "done":
        text, review_line = _guard(lambda: script.review(run, text), (text, ""))
    label = script.kinds.get(run.kind, {}).get("label", run.kind or "task")
    head = {"done": "Done", "stuck": "Stopped — stuck", "stopped": "Stopped",
            "failed": "Couldn't run"}.get(run.status, run.status.title())
    lines = [f"{head}: {label} ({LEVEL_LABELS.get(run.level, run.level)}, "
             f"{run.steps_used} step{'s' if run.steps_used != 1 else ''})"]
    if run.stuck and run.status != "done":
        lines.append(f"Why: {run.stuck}")
    lines.append(text.strip())
    if review_line:
        lines.append(review_line)
    if run.models:
        lines.append("Models: " + " · ".join(f"{k}: {v}" for k, v in run.models.items()))
    return "\n".join(line for line in lines if line)
