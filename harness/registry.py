"""Tool registry for the harness: which tools a run may use, how risky
each one is, how long it may take, and the single execution path
(agent_tools.call_tool) every call goes through -- native function
calls and text-markup calls alike.

Nothing here knows about any model provider.
"""
from __future__ import annotations

import contextvars
import json
import threading
import time
from dataclasses import dataclass, field

from . import markup

# ---------------------------------------------------------------------------
# Risk tags
#   read          -- looks, never changes anything
#   write         -- changes local state the user can see/undo
#   irreversible  -- leaves the machine or can't be taken back; needs the
#                    user's go-ahead (see approval.py)
# ---------------------------------------------------------------------------
READ, WRITE, IRREVERSIBLE = "read", "write", "irreversible"

READ_TOOLS = frozenset({
    "web_search", "read_webpage", "get_current_datetime", "recall",
    "list_tasks", "list_calendar_events", "list_open_apps", "check_email",
    "read_email", "get_profile", "list_saved_logins", "list_ai_models",
    "check_ai_models", "read_file", "list_directory",
    "browser_read_text", "browser_get_html", "browser_get_links",
    "browser_get_console_logs", "browser_screenshot", "browser_current_state",
    "ide_read_file", "ide_list_folder", "ide_workspace_tree", "ide_exists",
    "ide_search_workspace", "ide_get_terminal_output", "ide_list_tasks",
    "ide_get_active_tab_content", "ide_list_open_tabs", "ide_git_status",
    "ide_analyze_file_for_deletion", "ide_analyze_folder_for_deletion",
    "ide_get_backend_skill", "ide_get_storage_skill", "ide_get_dev_skill",
})

# Leaves the machine or destroys data with no undo. ide_delete_file/
# ide_delete_folder are NOT here: they already refuse to run until the
# matching ide_analyze_*_for_deletion call has been made, and they move
# to the system trash.
IRREVERSIBLE_TOOLS = frozenset({
    "send_email", "ide_git_push", "remove_ai_model", "delete_task", "forget",
})

# Creating twice means two of the thing: never re-run the same call with
# the same arguments inside one run (also protects a failover from
# repeating a side effect the previous model already caused).
NO_REPEAT_TOOLS = IRREVERSIBLE_TOOLS | frozenset({
    "add_task", "create_calendar_event", "remember", "create_web_account",
    "add_ai_model", "generate_image", "ide_generate_image", "generate_video",
    "ide_git_commit", "ide_clone_repository", "ide_git_init",
})

# Safe to run side by side when a model asks for several in one turn:
# pure reads with no shared browser page / IDE state.
PARALLEL_SAFE_TOOLS = frozenset({
    "web_search", "read_webpage", "get_current_datetime", "recall",
    "list_calendar_events", "check_email", "read_email", "get_profile",
    "list_tasks", "list_ai_models",
})

DEFAULT_TIMEOUT_S = 90
TOOL_TIMEOUTS_S = {
    "web_search": 45, "read_webpage": 60, "get_current_datetime": 10,
    "browser_run_task": 900, "browser_login": 600,
    "ide_build_project": 600, "ide_run_project": 300, "ide_run_file": 300,
    "ide_run_task": 600, "ide_clone_repository": 600,
    "ide_run_act_script": 1800, "ide_run_dev_task": 1800,
    "ide_workspace_task": 1800,
    "generate_image": 300, "ide_generate_image": 300,
    "generate_video": 900, "check_ai_models": 180,
    "create_web_account": 300, "check_email": 60, "read_email": 60,
}

RESULT_CAP_CHARS = 12_000      # what one tool result may put in context


def risk_of(name: str) -> str:
    if name in IRREVERSIBLE_TOOLS:
        return IRREVERSIBLE
    if name in READ_TOOLS:
        return READ
    return WRITE


def timeout_for(name: str, args: dict | None = None) -> float:
    if name == "ide_run_terminal_command":
        try:
            return float((args or {}).get("timeout_seconds") or 60) + 30
        except (TypeError, ValueError):
            return 90
    return float(TOOL_TIMEOUTS_S.get(name, DEFAULT_TIMEOUT_S))


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict
    risk: str
    timeout_s: float

    @property
    def required(self) -> list:
        return list((self.parameters or {}).get("required") or [])

    @property
    def properties(self) -> dict:
        return dict((self.parameters or {}).get("properties") or {})

    def openai_schema(self) -> dict:
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": self.parameters or {"type": "object", "properties": {}}}}


@dataclass
class ToolResult:
    call_id: str
    name: str
    args: dict
    content: str
    ok: bool = True
    status: str = "ok"     # ok|error|timeout|denied|approval_needed|unknown_tool|invalid_args|repeat|stopped
    duration_s: float = 0.0
    risk: str = WRITE

    def for_model(self, cap: int = RESULT_CAP_CHARS) -> str:
        text = self.content if isinstance(self.content, str) else str(self.content)
        if len(text) > cap:
            head = text[: int(cap * 0.75)]
            tail = text[-int(cap * 0.2):]
            text = (f"{head}\n...[{len(text) - len(head) - len(tail)} characters "
                    f"cut to fit the context]...\n{tail}")
        return text


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict = field(default_factory=dict)
    raw_name: str = ""     # what the model actually wrote (before resolving)
    provider_id: str = ""  # the provider's own id for this call, if any


def _agent_tools():
    import agent_tools  # noqa: PLC0415 -- heavy module, import lazily
    return agent_tools


def active_specs(ide_scoped: bool, exclude=()) -> list[ToolSpec]:
    """Exactly the tools that are on right now: IDE-chat scope or the
    floating-circle scope (Agent Mode trims ide_* tools), minus anything
    Settings -> Permissions switched off, minus `exclude`."""
    at = _agent_tools()
    schemas = (at.get_ide_chat_tool_schemas() if ide_scoped
               else at.get_active_tool_schemas())
    excluded = set(exclude or ())
    specs = []
    for schema in schemas:
        fn = schema.get("function") or {}
        name = fn.get("name")
        if not name or name in excluded:
            continue
        specs.append(ToolSpec(
            name=name,
            description=" ".join(str(fn.get("description") or "").split()),
            parameters=fn.get("parameters") or {"type": "object", "properties": {}},
            risk=risk_of(name), timeout_s=timeout_for(name)))
    return specs


def _coerce(value, schema):
    """Light type repair for values a model sent with the wrong JSON type
    ("5" for an integer, "true" for a boolean). Never guesses beyond that."""
    t = (schema or {}).get("type")
    if t == "integer" and isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    if t == "number" and isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    if t == "boolean" and isinstance(value, str) and value.lower() in ("true", "false"):
        return value.lower() == "true"
    if t == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return value


# Required string parameters where "" is a legitimate intentional value
# (deleting matched text in edit_file, writing an empty __init__.py,
# clearing a profile field or browser input, or sending a subject-only email).
_EMPTY_STRING_ALLOWED_ARGS = frozenset({
    "new_text", "content", "value", "body", "notes", "replacement",
})
_EMPTY_STRING_ALLOWED_TOOL_ARGS = frozenset({
    ("browser_fill", "text"),
})


def _is_missing_required(tool_name: str, arg_name: str, args: dict,
                         prop_schema: dict | None) -> bool:
    if arg_name not in args or args[arg_name] is None:
        return True
    if args[arg_name] != "":
        return False
    if (prop_schema or {}).get("allow_empty") is True:
        return False
    if arg_name in _EMPTY_STRING_ALLOWED_ARGS:
        return False
    if (tool_name, arg_name) in _EMPTY_STRING_ALLOWED_TOOL_ARGS:
        return False
    return True


def prepare_call(name: str, args, specs_by_name: dict, ide_scoped: bool):
    """(resolved_name, clean_args, error_or_None). Resolves a model's
    misspelled tool name onto a real one (strictly), maps aliased
    parameter names, repairs simple types, and checks required
    arguments BEFORE anything runs."""
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except Exception:  # noqa: BLE001
            return name, {}, (f"Error: the arguments for {name} were not valid "
                              "JSON, so nothing ran. Send them as a JSON object.")
    if not isinstance(args, dict):
        args = {}
    real = name if name in specs_by_name else markup._resolve_text_tool_name(name, ide_scoped)
    if real is None or real not in specs_by_name:
        known = ", ".join(sorted(specs_by_name)[:12])
        return name, args, (f"Error: there is no tool named '{name}' available "
                            f"right now, so nothing ran. Available tools include: {known}.")
    spec = specs_by_name[real]
    props = spec.properties
    # Alias repair only when the model used a key the schema doesn't know
    # (the schema, not the Python signature, is the contract).
    if any(k not in props for k in args):
        try:
            args = markup._remap_tool_args(real, args)
        except Exception:  # noqa: BLE001
            pass
    args = {k: v for k, v in args.items() if k != "__positional__"}
    args = {k: _coerce(v, props.get(k)) for k, v in args.items()}
    missing = [r for r in spec.required
               if _is_missing_required(real, r, args, props.get(r))]
    if missing:
        return real, args, (f"Error: {real} needs {', '.join(missing)} -- nothing "
                            "ran. Call it again with every required argument.")
    return real, args, None


def on_gui_thread() -> bool:
    """True when the harness itself runs on the Qt GUI thread (tests, or a
    synchronous call from the UI). Tools then run inline: a helper thread
    would hand IDE/panel work back to this very thread and deadlock."""
    try:
        return bool(_agent_tools()._on_gui_thread())
    except Exception:  # noqa: BLE001
        return False


def run_tool(call: ToolCall, ide_scoped: bool, timeout_s: float,
             stop_check=None) -> ToolResult:
    """Execute one prepared call through agent_tools.call_tool with a
    hard time limit and cooperative stop_check polling. A tool that
    overruns keeps going in the background (Python can't kill a thread),
    but the run moves on immediately when stopped or timed out."""
    at = _agent_tools()
    box = {}

    def _target():
        try:
            box["out"] = at.call_tool(call.name, json.dumps(call.args, default=str),
                                      ide_scoped=ide_scoped)
        except Exception as exc:  # noqa: BLE001 -- call_tool shouldn't raise, but be sure
            box["out"] = f"Error calling {call.name}: {exc}"

    started = time.monotonic()
    ctx = contextvars.copy_context()
    worker = threading.Thread(target=ctx.run, args=(_target,),
                              name=f"tool:{call.name}", daemon=True)
    if on_gui_thread():
        _target()                      # inline; see on_gui_thread()
    else:
        worker.start()
    stopped = False
    deadline = started + max(1.0, timeout_s)
    while worker.is_alive():
        worker.join(0.2)
        if stop_check is not None:
            try:
                if stop_check():
                    stopped = True
                    break
            except Exception:  # noqa: BLE001
                pass
        if time.monotonic() >= deadline:
            break
    duration = time.monotonic() - started
    if stopped and worker.is_alive():
        return ToolResult(call.id, call.name, call.args, (
            f"Stopped: the user cancelled while {call.name} was running."),
            ok=False, status="stopped", duration_s=duration,
            risk=risk_of(call.name))
    if worker.is_alive():
        return ToolResult(call.id, call.name, call.args, (
            f"Error: {call.name} didn't finish within {int(timeout_s)}s. It may "
            "still be running in the background -- check its effect before "
            "trying it again."), ok=False, status="timeout",
            duration_s=duration, risk=risk_of(call.name))
    out = box.get("out")
    text = out if isinstance(out, str) else str(out)
    ok = not _looks_failed(text)
    return ToolResult(call.id, call.name, call.args, text, ok=ok,
                      status="ok" if ok else "error", duration_s=duration,
                      risk=risk_of(call.name))


def _looks_failed(text: str) -> bool:
    head = (text or "").lstrip()[:40].lower()
    return head.startswith(("error", "denied", "refused", "⚠"))
