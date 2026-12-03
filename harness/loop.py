"""The harness loop: ONE tool-use loop for every model Friday talks to.

    model call -> parse (native calls + any markup calls) -> approve ->
    execute through agent_tools.call_tool (timeouts, no repeats, parallel
    reads) -> record -> fit context -> next model call ... until the model
    answers in plain text, the user presses Stop, or a budget runs out.

If a model fails mid-task the run moves to the next model in the plan
and CARRIES THE WORK FORWARD: the new model sees every call already made
and its result, so nothing that already happened is done twice.
"""
from __future__ import annotations

import contextvars
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from . import adapters, approval, context, markup, registry, tool_packs
from .adapters import CONNECTIVITY_ERROR_TAG, ProviderError, Stopped
from .registry import ToolCall, ToolResult
from .trace import Trace, redact
import friday_bus

EMPTY_REPLY_TEXT = ("The model finished without any text in its reply — say "
                    "'continue' and I'll pick it up from here.")


# ---------------------------------------------------------------------------
# Canonical history
# ---------------------------------------------------------------------------
class Item:
    """user (the request), note (a harness message to the model), summary
    (folded earlier work)."""

    def __init__(self, kind, content):
        self.kind = kind
        self.content = content


class Step:
    """One assistant turn: what it said, the calls it made, their results."""
    kind = "step"

    def __init__(self, text="", calls=None, results=None, raw=None, mode="native"):
        self.text = text or ""
        self.calls = list(calls or [])
        self.results = list(results or [])
        self.raw = dict(raw or {})
        self.mode = mode
        self.result_cap = registry.RESULT_CAP_CHARS


class History:
    def __init__(self, prompt):
        self.items = [Item("user", prompt)]

    def note(self, text):
        self.items.append(Item("note", text))

    def steps(self):
        return [i for i in self.items if i.kind == "step"]

    def results(self):
        return [r for s in self.steps() for r in s.results]


# ---------------------------------------------------------------------------
# Configuration / results
# ---------------------------------------------------------------------------
@dataclass
class Budget:
    max_steps: int = 12            # model calls
    max_tool_calls: int = 60
    max_seconds: float = 600.0
    max_tokens: int = 400_000      # prompt+completion, as reported by providers
    context_chars: int = 60_000    # canonical history size before compaction
    read_timeout_s: float = adapters.READ_TIMEOUT_S

    @classmethod
    def chat(cls):
        return cls()

    @classmethod
    def ide(cls):
        return cls(max_steps=40, max_tool_calls=200, max_seconds=1800.0,
                   max_tokens=2_000_000, context_chars=150_000, read_timeout_s=180)


@dataclass
class RunConfig:
    system: str
    prompt: object
    plan: list
    ide_scoped: bool = False
    tools_enabled: bool = True
    smart_tool_routing: bool = True
    exclude_tools: tuple = ()
    budget: Budget = field(default_factory=Budget)
    surface: str = "chat"
    stop_check: object = None          # () -> bool
    on_route_note: object = None       # (text) -> None
    on_thought: object = None          # (text) -> None   text said beside tool calls
    on_text_delta: object = None       # (delta_text) -> None   live SSE token stream
    on_stream_reset: object = None     # () -> None   clear intermediate stream buffer
    entry_gate: object = None          # (label) -> skip message | None
    entry_report: object = None        # (label, ok, error) -> None
    approver: object = None            # (tool, args) -> True/False/None
    label_of: object = None            # (entry) -> str


@dataclass
class RunResult:
    ok: bool
    text: str = ""
    errors: list = field(default_factory=list)      # [(label, friendly error)]
    answered_by: str = ""
    entry_id: str = ""
    steps: int = 0
    tool_calls: int = 0
    tokens: int = 0
    stopped: bool = False
    stop_reason: str = ""
    trace_path: str = ""
    results: list = field(default_factory=list)


# Requests that want Friday to DO something -- used to push a model that
# announces an action without making the call (the "lazy stall").
_ACTION_REQUEST_RE = re.compile(
    r"\b(build|creat|make|writ|implement|fix|delet|rename|mov|copy|open|run|execut|"
    r"generat|add|remov|edit|chang|updat|scaffold|install|set ?up|deploy|refactor|"
    r"sign ?(?:in|up|into)|log ?(?:in|into)|login|register|search|look up|find|"
    r"check|navigate|go to|visit|download|email|send|book|order)\w*", re.IGNORECASE)
# Chat (non-IDE): only requests to DO something in an app or on the web --
# "write me a poem" must never be pushed.
_WEB_TASK_REQUEST_RE = re.compile(
    r"\b(sign ?(?:in|up|into)|log ?(?:in|into)|login|register|repo(?:sitor\w*)?|"
    r"github|browser|website|web ?site|open|navigate|go to|visit|download|"
    r"email|e-mail|account|search|look ?up|find|check|notepad|to-?do|theme|settings|"
    r"remind|schedule|book|order|send)\b", re.IGNORECASE)
_ACTION_INTENT_RE = re.compile(
    r"\b(let me|i'?ll|i will|i'?m (?:going|about) to|going to|about to|first,? i'?ll|"
    r"before i|i (?:need|have) to|one moment|hang on|checking|searching|looking)\b",
    re.IGNORECASE)


def _label(cfg, entry):
    if cfg.label_of:
        try:
            return cfg.label_of(entry)
        except Exception:  # noqa: BLE001
            pass
    return (entry.get("name") or entry.get("model") or entry.get("check_kind")
            or "Settings model").strip()


def _stopped(cfg):
    try:
        return bool(cfg.stop_check and cfg.stop_check())
    except Exception:  # noqa: BLE001
        return False


def _note(cfg, text):
    if cfg.on_route_note:
        try:
            cfg.on_route_note(text)
        except Exception:  # noqa: BLE001
            pass


def _short(text, n=60):
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def transcript_summary(results, suffix=""):
    """A truthful close-out built from what ACTUALLY ran."""
    done = [r.name for r in results if r.ok]
    failed = [r.name for r in results
              if not r.ok and r.status not in ("repeat", "unknown_tool")]
    unknown = [r.name for r in results if r.status == "unknown_tool"]
    parts = []
    if done:
        names = list(dict.fromkeys(done))
        parts.append(f"I completed {len(done)} action{'s' if len(done) != 1 else ''}: "
                     + ", ".join(names) + ".")
        last = next((r for r in reversed(results) if r.ok), None)
        hint = (last.content or "").strip().splitlines()[-1:] if last else []
        if hint and hint[0].strip():
            parts.append(f"The last one returned: ‘{_short(hint[0], 120)}’.")
    if failed:
        parts.append("These didn't work: " + ", ".join(dict.fromkeys(failed)) + ".")
    if unknown:
        parts.append("I couldn't run: " + ", ".join(dict.fromkeys(unknown))
                     + " (no matching tool exists).")
    if not parts:
        return EMPTY_REPLY_TEXT + suffix
    return " ".join(parts) + (suffix or " Say 'continue' to keep going.")


def empty_reply_summary(results):
    """The model ended with NO closing text after doing real work. The
    exact opening words are what the IDE chat's auto-continue looks for."""
    done = [r for r in results if r.ok]
    if not done:
        return EMPTY_REPLY_TEXT
    names = list(dict.fromkeys(r.name for r in done))
    last = (done[-1].content or "").strip().splitlines()
    hint = _short(last[-1], 120) if last else ""
    return (f"(My closing reply came back empty, but I did complete {len(done)} "
            f"action{'s' if len(done) != 1 else ''}: {', '.join(names)}."
            + (f" The last one returned: \u2018{hint}\u2019. " if hint else " ")
            + "Say 'continue' to keep going.)")


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------
def _prompt_as_text(prompt_obj) -> str:
    if isinstance(prompt_obj, list):
        parts = []
        for m in prompt_obj:
            if isinstance(m, dict):
                parts.append(str(m.get("content") or ""))
            else:
                parts.append(str(m))
        return "\n".join(parts)
    return str(prompt_obj or "")


def _is_ide_currently_open() -> bool:
    try:
        return getattr(registry._tools(), "_ide_app", None) is not None
    except Exception:  # noqa: BLE001
        return False


class Harness:
    def __init__(self, cfg: RunConfig):
        self.cfg = cfg
        self.trace = Trace(cfg.surface)
        self.history = History(cfg.prompt)
        self.all_specs = (registry.active_specs(cfg.ide_scoped, cfg.exclude_tools)
                          if cfg.tools_enabled else [])
        self.specs_by_name = {s.name: s for s in self.all_specs}
        self._prompt_text = _prompt_as_text(cfg.prompt)
        self._ide_open = _is_ide_currently_open()
        self._extra_packs: set[str] = set()
        self.specs = (
            tool_packs.select_specs(
                self.all_specs,
                self._prompt_text,
                ide_scoped=cfg.ide_scoped,
                extra_packs=self._extra_packs,
                ide_open=self._ide_open,
            )
            if cfg.smart_tool_routing and self.all_specs
            else list(self.all_specs)
        )
        self.gate = approval.ApprovalGate(
            self._prompt_text, "ide" if cfg.ide_scoped else "chat", cfg.approver)
        self.started = time.monotonic()
        self.steps = 0
        self.tool_calls = 0
        self.tokens = 0
        self.errors = []
        self._executed = {}           # canon(name,args) -> ToolResult (no-repeat tools)
        self._stall_pushed = False
        self._empty_pushes = 0
        self._idle_rounds = 0
        self._same_rounds = 0          # identical call batches in a row
        self._last_signature = None
        self._count_lock = threading.Lock()

    # -- budgets ---------------------------------------------------------
    def _over_budget(self):
        b = self.cfg.budget
        if self.steps >= b.max_steps:
            return "step"
        if self.tool_calls >= b.max_tool_calls:
            return "tool-call"
        if time.monotonic() - self.started >= b.max_seconds:
            return "time"
        if self.tokens >= b.max_tokens:
            return "token"
        return ""

    # -- entry point -----------------------------------------------------
    def run(self) -> RunResult:
        cfg = self.cfg
        self.trace.event("run_start", surface=cfg.surface, ide_scoped=cfg.ide_scoped,
                         tools=len(self.specs), all_tools=len(self.all_specs),
                         plan=[_label(cfg, e) for e in cfg.plan],
                         budget=vars(cfg.budget), prompt_chars=len(self._prompt_text))
        friday_bus.publish(
            "harness.run_started",
            surface=cfg.surface,
            ide_scoped=cfg.ide_scoped,
            routed_tools=len(self.specs),
            total_tools=len(self.all_specs),
        )
        try:
            result = self._run()
        except Stopped:
            result = self._finish_stopped()
        except Exception as exc:  # noqa: BLE001 -- never crash the caller's thread
            self.trace.event("crash", error=f"{type(exc).__name__}: {exc}")
            results = self.history.results()
            if results:
                result = self._result(True, transcript_summary(
                    results, f" (Something went wrong inside Friday: {exc}.)"))
            else:
                result = self._result(False, "", errors=self.errors + [
                    ("Friday", f"⚠️ Internal error: {exc}")])
        result.trace_path = self.trace.path
        self.trace.event("run_end", ok=result.ok, stopped=result.stopped,
                         reason=result.stop_reason, steps=self.steps,
                         tool_calls=self.tool_calls, tokens=self.tokens,
                         answered_by=result.answered_by, text_chars=len(result.text or ""))
        friday_bus.publish(
            "harness.run_finished",
            surface=cfg.surface,
            ok=result.ok,
            stopped=result.stopped,
            steps=self.steps,
            tool_calls=self.tool_calls,
            tokens=self.tokens,
            answered_by=result.answered_by,
        )
        self.trace.close()
        return result

    def _result(self, ok, text, errors=None, **kw):
        return RunResult(ok=ok, text=text, errors=list(errors or self.errors),
                         steps=self.steps, tool_calls=self.tool_calls, tokens=self.tokens,
                         results=self.history.results(), **kw)

    def _finish_stopped(self):
        results = self.history.results()
        text = (transcript_summary(results, " (Stopped by you before I finished.)")
                if results else "Stopped.")
        return self._result(bool(results), text, stopped=True, stop_reason="user",
                            errors=self.errors or [("Friday", "Stopped by the user.")])

    def _run(self):
        cfg = self.cfg
        plan = list(cfg.plan)
        idx = 0
        last_fail = None
        adapter_cache = {}
        overflow_retry = set()
        while True:
            if _stopped(cfg):
                raise Stopped()
            over = self._over_budget()
            if over and idx < len(plan):
                return self._close_out(plan[idx], adapter_cache, over)
            if idx >= len(plan):
                return self._out_of_models()
            entry = plan[idx]
            label = _label(cfg, entry)
            if cfg.entry_gate:
                skip = cfg.entry_gate(label)
                if skip:
                    self.errors.append((label, skip))
                    last_fail = (label, skip)
                    idx += 1
                    continue
            if last_fail is not None:
                _note(cfg, f"{last_fail[0]} didn't answer ({_short(last_fail[1])}) "
                           f"— switched to {label}")
                self.trace.event("failover", to=label, after=last_fail[0],
                                 carried_steps=len(self.history.steps()))
                last_fail = None
            try:
                adapter = adapter_cache.get(id(entry)) or adapters.for_entry(
                    entry, cfg.budget.read_timeout_s)
                adapter_cache[id(entry)] = adapter
            except ProviderError as exc:
                err = exc.friendly(label)
                self.errors.append((label, err))
                last_fail = (label, err)
                idx += 1
                continue

            context.fit(self.history, cfg.budget.context_chars, self.trace)
            t0 = time.monotonic()
            text_mode = adapter.text_mode
            try:
                call_kw = {"stop_check": cfg.stop_check}
                if cfg.on_text_delta is not None:
                    call_kw["on_delta"] = cfg.on_text_delta
                reply = adapter.complete(cfg.system, self.history, self.specs, **call_kw)
            except Stopped:
                raise
            except ProviderError as exc:
                if cfg.on_stream_reset is not None:
                    try:
                        cfg.on_stream_reset()
                    except Exception:  # noqa: BLE001
                        pass
                self.trace.event("model_call", entry=label, model=adapter.model,
                                 dialect=adapter.dialect, mode="text" if text_mode else "native",
                                 ok=False, kind=exc.kind, status=exc.status,
                                 error=_short(exc.detail, 300),
                                 seconds=round(time.monotonic() - t0, 2))
                if exc.kind == "tools_unsupported" and not adapter.text_mode and self.specs:
                    adapter.use_text_mode()        # same model, tools as text
                    self.trace.event("mode_switch", entry=label, to="text")
                    continue
                if exc.kind == "context_overflow" and id(entry) not in overflow_retry:
                    overflow_retry.add(id(entry))
                    context.fit(self.history, max(8_000, cfg.budget.context_chars // 3),
                                self.trace, force=True)
                    continue
                err = exc.friendly(label)
                self.errors.append((label, err))
                self._report(label, False, err, entry)
                last_fail = (label, err)
                idx += 1
                continue

            self.steps += 1
            self.tokens += int(reply.usage.get("in") or 0) + int(reply.usage.get("out") or 0)
            mode = "text" if adapter.text_mode else "native"
            self.trace.event("model_call", entry=label, model=adapter.model,
                             dialect=adapter.dialect, mode=mode, ok=True,
                             seconds=round(time.monotonic() - t0, 2), usage=reply.usage,
                             native_calls=len(reply.calls), text_chars=len(reply.text),
                             finish=reply.finish)
            self._report(label, True, None, entry)

            outcome = self._handle_reply(reply, adapter, entry, label, mode)
            if outcome is not None:
                return outcome

    def _report(self, label, ok, err, entry):
        try:
            import model_router  # noqa: PLC0415
            if ok:
                model_router.record_success(entry.get("id"))
            else:
                model_router.record_failure(entry.get("id"), err)
        except Exception:  # noqa: BLE001
            pass
        if self.cfg.entry_report:
            try:
                self.cfg.entry_report(label, ok, err)
            except Exception:  # noqa: BLE001
                pass

    # -- one reply -------------------------------------------------------
    def _handle_reply(self, reply, adapter, entry, label, mode):
        cfg = self.cfg
        md_calls, visible = markup.extract_calls(reply.text)
        if not self.specs:
            md_calls = []          # tools are off: markup is hidden, never run
        calls = [ToolCall(adapters.new_call_id(), n, a if isinstance(a, dict) else {},
                          raw_name=n, provider_id=str(pid or ""))
                 for n, a, pid in reply.calls]
        calls += [ToolCall(adapters.new_call_id(), n, a if isinstance(a, dict) else {},
                           raw_name=n) for n, a in md_calls]
        if md_calls:
            self.trace.event("markup_calls", entry=label, count=len(md_calls),
                             names=[n for n, _a in md_calls])

        if not calls:
            if visible:
                if self._should_push_stall(visible):
                    self._stall_pushed = True
                    self.history.items.append(Step(visible, mode=mode))
                    self.history.note(
                        "(System note, not from the user: you said you would act but "
                        "made NO tool call, so nothing happened. Make the real tool "
                        "call(s) now -- or, if you can't, say plainly why.)")
                    self.trace.event("nudge", why="announced_without_call")
                    return None
                return self._result(True, visible, answered_by=label,
                                    entry_id=str(entry.get("id") or ""))
            # empty reply
            if self._empty_pushes < 2:
                self._empty_pushes += 1
                self.history.items.append(Step("", mode=mode))
                self.history.note(
                    "(System note, not from the user: your last message came back "
                    "completely empty. "
                    + ("If the task needs more steps, make the next tool call; "
                       "otherwise write " if self.specs else "Write ")
                    + "the closing reply the user should see: a short summary in your "
                    "normal voice of what you did, what worked, and anything still "
                    "blocked and why.)")
                self.trace.event("nudge", why="empty_reply")
                return None
            return self._result(True, empty_reply_summary(self.history.results()),
                                answered_by=label,
                                entry_id=str(entry.get("id") or ""))

        # Text said beside the calls: IDE progress line (skipped when the
        # same turn already calls ide_progress_update).
        if visible and cfg.on_thought and not any(
                c.name == "ide_progress_update" for c in calls):
            try:
                cfg.on_thought(visible[:1200])
            except Exception:  # noqa: BLE001
                pass

        results = self._execute(calls)
        self._expand_specs_for_calls(calls, results)
        if cfg.on_stream_reset is not None:
            try:
                cfg.on_stream_reset()
            except Exception:  # noqa: BLE001
                pass
        step = Step(visible, calls, results,
                    raw={adapter.raw_key(): reply.raw} if reply.raw else {}, mode=mode)
        self.history.items.append(step)
        if _stopped(cfg):
            raise Stopped()
        fresh = [r for r in results if r.status not in ("repeat", "unknown_tool")]
        self._idle_rounds = 0 if fresh else self._idle_rounds + 1
        signature = registry.json.dumps([[c.name, c.args] for c in calls],
                                        sort_keys=True, default=str)
        self._same_rounds = self._same_rounds + 1 if signature == self._last_signature else 0
        self._last_signature = signature
        if self._idle_rounds >= 2 or self._same_rounds >= 3:
            # The model keeps repeating itself or naming tools that don't
            # exist: ask for the closing message instead of burning calls.
            return self._close_out(entry, {id(entry): adapter}, "no-progress")
        return None

    def _should_push_stall(self, visible):
        if self._stall_pushed or not self.specs or self.history.results():
            return False
        request = str(self.cfg.prompt or "")
        wants = (_ACTION_REQUEST_RE if self.cfg.ide_scoped else _WEB_TASK_REQUEST_RE)
        return bool(wants.search(request)
                    and _ACTION_INTENT_RE.search(visible)
                    and len(visible) < 600)

    # -- tools -----------------------------------------------------------
    def _execute(self, calls):
        """Prepare + approve every call, then run them: consecutive
        parallel-safe reads side by side, everything else in order."""
        cfg = self.cfg
        prepared = []
        for call in calls:
            if _stopped(cfg):
                prepared.append((call, ToolResult(call.id, call.name, call.args,
                                                  "Not run: the user pressed Stop.",
                                                  ok=False, status="stopped")))
                continue
            invalid = call.args.pop("__invalid_json__", None) if isinstance(call.args, dict) else None
            if invalid is not None:
                prepared.append((call, ToolResult(call.id, call.name, {}, (
                    f"Error: the arguments for {call.name} were not valid JSON, so "
                    "nothing ran. Send them as a JSON object."), ok=False,
                    status="invalid_args")))
                continue
            name, args, err = registry.prepare_call(call.name, call.args,
                                                    self.specs_by_name, cfg.ide_scoped)
            call.name, call.args = name, args
            if err:
                status = "unknown_tool" if "no tool named" in err else "invalid_args"
                prepared.append((call, ToolResult(call.id, name, args, err, ok=False,
                                                  status=status)))
                continue
            if self.tool_calls + len([p for p in prepared if p[1] is None]) \
                    >= cfg.budget.max_tool_calls:
                prepared.append((call, ToolResult(call.id, name, args, (
                    "Not run: this task reached its tool-call budget."), ok=False,
                    status="budget")))
                continue
            canon = registry.json.dumps([name, args], sort_keys=True, default=str)
            if name in registry.NO_REPEAT_TOOLS and canon in self._executed:
                prev = self._executed[canon]
                prepared.append((call, ToolResult(call.id, name, args, (
                    "Already done earlier in this task (not repeated): "
                    + prev.content[:800]), ok=True, status="repeat")))
                continue
            if registry.risk_of(name) == registry.IRREVERSIBLE:
                allowed, why = self.gate.check(name, args)
                self.trace.event("approval", tool=name, allowed=allowed,
                                 reason=why if allowed else "needs_user")
                if not allowed:
                    prepared.append((call, ToolResult(call.id, name, args, why, ok=False,
                                                      status="approval_needed",
                                                      risk=registry.IRREVERSIBLE)))
                    continue
            prepared.append((call, None))

        results = {}
        i = 0
        while i < len(prepared):
            call, ready = prepared[i]
            if ready is not None:
                results[call.id] = ready
                i += 1
                continue
            batch = [call]
            if call.name in registry.PARALLEL_SAFE_TOOLS and not registry.on_gui_thread():
                j = i + 1
                while (j < len(prepared) and prepared[j][1] is None
                       and prepared[j][0].name in registry.PARALLEL_SAFE_TOOLS
                       and len(batch) < 4):
                    batch.append(prepared[j][0])
                    j += 1
            if _stopped(cfg):
                for c in batch:
                    results[c.id] = ToolResult(c.id, c.name, c.args,
                                               "Not run: the user pressed Stop.",
                                               ok=False, status="stopped")
                i += len(batch)
                continue
            if len(batch) == 1:
                outs = [self._run_one(call)]
            else:
                with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                    outs = list(pool.map(
                        lambda c: contextvars.copy_context().run(self._run_one, c),
                        batch))
            for c, r in zip(batch, outs):
                results[c.id] = r
            i += len(batch)
        return [results[c.id] for c, _r in prepared]

    def _expand_specs_for_calls(self, calls, results):
        if not self.cfg.smart_tool_routing or not self.all_specs:
            return
        newly_unlocked: set[str] = set()
        for call, res in zip(calls, results):
            if res.status != "unknown_tool":
                newly_unlocked |= tool_packs.packs_unlocked_by_call(call.name, call.args)
        ide_now = _is_ide_currently_open()
        if not newly_unlocked.issubset(self._extra_packs) or ide_now != self._ide_open:
            self._extra_packs |= newly_unlocked
            self._ide_open = ide_now
            self.specs = tool_packs.select_specs(
                self.all_specs,
                self._prompt_text,
                ide_scoped=self.cfg.ide_scoped,
                extra_packs=self._extra_packs,
                ide_open=self._ide_open,
            )

    def _run_one(self, call):
        spec = self.specs_by_name.get(call.name)
        timeout = registry.timeout_for(call.name, call.args) if spec else registry.DEFAULT_TIMEOUT_S
        result = registry.run_tool(call, self.cfg.ide_scoped, timeout, self.cfg.stop_check)
        with self._count_lock:
            self.tool_calls += 1
            if call.name in registry.NO_REPEAT_TOOLS and result.ok:
                canon = registry.json.dumps([call.name, call.args], sort_keys=True, default=str)
                self._executed[canon] = result
        self.trace.event("tool_call", tool=call.name, args=redact(call.args),
                         risk=result.risk, status=result.status,
                         seconds=round(result.duration_s, 2),
                         result_chars=len(result.content or ""),
                         preview=_short(result.content, 300))
        friday_bus.publish(
            "harness.tool_called",
            surface=self.cfg.surface,
            tool=call.name,
            ok=result.ok,
            status=result.status,
            duration_s=round(result.duration_s, 3),
        )
        return result

    # -- endings ---------------------------------------------------------
    def _close_out(self, entry, adapter_cache, reason):
        """Budget reached (or no progress): one last call with tools off,
        asking for an honest summary of what's done and what's left."""
        cfg = self.cfg
        label = _label(cfg, entry)
        self.trace.event("budget_stop", reason=reason, steps=self.steps,
                         tool_calls=self.tool_calls, tokens=self.tokens)
        results = self.history.results()
        why = {"step": "the step limit", "tool-call": "the tool-call limit",
               "time": "the time limit", "token": "the token budget",
               "no-progress": "no further progress"}.get(reason, "a limit")
        self.history.note(
            f"(System note, not from the user: this task has reached {why}. Do not "
            "call any more tools. Write the closing reply now: what you did, what "
            "worked, and exactly what is left, so the user can say 'continue'.)")
        try:
            adapter = adapter_cache.get(id(entry)) or adapters.for_entry(
                entry, cfg.budget.read_timeout_s)
            context.fit(self.history, cfg.budget.context_chars, self.trace)
            reply = adapter.complete(cfg.system, self.history, self.specs,
                                     stop_check=cfg.stop_check, tools_off=True)
            self.steps += 1
            text = markup.strip_markup(markup.extract_calls(reply.text)[1])
        except Stopped:
            raise
        except Exception:  # noqa: BLE001
            text = ""
        if not text:
            text = (transcript_summary(results, f" (I stopped at {why}; say 'continue' "
                                                 "to keep going.)")
                    if results else "Reached the tool-call limit before finishing — try "
                                    "rephrasing or breaking the request into smaller steps.")
        return self._result(True, text, answered_by=label, entry_id=str(entry.get("id") or ""),
                            stop_reason=reason)

    def _out_of_models(self):
        results = self.history.results()
        if results:
            last = self.errors[-1][1] if self.errors else "no model answered"
            return self._result(True, transcript_summary(
                results, f" (I couldn't get the next step from any model: {_short(last, 140)})"),
                stop_reason="no-model")
        return self._result(False, "", stop_reason="no-model")


def run(cfg: RunConfig) -> RunResult:
    return Harness(cfg).run()


def all_connectivity(errors) -> bool:
    return bool(errors) and all(CONNECTIVITY_ERROR_TAG in (e or "") for _l, e in errors)
