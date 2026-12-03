"""Friday's background browser: research without opening a window.

When the user asks a research question ("what's the latest Python
release?"), Friday searches and reads pages here -- an off-screen Chromium
page on the same Qt WebEngine as his Browser panel, never shown -- and
just gives the answer. The visible Browser panel is for tasks that need
hands on a page (signing in, filling forms, clicking through a site), so
the user can watch those.

    search(query)          -> {"results": [...], "url", "blocked", "engine"}
    read_page(url)         -> {"url", "title", "text", "links", "engine"}

Both are thread-safe (call them from a tool's worker thread) and fall back
to a plain HTTP fetch when Qt WebEngine or Friday's Qt app isn't running.
The pages run in a throwaway (off-the-record) profile: nothing the user
is signed in to in the Browser panel is used or touched here.
"""
import html as _html
import json
import re
import threading
import time
import urllib.parse
import urllib.request

import qt_panel_bridge as _bridge

from . import js, search

LOAD_TIMEOUT = 25
MAX_PAGES = 3                     # pages loading at once
_slots = threading.Semaphore(MAX_PAGES)
_engine = {"obj": None}
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


class BackgroundError(RuntimeError):
    pass


# -- the hidden engine (GUI thread only) -------------------------------------------
def _make_engine():
    from PySide6.QtCore import QObject
    from PySide6.QtWebEngineCore import QWebEngineProfile

    holder = QObject()
    holder.setObjectName("fridayBackgroundBrowser")
    profile = QWebEngineProfile(holder)                 # off the record
    ua = re.sub(r"\s*QtWebEngine/[\d.]+", "", profile.httpUserAgent())
    profile.setHttpUserAgent(ua)
    holder._profile = profile
    return holder


def _engine_obj():
    if _engine["obj"] is None:
        _engine["obj"] = _make_engine()
    return _engine["obj"]


def available():
    """True when the hidden Chromium page can run (WebEngine + Friday's Qt app)."""
    try:
        import friday_browser
        if not friday_browser._engine_state["ok"]:
            return False
        return _bridge.qt_app_running()
    except Exception:  # noqa: BLE001
        return False


def _call(fn, timeout=10):
    """Run fn() on the GUI thread, wait for its result."""
    box, done = {}, threading.Event()

    def run():
        try:
            box["value"] = fn()
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc
        done.set()
    _bridge.post(run)
    if not done.wait(timeout):
        raise BackgroundError("the background browser didn't respond")
    if "error" in box:
        raise box["error"]
    return box.get("value")


class _Page:
    """One hidden page, driven from a worker thread."""

    def __init__(self):
        self.page = None
        self._loaded = threading.Event()
        self._ok = False

        def make():
            from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
            eng = _engine_obj()
            page = QWebEnginePage(eng._profile, eng)
            page.setAudioMuted(True)
            s = page.settings()
            s.setAttribute(QWebEngineSettings.WebAttribute.AutoLoadImages, False)
            s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
            s.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)
            page.loadFinished.connect(self._on_loaded)
            return page
        self.page = _call(make)

    def _on_loaded(self, ok):
        self._ok = bool(ok)
        self._loaded.set()

    def load(self, url, timeout=LOAD_TIMEOUT):
        from PySide6.QtCore import QUrl
        self._loaded.clear()
        _call(lambda: self.page.load(QUrl(url)))
        if not self._loaded.wait(timeout):
            return False                 # still loading -- read what's there
        return self._ok

    def js(self, script, timeout=10):
        box, done = {}, threading.Event()

        def run():
            self.page.runJavaScript(script, 0, lambda r: (box.__setitem__("r", r), done.set()))
        _call(run)
        if not done.wait(timeout):
            raise BackgroundError("the page didn't answer")
        try:
            data = json.loads(box.get("r") or "null")
        except (TypeError, ValueError):
            data = None
        if not isinstance(data, dict):
            raise BackgroundError("the page couldn't be read")
        if not data.get("ok"):
            raise BackgroundError(data.get("error") or "the page couldn't be read")
        return data

    def url(self):
        return _call(lambda: self.page.url().toString())

    def close(self):
        page, self.page = self.page, None
        if page is not None:
            try:
                _bridge.post(lambda: (page.triggerAction(page.WebAction.Stop), page.deleteLater()))
            except Exception:  # noqa: BLE001
                pass


def _with_page(fn):
    if not _slots.acquire(timeout=60):
        raise BackgroundError("the background browser is busy")
    page = None
    try:
        page = _Page()
        return fn(page)
    finally:
        if page is not None:
            page.close()
        _slots.release()


# -- plain HTTP fallback --------------------------------------------------------------
def _http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": _UA,
                                               "Accept-Language": "en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read(3_000_000)
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.geturl(), ctype, raw.decode(charset, errors="replace")


def _strip_html(page):
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    body = re.sub(r"(?is)<(script|style|noscript|nav|footer|header|svg)[^>]*>.*?</\1>", " ", page)
    links = []
    for href, text in re.findall(r'(?is)<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', body)[:40]:
        text = _html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
        if text:
            links.append({"href": _html.unescape(href), "text": " ".join(text.split())[:120]})
    body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>", "\n", body)
    text = _html.unescape(re.sub(r"<[^>]+>", " ", body))
    text = "\n".join(" ".join(line.split()) for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return (_html.unescape(title.group(1)).strip() if title else ""), text, links


def _http_read(url):
    final, ctype, page = _http_get(url)
    if "html" not in ctype and "xml" not in ctype and ctype:
        if ctype.startswith("text/") or "json" in ctype:
            return {"url": final, "title": "", "text": page, "links": [], "engine": "http"}
        raise BackgroundError(f"that address is a {ctype.split(';')[0]} file, not a page")
    title, text, links = _strip_html(page)
    return {"url": final, "title": title, "text": text, "links": links, "engine": "http"}


def _http_search(query):
    """DuckDuckGo's no-JavaScript results page."""
    url = "https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": query})
    final, _ctype, page = _http_get(url)
    results = []
    for href, title in re.findall(r"(?is)<a[^>]+href=\"([^\"]+)\"[^>]*class=['\"]result-link['\"][^>]*>(.*?)</a>", page):
        href = _html.unescape(href)
        if "uddg=" in href:
            href = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get("uddg", [href])[0])
        results.append({"title": _html.unescape(re.sub(r"<[^>]+>", "", title)).strip(), "url": href, "snippet": ""})
    snippets = re.findall(r"(?is)<td[^>]*class=['\"]result-snippet['\"][^>]*>(.*?)</td>", page)
    for r, s in zip(results, snippets):
        r["snippet"] = " ".join(_html.unescape(re.sub(r"<[^>]+>", "", s)).split())
    blocked = not results and bool(re.search(r"bots use DuckDuckGo|challenge", page, re.I))
    return {"results": results[:10], "url": final, "blocked": blocked, "engine": "http"}


# -- public API ----------------------------------------------------------------------------
def search_web(query):
    """Search DuckDuckGo in the background. Never opens a window."""
    query = str(query or "").strip()
    if not query:
        raise BackgroundError("nothing to search for")
    if available():
        def run(page):
            page.load(search.search_url(query))
            data = {}
            for _ in range(20):                 # results render a moment after load
                data = page.js(js.search_results())
                if data.get("results") or data.get("blocked"):
                    break
                time.sleep(0.4)
            return {"results": data.get("results") or [], "url": data.get("url") or page.url(),
                    "blocked": bool(data.get("blocked")), "engine": "background"}
        try:
            out = _with_page(run)
            if out["results"]:
                return out
        except Exception:  # noqa: BLE001 -- fall through to the plain fetch
            out = None
    try:
        return _http_search(query)
    except Exception as exc:  # noqa: BLE001
        raise BackgroundError(f"searching failed ({exc})")


def read_page(url, timeout=LOAD_TIMEOUT):
    """The readable text of `url`, loaded in the background (JavaScript
    pages work); a plain fetch when the hidden browser can't run."""
    target, _ = search.to_url(url)
    if not target:
        raise BackgroundError("no address given")
    if not target.startswith(("http://", "https://", "file://")):
        raise BackgroundError("only web addresses can be read")
    if available():
        def run(page):
            ok = page.load(target, timeout)
            time.sleep(0.6)                    # late-rendered content
            data = page.js(js.page_text())
            if not ok and not (data.get("text") or "").strip():
                raise BackgroundError("the page didn't load")
            return {"url": data.get("url") or target, "title": data.get("title", ""),
                    "text": data.get("text", ""), "links": data.get("links") or [],
                    "blocked": bool(data.get("blocked")), "engine": "background"}
        try:
            out = _with_page(run)
            if (out["text"] or "").strip():
                return out
        except Exception:  # noqa: BLE001
            pass
    try:
        return _http_read(target)
    except BackgroundError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise BackgroundError(f"couldn't open {target} ({exc})")
