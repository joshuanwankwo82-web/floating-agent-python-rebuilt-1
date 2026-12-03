"""Friday's Browser panel, in Qt Quick (QML) on Qt WebEngine (Chromium).

    friday_browser/
        search.py    address-bar input -> URL / DuckDuckGo search (no Qt)
        history.py   browsing history in Friday's data folder (no Qt)
        js.py        the page scripts behind Friday's browser tools
        backend.py   BrowserBackend: tabs, history, "Friday is browsing"
        control.py   the thread-safe API Friday's browser_* tools use
        qml/         the window: tabs, toolbar, address bar, new-tab page,
                     history drawer

You browse it like any browser; Friday researches in the very same window
(browser_tools.py routes every browser_* tool here), in his own tab, while
you watch. The panel manager (app_panels) opens `BrowserPanel` like Chat and
Settings, on the shared qt_panel_bridge.

Qt WebEngine must be initialised before the QApplication exists --
agent_overlay.main() calls initialize_web_engine() first thing.

Importing this package does not import Qt.
"""
import os

import qt_panel_bridge as _bridge

_QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")
_engine_state = {"tried": False, "ok": False, "error": ""}


def initialize_web_engine():
    """Call once, BEFORE the QApplication is created. Returns True when
    Qt WebEngine is available (False leaves the rest of Friday unaffected;
    the Browser panel then explains what's missing)."""
    if _engine_state["tried"]:
        return _engine_state["ok"]
    _engine_state["tried"] = True
    try:
        _bridge.prepare_qt_libraries()
        from PySide6.QtWebEngineQuick import QtWebEngineQuick
        QtWebEngineQuick.initialize()
        _engine_state["ok"] = True
    except Exception as exc:  # noqa: BLE001
        _engine_state["error"] = str(exc)
        print(f"[Friday] Browser: Qt WebEngine isn't available ({exc}). "
              "Install the full PySide6 (pip install PySide6) for the Browser panel.")
    return _engine_state["ok"]


def web_engine_error():
    return _engine_state["error"]


def profile_dir():
    """Cookies, logins, cache: <Friday data folder>/browser_profile."""
    from .history import _data_dir
    path = os.path.join(_data_dir(), "browser_profile")
    os.makedirs(path, exist_ok=True)
    return path


def browser_theme():
    from settings_panel.backend import theme_colors
    return dict(theme_colors())


def create_window(initial="", host=None, geometry=None):
    """Load the Browser window (Qt GUI thread). Returns (engine, backend, window).

    initial:  a URL or search text for the first tab ('' = new-tab page).
    host:     optional QObject with requestMinimize()/requestClose() slots --
              set when a panel manager owns the window.
    geometry: optional (x, y, w, h) in Qt logical pixels for the first show.
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine

    from . import control
    from .backend import BrowserBackend

    _bridge.ensure_style()
    try:
        import PySide6.QtWebEngineQuick  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("The Browser panel needs Qt WebEngine, which isn't installed "
                           f"({exc}). Run: pip install PySide6") from exc
    engine = QQmlApplicationEngine()
    backend = BrowserBackend(engine, initial=str(initial or ""))
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("theme", browser_theme())
    ctx.setContextProperty("host", host)
    ctx.setContextProperty("startGeometry", list(geometry) if geometry else [])
    ctx.setContextProperty("profilePath", profile_dir())
    engine.load(QUrl.fromLocalFile(os.path.join(_QML_DIR, "Main.qml")))
    roots = engine.rootObjects()
    if not roots:
        backend.shutdown()
        engine.deleteLater()
        raise RuntimeError("The Browser window failed to load (see the console for "
                           "QML errors). Qt WebEngine needs PySide6 6.9 or newer.")
    window = roots[0]
    backend.window = window
    control.register(backend)

    def _finished():
        try:
            backend.shutdown()
            engine.deleteLater()
        except RuntimeError:      # Qt already tore it down (app quitting)
            pass

    window.finished.connect(_finished)
    return engine, backend, window


class BrowserPanel(_bridge.QmlPanelAdapter):
    """app_panels' Browser panel: the QML window behind the manager's panel
    protocol. `initial_content` is a URL or search text for the first tab."""

    PANEL_NAME = "Browser"
    DEFAULT_W = 1240
    DEFAULT_H = 800

    def _create(self, host, geometry):
        return create_window(str(self._initial_content or ""), host=host, geometry=geometry)

    def _theme_properties(self):
        return {"theme": browser_theme()}

    @property
    def backend(self):
        return self._backend

    @property
    def window(self):
        return self._window

    def open_url(self, text):
        """Open `text` (URL or search) in a new tab (any thread)."""
        def go():
            if self._backend is None:
                return
            from .search import to_url
            url, _ = to_url(text)
            if url:
                self._backend.newTab(url, True)
        _bridge.post(go)


__all__ = ["BrowserPanel", "create_window", "initialize_web_engine", "profile_dir"]
