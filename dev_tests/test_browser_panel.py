"""The Browser panel (friday_browser): address-bar logic, history, tabs,
Friday's own tab, the window (loads with no QML warnings), real key input,
registration as one of Friday's panels, and web_search's DuckDuckGo
fallback.

Needs PySide6 with Qt WebEngine and a display (Xvfb works):
    python dev_tests/test_browser_panel.py
"""
from pathlib import Path
import os
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-browser-panel-"))
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import friday_browser  # noqa: E402
from friday_browser import history, search  # noqa: E402

HAVE_ENGINE = friday_browser.initialize_web_engine()

from PySide6.QtCore import QEventLoop, Qt, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
MESSAGES = []
qInstallMessageHandler(lambda mode, ctx, msg: MESSAGES.append(msg))

import qt_panel_bridge  # noqa: E402
qt_panel_bridge.get_dispatcher("test")

FIXTURE = """<!DOCTYPE html><html><head><title>Keys</title></head><body>
<form id=f onsubmit="document.getElementById('out').innerText='submitted:' +
  document.getElementById('q').value; return false;">
<input id=q name=q value=""></form><div id=out></div>
<input id=k onkeydown="document.getElementById('out').innerText='key:' + event.key + ':' + event.isTrusted">
</body></html>"""


def pump(ms=50, until=None, timeout=8000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


def in_thread(fn, timeout=40):
    """Run fn on a worker thread (like Friday's AIWorker) while pumping Qt."""
    box = {}

    def run():
        try:
            box["value"] = fn()
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc

    t = threading.Thread(target=run, daemon=True)
    t.start()
    pump(30, until=lambda: not t.is_alive(), timeout=timeout * 1000)
    if "error" in box:
        raise box["error"]
    return box.get("value")


def real_warnings():
    noise = ("DRI3", "Sandboxing", "GpuControl", "command_buffer", "Release of profile requested")
    return [m for m in MESSAGES if not any(n in m for n in noise)]


class AddressBarLogic(unittest.TestCase):
    def test_urls_and_searches(self):
        self.assertEqual(search.to_url("example.com"), ("https://example.com", False))
        self.assertEqual(search.to_url("docs.python.org/3/library"), ("https://docs.python.org/3/library", False))
        self.assertEqual(search.to_url("localhost:8000/x"), ("http://localhost:8000/x", False))
        self.assertEqual(search.to_url("192.168.1.4:3000"), ("http://192.168.1.4:3000", False))
        self.assertEqual(search.to_url("https://a.b/c?d=1"), ("https://a.b/c?d=1", False))
        self.assertEqual(search.to_url("file:///tmp/x.html"), ("file:///tmp/x.html", False))
        url, is_search = search.to_url("best laptops 2026")
        self.assertTrue(is_search)
        self.assertEqual(url, "https://duckduckgo.com/?q=best+laptops+2026&ia=web")
        self.assertTrue(search.to_url("python")[1])                 # one word -> search
        self.assertTrue(search.to_url("what is example.com")[1])     # spaces -> search
        self.assertEqual(search.to_url("  "), ("", False))

    def test_search_pages_show_their_query(self):
        url = search.search_url("qt quick")
        self.assertEqual(search.display_url(url), "qt quick")
        self.assertEqual(search.display_url("https://example.com/a"), "https://example.com/a")
        self.assertEqual(search.host_of("https://www.example.com/a"), "example.com")
        for host, letter in (("en.wikipedia.org", "W"), ("docs.python.org", "P"),
                             ("bbc.co.uk", "B"), ("github.com", "G"), ("localhost", "L"),
                             ("192.168.1.4", "1"), ("", "?")):
            self.assertEqual(search.site_letter(host), letter, host)


class HistoryStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        history.set_path(os.path.join(self.tmp, "h.json"))

    def tearDown(self):
        history.set_path(None)

    def test_visits_dedupe_titles_and_persist(self):
        history.add("https://a.com/", "A")
        history.add("https://b.com/x", "")
        history.set_title("https://b.com/x", "Bee")
        history.add("https://a.com/", "A again")
        rows = history.entries()
        self.assertEqual([r["url"] for r in rows], ["https://a.com/", "https://b.com/x"])
        self.assertEqual(rows[0]["visits"], 2)
        self.assertEqual(rows[1]["title"], "Bee")
        self.assertFalse(history.add("about:blank"))
        self.assertFalse(history.add("data:text/html,x"))
        history.set_path(os.path.join(self.tmp, "h.json"))         # reload from disk
        self.assertEqual(len(history.entries()), 2)

    def test_suggest_matches_and_top_sites(self):
        history.add("https://github.com/joshua", "Joshua on GitHub")
        history.add("https://docs.github.com/en", "GitHub Docs")
        history.add("https://github.com/joshua", "Joshua on GitHub")
        history.add(search.search_url("github"), "github at DuckDuckGo")
        sug = history.suggest("git")
        self.assertEqual(sug[0]["url"], "https://github.com/joshua")   # most visited prefix match
        self.assertFalse(any(search.is_search_url(s["url"]) for s in sug))
        found = history.matches("docs")
        self.assertEqual([m["url"] for m in found], ["https://docs.github.com/en"])
        self.assertEqual(found[0]["day"], "Today")
        self.assertIn("DuckDuckGo search", history.matches("github at")[0]["label"])
        top = history.top_sites()
        self.assertEqual(top[0]["host"], "github.com")
        self.assertEqual(top[0]["letter"], "G")
        self.assertEqual(found[0]["letter"], "G")          # docs.github.com
        self.assertTrue(history.remove("https://docs.github.com/en"))
        history.clear()
        self.assertEqual(history.entries(), [])


@unittest.skipUnless(HAVE_ENGINE, "Qt WebEngine isn't available")
class BackendTabs(unittest.TestCase):
    def setUp(self):
        from friday_browser.backend import BrowserBackend
        history.set_path(os.path.join(tempfile.mkdtemp(), "h.json"))
        self.b = BrowserBackend()
        self.cmds = []
        self.b.tabCommand.connect(lambda t, r, a, arg: self.cmds.append((t, a, arg)))

    def tearDown(self):
        self.b.shutdown()
        history.set_path(None)

    def test_tabs_open_close_and_never_empty(self):
        first = self.b.currentTabId
        second = self.b.newTab("https://example.com", True)
        self.assertEqual(self.b.currentTabId, second)
        self.assertEqual(self.b.currentTab["url"], "https://example.com")
        self.b.closeTab(second)
        self.assertEqual(self.b.currentTabId, first)
        self.b.closeTab(first)
        self.assertEqual(self.b.tabs.rowCount(), 1)                # a fresh blank tab
        self.assertNotEqual(self.b.currentTabId, first)
        a = self.b.currentTabId
        b = self.b.newTab("", True)
        self.b.cycle(1)
        self.assertEqual(self.b.currentTabId, a)
        self.b.cycle(-1)
        self.assertEqual(self.b.currentTabId, b)

    def test_address_bar_loads_urls_and_searches(self):
        self.b.navigate("example.org")
        self.assertEqual(self.cmds[-1][1:], ("load", "https://example.org"))
        self.b.navigate("weather in lagos")
        self.assertIn("duckduckgo.com/?q=weather+in+lagos", self.cmds[-1][2])
        sug = self.b.suggest("weather in lagos")
        self.assertEqual(sug[0]["kind"], "search")
        sug = self.b.suggest("example.org")
        self.assertEqual((sug[0]["kind"], sug[-1]["kind"]), ("url", "search"))

    def test_friday_gets_his_own_tab(self):
        blank = self.b.currentTabId
        tid = self.b.friday_tab()
        self.assertEqual(tid, blank)                    # an empty new tab is reused
        self.assertTrue(self.b.tab(tid)["friday"])
        self.assertEqual(self.b.fridayTabId, tid)
        user = self.b.newTab("https://user.example", True)
        self.assertEqual(self.b.friday_tab(), tid)      # comes back to his tab
        self.assertEqual(self.b.currentTabId, tid)
        self.assertTrue(self.b.close_friday_tab())
        self.assertEqual(self.b.fridayTabId, 0)
        again = self.b.friday_tab()                     # user's tab isn't blank -> new tab
        self.assertNotIn(again, (tid, user))

    def test_load_reports_feed_history_and_waiters(self):
        tid = self.b.currentTabId
        got = []
        self.b.wait_load(tid, got.append)
        self.b.reportState(tid, {"title": "Example", "url": "https://example.com/", "loading": False})
        self.b.reportLoad(tid, "started", "https://example.com/", "")
        self.assertEqual(got, [])
        self.b.reportLoad(tid, "succeeded", "https://example.com/", "")
        self.assertEqual(got[0]["status"], "succeeded")
        self.assertEqual(history.entries()[0]["title"], "Example")

    def test_friday_badge_shows_and_fades(self):
        self.b.set_friday_action("Reading the page")
        self.assertTrue(self.b.fridayActive)
        self.assertEqual(self.b.fridayAction, "Reading the page")
        cancelled = []
        self.b.command(self.b.currentTabId, "js", "1", lambda ok, res: cancelled.append((ok, res)))
        self.b.stopFriday()
        self.assertFalse(self.b.fridayActive)
        self.assertEqual(cancelled[0][0], False)        # his in-flight step is cancelled
        self.assertIn("Stop", cancelled[0][1])
        from friday_browser import control
        self.assertTrue(self.b.stopped_recently(control.STOP_SECONDS))
        with self.assertRaises(control.BrowserError) as ctx:
            control._check_stopped(self.b)              # his next browser_* call is refused
        self.assertIn("pressed Stop", str(ctx.exception))
        self.b.clear_stop()
        control._check_stopped(self.b)


@unittest.skipUnless(HAVE_ENGINE, "Qt WebEngine isn't available")
class BrowserWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        history.set_path(os.path.join(tempfile.mkdtemp(), "h.json"))
        cls.dir = tempfile.mkdtemp()
        cls.page = os.path.join(cls.dir, "keys.html")
        with open(cls.page, "w", encoding="utf-8") as fh:
            fh.write(FIXTURE)
        del MESSAGES[:]
        cls.engine, cls.backend, cls.win = friday_browser.create_window("")
        pump(800)

    @classmethod
    def tearDownClass(cls):
        from PySide6.QtCore import QMetaObject
        QMetaObject.invokeMethod(cls.win, "animatedClose")
        pump(400)
        history.set_path(None)

    def test_1_window_loads_without_qml_warnings(self):
        self.assertTrue(self.win.isVisible())
        self.assertEqual(real_warnings(), [])
        self.assertEqual(self.backend.tabs.rowCount(), 1)

    def test_2_real_key_input_reaches_the_page(self):
        from friday_browser import control, js
        url = "file://" + self.page
        in_thread(lambda: control.navigate(url))
        original = js.key_fallback
        js.key_fallback = lambda *a: (_ for _ in ()).throw(AssertionError("fallback used"))
        try:
            in_thread(lambda: control.press_key("#k", "x"))
            out = in_thread(lambda: control.run_js(js.read_text("#out")))["text"]
            self.assertEqual(out, "key:x:true")          # trusted, real keyboard event
            in_thread(lambda: control.run_js(js.fill("#q", "hello")))
            in_thread(lambda: control.press_key("#q", "Enter"))
            out = in_thread(lambda: control.run_js(js.read_text("#out")))["text"]
            self.assertEqual(out, "submitted:hello")     # Enter's default action ran
        finally:
            js.key_fallback = original
        self.assertEqual(real_warnings(), [])

    def test_2b_the_badge_stop_button_stops_friday(self):
        self.backend.set_friday_action("Reading the page")
        pump(400)
        stop = None
        stack = [self.win.contentItem()]
        while stack:
            it = stack.pop()
            if it.objectName() == "fridayStopButton":
                stop = it
                break
            if "WebEngine" in it.metaObject().className():
                continue                  # don't walk into Chromium's own items
            stack.extend(it.childItems())
        self.assertIsNotNone(stop)
        self.assertTrue(stop.isVisible())
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        pos = stop.mapToScene(stop.boundingRect().center())
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, QPoint(int(pos.x()), int(pos.y())))
        pump(400)
        self.assertFalse(self.backend.fridayActive)
        out = in_thread(lambda: __import__("browser_tools").browser_read_text())
        self.assertIn("pressed Stop", out)
        self.backend.clear_stop()
        self.assertEqual(real_warnings(), [])

    def test_3_open_url_adds_a_tab(self):
        panel = friday_browser.BrowserPanel.__new__(friday_browser.BrowserPanel)
        panel._backend = self.backend
        before = self.backend.tabs.rowCount()
        panel.open_url("file://" + self.page)
        pump(300)
        self.assertEqual(self.backend.tabs.rowCount(), before + 1)
        pump(until=lambda: self.backend.currentTab.get("title") == "Keys")

    @unittest.skipUnless(os.environ.get("FRIDAY_NET_TESTS", "1") == "1", "network tests off")
    def test_4_duckduckgo_search_in_the_panel(self):
        import urllib.request
        try:
            urllib.request.urlopen("https://duckduckgo.com/", timeout=5)
        except Exception:  # noqa: BLE001
            self.skipTest("no internet")
        import browser_tools
        out = in_thread(lambda: browser_tools.browser_search("qt quick webengine"), timeout=60)
        if "human check" in out:
            self.skipTest("DuckDuckGo asked for a human check from this network")
        self.assertIn("DuckDuckGo results", out)
        self.assertIn("1. ", out)
        self.assertIn("http", out)


class Registration(unittest.TestCase):
    def test_browser_is_one_of_fridays_panels(self):
        import app_panels
        self.assertEqual(app_panels.resolve_app_key("browser"), "browser")
        self.assertEqual(app_panels.resolve_app_key("web browser"), "browser")
        self.assertIn("browser", app_panels.CUSTOM_PANEL_APPS)
        self.assertIs(app_panels._CUSTOM_PANEL_CLASSES["browser"], friday_browser.BrowserPanel)

    def test_chrome_and_calculator_panels_are_gone(self):
        import app_panels
        self.assertNotIn("chrome", app_panels.KNOWN_APPS)
        self.assertNotIn("calculator", app_panels.KNOWN_APPS)
        self.assertEqual(app_panels.EMBEDDABLE_APPS, set())
        # "chrome" is Friday's own Browser now; Calculator isn't anything
        self.assertEqual(app_panels.resolve_app_key("chrome"), "browser")
        self.assertEqual(app_panels.resolve_app_key("google chrome"), "browser")
        self.assertIsNone(app_panels.resolve_app_key("calculator"))
        self.assertNotIn("Calculator", app_panels.known_app_labels())
        self.assertNotIn("Chrome", app_panels.known_app_labels())
        import window_backend
        with self.assertRaises(ValueError):
            window_backend.RealLauncher().launch("chrome", url="https://x.com")
        with self.assertRaises(ValueError):
            window_backend.RealLauncher().launch("calculator")

    def test_tool_descriptions_point_at_the_browser(self):
        import tool_schemas
        by_name = {t["function"]["name"]: t["function"] for t in tool_schemas.TOOL_SCHEMAS}
        open_app = by_name["open_app"]
        names = open_app["parameters"]["properties"]["name"]["description"]
        self.assertIn("'browser'", names)
        self.assertNotIn("calculator", names)
        self.assertNotIn("chrome", names)
        self.assertIn("Browser only", open_app["parameters"]["properties"]["url"]["description"])
        self.assertIn("Browser panel", by_name["web_search"]["description"])
        self.assertIn("Browser panel", by_name["ide_open_in_browser"]["description"])
        self.assertNotIn("default web browser", by_name["ide_open_in_browser"]["description"])

    def test_the_system_prompt_splits_research_and_hands_on_web_work(self):
        text = (ROOT / "personality.md").read_text(encoding="utf-8")
        self.assertIn("Research happens in the background; hands-on web tasks happen in your Browser", text)
        self.assertIn("hidden background", text)
        self.assertIn("watches you work in real time", text)
        self.assertIn("Settings > Permissions belongs to the user alone", text)
        self.assertIn("ide_open_in_browser", text)
        self.assertIn("no Chrome panel", text)
        self.assertNotIn("open the calculator", text.lower())
        self.assertNotIn("in the system browser", text)


class WebRouting(unittest.TestCase):
    """web_search runs in the hidden background browser (Tavily only as a
    backup) and never opens the panel; the IDE's Open in Browser /
    dev-server auto-open and links clicked in Friday's chat open in
    Friday's visible Browser."""

    def setUp(self):
        import agent_tools
        from friday_browser import background
        self.at = agent_tools
        self.bg = background
        self.saved_bg = background.search_web
        self.saved = {n: getattr(agent_tools, n) for n in (
            "_tavily_search", "_settings_tavily_key", "_panel_manager", "open_in_friday_browser",
            "is_agent_mode_on", "_ide_app", "_run_on_main")}
        self.env_key = os.environ.pop("TAVILY_API_KEY", None)
        self.calls = []
        agent_tools._tavily_search = lambda q, k: self.calls.append(("tavily", q, k)) or f"TAVILY:{q}"

    def tearDown(self):
        for n, v in self.saved.items():
            setattr(self.at, n, v)
        self.bg.search_web = self.saved_bg
        if self.env_key:
            os.environ["TAVILY_API_KEY"] = self.env_key

    def _background(self, results=None, blocked=False, error=None):
        def fake(q):
            self.calls.append(("background", q))
            if error:
                raise self.bg.BackgroundError(error)
            return {"results": results if results is not None else
                    [{"title": "A", "url": "https://a.example", "snippet": "snip"}],
                    "url": "", "blocked": blocked, "engine": "background"}
        self.bg.search_web = fake

    def test_search_runs_in_the_background_even_with_a_tavily_key(self):
        self._background()
        self.at._settings_tavily_key = lambda: "tvly-key"
        out = self.at.web_search("lagos weather")
        self.assertTrue(out.startswith("DuckDuckGo results"))
        self.assertIn("searched in the background", out)
        self.assertIn("A -- https://a.example", out)
        self.assertEqual([c[0] for c in self.calls], ["background"])   # Tavily never asked

    def test_tavily_is_the_backup_when_the_background_search_fails(self):
        self.at._settings_tavily_key = lambda: "tvly-key"
        for kw, why in (({"results": []}, "found nothing"), ({"error": "timed out"}, "timed out"),
                        ({"results": [], "blocked": True}, "human check")):
            self.calls.clear()
            self._background(**kw)
            out = self.at.web_search("x")
            self.assertEqual([c[0] for c in self.calls], ["background", "tavily"], why)
            self.assertIn("TAVILY:x", out)
            self.assertIn(why, out)

    def test_honest_message_with_neither(self):
        self._background(error="WebEngine unavailable")
        self.at._settings_tavily_key = lambda: ""
        out = self.at.web_search("x")
        self.assertIn("came up empty", out)
        self.assertIn("WebEngine unavailable", out)
        self.assertIn("Tavily", out)

    def test_research_never_opens_the_browser_panel(self):
        opened = []

        class FakeManager:
            def open(self, *a, **k):
                opened.append(a)
        self.at._panel_manager = FakeManager()
        self._background()
        self.at.web_search("x")
        self.assertEqual(opened, [])

    def test_open_in_friday_browser_opens_a_browser_tab(self):
        opened = []

        class FakeManager:
            def open(self, name, url=None, content=None):
                opened.append((name, url))
                return f"Opened {url} in a new Browser tab."
        self.at._panel_manager = FakeManager()
        self.assertIn("new Browser tab", self.at.open_in_friday_browser("http://localhost:5173"))
        self.assertEqual(opened, [("browser", "http://localhost:5173")])
        self.assertTrue(self.at.open_in_friday_browser("  ").startswith("Couldn't"))

    def test_ide_open_in_browser_opens_friday_browser(self):
        opened = []
        self.at.open_in_friday_browser = lambda url: opened.append(url) or "Opened."
        self.at.is_agent_mode_on = lambda: True
        self.at._run_on_main = lambda fn: fn()

        class FakeIDE:
            server_url = None
            path = "/tmp/site/index.html"

            def _current_path(self):
                return self.path
        ide = FakeIDE()
        self.at._ide_app = ide
        out = self.at.ide_open_in_browser()
        self.assertEqual(opened, ["file:///tmp/site/index.html"])
        self.assertIn("Browser panel", out)
        ide.server_url = "http://127.0.0.1:8000"
        self.at.ide_open_in_browser()
        self.assertEqual(opened[-1], "http://127.0.0.1:8000")
        ide.server_url, ide.path = None, "/tmp/site/app.py"
        self.assertIn("Nothing to open", self.at.ide_open_in_browser())

    def test_the_ides_own_open_url_goes_to_friday_browser(self):
        # Run > Open in Browser, the dev-server auto-open and the HTML preview
        # all go through IDEApp.open_url
        ide_mod = self.at._ide_module             # ide/ide.py, as agent_tools loads it
        opened = []
        self.at.open_in_friday_browser = lambda url: opened.append(url) or "Opened."
        import webbrowser
        real_open = webbrowser.open
        webbrowser.open = lambda *a, **k: self.fail("the system browser was used")
        try:
            fake = type("FakeIDE", (), {"after": lambda self, ms, fn: fn()})()
            ide_mod.IDEApp.open_url(fake, "http://localhost:3000")
            pump(until=lambda: opened == ["http://localhost:3000"], timeout=3000)
        finally:
            webbrowser.open = real_open

    def test_chat_links_open_in_friday_browser(self):
        from friday_chat.backend import ChatBackend
        opened = []
        self.at.open_in_friday_browser = lambda url: opened.append(url) or "Opened."
        fake = type("FakeChat", (), {})()
        ChatBackend.openLink(fake, "https://example.com/article")
        pump(until=lambda: opened == ["https://example.com/article"], timeout=3000)
        src = (ROOT / "friday_chat" / "qml" / "MessageDelegate.qml").read_text(encoding="utf-8")
        self.assertIn("backend.openLink(link)", src)
        self.assertNotIn("Qt.openUrlExternally", src)


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    sys.stdout.flush()
    os._exit(0 if result.wasSuccessful() else 1)
