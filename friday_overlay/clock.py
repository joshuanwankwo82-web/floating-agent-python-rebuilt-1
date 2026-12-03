"""Friday's panel clock: a small transient child just above the active panel.

It is shown while at least one of Friday's panels (the IDE, Chat,
Settings, Browser, To-do, ...) is on screen and goes away the moment
every panel is closed or minimized: it fades out together with them,
using the same fade-and-scale animation as the panels (qml/PanelClock.qml).
Its native transient-parent relationship makes it follow the active
panel's stacking order instead of floating above unrelated windows.
Friday swapping one panel for another doesn't make it blink
(agent_tools.panels_on_screen knows a panel is arriving).

It follows Friday's theme (grey / black / white, friday_theme.clock_colors)
live. Right-clicking it opens its calendar menu (qml/ClockMenu.qml): a
month calendar with date logs and reminders, alarms, a stopwatch, and the
12/24-hour switch (the clock shows AM/PM in 12-hour mode). Alarms and
reminders ring even while the clock is hidden (qml/ClockAlert.qml, a beep,
and Friday says it out loud through `speaker`). Data: clock_data.py.

Every panel is placed at the same "active panel" rectangle
(ide core.compute_agent_controlled_bounds), so the clock sits centred in
the gap above that rectangle's top edge.

Nothing here imports Qt until install() runs.
"""
import datetime
import os
import sys
import time

from friday_overlay import clock_data


def _spoken_address():
    """What Friday calls the user in spoken alerts: their display name
    from the Profile page when set, otherwise a plain greeting-less
    form. Best-effort and never raises -- an unreadable profile must
    not stop an alarm from ringing."""
    try:
        import user_profile
        return user_profile.display_name()
    except Exception:  # noqa: BLE001
        return ""

POLL_MS = 50           # panel visibility check: the clock reacts at once
TICK_MS = 1000         # alarm / reminder check
USE_24H = False        # default format until the user picks one in the menu
MARGIN = 6             # transparent window margin for the drop shadow
MIN_H, MAX_H = 34, 46  # clock height range, logical px
GAP = 6                # space between the clock and the panel's top edge
BEEP_EVERY_MS = 1500   # alert beep interval ...
BEEP_FOR_S = 60        # ... for at most this long

_controller = None


def _panels_on_screen():
    try:
        import agent_tools
        return agent_tools.panels_on_screen()
    except Exception:  # noqa: BLE001
        return False


def _active_panel_window():
    try:
        import agent_tools
    except ImportError:
        return None
    return agent_tools.active_panel_window()


def _panel_bounds_physical(sw, sh):
    """The shared active-panel rectangle, physical px (same formula the
    panels themselves use)."""
    try:
        import agent_tools
        return agent_tools._ide_module.compute_agent_controlled_bounds(sw, sh)
    except Exception:  # noqa: BLE001
        return (int(sw * 0.034), int(sh * 0.074), int(sw * 0.897), int(sh * 0.894))


def _screen_geometry():
    from PySide6.QtGui import QGuiApplication
    screen = QGuiApplication.primaryScreen()
    return (screen.geometry(), screen.devicePixelRatio() or 1.0) if screen else (None, 1.0)


def clock_placement():
    """(center_x, top, body_height) in Qt logical px for the clock above
    the active-panel rectangle on the primary screen. GUI thread only.

    Computed from Qt's own screen data -- deliberately not through
    agent_tools._ide_reference_bounds(), which asks the Tk panel host for
    the screen size and would block the GUI thread on another thread."""
    g, r = _screen_geometry()
    if g is None:
        return (400, 8, MIN_H)
    px, py, pw, _ph = _panel_bounds_physical(round(g.width() * r), round(g.height() * r))
    left, top, width = g.x() + px / r, g.y() + py / r, pw / r
    gap_above = top - g.y()
    body_h = int(max(MIN_H, min(MAX_H, gap_above - 2 * GAP - 2 * MARGIN)))
    clock_top = int(max(g.y() + MARGIN, top - GAP - body_h))
    return (int(round(left + width / 2)), clock_top, body_h)


def _theme_colors(name=None):
    try:
        import friday_theme
        return friday_theme.clock_colors(name)
    except Exception:  # noqa: BLE001
        return dict(_FALLBACK_THEME)


_FALLBACK_THEME = {
    "name": "grey", "frameTop": "#303035", "frameMid": "#1f1f23", "frameBottom": "#141417",
    "frameBorder": "#0b0b0d", "frameHighlight": 0.10, "cardTop": "#f2f1ee",
    "cardMid": "#e9e8e4", "cardBottom": "#d6d5d0", "cardBorder": "#0d0d0f",
    "cardShade": 0.10, "digits": "#151517", "ampm": "#56565d", "label": "#d9d8d4",
    "day": "#f0efec", "accent": "#c7c3bc", "accentFg": "#151517", "shadow": 0.075,
    "editor": "#151517", "panel": "#1b1b1e", "input": "#1e1e21", "border": "#35353b",
    "border_soft": "#29292e", "fg": "#e7e6e3", "fg_bright": "#f0efec",
    "fg_dim": "#b2b1b8", "fg_faint": "#909098", "hover": "#303035",
    "danger": "#d39b9e", "success": "#a9bda6", "warn": "#c4b598",
}


def install(speaker=None, store=None):
    """Create the panel clock (GUI thread, once the Qt app exists).
    `speaker(text)` says alarm/reminder text out loud (optional). Returns
    the controller; safe to call twice. Raises if QtQuick can't load (the
    clock is then simply not shown)."""
    global _controller
    if _controller is not None:
        if speaker is not None:
            _controller.speaker = speaker
        return _controller
    ctrl = _make_controller(speaker=speaker, store=store)
    _controller = ctrl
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


def uninstall():
    global _controller
    ctrl, _controller = _controller, None
    if ctrl is not None:
        ctrl.shutdown()


_graveyard = []   # controllers kept alive until their engine is gone


def _make_controller(visible_panels=None, placement=None, speaker=None, store=None,
                     now=None, parent_window=None):
    """`visible_panels()` -> truthy while a panel is on screen; `now()` ->
    datetime (tests); `store` -> (get, set) for clock_data."""
    from PySide6.QtCore import (QObject, Property, QTimer, QUrl, Signal, Slot)
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtQuick import QQuickWindow  # noqa: F401  (typed windows)

    class PanelClock(QObject):
        shownChanged = Signal()
        placeChanged = Signal()
        themeChanged = Signal()
        formatChanged = Signal()
        dataChanged = Signal()
        stopwatchChanged = Signal()
        alertChanged = Signal()
        menuRequested = Signal()
        _themeRequest = Signal(str)        # any thread -> GUI thread

        def __init__(self):
            super().__init__()
            self._visible_panels = visible_panels or _panels_on_screen
            self._placement = placement or clock_placement
            self._parent_window = parent_window or _active_panel_window
            self._now = now or datetime.datetime.now
            self.speaker = speaker
            self.data = clock_data.ClockData(store, use24h_default=USE_24H)
            self._shown = False
            self._place = self._placement()
            self._transient_parent = None
            self._theme = _theme_colors()
            self._revision = 0
            # stopwatch
            self._sw_running = False
            self._sw_started = 0.0
            self._sw_accum = 0.0
            self._sw_laps = []
            # alerts
            self._alert = None
            self._alert_queue = []
            self._beep_until = 0.0

            self._themeRequest.connect(self.apply_theme)
            try:
                import friday_theme
                friday_theme.add_listener(self._on_theme)
            except Exception:  # noqa: BLE001
                pass
            try:
                import todo_data
                todo_data.add_listener(self._on_todo_change)
            except Exception:  # noqa: BLE001
                pass

            self._engine = QQmlEngine()
            self._engine.rootContext().setContextProperty("clock", self)
            component = QQmlComponent(self._engine)
            component.loadUrl(QUrl.fromLocalFile(os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "qml", "PanelClock.qml")))
            self.window = component.create()
            if self.window is None:
                raise RuntimeError("PanelClock.qml failed to load: " + "; ".join(
                    e.toString() for e in component.errors()))
            self._component = component

            self._poll = QTimer(self)
            self._poll.setInterval(POLL_MS)
            self._poll.timeout.connect(self.refresh)
            self._poll.start()
            self._tick = QTimer(self)
            self._tick.setInterval(TICK_MS)
            self._tick.timeout.connect(self.check_due)
            self._tick.start()
            self._beeper = QTimer(self)
            self._beeper.setInterval(BEEP_EVERY_MS)
            self._beeper.timeout.connect(self._beep)
            self.refresh()

        # ==== the clock ===================================================
        @Property(bool, notify=shownChanged)
        def shown(self):
            return self._shown

        @Property(int, constant=True)
        def margin(self):
            return MARGIN

        @Property(int, notify=placeChanged)
        def centerX(self):
            return self._place[0]

        @Property(int, notify=placeChanged)
        def top(self):
            return self._place[1]

        @Property(int, notify=placeChanged)
        def bodyHeight(self):
            return self._place[2]

        @Property("QVariantMap", notify=themeChanged)
        def theme(self):
            return self._theme

        @Property(bool, notify=formatChanged)
        def use24h(self):
            return self.data.use24h

        def refresh(self):
            """Shown while a panel is on screen; hidden the moment none is."""
            on = bool(self._visible_panels())
            if on:
                parent = self._parent_window()
                if parent is not None and parent is not self._transient_parent:
                    self.window.setTransientParent(parent)
                    self._transient_parent = parent
                place = self._placement()
                if place != self._place:          # screen / DPI changed
                    self._place = place
                    self.placeChanged.emit()
            elif self._transient_parent is not None:
                self.window.setTransientParent(None)
                self._transient_parent = None
            if on != self._shown:
                self._shown = on
                self.shownChanged.emit()

        # ==== theme =======================================================
        def _on_theme(self, name, _source=None):
            self._themeRequest.emit(str(name))     # queued onto the GUI thread

        @Slot(str)
        def apply_theme(self, name=""):
            self._theme = _theme_colors(name or None)
            self.themeChanged.emit()

        # ==== format ======================================================
        @Slot(bool)
        def setUse24h(self, on):
            if bool(on) != self.data.use24h:
                self.data.set_use24h(on)
                self.formatChanged.emit()

        @Slot(int, int, result=str)
        def fmtTime(self, hour, minute):
            return clock_data.fmt_hm(hour, minute, self.data.use24h)

        # ==== menu helpers ================================================
        @Slot(int, int, result="QVariantList")
        def menuPos(self, w, h):
            """Top-left for the calendar menu: under the clock, on screen."""
            g, _r = _screen_geometry()
            cx, top, body_h = self._place
            x, y = cx - w // 2, top + body_h + 8
            if g is not None:
                x = max(g.x() + 8, min(x, g.x() + g.width() - w - 8))
                y = max(g.y() + 8, min(y, g.y() + g.height() - h - 8))
            return [int(x), int(y)]

        @Slot(int, int, result="QVariantList")
        def alertPos(self, w, h):
            g, _r = _screen_geometry()
            cx, top, body_h = self._place
            if g is not None and not self._shown:
                return [int(g.x() + (g.width() - w) / 2), int(g.y() + 24)]
            return [int(cx - w / 2), int(top + body_h + 10)]

        @Slot()
        def openMenu(self):
            self.menuRequested.emit()

        # ==== date logs ===================================================
        @Property(int, notify=dataChanged)
        def revision(self):
            return self._revision

        def _changed(self):
            self._revision += 1
            self.dataChanged.emit()

        @Slot(str, result="QVariantList")
        def logsFor(self, date):
            """Everything on one day: clock logs AND the to-do tasks due
            that day (task rows carry task=True, done=status)."""
            out = []
            for e in self.data.logs_for(date):
                minutes, when = None, ""
                if e.get("time"):
                    h, m = (int(x) for x in e["time"].split(":"))
                    minutes = h * 60 + m
                    when = clock_data.fmt_hm(h, m, self.data.use24h)
                out.append({"id": e["id"], "text": e["text"], "time": when,
                            "reminder": bool(e.get("time")), "task": False,
                            "done": False, "_min": minutes})
            out.extend(self._todo_rows(date))
            out.sort(key=lambda r: (r["_min"] is None, r["_min"] or 0, r["task"]))
            for r in out:
                r.pop("_min")
            return out

        def _todo_rows(self, date_iso):
            """The to-do tasks due on one day, shaped like log rows."""
            rows = []
            try:
                import todo_data as td
                tasks = td.all_tasks()
            except Exception:  # noqa: BLE001 -- no store: the calendar is logs-only
                return rows
            for t in tasks:
                if str(t.get("due_date") or "") != str(date_iso):
                    continue
                minutes, when = None, ""
                raw = str(t.get("due_time") or "")
                if raw:
                    try:
                        h, m = (int(x) for x in raw.split(":")[:2])
                        minutes = h * 60 + m
                        when = clock_data.fmt_hm(h, m, self.data.use24h)
                    except Exception:  # noqa: BLE001
                        when = raw[:12]
                rows.append({"id": f"todo-{t.get('id')}",
                             "text": str(t.get("text") or ""), "time": when,
                             "reminder": False, "task": True,
                             "done": t.get("status") == "done",
                             "_min": minutes})
            return rows

        @Slot(int, int, result="QVariantList")
        def logDays(self, year, month):
            """Days to dot in the month grid: logged days + to-do due days."""
            days = set(self.data.log_days(year, month))
            try:
                import todo_data as td
                prefix = f"{int(year):04d}-{int(month):02d}-"
                days |= {int(str(t["due_date"])[8:10]) for t in td.all_tasks()
                         if str(t.get("due_date") or "").startswith(prefix)}
            except Exception:  # noqa: BLE001
                pass
            return sorted(days)

        def _on_todo_change(self):
            """The to-do list changed elsewhere (panel, script): re-read."""
            self._changed()

        @Slot(str, str, str, str, result=str)
        def addLog(self, date, time_text, meridiem, text):
            """'' on success, else a short reason to show."""
            try:
                hm = None
                if str(time_text or "").strip():
                    hm = clock_data.parse_hm(time_text, meridiem, self.data.use24h)
                self.data.add_log(date, text, hm)
            except ValueError as exc:
                return str(exc)
            self._changed()
            return ""

        @Slot(str)
        def removeLog(self, log_id):
            if self.data.remove_log(log_id):
                self._changed()

        # ==== alarms ======================================================
        @Property("QVariantList", notify=dataChanged)
        def alarms(self):
            return [{"id": a["id"], "time": clock_data.fmt_hm(a["hour"], a["minute"],
                                                               self.data.use24h),
                     "label": a.get("label", ""), "daily": a.get("repeat") == "daily",
                     "enabled": bool(a.get("enabled"))} for a in self.data.alarms]

        @Property(bool, notify=dataChanged)
        def hasAlarm(self):
            return any(a.get("enabled") for a in self.data.alarms)

        @Slot(int, int, str, bool, result=str)
        def addAlarm(self, hour, minute, label, daily):
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                return "Pick a valid time"
            self.data.add_alarm(hour, minute, label, "daily" if daily else "once")
            self._changed()
            return ""

        @Slot(str)
        def removeAlarm(self, alarm_id):
            if self.data.remove_alarm(alarm_id):
                self._changed()

        @Slot(str, bool)
        def setAlarmEnabled(self, alarm_id, on):
            self.data.set_alarm_enabled(alarm_id, on)
            self._changed()

        # ==== ringing =====================================================
        def check_due(self):
            now = self._now()
            events = self.data.due(now)
            if events:
                self._changed()
            for ev in events + self._task_reminders(now):
                self._ring(ev)

        def _task_reminders(self, now):
            """To-do tasks whose due time is now (todo_data reads the store
            only when the minute changes, so this is cheap every second)."""
            try:
                import todo_data
                return todo_data.due_reminders(now)
            except Exception:  # noqa: BLE001 -- the clock must keep ticking
                return []

        def _ring(self, ev):
            if self._alert is not None:
                self._alert_queue.append(ev)
                return
            self._alert = ev
            self._beep_until = time.time() + BEEP_FOR_S
            self._beep()
            self._beeper.start()
            self.alertChanged.emit()
            say = None
            lead = _spoken_address()      # "Name, " or "" -- never "Sir, "
            lead = f"{lead}, " if lead else ""
            when = clock_data.fmt_hm(ev["hour"], ev["minute"], self.data.use24h)
            if ev["kind"] == "alarm":
                say = f"{lead}it's {when}. {ev['title']}." if ev["title"] != "Alarm" \
                    else f"{lead}it's {when}. Your alarm."
            elif ev["kind"] == "task":
                say = f"{lead}it's {when}. Time for your to-do: {ev['title']}."
            else:
                say = f"{lead}a reminder for {when}: {ev['title']}."
            if callable(self.speaker):
                try:
                    self.speaker(say)
                except Exception:  # noqa: BLE001
                    pass

        def _beep(self):
            if self._alert is None or time.time() > self._beep_until:
                self._beeper.stop()
                return
            try:
                from PySide6.QtWidgets import QApplication
                QApplication.beep()
            except Exception:  # noqa: BLE001
                pass

        @Property(bool, notify=alertChanged)
        def alertActive(self):
            return self._alert is not None

        @Property(str, notify=alertChanged)
        def alertKind(self):
            return (self._alert or {}).get("kind", "")

        @Property(str, notify=alertChanged)
        def alertTitle(self):
            return (self._alert or {}).get("title", "")

        @Property(str, notify=alertChanged)
        def alertTime(self):
            ev = self._alert or {}
            if not ev:
                return ""
            return clock_data.fmt_hm(ev["hour"], ev["minute"], self.data.use24h)

        def _next_alert(self):
            self._alert = None
            self._beeper.stop()
            self.alertChanged.emit()
            if self._alert_queue:
                self._ring(self._alert_queue.pop(0))

        @Slot()
        def dismissAlert(self):
            if self._alert is not None:
                self._next_alert()

        @Slot()
        def completeAlert(self):
            """A ringing To-do reminder's Done button: tick the task off."""
            ev = self._alert
            if ev is None:
                return
            if ev.get("kind") == "task" and isinstance(ev.get("id"), int):
                try:
                    import todo_data
                    todo_data.set_done(ev["id"], True)
                except Exception:  # noqa: BLE001
                    pass
            self._next_alert()

        @Slot()
        def snoozeAlert(self):
            if self._alert is not None:
                self.data.snooze(self._alert, now=self._now())
                self._next_alert()

        # ==== stopwatch ===================================================
        @Property(bool, notify=stopwatchChanged)
        def swRunning(self):
            return self._sw_running

        @Property("QVariantList", notify=stopwatchChanged)
        def swLaps(self):
            return list(self._sw_laps)

        @Slot(result=float)
        def swElapsedMs(self):
            run = (time.monotonic() - self._sw_started) if self._sw_running else 0.0
            return (self._sw_accum + run) * 1000.0

        @Slot()
        def swToggle(self):
            if self._sw_running:
                self._sw_accum += time.monotonic() - self._sw_started
                self._sw_running = False
            else:
                self._sw_started = time.monotonic()
                self._sw_running = True
            self.stopwatchChanged.emit()

        @Slot()
        def swLap(self):
            total = self.swElapsedMs()
            if total <= 0:
                return
            prev = self._sw_laps[0]["total"] if self._sw_laps else 0.0
            self._sw_laps.insert(0, {"n": len(self._sw_laps) + 1, "total": total,
                                     "split": total - prev})
            self.stopwatchChanged.emit()

        @Slot()
        def swReset(self):
            self._sw_running = False
            self._sw_accum = 0.0
            self._sw_laps = []
            self.stopwatchChanged.emit()

        # ==== teardown ====================================================
        def shutdown(self):
            for t in (self._poll, self._tick, self._beeper):
                t.stop()
            try:
                import friday_theme
                friday_theme.remove_listener(self._on_theme)
            except Exception:  # noqa: BLE001
                pass
            try:
                import todo_data
                todo_data.remove_listener(self._on_todo_change)
            except Exception:  # noqa: BLE001
                pass
            _graveyard.append(self)        # outlive the engine (QML bindings)
            try:
                for child in (self.window.findChildren(QQuickWindow) or []):
                    child.setVisible(False)
                self.window.setVisible(False)
                self.window.deleteLater()
                engine = self._engine
                engine.destroyed.connect(lambda *_a, me=self: (
                    me in _graveyard and _graveyard.remove(me)))
                engine.deleteLater()
            except Exception as exc:  # noqa: BLE001
                print(f"[Friday] clock shutdown: {exc}", file=sys.stderr)

    return PanelClock()
