"""The To-Do Act Script: how Friday does coherent, multi-change work on
the to-do list, one batch at a time.

Three kinds of task (Friday picks one, and the effort level, himself):

    Capture or plan     add tasks, subtasks, dates, lists    Quick
    Clean up / organize merge, rename, prioritize, complete  Guided
    Review or report    read the board, report, change nothing  Quick

The panel's six one-shot tools (add_task, complete_task, ...) stay: a
single "add milk" edit shouldn't pay for a loop. This script governs the
jobs that need the WHOLE board in view -- "clean up my list, merge the
duplicates, make the vague ones concrete" -- and it complements the big
pipelines (a dependent multi-step build still routes to Sequential
Rotation), like the IdeScript does.

What the code enforces, like the Browser and IDE scripts:

* the review kind can't mutate: REVIEW has no write actions in its
  vocabulary at all, and execute refuses them anyway;
* task identity is resolved through the store BEFORE anything changes:
  a which that matches no task fails with the real list shown, one that
  matches several fails with the candidates -- never a guess (this is
  the exactly-once anchor rule, to-do edition);
* deletes always ask first -- a task, a whole list (the question says
  how many tasks the cascade takes with it), or a big batch (more than
  _BATCH_ASK tasks touched at once);
* a board-wide cleanup must LOOK before it LEAPS: the first mutation
  has to come after a successful read_board (a task that names its
  exact targets may act directly -- every op is anchored by the
  resolver's 0/2+ refusals);
* "done" needs evidence from the run's own receipts: tasks actually
  added/updated/completed/deleted, checked against the real store.

Runs on the shared engine (act_scripts/engine.py): Understand -> Plan ->
Act -> Check -> Recover -> Ask first -> Report, one short model call per
action, 30 steps before asking to continue. The store is todo_data.py
directly -- the very one the To-do panel shows live.
"""
from __future__ import annotations

import re

from . import engine
from .engine import Action, Outcome, GUIDED, QUICK

CAPTURE, ORGANIZE, REVIEW = ("capture", "organize", "review")

KINDS = {
    CAPTURE: {"label": "Capture or plan", "level": QUICK},
    ORGANIZE: {"label": "Clean up or organize", "level": GUIDED},
    REVIEW: {"label": "Review or report", "level": QUICK},
}

_MUTATING_KINDS = (CAPTURE, ORGANIZE)
_BATCH_ASK = 8            # touching more tasks than this asks first

_ACTIONS = {
    CAPTURE: ("read_board", "add_tasks", "update_tasks", "complete_tasks",
              "manage_lists", "done", "ask", "stuck"),
    ORGANIZE: ("read_board", "add_tasks", "update_tasks", "complete_tasks",
               "delete_tasks", "manage_lists", "done", "ask", "stuck"),
    REVIEW: ("read_board", "done", "ask", "stuck"),
}

_ALIASES = {
    "board": "read_board", "read": "read_board", "show": "read_board",
    "add": "add_tasks", "create": "add_tasks",
    "update": "update_tasks", "edit": "update_tasks",
    "change": "update_tasks",
    "complete": "complete_tasks", "check_off": "complete_tasks",
    "delete": "delete_tasks", "remove": "delete_tasks",
    "lists": "manage_lists", "list_management": "manage_lists",
}

# Which permission covers each action (the panel tools' own ids -- the
# script obeys exactly what the panel's tools obey).
_TOOL_GATE = {
    "read_board": "list_tasks",
    "add_tasks": "add_task",
    "update_tasks": "update_task",
    "complete_tasks": "complete_task",
    "delete_tasks": "delete_task",
    "manage_lists": "manage_task_lists",
}

_STOP_WORDS = ("pressed Stop",)


# ---------------------------------------------------------------------------
# Small helpers (browser.py's idiom)
# ---------------------------------------------------------------------------
def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def _store():
    import todo_data
    return todo_data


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
    return (f"Stopped: \"{title}\" is turned off, so I can't {what}. Tell "
            "the user, and point them at Settings → Permissions.")


def _short(text, n=140):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:n]


def _guess_kind(task):
    t = _norm(task)
    if any(w in t for w in ("review", "report", "status", "summar",
                            "what do i", "how many", "what's on", "overview")):
        return REVIEW
    if any(w in t for w in ("clean", "tidy", "organize", "organise", "merge",
                            "duplicate", "prioriti", "split", "vague",
                            "sort out", "rearrange")):
        return ORGANIZE
    return CAPTURE


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
UNDERSTAND_SYSTEM = """You are the Understand step of Friday's To-Do Act \
Script. Read the user's task about their to-do list and reply with ONLY a \
JSON object:
{"kind": "capture" | "organize" | "review",
 "level": "quick" | "guided" | "deep",
 "level_reason": "a few words",
 "done_when": "the concrete evidence that shows it's done (the tasks exist, the list is tidy, the counts are reported)",
 "question": "ONE essential question when the task truly can't start without it, else empty"}

Kinds:
- capture: capture or plan -- add tasks (with due dates, priorities, \
subtasks, lists), plan a day or week. The list changes by growing.
- organize: clean up or organize -- merge duplicates, make vague tasks \
concrete, prioritize, complete or delete old ones, tidy lists.
- review: review or report -- look at the board and report. READ-ONLY: \
nothing changes.

Levels: quick = a handful of steps; guided = a few steps, checked one by \
one; deep = many steps or the whole list is involved. Usual picks: \
capture quick, organize guided, review quick.
Ask a question only when something essential is missing (which list, \
what date, what "clean up" should mean)."""

PLAN_SYSTEM = """You are the Plan step of Friday's To-Do Act Script. Write \
the plan for this to-do task as ONLY JSON: {"steps": [{"do": "one action in \
plain words", "expect": "what the board shows after it"}]}. At most 8 steps, \
one action each, in order. Start with a look at the board (read_board) when \
the work depends on what's already there, and make the last step the \
finished state itself."""

DECIDE_SYSTEM = """You are the Act step of Friday's To-Do Act Script, \
working on the user's to-do list, one action at a time while the user \
watches. Reply with ONLY a JSON object:
{"last_step_ok": true | false | null,
 "plan_step": <number of the plan step this action belongs to, or 0>,
 "why": "what you're doing, in a few plain words (shown to the user)",
 "action": "<action>", "args": {...},
 "expect": "what the board should show afterwards",
 "ask_first": "why this needs the user's OK first, or empty"}

Actions:
- read_board {}   (the sections, counts and ids of the whole board)
- add_tasks {"items": [{"text", "due"?, "list_name"?, "priority"?, \
"notes"?, "parent_which"?}]}   (due is free text, "tomorrow 5pm"; \
parent_which adds a subtask under an existing task)
- update_tasks {"items": [{"which", "text"?, "due"?, "list_name"?, \
"priority"?, "notes"?, "status"?}]}   (which = "#12" or the exact title)
- complete_tasks {"items": ["#12", "buy stamps"], "undo"?}
- delete_tasks {"items": ["#9", "old draft"]}   (ALWAYS asks the user \
first -- you never skip that)
- manage_lists {"action": "add" | "rename" | "delete", "name", \
"new_name"?}   (deleting a list takes its tasks with it: asks first)
- done {"summary", "evidence"}   -- evidence = what changed on the board, \
with the task ids from the step log
- ask {"question"}   (only when you can't go on without the user)
- stuck {"reason"}

Rules:
- ONE action per reply.
- KIND-VOCABULARY-RULE
- Resolve identity from the board first: act on "#12" or the EXACT title \
from read_board's output. If a title matches several tasks, use the id.
- Read before you change: when the work depends on what's on the board, \
call read_board first.
- Set "ask_first" when the action deletes anything or touches a lot of \
tasks at once (the script will ask the user anyway; say why).
- If the last step failed (no match, ambiguous match), re-read the board \
and use the exact id. If there's truly no way forward, use stuck."""

REPORT_SYSTEM = """You are the Report step of Friday's To-Do Act Script. \
Write a short, direct summary of what was done to the to-do list: what \
changed (tasks added/updated/completed/deleted, with ids), what the board \
looks like now, what the user should check next. Use ONLY the step log and \
receipts below -- no invention. Keep it tight."""

REVIEW_SYSTEM = """You are the Review step of Friday's To-Do Act Script -- \
a different model checking another model's work before the user sees it. \
Reply with ONLY JSON: {{"verdict": "ok" | "fix", "problems": ["..."], \
"revised_report": "the corrected report when verdict is fix, else empty"}}. \
Check the report against the step log and the receipts: no claim the log \
doesn't support, nothing important left out. Only use revised_report if \
the report is wrong."""


# ---------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------
class TodoScript(engine.ActScript):
    panel = "todo"
    tool_name = "todo_run_task"
    kinds = KINDS

    # -- gates --------------------------------------------------------------
    def blocked(self, run):
        if not run.kind:
            if not _allowed("list_tasks"):
                return _off("list_tasks", "look at the to-do list")
            return ""
        if run.kind in _MUTATING_KINDS and not _allowed("add_task"):
            return _off("add_task", "change the to-do list")
        if not _allowed("list_tasks"):
            return _off("list_tasks", "look at the to-do list")
        return ""

    # -- Understand ------------------------------------------------------------
    def understand(self, run):
        data, res = engine.ask_json(run, "Understand", "understand",
                                    UNDERSTAND_SYSTEM, f"Task: {run.task}")
        if data is None and not res.ok:
            return f"Couldn't start the to-do task: {res.error}"
        data = data or {}
        kind = str(data.get("kind") or "").strip().lower()
        run.kind = kind if kind in KINDS else _guess_kind(run.task)
        level = str(data.get("level") or "").strip().lower()
        run.level = level if level in engine.LEVELS else KINDS[run.kind]["level"]
        run.level_reason = str(data.get("level_reason") or "")[:120]
        run.done_when = str(data.get("done_when") or "")[:240]
        question = str(data.get("question") or "").strip()
        run.question = question if question.lower() not in ("", "none", "null") else ""
        # A board-wide cleanup ("clean up my list", "merge the duplicates")
        # must survey before it reorganizes; a task that names its exact
        # targets ("delete the old draft") may act directly -- the
        # resolver's 0/2+ refusals already anchor every op in real state.
        run.info["board_wide"] = any(
            w in _norm(run.task) for w in
            ("clean", "tidy", "organize", "organise", "merge", "duplicate",
             "prioriti", "vague", "sort out", "rearrange", "sweep"))
        return ""

    # -- Plan -------------------------------------------------------------------
    def plan(self, run):
        user = (f"Task: {run.task}\nKind: {KINDS[run.kind]['label']}\n"
                f"Effort: {engine.LEVEL_LABELS[run.level]}\n"
                f"Done when: {run.done_when or 'the task is finished'}\n"
                f"Board right now:\n{self._board_text(compact=True)}")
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
            state["board"] = self._board_text(compact=True)
        except Exception as exc:  # noqa: BLE001
            state["board_error"] = str(exc)[:160]
        return state

    # -- Decide --------------------------------------------------------------------
    def decide(self, run, state):
        system = DECIDE_SYSTEM.replace(
            "KIND-VOCABULARY-RULE",
            ("This is a %s task. You may use only: %s."
             % (KINDS[run.kind]["label"], ", ".join(_ACTIONS[run.kind]))))
        user = self._decide_prompt(run, state)
        for _attempt in range(2):
            data, res = engine.ask_json(run, "Act", "planning", system, user)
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
        if state.get("board"):
            lines.append("Board right now:\n  "
                         + state["board"].replace("\n", "\n  ")[:1200])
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
                             "-- judge from the last result whether it happened.")
        if run.failures:
            lines.append(f"The last step failed: recovery try {run.failures} "
                         f"of {engine.MAX_RETRIES}. Read the real state and "
                         "try a different approach.")
        lines.append(f"Steps left before Friday must ask to continue: "
                     f"{max(0, run.step_budget - run.steps_used)}")
        return "\n".join(lines)

    # -- Ask first --------------------------------------------------------------------
    def ask_first_reason(self, run, action, state):
        kind = action.kind
        if kind == "delete_tasks":
            items = action.args.get("items") or []
            resolved = self._resolve_items(items)
            good = [t for t, _err in resolved if t is not None]
            names = ", ".join(f"#{t['id']} '{t['text'][:30]}'" for t in good[:6])
            more = f" and {len(good) - 6} more" if len(good) > 6 else ""
            return (f"delete {len(good)} task(s) permanently: {names}{more}")
        if kind == "manage_lists":
            if _norm(action.args.get("action")) == "delete":
                td = _store()
                found = td.find_list(str(action.args.get("name") or ""))
                if found is None:
                    return ""          # execute will fail with the real reason
                n = len([t for t in td.all_tasks() if t["list_id"] == found["id"]])
                return (f"delete the list '{found['name']}' and all {n} "
                        f"task(s) in it")
            return ""
        if kind in ("add_tasks", "update_tasks", "complete_tasks"):
            items = action.args.get("items") or []
            return (f"add {len(items)} tasks at once"
                    if kind == "add_tasks" and len(items) > _BATCH_ASK else
                    f"change {len(items)} tasks at once"
                    if len(items) > _BATCH_ASK else "")
        return ""

    def ask_first_question(self, run, action, reason, state):
        return (f"I'm about to {reason} in your to-do list. "
                "OK to go ahead?")

    # -- Execute ------------------------------------------------------------------------
    def execute(self, run, action):
        gate = _TOOL_GATE.get(action.kind)
        if gate and not _allowed(gate):
            return Outcome(False, "switched off", stop=_off(gate, "do this step"))
        if action.kind not in _ACTIONS.get(run.kind, ()) and \
                action.kind not in ("done", "ask", "stuck"):
            return Outcome(False, f"{action.kind} isn't allowed for a "
                                  f"{KINDS[run.kind]['label']} task")
        handler = getattr(self, f"_do_{action.kind}", None)
        if handler is None:
            return Outcome(False, f"unknown action {action.kind}")
        out = handler(run, action.args)
        if any(w in out.text for w in _STOP_WORDS):
            out.stop = "you pressed Stop on the task"
        return out

    # -- the store surface ------------------------------------------------------------
    def _resolve_one(self, which, status="all"):
        """which -> task dict, or (None, reason). Never guesses: 0 matches
        and 2+ matches both refuse, with the real candidates."""
        td = _store()
        which = str(which or "").strip()
        matches = td.find(which, status=status)
        if len(matches) == 1:
            return matches[0], ""
        tasks = td.all_tasks()
        pending = [t for t in tasks if t["status"] == "pending"][:8]
        menu = "; ".join(f"#{t['id']} '{t['text'][:30]}'" for t in pending) \
            or "(the list is empty)"
        if not matches:
            return None, (f"no task matches '{which[:60]}' -- the board has: "
                          f"{menu}")
        names = "; ".join(f"#{t['id']} '{t['text'][:30]}'" for t in matches[:6])
        return None, (f"'{which[:60]}' matches {len(matches)} tasks "
                      f"({names}) -- use the #id or the exact title")

    def _resolve_items(self, items):
        return [self._resolve_one(w) for w in items]

    def _receipt(self, run, op, detail, ids):
        run.info.setdefault("ops", []).append(
            {"op": op, "detail": detail[:200], "ids": list(ids)})

    def _board_text(self, compact=False):
        td = _store()
        now = None
        c = td.counts()
        lines = [f"{c['overdue']} overdue, {c['today']} due today, "
                 f"{c['planned']} planned, {c['all']} pending, "
                 f"{c['completed']} completed, {c['doing']} in progress"]
        for name, show in (("today", "active"), ("planned", "active")):
            for title, items in td.view(name, show=show):
                if not items:
                    continue
                lines.append(f"{title}:")
                for t in items[:12 if compact else 20]:
                    lines.append("  " + td.describe(t, with_list=False))
                    for sub in td.subtasks(t["id"]):
                        lines.append("    " + td.describe(sub, with_list=False))
        return "\n".join(lines)

    def _do_read_board(self, run, a):
        try:
            text = self._board_text()
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"couldn't read the board: {exc}")
        if "before" not in run.info:
            try:
                run.info["before"] = _store().counts()
            except Exception:  # noqa: BLE001
                pass
        return Outcome(True, text)

    def _do_add_tasks(self, run, a):
        td = _store()
        items = a.get("items") or []
        if not items:
            return Outcome(False, "no tasks to add")
        added, problems = [], []
        for item in items[:40]:
            if not isinstance(item, dict) or not str(item.get("text") or "").strip():
                problems.append("an item without text was skipped")
                continue
            try:
                parent_id, list_id = None, None
                list_name = str(item.get("list_name") or "").strip()
                if item.get("parent_which"):
                    parent, err = self._resolve_one(item["parent_which"],
                                                    status="all")
                    if parent is None:
                        problems.append(f"subtask under '{item['parent_which']}': {err}")
                        continue
                    parent_id = parent["id"]
                elif list_name:
                    # like the panel's add_task: a missing list is created
                    found = td.find_list(list_name)
                    if found is None:
                        bare = (list_name.split(":", 1)[1].strip()
                                if list_name.lower().startswith("list:")
                                else list_name)
                        found = td.find_list(bare)
                        if found is None:
                            if not bare:
                                problems.append("a list name was empty")
                                continue
                            found = td.add_list(bare[:1].upper() + bare[1:])
                            self._receipt(run, "list_added",
                                          f"'{found['name']}' (created for "
                                          "the new tasks)", [])
                    list_id = found["id"]
                task = td.add(str(item.get("text")),
                              list_id=list_id,
                              due=str(item.get("due") or ""),
                              priority=str(item.get("priority") or ""),
                              notes=str(item.get("notes") or ""),
                              parent_id=parent_id)
                added.append(task)
            except ValueError as exc:
                problems.append(f"couldn't add '{str(item.get('text'))[:40]}': {exc}")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"couldn't add '{str(item.get('text'))[:40]}': {exc}")
        if not added:
            return Outcome(False, "no task was added: " + "; ".join(problems[:4]))
        self._receipt(run, "added",
                      ", ".join(f"#{t['id']} '{t['text'][:30]}'" for t in added[:8]),
                      [t["id"] for t in added])
        msg = f"Added {len(added)} task(s): " + \
            ", ".join(f"#{t['id']} {td.describe(t, with_list=False)}" for t in added[:8])
        if problems:
            msg += " (" + "; ".join(problems[:3]) + ")"
        return Outcome(True, msg)

    def _do_update_tasks(self, run, a):
        td = _store()
        items = a.get("items") or []
        if not items:
            return Outcome(False, "no tasks to update")
        done, problems = [], []
        for item in items[:40]:
            if not isinstance(item, dict):
                continue
            task, err = self._resolve_one(item.get("which"))
            if task is None:
                problems.append(err)
                continue
            fields = {}
            if "text" in item and str(item.get("text") or "").strip():
                fields["text"] = str(item["text"])
            for key in ("due", "notes", "priority"):
                if key in item:
                    fields[key] = str(item.get(key) or "")
            if item.get("status"):
                fields["status"] = str(item["status"])
            if item.get("list_name"):
                fields["list_id"] = str(item["list_name"])
            if not fields:
                problems.append(f"#{task['id']}: nothing to change")
                continue
            try:
                updated = td.update(task["id"], **fields)
            except ValueError as exc:
                problems.append(f"#{task['id']}: {exc}")
                continue
            if updated is None:
                problems.append(f"#{task['id']} vanished mid-run")
                continue
            done.append(updated)
        if not done:
            return Outcome(False, "nothing was updated: "
                           + "; ".join(problems[:4]))
        self._receipt(run, "updated",
                      ", ".join(f"#{t['id']} '{t['text'][:30]}'" for t in done[:8]),
                      [t["id"] for t in done])
        msg = f"Updated {len(done)} task(s): " + \
            ", ".join(f"#{t['id']} {td.describe(t, with_list=False)}"
                      for t in done[:8])
        if problems:
            msg += " (" + "; ".join(problems[:3]) + ")"
        return Outcome(True, msg)

    def _do_complete_tasks(self, run, a):
        td = _store()
        items = a.get("items") or []
        undo = bool(a.get("undo"))
        if not items:
            return Outcome(False, "no tasks named")
        changed, problems = [], []
        for which in items[:40]:
            task, err = self._resolve_one(which)
            if task is None:
                problems.append(err)
                continue
            td.set_done(task["id"], done=not undo)
            changed.append(task)
        if not changed:
            return Outcome(False, "nothing was completed: "
                           + "; ".join(problems[:4]))
        self._receipt(run, "reopened" if undo else "completed",
                      ", ".join(f"#{t['id']} '{t['text'][:30]}'" for t in changed[:8]),
                      [t["id"] for t in changed])
        msg = (f"Reopened {len(changed)} task(s): " if undo
               else f"Completed {len(changed)} task(s): ") + \
            ", ".join(f"#{t['id']} '{t['text'][:40]}'" for t in changed[:8])
        if problems:
            msg += " (" + "; ".join(problems[:3]) + ")"
        return Outcome(True, msg)

    def _do_delete_tasks(self, run, a):
        td = _store()
        items = a.get("items") or []
        if not items:
            return Outcome(False, "no tasks named")
        deleted, problems = [], []
        for which in items[:40]:
            task, err = self._resolve_one(which)
            if task is None:
                problems.append(err)
                continue
            td.delete(task["id"])
            deleted.append(task)
        if not deleted:
            return Outcome(False, "nothing was deleted: "
                           + "; ".join(problems[:4]))
        self._receipt(run, "deleted",
                      ", ".join(f"#{t['id']} '{t['text'][:30]}'" for t in deleted[:8]),
                      [t["id"] for t in deleted])
        msg = f"Deleted {len(deleted)} task(s): " + \
            ", ".join(f"#{t['id']} '{t['text'][:40]}'" for t in deleted[:8])
        if problems:
            msg += " (" + "; ".join(problems[:3]) + ")"
        return Outcome(True, msg)

    def _do_manage_lists(self, run, a):
        td = _store()
        act = _norm(a.get("action")) or "show"
        name = str(a.get("name") or "").strip()
        if act in ("show", "list", ""):
            return Outcome(True, "Lists: " + ", ".join(
                i["name"] for i in td.lists()))
        if act in ("add", "create"):
            if not name:
                return Outcome(False, "no list name given")
            try:
                lst = td.add_list(name[:60])
            except ValueError as exc:
                return Outcome(False, str(exc))
            self._receipt(run, "list_added", f"'{lst['name']}'", [])
            return Outcome(True, f"Created the list '{lst['name']}'.")
        found = td.find_list(name)
        if found is None:
            names = ", ".join(i["name"] for i in td.lists()) or "(none)"
            return Outcome(False, f"no list called '{name[:60]}' -- "
                                  f"the lists are: {names}")
        if act in ("rename",):
            new_name = str(a.get("new_name") or "").strip()
            if not new_name:
                return Outcome(False, "no new name given")
            try:
                lst = td.rename_list(found["id"], new_name[:60])
            except ValueError as exc:
                return Outcome(False, str(exc))
            self._receipt(run, "list_renamed",
                          f"'{found['name']}' -> '{lst['name']}'", [])
            return Outcome(True, f"Renamed '{found['name']}' to '{lst['name']}'.")
        if act in ("delete", "remove"):
            n = td.delete_list(found["id"])
            self._receipt(run, "list_deleted",
                          f"'{found['name']}' ({n} task(s) went with it)", [])
            return Outcome(True, f"Deleted the list '{found['name']}' "
                                 f"and its {n} task(s).")
        return Outcome(False, f"unknown list action '{act}'")

    # -- Check ---------------------------------------------------------------------------
    def check(self, run, action, outcome, state):
        if not outcome.ok:
            return False, _short(outcome.text)
        bits = re.findall(r"[\"“']([^\"”']{3,80})[\"”']", str(action.expect or ""))
        if bits:
            hay = _norm(outcome.text) + " " + _norm(state.get("board", ""))
            missing = [b for b in bits if _norm(b) not in hay]
            if missing:
                return True, (f"not confirmed yet: expected {action.expect[:80]}")
        return True, ""

    def accept_done(self, run, action, state):
        evidence = str(action.args.get("evidence") or "").strip()
        ops = run.info.get("ops") or []
        mutated = {"added", "updated", "completed", "reopened", "deleted",
                   "list_added", "list_renamed", "list_deleted"}
        if run.kind == CAPTURE:
            if not any(o["op"] in ("added", "list_added") for o in ops):
                return False, ("nothing was added yet -- a capture task ends "
                               "with new tasks on the board")
        elif run.kind == ORGANIZE:
            if not any(o["op"] in mutated for o in ops):
                return False, ("nothing was changed yet -- organize means "
                               "actually updating, completing or deleting")
            first_read = next((e["n"] for e in run.log
                               if e["kind"] == "read_board" and e.get("ok")), None)
            first_write = next((e["n"] for e in run.log
                                if e["kind"] in ("add_tasks", "update_tasks",
                                                 "complete_tasks", "delete_tasks",
                                                 "manage_lists") and e.get("ok")),
                               None)
            if (run.info.get("board_wide") and first_write is not None
                    and (first_read is None or first_read > first_write)):
                return False, ("you changed the list before ever looking at "
                               "it -- read_board first, then change")
            # every id a receipt claims must still exist in the store
            td = _store()
            for o in ops:
                for tid in o.get("ids") or []:
                    if o["op"] != "deleted" and td.get(tid) is None:
                        return False, (f"receipt claims task #{tid} but it "
                                       "isn't in the store -- look again")
        elif run.kind == REVIEW:
            bad = [o["op"] for o in ops if o["op"] in mutated]
            if bad:
                return False, ("a review task changed the list "
                               f"({bad[0]}) -- a review never mutates")
            if not any(e["kind"] == "read_board" and e.get("ok")
                       for e in run.log):
                return False, ("no evidence gathered yet -- read the board "
                               "first, then report")
        if not evidence:
            return False, ("give evidence: what changed on the board, with "
                           "the task ids from the step log")
        return True, ""

    # -- Report ------------------------------------------------------------------------
    def report(self, run, state):
        log_lines = []
        for e in run.log:
            mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
            log_lines.append(f"{e['n']}. {e['action']} -> {str(e['result'])[:300]} [{mark}]")
        try:
            after = _store().counts()
            after_text = (f"{after['overdue']} overdue, {after['today']} today, "
                          f"{after['all']} pending, {after['completed']} completed")
        except Exception:  # noqa: BLE001
            after_text = "(counts unavailable)"
        receipts = "\n".join(f"  {o['op']}: {o['detail']}"
                             for o in (run.info.get("ops") or [])[-6:])
        user = (f"Task: {run.task}\nKind: {KINDS[run.kind]['label']}\n"
                f"Board after: {after_text}\nReceipts:\n{receipts or '  (none)'}\n\n"
                f"Step log:\n" + "\n".join(log_lines))
        res = engine.ask_model(run, "Report", "writing", REPORT_SYSTEM, user)
        if not res.ok:
            body = (f"Here's what happened, from the step log:\n"
                    + "\n".join(log_lines[-8:]))
        else:
            run.info["_report_provider"] = res.provider
            body = res.text.strip()
        footer = [f"\nBoard after: {after_text}"]
        if receipts:
            footer.append("Receipts:\n" + receipts)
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


SCRIPT = TodoScript()


def run(task="", effort="auto", resume_id="", answer=""):
    """Entry point used by agent_tools.todo_run_task."""
    return engine.run_task(SCRIPT, task=task, effort=effort,
                           resume_id=resume_id, answer=answer)
