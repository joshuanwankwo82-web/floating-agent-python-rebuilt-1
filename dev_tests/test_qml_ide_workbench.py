"""Workbench regression suite for the QML IDE (replaces the old
CustomTkinter test_quiet_workbench_gui.py, same behaviours):

  * every menu item and every ide.call("...") in the QML resolves to a
    real controller method (no dead buttons),
  * editor open / edit / dirty tab / save / highlight,
  * chat: duplicate-send guard, a reply arriving from a foreign thread,
    inline option buttons + a custom answer, build-phase upsert,
    proactive messages, workspace-reference attachments,
  * a theme switch keeps unsaved buffers, cursor, chat transcript,
    draft and the pending reply,
  * find / replace, sidebar / chat / terminal visibility toggles,
    many tabs all reachable, terminal history,
  * a late reply after the window closed is dropped harmlessly.

    DISPLAY=:99 python dev_tests/test_qml_ide_workbench.py
"""
import os
import re
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ide"))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

import friday_theme  # noqa: E402
friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))
import ide as ide_mod  # noqa: E402
from friday_ide import menus  # noqa: E402

QML_DIR = os.path.join(ROOT, "ide", "friday_ide", "qml")


def pump(app, seconds=0.15):
    end = time.time() + seconds
    while time.time() < end:
        app.process_events()
        time.sleep(0.01)


class Host:
    def __init__(self):
        self.calls, self.callbacks = [], []
        self.notify = self.build = None

    def ask(self, text, on_done):
        self.calls.append(text)
        self.callbacks.append(on_done)

    def get_circle_rect(self):
        return None

    def on_ide_closed(self, *_):
        pass

    def register_ide_chat_notify(self, handler):
        self.notify = handler

    def register_ide_build_status(self, handler):
        self.build = handler


class StaticWiring(unittest.TestCase):
    def test_every_menu_action_resolves(self):
        cls = ide_mod.IDEApp
        missing = []
        for title, items in menus.MENUS:
            for item in items:
                if item is not None and not callable(getattr(cls, item[2], None)):
                    missing.append(f"{title} > {item[0]} -> {item[2]}")
        self.assertEqual(missing, [])

    def test_every_qml_ide_call_resolves(self):
        cls = ide_mod.IDEApp
        missing = set()
        for name in os.listdir(QML_DIR):
            if not name.endswith(".qml"):
                continue
            with open(os.path.join(QML_DIR, name), encoding="utf-8") as fh:
                src = fh.read()
            for meth in re.findall(r'ide\.call\("([A-Za-z_]\w*)"', src):
                if not callable(getattr(cls, meth, None)):
                    missing.add(f"{name}: {meth}")
        self.assertEqual(sorted(missing), [])


class Workbench(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(prefix="qml-workbench-")
        self.path = os.path.join(self.ws, "main.py")
        with open(self.path, "w") as fh:
            fh.write("def f():\n    return 1\n")
        self.host = Host()
        self.app = ide_mod.IDEApp(self.ws, agent_controlled=True, agent_host=self.host)
        pump(self.app, 0.3)

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:  # noqa: BLE001
            pass
        friday_theme.set_theme("grey")

    # ---- editor --------------------------------------------------------
    def test_editor_open_edit_dirty_save_highlight(self):
        app = self.app
        app.open_file(self.path)
        pump(app)
        self.assertEqual(app.editor_text(), "def f():\n    return 1\n")
        self.assertEqual(app._st["statusLang"], "Python")
        app.insert_text(at="end", text="x = 2\n")
        app.mark_dirty()
        self.assertTrue(app.tabs.rows[0]["modified"])
        self.assertTrue(app.save_file())
        self.assertFalse(app.tabs.rows[0]["modified"])
        with open(self.path) as fh:
            self.assertTrue(fh.read().endswith("x = 2\n"))
        self.assertIsNotNone(app.highlighter)

    def test_find_and_replace(self):
        app = self.app
        app.open_file(self.path)
        pump(app)
        app.show_find(replace=True)
        self.assertEqual(app.find_update("return"), 1)
        app.replace_all_in_editor("yield")
        self.assertIn("yield 1", app.editor_text())

    def test_many_tabs_all_reachable(self):
        app = self.app
        paths = []
        for i in range(14):
            p = os.path.join(self.ws, f"file_{i:02d}.txt")
            with open(p, "w") as fh:
                fh.write(f"content {i}\n")
            paths.append(p)
            app.open_file(p)
        pump(app)
        self.assertEqual(len(app.tabs.rows), 14)
        for i, p in enumerate(paths):
            app.switch_tab(i)
            self.assertEqual(app.editor_text(), f"content {i}\n")

    # ---- chat ------------------------------------------------------------
    def test_duplicate_send_guard_and_foreign_thread_reply(self):
        app = self.app
        self.assertTrue(app.chat_submit("first"))
        self.assertFalse(app.chat_submit("second while pending"))
        self.assertEqual(self.host.calls, ["first"])
        t = threading.Thread(target=lambda: self.host.callbacks[0](True, "reply from a worker"))
        t.start()
        t.join()
        pump(app, 0.3)
        self.assertFalse(app._st["chatPending"])
        self.assertEqual(app.chatModel.rows[-1]["text"], "reply from a worker")

    def test_inline_option_buttons_and_custom_answer(self):
        app = self.app
        app.chat_submit("delete the db?")
        self.host.callbacks[0](True, "Allow it?", ["Allow", "Deny"])
        pump(app, 0.3)
        self.assertEqual(app._st["chatOptions"], ["Allow", "Deny"])
        app.chat_choose("Allow")
        self.assertEqual(self.host.calls[-1], "Allow")
        self.assertEqual(app._st["chatOptions"], [])
        self.host.callbacks[-1](True, "Which table?", ["users", "orders"])
        pump(app, 0.3)
        app.chat_submit("only the sessions table")   # custom answer
        self.assertEqual(self.host.calls[-1], "only the sessions table")
        self.assertEqual(app._st["chatOptions"], [])

    def test_build_phase_upsert_and_proactive_messages(self):
        app = self.app
        app.chat_build_status("frontend", "in_progress", "layout")
        app.chat_build_status("frontend", "done", "")
        rows = {r["key"]: r for r in app._st["chatBuild"]}
        self.assertEqual(rows["frontend"]["status"], "done")
        self.assertEqual(len(app._st["chatBuild"]), 3)
        self.host.notify("Proceeding with SQLite.")
        pump(app, 0.3)
        self.assertEqual(app.chatModel.rows[-1]["text"], "Proceeding with SQLite.")

    def test_attachment_is_a_workspace_reference(self):
        app = self.app
        app._ask = lambda kind, cb, **kw: cb([self.path])
        app.chat_attach()
        self.assertEqual(app._st["chatRefs"], ["main.py"])

    # ---- theme -----------------------------------------------------------
    def test_theme_switch_keeps_buffers_cursor_chat_and_pending(self):
        app = self.app
        app.open_file(self.path)
        pump(app)
        app.insert_text(at="end", text="UNSAVED\n")
        app.mark_dirty()
        app.set_cursor((2, 5))
        app.chat_submit("hello")
        app.chat_set_draft("half typed")
        app.set_theme("black")
        pump(app, 0.3)
        self.assertEqual(app._st["theme"], "black")
        self.assertIn("UNSAVED", app.editor_text())
        self.assertTrue(app.current_buffer()["modified"])
        self.assertEqual(app.cursor_line_col(), (2, 5))
        self.assertTrue(app._st["chatPending"])
        self.assertEqual(app._chat_state.draft, "half typed")
        self.host.callbacks[0](True, "still delivered")
        pump(app, 0.3)
        self.assertEqual(app.chatModel.rows[-1]["text"], "still delivered")

    # ---- layout toggles + terminal ---------------------------------------
    def test_sidebar_chat_terminal_visibility_is_user_controlled(self):
        app = self.app
        sb, chat = app._st["sidebarVisible"], app._st["chatVisible"]
        app.toggle_sidebar()
        app.toggle_chat()
        app.toggle_panel("terminal")
        self.assertNotEqual(app._st["sidebarVisible"], sb)
        self.assertNotEqual(app._st["chatVisible"], chat)
        self.assertTrue(app._st["panelVisible"])
        self.assertEqual(app._st["panelTab"], "terminal")

    def test_terminal_history_survives_theme_change(self):
        app = self.app
        app.run_terminal_command("echo one")
        pump(app, 0.6)
        app.set_theme("white")
        pump(app, 0.2)
        self.assertIn("echo one", app.history)
        self.assertIn("one", app.get_terminal_output())

    # ---- shutdown --------------------------------------------------------
    def test_late_reply_after_close_is_harmless(self):
        app = self.app
        app.chat_submit("slow question")
        app.destroy()
        self.host.callbacks[0](True, "too late")   # must not raise
        self.assertFalse(app.is_alive())


if __name__ == "__main__":
    prog = unittest.main(exit=False, verbosity=2)
    sys.stdout.flush()
    os._exit(0 if prog.result.wasSuccessful() else 1)
