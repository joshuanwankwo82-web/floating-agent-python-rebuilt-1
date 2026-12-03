"""The To-do window's backend: TodoBackend (the QObject QML talks to) and
TaskRowModel (the flat row list the list view draws; the kanban board uses
one per column -- To do / In progress / Done).

All task logic lives in todo_data.py; this module only shapes it for the
view. Friday's tools change the same store from other threads -- the
store's listener posts a refresh here, so the open window updates live.
"""
import calendar
import datetime
import difflib
import re

from PySide6.QtCore import (QAbstractListModel, QByteArray, QModelIndex, QObject,
                            Property, Qt, QTimer, Signal, Slot)

import todo_data as td

VIEW_TITLES = {"today": "Today", "planned": "Planned", "all": "All tasks",
               "completed": "Completed"}

ROLES = ("kind", "key", "taskId", "text", "done", "depth", "priority", "dueLabel",
         "dueState", "listName", "listId", "hasNotes", "notes", "subCount", "subDone",
         "expanded", "remind", "headerCount", "canDrag", "sibIndex", "sibCount",
         "parentId", "lastChild", "column")


class TaskRowModel(QAbstractListModel):
    """Rows: {kind: header|task|add_sub, ...ROLES}. set_rows() applies the
    smallest set of inserts/removes/changes, so the ListView animates
    instead of jumping back to the top."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._role_ids = {Qt.UserRole + 1 + i: name.encode() for i, name in enumerate(ROLES)}
        self._by_name = {v.decode(): k for k, v in self._role_ids.items()}

    def roleNames(self):
        return {k: QByteArray(v) for k, v in self._role_ids.items()}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        name = self._role_ids.get(role)
        if name is None:
            return None
        return self._rows[index.row()].get(name.decode())

    @Slot(int, result="QVariantMap")
    def get(self, row):
        return dict(self._rows[row]) if 0 <= row < len(self._rows) else {}

    @Slot(int, result=int)
    def rowOfTask(self, task_id):
        for i, r in enumerate(self._rows):
            if r["kind"] == "task" and r["taskId"] == task_id:
                return i
        return -1

    def rows(self):
        return list(self._rows)

    def set_rows(self, new):
        old_keys = [r["key"] for r in self._rows]
        new_keys = [r["key"] for r in new]
        if old_keys == new_keys:
            for i, r in enumerate(new):
                if r != self._rows[i]:
                    self._rows[i] = r
                    idx = self.index(i, 0)
                    self.dataChanged.emit(idx, idx)
            return
        ops = difflib.SequenceMatcher(a=old_keys, b=new_keys, autojunk=False).get_opcodes()
        offset = 0
        for tag, i1, i2, j1, j2 in ops:
            if tag == "equal":
                for k in range(i2 - i1):
                    pos, r = i1 + offset + k, new[j1 + k]
                    if self._rows[pos] != r:
                        self._rows[pos] = r
                        idx = self.index(pos, 0)
                        self.dataChanged.emit(idx, idx)
                continue
            start = i1 + offset           # same spot for the remove and the insert
            if tag in ("delete", "replace"):
                self.beginRemoveRows(QModelIndex(), start, start + (i2 - i1) - 1)
                del self._rows[start:start + (i2 - i1)]
                self.endRemoveRows()
                offset -= (i2 - i1)
            if tag in ("insert", "replace"):
                self.beginInsertRows(QModelIndex(), start, start + (j2 - j1) - 1)
                self._rows[start:start] = [dict(r) for r in new[j1:j2]]
                self.endInsertRows()
                offset += (j2 - j1)
        assert [r["key"] for r in self._rows] == new_keys, "row diff went wrong"


def _due_state(task, now):
    if not td.has_date(task):
        return "text" if task["due_date"] else ""
    if task["status"] == "done":
        return "done"
    b = td.bucket(task, now)
    return {"overdue": "overdue", "today": "today", "tomorrow": "soon"}.get(b, "later")


_INLINE_PRIORITY = re.compile(r"(?:^|\s)!(high|medium|med|low|1|2|3|!!|!)(?=\s|$)", re.I)
_INLINE_LIST = re.compile(r"(?:^|\s)#([\w-]+)(?=\s|$)")


class TodoBackend(QObject):
    viewChanged = Signal()
    dataChanged = Signal()
    notice = Signal(str, str)
    taskAdded = Signal(int)
    layoutChanged = Signal()
    _external = Signal()                # any thread -> GUI thread

    def __init__(self, parent=None, now=None):
        super().__init__(parent)
        self._now = now or datetime.datetime.now
        self._view = "today"
        self._show = "active"
        self._search = ""
        self._collapsed = set()
        self._lists = []
        self._counts = {}
        self._model = TaskRowModel(self)
        self._columns = {c: TaskRowModel(self) for c in td.COLUMNS}
        self._column_ids = {c: [] for c in td.COLUMNS}
        self._layout = td.layout()
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(15)
        self._debounce.timeout.connect(self.refresh)
        self._external.connect(self._debounce.start)
        self._minute = QTimer(self)             # overdue/today labels age
        self._minute.setInterval(30_000)
        self._minute.timeout.connect(self.refresh)
        self._minute.start()
        td.add_listener(self._on_store_change)
        if td.counts(self._now())["today"] == 0:
            self._view = "list:" + td.default_list_id()
        self.refresh()

    # ---- live updates ------------------------------------------------------
    def _on_store_change(self):
        try:
            self._external.emit()
        except RuntimeError:          # window already gone
            td.remove_listener(self._on_store_change)

    def shutdown(self):
        td.remove_listener(self._on_store_change)
        self._minute.stop()
        self._debounce.stop()

    @Slot()
    def refresh(self):
        now = self._now()
        tasks = td.all_tasks()
        self._lists = td.lists()
        known = {i["id"] for i in self._lists}
        if self._view.startswith("list:") and self._view[5:] not in known:
            self._view = "list:" + self._lists[0]["id"]
            self.viewChanged.emit()
        self._counts = td.counts(now, tasks)
        self._model.set_rows(self._build_rows(tasks, now))
        self._build_board(tasks, now)
        self.dataChanged.emit()

    def _build_board(self, tasks, now):
        cols = td.board(self._view, now=now, tasks=tasks)
        q = self._search.strip().lower()
        names = {i["id"]: i["name"] for i in self._lists}
        subs_of = {}
        for t in tasks:
            if t["parent_id"] is not None:
                subs_of.setdefault(t["parent_id"], []).append(t)
        show_list = not self._view.startswith("list:")
        for c in td.COLUMNS:
            items = cols[c]
            if q:
                items = [t for t in items if q in t["text"].lower() or q in t["notes"].lower()
                         or any(q in s["text"].lower() for s in subs_of.get(t["id"], []))]
            self._column_ids[c] = [t["id"] for t in items]
            self._columns[c].set_rows([self._task_row(
                t, now, depth=0, names=names, show_list=show_list,
                subs=subs_of.get(t["id"], []), expanded=False, can_drag=True,
                sib_index=k, sib_count=len(items)) for k, t in enumerate(items)])

    def _build_rows(self, tasks, now):
        name = self._view
        is_list = name.startswith("list:")
        show = self._show if (is_list or name == "all") else "active"
        sections = td.view(name, show=show, now=now, tasks=tasks)
        q = self._search.strip().lower()
        names = {i["id"]: i["name"] for i in self._lists}
        subs_of = {}
        for t in tasks:
            if t["parent_id"] is not None:
                subs_of.setdefault(t["parent_id"], []).append(t)
        for v in subs_of.values():
            v.sort(key=lambda t: t["order"])
        rows = []
        for title, items in sections:
            if q:
                items = [t for t in items if q in t["text"].lower() or q in t["notes"].lower()
                         or any(q in s["text"].lower() for s in subs_of.get(t["id"], []))]
            if not items:
                continue
            if title:
                rows.append(self._header(title, len(items)))
            active_sibs = [t for t in items if t["status"] == "pending"]
            for t in items:
                subs = subs_of.get(t["id"], [])
                expanded = t["id"] not in self._collapsed
                can_drag = (is_list and not q and t["status"] == "pending")
                rows.append(self._task_row(
                    t, now, depth=0, names=names, show_list=not is_list and name != "all",
                    subs=subs, expanded=expanded, can_drag=can_drag,
                    sib_index=active_sibs.index(t) if t in active_sibs else -1,
                    sib_count=len(active_sibs)))
                if subs and expanded:
                    # done subtasks stay visible (struck through) under their task
                    visible = subs
                    for k, s in enumerate(visible):
                        rows.append(self._task_row(
                            s, now, depth=1, names=names, show_list=False, subs=[],
                            expanded=False, can_drag=not q and s["status"] == "pending",
                            sib_index=k, sib_count=len(visible),
                            last=(k == len(visible) - 1)))
        return rows

    @staticmethod
    def _header(title, count):
        row = {r: "" for r in ROLES}
        row.update(kind="header", key="h:" + title, text=title, headerCount=count,
                   taskId=-1, done=False, depth=0, hasNotes=False, subCount=0, subDone=0,
                   expanded=False, remind=False, canDrag=False, sibIndex=-1, sibCount=0,
                   parentId=-1, lastChild=False)
        return row

    def _task_row(self, t, now, depth, names, show_list, subs, expanded, can_drag,
                  sib_index, sib_count, last=False):
        return {
            "kind": "task", "key": f"t:{t['id']}", "taskId": t["id"], "text": t["text"],
            "done": t["status"] == "done", "depth": depth, "priority": t["priority"],
            "dueLabel": td.fmt_due(t, now), "dueState": _due_state(t, now),
            "listName": names.get(t["list_id"], "") if show_list else "",
            "listId": t["list_id"], "hasNotes": bool(t["notes"]),
            "notes": t["notes"][:140],
            "subCount": len(subs), "subDone": sum(s["status"] == "done" for s in subs),
            "expanded": expanded, "remind": bool(t["remind"] and t["due_time"]
                                                 and td.has_date(t)),
            "headerCount": 0, "canDrag": can_drag, "sibIndex": sib_index,
            "sibCount": sib_count, "parentId": t["parent_id"] if t["parent_id"] else -1,
            "lastChild": last, "column": td.column(t),
        }

    # ---- properties ----------------------------------------------------------
    @Property(QObject, constant=True)
    def rows(self):
        return self._model

    @Property(str, notify=viewChanged)
    def view(self):
        return self._view

    @Property(str, notify=layoutChanged)
    def layout(self):
        """"board" (kanban, the default) or "list"; remembered."""
        return self._layout

    @Property("QVariantList", constant=True)
    def columns(self):
        return [{"id": c, "title": td.COLUMN_TITLES[c]} for c in td.COLUMNS]

    @Slot(str, result=QObject)
    def columnModel(self, column):
        return self._columns.get(column)

    @Property("QVariantMap", notify=dataChanged)
    def columnCounts(self):
        return {c: len(self._column_ids[c]) for c in td.COLUMNS}

    @Property(str, notify=viewChanged)
    def show(self):
        return self._show

    @Property(str, notify=viewChanged)
    def search(self):
        return self._search

    @Property(bool, notify=viewChanged)
    def isListView(self):
        return self._view.startswith("list:")

    @Property(bool, notify=viewChanged)
    def boardSorted(self):
        """Today and Planned order cards by due time, so a board drop there
        only changes the column; manual order lives in All and the lists."""
        return self._view in ("today", "planned")

    @Property(bool, notify=viewChanged)
    def canFilter(self):
        return self._view.startswith("list:") or self._view == "all"

    @Property(str, notify=viewChanged)
    def currentListId(self):
        return self._view[5:] if self._view.startswith("list:") else ""

    @Property(str, notify=dataChanged)
    def viewTitle(self):
        if self._view.startswith("list:"):
            return td.list_name(self._view[5:])
        return VIEW_TITLES.get(self._view, "To-do")

    @Property(str, notify=dataChanged)
    def viewSubtitle(self):
        now = self._now()
        c = self._counts or {}
        if self._view == "today":
            date = f"{now.strftime('%A')}, {now.day} {now.strftime('%B')}"
            od = c.get("overdue", 0)
            return date + (f" \u00b7 {od} overdue" if od else "")
        if self._view == "completed":
            n = c.get("completed", 0)
            return f"{n} done" if n else "Nothing ticked off yet"
        if self._view == "planned":
            n = c.get("planned", 0)
            return f"{n} with a due date"
        if self._view == "all":
            return f"{c.get('all', 0)} open across {len(self._lists)} lists"
        n = (c.get("lists") or {}).get(self._view[5:], 0)
        return f"{n} open" if n else "All clear"

    @Property("QVariantList", notify=dataChanged)
    def lists(self):
        per = (self._counts or {}).get("lists", {})
        return [{"id": i["id"], "name": i["name"], "count": per.get(i["id"], 0)}
                for i in self._lists]

    @Property("QVariantMap", notify=dataChanged)
    def counts(self):
        c = dict(self._counts or {})
        c.pop("lists", None)
        return c

    @Property(int, notify=dataChanged)
    def doneInView(self):
        """Done tasks the 'Clear completed' button would remove here."""
        tasks = [t for t in td.all_tasks() if t["status"] == "done" and t["parent_id"] is None]
        if self._view.startswith("list:"):
            return sum(t["list_id"] == self._view[5:] for t in tasks)
        return len(tasks) if self._view in ("all", "completed") else 0

    @Property(bool, notify=dataChanged)
    def use24h(self):
        return td.use24h()

    # ---- navigation ------------------------------------------------------------
    @Slot(str)
    def setLayout(self, value):
        if value in td.LAYOUTS and value != self._layout:
            self._layout = value
            try:
                td.set_layout(value)
            except Exception:  # noqa: BLE001 -- keep working even if saving fails
                pass
            self.layoutChanged.emit()

    @Slot(str)
    def setView(self, name):
        if name not in td.VIEWS and not name.startswith("list:"):
            return
        if name != self._view:
            self._view = name
            self._show = "active"
            self.viewChanged.emit()
            self.refresh()

    @Slot(str)
    def setShow(self, show):
        if show in ("active", "done", "all") and show != self._show:
            self._show = show
            self.viewChanged.emit()
            self.refresh()

    @Slot(str)
    def setSearch(self, text):
        text = text or ""
        if text != self._search:
            self._search = text
            self.viewChanged.emit()
            self.refresh()

    @Slot(int)
    def toggleExpanded(self, task_id):
        self._collapsed ^= {task_id}
        self.refresh()

    # ---- tasks -------------------------------------------------------------------
    def _guard(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs), ""
        except ValueError as exc:
            return None, str(exc)
        except Exception as exc:  # noqa: BLE001 -- show, never crash the window
            return None, f"Something went wrong: {exc}"

    @Slot(str, str, str, str, str, result=str)
    def addTask(self, text, due_date, due_time, priority, list_id):
        """Quick add. `text` may carry "!high" and "#work" tokens; due
        date/time come from the add bar's chips (ISO / HH:MM or ""). With
        no chip, a smart view supplies a sensible default (Today -> today).
        Returns "" or an error to show."""
        text = text or ""
        m = _INLINE_PRIORITY.search(text)
        if m and not priority:
            tok = m.group(1).lower()
            priority = {"!!": "high", "1": "high", "!": "medium", "2": "medium", "med": "medium",
                        "3": "low"}.get(tok, tok)
            text = (text[:m.start()] + " " + text[m.end():])
        m = _INLINE_LIST.search(text)
        if m and not list_id:
            found = td.find_list(m.group(1).replace("-", " ")) or td.find_list(m.group(1))
            if found:
                list_id = found["id"]
                text = (text[:m.start()] + " " + text[m.end():])
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return "Write what the task is"
        if not list_id:
            list_id = self.currentListId or td.default_list_id()
        if not due_date and self._view == "today":
            due_date = self._now().date().isoformat()
        task, err = self._guard(td.add, text, list_id=list_id, priority=priority or "",
                                due_date=due_date or "", due_time=due_time or "")
        if task:
            self.taskAdded.emit(task["id"])
        return err

    @Slot(int, str, result=str)
    def addSubtask(self, parent_id, text):
        if parent_id in self._collapsed:
            self._collapsed.discard(parent_id)
        task, err = self._guard(td.add, text, parent_id=parent_id)
        if task:
            self.taskAdded.emit(task["id"])
        return err

    @Slot(int)
    def toggleDone(self, task_id):
        t = td.get(task_id)
        if t:
            td.set_done(task_id, t["status"] != "done")

    @Slot(int, str, result=str)
    def rename(self, task_id, text):
        return self._guard(td.update, task_id, text=text)[1]

    @Slot(int, str, str, result=str)
    def setDue(self, task_id, due_date, due_time):
        return self._guard(td.update, task_id, due_date=due_date or "",
                           due_time=(due_time or "") if due_date else "")[1]

    @Slot(int, str, result=str)
    def setPriority(self, task_id, priority):
        return self._guard(td.update, task_id, priority=priority)[1]

    @Slot(int, str, result=str)
    def setNotes(self, task_id, notes):
        return self._guard(td.update, task_id, notes=notes)[1]

    @Slot(int, bool, result=str)
    def setRemind(self, task_id, on):
        return self._guard(td.update, task_id, remind=bool(on))[1]

    @Slot(int, str, result=str)
    def moveToList(self, task_id, list_id):
        return self._guard(td.update, task_id, list_id=list_id)[1]

    @Slot(int)
    def deleteTask(self, task_id):
        td.delete(task_id)

    @Slot(int, result="QVariantMap")
    def snapshot(self, task_id):
        """What restore() needs to bring a deleted task (and its subtasks)
        back -- taken just before deleting, for the toast's Undo."""
        t = td.get(task_id)
        if not t:
            return {}
        keep = ("text", "list_id", "priority", "notes", "due_date", "due_time",
                "remind", "status", "parent_id", "stage")
        snap = {k: t[k] for k in keep}
        snap["parent_id"] = t["parent_id"] or 0
        snap["subtasks"] = [{"text": s["text"], "status": s["status"]}
                            for s in td.subtasks(task_id)]
        return snap

    @Slot("QVariantMap", result=int)
    def restore(self, snap):
        """Re-create a task from snapshot() (it gets a new number)."""
        if not snap or not snap.get("text"):
            return -1
        parent = int(snap.get("parent_id") or 0) or None
        if parent is not None and td.get(parent) is None:
            parent = None
        task, err = self._guard(
            td.add, snap["text"], list_id=snap.get("list_id") or None,
            priority=snap.get("priority") or "", notes=snap.get("notes") or "",
            parent_id=parent, due_date=snap.get("due_date") or "",
            due_time=snap.get("due_time") or "", remind=bool(snap.get("remind")))
        if not task:
            self.notice.emit("Couldn't undo", err)
            return -1
        for sub in snap.get("subtasks") or []:
            made, _ = self._guard(td.add, sub.get("text", ""), parent_id=task["id"])
            if made and sub.get("status") == "done":
                td.set_done(made["id"], True)
        if snap.get("status") == "done":
            td.set_done(task["id"], True)
        elif snap.get("stage") == "doing":
            td.set_column(task["id"], "doing")
        return task["id"]

    @Slot(int, int)
    def moveTask(self, task_id, to_index):
        td.move(task_id, to_index)

    # ---- board ---------------------------------------------------------------------
    @Slot(int, str, int, result=str)
    def moveCard(self, task_id, column, before_id):
        """A board drop: put the task in `column` (todo/doing/done), right
        above card `before_id` (-1 = the end of the column)."""
        moved, err = self._guard(td.set_column, task_id, column,
                                 before_id if before_id >= 0 else None)
        return err or ("" if moved else "That task no longer exists")

    @Slot(int, str, result=str)
    def setColumn(self, task_id, column):
        moved, err = self._guard(td.set_column, task_id, column)
        return err or ("" if moved else "That task no longer exists")

    @Slot(str, str, result=str)
    def addToColumn(self, text, column):
        """A column's own "+ Add": like the add bar, then into `column`."""
        before = set(t["id"] for t in td.all_tasks())
        err = self.addTask(text, "", "", "", "")
        if err:
            return err
        made = [t for t in td.all_tasks() if t["id"] not in before]
        if made and column != "todo":
            return self._guard(td.set_column, made[0]["id"], column)[1]
        return ""

    @Slot(result=int)
    def clearDoneColumn(self):
        """Delete exactly the cards the Done column shows."""
        ids = list(self._column_ids["done"])
        for tid in ids:
            td.delete(tid)
        return len(ids)

    @Slot(result=int)
    def clearCompleted(self):
        if self._view.startswith("list:"):
            return td.clear_completed(self._view[5:])
        return td.clear_completed()

    @Slot(int, result="QVariantMap")
    def task(self, task_id):
        """Everything the task editor shows."""
        t = td.get(task_id)
        if not t:
            return {}
        now = self._now()
        subs = td.subtasks(task_id)
        return {
            "id": t["id"], "text": t["text"], "notes": t["notes"],
            "done": t["status"] == "done", "priority": t["priority"],
            "column": td.column(t),
            "listId": t["list_id"], "listName": td.list_name(t["list_id"]),
            "dueDate": t["due_date"] if td.has_date(t) else "",
            "dueText": "" if td.has_date(t) else t["due_date"],
            "dueTime": t["due_time"], "dueLabel": td.fmt_due(t, now),
            "dueState": _due_state(t, now), "remind": t["remind"],
            "isSubtask": t["parent_id"] is not None,
            "parentId": t["parent_id"] or -1,
            "created": datetime.datetime.fromtimestamp(t.get("created_at") or 0)
            .strftime("%d %b %Y"),
            "subtasks": [{"id": s["id"], "text": s["text"], "done": s["status"] == "done"}
                         for s in subs],
        }

    # ---- lists ---------------------------------------------------------------------
    @Slot(str, result=str)
    def addList(self, name):
        made, err = self._guard(td.add_list, name)
        if made:
            self.setView("list:" + made["id"])
        return err

    @Slot(str, str, result=str)
    def renameList(self, list_id, name):
        return self._guard(td.rename_list, list_id, name)[1]

    @Slot(str, result=str)
    def deleteList(self, list_id):
        n, err = self._guard(td.delete_list, list_id)
        return err

    @Slot(str, result=int)
    def listTaskCount(self, list_id):
        return sum(t["list_id"] == list_id for t in td.all_tasks())

    @Slot(str, int)
    def moveList(self, list_id, to_index):
        td.move_list(list_id, to_index)

    # ---- dates for the pickers ----------------------------------------------------
    @Slot(str, result="QVariantMap")
    def parseDue(self, text):
        """Preview for the date box: {ok, date, time, label, error}."""
        text = (text or "").strip()
        if not text:
            return {"ok": True, "date": "", "time": "", "label": "", "error": ""}
        try:
            d, tm = td.parse_due(text, self._now())
        except ValueError as exc:
            return {"ok": False, "date": "", "time": "", "label": "", "error": str(exc)}
        return {"ok": True, "date": d, "time": tm, "error": "",
                "label": td.fmt_due({"due_date": d, "due_time": tm}, self._now())}

    @Slot(str, str, result=str)
    def dueLabel(self, due_date, due_time):
        return td.fmt_due({"due_date": due_date or "", "due_time": due_time or ""}, self._now())

    @Slot(str, result=str)
    def fmtTime(self, hm):
        return td.fmt_time(hm)

    @Slot(result=str)
    def todayIso(self):
        return self._now().date().isoformat()

    @Slot(int, int, result="QVariantList")
    def monthGrid(self, year, month):
        """42 cells (Monday first): {iso, day, inMonth, today, dots}."""
        today = self._now().date()
        first = datetime.date(year, month, 1)
        start = first - datetime.timedelta(days=first.weekday())
        due_days = {}
        for t in td.all_tasks():
            if t["status"] == "pending" and td.has_date(t):
                due_days[t["due_date"]] = due_days.get(t["due_date"], 0) + 1
        cells = []
        for i in range(42):
            d = start + datetime.timedelta(days=i)
            iso = d.isoformat()
            cells.append({"iso": iso, "day": d.day, "inMonth": d.month == month,
                          "today": d == today, "dots": min(3, due_days.get(iso, 0)),
                          "past": d < today})
        return cells

    @Slot(int, int, result=str)
    def monthTitle(self, year, month):
        return f"{calendar.month_name[month]} {year}"

    @Slot(str, int, result=str)
    def shiftDate(self, iso, days):
        base = datetime.date.fromisoformat(iso) if iso else self._now().date()
        return (base + datetime.timedelta(days=days)).isoformat()

    @Slot(result=str)
    def nextWeekIso(self):
        today = self._now().date()
        return (today + datetime.timedelta(days=7 - today.weekday())).isoformat()
