"""Friday's Chat panel, in Qt Quick (QML).

    friday_chat/
        model.py     conversations and messages (no GUI)
        storage.py   encrypted local history (Friday's kv store)
        live.py      replies through Settings models (AIWorker) + IDE handoff
        backend.py   ChatBackend, the QObject the window talks to
        qml/         the window and its pieces

The panel manager (app_panels.AppPanelManager) opens `ChatPanel` exactly
like Settings: both sit on the shared qt_panel_bridge, so minimize/restore,
the active-panel glow and slot placement behave the same, and Settings tells
an open Chat about Profile and model changes the moment they are saved.

Importing this package does not import Qt.
"""
import os

import qt_panel_bridge as _bridge

from .palette import CHAT_COLORS, chat_colors  # noqa: F401

_QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")


def chat_theme():
    """Friday's theme (for the shared Settings controls) + the chat palette."""
    from settings_panel.backend import theme_colors
    import friday_theme
    colors = dict(theme_colors())
    return colors, chat_colors(friday_theme.live())


def make_backend(live=True, storage=None, seed_demo=True):
    """The backend Friday uses: Settings-backed replies, encrypted history
    and the IDE handoff. live=False gives the local sample responder."""
    from .backend import ChatBackend
    if not live:
        return ChatBackend(storage=storage, seed_demo=seed_demo)
    from .imagegen import ChatImageEngine
    from .live import handoff_to_ide, settings_reply_handler
    from .storage import EncryptedChatStore
    return ChatBackend(reply_handler=settings_reply_handler,
                       storage=storage if storage is not None else EncryptedChatStore(),
                       handoff_handler=handoff_to_ide, seed_demo=seed_demo,
                       image_engine=ChatImageEngine())


def create_window(backend=None, host=None, geometry=None, initial_prompt=""):
    """Load the Chat window (Qt GUI thread). Returns (engine, backend, window).

    backend:  a ChatBackend (default: make_backend()).
    host:     optional QObject with requestMinimize()/requestClose()/
              openSettings(str) slots -- set when a panel manager owns it.
    geometry: optional (x, y, w, h) in Qt logical pixels for the first show.
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine

    _bridge.ensure_style()
    engine = QQmlApplicationEngine()
    if backend is None:
        backend = make_backend()
    backend.setParent(engine)
    theme, chat = chat_theme()
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("theme", theme)
    ctx.setContextProperty("chat", chat)
    ctx.setContextProperty("host", host)
    ctx.setContextProperty("startGeometry", list(geometry) if geometry else [])
    ctx.setContextProperty("initialPrompt", initial_prompt or "")
    engine.load(QUrl.fromLocalFile(os.path.join(_QML_DIR, "Main.qml")))
    roots = engine.rootObjects()
    if not roots:
        try:
            backend.shutdown()      # stop anything it started before deleting it
        except Exception:  # noqa: BLE001
            pass
        engine.deleteLater()
        raise RuntimeError("The Chat window failed to load "
                           "(see the console for QML errors).")
    window = roots[0]

    def _finished():
        try:
            backend.shutdown()
            engine.deleteLater()
        except RuntimeError:      # Qt already tore it down (app quitting)
            pass

    window.finished.connect(_finished)
    return engine, backend, window


def _open_settings_page(page):
    """Open (or raise) Settings on `page` -- through Friday's panel manager
    when it is running, so Settings stays one managed window."""
    import sys
    # Only when Friday itself is running (never import the agent here).
    agent_tools = sys.modules.get("agent_tools")
    manager = getattr(agent_tools, "_panel_manager", None)
    if manager is not None:
        manager.open("settings")
        record = manager._panels.get("settings") or {}
        frame = record.get("frame")
        if frame is not None and hasattr(frame, "show_page"):
            frame.show_page(page)
        return
    # Standalone (python -m friday_chat): a plain Settings window.
    import settings_panel
    _bridge.post(lambda: _STANDALONE.append(settings_panel.create_window(page)))


_STANDALONE = []     # keeps standalone Settings windows alive


class ChatPanel(_bridge.QmlPanelAdapter):
    """app_panels' Chat panel: the QML window behind the manager's panel
    protocol (qt_panel_bridge.QmlPanelAdapter). `initial_content` becomes an
    unsent draft in the composer, as before."""

    PANEL_NAME = "Chat"
    DEFAULT_W = 1100
    DEFAULT_H = 740

    COLORS = CHAT_COLORS       # the palette (same values as the old Tk panel)

    def __init__(self, master=None, on_minimize=None, on_close=None,
                 corner_index=0, initial_content=None, bounds=None, backend=None):
        self._given_backend = backend
        super().__init__(master, on_minimize, on_close, corner_index,
                         initial_content, bounds)

    def _host_slots(self, host_cls):
        from PySide6.QtCore import Slot
        panel = self

        class _ChatHost(host_cls):
            @Slot(str)
            def openSettings(self, page):
                panel._call_manager(lambda: _open_settings_page(page or "keys"))

        return _ChatHost

    def _create(self, host, geometry):
        return create_window(self._given_backend, host=host, geometry=geometry,
                             initial_prompt=str(self._initial_content or ""))

    def _theme_properties(self):
        theme, chat = chat_theme()
        model = getattr(self._backend, "_msg_model", None)
        if model is not None:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, model.restyle)    # after `chat` is swapped in
        return {"theme": theme, "chat": chat}

    # -- conveniences for the manager / tests (any thread) --------------------
    @property
    def backend(self):
        return self._backend

    @property
    def window(self):
        return self._window

    def use_prompt(self, prompt):
        """Put text in the composer as an unsent draft."""
        _bridge.post(lambda: self._backend is not None
                     and self._backend.usePrompt(str(prompt or "")))


__all__ = ["ChatPanel", "create_window", "make_backend", "chat_theme"]
