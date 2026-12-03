"""Circle working-ring: while any panel is mid-task the idle circle shows
just the orange spinner; interactions (question asked/answered) pause the
spinner visually and it resumes when Friday is idle again. Offscreen Qt.

The circle is drawn and animated in QML (friday_overlay/qml/Circle.qml),
so these checks read what the live QML scene is actually showing.
Run with: QT_QPA_PLATFORM=offscreen python3 dev_tests/test_working_ring.py
"""
import os
import sys
import time
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import agent_overlay as ov
import agent_tools as at
import memory
import tempfile


class WorkingRingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        memory.set_memory_dir(tempfile.mkdtemp())

    def setUp(self):
        self.overlay = ov.CircleOverlay()
        self.overlay._panels_working.clear()

    def tearDown(self):
        self.overlay.close()
        self.overlay.deleteLater()

    def _scene(self, name):
        """A property of the live QML circle (e.g. 'workingRing')."""
        root = self.overlay._visual_view.rootObject()
        self.assertIsNotNone(root, "Circle.qml did not load")
        return root.property(name)

    def _ring(self):
        return bool(self._scene("workingRing"))

    def _pump(self, secs=0.05):
        deadline = time.time() + secs
        while time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.01)

    def test_status_listener_marks_and_clears_panels(self):
        at.report_panel_status("ide", "working")
        self.assertIn("ide", self.overlay._panels_working)
        at.report_panel_status("ide", "done")
        self.assertNotIn("ide", self.overlay._panels_working)

    def test_circle_is_drawn_by_qml(self):
        self.assertIsNotNone(self.overlay._visual, "QML circle failed to load")
        self.assertEqual(self._scene("state_"), ov.STATE_IDLE)

    def test_idle_shows_spinner_while_working(self):
        self.assertFalse(self._ring())
        at.report_panel_status("ide", "working")
        self._pump()
        self.assertTrue(self._ring())
        at.report_panel_status("ide", "done")
        self._pump()
        self.assertFalse(self._ring())

    def test_waiting_counts_as_still_working(self):
        at.report_panel_status("ide", "waiting")
        self.assertIn("ide", self.overlay._panels_working)
        at.report_panel_status("ide", "error")
        self.assertNotIn("ide", self.overlay._panels_working)

    def test_question_then_answer_resumes_spinner(self):
        """Ask a question while a panel works: spinner pauses while Friday
        is busy with you, resumes automatically afterwards."""
        at.report_panel_status("ide", "working")
        self._pump()
        self.assertTrue(self._ring())
        # user asks -> Loading supersedes: its own spinner, ring paused
        self.overlay._enter_state(ov.STATE_LOADING)
        self._pump()
        self.assertEqual(self.overlay._state, ov.STATE_LOADING)
        self.assertTrue(self._scene("loading"))
        self.assertFalse(self._ring())
        # answer completes -> back to idle -> still-working panel spins
        self.overlay._enter_state(ov.STATE_IDLE)
        self._pump()
        self.assertTrue(self._ring())
        at.report_panel_status("ide", "done")
        self._pump()
        self.assertFalse(self._ring())

    def test_idle_repaint_runs_without_crash(self):
        # render the working+idle scene for real
        at.report_panel_status("ide", "working")
        self.overlay.show()
        self.overlay.repaint()
        self._pump(0.4)
        image = self.overlay._visual_view.grabFramebuffer()
        self.assertFalse(image.isNull())
        self.assertFalse(self.overlay._last_was_error)

    def test_error_reply_turns_accent_red(self):
        self.overlay._last_was_error = True
        self.overlay._enter_state(ov.STATE_RESPONDING)
        self._pump()
        self.assertEqual(self._scene("accent").name(), "#e74c3c")
        self.overlay._last_was_error = False
        self._pump()
        self.assertEqual(self._scene("accent").name(), "#2ecc71")


if __name__ == "__main__":
    unittest.main(verbosity=2)
