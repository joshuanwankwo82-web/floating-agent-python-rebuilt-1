"""Friday's browser tools -- they drive his visible Browser panel
(friday_browser, a Qt WebEngine/Chromium window in QML).

The user and Friday share that one browser: Friday opens pages, reads them,
clicks, fills in forms and searches in his own tab (marked with his spark),
and the user watches it happen -- the toolbar says "Friday is browsing" and
what he's doing. If the panel isn't open, the first call opens it; if it's
minimized, it's brought back.

Same tool names, arguments and plain-string results as before (they used to
drive an invisible Playwright Chromium), so the model's tool use is
unchanged; Playwright is no longer needed. New: browser_search(query) --
a DuckDuckGo search in the panel, results returned as a list.

Threading: tool calls arrive on Friday's worker threads; friday_browser.
control posts every step onto the Qt GUI thread (where the window lives)
and waits for the answer. These functions never raise -- every failure is
returned as a clear message, like every other tool in agent_tools.py.

General-purpose (not ide_* scoped): available from the floating circle,
the Chat panel and the IDE chat alike, gated by Settings -> Permissions ->
"Browser control".
"""
import os
import time

_MAX_TEXT_CHARS = 8000   # keep a single tool result from blowing out context


def _control():
    from friday_browser import control
    return control


def _err(exc):
    return str(exc) or exc.__class__.__name__


def _truncate(text, limit=_MAX_TEXT_CHARS):
    if text is None:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...[truncated, {len(text) - limit} more characters]"


def _screenshot_dir():
    """The open IDE workspace's browser_screenshots/ folder when one is open
    (right there with the rest of the work), else ~/friday_browser_screenshots."""
    try:
        import agent_tools
        if agent_tools.is_agent_mode_on() and agent_tools._ide_app is not None:
            root = getattr(agent_tools._ide_app, "root_dir", None)
            if root:
                d = os.path.join(root, "browser_screenshots")
                os.makedirs(d, exist_ok=True)
                return d
    except Exception:  # noqa: BLE001
        pass
    d = os.path.join(os.path.expanduser("~"), "friday_browser_screenshots")
    os.makedirs(d, exist_ok=True)
    return d


def _now_on(nav):
    """' Current page is now <url>.' after a step that navigated."""
    if not nav:
        return ""
    ok, url, title, err = nav
    if not ok:
        return f" The page that opened failed to load: {err}."
    return f" Current page is now {url!r}" + (f" ({title!r})." if title else ".")


# -------------------------------------------------------------------------
# Public tool functions -- string-returning, never raise.
# -------------------------------------------------------------------------

def browser_navigate(url: str) -> str:
    """Open a page in Friday's browser panel (the visible browser the user
    shares with Friday) and wait for it to load. Friday works in his own
    tab, which later browser_* calls act on. Opens the panel if needed.

    Args:
        url: The address to go to. "https://" is added automatically if
            missing; plain words are searched on DuckDuckGo.
    """
    try:
        res = _control().navigate(url)
    except Exception as exc:  # noqa: BLE001
        return f"Error navigating to {url!r}: {_err(exc)}"
    if not res.get("ok"):
        return f"Error navigating to {url!r}: {res.get('error') or 'the page failed to load'}"
    note = f" ({res['note']})" if res.get("note") else ""
    return f"Navigated to {res['url']}{note}. Title: {res.get('title', '')!r}"


def browser_search(query: str) -> str:
    """Search the web with DuckDuckGo in Friday's browser panel (the user
    watches the results page) and return the top results with links. Open
    one with browser_navigate and read it with browser_read_text.

    Args:
        query: What to search for.
    """
    try:
        results, url, blocked = _control().search_web(query)
    except Exception as exc:  # noqa: BLE001
        return f"Error searching for {query!r}: {_err(exc)}"
    if not results:
        if blocked:
            return ("DuckDuckGo asked for a human check on this search -- the results page "
                    "is open in Friday's browser for the user to complete. Try again after.")
        return f"No results found for {query!r}."
    lines = [f"DuckDuckGo results for {query!r} (open in Friday's browser):"]
    for i, r in enumerate(results[:8], 1):
        snippet = (r.get("snippet") or "").strip()
        if len(snippet) > 260:
            snippet = snippet[:260].rstrip() + "..."
        lines.append(f"{i}. {r.get('title') or r['url']} -- {r['url']}"
                     + (f"\n   {snippet}" if snippet else ""))
    return "\n".join(lines)


def browser_click(selector: str) -> str:
    """Click the first element matching `selector` on the page shown in
    Friday's browser panel; waits for any page it opens.

    Args:
        selector: A CSS selector (e.g. "#submit", ".btn-primary"), or a
            text selector (e.g. "text=Sign in").
    """
    from friday_browser import js
    try:
        data, nav = _control().act(js.click(selector), f"Clicking {selector}", settle=True)
    except Exception as exc:  # noqa: BLE001
        return f"Error clicking {selector!r}: {_err(exc)}"
    where = _now_on(nav) or f" Current page is now {_control_url()!r}."
    return f"Clicked {selector!r} ({data.get('element', '')}).{where}"


def _control_url():
    try:
        st = _control().state() or {}
        cur = next((t for t in st.get("tabs", []) if t["tabId"] == st.get("current")), {})
        return cur.get("url", "")
    except Exception:  # noqa: BLE001
        return ""


def browser_fill(selector: str, text: str) -> str:
    """Fill a form field (input/textarea) with `text`, replacing whatever
    was already in it.

    Args:
        selector: CSS selector for the field, e.g. "#email",
            "input[name='q']".
        text: The text to put in the field.
    """
    from friday_browser import js
    try:
        _control().act(js.fill(selector, text), f"Typing into {selector}")
    except Exception as exc:  # noqa: BLE001
        return f"Error filling {selector!r}: {_err(exc)}"
    return f"Filled {selector!r} with {text!r}."


def browser_select_option(selector: str, value: str) -> str:
    """Choose an option in a <select> dropdown, by value, label, or index.

    Args:
        selector: CSS selector for the <select> element.
        value: The option's value attribute or its visible label text.
    """
    from friday_browser import js
    try:
        data, _nav = _control().act(js.select_option(selector, value), f"Choosing {value}")
    except Exception as exc:  # noqa: BLE001
        return f"Error selecting an option in {selector!r}: {_err(exc)}"
    return f"Selected [{data.get('value')!r}] ({data.get('label')!r}) in {selector!r}."


def browser_press_key(selector: str, key: str) -> str:
    """Focus an element and press a keyboard key on it -- e.g. "Enter" to
    submit a search box after browser_fill.

    Args:
        selector: CSS selector of the element to focus first.
        key: Key name, e.g. "Enter", "Tab", "Escape", "ArrowDown",
            "Control+A".
    """
    try:
        _data, nav = _control().press_key(selector, key)
    except Exception as exc:  # noqa: BLE001
        return f"Error pressing {key!r} on {selector!r}: {_err(exc)}"
    where = _now_on(nav) or f" Current page is now {_control_url()!r}."
    return f"Pressed {key!r} on {selector!r}.{where}"


def browser_wait_for(selector: str, timeout_ms: int = 5000) -> str:
    """Wait for an element to appear/become visible -- useful on
    JS-heavy pages that render content after the initial load.

    Args:
        selector: CSS selector to wait for.
        timeout_ms: How long to wait, in milliseconds, before giving up.
    """
    try:
        ok, why = _control().wait_for(selector, int(timeout_ms))
    except Exception as exc:  # noqa: BLE001
        return f"{selector!r} never appeared within {timeout_ms}ms: {_err(exc)}"
    if ok:
        return f"{selector!r} is now present/visible."
    return f"{selector!r} never appeared within {timeout_ms}ms: {why}"


def browser_read_text(selector: str = "") -> str:
    """Read the visible, rendered text of the page shown in Friday's browser
    panel (or one element on it) -- the text a person would see.

    Args:
        selector: CSS selector to read just one element's text; leave
            empty to read the whole page body.
    """
    from friday_browser import js
    try:
        data, _nav = _control().act(js.read_text(selector), "Reading the page")
    except Exception as exc:  # noqa: BLE001
        return f"Error reading text from {selector or 'the page'!r}: {_err(exc)}"
    return _truncate(data.get("text", ""))


def browser_get_html(selector: str = "") -> str:
    """Get the raw HTML of the current page (or one element) -- use this
    over browser_read_text when you need actual markup (ids, classes,
    attributes, structure).

    Args:
        selector: CSS selector for one element's outerHTML; leave empty
            for the whole page's HTML.
    """
    from friday_browser import js
    try:
        data, _nav = _control().act(js.get_html(selector), "Reading the page source")
    except Exception as exc:  # noqa: BLE001
        return f"Error reading HTML from {selector or 'the page'!r}: {_err(exc)}"
    return _truncate(data.get("html", ""))


def browser_get_links() -> str:
    """List every link on the current page (href + visible text) --
    useful for research: see what a page links to before deciding where
    to navigate next."""
    from friday_browser import js
    try:
        data, _nav = _control().act(js.links(), "Looking at the links")
    except Exception as exc:  # noqa: BLE001
        return f"Error reading links: {_err(exc)}"
    links = data.get("links") or []
    if not links:
        return "No links found on the current page."
    lines = [f"- {l['text'] or '(no text)'} -> {l['href']}" for l in links[:200]]
    extra = f"\n...and {len(links) - 200} more" if len(links) > 200 else ""
    return _truncate("\n".join(lines) + extra)


def browser_evaluate(script: str) -> str:
    """Run JavaScript in the current page and return its result -- for
    anything the other browser_* tools don't cover directly (a computed
    style, an element's state, custom DOM queries). Runs in Friday's own
    browser panel, not the user's OS.

    Args:
        script: A JS expression or function to evaluate, e.g.
            "document.title" or "() => document.forms.length". A block of
            statements works too if it uses `return`.
    """
    from friday_browser import js
    control = _control()
    try:
        try:
            data, _nav = control.act(js.evaluate(script, "expression"), "Running a script")
        except control.BrowserError as exc:
            if "returned nothing" not in str(exc) and "Unexpected" not in str(exc):
                raise
            data, _nav = control.act(js.evaluate(script, "body"), "Running a script")
    except Exception as exc:  # noqa: BLE001
        return f"Error evaluating script: {_err(exc)}"
    return _truncate(str(data.get("value")))


def browser_get_console_logs() -> str:
    """Return the page's own console output (console.log/warn/error and
    uncaught errors) captured since the last browser_navigate -- the real
    way to check "does this page have console errors"."""
    try:
        logs = _control().console_logs()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the console: {_err(exc)}"
    if logs is None:
        return "The browser isn't open. Call browser_navigate(url) first."
    if not logs:
        return "No console output captured since the last navigation."
    return _truncate("\n".join(logs))


def browser_screenshot(filename: str = "") -> str:
    """Save a screenshot of the current page. Saved into the open IDE
    workspace's browser_screenshots/ folder if one is open, otherwise to
    ~/friday_browser_screenshots/. Returns the saved file's path.

    Args:
        filename: Optional name for the file (".png" added if missing);
            a timestamped default is used if not given.
    """
    name = (filename or "").strip() or f"screenshot-{int(time.time())}"
    if not name.lower().endswith(".png"):
        name += ".png"
    path = os.path.join(_screenshot_dir(), os.path.basename(name))
    try:
        saved = _control().screenshot(path)
    except Exception as exc:  # noqa: BLE001
        return f"Error taking a screenshot: {_err(exc)}"
    return f"Screenshot saved to {saved}"


def browser_go_back() -> str:
    """Go back to the previous page in the current tab's history."""
    try:
        ok, url, title, err = _control().go_back()
    except Exception as exc:  # noqa: BLE001
        return f"Error going back: {_err(exc)}"
    if not ok:
        return f"Went back, but the page failed to load: {err}"
    return f"Went back. Current page is now {url!r} ({title!r})."


def browser_current_state() -> str:
    """Report whether Friday's browser panel is open, which page is on
    screen, and the open tabs -- check before assuming browser_click/
    browser_fill/etc. have anything to act on."""
    try:
        st = _control().state()
    except Exception as exc:  # noqa: BLE001
        return f"Couldn't query the browser: {_err(exc)}"
    if st is None:
        return "The browser panel isn't open. Call browser_navigate(url) to open a page."
    tabs = st["tabs"]
    cur = next((t for t in tabs if t["tabId"] == st["current"]), None) or {}
    lines = [f"Open on {cur.get('url') or '(new tab)'!r}, title {cur.get('title', '')!r}."
             + (" (Friday's tab)" if cur.get("friday") else " (the user's tab)")]
    if len(tabs) > 1:
        lines.append(f"{len(tabs)} tabs open:")
        for t in tabs:
            mark = "* " if t["tabId"] == st["current"] else "- "
            who = " [Friday]" if t.get("friday") else ""
            lines.append(f"{mark}{t.get('title') or t.get('url') or 'New tab'}{who}")
    return "\n".join(lines)


def browser_close() -> str:
    """Close Friday's own tab in the browser panel (the user's tabs and the
    panel stay open). The next browser_navigate opens a fresh tab."""
    try:
        closed = _control().close_friday_tab()
    except Exception as exc:  # noqa: BLE001
        return f"Error closing the browser tab: {_err(exc)}"
    if closed is None:
        return "The browser panel wasn't open."
    if not closed:
        return "Friday had no tab of his own open."
    return "Closed Friday's browser tab."


# -- signing in ------------------------------------------------------------------
def browser_login(site: str = "", username: str = "") -> str:
    """Sign in to a website in Friday's browser panel. Uses the login saved
    in the user's Profile (Settings -> Profile -> Web passwords) -- the
    password goes straight from the encrypted vault into the page, you
    never see it. With no saved login (or one that stopped working), it
    asks the user to sign in right there in the browser, waits for them
    (up to 5 minutes), and saves what they typed to their Profile. Also
    hands over for two-factor codes and captchas.

    Call this whenever a task needs the user signed in to a site -- never
    type a password with browser_fill, and never ask the user to tell you
    a password in chat.

    Args:
        site: The website, e.g. "github.com" (opened first if Friday's tab
            isn't on it). Leave empty for the site already open in Friday's tab.
        username: Which saved account to use when the user has more than
            one for that site.
    """
    try:
        r = _control().login(site, username)
    except Exception as exc:  # noqa: BLE001
        return f"Error signing in: {_err(exc)}"
    host = r.get("host") or site or "the site"
    where = (f" Now on {r['url']!r} ({r.get('title', '')!r})." if r.get("url") else "")
    status = r.get("status")
    if status == "signed_in":
        return (f"Signed in to {host} as {r['account']} with the login saved in the user's "
                f"Profile.{where}")
    if status == "choose":
        names = ", ".join(r["accounts"])
        return (f"The user has {len(r['accounts'])} saved logins for {host}: {names}. Ask which "
                f"account to use, then call browser_login(site={host!r}, username=...).")
    if status == "no_form":
        return (f"There's no sign-in form on {r.get('url') or host} -- the user may already be "
                "signed in (check with browser_read_text), or open the site's sign-in page and "
                "call browser_login again.")
    reason = r.get("reason", "")
    if status == "user_signed_in":
        if r.get("saved_as"):
            saved = (" Their login was saved to Profile -> Web passwords"
                     + (f" (as {r['account']})" if r.get("account") else "")
                     + " for next time.")
        elif r.get("save_declined"):
            saved = " They chose not to save this login."
        elif r.get("save_error"):
            saved = f" Saving the login failed: {r['save_error']}."
        elif "two-factor" in reason or "captcha" in reason:
            saved = ""
        else:
            saved = (f" Nothing was saved -- no password was typed on {host} (for example a "
                     "'Sign in with Google' button or a passkey).")
        lead = (f"Signed in to {host} (the user finished it: {reason})."
                if ("two-factor" in reason or "captcha" in reason)
                else f"The user signed in to {host} themselves ({reason}).")
        return lead + saved + where
    if status == "cancelled":
        return (f"The user cancelled signing in to {host} ({reason}). Don't try again unless "
                "they ask.")
    if status == "timeout":
        return f"The user didn't finish signing in to {host} within 5 minutes ({reason})."
    return f"The browser closed before signing in to {host} finished."


def list_saved_logins() -> str:
    """List the websites the user has saved logins for in Settings ->
    Profile -> Web passwords, with the account names (passwords are never
    shown). browser_login uses these automatically."""
    try:
        from friday_browser import logins
        rows = logins.saved_sites()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading saved logins: {_err(exc)}"
    if not rows:
        return ("No saved web logins yet. When a site needs one, browser_login asks the user to "
                "sign in and saves it to their Profile.")
    lines = ["Saved web logins (Profile -> Web passwords; passwords are never shown):"]
    for r in rows:
        who = " / ".join(x for x in (r["username"], r["email"]) if x) or "no username"
        note = "" if r["usable"] else "  (a Git access token -- not used for web sign-in)"
        lines.append(f"- {r['site']} -- {who}{note}")
    return "\n".join(lines)


# -- whole tasks (the Browser Act Script) ------------------------------------------
def browser_run_task(task: str = "", effort: str = "auto", resume_id: str = "",
                     answer: str = "") -> str:
    """Do a whole web task with Friday's Browser Act Script -- the
    preferred way to handle anything on the web that takes more than one
    step. Friday picks the kind of task and the effort himself:

    - Look up (one fact; hidden browser, nothing opens) -- Quick
    - Research and compare (several sources, cited) -- Deep
    - Do on a site (sign in, fill forms, create, post...; the visible
      Browser panel, the user watches) -- Guided
    - Check a web page (does it load/work, console errors, broken links;
      visible panel) -- Guided

    It plans, does one action at a time, checks the page after each one,
    recovers from failed steps (up to 2 tries), signs in only with saved
    logins, and stops after 30 steps to ask whether to continue. It never
    claims something was submitted/sent/booked without proof on the page.

    It PAUSES (and says so) to ask the user before submitting any form,
    paying, buying, sending messages or emails, posting publicly,
    deleting, changing account settings or accepting terms -- and when it
    needs a missing detail. Then ask the user exactly that question and
    call this tool again with resume_id and their answer.

    Args:
        task: The web task in full, in the user's words (include "go
            deep" or "just do it quickly" if they said so).
        effort: "auto" (default -- Friday decides), or "quick", "guided"
            or "deep" when the user asked for that effort.
        resume_id: To continue a paused task: the id it gave.
        answer: With resume_id: the user's answer, in their words.
    """
    try:
        from act_scripts import browser as browser_script
        return browser_script.run(task=task, effort=effort, resume_id=resume_id, answer=answer)
    except Exception as exc:  # noqa: BLE001
        return f"Browser task error: {_err(exc)}"
