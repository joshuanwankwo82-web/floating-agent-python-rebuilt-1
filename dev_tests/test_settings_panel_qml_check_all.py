"""QML Settings panel: "Check all" goes through settings_checks.check_many
(one free catalog lookup per provider key, capped pings only where needed),
temporary failures keep the previous status, and a second click while a
run is in progress is ignored.

Run: python dev_tests/test_settings_panel_qml_check_all.py
"""
from pathlib import Path
import os
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-checkall-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)

import settings_checks  # noqa: E402
import settings_store  # noqa: E402
from settings_panel.backend import SettingsBackend  # noqa: E402


def pump(ms=50, until=None, timeout=3000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


class CheckAllTests(unittest.TestCase):
    def setUp(self):
        data = {f: [] for f in settings_store.FACULTIES}
        for i, status in enumerate(("connected", "connected", "error")):
            entry = settings_store.add_model(data, "Thinking", f"m{i}", f"model-{i}",
                                             "K" * 40, "https://x/v1")
            entry["status"] = status
        settings_store.save(data)
        self.ids = [e["id"] for e in data["Thinking"]]
        self.original_many = settings_checks.check_many
        self.original_run = settings_checks.run_check
        settings_checks.run_check = lambda e: self.fail("Check all must not ping row by row")
        self.backend = SettingsBackend()

    def tearDown(self):
        settings_checks.check_many = self.original_many
        settings_checks.run_check = self.original_run
        self.backend.shutdown()

    def status(self, entry_id):
        row = next(r for r in self.backend.connections.rows() if r["entryId"] == entry_id)
        return row["status"]

    def test_check_all_uses_check_many_and_handles_temporary_results(self):
        gate = threading.Event()
        calls = []

        def fake_many(items, on_result, should_stop=lambda: False, **_kw):
            calls.append([e["id"] for _f, e in items])
            gate.wait(5)
            a, b, c = self.ids
            on_result("Thinking", a, True, "listed in catalog")
            on_result("Thinking", b, None, "rate-limited (HTTP 429)")   # temporary
            on_result("Thinking", c, False, "key rejected")

        settings_checks.check_many = fake_many
        self.backend.checkAll()
        pump(100)
        self.assertTrue(self.backend.checkingAll)
        self.assertTrue(all(self.status(i) == "checking" for i in self.ids))
        self.backend.checkAll()                      # second click: ignored
        pump(100)
        gate.set()
        pump(until=lambda: not self.backend.checkingAll)
        self.assertEqual(len(calls), 1)
        self.assertEqual(sorted(calls[0]), sorted(self.ids))
        a, b, c = self.ids
        self.assertEqual(self.status(a), "connected")
        self.assertEqual(self.status(b), "connected")       # kept, not turned red
        self.assertEqual(self.status(c), "error")
        stored = {e["id"]: e for e in settings_store.load()["Thinking"]}
        self.assertEqual(stored[b]["status"], "connected")
        self.assertIn("429", stored[b]["detail"])
        self.assertEqual(self.backend.notConnectedCount, 1)

    def test_single_check_temporary_result_keeps_status(self):
        settings_checks.run_check = lambda e: (None, "provider outage (HTTP 503)")
        key = next(r["key"] for r in self.backend.connections.rows()
                   if r["entryId"] == self.ids[0])
        self.backend.check(key)
        pump(until=lambda: self.status(self.ids[0]) != "checking")
        self.assertEqual(self.status(self.ids[0]), "connected")


if __name__ == "__main__":
    unittest.main(verbosity=2)
