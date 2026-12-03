"""Friday's To-do panel, in Qt Quick (QML).

    todo_panel/
        backend.py   TodoBackend + TaskRowModel (shapes todo_data for the view)
        qml/         the window and its pieces

The tasks themselves live in todo_data.py (Friday's encrypted memory), the
same store his task tools use -- so "Friday, add buy milk for tomorrow"
appears in an open panel at once, and a task ticked off here is done for
him too. Reminders ring through the panel clock (friday_overlay/clock.py).

The panel manager (app_panels.AppPanelManager) opens `TodoPanel` like
Settings and Chat: it sits on the shared qt_panel_bridge, so minimize/
restore, the active-panel glow, the open animation and theme changes work
the same. Importing this package does not import Qt.

Standalone: python -m todo_panel
"""
import os

import qt_panel_bridge as _bridge

_QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")


def create_window(host=None, geometry=None, initial_tasks=None, backend=None):
    """Load the To-do window (Qt GUI thread). Returns (engine, backend, window).

    host:          optional QObject with requestMinimize()/requestClose() --
                   set when a panel manager owns the window.
    geometry:      optional (x, y, w, h) in Qt logical pixels.
    initial_tasks: optional text; each non-empty line becomes a task.
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from settings_panel.backend import theme_colors

    _bridge.ensure_style()
    add_lines(initial_tasks)
    engine = QQmlApplicationEngine()
    if backend is None:
        from .backend import TodoBackend
        backend = TodoBackend()
    backend.setParent(engine)
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("theme", theme_colors())
    ctx.setContextProperty("host", host)
    ctx.setContextProperty("startGeometry", list(geometry) if geometry else [])
    engine.load(QUrl.fromLocalFile(os.path.join(_QML_DIR, "Main.qml")))
    roots = engine.rootObjects()
    if not roots:
        backend.shutdown()
        engine.deleteLater()
        raise RuntimeError("The To-do window failed to load "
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


def add_lines(text):
    """Each non-empty line of `text` becomes a task in the first list
    (leading "- ", "* ", "[ ]" or "1." markers are dropped). Returns how
    many were added."""
    import re
    import todo_data
    added = 0
    for line in str(text or "").splitlines():
        line = re.sub(r"^\s*(?:[-*\u2022]|\[\s?\]|\d+[.)])\s*", "", line).strip()
        if line:
            todo_data.add(line)
            added += 1
    return added


class TodoPanel(_bridge.QmlPanelAdapter):
    """app_panels' To-do panel: the QML window behind the manager's panel
    protocol (qt_panel_bridge.QmlPanelAdapter). `initial_content` lines
    become tasks."""

    PANEL_NAME = "To-do"
    DEFAULT_W = 960
    DEFAULT_H = 660

    def __init__(self, master=None, on_minimize=None, on_close=None,
                 corner_index=0, initial_content=None, bounds=None, backend=None):
        self._given_backend = backend
        super().__init__(master, on_minimize, on_close, corner_index,
                         initial_content, bounds)

    def _create(self, host, geometry):
        return create_window(host=host, geometry=geometry,
                             initial_tasks=self._initial_content,
                             backend=self._given_backend)

    # -- conveniences for the manager / tests (any thread) --------------------
    @property
    def backend(self):
        return self._backend

    @property
    def window(self):
        return self._window

    def add_text(self, text):
        """Add each line of `text` as a task (the panel updates by itself)."""
        return add_lines(text)

    def show_view(self, name):
        _bridge.post(lambda: self._backend is not None and self._backend.setView(name))


__all__ = ["TodoPanel", "create_window", "add_lines"]
