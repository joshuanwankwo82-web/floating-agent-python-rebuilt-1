"""The shared bridge between Friday's panel manager and its QML panels.

Friday's panel manager (app_panels.AppPanelManager) drives every panel from
its own Tk thread, while QML windows live on the Qt GUI thread. This module
is the one place that crosses that line, used by every QML panel
(settings_panel, friday_chat):

* `post(fn)` runs fn on the Qt GUI thread, in order, without waiting -- so
  the two threads can never deadlock each other;
* `QmlPanelAdapter` speaks the manager's panel protocol (withdraw,
  deiconify, destroy, winfo_exists, maximize_to, move_to_slot,
  restore_default, set_active_panel, set_friday_status) and forwards each
  call to the QML window; a panel only says how to build its window;
* `events()` is a tiny hub of Qt signals so open panels can tell each other
  about changes -- Settings announces a saved Profile or changed models, and
  the Chat panel updates its badge and model picker right away.

Importing this module does not import Qt; Qt is loaded on first use.
"""
import os
import sys
import threading

_style_set = False
_qt_libs_ready = False
_dll_dir_handles = []
_dispatcher = None
_events = None
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Qt helpers (GUI thread)
# ---------------------------------------------------------------------------
# Qt libraries the QML panels' plugins (QtQuick.Controls.Basic, Layouts,
# Effects, Dialogs, Shapes, QtCore, SVG icons) depend on, besides the ones
# PySide6's own modules have loaded already. Those marked True are needed
# for any panel to open at all.
_QT_PANEL_LIBS = (
    ("Qt6QuickTemplates2", True), ("Qt6QuickControls2", True),
    ("Qt6QuickControls2Impl", True), ("Qt6QuickControls2Basic", True),
    ("Qt6QuickControls2BasicStyleImpl", True), ("Qt6QuickLayouts", True),
    ("Qt6QmlModels", True), ("Qt6QmlWorkerScript", True), ("Qt6QmlMeta", False),
    ("Qt6OpenGL", False), ("Qt6Network", False), ("Qt6QuickEffects", False),
    ("Qt6QuickShapes", False), ("Qt6QuickDialogs2Utils", False),
    ("Qt6QuickDialogs2QuickImpl", False), ("Qt6QuickDialogs2", False),
    ("Qt6QmlCore", False), ("Qt6Svg", False),
    # the Browser panel (Qt WebEngine)
    ("Qt6Positioning", False), ("Qt6WebChannel", False), ("Qt6WebChannelQuick", False),
    ("Qt6WebEngineCore", False), ("Qt6WebEngineQuick", False),
    ("Qt6WebEngineQuickDelegatesQml", False),
)


def prepare_qt_libraries():
    """Windows: make sure Qt's QML plugins can find the Qt DLLs next to them.

    Qt loads a plugin such as qtquickcontrols2basicstyleplugin.dll with a
    plain LoadLibrary, so the Qt DLLs it needs (Qt6QuickControls2Basic.dll
    ...) are looked up through the process' DLL search path -- PySide6 only
    puts its folder on PATH. If anything in the process has switched Windows
    to the "safe" search order (SetDefaultDllDirectories, which some
    packages do), PATH is ignored and the plugin fails with "Cannot load
    library ...: The specified module could not be found."

    So: add the PySide6 folder to the DLL search directories, and load those
    DLLs up front by full path. Windows reuses an already-loaded DLL by name,
    whatever the search path says. Returns the problems found (missing or
    unloadable files) -- empty when all is well, and always on other OSes."""
    global _qt_libs_ready
    if _qt_libs_ready or sys.platform != "win32":
        return []
    _qt_libs_ready = True
    import ctypes

    try:
        import PySide6
        base = os.path.dirname(os.path.abspath(PySide6.__file__))
    except Exception as exc:  # noqa: BLE001
        return [f"PySide6 won't import: {exc}"]
    try:
        _dll_dir_handles.append(os.add_dll_directory(base))   # kept open for good
    except (OSError, AttributeError):
        pass
    path = os.environ.get("PATH", "")
    if base.lower() not in [p.lower() for p in path.split(os.pathsep)]:
        os.environ["PATH"] = base + os.pathsep + path
    problems = []
    for name, required in _QT_PANEL_LIBS:
        dll = os.path.join(base, name + ".dll")
        if not os.path.isfile(dll):
            if required:
                problems.append(f"{name}.dll is missing")
            continue
        try:
            ctypes.WinDLL(dll)
        except OSError as exc:
            if required:
                problems.append(f"{name}.dll won't load ({exc})")
    if problems:
        print("[Friday] Qt: " + "; ".join(problems) + f" -- in {base}. Run "
              "'python tools\\check_qt_install.py' for details and the fix.")
    return problems


def ensure_style():
    """The Controls style must be chosen before the first QML engine loads."""
    global _style_set
    prepare_qt_libraries()
    if not _style_set:
        from PySide6.QtQuickControls2 import QQuickStyle
        QQuickStyle.setStyle("Basic")
        _style_set = True


def to_logical(x, y, w, h):
    """Physical screen pixels (what Friday's panel placement and Tk use) ->
    Qt logical pixels on whichever screen holds the point. Qt keeps each
    screen's top-left in native coordinates and scales from there."""
    from PySide6.QtGui import QGuiApplication
    for screen in QGuiApplication.screens():
        g = screen.geometry()
        r = screen.devicePixelRatio() or 1.0
        if g.x() <= x < g.x() + g.width() * r and g.y() <= y < g.y() + g.height() * r:
            return (round(g.x() + (x - g.x()) / r), round(g.y() + (y - g.y()) / r),
                    round(w / r), round(h / r))
    primary = QGuiApplication.primaryScreen()
    r = (primary.devicePixelRatio() if primary else 1.0) or 1.0
    return round(x / r), round(y / r), round(w / r), round(h / r)


def centered_default(w, h):
    """A (x, y, w, h) logical rect centred on the primary screen."""
    from PySide6.QtGui import QGuiApplication
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return (100, 100, w, h)
    a = screen.availableGeometry()
    w, h = min(w, a.width()), min(h, a.height())
    return (a.x() + (a.width() - w) // 2, a.y() + (a.height() - h) // 2, w, h)


# ---------------------------------------------------------------------------
# Running code on the Qt GUI thread from any thread
# ---------------------------------------------------------------------------
def qt_app_running():
    try:
        from PySide6.QtGui import QGuiApplication
    except Exception:  # noqa: BLE001
        return False
    return QGuiApplication.instance() is not None


def get_dispatcher(who="This panel"):
    """The GUI-thread dispatcher. Raises RuntimeError without a Qt app."""
    global _dispatcher
    with _lock:
        if _dispatcher is not None:
            return _dispatcher
        from PySide6.QtCore import QObject, Signal, Slot
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        if app is None:
            raise RuntimeError(f"{who} needs Friday's Qt app, and none is running.")

        class _Dispatcher(QObject):
            run = Signal(object)

            def __init__(self):
                super().__init__()
                self.run.connect(self._run)

            @Slot(object)
            def _run(self, fn):
                try:
                    fn()
                except Exception as exc:  # noqa: BLE001
                    print(f"[Friday] QML panel: {exc}")

        d = _Dispatcher()
        d.moveToThread(app.thread())     # queued delivery onto the GUI thread
        _dispatcher = d
        return d


def post(fn):
    """Run fn on the Qt GUI thread, in order, without waiting for it."""
    get_dispatcher().run.emit(fn)


# ---------------------------------------------------------------------------
# Cross-panel events (Settings -> Chat, ...)
# ---------------------------------------------------------------------------
def events():
    """The process-wide event hub (a QObject living on the GUI thread).

    Signals:
      profileChanged()  -- the user's Profile was saved
      modelsChanged()   -- Settings models were added, edited, removed or checked
    """
    global _events
    with _lock:
        if _events is not None:
            return _events
        from PySide6.QtCore import QCoreApplication, QObject, Signal

        class _PanelEvents(QObject):
            profileChanged = Signal()
            modelsChanged = Signal()

        hub = _PanelEvents()
        app = QCoreApplication.instance()
        if app is not None:
            hub.moveToThread(app.thread())
        _events = hub
        return hub


def announce_profile_changed():
    """Safe from any thread; a no-op before Qt is running."""
    try:
        import friday_bus
        friday_bus.publish("profile.changed", source="qt_panel_bridge")
    except Exception:  # noqa: BLE001
        pass
    if qt_app_running():
        events().profileChanged.emit()


def announce_models_changed():
    try:
        import friday_bus
        friday_bus.publish("settings.changed", source="qt_panel_bridge")
    except Exception:  # noqa: BLE001
        pass
    if qt_app_running():
        events().modelsChanged.emit()


# ---------------------------------------------------------------------------
# The panel-manager adapter
# ---------------------------------------------------------------------------
class QmlPanelAdapter:
    """Base for a QML window behind app_panels' panel protocol.

    Constructed (and called) on the manager's Tk thread; every effect is
    posted to the Qt GUI thread. Subclasses set PANEL_NAME/DEFAULT_W/
    DEFAULT_H and implement `_create(host, geometry)` returning
    (engine, backend, window) -- see settings_panel.SettingsPanel and
    friday_chat.ChatPanel. The window must provide reveal(), animatedHide(),
    animatedClose(), a `finished` signal and activePanel/fridayState/
    fridayError properties.
    """

    PANEL_NAME = "Panel"
    DEFAULT_W = 820
    DEFAULT_H = 640

    def __init__(self, master=None, on_minimize=None, on_close=None,
                 corner_index=0, initial_content=None, bounds=None):
        get_dispatcher(self.PANEL_NAME)        # fail fast without a Qt app
        self._on_minimize = on_minimize
        self._on_close = on_close
        self._initial_content = initial_content
        self._start_bounds = tuple(bounds) if bounds else None
        self.is_maximized = False
        self._is_active_panel = False
        self._friday_glow_state = "idle"
        self._friday_glow_is_error = False
        self._visible = True
        self._destroyed = False
        self._build_error = None
        self._engine = self._backend = self._window = self._host = None
        self._default_logical = None
        post(self._build)

    # -- subclass hooks ------------------------------------------------------
    def _create(self, host, geometry):
        raise NotImplementedError

    def _host_slots(self, host_cls):
        """Return a host QObject subclass with any extra slots (optional)."""
        return host_cls

    def _built(self):
        """Called on the GUI thread once the window exists (optional)."""

    def _theme_properties(self):
        """Context properties that carry Friday's theme (GUI thread).
        Subclasses with their own palette add to this (friday_chat)."""
        from settings_panel.backend import theme_colors
        return {"theme": theme_colors()}

    # -- theme (any thread) --------------------------------------------------
    def apply_theme(self, name=None):
        """Restyle the open window to Friday's current theme (grey/black/
        white); every QML binding on `theme` re-evaluates, so it animates."""
        def apply():
            if self._engine is None:
                return
            ctx = self._engine.rootContext()
            for key, value in self._theme_properties().items():
                ctx.setContextProperty(key, value)
        post(apply)

    # -- Qt-thread internals -------------------------------------------------
    def _build(self):
        from PySide6.QtCore import QObject, Slot

        panel = self

        class _Host(QObject):
            @Slot()
            def requestMinimize(self):
                panel._call_manager(panel._on_minimize)

            @Slot()
            def requestClose(self):
                panel._call_manager(panel._on_close)

        if self._destroyed:
            return
        self._host = self._host_slots(_Host)()
        self._default_logical = (to_logical(*self._start_bounds)
                                 if self._start_bounds
                                 else centered_default(self.DEFAULT_W, self.DEFAULT_H))
        try:
            self._engine, self._backend, self._window = self._create(
                self._host, self._default_logical)
        except Exception as exc:  # noqa: BLE001
            self._build_error = str(exc) or exc.__class__.__name__
            self._destroyed = True
            self._window = self._engine = self._backend = None
            self._call_manager(self._on_close)
            raise
        self._window.finished.connect(self._released)
        self._apply_glow()
        self._built()

    def _released(self):
        was_live = not self._destroyed
        self._destroyed = True
        self._window = self._engine = self._backend = None
        if was_live:
            # Closed via OS window manager (e.g. Alt+F4) rather than
            # host.requestClose(): notify AppPanelManager so _panels
            # doesn't stay wedged thinking this window is still open.
            self._call_manager(self._on_close)

    def _call_manager(self, callback):
        # The manager's minimize/close block on its Tk thread; run them off
        # the GUI thread so neither side ever waits on the other.
        if callback is not None:
            threading.Thread(target=callback, name=f"Friday{self.PANEL_NAME}PanelAction",
                             daemon=True).start()

    def _invoke(self, method):
        from PySide6.QtCore import QMetaObject
        if self._window is not None:
            QMetaObject.invokeMethod(self._window, method)

    def _set_logical_geometry(self, rect):
        if self._window is None:
            return
        from PySide6.QtCore import QRect
        if self._window.visibility() in (self._window.Visibility.Maximized,
                                         self._window.Visibility.FullScreen):
            self._window.showNormal()
        self._window.setGeometry(QRect(*rect))

    def _apply_glow(self):
        if self._window is None:
            return
        self._window.setProperty("activePanel", self._is_active_panel)
        self._window.setProperty("fridayState", self._friday_glow_state)
        self._window.setProperty("fridayError", self._friday_glow_is_error)

    # -- panel protocol (called on the manager's thread) ---------------------
    def withdraw(self):
        self._visible = False
        post(lambda: self._invoke("animatedHide"))

    def deiconify(self):
        self._visible = True
        post(lambda: self._invoke("reveal"))

    def destroy(self):
        if self._destroyed:
            return
        self._destroyed = True
        post(lambda: self._invoke("animatedClose"))

    def winfo_exists(self):
        return not self._destroyed

    def _move(self, x, y, w, h):
        post(lambda: (self._set_logical_geometry(to_logical(x, y, w, h)),
                      self._invoke("reveal") if self._visible else None))

    def maximize_to(self, x, y, w, h):
        self.is_maximized = True
        self._move(x, y, w, h)

    def move_to_slot(self, x, y, w, h):
        self.is_maximized = False
        self._move(x, y, w, h)

    move_to = move_to_slot

    def restore_default(self):
        def apply():
            if self._default_logical is not None:
                self._set_logical_geometry(self._default_logical)
            if self._window is not None:
                self._window.lower()
        self.is_maximized = False
        post(apply)
        self.set_active_panel(False)

    def set_active_panel(self, active):
        self._is_active_panel = bool(active)
        post(self._apply_glow)

    def set_friday_status(self, state, is_error=False):
        self._friday_glow_state = state
        self._friday_glow_is_error = bool(is_error)
        post(self._apply_glow)


__all__ = ["QmlPanelAdapter", "post", "get_dispatcher", "events", "to_logical",
           "centered_default", "ensure_style", "announce_profile_changed",
           "announce_models_changed", "qt_app_running"]
