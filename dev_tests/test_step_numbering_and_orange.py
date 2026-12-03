"""Progress lines carry no step numbers any more (follow-up 23: the IDE
chat's task card became progress messages -- each action is a plain line
like "Wrote `app.js`" under Friday's narration), and the orange 'working'
indicator mapping. Pure logic checks; only the minimized-pill color-table
test needs to import ide.py.
Run with: DISPLAY=:99 python3 dev_tests/test_step_numbering_and_orange.py
"""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)

import agent_tools as at


class UnnumberedProgressTests(unittest.TestCase):
    def setUp(self):
        self.snap = []
        at.set_ide_task_step_handler(
            lambda kind, label, status, detail, step_id:
                self.snap.append(dict(kind=kind, label=label,
                                      status=status, step_id=step_id)))
        at.begin_ide_task_step_sequence()

    def tearDown(self):
        at.set_ide_task_step_handler(None)
        at.begin_ide_task_step_sequence()

    def _labels(self):
        return [d["label"] for d in self.snap]

    def test_labels_pass_through_unnumbered(self):
        at.report_ide_task_step("read", "Read the open folder")
        at.report_ide_task_step("write", "Wrote the files")
        at.report_ide_task_step("run", "Tested with `pytest`")
        self.assertEqual(self._labels(), ["Read the open folder", "Wrote the files",
                                          "Tested with `pytest`"])
        self.assertFalse(any(l.startswith("Step ") for l in self._labels()))

    def test_thoughts_pass_through_and_are_kept_as_notes(self):
        at.report_ide_task_step("thought", "checking the folder layout", "done")
        self.assertEqual(self._labels(), ["checking the folder layout"])
        self.assertEqual(at.ide_turn_facts()["notes"], ["checking the folder layout"])

    def test_completion_keeps_the_step_id(self):
        at.report_ide_task_step("write", "Writing `form.html`", step_id="s1")
        at.report_ide_task_step("write", "Wrote `form.html`", step_id="s1", status="done")
        self.assertEqual([d["step_id"] for d in self.snap], ["s1", "s1"])
        self.assertEqual(self.snap[-1]["label"], "Wrote `form.html`")

    def test_new_task_clears_the_notes(self):
        at.report_ide_task_step("thought", "first task", "done")
        at.begin_ide_task_step_sequence()
        self.assertEqual(at.ide_turn_facts()["notes"], [])


class OrangeIndicatorTests(unittest.TestCase):
    def test_working_statuses_set(self):
        self.assertIn("working", at.PANEL_WORKING_STATUSES)
        self.assertIn("waiting", at.PANEL_WORKING_STATUSES)
        self.assertNotIn("done", at.PANEL_WORKING_STATUSES)

    def test_pill_color_map_has_working(self):
        sys.path.insert(0, os.path.join(_ROOT, "ide"))
        import ide
        self.assertEqual(
            ide.MinimizedPill._STATUS_COLORS.get("working"), "warn")


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    os._exit(0 if result.wasSuccessful() else 1)
