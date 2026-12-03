"""Friday's hands on the Browser panel -- the thread-safe API behind his
browser_* tools (browser_tools.py).

Tool calls arrive on Friday's worker threads (an AIWorker QThread, the Chat
panel's reply thread ...). Everything here posts its work onto the Qt GUI
thread, where the Browser window lives, and waits for the answer -- so the
page is always driven from the one thread that owns it, and the user sees
every step happen in the visible panel.

If the Browser panel isn't open, the first call opens it through Friday's
panel manager (or, outside Friday, as a plain window), and a minimized
panel is brought back so the user can watch.
"""
import json
import os
import sys
import threading
import time

import qt_panel_bridge as _bridge

from . import js, search

_lock = threading.Lock()
_backend = None
_ready = threading.Event()
_standalone = []          # windows opened outside Friday's panel manager

OPEN_TIMEOUT = 25
NAV_TIMEOUT = 30


class BrowserError(RuntimeError):
    """A step that couldn't be done; the message is meant for Friday."""


# -- registration (GUI thread) ------------------------------------------------
def register(backend):
    global _backend
    with _lock:
        _backend = backend
    _ready.set()


def unregister(backend):
    global _backend
    with _lock:
        if _backend is backend:
            _backend = None
            _ready.clear()


def backend():
    return _backend


def is_open():
    b = _backend
    return b is not None and not b.closing


# -- thread plumbing ----------------------------------------------------------
def _on_gui_thread():
    try:
        from PySide6.QtCore import QThread
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication.instance()
        return app is not None and QThread.currentThread() is app.thread()
    except Exception:  # noqa: BLE001
        return False


def _gui(fn, timeout=10):
    """Run fn() on the GUI thread and return its result."""
    if _on_gui_thread():
        return fn()
    box, done = {}, threading.Event()

    def run():
        try:
            box["value"] = fn()
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc
        done.set()

    _bridge.post(run)
    if not done.wait(timeout):
        raise BrowserError("the browser panel didn't respond in time")
    if "error" in box:
        raise box["error"]
    return box.get("value")


def _async(start, timeout, what="the page"):
    """start(done) runs on the GUI thread and later calls done(value) (on
    the GUI thread too). Returns value, or raises after `timeout` seconds."""
    if _on_gui_thread():
        raise BrowserError("browser tools can't run on the GUI thread")
    box, done = {}, threading.Event()

    def finish(value):
        if not done.is_set():
            box["value"] = value
            done.set()

    cleanup = {}

    def run():
        try:
            cleanup["fn"] = start(finish)
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc
            done.set()

    _bridge.post(run)
    ok = done.wait(timeout)
    if not ok:
        fn = cleanup.get("fn")
        if callable(fn):
            try:
                _bridge.post(fn)
            except Exception:  # noqa: BLE001
                pass
        raise BrowserError(f"{what} didn't answer within {timeout:g}s")
    if "error" in box:
        raise box["error"]
    return box.get("value")


# -- opening the panel ---------------------------------------------------------
def _panel_manager():
    agent_tools = sys.modules.get("agent_tools")
    return getattr(agent_tools, "_panel_manager", None)


STOP_SECONDS = 20          # how long a press of the badge's Stop holds Friday off


def _check_stopped(b):
    if b is not None and b.stopped_recently(STOP_SECONDS):
        raise BrowserError("the user just pressed Stop on the 'Friday is browsing' "
                           "badge -- stop browsing and check with them before going on")


# A hands-on task (signing in, filling a form, clicking through a site)
# brings the Browser up so the user can watch -- even if it was minimized.
# If the user minimizes it again while Friday is mid-task, he keeps working
# without popping it back up; the next task (after TASK_GAP seconds of
# quiet) brings it up again.
TASK_GAP = 90
_task = {"last": 0.0, "shown": False}


def ensure_open(timeout=OPEN_TIMEOUT, force_visible=False):
    """The live backend, opening (or restoring) the Browser panel first."""
    _check_stopped(_backend)
    manager = _panel_manager()
    now = time.monotonic()
    if now - _task["last"] > TASK_GAP:
        _task["shown"] = False                       # a new task
    _task["last"] = now
    standalone_err = {}
    if manager is not None:
        rec = None
        try:
            rec = manager._live_panels().get("browser")
        except Exception:  # noqa: BLE001
            pass
        if not is_open() or rec is None:
            manager.open("browser")
            _task["shown"] = True
        elif rec.get("minimized"):
            if force_visible or not _task["shown"]:
                manager.open("browser")              # restores the minimized panel
                _task["shown"] = True
            # else: the user minimized it during this task -- carry on there
        else:
            _task["shown"] = True
    elif not is_open():
        if not _bridge.qt_app_running():
            raise BrowserError("Friday's browser needs Friday running (its window "
                               "system isn't started)")
        from . import create_window

        def make():
            try:
                _standalone.append(create_window())
            except Exception as exc:  # noqa: BLE001
                standalone_err["error"] = str(exc) or exc.__class__.__name__

        _bridge.post(make)
    on_gui = _on_gui_thread()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        b = _backend
        if b is not None and not b.closing:
            return b
        if standalone_err.get("error"):
            raise BrowserError(standalone_err["error"])
        if manager is not None:
            try:
                cur = manager._panels.get("browser")
                frame = cur.get("frame") if isinstance(cur, dict) else None
                build_err = getattr(frame, "_build_error", None)
                if build_err:
                    raise BrowserError(build_err)
            except BrowserError:
                raise
            except Exception:  # noqa: BLE001
                pass
        if on_gui:
            try:
                from PySide6.QtCore import QCoreApplication
                app = QCoreApplication.instance()
                if app is not None:
                    app.processEvents()
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.02)
        else:
            _ready.wait(0.2)
    raise BrowserError("the Browser panel didn't open in time")


def _say(backend, text):
    _bridge.post(lambda: backend.closing or backend.set_friday_action(text))


# -- primitives ------------------------------------------------------------------
def run_js(script, tab_id=None, timeout=15, b=None):
    """Run a js.py script in `tab_id` (default: the tab on screen); returns
    its decoded JSON (a dict). Raises BrowserError when the page can't run it."""
    b = b or ensure_open()
    target = {}

    def start(done):
        tid = tab_id or b.currentTabId
        target["tab"] = tid
        row = b.tab(tid)
        if row is None:
            done((False, "that tab is gone"))
            return None
        req = b.command(tid, "js", script, lambda ok, res: done((ok, res)))
        return lambda: b.forget(req)

    ok, res = _async(start, timeout, "The page")
    if not ok:
        raise BrowserError(str(res or "the page couldn't run the script"))
    if res is None:
        raise BrowserError("the page returned nothing (a script error, or the page is still loading)")
    try:
        data = json.loads(res) if isinstance(res, str) else res
    except ValueError:
        return {"ok": True, "value": res}
    if isinstance(data, dict) and data.get("ok") is False:
        raise BrowserError(data.get("error") or "the page reported an error")
    return data


def _wait_settle(b, tab_id, quiet=0.8, timeout=NAV_TIMEOUT):
    """After a click/key: if a page load starts within `quiet` seconds, wait
    for it to finish. Returns the finishing event, or None (no navigation)."""
    state = {"started": False, "event": None}
    got = threading.Event()

    def listener(tid, event):
        if tid != tab_id:
            return
        if event["status"] == "started":
            state["started"] = True
        elif state["started"]:
            state["event"] = event
            got.set()

    _gui(lambda: b.add_load_listener(listener))
    try:
        end_quiet = time.monotonic() + quiet
        while time.monotonic() < end_quiet and not state["started"]:
            time.sleep(0.05)
        if not state["started"]:
            # the load may have started before we listened: ask the tab
            row = _gui(lambda: b.tab(tab_id)) or {}
            if not row.get("loading"):
                return None
            state["started"] = True
            _gui(lambda: b.wait_load(tab_id, lambda ev: (state.__setitem__("event", ev), got.set())))
        got.wait(timeout)
        return state["event"]
    finally:
        _gui(lambda: b.remove_load_listener(listener))


def _row(b, tab_id=None):
    return _gui(lambda: b.tab(tab_id or b.currentTabId)) or {}


def _describe_load(b, tab_id, event):
    row = _row(b, tab_id)
    url = row.get("url") or (event or {}).get("url") or ""
    title = row.get("title") or ""
    if event and event.get("status") == "failed":
        return False, url, title, event.get("error") or "the page failed to load"
    return True, url, title, ""


# -- Friday's actions ----------------------------------------------------------
def navigate(url, timeout=NAV_TIMEOUT):
    """Load `url` in Friday's tab and wait for it. Returns a dict."""
    b = ensure_open()
    target, _ = search.to_url(url)
    if not target:
        raise BrowserError("no address given")
    host = search.host_of(target) or target
    _say(b, f"Opening {host}")
    info = {}

    def start(done):
        tid = b.friday_tab()
        info["tab"] = tid
        b.clear_console(tid)
        b.wait_load(tid, done)
        b.load(tid, target)
        return None

    try:
        event = _async(start, timeout, f"{host}")
    except BrowserError:
        row = _row(b, info.get("tab"))
        return {"ok": True, "url": row.get("url") or target, "title": row.get("title", ""),
                "note": f"still loading after {timeout}s"}
    ok, final, title, err = _describe_load(b, info.get("tab"), event)
    if event.get("status") == "closed":
        raise BrowserError(event.get("error") or "the tab was closed")
    return {"ok": ok, "url": final, "title": title, "error": err}


def act(script, label, settle=False, tab_id=None, timeout=15):
    """Run a page script as one visible step; optionally wait for any
    navigation it caused. Returns (data, (ok, url, title, err) | None)."""
    b = ensure_open()
    _say(b, label)
    tid = tab_id or _gui(lambda: b.currentTabId)
    data = run_js(script, tid, timeout, b)
    nav = None
    if settle:
        event = _wait_settle(b, tid)
        nav = _describe_load(b, tid, event) if event else None
    return data, nav


_KEYS = {
    "enter": ("Key_Return", "\r"), "return": ("Key_Return", "\r"), "tab": ("Key_Tab", "\t"),
    "escape": ("Key_Escape", ""), "esc": ("Key_Escape", ""), "backspace": ("Key_Backspace", ""),
    "delete": ("Key_Delete", ""), "space": ("Key_Space", " "), " ": ("Key_Space", " "),
    "arrowup": ("Key_Up", ""), "arrowdown": ("Key_Down", ""), "arrowleft": ("Key_Left", ""),
    "arrowright": ("Key_Right", ""), "up": ("Key_Up", ""), "down": ("Key_Down", ""),
    "left": ("Key_Left", ""), "right": ("Key_Right", ""), "home": ("Key_Home", ""),
    "end": ("Key_End", ""), "pageup": ("Key_PageUp", ""), "pagedown": ("Key_PageDown", ""),
}
_MODS = {"control": "ControlModifier", "ctrl": "ControlModifier", "shift": "ShiftModifier",
         "alt": "AltModifier", "meta": "MetaModifier", "cmd": "ControlModifier"}


def _key_events(key):
    """'Enter' / 'Control+A' / 'a' -> (Qt key, modifiers, text) or None."""
    from PySide6.QtCore import Qt
    raw = str(key or "")
    parts = [p for p in raw.replace(" + ", "+").split("+") if p] if raw != "+" else ["+"]
    if not parts:
        return None
    mods, name = parts[:-1], parts[-1]
    modifiers = Qt.KeyboardModifier.NoModifier
    for m in mods:
        flag = _MODS.get(m.strip().lower())
        if flag is None:
            return None
        modifiers |= getattr(Qt.KeyboardModifier, flag)
    low = name.lower()
    if low in _KEYS:
        qt_name, text = _KEYS[low]
        return getattr(Qt.Key, qt_name), modifiers, text
    if low.startswith("f") and low[1:].isdigit() and 1 <= int(low[1:]) <= 24:
        return getattr(Qt.Key, "Key_F" + low[1:]), modifiers, ""
    if len(name) == 1:
        code = ord(name.upper())
        text = "" if modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier) else name
        return code, modifiers, text
    return None


def press_key(selector, key, timeout=15):
    """Focus `selector` and press `key` with real keyboard input (so the
    page's own default action happens -- Enter submits, Tab moves on)."""
    b = ensure_open()
    _say(b, f"Pressing {key}")
    tid = _gui(lambda: b.currentTabId)
    data = run_js(js.focus(selector), tid, timeout, b)
    spec = _key_events(key)
    sent = False
    if spec is not None and b.window is not None:
        def focus_view(done):
            req = b.command(tid, "focus", "", lambda ok, res: done(ok))
            return lambda: b.forget(req)
        try:
            _async(focus_view, 5, "The page")
            # The window must be active for Chromium to accept the keys.
            _gui(lambda: _send_key(b.window, *spec))
            sent = True
        except Exception:  # noqa: BLE001
            sent = False
    if not sent:
        run_js(js.key_fallback(selector, key), tid, timeout, b)
    event = _wait_settle(b, tid)
    nav = _describe_load(b, tid, event) if event else None
    return data, nav


def _send_key(window, key, modifiers, text):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtGui import QKeyEvent
    window.requestActivate()
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QCoreApplication.sendEvent(window, QKeyEvent(kind, int(key), modifiers, text))


def wait_for(selector, timeout_ms=5000):
    b = ensure_open()
    _say(b, "Waiting for the page")
    tid = _gui(lambda: b.currentTabId)
    deadline = time.monotonic() + max(0.1, timeout_ms / 1000)
    last_err = ""
    while True:
        try:
            data = run_js(js.exists(selector), tid, 8, b)
            if data.get("found") and data.get("visible"):
                return True, ""
            last_err = "present but not visible" if data.get("found") else "not on the page"
        except BrowserError as exc:
            last_err = str(exc)
            if "selector" in last_err.lower() and "valid" in last_err.lower():
                return False, last_err
        if time.monotonic() >= deadline:
            return False, last_err
        time.sleep(0.25)


def screenshot(path, timeout=15):
    b = ensure_open()
    _say(b, "Taking a screenshot")
    tid = _gui(lambda: b.currentTabId)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    def start(done):
        req = b.command(tid, "grab", os.path.abspath(path), lambda ok, res: done((ok, res)))
        return lambda: b.forget(req)

    ok, res = _async(start, timeout, "The screenshot")
    if not ok or not os.path.isfile(path):
        raise BrowserError(str(res or "the screenshot couldn't be saved"))
    return path


def go_back(timeout=NAV_TIMEOUT):
    b = ensure_open()
    _say(b, "Going back")
    tid = _gui(lambda: b.currentTabId)
    row = _row(b, tid)
    if not row.get("canGoBack"):
        raise BrowserError("there's no earlier page in this tab")
    _gui(lambda: b.command(tid, "back"))
    event = _wait_settle(b, tid, quiet=1.5, timeout=timeout)
    return _describe_load(b, tid, event)


def state():
    """None when the panel isn't open, else a dict about the tabs."""
    b = _backend
    if b is None or b.closing:
        return None
    return _gui(lambda: {"tabs": b.tabs.rows(), "current": b.currentTabId,
                         "friday": b.fridayTabId})


def close_friday_tab():
    b = _backend
    if b is None or b.closing:
        return None
    return _gui(b.close_friday_tab)


def console_logs():
    b = _backend
    if b is None or b.closing:
        return None
    return _gui(lambda: b.console_logs(b.currentTabId))


def search_web(query, timeout=NAV_TIMEOUT):
    """Search DuckDuckGo in Friday's tab; returns (results, url)."""
    nav = navigate(search.search_url(query), timeout)
    b = ensure_open()
    _say(b, f"Reading results for \u201c{query}\u201d")
    results, data = [], {}
    for _ in range(12):                 # results render a moment after load
        data = run_js(js.search_results(), None, 10, b)
        results = data.get("results") or []
        if results or data.get("blocked"):
            break
        time.sleep(0.4)
    if not results:
        nav = navigate(search.search_url(query, lite=True), timeout)
        data = run_js(js.search_results(), None, 10, b)
        results = data.get("results") or []
    return results, nav.get("url", ""), bool(data.get("blocked"))


# -- signing in (browser_login) -----------------------------------------------------
LOGIN_WAIT = 300           # seconds the user gets to sign in when Friday asks
_POLL = 0.7


# -- sign-in helpers -----------------------------------------------------------
def _friday_tab_url(b):
    tid = _gui(b.friday_tab)
    return tid, (_row(b, tid).get("url") or "")


def _start_login(b, tid, host, reason, can_save):
    _gui(lambda: (b.activate(tid), b.start_login(host, reason, can_save)))


def _login_state(b):
    return _gui(b.login_state)


def _set_login_captured(b, flag):
    _gui(lambda: b.set_login_captured(flag))


def _end_login(b):
    _gui(b.end_login)


def _closing(b):
    return b.closing


def _inspect(b, tid):
    return run_js(js.login_inspect(), tid, 10, b)


def _submit(b, tid, field):
    """Submit the sign-in form: a real Enter in the filled field (what a
    person does), then the sign-in button if nothing happened."""
    _say(b, "Signing in")
    try:
        _data, nav = press_key(f'[data-friday-login="{field}"]', "Enter")
    except BrowserError:
        nav = None
    if nav is None:
        time.sleep(1.0)
        info = _inspect(b, tid)
        still = info.get("password") if field == "pass" else (info.get("username") and not info.get("password"))
        if still and not info.get("error"):
            try:
                act(js.login_click_submit(), "Signing in", settle=True, tab_id=tid)
            except BrowserError:
                pass
    time.sleep(1.2)                          # single-page apps sign in without a page load
    return _inspect(b, tid)


def _same_site(url, host):
    from . import logins
    return logins.registrable(search.host_of(url) or "") == logins.registrable(host)


def request_user_login(b, tid, host, reason, can_save=True, timeout=None):
    """Show the sign-in bar and wait while the user signs in on Friday's tab.
    Watches what they type on `host` (only that site) so it can be saved.
    Returns {"result": done|cancel|timeout|closed, "username", "password",
    "url", "save"} -- the password goes to the vault, never to Friday."""
    timeout = LOGIN_WAIT if timeout is None else timeout
    ensure_open(force_visible=True)          # the user has to act: always show it
    _start_login(b, tid, host, reason, can_save)
    _say(b, "Waiting for you to sign in")
    best = {"username": "", "password": "", "url": ""}
    start_url = _row(b, tid).get("url") or ""
    moved_on = 0
    result = "timeout"
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if _closing(b):
                result = "closed"
                break
            st = _login_state(b)
            if st.get("result"):
                result = st["result"]
                break
            try:
                cap = run_js(js.login_capture(), tid, 5, b)
            except BrowserError:
                cap = None                         # mid-navigation
            if cap and _same_site(cap.get("url") or "", host):
                if cap.get("username"):
                    best["username"] = cap["username"]
                if cap.get("password"):
                    best["password"] = cap["password"]
                    best["url"] = cap.get("passUrl") or cap["url"]
                    _set_login_captured(b, True)
                past_form = not cap.get("hasPassword") and not cap.get("twoFactor")
                if can_save:
                    # typed a password, and the page has moved past the
                    # sign-in form (and isn't asking for a code): they're in
                    finished = best["password"] and past_form and cap.get("url") != best["url"]
                else:
                    # a 2FA code / captcha: the page moved on from it
                    finished = past_form and not cap.get("hasUser") and cap.get("url") != start_url
                if finished:
                    moved_on += 1
                    if moved_on >= 2:
                        result = "done"
                        break
                else:
                    moved_on = 0
            time.sleep(_POLL)
        save = bool(_login_state(b).get("save"))
    finally:
        _end_login(b)
    return dict(best, result=result, save=save and can_save)


def _hand_over(b, tid, host, reason, can_save):
    from . import logins
    got = request_user_login(b, tid, host, reason, can_save)
    out = {"status": {"done": "user_signed_in", "cancel": "cancelled",
                      "timeout": "timeout", "closed": "closed"}[got["result"]],
           "host": host, "reason": reason, "saved_as": "", "account": "", "save_declined": False}
    if got["result"] == "done" and can_save and got["password"]:
        if got["save"]:
            try:
                out["saved_as"] = logins.save_login(got["url"] or host, got["username"], got["password"])
                out["account"] = got["username"]
            except Exception as exc:  # noqa: BLE001
                out["save_error"] = str(exc)
        else:
            out["save_declined"] = True
    row = _row(b, tid)
    out.update(url=row.get("url", ""), title=row.get("title", ""))
    return out


def login(site="", username=""):
    """Sign in to `site` (default: the site in Friday's tab) with its saved
    login, or hand over to the user and save what they type. Returns a
    dict for browser_tools (never containing a password)."""
    from . import logins
    b = ensure_open()
    tid, url = _friday_tab_url(b)
    if site:
        want = logins.site_host(site)
        if "." not in want and not logins._is_ip(want):
            raise BrowserError(f"which website is {site!r}? Give its address, like github.com")
        # a bare "github.com" keeps the page Friday is already on for that
        # site; a full address ("https://x.com/login") is opened as given
        page = site if "://" in site else ""
        if not url or not logins.matches(want, url) or (page and page.rstrip("/") != url.rstrip("/")):
            target = page or "https://" + want + "/"
            nav = navigate(target)
            if not nav.get("ok"):
                raise BrowserError(f"couldn't open {target}: {nav.get('error')}")
            tid, url = _friday_tab_url(b)
    if not url or url.startswith(("about:", "data:")):
        raise BrowserError("Friday's tab has no website open -- pass site=... (e.g. github.com) "
                           "or browser_navigate to the sign-in page first")
    info = _inspect(b, tid)
    if not (info.get("password") or info.get("username") or info.get("twoFactor")):
        try:
            act(js.login_open_form(), "Opening the sign-in page", settle=True, tab_id=tid)
            time.sleep(0.8)
            info = _inspect(b, tid)
        except BrowserError:
            pass
    host = logins.site_host(info.get("url") or url)
    if not (info.get("password") or info.get("username") or info.get("twoFactor")):
        return {"status": "no_form", "host": host, "url": info.get("url", url),
                "title": info.get("title", "")}
    if info.get("twoFactor") or info.get("captcha"):
        what = "a two-factor code" if info.get("twoFactor") else "a human check (captcha)"
        return _hand_over(b, tid, host, f"{host} is asking for {what}", can_save=False)

    rows = logins.find(info.get("url") or url, username)
    names = logins.accounts(rows)
    if len(names) > 1 and not username:
        return {"status": "choose", "host": host, "accounts": names}
    if not rows:
        why = (f"there's no saved login for {username} on {host}" if username
               else f"there's no saved login for {host} in your Profile")
        return _hand_over(b, tid, host, why, can_save=True)

    cred = rows[0]
    account = cred["username"] or cred["email"]
    _say(b, f"Signing in to {host}")
    for _step in range(3):                 # username page -> password page
        if info.get("password"):
            run_js(js.login_fill(account if info.get("username") else "", cred["password"]), tid, 10, b)
            info = _submit(b, tid, "pass")
            break
        if info.get("username"):
            run_js(js.login_fill(account, ""), tid, 10, b)
            info = _submit(b, tid, "user")
            if info.get("password"):
                continue
        break
    if info.get("twoFactor") or info.get("captcha"):
        what = "a two-factor code" if info.get("twoFactor") else "a human check (captcha)"
        out = _hand_over(b, tid, host, f"{host} is asking for {what}", can_save=False)
        out["account"] = account
        out["used_saved"] = True
        return out
    if info.get("password"):                 # the sign-in form is still there
        err = info.get("error") or ""
        reason = f"the saved password for {host} didn't work" + (f" ({err})" if err else "")
        out = _hand_over(b, tid, host, reason, can_save=True)
        out["saved_failed"] = True
        out["page_error"] = err
        return out
    row = _row(b, tid)
    return {"status": "signed_in", "host": host, "account": account,
            "url": row.get("url", ""), "title": row.get("title", "")}


# -- creating accounts (create_web_account) ------------------------------------------
def _strong_password():
    import secrets
    import string
    pools = [string.ascii_lowercase, string.ascii_uppercase, string.digits, "!@#$%*-_"]
    out = [secrets.choice(p) for p in pools] + [secrets.choice("".join(pools)) for _ in range(14)]
    secrets.SystemRandom().shuffle(out)
    return "".join(out)


def _goto_site(b, site):
    """Friday's tab on `site` (a bare host keeps the page he's on there)."""
    from . import logins
    tid, url = _friday_tab_url(b)
    if site:
        want = logins.site_host(site)
        if "." not in want and not logins._is_ip(want):
            raise BrowserError(f"which website is {site!r}? Give its address, like github.com")
        page = site if "://" in site else ""
        if not url or not logins.matches(want, url) or (page and page.rstrip("/") != url.rstrip("/")):
            target = page or "https://" + want + "/"
            nav = navigate(target)
            if not nav.get("ok"):
                raise BrowserError(f"couldn't open {target}: {nav.get('error')}")
            tid, url = _friday_tab_url(b)
    if not url or url.startswith(("about:", "data:")):
        raise BrowserError("Friday's tab has no website open -- pass site=... (e.g. github.com)")
    return tid, url


def create_account(site="", email="", username="", new_password=False):
    """Fill a website's sign-up form with Friday's email and a password he
    makes up (saved to Profile -> Web passwords before anything is
    submitted). Doesn't submit: returns the fields still to fill and the
    button to press. Never returns the password."""
    import friday_mail
    from . import logins
    accounts = friday_mail.accounts()
    if email:
        if email.lower() not in [a.lower() for a in accounts]:
            raise BrowserError(f"{email} isn't one of Friday's email accounts in Settings -> "
                               "Profile -> Friday's email" + (f" ({', '.join(accounts)})" if accounts else ""))
    elif accounts:
        email = accounts[0]
    else:
        raise BrowserError("Friday has no email of his own yet -- ask the user to add one in "
                           "Settings -> Profile -> Friday's email")
    b = ensure_open()
    tid, url = _goto_site(b, site)
    _say(b, "Looking for the sign-up form")
    info = run_js(js.signup_inspect(), tid, 10, b)
    if not (info.get("password") or info.get("email")):
        try:
            act(js.signup_open_form(), "Opening the sign-up page", settle=True, tab_id=tid)
            time.sleep(1.0)
            info = run_js(js.signup_inspect(), tid, 10, b)
        except BrowserError:
            pass
    host = logins.site_host(info.get("url") or url)
    if not (info.get("password") or info.get("email") or info.get("username")):
        return {"status": "no_form", "host": host, "url": info.get("url", url),
                "title": info.get("title", "")}
    # the password: the one already saved for this site + email, else a new one
    password, saved_as = "", ""
    if not new_password:
        for row in logins.find(info.get("url") or url):
            if email.lower() in (row["email"].lower(), row["username"].lower()) \
                    and (not username or username.lower() in (row["username"].lower(), row["email"].lower())):
                password, saved_as = row["password"], row["site"]
                break
    reused = bool(password)
    if info.get("password"):
        if not password:
            password = _strong_password()
        # save first: a password typed into a page must never be lost
        saved_as = logins.save_login(info.get("url") or url, username or email, password, email=email)
    _say(b, f"Filling in the sign-up form on {host}")
    filled = run_js(js.signup_fill(email if info.get("email") else "",
                                   username if info.get("username") else "",
                                   password if info.get("password") else ""), tid, 10, b).get("filled") or []
    return {"status": "filled", "host": host, "email": email, "username": username,
            "saved_as": saved_as, "reused": reused, "filled": filled,
            "others": info.get("others") or [], "submit": info.get("submit", ""),
            "submit_selector": info.get("submitSelector", ""), "captcha": bool(info.get("captcha")),
            "password_step_pending": not info.get("password"),
            "username_field_empty": bool(info.get("username")) and not username,
            "url": info.get("url", url), "title": info.get("title", "")}
