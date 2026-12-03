"""Friday's to-do list: the data behind the To-do panel and the task tools.

No Qt here. Tasks live in Friday's encrypted memory (memory.py, one
folder per task under tasks/) -- the same store `add_task` always used, so
anything Friday added before the panel existed shows up in it. The named
lists live in the kv store under KV_LISTS.

A task is a dict:

    id            int (memory's sequence number)
    text          the task itself
    status        "pending" | "done"
    created_at    epoch seconds; completed_at: epoch | None
    list_id       which list ("personal" for older tasks without one)
    priority      "high" | "medium" | "low" | ""
    notes         free text
    parent_id     the task this is a subtask of, or None
    due_date      "YYYY-MM-DD" -- or, for old tasks, the raw text the user
                  gave ("Oct 10"), shown as is and treated as undated
    due_time      "HH:MM" or ""
    remind        ring at due_date + due_time (the panel clock's alert)
    reminded      "YYYY-MM-DD HH:MM" it last rang for ("" = not yet)
    order         sort key inside its list / parent

Everything that changes a task goes through this module, which tells the
listeners (an open To-do panel) right away -- whichever thread did it.
"""
import calendar
import datetime
import re
import threading

KV_LISTS = "todo_lists"
DEFAULT_LISTS = ({"id": "personal", "name": "Personal"},
                 {"id": "work", "name": "Work"})
PRIORITIES = ("high", "medium", "low", "")
PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2, "": 3}
VIEWS = ("today", "planned", "all", "completed")
# Kanban board columns. "doing" is a pending task's `stage`; done is status.
COLUMNS = ("todo", "doing", "done")
COLUMN_TITLES = {"todo": "To do", "doing": "In progress", "done": "Done"}
KV_PREFS = "todo_prefs"
LAYOUTS = ("board", "list")

_LOCK = threading.RLock()
_listeners = []
_mem_override = None        # tests: a module/object with memory's task API


# ---------------------------------------------------------------------------
# storage plumbing
# ---------------------------------------------------------------------------
def _mem():
    if _mem_override is not None:
        return _mem_override
    import memory
    return memory


def use_memory(module):
    """Point the store at another memory-like object (tests); None resets."""
    global _mem_override
    _mem_override = module


def add_listener(fn):
    with _LOCK:
        if fn not in _listeners:
            _listeners.append(fn)


def remove_listener(fn):
    with _LOCK:
        if fn in _listeners:
            _listeners.remove(fn)


def _notify():
    _reminder_state["dirty"] = True
    for fn in list(_listeners):
        try:
            fn()
        except Exception:  # noqa: BLE001 -- a closed panel must not break a tool
            pass


# ---------------------------------------------------------------------------
# lists
# ---------------------------------------------------------------------------
def _slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:32] or "list"


def lists():
    """[{id, name}] in display order (never empty)."""
    try:
        data = _mem().kv_get(KV_LISTS, None)
    except Exception:  # noqa: BLE001
        data = None
    items = []
    if isinstance(data, dict):
        items = [dict(id=str(x["id"]), name=str(x["name"]))
                 for x in data.get("lists", [])
                 if isinstance(x, dict) and x.get("id") and x.get("name")]
    return items or [dict(x) for x in DEFAULT_LISTS]


def _save_lists(items):
    _mem().kv_set(KV_LISTS, {"version": 1, "lists": items})


def default_list_id():
    return lists()[0]["id"]


def list_name(list_id):
    for item in lists():
        if item["id"] == list_id:
            return item["name"]
    return lists()[0]["name"]


def find_list(name_or_id):
    """The list whose id or name matches (case-insensitive, then a unique
    prefix), or None."""
    key = (name_or_id or "").strip().lower()
    if not key:
        return None
    items = lists()
    for item in items:
        if key in (item["id"], item["name"].lower()):
            return item
    starts = [i for i in items if i["name"].lower().startswith(key)]
    return starts[0] if len(starts) == 1 else None


def add_list(name):
    name = (name or "").strip()[:40]
    if not name:
        raise ValueError("Give the list a name")
    with _LOCK:
        items = lists()
        if any(i["name"].lower() == name.lower() for i in items):
            raise ValueError(f"There's already a list called {name}")
        base, n, ids = _slug(name), 2, {i["id"] for i in items}
        new_id = base
        while new_id in ids:
            new_id, n = f"{base}-{n}", n + 1
        items.append({"id": new_id, "name": name})
        _save_lists(items)
    _notify()
    return {"id": new_id, "name": name}


def rename_list(list_id, name):
    name = (name or "").strip()[:40]
    if not name:
        raise ValueError("Give the list a name")
    with _LOCK:
        items = lists()
        if any(i["name"].lower() == name.lower() and i["id"] != list_id for i in items):
            raise ValueError(f"There's already a list called {name}")
        for item in items:
            if item["id"] == list_id:
                item["name"] = name
                break
        else:
            raise ValueError("No such list")
        _save_lists(items)
    _notify()


def delete_list(list_id):
    """Delete a list and every task in it. Returns how many tasks went.
    The last remaining list can't be deleted."""
    with _LOCK:
        items = lists()
        if len(items) <= 1:
            raise ValueError("You need at least one list")
        if not any(i["id"] == list_id for i in items):
            raise ValueError("No such list")
        gone = [t for t in all_tasks() if t["list_id"] == list_id]
        for t in gone:
            _mem().delete_task(t["id"])
        _save_lists([i for i in items if i["id"] != list_id])
    _notify()
    return len(gone)


def move_list(list_id, to_index):
    with _LOCK:
        items = lists()
        cur = next((i for i, x in enumerate(items) if x["id"] == list_id), None)
        if cur is None:
            return
        item = items.pop(cur)
        items.insert(max(0, min(int(to_index), len(items))), item)
        _save_lists(items)
    _notify()


# ---------------------------------------------------------------------------
# tasks
# ---------------------------------------------------------------------------
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _norm(obj, known=None):
    """Fill in the panel's fields on a raw memory task (old ones lack them).
    `known` = the current list ids, first one the default."""
    t = dict(obj)
    t["text"] = str(t.get("text") or "")
    t["status"] = "done" if t.get("status") == "done" else "pending"
    known = known or [i["id"] for i in lists()]
    t["list_id"] = t.get("list_id") if t.get("list_id") in known else known[0]
    t["priority"] = t.get("priority") if t.get("priority") in PRIORITIES else ""
    t["notes"] = str(t.get("notes") or "")
    pid = t.get("parent_id")
    t["parent_id"] = int(pid) if isinstance(pid, (int, float)) or (
        isinstance(pid, str) and pid.isdigit()) else None
    t["due_date"] = str(t.get("due_date") or "")
    t["due_time"] = str(t.get("due_time") or "") if re.match(
        r"^\d{2}:\d{2}$", str(t.get("due_time") or "")) else ""
    t["remind"] = bool(t.get("remind", bool(t["due_time"])))
    t["reminded"] = str(t.get("reminded") or "")
    t["order"] = float(t.get("order", t.get("created_at") or 0) or 0)
    # In progress only means something while the task is still open
    t["stage"] = "doing" if t.get("stage") == "doing" and t["status"] == "pending" else ""
    return t


def column(task):
    """The board column a task sits in: todo | doing | done."""
    if task.get("status") == "done":
        return "done"
    return "doing" if task.get("stage") == "doing" else "todo"


def normalize_column(value):
    """'in progress' / 'started' / 'doing' -> 'doing', etc. ValueError if unknown."""
    v = re.sub(r"[\s_\-]+", " ", (value or "").strip().lower())
    aliases = {"todo": "todo", "to do": "todo", "pending": "todo", "open": "todo",
               "not started": "todo", "backlog": "todo", "reopen": "todo", "undone": "todo",
               "doing": "doing", "in progress": "doing", "progress": "doing",
               "started": "doing", "start": "doing", "working": "doing",
               "working on it": "doing", "active": "doing", "wip": "doing",
               "in progres": "doing", "ongoing": "doing",
               "done": "done", "complete": "done", "completed": "done",
               "finished": "done", "finish": "done", "closed": "done"}
    if v not in aliases:
        raise ValueError("Status is to do, in progress or done")
    return aliases[v]


def has_date(task):
    return bool(_ISO.match(task.get("due_date") or ""))


def all_tasks():
    known = [i["id"] for i in lists()]
    return [_norm(o, known) for o in _mem().list_tasks(status="all")]


def get(task_id):
    try:
        obj = _mem().get_task(int(task_id))
    except (TypeError, ValueError):
        return None
    return _norm(obj) if obj else None


def subtasks(task_id, tasks=None):
    tasks = all_tasks() if tasks is None else tasks
    subs = [t for t in tasks if t["parent_id"] == task_id]
    subs.sort(key=lambda t: t["order"])
    return subs


def _next_order(list_id, parent_id, tasks=None):
    tasks = all_tasks() if tasks is None else tasks
    sibs = [t["order"] for t in tasks
            if t["list_id"] == list_id and t["parent_id"] == parent_id]
    return (max(sibs) + 1.0) if sibs else 1.0


def add(text, list_id=None, due="", priority="", notes="", parent_id=None,
        remind=None, due_date=None, due_time=None, now=None, column=None):
    """Add a task. `due` is free text ("tomorrow 5pm", "2026-11-30 09:00",
    "friday"); `due_date`/`due_time` set them exactly instead. `column`
    puts it straight into a board column ("doing" / "in progress").
    Returns the new task. Raises ValueError for empty text or a bad
    parent/list/column."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Write what the task is")
    priority = normalize_priority(priority)
    col = normalize_column(column) if column else "todo"
    with _LOCK:
        tasks = all_tasks()
        parent = None
        if parent_id not in (None, "", 0):
            parent = next((t for t in tasks if t["id"] == int(parent_id)), None)
            if parent is None:
                raise ValueError(f"No task #{parent_id} to put a subtask under")
            if parent["parent_id"] is not None:          # one level deep
                parent = next((t for t in tasks if t["id"] == parent["parent_id"]), parent)
            list_id = parent["list_id"]
        elif list_id:
            found = find_list(list_id)
            if found is None:
                raise ValueError(f"No list called {list_id}")
            list_id = found["id"]
        else:
            list_id = default_list_id()
        if due_date is None and due_time is None:
            due_date, due_time = resolve_due(due, now)
        due_date, due_time = due_date or "", due_time or ""
        fields = dict(list_id=list_id, priority=priority, notes=(notes or "").strip(),
                      parent_id=parent["id"] if parent else None, due_time=due_time,
                      remind=bool(due_time) if remind is None else bool(remind),
                      reminded="", stage="doing" if col == "doing" else "",
                      order=_next_order(list_id, parent["id"] if parent else None, tasks))
        tid = _mem().add_task(text, due_date=due_date, **fields)
        if col == "done":
            _set_done(tid, True)
    _notify()
    return get(tid)


def update(task_id, **fields):
    """Change a task. Accepts text, notes, priority, list_id (id or name),
    due (free text; "" clears), due_date, due_time, remind, status/done.
    Returns the updated task, or None if it doesn't exist."""
    task = get(task_id)
    if task is None:
        return None
    changes = {}
    if "text" in fields:
        changes["text"] = (fields["text"] or "").strip()
        if not changes["text"]:
            raise ValueError("A task can't be empty")
    if "notes" in fields:
        changes["notes"] = (fields["notes"] or "").strip()
    if "priority" in fields:
        changes["priority"] = normalize_priority(fields["priority"])
    if "list_id" in fields and fields["list_id"]:
        found = find_list(fields["list_id"])
        if found is None:
            raise ValueError(f"No list called {fields['list_id']}")
        if found["id"] != task["list_id"]:
            changes["list_id"] = found["id"]
            changes["order"] = _next_order(found["id"], None)
            if task["parent_id"] is not None:
                changes["parent_id"] = None           # a moved subtask stands alone
    if "due" in fields:
        d, tm = resolve_due(fields["due"], fields.get("now"))
        changes["due_date"], changes["due_time"] = d, tm
    if "due_date" in fields:
        changes["due_date"] = fields["due_date"] or ""
    if "due_time" in fields:
        changes["due_time"] = fields["due_time"] or ""
    if "due_date" in changes or "due_time" in changes:
        changes["reminded"] = ""
        if "remind" not in fields:
            changes["remind"] = bool(changes.get("due_time", task["due_time"]))
    if "remind" in fields:
        changes["remind"] = bool(fields["remind"])
    done = fields.get("done")
    if "status" in fields:
        done = fields["status"] == "done"
    col = None
    if fields.get("column"):
        col = normalize_column(fields["column"])
        done = None
    with _LOCK:
        if changes:
            _mem().update_task(task["id"], **changes)
        if done is not None:
            _set_done(task["id"], bool(done))
        if col is not None:
            _apply_column(task["id"], col)
        if changes.get("list_id"):
            for sub in subtasks(task["id"]):
                _mem().update_task(sub["id"], list_id=changes["list_id"])
    _notify()
    return get(task["id"])


def _set_done(task_id, done):
    # done (or reopened) tasks leave "In progress": reopening lands in To do
    _mem().update_task(task_id, status="done" if done else "pending", stage="")
    task = get(task_id)
    if task is None:
        return
    if done and task["parent_id"] is None:
        # ticking a task off ticks off whatever is left under it
        for sub in subtasks(task_id):
            if sub["status"] != "done":
                _mem().update_task(sub["id"], status="done")
    if not done and task["parent_id"] is not None:
        parent = get(task["parent_id"])
        if parent and parent["status"] == "done":
            _mem().update_task(parent["id"], status="pending")


def _apply_column(task_id, col):
    task = get(task_id)
    if column(task) == col:
        return
    if col == "done":
        _set_done(task_id, True)
        return
    if task["status"] == "done":
        _set_done(task_id, False)
    _mem().update_task(task_id, stage="doing" if col == "doing" else "")


def set_column(task_id, col, before_id=None):
    """Move a task to a board column (todo | doing | done, or words like
    "in progress"), and optionally just above `before_id` among the tasks
    of its own list. Returns the task, or None if it doesn't exist."""
    col = normalize_column(col)
    with _LOCK:
        task = get(task_id)
        if task is None:
            return None
        _apply_column(task["id"], col)
        _place(task["id"], col, before_id)
    _notify()
    return get(task_id)


def _place(task_id, col, before_id):
    """Reorder after a board drop: right above `before_id` when it shares
    the list and parent, else after the last sibling already in `col`."""
    task = get(task_id)
    tasks = all_tasks()
    sibs = [t for t in tasks if t["list_id"] == task["list_id"]
            and t["parent_id"] == task["parent_id"] and t["id"] != task["id"]]
    sibs.sort(key=lambda t: t["order"])
    ids = [t["id"] for t in sibs]
    try:
        before = int(before_id) if before_id not in (None, "", -1) else None
    except (TypeError, ValueError):
        before = None
    if before is not None and before in ids:
        at = ids.index(before)
    else:
        same = [i for i, t in enumerate(sibs) if column(t) == col]
        if not same:
            return                                  # nothing to line up with
        at = same[-1] + 1
    sibs.insert(at, task)
    for i, t in enumerate(sibs):
        if t["order"] != float(i + 1):
            _mem().update_task(t["id"], order=float(i + 1))


def set_done(task_id, done=True):
    with _LOCK:
        if get(task_id) is None:
            return False
        _set_done(int(task_id), bool(done))
    _notify()
    return True


def delete(task_id):
    """Delete a task (and its subtasks). Returns how many went (0 = none)."""
    with _LOCK:
        task = get(task_id)
        if task is None:
            return 0
        n = 0
        for sub in subtasks(task["id"]):
            n += bool(_mem().delete_task(sub["id"]))
        n += bool(_mem().delete_task(task["id"]))
    _notify()
    return n


def clear_completed(list_id=None):
    """Delete every done task (in one list, or everywhere). Returns count."""
    with _LOCK:
        gone = [t for t in all_tasks() if t["status"] == "done"
                and (list_id is None or t["list_id"] == list_id)]
        for t in gone:
            _mem().delete_task(t["id"])
    _notify()
    return len(gone)


def move(task_id, to_index):
    """Reorder a task among its siblings (same list, same parent)."""
    with _LOCK:
        task = get(task_id)
        if task is None:
            return False
        sibs = [t for t in all_tasks() if t["list_id"] == task["list_id"]
                and t["parent_id"] == task["parent_id"] and t["id"] != task["id"]]
        sibs.sort(key=lambda t: t["order"])
        to_index = max(0, min(int(to_index), len(sibs)))
        sibs.insert(to_index, task)
        for i, t in enumerate(sibs):
            if t["order"] != float(i + 1):
                _mem().update_task(t["id"], order=float(i + 1))
    _notify()
    return True


def normalize_priority(value):
    v = (value or "").strip().lower()
    aliases = {"urgent": "high", "important": "high", "hi": "high", "1": "high",
               "p1": "high", "med": "medium", "normal": "medium", "2": "medium",
               "p2": "medium", "lo": "low", "3": "low", "p3": "low",
               "none": "", "no": "", "0": ""}
    v = aliases.get(v, v)
    if v not in PRIORITIES:
        raise ValueError("Priority is high, medium, low or none")
    return v


# ---------------------------------------------------------------------------
# finding tasks by what the user calls them
# ---------------------------------------------------------------------------
def find(which, status="pending"):
    """Tasks matching `which`: a number ("12" / "#12") is the id; otherwise
    an exact title, then a substring. status: pending | done | all."""
    which = (which or "").strip()
    tasks = all_tasks()
    if status != "all":
        tasks = [t for t in tasks if t["status"] == status]
    digits = which.lstrip("#")
    if digits.isdigit():
        return [t for t in tasks if t["id"] == int(digits)]
    low = which.lower()
    if not low:
        return tasks
    exact = [t for t in tasks if t["text"].strip().lower() == low]
    return exact or [t for t in tasks if low in t["text"].lower()]


# ---------------------------------------------------------------------------
# views (what the panel and list_tasks show)
# ---------------------------------------------------------------------------
def _today(now=None):
    return (now or datetime.datetime.now()).date()


def bucket(task, now=None):
    """overdue | today | tomorrow | week | later | nodate"""
    if not has_date(task):
        return "nodate"
    today = _today(now)
    day = datetime.date.fromisoformat(task["due_date"])
    if day < today:
        return "overdue"
    if day == today:
        if task["due_time"] and now is not None and task["status"] != "done":
            if task["due_time"] < now.strftime("%H:%M"):
                return "overdue"
        return "today"
    if day == today + datetime.timedelta(days=1):
        return "tomorrow"
    if day <= today + datetime.timedelta(days=7):
        return "week"
    return "later"


BUCKET_TITLES = {"overdue": "Overdue", "today": "Today", "tomorrow": "Tomorrow",
                 "week": "Next 7 days", "later": "Later", "nodate": "No date"}
BUCKET_ORDER = ("overdue", "today", "tomorrow", "week", "later", "nodate")


def _due_key(t):
    return (t["due_date"] if has_date(t) else "9999-99-99", t["due_time"] or "99:99",
            PRIORITY_RANK[t["priority"]], t["order"])


def view(name, show="active", now=None, tasks=None):
    """Top-level tasks for a view, as [(section_title, [task, ...])].

    name: "today" (overdue + due today), "planned" (anything with a date),
          "all", "completed", or "list:<id>".
    show: "active" | "done" | "all" (lists and "all" only).
    """
    now = now or datetime.datetime.now()
    tasks = all_tasks() if tasks is None else tasks
    top = [t for t in tasks if t["parent_id"] is None]
    if name == "completed":
        done = sorted((t for t in top if t["status"] == "done"),
                      key=lambda t: -(t.get("completed_at") or 0))
        return [("Completed", done)] if done else []
    if name in ("today", "planned"):
        keep = ("overdue", "today") if name == "today" else BUCKET_ORDER[:-1]
        pending = [t for t in top if t["status"] == "pending"
                   and bucket(t, now) in keep]
        sections = []
        for b in BUCKET_ORDER:
            items = sorted((t for t in pending if bucket(t, now) == b), key=_due_key)
            if items:
                sections.append((BUCKET_TITLES[b], items))
        return sections
    if name.startswith("list:"):
        list_id = name[5:]
        top = [t for t in top if t["list_id"] == list_id]
    elif name != "all":
        return []
    active = sorted((t for t in top if t["status"] == "pending"), key=lambda t: t["order"])
    done = sorted((t for t in top if t["status"] == "done"),
                  key=lambda t: -(t.get("completed_at") or 0))
    if name == "all" and show != "done":
        sections = []
        for item in lists():
            items = [t for t in active if t["list_id"] == item["id"]]
            if items:
                sections.append((item["name"], items))
        if show == "all" and done:
            sections.append(("Completed", done))
        return sections
    if show == "done":
        return [("Completed", done)] if done else []
    sections = [("", active)] if active else []
    if show == "all" and done:
        sections.append(("Completed", done))
    return sections


def board(name, now=None, tasks=None):
    """Top-level tasks for the kanban board: {"todo": [...], "doing": [...],
    "done": [...]}, filtered by the same views as view():

    today     open tasks overdue or due today; Done = ticked off today
    planned   tasks with a date
    all       everything
    completed Done only
    list:<id> everything in that list
    Open columns follow the list order (due date first in today/planned);
    Done is newest first.
    """
    now = now or datetime.datetime.now()
    tasks = all_tasks() if tasks is None else tasks
    top = [t for t in tasks if t["parent_id"] is None]
    today = _today(now)
    if name == "today":
        def keep(t):
            if t["status"] == "done":
                at = t.get("completed_at")
                return bool(at) and datetime.datetime.fromtimestamp(at).date() == today
            return bucket(t, now) in ("overdue", "today")
    elif name == "planned":
        def keep(t):
            return has_date(t)
    elif name == "completed":
        def keep(t):
            return t["status"] == "done"
    elif name.startswith("list:"):
        def keep(t, _id=name[5:]):
            return t["list_id"] == _id
    elif name == "all":
        def keep(t):
            return True
    else:
        return {c: [] for c in COLUMNS}
    rank = {item["id"]: i for i, item in enumerate(lists())}
    if name in ("today", "planned"):
        open_key = _due_key
    else:
        def open_key(t):
            return (rank.get(t["list_id"], 99), t["order"])
    out = {c: [] for c in COLUMNS}
    for t in top:
        if keep(t):
            out[column(t)].append(t)
    out["todo"].sort(key=open_key)
    out["doing"].sort(key=open_key)
    out["done"].sort(key=lambda t: -(t.get("completed_at") or 0))
    return out


def layout():
    """The panel's saved layout: "board" (default) or "list"."""
    try:
        data = _mem().kv_get(KV_PREFS, None)
    except Exception:  # noqa: BLE001
        data = None
    value = data.get("layout") if isinstance(data, dict) else None
    return value if value in LAYOUTS else "board"


def set_layout(value):
    if value not in LAYOUTS:
        raise ValueError("Layout is board or list")
    try:
        data = _mem().kv_get(KV_PREFS, None)
    except Exception:  # noqa: BLE001
        data = None
    data = dict(data) if isinstance(data, dict) else {}
    data["layout"] = value
    _mem().kv_set(KV_PREFS, data)


def counts(now=None, tasks=None):
    """Pending counts for the sidebar: {today, planned, all, completed,
    overdue, lists: {id: n}}."""
    now = now or datetime.datetime.now()
    tasks = all_tasks() if tasks is None else tasks
    top = [t for t in tasks if t["parent_id"] is None]
    pending = [t for t in top if t["status"] == "pending"]
    per = {i["id"]: 0 for i in lists()}
    for t in pending:
        per[t["list_id"]] = per.get(t["list_id"], 0) + 1
    buckets = [bucket(t, now) for t in pending]
    return {"today": sum(b in ("overdue", "today") for b in buckets),
            "overdue": buckets.count("overdue"),
            "planned": sum(b != "nodate" for b in buckets),
            "all": len(pending),
            "completed": sum(t["status"] == "done" for t in top),
            "doing": sum(t["stage"] == "doing" for t in pending),
            "lists": per}


# ---------------------------------------------------------------------------
# dates: "tomorrow 5pm" -> ("2026-11-24", "17:00")
# ---------------------------------------------------------------------------
_WEEKDAYS = {name.lower(): i for i, name in enumerate(calendar.day_name)}
_WEEKDAYS.update({name.lower(): i for i, name in enumerate(calendar.day_abbr)})
_WEEKDAYS.update({"tues": 1, "wednes": 2, "thur": 3, "thurs": 3})
_MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
_MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
_MONTHS["sept"] = 9

_TIME_AMPM = re.compile(r"\b(?:at\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)(?=\W|$)", re.I)
_TIME_24 = re.compile(r"\b(?:at\s+)?([01]?\d|2[0-3]):([0-5]\d)\b")
_TIME_AT = re.compile(r"\bat\s+(\d{1,2})\b(?![:/\-])")
_TIME_WORDS = {"noon": "12:00", "midday": "12:00", "midnight": "00:00",
               "morning": "09:00", "afternoon": "15:00", "evening": "18:00",
               "tonight": "20:00", "night": "20:00", "end of day": "17:00", "eod": "17:00"}
_IN = re.compile(r"\bin\s+(an?|\d+)\s*(min(?:ute)?s?|h(?:ou)?rs?|hours?|days?|weeks?|months?)\b", re.I)


def _extract_time(text):
    """(time "HH:MM" or "", text with the time removed)."""
    m = _TIME_AMPM.search(text)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if not (1 <= h <= 12 and 0 <= mi <= 59):
            raise ValueError(f"'{m.group(0).strip()}' isn't a time")
        pm = m.group(3).lower().startswith("p")
        h = (h % 12) + (12 if pm else 0)
        return f"{h:02d}:{mi:02d}", text[:m.start()] + " " + text[m.end():]
    m = _TIME_24.search(text)
    if m:
        return (f"{int(m.group(1)):02d}:{int(m.group(2)):02d}",
                text[:m.start()] + " " + text[m.end():])
    m = _TIME_AT.search(text)
    if m:
        h = int(m.group(1))
        if 1 <= h <= 7:
            h += 12                      # "at 5" means the afternoon
        if h > 23:
            raise ValueError(f"'{m.group(0)}' isn't a time")
        return f"{h:02d}:00", text[:m.start()] + " " + text[m.end():]
    low = text.lower()
    for word, hm in _TIME_WORDS.items():
        m = re.search(r"\b" + re.escape(word) + r"\b", low)
        if m:
            rest = text[:m.start()] + " " + text[m.end():]
            if word == "tonight":
                rest += " today"
            return hm, rest
    return "", text


def _add_months(day, n):
    month = day.month - 1 + n
    year = day.year + month // 12
    month = month % 12 + 1
    return day.replace(year=year, month=month,
                       day=min(day.day, calendar.monthrange(year, month)[1]))


def parse_due(text, now=None):
    """Free text -> (date "YYYY-MM-DD" or "", time "HH:MM" or "").

    Understands: today, tonight, tomorrow, day after tomorrow, weekdays
    ("friday", "next mon"), "in 2 hours / 3 days / a week", next week /
    month, ISO dates, "24 Nov", "Nov 24 2026", "24/11" (day first), and a
    time anywhere ("5pm", "17:30", "at 9", noon, morning ...). A time with
    no date means today (or tomorrow if that time has already passed).
    Raises ValueError when it can't make sense of it."""
    now = now or datetime.datetime.now()
    raw = (text or "").strip()
    if not raw:
        return "", ""
    s = " " + raw.replace(",", " ") + " "
    m = _IN.search(s)
    if m:
        n = 1 if m.group(1).lower() in ("a", "an") else int(m.group(1))
        unit = m.group(2).lower()
        if unit.startswith("min"):
            at = now + datetime.timedelta(minutes=n)
            return at.date().isoformat(), at.strftime("%H:%M")
        if unit.startswith("h"):
            at = now + datetime.timedelta(hours=n)
            return at.date().isoformat(), at.strftime("%H:%M")
        rest = s[:m.start()] + " " + s[m.end():]
        hm, _ = _extract_time(rest)
        today = now.date()
        if unit.startswith("day"):
            day = today + datetime.timedelta(days=n)
        elif unit.startswith("week"):
            day = today + datetime.timedelta(weeks=n)
        else:
            day = _add_months(today, n)
        return day.isoformat(), hm
    hm, rest = _extract_time(s)
    low = re.sub(r"\s+", " ", rest.lower()).strip()
    low = re.sub(r"^(on|by|due|for|this coming)\s+", "", low)
    today = now.date()
    day = None
    iso = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", low)
    slash = re.search(r"\b(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?\b", low)
    month_first = re.search(r"\b([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s+(\d{4}))?\b", low)
    day_first = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]{3,9})\.?(?:\s+(\d{4}))?\b", low)
    try:
        if low == "":
            day = None                     # only a time: today, or tomorrow if passed
        elif low in ("today", "now"):
            day = today
        elif "day after tomorrow" in low:
            day = today + datetime.timedelta(days=2)
        elif re.search(r"\b(tomorrow|tmrw|tmr|tomorow)\b", low):
            day = today + datetime.timedelta(days=1)
        elif re.search(r"\btoday\b", low):
            day = today
        elif re.search(r"\byesterday\b", low):
            day = today - datetime.timedelta(days=1)
        elif re.search(r"\bnext week\b", low):
            day = today + datetime.timedelta(days=7 - today.weekday())   # next Monday
        elif re.search(r"\b(this )?weekend\b", low):
            day = today + datetime.timedelta(days=(5 - today.weekday()) % 7)
        elif re.search(r"\bnext month\b", low):
            day = _add_months(today, 1).replace(day=1)
        elif iso:
            day = datetime.date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        elif month_first and month_first.group(1) in _MONTHS:
            year = int(month_first.group(3) or today.year)
            day = datetime.date(year, _MONTHS[month_first.group(1)], int(month_first.group(2)))
            if not month_first.group(3) and day < today:
                day = day.replace(year=year + 1)
        elif day_first and day_first.group(2) in _MONTHS:
            year = int(day_first.group(3) or today.year)
            day = datetime.date(year, _MONTHS[day_first.group(2)], int(day_first.group(1)))
            if not day_first.group(3) and day < today:
                day = day.replace(year=year + 1)
        elif slash:
            year = slash.group(3)
            year = int(year) + (2000 if year and len(year) == 2 else 0) if year else today.year
            day = datetime.date(year, int(slash.group(2)), int(slash.group(1)))
            if not slash.group(3) and day < today:
                day = day.replace(year=year + 1)
        else:
            # "friday" / "next fri" = the coming one; "this friday" on a
            # Friday = today, otherwise the same weekday next week.
            words = re.findall(r"[a-z]+", low)
            hit = next((w for w in words if w in _WEEKDAYS), None)
            if hit is not None:
                ahead = (_WEEKDAYS[hit] - today.weekday()) % 7
                if ahead == 0 and "this" not in words:
                    ahead = 7
                day = today + datetime.timedelta(days=ahead)
    except ValueError as exc:
        raise ValueError(f"'{raw}' isn't a real date ({exc})") from None
    if day is None:
        if hm:
            day = today if hm > now.strftime("%H:%M") else today + datetime.timedelta(days=1)
        else:
            raise ValueError(f"I couldn't read '{raw}' as a date")
    return day.isoformat(), hm


def resolve_due(text, now=None):
    """parse_due, but text it can't read is kept as is (an undated note,
    like the task list always stored it) instead of raising."""
    try:
        return parse_due(text, now)
    except ValueError:
        return (text or "").strip(), ""


# ---------------------------------------------------------------------------
# words for people (the tools, the panel's chips)
# ---------------------------------------------------------------------------
def use24h():
    try:
        data = _mem().kv_get("panel_clock", None) or {}
        return bool(data.get("use24h"))
    except Exception:  # noqa: BLE001
        return False


def fmt_time(hm, as24=None):
    if not hm:
        return ""
    h, m = (int(x) for x in hm.split(":"))
    if as24 if as24 is not None else use24h():
        return f"{h:02d}:{m:02d}"
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def fmt_due(task, now=None, as24=None):
    """'Today, 5:00 PM' / 'Tomorrow' / 'Fri 28 Nov' / 'Oct 10' (raw text)."""
    if not task.get("due_date"):
        return ""
    if not has_date(task):
        return task["due_date"]
    today = _today(now)
    day = datetime.date.fromisoformat(task["due_date"])
    delta = (day - today).days
    if delta == 0:
        label = "Today"
    elif delta == 1:
        label = "Tomorrow"
    elif delta == -1:
        label = "Yesterday"
    elif 1 < delta < 7:
        label = day.strftime("%A")
    else:
        label = f"{day.strftime('%a')} {day.day} {day.strftime('%b')}"
        if day.year != today.year:
            label += f" {day.year}"
    if task.get("due_time"):
        label += ", " + fmt_time(task["due_time"], as24)
    return label


def describe(task, now=None, with_list=True, tasks=None):
    """One line for Friday's tool results."""
    bits = []
    if task.get("stage") == "doing" and task["status"] == "pending":
        bits.append("in progress")
    if with_list:
        bits.append(list_name(task["list_id"]))
    due = fmt_due(task, now)
    if due:
        bits.append(("overdue since " if task["status"] == "pending"
                     and bucket(task, now) == "overdue" else "due ") + due)
    if task["priority"]:
        bits.append(f"{task['priority']} priority")
    if task["parent_id"] is None:
        subs = subtasks(task["id"], tasks)
        if subs:
            done = sum(s["status"] == "done" for s in subs)
            bits.append(f"{done}/{len(subs)} subtasks done")
    if task["notes"]:
        note = task["notes"].replace("\n", " ")
        bits.append("note: " + (note[:60] + "..." if len(note) > 60 else note))
    mark = "✓ " if task["status"] == "done" else ""
    tail = f" ({'; '.join(bits)})" if bits else ""
    return f"{mark}#{task['id']}: {task['text']}{tail}"


# ---------------------------------------------------------------------------
# reminders (the panel clock rings them -- friday_overlay.clock)
# ---------------------------------------------------------------------------
_reminder_state = {"minute": "", "dirty": True}


def due_reminders(now=None):
    """Tasks whose reminder time is now, as clock events
    {kind: "task", id, title, hour, minute}. Each rings once; ones missed
    while Friday wasn't running stay quiet (marked, not rung). Cheap to
    call every second: it only reads the store when the minute changes or
    a task changed."""
    now = now or datetime.datetime.now()
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if stamp == _reminder_state["minute"] and not _reminder_state["dirty"]:
        return []
    _reminder_state["minute"], _reminder_state["dirty"] = stamp, False
    events = []
    try:
        tasks = all_tasks()
    except Exception:  # noqa: BLE001 -- memory not ready: try next minute
        return []
    for t in tasks:
        if (t["status"] != "pending" or not t["remind"] or not t["due_time"]
                or not has_date(t)):
            continue
        when = f"{t['due_date']} {t['due_time']}"
        if when > stamp or t["reminded"] == when:
            continue
        try:
            _mem().update_task(t["id"], reminded=when)
        except Exception:  # noqa: BLE001
            continue
        if when == stamp:
            h, m = (int(x) for x in t["due_time"].split(":"))
            events.append({"kind": "task", "id": t["id"], "title": t["text"],
                           "hour": h, "minute": m})
    return events
