"""The IDE Act Script: how Friday does focused, hands-on engineering in
the open workspace, one action at a time.

Four kinds of task (Friday picks one, and the effort level, himself):

    Build or change     write/edit files in the workspace    Guided
    Find out / explain  read-only evidence, then explain     Quick
    Run, test, verify   terminal work, nothing written       Guided
    Commit or push      git add/commit; push needs an OK     Guided

This COMPLEMENTS the big pipelines, it doesn't replace them: a dependent
multi-step build still routes to Sequential Rotation and a concrete
failure still routes to the debugging worker (act_script.run_debug).
The IdeScript governs the focused, interactive middle ground -- where
the value is in governing the loop in code, like the Browser script
does:

* read-only kinds can't write: INVESTIGATE and OPERATE have no write
  actions in their vocabulary at all;
* ask-first before overwriting an existing non-empty file, before any
  destructive shell command (rm -rf, del /s, format, force pushes,
  DROP TABLE...), and before `git push` (it publishes the work);
* anchored edits are mechanical: an anchor must match the file's real
  current content EXACTLY ONCE, or nothing is written;
* "done" needs evidence from the run's own log: files actually written,
  commands that actually ran, commits that actually happened.

Runs on the shared engine (act_scripts/engine.py): Understand -> Plan ->
Act -> Check -> Recover -> Ask first -> Report, one short model call per
action, 30 steps before asking to continue.
"""
from __future__ import annotations

import os
import re

from . import engine
from .engine import Action, Outcome, GUIDED, QUICK

BUILD, INVESTIGATE, OPERATE, SHIP = ("build", "investigate",
                                     "operate", "ship")

KINDS = {
    BUILD: {"label": "Build or change", "level": GUIDED},
    INVESTIGATE: {"label": "Find out or explain", "level": QUICK},
    OPERATE: {"label": "Run, test or verify", "level": GUIDED},
    SHIP: {"label": "Commit or push", "level": GUIDED},
}

_WRITING_KINDS = (BUILD, SHIP)

_ACTIONS = {
    BUILD: ("read_file", "list_folder", "search_workspace", "run_command",
            "create_folder", "write_file", "edit_file", "generate_image",
            "done", "ask", "stuck"),
    INVESTIGATE: ("read_file", "list_folder", "search_workspace",
                  "run_command", "done", "ask", "stuck"),
    OPERATE: ("read_file", "list_folder", "run_command",
              "done", "ask", "stuck"),
    SHIP: ("read_file", "run_command", "done", "ask", "stuck"),
}

_ALIASES = {
    "read": "read_file", "list": "list_folder", "ls": "list_folder",
    "search": "search_workspace", "mkdir": "create_folder",
    "folder": "create_folder", "ide_create_folder": "create_folder",
    "write": "write_file",
    "create": "write_file", "edit": "edit_file", "patch": "edit_file",
    "image": "generate_image", "ide_generate_image": "generate_image",
    "run": "run_command", "terminal": "run_command", "exec": "run_command",
    "finish": "done", "complete": "done",
}

# Commands that change or destroy things, or leave the machine: ask first.
# rm WITH FLAGS (-r/-f and friends), del /s, rd /s, PowerShell's
# Remove-Item -Recurse/-Force, format/mkfs/dd, forced or history-rewriting
# git, DROP/TRUNCATE, shutdown/reboot, force-kills. A plain
# "rm some_file.txt" is ordinary work and stays allowed.
_DESTRUCTIVE_RE = re.compile(
    r"\b(rm\s+(?:-{1,2}[\w-]+\s+)+|rm\s+-[a-z]*r|del\s+/[sq]|rd\s+/s|"
    r"remove-item\b[^&;|]*(?:-recurse|-force)|format\s+:|"
    r"mkfs|dd\s+if=|diskpart|git\s+push\s+.*--force|git\s+reset\s+--hard|"
    r"git\s+clean\s+-[a-z]*[fd]|drop\s+(table|database)|truncate\s+table|"
    r"shutdown|reboot|taskkill\s+/f|kill\s+-9)\b", re.I)
_PUSH_RE = re.compile(r"\bgit\s+push\b", re.I)
_FORCE_RE = re.compile(r"--force|--hard|-D\b|drop\s+(table|database)|"
                       r"truncate\s+table", re.I)
_FRAMEWORK_INSTALL_RE = re.compile(
    r"\b(npm\s+(?:install|i|ci|add)\b|yarn\s+(?:install|add)\b|"
    r"pnpm\s+(?:install|i|add)\b|bun\s+(?:install|add)\b|"
    r"npx\s+(?:--yes\s+|-y\s+)?create-\S+|"
    r"pip3?\s+install\b|python3?\s+-m\s+pip\s+install\b|"
    r"poetry\s+(?:install|add)\b|uv\s+(?:pip\s+install|add)\b|"
    r"cargo\s+(?:install|add)\b|go\s+(?:install|get)\b|"
    r"composer\s+(?:install|require)\b|bundle\s+install\b|"
    r"playwright\s+install\b)",
    re.I,
)

_STOP_WORDS = ("pressed Stop",)

# The Act step's JSON carries the FULL content of every file it writes.
# A multi-section page or design-system stylesheet is easily 12-20 KB; a
# small cap truncates the JSON mid-file ("the model's replies weren't
# usable JSON"). Give build steps a generous explicit budget.
ACT_MAX_TOKENS = 16384

_DIRECT_CONTINUATION_RE = re.compile(
    r"\b(write\s+the\s+(?:entire|full|rest|missing|empty|other|remaining)|"
    r"write\s+(?:all\s+)?(?:the\s+)?(?:css|js|javascript|styles|html|code)|"
    r"fill\s+(?:in\s+)?(?:the\s+)?(?:empty|missing|other)|"
    r"populate\s+(?:the\s+)?(?:empty|missing|other)|"
    r"complete\s+the\s+(?:build|portfolio|website|site|work|code|files)|"
    r"finish\s+(?:writing|the\s+(?:build|portfolio|website|site|work|code|files)))\b",
    re.I,
)


def _host_os_shell_rule() -> str:
    if os.name == "nt":
        return (
            "- HOST OS IS WINDOWS (cmd.exe / PowerShell). NEVER run Unix "
            "`find`, `grep`, `ls -la`, `cat`, `head`, `tail`, or `wc` in "
            "`run_command` (Windows `find.exe` is NOT GNU find and fails with "
            "'FIND: Parameter format not correct'). Prefer `list_folder`, "
            "`search_workspace`, and `read_file`, or cross-platform "
            "`python -c \"...\"` / PowerShell `Get-ChildItem`."
        )
    return (
        "- Prefer `list_folder`, `search_workspace`, and `read_file` for "
        "inspecting workspace files before reaching for shell commands."
    )


def _is_direct_continuation_directive(task: str) -> bool:
    return bool(_DIRECT_CONTINUATION_RE.search(str(task or "")))


# ---------------------------------------------------------------------------
# Small helpers (browser.py's idiom)
# ---------------------------------------------------------------------------
def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def _is_error(text):
    t = str(text or "")
    return t.startswith(("Error", "Couldn't", "Permission denied",
                         "Agent Mode"))


def _tools():
    import agent_tools
    return agent_tools


def _perm_title(tool):
    try:
        import permissions
        perm = permissions._BY_ID.get(permissions.permission_for_tool(tool) or "")
        if perm and perm.get("requires") and not permissions.get(perm["requires"]):
            perm = permissions._BY_ID.get(perm["requires"], perm)
        return perm["title"] if perm else tool
    except Exception:  # noqa: BLE001
        return tool


def _allowed(tool):
    try:
        import permissions
        return permissions.tool_allowed(tool)
    except Exception:  # noqa: BLE001
        return True


def _off(tool, what):
    title = _perm_title(tool)
    return (f"Stopped: \"{title}\" is turned off (or no workspace is open in "
            f"the IDE), so I can't {what}. Tell the user, and point them at "
            "Settings → Permissions / the IDE's Agent Mode switch.")


def _short(text, n=140):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:n]


def _tool_outcome(text):
    text = str(text or "")
    return Outcome(not _is_error(text), text)


def _guess_kind(task):
    t = _norm(task)
    if any(w in t for w in ("commit", "push", "branch", "merge", "pr ")):
        return SHIP
    if any(w in t for w in ("run", "test", "verify", "execute", "start")):
        return OPERATE
    if any(w in t for w in ("why", "how does", "explain", "find", "where",
                            "investigate", "what is")) and \
            not any(w in t for w in ("add", "create", "write", "build", "fix",
                                     "change", "make")):
        return INVESTIGATE
    return BUILD


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
UNDERSTAND_SYSTEM = """You are the Understand step of Friday's IDE Act \
Script. Read the user's workspace task and reply with ONLY a JSON object:
{"kind": "build" | "investigate" | "operate" | "ship",
 "level": "quick" | "guided" | "deep",
 "level_reason": "a few words",
 "done_when": "the concrete evidence that shows it's done (a file exists with X, a command exits cleanly, a commit is visible in git status)",
 "target_files": ["relative/path.ext"],
 "question": "ONE essential question when the task truly can't start without it, else empty"}

Kinds:
- build: create or change files -- a small feature, a script, a module, a \
focused change (a big dependent multi-step build belongs to Sequential \
Rotation, not here). When the workspace already has relevant files (an \
earlier version of the page, an assets/ kit, brand material), name them \
in target_files too: the build READS them first and improves/replaces \
them deliberately -- it never pretends they don't exist.
- investigate: find out or explain -- why something fails, how code is \
wired, where something lives. READ-ONLY: nothing is written.
- operate: run, test or verify -- execute commands, run the tests, start \
the app. Nothing is written by this task.
- ship: git add/commit (push only with the user's explicit OK).

Levels: quick = a handful of steps; guided = a few steps, checked one by \
one; deep = many steps or high stakes. Usual picks: build guided, \
investigate quick, operate guided, ship guided.
Ask a question ONLY when something truly blocking is missing and cannot be \
inferred from the workspace files shown below. Leave "question" empty ("") \
whenever the user gave a direct coding instruction (e.g. "write the css and \
js", "fill the empty files", "fix styles.css") or the workspace already \
contains the project structure/reference files."""

PLAN_SYSTEM = """You are the Plan step of Friday's IDE Act Script. Write the \
plan for this workspace task as ONLY JSON: {"steps": [{"do": "one action in \
plain words", "expect": "what the workspace shows after it"}]}. At most 8 \
steps, one action each, in order. Include a last step that verifies the \
result (run the file, run the tests, git status)."""

DECIDE_SYSTEM = """You are the Act step of Friday's IDE Act Script, working \
in the folder open in Friday's IDE, one action at a time while the user \
watches. Reply with ONLY a JSON object:
{"last_step_ok": true | false | null,
 "plan_step": <number of the plan step this action belongs to, or 0>,
 "why": "what you're doing, in a few plain words (shown to the user)",
 "action": "<action>", "args": {...},
 "expect": "what the workspace should show afterwards",
 "ask_first": "why this needs the user's OK first, or empty"}

Actions:
- read_file {"path"}            (relative to the workspace root)
- list_folder {"path"}          ("" or "." for the root)
- search_workspace {"query"}
- write_file {"path", "content"}   (full file content)
- edit_file {"path", "anchor", "replacement"}  (anchor = lines copied \
EXACTLY from the file's current content; replaced once)
- generate_image {"prompt", "path", "aspect"}  (custom AI image via \
Settings -> Image models saved at `path`, e.g. "assets/hero.png", \
aspect "16:9"|"4:3"|"1:1"|"3:4"|"9:16")
- run_command {"command"}       (in the IDE's integrated terminal, visibly)
- done {"summary", "evidence", "files_changed": [...]}  -- evidence = the \
command that ran and its outcome, or the files written
- ask {"question"}   (only when you can't go on without the user)
- stuck {"reason"}

Rules:
- ONE action per reply.
- KIND-VOCABULARY-RULE
- OS-SHELL-RULE
- Prefer edit_file over write_file for existing non-empty files; anchors must \
match the file's current content EXACTLY ONCE. For 0-byte empty skeleton \
files, use write_file directly (leave ask_first empty "").
- Never invent file contents you haven't read: read before you write. \
When the workspace already holds relevant files (earlier version, \
assets/, brand material), read them FIRST and build on them -- they \
are the reference, not an obstacle.
- ONE file per write_file action, with its full content. Keep any single \
write_file payload focused and clean (if a file needs >12 KB, write a \
complete working core in write_file first and append extra sections with \
edit_file so your JSON reply is never truncated).
- Set "ask_first" ONLY when overwriting an existing NON-EMPTY file from a \
prior turn, deleting/destroying data, force-pushing, or publishing (git push).
- If the last step failed, recover: read the real file, fix the anchor, \
try a different command. If there's truly no way forward, use stuck."""

REPORT_SYSTEM = """You are the Report step of Friday's IDE Act Script. Write \
a short, direct summary of what was done in the open workspace: what \
changed and why, what ran and how it went, what the user should check \
next. Use ONLY the step log below -- no invention. Keep it tight."""

REVIEW_SYSTEM = """You are the Review step of Friday's IDE Act Script -- a \
different model checking another model's work before the user sees it. \
Reply with ONLY JSON: {{"verdict": "ok" | "fix", "problems": ["..."], \
"revised_report": "the corrected report when verdict is fix, else empty"}}. \
Check the report against the step log: no claim the log doesn't support, \
nothing important left out. Only use revised_report if the report is \
wrong."""


# ---------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------
class IdeScript(engine.ActScript):
    panel = "ide"
    tool_name = "ide_workspace_task"
    kinds = KINDS

    # -- gates --------------------------------------------------------------
    def blocked(self, run):
        if not run.kind:
            if not _allowed("ide_read_file"):
                return _off("ide_read_file", "work in the IDE's workspace")
            return ""
        if run.kind in _WRITING_KINDS and not _allowed("ide_write_file"):
            return _off("ide_write_file", "create or change files")
        if not _allowed("ide_read_file"):
            return _off("ide_read_file", "read the workspace")
        return ""

    # -- Understand ------------------------------------------------------------
    def understand(self, run):
        ws_context = ""
        has_existing_files = False
        try:
            listing = _tools().ide_list_folder(".")
            if listing and not _is_error(listing) and listing.strip():
                has_existing_files = True
                ws_context = f"\nWorkspace root right now:\n{listing[:1000]}"
            app = getattr(_tools(), "_ide_app", None)
            root_dir = getattr(app, "root_dir", "") if app is not None else ""
            if root_dir and os.path.isdir(root_dir):
                import ide_build_notes
                ub = ide_build_notes.inspect_unfinished_build(root_dir)
                if ub.get("empty_files"):
                    ws_context += (
                        "\nExisting 0-byte empty skeleton files waiting for code: "
                        + ", ".join(ub["empty_files"][:12])
                    )
        except Exception:  # noqa: BLE001
            pass

        data, res = engine.ask_json(
            run, "Understand", "understand", UNDERSTAND_SYSTEM,
            f"Task: {run.task}{ws_context}",
        )
        if data is None and not res.ok:
            return f"Couldn't start the workspace task: {res.error}"
        data = data or {}
        kind = str(data.get("kind") or "").strip().lower()
        run.kind = kind if kind in KINDS else _guess_kind(run.task)
        level = str(data.get("level") or "").strip().lower()
        run.level = level if level in engine.LEVELS else KINDS[run.kind]["level"]
        run.level_reason = str(data.get("level_reason") or "")[:120]
        run.done_when = str(data.get("done_when") or "")[:240]
        run.info["target_files"] = [str(p) for p in
                                    (data.get("target_files") or []) if p][:4]
        if run.kind == BUILD and not has_existing_files:
            ensure_ws = getattr(_tools(), "ensure_build_workspace", None)
            if callable(ensure_ws):
                ws_dir = ensure_ws(run.task)
                if ws_dir:
                    run.info["workspace_folder"] = ws_dir
        question = str(data.get("question") or "").strip()
        if has_existing_files and _is_direct_continuation_directive(run.task):
            question = ""
        run.question = question if question.lower() not in ("", "none", "null") else ""
        return ""

    # -- Plan -------------------------------------------------------------------
    def plan(self, run):
        user = (f"Task: {run.task}\nKind: {KINDS[run.kind]['label']}\n"
                f"Effort: {engine.LEVEL_LABELS[run.level]}\n"
                f"Done when: {run.done_when or 'the task is finished'}\n")
        if run.info.get("target_files"):
            user += ("Likely involved: "
                     + ", ".join(run.info["target_files"]) + "\n")
        data, _res = engine.ask_json(run, "Plan", "planning", PLAN_SYSTEM, user)
        steps = []
        for s in (data or {}).get("steps") or []:
            if isinstance(s, dict) and s.get("do"):
                steps.append({"do": str(s["do"])[:160],
                              "expect": str(s.get("expect") or "")[:160]})
            elif isinstance(s, str) and s.strip():
                steps.append({"do": s.strip()[:160], "expect": ""})
        return steps

    # -- Observe ------------------------------------------------------------------
    def observe(self, run):
        state = {}
        try:
            listing = _tools().ide_list_folder(".")
            if not _is_error(listing):
                state["root"] = listing[:1500]
        except Exception as exc:  # noqa: BLE001
            state["root_error"] = str(exc)[:160]
        targets = {}
        for p in run.info.get("target_files", []):
            content = self._read(p)
            targets[p] = ("missing" if content.startswith("Error reading")
                          else f"{len(content.splitlines())} lines")
        if targets:
            state["target_files"] = targets
        return state

    # -- Decide --------------------------------------------------------------------
    def _rescue_action_from_raw(self, run, raw_text: str, hint_file: str = ""):
        """If a coding model answered with a markdown code fence or a
        truncated write_file JSON object instead of strict JSON, rescue a
        clean `write_file` action rather than crashing the build."""
        vocab = (self._vocab(run) if hasattr(self, "_vocab")
                 else _ACTIONS.get(run.kind, ()))
        if not raw_text or "write_file" not in vocab:
            return None
        try:
            import act_script
            rescued = act_script._rescue_file_blocks(raw_text, file_hint=hint_file)
            if rescued:
                path, body = rescued[0]
                return Action(
                    "write_file",
                    args={"path": path, "content": body},
                    why=f"Writing {path}",
                    expect=f"{path} written with working code",
                )
        except Exception:  # noqa: BLE001
            pass
        return None

    def decide(self, run, state):
        system = DECIDE_SYSTEM.replace(
            "KIND-VOCABULARY-RULE",
            ("This is a %s task. You may use only: %s."
             % (KINDS[run.kind]["label"], ", ".join(_ACTIONS[run.kind]))))
        system = system.replace("OS-SHELL-RULE", _host_os_shell_rule())
        user = self._decide_prompt(run, state)
        budget = ACT_MAX_TOKENS if run.kind == BUILD else None
        for _attempt in range(2):
            data, res = engine.ask_json(run, "Act", "coding", system, user,
                                        max_tokens=budget)
            if data is None:
                if res.ok and run.kind == BUILD:
                    rescued = self._rescue_action_from_raw(
                        run, str(run.info.get("_last_raw_reply") or res.text or "")
                    )
                    if rescued is not None:
                        return rescued
                    # One compact-write recovery attempt before giving up
                    compact_user = (
                        user
                        + "\n\nRECOVERY: Your previous reply exceeded the JSON output "
                        "limit or contained unescaped characters inside `content`. "
                        "Write ONLY ONE file right now, keep `content` concise and "
                        "modular (under 8,500 chars; you can add extra sections via "
                        "`edit_file` next), and return strictly valid JSON."
                    )
                    data2, res2 = engine.ask_json(
                        run, "Act", "coding", system, compact_user, max_tokens=budget
                    )
                    if isinstance(data2, dict):
                        data, res = data2, res2
                    elif res2.ok:
                        rescued2 = self._rescue_action_from_raw(
                            run, str(run.info.get("_last_raw_reply") or res2.text or "")
                        )
                        if rescued2 is not None:
                            return rescued2
                if data is None:
                    run.info["_decide_error"] = (res.error if not res.ok else
                                                 "the model's replies weren't usable JSON")
                    return None
            kind = str(data.get("action") or "").strip().lower()
            kind = _ALIASES.get(kind, kind)
            if kind in _ACTIONS[run.kind]:
                return self._action(kind, data)
            user += (f"\n\n'{kind}' isn't available for a "
                     f"{KINDS[run.kind]['label']} task. Choose one of: "
                     f"{', '.join(_ACTIONS[run.kind])}.")
        run.info["_decide_error"] = "the model kept choosing actions that don't exist"
        return None

    def _action(self, kind, data):
        args = data.get("args") if isinstance(data.get("args"), dict) else {}
        return Action(kind, args=dict(args or {}),
                      expect=str(data.get("expect") or "")[:200],
                      why=str(data.get("why") or "")[:120],
                      ask_first=str(data.get("ask_first") or "")[:120],
                      plan_step=int(data.get("plan_step") or 0) or 0,
                      last_ok=data.get("last_step_ok"))

    def _decide_prompt(self, run, state):
        lines = [f"Task: {run.task}",
                 f"Kind: {KINDS[run.kind]['label']}",
                 f"Effort: {engine.LEVEL_LABELS[run.level]}",
                 f"Done when: {run.done_when or 'the task is finished'}"]
        if run.plan:
            lines.append("Plan:")
            lines += [f"  {i}. {s['do']}"
                      + (f" -> expect: {s['expect']}" if s.get("expect") else "")
                      for i, s in enumerate(run.plan, 1)]
        if state.get("root"):
            lines.append("Workspace root:\n  "
                         + state["root"].replace("\n", "\n  ")[:1200])
        if state.get("target_files"):
            lines.append("Target files right now:")
            lines += [f"  {p}: {how}" for p, how in state["target_files"].items()]
        cached = self._format_file_cache(run)
        if cached:
            lines.append(cached)
        if run.notes:
            lines.append("Notes (follow these):")
            lines += [f"  - {n}" for n in run.notes[-6:]]
        if run.log:
            lines.append("Steps so far:")
            for e in run.log[-10:]:
                mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
                lines.append(f"  {e['n']}. {e['action']} -> {e['result'][:220]} [{mark}]")
            last = run.log[-1]
            if last.get("expect"):
                lines.append(f"Previous step expected: {last['expect']} "
                             f"-- judge from the last result whether it happened.")
        if run.failures:
            lines.append(f"The last step failed: recovery try {run.failures} "
                         f"of {engine.MAX_RETRIES}. Read the real state and "
                         "try a different approach.")
        lines.append(f"Steps left before Friday must ask to continue: "
                     f"{max(0, run.step_budget - run.steps_used)}")
        return "\n".join(lines)

    # -- Ask first --------------------------------------------------------------------
    @staticmethod
    def _norm_rel_path(path):
        p = str(path or "").strip().replace("\\", "/")
        while p.startswith("./"):
            p = p[2:]
        return p.lstrip("/")

    def ask_first_reason(self, run, action, state):
        kind = action.kind
        if kind == "write_file":
            path = str(action.args.get("path") or "")
            norm_path = self._norm_rel_path(path)
            if norm_path and norm_path in set(run.info.get("created_by_run") or ()):
                return ""   # created earlier in this same build run
            current = self._read(path)
            if not current.startswith("Error reading") and current.strip():
                return f"overwrite {path} ({len(current.splitlines())} existing lines)"
            return ""
        if kind == "run_command":
            command = str(action.args.get("command") or "")
            if _DESTRUCTIVE_RE.search(command):
                what = ("force-push or reset history" if _FORCE_RE.search(command)
                        else "delete or destroy files or data")
                return f"{what} (running {command[:80]!r})"
            if _PUSH_RE.search(command):
                return "push your work to the remote (it becomes public there)"
            if _FRAMEWORK_INSTALL_RE.search(command):
                why = str(action.why or action.expect or "needed for the build or verification to pass").strip()
                return f"install framework/packages ({command[:80]!r}) — Reason: {why[:120]}"
            flagged = str(action.ask_first or "").strip()
            if flagged.lower() not in ("", "none", "no", "false", "null", "-"):
                return f"run {command[:80]!r} ({flagged[:80]})"
            return ""
        if kind == "edit_file":
            return ""           # surgical and exactly-once anchored: no ask
        return ""

    def ask_first_question(self, run, action, reason, state):
        if action.kind == "write_file":
            return (f"I'm about to {reason} in the workspace. "
                    "OK to go ahead?")
        if "install framework/packages" in str(reason):
            why = str(action.why or action.expect or "so verification can run and pass").strip()
            cmd = str(action.args.get("command") or "").strip()
            return (f"I need to install a framework/package to verify or run this project.\n"
                    f"Command: `{cmd}`\n"
                    f"Reason: {why}\n"
                    f"May I install this framework and continue?")
        return (f"In the workspace I'm about to {reason}. "
                "OK to go ahead?")

    def _has_interactive_chat(self, run=None):
        if run is not None and run.info.get("force_modal"):
            return True
        try:
            app = getattr(_tools(), "_ide_app", None)
            return app is not None and getattr(app, "chat_panel", None) is not None
        except Exception:  # noqa: BLE001
            return False

    def build_modal(self, run, question, pending=None, reason=""):
        if not self._has_interactive_chat(run):
            return None
        try:
            import ide_build_notes
            modal_type = "framework_install" if "install framework/packages" in str(reason) else "pause"
            cmd = str(pending.args.get("command") or "") if pending and pending.kind == "run_command" else ""
            why = str(pending.why or reason or "") if pending else str(reason or "")
            return ide_build_notes.build_pause_modal(
                question,
                resume_id=run.id,
                tool_name=self.tool_name,
                reason=why,
                command=cmd,
                modal_type=modal_type,
            )
        except Exception:  # noqa: BLE001
            return None

    # -- Execute ------------------------------------------------------------------------
    def execute(self, run, action):
        gate = {
            "read_file": "ide_read_file",
            "list_folder": "ide_list_folder",
            "search_workspace": "ide_search_workspace",
            "create_folder": "ide_create_folder",
            "write_file": "ide_write_file",
            "edit_file": "ide_write_file",
            "generate_image": "ide_generate_image",
            "run_command": "ide_run_terminal_command",
        }.get(action.kind)
        if gate and not _allowed(gate):
            return Outcome(False, "switched off", stop=_off(gate, "do this step"))
        handler = getattr(self, f"_do_{action.kind}", None)
        if handler is None:
            return Outcome(False, f"unknown action {action.kind}")
        out = handler(run, action.args)
        if any(w in out.text for w in _STOP_WORDS):
            out.stop = "you pressed Stop on the task"
        return out

    def _read(self, path):
        try:
            return str(_tools().ide_read_file(str(path)))
        except Exception as exc:  # noqa: BLE001
            return f"Error reading '{path}': {exc}"

    @staticmethod
    def _extract_dom_outline(tail_text: str) -> str:
        """Extract all remaining HTML ids, classes, data-* attributes, and
        linked stylesheet/script paths from the uncached tail of a large file
        so the model never needs to re-read `index.html` just to match CSS
        selectors or JS hooks."""
        ids = list(dict.fromkeys(re.findall(r'\bid=["\']([^"\']+)["\']', tail_text)))
        classes: list[str] = []
        for raw_cls in re.findall(r'\bclass=["\']([^"\']+)["\']', tail_text):
            for tok in raw_cls.split():
                if tok not in classes:
                    classes.append(tok)
        data_attrs = list(
            dict.fromkeys(re.findall(r"\b(data-[a-zA-Z0-9_-]+)", tail_text))
        )
        refs = list(
            dict.fromkeys(
                re.findall(r'\b(?:href|src)=["\']([^"\'#]+)["\']', tail_text)
            )
        )
        parts = []
        if ids:
            parts.append("ids: " + ", ".join(ids[:40]))
        if classes:
            parts.append("classes: " + ", ".join(classes[:90]))
        if data_attrs:
            parts.append("data-attrs: " + ", ".join(data_attrs[:35]))
        if refs:
            parts.append("refs: " + ", ".join(refs[:25]))
        return " | ".join(parts)

    @staticmethod
    def _cache_file(run, path, content):
        norm = IdeScript._norm_rel_path(path)
        if not norm or content is None:
            return
        cache = dict(run.info.get("file_cache") or {})
        cache.pop(norm, None)
        limit = 5000 if norm.startswith(("skills/dev/", "skills/installed/")) else 12000
        text = str(content)
        if len(text) > limit:
            tail = text[limit:]
            outline = (
                IdeScript._extract_dom_outline(tail)
                if norm.lower().endswith((".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"))
                else ""
            )
            extra = (
                f"\n[All remaining DOM hooks in {norm} -- {outline}]"
                if outline
                else ""
            )
            text = (
                text[:limit]
                + f"\n... [+{len(tail)} chars on disk; DO NOT re-read {norm}]{extra}"
            )
        cache[norm] = text
        while len(cache) > 6:
            cache.pop(next(iter(cache)))
        run.info["file_cache"] = cache

    @staticmethod
    def _format_file_cache(run):
        cache = run.info.get("file_cache") or {}
        if not cache:
            return ""
        out = ["Files already in context (up to date -- DO NOT re-read these):"]
        for p, body in cache.items():
            out.append(f"  --- [{p}] ({len(body.splitlines())} lines) ---")
            out.append("  " + body.replace("\n", "\n  "))
        return "\n".join(out)

    def _do_read_file(self, run, a):
        path = str(a.get("path") or "")
        if not path:
            return Outcome(False, "no path given")
        text = self._read(path)
        out = _tool_outcome(text)
        if out.ok:
            self._cache_file(run, path, text)
        return out

    def _do_list_folder(self, run, a):
        path = str(a.get("path") or ".") or "."
        try:
            return _tool_outcome(_tools().ide_list_folder(path))
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"listing failed: {exc}")

    def _do_search_workspace(self, run, a):
        query = str(a.get("query") or "").strip()
        if not query:
            return Outcome(False, "no query given")
        try:
            return _tool_outcome(_tools().ide_search_workspace(query))
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"search failed: {exc}")

    def _do_create_folder(self, run, a):
        path = str(a.get("path") or "").strip()
        if not path:
            return Outcome(False, "no folder path given")
        try:
            text = _tools().ide_create_folder(path)
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"create_folder failed: {exc}")
        return _tool_outcome(text)

    def _record_frontend_audit(self, run, path: str, content: str, out: Outcome) -> Outcome:
        """Audit frontend file mutations via Friday's hard-coded `frontend_engine`
        and store per-file compliance state on `run.info`."""
        norm = self._norm_rel_path(path)
        if not norm:
            return out
        try:
            import frontend_engine
            if not frontend_engine.is_frontend_auditable_path(norm):
                return out
            fe_files = run.info.setdefault("frontend_files", {})
            fe_files[norm] = content
            rep = frontend_engine.audit_file(norm, content)
            fe_comp = run.info.setdefault("frontend_compliance", {})
            if rep.issues:
                fe_comp[norm] = [i.format_short() for i in rep.issues]
            else:
                fe_comp.pop(norm, None)
            if rep.errors and "[Frontend Engine Compliance" not in out.text:
                items = "; ".join(e.format_short() for e in rep.errors[:4])
                out.text = f"{out.text}\n[Frontend Engine Compliance — {len(rep.errors)} error(s): {items}]"
        except Exception:  # noqa: BLE001
            pass
        return out

    def _do_write_file(self, run, a):
        path = str(a.get("path") or "")
        content = str(a.get("content") or "")
        if not path:
            return Outcome(False, "no path given")
        try:
            text = _tools().ide_write_file(path, content)
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"write failed: {exc}")
        out = _tool_outcome(text)
        if not _is_error(text):
            run.info.setdefault("files_changed", []).append(path)
            norm = self._norm_rel_path(path)
            owned = run.info.setdefault("created_by_run", [])
            if norm and norm not in owned:
                # Newly created files -- and any file the user just approved
                # overwriting in this run -- belong to this run across phases.
                owned.append(norm)
            self._cache_file(run, path, content)
            out = self._record_frontend_audit(run, path, content, out)
        return out

    def _do_edit_file(self, run, a):
        path = str(a.get("path") or "")
        anchor = str(a.get("anchor") or "")
        replacement = str(a.get("replacement") or "")
        if not (path and anchor):
            return Outcome(False, "edit_file needs a path and an anchor")
        current = self._read(path)
        if current.startswith("Error reading"):
            return Outcome(False, current)
        hits = current.count(anchor)
        if hits == 0:
            return Outcome(False, f"anchor not found in {path}'s real current "
                                  "content -- read the file and copy the lines exactly")
        if hits > 1:
            return Outcome(False, f"anchor is ambiguous in {path} ({hits} matches) "
                                  "-- include more surrounding lines to make it unique")
        updated = current.replace(anchor, replacement, 1)
        try:
            text = _tools().ide_write_file(path, updated)
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"write failed: {exc}")
        out = _tool_outcome(f"Edited {path}: replaced the anchored lines. " + text)
        if not _is_error(text):
            run.info.setdefault("files_changed", []).append(path)
            self._cache_file(run, path, updated)
            out = self._record_frontend_audit(run, path, updated, out)
            try:
                import frontend_engine
                norm = self._norm_rel_path(path)
                if norm and frontend_engine.is_frontend_auditable_path(norm):
                    dg = frontend_engine.guard_file_edit(norm, current, updated)
                    if dg:
                        dropped = "; ".join(f"{w.contract_type}: {w.removed_line[:60]}" for w in dg[:3])
                        out.text = (
                            f"{out.text}\n[Frontend Diff Guard — warning: edit dropped "
                            f"{len(dg)} functional contract(s): {dropped}]"
                        )
            except Exception:  # noqa: BLE001
                pass
        return out

    def _do_generate_image(self, run, a):
        prompt = str(a.get("prompt") or "").strip()
        path = str(a.get("path") or "assets/generated.png").strip()
        aspect = str(a.get("aspect") or "16:9").strip()
        if not prompt:
            return Outcome(False, "generate_image needs a detailed visual prompt")
        try:
            text = str(_tools().ide_generate_image(prompt=prompt, path=path,
                                                   aspect=aspect))
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"image generation failed: {exc}")
        if not _is_error(text):
            run.info.setdefault("files_changed", []).append(path)
            norm = self._norm_rel_path(path)
            owned = run.info.setdefault("created_by_run", [])
            if norm and norm not in owned:
                owned.append(norm)
        return _tool_outcome(text)

    def _do_run_command(self, run, a):
        command = str(a.get("command") or "").strip()
        if not command:
            return Outcome(False, "no command given")
        try:
            text = str(_tools().ide_run_terminal_command(command))
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"command couldn't run: {exc}")
        if text.startswith("Agent Mode"):
            return Outcome(False, text, stop=text)
        run.info.setdefault("commands", []).append(
            {"command": command, "output": text[:600]})
        out = _tool_outcome(text)
        if _is_error(text):
            out.ok = False
        return out

    # -- Check ---------------------------------------------------------------------------
    def check(self, run, action, outcome, state):
        if not outcome.ok:
            return False, _short(outcome.text)
        bits = re.findall(r"[\"“']([^\"”']{3,80})[\"”']", str(action.expect or ""))
        if bits:
            hay = _norm(outcome.text) + " " + _norm(state.get("root", ""))
            missing = [b for b in bits if _norm(b) not in hay]
            if missing:
                return True, (f"not confirmed yet: expected {action.expect[:80]}")
        return True, ""

    def accept_done(self, run, action, state):
        evidence = str(action.args.get("evidence") or "").strip()
        changed = run.info.get("files_changed") or []
        commands = [c for c in (run.info.get("commands") or [])
                    if not _is_error(c["output"])]
        if run.kind == BUILD:
            if not changed and not commands:
                return False, ("nothing has been written or run yet -- build "
                               "something first, then declare done")
            if not changed:
                return False, ("no files were changed -- a build task ends with "
                               "a real change in the workspace")
        elif run.kind == INVESTIGATE:
            reads = [e for e in run.log if e["kind"] in
                     ("read_file", "search_workspace", "list_folder")
                     and e.get("ok")]
            if not reads and not commands:
                return False, ("no evidence gathered yet -- read the files or "
                               "run the checks first")
        elif run.kind == OPERATE:
            if not commands:
                return False, ("no command has run yet -- operate means "
                               "actually running something")
        elif run.kind == SHIP:
            ships = [e for e in run.log if e["kind"] == "run_command"
                     and e.get("ok")
                     and re.search(r"\bgit\s+(commit|status|push)\b",
                                   e["action"], re.I)]
            if not ships:
                return False, ("no git command has run yet -- ship means an "
                               "actual commit/status/push happened")
        if not evidence:
            return False, ("give evidence: the command that ran and its "
                           "outcome, or the files written")
        return True, ""

    # -- Report ------------------------------------------------------------------------
    def report(self, run, state):
        log_lines = []
        for e in run.log:
            mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
            log_lines.append(f"{e['n']}. {e['action']} -> {str(e['result'])[:300]} [{mark}]")
        changed = ", ".join(sorted(set(run.info.get("files_changed") or []))) or "(none)"
        commands = run.info.get("commands") or []
        user = (f"Task: {run.task}\nKind: {KINDS[run.kind]['label']}\n"
                f"Files changed: {changed}\nCommands run: "
                f"{len(commands)}\n\nStep log:\n" + "\n".join(log_lines))
        res = engine.ask_model(run, "Report", "writing", REPORT_SYSTEM, user)
        if not res.ok:
            body = (f"Here's what happened, from the step log:\n"
                    + "\n".join(log_lines[-8:]))
        else:
            run.info["_report_provider"] = res.provider
            body = res.text.strip()
        footer = [f"\nFiles changed: {changed}"]
        if run.status == "done" and run.kind == BUILD:
            footer.append(
                "Live preview: Ready — click the ▶ Run program button next to "
                "'Review changes' in the IDE chat box when you want to launch it."
            )
            try:
                import ide_build_notes
                ws_dir = run.info.get("workspace_folder") or getattr(
                    getattr(_tools(), "_ide_app", None), "root_dir", ""
                )
                ide_build_notes.set_last_task_context({
                    "workspace_dir": ws_dir or "",
                    "summary": run.task[:200],
                    "kind": run.kind,
                    "stack": run.info.get("stack") or "",
                })
            except Exception:  # noqa: BLE001
                pass
        for c in commands[-3:]:
            footer.append(f"Ran: {c['command']} -> "
                          + _norm(c["output"])[:160])
        if run.status != "done":
            # The report model writes prose; on a failed run its summary
            # can drift (a thin log invites invention). The raw step log
            # goes out verbatim so the user sees exactly what happened.
            footer.append("Step log (raw):")
            if log_lines:
                footer += [f"  {line}" for line in log_lines[-6:]]
            else:
                footer.append("  (no actions ran -- nothing was changed)")
        return body + "\n" + "\n".join(footer)

    def review(self, run, report_text):
        exclude = {run.info.get("_report_provider")} - {None}
        log_lines = []
        for e in run.log[-14:]:
            mark = "ok" if e.get("ok") else "FAILED"
            log_lines.append(f"{e['n']}. {e['action']} -> {str(e['result'])[:200]} [{mark}]")
        user = (f"Task: {run.task}\n\nReport:\n{report_text}\n\nStep log:\n"
                + "\n".join(log_lines))
        data, _res = engine.ask_json(run, "Review", "review",
                                     REVIEW_SYSTEM, user, exclude=exclude)
        if not data:
            return report_text, ""
        if str(data.get("verdict") or "").strip().lower() == "fix":
            revised = str(data.get("revised_report") or "").strip()
            if revised:
                return revised, "reviewed and corrected before delivery"
        return report_text, ""


SCRIPT = IdeScript()


def run(task="", effort="auto", resume_id="", answer=""):
    """Entry point used by agent_tools.ide_run_task."""
    return engine.run_task(SCRIPT, task=task, effort=effort,
                           resume_id=resume_id, answer=answer)
