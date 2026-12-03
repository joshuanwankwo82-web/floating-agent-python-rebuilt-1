"""To-do data layer (todo_data.py) and Friday's voice tools for it.

The To-do panel replaced Notepad: tasks live in Friday's encrypted memory
(memory.py's tasks/), lists in the "todo_lists" kv entry, and todo_data is
the single place that reads and writes them -- for the panel, for the
add_task/list_tasks/complete_task/update_task/delete_task/
manage_task_lists tools, and for the clock's due-time reminders.

Covers:
  A. natural-language due dates (fixed "now": Monday 2026-11-23 10:00);
  B. add / subtasks / describe / counts / views / grouping;
  C. done cascade, find, reorder, lists (add/rename/delete with its tasks);
  D. due-time reminders ring once, and the clock picks them up;
  E. the voice tools end to end (wording, ambiguity, subtasks, lists);
  F. the kanban board: columns, drops/ordering, layout pref, status by voice.

Uses a throwaway memory folder, never the real ~/.friday.
"""
import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import memory  # noqa: E402

CHECKS = []
NOW = datetime.datetime(2026, 11, 23, 10, 0)      # a Monday


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label, flush=True)


def fresh():
    memory.set_memory_dir(os.path.join(tempfile.mkdtemp(), "friday_memory"))
    import todo_data
    todo_data._reminder_state.update(minute="", dirty=True)
    return todo_data


def part_a_dates():
    td = fresh()
    cases = {
        "tomorrow 5pm": ("2026-11-24", "17:00"),
        "5pm": ("2026-11-23", "17:00"),
        "9am": ("2026-11-24", "09:00"),            # already past today -> tomorrow
        "friday": ("2026-11-27", ""),
        "this monday": ("2026-11-23", ""),
        "next fri": ("2026-11-27", ""),
        "in 2 hours": ("2026-11-23", "12:00"),
        "in 3 days": ("2026-11-26", ""),
        "24 Nov": ("2026-11-24", ""),
        "Nov 30 2026": ("2026-11-30", ""),
        "25/12": ("2026-12-25", ""),
        "2026-12-01 09:30": ("2026-12-01", "09:30"),
        "tonight": ("2026-11-23", "20:00"),
        "noon": ("2026-11-23", "12:00"),
        "at 5": ("2026-11-23", "17:00"),
        "next week": ("2026-11-30", ""),
        "day after tomorrow": ("2026-11-25", ""),
        "Oct 10": ("2027-10-10", ""),             # past this year -> next year
        "Jan 5": ("2027-01-05", ""),
    }
    for text, want in cases.items():
        got = td.resolve_due(text, NOW)
        check(f"due {text!r} -> {want}", tuple(got) == want)
    try:
        td.parse_due("someday maybe", NOW)
        check("unparseable due text is reported, not guessed", False)
    except ValueError:
        check("unparseable due text is reported, not guessed", True)
    check("resolve_due keeps unreadable text as an undated note",
          td.resolve_due("someday maybe", NOW) == ("someday maybe", ""))


def part_b_tasks():
    td = fresh()
    a = td.add("Buy milk", due="today 9am", now=NOW)
    b = td.add("Ship report", list_id="work", priority="high", due="tomorrow 5pm", now=NOW)
    td.add("Draft", parent_id=b["id"])
    td.add("Review", parent_id=b["id"])
    e = td.add("Old style", due="whenever")
    check("a task with a time gets a reminder by default", td.get(b["id"])["remind"] is True)
    check("describe() reads naturally",
          td.describe(b, NOW) == "#2: Ship report (Work; due Tomorrow, 5:00 PM; high priority; 0/2 subtasks done)")
    check("free-text due that isn't a date is kept as-is",
          td.describe(e, NOW) == "#5: Old style (Personal; due whenever)")
    c = td.counts(NOW)
    check("counts: today/overdue/planned/all/completed",
          (c["today"], c["overdue"], c["planned"], c["all"], c["completed"]) == (1, 1, 2, 3, 0))
    check("counts per list", c["lists"] == {"personal": 2, "work": 1})
    today = [(s, [t["text"] for t in ts]) for s, ts in td.view("today", now=NOW)]
    check("Today view groups the 9am task as Overdue at 10am", today == [("Overdue", ["Buy milk"])])
    allv = [(s, [t["text"] for t in ts]) for s, ts in td.view("all", now=NOW)]
    check("All view groups by list (subtasks are not top-level rows)",
          allv == [("Personal", ["Buy milk", "Old style"]), ("Work", ["Ship report"])])
    try:
        td.add("   ")
        check("empty task text is refused", False)
    except ValueError:
        check("empty task text is refused", True)
    try:
        td.add("x", list_id="nope-list")
        check("adding to an unknown list is refused", False)
    except ValueError:
        check("adding to an unknown list is refused", True)
    check("a subtask of a subtask is attached to the top task (one level deep)",
          td.get(td.add("deep", parent_id=td.subtasks(b["id"])[0]["id"])["id"])["parent_id"] == b["id"])
    check("priority words normalise", td.normalize_priority("urgent") in ("high",)
          and td.normalize_priority("med") == "medium")
    check("first test task is still there", td.get(a["id"])["text"] == "Buy milk")


def part_c_cascade_lists():
    td = fresh()
    a = td.add("Buy milk", due="today 9am", now=NOW)
    b = td.add("Ship report", list_id="work")
    c = td.add("Draft", parent_id=b["id"])
    td.add("Review", parent_id=b["id"])
    e = td.add("Old style")
    td.set_done(b["id"])
    check("completing a task completes its subtasks", [t["status"] for t in td.subtasks(b["id"])] == ["done", "done"])
    td.set_done(c["id"], False)
    check("reopening a subtask reopens its parent", td.get(b["id"])["status"] == "pending")
    check("find() by words and by #number",
          td.find("milk")[0]["id"] == a["id"] and td.find("#%d" % b["id"])[0]["text"] == "Ship report")
    td.move(e["id"], 0)
    order = [t["text"] for _, ts in td.view("list:personal", now=NOW) for t in ts]
    check("move() reorders within a list", order == ["Old style", "Buy milk"])
    lst = td.add_list("Groceries")
    check("add_list() makes a slugged list", lst["id"] == "groceries")
    td.update(a["id"], list_id="Groceries")
    check("update(list_id=<name>) moves the task", td.get(a["id"])["list_id"] == "groceries")
    td.rename_list("groceries", "Shopping")
    check("rename_list() keeps the id, changes the name", td.list_name("groceries") == "Shopping")
    gone = td.delete_list("groceries")
    check("delete_list() deletes the list and its tasks (the panel confirms first)",
          gone == 1 and td.get(a["id"]) is None and td.find_list("groceries") is None)
    n = td.delete(b["id"])
    check("delete() removes a task with its subtasks", n == 3 and td.get(b["id"]) is None)
    td.set_done(e["id"])
    check("clear_completed() removes done tasks", td.clear_completed() == 1 and td.get(e["id"]) is None)
    try:
        for l in list(td.lists())[1:]:
            td.delete_list(l["id"])
        td.delete_list(td.lists()[0]["id"])
        check("the last list can't be deleted", False)
    except ValueError:
        check("the last list can't be deleted", True)


def part_d_reminders():
    td = fresh()
    f = td.add("Call mum", due="2026-11-23 10:00", now=NOW)
    td.add("No time", due="2026-11-23", now=NOW)
    td.add("Muted", due="2026-11-23 10:00", remind=False, now=NOW)
    ev = td.due_reminders(NOW)
    check("a task rings at its due minute",
          ev == [{"kind": "task", "id": f["id"], "title": "Call mum", "hour": 10, "minute": 0}])
    check("...only once", td.due_reminders(NOW) == [] and
          td.due_reminders(NOW + datetime.timedelta(minutes=1)) == [])
    td.add("Missed earlier", due="2026-11-23 08:00", now=NOW)
    check("reminders missed while Friday was off stay quiet",
          td.due_reminders(NOW + datetime.timedelta(minutes=2)) == [])

    # the clock picks them up (friday_overlay/clock.py check_due)
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    from friday_overlay import clock
    said = []
    store = {}
    clock_now = [NOW + datetime.timedelta(minutes=5)]
    obj = clock._make_controller(
        visible_panels=lambda: False, speaker=said.append,
        store=(lambda: store.get("v"), lambda v: store.__setitem__("v", v)),
        now=lambda: clock_now[0])
    t = td.add("Take medicine", due="2026-11-23 10:05", now=NOW)
    obj.check_due()
    check("the clock rings a due To-do task", obj.alertActive and obj.alertKind == "task"
          and obj.alertTitle == "Take medicine")
    check("...and Friday says it", any("Take medicine" in s for s in said))
    obj.completeAlert()
    check("the alert's Done ticks the task off", td.get(t["id"])["status"] == "done" and not obj.alertActive)

    # snoozing a To-do reminder brings it back as a To-do (still with Done)
    s2 = td.add("Stretch", due="2026-11-23 10:05", now=NOW)
    td.update(s2["id"], reminded=False)
    obj.check_due()
    check("a second due task rings", obj.alertActive and obj.alertTitle == "Stretch")
    obj.snoozeAlert()
    check("...Snooze hides it", not obj.alertActive)
    clock_now[0] = NOW + datetime.timedelta(minutes=11)
    obj.check_due()
    check("after 5 min the snoozed reminder comes back as a To-do task",
          obj.alertActive and obj.alertKind == "task" and obj.alertTitle == "Stretch")
    obj.completeAlert()
    check("...and its Done still ticks the task off", td.get(s2["id"])["status"] == "done")


def part_e_tools():
    fresh()
    import agent_tools as at
    import todo_data as td
    msg = at.add_task("Pay rent", due="friday", list_name="Work", priority="high")
    check("add_task confirms list, text and due", "Pay rent" in msg and "Work" in msg and "due" in msg)
    rent = td.find("rent")[0]
    check("add_task stored list/priority/date", rent["list_id"] == "work" and rent["priority"] == "high"
          and td.has_date(rent))
    msg = at.add_task("Bring receipts", subtask_of="rent")
    check("add_task(subtask_of=...) makes a subtask",
          td.find("receipts")[0]["parent_id"] == rent["id"])
    msg = at.add_task("Dentist", due="tomorrow 3pm")
    check("a timed task says it will remind", "remind" in msg.lower())
    listing = at.list_tasks()
    check("list_tasks shows tasks with numbers", "Pay rent" in listing and "#" in listing)
    check("list_tasks shows subtask progress", "0/1" in listing)
    check("list_tasks(list_name=...) filters", "Dentist" not in at.list_tasks(list_name="Work"))
    msg = at.update_task("dentist", due="none", priority="low", text="Dentist checkup")
    d = td.find("checkup")[0]
    check("update_task renames, clears due, sets priority",
          d["text"] == "Dentist checkup" and not d["due_date"] and d["priority"] == "low")
    at.add_task("Email Alice")
    at.add_task("Email Bob")
    check("complete_task asks when ambiguous", "More than one pending task matches" in at.complete_task("Email"))
    msg = at.complete_task("Email Bob")
    check("complete_task marks done", msg.startswith("Marked task #"))
    msg = at.complete_task("Email Bob", undo=True)
    check("complete_task(undo=True) reopens", td.find("Email Bob")[0]["status"] == "pending")
    msg = at.delete_task("rent")
    check("delete_task mentions the subtasks it removed", msg.startswith("Deleted task #") and "subtask" in msg)
    msg = at.add_task("Buy milk", list_name="groceries list")
    check("add_task to a list that doesn't exist yet creates it (minus 'list')",
          "new list called Groceries" in msg and td.find_list("groceries") is not None
          and td.find("milk")[0]["list_id"] == "groceries")
    out = at.manage_task_lists("create", "Shopping")
    check("manage_task_lists create", "Shopping" in out and td.find_list("shopping") is not None)
    check("manage_task_lists show lists every list", all(n in at.manage_task_lists("show")
                                                          for n in ("Personal", "Work", "Shopping")))
    out = at.manage_task_lists("rename", "Shopping", "Market")
    check("manage_task_lists rename", td.list_name("shopping") == "Market")
    out = at.manage_task_lists("delete", "Market")
    check("manage_task_lists delete", td.find_list("market") is None)
    names = set(at.TOOL_FUNCTIONS)
    check("the six to-do tools are registered", {"add_task", "list_tasks", "complete_task", "update_task",
                                                 "delete_task", "manage_task_lists"} <= names)
    check("Notepad's tools are gone", not {"type_in_app", "save_app_file", "read_app_text"} & names)


def part_f_board():
    td = fresh()
    import agent_tools as at
    a = td.add("Alpha", list_id="personal")
    b = td.add("Bravo", list_id="personal")
    c = td.add("Charlie", list_id="personal")
    w = td.add("Work thing", list_id="work") if td.find_list("work") else td.add("Work thing", list_id="personal")
    d = td.add("Delta", list_id="personal", column="in progress")
    check("columns are To do / In progress / Done",
          td.COLUMNS == ("todo", "doing", "done") or list(td.COLUMNS) == ["todo", "doing", "done"])
    check("add(column='in progress') lands in doing", td.column(d) == "doing" and d["stage"] == "doing")
    check("new tasks default to To do", td.column(a) == "todo" and a["stage"] == "")
    check("status words normalise ('started', 'WIP', 'finished', 'to-do')",
          [td.normalize_column(v) for v in ("started", "WIP", "finished", "to-do")] == ["doing", "doing", "done", "todo"])
    try:
        td.normalize_column("sideways"); bad = False
    except ValueError:
        bad = True
    check("an unknown status is a ValueError", bad)

    td.set_column(c["id"], "doing", d["id"])          # Charlie above Delta
    col = [t["text"] for t in td.board("list:personal")["doing"]]
    check("a drop with before_id lands right above that card", col == ["Charlie", "Delta"])
    td.set_column(a["id"], "doing")                   # no before -> end
    col = [t["text"] for t in td.board("list:personal")["doing"]]
    check("a drop without before_id goes to the end of the column", col == ["Charlie", "Delta", "Alpha"])
    check("counts() has the In progress total", td.counts()["doing"] == 3)

    td.set_column(b["id"], "done")
    check("dropping in Done completes the task", td.get(b["id"])["status"] == "done")
    td.set_column(b["id"], "doing")
    t = td.get(b["id"])
    check("dragging a Done card to In progress reopens it in progress",
          t["status"] == "pending" and td.column(t) == "doing")
    td.set_done(b["id"], True)
    td.set_done(b["id"], False)
    check("completing clears the stage; reopening lands in To do", td.column(td.get(b["id"])) == "todo")

    brd = td.board("all")
    check("board() returns every column", set(brd) == {"todo", "doing", "done"})
    td.add("A subtask", parent_id=a["id"])
    check("board() leaves subtasks out (they show on their parent's card)",
          all(x["parent_id"] is None for col_ in td.board("all").values() for x in col_))
    check("board() of an unknown view is empty", all(v == [] for v in td.board("nope").values()))

    check("the layout defaults to board", td.layout() == "board")
    td.set_layout("list")
    check("set_layout('list') sticks", td.layout() == "list")
    try:
        td.set_layout("grid"); bad = False
    except ValueError:
        bad = True
    check("a bad layout is refused", bad and td.layout() == "list")
    td.set_layout("board")

    msg = at.update_task(str(a["id"]), status="to do")
    check("update_task(status='to do') moves the card back", td.column(td.get(a["id"])) == "todo" and "To do" in msg)
    msg = at.update_task(str(a["id"]), status="in progress")
    check("update_task(status='in progress') says where it went",
          td.column(td.get(a["id"])) == "doing" and "In progress" in msg)
    msg = at.update_task(str(a["id"]), status="sideways")
    check("update_task with a bad status explains the choices", "in progress" in msg.lower() and td.column(td.get(a["id"])) == "doing")
    listing = at.list_tasks(status="in progress")
    check("list_tasks(status='in progress') lists only those",
          "Alpha" in listing and "Charlie" in listing and "Bravo" not in listing)
    for t in td.board("all")["doing"]:
        td.set_column(t["id"], "todo")
    check("...and says so when nothing is in progress", at.list_tasks(status="in progress") == "Nothing is in progress right now.")


def main():
    part_a_dates()
    part_b_tasks()
    part_c_cascade_lists()
    part_d_reminders()
    part_e_tools()
    part_f_board()
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed", flush=True)
    os._exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
