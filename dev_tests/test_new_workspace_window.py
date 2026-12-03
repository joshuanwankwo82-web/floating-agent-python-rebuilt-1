"""Save-current-work + new standalone IDE workspace window regression."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDE_DIR = os.path.join(ROOT, "ide")
if IDE_DIR not in sys.path:
    sys.path.insert(0, IDE_DIR)

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
try:
    import friday_theme
    friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))
    import ide as ide_mod
    from friday_ide import window_ops
except Exception as exc:  # GUI dependencies may be absent in CI
    ide_mod = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None


@unittest.skipIf(ide_mod is None, "IDE GUI dependencies unavailable: %s" %
                 _IMPORT_ERROR)
class NewWorkspaceWindow(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.mkdtemp(prefix="new_workspace_save_")
        self.path = os.path.join(self.workspace, "keep.txt")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("old")
        self.app = ide_mod.IDEApp(self.workspace, show_chat=False)
        self.app.process_events()
        self.app.open_file(self.path)
        self.app.delete_text("start", "end")
        self.app.insert_text(at="start", text="saved before new workspace")
        self.app.mark_dirty()

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def test_saves_current_work_then_spawns_fresh_ide_process(self):
        with mock.patch.object(window_ops.subprocess, "Popen") as launch:
            self.assertTrue(self.app.new_workspace_window())
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "saved before new workspace")
        self.assertEqual(launch.call_count, 1)
        args, kwargs = launch.call_args
        self.assertTrue(args[0][1].endswith("launch_ide.py"))
        self.assertIn("--no-chat", args[0])
        self.assertTrue(kwargs["close_fds"])
        self.assertEqual(self.app.root_dir, self.workspace)

    def test_cancelled_save_as_aborts_new_window(self):
        self.app.new_file()
        self.app.insert_text(at="start", text="unsaved untitled content")
        self.app.mark_dirty()
        asked = []

        def cancel_save_as(kind, cb, **payload):
            asked.append(kind)
            cb("" if kind == "saveFile" else None)   # user hits Cancel
        with mock.patch.object(self.app, "_ask", cancel_save_as), \
             mock.patch.object(window_ops.subprocess, "Popen") as launch:
            self.assertFalse(self.app.new_workspace_window())
        self.assertEqual(asked, ["saveFile"])
        launch.assert_not_called()
        self.assertEqual(self.app.editor_text(), "unsaved untitled content")
        self.assertTrue(self.app.current_buffer()["modified"])

    def test_close_save_keeps_window_when_untitled_save_as_cancelled(self):
        self.app.new_file()
        self.app.insert_text(at="start", text="untitled draft")
        self.app.mark_dirty()
        answers = {"unsaved": "save", "saveFile": ""}
        with mock.patch.object(self.app, "_ask",
                               lambda kind, cb, **kw: cb(answers.get(kind))):
            self.app.close_window()
        self.assertTrue(self.app.is_alive())   # nothing was lost
        self.assertEqual(self.app.editor_text(), "untitled draft")


if __name__ == "__main__":
    prog = unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0 if prog.result.wasSuccessful() else 1)
