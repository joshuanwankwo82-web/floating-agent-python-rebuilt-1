"""Friday's floating circle and minimized-panel pills, now drawn in QML
(friday_overlay/qml/Circle.qml, PillStack.qml, Pill.qml).

Run with:  DISPLAY=:99 python dev_tests/test_qml_circle_pills.py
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

from PySide6.QtCore import Qt, QtMsgType, qInstallMessageHandler  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QML_WARNINGS = []


def _qt_messages(kind, _ctx, text):
    if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg) and ".qml" in text:
        QML_WARNINGS.append(text)


qInstallMessageHandler(_qt_messages)


class FakeTk:
    """A Tk root on its own thread: after(0, fn) queues fn onto it."""

    def __init__(self):
        self.q = queue.Queue()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def after(self, _ms, fn):
        self.q.put(fn)

    def _loop(self):
        while True:
            fn = self.q.get()
            if fn is None:
                return
            fn()

    def stop(self):
        self.q.put(None)


class CirclePillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        import memory
        memory.set_memory_dir(tempfile.mkdtemp())
        import agent_overlay as ov
        from friday_overlay import pills
        cls.ov, cls.pills = ov, pills
        cls.circle = ov.CircleOverlay()
        cls.circle.show()
        cls.pump(0.6)

    @classmethod
    def tearDownClass(cls):
        cls.circle.close()
        cls.pump(0.1)

    @classmethod
    def pump(cls, secs=0.45):
        end = time.time() + secs
        while time.time() < end:
            cls.app.processEvents()
            time.sleep(0.01)

    def scene(self, name):
        return self.circle._visual_view.rootObject().property(name)

    # -- circle -----------------------------------------------------------
    def test_circle_is_qml_with_no_painter_animation_left(self):
        self.assertIsNotNone(self.circle._visual)
        self.assertTrue(self.circle.windowFlags() & Qt.WindowStaysOnTopHint)
        for gone in ("_anim_timer", "_anim", "_pulse_phase", "_tick_animation"):
            self.assertFalse(hasattr(self.circle, gone), gone)

    def test_pill_stack_is_owned_by_the_always_on_top_circle(self):
        stack = self.pills.controller().window
        self.assertIs(stack.transientParent(), self.circle.windowHandle())
        self.assertFalse(stack.flags() & Qt.WindowStaysOnTopHint)

    def test_pills_follow_circle_in_slot_order(self):
        ctrl = self.pills.controller()
        handles = [
            self.pills.MinimizedPill(
                None, label, None, (0, 0), on_restore=lambda: None)
            for label in ("First", "Second", "Third")
        ]
        original = self.circle.pos()
        try:
            self.pump(0.15)

            def pill_item(pill_id):
                pending = [ctrl.window.contentItem()]
                while pending:
                    item = pending.pop()
                    if item.objectName() == "pillItem_" + pill_id:
                        return item
                    pending.extend(item.childItems())
                return None

            items = [pill_item(handle.pill_id) for handle in handles]
            self.assertTrue(all(item is not None for item in items))
            # -- the drag chase: the stack WINDOW eases after the circle
            #    (it must not teleport, and pills must not be offset
            #    outside the small window's clipped bounds) --
            self.circle._dragged = True
            self.circle.move(original.x() - 70, original.y() + 40)
            self.pump(0.05)
            target_y = self.circle.frameGeometry().bottom() + 1
            old_y = original.y() + self.circle.height() + 1
            mid_y = ctrl.window.y()
            self.assertLess(old_y + 3, mid_y,
                            "stack did not start following the dragged circle")
            self.assertLess(mid_y, target_y - 3,
                            "stack teleported to the target instead of easing")
            self.pump(0.6)
            self.assertEqual(ctrl.window.y(), target_y)

            # -- the axis of the complaint: dragging LEFT eases left --
            #    (kept away from screen edges so no clamp muddies the
            #    settle assertion; the circle starts pinned top-right)
            self.circle.move(original.x() - 70, original.y())
            self.pump(0.05)
            old_x = ctrl.window.x()
            self.circle.move(original.x() - 140, original.y())
            self.pump(0.05)
            mid_x = ctrl.window.x()
            self.assertLess(mid_x, old_x - 3, "no horizontal easing")
            self.pump(0.6)
            centre = self.circle.frameGeometry()
            self.assertLessEqual(
                abs((ctrl.window.x() + ctrl.window.width() // 2)
                    - int(centre.x() + centre.width() / 2)),
                1, "stack did not settle centred under the circle")

            # -- the stack laid out exactly as before at rest: pill i sits
            #    one step under pill i-1, connectors attached --
            for index, item in enumerate(items):
                self.assertAlmostEqual(
                    item.y(), index * ctrl.step, delta=1)
        finally:
            self.circle._dragged = False
            self.circle.move(original)
            for handle in handles:
                handle.destroy()
            self.pump(0.2)

    def test_states_reach_the_scene(self):
        ov = self.ov
        for state in (ov.STATE_LISTENING, ov.STATE_LOADING, ov.STATE_RESPONDING, ov.STATE_IDLE):
            self.circle._enter_state(state)
            self.pump(0.15)
            self.assertEqual(self.scene("state_"), state)
        self.circle._enter_state(ov.STATE_LISTENING)
        self.pump(0.9)                                 # spring settles
        self.assertAlmostEqual(self.scene("scaleFactor"), ov.ACTIVE_SCALE, delta=0.05)
        self.circle._enter_state(ov.STATE_IDLE)
        self.pump(0.9)
        self.assertAlmostEqual(self.scene("scaleFactor"), 1.0, delta=0.05)

    def test_no_hover_effect_only_press(self):
        """Hovering the circle changes nothing; a press still squeezes it."""
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QEnterEvent
        self.pump(0.6)
        before = self.scene("scaleFactor")
        enter = QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5))
        QApplication.sendEvent(self.circle, enter)
        self.pump(0.6)
        self.assertFalse(hasattr(self.circle, "_hover"))
        self.assertAlmostEqual(self.scene("scaleFactor"), before, delta=0.01)
        self.assertNotIn("hovered", [self.circle._visual.metaObject().property(i).name()
                                     for i in range(self.circle._visual.metaObject().propertyCount())])
        self.circle._pressed = True
        self.circle._sync_visual()
        self.pump(0.9)
        self.assertLess(self.scene("scaleFactor"), 0.95)
        QApplication.sendEvent(self.circle, QEvent(QEvent.Leave))   # releases the press
        self.pump(0.6)
        self.assertFalse(self.circle._pressed)
        self.assertAlmostEqual(self.scene("scaleFactor"), before, delta=0.02)

    # -- right-click menu --------------------------------------------------
    def test_menu_is_open_panel_theme_and_quit(self):
        texts = [a.text() for a in self.circle._build_context_menu().actions()
                 if not a.isSeparator()]
        self.assertEqual(len(texts), 3)
        self.assertIn("Open panel", texts[0])
        self.assertEqual(texts[1], "Theme")
        self.assertEqual(texts[2], "Quit")

    # -- pills -------------------------------------------------------------
    def test_pills_from_a_tk_thread_stack_and_restore_on_that_thread(self):
        fp = self.pills
        ctrl = fp.controller()
        self.assertIsNotNone(ctrl)
        tk = FakeTk()
        made, ran = {}, []
        try:
            def build():
                made["a"] = fp.MinimizedPill(
                    tk, "IDE", None, (0, 0), slot=0,
                    on_restore=lambda: ran.append(threading.current_thread() is tk.thread))
                made["b"] = fp.MinimizedPill(tk, "Image Generation", None, (0, 0),
                                             on_restore=lambda: None, slot=1)
                made["b"].set_status("working")
            tk.after(0, build)
            self.pump(0.8)
            rows = ctrl.rows()
            self.assertEqual([(r["label"], r["slot"], r["status"]) for r in rows],
                             [("IDE", 0, "normal"), ("Image Gen", 1, "working")])
            self.assertTrue(ctrl.window.isVisible())
            self.assertEqual(ctrl.window.y(), self.circle.frameGeometry().bottom() + 1)

            # what a click in QML does: restore runs on the owner's thread
            ctrl.activate(made["a"].pill_id)
            self.pump(0.2)
            self.assertEqual(ran, [True])
            ctrl.activate(made["a"].pill_id)           # double click: still one
            self.pump(0.2)
            self.assertEqual(ran, [True])

            made["a"].destroy()
            made["b"].reposition(slot=0)
            self.pump(1.1)                             # fold-away animation
            self.assertEqual([(r["label"], r["slot"]) for r in ctrl.rows()], [("Image Gen", 0)])

            # the stack follows the circle while it's dragged
            self.circle.move(self.circle.x() - 200, self.circle.y() + 50)
            self.pump(0.1)
            self.assertEqual(ctrl.window.y(), self.circle.frameGeometry().bottom() + 1)
            made["b"].destroy()
            self.pump(1.1)
            self.assertEqual(ctrl.rows(), [])
            self.assertFalse(ctrl.window.isVisible())
        finally:
            tk.stop()

    def test_workspace_group_pill(self):
        fp = self.pills
        picked = []
        pill = fp.MinimizedPill(None, "alpha", None, (0, 0), on_restore=lambda: None, slot=0)
        pill.set_workspace_group(["alpha", "beta"], on_restore=lambda: picked.append("both"),
                                 on_select=lambda i: picked.append(i),
                                 statuses=["working", "normal"])
        self.pump(0.5)
        row = [r for r in fp.controller().rows() if r["pillId"] == pill.pill_id][0]
        self.assertEqual(row["label"], "2 IDE")
        self.assertEqual(row["status"], "working")
        self.assertEqual(fp.controller().groupLabels(pill.pill_id), ["alpha", "beta"])
        fp.controller().select(pill.pill_id, 1)
        self.assertEqual(picked, [1])
        pill.destroy()
        self.pump(1.0)

    def test_hover_speaks_after_the_delay(self):
        fp = self.pills

        class Host:
            spoken = []

            def speak_label(self, text):
                self.spoken.append(text)
        host = Host()
        pill = fp.MinimizedPill(None, "Chrome", host, (0, 0), on_restore=lambda: None, slot=0)
        self.pump(0.3)
        fp.controller().hover(pill.pill_id, True)
        self.pump(0.1)
        self.assertEqual(host.spoken, [])
        self.pump(0.3)
        self.assertEqual(host.spoken, ["Chrome"])
        fp.controller().hover(pill.pill_id, True)
        fp.controller().hover(pill.pill_id, False)     # left early: nothing
        self.pump(0.4)
        self.assertEqual(host.spoken, ["Chrome"])
        pill.destroy()
        self.pump(1.0)

    def test_no_qml_warnings(self):
        self.pump(0.2)
        self.assertEqual(QML_WARNINGS, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
