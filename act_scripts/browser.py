"""The Browser Act Script: how Friday does web tasks, start to finish.

Four kinds of task (Friday picks one, and the effort level, himself):

    Look up               hidden browser   Quick by default
    Research and compare  hidden browser   Deep by default
    Do on a site          visible panel    Guided by default
    Check a web page      visible panel    Guided by default

Each runs on the shared engine (act_scripts/engine.py): Understand ->
Plan -> Act -> Check -> Recover -> Ask first -> Report, one action per
short model call, 30 steps before asking to continue. The plain-language
guide is act_scripts/browser.md.

The Browser rules this script enforces in code (not just in prompts):

* Signing in only through the saved-login tool; a password field is never
  typed into, and a password is never asked for.
* Ask first before submitting ANY form (a site's own search box excepted
  -- the report says so), paying, buying, sending, posting publicly,
  deleting, changing account settings or accepting terms.
* "Done" needs evidence copied from the page actually on screen; research
  facts come only from pages actually read (2+ sources Guided, 3+ Deep).
* Reading happens in the hidden browser; the visible panel opens only for
  hands-on steps.
* A clear stop when Browser control / Web research / Sign in to
  websites is switched off.

Model choice: the script names what each step needs (understand, planning,
browse, writing, review) and model_router picks from Settings.
"""
from __future__ import annotations

import datetime
import re
from urllib.parse import urlparse

from . import engine
from .engine import DEEP, GUIDED, QUICK, Action, Outcome

LOOKUP, RESEARCH, DO, CHECK = "lookup", "research", "do", "check"
HIDDEN_KINDS = (LOOKUP, RESEARCH)
VISIBLE_KINDS = (DO, CHECK)

KINDS = {
    LOOKUP: {"label": "Look up", "level": QUICK, "browser": "hidden"},
    RESEARCH: {"label": "Research and compare", "level": DEEP, "browser": "hidden"},
    DO: {"label": "Do on a site", "level": GUIDED, "browser": "visible"},
    CHECK: {"label": "Check a web page", "level": GUIDED, "browser": "visible"},
}

MIN_SOURCES = {QUICK: 1, GUIDED: 2, DEEP: 3}
SEARCHES_BEFORE_SETTLING = 4     # after this many searches, fewer sources may do

VISIBLE_ACTIONS = ("navigate", "click", "fill", "select", "press", "wait", "back", "read",
                   "links", "console", "screenshot", "login", "search", "done", "ask", "stuck")
HIDDEN_ACTIONS = ("search", "read_url", "done", "ask", "stuck")
_ALIASES = {"goto": "navigate", "open": "navigate", "go_back": "back", "type": "fill",
            "select_option": "select", "press_key": "press", "wait_for": "wait",
            "read_text": "read", "sign_in": "login", "signin": "login", "finish": "done",
            "read_page": "read_url", "read_webpage": "read_url", "open_url": "read_url"}

# The underlying tool for each action -- its permission switch applies.
_ACTION_TOOL = {
    "navigate": "browser_navigate", "click": "browser_click", "fill": "browser_fill",
    "select": "browser_select_option", "press": "browser_press_key",
    "wait": "browser_wait_for", "back": "browser_go_back", "read": "browser_read_text",
    "links": "browser_get_links", "console": "browser_get_console_logs",
    "screenshot": "browser_screenshot", "login": "browser_login",
    "search": "web_search", "read_url": "read_webpage",
}

# Words on a control (or in a link) that mean "ask first", by reason.
_RISKY = (
    ("pay or buy", r"\b(pay|payment|checkout|check out|place (your )?order|order now|buy|"
                   r"purchase|subscribe|upgrade|donate|complete (purchase|order)|book now|"
                   r"reserve|confirm (booking|purchase|payment))\b"),
    ("send a message or email", r"\b(send|reply|email|message|invite|share with)\b"),
    ("post publicly", r"\b(post|publish|tweet|share|comment|upload|go live|make public)\b"),
    ("delete something", r"\b(delete|remove|erase|discard|trash|deactivate|close account|"
                         r"unsubscribe|cancel (subscription|order|booking|plan))\b"),
    ("change account settings", r"\b(save changes|update (profile|settings|account|email|"
                                r"password)|change (password|email|username|plan)|"
                                r"save settings|apply changes)\b"),
    ("accept terms", r"\b(accept|agree|i agree|consent|allow all)\b"),
    ("submit a form", r"\b(submit|sign up|register|create (account|repository|project|"
                      r"repo)|confirm|apply|enroll|request)\b"),
)
_RISKY_HREF = re.compile(r"(delete|remove|unsubscribe|logout|signout|sign-out|checkout|/pay\b|"
                         r"/buy\b|cancel)", re.I)
_SAFE_CLICK = re.compile(r"\b(reject( all)?|decline|necessary only|only necessary|essential only|"
                         r"no,? thanks|not now|close|dismiss|cancel|back)\b", re.I)

_STOP_WORDS = ("pressed Stop",)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def _host(url):
    try:
        return (urlparse(url if "://" in str(url) else f"https://{url}").hostname or "").lower()
    except Exception:  # noqa: BLE001
        return ""


def _today():
    return datetime.date.today().isoformat()


def _perm_title(tool):
    try:
        import permissions
        perm = permissions._BY_ID.get(permissions.permission_for_tool(tool) or "")
        if perm and perm.get("requires") and not permissions.get(perm["requires"]):
            perm = permissions._BY_ID.get(perm["requires"], perm)
        return perm["title"] if perm else tool
    except Exception:  # noqa: BLE001
        return tool


def _allowed(tool):
    try:
        import permissions
        return permissions.tool_allowed(tool)
    except Exception:  # noqa: BLE001
        return True


def _off(tool, what):
    title = _perm_title(tool)
    return (f"Stopped: \"{title}\" is turned off in Settings → Permissions, so I can't {what}. "
            "Tell the user it's switched off and that they can turn it back on there if they "
            "want me to do this.")


def _is_error(text):
    t = str(text or "")
    return t.startswith(("Error", "Couldn't")) or "never appeared" in t


def _tools():
    import browser_tools
    return browser_tools


def _control():
    from friday_browser import control
    return control


def _element(selector):
    """element_info for `selector` on the page on screen; {} when unknown."""
    try:
        from friday_browser import js
        data = _control().run_js(js.element_info(selector), timeout=8)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _found_on_page(needle, state):
    needle = _norm(needle).strip("\"'“”‘’ .")
    if len(needle) < 3:
        return False
    hay = " ".join(_norm(state.get(k, "")) for k in ("url", "title", "text"))
    if needle in hay:
        return True
    # Tolerate "..." elisions: every long-enough piece must be there.
    parts = [p.strip() for p in re.split(r"\.\.\.|…", needle) if len(p.strip()) >= 4]
    return len(parts) > 1 and all(p in hay for p in parts)


def _expect_bits(expect):
    """Phrases in an expectation that can be checked mechanically: quoted
    text and url-ish fragments."""
    bits = re.findall(r"[\"“']([^\"”']{3,80})[\"”']", str(expect or ""))
    bits += re.findall(r"(/[\w\-./]{2,60}|\b[\w-]+\.(?:com|org|net|io|dev|app|ng|co)\b)",
                       str(expect or ""))
    return [b for b in bits if b.strip()]


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
UNDERSTAND_SYSTEM = """You are the Understand step of Friday's Browser Act \
Script. Read the user's web task and reply with ONLY a JSON object:
{"kind": "lookup" | "research" | "do" | "check",
 "level": "quick" | "guided" | "deep",
 "level_reason": "a few words",
 "done_when": "the concrete evidence that shows it's done (text on a page, an address, an answer backed by sources)",
 "start_url": "https://... or empty",
 "sites": ["example.com"],
 "needs_login": "the site to sign in to, or empty",
 "question": "ONE essential question when the task truly can't start without it, else empty"}

Kinds:
- lookup: one fact or answer from the web (hidden browser, nothing opens on screen).
- research: compare, recommend, or gather several sources (hidden browser).
- do: act on a website -- sign in, fill or submit forms, create, post, book, buy, change something (the visible Browser panel, the user watches).
- check: test or inspect a web page or web app -- does it load, broken links, console errors, does a flow work (visible panel).

Levels: quick = one lookup or one action; guided = a few steps, checked one by one; \
deep = high stakes, many steps, or several sources cross-checked. Usual picks: lookup \
quick, research deep, do guided, check guided -- change them only for a reason.
Ask a question only when something essential is missing (e.g. "book a table" with no \
restaurant or time). Never ask for a password."""

PLAN_SYSTEM = """You are the Plan step of Friday's Browser Act Script. Write the \
plan for this web task as ONLY JSON: {"steps": [{"do": "one action in plain words", \
"expect": "what the page or result shows after it"}]}. At most 10 steps, one action \
each, in order. Sign in only with the saved-login step ("sign in to <site> with the \
saved login"), never by typing a password. Include a step to confirm the result on the page."""

_RULES = """Rules:
- ONE action per reply. Use selectors exactly as listed under Controls (CSS or "text=...").
- Never type a password, never fill a password field, never ask the user for one: use \
login {"site": ...}, which also hands captchas and 2-step codes to the user.
- Set "ask_first" (and still give the action) when it would pay, buy, send a message or \
email, post publicly, delete something, change account settings, accept terms, or \
submit ANY form. Friday will ask the user first.
- For cookie banners prefer "Reject" / "Necessary only"; if only "Accept" exists, flag ask_first.
- Never claim it's submitted, sent, booked or saved unless the CURRENT page shows it.
- Stay on the sites this task needs. No downloads.
- If the last step failed, recover: wait for the element, try another control or \
selector, or go back. If there's truly no way forward, use stuck."""

DECIDE_VISIBLE_SYSTEM = """You are the Browse step of Friday's Browser Act Script, \
driving Friday's visible Browser panel one action at a time while the user watches. \
Reply with ONLY a JSON object:
{"last_step_ok": true | false | null,
 "plan_step": <number of the plan step this action belongs to, or 0>,
 "why": "what you're doing, in a few plain words (shown to the user)",
 "action": "<action>", "args": {...},
 "expect": "what the page should show afterwards -- a phrase in quotes or part of the address",
 "ask_first": "which of pay/buy/send/post/delete/change settings/accept terms/submit a form, or empty"}
"last_step_ok": did the previous step do what it was meant to (judge from the page now)?

Actions:
- navigate {"url"}            - click {"selector"}         - fill {"selector", "text"}
- select {"selector", "value"} - press {"selector", "key"}  - wait {"selector", "ms"}
- back {}                      - read {"selector"}  (one element's full text)
- links {}                     - console {}  (the page's console errors)
- screenshot {}                - login {"site", "username"}  (the ONLY way to sign in)
- search {"query"}  (hidden web search to find an address; nothing opens)
- done {"summary", "evidence", "findings": [...]}  -- evidence = short exact text copied \
from the CURRENT page (or its address) that proves the task is done; findings for page checks
- ask {"question"}  (only when you can't go on without the user)
- stuck {"reason"}
""" + _RULES

DECIDE_HIDDEN_SYSTEM = """You are the Research step of Friday's Browser Act Script. \
You work in a hidden browser (nothing opens on the user's screen): search, then read \
real pages. Reply with ONLY a JSON object:
{"last_step_ok": true | false | null, "plan_step": <n or 0>,
 "why": "what you're doing, in a few plain words",
 "action": "search" | "read_url" | "done" | "ask" | "stuck", "args": {...}, "expect": ""}
Actions: search {"query"}; read_url {"url"} (read one page fully); done {} when the pages \
you've read answer the task; ask {"question"}; stuck {"reason"}.
Rules: every fact in the answer must come from a page you read with read_url -- search \
snippets don't count. Read different sites, prefer official/primary and recent pages, and \
don't read the same page twice. Quick needs 1 page, Guided 2+, Deep 3+ (and look for \
disagreements and how current the information is)."""

REPORT_SYSTEM = """You are the Report step of Friday's Browser Act Script. Write the \
answer to the user's task using ONLY the numbered pages below -- nothing from memory. \
Cite every fact with its page number like [1] or [2][3]. Be direct: the answer first, then \
the supporting detail. Today is {today}. {extra}If the pages don't settle something, say \
so plainly. Don't list the sources at the end -- Friday adds them."""

REVIEW_SYSTEM = """You are the Review step of Friday's Browser Act Script -- a \
different model checking another model's work before the user sees it. Reply with ONLY \
JSON: {{"verdict": "ok" | "fix", "problems": ["..."], "revised_report": "the corrected \
report when verdict is fix, else empty"}}. {what}"""


# ---------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------
class BrowserScript(engine.ActScript):
    panel = "browser"
    tool_name = "browser_run_task"
    kinds = KINDS

    # -- gates ------------------------------------------------------------------
    def blocked(self, run):
        if not run.kind:
            if not (_allowed("browser_navigate") or _allowed("web_search")):
                return (f"Stopped: both \"{_perm_title('web_search')}\" and "
                        f"\"{_perm_title('browser_navigate')}\" are turned off in Settings → "
                        "Permissions, so I can't do anything on the web. The user can turn "
                        "them back on there.")
            return ""
        if run.kind in HIDDEN_KINDS and not _allowed("web_search"):
            return _off("web_search", "search or read web pages")
        if run.kind in VISIBLE_KINDS:
            if not _allowed("browser_navigate"):
                return _off("browser_navigate", "work in the Browser panel")
            site = run.info.get("needs_login")
            if site and not _allowed("browser_login"):
                return _off("browser_login", f"sign in to {site} for you") + (
                    " (Or the user can sign in themselves in the Browser panel and ask again.)")
        return ""

    # -- Understand ----------------------------------------------------------------
    def understand(self, run):
        data, res = engine.ask_json(run, "Understand", "understand", UNDERSTAND_SYSTEM,
                                    f"Task: {run.task}")
        if data is None and not res.ok:
            return f"Couldn't start the browser task: {res.error}"
        data = data or {}
        kind = str(data.get("kind") or "").strip().lower()
        run.kind = kind if kind in KINDS else _guess_kind(run.task)
        level = str(data.get("level") or "").strip().lower()
        run.level = level if level in engine.LEVELS else KINDS[run.kind]["level"]
        run.level_reason = str(data.get("level_reason") or "")[:120]
        run.done_when = str(data.get("done_when") or "")[:240]
        start = str(data.get("start_url") or "").strip()
        run.info["start_url"] = start if start.lower() not in ("", "none", "null") else ""
        run.info["sites"] = [str(s) for s in (data.get("sites") or []) if s][:5]
        login = str(data.get("needs_login") or "").strip()
        run.info["needs_login"] = login if login.lower() not in ("", "none", "null", "no") else ""
        question = str(data.get("question") or "").strip()
        run.question = question if question.lower() not in ("", "none", "null") else ""
        if "password" in run.question.lower():
            run.question = ""          # never ask for a password
        return ""

    # -- Plan ---------------------------------------------------------------------
    def plan(self, run):
        hidden = run.kind in HIDDEN_KINDS
        user = (f"Task: {run.task}\nKind: {KINDS[run.kind]['label']} "
                f"({'hidden browser' if hidden else 'visible Browser panel'})\n"
                f"Effort: {engine.LEVEL_LABELS[run.level]}\nDone when: {run.done_when}\n")
        if hidden:
            user += (f"Plan searches and pages to read: at least {MIN_SOURCES[run.level]} "
                     "different sources.\n")
        if run.info.get("start_url"):
            user += f"Start at: {run.info['start_url']}\n"
        data, _res = engine.ask_json(run, "Plan", "planning", PLAN_SYSTEM, user)
        steps = []
        for s in (data or {}).get("steps") or []:
            if isinstance(s, dict) and s.get("do"):
                steps.append({"do": str(s["do"])[:160], "expect": str(s.get("expect") or "")[:160]})
            elif isinstance(s, str) and s.strip():
                steps.append({"do": s.strip()[:160], "expect": ""})
        return steps

    # -- Observe ---------------------------------------------------------------------
    def observe(self, run):
        if run.kind in HIDDEN_KINDS:
            return {"hidden": True}
        try:
            control = _control()
            if control.state() is None:
                return {"open": False}
            from friday_browser import js
            data = control.run_js(js.snapshot(), timeout=12)
        except Exception as exc:  # noqa: BLE001
            return {"open": True, "error": str(exc)[:200]}
        data = dict(data or {})
        data["open"] = True
        run.info["last_page"] = {"url": data.get("url", ""), "title": data.get("title", "")}
        return data

    # -- Decide (Act, with Check's verdict on the last step) ---------------------------------
    def decide(self, run, state):
        hidden = run.kind in HIDDEN_KINDS
        system = DECIDE_HIDDEN_SYSTEM if hidden else DECIDE_VISIBLE_SYSTEM
        allowed = HIDDEN_ACTIONS if hidden else VISIBLE_ACTIONS
        user = self._decide_prompt(run, state)
        for attempt in range(2):
            data, res = engine.ask_json(run, "Browse", "browse", system, user)
            if data is None:
                run.info["_decide_error"] = (res.error if not res.ok else
                                             "the model's replies weren't usable JSON")
                return None
            kind = str(data.get("action") or "").strip().lower()
            kind = _ALIASES.get(kind, kind)
            if hidden and kind == "read":
                kind = "read_url"
            if kind in allowed:
                return _action(kind, data)
            user += (f"\n\n'{kind}' isn't an action you can use here. Choose one of: "
                     f"{', '.join(allowed)}.")
        run.info["_decide_error"] = "the model kept choosing actions that don't exist"
        return None

    def _decide_prompt(self, run, state):
        lines = [f"Task: {run.task}", f"Kind: {KINDS[run.kind]['label']}",
                 f"Effort: {engine.LEVEL_LABELS[run.level]}",
                 f"Done when: {run.done_when or 'the task is finished'}"]
        if run.plan:
            lines.append("Plan:")
            lines += [f"  {i}. {s['do']}" + (f" -> expect: {s['expect']}" if s.get("expect") else "")
                      for i, s in enumerate(run.plan, 1)]
        if run.info.get("start_url") and not run.log:
            lines.append(f"Start at: {run.info['start_url']}")
        if run.notes:
            lines.append("Notes (follow these):")
            lines += [f"  - {n}" for n in run.notes[-6:]]
        if run.log:
            lines.append("Steps so far:")
            for e in run.log[-10:]:
                mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
                lines.append(f"  {e['n']}. {e['action']} -> {e['result'][:220]} [{mark}]")
            last = run.log[-1]
            if last.get("expect") and run.kind not in HIDDEN_KINDS:
                bits = _expect_bits(last["expect"])
                seen = ("can't tell" if not bits else
                        "yes" if any(_found_on_page(b, state) for b in bits) else "no")
                lines.append(f"Previous step expected: {last['expect']} -- found on the page now: {seen}")
        if run.failures:
            lines.append(f"The last step failed: this is recovery try {run.failures} of "
                         f"{engine.MAX_RETRIES}. Wait for it, try another control or selector, "
                         "or go back.")
        lines.append(f"Steps left before Friday must ask to continue: "
                     f"{max(0, run.step_budget - run.steps_used)}")
        if run.kind in HIDDEN_KINDS:
            lines += self._research_state(run)
        else:
            lines += _page_lines(state)
        return "\n".join(lines)

    def _research_state(self, run):
        need = MIN_SOURCES[run.level]
        lines = [f"Pages read so far: {len(run.sources)} (need {need}+)"]
        for s in run.sources:
            lines.append(f"  [{s['n']}] {s['title'][:90]} -- {s['url']}\n      "
                         + _norm(s["text"])[:500])
        results = run.info.get("results") or []
        if results:
            lines.append(f"Last search results ({run.info.get('last_query', '')!r}):")
            read = {s["url"] for s in run.sources}
            for i, r in enumerate(results[:8], 1):
                tag = " (already read)" if r.get("url") in read else ""
                lines.append(f"  {i}. {r.get('title', '')[:90]} -- {r.get('url', '')}{tag}\n"
                             f"     {str(r.get('snippet') or '')[:200]}")
        return lines

    # -- Ask first -----------------------------------------------------------------------
    def ask_first_reason(self, run, action, state):
        kind = action.kind
        if kind not in ("click", "press", "navigate", "select"):
            return ""
        flagged = str(action.ask_first or "").strip()
        if flagged.lower() in ("none", "no", "false", "null", "-"):
            flagged = ""
        if kind == "navigate":
            url = str(action.args.get("url") or "")
            if _RISKY_HREF.search(urlparse(url).path + "?" + urlparse(url).query):
                return _reason_for(url) or "open a link that changes something"
            return _short_reason(flagged)
        if kind == "select":
            return _short_reason(flagged) if flagged else ""
        selector = str(action.args.get("selector") or "")
        if kind == "press":
            key = _norm(action.args.get("key"))
            if key not in ("enter", "return"):
                return _short_reason(flagged) if flagged else ""
            info = _element(selector or ":focus")
            if info.get("in_form"):
                if info.get("search_form"):
                    run.info["search_forms"] = True
                    return ""
                return "submit a form (pressing Enter in it)"
            return _short_reason(flagged) if flagged else ""
        # click
        info = _element(selector)
        label = " ".join(str(x) for x in (info.get("text"), selector) if x)
        if info.get("submits"):
            if info.get("search_form") and not _risky_reason(label):
                run.info["search_forms"] = True
                return ""
            return _risky_reason(label) or "submit a form"
        if info.get("href") and _RISKY_HREF.search(urlparse(info["href"]).path):
            return _reason_for(info["href"]) or "open a link that changes something"
        if _SAFE_CLICK.search(str(info.get("text") or "")) and not flagged:
            return ""
        return _risky_reason(label) or _short_reason(flagged)

    def ask_first_question(self, run, action, reason, state):
        host = _host(state.get("url", "")) or "this site"
        target = action.args.get("selector") or action.args.get("url") or ""
        info = _element(target) if action.kind == "click" and target else {}
        name = (info.get("text") or str(target).replace("text=", ""))[:80]
        what = {"click": f"click \"{name}\"", "press": "press Enter",
                "navigate": f"open {target}", "select": f"choose \"{action.args.get('value')}\""
                }.get(action.kind, action.short())
        labels = {c.get("selector"): c.get("label") for c in state.get("controls") or []
                  if c.get("label")}
        filled = _filled_since_navigation(run, labels)
        extra = f" It will send: {filled}." if filled and ("form" in reason or "send" in reason) else ""
        return (f"On {host} I'm about to {what}, which would {reason}.{extra} "
                "OK to go ahead?")

    # -- Execute ---------------------------------------------------------------------------
    def execute(self, run, action):
        tool = _ACTION_TOOL.get(action.kind)
        if tool and not _allowed(tool):
            if action.kind == "login":
                site = action.args.get("site") or "the site"
                return Outcome(False, "sign-in is switched off", stop=_off(
                    tool, f"sign in to {site} for you") + " (Or the user can sign in "
                    "themselves in the Browser panel, then ask me to carry on.)")
            return Outcome(False, "switched off", stop=_off(tool, "do this step"))
        handler = getattr(self, f"_do_{action.kind}", None)
        if handler is None:
            return Outcome(False, f"unknown action {action.kind}")
        out = handler(run, action.args)
        if any(w in out.text for w in _STOP_WORDS):
            out.stop = "you pressed Stop on the 'Friday is browsing' badge"
        return out

    # visible hands
    def _do_navigate(self, run, a):
        return _tool_outcome(_tools().browser_navigate(str(a.get("url") or "")))

    def _do_click(self, run, a):
        return _tool_outcome(_tools().browser_click(str(a.get("selector") or "")))

    def _do_fill(self, run, a):
        selector = str(a.get("selector") or "")
        info = _element(selector)
        if info.get("password") or re.search(r"pass(word|wd)|pwd", selector, re.I):
            run.notes.append("Never type into password fields -- use login {\"site\": ...}.")
            return Outcome(False, "Refused: that's a password field. Friday never types "
                                  "passwords -- use login, which uses the saved login.")
        return _tool_outcome(_tools().browser_fill(selector, str(a.get("text") or "")))

    def _do_select(self, run, a):
        return _tool_outcome(_tools().browser_select_option(str(a.get("selector") or ""),
                                                            str(a.get("value") or "")))

    def _do_press(self, run, a):
        return _tool_outcome(_tools().browser_press_key(str(a.get("selector") or ":focus"),
                                                        str(a.get("key") or "Enter")))

    def _do_wait(self, run, a):
        try:
            ms = max(500, min(int(a.get("ms") or 5000), 15000))
        except (TypeError, ValueError):
            ms = 5000
        return _tool_outcome(_tools().browser_wait_for(str(a.get("selector") or "body"), ms))

    def _do_back(self, run, a):
        return _tool_outcome(_tools().browser_go_back())

    def _do_read(self, run, a):
        return _tool_outcome(_tools().browser_read_text(str(a.get("selector") or "")))

    def _do_links(self, run, a):
        return _tool_outcome(_tools().browser_get_links())

    def _do_console(self, run, a):
        text = _tools().browser_get_console_logs()
        run.info["console"] = text[:2000]
        return Outcome(not text.startswith("Error"), text)

    def _do_screenshot(self, run, a):
        text = _tools().browser_screenshot(f"friday-task-{run.id}-{run.steps_used + 1}")
        if text.startswith("Screenshot saved to "):
            run.info["screenshot"] = text[len("Screenshot saved to "):].strip()
        return _tool_outcome(text)

    def _do_login(self, run, a):
        site = str(a.get("site") or run.info.get("needs_login") or "")
        text = _tools().browser_login(site, str(a.get("username") or ""))
        run.info["signed_in"] = site or True
        if "saved logins for" in text:
            return Outcome(False, text, pause=text.split(" Ask which")[0] +
                           " Which account should I use?")
        if "cancelled" in text:
            return Outcome(False, text, stop=f"signing in to {site or 'the site'} was cancelled")
        if "didn't finish signing in" in text or "browser closed" in text:
            return Outcome(False, text, stop=f"signing in to {site or 'the site'} wasn't finished")
        return _tool_outcome(text)

    # hidden reading (also used by "do" tasks to find an address)
    def _do_search(self, run, a):
        query = str(a.get("query") or "").strip()
        if not query:
            return Outcome(False, "no query given")
        run.info["searches"] = run.info.get("searches", 0) + 1
        run.info["last_query"] = query
        results, note = [], ""
        try:
            from friday_browser import background
            data = background.search_web(query)
            results = [{"title": r.get("title", ""), "url": r.get("url", ""),
                        "snippet": r.get("snippet", "")} for r in data.get("results") or []]
            if not results and data.get("blocked"):
                note = "DuckDuckGo asked for a human check"
        except Exception as exc:  # noqa: BLE001
            note = f"the background search failed ({exc})"
        if not results:
            try:                              # Tavily, when a key is set in Settings
                import agent_tools
                key = agent_tools._settings_tavily_key()
                if key:
                    text = agent_tools._tavily_search(query, key)
                    results = [{"title": t.strip(), "url": u, "snippet": s.strip()}
                               for t, s, u in re.findall(r"- (.*?): (.*?) \(source: (\S+)\)", text)]
            except Exception:  # noqa: BLE001
                pass
        run.info["results"] = results
        if not results:
            return Outcome(False, f"No results for {query!r}" + (f" ({note})" if note else ""))
        listed = "; ".join(f"{r['title'][:60]} ({_host(r['url'])})" for r in results[:5])
        return Outcome(True, f"{len(results)} results for {query!r}: {listed}")

    def _do_read_url(self, run, a):
        url = str(a.get("url") or "").strip()
        if not url:
            return Outcome(False, "no address given")
        if any(s["url"] == url for s in run.sources):
            return Outcome(False, f"Already read {url} -- pick a different page.")
        try:
            from friday_browser import background
            data = background.read_page(url)
        except Exception as exc:  # noqa: BLE001
            return Outcome(False, f"Couldn't read {url}: {exc}")
        text = str(data.get("text") or "").strip()
        if data.get("blocked") and len(text) < 600:
            return Outcome(False, f"{_host(url)} asked for a human check -- try another site.")
        if len(text) < 80:
            return Outcome(False, f"{url} had almost no readable text.")
        source = {"n": len(run.sources) + 1, "url": data.get("url") or url,
                  "title": str(data.get("title") or _host(url))[:140], "text": text[:15000],
                  "read_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
        run.sources.append(source)
        return Outcome(True, f"Read [{source['n']}] {source['title'][:80]} "
                             f"({len(text)} characters)")

    # -- Check -------------------------------------------------------------------------
    def check(self, run, action, outcome, state):
        if not outcome.ok:
            return False, _short(outcome.text)
        if state.get("error") and run.kind in VISIBLE_KINDS:
            return True, f"couldn't read the page after this step ({state['error'][:80]})"
        bits = _expect_bits(action.expect)
        if bits and run.kind in VISIBLE_KINDS and not any(_found_on_page(b, state) for b in bits):
            # Not proof of failure (pages word things differently); the next
            # Browse call sees the page and gives its verdict (last_step_ok).
            return True, f"not confirmed yet: expected {action.expect[:80]}"
        return True, ""

    def accept_done(self, run, action, state):
        if run.kind in HIDDEN_KINDS:
            need = MIN_SOURCES[run.level]
            have = len(run.sources)
            if have == 0:
                return False, "no page has been read yet -- every fact must come from a page you read"
            if have < need:
                if run.info.get("searches", 0) >= SEARCHES_BEFORE_SETTLING:
                    run.info["few_sources"] = f"only {have} of the {need} sources wanted could be read"
                    return True, ""
                return False, f"read at least {need} different pages first ({have} so far)"
            return True, ""
        if not state.get("open"):
            return False, "the Browser panel isn't open, so nothing on screen proves it"
        evidence = str(action.args.get("evidence") or "").strip()
        if not evidence:
            return False, "give evidence copied word for word from the current page"
        if not _found_on_page(evidence, state):
            return False, (f"the evidence {evidence[:80]!r} isn't on the current page "
                           f"({state.get('url', '')})")
        return True, ""

    # -- Report ------------------------------------------------------------------------
    def report(self, run, state):
        if run.kind in HIDDEN_KINDS:
            return self._research_report(run)
        return self._hands_on_report(run, state)

    def _research_report(self, run):
        if not run.sources:
            tail = (" The searches found nothing readable." if run.info.get("searches")
                    else "")
            return "I didn't manage to read any pages, so I have no sourced answer." + tail
        extra = ""
        if run.level == DEEP:
            extra = ("Point out where the pages disagree and how recent each one's information "
                     "is (dates on the pages). ")
        elif run.kind == RESEARCH:
            extra = "Compare the options side by side where it helps. "
        budget = max(2500, 30000 // max(1, len(run.sources)))
        pages = "\n\n".join(f"[{s['n']}] {s['title']} -- {s['url']} (read {s['read_at']})\n"
                            f"{s['text'][:budget]}" for s in run.sources)
        res = engine.ask_model(run, "Report", "writing",
                               REPORT_SYSTEM.format(today=_today(), extra=extra),
                               f"Task: {run.task}\n\nPages:\n{pages}")
        if not res.ok:
            body = ("I read the pages below but couldn't get a model to write the answer "
                    f"({res.error}).")
        else:
            run.info["_report_provider"] = res.provider
            body = res.text.strip()
        return self._with_sources(run, body)

    def _with_sources(self, run, body):
        body = re.sub(r"\n+(sources|references)\s*:?\s*\n(.|\n)*$", "", body, flags=re.I).strip()
        read = {s["url"].rstrip("/") for s in run.sources}
        unread = sorted({u.rstrip(".,)") for u in re.findall(r"https?://[^\s)\]>\"']+", body)
                         if u.rstrip(".,)/") not in read})
        bad_refs = sorted({int(n) for n in re.findall(r"\[(\d+)\]", body)
                           if not 1 <= int(n) <= len(run.sources)})
        lines = [body, "", "Sources read:"]
        lines += [f"[{s['n']}] {s['title']} — {s['url']}" for s in run.sources]
        if run.info.get("few_sources"):
            lines.append(f"Note: {run.info['few_sources']}.")
        if unread:
            lines.append("Careful: the answer mentions pages I didn't read: " + ", ".join(unread[:5]))
        if bad_refs:
            lines.append(f"Careful: citation numbers {bad_refs} don't match a page I read.")
        return "\n".join(lines)

    def _hands_on_report(self, run, state):
        lines = []
        page = state if state.get("open") else (run.info.get("last_page") or {})
        if run.status == "done":
            summary = str(run.finish.get("summary") or "").strip()
            lines.append(f"What I did: {summary or 'finished the task.'}")
            evidence = str(run.finish.get("evidence") or "").strip()
            if evidence:
                lines.append(f"Proof on the page: \"{evidence[:200]}\"")
            findings = run.finish.get("findings") or []
            if findings:
                lines.append("Findings:")
                lines += [f"- {str(f)[:300]}" for f in findings[:12]]
        if page.get("url"):
            lines.append(f"Final page: {page.get('url')}"
                         + (f" ({page.get('title')})" if page.get("title") else ""))
        if run.level != QUICK and state.get("open") and "screenshot" not in run.info:
            try:
                shot = _tools().browser_screenshot(f"friday-task-{run.id}-final")
                if shot.startswith("Screenshot saved to "):
                    run.info["screenshot"] = shot[len("Screenshot saved to "):].strip()
            except Exception:  # noqa: BLE001
                pass
        if run.info.get("screenshot"):
            lines.append(f"Screenshot: {run.info['screenshot']}")
        if run.info.get("console") and run.kind == CHECK:
            lines.append(f"Console: {run.info['console'][:600]}")
        if run.log:
            lines.append("Steps:")
            for e in run.log[-15:]:
                mark = "✓" if e.get("ok") else "✗"
                ok_note = " (you OK'd it)" if e.get("approved") else ""
                lines.append(f"  {e['n']}. {mark} {e['action']}{ok_note}")
        if run.info.get("signed_in"):
            lines.append("Signed in with the saved login (I never saw or typed the password).")
        if run.info.get("search_forms"):
            lines.append("I didn't ask before using a site's own search box — searching isn't "
                         "sending anything. Say so if you want me to ask for those too.")
        if run.status != "done":
            where = page.get("url") or "the Browser panel"
            lines.append(f"Left as it is: the page is still open at {where} so you can see where "
                         "it stopped.")
        return "\n".join(lines)

    # -- Review (Deep) --------------------------------------------------------------------
    def review(self, run, report_text):
        engine_exclude = {run.info.get("_report_provider")} - {None}
        if run.kind in HIDDEN_KINDS:
            what = ("Check the report against the pages: every fact must be backed by the cited "
                    "page, nothing invented, disagreements and dates mentioned. Keep the "
                    "citation numbers and drop the 'Sources read' list from revised_report.")
            pages = "\n\n".join(f"[{s['n']}] {s['title']} -- {s['url']}\n{s['text'][:3000]}"
                                for s in run.sources)
            user = f"Task: {run.task}\n\nReport:\n{report_text}\n\nPages:\n{pages}"
        else:
            what = ("Check the report against the step log and the final page: no claim the "
                    "log or page doesn't support, nothing important left out. Only use "
                    "revised_report if the report is wrong.")
            log = "\n".join(f"{e['n']}. {e['action']} -> {e['result'][:200]} "
                            f"[{'ok' if e.get('ok') else 'failed'}]" for e in run.log)
            user = f"Task: {run.task}\n\nReport:\n{report_text}\n\nStep log:\n{log}"
        data, res = engine.ask_json(run, "Review", "review", REVIEW_SYSTEM.format(what=what),
                                    user, exclude=engine_exclude or None)
        same = run.degraded_review or (res.ok and res.provider in engine_exclude)
        who = run.models.get("Review", "another model")
        if data is None:
            return report_text, "Review: couldn't get a second opinion this time."
        verdict = str(data.get("verdict") or "ok").lower()
        problems = [str(p) for p in data.get("problems") or [] if str(p).strip()][:5]
        note = (" (only one model is set up in Settings, so this review isn't independent)"
                if same else "")
        if verdict != "fix" or not problems:
            return report_text, f"Review: checked by {who}, no problems found{note}."
        revised = str(data.get("revised_report") or "").strip()
        if revised and run.kind in HIDDEN_KINDS:
            report_text = self._with_sources(run, revised)
            return report_text, (f"Review: {who} corrected the answer{note}: "
                                 + "; ".join(problems))
        return report_text, f"Review by {who} flagged{note}: " + "; ".join(problems)


# ---------------------------------------------------------------------------
# Module helpers
# ---------------------------------------------------------------------------
def _action(kind, data):
    args = data.get("args") if isinstance(data.get("args"), dict) else {}
    try:
        plan_step = int(data.get("plan_step") or 0)
    except (TypeError, ValueError):
        plan_step = 0
    last_ok = data.get("last_step_ok")
    return Action(kind=kind, args=args, expect=str(data.get("expect") or "")[:200],
                  why=str(data.get("why") or "")[:140], ask_first=str(data.get("ask_first") or ""),
                  plan_step=plan_step, last_ok=last_ok if isinstance(last_ok, bool) else None)


def _tool_outcome(text):
    text = str(text or "")
    return Outcome(not _is_error(text), text)


def _short(text, n=120):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def _risky_reason(label):
    label = str(label or "")
    for reason, pattern in _RISKY:
        if re.search(pattern, label, re.I):
            return reason
    return ""


def _reason_for(url):
    path = urlparse(str(url)).path.lower()
    if re.search(r"delete|remove|cancel|unsubscribe", path):
        return "delete something"
    if re.search(r"checkout|pay|buy", path):
        return "pay or buy"
    if re.search(r"logout|signout|sign-out", path):
        return "change account settings (sign out)"
    return ""


def _short_reason(flag):
    flag = str(flag or "").strip().rstrip(".")
    if not flag:
        return ""
    known = _risky_reason(flag)
    return known or flag[:80]


def _filled_since_navigation(run, labels=None):
    """What was typed into the form since the last page change, by the
    fields' visible labels when known -- shown in the ask-first question."""
    labels = labels or {}
    out = []
    for e in reversed(run.log):
        if e["kind"] == "navigate":
            break
        if e["kind"] == "fill" and e.get("ok"):
            m = re.search(r"Filled '(.+?)' with '(.*)'\.$", e["result"])
            if m:
                name = labels.get(m.group(1)) or m.group(1)
                out.append(f"{name} = {m.group(2)[:60]!r}")
    return ", ".join(reversed(out[:6]))


def _page_lines(state):
    if not state.get("open"):
        return ["Browser panel: not open yet -- start with navigate (or login {\"site\": ...})."]
    lines = [f"Current page: {state.get('url', '')} -- {state.get('title', '')!r}"]
    if state.get("error"):
        lines.append(f"(Couldn't read the page: {state['error']})")
        return lines
    controls = state.get("controls") or []
    if controls:
        lines.append("Controls (selector | what | label):")
        for c in controls:
            tags = []
            if c.get("submits"):
                tags.append("submits a search" if c.get("search_form") else "SUBMITS A FORM")
            if c.get("disabled"):
                tags.append("disabled")
            if c.get("type") == "password":
                tags.append("PASSWORD -- never fill; use login")
            what = c.get("tag", "") + (f"[{c['type']}]" if c.get("type") else "")
            href = f" -> {c['href']}" if c.get("href") else ""
            lines.append(f"  {c.get('selector')} | {what} | {c.get('label', '')[:60]}{href}"
                         + (f" ({', '.join(tags)})" if tags else ""))
    text = str(state.get("text") or "").strip()
    lines.append("Page text:" + (" (trimmed)" if state.get("truncated") else ""))
    lines.append(text[:4000] or "(no visible text)")
    return lines


_DO_RE = re.compile(r"\b(sign (in|up)|log ?in|register|fill|submit|create|post|book|buy|order|"
                    r"send|upload|delete|subscribe|apply|change my|update my|add .* to)\b", re.I)
_CHECK_RE = re.compile(r"\b(check|test|inspect|broken|console|does .* (work|load)|debug)\b.*"
                       r"(page|site|link|app|url|https?://|localhost)", re.I)
_RESEARCH_RE = re.compile(r"\b(compare|comparison|vs\.?|versus|best|recommend|research|"
                          r"pros and cons|options for|review(s)? of)\b", re.I)


def _guess_kind(task):
    """A fallback when the Understand step's answer wasn't usable."""
    if _CHECK_RE.search(task):
        return CHECK
    if _DO_RE.search(task):
        return DO
    if _RESEARCH_RE.search(task):
        return RESEARCH
    return LOOKUP


SCRIPT = BrowserScript()


def run(task="", effort="auto", resume_id="", answer=""):
    """Entry point used by agent_tools.browser_run_task."""
    return engine.run_task(SCRIPT, task=task, effort=effort, resume_id=resume_id, answer=answer)
