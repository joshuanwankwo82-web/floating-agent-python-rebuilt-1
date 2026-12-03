"""The floating circle's visuals, in QML (qml/Circle.qml).

agent_overlay.CircleOverlay keeps its window, mouse handling and state
machine; it embeds a CircleView and tells it what to show through
CircleView.visual (a CircleVisual). Every animation and transition --
the spring between rest and active size, the press squeeze, colour
cross-fades, the listening waveform and ripples, the loading/working
spinner, the responding equalizer -- runs in QML, so nothing is painted
or ticked from Python any more.

Mouse events pass straight through the view to CircleOverlay.
"""
import os

from PySide6.QtCore import Property, QObject, Qt, QUrl, Signal

QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")


class CircleVisual(QObject):
    """What the circle should look like right now (bound by Circle.qml)."""

    changed = Signal()

    def __init__(self, base_diameter=19, active_scale=2.0, parent=None):
        super().__init__(parent)
        self._state = "idle"
        self._pressed = False
        self._error = False
        self._working = False
        self._base = float(base_diameter)
        self._active = float(active_scale)

    def update(self, **values):
        """Set any of state/pressed/error/working; one notify."""
        dirty = False
        for name, value in values.items():
            attr = "_" + name
            if getattr(self, attr) != value:
                setattr(self, attr, value)
                dirty = True
        if dirty:
            self.changed.emit()

    def _get(name):                                   # noqa: N805
        return lambda self: getattr(self, "_" + name)

    state = Property(str, _get("state"), notify=changed)
    pressed = Property(bool, _get("pressed"), notify=changed)
    error = Property(bool, _get("error"), notify=changed)
    working = Property(bool, _get("working"), notify=changed)
    baseDiameter = Property(float, _get("base"), constant=True)
    activeScale = Property(float, _get("active"), constant=True)
    del _get


def create_circle_view(parent, base_diameter=19, active_scale=2.0):
    """A transparent QQuickWidget showing Circle.qml, filling `parent`.

    Returns (view, visual), or raises if QtQuick can't load -- the caller
    then falls back to a plain painted circle."""
    try:
        import qt_panel_bridge
        qt_panel_bridge.prepare_qt_libraries()      # Windows DLL search fix
    except Exception:  # noqa: BLE001
        pass
    from PySide6.QtQuickWidgets import QQuickWidget

    view = QQuickWidget(parent)
    # owned by the view's engine, so it outlives the QML items bound to it
    visual = CircleVisual(base_diameter, active_scale, view.engine())
    view.setAttribute(Qt.WA_AlwaysStackOnTop)        # needed for transparency
    view.setAttribute(Qt.WA_TranslucentBackground)
    view.setAttribute(Qt.WA_TransparentForMouseEvents)   # CircleOverlay handles input
    view.setClearColor(Qt.transparent)
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)
    view.rootContext().setContextProperty("friday", visual)
    view.setSource(QUrl.fromLocalFile(os.path.join(QML_DIR, "Circle.qml")))
    if view.status() != QQuickWidget.Ready:
        errors = "; ".join(e.toString() for e in view.errors())
        view.deleteLater()
        raise RuntimeError(f"Circle.qml failed to load: {errors}")
    view.setGeometry(0, 0, parent.width(), parent.height())
    view.show()
    return view, visual
