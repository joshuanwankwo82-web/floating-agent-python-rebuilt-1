"""Shared thread-safe HTTP keep-alive connection pool for Friday.

Reuses TCP + TLS connections across LLM turns, tool calls, Act Script steps,
provider catalog checks, and embedding requests (eliminating 150-400 ms of
repeated TLS handshakes per call).

Order-independent unit-test transparency: whenever a test monkeypatches
`requests.get`, `requests.post`, or `sys.modules["requests"]` (even before
`http_pool` is first imported), `get()` / `post()` delegate straight to the
active attribute on `sys.modules["requests"]`.
"""
from __future__ import annotations

import atexit
import sys
import threading

_lock = threading.Lock()
_SESSION = None

POOL_CONNECTIONS = 24
POOL_MAXSIZE = 48


def _is_unpatched_requests_fn(mod, attr: str) -> bool:
    """True only when `mod.<attr>` is the genuine unpatched `requests.api.<attr>`."""
    if mod is None or not hasattr(mod, "Session") or not hasattr(mod, "adapters"):
        return False
    fn = getattr(mod, attr, None)
    return (
        callable(fn)
        and getattr(fn, "__module__", None) == "requests.api"
        and getattr(fn, "__name__", None) == attr
    )


def session():
    """Return the process-wide pooled requests.Session (created lazily)."""
    global _SESSION
    sess = _SESSION
    if sess is not None:
        return sess
    with _lock:
        if _SESSION is None:
            import requests
            from requests.adapters import HTTPAdapter

            s = requests.Session()
            adapter = HTTPAdapter(
                pool_connections=POOL_CONNECTIONS,
                pool_maxsize=POOL_MAXSIZE,
                max_retries=0,
            )
            s.mount("https://", adapter)
            s.mount("http://", adapter)
            _SESSION = s
        return _SESSION


def get(url: str, **kwargs):
    """Pooled GET, falling through whenever `requests` or `requests.get` is mocked."""
    cur = sys.modules.get("requests")
    if cur is None:
        import requests as cur
    if not _is_unpatched_requests_fn(cur, "get"):
        return cur.get(url, **kwargs)
    return session().get(url, **kwargs)


def post(url: str, **kwargs):
    """Pooled POST, falling through whenever `requests` or `requests.post` is mocked."""
    cur = sys.modules.get("requests")
    if cur is None:
        import requests as cur
    if not _is_unpatched_requests_fn(cur, "post"):
        return cur.post(url, **kwargs)
    return session().post(url, **kwargs)


def close() -> None:
    """Close pooled sockets cleanly at process exit or in tests."""
    global _SESSION
    with _lock:
        sess, _SESSION = _SESSION, None
    if sess is not None:
        try:
            sess.close()
        except Exception:  # noqa: BLE001
            pass


atexit.register(close)
