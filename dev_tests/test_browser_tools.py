"""Regression test for browser_tools.py / the browser_* tool suite --
which now drives Friday's visible Browser panel (friday_browser: QML on Qt
WebEngine) instead of an invisible Playwright Chromium. The user and Friday
share that window; Friday works in his own tab.

Uses local file:// fixture pages (no live website), and makes every tool
call from a background thread -- the shape a real AIWorker tool call takes
-- while the main thread runs the Qt event loop, as inside Friday.

Covers:
  A. Tool registration -- all 16 browser_* tools (incl. browser_search)
     agree across GEMINI_TOOLS/TOOL_FUNCTIONS/TOOL_SCHEMAS, aren't Agent-
     Mode-gated, and are covered by the "browser" permission.
  B. browser_current_state() before the panel exists.
  C. Navigation (opens the panel, Friday's own tab), rendered-text read,
     raw-HTML read, link listing.
  D. Form interaction: fill -> select_option -> click runs the page's JS.
  E. Console capture, cleared by a fresh browser_navigate.
  F. browser_evaluate() -- expressions, functions, statement bodies.
  G. browser_wait_for() -- success, and a clean message on timeout.
  H. browser_press_key() -- a real key reaches the page; browser_go_back().
  I. browser_screenshot() -- a real PNG of the page lands on disk.
  J. browser_close() closes Friday's tab only; a new navigate reopens one.
  K. The panel shows Friday's work: his tab is marked, the toolbar badge
     is on, and the visit is in the history.
  L. Errors come back as clean strings, never raised.

Needs PySide6 with Qt WebEngine and a display (Xvfb works):
    python3 dev_tests/test_browser_tools.py
"""
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-browser-tools-"))
# containers without user namespaces can't run Chromium's sandbox
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import agent_tools as at  # noqa: E402
import browser_tools as bt  # noqa: E402,F401
import permissions  # noqa: E402
from friday_browser import control, history  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


FIXTURE_HTML = """<!DOCTYPE html>
<html><head><title>Fixture Page</title></head>
<body>
<p id="greeting">Hello, nobody yet.</p>
<form>
  <input id="name" type="text">
  <select id="color"><option value="r">Red</option><option value="b">Blue</option></select>
  <button id="go" type="button"
    onclick="document.getElementById('out').innerText = document.getElementById('name').value + ':' + document.getElementById('color').value; console.error('deliberate test error');">
    Go
  </button>
  <input id="searchish" type="text" onkeydown="if(event.key==='Enter'){document.getElementById('out').innerText='enter-pressed';}">
</form>
<div id="out"></div>
<a href="page2.html">Next page</a>
<a href="https://example.com">External</a>
<script>
setTimeout(function() {
    var d = document.createElement('div');
    d.id = 'late';
    d.innerText = 'I appeared late';
    document.body.appendChild(d);
}, 300);
</script>
</body></html>
"""

FIXTURE_PAGE2 = """<!DOCTYPE html>
<html><head><title>Page Two</title></head>
<body><p>This is page two.</p></body></html>
"""


def _run_in_thread(fn, timeout=60):
    """Runs fn() on a brand new background thread and returns its result
    -- the same shape a real AIWorker QThread tool call takes, so this
    test actually proves the dedicated-thread Playwright bridge works
    under the real constraint, not just when conveniently called from
    the test's own main thread."""
    box = {}

    def _wrapped():
        try:
            box["value"] = fn()
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc

    t = threading.Thread(target=_wrapped)
    t.start()
    t.join(timeout=timeout)
    if t.is_alive():
        raise TimeoutError("background thread call never finished")
    if "error" in box:
        raise box["error"]
    return box.get("value")


def part_a_tool_registration():
    print("\n--- Part A: tool registration ---")
    expected = {
        "browser_navigate", "browser_search", "browser_click", "browser_fill",
        "browser_select_option", "browser_press_key", "browser_wait_for",
        "browser_read_text", "browser_get_html", "browser_get_links",
        "browser_evaluate", "browser_get_console_logs", "browser_screenshot",
        "browser_go_back", "browser_current_state", "browser_close",
    }
    schema_names = {s["function"]["name"] for s in at.TOOL_SCHEMAS}
    gemini_names = {f.__name__ for f in at.GEMINI_TOOLS}
    func_names = set(at.TOOL_FUNCTIONS.keys())

    check("all 16 browser_* tools are in TOOL_SCHEMAS",
          expected.issubset(schema_names))
    check("all 16 browser_* tools are in GEMINI_TOOLS",
          expected.issubset(gemini_names))
    check("all 16 browser_* tools are in TOOL_FUNCTIONS",
          expected.issubset(func_names))
    check("the three registries agree exactly (no orphan tool anywhere)",
          schema_names == gemini_names == func_names)
    check("browser_* tools are general-purpose, NOT Agent-Mode-gated "
          "(same as web_search, unlike the ide_* tools)",
          expected.isdisjoint(at._AGENT_MODE_ONLY_TOOLS))
    check("every browser_* tool is covered by the 'browser' permission",
          all(permissions.permission_for_tool(n) == "browser" for n in expected))


def part_b_initial_state():
    print("\n--- Part B: initial state, no session yet ---")
    state = _run_in_thread(at.browser_current_state)
    check("before any navigation, current_state says plainly the panel isn't open",
          "isn't open" in state)


def part_c_to_l_everything_else(fixture_dir):
    print("\n--- Parts C-L: real navigation/interaction/evaluation ---")
    page1 = "file://" + os.path.join(fixture_dir, "page1.html")
    page2 = "file://" + os.path.join(fixture_dir, "page2.html")

    # -- C: navigation + reads.
    nav_result = _run_in_thread(lambda: at.browser_navigate(page1))
    check("navigate reports success with the real title",
          "Fixture Page" in nav_result)
    state = _run_in_thread(at.browser_current_state)
    check("current_state now reflects the open page",
          "Fixture Page" in state and "page1.html" in state)
    text = _run_in_thread(lambda: at.browser_read_text("#greeting"))
    check("read_text on a specific selector returns exactly that element's text",
          text.strip() == "Hello, nobody yet.")
    html = _run_in_thread(lambda: at.browser_get_html("#greeting"))
    check("get_html on a selector returns real markup, not just text",
          "<p" in html and "id=\"greeting\"" in html)
    links = _run_in_thread(at.browser_get_links)
    check("get_links finds both real links on the page",
          "page2.html" in links and "example.com" in links)

    # -- D: form interaction actually runs the page's own JS.
    fill_result = _run_in_thread(lambda: at.browser_fill("#name", "Ada Lovelace"))
    check("fill reports success", "Ada Lovelace" in fill_result)
    select_result = _run_in_thread(lambda: at.browser_select_option("#color", "b"))
    check("select_option reports the chosen value", "'b'" in select_result or "b" in select_result)
    click_result = _run_in_thread(lambda: at.browser_click("#go"))
    check("click reports success", "Clicked" in click_result)
    out_text = _run_in_thread(lambda: at.browser_read_text("#out"))
    check("the click handler's actual JS ran -- the filled values show up "
          "in the page's own output element", out_text.strip() == "Ada Lovelace:b")

    # -- E: console capture + reset on navigate.
    console_after_click = _run_in_thread(at.browser_get_console_logs)
    check("the deliberate console.error from the click handler was captured",
          "deliberate test error" in console_after_click)
    _run_in_thread(lambda: at.browser_navigate(page2))
    console_after_nav = _run_in_thread(at.browser_get_console_logs)
    check("navigating to a new page clears the console ring buffer "
          "rather than accumulating across pages forever",
          "deliberate test error" not in console_after_nav)

    # -- F: evaluate.
    eval_result = _run_in_thread(lambda: at.browser_evaluate("1 + 41"))
    check("evaluate runs real JS and returns the actual result", eval_result.strip() == "42")
    title_result = _run_in_thread(lambda: at.browser_evaluate("document.title"))
    check("evaluate can read real page state (document.title)",
          "Page Two" in title_result)
    fn_result = _run_in_thread(lambda: at.browser_evaluate("() => 6 * 7"))
    check("evaluate calls a function expression", fn_result.strip() == "42")
    body_result = _run_in_thread(lambda: at.browser_evaluate("var a = 20; return a + 22;"))
    check("evaluate runs a statement body with return", body_result.strip() == "42")

    # -- back to page1 for the remaining checks that need its fixtures.
    _run_in_thread(lambda: at.browser_navigate(page1))

    # -- G: wait_for, success and failure paths.
    wait_ok = _run_in_thread(lambda: at.browser_wait_for("#late", timeout_ms=2000))
    check("wait_for succeeds once a delayed element actually appears",
          "now present" in wait_ok)
    wait_fail = _run_in_thread(
        lambda: at.browser_wait_for("#this-selector-does-not-exist", timeout_ms=500))
    check("wait_for on something that never appears returns a clear "
          "message instead of hanging or raising",
          "never appeared" in wait_fail)

    # -- press_key.
    press_result = _run_in_thread(lambda: at.browser_press_key("#searchish", "Enter"))
    check("press_key reports success", "Pressed" in press_result)
    out_after_enter = _run_in_thread(lambda: at.browser_read_text("#out"))
    check("the keydown handler actually fired from the pressed key",
          out_after_enter.strip() == "enter-pressed")

    # -- H: go_back (currently on page1, but we navigated 1->2->1, so
    # history has page2 right before this page1).
    back_result = _run_in_thread(at.browser_go_back)
    check("go_back reports success and lands on the expected prior page",
          "page2.html" in back_result or "Page Two" in back_result)

    # -- I: screenshot actually produces a real file.
    with tempfile.TemporaryDirectory() as shot_dir:
        shot_path_holder = {}

        def _shot():
            return at.browser_screenshot(os.path.join(shot_dir, "shot.png"))

        # screenshot() only takes a filename, not a full path, by design
        # (it decides the directory itself) -- so just take one with a
        # plain name and locate it via _screenshot_dir().
        shot_result = _run_in_thread(lambda: at.browser_screenshot("test-shot-regress"))
        check("screenshot reports a saved path", "Screenshot saved to" in shot_result)
        saved_path = shot_result.split("Screenshot saved to", 1)[1].strip()
        check("the screenshot file actually exists on disk",
              os.path.exists(saved_path))
        check("the screenshot file is a real, non-trivial PNG, not an "
              "empty/stub file", os.path.getsize(saved_path) > 1000)
        try:
            os.remove(saved_path)
        except OSError:
            pass

    # -- L: error handling -- acting on a selector that isn't there.
    bad_click = _run_in_thread(lambda: at.browser_click("#this-does-not-exist-at-all"))
    check("clicking a nonexistent selector returns a clean error string, "
          "not a raised exception escaping the tool function",
          bad_click.startswith("Error"))
    bad_fill = _run_in_thread(lambda: at.browser_fill("#also-missing", "x"))
    check("filling a nonexistent selector also fails cleanly",
          bad_fill.startswith("Error"))

    # -- J: close, then a fresh navigate still works.
    # -- K: the panel shows Friday's work.
    st = _run_in_thread(control.state)
    friday_tab = next((t for t in st["tabs"] if t["tabId"] == st["friday"]), None)
    check("Friday works in his own tab, marked as his, and it's on screen",
          friday_tab is not None and friday_tab["friday"] and st["current"] == st["friday"])
    b = control.backend()
    check("the toolbar's 'Friday is browsing' badge is on", b is not None and b.fridayActive)
    check("Friday's visits are in the browser history",
          any("page1.html" in e["url"] for e in history.entries()))

    # -- the window is one of Friday's tracked panels (AppPanelManager), so
    #    it gets a pill when minimized like every other panel.
    rec = at._panel_manager._panels.get("browser")
    check("browser_navigate opened it as Friday's tracked 'browser' panel",
          rec is not None and rec.get("custom") is True)
    check("...and the tools drive that very panel's window",
          rec is not None and rec["frame"].backend is control.backend())
    listing = _run_in_thread(at.list_open_apps)
    check("list_open_apps names the Browser", "Browser" in listing)
    _run_in_thread(lambda: at.minimize_app("browser"))
    check("minimize_app('browser') minimizes it",
          at._panel_manager._panels["browser"].get("minimized"))
    # minimized mid-task: Friday keeps working without popping it back up
    st_text = _run_in_thread(lambda: at.browser_evaluate("document.title"))
    check("minimized by the user mid-task: Friday keeps working, panel stays down",
          "Page Two" in st_text and at._panel_manager._panels["browser"].get("minimized"))
    control._task["last"] = 0.0                     # ... a new task, later on
    st_text = _run_in_thread(lambda: at.browser_evaluate("document.title"))
    check("the next task's browser_* call brings the minimized panel up so the user can watch",
          "Page Two" in st_text and not at._panel_manager._panels["browser"].get("minimized"))
    msg = _run_in_thread(lambda: at.open_app("browser", url=page2))
    check("open_app('browser', url=...) while open adds a tab with that page",
          "new Browser tab" in msg)

    # -- the IDE's Open in Browser / chat links go through this one entry
    #    point -- a real new tab in the same real Browser window.
    before = len(control.state()["tabs"])
    msg = _run_in_thread(lambda: at.open_in_friday_browser(page1))
    check("open_in_friday_browser (IDE/chat path) opens a new tab in the Browser panel",
          "new Browser tab" in msg and len(control.state()["tabs"]) == before + 1)

    # -- web_search runs in the hidden background browser even with a Tavily
    #    key configured (Tavily is only the backup) and never touches the
    #    visible panel's tabs; faked engine so no network is needed.
    from friday_browser import background
    real = (at._settings_tavily_key, at._tavily_search, background.search_web)
    at._settings_tavily_key = lambda: "tvly-test"
    at._tavily_search = lambda q, k: "TAVILY WAS USED"
    background.search_web = lambda q: {"results": [{"title": "Result", "url": "https://r.example",
                                                    "snippet": "s"}], "url": "", "blocked": False,
                                       "engine": "background"}
    tabs_before = len(control.state()["tabs"])
    try:
        out = _run_in_thread(lambda: at.web_search("anything"))
        check("web_search runs in the background first, even with a Tavily key",
              out.startswith("DuckDuckGo results") and "TAVILY" not in out)
        check("...without opening a tab in the visible Browser", len(control.state()["tabs"]) == tabs_before)
        background.search_web = lambda q: {"results": [], "url": "", "blocked": False, "engine": "background"}
        out = _run_in_thread(lambda: at.web_search("anything"))
        check("...and falls back to Tavily only when the background search finds nothing",
              "TAVILY WAS USED" in out)
    finally:
        at._settings_tavily_key, at._tavily_search, background.search_web = real

    # -- J: close Friday's tab; the panel stays; a new navigate reopens one.
    close_result = _run_in_thread(at.browser_close)
    check("close reports success", "closed" in close_result.lower())
    state_after_close = _run_in_thread(at.browser_current_state)
    check("after closing, the panel is still open on the user's own tab",
          "the user's tab" in state_after_close)
    renav_result = _run_in_thread(lambda: at.browser_navigate(page1))
    check("a fresh navigate after close opens a new Friday tab cleanly",
          "Fixture Page" in renav_result)
    st = _run_in_thread(control.state)
    check("...and it is marked as Friday's", any(t["friday"] for t in st["tabs"]))
    _run_in_thread(at.browser_close)


def _run_all(fixture_dir):
    part_a_tool_registration()
    part_b_initial_state()
    part_c_to_l_everything_else(fixture_dir)


def main():
    try:
        import friday_browser
        if not friday_browser.initialize_web_engine():
            raise ImportError(friday_browser.web_engine_error())
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        print(f"Qt WebEngine isn't available here -- skipping ({exc}).")
        return
    app = QApplication.instance() or QApplication(sys.argv)
    import qt_panel_bridge
    qt_panel_bridge.get_dispatcher("test")        # created on the GUI thread
    failure = {}

    with tempfile.TemporaryDirectory() as fixture_dir:
        with open(os.path.join(fixture_dir, "page1.html"), "w", encoding="utf-8") as f:
            f.write(FIXTURE_HTML)
        with open(os.path.join(fixture_dir, "page2.html"), "w", encoding="utf-8") as f:
            f.write(FIXTURE_PAGE2)

        def worker():
            try:
                _run_all(fixture_dir)
            except Exception as exc:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                failure["error"] = exc
            finally:
                qt_panel_bridge.post(app.quit)

        threading.Thread(target=worker, name="FakeAIWorker", daemon=True).start()
        app.exec()

    total = len(CHECKS)
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{total} checks passed")
    if passed != total or failure:
        print("\nFailed checks:")
        for label, ok in CHECKS:
            if not ok:
                print("  - " + label)
        sys.stdout.flush()
        os._exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)       # skip Chromium's slow teardown


if __name__ == "__main__":
    main()
