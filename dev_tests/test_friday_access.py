"""Regression test for follow-up 14: Friday can use every panel except
Settings -> Permissions; research runs in a hidden background browser;
hands-on web tasks run in the visible Browser; Friday has his own email
and creates accounts with it.

  A. Permissions: every tool is under a switch; the new switches; the
     Permissions files can't be touched by any tool (write_file /
     terminal), a project's own permissions.json can; usage is recorded
     per permission; "Know your profile" off removes the profile from
     the prompt.
  B. Profile tools: get_profile (no secrets, Friday's email labelled as
     his), update_profile (fields, links, refuses secrets).
  C. Friday's email: server choice by domain; check_email finds codes and
     verification links in the inbox AND spam; read_email; send_email;
     wrong app password -> clean error; no password in any result.
  D. Keys & Connect tools: list (keys never shown), add (provider from
     the key's shape; checked), check, remove; open Settings reloads.
  E. Image / video / theme tools; Notepad's read_app_text is gone.
  F. web_search uses the background search (Tavily only as backup).
  G. The Settings backend keeps a profile field Friday changed when a
     stale page saves; emits profileChanged.
  H. Live (Qt WebEngine): read_webpage renders a JavaScript page in the
     hidden browser and the background search parses results -- the
     Browser panel never opens; the visible-task rule (comes up at the
     start of a task even when minimized, stays down if the user
     minimizes it mid-task, a sign-in always brings it up);
     create_web_account fills a real sign-up form with Friday's email and
     a strong password saved first (the user's own login on that site is
     kept), lists the remaining fields, and browser_login signs in with
     the new account afterwards.

Needs PySide6 with Qt WebEngine and a display (Xvfb works):
    python3 dev_tests/test_friday_access.py
"""
import email.message
import http.server
import os
import socket
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_TMP = tempfile.mkdtemp(prefix="friday-access-")
os.environ["FRIDAY_MEMORY_PATH"] = _TMP
os.environ["HOME"] = os.path.join(_TMP, "home")          # generated media land here
os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import agent_tools as at  # noqa: E402
import friday_access_tools as fa  # noqa: E402
import friday_mail  # noqa: E402
import permissions  # noqa: E402
import settings_store  # noqa: E402
import tool_schemas  # noqa: E402
import user_profile  # noqa: E402
from friday_browser import control, js  # noqa: E402

CHECKS = []
SECRETS = ("app-pw-123", "user-own-pw", "gsk_TESTKEY0123456789abcdef", "hunter2")


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label, flush=True)


def clean(text):
    return not any(s in str(text) for s in SECRETS)


def set_profile(**kw):
    p = user_profile.default_profile()
    p.update(kw)
    user_profile.save(p)


# ---------------------------------------------------------------------------
# A. permissions
# ---------------------------------------------------------------------------
def part_a():
    names = [s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS]
    check("A1 schemas and TOOL_FUNCTIONS agree", set(names) == set(at.TOOL_FUNCTIONS))
    uncovered = [n for n in names if permissions.permission_for_tool(n) is None]
    check("A2 every tool except the clock is under a Permissions switch", uncovered == ["get_current_datetime"])
    by = {p["id"]: p for p in permissions.PERMISSIONS}
    for pid in ("web_signup", "email_read", "email_send", "profile", "profile_edit", "media",
                "appearance", "ai_models"):
        check(f"A3 switch '{pid}' exists", pid in by)
    check("A4 accounts group listed", ("accounts", "Accounts & email") in permissions.GROUPS)
    check("A5 web research covers read_webpage", permissions.permission_for_tool("read_webpage") == "web_search")
    check("A6 sensitive ones are marked", all(by[i]["sensitive"] for i in ("web_signup", "email_send", "ai_models")))
    check("A7 no tool can change permissions", not any(
        n for n in names if any(w in n for w in ("permission", "set_allowed"))))
    # guard
    pf = permissions.path()
    out = at.call_tool("write_file", {"path": pf, "content": "{}"})
    check("A8 write_file on permissions.json refused", out == permissions.PROTECTED_MESSAGE and not os.path.exists(pf) or
          out == permissions.PROTECTED_MESSAGE)
    out = at.call_tool("edit_file", {"path": os.path.join(os.path.dirname(pf), "permissions.json"),
                                     "old_text": "true", "new_text": "false"})
    check("A9 edit_file on it refused too", out == permissions.PROTECTED_MESSAGE)
    check("A10 a terminal command aimed at it is caught",
          permissions.touches_protected({"command": f"cd {os.path.dirname(pf)} && echo x > permissions.json"}))
    proj = os.path.join(tempfile.mkdtemp(prefix="someproject-"), "permissions.json")
    out = at.call_tool("write_file", {"path": proj, "content": "{}"})
    check("A11 a project's own permissions.json is fine", os.path.exists(proj) and out != permissions.PROTECTED_MESSAGE)
    # usage
    permissions.clear_usage()
    seen = []
    permissions.add_usage_listener(lambda: seen.append(1))
    at.call_tool("get_profile", {})
    at.call_tool("get_profile", {})
    u = permissions.usage()
    check("A12 usage recorded per permission", u.get("profile", {}).get("count") == 2
          and u["profile"]["tool"] == "get_profile" and seen)
    check("A13 usage persisted", os.path.exists(permissions.usage_path()))
    # profile gate
    set_profile(name="Ada", bio="Analyst")
    permissions.set_allowed("profile", False)
    check("A14 'Know your profile' off -> no profile in the prompt", user_profile.prompt_summary() == "")
    out = at.call_tool("get_profile", {})
    check("A15 ...and get_profile is refused", out.startswith("Permission denied"))
    permissions.set_allowed("profile", True)
    check("A16 on again -> profile back in the prompt", "Ada" in user_profile.prompt_summary())


# ---------------------------------------------------------------------------
# B. profile tools
# ---------------------------------------------------------------------------
def part_b():
    p = user_profile.default_profile()
    p.update(name="Ada Lovelace", bio="Builds engines", interests="math",
             emails=[{"address": "friday.bot@gmail.com", "password": "app-pw-123"}],
             github_authors=[{"username": "ada", "email": "ada@x.dev", "token": "ghp_secret"}],
             credentials=[{"site": "example.com", "username": "ada", "email": "", "password": "user-own-pw"}])
    p["links"]["github"] = "https://github.com/ada"
    user_profile.save(p)
    out = fa.get_profile()
    check("B1 get_profile has the user's details", "Ada Lovelace" in out and "Builds engines" in out
          and "github=https://github.com/ada" in out)
    check("B2 ...Friday's email labelled as his", "Friday's own email: friday.bot@gmail.com" in out)
    check("B3 ...saved logins by name only, no secrets", "example.com (ada)" in out and clean(out)
          and "ghp_secret" not in out)
    check("B4 prompt summary calls the email Friday's own", "Friday's OWN email" in user_profile.prompt_summary())
    got = []
    fn = lambda kind, site: got.append(kind)  # noqa: E731
    user_profile.add_listener(fn)
    out = fa.update_profile("interests", "math, photography")
    check("B5 update_profile changes a field", user_profile.load()["interests"] == "math, photography"
          and out.startswith("Updated"))
    check("B6 ...and notifies open Settings", got == ["profile"])
    user_profile.remove_listener(fn)
    fa.update_profile("links.website", "https://ada.dev")
    check("B7 links.<site>", user_profile.load()["links"]["website"] == "https://ada.dev")
    fa.update_profile("connected_apps", "VS Code, Figma")
    check("B8 connected_apps as a list", user_profile.load()["connected_apps"] == ["VS Code", "Figma"])
    out = fa.update_profile("credentials", "x")
    check("B9 refuses secrets", out.startswith("Error") and len(user_profile.load()["credentials"]) == 1)
    check("B10 unknown field -> clean error", fa.update_profile("shoe_size", "9").startswith("Error"))


# ---------------------------------------------------------------------------
# C. Friday's email
# ---------------------------------------------------------------------------
def _msg(subject, sender, text=None, html=None, date="Mon, 23 Nov 2026 10:00:00 +0100"):
    m = email.message.EmailMessage()
    m["Subject"], m["From"], m["To"], m["Date"] = subject, sender, "friday.bot@gmail.com", date
    if text:
        m.set_content(text)
    if html:
        if text:
            m.add_alternative(html, subtype="html")
        else:
            m.set_content(html, subtype="html")
    return m.as_bytes()


MAILBOX = {
    "INBOX": {b"1": _msg("Your Testsite code", "Testsite <no-reply@testsite.dev>",
                         text="Hi!\nYour verification code is:\n482913\nIt expires in 10 minutes.\n"
                              "Or click https://testsite.dev/verify?token=abc123 to confirm.\nTestsite 2026",
                         date="Mon, 23 Nov 2026 10:05:00 +0100"),
              b"2": _msg("Weekly news", "News <news@paper.dev>",
                         html="<p>Big news in 2026.</p><a href='https://paper.dev/read'>Read more</a>",
                         date="Mon, 23 Nov 2026 09:00:00 +0100")},
    "[Gmail]/Spam": {b"7": _msg("Confirm your email", "Shop <hello@shop.dev>",
                                html="<p>Welcome! Please <a href='https://shop.dev/confirm?t=zz9'>confirm your email</a>.</p>",
                                date="Mon, 23 Nov 2026 10:10:00 +0100")},
}


class FakeIMAP:
    def __init__(self, host, port):
        self.host, self.port, self.folder = host, port, None
        FakeIMAP.last = self

    def login(self, user, pw):
        if pw != "app-pw-123":
            raise Exception("AUTHENTICATIONFAILED")
        self.user = user

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\Junk) "/" "[Gmail]/Spam"',
                      b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"']

    def select(self, folder, readonly=True):
        self.folder = folder.strip('"')
        self.readonly = readonly
        return ("OK", [b"1"]) if self.folder in MAILBOX else ("NO", [b""])

    def uid(self, cmd, *args):
        box = MAILBOX[self.folder]
        if cmd == "SEARCH":
            return "OK", [b" ".join(sorted(box))]
        uid = args[0] if isinstance(args[0], bytes) else args[0].encode()
        assert "PEEK" in args[1]
        return "OK", [(b"1 (BODY[] {9})", box[uid]), b")"]

    def logout(self):
        pass


class FakeSMTP:
    sent = []

    def __init__(self, host, port, mode):
        self.host, self.port, self.mode = host, port, mode

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, u, p):
        if p != "app-pw-123":
            raise Exception("535 bad credentials")

    def send_message(self, msg):
        FakeSMTP.sent.append((self.host, self.port, self.mode, msg))


def part_c():
    check("C1 Gmail servers", friday_mail.servers_for("x@gmail.com")[:2] == ("imap.gmail.com", 993))
    check("C2 Outlook servers", friday_mail.servers_for("x@hotmail.com")[2:] == ("smtp-mail.outlook.com", 587, "starttls"))
    check("C3 custom domain guesses imap./smtp.", friday_mail.servers_for("me@acme.io")[0] == "imap.acme.io")
    friday_mail._imap_factory = FakeIMAP
    friday_mail._smtp_factory = FakeSMTP
    out = fa.check_email()
    print("   ->", out.replace("\n", "\n      "))
    check("C4 inbox + spam listed, newest first", out.index("Confirm your email") < out.index("Your Testsite code")
          < out.index("Weekly news") and "(spam folder)" in out)
    check("C5 the verification code is pulled out", "codes: 482913" in out)
    check("C6 a year isn't mistaken for a code", "2026" not in out.split("codes:")[1].split("\n")[0])
    check("C7 verification links pulled out", "https://testsite.dev/verify?token=abc123" in out
          and "https://shop.dev/confirm?t=zz9" in out)
    check("C8 the mailbox is opened read-only (nothing marked read)", FakeIMAP.last.readonly is True)
    check("C9 no password in the result", clean(out))
    out = fa.check_email(search="shop")
    check("C10 search narrows it", "Confirm your email" in out and "Testsite" not in out)
    mid = "friday.bot@gmail.com|INBOX|1"
    out = fa.read_email(mid)
    check("C11 read_email gives the full text", "It expires in 10 minutes." in out and "Codes: 482913" in out)
    out = fa.send_email("ada@x.dev", "Hello", "Hi Ada")
    host, port, mode, msg = FakeSMTP.sent[-1]
    check("C12 send_email from Friday's address via smtp.gmail.com",
          out.startswith("Sent") and host == "smtp.gmail.com" and msg["From"] == "friday.bot@gmail.com"
          and msg["To"] == "ada@x.dev")
    p = user_profile.load()
    p["emails"][0]["password"] = "wrong"
    user_profile.save(p)
    out = fa.check_email()
    check("C13 wrong app password -> clean error mentioning app passwords", out.startswith("Error")
          and "app password" in out)
    p["emails"][0]["password"] = "app-pw-123"
    user_profile.save(p)
    check("C14 unknown address -> clean error", fa.check_email(address="nope@x.dev").startswith("Error"))


# ---------------------------------------------------------------------------
# D. Keys & Connect
# ---------------------------------------------------------------------------
def part_d():
    import settings_checks
    calls = []
    real_run, real_many = settings_checks.run_check, settings_checks.check_many
    settings_checks.run_check = lambda entry: (calls.append(entry["model"]) or (True, "OK (test)"))

    def fake_many(items, on_result, **kw):
        for f, e in items:
            on_result(f, e["id"], e.get("model") != "broken-model", "test result")
    settings_checks.check_many = fake_many
    notified = []
    settings_store.add_listener(lambda: notified.append(1))
    try:
        out = fa.add_ai_model("gsk_TESTKEY0123456789abcdef", "Coding")
        print("   ->", out)
        check("D1 add_ai_model: provider from the key's shape, checked", "Groq" in out and "connected" in out
              and calls and clean(out))
        row = [e for e in settings_store.load()["Coding"] if e.get("api_key") == "gsk_TESTKEY0123456789abcdef"]
        check("D2 saved to Coding with the key", len(row) == 1 and row[0]["status"] == "connected")
        check("D3 open Settings notified", notified)
        out = fa.list_ai_models()
        check("D4 list_ai_models shows it, key never shown", "Coding:" in out and "connected" in out and clean(out))
        check("D5 unknown key shape -> asks for base_url", "base_url" in fa.add_ai_model("zzz-unknown"))
        data = settings_store.load()
        settings_store.add_model(data, "Thinking", "Broken", "broken-model", "k", "https://x.invalid/v1")
        out = fa.check_ai_models()
        check("D6 check_ai_models reports the broken one", "not connected" in out and "Broken" in out)
        st = {e["model"]: e["status"] for e in settings_store.load()["Thinking"]}
        check("D7 ...and saves the results", st.get("broken-model") == "error")
        out = fa.remove_ai_model("Broken")
        check("D8 remove_ai_model", out.startswith("Removed") and not any(
            e["model"] == "broken-model" for e in settings_store.load()["Thinking"]))
        check("D9 bad kind -> clean error", fa.list_ai_models("Nonsense").startswith("Error"))
    finally:
        settings_checks.run_check, settings_checks.check_many = real_run, real_many


# ---------------------------------------------------------------------------
# E. media, theme, notepad
# ---------------------------------------------------------------------------
def part_e():
    import image_backend_resolver
    from friday_image.backend import LocalArtBackend
    out = fa.generate_image("Launch poster", "16:9")
    check("E0 no image provider -> the honest 'add a key' message", out.startswith("Error")
          and "Image Generation" in out)
    real = image_backend_resolver.resolve_image_backend
    image_backend_resolver.resolve_image_backend = lambda entry_id=None: LocalArtBackend()
    try:
        out = fa.generate_image("Launch poster", "16:9")
    finally:
        image_backend_resolver.resolve_image_backend = real
    path = out.split("saved to ", 1)[-1].split(" (")[0]
    check("E1 generate_image saves an image", out.startswith("Image saved") and os.path.isfile(path))
    out = fa.generate_video("Launch day", 1, "Ember", "16:9", "Push in")
    path = out.split("saved to ", 1)[-1].split(" (")[0]
    check("E2 generate_video renders a clip", out.startswith("Video saved") and os.path.isfile(path))
    check("E3 bad video style -> clean error", fa.generate_video("x", 1, "Neon").startswith("Error"))
    import friday_theme
    friday_theme.set_path(os.path.join(_TMP, "theme.json"))
    out = fa.set_app_theme("white")
    check("E4 set_app_theme", out.startswith("Switched") and friday_theme.current() == "white")
    check("E5 bad theme -> clean error", fa.set_app_theme("pink").startswith("Error"))
    friday_theme.set_theme("grey")
    check("E6 read_app_text went with Notepad (To-do replaced it)",
          not hasattr(fa, "read_app_text") and "read_app_text" not in fa.ACCESS_TOOLS)


# ---------------------------------------------------------------------------
# F. web_search -> background first
# ---------------------------------------------------------------------------
def part_f():
    from friday_browser import background
    real = background.search_web
    background.search_web = lambda q: {"results": [{"title": "Python 3.15.2", "url": "https://python.org/x",
                                                    "snippet": "released"}], "url": "", "blocked": False,
                                       "engine": "background"}
    try:
        out = at.web_search("python")
        check("F1 web_search uses the background search", "searched in the background" in out
              and "https://python.org/x" in out)
        background.search_web = lambda q: (_ for _ in ()).throw(RuntimeError("offline"))
        real_key = at._settings_tavily_key
        at._settings_tavily_key = lambda: ""
        os.environ.pop("TAVILY_API_KEY", None)
        out = at.web_search("python")
        check("F2 background fails, no Tavily -> plain explanation", "came up empty" in out and "offline" in out)
        at._settings_tavily_key = lambda: "tvly-test"
        real_t = at._tavily_search
        at._tavily_search = lambda q, k: "- Tavily result"
        out = at.web_search("python")
        check("F3 ...with a Tavily key it's the backup", "come from Tavily" in out and "Tavily result" in out)
        at._tavily_search, at._settings_tavily_key = real_t, real_key
    finally:
        background.search_web = real


# ---------------------------------------------------------------------------
# G. Settings backend keeps Friday's profile edit
# ---------------------------------------------------------------------------
def part_g():
    from PySide6.QtCore import QCoreApplication
    from settings_panel.backend import SettingsBackend
    set_profile(name="Ada", bio="old bio", goals="ship it")
    be = SettingsBackend()
    seen = []
    be.profileChanged.connect(seen.append)
    page = dict(be.loadProfile())
    fa.update_profile("bio", "new bio from Friday")
    QCoreApplication.processEvents()
    check("G1 profileChanged emitted for Friday's edit", seen == [""])
    page["goals"] = "ship it twice"           # the user edited another field and saves
    page["links"] = dict(page["links"])
    page["connected_apps"] = ", ".join(page.get("connected_apps") or [])
    be.saveProfile(page)
    p = user_profile.load()
    check("G2 a stale page Save keeps Friday's bio", p["bio"] == "new bio from Friday")
    check("G3 ...and the user's own edit", p["goals"] == "ship it twice")
    # models reload
    before = len(be._data.get("Research") or [])
    data = settings_store.load()
    settings_store.add_model(data, "Research", "Extra", "extra", "k", "https://x.invalid")
    settings_store.notify_changed()
    QCoreApplication.processEvents()
    check("G4 Keys & Connect reloads when Friday changes models", len(be._data.get("Research") or []) == before + 1)
    permissions.clear_usage()
    at.call_tool("get_profile", {})
    QCoreApplication.processEvents()
    check("G5 permissionUsage shows what Friday used", be.permissionUsage.get("profile", {}).get("count") == 1)
    be.shutdown()


# ---------------------------------------------------------------------------
# H. live
# ---------------------------------------------------------------------------
ACCOUNTS = {"alice": "user-own-pw"}
SIGNUPS = []

FAKE_DDG = """<!DOCTYPE html><html><head><title>results</title></head><body><div id="links"></div>
<script>setTimeout(function(){
  var html = '';
  [['Alpha result','https://alpha.test/','First snippet'],['Beta result','https://beta.test/','Second snippet']].forEach(function(r){
    html += '<article data-testid="result"><h2><a data-testid="result-title-a" href="'+r[1]+'">'+r[0]+'</a></h2>'
          + '<div data-result="snippet">'+r[2]+'</div></article>';
  });
  document.getElementById('links').innerHTML = html;
}, 400);</script></body></html>"""

SIGNUP_FORM = """<h1>Create your Testsite account</h1>
<form method="post" action="/register">
  <label for="fullname">Full name</label> <input id="fullname" name="fullname" required>
  <label for="em">Email address</label> <input id="em" type="email" name="email" required>
  <label for="un">Username</label> <input id="un" name="username" required>
  <label for="pw1">Password</label> <input id="pw1" type="password" name="password" autocomplete="new-password" required>
  <label for="pw2">Confirm password</label> <input id="pw2" type="password" name="password2" required>
  <label><input type="checkbox" id="terms" name="terms" required> I agree to the terms</label>
  <button type="submit">Create account</button>
</form>"""

LOGIN_FORM = """<h1>Sign in</h1><form method="post" action="/session">
  <input type="text" name="login" id="login_field" autocomplete="username">
  <input type="password" name="password" id="password"><button type="submit">Sign in</button></form>"""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, code=200, location=None):
        self.send_response(code)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode() if isinstance(body, str) else body)

    def _page(self, title, body):
        return f"<!DOCTYPE html><html><head><title>{title}</title></head><body>{body}</body></html>"

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(self._page("Testsite", '<p>Hi.</p><a href="/login">Log in</a> <a href="/join">Sign up</a>'))
        elif path == "/join":
            self._send(self._page("Join Testsite", SIGNUP_FORM))
        elif path == "/login":
            self._send(self._page("Sign in", LOGIN_FORM))
        elif path == "/ddg":
            self._send(FAKE_DDG)
        elif path == "/jsarticle":
            self._send(self._page("JS article", '<nav>Menu Home About</nav><main id="m"></main><script>'
                                  'document.getElementById("m").innerText = "Rendered by JavaScript: the answer is 42. "'
                                  '.repeat(30);</script><footer>Footer stuff</footer>'))
        elif path == "/welcome" or path == "/dashboard":
            self._send(self._page("Dashboard", "<h1>Welcome aboard</h1>"))
        else:
            self._send(self._page("404", "nope"), 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        f = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
        if self.path == "/register":
            SIGNUPS.append(f)
            ACCOUNTS[f.get("username", "")] = f.get("password", "")
            ACCOUNTS[f.get("email", "")] = f.get("password", "")
            self._send(b"", 303, "/welcome")
        elif self.path == "/session":
            ok = ACCOUNTS.get(f.get("login", "")) == f.get("password") and f.get("password")
            self._send(b"", 303, "/dashboard") if ok else self._send(self._page("Sign in", "<div role=alert>Wrong</div>" + LOGIN_FORM))


class FakeManager:
    """Stands in for app_panels' panel manager: records open() calls."""
    def __init__(self):
        self._panels = {"browser": {"minimized": False}}
        self.opens = 0

    def open(self, which):
        self.opens += 1
        self._panels["browser"]["minimized"] = False


def part_h(port):
    from PySide6.QtGui import QGuiApplication
    from friday_browser import background, search
    base = f"http://127.0.0.1:{port}"

    def visible_windows():
        return control._gui(lambda: [w.title() for w in QGuiApplication.topLevelWindows() if w.isVisible()])

    # 1. hidden research
    check("H0 background browser available", background.available())
    out = at.read_webpage(base + "/jsarticle")
    check("H1 read_webpage renders JavaScript in the hidden browser", "Rendered by JavaScript: the answer is 42" in out)
    check("H2 ...menus/footers dropped", "Footer stuff" not in out and "Menu Home" not in out)
    real_url = search.search_url
    search.search_url = lambda q, lite=False: base + "/ddg"
    try:
        out = at.web_search("anything")
    finally:
        search.search_url = real_url
    print("   ->", out.replace("\n", "\n      "))
    check("H3 background search parses results", "Alpha result -- https://alpha.test/" in out and "Second snippet" in out)
    check("H4 research never opened the Browser panel", not control.is_open() and visible_windows() == [])

    # 2. visible-task rule (fake panel manager)
    out = bt.browser_navigate(base + "/")             # the panel opens (standalone window)
    check("H5 a hands-on task opens the Browser", out.startswith("Navigated") and control.is_open()
          and any("Browser" in t or "Testsite" in t for t in visible_windows()))
    real_mgr = control._panel_manager
    mgr = FakeManager()
    control._panel_manager = lambda: mgr
    try:
        mgr._panels["browser"]["minimized"] = True
        control._task["last"] = 0.0                    # a new task later on
        mgr.opens = 0
        control.ensure_open()
        check("H6 a new task brings a minimized Browser up", mgr.opens == 1)
        mgr._panels["browser"]["minimized"] = True     # the user minimizes it mid-task
        control.ensure_open()
        control.ensure_open()
        check("H7 minimized mid-task -> Friday keeps working, no pop-up", mgr.opens == 1)
        control.ensure_open(force_visible=True)
        check("H8 a sign-in hand-over always brings it up", mgr.opens == 2)
    finally:
        control._panel_manager = real_mgr

    # 3. create_web_account
    p = user_profile.load()
    p["emails"] = [{"address": "friday.bot@gmail.com", "password": "app-pw-123"}]
    p["credentials"] = [{"site": "127.0.0.1", "username": "alice", "email": "", "password": "user-own-pw"}]
    user_profile.save(p)
    out = fa.create_web_account(base + "/", username="fridaybot")
    print("   ->", out.replace("\n", "\n      "))
    rows = {r["site"]: r for r in user_profile.load()["credentials"]}
    mine = rows.get("127.0.0.1 (fridaybot)")
    check("H9 Friday's account saved first, as its own row", mine is not None and mine["email"] == "friday.bot@gmail.com"
          and mine["username"] == "fridaybot")
    pw = mine["password"] if mine else ""
    check("H10 a strong password (18 chars, all classes)", len(pw) == 18 and any(c.isupper() for c in pw)
          and any(c.islower() for c in pw) and any(c.isdigit() for c in pw) and any(c in "!@#$%*-_" for c in pw))
    check("H11 the user's own login on the site is untouched", rows.get("127.0.0.1", {}).get("password") == "user-own-pw")
    check("H12 the sign-up link was followed and fields filled",
          "Filled: email, user, pass, pass2" in out)
    b = control._backend
    tid = control._gui(lambda: b.fridayTabId)
    vals = control.run_js(js._wrap("return JSON.stringify({ok: true, em: document.getElementById('em').value,"
                                   "un: document.getElementById('un').value,"
                                   "same: document.getElementById('pw1').value === document.getElementById('pw2').value,"
                                   "len: document.getElementById('pw1').value.length});"), tid, 10, b)
    check("H13 the page holds Friday's email, username and matching passwords",
          vals["em"] == "friday.bot@gmail.com" and vals["un"] == "fridaybot" and vals["same"] and vals["len"] == 18)
    check("H14 remaining fields listed (name, terms) + the button", "Full name" in out and "I agree to the terms" in out
          and "'Create account'" in out)
    check("H15 the password never appears in the result", pw and pw not in out)
    # Friday finishes the form, submits
    bt.browser_fill("#fullname", "Friday Assistant")
    bt.browser_click("#terms")
    bt.browser_click("button[type=submit]")
    time.sleep(1.0)
    check("H16 the site got the account with that password", SIGNUPS and SIGNUPS[-1]["password"] == pw
          and SIGNUPS[-1]["email"] == "friday.bot@gmail.com")
    out = fa.create_web_account(base + "/join", username="fridaybot")
    check("H17 calling again reuses the saved password", "reused the password" in out and
          user_profile.load()["credentials"][-1]["password"] == pw)
    out = bt.browser_login(base + "/login", username="fridaybot")
    print("   ->", out)
    check("H18 browser_login signs in with the new account", out.startswith("Signed in to 127.0.0.1 as fridaybot"))
    p = user_profile.load()
    p["emails"] = []
    user_profile.save(p)
    out = fa.create_web_account(base + "/join")
    check("H19 no Friday email -> asks the user to add one", out.startswith("Error") and "Friday's email" in out)


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


bt = None


def main():
    global bt
    import browser_tools as _bt
    bt = _bt
    part_a()
    part_b()
    part_c()
    part_d()
    part_e()
    part_f()
    try:
        import friday_browser
        if not friday_browser.initialize_web_engine():
            raise ImportError(friday_browser.web_engine_error())
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        print(f"Qt WebEngine isn't available here -- skipping the live part ({exc}).")
        return _finish({})
    app = QApplication.instance() or QApplication(sys.argv)
    import qt_panel_bridge
    qt_panel_bridge.get_dispatcher("test")
    part_g()
    port = _free_port()
    server = http.server.ThreadingHTTPServer(("", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    failure = {}

    def worker():
        try:
            part_h(port)
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            failure["error"] = exc
        finally:
            qt_panel_bridge.post(app.quit)

    threading.Thread(target=worker, name="FakeAIWorker", daemon=True).start()
    app.exec()
    server.shutdown()
    _finish(failure)


def _finish(failure):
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
    os._exit(0)


if __name__ == "__main__":
    main()
