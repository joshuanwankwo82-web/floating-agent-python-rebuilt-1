"""The To-Do Act Script (act_scripts/todo.py): Friday's coherent,
multi-change work on the to-do list, governed in code like the Browser
and IDE scripts.

Product rules proven here:
  * Three kinds (Capture or plan / Clean up or organize / Review or
    report); the review kind can't mutate -- no write actions in its
    vocabulary at all, and execute refuses them anyway.
  * Task identity is resolved through the real store before anything
    changes: a which that matches nothing refuses with the real list
    shown, one that matches several refuses with the candidates --
    never a guess.
  * Deletes always pause to ask first, and the question names the
    tasks (for a list, how many tasks the cascade takes with it).
    A batch touching more than 8 tasks asks too. Resuming with "yes"
    executes; "no" stops with nothing touched.
  * Organize work must look before it leaps: changing the board before
    any successful read_board refuses the "done".
  * "done" needs evidence from the run's own receipts, reconciled
    against the real store.
  * The routing: thinking_classify offers the todo_task route and
    run_act_script(mode="todo_task") dispatches to it; the
    todo_run_task tool is registered and unique.

Same honesty about scope as the other Act Script suites: the model is a
scripted fake (act_script._DISPATCH), while everything around it is
real -- real JSON/decision parsing, the real todo_data store on a
throwaway encrypted memory folder, the real engine loop, pausing and
resuming, real receipts.

Run: python dev_tests/test_act_scripts_todo.py
"""
import json
import os
import shutil
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "dev_tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import agent_tools as at  # noqa: E402
import act_script  # noqa: E402
import memory  # noqa: E402
import model_router  # noqa: E402
import settings_store  # noqa: E402
from act_scripts import engine, todo  # noqa: E402
from test_act_scripts_ide import _clean_runs, _resume_id  # noqa: E402
from test_act_scripts_ide import install_stub_providers  # noqa: E402

CHECKS = []
_ORIG_SETTINGS_LOAD = settings_store.load


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def fresh_store():
    memory.set_memory_dir(os.path.join(tempfile.mkdtemp(), "friday_memory"))
    import todo_data
    todo_data._reminder_state.update(minute="", dirty=True)
    return todo_data


def part(**kw):
    """A fresh store, fresh run registry, fresh provider health."""
    td = fresh_store()
    model_router.reset_health()
    _clean_runs()
    return td


def act_calls(calls):
    return [c for c in calls if "Act step of Friday's To-Do Act Script"
            in c["system"]]


def main():
    tmp_memory = tempfile.mkdtemp(prefix="friday-todoscript-memory-")
    memory.set_memory_dir(os.path.join(tmp_memory, "friday_memory"))
    model_router.reset_health()

    try:
        # ---- Part A: the script's shape ---------------------------------
        td = part()
        check("three kinds with the right defaults",
              set(todo.KINDS) == {"capture", "organize", "review"}
              and todo.KINDS["capture"]["level"] == engine.QUICK
              and todo.KINDS["organize"]["level"] == engine.GUIDED
              and todo.KINDS["review"]["level"] == engine.QUICK)
        mutating = {"add_tasks", "update_tasks", "complete_tasks",
                    "delete_tasks", "manage_lists"}
        check("the review kind has no mutating action at all",
              not (mutating & set(todo._ACTIONS["review"])))
        check("capture can't delete; only organize can",
              "delete_tasks" not in todo._ACTIONS["capture"]
              and "delete_tasks" in todo._ACTIONS["organize"])
        check("the tool is registered, unique, and the route exists",
              at.TOOL_FUNCTIONS["todo_run_task"] is at.todo_run_task
              and at.TOOL_FUNCTIONS["todo_run_task"]
              is not at.TOOL_FUNCTIONS["ide_run_task"]
              and "todo_task" in act_script._VALID_ROUTES
              and '"todo_task"' in act_script.CLASSIFY_SYSTEM)

        # ---- Part B: capture adds a batch through the real store --------
        td = part()
        calls = install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "capture", "level": "quick", "level_reason": "",
                 "done_when": "two tasks exist in Errands", "question": ""})),
            ("Plan step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({"steps": [
                 {"do": "look at the board", "expect": "the sections show"},
                 {"do": "add the tasks", "expect": "they're on the board"}]})),
            ("Act step of Friday's To-Do Act Script", lambda p, s, u, m: (
                json.dumps({"last_step_ok": True, "plan_step": 2,
                            "why": "report", "action": "done",
                            "args": {"summary": "captured two tasks",
                                     "evidence": "added two tasks, ids in "
                                                 "the step log"},
                            "expect": "", "ask_first": ""})
                if "add_tasks(" in u else
                json.dumps({"last_step_ok": None, "plan_step": 2,
                            "why": "capture the batch", "action": "add_tasks",
                            "args": {"items": [
                                {"text": "Buy stamps", "list_name": "Errands",
                                 "due": "tomorrow 5pm", "priority": "high"},
                                {"text": "Call the dentist"}]},
                            "expect": "the tasks are on the board",
                            "ask_first": ""})
                if "read_board(" in u else
                json.dumps({"last_step_ok": None, "plan_step": 1,
                            "why": "look first", "action": "read_board",
                            "args": {}, "expect": "the sections show",
                            "ask_first": ""}))),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "Captured two tasks in Errands."),
        ])
        try:
            out = todo.run(task="add buy stamps tomorrow 5pm and call the dentist")
            stamps = td.find("Buy stamps")
            check("the capture completes and reports",
                  "Captured two tasks" in out)
            check("both tasks really exist in the store, the list was made",
                  len(stamps) == 1 and len(td.find("Call the dentist")) == 1
                  and td.find_list("Errands") is not None)
            check("the due text was really parsed (tomorrow 5pm)",
                  bool(stamps and stamps[0]["due_date"]
                       and stamps[0]["due_time"] == "17:00"
                       and stamps[0]["priority"] == "high"))
            report_call = [c for c in calls
                           if "Report step of Friday's To-Do Act Script"
                           in c["system"]][-1]
            check("the report step saw the REAL receipts (ids)",
                  "added:" in report_call["user"]
                  and "#" in report_call["user"].split("added:")[-1][:120])
        finally:
            pass

        # ---- Part C: an ambiguous which refuses, never guesses -----------
        td = part()
        td.add("Math homework"); td.add("History homework")
        calls = install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "organize", "level": "guided", "level_reason": "",
                 "done_when": "the homework tasks are concrete",
                 "question": ""})),
            ("Act step of Friday's To-Do Act Script", lambda p, s, u, m: (
                json.dumps({"last_step_ok": True, "plan_step": 0,
                            "why": "report honestly", "action": "done",
                            "args": {"summary": "couldn't disambiguate",
                                     "evidence": "both homework tasks "
                                                 "unchanged"},
                            "expect": "", "ask_first": ""})
                if "read_board(" in u else
                json.dumps({"last_step_ok": None, "plan_step": 0,
                            "why": "make homework concrete",
                            "action": "update_tasks",
                            "args": {"items": [{"which": "homework",
                                                "text": "Do the homework"}]},
                            "expect": "the titles change", "ask_first": ""}))),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "report"),
        ])
        try:
            out = todo.run(task="make the homework tasks concrete")
            check("an ambiguous title refuses to change anything",
                  len(td.find("homework")) == 2
                  and td.find("Math homework")[0]["text"] == "Math homework")
            check("...and tells the model the real candidates",
                  any("matches 2 tasks" in c["user"]
                      for c in act_calls(calls)))
            check("...and the honest refusal reaches the user",
                  "matches 2 tasks" in out)
        finally:
            pass

        # ---- Part D: deletes ask first; yes executes, no stops -----------
        td = part()
        td.add("Old draft")
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "organize", "level": "quick", "level_reason": "",
                 "done_when": "the old draft is gone", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": True, "plan_step": 0, "why": "report",
                 "action": "done",
                 "args": {"summary": "deleted", "evidence": "deleted #1"},
                 "expect": "", "ask_first": ""})
             if "delete_tasks(" in u else json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "clear it out",
                 "action": "delete_tasks", "args": {"items": ["Old draft"]},
                 "expect": "the task is gone", "ask_first": "it deletes work"})),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "Deleted the old draft."),
        ])
        try:
            out = todo.run(task="delete the old draft")
            rid = _resume_id(out)
            check("a delete pauses, naming the task",
                  bool(rid) and "delete 1 task(s) permanently" in out
                  and "Old draft" in out and "OK to go ahead?" in out)
            check("...and nothing is deleted while paused",
                  len(td.find("Old draft")) == 1)
            out2 = todo.run(resume_id=rid, answer="yes")
            check("the user's yes executes the delete",
                  len(td.find("Old draft", status="all")) == 0
                  and "Deleted the old draft" in out2)
        finally:
            pass

        td = part()
        td.add("Keep me")
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "organize", "level": "quick", "level_reason": "",
                 "done_when": "resolved", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "clear it out",
                 "action": "delete_tasks", "args": {"items": ["Keep me"]},
                 "expect": "", "ask_first": ""})),
        ])
        try:
            out = todo.run(task="delete it, quickly")
            rid = _resume_id(out)
            out2 = todo.run(resume_id=rid, answer="no")
            check("the user's no stops the task with the list untouched",
                  len(td.find("Keep me")) == 1
                  and ("not" in out2.lower() or "stop" in out2.lower()))
        finally:
            pass

        # ---- Part E: list delete names the cascade; big batches ask ------
        td = part()
        td.add_list("Temp")
        for i in range(2):
            td.add(f"Temp thing {i}", list_id="Temp")
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "organize", "level": "quick", "level_reason": "",
                 "done_when": "Temp is gone", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": True, "plan_step": 0, "why": "report",
                 "action": "done",
                 "args": {"summary": "list deleted",
                          "evidence": "list_deleted receipt"},
                 "expect": "", "ask_first": ""})
             if "manage_lists(" in u else json.dumps({
                 "last_step_ok": None, "plan_step": 0,
                 "why": "drop the scratch list", "action": "manage_lists",
                 "args": {"action": "delete", "name": "Temp"},
                 "expect": "Temp is gone", "ask_first": ""})),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "Temp deleted with its tasks."),
        ])
        try:
            out = todo.run(task="get rid of the Temp list")
            rid = _resume_id(out)
            check("deleting a list asks, naming how many tasks go with it",
                  bool(rid) and "Temp" in out and "2 task(s) in it" in out)
            out2 = todo.run(resume_id=rid, answer="yes, go ahead")
            check("the cascade really removes the list and its tasks",
                  td.find_list("Temp") is None
                  and len(td.find("Temp thing", status="all")) == 0
                  and "Temp deleted" in out2)
        finally:
            pass

        td = part()
        for i in range(9):
            td.add(f"Batch {i}")
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "capture", "level": "quick", "level_reason": "",
                 "done_when": "resolved", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0,
                 "why": "sweep the list", "action": "complete_tasks",
                 "args": {"items": [f"Batch {i}" for i in range(9)]},
                 "expect": "", "ask_first": ""})),
        ])
        try:
            out = todo.run(task="mark the batch done, quickly")
            rid = _resume_id(out)
            check("a batch over 8 tasks pauses even though completing is safe",
                  bool(rid) and "change 9 tasks at once" in out
                  and len(td.find("Batch", status="pending")) == 9)
        finally:
            pass

        # ---- Part F: organize must look before it leaps ------------------
        td = part()
        td.add("Vague task")
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "organize", "level": "quick", "level_reason": "",
                 "done_when": "the task is concrete", "question": ""})),
            ("Act step of Friday's To-Do Act Script", lambda p, s, u, m: (
                json.dumps({"last_step_ok": None, "plan_step": 0,
                            "why": "make it concrete", "action": "update_tasks",
                            "args": {"items": [{"which": "Vague task",
                                                "text": "Buy milk at 5"}]},
                            "expect": "", "ask_first": ""})
                if "update_tasks(" not in u else
                json.dumps({"last_step_ok": None, "plan_step": 0,
                            "why": "look at the board",
                            "action": "read_board", "args": {},
                            "expect": "", "ask_first": ""})
                if "read_board(" not in u else
                json.dumps({"last_step_ok": True, "plan_step": 0,
                            "why": "report", "action": "done",
                            "args": {"summary": "looked, changed",
                                     "evidence": "updated #1"},
                            "expect": "", "ask_first": ""}))),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "report"),
        ])
        try:
            out = todo.run(task="make the vague task concrete")
            check("changing the board before any read refuses the done",
                  "before ever looking at it" in out)
        finally:
            pass

        # ---- Part G: a review can't mutate, even by injection ------------
        td = part()
        run = engine.Run(id="t-review", panel="todo", task="x")
        run.kind = todo.REVIEW
        out_row = todo.SCRIPT.execute(
            run, engine.Action("delete_tasks", args={"items": ["1"]}))
        check("execute refuses a mutating action on a review task",
              not out_row.ok and "isn't allowed" in out_row.text)
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "review", "level": "quick", "level_reason": "",
                 "done_when": "the board is reported", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": True, "plan_step": 0, "why": "report",
                 "action": "done",
                 "args": {"summary": "the board is quiet",
                          "evidence": "read_board showed the sections"},
                 "expect": "", "ask_first": ""})
             if "read_board(" in u else json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "look",
                 "action": "read_board", "args": {},
                 "expect": "the sections show", "ask_first": ""})),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "The board is quiet."),
        ])
        try:
            out = todo.run(task="what's on my list today?")
            check("a review reads the board and reports without changing it",
                  "quiet" in out and not (td.find("Batch")
                                          or td.find("homework")))
        finally:
            pass

        # ---- Part H: evidence-less done is refused -----------------------
        td = part()
        install_stub_providers([
            ("Understand step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "capture", "level": "quick", "level_reason": "",
                 "done_when": "whatever", "question": ""})),
            ("Act step of Friday's To-Do Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "claim victory",
                 "action": "done",
                 "args": {"summary": "all done", "evidence": ""},
                 "expect": "", "ask_first": ""})),
            ("Report step of Friday's To-Do Act Script",
             lambda p, s, u, m: "report"),
        ])
        try:
            out = todo.run(task="do the thing, quickly")
            check("an evidence-less done with nothing added can't pass",
                  "nothing was added yet" in out)
        finally:
            pass

        # ---- Part I: run_act_script dispatches the todo_task route -------
        original = act_script._VALID_ROUTES
        import act_scripts.todo as todo_mod
        real_run = todo_mod.run
        todo_mod.run = lambda **kw: "SENTINEL"
        act_script._VALID_ROUTES = set(original) | {"todo_task"}
        try:
            out = act_script.run_act_script("tidy my list", mode="todo_task")
            check("run_act_script(mode='todo_task') dispatches to TodoScript",
                  out == "SENTINEL")
        finally:
            act_script._VALID_ROUTES = original
            todo_mod.run = real_run

        model_router.reset_health()
    finally:
        settings_store.load = _ORIG_SETTINGS_LOAD
        shutil.rmtree(tmp_memory, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
