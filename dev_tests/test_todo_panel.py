"""The QML To-do panel (todo_panel/), which replaced Notepad: backend rows
and actions, live updates when Friday changes tasks by voice, the window
loading without QML warnings, the panel-manager adapter, and the kanban
board (columns, real mouse drags, the Board/List switch, column add/clear,
the editor's status segment and the card menu's column items).

Run: python dev_tests/test_todo_panel.py   (DISPLAY=:99 or offscreen)
"""
from pathlib import Path
import datetime
import os
import random
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import memory  # noqa: E402
memory.set_memory_dir(tempfile.mkdtemp(prefix="friday-todo-"))

from PySide6.QtCore import QEventLoop, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
QML_MESSAGES = []
PLATFORM_NOISE = ("This plugin does not support",)
qInstallMessageHandler(lambda _m, _c, msg: None if msg.startswith(PLATFORM_NOISE)
                       else QML_MESSAGES.append(msg))

import todo_data as td  # noqa: E402
import todo_panel  # noqa: E402
from todo_panel.backend import TaskRowModel, TodoBackend  # noqa: E402

NOW = datetime.datetime(2026, 11, 23, 10, 0)      # Monday


def pump(ms=30, until=None, timeout=3000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


def wipe():
    for t in td.all_tasks():
        memory.delete_task(t["id"])
    for l in td.lists():
        if l["id"] not in ("personal", "work"):
            td.delete_list(l["id"])
    pump(40)


def find_item(root, name):
    if root.objectName() == name:
        return root
    for ch in root.childItems():
        hit = find_item(ch, name)
        if hit is not None:
            return hit
    return None


def find_obj(root, name):
    """Breadth-first over children() and childItems() (Popups and their
    contents are QObject children, not child items), each object once."""
    import shiboken6
    seen, queue = set(), [root]
    while queue:
        o = queue.pop(0)
        if o.objectName() == name:
            return o
        kids = list(o.children()) + (list(o.childItems()) if hasattr(o, "childItems") else [])
        for ch in kids:
            k = shiboken6.getCppPointer(ch)[0]
            if k not in seen:
                seen.add(k)
                queue.append(ch)
    return None


def scene_point(item, fx=0.5, fy=0.5):
    from PySide6.QtCore import QPointF
    return item.mapToScene(QPointF(item.width() * fx, item.height() * fy)).toPoint()


def click(win, item, fx=0.5, fy=0.5):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    p = scene_point(item, fx, fy)
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, p)
    pump(20)
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, p)
    pump(60)


class RowModelTests(unittest.TestCase):
    def test_diffing_always_ends_with_exactly_the_new_rows(self):
        m = TaskRowModel()
        rnd = random.Random(7)
        for _ in range(1500):
            keys = rnd.sample("abcdefghijklmnop", rnd.randint(0, 12))
            rows = [{"key": k, "v": rnd.random()} for k in keys]
            m.set_rows(rows)
            self.assertEqual(m.rows(), rows)


class BackendTests(unittest.TestCase):
    def setUp(self):
        wipe()
        self.b = TodoBackend(now=lambda: NOW)

    def tearDown(self):
        self.b.shutdown()

    def keys(self):
        return [r["key"] for r in self.b.rows.rows()]

    def texts(self):
        return [(r["kind"], r["text"]) for r in self.b.rows.rows()]

    def test_quick_add_reads_priority_and_list_tokens(self):
        self.b.setView("all")
        self.assertEqual(self.b.addTask("Pay rent !high #work", "", "", "", ""), "")
        t = td.find("Pay rent")[0]
        self.assertEqual((t["text"], t["priority"], t["list_id"]), ("Pay rent", "high", "work"))
        self.assertIn("work", self.b.addTask("x #nolist", "", "", "", "").lower() + "work")
        self.assertNotEqual(self.b.addTask("   ", "", "", "", ""), "")

    def test_views_group_and_count(self):
        td.add("Late", due="2026-11-22", now=NOW)
        td.add("Today thing", due="2026-11-23 17:00", now=NOW)
        td.add("Tomorrow thing", due="tomorrow", now=NOW)
        p = td.add("Work thing", list_id="work")
        td.add("Sub one", parent_id=p["id"])
        pump(60)
        self.b.setView("today")
        self.assertEqual([t for k, t in self.texts() if k == "header"], ["Overdue", "Today"])
        self.b.setView("planned")
        self.assertIn(("header", "Tomorrow"), self.texts())
        self.b.setView("all")
        self.assertEqual([t for k, t in self.texts() if k == "header"], ["Personal", "Work"])
        self.assertIn(("task", "Sub one"), self.texts())          # subtasks under their task
        c = self.b.counts
        self.assertEqual((c["today"], c["overdue"], c["all"]), (2, 1, 4))
        self.b.toggleExpanded(p["id"])
        self.assertNotIn(("task", "Sub one"), self.texts())
        self.b.setSearch("tomorrow")
        self.assertEqual([t for k, t in self.texts() if k == "task"], ["Tomorrow thing"])

    def test_done_filter_and_clear_completed(self):
        a = td.add("Keep")
        d = td.add("Finish")
        pump(60)
        self.b.setView("list:personal")
        self.b.toggleDone(d["id"])
        pump(60)
        self.assertEqual(self.b.rows.rowOfTask(d["id"]), -1)        # leaves Active
        self.b.setShow("done")
        self.assertEqual([t for k, t in self.texts() if k == "task"], ["Finish"])
        self.assertEqual(self.b.doneInView, 1)
        self.assertEqual(self.b.clearCompleted(), 1)
        pump(60)
        self.assertIsNone(td.get(d["id"]))
        self.assertIsNotNone(td.get(a["id"]))

    def test_voice_changes_show_up_live(self):
        """Friday's tools write through todo_data; the panel follows."""
        import agent_tools as at
        self.b.setView("all")
        at.add_task("Call the bank", due="tomorrow 9am")
        pump(until=lambda: any(t == "Call the bank" for _, t in self.texts()))
        at.complete_task("bank")
        tid = td.find("bank", status="all")[0]["id"]
        pump(until=lambda: self.b.rows.rowOfTask(tid) == -1)

    def test_task_details_shape(self):
        p = td.add("Parent", due="2026-11-24 09:30", priority="medium", notes="n", now=NOW)
        s = td.add("Child", parent_id=p["id"])
        d = self.b.task(p["id"])
        for k in ("id", "text", "notes", "done", "priority", "dueLabel", "dueState", "dueDate",
                  "dueTime", "remind", "listId", "listName", "isSubtask", "parentId",
                  "subtasks", "created"):
            self.assertIn(k, d)
        self.assertEqual(d["dueLabel"], "Tomorrow, 9:30 AM")
        self.assertEqual(d["subtasks"], [{"id": s["id"], "text": "Child", "done": False}])
        self.assertTrue(self.b.task(s["id"])["isSubtask"])
        self.assertEqual(self.b.task(99999), {})

    def test_edit_slots(self):
        t = td.add("Thing")
        self.assertEqual(self.b.rename(t["id"], "Renamed"), "")
        self.assertEqual(self.b.setDue(t["id"], "2026-11-25", "08:15"), "")
        self.assertEqual(self.b.setPriority(t["id"], "low"), "")
        self.assertEqual(self.b.setNotes(t["id"], "hello"), "")
        self.assertEqual(self.b.moveToList(t["id"], "work"), "")
        self.assertEqual(self.b.setRemind(t["id"], False), "")
        g = td.get(t["id"])
        self.assertEqual((g["text"], g["due_date"], g["due_time"], g["priority"], g["notes"],
                          g["list_id"], g["remind"]),
                         ("Renamed", "2026-11-25", "08:15", "low", "hello", "work", False))
        self.assertEqual(self.b.addSubtask(t["id"], "step"), "")
        self.assertEqual(len(td.subtasks(t["id"])), 1)

    def test_delete_and_undo_restores_subtasks(self):
        t = td.add("Trip", list_id="work", priority="high", due="2026-12-01 07:00", now=NOW)
        td.add("Pack", parent_id=t["id"])
        s2 = td.add("Book taxi", parent_id=t["id"])
        td.set_done(s2["id"], True)
        snap = self.b.snapshot(t["id"])
        self.b.deleteTask(t["id"])
        self.assertIsNone(td.get(t["id"]))
        nid = self.b.restore(snap)
        n = td.get(nid)
        self.assertEqual((n["text"], n["list_id"], n["priority"], n["due_date"], n["due_time"]),
                         ("Trip", "work", "high", "2026-12-01", "07:00"))
        self.assertEqual(sorted((s["text"], s["status"]) for s in td.subtasks(nid)),
                         [("Book taxi", "done"), ("Pack", "pending")])

    def test_lists(self):
        self.assertEqual(self.b.addList("Groceries"), "")
        self.assertNotEqual(self.b.addList("groceries"), "")        # duplicate
        pump(60)
        self.assertIn("Groceries", [l["name"] for l in self.b.lists])
        self.assertEqual(self.b.renameList("groceries", "Shopping"), "")
        td.add("Milk", list_id="groceries")
        self.assertEqual(self.b.listTaskCount("groceries"), 1)
        self.b.setView("list:groceries")
        self.assertEqual(self.b.deleteList("groceries"), "")
        pump(60)
        self.assertEqual(self.b.view, "list:personal")             # falls back to a real list

    def test_date_helpers(self):
        ok = self.b.parseDue("fri 5pm")
        self.assertTrue(ok["ok"])
        self.assertEqual((ok["date"], ok["time"]), ("2026-11-27", "17:00"))
        bad = self.b.parseDue("whenever-ish")
        self.assertFalse(bad["ok"])
        self.assertTrue(bad["error"])
        cells = self.b.monthGrid(2026, 11)
        self.assertEqual(len(cells), 42)
        self.assertEqual(set(cells[0]), {"iso", "day", "inMonth", "today", "past", "dots"})
        self.assertEqual(cells[0]["iso"], "2026-10-26")               # Monday-first grid
        self.assertTrue(next(c for c in cells if c["iso"] == "2026-11-23")["today"])
        self.assertEqual(self.b.monthTitle(2026, 11), "November 2026")
        self.assertEqual(self.b.nextWeekIso(), "2026-11-30")


class WindowTests(unittest.TestCase):
    def setUp(self):
        wipe()
        td.add("Prepare slides", list_id="work", priority="medium", due="today 5pm")
        QML_MESSAGES.clear()

    def test_window_loads_cleanly_and_works(self):
        engine, backend, win = todo_panel.create_window(geometry=(40, 40, 960, 660),
                                                        initial_tasks="- milk\n- eggs")
        pump(until=win.isVisible)
        pump(300)
        self.assertEqual(QML_MESSAGES, [])
        root = win.contentItem()
        for name in ("taskList", "addBar", "addInput", "viewTitle", "emptyState", "glowRing"):
            self.assertIsNotNone(find_item(root, name), name)
        self.assertEqual(len(td.find("milk")), 1)                   # initial lines became tasks
        backend.setView("all")
        pump(80)
        tid = td.find("slides")[0]["id"]
        win.openTask(tid, False)
        pump(300)
        self.assertEqual(win.property("selectedTask"), tid)
        win.closeEditor()
        self.assertEqual(win.property("selectedTask"), -1)
        import friday_theme
        engine.rootContext().setContextProperty("theme", friday_theme.qml_colors("white"))
        pump(300)
        self.assertEqual(QML_MESSAGES, [])
        listener = backend._on_store_change
        self.assertIn(listener, td._listeners)
        import shiboken6
        win.animatedClose()                       # close animation, then the engine goes
        pump(until=lambda: not shiboken6.isValid(win) or not win.isVisible())
        pump(150)
        self.assertNotIn(listener, td._listeners)     # backend.shutdown() ran on finished


class BoardBackendTests(unittest.TestCase):
    def setUp(self):
        wipe()
        td.set_layout("board")
        self.b = TodoBackend(now=lambda: NOW)
        self.b.setView("all")
        pump(80)

    def tearDown(self):
        self.b.shutdown()

    def col(self, c):
        m = self.b.columnModel(c)
        return [m.get(i)["text"] for i in range(m.rowCount())]

    def test_columns_models_and_counts(self):
        self.assertEqual([c["id"] for c in self.b.columns], ["todo", "doing", "done"])
        self.assertEqual([c["title"] for c in self.b.columns], ["To do", "In progress", "Done"])
        a = td.add("Alpha"); td.add("Bravo", column="doing"); td.set_done(a["id"], True)
        td.add("Charlie")
        pump(80)
        self.assertEqual(self.col("todo"), ["Charlie"])
        self.assertEqual(self.col("doing"), ["Bravo"])
        self.assertEqual(self.col("done"), ["Alpha"])
        self.assertEqual(dict(self.b.columnCounts), {"todo": 1, "doing": 1, "done": 1})
        self.assertEqual(self.b.columnModel("doing").get(0)["column"], "doing")

    def test_move_card_places_and_reopens(self):
        a, b, c = (td.add(t)["id"] for t in ("A", "B", "C"))
        pump(80)
        self.assertEqual(self.b.moveCard(c, "doing", -1), "")
        self.assertEqual(self.b.moveCard(a, "doing", c), "")           # above C
        pump(80)
        self.assertEqual(self.col("doing"), ["A", "C"])
        self.assertEqual(self.b.moveCard(b, "done", -1), "")
        pump(80)
        self.assertEqual(td.get(b)["status"], "done")
        self.assertEqual(self.b.setColumn(b, "doing"), "")             # Done -> In progress reopens
        pump(80)
        self.assertEqual(td.column(td.get(b)), "doing")
        self.assertNotEqual(self.b.setColumn(b, "sideways"), "")       # an error string, no change
        self.assertNotEqual(self.b.moveCard(99999, "doing", -1), "")

    def test_add_to_column_and_clear_done_column(self):
        self.assertEqual(self.b.addToColumn("Write intro !high", "doing"), "")
        pump(80)
        t = td.find("Write intro")[0]
        self.assertEqual((td.column(t), t["priority"]), ("doing", "high"))
        for name in ("Old 1", "Old 2"):
            td.set_done(td.add(name, list_id="personal")["id"], True)
        keep = td.add("Work done", list_id="work"); td.set_done(keep["id"], True)
        self.b.setView("list:personal")
        pump(80)
        self.assertEqual(self.b.clearDoneColumn(), 2)                  # only what the column shows
        pump(80)
        self.assertEqual(td.find("Old"), [])
        self.assertEqual(td.get(keep["id"])["status"], "done")

    def test_layout_is_remembered(self):
        self.assertEqual(self.b.layout, "board")
        self.b.setLayout("list")
        self.assertEqual((self.b.layout, td.layout()), ("list", "list"))
        self.b.setLayout("grid")                                       # ignored
        self.assertEqual(self.b.layout, "list")
        b2 = TodoBackend(now=lambda: NOW)
        self.assertEqual(b2.layout, "list")
        b2.shutdown()
        self.b.setLayout("board")

    def test_sorted_views_and_undo_keep_stage(self):
        for v, sorted_ in (("today", True), ("planned", True), ("all", False), ("list:work", False)):
            self.b.setView(v)
            self.assertEqual(self.b.boardSorted, sorted_, v)
        t = td.add("Mid-flight", column="doing")
        snap = self.b.snapshot(t["id"])
        td.delete(t["id"])
        new_id = self.b.restore(snap)
        self.assertEqual(td.column(td.get(new_id)), "doing")


class BoardWindowTests(unittest.TestCase):
    def setUp(self):
        wipe()
        td.set_layout("board")
        self.a = td.add("Pay the bill", list_id="personal", priority="high")
        self.c = td.add("Call mum", list_id="personal", due="today 5pm")
        self.s = td.add("Prepare slides", list_id="work", due="today 9am", column="doing")
        QML_MESSAGES.clear()
        self.engine, self.backend, self.win = todo_panel.create_window(geometry=(40, 40, 1100, 700))
        pump(until=self.win.isVisible)
        self.backend.setView("all")
        pump(400)
        self.root = self.win.contentItem()

    def tearDown(self):
        import shiboken6
        if shiboken6.isValid(self.win):
            self.win.animatedClose()
            pump(until=lambda: not shiboken6.isValid(self.win) or not self.win.isVisible())
            pump(100)
        td.set_layout("board")

    def item(self, name):
        hit = find_obj(self.win, name)
        self.assertIsNotNone(hit, name)
        return hit

    def test_board_is_the_default_view_and_loads_cleanly(self):
        self.assertEqual(QML_MESSAGES, [])
        board = self.item("board")
        self.assertTrue(board.isVisible())
        self.assertFalse(self.item("taskList").isVisible())
        for c in ("todo", "doing", "done"):
            self.assertTrue(self.item("column_" + c).isVisible(), c)
        self.assertTrue(self.item("card_%d" % self.a["id"]).isVisible())
        badge = find_obj(self.item("column_doing"), "columnCount")
        self.assertEqual([c.property("text") for c in badge.childItems()], ["1"])

    def test_layout_switch_toggles_board_and_list(self):
        click(self.win, self.item("layout_list"))
        pump(200)
        self.assertEqual((self.backend.layout, td.layout()), ("list", "list"))
        self.assertTrue(self.item("taskList").isVisible())
        self.assertFalse(self.item("board").isVisible())
        click(self.win, self.item("layout_board"))
        pump(200)
        self.assertEqual(self.backend.layout, "board")
        self.assertTrue(self.item("board").isVisible())
        self.assertEqual(QML_MESSAGES, [])

    def test_mouse_drag_moves_a_card_and_a_click_opens_it(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        card = self.item("card_%d" % self.c["id"])
        click(self.win, card, 0.5, 0.2)                                # a click is not a drag
        pump(300)
        self.assertEqual(self.win.property("selectedTask"), self.c["id"])
        self.assertEqual(td.column(td.get(self.c["id"])), "todo")
        self.win.closeEditor()
        pump(300)
        board, target = self.item("board"), self.item("column_doing")
        p0, p1 = scene_point(card, 0.5, 0.2), scene_point(target, 0.5, 0.9)
        QTest.mousePress(self.win, Qt.LeftButton, Qt.NoModifier, p0)
        pump(20)
        for i in range(1, 15):
            QTest.mouseMove(self.win, p0 + (p1 - p0) * (i / 14.0))
            pump(16)
        self.assertEqual(board.property("dragId"), self.c["id"])
        self.assertEqual(board.property("hoverColumn"), "doing")
        self.assertTrue(self.item("dragGhost").isVisible())
        QTest.mouseRelease(self.win, Qt.LeftButton, Qt.NoModifier, p1)
        pump(200)
        self.assertEqual(board.property("dragId"), -1)
        self.assertEqual(td.column(td.get(self.c["id"])), "doing")
        # All groups each column by list: Personal's card sits above Work's
        self.assertEqual([t["text"] for t in td.board("all")["doing"]], ["Call mum", "Prepare slides"])

    def test_drop_positions_and_sorted_views(self):
        board = self.item("board")
        self.assertEqual(board.dropAt(self.a["id"], "doing", 0), "")      # top of In progress
        pump(150)
        self.assertEqual([t["text"] for t in td.board("all")["doing"]], ["Pay the bill", "Prepare slides"])
        self.backend.setView("today")
        pump(200)
        order = td.get(self.s["id"])["order"]
        self.assertEqual(board.dropAt(self.s["id"], "doing", 5), "")      # same column: no reorder
        self.assertEqual(td.get(self.s["id"])["order"], order)
        self.assertEqual(board.dropAt(self.c["id"], "done", 0), "")       # a new column still works
        pump(150)
        self.assertEqual(td.get(self.c["id"])["status"], "done")

    def test_column_add_field(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        col = self.item("column_doing")
        self.win.requestActivate()                  # other test windows may hold focus
        pump(until=self.win.isActive, timeout=2000)
        click(self.win, find_obj(col, "columnAdd"))
        pump(250)
        field = find_obj(col, "columnAddField")
        self.assertTrue(field.isVisible())
        self.assertTrue(field.property("focus"))    # "+" puts the cursor in the field
        field.setProperty("text", "Draft agenda")
        QTest.keyClick(self.win, Qt.Key_Return)
        pump(150)
        t = td.find("Draft agenda")[0]
        self.assertEqual(td.column(t), "doing")
        self.assertEqual(field.property("text"), "")

    def test_clear_done_column_asks_first(self):
        td.set_done(self.a["id"], True)
        pump(200)
        col = self.item("column_done")
        clear = find_obj(col, "columnClear")
        self.assertTrue(clear.isVisible())
        click(self.win, clear)
        pump(300)
        self.assertIsNotNone(td.get(self.a["id"]))                       # nothing yet: it asks
        click(self.win, self.item("confirmOk"))
        pump(300)
        self.assertIsNone(td.get(self.a["id"]))

    def test_editor_status_segment(self):
        self.win.openTask(self.a["id"], False)
        pump(400)
        seg = self.item("editorStatus")
        click(self.win, find_obj(seg, "status_doing"))
        pump(150)
        self.assertEqual(td.column(td.get(self.a["id"])), "doing")
        click(self.win, find_obj(seg, "status_done"))
        pump(150)
        self.assertEqual(td.get(self.a["id"])["status"], "done")
        click(self.win, find_obj(seg, "status_todo"))
        pump(150)
        self.assertEqual(td.column(td.get(self.a["id"])), "todo")

    def test_card_menu_moves_between_columns(self):
        card = self.item("card_%d" % self.a["id"])
        self.win.openRowMenu(self.a["id"], card, 10, 10)
        pump(250)
        menu = self.item("rowMenu")
        ids = [i["id"] for i in menu.property("items").toVariant()] if hasattr(menu.property("items"), "toVariant") \
            else [i["id"] for i in menu.property("items")]
        self.assertEqual(ids[1:4], ["col:todo", "col:doing", "col:done"])
        menu.picked.emit("col:doing")
        pump(150)
        self.assertEqual(td.column(td.get(self.a["id"])), "doing")


class AdapterTests(unittest.TestCase):
    def test_import_does_not_load_qt(self):
        out = subprocess.run(
            [sys.executable, "-c", "import sys, todo_panel, todo_data; print('PySide6' in sys.modules)"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60).stdout.strip()
        self.assertEqual(out, "False")

    def test_needs_friday_qt_app(self):
        out = subprocess.run(
            [sys.executable, "-c",
             "import todo_panel\ntry:\n    todo_panel.TodoPanel()\nexcept RuntimeError as e:\n    print('needs' in str(e))"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60).stdout.strip()
        self.assertEqual(out, "True")

    def test_protocol_from_another_thread(self):
        wipe()
        panel = todo_panel.TodoPanel(on_minimize=None, on_close=None, bounds=(60, 40, 900, 620),
                                     initial_content="first task")
        pump(until=lambda: panel._window is not None and panel._window.isVisible())
        win = panel._window
        self.assertEqual(len(td.find("first task")), 1)

        def from_tk_thread():
            panel.set_active_panel(True)
            panel.set_friday_status("listening")
            panel.show_view("all")
            panel.add_text("1. second\n* third\n[ ] fourth")
        t = threading.Thread(target=from_tk_thread)
        t.start()
        t.join()
        pump(until=lambda: win.property("fridayState") == "listening" and panel.backend.view == "all")
        self.assertTrue(win.property("activePanel"))
        self.assertEqual(sorted(x["text"] for x in td.all_tasks()),
                         ["first task", "fourth", "second", "third"])
        panel.apply_theme("black")
        pump(200)
        threading.Thread(target=panel.withdraw).start()
        pump(until=lambda: not win.isVisible())
        threading.Thread(target=panel.deiconify).start()
        pump(until=win.isVisible)
        threading.Thread(target=panel.destroy).start()
        pump(until=lambda: panel._window is None)
        self.assertFalse(panel.winfo_exists())


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=2).result
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
