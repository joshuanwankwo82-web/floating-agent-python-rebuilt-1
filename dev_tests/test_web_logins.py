"""Regression test for follow-up 13: Friday signs in to websites with the
logins saved in Settings -> Profile -> Web passwords, and saves the ones the
user types when he has to ask.

  A. Site matching is strict (exact host / subdomain; never look-alikes or
     someone else's github.io page); Git tokens in a row are not web
     passwords; save_login naming (token rows kept, re-spellings reused).
  B. user_profile listeners fire on add_web_credential.
  C. Tool wiring: browser_login / list_saved_logins registered everywhere,
     covered by the new "web_logins" permission (which requires "browser"),
     and list_saved_logins never shows a password.
  D. The Settings backend merges a login Friday saved after the Profile
     page loaded (so the page's Save can't wipe it) and emits
     profileChanged; the user's own deletions stay deleted.
  E. Live, in the real Browser panel against a local sign-in site:
       1. saved login, sign-in link on the home page -> Friday signs in
       2. several accounts -> asks which; username= picks one
       3. no saved login, two-step form -> sign-in bar, the user signs in,
          it's saved to the Profile
       4. Friday signs in himself through the two-step form next time
       5. the saved password is wrong -> hands over, the corrected one
          replaces it
       6. the user unticks "Save to Profile" -> nothing saved
       7. Cancel on the bar
       8. a 2FA code page -> handed to the user, finished when it's gone
       9. a fill-and-submit in one go (password manager style) is still
          captured
     No password ever appears in a tool result.

Needs PySide6 with Qt WebEngine and a display (Xvfb works):
    python3 dev_tests/test_web_logins.py
"""
import http.server
import os
import socket
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["FRIDAY_MEMORY_PATH"] = tempfile.mkdtemp(prefix="friday-web-logins-")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import agent_tools as at  # noqa: E402
import browser_tools as bt  # noqa: E402
import permissions  # noqa: E402
import tool_schemas  # noqa: E402
import user_profile  # noqa: E402
from friday_browser import control, js, logins  # noqa: E402

CHECKS = []
SECRETS = ("correct-horse", "battery-staple", "WRONG-pw", "bob-secret", "dave-pass", "erin-pw",
           "ghp_abcdef123456")


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label, flush=True)


def no_secret(text):
    return not any(s in str(text) for s in SECRETS)


def vault_rows():
    return user_profile.load()["credentials"]


def vault_get(site):
    for r in vault_rows():
        if r["site"] == site:
            return r
    return None


def reset_vault(rows=()):
    p = user_profile.load()
    p["credentials"] = [dict(r) for r in rows]
    user_profile.save(p)


# ---------------------------------------------------------------------------
# A/B/C/D -- no browser needed
# ---------------------------------------------------------------------------
def part_a_matching():
    m = logins.matches
    check("A1 exact host matches", m("github.com", "https://github.com/login"))
    check("A2 www. ignored both ways", m("www.github.com", "https://github.com/") and m("github.com", "https://www.github.com/x"))
    check("A3 subdomain of the saved site matches", m("github.com", "https://gist.github.com/"))
    check("A4 look-alike host never matches", not m("github.com", "https://github.com.evil.io/login")
          and not m("github.com", "https://evilgithub.com/") and not m("github.com", "https://github.co/"))
    check("A5 bare name 'GitHub' matches github.com", m("GitHub", "https://github.com/session"))
    check("A6 bare name never matches someone's github.io page", not m("GitHub", "https://attacker.github.io/"))
    check("A7 alice.github.io doesn't get bob.github.io's login", not m("bob.github.io", "https://alice.github.io/")
          and m("bob.github.io", "https://bob.github.io/login"))
    check("A8 IPs match exactly (port ignored)", m("127.0.0.1", "http://127.0.0.1:8123/login")
          and not m("127.0.0.1", "http://127.0.0.2/login"))
    check("A9 co.uk registrable", logins.registrable("accounts.bbc.co.uk") == "bbc.co.uk")
    check("A10 URL-style saved site works", m("https://github.com/login", "https://github.com/"))
    check("A11 token-like detection", logins.is_token_like("ghp_x") and logins.is_token_like("github_pat_x")
          and not logins.is_token_like("hunter2"))

    reset_vault([{"site": "github.com", "username": "octo", "email": "", "password": "ghp_abcdef123456"}])
    check("A12 a Git-token row isn't offered as a web login", logins.find("https://github.com/login") == [])
    site = logins.save_login("https://github.com/session", "octo", "battery-staple")
    check("A13 web login next to a token row saves as 'host (web login)'", site == "github.com (web login)")
    check("A14 ...and the token row is untouched (git_bridge keeps working)",
          vault_get("github.com")["password"] == "ghp_abcdef123456")
    rows = logins.find("https://github.com/login")
    check("A15 the web-login row is found for github.com", len(rows) == 1 and rows[0]["password"] == "battery-staple")
    site2 = logins.save_login("https://github.com/login", "octo", "correct-horse")
    check("A16 saving again updates that same row (no duplicate)",
          site2 == "github.com (web login)" and len(vault_rows()) == 2
          and vault_get("github.com (web login)")["password"] == "correct-horse")
    reset_vault([{"site": "https://example.org/login", "username": "me", "email": "", "password": "x1"}])
    check("A17 an existing spelling of the site is reused",
          logins.save_login("https://example.org/", "me", "x2") == "https://example.org/login"
          and len(vault_rows()) == 1)
    check("A18 email-looking username also fills email",
          logins.save_login("https://mail.test.dev/", "me@test.dev", "p") == "mail.test.dev"
          and vault_get("mail.test.dev")["email"] == "me@test.dev")
    sites = logins.saved_sites()
    check("A19 saved_sites carries no passwords", all("password" not in r for r in sites))


def part_b_listeners():
    got = []
    fn = lambda kind, site: got.append((kind, site))  # noqa: E731
    user_profile.add_listener(fn)
    user_profile.add_web_credential("listen.test", "u", "p")
    user_profile.remove_listener(fn)
    user_profile.add_web_credential("listen2.test", "u", "p")
    check("B1 listener notified on add_web_credential", got == [("saved", "listen.test")])


def part_c_wiring():
    names = ("browser_login", "list_saved_logins")
    schema_names = {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS} \
        if hasattr(tool_schemas, "TOOL_SCHEMAS") else set()
    gem = {getattr(f, "__name__", "") for f in at.GEMINI_TOOLS}
    for n in names:
        check(f"C1 {n} in TOOL_FUNCTIONS / GEMINI_TOOLS / schemas",
              n in at.TOOL_FUNCTIONS and n in gem and n in schema_names)
        perm = permissions.permission_for_tool(n)
        check(f"C2 {n} covered by the web_logins permission", perm == "web_logins")
    p = permissions._BY_ID[permissions.permission_for_tool("browser_login")]
    check("C3 web_logins is sensitive and requires browser", p["sensitive"] and p["requires"] == "browser")
    reset_vault([{"site": "github.com", "username": "octo", "email": "", "password": "ghp_abcdef123456"},
                 {"site": "example.com", "username": "me", "email": "me@x.y", "password": "correct-horse"}])
    out = bt.list_saved_logins()
    check("C4 list_saved_logins lists sites + accounts", "example.com -- me / me@x.y" in out and "github.com" in out)
    check("C5 ...flags the token row, shows no password", "Git access token" in out and no_secret(out))
    reset_vault([])
    check("C6 empty vault -> friendly message", "No saved web logins" in bt.list_saved_logins())
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "personality.md"),
              encoding="utf-8") as f:
        check("C7 personality.md tells Friday to use browser_login", "browser_login" in f.read())


def part_d_settings_merge():
    from settings_panel.backend import SettingsBackend
    reset_vault([{"site": "a.com", "username": "u", "email": "", "password": "1"},
                 {"site": "b.com", "username": "u", "email": "", "password": "2"}])
    be = SettingsBackend()
    seen = []
    be.profileChanged.connect(lambda s: seen.append(s))
    page = be.loadProfile()
    # meanwhile Friday saves a new login + updates b.com
    user_profile.add_web_credential("c.com", "u", "3")
    user_profile.add_web_credential("b.com", "u", "22")
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.processEvents()
    check("D1 profileChanged emitted for Friday's saves", seen == ["c.com", "b.com"])
    # the page (stale) deletes a.com and saves
    page = dict(page)
    page["credentials"] = [r for r in page["credentials"] if r["site"] != "a.com"]
    be.saveProfile(page)
    sites = {r["site"]: r["password"] for r in vault_rows()}
    check("D2 a stale page Save keeps Friday's new login", sites.get("c.com") == "3")
    check("D3 ...and his updated password (row untouched on the page)", sites.get("b.com") == "22")
    check("D4 ...and the user's deletion still sticks", "a.com" not in sites)
    rows = be.loadCredentials()
    check("D5 loadCredentials returns the rows", {r["site"] for r in rows} == {"b.com", "c.com"})
    be.shutdown()
    user_profile.add_web_credential("d.com", "u", "4")
    QCoreApplication.processEvents()
    check("D6 listener removed on shutdown", "d.com" not in seen)


# ---------------------------------------------------------------------------
# E -- the live sign-in site
# ---------------------------------------------------------------------------
USERS = {"alice": "correct-horse", "bob": "bob-secret", "carol@x.test": "battery-staple",
         "dave": "dave-pass", "erin": "erin-pw", "otto": "correct-horse"}
OTP_USERS = {"otto"}


def _page(title, body):
    return (f"<!DOCTYPE html><html><head><title>{title}</title></head><body>{body}</body></html>").encode()


LOGIN_FORM = """<h1>Sign in to Testsite</h1>{err}
<form method="post" action="/session">
  <label>Username or email <input type="text" name="login" id="login_field" autocomplete="username"></label>
  <label>Password <input type="password" name="password" id="password"></label>
  <button type="submit">Sign in</button>
</form>"""
STEP1 = """<h1>Sign in</h1><form method="post" action="/identifier">
  <input type="email" name="identifier" id="identifier" placeholder="Email">
  <button type="submit">Next</button></form>"""
STEP2 = """<h1>Welcome {who}</h1><form method="post" action="/challenge">
  <input type="hidden" name="identifier" value="{who}">
  <input type="password" name="password" id="pw" placeholder="Enter your password">
  <button type="submit">Next</button></form>"""
OTP = """<h1>Two-factor authentication</h1><form method="post" action="/otp">
  <input type="text" name="app_otp" id="app_otp" autocomplete="one-time-code" placeholder="6-digit code">
  <button type="submit">Verify</button></form>"""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, code=200, location=None):
        self.send_response(code)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def _form(self):
        n = int(self.headers.get("Content-Length") or 0)
        return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(_page("Testsite", '<p>Welcome to Testsite.</p><a href="/login">Sign in</a>'))
        elif path == "/login":
            self._send(_page("Sign in - Testsite", LOGIN_FORM.format(err="")))
        elif path == "/two":
            self._send(_page("Sign in", STEP1))
        elif path == "/otp":
            self._send(_page("2FA", OTP))
        elif path == "/dashboard":
            self._send(_page("Dashboard - Testsite", "<h1>Your dashboard</h1><p>Signed in.</p>"))
        else:
            self._send(_page("404", "nope"), 404)

    def do_POST(self):
        f = self._form()
        if self.path == "/session":
            u, p = f.get("login", ""), f.get("password", "")
            if USERS.get(u) == p:
                self._send(b"", 303, "/otp" if u in OTP_USERS else "/dashboard")
            else:
                err = '<div class="flash-error" role="alert">Incorrect username or password.</div>'
                self._send(_page("Sign in - Testsite", LOGIN_FORM.format(err=err)))
        elif self.path == "/identifier":
            who = f.get("identifier", "")
            self._send(_page("Password", STEP2.format(who=who)))
        elif self.path == "/challenge":
            if USERS.get(f.get("identifier", "")) == f.get("password", ""):
                self._send(b"", 303, "/dashboard")
            else:
                self._send(_page("Password", '<div role="alert">Wrong password.</div>'
                                 + STEP2.format(who=f.get("identifier", ""))))
        elif self.path == "/otp":
            if f.get("app_otp") == "123456":
                self._send(b"", 303, "/dashboard")
            else:
                self._send(_page("2FA", '<div role="alert">Bad code</div>' + OTP))


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _backend():
    return control._backend


def _wait_bar(active=True, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        b = _backend()
        if b is not None and control._gui(b.login_state).get("active") == active:
            return True
        time.sleep(0.2)
    return False


def _user_js(body):
    """Run a script in Friday's tab as if the user did it."""
    b = _backend()
    tid = control._gui(lambda: b.fridayTabId)
    return control.run_js(js._login_wrap(body), tid, 10, b)


def _type(fields):
    """The user types into fields {css: value}."""
    parts = [f"setValue(document.querySelector({js._s(css)}), {js._s(v)});" for css, v in fields.items()]
    _user_js("\n".join(parts) + '\nreturn JSON.stringify({ok: true});')


def _submit(css):
    _user_js(f"document.querySelector({js._s(css)}).form.requestSubmit(); return JSON.stringify({{ok: true}});")


def _user(script):
    """Run `script()` on a helper thread (the user), while browser_login
    blocks the worker thread."""
    box = {}

    def go():
        try:
            box["ok"] = script()
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            box["error"] = exc
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t, box


def part_e_live(port):
    h1 = f"http://127.0.0.1:{port}"
    h2 = f"http://127.0.0.2:{port}"
    h3 = f"http://127.0.0.3:{port}"
    h4 = f"http://127.0.0.4:{port}"
    h5 = f"http://127.0.0.5:{port}"
    reset_vault([{"site": "127.0.0.1", "username": "alice", "email": "", "password": "correct-horse"}])

    # 1. saved login; home page only has a "Sign in" link
    out = bt.browser_login(h1 + "/")
    print("   ->", out)
    check("E1 Friday signs in with the saved login", out.startswith("Signed in to 127.0.0.1 as alice")
          and "/dashboard" in out)
    check("E1b no password in the result", no_secret(out))

    out = bt.browser_login("127.0.0.1")
    check("E1c already signed in (no form on the page) -> says so", out.startswith("There's no sign-in form")
          and "already be signed in" in out)

    # 2. several accounts
    user_profile.add_web_credential("http://127.0.0.1", "bob", "bob-secret")
    out = bt.browser_login(h1 + "/login")
    print("   ->", out)
    check("E2 several accounts -> asks which", "2 saved logins" in out and "alice" in out and "bob" in out)
    out = bt.browser_login(h1 + "/login", username="bob")
    print("   ->", out)
    check("E2b username= picks that account", out.startswith("Signed in to 127.0.0.1 as bob"))

    # 3. nothing saved for 127.0.0.2; two-step form; the user signs in
    def user_two_step():
        assert _wait_bar(True), "sign-in bar never showed"
        st = control._gui(_backend().login_state)
        box3["bar"] = st
        time.sleep(0.8)
        _type({"#identifier": "carol@x.test"})
        time.sleep(1.0)
        _submit("#identifier")
        time.sleep(1.5)
        _type({"#pw": "battery-staple"})
        time.sleep(1.2)
        _submit("#pw")
        return True
    box3 = {}
    t, box = _user(user_two_step)
    out = bt.browser_login(h2 + "/two")
    t.join(5)
    print("   ->", out)
    bar = box3.get("bar") or {}
    check("E3 sign-in bar shown with host + reason, Save on by default",
          bar.get("active") and bar.get("host") == "127.0.0.2" and bar.get("save") is True
          and "no saved login" in bar.get("reason", ""))
    check("E3b the user's sign-in is detected", out.startswith("The user signed in to 127.0.0.2 themselves")
          and "/dashboard" in out)
    row = vault_get("127.0.0.2")
    check("E3c ...and saved to the Profile (username + password)",
          row is not None and row["username"] == "carol@x.test" and row["password"] == "battery-staple")
    check("E3d result says it was saved, without the password", "saved to Profile" in out and no_secret(out))
    check("E3e the bar is gone afterwards", _wait_bar(False, 3))

    # 4. next time Friday does it himself through both steps
    out = bt.browser_login(h2 + "/two")
    print("   ->", out)
    check("E4 Friday signs in himself through a two-step form",
          out.startswith("Signed in to 127.0.0.2 as carol@x.test") and "/dashboard" in out)

    # 5. a wrong saved password -> hands over, then the corrected one replaces it
    reset_vault([{"site": "127.0.0.3", "username": "dave", "email": "", "password": "WRONG-pw"}])

    def user_fixes():
        assert _wait_bar(True)
        box5["reason"] = control._gui(_backend().login_state)["reason"]
        time.sleep(0.6)
        _type({"#login_field": "dave", "#password": "dave-pass"})
        time.sleep(1.2)
        _submit("#password")
        return True
    box5 = {}
    t, box = _user(user_fixes)
    out = bt.browser_login(h3 + "/login")
    t.join(5)
    print("   ->", out)
    check("E5 wrong saved password -> handed to the user, with the page's error",
          "didn't work" in box5.get("reason", "") and "Incorrect username or password" in box5.get("reason", ""))
    check("E5b the corrected password replaced the old one",
          vault_get("127.0.0.3")["password"] == "dave-pass" and len(vault_rows()) == 1)
    check("E5c result is clean", out.startswith("The user signed in to 127.0.0.3") and no_secret(out))

    # 6. the user unticks Save
    def user_no_save():
        assert _wait_bar(True)
        b = _backend()
        control._gui(lambda: b.setLoginSave(False))
        time.sleep(0.4)
        _type({"#login_field": "erin", "#password": "erin-pw"})
        time.sleep(1.2)
        _submit("#password")
        return True
    t, box = _user(user_no_save)
    out = bt.browser_login(h4 + "/login")
    t.join(5)
    print("   ->", out)
    check("E6 'Save to Profile' unticked -> nothing saved", vault_get("127.0.0.4") is None
          and "chose not to save" in out)

    # 7. Cancel
    def user_cancels():
        assert _wait_bar(True)
        time.sleep(0.5)
        b = _backend()
        control._gui(b.loginCancel)
        return True
    t, box = _user(user_cancels)
    out = bt.browser_login(h5 + "/login")
    t.join(5)
    print("   ->", out)
    check("E7 Cancel on the bar -> 'cancelled'", out.startswith("The user cancelled signing in to 127.0.0.5"))

    # 8. 2FA after Friday's sign-in
    user_profile.add_web_credential("127.0.0.5", "otto", "correct-horse")

    def user_code():
        assert _wait_bar(True)
        box8["bar"] = control._gui(_backend().login_state)
        time.sleep(0.6)
        _type({"#app_otp": "123456"})
        time.sleep(0.8)
        _submit("#app_otp")
        return True
    box8 = {}
    t, box = _user(user_code)
    out = bt.browser_login(h5 + "/login")
    t.join(5)
    print("   ->", out)
    bar = box8.get("bar") or {}
    check("E8 2FA page -> handed to the user (no Save box for a code)",
          "two-factor" in bar.get("reason", "") and bar.get("canSave") is False)
    check("E8b finished once the code page is gone", out.startswith("Signed in to 127.0.0.5")
          and "two-factor" in out and "/dashboard" in out)
    check("E8c the saved login wasn't touched", vault_get("127.0.0.5")["password"] == "correct-horse")

    # 9. fill + submit in one go (password-manager style) is still captured
    reset_vault([])

    def user_instant():
        assert _wait_bar(True)
        time.sleep(1.6)               # the capture hook is installed by the first polls
        _user_js("setValue(document.querySelector('#login_field'), 'alice');"
                 "setValue(document.querySelector('#password'), 'correct-horse');"
                 "document.querySelector('button[type=submit]').click();"
                 "return JSON.stringify({ok: true});")
        return True
    t, box = _user(user_instant)
    out = bt.browser_login(h1 + "/login")
    t.join(5)
    print("   ->", out)
    row = vault_get("127.0.0.1")
    check("E9 an instant fill-and-submit is still saved",
          row is not None and row["username"] == "alice" and row["password"] == "correct-horse")

    # nothing saved for a look-alike / other host
    check("E10 vault holds only what the user typed", [r["site"] for r in vault_rows()] == ["127.0.0.1"])


def _run_all(port):
    part_a_matching()
    part_b_listeners()
    part_c_wiring()
    part_e_live(port)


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
    qt_panel_bridge.get_dispatcher("test")
    import friday_theme
    friday_theme.set_path(os.path.join(os.environ["FRIDAY_MEMORY_PATH"], "theme.json"))
    part_d_settings_merge()          # on the GUI thread (a QObject)

    port = _free_port()
    server = http.server.ThreadingHTTPServer(("", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    control.LOGIN_WAIT = 40
    failure = {}

    def worker():
        try:
            _run_all(port)
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            failure["error"] = exc
        finally:
            qt_panel_bridge.post(app.quit)

    threading.Thread(target=worker, name="FakeAIWorker", daemon=True).start()
    app.exec()
    server.shutdown()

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
    os._exit(0)


if __name__ == "__main__":
    main()
