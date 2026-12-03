"""Minimized-panel pills under Friday's circle, drawn in QML.

Replaces ide.py's old Tk ``MinimizedPill`` (a Toplevel + Canvas per pill).
The panels that minimize to a pill -- the IDE (its own Tk thread) and the
app panels (app_panels' Tk thread) -- keep the exact same API:

    pill = MinimizedPill(master, label=..., agent_host=..., circle_bottom=...,
                         on_restore=..., slot=0)
    pill.reposition(circle_bottom, slot=1)
    pill.set_status("working")           # normal/waiting/working/done/error
    pill.set_workspace_group(labels, on_restore, on_select, statuses)
    pill.destroy()

…but a MinimizedPill is now only a light, thread-safe handle. Every call
is posted to Qt's GUI thread, where one PillController keeps a model of
all pills and a single small QML window (qml/PillStack.qml) shows them,
as a transient child of the circle so it follows its stacking order. The
stack follows the circle directly in Qt (no
round trip through Tk while it's dragged): while you drag the circle the
stack window itself eases after it (a fast exponential chase, ~16 ms
ticks) -- the whole stack glides with its connectors attached. The
earlier design teleported the window and counter-offset each pill
instead, but the window is only ~100 px wide, so on a real horizontal
drag the trailing pills slid outside the window surface and were clipped
(pills vanished / got cut, then popped back). Inside the stack every
change still animates: pills drop in on a growing connector, slide when
the stack reflows, pulse while their panel is busy and fold back into
the circle when restored. Clicks are handed back to the pill owner's own thread
(``master.run_later(0, ...)`` for the QML IDE, ``master.after(0, ...)``
for the Tk app panels), so restore_from_pill() & co. run where they belong.

Nothing here imports Qt until install() runs, so `import ide` stays importable
without it. With no controller installed (a standalone IDE, tests) a pill
is a plain record: the calls still work, nothing is drawn.
"""
import itertools
import threading

LINE_LEN = 12          # gap between the circle (or the pill above) and a pill
PILL_W = 112
PILL_H = 26
STACK_GAP = 6
STACK_STEP = LINE_LEN + PILL_H + STACK_GAP
SCALE_F = 1.0          # display-responsive scale (see apply_display_metrics)


def apply_display_metrics(available_w=None, available_h=None):
    """Scale the pill kit to the display it sits on.

    On a small laptop screen a full-size pill (112x26) plus its connector
    sprawls deep into a maximized window's client area; scaled to the
    screen it hugs the corner instead. The scale is derived from the
    SMALLER of the screen's available width/height (already in
    device-independent pixels, so Windows display scaling is accounted
    for automatically): full size from ~1150 px min-dimension, down to a
    0.72 floor that stays legible (pill >= 80x18, font >= 9 px).

    Call once on the GUI thread BEFORE the QML engine loads -- install()
    does this automatically -- because QML reads the sizes as constant
    properties. Safe to call again with explicit numbers (tests);
    returns the scale actually applied.
    """
    global SCALE_F, LINE_LEN, PILL_W, PILL_H, STACK_GAP, STACK_STEP
    if available_w is None or available_h is None:
        try:
            from PySide6.QtGui import QGuiApplication
            area = QGuiApplication.primaryScreen().availableGeometry()
            available_w, available_h = area.width(), area.height()
        except Exception:  # noqa: BLE001 -- no screen yet: keep full size
            return SCALE_F
    small = min(int(available_w), int(available_h))
    s = max(0.72, min(1.0, small / 1150.0))
    SCALE_F = s
    LINE_LEN = max(8, round(12 * s))
    PILL_W = max(80, round(112 * s))
    PILL_H = max(18, round(26 * s))
    STACK_GAP = max(4, round(6 * s))
    STACK_STEP = LINE_LEN + PILL_H + STACK_GAP
    # keep the handle's class copies in sync (some owners read those)
    MinimizedPill.LINE_LEN = LINE_LEN
    MinimizedPill.PILL_W = PILL_W
    MinimizedPill.PILL_H = PILL_H
    MinimizedPill.STACK_GAP = STACK_GAP
    MinimizedPill.STACK_STEP = STACK_STEP
    return s
HOVER_SPEAK_DELAY_MS = 220   # don't speak on a quick pass-through

STATUSES = ("normal", "waiting", "working", "done", "error")
_STATUS_PRIORITY = {"normal": 0, "done": 1, "working": 2, "waiting": 3, "error": 4}
_DISPLAY_LABELS = {"Image Generation": "Image Gen", "Video Generation": "Video Gen"}

# Status colours come from the IDE's live theme dict (ide.C, updated in
# place on a theme switch) -- set_palette(C) is called by ide.py -- with
# its dark-theme values as the fallback.
_palette = {"border": "#2f2f35", "warn": "#d7a23c", "success": "#49b870",
            "term_err": "#f14c4c"}

_controller = None
_ids = itertools.count(1)


def set_palette(palette):
    """Use `palette` (e.g. ide.C) for the status colours from now on."""
    global _palette
    if palette:
        _palette = palette


def status_color(status):
    key = MinimizedPill._STATUS_COLORS.get(status, "border")
    return _palette.get(key) or "#6b6b75"


def controller():
    return _controller


def _post(fn):
    """Run fn on the Qt GUI thread (in order). False if no stack is shown."""
    if _controller is None:
        return False
    try:
        import qt_panel_bridge
        qt_panel_bridge.post(fn)
        return True
    except Exception:  # noqa: BLE001
        return False


def _on_gui_thread():
    try:
        from PySide6.QtCore import QCoreApplication, QThread
        app = QCoreApplication.instance()
        return app is not None and QThread.currentThread() is app.thread()
    except Exception:  # noqa: BLE001
        return False


def _later(ms, fn):
    """Call fn after ms -- a Qt timer on the GUI thread, else a thread timer."""
    if _controller is not None and _on_gui_thread():
        from PySide6.QtCore import QTimer
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(fn)
        timer.start(ms)
        return timer
    timer = threading.Timer(ms / 1000.0, fn)
    timer.daemon = True
    timer.start()
    return timer


def _cancel(timer):
    if timer is not None:
        try:
            (timer.stop if hasattr(timer, "stop") else timer.cancel)()
        except Exception:  # noqa: BLE001
            pass


def _dispatch(master, fn):
    """Run a pill's restore callback on its owner's thread: the QML IDE
    schedules with run_later(); the remaining Tk app panels with after()."""
    if fn is None:
        return
    schedule = getattr(master, "run_later", None) or getattr(master, "after", None)
    if schedule is not None:
        try:
            schedule(0, fn)
            return
        except Exception:  # noqa: BLE001  -- owner already gone: just call it
            pass
    fn()


class MinimizedPill:
    """Thread-safe handle for one pill (see the module docstring)."""

    LINE_LEN = LINE_LEN
    PILL_W = PILL_W
    PILL_H = PILL_H
    STACK_GAP = STACK_GAP
    STACK_STEP = STACK_STEP
    HOVER_SPEAK_DELAY_MS = HOVER_SPEAK_DELAY_MS
    # status -> palette key (kept for callers that look it up)
    _STATUS_COLORS = {"normal": "border", "waiting": "warn", "working": "warn",
                      "done": "success", "error": "term_err"}

    def __init__(self, master, label, agent_host=None, circle_bottom=None,
                 on_restore=None, slot=None):
        self.master = master
        self._label = str(label)
        self.display_label = _DISPLAY_LABELS.get(self._label, self._label)
        self._agent_host = agent_host
        self._on_restore = on_restore
        self.circle_bottom = circle_bottom
        self.slot = slot
        self.status = "normal"
        self.pill_id = f"pill-{next(_ids)}"
        self._watch_master()
        self._group_labels = []
        self._group_statuses = []
        self._group_restore = None
        self._group_select = None
        self._restoring = False
        self._alive = True
        self._hover_timer = None
        _post(lambda: _controller.add(self))

    def _watch_master(self):
        """Go away with the window that owns this pill: the QML IDE reports
        its close through on_closed(); a Tk app panel through <Destroy>."""
        master = self.master
        on_closed = getattr(master, "on_closed", None)
        if on_closed is not None:
            try:
                on_closed(lambda _app: self.destroy())
            except Exception:  # noqa: BLE001
                pass
            return
        bind = getattr(master, "bind", None)
        if bind is None:
            return

        def _gone(event):
            if getattr(event, "widget", None) is master:
                self.destroy()
        try:
            bind("<Destroy>", _gone, add="+")
        except Exception:  # noqa: BLE001
            pass

    # ---- the API the panels use -------------------------------------------
    @property
    def label(self):
        return self._label

    def outline_color(self):
        """The colour this pill's outline/dot shows for its status."""
        return status_color(self.status)

    def group_colors(self):
        dim = _palette.get("fg_dim") or "#9d9da7"
        return [dim if st in ("normal", None, "") else status_color(st)
                for st in self._group_statuses[:2]]

    def rect(self):
        """(x, y, width, height) of this pill's slot, in the coordinates the
        owner passed as circle_bottom: the top-left of the connector+pill,
        centred under the circle."""
        cb = self.circle_bottom or (0, 0)
        w, h = PILL_W + 6, LINE_LEN + PILL_H + 4
        return (int(cb[0] - w / 2), int(cb[1]), w, h)

    # widget-style names, for the Tk app panels (app_panels.py)
    def winfo_x(self):
        return self.rect()[0]

    def winfo_y(self):
        return self.rect()[1]

    def winfo_width(self):
        return self.rect()[2]

    def winfo_height(self):
        return self.rect()[3]

    def reposition(self, circle_bottom=None, slot=None):
        """Move to another slot of the stack (the stack itself follows the
        circle on its own; circle_bottom is kept for the record)."""
        if circle_bottom is not None:
            self.circle_bottom = tuple(circle_bottom)
        if slot is not None:
            self.slot = int(slot)
            _post(lambda s=self.slot: _controller.update(self.pill_id, slot=s))

    def set_status(self, status):
        if status not in self._STATUS_COLORS:
            return
        self.status = status
        tint = status_color(status)
        _post(lambda: _controller.update(self.pill_id, status=status, tint=tint))

    def set_workspace_group(self, labels, on_restore, on_select, statuses=None):
        """Turn this pill into the shared pill of the two-IDE workspace group:
        hovering it shows both workspaces, a click restores both."""
        new_labels = [str(x) for x in labels if str(x)]
        self._group_labels = new_labels
        self._group_statuses = list(statuses or [])
        self._group_restore = on_restore
        self._group_select = on_select
        if len(new_labels) > 1:
            self._label = " and ".join(new_labels)
            self.display_label = f"{len(new_labels)} IDE"
            self.status = max(self._group_statuses or ["normal"],
                              key=lambda value: _STATUS_PRIORITY.get(value, 0))
        elif new_labels:
            self._label = self.display_label = new_labels[0]
        snapshot = dict(label=self.display_label, status=self.status,
                        tint=status_color(self.status),
                        group_labels=list(new_labels[:2]),
                        group_statuses=list(self._group_statuses[:2]),
                        group_colors=self.group_colors())
        _post(lambda: _controller.update(self.pill_id, **snapshot))

    def destroy(self):
        if not self._alive:
            return
        self._alive = False
        _cancel(self._hover_timer)
        self._hover_timer = None
        _post(lambda: _controller.close(self.pill_id))

    def is_alive(self):
        return self._alive

    winfo_exists = is_alive          # widget-style name (Tk app panels)

    # ---- interaction (from the QML stack on the GUI thread, or tests) ------
    def _on_hover_enter(self, _event=None):
        _cancel(self._hover_timer)
        self._hover_timer = _later(self.HOVER_SPEAK_DELAY_MS, self._announce)

    def _on_hover_leave(self, _event=None):
        _cancel(self._hover_timer)
        self._hover_timer = None

    def _announce(self):
        self._hover_timer = None
        if self._alive and self._agent_host is not None:
            try:
                self._agent_host.speak_label(self._label)
            except Exception:  # noqa: BLE001
                pass

    def _on_click(self, _event=None):
        # one restore per pill, however many clicks arrive before it's gone
        if self._restoring or not self._alive:
            return "break"
        self._restoring = True
        self._on_hover_leave()
        _post(lambda: _controller.close_peek())
        _dispatch(self.master, self._group_restore or self._on_restore)
        return "break"

    def _select_workspace(self, index):
        if self._restoring or not self._alive:
            return "break"
        self._restoring = True
        self._on_hover_leave()
        _post(lambda: _controller.close_peek())
        if self._group_select is not None:
            _dispatch(self.master, lambda: self._group_select(index))
        else:
            _dispatch(self.master, self._on_restore)
        return "break"


# ---------------------------------------------------------------------------
# Qt side (GUI thread only)
# ---------------------------------------------------------------------------
def install(circle_widget):
    """Create the pill stack for `circle_widget` (call on the GUI thread,
    once the Qt app exists). Returns the controller; safe to call twice.
    Raises if QtQuick can't load (pills are then simply not drawn)."""
    global _controller
    if _controller is not None:
        _controller.set_circle(circle_widget)
        return _controller
    # scale the pill kit to this display BEFORE the QML engine loads --
    # the sizes cross into QML as constant properties (see
    # apply_display_metrics)
    apply_display_metrics()
    ctrl = _make_controller(circle_widget)
    _controller = ctrl
    # tear the stack down before Python starts freeing things at exit, so
    # the QML window never outlives the controller it reads from
    try:
        from PySide6.QtCore import QCoreApplication
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(uninstall)
    except Exception:  # noqa: BLE001
        pass
    import atexit
    atexit.register(uninstall)
    return ctrl


def apply_theme(name=None):
    """Restyle the pills to Friday's theme (grey/black/white): the pill
    body/text colours and every status tint. Any thread."""
    def apply():
        if _controller is not None:
            _controller.apply_theme(name)
    return _post(apply)


def _pill_theme(name=None):
    try:
        import friday_theme
        return friday_theme.pill_colors(name)
    except Exception:  # noqa: BLE001
        return {"fill": "#1c1c21", "fill_hover": "#2a2a30", "text": "#e6e6ea",
                "chevron": "#9d9da7", "chevron_hover": "#6ea8fe",
                "line": "#ffffff", "line_alpha": 0.28, "shadow_alpha": 0.45,
                "edge": "#3a3a42", "idle_dot": "#6b6b75", "sheen_alpha": 0.035}


def uninstall():
    global _controller
    ctrl, _controller = _controller, None
    if ctrl is not None:
        ctrl.shutdown()


def _make_controller(circle_widget):
    import os

    from PySide6.QtCore import (QAbstractListModel, QByteArray, QEvent, QModelIndex,
                                QObject, Property, QPoint, Qt, QTimer, QUrl, Signal, Slot)
    from PySide6.QtQml import QQmlComponent, QQmlEngine

    try:
        import qt_panel_bridge
        qt_panel_bridge.prepare_qt_libraries()
        qt_panel_bridge.get_dispatcher("Friday's pills")
    except Exception:  # noqa: BLE001
        pass

    roles = ("pillId", "label", "status", "tint", "slot", "closing", "groupCount")

    class PillModel(QAbstractListModel):
        def __init__(self):
            super().__init__()
            self.rows = []

        def rowCount(self, parent=QModelIndex()):
            return 0 if parent.isValid() else len(self.rows)

        def roleNames(self):
            return {Qt.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(roles)}

        def data(self, index, role=Qt.DisplayRole):
            if not index.isValid() or not 0 <= index.row() < len(self.rows):
                return None
            name = roles[role - Qt.UserRole] if Qt.UserRole <= role < Qt.UserRole + len(roles) else None
            row = self.rows[index.row()]
            if name == "groupCount":
                return len(row["group_labels"])
            return row.get(name)

        def find(self, pill_id):
            for i, row in enumerate(self.rows):
                if row["pillId"] == pill_id:
                    return i
            return -1

    class PillController(QObject):
        slotCountChanged = Signal()
        peekClosed = Signal()
        groupChanged = Signal(str)
        onRightChanged = Signal()
        lineOffsetChanged = Signal()

        def __init__(self, circle):
            self._on_right = True       # the circle starts top-right
            self._line_offset = 0       # circle centre - stack centre (px)
            self._target_pos = None     # where the eased chase is heading
            super().__init__()
            # the drag chase: the WINDOW eases toward the circle (16 ms
            # ticks) -- see follow()'s animate branch and _smooth_step
            self._smooth = QTimer(self)
            self._smooth.setInterval(16)
            self._smooth.timeout.connect(self._smooth_step)
            self._model = PillModel()
            self._handles = {}
            self._circle = None
            self._transient_parent = None
            self.window = None
            self._engine = QQmlEngine()
            self._engine.rootContext().setContextProperty("pills", self)
            self._engine.rootContext().setContextProperty("pillTheme", _pill_theme())
            component = QQmlComponent(self._engine)
            component.loadUrl(QUrl.fromLocalFile(os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "qml", "PillStack.qml")))
            if component.isError():
                raise RuntimeError("PillStack.qml failed to load: " + "; ".join(
                    e.toString() for e in component.errors()))
            self.window = component.create()
            if self.window is None:
                raise RuntimeError("PillStack.qml failed to create its window")
            self._component = component
            self.set_circle(circle)

        # -- geometry ---------------------------------------------------------
        def set_circle(self, circle):
            if self._circle is circle:
                return
            if self._circle is not None:
                try:
                    self._circle.removeEventFilter(self)
                    self._circle.destroyed.disconnect(self._circle_gone)
                except (RuntimeError, TypeError):
                    pass
            self._circle = circle
            if circle is not None:
                circle.installEventFilter(self)
                circle.destroyed.connect(self._circle_gone)
            self._sync_transient_parent()
            self.follow()

        @Slot()
        def _circle_gone(self, *_):
            self._circle = None
            self.follow()

        def _sync_transient_parent(self):
            circle = self._circle
            parent = None
            if circle is not None:
                handle = getattr(circle, "windowHandle", None)
                if callable(handle):
                    parent = handle()
                    if parent is None:
                        win_id = getattr(circle, "winId", None)
                        if callable(win_id):
                            win_id()
                            parent = handle()
            if parent is not self._transient_parent:
                self.window.setTransientParent(parent)
                self._transient_parent = parent

        def eventFilter(self, obj, event):
            if obj is self._circle and event.type() in (
                    QEvent.Move, QEvent.Resize, QEvent.Show, QEvent.Hide):
                dragged = (event.type() == QEvent.Move
                           and bool(getattr(obj, "_dragged", False)))
                self.follow(animate=dragged)
            return False

        def follow(self, animate=False):
            """Pin the stack's top centre to the circle's bottom centre.

            While the circle is dragged (`animate=True`) the window eases
            after it via _smooth_step; every other caller snaps straight
            there (first placement, show/hide, restore, the release snap
            -- the circle animates that itself and the stack tracks each
            small step exactly)."""
            if self.window is None:
                return
            self._sync_transient_parent()
            if self._circle is None:
                self._stop_smoothing()
                self._sync_visible()
                return
            try:
                g = self._circle.frameGeometry()
            except RuntimeError:          # the circle widget was deleted
                self._circle = None
                self._stop_smoothing()
                self._sync_visible()
                return
            center = int(g.x() + g.width() / 2)
            x = int(center - self.window.width() / 2)
            y = int(g.y() + g.height())
            # keep the pills on the screen: near an edge the stack slides in
            # and the first connector still drops from the circle's centre
            try:
                from PySide6.QtGui import QGuiApplication
                screen = (QGuiApplication.screenAt(QPoint(center, y))
                          or self._circle.screen() or QGuiApplication.primaryScreen())
                area = screen.availableGeometry()
                margin = 2
                if x + self.window.width() > area.right() + 1 - margin:
                    x = area.right() + 1 - margin - self.window.width()
                if x < area.left() + margin:
                    x = area.left() + margin
            except Exception:  # noqa: BLE001
                pass
            self._set_line_offset(center - (x + self.window.width() // 2))
            target = QPoint(x, y)
            if animate and self.window.isVisible():
                # ease the whole stack toward the circle; pills are NOT
                # counter-offset (they would clip at the small window's
                # bounds on any real horizontal drag)
                self._set_target(target)
            else:
                self._stop_smoothing()
                self.window.setPosition(target)
            # the restore chevron (and the two-IDE peek) face the middle
            # of the screen: left while the circle is on the right half
            from .side import widget_on_right
            self._set_on_right(widget_on_right(self._circle))
            self._sync_visible()

        def _set_target(self, target):
            self._target_pos = target
            if not self._smooth.isActive():
                self._smooth.start()

        def _stop_smoothing(self):
            self._target_pos = None
            self._smooth.stop()

        def _smooth_step(self):
            """One chase tick: move ~28% of the remaining distance (a
            fast start, a gentle settle, ~180 ms overall), snap exactly
            once close enough."""
            if self.window is None or self._target_pos is None:
                self._stop_smoothing()
                return
            current = self.window.position()
            dx = self._target_pos.x() - current.x()
            dy = self._target_pos.y() - current.y()
            if abs(dx) <= 1 and abs(dy) <= 1:
                self.window.setPosition(self._target_pos)
                self._stop_smoothing()
                return

            def step(d):
                if d == 0:
                    return 0
                s = d * 0.28
                if abs(s) < 1:
                    return 1 if d > 0 else -1
                return int(round(s))

            self.window.setPosition(QPoint(current.x() + step(dx),
                                           current.y() + step(dy)))

        def _set_line_offset(self, value):
            value = int(value)
            if value != self._line_offset:
                self._line_offset = value
                self.lineOffsetChanged.emit()

        def _set_on_right(self, value):
            value = bool(value)
            if value != self._on_right:
                self._on_right = value
                self.onRightChanged.emit()

        def _sync_visible(self):
            if self.window is None:
                return
            try:
                circle_shown = self._circle is not None and self._circle.isVisible()
            except RuntimeError:
                circle_shown = False
            want = bool(self._model.rows) and circle_shown
            if want and not self.window.isVisible():
                self.window.show()
            elif not want and self.window.isVisible():
                self.window.hide()

        # -- model edits (from MinimizedPill handles) -------------------------
        def add(self, handle):
            if handle.pill_id in self._handles or not handle._alive:
                return
            self._handles[handle.pill_id] = handle
            slot = handle.slot if handle.slot is not None else self._free_slot()
            row = dict(pillId=handle.pill_id, label=handle.display_label,
                       status=handle.status, tint=handle.outline_color(),
                       slot=int(slot), closing=False,
                       group_labels=list(handle._group_labels[:2]),
                       group_statuses=list(handle._group_statuses[:2]),
                       group_colors=handle.group_colors())
            n = len(self._model.rows)
            self._model.beginInsertRows(QModelIndex(), n, n)
            self._model.rows.append(row)
            self._model.endInsertRows()
            self.slotCountChanged.emit()
            self.follow()

        def _free_slot(self):
            used = {r["slot"] for r in self._model.rows if not r["closing"]}
            slot = 0
            while slot in used:
                slot += 1
            return slot

        def update(self, pill_id, **values):
            i = self._model.find(pill_id)
            if i < 0:
                return
            row = self._model.rows[i]
            row.update(values)
            index = self._model.index(i)
            self._model.dataChanged.emit(index, index)
            if "slot" in values:
                self.slotCountChanged.emit()
            if "group_labels" in values or "group_statuses" in values:
                self.groupChanged.emit(pill_id)

        def close(self, pill_id):
            """Fold the pill away; QML calls removed() when it's done (with a
            timer as a safety net in case QML never does)."""
            i = self._model.find(pill_id)
            if i < 0:
                return
            if self._model.rows[i]["closing"]:
                return
            self.update(pill_id, closing=True)
            self.slotCountChanged.emit()
            QTimer.singleShot(900, lambda: self.removed(pill_id))

        @Slot(str)
        def removed(self, pill_id):
            i = self._model.find(pill_id)
            if i < 0:
                return
            self._model.beginRemoveRows(QModelIndex(), i, i)
            del self._model.rows[i]
            self._model.endRemoveRows()
            self._handles.pop(pill_id, None)
            self.slotCountChanged.emit()
            self._sync_visible()

        def close_peek(self):
            self.peekClosed.emit()

        def apply_theme(self, name=None):
            """New body colours + re-read every status tint (ide.C has
            already switched in place)."""
            self._engine.rootContext().setContextProperty("pillTheme", _pill_theme(name))
            for handle in list(self._handles.values()):
                self.update(handle.pill_id, tint=handle.outline_color(),
                            group_colors=handle.group_colors())
                self.groupChanged.emit(handle.pill_id)

        def shutdown(self):
            if self._circle is not None:
                try:
                    self._circle.removeEventFilter(self)
                except Exception:  # noqa: BLE001
                    pass
                self._circle = None
            self._stop_smoothing()
            window, self.window = self.window, None
            if window is not None:
                try:
                    window.hide()
                    # the window first, then its engine -- never the
                    # controller while QML can still read `pills`
                    window.deleteLater()
                    from PySide6.QtCore import QCoreApplication, QEvent
                    QCoreApplication.sendPostedEvents(window, QEvent.DeferredDelete)
                except RuntimeError:
                    pass
            self._handles.clear()

        # -- from QML ---------------------------------------------------------
        @Slot(str, bool)
        def hover(self, pill_id, inside):
            handle = self._handles.get(pill_id)
            if handle is not None:
                (handle._on_hover_enter if inside else handle._on_hover_leave)()

        @Slot(str)
        def activate(self, pill_id):
            handle = self._handles.get(pill_id)
            if handle is not None:
                handle._on_click()

        @Slot(str, int)
        def select(self, pill_id, index):
            handle = self._handles.get(pill_id)
            if handle is not None:
                handle._select_workspace(index)

        @Slot(str, result="QVariantList")
        def groupLabels(self, pill_id):
            i = self._model.find(pill_id)
            return list(self._model.rows[i]["group_labels"]) if i >= 0 else []

        @Slot(str, result="QVariantList")
        def groupColors(self, pill_id):
            i = self._model.find(pill_id)
            return list(self._model.rows[i]["group_colors"]) if i >= 0 else []

        # -- what QML reads ---------------------------------------------------
        def _slot_count(self):
            live = [r["slot"] for r in self._model.rows if not r["closing"]]
            return (max(live) + 1) if live else 0

        def _get_model(self):
            return self._model

        slotCount = Property(int, _slot_count, notify=slotCountChanged)
        onRight = Property(bool, lambda self: self._on_right, notify=onRightChanged)
        lineOffset = Property(int, lambda self: self._line_offset, notify=lineOffsetChanged)
        model = Property(QObject, _get_model, constant=True)
        lineLen = Property(int, lambda self: LINE_LEN, constant=True)
        pillW = Property(int, lambda self: PILL_W, constant=True)
        pillH = Property(int, lambda self: PILL_H, constant=True)
        step = Property(int, lambda self: STACK_STEP, constant=True)
        scaleF = Property(float, lambda self: SCALE_F, constant=True)

        # -- for tests --------------------------------------------------------
        def rows(self):
            return [dict(r) for r in self._model.rows]

    return PillController(circle_widget)
