"""Arrows face the middle of the screen: with Friday's circle on the right
half, the right-click menu's submenu arrows and the pills' restore chevron
sit on the left and point left (submenus and the two-IDE peek open left);
on the left half it's the other way round. The pill stack also stays on
screen near an edge.

Run with:  DISPLAY=:99 python dev_tests/test_arrow_side.py
"""
import os
import queue
import sys
import tempfile
import threading
import time
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["FRIDAY_MEMORY_PATH"] = _TMP

import friday_theme  # noqa: E402

friday_theme.set_path(os.path.join(_TMP, "theme.json"))

from PySide6.QtCore import QPoint, Qt, QtMsgType, qInstallMessageHandler  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QML_WARNINGS = []


def _qt_messages(kind, _ctx, text):
    if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg) and ".qml" in text:
        QML_WARNINGS.append(text)


qInstallMessageHandler(_qt_messages)


class FakeTk:
    def __init__(self):
        self.q = queue.Queue()
        threading.Thread(target=self._loop, daemon=True).start()

    def after(self, _ms, fn):
        self.q.put(fn)

    def _loop(self):
        while True:
            fn = self.q.get()
            if fn is None:
                return
            fn()


def find_texts(item, out):
    for child in item.childItems():
        if child.metaObject().className().startswith("QQuickText"):
            out.append(child)
        find_texts(child, out)
    return out


class SideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        import memory
        memory.set_memory_dir(_TMP)
        import agent_overlay as ov
        from friday_overlay import pills
        cls.ov, cls.pills = ov, pills
        cls.circle = ov.CircleOverlay()
        cls.circle.show()
        cls.pump(0.5)
        tk = FakeTk()
        made = {}

        def build():
            made["a"] = pills.MinimizedPill(tk, "To-do", None, (0, 0), slot=0)
        tk.after(0, build)
        cls.pump(0.8)
        cls.pill = made["a"]
        cls.area = cls.app.primaryScreen().availableGeometry()

    @classmethod
    def tearDownClass(cls):
        cls.pill.destroy()
        cls.pump(0.4)
        cls.circle.close()
        cls.pump(0.1)

    @classmethod
    def pump(cls, secs=0.45):
        end = time.time() + secs
        while time.time() < end:
            cls.app.processEvents()
            time.sleep(0.01)

    def put_circle(self, side):
        a = self.area
        x = a.right() - self.circle.width() - 10 if side == "right" else a.left() + 10
        self.circle.move(x, a.top() + 16)
        self.pump(0.6)

    def chevron_and_name(self):
        win = self.pills.controller().window
        texts = find_texts(win.contentItem(), [])
        chevron = [t for t in texts if t.property("text") in ("\u2039", "\u203a")][0]
        name = [t for t in texts if t.property("text") == "To-do"][0]
        return chevron, name

    def open_submenu(self, title):
        menu = self.circle._build_context_menu()
        pos = self.circle.mapToGlobal(self.circle.rect().center())
        if menu.property("fridayArrowSide") == "left":
            pos = pos - QPoint(menu.sizeHint().width(), 0)
        menu.popup(pos)
        self.pump(0.3)
        act = [a for a in menu.actions() if a.text() == title][0]
        menu.setActiveAction(act)
        QTest.keyClick(menu, Qt.Key_Right)
        self.pump(0.5)
        return menu, act.menu()

    # -- pure ------------------------------------------------------------------
    def test_is_right_side(self):
        from friday_overlay.side import is_right_side
        self.assertTrue(is_right_side(1500, 0, 1920))
        self.assertFalse(is_right_side(100, 0, 1920))
        self.assertTrue(is_right_side(1920 + 1500, 1920, 1920))     # second screen
        self.assertFalse(is_right_side(1920 + 100, 1920, 1920))

    # -- circle on the right half ---------------------------------------------
    def test_right_side_arrows_face_left(self):
        self.put_circle("right")
        self.assertEqual(self.circle._menu_side(), "left")
        menu = self.circle._build_context_menu()
        css = menu.styleSheet()
        self.assertIn("subcontrol-position: left center", css)
        self.assertIn("menu_arrow_left_", css)
        for title in ("Open panel (instant -- no AI)", "Theme"):
            m, sub = self.open_submenu(title)
            try:
                self.assertTrue(sub.isVisible(), title)
                self.assertLessEqual(sub.geometry().right(), m.geometry().left() + 4, title)
                self.assertIn("menu_arrow_left_", sub.styleSheet() if title == "Theme" else css)
            finally:
                sub.close()
                m.close()
                self.pump(0.2)
        self.assertTrue(self.pills.controller().onRight)
        chevron, name = self.chevron_and_name()
        self.assertEqual(chevron.property("text"), "\u2039")
        self.assertLess(chevron.property("x"), name.property("x"))

    # -- circle on the left half ----------------------------------------------
    def test_left_side_arrows_face_right(self):
        self.put_circle("left")
        self.assertEqual(self.circle._menu_side(), "right")
        css = self.circle._build_context_menu().styleSheet()
        self.assertIn("subcontrol-position: right center", css)
        self.assertIn("menu_arrow_right_", css)
        m, sub = self.open_submenu("Theme")
        try:
            self.assertGreaterEqual(sub.geometry().left(), m.geometry().right() - 4)
        finally:
            sub.close()
            m.close()
            self.pump(0.2)
        self.assertFalse(self.pills.controller().onRight)
        chevron, name = self.chevron_and_name()
        self.assertEqual(chevron.property("text"), "\u203a")
        self.assertGreater(chevron.property("x"), name.property("x"))
        self.put_circle("right")

    def test_dragging_across_flips_live(self):
        self.put_circle("left")
        self.assertFalse(self.pills.controller().onRight)
        self.put_circle("right")
        self.assertTrue(self.pills.controller().onRight)
        chevron, _name = self.chevron_and_name()
        self.assertEqual(chevron.property("text"), "\u2039")

    def test_white_theme_uses_dark_arrows(self):
        friday_theme.set_theme("white")
        try:
            self.assertIn("_dark.svg", self.circle._build_context_menu().styleSheet())
        finally:
            friday_theme.set_theme("grey")
        self.assertIn("_light.svg", self.circle._build_context_menu().styleSheet())
        for name in os.listdir(os.path.join(_ROOT, "friday_overlay", "icons")):
            self.assertTrue(name.endswith(".svg"))

    # -- pills stay on screen ---------------------------------------------------
    def test_stack_stays_on_screen_near_the_edge(self):
        a = self.area
        self.circle.move(a.right() - self.circle.width() + 1, a.top() + 16)   # flush right
        self.pump(0.6)
        ctrl = self.pills.controller()
        win = ctrl.window
        self.assertLessEqual(win.x() + win.width(), a.right() + 1)
        self.assertGreater(ctrl.lineOffset, 0)       # line still under the circle
        g = self.circle.frameGeometry()
        self.assertEqual(win.x() + win.width() // 2 + ctrl.lineOffset, g.x() + g.width() // 2)
        self.circle.move(a.left(), a.top() + 16)    # flush left
        self.pump(0.6)
        self.assertGreaterEqual(win.x(), a.left())
        self.assertLess(ctrl.lineOffset, 0)
        self.put_circle("right")

    def test_no_qml_warnings(self):
        self.assertEqual(QML_WARNINGS, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
