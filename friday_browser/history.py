"""The Browser panel's history: a small JSON file in Friday's data folder
(<memory dir>/browser_history.json). Thread-safe; no Qt here.

Each entry: {"url", "title", "t" (last visit, epoch seconds), "visits"}.
A URL is kept once -- a new visit moves it to the top.
"""
import json
import os
import sys
import threading
import time

from .search import host_of, is_search_url, search_query, site_letter

MAX_ENTRIES = 3000
_SKIP_PREFIXES = ("about:", "data:", "chrome:", "view-source:", "qrc:", "blob:")

_lock = threading.RLock()
_path_override = None
_cache = None


def _data_dir():
    try:
        mem = sys.modules.get("memory")
        if mem is not None:
            return mem.get_memory_dir()
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("FRIDAY_MEMORY_PATH") or os.path.join(os.path.expanduser("~"), ".friday")


def path():
    return _path_override or os.path.join(_data_dir(), "browser_history.json")


def set_path(file_path):
    """Use another file (tests). None goes back to the default."""
    global _path_override, _cache
    with _lock:
        _path_override = file_path
        _cache = None


def _load():
    global _cache
    if _cache is None:
        try:
            with open(path(), encoding="utf-8") as fh:
                data = json.load(fh)
            _cache = [e for e in data if isinstance(e, dict) and e.get("url")]
        except (OSError, ValueError):
            _cache = []
    return _cache


def _save():
    p = path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_cache[:MAX_ENTRIES], fh, ensure_ascii=False)
        os.replace(tmp, p)
    except OSError:
        pass


def worth_keeping(url):
    return bool(url) and not str(url).lower().startswith(_SKIP_PREFIXES)


def add(url, title=""):
    """Record a visit (the page finished loading)."""
    if not worth_keeping(url):
        return False
    with _lock:
        entries = _load()
        old = next((e for e in entries if e["url"] == url), None)
        if old is not None:
            entries.remove(old)
        entries.insert(0, {"url": url, "title": title or (old or {}).get("title", ""),
                           "t": time.time(), "visits": (old or {}).get("visits", 0) + 1})
        del entries[MAX_ENTRIES:]
        _save()
    return True


def set_title(url, title):
    """A page's title often arrives after it finished loading."""
    if not title or not worth_keeping(url):
        return
    with _lock:
        for e in _load():
            if e["url"] == url:
                if e.get("title") != title:
                    e["title"] = title
                    _save()
                return


def remove(url):
    with _lock:
        entries = _load()
        before = len(entries)
        entries[:] = [e for e in entries if e["url"] != url]
        if len(entries) != before:
            _save()
            return True
    return False


def clear():
    global _cache
    with _lock:
        _cache = []
        _save()


def entries():
    with _lock:
        return [dict(e) for e in _load()]


def _label(e):
    q = search_query(e["url"])
    if q:
        return f"{q} - DuckDuckGo search"
    return e.get("title") or host_of(e["url"]) or e["url"]


def _day(t, now=None):
    now = time.localtime(now or time.time())
    then = time.localtime(t)
    days = (time.mktime((now.tm_year, now.tm_mon, now.tm_mday, 0, 0, 0, 0, 0, -1))
            - time.mktime((then.tm_year, then.tm_mon, then.tm_mday, 0, 0, 0, 0, 0, -1))) / 86400
    if days < 1:
        return "Today"
    if days < 2:
        return "Yesterday"
    if days < 7:
        return time.strftime("%A", then)
    return time.strftime("%d %B %Y", then).lstrip("0")


def matches(query, limit=200):
    """Entries matching `query` (in title or URL), newest first, ready for
    the History drawer: + "label", "host", "day", "time"."""
    words = str(query or "").lower().split()
    out = []
    with _lock:
        for e in _load():
            hay = (e["url"] + " " + (e.get("title") or "")).lower()
            if all(w in hay for w in words):
                out.append({**e, "label": _label(e), "host": host_of(e["url"]),
                            "letter": site_letter(host_of(e["url"])),
                            "day": _day(e["t"]),
                            "time": time.strftime("%H:%M", time.localtime(e["t"]))})
                if len(out) >= limit:
                    break
    return out


def suggest(text, limit=5):
    """History entries for the address bar's suggestion list: URL/title
    prefix matches first, then anything containing the words; frequent
    sites first within each group. Search-result pages are left out."""
    words = str(text or "").lower().split()
    if not words:
        return []
    first = words[0]
    prefix, contains = [], []
    with _lock:
        for e in _load():
            if is_search_url(e["url"]):
                continue
            url_l = e["url"].lower()
            hay = url_l + " " + (e.get("title") or "").lower()
            if not all(w in hay for w in words):
                continue
            host = host_of(e["url"]).lower()
            bucket = prefix if (host.startswith(first) or url_l.split("://", 1)[-1].startswith(first)
                                or (e.get("title") or "").lower().startswith(first)) else contains
            bucket.append(e)
    key = lambda e: (-e.get("visits", 1), -e["t"])  # noqa: E731
    ranked = sorted(prefix, key=key) + sorted(contains, key=key)
    return [{**e, "label": _label(e), "host": host_of(e["url"]),
             "letter": site_letter(host_of(e["url"]))} for e in ranked[:limit]]


def top_sites(limit=8):
    """Most visited sites (one per host) for the new-tab page."""
    best = {}
    with _lock:
        for e in _load():
            if is_search_url(e["url"]):
                continue
            host = host_of(e["url"])
            if not host:
                continue
            slot = best.setdefault(host, {"host": host, "letter": site_letter(host), "url": e["url"], "title": e.get("title") or host,
                                          "visits": 0, "t": e["t"]})
            slot["visits"] += e.get("visits", 1)
    ranked = sorted(best.values(), key=lambda s: (-s["visits"], -s["t"]))
    return ranked[:limit]
