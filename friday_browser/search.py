"""Address-bar input -> a URL, and DuckDuckGo search URLs. No Qt here.

    to_url("example.com")        -> ("https://example.com", False)
    to_url("localhost:8000/x")   -> ("http://localhost:8000/x", False)
    to_url("best laptops 2026")  -> ("https://duckduckgo.com/?q=best+laptops+2026&ia=web", True)
"""
import re
from urllib.parse import quote_plus, urlsplit

SEARCH_ENGINE = "DuckDuckGo"
_SEARCH = "https://duckduckgo.com/?q={q}&ia=web"
_LITE = "https://lite.duckduckgo.com/lite/?q={q}"
HOME_HOSTS = ("duckduckgo.com", "lite.duckduckgo.com", "html.duckduckgo.com")

_SCHEMES = ("http://", "https://", "file://", "about:", "data:", "view-source:",
            "chrome://", "qrc:", "blob:")
_LOCAL = re.compile(r"^(localhost|127(?:\.\d{1,3}){3}|0\.0\.0\.0|\[[0-9a-f:]+\])(:\d{1,5})?([/?#].*)?$", re.I)
_IPV4 = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3})(:\d{1,5})?([/?#].*)?$")
_DOMAIN = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"     # labels
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})"                # TLD
    r"(:\d{1,5})?([/?#].*)?$", re.I)


def search_url(query, lite=False):
    return (_LITE if lite else _SEARCH).format(q=quote_plus(str(query or "").strip()))


def is_search_url(url):
    try:
        parts = urlsplit(url or "")
    except ValueError:
        return False
    return parts.hostname in HOME_HOSTS and "q=" in (parts.query or "")


def search_query(url):
    """The query of a DuckDuckGo results URL ('' for any other URL)."""
    if not is_search_url(url):
        return ""
    from urllib.parse import parse_qs
    return (parse_qs(urlsplit(url).query).get("q") or [""])[0]


def to_url(text):
    """(url, is_search) for whatever was typed in the address bar."""
    text = str(text or "").strip()
    if not text:
        return "", False
    low = text.lower()
    if low.startswith(_SCHEMES):
        return text, False
    if any(ch.isspace() for ch in text):
        return search_url(text), True
    if _LOCAL.match(text) or _IPV4.match(text):
        return "http://" + text, False
    if _DOMAIN.match(text):
        return "https://" + text, False
    return search_url(text), True


def display_url(url):
    """What the address bar shows for `url` when it isn't being edited."""
    q = search_query(url)
    if q:
        return q
    return url or ""


def host_of(url):
    try:
        host = urlsplit(url or "").hostname or ""
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


_SECOND_LEVEL = {"co", "com", "org", "net", "gov", "edu", "ac", "ng", "uk"}


def site_letter(host):
    """The badge letter for a site: its name, not its subdomain --
    en.wikipedia.org -> W, docs.python.org -> P, bbc.co.uk -> B."""
    parts = [p for p in (host or "").split(".") if p]
    if not parts:
        return "?"
    if parts[-1].isdigit():                 # an IP address
        return parts[0][0]
    if len(parts) >= 3 and parts[-2] in _SECOND_LEVEL and len(parts[-1]) == 2:
        name = parts[-3]
    elif len(parts) >= 2:
        name = parts[-2]
    else:
        name = parts[0]
    return name[0].upper()
