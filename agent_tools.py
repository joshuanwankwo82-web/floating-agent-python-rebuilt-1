"""
Tools available to the AI agent: web search, file access, and clock/calendar.

Each tool below is a plain Python function with type hints and a docstring.
Gemini's automatic function calling (google-genai) introspects these
directly — see GEMINI_TOOLS. Groq and Mistral need an explicit JSON schema
plus a manual tool-call loop instead, so the same functions are also
described as OpenAI-style schemas in TOOL_SCHEMAS, with call_tool() used to
dispatch a (name, arguments) pair from either of those two providers.

Deliberately NOT included: any destructive/irreversible action on files
outside the IDE's own workspace. Inside the IDE's own workspace, Friday
may delete files and folders that are clearly dead/leftover and not part
of its active work — mirroring the kind of routine cleanup a competent
collaborator does without a permission round-trip for every item — but
only through the required two-step analyze-then-delete flow (see
ide_analyze_file_for_deletion/ide_delete_file and
ide_analyze_folder_for_deletion/ide_delete_folder below), never
permanently (everything is moved to a recoverable trash folder), and
never on project infrastructure (.git, node_modules, a venv, build/cache
output) or the workspace root itself, which are always refused outright.
When the analysis step finds outside references or genuine ambiguity, or
the user would obviously want a say, Friday stops and asks rather than
guessing. Outside the IDE's own workspace, the agent can read, create,
and edit files/events, but never remove them — ask the user to do that
themselves.
"""

import hashlib
import functools
import inspect
import json
import os
from pathlib import Path
import socket
import re
import sys
import tempfile
import threading
import time
import tkinter as tk


# ---------------------------------------------------------------------------
# File access (read / create / edit / list) — full filesystem access, scoped
# only by whatever the OS user account running this app can already reach.
# ---------------------------------------------------------------------------

from friday_tools.filesystem import (  # noqa: E402, F401
    _MAX_READ_CHARS,
    edit_file,
    get_current_datetime,
    list_directory,
    read_file,
    write_file,
)


# ---------------------------------------------------------------------------
# Agent Mode — Friday's own bundled IDE (ide/ide.py), hard-coded into Friday as
# one of its own windows rather than a separate app: opens, opens/creates
# folders, creates/writes/edits/renames/copies/moves files, searches the
# workspace, and runs/builds/stops tasks or arbitrary shell commands in its
# integrated terminal — all of it live, visible in its own Explorer/editor/
# terminal, the same as if a person were doing it by hand. Use the ide_*
# tools below when Agent Mode is (or should be) on; use read_file/
# write_file/edit_file above for everyday file tasks unrelated to a coding
# session.
#
# This is one process, one codebase: the IDE is a Qt Quick (QML) window
# built directly here on Friday's own Qt GUI thread, not a subprocess Friday
# happens to talk to over a socket (see IDEApp(agent_host=...) in
# ide/friday_ide/app.py). Quitting Friday (however it quits) takes the IDE
# down with it automatically -- there is no second process to orphan.
#
# Most of what's below calls straight into the IDE's WorkspaceFS (already
# thread-safe to call from any thread -- its own UI refreshes marshal
# themselves onto the Qt GUI thread with app.run_later) with no extra
# plumbing. A handful of operations that touch the window or start a
# managed run (building the IDE itself, opening/closing it, run/build/stop)
# are routed through _run_on_main so they always land on the GUI thread,
# whether they were called from Friday's background tool-calling thread or not.
#
# Deleting individual files and whole folders inside the open workspace is
# exposed — see ide_analyze_file_for_deletion/ide_delete_file and
# ide_analyze_folder_for_deletion/ide_delete_folder further down — but only
# through their required analyze-then-delete flow, scoped to dead/unrelated
# content, and even then into a recoverable trash folder, never a permanent
# unlink. Project infrastructure (.git, node_modules, a venv, build/cache
# output) and the workspace root itself are always refused outright.
# ---------------------------------------------------------------------------

_IDE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ide")
if _IDE_DIR not in sys.path:
    sys.path.insert(0, _IDE_DIR)
import ide as _ide_module  # noqa: E402  (path must be set up first)
IDEApp = _ide_module.IDEApp

import app_panels as _app_panels_module  # noqa: E402

_IDE_HOME_DIR = os.path.join(os.path.expanduser("~"), "Friday-Agent-Workspace")

_ide_app = None             # currently active IDEApp workspace window.
_ide_apps = []              # at most two IDEApp workspace windows (Qt GUI thread).
_workspace_pill_owner = None  # root owning the shared workspace-group pill.
_closing_ide_group = False   # suppress restore/maximize transitions on Friday shutdown.
_ide_thread = None          # the Qt GUI thread the IDE windows live on
                            # (Friday's QApplication thread); set the
                            # first time agent_mode_on() opens a window.
_main_thread_bridge = None  # set once the IDE is open; see _run_on_main.
_chat_handler = None        # set once by agent_overlay.py; see set_chat_handler
_chat_stop_handler = None   # set once by agent_overlay.py; see set_chat_stop_handler
_circle_rect_provider = None  # set once by agent_overlay.py; see
                            # set_circle_rect_provider
_speak_label_handler = None  # set once by agent_overlay.py; see
                            # set_speak_label_handler
_ide_chat_notify_handler = None  # set once by the IDE's chat (friday_ide/chat_ops.py); see
                            # set_ide_chat_notify_handler/notify_ide_chat
_ide_build_status_handler = None  # set once by the IDE's chat (friday_ide/chat_ops.py); see
                            # set_ide_build_status_handler/report_ide_build_status


def _on_gui_thread():
    try:
        from PySide6.QtCore import QCoreApplication, QThread
    except Exception:  # noqa: BLE001
        return False
    app = QCoreApplication.instance()
    return app is not None and QThread.currentThread() == app.thread()


class _QtThreadBridge:
    """Marshals a call onto the Qt GUI thread (where the QML IDE windows
    live) and blocks the caller for the result. Built on
    qt_panel_bridge.post(), the same queued-signal hand-off every QML
    panel uses. A call made *on* the GUI thread just runs inline (blocking
    there would deadlock the event loop that has to service it)."""

    TIMEOUT_S = 120

    def __init__(self, root):
        self._root = root

    def call(self, fn):
        if _on_gui_thread():
            return fn()
        import qt_panel_bridge
        box = {}
        done = threading.Event()

        def _run():
            try:
                box["result"] = fn()
            except Exception as exc:  # noqa: BLE001
                box["exc"] = exc
            finally:
                done.set()
        try:
            qt_panel_bridge.post(_run)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("the IDE isn't reachable anymore") from exc
        if not done.wait(self.TIMEOUT_S):
            raise RuntimeError("the IDE didn't respond in time")
        if "exc" in box:
            raise box["exc"]
        return box.get("result")

    def post(self, fn):
        """Fire-and-forget sibling of call()."""
        if _on_gui_thread():
            fn()
            return
        try:
            import qt_panel_bridge
            qt_panel_bridge.post(fn)
        except Exception:  # noqa: BLE001
            pass




def _post_on_main(fn):
    """Fire-and-forget sibling of _run_on_main()."""
    if _on_gui_thread():
        fn()
        return
    bridge = _main_thread_bridge
    if bridge is not None:
        bridge.post(fn)
    elif threading.current_thread() is threading.main_thread():
        fn()


def set_chat_handler(handler):
    """Called once by agent_overlay.py: `handler(text, on_done)` runs
    `text` through Friday's normal AI brain — the exact same Gemini/Groq/
    Mistral pipeline a spoken command goes through — and calls
    on_done(ok, result_text) once finished, from whatever thread that
    happens on. Lets the IDE's embedded "Friday AI Chat" panel ask Friday
    anything without the IDE needing to know how Friday's brain works."""
    global _chat_handler
    _chat_handler = handler


def set_chat_stop_handler(handler):
    """Called once by agent_overlay.py: `handler()` cancels any in-flight
    IDE chat turn started via `set_chat_handler` (when the user clicks
    Stop or presses Esc in the IDE's chat composer)."""
    global _chat_stop_handler
    _chat_stop_handler = handler


def set_ide_chat_notify_handler(handler):
    """Called once by the IDE's chat (friday_ide/chat_ops.py), the opposite direction of
    set_chat_handler above: `handler(text, options=None)` appends `text`
    as a new, unprompted "friday" bubble in the IDE's embedded chat
    panel -- for a message that isn't a reply to anything the user just
    typed here, e.g. the 2-minute unanswered-pause autonomy rule's
    follow-up once Friday decides to proceed without a reply (see
    agent_overlay.py's _ide_chat_auto_continue/notify_ide_chat below).
    `options`, when not None, is a short list of option labels to render
    as clickable buttons under that bubble (Task 65's Permission
    mechanism). `handler` is responsible for its own thread marshaling
    onto Tk's thread -- see ChatSidePanel.register for the actual
    implementation.
    """
    global _ide_chat_notify_handler
    _ide_chat_notify_handler = handler


def notify_ide_chat(text, options=None):
    """Best-effort: posts `text` as a new Friday-initiated bubble in the
    IDE's embedded chat panel, if one is open and has registered a
    handler (see set_ide_chat_notify_handler) -- e.g. the 2-minute
    unanswered-pause autonomy rule's follow-up, which isn't triggered by
    anything the user just typed. `options`, when given, is a short list
    of option labels (Task 65's Permission mechanism) rendered as
    clickable buttons under this bubble, same as a normal in-turn
    decision pause -- lets a decision posed *after* an auto-continue
    still offer concrete choices, not just a bare question. Silently
    does nothing if no panel is listening right now. Never raises --
    same graceful-degradation spirit as speak_label above."""
    if _ide_chat_notify_handler is None:
        return
    try:
        if _accepts_options_arg(_ide_chat_notify_handler):
            _ide_chat_notify_handler(text, options)
        else:
            # Backward-compatible with any handler registered before the
            # `options` parameter existed (single-arg signature) --
            # checked up front by inspecting the signature, not a bare
            # try/except TypeError around the call itself, which would
            # risk silently double-invoking (and double-acting on) a
            # handler whose *body* happens to raise its own unrelated
            # TypeError rather than one that just doesn't accept a 2nd
            # argument.
            _ide_chat_notify_handler(text)
    except Exception:  # noqa: BLE001
        pass


def _accepts_options_arg(fn):
    """True if `fn` can be called with a 2nd positional argument -- see
    agent_overlay._accepts_options_arg for the identical reasoning
    (duplicated rather than imported across the two modules to avoid a
    circular import between them)."""
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return True
    if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params):
        return True
    positional = [
        p for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY,
                      inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 2


def set_ide_build_status_handler(handler):
    """Called once by the IDE's chat (friday_ide/chat_ops.py), the build-status sibling of
    set_ide_chat_notify_handler above: `handler(phase, status, detail)`
    upserts one row of the chat panel's persistent build-status
    checklist (see ChatSidePanel.update_build_status) -- phase is
    "frontend"/"backend"/"storage", status is "in_progress"/"done"/
    "blocked", detail is a short free-text note. `handler` is
    responsible for its own thread marshaling onto Tk's thread, same as
    the chat-notify handler."""
    global _ide_build_status_handler
    _ide_build_status_handler = handler


def report_ide_build_status(phase, status, detail=""):
    """Best-effort: tells the IDE's embedded chat panel's build-status
    checklist to update `phase` to `status` (with optional `detail`), if
    a panel is open and has registered a handler (see
    set_ide_build_status_handler). Silently does nothing if no panel is
    listening right now -- same graceful-degradation spirit as
    notify_ide_chat. Never raises."""
    if _ide_build_status_handler is None:
        return
    try:
        _ide_build_status_handler(phase, status, detail)
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------ #
#  IDE chat progress (step-by-step messages + the task's work log)    #
# ------------------------------------------------------------------ #

_ide_task_step_handler = None
_ide_step_seq = 0


def set_ide_task_step_handler(handler):
    """Called once by the IDE's chat (friday_ide/chat_ops.py), the step-trace sibling of
    set_ide_build_status_handler above: `handler(kind, label, status,
    detail, step_id)` posts one progress event into the IDE chat as
    Friday works a chat-panel task end to end (kind "thought" = his
    narration, which opens a new progress message; anything else = an
    action line under it) -- every real
    action the agent takes (write/run/build/verify/delete/git/...),
    shown live with in_progress -> done/blocked transitions. `kind`
    groups the row ("tool"/"thought"/"phase"), `label` is the one-line
    human summary, `status` is "in_progress"/"done"/"blocked", `detail`
    a short note (e.g. "12/12 checks passed" or the failing line), and
    `step_id` is stable across the start/finish pair so the line updates
    in place instead of duplicating. `handler` is responsible for its
    own thread marshaling onto the GUI thread, same as the other two
    IDE-chat handlers."""
    global _ide_task_step_handler
    _ide_task_step_handler = handler


# The work log of the current IDE-chat task: every real action Friday
# took, in order, with its honest outcome. The chat shows each action as
# it happens (progress messages, see report_ide_task_step), and when the
# task ends agent_overlay builds the closing summary -- the written
# ledger and the short spoken version -- from these facts
# (ide_turn_facts / compose_ide_work_summary / compose_ide_spoken_summary)
# whenever the model's own reply doesn't already carry them.
_ide_turn = {"actions": [], "notes": [], "started": None}


def begin_ide_task_step_sequence():
    """A genuinely new user task just started in the IDE chat: start a
    fresh work log (auto-continue rounds of the same task keep theirs)."""
    _ide_turn["actions"] = []
    _ide_turn["notes"] = []
    _ide_turn["started"] = time.time()
    try:
        from act_scripts import engine as _act_engine
        _act_engine.clear_stop()
    except Exception:  # noqa: BLE001
        pass


def report_ide_task_step(kind, label, status="in_progress", detail="",
                         step_id=None):
    """Best-effort: posts one progress event to the IDE's embedded chat
    panel, if a panel is open and has registered a handler (see
    set_ide_task_step_handler). kind "thought" is Friday's own narration
    (a new progress message: what he's doing, what he noticed, his
    approach); every other kind is one action line under it, sent as
    in_progress and then again (same step_id) as done/blocked. Silently
    does nothing if no panel is listening. Never raises."""
    try:
        from act_scripts import engine as _act_engine
        if _act_engine.stop_requested():
            return
    except Exception:  # noqa: BLE001
        pass
    if kind == "thought" and status != "in_progress":
        text = str(label or "").strip()
        if text:
            _ide_turn["notes"].append(text)
    if _ide_task_step_handler is None:
        return
    try:
        _ide_task_step_handler(kind, label, status, detail, step_id)
    except Exception:  # noqa: BLE001
        pass


# Per-tool kind, used to phrase and group each action in the chat's
# progress messages: "read" actions are merged into one line ("Looked at
# `a.js`, `b.css`"), "run" actions carry their real outcome, "silent"
# ones never show as an action line at all.
_TOOL_STEP_KINDS = {
    "run": {"ide_run_file", "ide_run_project", "ide_run_terminal_command",
            "ide_run_task", "ide_build_project", "ide_stop_task",
            "ide_clone_repository", "ide_open_in_browser"},
    "read": {"ide_read_file", "ide_list_folder", "ide_workspace_tree",
             "ide_exists", "ide_search_workspace", "ide_get_active_tab_content",
             "ide_list_open_tabs", "ide_list_tasks", "ide_get_terminal_output",
             "ide_git_status", "ide_get_backend_skill",
             "ide_get_storage_skill", "ide_get_dev_skill",
             "ide_analyze_file_for_deletion",
             "ide_analyze_folder_for_deletion"},
    "write": {"ide_write_file", "ide_create_file", "ide_edit_file",
              "ide_create_folder", "ide_rename", "ide_copy", "ide_move",
              "ide_save_file", "ide_save_all", "ide_find_replace",
              "ide_generate_image"},
    "delete": {"ide_delete_file", "ide_delete_folder"},
    "undo": {"ide_undo", "ide_redo"},
    "git": {"ide_git_init", "ide_git_add", "ide_git_commit", "ide_git_push",
            "ide_git_pull", "ide_git_branch", "ide_git_checkout"},
    "silent": {"ide_progress_update", "ide_report_build_status"},
}

_STEP_LABEL_ARG_KEYS = ("path", "folder", "scope", "query", "command",
                        "label", "branch", "name", "destination_folder",
                        "which", "url", "action")

# Installs: package managers and system installers. A command matching
# this is reported as "Installed ..." and lands in the summary's
# environment-changes line.
_INSTALL_CMD_RE = re.compile(
    r"\b(?:npm|pnpm|yarn|bun)\s+(?:i|install|add)\b|\bpip3?\s+install\b"
    r"|\b-m\s+pip\s+install\b|\buv\s+(?:pip\s+install|add)\b"
    r"|\bapt(?:-get)?\s+install\b|\bbrew\s+install\b|\bwinget\s+install\b"
    r"|\bchoco\s+install\b|\bscoop\s+install\b|\bcargo\s+(?:add|install)\b"
    r"|\bgo\s+(?:get|install)\b|\bgem\s+install\b|\bcomposer\s+(?:require|install)\b"
    r"|\bdotnet\s+add\s+package\b|\bplaywright\s+install\b", re.I)
_TEST_CMD_RE = re.compile(
    r"\b(?:pytest|unittest|jest|vitest|mocha|phpunit|rspec|go\s+test|"
    r"cargo\s+test|dotnet\s+test|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test)\b"
    r"|\btests?[/_.]|\b--self-test\b", re.I)
# "the machine doesn't have this program" in shell output
_MISSING_CMD_RES = (
    re.compile(r"(?m)^(?:\S*sh: )?(?:line \d+: )?([\w.+-]+): (?:command )?not found"),
    re.compile(r"'([\w.+-]+)' is not recognized as an internal or external command", re.I),
    re.compile(r"The term '([\w.+-]+)' is not recognized", re.I),
)


def _code(text, limit=60):
    text = " ".join(str(text or "").split())
    if len(text) > limit:
        text = text[:limit - 1].rstrip() + "…"
    return f"`{text}`" if text else ""


def _step_label_for_tool(name, args, status="in_progress"):
    """The plain-English line for one action in the chat's progress
    messages: "Writing `src/app.py`" while it runs, "Wrote `src/app.py`"
    once it's done (the outcome detail is added separately)."""
    args = args or {}
    if status == "blocked":
        # A failed action reads as an attempt, never as a success:
        # "Tried installing with `npm i`", "Tried writing `app.js`".
        doing = _step_label_for_tool(name, args, "in_progress")
        first, _sp, rest = doing.partition(" ")
        if first.endswith("ing") and first[:1].isupper():
            return "Tried " + first.lower() + (" " + rest if rest else "")
        return doing
    done = status != "in_progress"
    path = _code(args.get("path") or args.get("folder") or args.get("name"))

    def pick(doing, did):
        return did if done else doing

    if name == "ide_run_terminal_command":
        cmd = str(args.get("command", "")).strip()
        if not cmd:
            return pick("Running a terminal command", "Ran a terminal command")
        if _INSTALL_CMD_RE.search(cmd):
            return pick("Installing with ", "Installed with ") + _code(cmd)
        if _TEST_CMD_RE.search(cmd):
            return pick("Testing with ", "Tested with ") + _code(cmd)
        return pick("Running ", "Ran ") + _code(cmd)
    if name == "ide_run_act_script":
        desc = str(args.get("task_description", "")).strip()
        return "Deep build mode" + (f": {desc[:60]}" if desc else " (multi-model)")
    phrases = {
        "ide_write_file": ("Writing ", "Wrote "),
        "ide_create_file": ("Creating ", "Created "),
        "ide_edit_file": ("Editing ", "Edited "),
        "ide_create_folder": ("Creating folder ", "Created folder "),
        "ide_read_file": ("Reading ", "Read "),
        "ide_delete_file": ("Deleting ", "Deleted "),
        "ide_delete_folder": ("Deleting folder ", "Deleted folder "),
        "ide_analyze_file_for_deletion": ("Checking what still uses ", "Checked what still uses "),
        "ide_analyze_folder_for_deletion": ("Checking what still uses ", "Checked what still uses "),
        "ide_open_file": ("Opening ", "Opened "),
        "ide_rename": ("Renaming ", "Renamed "),
        "ide_copy": ("Copying ", "Copied "),
        "ide_move": ("Moving ", "Moved "),
        "ide_list_folder": ("Looking inside ", "Looked inside "),
    }
    if name in phrases and path:
        doing, did = phrases[name]
        return pick(doing, did) + path
    fixed = {
        "ide_workspace_tree": ("Looking over the workspace", "Looked over the workspace"),
        "ide_list_open_tabs": ("Checking the open tabs", "Checked the open tabs"),
        "ide_get_active_tab_content": ("Reading the open tab", "Read the open tab"),
        "ide_get_terminal_output": ("Reading the terminal output", "Read the terminal output"),
        "ide_list_tasks": ("Looking up the project's tasks", "Looked up the project's tasks"),
        "ide_run_file": ("Running the current file", "Ran the current file"),
        "ide_run_project": ("Starting the project", "Started the project"),
        "ide_build_project": ("Building the project", "Built the project"),
        "ide_stop_task": ("Stopping the running task", "Stopped the running task"),
        "ide_open_in_browser": ("Opening it in the browser", "Opened it in the browser"),
        "ide_save_file": ("Saving the current file", "Saved the current file"),
        "ide_save_all": ("Saving all files", "Saved all files"),
        "ide_git_init": ("Setting up git", "Set up git"),
        "ide_git_status": ("Checking git status", "Checked git status"),
        "ide_git_add": ("Staging changes", "Staged changes"),
        "ide_git_commit": ("Committing", "Committed"),
        "ide_git_push": ("Pushing to the remote", "Pushed to the remote"),
        "ide_git_pull": ("Pulling from the remote", "Pulled from the remote"),
        "ide_get_backend_skill": ("Loading the backend standard", "Loaded the backend standard"),
        "ide_get_storage_skill": ("Loading the storage standard", "Loaded the storage standard"),
        "ide_undo": ("Undoing the last edit", "Undid the last edit"),
        "ide_redo": ("Redoing the last edit", "Redid the last edit"),
    }
    if name in fixed:
        return pick(*fixed[name])
    if name == "ide_run_task":
        return pick("Running task ", "Ran task ") + (_code(args.get("label")) or "")
    if name == "ide_search_workspace":
        return pick("Searching for ", "Searched for ") + _code(args.get("query"))
    if name == "ide_git_commit":
        return pick("Committing", "Committed")
    if name == "ide_clone_repository":
        return pick("Cloning ", "Cloned ") + _code(args.get("url"))
    if name == "ide_generate_image":
        return pick("Generating image ", "Generated image ") + (_code(args.get("path")) or "asset")
    if name == "ide_get_dev_skill":
        return pick("Loading the ", "Loaded the ") + (str(args.get("structure") or "dev") + " skill library")
    base = name[len("ide_"):] if name.startswith("ide_") else name
    words = base.replace("_", " ")
    label = words[:1].upper() + words[1:]
    for key in _STEP_LABEL_ARG_KEYS:
        value = args.get(key)
        if value:
            return f"{label}: {_code(value)}"
    return label


def _step_kind_for_tool(name):
    for kind, names in _TOOL_STEP_KINDS.items():
        if name in names:
            return kind
    return "tool"


_VERIFY_PATTERNS = (
    re.compile(r"\b\d+\s*/\s*\d+\s+checks?\s+passed\b", re.I),
    re.compile(r"\b\d+\s+passed\b", re.I),
    re.compile(r"\bPASS\s+\d+", re.I),
    re.compile(r"\bRan \d+ tests?\b.*?\bOK\b", re.I | re.S),
    re.compile(r"\bOK\b"),
)

# Failure fingerprints in command/run output: pytest-style tallies,
# Python exception lines anywhere in the text, the classic traceback
# banner, and the IDE terminal's own "(exit code N)" for a non-zero exit.
# Any one of them means the run red-lit, even when the first line of
# output looks benign (e.g. the echoed command itself).
_FAIL_PATTERNS = (
    re.compile(r"\b[1-9]\d*\s+failed\b", re.I),
    re.compile(r"(?m)^Traceback \(most recent call last\)"),
    re.compile(r"(?m)^\s*(?:[A-Za-z_][\w.]*?(?:Error|Exception)|AssertionError)\b[::]"),
    re.compile(r"(?m)^(FAIL|FAILED|ERROR)\b"),
    re.compile(r"\(exit code [1-9]\d*\)"),
)


def _missing_program(text):
    for pat in _MISSING_CMD_RES:
        m = pat.search(text or "")
        if m:
            return m.group(1)
    return ""


def _step_finish_from_result(name, result, args=None):
    """(status, detail) for a finished action, mined from its real result
    string: 'blocked' on genuine errors (with the failing line, or "`node`
    isn't installed on this machine", as detail), a test tally like
    '12 passed' when present, a size note for writes, a compact first-line
    hint for runs, otherwise none."""
    text = str(result or "")
    args = args or {}
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    missing = _missing_program(text)
    blocked = bool(lines) and (
        lines[0].startswith("Error")
        or lines[0].lower().startswith("error calling")
        or lines[0].startswith("Agent Mode / the IDE isn't open")
        or "isn't available from the IDE" in lines[0]
        or bool(missing)
        or any(pat.search(text) for pat in _FAIL_PATTERNS)
    )
    if blocked:
        if missing:
            return "blocked", f"{_code(missing)} isn't installed on this machine"
        # Surface the substantive failing line, not banner noise.
        detail = ""
        for line in reversed(lines):
            if line.startswith(("File \"", "  ")) or re.match(r"\(exit code \d+\)$", line):
                continue
            detail = line[:110]
            break
        return "blocked", detail or lines[-1][:110]
    if name in ("ide_write_file", "ide_create_file"):
        content = str(args.get("content") or "")
        n = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
        return "done", f"{n} line{'s' if n != 1 else ''}" if content else ""
    if name == "ide_edit_file":
        return "done", ""
    kind = _step_kind_for_tool(name)
    if kind == "run":
        for pat in _VERIFY_PATTERNS:
            m = pat.search(text)
            if m:
                return "done", " ".join(m.group(0).split())[:90]
        if lines and name == "ide_run_terminal_command":
            return "done", "finished without errors" if lines[0] == "(no output)" \
                else lines[-1][:90]
        if lines:
            return "done", lines[0][:90]
    return "done", ""


def _record_ide_action(name, args, status, detail, existed=None):
    """One finished action into the current task's work log."""
    args = args or {}
    _ide_turn["actions"].append({
        "name": name, "kind": _step_kind_for_tool(name),
        "label": _step_label_for_tool(name, args, status),
        "status": status, "detail": detail or "",
        "path": str(args.get("path") or args.get("folder") or ""),
        "command": str(args.get("command") or args.get("label") or ""),
        "existed": existed, "at": time.time(),
    })


def ide_turn_facts():
    """What the current IDE-chat task actually did, from the work log:
    files created/changed/deleted, commands and their outcomes, installs,
    missing programs, errors that later passed (fixed) or still fail,
    whether it was opened in the browser. Plain data, no Qt."""
    acts = list(_ide_turn["actions"])
    created, changed, deleted = [], [], []
    installs, missing, opened = [], [], False
    runs = []                      # (key, label, status, detail, is_test)
    for a in acts:
        name, ok = a["name"], a["status"] == "done"
        path = a["path"]
        if ok and name in ("ide_create_file", "ide_create_folder") \
                or ok and name == "ide_write_file" and a.get("existed") is False:
            created.append(path)
        elif ok and name in ("ide_write_file", "ide_edit_file", "ide_find_replace",
                             "ide_rename", "ide_move", "ide_copy", "ide_save_file"):
            changed.append(path or "the open file")
        elif ok and name in ("ide_delete_file", "ide_delete_folder"):
            deleted.append(path)
        if name == "ide_open_in_browser" and ok:
            opened = True
        if a["kind"] == "run" and name not in ("ide_stop_task", "ide_open_in_browser"):
            cmd = a["command"]
            if name == "ide_run_terminal_command" and _INSTALL_CMD_RE.search(cmd):
                if ok:
                    installs.append(cmd)
                elif "isn't installed" not in a["detail"]:
                    runs.append((cmd, a["label"], a["status"], a["detail"], False))
            else:
                runs.append((cmd or name, a["label"], a["status"], a["detail"],
                             bool(_TEST_CMD_RE.search(cmd))))
        if a["status"] == "blocked" and "isn't installed on this machine" in a["detail"]:
            prog = a["detail"].split("`")[1] if "`" in a["detail"] else ""
            if prog and prog not in missing:
                missing.append(prog)
    # fixed: a failed run of a command that later ran clean;
    # still failing: commands whose LAST run failed
    fixed = []
    for i, (key, label, status, detail, _t) in enumerate(runs):
        if status != "blocked" or "isn't installed" in detail:
            continue
        if any(k == key and st == "done" for k, _l, st, _d, _x in runs[i + 1:]):
            fixed.append((label, detail, key))
    # a missing program counts as sorted out once a later command that
    # starts with it ran clean (e.g. `node app.js` after installing Node)
    pkgs = [p for c in installs for p in _install_targets(c)]
    missing_resolved = [m for m in missing if any(
        st == "done" and _command_program(k) == m for k, _l, st, _d, _x in runs)
        or any(p.lower() in (m.lower(), m.lower() + "js", m.lower() + "3") for p in pkgs)]
    last = {}
    for key, label, status, detail, _t in runs:
        last[key] = (label, status, detail)
    still_failing = [(l, d) for (l, s, d) in last.values() if s == "blocked"
                     and "isn't installed" not in d]
    tests = [(label, status, detail) for key, label, status, detail, t in runs if t]
    passed_runs = [r for r in runs if r[2] == "done"]
    uniq = lambda xs: list(dict.fromkeys(x for x in xs if x))   # noqa: E731
    return {
        "created": uniq(created), "changed": [c for c in uniq(changed) if c not in created],
        "deleted": uniq(deleted), "installs": uniq(installs), "missing": missing,
        "missing_resolved": missing_resolved,
        "installed_packages": uniq(pkgs),
        "runs": runs, "tests": tests, "fixed": fixed, "still_failing": still_failing,
        "ran_ok": bool(passed_runs), "opened_in_browser": opened,
        "notes": list(_ide_turn["notes"]),
        "did_work": bool(created or changed or deleted or installs or runs),
        "seconds": (time.time() - _ide_turn["started"]) if _ide_turn["started"] else 0.0,
    }


def _command_program(cmd):
    """First program word of a shell command (`node app.js` -> node)."""
    for tok in str(cmd or "").replace("&&", " ").split():
        if "=" in tok and not tok.startswith(("-", "/", ".")):
            continue                       # FOO=1 node app.js
        if tok in ("sudo", "npx", "env", "time"):
            continue
        return os.path.basename(tok)
    return ""


_INSTALL_VERB_RE = re.compile(r"\b(?:install|add|i)\b")


def _install_targets(cmd):
    """Package names an install command names (`pip install flask
    requests` -> ['flask', 'requests']; bare `npm install` -> [])."""
    out = []
    for part in re.split(r"&&|;|\|\|", str(cmd or "")):
        if not _INSTALL_CMD_RE.search(part):
            continue
        m = None
        for m in _INSTALL_VERB_RE.finditer(part):
            pass
        if m is None:
            continue
        for tok in part[m.end():].split():
            if tok.startswith("-") or tok in (".", "..") or "/" in tok and not tok.startswith("@"):
                continue
            if tok.startswith("-r") or tok.endswith((".txt", ".toml", ".json")):
                continue
            out.append(re.split(r"[=<>~!]=?|@(?=\d)", tok)[0] if not tok.startswith("@") else tok)
    return [t for t in out if t]


def _join_words(items, limit=4):
    items = [str(i) for i in items if i]
    if len(items) > limit:
        items = items[:limit] + [f"{len(items) - limit} more"]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def compose_ide_work_summary(facts):
    """The written ledger (Markdown) of what the task really did -- used
    when the model's closing reply doesn't already carry a Summary."""
    if not facts.get("did_work"):
        return ""
    out = ["### Summary of work"]
    if facts["created"]:
        out.append("- **Created:** " + ", ".join(_code(p, 80) for p in facts["created"]))
    if facts["changed"]:
        out.append("- **Changed:** " + ", ".join(_code(p, 80) for p in facts["changed"]))
    if facts["deleted"]:
        out.append("- **Removed:** " + ", ".join(_code(p, 80) for p in facts["deleted"]))
    if facts["missing"] or facts["installs"]:
        bits = []
        resolved = facts.get("missing_resolved") or []
        if [m for m in facts["missing"] if m in resolved]:
            bits.append("not installed at first: " + ", ".join(
                _code(m) for m in facts["missing"] if m in resolved))
        if [m for m in facts["missing"] if m not in resolved]:
            bits.append("**still missing:** " + ", ".join(
                _code(m) for m in facts["missing"] if m not in resolved))
        if facts["installs"]:
            bits.append("installed with " + ", ".join(_code(c) for c in facts["installs"]))
        out.append("- **Environment:** " + "; ".join(bits))
    checks = []
    for key, label, status, detail, _t in facts["runs"]:
        mark = "✓" if status == "done" else "✗"
        checks.append(f"{mark} {label}" + (f" — {detail}" if detail else ""))
    if facts["opened_in_browser"]:
        checks.append("✓ Opened it in the browser")
    if checks:
        out.append("- **Checks run:**")
        out.extend(f"  - {c}" for c in checks[-8:])
    if facts["fixed"]:
        out.append("- **Problems found and fixed:** " + "; ".join(
            f"{_code(k)} was failing" + (f" ({d})" if d else "") + " and now passes"
            for l, d, k in facts["fixed"][:5]))
    if facts["still_failing"]:
        out.append("- **Still failing:** " + "; ".join(
            f"{l} — {d}" if d else l for l, d in facts["still_failing"][:3]))
    if not facts["runs"] and not facts["opened_in_browser"]:
        out.append("- **Not run yet:** nothing was executed, so this is untested.")
    return "\n".join(out)


def compose_ide_spoken_summary(facts):
    """A short, natural first-person version of the outcome for Friday to
    say out loud -- used when the model's reply has no {{SPOKEN: ...}}."""
    if not facts.get("did_work"):
        return ""
    parts = []
    made = len(facts["created"]) + len(facts["changed"])
    if facts["created"] and not facts["changed"]:
        what = f"I've built it — {len(facts['created'])} new file{'s' if len(facts['created']) != 1 else ''}"
    elif made:
        what = f"I've made the changes — {made} file{'s' if made != 1 else ''} touched"
    elif facts["deleted"]:
        what = "I've cleaned up the files"
    else:
        what = "I've finished the task"
    checked = []
    if facts["tests"] and all(s == "done" for _l, s, _d in facts["tests"][-1:]):
        checked.append("the tests pass")
    elif facts["ran_ok"] and not facts["still_failing"]:
        checked.append("it runs")
    if facts["opened_in_browser"]:
        checked.append("it opens in the browser")
    if checked:
        what += ", and I checked that " + _join_words(checked)
    parts.append(what + ".")
    resolved = facts.get("missing_resolved") or []
    unresolved = [m for m in facts["missing"] if m not in resolved]
    pkgs = facts.get("installed_packages") or []
    if resolved:
        parts.append(f"{_join_words(resolved)} wasn't installed on your machine, "
                     "so I installed it.")
        extra = [p for p in pkgs if not any(p.lower().startswith(m.lower()) for m in resolved)]
        if extra:
            parts.append(f"I also installed {_join_words(extra)}.")
    if facts["installs"] and not resolved:
        parts.append(f"I installed {_join_words(pkgs)}, which the project needed."
                     if pkgs else "I installed the project's dependencies.")
    if unresolved:
        parts.append(f"{_join_words(unresolved)} isn't installed on your machine, "
                     "so I couldn't run everything — you'll need to install it.")
    if facts["fixed"]:
        n = len(facts["fixed"])
        parts.append(f"I found {'an error' if n == 1 else f'{n} errors'} along the way "
                     f"and fixed {'it' if n == 1 else 'them'}.")
    if facts["still_failing"]:
        parts.append("One check still fails — the details are in the chat.")
    elif not facts["runs"] and not facts["opened_in_browser"]:
        parts.append("I haven't run it yet.")
    parts.append("Tell me if you'd like any changes.")
    return " ".join(p[:1].upper() + p[1:] for p in parts)


def set_circle_rect_provider(fn):
    """Called once by agent_overlay.py: `fn()` returns the floating
    circle's current on-screen (center_x, center_y, diameter), in
    physical screen pixels, or None. The IDE uses it to know where its
    minimize pill sits (under the circle), without importing
    agent_overlay.py (which would be a circular import)."""
    global _circle_rect_provider
    _circle_rect_provider = fn


def set_speak_label_handler(fn):
    """Called once by agent_overlay.py: `fn(text)` speaks `text` aloud
    through Friday's own configured voice, best-effort (silently skipped
    if Friday is already mid-conversation or speech is unavailable).
    Lets the IDE's minimized-panel "pill" near the circle announce which
    panel it represents by name when hovered, without the IDE needing to
    import agent_overlay.py or know anything about Qt/TTS."""
    global _speak_label_handler
    _speak_label_handler = fn



def _run_on_main(fn):
    """Run fn() on the Qt GUI thread that owns the IDE windows and block
    for the result. A plain direct call when already on that thread, or
    when no Qt app/IDE exists yet and we're on the process's main thread
    (simple scripts/tests); otherwise marshaled through _QtThreadBridge."""
    if _on_gui_thread():
        return fn()
    bridge = _main_thread_bridge
    if bridge is None:
        try:
            import qt_panel_bridge
            if qt_panel_bridge.qt_app_running():
                bridge = _QtThreadBridge(None)
        except Exception:  # noqa: BLE001
            bridge = None
    if bridge is None:
        if threading.current_thread() is threading.main_thread():
            return fn()
        raise RuntimeError(
            "the IDE can't be reached from this thread yet — Friday's Qt "
            "app isn't running")
    return bridge.call(fn)



class _AgentHost:
    """The small adapter object IDEApp(agent_host=...) gets. Everything
    the IDE needs from "Friday at large" — without importing agent_overlay.py
    and creating a circular import — goes through this."""

    def ask(self, text, on_done):
        if _chat_handler is None:
            on_done(False, "Friday's chat handler isn't wired up this run.")
            return
        _chat_handler(text, on_done)

    def resume_modal(self, tool_name, resume_id, answer, on_done):
        """Resume a paused IDE / Dev Act Script directly when the user
        submits an in-chat Pop Modal."""
        try:
            from act_scripts import engine as _act_engine
            _act_engine.clear_stop()
        except Exception:  # noqa: BLE001
            pass

        def _worker():
            try:
                if tool_name == "ide_run_dev_task":
                    result = ide_run_dev_task(resume_id=resume_id, answer=answer)
                elif tool_name == "ide_workspace_task":
                    result = ide_workspace_task(resume_id=resume_id, answer=answer)
                else:
                    if _chat_handler is not None:
                        _chat_handler(answer, on_done)
                        return
                    result = f"Unknown modal resume tool: {tool_name}"
                text_out = str(result or "")
                ok = not text_out.lstrip().startswith((
                    "Couldn't run:",
                    "Stopped:",
                    "Stopped by the user",
                    "Dev task error:",
                    "Ide task error:",
                ))
                on_done(ok, text_out)
            except Exception as exc:  # noqa: BLE001
                on_done(False, str(exc))

        threading.Thread(
            target=_worker, name="friday-ide-modal-resume", daemon=True
        ).start()

    def stop_ask(self):
        try:
            from act_scripts import engine as _act_engine
            _act_engine.request_stop()
        except Exception:  # noqa: BLE001
            pass
        if _chat_stop_handler is not None:
            _chat_stop_handler()

    def on_ide_closed(self, app=None):
        """Remove one workspace; its partner stays open and is promoted
        to the full available bounds. Friday shutdown suppresses promotion."""
        global _ide_app, _ide_opened_at, _workspace_pill_owner
        app = app or _ide_app
        if app in _ide_apps:
            _ide_apps.remove(app)
        if app is _workspace_pill_owner:
            _workspace_pill_owner = None
        if _closing_ide_group:
            if not _ide_apps:
                _ide_app = None
                _ide_opened_at = None
                _release_panel_slot("ide")
                _stack_remove_and_reflow("ide")
            return
        if not _ide_apps:
            _ide_app = None
            _ide_opened_at = None
            _release_panel_slot("ide")
            try:
                reflow = _stack_remove_and_reflow("ide")
                for key, idx in reflow:
                    _AGENT_HOST.reposition_pill(key, idx)
            except Exception:  # noqa: BLE001
                pass
            return
        remaining = _ide_apps[-1]
        _activate_workspace(remaining)
        if _workspace_pill_owner is not None:
            try:
                pill = _workspace_pill_owner._pill
                if pill is not None:
                    pill.destroy()
            except Exception:
                pass
            _workspace_pill_owner._pill = None
            _workspace_pill_owner = None
        for other in list(_ide_apps):
            other._workspace_hidden = False
            other._workspace_minimizing = False
            other._pill = None
            try:
                other.resize_to_bounds(*_ide_reference_bounds())
            except Exception:
                pass
        try:
            reflow = _stack_remove_and_reflow("ide")
            for key, idx in reflow:
                _AGENT_HOST.reposition_pill(key, idx)
        except Exception:  # noqa: BLE001
            pass

    def can_open_workspace_window(self):
        return len(_ide_apps) < 2

    def open_workspace_window(self, parent_app):
        return _open_workspace_window(parent_app)

    def register_workspace_pill(self, app, pill):
        _register_workspace_pill(app, pill)

    def refresh_workspace_group(self):
        _refresh_workspace_group_pill()

    def restore_workspace_group(self, selected=None):
        _restore_workspace_group(selected)

    def activate_workspace(self, app):
        _activate_workspace(app)

    def get_circle_rect(self):
        """Best-effort (center_x, center_y, diameter) of Friday's floating
        circle right now, in physical screen pixels, or None if no
        provider is registered (e.g. ide.py was constructed directly by
        a test/script, with no agent_overlay.py circle running at all)
        or the query fails for any reason. Purely cosmetic -- see
        set_circle_rect_provider's docstring."""
        if _circle_rect_provider is None:
            return None
        try:
            return _circle_rect_provider()
        except Exception:  # noqa: BLE001
            return None

    def speak_label(self, text):
        """Best-effort: speaks `text` aloud through Friday's own voice, if
        a handler is registered and Friday isn't already busy with
        something else. Silently does nothing otherwise -- see
        set_speak_label_handler's docstring. Never raises."""
        if _speak_label_handler is None:
            return
        try:
            _speak_label_handler(text)
        except Exception:  # noqa: BLE001
            pass

    def register_ide_chat_notify(self, handler):
        """Called once by the IDE's chat (friday_ide/chat_ops.py) (the IDE never imports
        agent_tools directly -- everything it needs from "Friday at
        large" goes through this host object, same as every other
        method here). Forwards straight to
        agent_tools.set_ide_chat_notify_handler -- see that function's
        docstring for what `handler` is used for."""
        set_ide_chat_notify_handler(handler)

    def register_ide_build_status(self, handler):
        """Called once by the IDE's chat (friday_ide/chat_ops.py), the build-status
        sibling of register_ide_chat_notify above. Forwards straight to
        agent_tools.set_ide_build_status_handler -- see that function's
        docstring for what `handler` is used for."""
        set_ide_build_status_handler(handler)

    def register_ide_task_steps(self, handler):
        """Called once by the IDE's chat (friday_ide/chat_ops.py), the task-steps sibling
        of register_ide_build_status above: the panel's live
        step-by-step trace of what Friday is doing about the user's
        coding task right now. Forwards straight to
        agent_tools.set_ide_task_step_handler -- see that function's
        docstring for what `handler` is used for."""
        set_ide_task_step_handler(handler)

    # ---- unified minimized-pill stacking, shared by the IDE (ide.py)
    # and every app_panels.py panel (Browser/To-do/Settings/...) ----
    # Both subsystems get this exact same _AgentHost instance already
    # (see _panel_manager/IDEApp construction below), so it's the one
    # place both sides can coordinate a single shared vertical stack of
    # pills under the circle without either module importing the other.
    def get_friday_status(self):
        return get_friday_status()

    def get_pill_slot(self, key):
        """0-based slot index `key` ("ide", or an app_panels.py panel
        key) should use in the shared minimized-pill stack, adding it to
        the stack if it isn't tracked yet. Slot 0 is the pill directly
        under the circle; each following slot stacks one pill further
        down, in the order panels were minimized."""
        return _stack_add_and_index(key)

    def release_pill_slot(self, key):
        """Removes `key` from the shared minimized stack (call this once
        its pill is actually gone, e.g. right after destroying it in
        restore_from_pill/_restore_one) and returns
        [(key, new_slot_index), ...] for every other still-minimized
        panel that needs to shift up a slot as a result, so the stack
        never has a gap in the middle of it."""
        return _stack_remove_and_reflow(key)

    def reposition_pill(self, key, slot_index):
        """Dispatches a live reposition of `key`'s already-shown pill to
        whichever subsystem actually owns it -- "ide" is handled
        directly against the live IDEApp instance; anything else is
        routed through the shared AppPanelManager. Used to carry out the
        reflow release_pill_slot() reports. Best-effort, never raises."""
        if key == "ide":
            app = _workspace_pill_owner or _ide_app
            if app is not None:
                try:
                    _run_on_main(lambda: app.reposition_pill_to_slot(slot_index))
                except Exception:  # noqa: BLE001
                    pass
        else:
            try:
                _panel_manager.reposition_pill(key, slot_index)
            except Exception:  # noqa: BLE001
                pass

    def reposition_minimized_pills(self):
        """Repositions the full shared pill stack under the circle's
        current location."""
        for slot_index, key in enumerate(tuple(_MINIMIZED_STACK)):
            self.reposition_pill(key, slot_index)

    # ---- unified single-active-panel placement, shared the same way
    # the pill stack above is -- see the module-level comment just
    # below _AGENT_HOST for the full design ----
    def get_panel_placement(self, key):
        """Decides (and, for whichever other panel was previously
        active, actually carries out minimizing it) exactly where `key`
        should land for its very first on-screen appearance -- a fresh
        open, or a restore from minimized. Returns (bounds, is_maximized,
        note); see _place_new_or_restored_panel's own docstring for the
        full contract."""
        return _place_new_or_restored_panel(key)

    def release_panel_slot(self, key):
        """Releases `key`'s claim on being the one single active/
        maximized panel (call once it's no longer visible, minimized or
        closed) -- a no-op unless `key` actually was the active panel
        right now."""
        _release_panel_slot(key)


_AGENT_HOST = _AgentHost()


def _bounds_geometry(bounds):
    x, y, w, h = bounds
    return f"{int(w)}x{int(h)}+{int(x)}+{int(y)}"


def _workspace_name(app):
    try:
        return app.workspace_display_name()
    except Exception:
        return getattr(app, "_workspace_label", "Workspace")


def _activate_workspace(app):
    """Make tool/chat dispatch target the workspace the user activated."""
    global _ide_app, _main_thread_bridge
    if app not in _ide_apps:
        return
    _ide_app = app
    _main_thread_bridge = _QtThreadBridge(app)
    try:
        app._register_chat()
    except Exception:
        pass


def _open_workspace_window(parent_app):
    """Create the second managed IDE workspace window on the Qt GUI thread."""
    global _ide_app, _main_thread_bridge
    if len(_ide_apps) >= 2:
        try:
            parent_app.panel_error("Friday supports up to two workspace windows for now.")
        except Exception:
            pass
        return False
    if (getattr(parent_app, "_is_placeholder_workspace", lambda: False)()
            and not getattr(parent_app, "_workspace_label", None)):
        parent_app._workspace_label = "Workspace 1"
        try:
            parent_app._refresh_title()
        except Exception:
            pass
    folder = tempfile.mkdtemp(prefix="friday-empty-")
    try:
        app = IDEApp(folder, agent_controlled=True, agent_host=_AGENT_HOST,
                     initial_bounds=_ide_reference_bounds())
    except Exception as exc:
        try:
            parent_app.panel_error("Could not open the new workspace: " + str(exc))
        except Exception:
            pass
        _restore_workspace_group()
        return False
    app._workspace_hidden = False
    _ide_apps.append(app)
    try:
        app._agent_restore_notify = lambda: notify_panel_restored("ide")
        app.on_focus(_activate_workspace)
        app._refresh_title()
        app.set_active_panel(True)
    except Exception:
        pass
    _activate_workspace(app)
    if _workspace_pill_owner is not None:
        _register_workspace_pill(_workspace_pill_owner,
                                  _workspace_pill_owner._pill)
    try:
        app.raise_window()
    except Exception:
        pass
    return True


def _refresh_workspace_group_pill():
    owner = _workspace_pill_owner
    shared = getattr(owner, "_pill", None) if owner is not None else None
    if shared is None or len(_ide_apps) < 2:
        return
    labels = [_workspace_name(w) for w in _ide_apps]
    statuses = [getattr(w, "_panel_status", "normal") for w in _ide_apps]
    shared.set_workspace_group(
        labels, on_restore=lambda: _restore_workspace_group(),
        on_select=lambda index: _restore_workspace_group(index),
        statuses=statuses)


def _register_workspace_pill(app, pill):
    """Keep one pill for the one/two IDE workspace group."""
    global _workspace_pill_owner
    if pill is None or app not in _ide_apps:
        return
    if _workspace_pill_owner is None:
        _workspace_pill_owner = app
        app._pill = pill
    elif _workspace_pill_owner is not app:
        # The second member joined a pill that already represents the
        # group. Destroy its duplicate and route both workspaces through
        # the original circle-connected pill.
        try:
            pill.destroy()
        except Exception:
            pass
        app._pill = None
        app._workspace_hidden = True
    owner = _workspace_pill_owner
    shared = getattr(owner, "_pill", None) if owner is not None else None
    if shared is not None and len(_ide_apps) > 1:
        _refresh_workspace_group_pill()
    # If one partner remains visible, it takes the whole work area while
    # the other stays reachable from the shared pill.
    visible = [w for w in _ide_apps
               if not getattr(w, "_workspace_hidden", False)
               and not getattr(w, "_workspace_minimizing", False)
               and getattr(w, "_pill", None) is None]
    if len(visible) == 1 and len(_ide_apps) > 1:
        try:
            bounds = _ide_reference_bounds()
            visible[0].resize_to_bounds(*bounds)
        except Exception:
            pass


def _restore_workspace_group(selected=None):
    """Parent pill restores both side-by-side; a child name restores just
    that workspace and leaves its partner minimized."""
    global _workspace_pill_owner, _ide_app
    if not _ide_apps:
        return
    if _maximized_panel_key != "ide":
        try:
            _place_new_or_restored_panel("ide")
        except Exception:
            pass
    owner = _workspace_pill_owner
    pill = getattr(owner, "_pill", None) if owner is not None else None
    if pill is not None:
        try:
            pill.destroy()
        except Exception:
            pass
        owner._pill = None
    _workspace_pill_owner = None
    try:
        reflow = _stack_remove_and_reflow("ide")
        for key, idx in reflow:
            _AGENT_HOST.reposition_pill(key, idx)
    except Exception:
        pass

    apps = list(_ide_apps)
    for app in apps:
        app._workspace_minimizing = False
    if selected is not None and isinstance(selected, int):
        selected = apps[selected] if 0 <= selected < len(apps) else None
    if selected is not None and selected in apps:
        for other in apps:
            if other is selected:
                continue
            other._workspace_hidden = False
            if getattr(other, "_pill", None) is None:
                other.minimize_to_pill()
        selected._workspace_hidden = False
        selected._pill = None
        bounds = _ide_reference_bounds()
        try:
            selected.resize_to_bounds(*bounds)
            selected.raise_window()
        except Exception:
            pass
        _activate_workspace(selected)
        notify_panel_restored("ide")
        return

    if len(apps) == 1:
        bounds = _ide_reference_bounds()
        app = apps[0]
        app._workspace_hidden = False
        app._pill = None
        try:
            app.resize_to_bounds(*bounds)
        except Exception:
            pass
        _activate_workspace(app)
        notify_panel_restored("ide")
        return

    x, y, width, height = _ide_reference_bounds()
    gap = max(8, int(width * 0.008))
    left_w = max(1, (width - gap) // 2)
    right_w = max(1, width - gap - left_w)
    bounds_list = [(x, y, left_w, height),
                   (x + left_w + gap, y, right_w, height)]
    for app, bounds in zip(apps[:2], bounds_list):
        app._workspace_hidden = False
        app._pill = None
        try:
            app.resize_to_bounds(*bounds)
        except Exception:
            pass
    _activate_workspace(apps[-1])
    try:
        apps[-1].raise_window()
    except Exception:
        pass
    notify_panel_restored("ide")

# Friday's tracked app panels (Browser/To-do/Settings/Chat/..., so far) —
# see app_panels.py's module docstring for why this deliberately runs on
# its own dedicated Tk thread, separate from the coding IDE (which is QML).
# Reuses the exact same _AGENT_HOST the IDE's own pill already does for
# the circle's position and hover-to-speak, since neither of those is
# actually IDE-specific.
_panel_manager = _app_panels_module.AppPanelManager(agent_host=_AGENT_HOST)

# ---------------------------------------------------------------------
# Unified panel organization: every panel Friday owns -- the IDE and
# every app_panels.py panel -- is treated the same way (per explicit
# user direction), sharing one single on-screen rule: exactly ONE panel
# is ever visible on screen at a time -- "the active panel" -- full
# screen, sized/positioned to Friday's own IDE-style reference bounds
# (see _ide_reference_bounds -- "the IDE's panel size" means this
# fixed, nameable concept, whether or not the IDE itself actually
# happens to be open right now). Every other panel Friday has open is
# minimized, stacked in a single ordered pill under the circle.
#
#   - Opening a brand new panel, or restoring an already-open but
#     currently-minimized one, always makes it the new active panel --
#     full screen, front and center -- and minimizes whatever was
#     previously the active one (if anything) to a pill, automatically,
#     to make room. There's no cap to worry about any more (there used
#     to be one, back when several smaller panels could share the
#     screen at once side by side) -- there's only ever at most one
#     panel visible regardless of how many are open in total.
#   - Explicitly maximizing a panel that's currently minimized does the
#     exact same thing restoring it would: promotes it to active,
#     minimizing whatever was active before. maximize_app and
#     restore_app are deliberately two names for the same single
#     underlying action now, kept as separate tools only because
#     they're both already part of Friday's existing conversational
#     vocabulary ("restore todo" / "maximize todo" should both
#     just work).
#
# All of this lives here, rather than inside ide.py or app_panels.py
# themselves, since this is the one module that already knows about
# both subsystems; neither of them needs to know the other exists.
# ---------------------------------------------------------------------
_ide_opened_at = None        # time.time() of the IDE's current open, or None
_maximized_panel_key = None  # "ide", an app_panels.py key, or None -- the one
                              # single panel currently visible on screen, if any
_friday_status = ("idle", False)
_MINIMIZED_STACK = []        # ordered keys, closest-to-circle (earliest minimized) first
_ACTIVE_FOREIGN_PANEL_KEY = None
_ACTIVE_FOREIGN_PANEL_HANDLE = None
_ACTIVE_FOREIGN_PANEL_WINDOW = None
_ACTIVE_FOREIGN_PANEL_FRAME = None


# ---------------------------------------------------------------------------
# Panel work reports ("Sir, the IDE is done with its task" -- and then the
# FULL report once the user actually re-opens the panel). Friday stores the
# final conclusion text per panel key here; restoring the panel delivers it
# (circle speaks it, the panel itself still shows its own reply on screen).
_PANEL_REPORTS = {}
_PANEL_RESTORE_LISTENERS = []


def store_panel_report(key, text):
    """Remember the last completed-work conclusion for panel `key`. Best
    effort: bare/small content is fine, callers keep full detail in the
    panel's own chat/console."""
    text = (text or "").strip()
    if text:
        _PANEL_REPORTS[key] = text


def has_panel_report(key):
    return bool(_PANEL_REPORTS.get(key))


def take_panel_report(key):
    """Read and clear the pending report for `key` (restore = consumed).
    Returns '' when there is nothing to report."""
    return _PANEL_REPORTS.pop(key, "")


def register_panel_restore_listener(fn):
    """fn(key) is called (never raising) every time a tracked panel
    transitions minimized -> visible. agent_overlay registers the circle's
    voice-delivery path here so this module stays Qt-agnostic."""
    if callable(fn) and fn not in _PANEL_RESTORE_LISTENERS:
        _PANEL_RESTORE_LISTENERS.append(fn)


def notify_panel_restored(key):
    """Called by every restore path (IDE pill, app-panel manager,
    restore_* tool wrappers). Never raises."""
    for fn in list(_PANEL_RESTORE_LISTENERS):
        try:
            fn(key)
        except Exception:  # noqa: BLE001
            pass


_panel_arriving = None   # (key, deadline): a panel Friday is opening/restoring


def _mark_panel_arriving(key):
    global _panel_arriving
    _panel_arriving = (key, time.time() + 4.0)


def panels_on_screen():
    """True while any panel is on screen -- or one is on its way: Friday
    swapping panels minimizes the old one a moment before the new one
    shows, and the panel clock must not blink in between. Any other
    moment with nothing visible is False at once."""
    global _panel_arriving
    keys = visible_panel_keys()
    arriving = _panel_arriving
    if arriving is not None:
        key, deadline = arriving
        if key in keys or time.time() >= deadline:
            _panel_arriving = None          # arrived (or gave up)
        else:
            return True
    return bool(keys)


def visible_panel_keys():
    """Keys of the panels actually on screen right now ("ide" and/or
    app_panels.py keys): open and neither minimized to a pill nor hidden.
    Empty when every panel is closed or minimized. Read-only and never
    blocks (it is polled from the Qt GUI thread by the panel clock,
    friday_overlay/clock.py), never raises."""
    keys = []
    try:
        for app in list(_ide_apps):
            if (getattr(app, "_alive", True)
                    and not getattr(app, "_workspace_hidden", False)
                    and getattr(app, "_pill", None) is None
                    and not getattr(app, "_workspace_minimizing", False)
                    and not getattr(app, "_taskbar_minimized", False)
                    and getattr(app, "_anim", None) not in ("close", "hide")
                    and app.is_window_visible()):
                keys.append("ide")
                break
    except Exception:  # noqa: BLE001
        pass
    mgr = _panel_manager
    try:
        records = list(getattr(mgr, "_panels", {}).items())  # snapshot, no lock
    except Exception:  # noqa: BLE001  -- changed size mid-copy: next poll
        records = []
    for key, rec in records:
        try:
            if rec.get("minimized"):
                continue
            proc = rec.get("proc")
            if proc is not None and proc.poll() is not None:
                continue                      # the app exited on its own
            keys.append(key)
        except Exception:  # noqa: BLE001
            continue
    return keys


def active_panel_window():
    """Return the active panel's QWindow for use as a transient parent.

    Called on Qt's GUI thread by the panel clock. QML panels already own a
    QWindow; Tk and native-app panels are wrapped from their native handle.
    """
    global _ACTIVE_FOREIGN_PANEL_KEY, _ACTIVE_FOREIGN_PANEL_HANDLE
    global _ACTIVE_FOREIGN_PANEL_WINDOW, _ACTIVE_FOREIGN_PANEL_FRAME

    key = _maximized_panel_key
    if key is None:
        _ACTIVE_FOREIGN_PANEL_KEY = None
        _ACTIVE_FOREIGN_PANEL_HANDLE = None
        _ACTIVE_FOREIGN_PANEL_WINDOW = None
        _ACTIVE_FOREIGN_PANEL_FRAME = None
        return None
    if key == "ide":
        return getattr(_ide_app, "_win", None)

    mgr = _panel_manager
    rec = getattr(mgr, "_panels", {}).get(key)
    if rec is None:
        return None
    frame = rec.get("frame")
    window = getattr(frame, "_window", None)
    if window is not None:
        return window

    if frame is not None and callable(getattr(frame, "winfo_id", None)):
        if (_ACTIVE_FOREIGN_PANEL_KEY == key
                and _ACTIVE_FOREIGN_PANEL_FRAME is frame):
            return _ACTIVE_FOREIGN_PANEL_WINDOW
        bridge = getattr(mgr, "_bridge", None)
        if bridge is None:
            return None
        try:
            handle = int(bridge.call(frame.winfo_id))
        except (AttributeError, RuntimeError, tk.TclError) as exc:
            print(f"[Friday] couldn't get the active panel window handle: {exc}",
                  file=sys.stderr)
            return None
    else:
        handle = rec.get("hwnd")
        if handle is None:
            return None
        handle = int(handle)

    if (_ACTIVE_FOREIGN_PANEL_KEY, _ACTIVE_FOREIGN_PANEL_HANDLE) != (key, handle):
        from PySide6.QtGui import QWindow
        window = QWindow.fromWinId(handle)
        if window is None:
            return None
        _ACTIVE_FOREIGN_PANEL_WINDOW = window
        _ACTIVE_FOREIGN_PANEL_KEY = key
        _ACTIVE_FOREIGN_PANEL_HANDLE = handle
        _ACTIVE_FOREIGN_PANEL_FRAME = frame
    return _ACTIVE_FOREIGN_PANEL_WINDOW


def is_panel_minimized(key):
    """True if `key` ("ide", or an app_panels.py panel key) is currently
    showing as a pill under the circle rather than its real window.
    Used by agent_overlay.py to decide whether a status change (paused
    for a decision, finished, hit an error) is worth proactively calling
    out through the circle's own voice at all -- if the panel's real
    window is already on screen, there's no point narrating something
    the user can already just look at."""
    if key == "ide" and _ide_apps:
        return all(getattr(app, "_workspace_hidden", False)
                   or getattr(app, "_pill", None) is not None
                   for app in _ide_apps)
    return key in _MINIMIZED_STACK


def reposition_minimized_pills():
    """Keep every minimized panel pill attached to the floating circle."""
    _AGENT_HOST.reposition_minimized_pills()


def get_friday_status():
    return _friday_status


def report_friday_status(state, is_error=False):
    """Remember Friday's circle state and forward it to the active app panel."""
    global _friday_status
    _friday_status = (state, bool(is_error))
    key = _maximized_panel_key
    if key is not None and key != "ide":
        try:
            _panel_manager.report_friday_status(key, state, is_error)
        except Exception:  # noqa: BLE001
            pass


_PANEL_STATUS_LISTENERS = []

# Panel "working" statuses -- drive the circle's working ring and the
# orange panel/pill borders. "waiting" (paused for a decision) counts as
# still working: the task is suspended, not finished.
PANEL_WORKING_STATUSES = frozenset({"working", "waiting"})


def register_panel_status_listener(fn):
    """fn(key, status) is called (never raising) on every panel status
    change. The circle subscribes to keep its working ring in sync."""
    if callable(fn) and fn not in _PANEL_STATUS_LISTENERS:
        _PANEL_STATUS_LISTENERS.append(fn)


def report_panel_status(key, status):
    """Best-effort: recolors `key`'s minimized-pill outline, if it's
    currently minimized, to reflect what it's doing right now --
    "waiting" (paused, needs a decision -- orange), "done" (finished a
    task while minimized -- green), "error" (hit a problem it can't get
    past on its own -- red), or "normal" (nothing to report, the plain
    default outline). The underlying status is remembered on the owning
    panel itself even when nothing is currently minimized to show it on
    (see IDEApp._panel_status / AppPanelManager's own per-panel record),
    so a panel minimized *after* the status already changed still shows
    the right color immediately, instead of starting blank.

    "ide" is handled directly against the live IDEApp instance, the same
    dispatch pattern _AgentHost.reposition_pill already uses; anything
    else is routed through the shared AppPanelManager (no app_panels.py-
    managed panel actually drives this yet -- To-do/Settings/Browser
    have no "paused/working/erroring" concept of their own today -- but
    the plumbing is generic and ready for a future one, e.g. a
    long-running video-generation panel, built the same way the IDE's
    own chat-driven tasks already are). Never raises.
    """
    if key == "ide":
        app = _ide_app
        if app is not None:
            try:
                _run_on_main(lambda: app.set_panel_status(status))
            except Exception:  # noqa: BLE001
                pass
    else:
        try:
            _panel_manager.set_status(key, status)
        except Exception:  # noqa: BLE001
            pass
    for fn in list(_PANEL_STATUS_LISTENERS):
        try:
            fn(key, status)
        except Exception:  # noqa: BLE001
            pass


def has_internet_connectivity(timeout=2.0):
    """True if a plain TCP connection to a well-known, highly-available
    public DNS resolver (Cloudflare's 1.1.1.1:53, falling back to
    Google's 8.8.8.8:53) succeeds within `timeout` seconds. Deliberately
    not an HTTP/HTTPS request to any AI provider's own domain -- this is
    meant to answer "is there a working internet connection at all right
    now", not "is Gemini/Groq/Mistral specifically reachable", so a
    provider-specific outage never gets mistaken for a local
    connectivity problem (see agent_overlay.py's
    _looks_like_connectivity_error/_ConnectivityRetryTracker, which use
    this exact function to decide when to retry a connectivity-failed
    request automatically). A bare TCP handshake on the DNS port is used
    rather than an actual DNS query -- cheap, fast, and needs no extra
    dependency -- since merely completing the handshake already proves a
    real route to the open internet exists. Never raises -- False on any
    failure (DNS resolution itself failing, connection refused, timeout,
    or anything else).
    """
    for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            with socket.create_connection(host, timeout=timeout):
                return True
        except OSError:
            continue
    return False


def _stack_add_and_index(key):
    if key not in _MINIMIZED_STACK:
        _MINIMIZED_STACK.append(key)
    return _MINIMIZED_STACK.index(key)


def _stack_remove_and_reflow(key):
    if key in _MINIMIZED_STACK:
        _MINIMIZED_STACK.remove(key)
    return [(k, i) for i, k in enumerate(_MINIMIZED_STACK)]


def _label_for(key):
    if key == "ide":
        return "the IDE"
    rec = _panel_manager._panels.get(key)
    return rec["label"] if rec else key


def _ide_reference_bounds():
    """(x, y, w, h) -- Friday's own agent-controlled IDE geometry
    formula: the one shared "maximized/full screen" reference size and
    position every panel (the IDE included) fills while it's the
    single active one on screen. Computed fresh against the current
    screen size every single time, independent of whatever size the
    IDE's own window happens to be sitting at right this moment (it
    might currently be minimized to a pill, if something else is the
    active panel) and independent of whether the IDE is even open at
    all right now."""
    sw, sh = _panel_manager.screen_size()
    return _ide_module.compute_agent_controlled_bounds(sw, sh)


def _minimize_key_to_pill(key):
    """Minimizes `key` (the IDE or an app_panels.py panel) down to its
    pill under the circle -- used whenever some other panel is about to
    become the new single active/visible one, same mechanics
    minimize_app's own single-panel path uses."""
    if key == "ide":
        _minimize_ide_panel()
    else:
        _panel_manager.minimize(key)


def _place_new_or_restored_panel(key):
    """Call right before `key` (the IDE, or an app_panels.py key) is
    about to become visible -- a fresh open(), or a restore() from
    minimized. Friday only ever shows one single panel on screen at a
    time: `key` always becomes that one panel, full screen, at Friday's
    own IDE-style reference bounds -- and whatever panel was
    previously the active one (if any, and if it isn't `key` itself) is
    minimized to a pill under the circle first, automatically, to make
    room.

    Returns (bounds, is_maximized, note) -- `is_maximized` is always
    True (there's no other state left to land in any more -- a panel is
    either the one active/maximized one, or it's minimized); `note`
    explains which other panel, if any, just got minimized to make room
    for this one. `bounds` is _ide_reference_bounds() in every case
    except one: the IDE being opened fresh (not restored -- `_ide_app`
    doesn't exist yet). That one case deliberately returns None instead
    -- see the comment inline below for why skipping the call actually
    matters there, not just style.
    """
    global _maximized_panel_key
    prev = _maximized_panel_key
    note = ""
    _mark_panel_arriving(key)
    if prev is not None and prev != key:
        note = f" ({_label_for(prev)} was minimized to make room for it.)"
        _minimize_key_to_pill(prev)
    _maximized_panel_key = key
    _apply_active_panel_flag(key, True)
    if key == "ide" and _ide_app is None:
        # The IDE doesn't exist yet (a fresh open, not a restore of an
        # already-running one): return None and let IDEApp compute the
        # same reference bounds itself once its window exists (that
        # avoids spinning up the panel manager's background host just to
        # measure the screen).
        return None, True, note
    return _ide_reference_bounds(), True, note


def _apply_active_panel_flag(key, active):
    """Best-effort: tells `key`'s own panel object (the IDE, or an
    app_panels.py panel's frame) whether it's currently Friday's single
    active/maximized panel right now -- the one in the unified
    placement system's one center/maximized slot -- so it can show
    (active) or stop showing (not active) the pulsing accent
    active-panel border (see panel_glow.ActiveGlowAnimator, and
    IDEApp/EmbeddedAppPanel/QmlPanelAdapter's own set_active_panel
    methods). Purely cosmetic, never raises. A no-op if `key` is None
    or isn't actually open right now (e.g. it was just closed outright
    rather than minimized)."""
    if key is None:
        return
    try:
        if key == "ide":
            if _ide_app is not None:
                _run_on_main(lambda: _ide_app.set_active_panel(active))
        else:
            rec = _panel_manager._panels.get(key)
            frame = rec.get("frame") if rec is not None else None
            if frame is not None:
                def update_frame():
                    frame.set_active_panel(active)
                    if active and hasattr(frame, "set_friday_status"):
                        frame.set_friday_status(*get_friday_status())

                _panel_manager._bridge.call(update_frame)
    except Exception:  # noqa: BLE001
        pass


def _release_panel_slot(key):
    """Reverse of _place_new_or_restored_panel's bookkeeping -- call
    whenever `key` stops being visible (minimized or closed). A no-op
    unless `key` was actually the one single active/maximized panel
    right now (there's nothing else to release -- anything that isn't
    the active panel is already minimized). The maximized/center slot,
    once vacated, is simply left empty -- nothing auto-promotes into
    it; that only ever happens via an explicit later open()/restore()/
    maximize_app() call."""
    global _maximized_panel_key, _panel_arriving
    if _panel_arriving is not None and _panel_arriving[0] == key:
        _panel_arriving = None              # it's leaving, not arriving
    if _maximized_panel_key == key:
        _maximized_panel_key = None
        _apply_active_panel_flag(key, False)


def is_agent_mode_on() -> bool:
    """True if Friday's IDE is currently open."""
    return _ide_app is not None


def get_ide_pid():
    """The running IDE's process id, or None if it isn't open. The IDE is
    one of Friday's own windows now (not a separate process), so while it's
    open this is simply Friday's own pid -- kept for anything that still
    wants a liveness-by-pid signal."""
    return os.getpid() if is_agent_mode_on() else None


def _resolve_folder_hint(hint: str) -> str:
    """Turn a spoken/typed folder reference into a real absolute path.

    Looks, in order: (1) inside the IDE's currently OPEN workspace --
    folders the agent just created there (e.g. "switchable-lamp" made by
    ide_create_folder at the workspace root) are exactly here, and WITHOUT
    this check ide_open_folder would fail with 'couldn't find it' on a
    folder that's plain to see in the Explorer; (2) the hint as a literal
    path (expanding ~ and resolving relative paths); (3) a shallow,
    exact-name search of a handful of common top-level locations (home,
    Desktop, Documents, Downloads, and the Friday agent workspace) -- not
    a full-disk crawl.
    """
    hint = hint.strip().strip('"').strip("'")
    # (1) the open IDE workspace root itself and its direct children
    try:
        if _ide_app is not None:
            ws_root = os.path.abspath(getattr(_ide_app, "root_dir", "") or "")
            target_name = os.path.basename(hint.rstrip("/\\")).lower()
            if os.path.isdir(ws_root):
                if os.path.basename(ws_root.rstrip("/\\")).lower() == target_name:
                    return ws_root
                child = os.path.join(ws_root, os.path.basename(hint.rstrip("/\\")))
                if os.path.isdir(child):
                    return os.path.abspath(child)
    except Exception:  # noqa: BLE001
        pass

    # (2) a literal/explicit path
    literal = os.path.abspath(os.path.expanduser(hint))
    if os.path.isdir(literal):
        return literal

    home = os.path.expanduser("~")
    search_roots = [
        home,
        os.path.join(home, "Desktop"),
        os.path.join(home, "Documents"),
        os.path.join(home, "Downloads"),
        _IDE_HOME_DIR,
    ]
    try:  # Friday's workspace database -- created/cloned projects
        import memory as _mem
        search_roots.extend(_mem.workspace_db_dirs().values())
    except Exception:  # noqa: BLE001
        pass
    target_name = os.path.basename(hint.rstrip("/\\")).lower()
    matches = []
    for root in search_roots:  # (3) the common top-level locations
        if not os.path.isdir(root):
            continue
        try:
            for entry in os.scandir(root):
                if entry.is_dir() and entry.name.lower() == target_name:
                    matches.append(os.path.abspath(entry.path))
        except OSError:
            continue

    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise LookupError(
            "found more than one folder named '%s': %s — please give the "
            "full path instead." % (target_name, "; ".join(matches)))
    raise FileNotFoundError(
        f"couldn't find a folder named '{hint}' in your home, Desktop, "
        f"Documents, Downloads, or Friday-Agent-Workspace folders. Try giving "
        f"the full path instead.")


def _create_ide_session(start_dir, initial_bounds):
    """Build the first workspace window. Runs ON the Qt GUI thread (the
    IDE is a QML window of Friday's own Qt app -- no separate GUI thread
    or mainloop any more); the window reports its own close through
    _AgentHost.on_ide_closed."""
    global _ide_app, _main_thread_bridge, _ide_apps, _workspace_pill_owner
    global _closing_ide_group, _ide_thread
    _ide_thread = threading.current_thread()
    app = IDEApp(start_dir, agent_controlled=True, agent_host=_AGENT_HOST,
                 initial_bounds=initial_bounds)
    _ide_apps = [app]
    _workspace_pill_owner = None
    _closing_ide_group = False
    app._workspace_hidden = False
    app.on_focus(_activate_workspace)
    _ide_app = app
    _main_thread_bridge = _QtThreadBridge(app)
    try:
        app._agent_restore_notify = lambda: notify_panel_restored("ide")
    except Exception:  # noqa: BLE001
        pass
    if _maximized_panel_key == "ide":
        try:
            app.set_active_panel(True)
        except Exception:  # noqa: BLE001
            pass
    return app


def _open_ide_session(start_dir, initial_bounds):
    """agent_mode_on()'s hand-off onto the GUI thread. Returns an error
    string, or None on success."""
    try:
        import qt_panel_bridge
        if not _on_gui_thread() and not qt_panel_bridge.qt_app_running():
            if threading.current_thread() is not threading.main_thread():
                return "Friday's Qt app isn't running"
            # plain script/test on the main thread: IDEApp makes the
            # QApplication itself and this thread becomes the GUI thread
            _create_ide_session(start_dir, initial_bounds)
            return None
        _QtThreadBridge(None).call(lambda: _create_ide_session(start_dir, initial_bounds))
    except Exception as exc:  # noqa: BLE001
        return str(exc)
    return None


def handoff_chat_to_ide(prompt: str) -> str:
    """Bring the IDE forward and submit a Chat-panel handoff to its coding chat.

    Opens one empty IDE workspace if none exists, restores minimized workspace
    windows, then submits the supplied conversation brief through the IDE's
    normal coding-scoped chat path. Never exceeds the existing two-workspace cap.
    """
    text = str(prompt or "").strip()
    if not text:
        raise ValueError("There is no conversation content to move to the IDE.")
    if not _ide_apps:
        result = agent_mode_on()
        if not _ide_apps:
            raise RuntimeError(result or "Friday couldn't open the IDE.")

    def restore_and_submit():
        app = _ide_app if _ide_app in _ide_apps else _ide_apps[-1]
        if any(getattr(workspace, "_workspace_hidden", False)
               or getattr(workspace, "_pill", None) is not None
               for workspace in _ide_apps):
            _restore_workspace_group()
            if app in _ide_apps:
                _activate_workspace(app)
                try:
                    if hasattr(app, "raise_window"):
                        app.raise_window()
                    elif hasattr(app, "focus_force"):
                        app.focus_force()
                except Exception:  # noqa: BLE001
                    pass
            else:
                app = _ide_app if _ide_app in _ide_apps else _ide_apps[-1]
        panel = getattr(app, "chat_panel", None)
        if panel is None:
            raise RuntimeError("The IDE's Friday Chat panel isn't available.")
        panel._submit_text(text)
        return _workspace_name(app)

    workspace_name = _run_on_main(restore_and_submit)
    return f"Conversation moved to the IDE chat in {workspace_name}. Friday is ready to work from that context."


def agent_mode_on(folder: str = "") -> str:
    """Turn on Agent Mode: opens the bundled IDE so you can see code being written live, ready for real coding work.

    Call this when the user asks to start coding, write a program, build
    a project, or explicitly says something like "turn on agent mode" or
    "open the IDE". If a folder isn't given, the IDE opens empty — you can
    still create files immediately (a fresh workspace folder is set up
    automatically the first time you write something), or the user can ask
    to open a specific existing folder afterwards.

    Args:
        folder: Optional name or path of an existing folder to open right
            away instead of starting empty (e.g. "my-project" or
            "C:/Users/me/Documents/my-project").
    """
    if is_agent_mode_on():
        if folder:
            return ide_open_folder(folder)
        return "Agent Mode is already on — the IDE is already open."

    start_dir = None
    if folder:
        try:
            start_dir = _resolve_folder_hint(folder)
        except (FileNotFoundError, LookupError) as exc:
            return f"Couldn't turn on Agent Mode: {exc}"
    if start_dir is None:
        start_dir = tempfile.mkdtemp(prefix="friday-empty-")

    # Decide (and, for whatever panel was previously active, actually
    # carry out minimizing it to make room) exactly where the IDE
    # should land *before* it actually opens -- always Friday's one
    # single active/maximized slot, full screen -- see
    # _place_new_or_restored_panel's own docstring.
    initial_bounds, _is_maximized, cap_note = _place_new_or_restored_panel("ide")

    error = _open_ide_session(start_dir, initial_bounds)
    if error:
        return f"Couldn't turn on Agent Mode: {error}"

    global _ide_opened_at
    _ide_opened_at = time.time()

    if folder:
        return f"Agent Mode is on. Opened '{os.path.basename(start_dir)}' in the IDE.{cap_note}"
    return f"Agent Mode is on. The IDE is open and empty — tell me what to build.{cap_note}"


_PANEL_NAMES_FOR_IDE = ("ide", "the ide", "code editor", "coding", "code")


def _minimize_ide_panel(wait_for_pill=True):
    if not is_agent_mode_on():
        return "The IDE isn't open right now."
    if is_panel_minimized("ide"):
        return "The IDE workspace group is already minimized."
    if len(_ide_apps) <= 1:
        _release_panel_slot("ide")
    try:
        _AGENT_HOST.get_pill_slot("ide")
    except Exception:
        pass
    target = _ide_app
    _run_on_main(lambda: target.minimize_to_pill())
    if wait_for_pill and not _on_gui_thread():
        deadline = time.time() + 1.0
        while time.time() < deadline:
            if is_panel_minimized("ide"):
                break
            try:
                if target is not None and _run_on_main(
                        lambda: getattr(target, "_pill", None) is not None):
                    break
            except Exception:
                break
            time.sleep(0.02)
    return "Minimized the active workspace under the circle."


def _restore_ide_panel(assign_slot=True):
    if not is_agent_mode_on():
        return "The IDE isn't open right now."
    if _workspace_pill_owner is None:
        return "No workspace is minimized under the circle."
    _run_on_main(_restore_workspace_group)
    return "Restored the IDE workspace group."


def open_in_friday_browser(url: str) -> str:
    """Open `url` (a web address, file:// page or local dev server) in a
    new tab of Friday's own Browser panel, opening the panel first if
    needed. The one entry point every non-tool "open this web page" path
    uses -- the IDE's Run > Open in Browser and dev-server auto-open, and
    links clicked in Friday's chat -- so web content always lands in his
    browser rather than an external one. Call from any thread except the
    Qt GUI thread (it may wait for the panel to open)."""
    url = str(url or "").strip()
    if not url:
        return "Couldn't open an empty address."
    if _panel_manager is None:
        return "Couldn't open the Browser: Friday's panels aren't running."
    return _panel_manager.open("browser", url=url)


def open_app(name: str, url: str = "", content: str = "") -> str:
    """Opens one of Friday's own panels — Browser, To-do, Settings,
    Chat, Image Generation or Video Generation — as one of his tracked
    panels, exactly the way opening the IDE already is: Friday launches
    it and remembers it as his (ide_list_open_tabs/ide_close_tab are a
    different, narrower thing — those are for tabs *inside* the IDE's
    own code editor, not top-level apps like this).

    To-do is Friday's own to-do list panel (Qt Quick, like Settings and
    Chat): named lists (Personal, Work, ...), smart views (Today,
    Planned, All, Completed), subtasks, priorities, due dates and
    reminders that ring through the panel clock. It shows the same tasks
    the task tools (add_task, list_tasks, complete_task, update_task,
    delete_task, manage_task_lists) change, live -- you don't need to open
    it to manage tasks; open it when the user wants to see the list.
    "open notepad"/"open my notes" also open it (the old Notepad was
    replaced by this panel).

    Settings is also Friday's own fully built-in panel (same mechanism
    as To-do, no real OS process at all) — it lists every AI model/API
    key Friday knows about, grouped by faculty (Thinking, Review,
    Coding, Image Generation, Audio Generation, Video Generation,
    Research, Embedding, Text Generation, Transcription), with keys
    shown masked and a real, live connectivity check (green check / red
    x) per model, plus a way to add a brand-new custom provider. Call
    this for "open settings"/"open the settings panel"/"show me the AI
    model settings"/"I want to check my API keys" or anything else about
    managing Friday's AI providers or their keys — there is nothing to
    configure about this one beyond opening it; it has its own in-panel
    Add/Edit/Remove/Check controls once it's open.

    Browser is Friday's own built-in web browser panel (tabs, history,
    DuckDuckGo search) that the user and Friday share -- "open the
    browser", "open a browser" and "open chrome" all mean this one (the
    Chrome panel was removed). Pass `url` to open a page in it (or in a new
    tab when it's already open). ALL of Friday's web work happens here:
    web_search and the browser_* tools run in this same window, and the
    IDE's "Open in Browser" opens here too. There is no Calculator panel
    any more -- do arithmetic yourself, or build/run a calculator in the IDE
    if the user asks for one.

    Chat, Profile, Image Generation, and Video Generation are four more
    fully built-in panels (same no-real-process mechanism as To-do/
    Settings). Chat hosts the complete CustomTkinter Quiet Chat local-UI
    surface. Image Generation hosts the complete CustomTkinter Quiet
    Image surface, which can genuinely produce deterministic PNG/JPEG/
    WebP art studies with its local Pillow renderer; Video Generation
    hosts the complete CustomTkinter Quiet Video surface, which can
    genuinely produce deterministic GIF/MP4 motion studies with its local
    Pillow/imageio renderer. Neither local renderer is an AI provider, so
    never describe either one as AI image/video generation. Profile
    remains an honest empty draft surface: pressing Enter preserves the
    draft and explains that no backend is connected — don't claim to
    have replied with anything through it.

    Call this for "open the browser"/"open chrome"/"open my to-do list"/
    "open settings"/"open chat"/"open my profile"/"open image
    generation"/"open video generation" — this really opens the real
    panel, it does not simulate
    it inside the IDE. Use ide_open_folder/ide_create_file etc. instead
    for anything that's actually about writing/running code in the IDE.

    Friday only ever shows one single panel on screen at a time. A
    freshly-opened panel always takes that one slot — full screen,
    front and center — and whatever was active before (the IDE or
    another app panel, if anything) is automatically minimized to a
    pill under the circle to make room, same as restore_app/
    maximize_app do. (If the app you're opening is already open and
    already visible, this is a no-op; if it's already open but
    minimized, it's simply restored/promoted to active instead of
    opening a second copy.)

    Args:
        name: which app to open — "browser", "todo", "settings",
            "chat", "image generation" or "video generation".
        url: Browser only. A web address (or search words) to open — a new
            tab if the Browser is already open.
        content: Optional text. To-do adds each line as a new task in its
            first list (prefer add_task for real tasks); Chat, Image Generation, and Video
            Generation put it into their respective prompt/composer as an
            editable, unsent draft. Leave blank for a blank/default draft.
    """

    # Where this app lands -- always the one single active/maximized
    # slot, minimizing whatever was previously active to make room, or
    # nothing extra at all if it's already open and visible, or already
    # open and gets a new tab added instead -- is all decided internally
    # by _panel_manager.open() itself now (via
    # AppPanelManager._decide_placement(), which calls back into this
    # module's own _place_new_or_restored_panel()), the same shared
    # system agent_mode_on() uses for the IDE.

    # The IDE itself is every panel list's first member now (the
    # right-click "Open panel" submenu, the Ctrl+K launcher, and the
    # typed/spoken instant recognizer are all sourced from
    # app_panels.KNOWN_APPS), but the IDE is NOT a panel-manager window --
    # it lives in this module's own Tk window system, so intercept it
    # here: "open the ide" is exactly what agent_mode_on() already does,
    # instantly and with no model involved.
    key = _app_panels_module.resolve_app_key(name)
    if key == "ide":
        return agent_mode_on()
    return _panel_manager.open(name, url=url or None, content=content or None)


def list_open_apps() -> str:
    """Lists every top-level panel Friday currently has open — the IDE
    (if it's open) plus any panels he's opened on command (Browser,
    To-do, Settings, Chat, ...) — and whether each is minimized.

    Call this before acting on an ambiguous "minimize that"/"close that
    tab"/"what do you have open" so you check what's actually open
    instead of guessing which one the user means. (For tabs *inside*
    the IDE's own code editor specifically, use ide_list_open_tabs
    instead — that's a different, narrower listing.)
    """
    lines = []
    if is_agent_mode_on():
        try:
            rows = _run_on_main(lambda: [
                (_workspace_name(app), bool(getattr(app, "_workspace_hidden", False)
                                             or getattr(app, "_pill", None)))
                for app in _ide_apps])
        except Exception:  # noqa: BLE001
            rows = [("IDE", is_panel_minimized("ide"))]
        for name, minimized in rows:
            lines.append("- %s (%s)" %
                         (name, "minimized" if minimized else "open"))
    external = _panel_manager.list_panels()
    if not external.startswith("No app panels"):
        lines.extend(external.splitlines())
    if not lines:
        return "No panels are open right now — nothing to list."
    return "\n".join(lines)


def get_environment_snapshot() -> str:
    """Short, always-current summary of what's actually on screen right
    now: which panels are open, and which one (if any) currently has the
    shared maximized/focused slot, plus -- if Agent Mode is on -- the
    IDE's own sidebar view and active editor tab. This is the "ambient
    awareness" counterpart to list_open_apps()/ide_list_open_tabs(): it's
    not a tool the model calls on demand, it's folded straight into every
    reply's context automatically by agent_overlay.py's AIWorker (see
    _load_environment_context() there), so Friday never has to guess or
    ask "what do you have open?" before answering a question about it.

    Never raises and never blocks on a dead/unreachable UI thread for
    long -- worst case this quietly says a bit less than it could,
    rather than ever delaying a reply.
    """
    lines = []

    if is_agent_mode_on():
        def _snapshot_ide():
            buffers = getattr(_ide_app, "buffers", None) or []
            current = getattr(_ide_app, "current", None)
            active_tab = None
            active_tab_modified = False
            if buffers and isinstance(current, int) and 0 <= current < len(buffers):
                b = buffers[current]
                active_tab = b.get("path") or b.get("name")
                active_tab_modified = bool(b.get("modified"))
            sidebar = getattr(_ide_app, "sidebar", None)
            return {
                "minimized": getattr(_ide_app, "_pill", None) is not None,
                "sidebar_visible": getattr(_ide_app, "sidebar_visible", None),
                "sidebar_mode": getattr(sidebar, "mode", None),
                "active_tab": active_tab,
                "active_tab_modified": active_tab_modified,
            }

        try:
            info = _run_on_main(_snapshot_ide)
        except Exception:  # noqa: BLE001
            info = None

        if info is None:
            lines.append("- The IDE is open (couldn't check its current state just now).")
        elif info["minimized"]:
            lines.append("- The IDE is open but minimized to a pill.")
        else:
            detail = []
            if info["sidebar_visible"] and info["sidebar_mode"]:
                detail.append(f'sidebar showing "{info["sidebar_mode"]}"')
            elif info["sidebar_visible"] is False:
                detail.append("sidebar hidden")
            if info["active_tab"]:
                dirty = " (unsaved changes)" if info["active_tab_modified"] else ""
                detail.append(f'active file: {info["active_tab"]}{dirty}')
            suffix = f" — {', '.join(detail)}" if detail else ""
            lines.append(f"- The IDE is open and active{suffix}.")

    # App panels (Browser, To-do, Settings, ...) --
    # _live_panels() is a plain lock-protected dict read, no Tk-thread
    # marshaling needed, same as list_panels()/list_open_apps() above.
    try:
        panels = _panel_manager._live_panels()
    except Exception:  # noqa: BLE001
        panels = {}
    if panels:
        for rec in panels.values():
            state = "minimized" if rec.get("minimized") else "open"
            if rec.get("maximized"):
                state += ", currently active/focused"
            lines.append(f"- {rec['label']} ({state})")

    if not lines:
        return (
            "\n\n--- What's currently on screen (always current, not "
            "from memory) ---\nNothing else is open right now — no IDE, "
            "no other app panels."
        )
    return (
        "\n\n--- What's currently on screen (always current, not from "
        "memory) ---\n" + "\n".join(lines)
    )


def minimize_app(which: str) -> str:
    """Minimizes one of Friday's open top-level panels — the IDE, or a
    panel he opened (Browser, To-do, Settings, Chat, ...) — down into a
    small pill tucked under his floating circle. Pass "all" to minimize
    everything currently open at once.

    If the name is ambiguous (matches more than one open panel) or
    matches none, this says so instead of guessing — call
    list_open_apps first and ask the user which one they mean whenever
    that happens, rather than acting on a guess.
    """
    # Minimizing any panel releases its claim on being the one single
    # active/maximized panel, if it held one -- handled internally now
    # (AppPanelManager._minimize_one and _minimize_ide_panel both call
    # _release_panel_slot themselves), so nothing extra is needed here
    # beyond picking which panel(s) to actually minimize.
    w = (which or "").strip().lower()
    if w == "all":
        results = []
        if is_agent_mode_on():
            results.append(_minimize_ide_panel())
        results.append(_panel_manager.minimize("all"))
        return " ".join(r for r in results if r)
    if w in _PANEL_NAMES_FOR_IDE:
        return _minimize_ide_panel()
    return _panel_manager.minimize(which)


def restore_app(which: str) -> str:
    """Restores one of Friday's minimized top-level panels (the IDE or
    a native app he opened) back to being Friday's single active/
    visible panel — full screen, front and center (restoring and
    maximizing are deliberately the same action now: there's no other,
    smaller on-screen state left to restore into, since Friday only
    ever shows one single panel at a time — see maximize_app). Whatever
    else was previously the active panel (if anything) is automatically
    minimized to a pill under the circle to make room.

    Pass "all" to restore the single most-recently-minimized panel —
    since at most one panel can ever be visible at once, "restore
    everything" isn't literally possible any more; this picks up where
    a user would most likely mean to continue from.
    """
    w = (which or "").strip().lower()
    if w == "all":
        if not _MINIMIZED_STACK:
            return "Nothing is minimized right now."
        return restore_app(_MINIMIZED_STACK[-1])
    if w in _PANEL_NAMES_FOR_IDE:
        return _restore_ide_panel()
    return _panel_manager.restore(which)


def minimize_active_panel_for_circle_drag():
    """Temporarily tuck the active panel under the circle while it moves.

    Returns the panel key so the caller can restore it after the drag.
    The IDE's minimize animation is allowed to finish asynchronously.
    """
    key = _maximized_panel_key
    if key is None:
        return None
    if key == "ide":
        _minimize_ide_panel(wait_for_pill=False)
    else:
        _panel_manager.minimize(key)
    return key


def restore_circle_drag_panel(key):
    """Restore a panel temporarily minimized for a circle drag.

    Returns False only while the IDE's minimize animation is still
    running; the caller can retry from its UI timer.
    """
    if not key or _maximized_panel_key is not None:
        return True
    if is_panel_minimized(key):
        restore_app(key)
        return True
    if key == "ide" and is_agent_mode_on():
        try:
            minimizing = _run_on_main(
                lambda: any(getattr(app, "_workspace_minimizing", False)
                            for app in _ide_apps))
        except Exception:
            minimizing = False
        return not minimizing
    return True


def maximize_app(which: str) -> str:
    """Makes one of Friday's open panels the single active/visible one
    on screen -- full screen, at Friday's own IDE-style reference
    size/position ("the IDE's panel size", the same one every panel
    uses the instant it's opened -- see open_app). Only one panel is
    ever visible at a time: whatever else was previously the active
    one (if anything) is minimized to a pill under the circle to make
    room, exactly like opening or restoring a new panel already does.
    If the target is currently minimized, it's restored and promoted
    straight to active in one step -- maximize_app and restore_app are
    deliberately the same underlying action now (see the module-level
    comment above _ide_opened_at for why), kept as two separate tools
    only because they're both already part of Friday's conversational
    vocabulary. Works whether or not the IDE happens to be open right
    now -- "the IDE's panel size" is a fixed, nameable reference, not
    something that needs a live IDE window to measure.

    Pass "ide" to make the IDE itself the active/front panel again.
    """
    global _maximized_panel_key
    w = (which or "").strip().lower()

    if w in _PANEL_NAMES_FOR_IDE:
        if not is_agent_mode_on():
            return "The IDE isn't open right now."
        target_key, label, rec = "ide", "The IDE", None
    else:
        matches = _panel_manager._match(which)
        if not matches:
            return (f"No open app panel matches '{which}'. Here's what's "
                     f"open:\n{list_open_apps()}")
        if len(matches) > 1:
            names = ", ".join(r["label"] for _, r in matches)
            return (f"More than one open panel matches '{which}': {names}. "
                     "Ask the user which one they mean before maximizing anything.")
        target_key, rec = matches[0]
        label = rec["label"]

    if _maximized_panel_key == target_key:
        return f"{label} is already the maximized, active panel."

    prev = _maximized_panel_key

    # A minimized target must go through the ordinary restore path:
    # that path demotes the currently-active panel before making this
    # one visible. Bringing the target up first and only minimizing the
    # previous panel later caused a visible overlap (and the IDE's own
    # pill click used to bypass the shared placement policy entirely).
    if target_key == "ide":
        try:
            minimized = _run_on_main(lambda: getattr(_ide_app, "_pill", None) is not None)
        except Exception:  # noqa: BLE001
            minimized = False
        if minimized:
            restored = _restore_ide_panel()
            if not restored.startswith("Restored the IDE"):
                return restored
            note = (f" ({_label_for(prev)} was minimized to make room for it.)"
                    if prev is not None and prev != target_key else "")
            return f"{label} is now the maximized, active panel.{note}"
    elif rec.get("minimized"):
        restored = _panel_manager.restore(target_key)
        prefix = f"Restored {label}."
        if not restored.startswith(prefix):
            return restored
        note = (f" ({_label_for(prev)} was minimized to make room for it.)"
                if prev is not None and prev != target_key else "")
        return f"{label} is now the maximized, active panel.{note}"

    bounds = _ide_reference_bounds()
    if target_key == "ide":
        try:
            _run_on_main(lambda: (_ide_app.resize_to_bounds(*bounds),
                                   _ide_app.is_window_visible() or _ide_app.reveal_window(),
                                   _ide_app.raise_window()))
        except Exception:  # noqa: BLE001
            pass
    else:
        ok, reason = _panel_manager.maximize_panel(target_key, bounds)
        if not ok:
            return f"Couldn't maximize {label}: {reason or 'unknown error'}"

    # Only one panel is ever shown on screen at a time now -- whatever
    # was active before (if anything, and if it isn't this same panel)
    # gets minimized to make room, through the exact same
    # _release_panel_slot flow that clears its own active flag, the
    # same thing opening/restoring a new panel already triggers.
    # Deliberately done *before* reassigning _maximized_panel_key below
    # -- _release_panel_slot's own "is this the active one?" check
    # needs `prev` to still actually be the recorded active key when it
    # runs, or it would silently skip clearing its active-panel flag.
    note = ""
    if prev is not None and prev != target_key:
        note = f" ({_label_for(prev)} was minimized to make room for it.)"
        _minimize_key_to_pill(prev)

    _maximized_panel_key = target_key
    # target_key's own mover call above (resize_to_bounds for the IDE,
    # or AppPanelManager.maximize_panel -> frame.maximize_to for
    # anything else) already flagged it active in the app_panels.py
    # case; this call is what actually does it for the IDE (which has
    # no such mover-based hook) and is a harmless no-op repeat
    # otherwise (set_active_panel is idempotent).
    _apply_active_panel_flag(target_key, True)

    return f"{label} is now the maximized, active panel.{note}"


def close_app(which: str) -> str:
    """Closes one of Friday's open top-level panels — the IDE (same as
    agent_mode_off) or a panel he opened (Browser, To-do, Settings,
    Chat, ...). Pass "all" to close everything currently open.

    Same ambiguity rule as minimize_app/restore_app: if the name
    matches more than one open panel (or none), this says so instead
    of guessing — check with the user first."""
    # Closing any panel releases its claim on being the one single
    # active/maximized panel, if it held one -- handled internally now
    # (AppPanelManager._close_one and on_ide_closed() both call
    # _release_panel_slot themselves).
    w = (which or "").strip().lower()
    if w in _PANEL_NAMES_FOR_IDE:
        return agent_mode_off()
    if w == "all":
        results = []
        if is_agent_mode_on():
            results.append(agent_mode_off())
        results.append(_panel_manager.close("all"))
        return " ".join(r for r in results if r)
    return _panel_manager.close(which)


def _close_workspace_group():
    """Close every managed workspace on the Qt GUI thread, retaining
    each window's own unsaved-save prompt (no fade-out: this must be
    synchronous so the loop can tell a closed window from a Cancel)."""
    global _closing_ide_group
    _closing_ide_group = True
    for app in list(_ide_apps):
        try:
            app.close_window(animate=False)
        except Exception:
            try:
                app.destroy()
            except Exception:
                pass
        if app in _ide_apps:  # user chose Cancel in its save prompt
            _closing_ide_group = False
            return False
    _closing_ide_group = False
    return True


def agent_mode_off() -> str:
    """Turn off Agent Mode and close the managed workspace window(s)."""
    if not is_agent_mode_on():
        return "Agent Mode is already off."

    try:
        _post_on_main(_close_workspace_group)
    except Exception:  # noqa: BLE001
        pass

    if _on_gui_thread():
        # Called from the Qt thread itself: waiting here would freeze the
        # very event loop that must show/answer the save prompt.
        return ("Agent Mode is off. The IDE workspace windows are closed."
                if not _ide_apps else
                "Agent Mode close requested; answer the save prompt to finish.")
    deadline = time.time() + 5.0
    while _ide_apps and (time.time() < deadline or (
            time.time() < deadline + 300
            and any(getattr(a, "_close_prompt_open", False) for a in _ide_apps))):
        # the QML save prompt is non-blocking: give the user time to answer
        time.sleep(0.1)
    if _ide_apps:
        def force_close():
            global _closing_ide_group
            _closing_ide_group = True
            for app in list(_ide_apps):
                if getattr(app, "_close_prompt_open", False):
                    continue  # never discard edits the user is deciding on
                try:
                    app.destroy()
                except Exception:
                    pass
        try:
            _post_on_main(force_close)
        except Exception:
            pass
        fallback_deadline = time.time() + 2.0
        while time.time() < fallback_deadline and _ide_apps:
            time.sleep(0.1)
    return ("Agent Mode is off. The IDE workspace windows are closed."
            if not _ide_apps else
            "Agent Mode close requested; a workspace window is still closing.")


def _relocate_from_placeholder(path: str) -> str:
    """If the IDE's current workspace root is one of Friday's own
    throwaway 'friday-empty-*' temp scratch dirs and `path` is a folder
    directly inside it, MOVE that folder out of the temp location into
    Friday's workspace database (~/.friday/workspace/created/) and
    return the new path. (A project built into %TEMP% would eventually
    be wiped by the OS -- anything the agent just created there belongs
    somewhere real.)
    Anything else -- a real workspace, or a path not inside the
    placeholder -- is returned unchanged.
    """
    try:
        app_root = os.path.abspath(getattr(_ide_app, "root_dir", "") or "")
        if not os.path.basename(app_root.rstrip("/\\")).startswith("friday-empty-"):
            return path
        if os.path.dirname(os.path.abspath(path)) != app_root:
            return path  # not a direct child of the placeholder root
        import memory as _mem
        base = _mem.workspace_db_dir("created")
        dest = os.path.join(base, os.path.basename(path))
        if os.path.exists(dest):
            i = 2
            while os.path.exists(f"{dest}-{i}"):
                i += 1
            dest = f"{dest}-{i}"
        import shutil as _sh
        _sh.move(path, dest)
        return dest
    except Exception:  # noqa: BLE001
        return path  # if the move fails, open it where it is


def ide_open_folder(folder: str) -> str:
    """Open an existing folder in the IDE (Agent Mode must already be on).

    Args:
        folder: Name or path of the folder to open, e.g. "my-project" or
            a full path. A bare name is searched for in common locations
            (home, Desktop, Documents, Downloads, Friday-Agent-Workspace).
    """
    if not is_agent_mode_on():
        return agent_mode_on(folder=folder)
    try:
        path = _resolve_folder_hint(folder)
        path = _relocate_from_placeholder(path)

        # See agent_mode_off()'s comment on why this looks _ide_app up
        # fresh inside the Tk-thread closure rather than binding it to
        # a bare local on this (possibly different) calling thread.
        def _do():
            app = _ide_app
            app.set_root(path)
            app.refresh_explorer()
            app._index_workspace()

        _run_on_main(_do)
        return (f"Opened '{os.path.basename(path)}' in the IDE. The workspace "
                f"root is now this folder itself -- write files with paths "
                f"relative to the ROOT (e.g. just 'index.html' or "
                f"'src/app.js'); NEVER prefix paths with "
                f"'{os.path.basename(path)}/' -- that would create a second "
                f"nested folder inside itself.")
    except Exception as exc:  # noqa: BLE001
        return f"Error opening that folder in the IDE: {exc}"


def ide_create_file(path: str, content: str = "") -> str:
    """Create a new file inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE (or
            absolute, as long as it's inside that folder). Refuses to
            overwrite an existing file — use ide_write_file for that.
        content: Text content for the new file.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(
            lambda: _ide_app.fs.create_file(path, content, agent=True))
        return f"Created {result} in the IDE."
    except Exception as exc:  # noqa: BLE001
        return f"Error creating that file in the IDE: {exc}"


def _audit_ide_frontend_mutation(path: str, content: str) -> str:
    """Run Friday's hard-coded `frontend_engine` compliance check on a mutated
    IDE frontend file, publishing telemetry to `friday_bus` and returning an
    actionable inline diagnostic suffix when Tier-1 errors are found."""
    try:
        import frontend_engine
        if not frontend_engine.is_frontend_auditable_path(path):
            return ""
        rep = frontend_engine.audit_file(path, content)
        try:
            import friday_bus
            friday_bus.publish(
                "frontend.file_audited",
                path=str(path),
                passed=rep.passed,
                errors=len(rep.errors),
                warnings=len(rep.warnings),
            )
        except Exception:  # noqa: BLE001
            pass
        if rep.errors:
            items = "; ".join(e.format_short() for e in rep.errors[:4])
            return f"\n[Frontend Engine Compliance — {len(rep.errors)} error(s): {items}]"
    except Exception:  # noqa: BLE001
        pass
    return ""


def ide_write_file(path: str, content: str) -> str:
    """Create or overwrite a file inside the IDE's open workspace, visible live in its editor (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE (or
            absolute, as long as it's inside that folder).
        content: The full text content to write.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(
            lambda: _ide_app.fs.write(path, content, agent=True))
        diag = _audit_ide_frontend_mutation(path, content)
        return f"Wrote {len(content)} characters to {result} in the IDE.{diag}"
    except Exception as exc:  # noqa: BLE001
        return f"Error writing that file in the IDE: {exc}"


def ide_edit_file(path: str, old_text: str, new_text: str) -> str:
    """Edit a file already inside the IDE's open workspace by replacing the first occurrence of some exact text (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE.
        old_text: The exact text to search for (only the first occurrence
            is replaced).
        new_text: The text to replace it with.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        before_text = ""
        try:
            before_text = _ide_app.fs.read(path)
        except Exception:  # noqa: BLE001
            before_text = ""
        result = _run_on_main(
            lambda: _ide_app.fs.edit(
                path, old_text, new_text, agent=True))
        diag = ""
        try:
            updated = _ide_app.fs.read(path)
            diag = _audit_ide_frontend_mutation(path, updated)
            import frontend_engine
            if frontend_engine.is_frontend_auditable_path(path) and before_text:
                dg = frontend_engine.guard_file_edit(path, before_text, updated)
                if dg:
                    dropped = "; ".join(f"{w.contract_type}: {w.removed_line[:60]}" for w in dg[:3])
                    diag += f"\n[Frontend Diff Guard — warning: edit dropped {len(dg)} functional contract(s): {dropped}]"
        except Exception:  # noqa: BLE001
            pass
        return f"Edited {result} in the IDE.{diag}"
    except Exception as exc:  # noqa: BLE001
        return f"Error editing that file in the IDE: {exc}"


def ide_create_folder(path: str) -> str:
    """Create a new folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE, e.g.
            "src/utils". Parent folders are created automatically.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(
            lambda: _ide_app.fs.create_folder(path, agent=True))
        return f"Created folder {result} in the IDE."
    except Exception as exc:  # noqa: BLE001
        return f"Error creating that folder in the IDE: {exc}"


def _read_shipped_skill_file(path: str):
    """If `path` addresses `skills/installed/...` or `skills/dev/...`, return
    its content from Friday's user-installed skill store, bundled `skills/dev/`
    library, or hard-coded `frontend_engine` specification, else None."""
    try:
        import skill_manager
        installed_hit = skill_manager.resolve_installed_skill_file(path)
        if installed_hit is not None:
            return installed_hit
    except Exception:  # noqa: BLE001
        pass
    rel = str(path or "").strip().replace("\\", "/").lstrip("/")
    if rel.startswith("./"):
        rel = rel[2:]
    if not rel.startswith("skills/dev/"):
        return None
    sub = rel[len("skills/dev/"):]
    if not sub or ".." in sub.split("/"):
        return None
    base = os.path.abspath(_SHIPPED_SKILL_ROOT)
    cand = os.path.abspath(os.path.join(base, *sub.split("/")))
    try:
        if os.path.commonpath([base, cand]) == base and os.path.isfile(cand):
            with open(cand, encoding="utf-8") as fh:
                return fh.read()
    except Exception:  # noqa: BLE001
        pass
    try:
        import frontend_engine
        virt = frontend_engine.resolve_virtual_skill_file(
            rel, shipped_skill_root=_SHIPPED_SKILL_ROOT
        )
        if virt is not None:
            return virt
    except Exception:  # noqa: BLE001
        pass
    return None


def ide_read_file(path: str) -> str:
    """Read a file's content from inside the IDE's open workspace (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        return _ide_app.fs.read(path)
    except Exception as exc:  # noqa: BLE001
        shipped = _read_shipped_skill_file(path)
        if shipped is not None:
            return shipped
        return f"Error reading that file in the IDE: {exc}"


def ide_list_folder(path: str = ".") -> str:
    """List files and subfolders inside a folder in the IDE's open workspace (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE.
            Defaults to the workspace root.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        names = _ide_app.fs.list(path)
        return "\n".join(names) if names else "(empty folder)"
    except Exception as exc:  # noqa: BLE001
        return f"Error listing that folder in the IDE: {exc}"


def ide_workspace_tree() -> str:
    """List every file in the IDE's currently open workspace, as workspace-relative paths (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        paths = _ide_app.fs.tree()
        return "\n".join(paths) if paths else "(empty workspace)"
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the IDE's workspace tree: {exc}"


def ide_exists(path: str) -> str:
    """Check whether a file or folder exists inside the IDE's open workspace (Agent Mode must be on).

    Args:
        path: Path relative to the folder currently open in the IDE.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        found = _ide_app.fs.exists(path)
        return f"'{path}' {'exists' if found else 'does not exist'} in the workspace."
    except Exception as exc:  # noqa: BLE001
        return f"Error checking that path in the IDE: {exc}"


def ide_rename(path: str, new_name: str) -> str:
    """Rename a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).

    Args:
        path: Path, relative to the open folder, of the file/folder to rename.
        new_name: The new name (just the filename, not a full path, unless
            you're also moving it into a different folder).
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(lambda: _ide_app.fs.rename(path, new_name))
        return f"Renamed to {result} in the IDE."
    except Exception as exc:  # noqa: BLE001
        return f"Error renaming that in the IDE: {exc}"


def ide_copy(path: str, destination_folder: str) -> str:
    """Copy a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).

    Args:
        path: Path, relative to the open folder, of the file/folder to copy.
        destination_folder: Folder (relative to the open folder) to copy it into.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(
            lambda: _ide_app.fs.copy(path, dst_dir=destination_folder))
        return f"Copied to {result} in the IDE."
    except Exception as exc:  # noqa: BLE001
        return f"Error copying that in the IDE: {exc}"


def ide_move(path: str, destination_folder: str) -> str:
    """Move a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).

    Args:
        path: Path, relative to the open folder, of the file/folder to move.
        destination_folder: Folder (relative to the open folder) to move it into.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(
            lambda: _ide_app.fs.move(path, destination_folder))
        return f"Moved to {result} in the IDE."
    except Exception as exc:  # noqa: BLE001
        return f"Error moving that in the IDE: {exc}"


def ide_search_workspace(query: str, scope: str = ".") -> str:
    """Search for a plain-text string across every file in the IDE's open workspace (or a subfolder of it), same as using the IDE's own Search sidebar (Agent Mode must be on).

    Args:
        query: The text to search for (case-insensitive, no regex).
        scope: Folder to search within, relative to the open workspace.
            Defaults to the whole workspace.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        hits = _ide_app.fs.search(query, scope=scope)
        if not hits:
            return f"No matches for '{query}'."
        lines = [f"{path}:{ln}: {snippet}" for path, ln, snippet in hits[:80]]
        more = f"\n…and {len(hits) - 80} more matches" if len(hits) > 80 else ""
        return "\n".join(lines) + more
    except Exception as exc:  # noqa: BLE001
        return f"Error searching the IDE's workspace: {exc}"


# ---------------------------------------------------------------------------
# Agent-driven file/folder deletion — the deliberately narrow exception to
# the "no delete tool" policy stated at the top of this file, scoped to
# cleaning up dead/leftover content inside the open workspace that isn't
# part of Friday's active work. Two parallel two-step flows, one for single
# files and one for whole folders, each enforced in code here, not just by
# prompting:
#
#   1. ide_analyze_file_for_deletion(path) / ide_analyze_folder_for_deletion(path)
#      — read-only. Reads the file (or inventories every file under the
#      folder) and searches the rest of the workspace for anything that
#      still references it (imports, bare filename/path mentions, etc.),
#      then returns a report and records a fingerprint (content hash for a
#      file, a hash over every contained file's path+size+mtime for a
#      folder) for the next step to check freshness against. Friday must
#      relay that report to the user and use its own judgment: proceed
#      straight to deletion and narrate it for routine, clearly-dead
#      content with nothing depending on it — no permission round-trip
#      needed — but stop and get the user's explicit go-ahead first if
#      references were found, something is ambiguous, or the user would
#      obviously want a say.
#
#   2. ide_delete_file(path) / ide_delete_folder(path) — each only succeeds
#      if its matching analyze step was just called for this exact
#      file/folder and nothing inside it has changed since (a skipped,
#      stale, or fingerprint-mismatched analysis is rejected outright, so
#      this can't be bypassed just by not calling step 1, and a race where
#      the content changes between the two calls is caught too). Even
#      then, nothing is ever permanently removed — it's moved into a
#      hidden .friday_trash folder inside the workspace (see
#      WorkspaceFS.trash()), timestamped, so a wrong call can always be
#      recovered by moving it back out by hand. Project infrastructure
#      (.git, node_modules, a venv, build/cache output — see SKIP_DIRS in
#      ide/ide.py) and the workspace root itself are always refused
#      outright for folder deletion, regardless of what the analysis says.
#
# Neither flow touches the human-driven right-click Delete in the IDE's own
# Explorer, which stays a separate, permanent, human-only action with its
# own confirm dialog — completely unrelated to this flow.
# ---------------------------------------------------------------------------

_pending_deletion_analysis = {}  # resolved path -> (sha256 of content, analyzed_at)
_DELETION_ANALYSIS_TTL_SECONDS = 30 * 60  # re-analyze if older than this


def _deletion_reference_terms(rel_path: str) -> set:
    """Plausible terms another file might use to reference this one — its
    bare filename, its stem, and (for Python files) the dotted import
    path you'd reach it by."""
    terms = set()
    base = os.path.basename(rel_path)
    terms.add(base)
    stem, ext = os.path.splitext(base)
    if stem:
        terms.add(stem)
    if ext == ".py":
        mod_path = rel_path[:-3].replace(os.sep, ".").replace("/", ".")
        if mod_path:
            terms.add(mod_path)
            terms.add(mod_path.split(".")[-1])
    return {t for t in terms if t and t != "."}


def ide_analyze_file_for_deletion(path: str) -> str:
    """Read a file and check the rest of the IDE's open workspace for anything that still references it — required before Friday may delete it (Agent Mode must be on).

    This is step 1 of Friday's file-deletion flow. Always call this before
    ide_delete_file, every time, even if the file was looked at earlier in
    the conversation. Relay what it reports to the user in your own
    words, then use your own judgment: if it's clearly dead/leftover
    content (generated output, a scratch file, replaced-by-refactor code,
    nothing else references it) go ahead and call ide_delete_file without
    waiting for a reply — routine workspace cleanup doesn't need a
    permission round-trip. If anything is ambiguous, or references were
    found, or this is something the user obviously cares about keeping,
    stop and get their explicit go-ahead first instead of guessing. Never
    call ide_delete_file first.

    Args:
        path: Path, relative to the open workspace folder, of the file to
            consider deleting.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        resolved = _ide_app.fs.resolve(path)
    except Exception as exc:  # noqa: BLE001
        return f"Error resolving that path in the IDE: {exc}"
    if not os.path.exists(resolved):
        return f"'{path}' does not exist in the workspace — nothing to analyze."
    if os.path.isdir(resolved):
        return (f"'{path}' is a folder, not a file — call "
                f"ide_analyze_folder_for_deletion instead.")
    try:
        with open(resolved, "rb") as fh:
            raw = fh.read()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading that file in the IDE: {exc}"

    content_hash = hashlib.sha256(raw).hexdigest()
    _pending_deletion_analysis[resolved] = (content_hash, time.time())
    size = len(raw)
    try:
        text = raw.decode("utf-8")
        line_count = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
        preview = text if len(text) <= 4000 else (
            text[:2000] + "\n...(truncated)...\n" + text[-1500:])
        content_section = f"Content ({line_count} lines, {size} bytes):\n{preview}"
    except UnicodeDecodeError:
        content_section = f"(binary file, {size} bytes — content not shown)"

    rel_path = os.path.relpath(resolved, _ide_app.fs.root)
    references = []
    seen = set()
    try:
        for term in _deletion_reference_terms(rel_path):
            for hit_path, ln, snippet in _ide_app.fs.search(term, scope="."):
                if os.path.normpath(
                        os.path.join(_ide_app.fs.root, hit_path)) == resolved:
                    continue  # the file mentioning itself doesn't count
                key = (hit_path, ln)
                if key in seen:
                    continue
                seen.add(key)
                references.append(f"{hit_path}:{ln}: {snippet}")
    except Exception:  # noqa: BLE001
        pass

    if references:
        refs_section = (
            f"References found elsewhere in the workspace "
            f"({len(references)} match(es) — read these before deciding, "
            f"this file may still be in use):\n" + "\n".join(references[:40]))
        if len(references) > 40:
            refs_section += f"\n...and {len(references) - 40} more matches"
        verdict = "NOT clearly dead — other files appear to reference it."
    else:
        refs_section = ("No references to this file's name found anywhere "
                         "else in the workspace.")
        verdict = ("Looks unused based on a name search, but that search "
                   "can miss dynamic references (reflection, string-built "
                   "paths, config files, etc.) — weigh the content above "
                   "too, not just this search.")

    return (
        f"Analysis of '{rel_path}' (do not call this again for the same "
        f"unchanged file):\n\n{content_section}\n\n{refs_section}\n\n"
        f"Verdict: {verdict}\n\nRelay this to the user in your own words, "
        f"then use your own judgment: if this is clearly dead/leftover "
        f"content with nothing depending on it, routine cleanup doesn't "
        f"need to wait on a reply — just call ide_delete_file('{path}') "
        f"and say what you removed. If anything above is ambiguous or "
        f"references were found, stop and get the user's explicit "
        f"go-ahead first."
    )


def ide_delete_file(path: str) -> str:
    """Delete a single file from the IDE's open workspace — only after ide_analyze_file_for_deletion was just called for this exact, unchanged file (Agent Mode must be on).

    The file is never permanently destroyed: it is moved into a hidden
    .friday_trash folder inside the workspace, timestamped, so it can be
    recovered by hand if this turns out to be wrong. Calling this without
    having just analyzed this exact, unmodified file fails on purpose —
    always call ide_analyze_file_for_deletion first, even if you already
    looked at the file earlier in the conversation.

    This is for keeping the open workspace clean during normal coding
    work — leftover scaffolding, confirmed-dead code, generated/duplicate
    content nothing depends on — not for anything the analysis flagged as
    referenced or ambiguous; use your own judgment on those and check with
    the user first rather than guessing.

    Args:
        path: Path, relative to the open workspace folder, of the file to
            delete. Must be a single file, never a folder (use
            ide_delete_folder for that).
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        resolved = _ide_app.fs.resolve(path)
    except Exception as exc:  # noqa: BLE001
        return f"Error resolving that path in the IDE: {exc}"

    pending = _pending_deletion_analysis.get(resolved)
    if pending is None:
        return (
            "Refusing to delete — ide_analyze_file_for_deletion hasn't "
            "been called for this file yet. Call that first, relay its "
            "findings (or use your own judgment if it's clearly routine "
            "cleanup), and only call this afterward."
        )
    content_hash, analyzed_at = pending
    if time.time() - analyzed_at > _DELETION_ANALYSIS_TTL_SECONDS:
        _pending_deletion_analysis.pop(resolved, None)
        return (
            "Refusing to delete — that analysis is more than 30 minutes "
            "old. Call ide_analyze_file_for_deletion again to refresh it "
            "before retrying."
        )
    if not os.path.exists(resolved):
        _pending_deletion_analysis.pop(resolved, None)
        return f"'{path}' no longer exists — nothing to delete."
    try:
        with open(resolved, "rb") as fh:
            current_hash = hashlib.sha256(fh.read()).hexdigest()
    except Exception as exc:  # noqa: BLE001
        return f"Error re-reading that file before deletion: {exc}"
    if current_hash != content_hash:
        _pending_deletion_analysis.pop(resolved, None)
        return (
            "Refusing to delete — this file's content changed since it "
            "was last analyzed. Call ide_analyze_file_for_deletion again "
            "on the current version before retrying."
        )

    try:
        trashed_to = _run_on_main(lambda: _ide_app.fs.trash(path))
    except Exception as exc:  # noqa: BLE001
        return f"Error deleting that file in the IDE: {exc}"
    finally:
        _pending_deletion_analysis.pop(resolved, None)

    rel_trash = os.path.relpath(trashed_to, _ide_app.fs.root)
    return (
        f"Deleted '{path}'. It wasn't permanently destroyed — it's sitting "
        f"in the workspace's hidden trash folder at '{rel_trash}' and can "
        f"be recovered by moving it back if this turns out to be wrong."
    )


_pending_folder_deletion_analysis = {}  # resolved dir -> (fingerprint, analyzed_at)


def _folder_deletion_fingerprint(resolved_dir):
    """The same staleness guard ide_delete_file uses (a content sha256),
    extended to a whole folder: every contained file's relative path and
    own content hash, chained together into one digest. Reads file
    content rather than trusting size/mtime on purpose -- a same-second
    edit that doesn't change a file's size would otherwise slip past a
    metadata-only check undetected."""
    rel_root = os.path.relpath(resolved_dir, _ide_app.fs.root)
    rel_root = "." if rel_root == "." else rel_root
    entries = []
    for rel in sorted(_ide_app.fs.tree(rel_root)):
        full = os.path.join(_ide_app.fs.root, rel)
        try:
            with open(full, "rb") as fh:
                content_hash = hashlib.sha256(fh.read()).hexdigest()
            entries.append(f"{rel}:{content_hash}")
        except OSError:
            entries.append(f"{rel}:missing")
    digest = hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest()
    return digest, entries


def ide_analyze_folder_for_deletion(path: str) -> str:
    """Inventory a folder and check the rest of the IDE's open workspace for anything that still references files inside it — required before Friday may delete it (Agent Mode must be on).

    This is step 1 of the only folder-deletion flow Friday has, mirroring
    ide_analyze_file_for_deletion/ide_delete_file exactly, just scoped to
    every file inside a folder at once instead of a single file. Always
    call this before ide_delete_folder, every time, even if the folder
    was looked at earlier in the conversation. Relay what it reports —
    the folder's contents and whether anything elsewhere in the workspace
    appears to reference something inside it — to the user in your own
    words, and use your own judgment about whether it's routine cleanup
    (generated/dead/leftover content with nothing depending on it) you
    can just go ahead with, or something uncertain enough to ask the user
    about first. Never call ide_delete_folder first.

    Refuses outright on the workspace root itself and on project
    infrastructure folders (.git, node_modules, a venv, build/cache
    output) — those are never "dead code to clean up", even if nothing
    else references them by name.

    Args:
        path: Path, relative to the open workspace folder, of the folder
            to consider deleting.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        resolved = _ide_app.fs.resolve(path)
    except Exception as exc:  # noqa: BLE001
        return f"Error resolving that path in the IDE: {exc}"
    if not os.path.exists(resolved):
        return f"'{path}' does not exist in the workspace — nothing to analyze."
    if not os.path.isdir(resolved):
        return (f"'{path}' is a file, not a folder — call "
                f"ide_analyze_file_for_deletion instead.")
    if os.path.abspath(resolved) == os.path.abspath(_ide_app.fs.root):
        return "Refusing to analyze the open workspace's root folder for deletion."
    base_name = os.path.basename(resolved.rstrip(os.sep))
    if base_name in _ide_module.SKIP_DIRS:
        return (f"'{path}' is project infrastructure (version control, "
                f"dependencies, or build output), not dead code — Friday "
                f"never deletes folders like this regardless of what the "
                f"analysis would say.")

    fingerprint, entries = _folder_deletion_fingerprint(resolved)
    _pending_folder_deletion_analysis[resolved] = (fingerprint, time.time())
    rel_root = os.path.relpath(resolved, _ide_app.fs.root)

    if not entries:
        contents_section = "This folder is empty."
    else:
        shown = entries[:60]
        contents_section = (
            f"Contains {len(entries)} file(s):\n" +
            "\n".join(e.split(":", 1)[0] for e in shown))
        if len(entries) > 60:
            contents_section += f"\n...and {len(entries) - 60} more"

    references = []
    seen = set()
    try:
        for rel in entries:
            rel_file = rel.split(":", 1)[0]
            for term in _deletion_reference_terms(rel_file):
                for hit_path, ln, snippet in _ide_app.fs.search(term, scope="."):
                    hit_full = os.path.normpath(
                        os.path.join(_ide_app.fs.root, hit_path))
                    if hit_full == resolved or hit_full.startswith(
                            resolved + os.sep):
                        continue  # a reference from inside the folder itself doesn't count
                    key = (hit_path, ln)
                    if key in seen:
                        continue
                    seen.add(key)
                    references.append(f"{hit_path}:{ln}: {snippet}")
    except Exception:  # noqa: BLE001
        pass

    if references:
        refs_section = (
            f"References found elsewhere in the workspace, outside this "
            f"folder ({len(references)} match(es) — read these before "
            f"deciding, something in here may still be in use):\n" +
            "\n".join(references[:40]))
        if len(references) > 40:
            refs_section += f"\n...and {len(references) - 40} more matches"
        verdict = ("NOT clearly dead — other files outside this folder "
                   "appear to reference something inside it. Treat this "
                   "as needing the user's explicit go-ahead, not routine "
                   "cleanup.")
    else:
        refs_section = ("No references to anything in this folder found "
                        "anywhere else in the workspace.")
        verdict = ("Looks unused based on a name search, but that search "
                   "can miss dynamic references (reflection, string-built "
                   "paths, config files, etc.) — weigh the contents above "
                   "too, not just this search, before treating it as safe, "
                   "routine cleanup.")

    return (
        f"Analysis of folder '{rel_root}' (do not call this again for the "
        f"same unchanged folder):\n\n{contents_section}\n\n{refs_section}"
        f"\n\nVerdict: {verdict}\n\nRelay this to the user in your own "
        f"words, then use your own judgment: if this is clearly dead/"
        f"leftover content with nothing depending on it, routine cleanup "
        f"doesn't need to wait on a reply — just call "
        f"ide_delete_folder('{path}') and say what you removed. If "
        f"anything above is ambiguous or references were found, stop and "
        f"get the user's explicit go-ahead first."
    )


def ide_delete_folder(path: str) -> str:
    """Delete a whole folder from the IDE's open workspace — only after ide_analyze_folder_for_deletion was just called for this exact, unchanged folder (Agent Mode must be on).

    The folder is never permanently destroyed: it is moved, as a whole,
    into the hidden .friday_trash folder inside the workspace, timestamped,
    so it can be recovered by hand if this turns out to be wrong. Calling
    this without having just analyzed this exact, unchanged folder fails
    on purpose — always call ide_analyze_folder_for_deletion first, even
    if you already looked at the folder earlier in the conversation.

    This is for keeping the open workspace clean during normal coding
    work — leftover scaffolding, confirmed-dead code, generated/duplicate
    content nothing depends on — not for anything the analysis flagged as
    referenced or ambiguous; use your own judgment on those and check with
    the user first rather than guessing.

    Args:
        path: Path, relative to the open workspace folder, of the folder
            to delete. Must be a folder, never a single file (use
            ide_delete_file for that).
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        resolved = _ide_app.fs.resolve(path)
    except Exception as exc:  # noqa: BLE001
        return f"Error resolving that path in the IDE: {exc}"

    pending = _pending_folder_deletion_analysis.get(resolved)
    if pending is None:
        return (
            "Refusing to delete — ide_analyze_folder_for_deletion hasn't "
            "been called for this folder yet. Call that first, relay its "
            "findings (or use your own judgment if it's clearly routine "
            "cleanup), and only call this afterward."
        )
    fingerprint, analyzed_at = pending
    if time.time() - analyzed_at > _DELETION_ANALYSIS_TTL_SECONDS:
        _pending_folder_deletion_analysis.pop(resolved, None)
        return (
            "Refusing to delete — that analysis is more than 30 minutes "
            "old. Call ide_analyze_folder_for_deletion again to refresh "
            "it before retrying."
        )
    if not os.path.exists(resolved):
        _pending_folder_deletion_analysis.pop(resolved, None)
        return f"'{path}' no longer exists — nothing to delete."
    if not os.path.isdir(resolved):
        _pending_folder_deletion_analysis.pop(resolved, None)
        return f"'{path}' is a file now, not a folder — call ide_delete_file instead."
    current_fingerprint, _entries = _folder_deletion_fingerprint(resolved)
    if current_fingerprint != fingerprint:
        _pending_folder_deletion_analysis.pop(resolved, None)
        return (
            "Refusing to delete — this folder's contents changed since it "
            "was last analyzed. Call ide_analyze_folder_for_deletion "
            "again on the current version before retrying."
        )

    try:
        trashed_to = _run_on_main(
            lambda: _ide_app.fs.trash(path, allow_folder=True))
    except Exception as exc:  # noqa: BLE001
        return f"Error deleting that folder in the IDE: {exc}"
    finally:
        _pending_folder_deletion_analysis.pop(resolved, None)

    rel_trash = os.path.relpath(trashed_to, _ide_app.fs.root)
    return (
        f"Deleted the folder '{path}'. It wasn't permanently destroyed — "
        f"it's sitting in the workspace's hidden trash folder at "
        f"'{rel_trash}' and can be recovered by moving it back if this "
        f"turns out to be wrong."
    )


def ide_run_file() -> str:
    """Run the file open in the IDE's active editor tab, same as pressing F5 in the IDE (Agent Mode must be on). Use ide_get_terminal_output afterwards to see what it printed."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    result = {}

    def _do():
        result["task"] = _ide_app.run_file()

    try:
        _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error running the file: {exc}"
    task = result.get("task")
    if task:
        return (f"Running: {task['label']} — check ide_get_terminal_output "
                 "shortly for its output.")
    return ("Couldn't run that file — check ide_get_terminal_output for "
            "the exact reason.")


def ide_run_project() -> str:
    """Start the IDE's detected project run/dev-server task (e.g. npm dev, cargo run, go run), same as Ctrl+F5 in the IDE (Agent Mode must be on). Falls back to running the active file if no project task is detected."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    result = {}

    def _do():
        result["task"] = _ide_app.run_project()

    try:
        _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error running the project: {exc}"
    task = result.get("task")
    if task:
        return (f"Running: {task['label']} — check ide_get_terminal_output "
                 "shortly for its output.")
    return ("Couldn't start the project — check ide_get_terminal_output "
            "for the exact reason.")


def ide_build_project() -> str:
    """Run the IDE's detected project build task (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    result = {}

    def _do():
        result["task"] = _ide_app.build_project()

    try:
        _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error building the project: {exc}"
    task = result.get("task")
    if task:
        return (f"Running: {task['label']} — check ide_get_terminal_output "
                 "shortly for its output.")
    return "No build task detected in this workspace."


def ide_stop_task() -> str:
    """Stop whatever build/run task is currently running in the IDE (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    def _do():
        app = _ide_app
        was_running = app.task_proc is not None
        app.stop_task()
        return was_running

    try:
        was_running = _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error stopping the task: {exc}"
    return "Stopped the running task." if was_running else "Nothing was running."


def ide_get_terminal_output() -> str:
    """Read everything currently shown in the IDE's integrated terminal panel (Agent Mode must be on). Use this after ide_run_file/ide_run_project/ide_build_project/ide_run_terminal_command to see what happened."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        text = _run_on_main(_ide_app.get_terminal_output)
        return text if text.strip() else "(terminal is empty)"
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the IDE's terminal: {exc}"


def ide_run_terminal_command(command: str, timeout_seconds: float = 60.0) -> str:
    """Run a shell command in the IDE's own integrated terminal, visibly, and wait for it to finish (Agent Mode must be on). Use this for installs, test runs, git commands, or anything else you'd normally type into a terminal.

    Do NOT use this to launch a browser (Chrome, Firefox, xdg-open/start
    on a URL) or an app like To-do just because the user asked you to
    "open" something -- web pages open in your own Browser panel
    (open_app("browser", url=...) / ide_open_in_browser / browser_navigate),
    apps through open_app, which tracks it as one of your own
    panels (list_open_apps/minimize_app/restore_app/close_app), the same
    way the IDE itself already is -- a plain terminal launch wouldn't be
    tracked that way, and background-launching a GUI app from a terminal
    command can also leave this call hanging/timing out waiting for a
    process that never exits. This tool is for real command-line work:
    installs, builds, git, running the project, anything you'd actually
    type into a terminal.

    Args:
        command: The shell command to run, e.g. "python -m pip install requests".
        timeout_seconds: How long to wait before returning partial output.
            The command keeps running in the terminal regardless — check
            back with ide_get_terminal_output. Defaults to 60 seconds.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        return _ide_app.run_terminal_command(command, timeout=timeout_seconds)
    except Exception as exc:  # noqa: BLE001
        return f"Error running that command in the IDE: {exc}"


def ide_clone_repository(url: str, destination_folder: str = "") -> str:
    """Clone a Git repository and open it as the IDE's workspace (Agent Mode must be on).

    Runs `git clone` visibly in the IDE's integrated terminal and waits
    for it to finish, then opens the newly-cloned folder in the Explorer.

    Args:
        url: The repository's clone URL, e.g.
            "https://github.com/someuser/somerepo.git".
        destination_folder: Optional existing folder to clone into (the
            repo gets its own new folder inside it, named after the
            repo). Defaults to Friday's workspace database
            (~/.friday/workspace/cloned/), where every cloned repo
            belongs.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    name = url.rstrip("/").rsplit("/", 1)[-1]
    if name.endswith(".git"):
        name = name[:-4]
    name = name or "repository"
    try:
        if destination_folder:
            parent = os.path.abspath(os.path.expanduser(destination_folder))
            os.makedirs(parent, exist_ok=True)
        else:
            import memory as _mem
            parent = _mem.workspace_db_dir("cloned")
    except OSError as exc:
        return f"Couldn't use '{destination_folder}' as a destination: {exc}"
    dest = os.path.join(parent, name)
    if os.path.exists(dest):
        return (f"'{name}' already exists in {parent} -- choose a "
                f"different destination folder or ask to open it instead.")
    try:
        output = _ide_app.run_terminal_command(
            f'git clone "{url}" "{dest}"', timeout=600)
    except Exception as exc:  # noqa: BLE001
        return f"Error cloning that repository: {exc}"
    if not os.path.isdir(os.path.join(dest, ".git")):
        return f"Clone did not complete successfully:\n{output}"

    try:
        _projects.register_clone(url, dest)   # the projects registry learns every clone
    except Exception:  # noqa: BLE001 -- a DB hiccup must never fail a finished clone
        pass

    def _do():
        app = _ide_app
        app.set_root(dest)
        app.refresh_explorer()
        app._index_workspace()

    _run_on_main(_do)
    return (f"Cloned '{name}' and opened it in the IDE. Registered it "
            "in the projects registry (update_project can change its "
            "status as work happens).")


# ---------------------------------------------------------------------------
# IDE view / window controls (theme, zoom, opacity, panels)
# ---------------------------------------------------------------------------

def ide_set_theme(name: str) -> str:
    """Switch the IDE's whole color theme (Agent Mode must be on).

    Args:
        name: One of "grey", "black", or "white".
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        result = _run_on_main(lambda: _ide_app.set_theme(name))
        return f"Theme switched to {result}."
    except Exception as exc:  # noqa: BLE001
        return f"Error switching theme: {exc}"


def ide_toggle_view(panel: str) -> str:
    """Show/hide a part of the IDE's layout, same as the View menu or the sidebar/panel toggle icons (Agent Mode must be on).

    Args:
        panel: One of "sidebar" (the Explorer/Search/Source Control rail),
            "terminal" (the bottom panel), or "minimap".
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    panel = panel.strip().lower()
    actions = {
        "sidebar": _ide_app.toggle_sidebar if _ide_app else None,
        "side bar": _ide_app.toggle_sidebar if _ide_app else None,
        "terminal": _ide_app.toggle_panel if _ide_app else None,
        "panel": _ide_app.toggle_panel if _ide_app else None,
        "minimap": _ide_app.toggle_minimap if _ide_app else None,
    }
    fn = actions.get(panel)
    if fn is None:
        return "Unknown panel — use 'sidebar', 'terminal', or 'minimap'."
    try:
        _run_on_main(fn)
        return f"Toggled the {panel}."
    except Exception as exc:  # noqa: BLE001
        return f"Error toggling that panel: {exc}"


def ide_show_sidebar(view: str) -> str:
    """Switch which view the IDE's side bar is showing, same as clicking an Activity Bar icon on the left edge, and makes sure the side bar is actually visible (unlike ide_toggle_view, this never hides it even if that view happens to already be showing) (Agent Mode must be on).

    Args:
        view: One of "explorer" (file tree), "search" (search-in-files),
            "git" (Source Control -- a read-only changed-files list plus
            "Initialize Repository"; actual staging/committing is done
            with the ide_git_* tools or ide_run_terminal_command, not
            buttons here), "run" (Run and Debug -- just a "Run Python
            File" shortcut, there is no real breakpoint debugger), or
            "extensions" (a static, non-functional display of example
            extensions -- nothing can actually be installed from it).
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    view = view.strip().lower()
    aliases = {"source control": "git", "scm": "git",
               "run and debug": "run", "debug": "run"}
    view = aliases.get(view, view)
    if view not in ("explorer", "search", "git", "run", "extensions"):
        return ("Unknown view — use 'explorer', 'search', 'git', 'run', "
                "or 'extensions'.")
    try:
        def _do():
            _ide_app.show_sidebar_mode(view)
        _run_on_main(_do)
        return f"Side bar is now showing {view}."
    except Exception as exc:  # noqa: BLE001
        return f"Error switching the side bar view: {exc}"


def ide_open_in_browser() -> str:
    """Open the current HTML file, or the IDE's currently running dev server, in Friday's own Browser panel (a new tab there) -- same as Run > Open in Browser (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        def _what():
            server_url = getattr(_ide_app, "server_url", None)
            path = _ide_app._current_path()
            html = path and path.lower().endswith((".html", ".htm", ".svg"))
            if not html and not server_url:
                finder = getattr(_ide_app, "_find_workspace_html", None)
                if callable(finder):
                    path = finder()
                    html = bool(path)
                else:
                    root = getattr(_ide_app, "root_dir", "") or ""
                    for rel in ("index.html", "public/index.html",
                                "dist/index.html", "frontend/index.html"):
                        cand = os.path.join(root, *rel.split("/"))
                        if os.path.isfile(cand):
                            path = cand
                            html = True
                            break
            return server_url, (path if html else None)

        server_url, html_path = _run_on_main(_what)
        if not server_url and not html_path:
            return ("Nothing to open -- there's no running dev server and "
                    "no HTML/SVG file in the workspace.")
        if not server_url and html_path and hasattr(_ide_app, "run_project"):
            launched = ide_launch_built_project()
            if launched and "http" in launched:
                return launched
        target = server_url or Path(os.path.abspath(html_path)).as_uri()
        msg = open_in_friday_browser(target)
        if msg.startswith("Couldn't"):
            return msg
        return f"Opened {server_url or html_path} in Friday's Browser panel ({target})."
    except Exception as exc:  # noqa: BLE001
        return f"Error opening the browser: {exc}"


def ide_launch_built_project() -> str:
    """Start the open workspace's detected run/serve task from its run
    directory in the IDE and open the live URL in the browser. Safe no-op
    when `_ide_app` is a headless test stub without `run_task`."""
    if not is_agent_mode_on():
        return ""
    app = _ide_app
    if app is None or not hasattr(app, "run_task") or not hasattr(app, "root_dir"):
        return ""
    try:
        from friday_ide.core import detect_project_tasks
    except Exception:  # noqa: BLE001
        try:
            from ide.friday_ide.core import detect_project_tasks
        except Exception:  # noqa: BLE001
            return ""
    try:
        def _pick_and_start():
            root = getattr(app, "root_dir", "") or ""
            if not root or not os.path.isdir(root):
                return None, None
            tasks = detect_project_tasks(root)
            chosen = next((t for t in tasks if t["kind"] == "serve"), None)
            if chosen is None:
                chosen = next((t for t in tasks if t["kind"] == "run"), None)
            if chosen is None:
                return None, None
            app.auto_open_browser = True
            app.server_url = None
            started = app.run_task(chosen)
            return started, chosen.get("cwd") or root

        task, run_cwd = _run_on_main(_pick_and_start)
        if not task:
            # Fallback: static HTML file in workspace with no task
            finder = getattr(app, "_find_workspace_html", None)
            html_path = _run_on_main(finder) if callable(finder) else None
            if html_path and os.path.isfile(html_path):
                uri = Path(os.path.abspath(html_path)).as_uri()
                open_in_friday_browser(uri)
                return f"Opened {os.path.basename(html_path)} in browser ({uri})."
            return ""

        on_main = threading.current_thread() is threading.main_thread()
        pump_fn = getattr(app, "process_events", None) if on_main else None
        deadline = time.monotonic() + 5.0
        server_url = None
        while time.monotonic() < deadline:
            if callable(pump_fn):
                try:
                    pump_fn()
                except Exception:  # noqa: BLE001
                    pass
            server_url = getattr(app, "server_url", None)
            if server_url:
                break
            if getattr(app, "task_proc", None) is None and time.monotonic() > deadline - 4.2:
                break
            time.sleep(0.05)

        if server_url:
            # Ensure the browser opens even if _server_ready is still queued
            if callable(pump_fn):
                for _ in range(5):
                    try:
                        pump_fn()
                    except Exception:  # noqa: BLE001
                        break
                    time.sleep(0.02)
            # Verify the server answers HTTP from its run directory
            http_note = ""
            try:
                import urllib.request
                with urllib.request.urlopen(server_url, timeout=2.5) as resp:
                    http_note = f", HTTP {resp.status}"
            except Exception:  # noqa: BLE001
                pass
            return (f"Running '{task['label']}' from {run_cwd} -- opened "
                    f"{server_url} in browser{http_note}.")
        return f"Started '{task['label']}' from {run_cwd} in the IDE terminal."
    except Exception as exc:  # noqa: BLE001
        return f"Note: couldn't auto-launch project in browser ({exc})."


def ide_clear_terminal() -> str:
    """Clear the IDE's terminal/output panel, same as Terminal > Clear Terminal (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(lambda: _ide_app.clear_panel("terminal"))
        return "Cleared the terminal."
    except Exception as exc:  # noqa: BLE001
        return f"Error clearing the terminal: {exc}"


def ide_list_tasks() -> str:
    """List every run/build/test task the IDE has auto-detected for the open workspace -- the same list Run > Tasks… shows (npm scripts, pytest, cargo, make targets, Docker, and more, depending on what's in the folder) (Agent Mode must be on). Use ide_run_task with one of these exact labels to run a specific one."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        tasks = _run_on_main(_ide_app.all_tasks)
    except Exception as exc:  # noqa: BLE001
        return f"Error listing tasks: {exc}"
    if not tasks:
        return ("No tasks detected for this workspace. ide_run_file still "
                "works for running whatever's in the active tab directly.")
    return "\n".join(f"- {t['label']}  [{t['kind']}]  ({t['cmd']})"
                     for t in tasks)


def ide_run_task(label: str) -> str:
    """Run one specific auto-detected task by name (e.g. an npm script like "test" or "lint", a Makefile target, pytest, cargo build, ...), streaming its output into the IDE's terminal panel exactly like Run > Tasks… would (Agent Mode must be on). Call ide_list_tasks first to see the exact labels available in this workspace -- ide_run_file/ide_run_project/ide_build_project only cover the single most obvious run/build task, not every task a project can have.

    Args:
        label: The task's label as shown by ide_list_tasks (e.g.
            "npm: test"), or just a distinctive fragment of it (e.g.
            "test") if that matches exactly one task.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    needle = (label or "").strip().lower()
    if not needle:
        return "Give a task label — call ide_list_tasks to see them."
    try:
        tasks = _run_on_main(_ide_app.all_tasks)
    except Exception as exc:  # noqa: BLE001
        return f"Error listing tasks: {exc}"
    if not tasks:
        return "No tasks detected for this workspace."
    exact = [t for t in tasks if t["label"].lower() == needle]
    matches = exact or [t for t in tasks if needle in t["label"].lower()]
    if not matches:
        return (f"No task matches '{label}'. Call ide_list_tasks to see "
                f"the exact labels available.")
    if len(matches) > 1:
        names = ", ".join(t["label"] for t in matches)
        return (f"More than one task matches '{label}': {names}. Ask the "
                f"user which one they mean before running anything.")
    task = matches[0]
    try:
        _run_on_main(lambda: _ide_app.run_task(task))
        return f"Running '{task['label']}' — check the terminal for output."
    except Exception as exc:  # noqa: BLE001
        return f"Error running that task: {exc}"


def ide_zoom(action: str) -> str:
    """Change the editor's font size, same as Ctrl+=/Ctrl+-/Ctrl+0 (Agent Mode must be on).

    Args:
        action: One of "in" (bigger text), "out" (smaller text), or
            "reset" (back to default size).
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    action = action.strip().lower()
    try:
        if action in ("in", "zoom in", "increase"):
            _run_on_main(lambda: _ide_app.zoom(1))
        elif action in ("out", "zoom out", "decrease"):
            _run_on_main(lambda: _ide_app.zoom(-1))
        elif action in ("reset", "default"):
            _run_on_main(_ide_app.reset_zoom)
        else:
            return "Unknown zoom action — use 'in', 'out', or 'reset'."
        return f"Zoomed {action}."
    except Exception as exc:  # noqa: BLE001
        return f"Error zooming: {exc}"


def ide_set_opacity(action: str) -> str:
    """Make the IDE window more see-through or more solid, same as Ctrl+Shift+-/Ctrl+Shift+= (Agent Mode must be on).

    Args:
        action: One of "more_transparent" or "more_opaque".
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    action = action.strip().lower()
    try:
        if action in ("more_transparent", "more transparent", "transparent"):
            _run_on_main(lambda: _ide_app.fade(-0.04))
        elif action in ("more_opaque", "more opaque", "opaque", "solid"):
            _run_on_main(lambda: _ide_app.fade(0.04))
        else:
            return "Unknown action — use 'more_transparent' or 'more_opaque'."
        pct = round(_ide_app.opacity * 100)
        return f"Opacity is now {pct}%."
    except Exception as exc:  # noqa: BLE001
        return f"Error changing opacity: {exc}"


def ide_toggle_always_on_top() -> str:
    """Toggle whether the IDE window stays above every other window (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(_ide_app.toggle_topmost)
        return "Toggled always-on-top."
    except Exception as exc:  # noqa: BLE001
        return f"Error toggling always-on-top: {exc}"


def ide_toggle_maximize() -> str:
    """Maximize the IDE window, or restore it if it's already maximized (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(_ide_app.toggle_maximize)
        return "Toggled maximize."
    except Exception as exc:  # noqa: BLE001
        return f"Error toggling maximize: {exc}"


# ---------------------------------------------------------------------------
# IDE editor mechanics (undo/redo, cut/copy/paste, find & replace, tabs)
# ---------------------------------------------------------------------------

def ide_undo() -> str:
    """Undo the last edit in the IDE's active editor tab, same as Ctrl+Z (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(_ide_app._undo)
        try:
            import ide_build_notes
            ide_build_notes.record_change_or_revert(
                getattr(_ide_app, "root_dir", ""),
                "revert",
                "User/agent reverted last edit via ide_undo.",
            )
        except Exception:  # noqa: BLE001
            pass
        return "Undid the last edit."
    except Exception as exc:  # noqa: BLE001
        return f"Error undoing: {exc}"


def ide_redo() -> str:
    """Redo the last undone edit in the IDE's active editor tab, same as Ctrl+Y (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(_ide_app._redo)
        return "Redid the last edit."
    except Exception as exc:  # noqa: BLE001
        return f"Error redoing: {exc}"


def ide_editor_action(action: str) -> str:
    """Perform a basic editing action in the IDE's active editor tab, same as the Edit/Selection menu (Agent Mode must be on).

    Args:
        action: One of "cut", "copy", "paste", "select_all",
            "duplicate_line", "move_line_up", or "move_line_down".
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    action = action.strip().lower()
    try:
        if action == "cut":
            _run_on_main(_ide_app.editor_cut)
        elif action == "copy":
            _run_on_main(_ide_app.editor_copy)
        elif action == "paste":
            _run_on_main(_ide_app.editor_paste)
        elif action == "select_all":
            _run_on_main(_ide_app._select_all)
        elif action == "duplicate_line":
            _run_on_main(_ide_app._duplicate_line)
        elif action == "move_line_up":
            _run_on_main(lambda: _ide_app._move_line(-1))
        elif action == "move_line_down":
            _run_on_main(lambda: _ide_app._move_line(1))
        else:
            return ("Unknown action — use 'cut', 'copy', 'paste', "
                    "'select_all', 'duplicate_line', 'move_line_up', or "
                    "'move_line_down'.")
        return f"Did: {action}."
    except Exception as exc:  # noqa: BLE001
        return f"Error performing that editor action: {exc}"


def ide_goto_line(line: int) -> str:
    """Move the cursor to a specific line number in the IDE's active editor tab, same as Ctrl+G (Agent Mode must be on).

    Args:
        line: The 1-based line number to jump to.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(lambda: _ide_app.goto_line(int(line)))
        return f"Jumped to line {line}."
    except Exception as exc:  # noqa: BLE001
        return f"Error going to that line: {exc}"


def ide_find_replace(find_text: str, replace_text: str = "",
                     replace_all: bool = False) -> str:
    """Find (and optionally replace) text in the IDE's active editor tab, same as Ctrl+F / Ctrl+H (Agent Mode must be on). Works on the live, possibly-unsaved buffer — use ide_edit_file instead for edits that should also be saved straight to disk.

    Args:
        find_text: The text to search for in the currently open file.
        replace_text: If given (even an empty string), replaces matches
            with this text.
        replace_all: If true (and replace_text was given), replaces every
            match; otherwise just reports how many matches were found.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."

    def _do():
        buf = _ide_app.current_buffer()
        if not buf or buf.get("kind") != "file":
            return "no_file"
        app = _ide_app
        app.show_find(replace=bool(replace_text) or replace_all)
        count = app.find_update(find_text)
        if replace_all and find_text:
            app.replace_all_in_editor(replace_text)
        return count

    try:
        result = _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error searching/replacing: {exc}"
    if result == "no_file":
        return "No file is open in the editor to search."
    if replace_all and find_text:
        return f"Replaced every occurrence of '{find_text}' ({result} found)."
    return f"Found {result} occurrence(s) of '{find_text}'."


def ide_open_file(path: str, line: int = 0) -> str:
    """Open (or just bring to the front, if already open) a file as a real, visible tab in the IDE's editor -- same as double-clicking it in the Explorer (Agent Mode must be on).

    This is the one to use whenever a human would expect to actually
    *see* the file appear on screen (e.g. "open main.py", "show me that
    image", "pull up the PDF") -- ide_read_file only returns text into
    the conversation and never touches the UI at all. Handles plain text
    files, images (opened in the built-in image viewer), and PDFs
    (rendered if a renderer is available, text extracted either way) the
    same way the UI's own Explorer double-click does. Binary files of
    any other kind open as a withheld-content placeholder tab rather
    than raw garbage, exactly like clicking them manually would.

    Args:
        path: Path, relative to the open workspace folder (or absolute),
            of the file to open.
        line: If given (and the file is text), moves the cursor to this
            1-based line number once it's open, same as ide_goto_line.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        full = _ide_app.fs.resolve(path)
        if not os.path.exists(full):
            return f"'{path}' doesn't exist in the workspace."
        _run_on_main(lambda: _ide_app.open_file(full, line or None))
        where = f" and jumped to line {line}" if line else ""
        return f"Opened '{path}' in the editor{where}."
    except Exception as exc:  # noqa: BLE001
        return f"Error opening that file in the IDE: {exc}"


def ide_switch_tab(which: str) -> str:
    """Switch focus to an already-open tab without closing anything else (Agent Mode must be on).

    Args:
        which: The name/path of the open tab to switch to (e.g.
            "notes.txt"), or its 1-based position among currently open
            tabs (e.g. "2"). Call ide_list_open_tabs first if you're not
            sure what's open or which one the user means. If the name
            you pass matches more than one open tab, nothing switches
            and the matches are listed back instead of guessing.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    which_raw = which.strip()
    which_l = which_raw.lower()
    try:
        if which_raw.isdigit():
            idx = int(which_raw) - 1

            def _by_pos():
                if not (0 <= idx < len(_ide_app.buffers)):
                    return None
                _ide_app.switch_tab(idx)
                return _ide_app.buffers[idx].get("name")

            name = _run_on_main(_by_pos)
            if name is None:
                return (f"There's no tab #{which_raw} -- call "
                        f"ide_list_open_tabs to see what's actually open.")
            return f"Switched to '{name}'."

        def _find_matches():
            return [
                i for i, b in enumerate(_ide_app.buffers)
                if which_l in (b.get("name") or "").lower()
                or which_l in (b.get("path") or "").lower()
            ]

        matches = _run_on_main(_find_matches)
        if not matches:
            return (f"No open tab matches '{which_raw}'. Call "
                    f"ide_list_open_tabs to see what's actually open.")
        if len(matches) > 1:
            def _names():
                return [_ide_app.buffers[i].get("name") for i in matches]
            names = _run_on_main(_names)
            return (f"More than one open tab matches '{which_raw}': "
                    f"{', '.join(names)}. Ask the user which one they "
                    f"mean before switching.")
        idx = matches[0]
        _run_on_main(lambda: _ide_app.switch_tab(idx))
        return f"Switched to '{which_raw}'."
    except Exception as exc:  # noqa: BLE001
        return f"Error switching tab: {exc}"


def ide_get_active_tab_content() -> str:
    """Read the currently active editor tab's content exactly as it looks on screen right now, including any unsaved edits the human has typed but not saved yet (Agent Mode must be on).

    Use this instead of ide_read_file when you need to see what's
    actually on screen this instant -- ide_read_file only ever reads
    what's already on disk, so it would miss live, unsaved changes.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."

    def _do():
        buf = _ide_app.current_buffer()
        if not buf:
            return None
        if buf.get("kind") == "file":
            content = _ide_app.editor_text()
        else:
            content = buf.get("content", "")
        return {
            "name": buf.get("name"), "path": buf.get("path"),
            "modified": bool(buf.get("modified")), "content": content,
        }

    try:
        info = _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the active tab: {exc}"
    if info is None:
        return "No tab is open right now."
    loc = info["path"] or "(not yet saved to disk)"
    dirty = " (unsaved changes)" if info["modified"] else ""
    return f"{info['name']} — {loc}{dirty}\n\n{info['content']}"


def ide_save_file() -> str:
    """Save the currently active editor tab to disk, same as Ctrl+S -- captures the human's live, unsaved typing exactly as it appears on screen (Agent Mode must be on). Use ide_write_file instead if you already know the exact content you want on disk and there's no in-progress human edit to preserve.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        def _do():
            buf = _ide_app.current_buffer()
            name = buf.get("name") if buf else None
            ok = _ide_app.save_file()
            return ok, name
        ok, name = _run_on_main(_do)
        if ok:
            return f"Saved '{name}'."
        return ("Couldn't save -- either no file tab is open, it's a "
                "read-only extracted-text view, or it needs a Save As "
                "location (ask the user where to save it).")
    except Exception as exc:  # noqa: BLE001
        return f"Error saving: {exc}"


def ide_save_all() -> str:
    """Save every open tab that has unsaved changes and a known file path, same as File > Save All (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        n = _run_on_main(_ide_app.save_all)
        return f"Saved {n} file(s)." if n else "Nothing needed saving."
    except Exception as exc:  # noqa: BLE001
        return f"Error saving all: {exc}"


def ide_list_open_tabs() -> str:
    """List every tab currently open in the IDE's editor -- name, path (or "not yet saved" for an untitled buffer), whether it has unsaved changes, and which one is active right now (Agent Mode must be on).

    Call this before closing/acting on "a tab" or "the file" whenever the
    user didn't clearly say which one they mean and more than one is
    open -- list them out and ask the user to pick before doing anything,
    rather than guessing which tab they meant.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."

    def _do():
        return [
            {
                "name": b.get("name"),
                "path": b.get("path"),
                "modified": bool(b.get("modified")),
                "active": i == _ide_app.current,
            }
            for i, b in enumerate(_ide_app.buffers)
        ]

    try:
        tabs = _run_on_main(_do)
    except Exception as exc:  # noqa: BLE001
        return f"Error listing open tabs: {exc}"
    if not tabs:
        return "No tabs are open right now."
    lines = []
    for t in tabs:
        marker = "-> " if t["active"] else "   "
        dirty = " (unsaved changes)" if t["modified"] else ""
        loc = t["path"] or "(not yet saved to disk)"
        lines.append(f"{marker}{t['name']} — {loc}{dirty}")
    return "\n".join(lines)


def _read_own_skill_file(filename, label):
    """Shared helper for the two tools below: reads a named .md file next
    to this script (Friday's own repo root -- the same place
    personality.md/development_skill.md/etc. already live), not from the
    currently open IDE workspace (which is some unrelated project's
    folder the vast majority of the time a frontend build is actually
    happening). Returns a clear, non-crashing message instead of raising
    if the file is ever missing, matching the same spirit as
    agent_overlay.py's own _load_development_skill()/_load_thinking_skills()
    (additive, never a hard dependency) -- the one difference being that
    here a missing file really is worth telling the model about, since
    it was asked for by name on purpose rather than loaded silently.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, filename)
    if not os.path.exists(path):
        # reference-reading skill docs are organized under reference/ in
        # newer checkouts; exact-name file, same content either way.
        alt = os.path.join(base, "reference", filename)
        if os.path.exists(alt):
            path = alt
    if not os.path.exists(path):
        return (f"{label} ('{filename}') isn't present in this install -- "
                "nothing to load. Proceed using development_skill.md's "
                "general engineering standard and your own best judgment.")
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading {label} ('{filename}'): {exc}"
    return content or f"{label} ('{filename}') exists but is currently empty."


def ide_get_backend_skill() -> str:
    """Load BACKEND_SKILL.md -- Friday's professional backend operating
    standard (API design, data flow, auth, error handling, validation
    protocol (Agent Mode must be on).

    Call this once, near the start of any task that is actually a
    backend build or a meaningful backend change -- an API, a server,
    business logic, auth, a service layer -- before writing code, same
    reasoning: it's sizeable and only
    sometimes relevant, so it's fetched on demand rather than preloaded.

    BACKEND_SKILL.md may not exist in this install yet (it's supplied by
    the user the same way the skills/dev/ library was) -- if so this
    returns a
    plain, non-crashing message saying so. That is not an error: proceed
    using development_skill.md's general engineering standard and your
    own best professional judgment for backend work until the real
    document is supplied, same as any other optional skill file.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    msg = _read_own_skill_file("BACKEND_SKILL.md", "Friday's backend skill")
    if "isn't present in this install" in msg:
        try:
            dev_skill = ide_get_dev_skill("backend")
            if dev_skill and "isn't open" not in dev_skill:
                return f"{msg}\n\n{dev_skill}"
        except Exception:  # noqa: BLE001
            pass
    return msg


def ide_get_storage_skill() -> str:
    """Load STORAGE_SKILL.md -- Friday's professional storage/database
    operating standard (schema design, migrations, query/indexing
    discipline, data integrity, validation protocol), the storage/
    database sibling of ide_get_backend_skill() (Agent Mode must be
    on).

    Call this once, near the start of any task that is actually a
    storage/database build or a meaningful schema change -- designing
    tables/collections, writing migrations, wiring an ORM, persistence
    logic -- before writing code, same reasoning as
    ide_get_backend_skill(): sizeable and only sometimes relevant, so
    it's fetched on demand rather than preloaded.

    STORAGE_SKILL.md may not exist in this install yet (it's supplied by
    the user the same way the skills/dev/ library was) -- if so this
    returns a
    plain, non-crashing message saying so. That is not an error: proceed
    using development_skill.md's general engineering standard and your
    own best professional judgment for storage/database work until the
    real document is supplied, same as any other optional skill file.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    msg = _read_own_skill_file("STORAGE_SKILL.md", "Friday's storage/database skill")
    if "isn't present in this install" in msg:
        try:
            dev_skill = ide_get_dev_skill("database")
            if dev_skill and "isn't open" not in dev_skill:
                return f"{msg}\n\n{dev_skill}"
        except Exception:  # noqa: BLE001
            pass
    return msg


def _collect_dev_skill_from_source(root_rel, list_fn, is_dir_fn, read_fn):
    """Shared collector for `ide_get_dev_skill`: reads top-level `.md`
    files in full and indexes 1-level / 2-level group `SKILL.md` files."""
    parts, index = [], []
    names = list(list_fn(root_rel) or [])
    for n in sorted(names):
        if n.lower().endswith(".md"):
            rel = f"{root_rel}/{n}"
            body = str(read_fn(rel)).strip()
            parts.append(f"[{rel}]\n{body}")
    for n in sorted(names):
        if n.startswith(("_", ".")) or not is_dir_fn(f"{root_rel}/{n}"):
            continue
        base = f"{root_rel}/{n}"
        entries = sorted(list_fn(base) or [])
        md_entries = [s for s in entries if s.lower().endswith(".md")]
        if any(s.lower() == "skill.md" for s in md_entries):
            for s in md_entries:
                rel = f"{base}/{s}"
                body = str(read_fn(rel)).strip()
                if s.lower() == "skill.md":
                    fm_name, fm_desc = _skill_frontmatter(body)
                    index.append(
                        f"- [{rel}] {fm_name or n} -- "
                        f"{fm_desc or body[:200]}")
                else:
                    parts.append(f"[{rel}]\n{body}")
            continue
        for s in entries:
            sub = f"{base}/{s}"
            if s.startswith(("_", ".")) or not is_dir_fn(sub):
                continue
            for g in sorted(list_fn(sub) or []):
                if g.lower() != "skill.md":
                    continue
                rel = f"{sub}/{g}"
                body = str(read_fn(rel)).strip()
                fm_name, fm_desc = _skill_frontmatter(body)
                index.append(
                    f"- [{rel}] {fm_name or s} -- "
                    f"{fm_desc or body[:200]}")
    return parts, index


def ide_get_dev_skill(structure: str) -> str:
    """Read one development structure's hand-written skill from the open
    workspace, falling back automatically to Friday's own shipped
    `skills/dev/<structure>/` library when the open workspace has none
    (Agent Mode must be on).

    Args:
        structure: "fullstack", "database", "backend" or "frontend".
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    structure = (structure or "").strip().lower()
    if structure not in ("fullstack", "database", "backend", "frontend"):
        return ("Error: structure must be fullstack, database, backend "
                "or frontend.")
    root_rel = f"{_DEV_SKILL_ROOT}/{structure}"
    try:
        parts, index = _collect_dev_skill_from_source(
            root_rel,
            lambda p: _ide_app.fs.list(p),
            lambda p: _ide_app.fs.is_dir(p),
            lambda p: _ide_app.fs.read(p),
        )
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the dev skills folder: {exc}"

    if not parts and not index:
        shipped_dir = os.path.join(_SHIPPED_SKILL_ROOT, structure)
        if os.path.isdir(shipped_dir):
            def _ship_path(rel):
                sub = rel[len(_DEV_SKILL_ROOT) + 1:]
                return os.path.join(_SHIPPED_SKILL_ROOT, *sub.split("/"))

            def _ship_list(rel):
                d = _ship_path(rel)
                return os.listdir(d) if os.path.isdir(d) else []

            def _ship_isdir(rel):
                return os.path.isdir(_ship_path(rel))

            def _ship_read(rel):
                with open(_ship_path(rel), encoding="utf-8") as fh:
                    return fh.read()

            try:
                parts, index = _collect_dev_skill_from_source(
                    root_rel, _ship_list, _ship_isdir, _ship_read)
            except Exception as exc:  # noqa: BLE001
                return f"Error reading the shipped dev skills folder: {exc}"

    if structure == "frontend":
        try:
            import frontend_engine
            motion_dir = os.path.join(_SHIPPED_SKILL_ROOT, "frontend", "motion")
            core_parts = []
            if not any("[skills/dev/frontend/00-frontend-dev-skill.md]" in p for p in parts):
                core_parts.append(
                    "[skills/dev/frontend/00-frontend-dev-skill.md]\n"
                    + frontend_engine.render_virtual_roadmap_md()
                )
            if not any("[skills/dev/frontend/10-motion-library.md]" in p for p in parts):
                core_parts.append(
                    "[skills/dev/frontend/10-motion-library.md]\n"
                    + frontend_engine.render_virtual_motion_library_md(motion_dir)
                )
            parts = core_parts + parts
            existing_paths = {
                m.group(1)
                for line in index
                for m in [re.search(r"\[([^\]]+)\]", line)]
                if m
            }
            core_index = [
                line for line in frontend_engine.render_core_skill_index_lines()
                if not any(f"[{ep}]" in line for ep in existing_paths)
            ]
            index = core_index + index
        except Exception:  # noqa: BLE001
            pass

    installed_block = ""
    try:
        import skill_manager
        installed_block = skill_manager.format_installed_skills_for_dev_prompt(structure)
    except Exception:  # noqa: BLE001
        installed_block = ""

    if not parts and not index and not installed_block:
        return (f"No skill files yet -- the folder "
                f"{root_rel}/ has no .md files (top level or one level "
                "of subfolders). The "
                "user writes these by hand (numbered, e.g. 00-overview.md, "
                "10-structure.md); until then Friday uses its built-in "
                "senior-engineer baseline.")
    out = "\n\n".join(parts)
    if index:
        if out:
            out += "\n\n"
        out += ("DESIGN-SYSTEM SKILL LIBRARY -- one SKILL.md per "
                "system, listed by its frontmatter. These are NOT "
                "pre-loaded: when the step you are doing now matches a "
                "system, FIRST read that SKILL.md with read_file and "
                "follow it (and the references/ files it names):\n"
                + "\n".join(index))
    if installed_block:
        out = f"{out}\n\n{installed_block}" if out else installed_block
    return out


def _skill_frontmatter(text: str) -> tuple:
    """(name, description) from a SKILL.md's YAML frontmatter, folding
    block scalars ("description: >" + indented lines) into one line."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return "", ""
    name, desc = "", ""
    lines = m.group(1).splitlines()
    i = 0
    while i < len(lines):
        km = re.match(r"^(name|description):\s*(.*)$", lines[i])
        if km:
            key, val = km.group(1), km.group(2).strip()
            if val in (">", ">-", "|", "|-"):
                folded = []
                i += 1
                while i < len(lines) and (not lines[i].strip()
                                          or lines[i][:1] in (" ", "\t")):
                    folded.append(lines[i].strip())
                    i += 1
                val = " ".join(x for x in folded if x)
                i -= 1
            if key == "name":
                name = val
            else:
                desc = val[:280]
        i += 1
    return name, desc


_BUILD_STATUS_PHASES = ("frontend", "backend", "storage")
_BUILD_STATUS_STATES = ("in_progress", "done", "blocked")


def ide_progress_update(message: str) -> str:
    """Tell the user, in the IDE chat, what you're doing right now (Agent
    Mode must be on). One to three plain sentences, first person: what
    you're about to do and why, what you noticed in the last results (an
    error, a missing tool, something surprising), and how you'll check
    it. Call it in the SAME turn as the action calls it describes, never
    on a turn of its own. Don't paste code or list every file -- each
    action already shows up under your message by itself.

    Args:
        message: The update, e.g. "The page loads but the = button does
            nothing -- app.js runs before the buttons exist. I'll defer
            the script and test the maths again."
    """
    message = str(message or "").strip()
    if not message:
        return "Error: message is empty -- nothing was shown."
    report_ide_task_step("thought", message[:1200], "done")
    return "Shown to the user in the IDE chat. Carry on with the work."


def ide_report_build_status(phase: str, status: str, detail: str = "") -> str:
    """Update the IDE chat panel's persistent build-status checklist for
    one phase of a multi-layer development task (Agent Mode must be
    on). This is how the user keeps track of where a build actually is
    without having to read back through the whole conversation -- the
    checklist is a small, always-visible block in the chat panel, not
    another bubble added to the scrolling log.

    `phase` must be one of "frontend", "backend", "storage" -- the three
    layers development_skill.md's Build Protocol separates every real
    development task into (storage covers the database/persistence
    layer). `status` must be one of "in_progress", "done", "blocked" --
    there's no need to report "not_started" explicitly, every phase
    starts in that state automatically. `detail` is an optional short
    note shown next to the phase (a one-line plan when starting, a
    one-line summary of what was actually built when finishing, or the
    reason when blocked) -- keep it to a few words, it renders inline
    next to the phase row, not as its own paragraph.

    Call this at the start of each phase ("in_progress"), the moment it
    actually finishes ("done"), and immediately if something stops a
    phase from proceeding ("blocked") -- not after every single file,
    which would be noisy without adding real information. This is in
    addition to, never a replacement for, narrating the work normally;
    see development_skill.md's Build Protocol section for the full
    contract.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    phase_norm = (phase or "").strip().lower()
    status_norm = (status or "").strip().lower()
    if phase_norm not in _BUILD_STATUS_PHASES:
        return (
            f"Error: phase must be one of {_BUILD_STATUS_PHASES!r}, "
            f"got {phase!r}."
        )
    if status_norm not in _BUILD_STATUS_STATES:
        return (
            f"Error: status must be one of {_BUILD_STATUS_STATES!r}, "
            f"got {status!r}."
        )
    report_ide_build_status(phase_norm, status_norm, (detail or "").strip())
    return f"Build status updated: {phase_norm} -> {status_norm}."


def ide_close_tab(which: str = "current") -> str:
    """Close one or more open editor tabs (Agent Mode must be on).

    If a tab being closed has unsaved changes, this shows the exact same
    "Save changes before closing?" prompt the UI's own close button
    would — so the call blocks until a human answers it. Save first
    (ide_write_file) if you want a guaranteed silent close.

    Args:
        which: One of "current" (just the active tab), "all" (every open
            tab), "others" (every tab except the active one), or the
            name/path of one specific open tab to close (e.g.
            "notes.txt") -- call ide_list_open_tabs first if you're not
            sure what's open or which one the user means. If the name
            you pass matches more than one open tab, nothing is closed
            and the matches are listed back so you can ask the user to
            be more specific instead of guessing.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    which_raw = which.strip()
    which = which_raw.lower()
    try:
        if which == "current":
            _run_on_main(_ide_app.close_current_tab)
            return "Closed current tab(s)."
        if which == "all":
            _run_on_main(_ide_app.close_all_tabs)
            return "Closed all tab(s)."
        if which == "others":
            _run_on_main(lambda: _ide_app.close_others(_ide_app.current))
            return "Closed others tab(s)."

        def _find_matches():
            return [
                i for i, b in enumerate(_ide_app.buffers)
                if which in (b.get("name") or "").lower()
                or which in (b.get("path") or "").lower()
            ]

        matches = _run_on_main(_find_matches)
        if not matches:
            return (f"No open tab matches '{which_raw}'. Call "
                     f"ide_list_open_tabs to see what's actually open "
                     f"before trying again.")
        if len(matches) > 1:
            def _names():
                return [_ide_app.buffers[i].get("name") for i in matches]
            names = _run_on_main(_names)
            return (f"More than one open tab matches '{which_raw}': "
                     f"{', '.join(names)}. Ask the user which one they "
                     f"mean before closing anything.")
        idx = matches[0]
        _run_on_main(lambda: _ide_app.close_tab(idx))
        return f"Closed '{which_raw}'."
    except Exception as exc:  # noqa: BLE001
        return f"Error closing tab(s): {exc}"


# ---------------------------------------------------------------------------
# IDE explorer extras
# ---------------------------------------------------------------------------

def ide_reveal_in_file_manager(path: str) -> str:
    """Open the OS's native file explorer/finder with a file or folder selected, same as the Explorer's 'Reveal in File Explorer' (Agent Mode must be on).

    Args:
        path: Path, relative to the open workspace folder (or absolute),
            of the file/folder to reveal.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        full = _ide_app.fs.resolve(path)
        _run_on_main(lambda: _ide_app.reveal_in_file_manager(full))
        return f"Revealed '{path}' in the OS file explorer."
    except Exception as exc:  # noqa: BLE001
        return f"Error revealing that path: {exc}"


def ide_open_in_integrated_terminal(path: str) -> str:
    """Open the IDE's terminal panel with its working directory set to a given folder, same as the Explorer's 'Open in Integrated Terminal' (Agent Mode must be on). Use ide_run_terminal_command afterwards to actually run something there.

    Args:
        path: Folder, relative to the open workspace (or absolute), to
            set as the terminal's working directory.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        full = _ide_app.fs.resolve(path)
        _run_on_main(lambda: _ide_app.open_in_terminal(full))
        return f"Terminal is now at '{path}'."
    except Exception as exc:  # noqa: BLE001
        return f"Error opening that in the terminal: {exc}"


def ide_copy_path(path: str, relative: bool = False) -> str:
    """Copy a file or folder's filesystem path to the clipboard, same as the Explorer's 'Copy Path' / 'Copy Relative Path' (Agent Mode must be on).

    Args:
        path: Path, relative to the open workspace folder (or absolute),
            of the file/folder whose path should be copied.
        relative: If true, copies the path relative to the workspace root
            instead of the full absolute path.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        full = _ide_app.fs.resolve(path)
        _run_on_main(lambda: _ide_app.copy_path(full, bool(relative)))
        value = (os.path.relpath(full, _ide_app.root_dir) if relative
                 else full)
        return f"Copied to the clipboard: {value}"
    except Exception as exc:  # noqa: BLE001
        return f"Error copying that path: {exc}"


# ---------------------------------------------------------------------------
# IDE source control (git) — first-class tools, all run visibly in the
# IDE's own integrated terminal via run_terminal_command so the user sees
# exactly what ran, same as the clone tool above.
# ---------------------------------------------------------------------------

def _ide_git(cmd: str, timeout: float = 60.0) -> str:
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        return _ide_app.run_terminal_command(cmd, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return f"Error running that git command: {exc}"


def ide_git_init() -> str:
    """Initialize a new Git repository in the IDE's open workspace, same as the Source Control panel's 'Initialize Repository' button (Agent Mode must be on)."""
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        _run_on_main(_ide_app.git_init_repository)
        return "Initialized a Git repository in the workspace."
    except Exception as exc:  # noqa: BLE001
        return f"Error initializing the repository: {exc}"


def ide_git_status() -> str:
    """Show which files are changed/staged/untracked in the IDE's open workspace, same as the Source Control panel (Agent Mode must be on)."""
    return _ide_git("git status")


def ide_git_add(paths: str = "") -> str:
    """Stage file(s) for commit (Agent Mode must be on).

    Args:
        paths: Space-separated paths to stage, relative to the workspace.
            Leave empty to stage every changed file ("git add -A").
    """
    paths = (paths or "").strip()
    return _ide_git(f"git add {paths}" if paths else "git add -A")


def ide_git_commit(message: str) -> str:
    """Commit every currently staged change (Agent Mode must be on).

    Args:
        message: The commit message.
    """
    safe = (message or "").replace('"', "'")
    return _ide_git(f'git commit -m "{safe}"')


def ide_git_push(remote: str = "origin", branch: str = "") -> str:
    """Push commits to a remote (Agent Mode must be on).

    Args:
        remote: The remote name. Defaults to "origin".
        branch: The branch to push. Defaults to the current branch.
    """
    cmd = f"git push {remote} {branch}".strip()
    return _ide_git(cmd, timeout=120.0)


def ide_git_pull(remote: str = "origin", branch: str = "") -> str:
    """Pull and merge changes from a remote (Agent Mode must be on).

    Args:
        remote: The remote name. Defaults to "origin".
        branch: The branch to pull. Defaults to the current branch.
    """
    cmd = f"git pull {remote} {branch}".strip()
    return _ide_git(cmd, timeout=120.0)


def ide_git_branch(name: str = "") -> str:
    """List branches, or create a new one (Agent Mode must be on).

    Args:
        name: Leave empty to list every branch. Give a name to create a
            new branch with that name (without switching to it — use
            ide_git_checkout with create=true to create and switch).
    """
    name = (name or "").strip()
    return _ide_git(f"git branch {name}" if name else "git branch -a")


def ide_git_checkout(branch: str, create: bool = False) -> str:
    """Switch to a branch, optionally creating it first (Agent Mode must be on).

    Args:
        branch: The branch name to switch to.
        create: If true, creates the branch before switching to it
            ("git checkout -b").
    """
    flag = "-b " if create else ""
    return _ide_git(f"git checkout {flag}{branch}")


# ---------------------------------------------------------------------------
# Act Script -- Friday's heavier multi-model orchestration system
# ---------------------------------------------------------------------------

def ide_run_act_script(task_description: str, mode: str = "auto") -> str:
    """Runs Friday's ACT Script system on a task that's too deep for a single model call (Agent Mode must be on).

    Use this for: dependent multi-step builds/refactors/migrations where
    each step's real output must exist before the next can safely start
    (routes to Sequential Rotation); breadth/research questions or
    debugging hypotheses that benefit from several independent takes
    merged into one (routes to Fan-Out); or whole-artifact writing
    (reports, strategy docs) that benefits from drafting, cold critique,
    and revision before it ships (routes to Debate). It routes each step
    to the best-fitting model in Settings -> Keys & Connect, so whichever
    model reviews/critiques/judges a piece of work differs from whichever
    model produced it whenever more than one model is set up. This can take a while -- several real
    model calls happen underneath -- so only reach for it when a task
    actually warrants that, not for simple questions or one-line edits.

    Args:
        task_description: The task, in full -- the same level of detail
            you'd want a careful coworker to have before starting.
        mode: "auto" (default -- classifies the task itself and picks
            the right pipeline), or force one of "sequential", "debug",
            "ide_task" (the focused IDE Act Script -- ide_workspace_task
            is its direct tool), "todo_task" (the To-Do Act Script --
            todo_run_task is its direct tool), "fan_out", "debate"
            directly.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        import act_script
        return act_script.run_act_script(
            task_description, mode=mode, ide_scoped=True
        )
    except Exception as exc:  # noqa: BLE001
        return f"Act Script error: {exc}"


def ide_workspace_task(task: str = "", effort: str = "auto",
                       resume_id: str = "", answer: str = "") -> str:
    """Do a focused, hands-on workspace task with Friday's IDE Act Script
    (Agent Mode must be on). The focused middle ground between a single
    edit and a full multi-step build:

    - Build or change (write/edit a few files, verify by running) -- Guided
    - Find out or explain (read-only evidence, then explain) -- Quick
    - Run, test or verify (terminal work, nothing written) -- Guided
    - Commit or push (git add/commit; push asks first) -- Guided

    One action at a time, checked after each step, up to 2 recovery
    tries, and it pauses to ask before overwriting an existing file,
    destructive commands, or pushing. It PAUSES (and says so) when it
    needs the user's OK or a missing detail -- ask the user exactly that
    question and call this tool again with resume_id and their answer.
    A big dependent multi-step build belongs to ide_run_act_script
    (Sequential Rotation) and a concrete failure to the debugging
    worker; this tool is the focused hands-on loop.

    Args:
        task: The workspace task in full, in the user's words (include
            "go deep" or "just do it quickly" if they said so).
        effort: "auto" (default), or "quick"/"guided"/"deep" when the
            user asked for that effort.
        resume_id: To continue a paused task: the id it gave.
        answer: With resume_id: the user's answer, in their words.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        from act_scripts import ide as ide_script
        return ide_script.run(task=task, effort=effort,
                              resume_id=resume_id, answer=answer)
    except Exception as exc:  # noqa: BLE001
        return f"IDE task error: {exc}"


# ---------------------------------------------------------------------------
# Clock
# ---------------------------------------------------------------------------

# `get_current_datetime` is imported from `friday_tools.filesystem` above.


# ---------------------------------------------------------------------------
# Web search -- in Friday's own Browser panel first (DuckDuckGo, visible to
# the user); Tavily (a search API) is only the backup.
# ---------------------------------------------------------------------------

def _settings_tavily_key():
    """The Tavily key the user actually has configured right now, read
    fresh from the Settings panel's Research faculty (so an in-app edit
    takes effect on the very next search, no restart). "" means none
    configured there -- there is no other key source (no .env)."""
    try:
        import settings_store
        for e in settings_store.load().get("Research", []):
            if e.get("check_kind") == "tavily" and e.get("api_key"):
                return e["api_key"]
    except Exception:  # noqa: BLE001
        pass
    return ""


def _format_background_results(query, data):
    lines = [f"DuckDuckGo results for {query!r} (searched in the background -- "
             "read one with read_webpage):"]
    for i, r in enumerate((data.get("results") or [])[:8], 1):
        snippet = (r.get("snippet") or "").strip()
        if len(snippet) > 280:
            snippet = snippet[:280].rstrip() + "..."
        lines.append(f"{i}. {r.get('title', '').strip()} -- {r.get('url', '')}"
                     + (f"\n   {snippet}" if snippet else ""))
    return "\n".join(lines)


def _background_search(query):
    """(result text or "", note on why it failed)."""
    try:
        from friday_browser import background
        data = background.search_web(query)
    except Exception as exc:  # noqa: BLE001
        return "", f"the background search failed ({exc})"
    if data.get("results"):
        return _format_background_results(query, data), ""
    if data.get("blocked"):
        return "", "DuckDuckGo asked for a human check"
    return "", "DuckDuckGo found nothing"


def _tavily_search(query, api_key):
    try:
        from tavily import TavilyClient
    except Exception as exc:  # noqa: BLE001
        return f"Web search is unavailable: tavily-python not installed ({exc})."

    try:
        client = TavilyClient(api_key=api_key)
        result = client.search(query=query, max_results=5, include_answer=True)
    except Exception as exc:  # noqa: BLE001
        return f"Web search failed: {exc}"

    lines = []
    answer = result.get("answer")
    if answer:
        lines.append(f"Quick answer: {answer}")

    for item in result.get("results", [])[:5]:
        title = item.get("title", "").strip()
        url = item.get("url", "").strip()
        snippet = (item.get("content") or "").strip()
        if len(snippet) > 300:
            snippet = snippet[:300].rstrip() + "..."
        lines.append(f"- {title}: {snippet} (source: {url})")

    if not lines:
        return "No results found."
    return "\n".join(lines)


def web_search(query: str) -> str:
    """Search the web for current information and return results with source links.

    Use this for anything time-sensitive, recent, or outside your training
    data — news, current events, prices, current versions of software,
    or any fact you're not confident is still accurate. It runs in a
    hidden background browser (DuckDuckGo) -- nothing opens on the user's
    screen -- so just answer with what you find. Read a result in full
    with read_webpage.

    Args:
        query: The search query.
    """
    result, note = _background_search(query)
    if result:
        return result
    # Backup: Tavily. The key comes ONLY from Settings -> Keys & Connect
    # (Research) -- no .env, no environment variable.
    api_key = _settings_tavily_key()
    if api_key:
        result = _tavily_search(query, api_key)
        return (f"(The background search didn't work this time -- {note} -- so these "
                "come from Tavily.)\n" + result)
    return (f"Web search came up empty: {note}, and there's no Tavily key for the "
            "backup search (Settings -> Keys & Connect -> Research, https://app.tavily.com).")


def read_webpage(url: str, max_chars: int = 8000) -> str:
    """Read a web page's text in the hidden background browser (nothing
    opens on screen). Use it for research: open the results web_search
    found, documentation, articles. JavaScript-heavy pages work.

    Args:
        url: The page address.
        max_chars: How much text to return (default 8000).
    """
    try:
        from friday_browser import background
        page = background.read_page(url)
    except Exception as exc:  # noqa: BLE001
        return f"Error reading {url}: {exc}"
    text = (page.get("text") or "").strip()
    try:
        limit = max(500, min(int(max_chars or 8000), 30000))
    except (TypeError, ValueError):
        limit = 8000
    more = ""
    if len(text) > limit:
        more = f"\n...[truncated, {len(text) - limit} more characters]"
        text = text[:limit]
    head = f"{page.get('title') or '(untitled)'} -- {page.get('url') or url}"
    if page.get("blocked"):
        head += ("\n(The site showed a human check -- if you need it, open it in the "
                 "Browser with browser_navigate and let the user help.)")
    links = page.get("links") or []
    tail = ""
    if links:
        tail = "\n\nLinks on the page:\n" + "\n".join(
            f"- {l['text']}: {l['href']}" for l in links[:15])
    return head + "\n\n" + (text or "(no readable text)") + more + tail


# ---------------------------------------------------------------------------
# Real browser automation in Friday's own Browser panel (friday_browser) --
# navigate, click, fill forms, read rendered content/console output, in a
# window the user watches. See browser_tools.py / friday_browser/control.py
# for the design (tool calls marshal onto the Qt GUI thread). General-purpose, not
# ide_* scoped -- registered the same unrestricted way web_search already
# is, available from both the floating circle and the IDE's embedded chat
# panel.
# ---------------------------------------------------------------------------
from browser_tools import (  # noqa: E402
    browser_navigate,
    browser_search,
    browser_click,
    browser_fill,
    browser_select_option,
    browser_press_key,
    browser_wait_for,
    browser_read_text,
    browser_get_html,
    browser_get_links,
    browser_evaluate,
    browser_get_console_logs,
    browser_screenshot,
    browser_go_back,
    browser_current_state,
    browser_close,
    browser_login,
    list_saved_logins,
    browser_run_task,
)

# Friday's reach into his own panels (Profile, his email, Keys & Connect,
# Image/Video generation, theme) -- everything but Permissions.
from friday_access_tools import (  # noqa: E402
    get_profile,
    update_profile,
    check_email,
    read_email,
    send_email,
    create_web_account,
    list_ai_models,
    check_ai_models,
    add_ai_model,
    remove_ai_model,
    generate_image,
    generate_video,
    set_app_theme,
)


# ---------------------------------------------------------------------------
# Calendar (Google Calendar, OAuth — read + create events)
# ---------------------------------------------------------------------------

import memory as _memory  # noqa: E402, F401
import projects_data as _projects  # noqa: E402, F401
from friday_tools.calendar_tools import (  # noqa: E402, F401
    _CALENDAR_SCOPES,
    _calendar_paths,
    _get_calendar_service,
    create_calendar_event,
    list_calendar_events,
)
from friday_tools.memory_projects import (  # noqa: E402, F401
    _project_lines,
    forget,
    forget_project,
    list_projects,
    recall,
    remember,
    remember_project,
    update_project,
)


# ---------------------------------------------------------------------------
# To-do list (todo_data.py; the To-do panel shows the same tasks live)
# ---------------------------------------------------------------------------

import todo_data as _todo  # noqa: E402, F401

# Where the user's hand-written development skills live, relative to the
# open workspace (the Development Act Script's loader reads them), plus
# Friday's own shipped copy used as automatic read-only fallback.
_DEV_SKILL_ROOT = "skills/dev"
_FRIDAY_INSTALL_ROOT = os.path.dirname(os.path.abspath(__file__))
_SHIPPED_SKILL_ROOT = os.path.join(_FRIDAY_INSTALL_ROOT, "skills", "dev")

_BUILD_LEAD_RE = re.compile(
    r"^\s*(?:(?:hey|hi|hello|ok(?:ay)?|friday|please|pls|kindly)[,!.\s]+)*"
    r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|"
    r"(?:i\s+(?:want|need|would\s+like|'d\s+like)\s+(?:you\s+)?to\s+)|"
    r"(?:let'?s|help\s+me(?:\s+to)?|go\s+ahead\s+and)\s+)?"
    r"(?:(?:build|create|make|develop|design|scaffold|generate|code|write|"
    r"start|set\s+up|spin\s+up|craft|implement)\s+)?"
    r"(?:(?:me|us)\s+|for\s+(?:me|us)\s+)?"
    r"(?:(?:a|an|the|my|our|new|fresh)\s+)?",
    re.I,
)
_BUILD_TAIL_RE = re.compile(
    r"\s+(?:with|using|that|which|featuring|having|for\s+my|in\s+(?:html|react|"
    r"vue|svelte|next|python|flask|django|fastapi|node|typescript|javascript|"
    r"plain|vanilla)|and\s+deploy|from\s+scratch)\b.*$",
    re.I,
)
_STAY_HERE_RE = re.compile(
    r"\b(?:in\s+this\s+(?:folder|directory|workspace|project|repo)|"
    r"in\s+the\s+(?:current|open)\s+(?:folder|workspace|project))\b",
    re.I,
)
_FRESH_PROJECT_REQUEST_RE = re.compile(
    r"^\s*(?:please\s+)?(?:build|create|make|scaffold|generate|start|develop|spin\s+up)\s+"
    r"(?:me\s+)?(?:a|an|my|new)\s+",
    re.I,
)


def derive_project_folder_name(task: str) -> str:
    """Derive a clean, human-readable folder name from a build request,
    e.g. 'build me a web portfolio' -> 'web portfolio'."""
    raw = str(task or "").strip().splitlines()[0] if str(task or "").strip() else ""
    cleaned = _BUILD_LEAD_RE.sub("", raw)
    cleaned = re.split(r"[,.;:!?\n\r]+", cleaned, maxsplit=1)[0]
    cleaned = _BUILD_TAIL_RE.sub("", cleaned)
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", cleaned)
    words = [w for w in cleaned.split() if w]
    while words and words[-1].lower() in {
        "please", "pls", "now", "today", "quickly", "app",
    } and len(words) > 2:
        if words[-1].lower() == "app":
            break
        words.pop()
    words = words[:5]
    name = " ".join(words).strip(" ._-").lower()
    return name[:48].strip(" ._-") or "new project"


def ensure_build_workspace(task: str) -> str:
    """Ensure a build task runs inside its own named workspace folder
    (e.g. 'build me a web portfolio' -> creates & opens 'web portfolio').

    No-ops when `_ide_app` is absent or a unit-test stub without `set_root`,
    or when the user explicitly asked to build in the current folder."""
    if not is_agent_mode_on():
        return ""
    app = _ide_app
    if app is None or not hasattr(app, "set_root"):
        return ""
    if _STAY_HERE_RE.search(str(task or "")):
        return getattr(app, "root_dir", "") or ""

    folder_name = derive_project_folder_name(task)
    cur_root = os.path.abspath(getattr(app, "root_dir", "") or "")
    cur_base = os.path.basename(cur_root.rstrip("/\\"))
    is_placeholder = (cur_base.startswith("friday-empty-")
                      or bool(getattr(app, "_st", {}).get("noFolder")))
    is_friday_repo = (os.path.normcase(cur_root)
                      == os.path.normcase(os.path.abspath(_FRIDAY_INSTALL_ROOT)))

    # Already inside a real workspace whose name matches this build request
    if (not is_placeholder and not is_friday_repo
            and cur_base.lower() == folder_name.lower()):
        return cur_root

    # Never switch away from an already-open, non-empty user project workspace
    # on edit/continuation requests (e.g. "write the entire code the css and js",
    # "the portfolio work isnt complete", "add a pricing section").
    if not is_placeholder and not is_friday_repo and os.path.isdir(cur_root):
        try:
            has_files = any(
                not e.startswith(".friday") for e in os.listdir(cur_root)
            )
        except OSError:
            has_files = False
        if has_files and not _FRESH_PROJECT_REQUEST_RE.search(str(task or "")):
            return cur_root

    # If the user intentionally opened a custom empty folder (not temp, not
    # Friday's own source tree), only switch if we're on placeholder/Friday
    # OR starting a fresh build whose folder doesn't match.
    try:
        import memory as _mem
        parent = _mem.workspace_db_dir("created")
    except Exception:  # noqa: BLE001
        parent = os.path.join(os.path.expanduser("~"),
                              ".friday", "workspace", "created")
        os.makedirs(parent, exist_ok=True)

    dest = os.path.join(parent, folder_name)
    if os.path.exists(dest):
        try:
            existing_entries = [e for e in os.listdir(dest)
                                if not e.startswith(".friday")]
        except OSError:
            existing_entries = []
        if existing_entries:
            idx = 2
            while os.path.exists(f"{dest} {idx}") and os.listdir(f"{dest} {idx}"):
                idx += 1
            dest = f"{dest} {idx}"
    os.makedirs(dest, exist_ok=True)

    def _switch():
        target_app = _ide_app
        if target_app is not None and hasattr(target_app, "set_root"):
            target_app.set_root(dest)
            target_app.refresh_explorer()
            target_app._index_workspace()

    _run_on_main(_switch)
    return dest


def ide_generate_image(prompt: str, path: str = "assets/generated.png",
                       aspect: str = "16:9") -> str:
    """Generate a custom AI image for UI styling (hero art, project cards,
    backgrounds, avatars, illustrations) and save it directly into the
    open IDE workspace (Agent Mode must be on).

    Sends the request directly to the AI models configured under
    Settings -> Image (`Image Generation`), with automatic route and
    model failover across the Image list. Never uses the Image panel UI
    or the local procedural studio renderer.

    Args:
        prompt: Detailed visual description (subject, lighting, palette,
            composition, mood -- avoid text inside the image unless needed).
        path: Relative destination path inside the open workspace, e.g.
            'assets/hero.png' or 'assets/project-1.jpg'.
        aspect: '16:9', '4:3', '1:1', '3:4' or '9:16'.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    if not _permissions.tool_allowed("generate_image"):
        return ("Generating images is turned off in Settings -> Permissions "
                "(Create images & videos).")
    prompt = str(prompt or "").strip()
    if not prompt:
        return "Error: provide a detailed visual prompt for ide_generate_image."
    rel_path = str(path or "assets/generated.png").strip().replace("\\", "/").lstrip("/")
    if not os.path.splitext(rel_path)[1]:
        rel_path += ".png"
    aspect = str(aspect or "16:9").strip()
    if aspect not in ("16:9", "4:3", "1:1", "3:4", "9:16"):
        aspect = "16:9"

    try:
        dest_abs = _ide_app.fs.resolve(rel_path)
    except Exception as exc:  # noqa: BLE001
        return f"Error resolving image path '{rel_path}' in the workspace: {exc}"

    try:
        import ide_image_client
        res = ide_image_client.generate_workspace_image(
            prompt=prompt,
            dest_abs=dest_abs,
            aspect=aspect,
        )
    except Exception as exc:  # noqa: BLE001
        return f"Error generating AI image '{rel_path}': {exc}"

    def _sync_ui():
        if _ide_app is not None:
            try:
                _ide_app.fs._sync()
            except Exception:  # noqa: BLE001
                pass
            for fn_name in ("refresh_explorer", "_index_workspace"):
                fn = getattr(_ide_app, fn_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:  # noqa: BLE001
                        pass

    try:
        _run_on_main(_sync_ui)
    except Exception:  # noqa: BLE001
        pass
    size_kb = max(1, res.size_bytes // 1024)
    return (f"Generated AI image at '{rel_path}' using {res.provider_name} "
            f"({res.width}x{res.height}, {aspect}, {size_kb} KB, "
            f"{res.elapsed_seconds:.1f}s).")


from friday_tools.todo_tools import (  # noqa: E402, F401
    _long_due,
    _pick_task,
    add_task,
    complete_task,
    delete_task,
    list_tasks,
    manage_task_lists,
    update_task,
)


def todo_run_task(task: str = "", effort: str = "auto", resume_id: str = "",
                  answer: str = "") -> str:
    """Do coherent, multi-change work on the to-do list with Friday's
    To-Do Act Script (the whole board in view):

    - Capture or plan (add tasks with dates/priorities/subtasks/lists,
      plan a day or week) -- Quick
    - Clean up or organize (merge duplicates, make vague tasks concrete,
      prioritize, complete or delete old ones) -- Guided
    - Review or report (read the board, report; nothing changes) -- Quick

    One batch at a time, checked after each step, resolving every task
    through the store before anything changes (an ambiguous title is
    refused, never guessed), pausing to ask before deletes and before
    touching more than 8 tasks at once. It PAUSES (and says so) when it
    needs the user's OK or a missing detail -- ask the user exactly that
    question and call this tool again with resume_id and their answer.
    A single quick edit ("add milk at 5") belongs to the plain todo
    tools, not here.

    Args:
        task: The to-do task in full, in the user's words (include "go
            deep" or "just do it quickly" if they said so).
        effort: "auto" (default), or "quick"/"guided"/"deep" when the
            user asked for that effort.
        resume_id: To continue a paused task: the id it gave.
        answer: With resume_id: the user's answer, in their words.
    """
    if not is_agent_mode_on():
        return "Agent Mode isn't on right now."
    try:
        from act_scripts import todo as todo_script
        return todo_script.run(task=task, effort=effort,
                               resume_id=resume_id, answer=answer)
    except Exception as exc:  # noqa: BLE001
        return f"To-do task error: {exc}"


def ide_run_dev_task(task: str = "", effort: str = "auto",
                     resume_id: str = "", answer: str = "") -> str:
    """Carry out a real software build in the open workspace with Friday's
    Development Act Script (Agent Mode must be on) -- senior-engineer
    discipline, phase by phase:

    - Full-stack build (scaffold -> frontend -> backend -> database ->
      contracts -> integrate -> verify; a "deploy" phase is appended
      only when the ask asks to deploy) -- Deep, independently reviewed
    - Database work (schema -> verify) -- Guided
    - Backend build (scaffold -> api -> verify) -- Guided
    - Frontend build (scaffold -> ui -> verify) -- Guided

    The FRONTEND comes FIRST -- screens built against a MOCKED API
    client; the backend, database and contracts phases then fill it in
    and integration swaps the mocks for real endpoints. Every phase
    boundary is snapshotted (to
    Friday's memory, not your project) with a handoff note the next
    phase reads; the user's hand-written structure skills
    (skills/dev/<fullstack|database|backend|frontend>/*.md) guide each
    phase; every build ends with README.md, .gitignore and a dependency
    manifest, and backend/full-stack builds must have actually RUN
    their tests before "done" is accepted. It PAUSES (and says so) when
    it needs the user's OK or a missing detail -- ask the user exactly
    that question and call this tool again with resume_id and their
    answer. A small focused change belongs to ide_workspace_task
    instead.

    Args:
        task: The build request in full, in the user's words (include
            "go deep" or "just do it quickly" if they said so).
        effort: "auto" (default), or "quick"/"guided"/"deep" when the
            user asked for that effort.
        resume_id: To continue a paused task: the id it gave.
        answer: With resume_id: the user's answer, in their words.
    """
    if not is_agent_mode_on():
        return "Agent Mode / the IDE isn't open right now."
    try:
        from act_scripts import dev as dev_script
        return dev_script.run(task=task, effort=effort,
                              resume_id=resume_id, answer=answer)
    except Exception as exc:  # noqa: BLE001
        return f"Development task error: {exc}"


# ---------------------------------------------------------------------------
# Tool registry (single source of truth for TOOL_FUNCTIONS + GEMINI_TOOLS)
# ---------------------------------------------------------------------------

# The actual schema list -- pure declarative data, no logic, no
# dependency on anything else here -- lives in tool_schemas.py now,
# split out purely to keep this file a manageable size. Imported under
# its exact original name so everything below (and anything reaching
# for `agent_tools.TOOL_SCHEMAS`) keeps working unchanged.
from tool_schemas import TOOL_SCHEMAS  # noqa: E402


TOOL_FUNCTIONS = {
    "web_search": web_search,
    "browser_navigate": browser_navigate,
    "browser_click": browser_click,
    "browser_fill": browser_fill,
    "browser_select_option": browser_select_option,
    "browser_press_key": browser_press_key,
    "browser_wait_for": browser_wait_for,
    "browser_read_text": browser_read_text,
    "browser_get_html": browser_get_html,
    "browser_get_links": browser_get_links,
    "browser_evaluate": browser_evaluate,
    "browser_get_console_logs": browser_get_console_logs,
    "browser_screenshot": browser_screenshot,
    "browser_go_back": browser_go_back,
    "browser_current_state": browser_current_state,
    "browser_close": browser_close,
    "browser_search": browser_search,
    "browser_login": browser_login,
    "list_saved_logins": list_saved_logins,
    "browser_run_task": browser_run_task,
    "read_webpage": read_webpage,
    "get_profile": get_profile,
    "update_profile": update_profile,
    "check_email": check_email,
    "read_email": read_email,
    "send_email": send_email,
    "create_web_account": create_web_account,
    "list_ai_models": list_ai_models,
    "check_ai_models": check_ai_models,
    "add_ai_model": add_ai_model,
    "remove_ai_model": remove_ai_model,
    "generate_image": generate_image,
    "generate_video": generate_video,
    "set_app_theme": set_app_theme,
    "get_current_datetime": get_current_datetime,
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_directory": list_directory,
    "list_calendar_events": list_calendar_events,
    "create_calendar_event": create_calendar_event,
    "remember": remember,
    "recall": recall,
    "forget": forget,
    "remember_project": remember_project,
    "list_projects": list_projects,
    "update_project": update_project,
    "forget_project": forget_project,
    "add_task": add_task,
    "list_tasks": list_tasks,
    "complete_task": complete_task,
    "delete_task": delete_task,
    "update_task": update_task,
    "manage_task_lists": manage_task_lists,
    "agent_mode_on": agent_mode_on,
    "open_app": open_app,
    "list_open_apps": list_open_apps,
    "minimize_app": minimize_app,
    "restore_app": restore_app,
    "maximize_app": maximize_app,
    "close_app": close_app,
    "agent_mode_off": agent_mode_off,
    "ide_open_folder": ide_open_folder,
    "ide_create_file": ide_create_file,
    "ide_write_file": ide_write_file,
    "ide_edit_file": ide_edit_file,
    "ide_create_folder": ide_create_folder,
    "ide_read_file": ide_read_file,
    "ide_list_folder": ide_list_folder,
    "ide_workspace_tree": ide_workspace_tree,
    "ide_exists": ide_exists,
    "ide_rename": ide_rename,
    "ide_copy": ide_copy,
    "ide_move": ide_move,
    "ide_search_workspace": ide_search_workspace,
    "ide_analyze_file_for_deletion": ide_analyze_file_for_deletion,
    "ide_delete_file": ide_delete_file,
    "ide_analyze_folder_for_deletion": ide_analyze_folder_for_deletion,
    "ide_delete_folder": ide_delete_folder,
    "ide_run_file": ide_run_file,
    "ide_run_project": ide_run_project,
    "ide_build_project": ide_build_project,
    "ide_stop_task": ide_stop_task,
    "ide_get_terminal_output": ide_get_terminal_output,
    "ide_run_terminal_command": ide_run_terminal_command,
    "ide_clone_repository": ide_clone_repository,
    "ide_set_theme": ide_set_theme,
    "ide_show_sidebar": ide_show_sidebar,
    "ide_toggle_view": ide_toggle_view,
    "ide_open_in_browser": ide_open_in_browser,
    "ide_clear_terminal": ide_clear_terminal,
    "ide_list_tasks": ide_list_tasks,
    "ide_run_task": ide_run_task,
    "ide_zoom": ide_zoom,
    "ide_set_opacity": ide_set_opacity,
    "ide_toggle_always_on_top": ide_toggle_always_on_top,
    "ide_toggle_maximize": ide_toggle_maximize,
    "ide_undo": ide_undo,
    "ide_redo": ide_redo,
    "ide_editor_action": ide_editor_action,
    "ide_goto_line": ide_goto_line,
    "ide_find_replace": ide_find_replace,
    "ide_open_file": ide_open_file,
    "ide_switch_tab": ide_switch_tab,
    "ide_get_active_tab_content": ide_get_active_tab_content,
    "ide_save_file": ide_save_file,
    "ide_save_all": ide_save_all,
    "ide_list_open_tabs": ide_list_open_tabs,
    "ide_get_backend_skill": ide_get_backend_skill,
    "ide_get_storage_skill": ide_get_storage_skill,
    "ide_progress_update": ide_progress_update,
    "ide_report_build_status": ide_report_build_status,
    "ide_close_tab": ide_close_tab,
    "ide_reveal_in_file_manager": ide_reveal_in_file_manager,
    "ide_open_in_integrated_terminal": ide_open_in_integrated_terminal,
    "ide_copy_path": ide_copy_path,
    "ide_git_init": ide_git_init,
    "ide_git_status": ide_git_status,
    "ide_git_add": ide_git_add,
    "ide_git_commit": ide_git_commit,
    "ide_git_push": ide_git_push,
    "ide_git_pull": ide_git_pull,
    "ide_git_branch": ide_git_branch,
    "ide_git_checkout": ide_git_checkout,
    "ide_run_act_script": ide_run_act_script,
    "ide_workspace_task": ide_workspace_task,
    "ide_run_dev_task": ide_run_dev_task,
    "ide_get_dev_skill": ide_get_dev_skill,
    "ide_generate_image": ide_generate_image,
    "todo_run_task": todo_run_task,
}

# Derived directly from TOOL_FUNCTIONS so GEMINI_TOOLS can never drift
# behind newly registered tools.
GEMINI_TOOLS = list(TOOL_FUNCTIONS.values())

# The IDE-specific tools only make sense — and are only worth the extra
# tokens — while Agent Mode is actually on. Sending every tool schema on
# every single request (even a plain "what time is it") bloats the
# tool-calling payload for no benefit the rest of the time, so
# get_active_gemini_tools()/get_active_tool_schemas() below trim the list
# back down whenever the IDE isn't open. `agent_mode_on` itself always
# stays available so the model can turn it on in the first place.
_AGENT_MODE_ONLY_TOOLS = {
    "agent_mode_off",
    "ide_open_folder",
    "ide_create_file",
    "ide_write_file",
    "ide_edit_file",
    "ide_create_folder",
    "ide_read_file",
    "ide_list_folder",
    "ide_workspace_tree",
    "ide_exists",
    "ide_rename",
    "ide_copy",
    "ide_move",
    "ide_search_workspace",
    "ide_analyze_file_for_deletion",
    "ide_delete_file",
    "ide_analyze_folder_for_deletion",
    "ide_delete_folder",
    "ide_run_file",
    "ide_run_project",
    "ide_build_project",
    "ide_stop_task",
    "ide_get_terminal_output",
    "ide_run_terminal_command",
    "ide_clone_repository",
    "ide_set_theme",
    "ide_show_sidebar",
    "ide_toggle_view",
    "ide_open_in_browser",
    "ide_clear_terminal",
    "ide_list_tasks",
    "ide_run_task",
    "ide_zoom",
    "ide_set_opacity",
    "ide_toggle_always_on_top",
    "ide_toggle_maximize",
    "ide_undo",
    "ide_redo",
    "ide_editor_action",
    "ide_goto_line",
    "ide_find_replace",
    "ide_open_file",
    "ide_switch_tab",
    "ide_get_active_tab_content",
    "ide_save_file",
    "ide_save_all",
    "ide_list_open_tabs",
    "ide_get_backend_skill",
    "ide_get_storage_skill",
    "ide_progress_update",
    "ide_report_build_status",
    "ide_close_tab",
    "ide_reveal_in_file_manager",
    "ide_open_in_integrated_terminal",
    "ide_copy_path",
    "ide_git_init",
    "ide_git_status",
    "ide_git_add",
    "ide_git_commit",
    "ide_git_push",
    "ide_git_pull",
    "ide_git_branch",
    "ide_git_checkout",
    "ide_run_act_script",
    "ide_workspace_task",
    "ide_run_dev_task",
    "ide_get_dev_skill",
    "ide_generate_image",
}


# Settings -> Permissions: a tool whose permission the user switched off
# is never even offered to a model (and call_tool() refuses it anyway).
import permissions as _permissions  # noqa: E402


def _permitted_functions(funcs):
    return [f for f in funcs if _permissions.tool_allowed(f.__name__)]


def _permitted_schemas(schemas):
    return [s for s in schemas if _permissions.tool_allowed(s["function"]["name"])]


def get_active_gemini_tools():
    """GEMINI_TOOLS, trimmed to exclude the ide_*/agent_mode_off tools
    unless Agent Mode is currently on, and anything the user's
    Permissions switched off."""
    if is_agent_mode_on():
        return _permitted_functions(GEMINI_TOOLS)
    return _permitted_functions(
        [f for f in GEMINI_TOOLS if f.__name__ not in _AGENT_MODE_ONLY_TOOLS])


def get_active_tool_schemas():
    """TOOL_SCHEMAS, trimmed the same way -- the tool set the harness
    (harness/registry.py) offers every model."""
    if is_agent_mode_on():
        return _permitted_schemas(TOOL_SCHEMAS)
    return _permitted_schemas(
        [s for s in TOOL_SCHEMAS if s["function"]["name"] not in _AGENT_MODE_ONLY_TOOLS])


# Just the ide_* tools -- code writing/editing/running/git/layout work
# scoped to the currently open workspace. Deliberately excludes
# agent_mode_off (closing the IDE out from under the very chat panel
# that's running inside it would be self-destructive) and every
# non-ide_* tool (open_app/close_app/minimize_app/restore_app/
# maximize_app/list_open_apps, web_search, memory, calendar, clock,
# agent_mode_on, etc.) -- see IDE_CHAT_TOOL_NAMES below for exactly what
# that leaves in.
IDE_CHAT_TOOL_NAMES = frozenset(
    name for name in _AGENT_MODE_ONLY_TOOLS if name.startswith("ide_")
)


def get_ide_chat_gemini_tools():
    """GEMINI_TOOLS, trimmed down to just IDE_CHAT_TOOL_NAMES -- used only
    for AI calls that came in through the IDE's own embedded "Friday AI
    Chat" panel (see agent_overlay._ide_chat_ask), which is a standing
    requirement: that panel is strictly for coding tasks (writing,
    editing, and running code in the open workspace), never for
    general app/window control or anything else Friday can otherwise do
    from its normal floating circle. Not gated on is_agent_mode_on() the
    way get_active_gemini_tools() is -- the embedded panel only exists
    at all while Agent Mode (and so the IDE) is already on, by
    construction."""
    return [_ide_chat_narrated(f) for f in _permitted_functions(
        [f for f in GEMINI_TOOLS if f.__name__ in IDE_CHAT_TOOL_NAMES])]


_IDE_CHAT_WRAPPERS = {}


def _ide_chat_narrated(func):
    """Gemini's automatic function calling invokes the Python function it
    was handed directly, which would skip call_tool() -- and with it the
    IDE chat's live progress messages, the work log the closing summary
    is built from, and the scope/permission backstops. This wrapper keeps
    the original name, docstring and signature (so the SDK builds the very
    same declaration) and routes the call through call_tool(ide_scoped=True)."""
    name = func.__name__
    wrapper = _IDE_CHAT_WRAPPERS.get(name)
    if wrapper is None or wrapper.__wrapped__ is not func:
        @functools.wraps(func)
        def wrapper(**kwargs):
            return call_tool(name, kwargs, ide_scoped=True)
        _IDE_CHAT_WRAPPERS[name] = wrapper
    return wrapper


def get_ide_chat_tool_schemas():
    """TOOL_SCHEMAS equivalent of get_ide_chat_gemini_tools(), for the
    harness's IDE-chat runs."""
    return _permitted_schemas(
        [s for s in TOOL_SCHEMAS if s["function"]["name"] in IDE_CHAT_TOOL_NAMES])


def call_tool(name, arguments, ide_scoped=False):
    """Dispatches a (name, arguments) tool call from the harness
    (harness/registry.run_tool) to the matching local function above. `arguments`
    may be a JSON string (as providers send it) or an already-parsed dict.
    Always returns a string, even on error, so it can be fed straight
    back to the model as a tool result message.

    `ide_scoped=True` is a defense-in-depth backstop for the IDE's
    embedded chat panel restriction described in
    get_ide_chat_gemini_tools() above: models are only ever handed
    IDE_CHAT_TOOL_NAMES' schemas for that panel's calls, so a model
    playing by the rules can't even see a non-ide_* tool to request one
    -- but a model can still hallucinate a tool name that was never
    offered, so this is checked again right here, at the one place every
    actual call is dispatched from, rather than trusting the schema list
    alone.
    """
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments) if arguments.strip() else {}
        except Exception:  # noqa: BLE001
            arguments = {}
    elif arguments is None:
        arguments = {}

    if ide_scoped and name not in IDE_CHAT_TOOL_NAMES:
        return (
            f"Error: '{name}' isn't available from the IDE's embedded chat "
            "panel. That panel is scoped strictly to coding tasks -- "
            "writing, editing, and running code in the open workspace -- "
            "not app or window control (opening/closing/minimizing panels, "
            "etc.). Ask Friday directly (the floating circle) for anything "
            "outside of that."
        )

    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return f"Error: unknown tool '{name}'."

    # Settings -> Permissions backstop (the schema lists already leave
    # switched-off tools out; a model can still name one it remembers).
    if not _permissions.tool_allowed(name):
        return _permissions.denied_message(name)
    # Settings -> Permissions is the user's alone: no tool may touch its files.
    if _permissions.touches_protected(arguments):
        return _permissions.PROTECTED_MESSAGE
    try:
        _permissions.record_use(name)       # "Used 3 times - 2 min ago" in Settings
    except Exception:  # noqa: BLE001
        pass

    # Live progress in the IDE chat panel: only turns that came from that
    # panel (ide_scoped=True) narrate -- the floating circle's own
    # voice/typed turns have their own surface and stay quiet here.
    if ide_scoped and name == "ide_progress_update":
        message = str(arguments.get("message") or "").strip()
        if not message:
            return "Error: message is empty -- nothing was shown."
        report_ide_task_step("thought", message[:1200], "done")
        return "Shown to the user in the IDE chat. Carry on with the work."
    kind = _step_kind_for_tool(name)
    step_id = None
    existed = None
    if ide_scoped and kind != "silent":
        global _ide_step_seq
        _ide_step_seq += 1
        step_id = f"{name}#{_ide_step_seq}"
        if name == "ide_write_file":
            try:
                existed = bool(_ide_app.fs.exists(str(arguments.get("path") or "")))
            except Exception:  # noqa: BLE001
                existed = None
        report_ide_task_step(
            kind, _step_label_for_tool(name, arguments, "in_progress"),
            "in_progress", "", step_id)

    try:
        result = str(func(**arguments))
    except TypeError as exc:
        result = f"Error calling {name}: invalid arguments ({exc})"
    except Exception as exc:  # noqa: BLE001
        result = f"Error calling {name}: {exc}"

    if step_id is not None:
        status, detail = _step_finish_from_result(name, result, arguments)
        _record_ide_action(name, arguments, status, detail, existed)
        report_ide_task_step(
            kind, _step_label_for_tool(name, arguments, status),
            status, detail, step_id)
    return result
