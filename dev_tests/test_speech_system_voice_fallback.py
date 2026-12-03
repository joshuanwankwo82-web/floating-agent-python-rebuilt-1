"""SpeechWorker never fails silently: when Piper and pyttsx3 can't speak it
falls back to the OS's own voice, records why each backend failed, and the
fallback process can be stopped mid-sentence."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication  # noqa: E402

import overlay_speech as osp  # noqa: E402

APP = QCoreApplication.instance() or QCoreApplication(sys.argv)
PY = sys.executable


def broken_pyttsx3():
    module = mock.Mock()
    module.init.side_effect = RuntimeError("SAPI5 driver failed to load")
    return module


def run_worker(text, command, *, pyttsx3=None, piper_ok=False, stop_after=None):
    worker = osp.SpeechWorker(text)
    started = []
    worker.started_speaking.connect(lambda: started.append(time.monotonic()))
    piper = (lambda path: object()) if piper_ok else osp._get_piper_voice
    patches = [mock.patch.object(osp, "_system_voice_command", lambda path: command(path)),
               mock.patch.object(osp, "PIPER_VOICE_MODEL", "/nonexistent/voice.onnx"),
               mock.patch.object(osp, "USE_KOKORO_VOICE", False),
               mock.patch.object(osp, "_get_piper_voice", piper),
               mock.patch.dict(sys.modules, {"pyttsx3": pyttsx3 or broken_pyttsx3()})]
    for p in patches:
        p.start()
    try:
        if stop_after is None:
            worker.run()
        else:
            worker.start()
            time.sleep(stop_after)
            worker.request_stop()
            worker.wait(5000)
    finally:
        for p in reversed(patches):
            p.stop()
    APP.processEvents()
    return worker, started


class SystemVoiceFallbackTests(unittest.TestCase):
    def test_falls_back_to_the_system_voice_and_reads_the_whole_text(self):
        seen = {}

        def command(path):
            with open(path, encoding="utf-8") as fh:
                seen["text"] = fh.read()
            return [PY, "-c", "import time; time.sleep(0.8)"]

        worker, started = run_worker("Hello [pause] there, Grace — café.", command)
        self.assertEqual(len(started), 1)
        self.assertEqual(seen["text"], "Hello there, Grace — café.")
        self.assertTrue(any(e.startswith("Piper:") for e in worker.errors), worker.errors)
        self.assertTrue(any("SAPI5 driver failed" in e for e in worker.errors), worker.errors)

    def test_a_short_sentence_that_finishes_fast_still_counts_as_spoken(self):
        worker, started = run_worker("Hi.", lambda p: [PY, "-c", "pass"])
        self.assertEqual(len(started), 1)

    def test_system_voice_failure_is_reported_not_silent(self):
        worker, started = run_worker(
            "Hello.", lambda p: [PY, "-c", "import sys; sys.exit('voice exploded')"])
        self.assertEqual(started, [])
        self.assertTrue(any("System voice: voice exploded" in e for e in worker.errors),
                        worker.errors)

    def test_no_system_voice_at_all(self):
        def command(path):
            raise RuntimeError("no built-in system voice was found")
        worker, started = run_worker("Hello.", command)
        self.assertEqual(started, [])
        self.assertIn("System voice: no built-in system voice was found", worker.errors)

    def test_stop_kills_the_system_voice(self):
        t0 = time.monotonic()
        worker, started = run_worker("A long reply.",
                                     lambda p: [PY, "-c", "import time; time.sleep(30)"],
                                     stop_after=1.2)
        self.assertLess(time.monotonic() - t0, 6)
        self.assertFalse(worker.isRunning())

    def test_piper_that_loads_but_cannot_play_falls_back(self):
        calls = []

        def bad_piper(*a, **k):
            raise OSError("synthesize_wav failed")

        with mock.patch.object(osp, "_speak_with_piper", bad_piper), \
                mock.patch.object(osp, "USE_PIPER_VOICE", True):
            worker, started = run_worker(
                "Hello.", lambda p: calls.append(p) or [PY, "-c", "pass"], piper_ok=True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(started), 1)
        self.assertIn("Piper: synthesize_wav failed", worker.errors)

    def test_working_pyttsx3_is_still_used_first(self):
        engine = mock.Mock()
        engine.getProperty.return_value = []
        module = mock.Mock()
        module.init.return_value = engine
        calls = []
        with mock.patch.object(osp, "TTS_VOICE_NAME", None):
            worker, started = run_worker("Hello.", lambda p: calls.append(p) or ["x"],
                                         pyttsx3=module)
        self.assertEqual(calls, [])
        engine.say.assert_called_once_with("Hello.")
        self.assertEqual(len(started), 1)
        self.assertEqual(worker.errors, [f"Piper: Piper voice model not found at "
                                         f"'/nonexistent/voice.onnx'. Run 'python "
                                         f"setup_piper_voice.py' once to download it, or "
                                         f"set USE_PIPER_VOICE = False to use a classic "
                                         f"Windows voice instead."])

    def test_windows_command_reads_the_text_file_with_system_speech(self):
        with mock.patch.object(osp.sys, "platform", "win32"), \
                mock.patch("shutil.which", lambda name: "C:\\\\ps.exe" if name == "powershell" else None):
            cmd = osp._system_voice_command("C:\\\\Temp\\\\it's.txt")
        self.assertEqual(cmd[0], "C:\\\\ps.exe")
        script = cmd[-1]
        self.assertIn("System.Speech", script)
        self.assertIn("ReadAllText('C:\\\\Temp\\\\it''s.txt'", script)
        self.assertIn("'Ryan'", script)


if __name__ == "__main__":
    unittest.main(verbosity=2)
