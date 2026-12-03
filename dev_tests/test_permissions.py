"""Settings -> Permissions: the store, the enforcement points and the page.

Run with:  DISPLAY=:99 python dev_tests/test_permissions.py
(or QT_QPA_PLATFORM=offscreen)
"""
import json
import os
import sys
import tempfile
import time
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["FRIDAY_MEMORY_PATH"] = tempfile.mkdtemp()

import permissions as pm  # noqa: E402


class _Fresh(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        pm.set_path(os.path.join(self.dir, "permissions.json"))

    def tearDown(self):
        pm.set_path(None)


class StoreTests(_Fresh):
    def test_everything_defaults_to_on(self):
        self.assertTrue(all(pm.snapshot().values()))
        self.assertEqual(len(pm.snapshot()), len(pm.PERMISSIONS))

    def test_set_is_saved_to_disk_and_survives_a_reload(self):
        pm.set_allowed("web_search", False)
        with open(pm.path(), encoding="utf-8") as fh:
            self.assertFalse(json.load(fh)["allowed"]["web_search"])
        pm.set_path(pm.path())                 # drop the cache
        self.assertFalse(pm.is_allowed("web_search"))

    def test_another_process_writing_the_file_is_picked_up(self):
        self.assertTrue(pm.is_allowed("calendar"))
        time.sleep(0.02)
        with open(pm.path(), "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "allowed": {"calendar": False}}, fh)
        os.utime(pm.path(), (time.time() + 5, time.time() + 5))
        self.assertFalse(pm.is_allowed("calendar"))

    def test_corrupt_file_falls_back_to_defaults(self):
        with open(pm.path(), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        pm.set_path(pm.path())
        self.assertTrue(pm.is_allowed("memory"))

    def test_requires_blocks_children(self):
        pm.set_allowed("workspace", False)
        self.assertTrue(pm.get("run_code"))           # its own switch stays on
        self.assertFalse(pm.is_allowed("run_code"))   # but it can't act
        self.assertFalse(pm.tool_allowed("ide_git_commit"))
        pm.set_allowed("workspace", True)
        self.assertTrue(pm.is_allowed("run_code"))

    def test_listeners_hear_changes(self):
        heard = []
        fn = heard.append
        pm.add_listener(fn)
        try:
            pm.set_allowed("tasks", False)
            pm.set_allowed("tasks", False)             # no change, no event
            pm.set_many({"tasks": True, "calendar": False})
        finally:
            pm.remove_listener(fn)
        self.assertEqual(heard, [["tasks"], ["tasks", "calendar"]])

    def test_reset_turns_everything_back_on(self):
        pm.set_many({p["id"]: False for p in pm.PERMISSIONS})
        self.assertFalse(any(pm.snapshot().values()))
        pm.reset()
        self.assertTrue(all(pm.snapshot().values()))

    def test_unknown_permission_is_an_error(self):
        with self.assertRaises(KeyError):
            pm.set_allowed("nope", True)


class ToolCoverageTests(_Fresh):
    def test_every_tool_has_a_permission(self):
        """A new tool must be given a permission (or be listed as always
        allowed) -- otherwise it would silently bypass the switches."""
        import agent_tools
        missing = [n for n in agent_tools.TOOL_FUNCTIONS
                   if pm.permission_for_tool(n) is None and n not in pm.ALWAYS_ALLOWED]
        self.assertEqual(missing, [])

    def test_specific_listing_beats_the_ide_wildcard(self):
        self.assertEqual(pm.permission_for_tool("ide_run_terminal_command"), "run_code")
        self.assertEqual(pm.permission_for_tool("ide_delete_file"), "delete_files")
        self.assertEqual(pm.permission_for_tool("ide_git_push"), "git")
        self.assertEqual(pm.permission_for_tool("ide_write_file"), "workspace")
        self.assertIsNone(pm.permission_for_tool("get_current_datetime"))


class EnforcementTests(_Fresh):
    def test_switched_off_tools_are_not_offered_to_any_model(self):
        import agent_tools
        pm.set_allowed("web_search", False)
        pm.set_allowed("browser", False)
        names = {s["function"]["name"] for s in agent_tools.get_active_tool_schemas()}
        gem = {f.__name__ for f in agent_tools.get_active_gemini_tools()}
        for offered in (names, gem):
            self.assertNotIn("web_search", offered)
            self.assertFalse(any(n.startswith("browser_") for n in offered))
            self.assertIn("get_current_datetime", offered)

    def test_ide_chat_tools_respect_run_code(self):
        import agent_tools
        pm.set_allowed("run_code", False)
        names = {s["function"]["name"] for s in agent_tools.get_ide_chat_tool_schemas()}
        self.assertNotIn("ide_run_terminal_command", names)
        self.assertIn("ide_write_file", names)
        gem = {f.__name__ for f in agent_tools.get_ide_chat_gemini_tools()}
        self.assertNotIn("ide_run_file", gem)

    def test_call_tool_refuses_with_a_relayable_message(self):
        import agent_tools
        called = []
        real = agent_tools.TOOL_FUNCTIONS["recall"]
        agent_tools.TOOL_FUNCTIONS["recall"] = lambda **kw: called.append(kw) or "ok"
        try:
            pm.set_allowed("memory", False)
            out = agent_tools.call_tool("recall", {"query": "x"})
            self.assertIn("Permission denied", out)
            self.assertIn("Memory", out)
            self.assertIn("Settings -> Permissions", out)
            self.assertEqual(called, [])
            pm.set_allowed("memory", True)
            self.assertEqual(agent_tools.call_tool("recall", {"query": "x"}), "ok")
        finally:
            agent_tools.TOOL_FUNCTIONS["recall"] = real

    def test_blocked_child_names_the_parent(self):
        pm.set_allowed("workspace", False)
        self.assertIn("Coding workspace", pm.denied_message("ide_run_file"))


class CircleGateTests(_Fresh):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)
        import memory
        memory.set_memory_dir(tempfile.mkdtemp())

    def setUp(self):
        super().setUp()
        import agent_overlay as ov
        self.ov = ov
        self.circle = ov.CircleOverlay()

    def tearDown(self):
        self.circle.close()
        self.circle.deleteLater()
        self.app.processEvents()
        super().tearDown()

    def test_microphone_off_keeps_the_mic_closed(self):
        pm.set_allowed("microphone", False)
        result = self.circle._voice_driver_factory()
        self.assertFalse(result["ok"])
        self.assertIn("Permissions", result["reason"])

    def test_voice_replies_off_shows_text_only(self):
        pm.set_allowed("voice_replies", False)
        started = []
        real = self.ov.SpeechWorker
        self.ov.SpeechWorker = lambda *a, **k: started.append(a) or real(*a, **k)
        try:
            self.circle._show_response("Hello there, sir.", speak=True)
        finally:
            self.ov.SpeechWorker = real
        self.assertEqual(started, [])
        self.assertEqual(self.circle._state, self.ov.STATE_RESPONDING)
        self.circle._transition_timer.stop()

    def test_announcements_off_queues_nothing(self):
        pm.set_allowed("announcements", False)
        self.circle.announce_panel_event("The IDE is done with its task, sir.")
        self.assertEqual(list(self.circle._pending_panel_announcements), [])


class PageTests(_Fresh):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def pump(self, secs=0.45):
        end = time.time() + secs
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def find(self, win, name, item=None):
        item = item or win.contentItem()
        if item.objectName() == name:
            return item
        for child in item.childItems():
            hit = self.find(win, name, child)
            if hit is not None:
                return hit
        return None

    def test_page_sits_between_profile_and_keys(self):
        import settings_panel
        self.assertEqual(settings_panel.PAGES, ("profile", "permissions", "keys", "skills"))

    def test_page_lists_every_permission_and_follows_changes(self):
        import settings_panel
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtTest import QTest
        engine, backend, win = settings_panel.create_window("permissions")
        try:
            win.resize(860, 1400)
            self.pump(0.9)
            self.assertEqual(win.property("page"), "permissions")
            for perm in pm.PERMISSIONS:
                self.assertIsNotNone(self.find(win, "permSwitch_" + perm["id"]), perm["id"])
            self.assertEqual(backend.property("permissionsAllowed"), len(pm.PERMISSIONS))

            # a real click on a switch saves it
            sw = self.find(win, "permSwitch_web_search")
            pos = sw.mapToScene(QPointF(sw.width() / 2, sw.height() / 2)).toPoint()
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, pos)
            self.pump()
            self.assertFalse(pm.is_allowed("web_search"))
            self.assertFalse(sw.property("checked"))
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, pos)
            self.pump()
            self.assertTrue(pm.is_allowed("web_search"))

            # changes made elsewhere show up; children of an off parent lock
            pm.set_allowed("workspace", False)
            self.pump()
            git = self.find(win, "permSwitch_git")
            self.assertFalse(git.property("enabled"))
            self.assertEqual(backend.property("permissionsAllowed"), len(pm.PERMISSIONS) - 4)

            backend.setAllPermissions(True)
            self.pump()
            self.assertTrue(git.property("enabled"))
            self.assertTrue(all(pm.snapshot().values()))
        finally:
            backend.shutdown()
            win.close()
            win.deleteLater()
            self.pump(0.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
