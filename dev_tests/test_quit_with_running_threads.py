"""Quitting Friday while a background QThread is still running must not
abort the process with "QThread: Destroyed while thread '' is still
running" (exit code 3 / 134). That happened e.g. when Friday was closed
while Kokoro was still loading its model for a hover announcement.

Runs the real agent_overlay.main() in a subprocess (needs a display or
QT_QPA_PLATFORM=offscreen) with:
  * a speech-like thread that stops when asked (request_stop) -> it is
    asked, finishes, and Friday exits normally;
  * a thread that never finishes on its own -> Friday still exits cleanly.
"""
import os
import subprocess
import sys
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = textwrap.dedent('''
    import os, sys, time
    sys.path.insert(0, {root!r}); sys.argv = ["agent_overlay.py"]
    import agent_overlay
    from PySide6.QtCore import QTimer, QThread
    from PySide6.QtWidgets import QApplication

    class Polite(QThread):           # like SpeechWorker
        def __init__(self, parent=None):
            super().__init__(parent); self.stop = False
        def request_stop(self):
            print("asked-to-stop", flush=True); self.stop = True
        def run(self):
            while not self.stop: time.sleep(0.05)

    class Stuck(QThread):            # like a hung network call
        def run(self): time.sleep(60)

    orig_show = agent_overlay.CircleOverlay.show
    def show(self):
        orig_show(self)
        self._t1 = Polite(self); self._t1.start()
        self._t2 = Polite(None); self._t2.start(); agent_overlay._KEEP = self._t2
        if {stuck!r}:
            self._t3 = Stuck(self); self._t3.start()
        QTimer.singleShot(800, QApplication.instance().quit)
    agent_overlay.CircleOverlay.show = show
    agent_overlay.main()
''')


def run(stuck):
    env = dict(os.environ)
    if not env.get("DISPLAY"):
        env["QT_QPA_PLATFORM"] = "offscreen"
    return subprocess.run([sys.executable, "-c", SCRIPT.format(root=ROOT, stuck=stuck)],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)


class QuitWithRunningThreadsTests(unittest.TestCase):
    def test_speech_threads_are_stopped_and_friday_exits_normally(self):
        result = run(stuck=False)
        output = result.stdout + result.stderr
        self.assertNotIn("Destroyed while thread", output)
        self.assertEqual(result.returncode, 0, output[-2000:])
        self.assertEqual(result.stdout.count("asked-to-stop"), 2, output[-2000:])

    def test_a_thread_that_never_ends_does_not_crash_friday(self):
        result = run(stuck=True)
        output = result.stdout + result.stderr
        self.assertNotIn("Destroyed while thread", output)
        self.assertEqual(result.returncode, 0, output[-2000:])


class FailedPanelTests(unittest.TestCase):
    def test_a_qml_load_failure_shuts_the_backend_down(self):
        sources = {}
        for rel in ("friday_chat/__init__.py", "settings_panel/__init__.py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                sources[rel] = fh.read()
        for rel, text in sources.items():
            failure = text[text.index("if not roots:"):text.index("raise RuntimeError")]
            self.assertIn("backend.shutdown()", failure, rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
