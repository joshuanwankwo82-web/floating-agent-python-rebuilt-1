"""Friday's Settings panel (models & API keys, and the Profile page), in QML.

The UI is Qt Quick: drawn on the GPU in step with the display, with fades,
slides and spinners running on Qt's render thread -- so motion stays smooth
while checks and model fetches run. All settings logic is the shared code in
settings_store, settings_checks, provider_autodetect and user_profile;
backend.py only adapts it to Qt.

Friday opens it through app_panels.AppPanelManager like every other panel.
That manager drives panels from its own Tk thread, so `SettingsPanel` below
is a small adapter: it speaks the manager's panel protocol (withdraw,
deiconify, destroy, maximize_to, move_to_slot, restore_default,
set_active_panel, set_friday_status, show_page) and forwards each call to
the QML window on the Qt GUI thread. It never waits on Qt, so the two
threads can't deadlock each other. That bridge is shared with the Chat
panel and lives in qt_panel_bridge.py.

Standalone: python -m settings_panel [keys]   (opens on Profile by default)
"""
import os
import weakref

import qt_panel_bridge as _bridge
from qt_panel_bridge import to_logical

_QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")
# Open Settings adapters, so other panels (e.g. Chat's "Manage models")
# can flip an already-open Settings window to a page.
_live = weakref.WeakSet()


# ---------------------------------------------------------------------------
# Building a window (Qt GUI thread only)
# ---------------------------------------------------------------------------
def _ensure_style():
    _bridge.ensure_style()


# Settings pages, in the order the window shows them.
PAGES = ("profile", "permissions", "keys", "skills")


def create_window(initial_page="profile", host=None, geometry=None):
    """Load the Settings window. Returns (engine, backend, window).

    host:      optional QObject with requestMinimize()/requestClose()/
               pageShown(str) slots -- set when a panel manager owns the window.
    geometry:  optional (x, y, w, h) in Qt logical pixels for the first show.

    When the window really closes (not when it is hidden) it emits
    `finished`; the backend is shut down and the engine released then.
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from .backend import SettingsBackend, theme_colors

    _ensure_style()
    engine = QQmlApplicationEngine()
    backend = SettingsBackend(engine)
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("theme", theme_colors())
    ctx.setContextProperty("initialPage", initial_page or "profile")
    ctx.setContextProperty("host", host)
    ctx.setContextProperty("startGeometry", list(geometry) if geometry else [])
    engine.load(QUrl.fromLocalFile(os.path.join(_QML_DIR, "Main.qml")))
    roots = engine.rootObjects()
    if not roots:
        try:
            backend.shutdown()      # stop anything it started before deleting it
        except Exception:  # noqa: BLE001
            pass
        engine.deleteLater()
        raise RuntimeError("The Settings window failed to load "
                           "(see the console for QML errors).")
    window = roots[0]

    def _finished():
        try:
            backend.shutdown()
            engine.deleteLater()
        except RuntimeError:     # Qt already tore it down (app quitting)
            pass

    window.finished.connect(_finished)
    return engine, backend, window


def _centered_default(w=820, h=640):
    return _bridge.centered_default(w, h)


# ---------------------------------------------------------------------------
# Running code on the Qt GUI thread from any thread (shared bridge)
# ---------------------------------------------------------------------------
def _get_dispatcher():
    return _bridge.get_dispatcher("Settings")


def _post(fn):
    """Run fn on the Qt GUI thread, in order, without waiting for it."""
    _bridge.post(fn)


# ---------------------------------------------------------------------------
# The panel-manager adapter
# ---------------------------------------------------------------------------
class SettingsPanel(_bridge.QmlPanelAdapter):
    """app_panels' Settings panel: the QML window behind the manager's
    panel protocol (see qt_panel_bridge.QmlPanelAdapter). Adds show_page()
    and remembers which page is showing."""

    PANEL_NAME = "Settings"
    DEFAULT_W = 820
    DEFAULT_H = 640

    def __init__(self, master=None, on_minimize=None, on_close=None,
                 corner_index=0, initial_content=None, bounds=None,
                 initial_page=None):
        self._page = initial_page if initial_page in PAGES else "profile"
        super().__init__(master, on_minimize, on_close, corner_index,
                         initial_content, bounds)
        _live.add(self)

    def _host_slots(self, host_cls):
        from PySide6.QtCore import Slot
        panel = self

        class _SettingsHost(host_cls):
            @Slot(str)
            def pageShown(self, name):
                panel._page = name

        return _SettingsHost

    def _create(self, host, geometry):
        return create_window(self._page, host=host, geometry=geometry)

    def show_page(self, name):
        if name not in PAGES:
            return
        self._page = name
        _post(lambda: self._window is not None
              and self._window.setProperty("page", name))


def show_page_in_open_windows(name):
    """Flip every open Settings window to `name` (one of PAGES)."""
    for panel in list(_live):
        if panel.winfo_exists():
            panel.show_page(name)


__all__ = ["SettingsPanel", "create_window", "to_logical", "show_page_in_open_windows", "PAGES"]
