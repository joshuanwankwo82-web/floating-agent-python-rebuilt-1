"""Friday's theme toggle: right-click the circle -> Theme -> Grey (default) /
Black / White, applied live to every open panel and remembered.

Run with:  DISPLAY=:99 python dev_tests/test_theme_toggle.py
"""
import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "ide"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_TMP = tempfile.mkdtemp()
os.environ["FRIDAY_MEMORY_PATH"] = _TMP

import friday_theme  # noqa: E402

friday_theme.set_path(os.path.join(_TMP, "theme.json"))

from PySide6.QtCore import QtMsgType, qInstallMessageHandler  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QML_WARNINGS = []


def _qt_messages(kind, _ctx, text):
    if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg) and ".qml" in text:
        QML_WARNINGS.append(text)


qInstallMessageHandler(_qt_messages)


def pump(app, secs=0.45):
    end = time.time() + secs
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


class ThemeStoreTests(unittest.TestCase):
    """friday_theme on its own (no Qt/Tk)."""

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "theme.json")
        friday_theme.set_path(self.path)

    def tearDown(self):
        friday_theme.set_path(os.path.join(_TMP, "theme.json"))

    def test_default_is_grey_and_names(self):
        self.assertEqual(friday_theme.current(), "grey")
        self.assertEqual(friday_theme.THEME_NAMES, ("grey", "black", "white"))

    def test_saved_and_reloaded(self):
        friday_theme.set_theme("white")
        self.assertTrue(os.path.exists(self.path))
        friday_theme.set_path(None)
        friday_theme.set_path(self.path)            # drop the cache
        self.assertEqual(friday_theme.current(), "white")

    def test_aliases_and_bad_names(self):
        self.assertEqual(friday_theme.normalize("Gray"), "grey")
        self.assertEqual(friday_theme.normalize("light"), "white")
        with self.assertRaises(ValueError):
            friday_theme.set_theme("purple")

    def test_listeners_and_source(self):
        seen = []
        fn = lambda name, source: seen.append((name, source))  # noqa: E731
        friday_theme.add_listener(fn)
        try:
            friday_theme.set_theme("black")
            friday_theme.set_theme("black", source="ide")   # no change from a source: quiet
            friday_theme.set_theme("white", source="ide")
        finally:
            friday_theme.remove_listener(fn)
        self.assertEqual(seen, [("black", None), ("white", "ide")])

    def test_corrupt_file_falls_back(self):
        with open(self.path, "w") as fh:
            fh.write("{not json")
        friday_theme.set_path(None)
        friday_theme.set_path(self.path)
        self.assertEqual(friday_theme.current(), "grey")

    def test_qml_palettes_cover_every_key(self):
        keys = set(friday_theme.QML_PALETTES["grey"])
        for name in friday_theme.THEME_NAMES:
            self.assertEqual(set(friday_theme.QML_PALETTES[name]), keys, name)
            self.assertEqual(set(friday_theme.PILL_PALETTES[name]),
                             set(friday_theme.PILL_PALETTES["grey"]), name)
        from friday_chat.palette import CHAT_PALETTES
        for name in friday_theme.THEME_NAMES:
            self.assertEqual(set(CHAT_PALETTES[name]), set(CHAT_PALETTES["grey"]), name)


class RethemeTkTests(unittest.TestCase):
    """retheme_tk recolours a built Tk/CTk window in place."""

    @classmethod
    def setUpClass(cls):
        import ide
        cls.ide = ide
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_tk_and_ctk_widgets_follow_and_keep_text(self):
        import customtkinter as ctk
        G, W, B = (self.ide.THEMES[n] for n in ("grey", "white", "black"))
        top = tk.Toplevel(self.root, bg=G["border_hi"])
        frame = ctk.CTkFrame(top, fg_color=G["panel"], corner_radius=0)
        frame.pack()
        label = ctk.CTkLabel(frame, text="hi", text_color=G["fg_dim"])
        label.pack()
        text = tk.Text(top, bg=G["editor"], fg=G["fg"], insertbackground=G["caret"])
        text.insert("1.0", "keep me")
        text.tag_configure("err", foreground=G["danger"])
        text.pack()
        canvas = tk.Canvas(top, bg=G["panel"], highlightthickness=0)
        item = canvas.create_oval(1, 1, 9, 9, fill=G["accent"], outline="")
        canvas.pack()
        other = tk.Label(top, bg="#123456", fg="#abcdef")      # not from the palette
        other.pack()

        class Custom(tk.Frame):
            pass
        custom = Custom(top, bg=G["panel"])
        custom.hover_bg = G["hover"]
        custom.pack()
        top.update_idletasks()

        changed = friday_theme.retheme_tk(top, G, W)
        top.update_idletasks()
        self.assertGreater(changed, 5)
        self.assertEqual(str(top.cget("bg")).lower(), W["border_hi"].lower())
        self.assertEqual(frame.cget("fg_color").lower(), W["panel"].lower())
        self.assertEqual(label.cget("text_color").lower(), W["fg_dim"].lower())
        self.assertEqual(str(text.cget("bg")).lower(), W["editor"].lower())
        self.assertEqual(str(text.cget("fg")).lower(), W["fg"].lower())
        self.assertEqual(str(text.tag_cget("err", "foreground")).lower(), W["danger"].lower())
        self.assertEqual(text.get("1.0", "end-1c"), "keep me")
        self.assertEqual(str(canvas.itemcget(item, "fill")).lower(), W["accent"].lower())
        self.assertEqual(str(other.cget("bg")).lower(), "#123456")
        self.assertEqual(custom.hover_bg.lower(), W["hover"].lower())

        # and on again: white -> black remembers each spot's role
        friday_theme.retheme_tk(top, W, B)
        top.update_idletasks()
        self.assertEqual(str(text.cget("bg")).lower(), B["editor"].lower())
        self.assertEqual(frame.cget("fg_color").lower(), B["panel"].lower())
        friday_theme.retheme_tk(top, B, G)
        self.assertEqual(str(top.cget("bg")).lower(), G["border_hi"].lower())
        top.destroy()


class LiveThemeTests(unittest.TestCase):
    """The circle's menu and every kind of open panel."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        import memory
        memory.set_memory_dir(_TMP)
        friday_theme.set_path(os.path.join(_TMP, "theme.json"))
        import agent_overlay as ov
        import agent_tools
        import ide
        cls.ov, cls.agent_tools, cls.ide = ov, agent_tools, ide
        cls.circle = ov.CircleOverlay()
        cls.circle.show()
        pump(cls.app, 0.6)

    @classmethod
    def tearDownClass(cls):
        friday_theme.set_theme("grey")
        pump(cls.app, 0.3)
        cls.circle.close()
        pump(cls.app, 0.1)

    def tearDown(self):
        friday_theme.set_theme("grey")
        pump(self.app, 0.3)

    def theme_menu(self):
        menu = self.circle._build_context_menu()
        acts = [a for a in menu.actions() if a.text() == "Theme"]
        self.assertEqual(len(acts), 1)
        return menu, acts[0].menu()

    def test_menu_lists_three_themes_with_a_check(self):
        _menu, sub = self.theme_menu()
        labels = [a.text() for a in sub.actions()]
        self.assertEqual(labels, ["Grey (default)", "Black", "White"])
        self.assertEqual([a.isChecked() for a in sub.actions()], [True, False, False])
        self.assertTrue(all(a.isCheckable() for a in sub.actions()))

    def test_picking_from_the_menu_switches_and_saves(self):
        _menu, sub = self.theme_menu()
        sub.actions()[2].trigger()                      # White
        pump(self.app, 0.2)
        self.assertEqual(friday_theme.current(), "white")
        self.assertEqual(self.ide.active_theme(), "white")
        self.assertEqual(self.ide.C["editor"], self.ide.THEMES["white"]["editor"])
        _menu, sub = self.theme_menu()
        self.assertEqual([a.isChecked() for a in sub.actions()], [False, False, True])
        self.assertIn(self.ide.THEMES["white"]["panel"], self.circle._build_context_menu().styleSheet())

    def test_open_settings_and_chat_restyle_live(self):
        import qt_panel_bridge
        from settings_panel import SettingsPanel
        from friday_chat import ChatPanel, make_backend
        settings = SettingsPanel()
        chat = ChatPanel(backend=make_backend(live=False, seed_demo=False))
        pump(self.app, 1.0)
        try:
            ctx_s = settings._engine.rootContext()
            ctx_c = chat._engine.rootContext()
            self.assertEqual(ctx_s.contextProperty("theme")["panel"], self.ide.THEMES["grey"]["panel"])
            # through the real manager the overlay broadcasts to
            mgr = self.agent_tools._panel_manager
            with mgr._lock:
                mgr._panels["settings_t"] = {"frame": settings}
                mgr._panels["chat_t"] = {"frame": chat}
            try:
                self.circle.set_theme("black")
                pump(self.app, 0.6)
                self.assertEqual(ctx_s.contextProperty("theme")["panel"],
                                 self.ide.THEMES["black"]["panel"])
                self.assertEqual(ctx_c.contextProperty("chat")["background"], "#050507")
                self.circle.set_theme("white")
                pump(self.app, 0.6)
                self.assertEqual(ctx_c.contextProperty("chat")["background"], "#ffffff")
                self.assertEqual(ctx_c.contextProperty("theme")["fg"], self.ide.THEMES["white"]["fg"])
            finally:
                with mgr._lock:
                    mgr._panels.pop("settings_t", None)
                    mgr._panels.pop("chat_t", None)
        finally:
            settings.destroy()
            chat.destroy()
            pump(self.app, 0.4)
        self.assertTrue(qt_panel_bridge is not None)

    def test_new_panels_open_in_the_saved_theme(self):
        from settings_panel import SettingsPanel
        self.circle.set_theme("white")
        pump(self.app, 0.2)
        panel = SettingsPanel()
        pump(self.app, 0.8)
        try:
            self.assertEqual(panel._engine.rootContext().contextProperty("theme")["panel"],
                             self.ide.THEMES["white"]["panel"])
        finally:
            panel.destroy()
            pump(self.app, 0.3)

    def test_pills_follow(self):
        from friday_overlay import pills
        ctrl = pills.controller()
        self.assertIsNotNone(ctrl)

        class Master:
            def after(self, _ms, fn):
                fn()

            def bind(self, *a, **k):
                pass
        pill = pills.MinimizedPill(Master(), "To-do")
        pump(self.app, 0.6)
        try:
            ctx = ctrl._engine.rootContext()
            self.assertEqual(ctx.contextProperty("pillTheme")["fill"], "#1c1c21")
            self.circle.set_theme("white")
            pump(self.app, 0.6)
            self.assertEqual(ctx.contextProperty("pillTheme")["fill"], "#ffffff")
            row = ctrl._model.rows[ctrl._model.find(pill.pill_id)]
            self.assertEqual(row["tint"], self.ide.THEMES["white"]["border"])
        finally:
            pill.destroy()
            pump(self.app, 0.5)

    def test_tk_app_panel_recoloured_on_its_thread(self):
        mgr = self.agent_tools._panel_manager
        mgr._ensure_host()
        made = queue.Queue()

        def build():
            top = tk.Toplevel(mgr._root, bg=self.ide.C["border_hi"])
            body = tk.Text(top, bg=self.ide.C["editor"], fg=self.ide.C["fg"])
            body.insert("1.0", "draft")
            body.pack()
            made.put((top, body, threading.current_thread()))
        mgr._bridge.post(build)
        top, body, thread = made.get(timeout=5)
        with mgr._lock:
            mgr._panels["todo_t"] = {"frame": top}
        try:
            self.circle.set_theme("white")
            time.sleep(0.4)
            out = queue.Queue()
            mgr._bridge.post(lambda: out.put((str(body.cget("bg")), body.get("1.0", "end-1c"))))
            bg, txt = out.get(timeout=5)
            self.assertEqual(bg.lower(), self.ide.THEMES["white"]["editor"])
            self.assertEqual(txt, "draft")
            self.assertEqual(thread.name, "Friday-AppPanels-Tk")
        finally:
            with mgr._lock:
                mgr._panels.pop("todo_t", None)
            friday_theme.set_theme("grey")
            time.sleep(0.3)
            mgr._bridge.post(top.destroy)

    def test_ide_windows_get_the_broadcast_and_their_menu_goes_global(self):
        calls = []

        class FakeIDE:
            theme_name = "grey"

            def run_later(self, _ms, fn):
                fn()

            def set_theme(self, name, _from_friday=False):
                calls.append((self, name, _from_friday))
        a, b = FakeIDE(), FakeIDE()
        saved = list(self.agent_tools._ide_apps)
        self.agent_tools._ide_apps[:] = [a, b]
        try:
            friday_theme.set_theme("black", source=a)       # a's own menu was used
            pump(self.app, 0.2)
            self.assertEqual(calls, [(b, "black", True)])
            self.assertEqual(friday_theme.current(), "black")
        finally:
            self.agent_tools._ide_apps[:] = saved

    def test_no_qml_warnings(self):
        self.assertEqual(QML_WARNINGS, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
