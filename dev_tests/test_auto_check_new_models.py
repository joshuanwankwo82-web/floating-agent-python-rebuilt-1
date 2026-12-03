"""Keys & Connect: adding a model checks ONLY the new model(s) automatically
(no "Check all" needed), the tokens that check spends add to the running
totals, and every previously connected model keeps its status.

Run: python dev_tests/test_auto_check_new_models.py
"""
from pathlib import Path
import os
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-autocheck-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)

import settings_checks  # noqa: E402
import settings_store  # noqa: E402
import token_meter  # noqa: E402
from settings_panel.backend import SettingsBackend, _key  # noqa: E402

URL = "https://api.example-provider.test/v1"


def pump(ms=40, until=None, timeout=4000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


class _Usage:
    def __init__(self, n_in, n_out):
        self.prompt_tokens, self.completion_tokens = n_in, n_out
        self.total_tokens = n_in + n_out


class _Resp:
    def __init__(self, n_in, n_out):
        self.usage = _Usage(n_in, n_out)


class AutoCheckTests(unittest.TestCase):
    def setUp(self):
        token_meter.reset()
        data = {f: [] for f in settings_store.FACULTIES}
        for i, status in enumerate(("connected", "connected", "error")):
            entry = settings_store.add_model(data, "Thinking", f"old{i}", f"old-model-{i}",
                                             "K" * 40, URL)
            entry["status"], entry["detail"] = status, f"earlier verdict {i}"
        settings_store.save(data)
        self.old_ids = [e["id"] for e in data["Thinking"]]
        self.calls = []                    # [[model, ...]] one list per check_many run
        self.gate = None                   # optional threading.Event to hold a run
        self.saved = (settings_checks.check_many, settings_checks.run_check,
                      settings_checks.fetch_model_list)
        settings_checks.run_check = lambda e: self.fail("auto check must use check_many")
        settings_checks.check_many = self.fake_many
        self.backend = SettingsBackend()

    def tearDown(self):
        (settings_checks.check_many, settings_checks.run_check,
         settings_checks.fetch_model_list) = self.saved
        self.backend.shutdown()
        token_meter.reset()

    def fake_many(self, items, on_result, should_stop=lambda: False, **_kw):
        self.calls.append(sorted(e["model"] for _f, e in items))
        if self.gate is not None:
            self.gate.wait(5)
        for faculty, entry in items:
            # a real capped ping spends a few tokens -- recorded like the real _meter
            token_meter.record_entry(entry, entry["model"], _Resp(5, 1), prompt_text="ping")
            on_result(faculty, entry["id"], not entry["model"].startswith("bad"), "fake check")

    # -- helpers ---------------------------------------------------------
    def rows(self):
        return self.backend.connections.rows()

    def row(self, model=None, entry_id=None):
        return next(r for r in self.rows()
                    if (entry_id and r["entryId"] == entry_id)
                    or (model and r["modelName"] == model))

    def old_statuses(self):
        return [self.row(entry_id=i)["status"] for i in self.old_ids]

    def idle(self):
        return self.backend.autoChecking == 0

    # -- tests -------------------------------------------------------------
    def test_adding_a_model_checks_only_that_model(self):
        self.assertEqual(self.backend.saveEntry("", "Thinking", "Fresh", "new-a", "N" * 40,
                                                URL, ""), "")
        self.assertEqual(self.row("new-a")["status"], "checking")
        self.assertEqual(self.backend.autoChecking, 1)
        self.assertEqual(self.old_statuses(), ["connected", "connected", "error"])
        pump(until=self.idle)
        self.assertEqual(self.calls, [["new-a"]])            # nothing else re-checked
        self.assertEqual(self.row("new-a")["status"], "connected")
        self.assertEqual(self.old_statuses(), ["connected", "connected", "error"])
        stored = {e["id"]: e for e in settings_store.load()["Thinking"]}
        self.assertEqual(stored[self.old_ids[0]]["detail"], "earlier verdict 0")
        self.assertEqual(self.backend.autoSummary, "New model: 1 connected")
        self.assertFalse(self.backend.checkingAll)           # Check all stays free

    def test_a_failed_new_model_is_marked_and_summarised(self):
        self.backend.saveEntry("", "Thinking", "Broken", "bad-model", "N" * 40, URL, "")
        pump(until=self.idle)
        self.assertEqual(self.row("bad-model")["status"], "error")
        self.assertEqual(self.backend.autoSummary, "New model: 1 not connected")
        self.assertEqual(self.old_statuses(), ["connected", "connected", "error"])

    def test_tokens_add_up_across_checks(self):
        changes = []
        self.backend.tokensChanged.connect(lambda: changes.append(1))
        self.backend.saveEntry("", "Thinking", "One", "new-a", "N" * 40, URL, "")
        pump(until=self.idle)
        first = token_meter.usage_for()["total"]
        self.assertEqual(first, 6)
        self.backend.saveEntry("", "Thinking", "Two", "new-b", "M" * 40, URL, "")
        pump(until=self.idle)
        self.assertEqual(token_meter.usage_for()["total"], 12)   # added, not replaced
        pump(until=lambda: self.row("new-b")["tokens"])          # rows refresh (300 ms timer)
        self.assertEqual(self.row("new-a")["tokenTotal"], 6)
        self.assertEqual(self.row("new-b")["tokenTotal"], 6)
        self.assertTrue(changes)                                  # calculator told to refresh

    def test_bulk_add_checks_only_the_new_rows(self):
        settings_checks.fetch_model_list = lambda entry: {
            "ok": True, "ids": ["free-a", "free-b", "bad-free", "paid-c"],
            "tiers": {"free": ["free-a", "free-b", "bad-free"], "paid": ["paid-c"]}}
        done = []
        self.backend.fetchFinished.connect(done.append)
        self.backend.fetchModels(URL, "N" * 40, "")
        pump(until=lambda: done)
        added = self.backend.addFreeTrial("Thinking", "Bulk", "N" * 40, URL, "")
        self.assertTrue(added["ok"], added)
        self.assertIn("Checking the 3 new one(s) now", added["message"])
        self.assertEqual(self.backend.autoChecking, 3)
        pump(until=self.idle)
        self.assertEqual(self.calls, [["bad-free", "free-a", "free-b"]])   # one batched run
        self.assertEqual(self.row("free-a")["status"], "connected")
        self.assertEqual(self.row("bad-free")["status"], "error")
        self.assertEqual(self.old_statuses(), ["connected", "connected", "error"])
        self.assertEqual(self.backend.autoSummary, "New models: 2 connected, 1 not connected")
        # adding the same list again adds nothing and checks nothing
        again = self.backend.addFreeTrial("Thinking", "Bulk", "N" * 40, URL, "")
        self.assertIn("already", again["message"])
        pump(200)
        self.assertEqual(len(self.calls), 1)

    def test_editing_the_connection_rechecks_just_that_row(self):
        key = self.row(entry_id=self.old_ids[2])["key"]
        # renaming only: the verdict still holds, no check
        self.backend.saveEntry(key, "Thinking", "Renamed", "old-model-2", "K" * 40, URL, "")
        pump(200)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.row(entry_id=self.old_ids[2])["status"], "error")
        # a new key: that row (only) is checked again
        self.backend.saveEntry(key, "Thinking", "Renamed", "old-model-2", "Z" * 40, URL, "")
        pump(until=self.idle)
        self.assertEqual(self.calls, [["old-model-2"]])
        self.assertEqual(self.row(entry_id=self.old_ids[2])["status"], "connected")
        self.assertEqual(self.old_statuses()[:2], ["connected", "connected"])

    def test_new_model_during_check_all_is_checked_and_runs_dont_clash(self):
        self.gate = threading.Event()
        self.backend.checkAll()
        pump(100)
        self.assertTrue(self.backend.checkingAll)
        self.backend.saveEntry("", "Thinking", "Mid", "new-mid", "N" * 40, URL, "")
        pump(100)
        self.assertEqual(self.row("new-mid")["status"], "checking")
        self.gate.set()
        pump(until=lambda: self.idle() and not self.backend.checkingAll)
        self.assertEqual(sorted(map(tuple, self.calls)),
                         sorted([tuple(sorted(f"old-model-{i}" for i in range(3))),
                                 ("new-mid",)]))
        self.assertEqual(self.row("new-mid")["status"], "connected")

    def test_check_all_skips_a_row_already_being_auto_checked(self):
        self.gate = threading.Event()
        self.backend.saveEntry("", "Thinking", "Early", "new-early", "N" * 40, URL, "")
        pump(100)
        self.backend.checkAll()
        pump(100)
        self.gate.set()
        pump(until=lambda: self.idle() and not self.backend.checkingAll)
        flat = [m for run in self.calls for m in run]
        self.assertEqual(flat.count("new-early"), 1)          # never checked twice
        self.assertEqual(self.row("new-early")["status"], "connected")

    def test_keyless_local_engine_is_checked_too(self):
        data = settings_store.load()
        entry = settings_store.add_model(data, "Voice", "Local voice", "kokoro", "", "")
        entry["check_kind"] = "local_tts"
        settings_store.save(data)
        self.backend.shutdown()
        self.backend = SettingsBackend()
        started = self.backend._check_new([_key("Voice", entry["id"])])
        self.assertEqual(started, 1)
        pump(until=self.idle)
        self.assertEqual(self.calls, [["kokoro"]])

    def test_model_with_nothing_to_check_stays_unchecked(self):
        self.backend.saveEntry("", "Thinking", "Bare", "bare-model", "", "", "")
        pump(150)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.backend.autoChecking, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
