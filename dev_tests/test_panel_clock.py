"""Friday's panel clock (friday_overlay/clock.py, clock_data.py and
qml/PanelClock.qml, ClockMenu.qml, ClockAlert.qml).

A small separate panel above the open panel, drawn like the reference
design (frame, time card, weekday / day / month column):

  1. shown while at least one panel is on screen; hidden IMMEDIATELY once
     every panel is closed or minimized (no delay), yet no blink when
     Friday swaps one panel for another (agent_tools.panels_on_screen
     keeps the incoming panel "arriving");
  2. short (34-46 px), centred in the gap above the active-panel
     rectangle, never overlapping the panel;
  3. shows the time with AM/PM (12-hour) or HH:MM (24-hour) and the date;
  4. follows Friday's grey / black / white theme live;
  5. right-click opens the calendar menu: date logs (with reminder times),
     alarms, a stopwatch and the 12h/24h switch; alarms and reminders ring
     (alert window + Friday says it), with Snooze and Dismiss;
  6. follows the real IDE end to end.

Every controller here gets an in-memory store: tests never touch the
user's real saved alarms / logs (kv key "panel_clock").

Run with:
    DISPLAY=:99 python3 dev_tests/test_panel_clock.py
"""
import datetime
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "ide"))

from PySide6.QtCore import QCoreApplication, QDateTime, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication  # noqa: E402
from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: E402,F401
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QAPP = QApplication.instance() or QApplication(sys.argv)

import agent_tools as at  # noqa: E402
import friday_theme  # noqa: E402
from friday_overlay import clock, clock_data  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QCoreApplication.processEvents()
        time.sleep(0.01)


def wait_for(pred, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        QCoreApplication.processEvents()
        if pred():
            return True
        time.sleep(0.01)
    return pred()


def mem_store(initial=None):
    box = {"v": initial}
    return (lambda: box["v"]), (lambda value: box.__setitem__("v", value))


def find(win, name, root=None):
    """objectName lookup through the visual tree (also finds Repeater /
    ListView delegates, which findChild misses)."""
    stack = [root or win.contentItem()]
    while stack:
        item = stack.pop()
        if item.objectName() == name:
            return item
        stack.extend(item.childItems())
    return None


def text_of(win, name):
    item = find(win, name)
    return item.property("text") if item is not None else None


def click(win, name, button=Qt.LeftButton, root=None):
    item = find(win, name, root)
    if item is None:
        return False
    pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(win, button, Qt.NoModifier, pos)
    pump(0.12)
    return True


def type_text(win, text):
    for ch in text:
        QTest.keyClick(win, ch)
    pump(0.05)


def child_window(ctrl, name):
    for w in ctrl.window.findChildren(QQuickWindow):
        if w.objectName() == name:
            return w
    return None


def set_now(win, iso):
    # no event pumping after this: the clock's own 1 s tick would put the
    # real time back before the text is read (bindings update synchronously)
    win.setProperty("now", QDateTime.fromString(iso, "yyyy-MM-ddTHH:mm:ss"))


def controller(panels=("ide",), **kw):
    kw.setdefault("store", mem_store())
    vp = panels if callable(panels) else (lambda: list(panels))
    return clock._make_controller(visible_panels=vp, **kw)


def close(ctrl):
    ctrl.shutdown()
    pump(0.2)


# ---------------------------------------------------------------------
def check_visibility_rules():
    state = {"panels": []}
    ctrl = controller(lambda: list(state["panels"]), placement=lambda: (700, 200, 40))
    win = ctrl.window
    try:
        pump(0.3)
        check("no panel on screen: the clock is hidden", not win.isVisible())

        state["panels"] = ["chat"]
        check("a panel opens: the clock appears (within one poll)",
              wait_for(win.isVisible, 0.5))
        pump(0.4)
        body = find(win, "clockBody")
        check("...and finishes its fade/scale-in (opacity 1, scale 1)",
              body is not None and abs(body.opacity() - 1) < 1e-6
              and abs(body.scale() - 1) < 1e-6)

        check("no hide delay any more", not hasattr(clock, "HIDE_DELAY_MS"))
        t0 = time.time()
        state["panels"] = []
        check("every panel closed/minimized: shown flips off within one poll",
              wait_for(lambda: not ctrl.shown, 0.2))
        gone = wait_for(lambda: not win.isVisible(), 1.0)
        took = time.time() - t0
        check(f"...and the clock is gone right away (poll + 150 ms fade; took {took:.2f}s)",
              gone and took < 0.40)

        state["panels"] = ["ide", "todo"]
        check("comes back when a panel is opened again", wait_for(win.isVisible, 0.5))

        flags = win.flags()
        check("never takes focus", bool(flags & Qt.WindowDoesNotAcceptFocus))
        check("accepts the mouse now (right-click opens the menu)",
              not (flags & Qt.WindowTransparentForInput))
        check("does not override the active panel's z-order",
              not bool(flags & Qt.WindowStaysOnTopHint))
        check("frameless tool window, no taskbar entry",
              bool(flags & Qt.FramelessWindowHint) and bool(flags & Qt.Tool))
    finally:
        close(ctrl)


def check_panels_on_screen():
    """The anti-blink logic now lives in agent_tools: a panel Friday is
    swapping in counts as on screen while it arrives; nothing else does."""
    mgr = at._panel_manager
    saved = dict(mgr._panels)
    saved_arriving = at._panel_arriving
    try:
        mgr._panels.clear()
        at._panel_arriving = None
        check("nothing open, nothing arriving -> panels_on_screen() is False",
              at.panels_on_screen() is False)
        mgr._panels["chat"] = {"minimized": True, "proc": None}   # minimized for a swap
        at._mark_panel_arriving("browser")
        check("a panel arriving (Friday swapping panels) -> still on screen",
              at.panels_on_screen() is True)
        mgr._panels["browser"] = {"minimized": False, "proc": None}
        check("it arrived -> on screen, and the mark is cleared",
              at.panels_on_screen() is True and at._panel_arriving is None)
        mgr._panels["browser"]["minimized"] = True
        check("then minimized -> off screen at once", at.panels_on_screen() is False)
        at._panel_arriving = ("settings", time.time() - 0.1)
        check("an arrival that never happened expires", at.panels_on_screen() is False
              and at._panel_arriving is None)
        at._mark_panel_arriving("notes")
        at._release_panel_slot("notes")
        check("a panel closing clears its own arriving mark", at._panel_arriving is None)

        class FakeIDE:
            _alive, _pill, _anim = True, None, None

            def is_window_visible(self):
                return True
        ide = FakeIDE()
        saved_ide = list(at._ide_apps)
        at._ide_apps[:] = [ide]
        try:
            check("IDE on screen counts", "ide" in at.visible_panel_keys())
            ide._anim = "close"
            check("IDE closing (its close animation running) already counts as gone",
                  "ide" not in at.visible_panel_keys())
            ide._anim = "hide"
            check("IDE minimizing (hide animation running) already counts as gone",
                  "ide" not in at.visible_panel_keys())
        finally:
            at._ide_apps[:] = saved_ide
    finally:
        mgr._panels.clear()
        mgr._panels.update(saved)
        at._panel_arriving = saved_arriving


def check_placement():
    screen = QGuiApplication.primaryScreen()
    g = screen.geometry()
    r = screen.devicePixelRatio() or 1.0
    px, py, pw, _ph = clock._panel_bounds_physical(round(g.width() * r), round(g.height() * r))
    panel_left, panel_top, panel_w = g.x() + px / r, g.y() + py / r, pw / r
    cx, top, h = clock.clock_placement()
    check("shorter clock: height range 34-46 px", (clock.MIN_H, clock.MAX_H) == (34, 46))
    check(f"clock height stays in that range ({h}px)", clock.MIN_H <= h <= clock.MAX_H)
    check("clock is centred over the panel", abs(cx - (panel_left + panel_w / 2)) <= 1)
    check("clock sits above the panel's top edge (a separate mini panel)",
          top + h <= panel_top)
    check("clock stays on screen", top >= g.y())

    ctrl = controller()
    win = ctrl.window
    try:
        pump(0.5)
        m = clock.MARGIN
        check("window = clock + shadow margin, centred on the anchor",
              abs((win.x() + win.width() / 2) - cx) <= 1 and win.y() == top - m
              and win.height() == h + 2 * m)
        ratio = (win.width() - 2 * m) / h
        check(f"clock body is a wide strip ({ratio:.1f}:1)", 2.5 <= ratio <= 5.5)
    finally:
        close(ctrl)


def check_time_and_date():
    ctrl = controller(placement=lambda: (600, 60, 40))
    win = ctrl.window
    try:
        pump(0.4)
        set_now(win, "2026-08-25T11:34:00")
        check("time card shows 11:34 with AM beside it",
              (text_of(win, "clockTime"), text_of(win, "clockMeridiem"))
              == ("11:34", "AM") and find(win, "clockMeridiem").property("visible"))
        check("weekday / day / month show Tuesday 25 August",
              (text_of(win, "clockWeekday"), text_of(win, "clockDay"),
               text_of(win, "clockMonth")) == ("Tuesday", "25", "August"))
        set_now(win, "2026-11-23T23:05:00")
        check("12-hour clock: 23:05 shows as 11:05 PM",
              (text_of(win, "clockTime"), text_of(win, "clockMeridiem")) == ("11:05", "PM"))
        set_now(win, "2026-11-23T00:07:00")
        check("12-hour clock: midnight shows as 12:07 AM",
              (text_of(win, "clockTime"), text_of(win, "clockMeridiem")) == ("12:07", "AM"))
        set_now(win, "2026-11-23T12:30:00")
        check("noon is 12:30 PM", (text_of(win, "clockTime"), text_of(win, "clockMeridiem"))
              == ("12:30", "PM"))

        ctrl.setUse24h(True)
        set_now(win, "2026-11-23T09:05:00")
        a = text_of(win, "clockTime")
        set_now(win, "2026-11-23T23:05:00")
        b = text_of(win, "clockTime")
        check(f"24-hour mode (switched live): 09:05 and 23:05 ({a}, {b})",
              (a, b) == ("09:05", "23:05"))
        check("24-hour mode: no AM/PM", not find(win, "clockMeridiem").property("visible"))
        ctrl.setUse24h(False)

        set_now(win, "2026-09-30T10:00:00")
        pump(0.1)
        card, frame, wd = find(win, "clockCard"), find(win, "clockFrame"), find(win, "clockWeekday")
        check("long names (Wednesday / September) fit inside the frame",
              card.x() + card.width() + wd.width() <= frame.width())
        pump(1.2)

        def fmt(t):
            lt = time.localtime(t)
            return f"{(lt.tm_hour % 12) or 12}:{lt.tm_min:02d}"
        check("live: the clock ticks back to the real current time",
              text_of(win, "clockTime") in (fmt(time.time()), fmt(time.time() - 2)))
    finally:
        close(ctrl)

    store = mem_store()
    ctrl = controller(store=store)
    ctrl.setUse24h(True)
    close(ctrl)
    ctrl = controller(store=store)
    try:
        check("the 12h/24h choice is remembered", ctrl.use24h is True)
    finally:
        close(ctrl)


def check_theme():
    original = friday_theme.current()
    ctrl = controller(placement=lambda: (600, 60, 40))
    win = ctrl.window
    try:
        pump(0.4)
        seen = {}
        for name in ("black", "white", "grey"):
            friday_theme.set_theme(name, "test")
            pump(0.15)
            want = friday_theme.clock_colors(name)
            digits = QColor(find(win, "clockTime").property("color")).name()
            seen[name] = digits
            check(f"theme '{name}': the clock follows it live",
                  ctrl.theme.get("name") == name and digits == QColor(want["digits"]).name())
        check("the themes really look different (white inverts the card)",
              seen["white"] != seen["grey"])
        check("every clock palette has the same keys",
              len({frozenset(p) for p in friday_theme.CLOCK_PALETTES.values()}) == 1)
        before = ctrl.theme.get("name")
        import threading
        th = threading.Thread(target=friday_theme.set_theme, args=("black", "test"))
        th.start()
        th.join()
        check("a theme change from another thread reaches the clock on the GUI thread",
              wait_for(lambda: ctrl.theme.get("name") == "black", 1.0) and before == "grey")
    finally:
        friday_theme.set_theme(original, "test")
        close(ctrl)


def check_clock_data():
    p = clock_data.parse_hm
    check("parse: 7:30 PM / 7pm / 19:30 / 730 / 07.30",
          (p("7:30", "PM"), p("7pm"), p("19:30", use24h=True), p("730", "AM"), p("07.30", "AM"))
          == ((19, 30), (19, 0), (19, 30), (7, 30), (7, 30)))
    check("parse: 12 AM is midnight, 12 PM is noon",
          (p("12:00", "AM"), p("12:15", "PM")) == ((0, 0), (12, 15)))
    errs = []
    for bad, mer, h24 in (("25:00", "", True), ("7:75", "AM", False), ("13:00", "PM", False),
                          ("soon", "AM", False)):
        try:
            p(bad, mer, h24)
        except ValueError as exc:
            errs.append(str(exc))
    check(f"parse rejects bad times with a readable reason ({errs})", len(errs) == 4)
    check("format: 7:05 PM / 19:05 / 12:00 AM",
          (clock_data.fmt_hm(19, 5), clock_data.fmt_hm(19, 5, True), clock_data.fmt_hm(0, 0))
          == ("7:05 PM", "19:05", "12:00 AM"))

    d = clock_data.ClockData(mem_store())
    once = d.add_alarm(7, 0, "Wake")
    daily = d.add_alarm(7, 0, "Pills", "daily")
    at7 = datetime.datetime(2026, 11, 23, 7, 0, 10)
    ev = d.due(at7)
    check("both alarms ring at 7:00", sorted(e["title"] for e in ev) == ["Pills", "Wake"])
    check("...once per minute (no repeat on the next tick)", d.due(at7.replace(second=40)) == [])
    check("a one-off alarm switches itself off; a daily one stays on",
          not once["enabled"] and daily["enabled"])
    check("the daily alarm rings again tomorrow",
          [e["title"] for e in d.due(at7 + datetime.timedelta(days=1))] == ["Pills"])

    d.add_log("2026-11-23", "Standup", (9, 30))
    d.add_log("2026-11-23", "Gym", None)
    d.add_log("2026-11-23", "Missed thing", (8, 0))
    d.add_log("2026-11-28", "Call mum", (20, 15))
    check("logs per day, sorted by time (untimed last)",
          [e["text"] for e in d.logs_for("2026-11-23")] == ["Missed thing", "Standup", "Gym"])
    check("calendar dots: days with logs in November", d.log_days(2026, 11) == [23, 28])
    ev = d.due(datetime.datetime(2026, 11, 23, 9, 30, 5))
    check("a log with a time rings as a reminder at that time",
          [(e["kind"], e["title"]) for e in ev] == [("reminder", "Standup")])
    check("a reminder already in the past stays quiet (no burst of old ones)",
          all(e["title"] != "Missed thing" for e in ev))
    try:
        d.add_log("2026-11-23", "   ")
        empty_ok = False
    except ValueError:
        empty_ok = True
    check("an empty log is refused", empty_ok)

    snz = {"kind": "alarm", "id": "x", "title": "Wake", "hour": 7, "minute": 0}
    base = datetime.datetime(2026, 11, 23, 7, 0, 0)
    d.snooze(snz, now=base)
    check("snooze: quiet for 5 minutes",
          d.due(base + datetime.timedelta(minutes=4, seconds=50)) == [])
    later = d.due(base + datetime.timedelta(minutes=5, seconds=1))
    check("...then rings again", [e["title"] for e in later] == ["Wake"]
          and later[0].get("snoozed"))

    store = mem_store()
    d1 = clock_data.ClockData(store)
    d1.add_alarm(6, 45, "Run", "daily")
    d1.add_log("2026-12-01", "Rent")
    d1.set_use24h(True)
    d2 = clock_data.ClockData(store)
    check("alarms, logs and the format survive a restart",
          [a["label"] for a in d2.alarms] == ["Run"]
          and [e["text"] for e in d2.logs] == ["Rent"] and d2.use24h)


def check_menu():
    state = {"panels": ["chat"]}
    ctrl = controller(lambda: list(state["panels"]), placement=lambda: (700, 200, 40))
    win = ctrl.window
    menu = child_window(ctrl, "clockMenu")
    try:
        pump(0.5)
        check("the calendar menu is loaded with the clock", menu is not None)
        click(win, "clockMouse", Qt.LeftButton)
        check("left-click does nothing", not menu.isVisible())
        click(win, "clockMouse", Qt.RightButton)
        check("right-click on the clock opens the menu", wait_for(menu.isVisible, 0.5))
        pump(0.25)
        check("calendar menu is a transient child of the clock",
              menu.transientParent() is win)
        cy = win.y() + clock.MARGIN + ctrl.bodyHeight
        check("the menu opens just below the clock, centred on it",
              menu.y() >= cy and abs(menu.x() + menu.width() / 2 - 700) <= 2)
        today = datetime.date.today()
        check("it opens on today's month with today selected",
              text_of(menu, "monthTitle") == today.strftime("%B %Y")
              and menu.property("selected").date().toPython() == today)

        QTest.keyClick(menu, Qt.Key_Escape)
        check("Esc closes it", wait_for(lambda: not menu.isVisible(), 0.5))
        ctrl.openMenu()
        check("clock.openMenu() opens it too", wait_for(menu.isVisible, 0.5))

        # 12h / 24h
        click(menu, "seg_24h")
        check("24h switch: setting flips and the clock drops AM/PM",
              ctrl.use24h and not find(win, "clockMeridiem").property("visible"))
        click(menu, "seg_12h")
        check("12h switch: back to AM/PM",
              not ctrl.use24h and find(win, "clockMeridiem").property("visible"))

        # date logs
        day = (today.replace(day=1) + datetime.timedelta(days=40)).replace(day=12)
        menu.setProperty("viewYear", day.year)
        menu.setProperty("viewMonth", day.month - 1)
        pump(0.1)
        iso = day.isoformat()
        check("clicking a calendar day selects it",
              click(menu, "day_" + iso) and menu.property("selected").date().toPython() == day)
        click(menu, "logTimeField")
        type_text(menu, "8:15")
        pm = find(menu, "seg_PM", find(menu, "logMeridiem"))
        if pm is not None:
            QTest.mouseClick(menu, Qt.LeftButton, Qt.NoModifier,
                             pm.mapToScene(QPointF(4, 4)).toPoint())
            pump(0.1)
        click(menu, "logTextField")
        type_text(menu, "Call mum")
        QTest.keyClick(menu, Qt.Key_Return)
        pump(0.2)
        logs = ctrl.logsFor(iso)
        check("typing a time + text and Enter logs it on that date (8:15 PM)",
              [(e["text"], e["time"]) for e in logs] == [("Call mum", "8:15 PM")])
        check("the day gets a dot in the calendar", day.day in ctrl.logDays(day.year, day.month))
        lv = find(menu, "logList")
        check("the log list shows it", lv is not None and lv.property("count") == 1)
        click(menu, "logTimeField")
        type_text(menu, "9:99")
        click(menu, "logTextField")
        type_text(menu, "x")
        click(menu, "addLogButton")
        check("a bad time shows a reason instead of saving",
              text_of(menu, "logError") == "Minutes go up to 59" and len(ctrl.logsFor(iso)) == 1)

        # alarms
        click(menu, "tab_alarms")
        check("Alarms tab", find(menu, "alarmsPage").property("visible"))
        click(menu, "alarmLabelField")
        type_text(menu, "Gym")
        pm = find(menu, "seg_PM", find(menu, "alarmMeridiem"))
        QTest.mouseClick(menu, Qt.LeftButton, Qt.NoModifier, pm.mapToScene(QPointF(4, 4)).toPoint())
        pump(0.1)
        click(menu, "seg_Daily")
        click(menu, "addAlarmButton")
        check("adding an alarm: 7:00 PM, Gym, daily",
              [(a["time"], a["label"], a["daily"]) for a in ctrl.alarms]
              == [("7:00 PM", "Gym", True)])
        check("the clock shows the alarm dot", find(win, "clockAlarmDot").property("visible"))
        aid = ctrl.alarms[0]["id"]
        ctrl.setAlarmEnabled(aid, False)
        pump(0.05)
        check("switching it off hides the dot", not ctrl.hasAlarm
              and not find(win, "clockAlarmDot").property("visible"))
        ctrl.removeAlarm(aid)
        check("removing it", ctrl.alarms == [])

        # stopwatch
        click(menu, "tab_stopwatch")
        click(menu, "swStart")
        pump(0.35)
        click(menu, "swLap")
        pump(0.15)
        shown = text_of(menu, "stopwatchReadout")
        check(f"stopwatch runs and the readout moves ({shown})",
              ctrl.swRunning and shown not in (None, "00:00.00"))
        check("lap recorded", len(ctrl.swLaps) == 1 and ctrl.swLaps[0]["n"] == 1)
        click(menu, "swStart")
        frozen = ctrl.swElapsedMs()
        pump(0.2)
        check("pause freezes it", not ctrl.swRunning and ctrl.swElapsedMs() == frozen)
        click(menu, "swReset")
        check("reset clears time and laps", ctrl.swElapsedMs() == 0 and ctrl.swLaps == [])

        # follows the theme
        friday_theme.set_theme("white", "test")
        pump(0.15)
        bg = find(menu, "clockMenuPanel")
        check("the menu follows the theme too", menu.property("t")["name"] == "white"
              and bg is not None)
        friday_theme.set_theme("grey", "test")

        state["panels"] = []
        check("all panels closed -> the menu closes with the clock",
              wait_for(lambda: not menu.isVisible() and not win.isVisible(), 0.6))
    finally:
        close(ctrl)


def check_alerts():
    said = []
    now = {"t": datetime.datetime(2026, 11, 23, 6, 59, 50)}
    state = {"panels": []}
    ctrl = controller(lambda: list(state["panels"]), placement=lambda: (700, 200, 40),
                      speaker=said.append, now=lambda: now["t"])
    alert = child_window(ctrl, "clockAlert")
    try:
        pump(0.3)
        ctrl.addAlarm(7, 0, "Wake up", False)
        ctrl.addLog("2026-11-23", "7:00", "AM", "Take pills")
        ctrl.check_due()
        check("nothing rings early", not ctrl.alertActive and said == [])
        now["t"] = datetime.datetime(2026, 11, 23, 7, 0, 1)
        ctrl.check_due()
        check("7:00: the alarm rings (alert shown while the clock is hidden)",
              ctrl.alertActive and wait_for(alert.isVisible, 0.5)
              and not ctrl.window.isVisible())
        check("alert says what and when",
              (ctrl.alertKind, ctrl.alertTitle, ctrl.alertTime) == ("alarm", "Wake up", "7:00 AM")
              and text_of(alert, "alertTitle") == "Wake up")
        check("Friday says it out loud (addressed by the Profile display name "
      "when set -- no hardcoded honorific)",
      said == ["it's 7:00 AM. Wake up."])
        click(alert, "alert_dismiss")
        check("Dismiss -> the queued reminder rings next",
              ctrl.alertActive and ctrl.alertKind == "reminder"
              and ctrl.alertTitle == "Take pills"
              and said[-1] == "a reminder for 7:00 AM: Take pills.")
        click(alert, "alert_snooze")
        check("Snooze -> alert closes", not ctrl.alertActive
              and wait_for(lambda: not alert.isVisible(), 0.5))
        now["t"] = datetime.datetime(2026, 11, 23, 7, 5, 2)
        ctrl.check_due()
        check("...and it rings again 5 minutes later",
              ctrl.alertActive and ctrl.alertTitle == "Take pills")
        ctrl.dismissAlert()
        check("the one-off alarm is now off", not ctrl.hasAlarm)
    finally:
        close(ctrl)


def check_app_panel_records():
    """visible_panel_keys() reads the app-panel manager's records too
    (Chat, Settings, Browser, To-do, embedded apps)."""
    class Proc:
        def __init__(self, code):
            self.code = code

        def poll(self):
            return self.code
    mgr = at._panel_manager
    saved = dict(mgr._panels)
    try:
        mgr._panels.clear()
        mgr._panels.update({
            "chat": {"minimized": False, "proc": None},
            "settings": {"minimized": True, "proc": None},
            "chrome": {"minimized": False, "proc": Proc(None)},
            "calculator": {"minimized": False, "proc": Proc(0)},   # exited
        })
        check("open app panels count, minimized and exited ones don't",
              sorted(at.visible_panel_keys()) == ["chat", "chrome"])
        for rec in mgr._panels.values():
            rec["minimized"] = True
        check("every app panel minimized -> nothing visible",
              at.visible_panel_keys() == [])
    finally:
        mgr._panels.clear()
        mgr._panels.update(saved)


def check_qml_panel_window_resolution():
    class Frame:
        def __init__(self, window):
            self._window = window

    class Manager:
        def __init__(self, frame):
            self._panels = {"probe": {"frame": frame}}

    old_key, old_manager = at._maximized_panel_key, at._panel_manager
    parent = QQuickWindow()
    try:
        at._maximized_panel_key = "probe"
        at._panel_manager = Manager(Frame(parent))
        check("active QML panel resolves to its own QWindow",
              at.active_panel_window() is parent)
    finally:
        at._maximized_panel_key = old_key
        at._panel_manager = old_manager
        parent.close()


def check_clock_reuses_window_across_panels():
    first, second = QQuickWindow(), QQuickWindow()
    first.show()
    second.show()
    state = {"parent": first}
    ctrl = controller(["ide"], parent_window=lambda: state["parent"])
    win = ctrl.window
    try:
        check("one clock window attaches to the first active panel",
              wait_for(lambda: win.transientParent() is first))
        state["parent"] = second
        check("the same clock window follows the next active panel",
              wait_for(lambda: win.transientParent() is second)
              and ctrl.window is win)
    finally:
        ctrl.shutdown()
        first.close()
        second.close()
        pump(0.2)


def check_with_the_real_ide():
    """install() exactly as agent_overlay does, then drive the real IDE."""
    at.set_circle_rect_provider(lambda: (1700, 60, 48))
    said = []
    ctrl = clock.install(speaker=said.append, store=mem_store())
    win = ctrl.window
    check("install() is idempotent", clock.install() is ctrl)
    try:
        pump(0.4)
        check("Friday idle, no panels: no clock", not win.isVisible()
              and at.visible_panel_keys() == [])

        msg = at.agent_mode_on()
        check("agent_mode_on() opens the IDE", "Agent Mode is on" in msg)
        check("IDE on screen -> visible_panel_keys() == ['ide']",
              wait_for(lambda: at.visible_panel_keys() == ["ide"]))
        check("...and the clock appears above it", wait_for(win.isVisible, 1.5))
        check("clock is a transient child of the active IDE window",
              win.transientParent() is at._ide_app._win)
        ide_top = at._ide_app.window_rect()[1]
        check("the clock sits above the IDE window, not over it",
              win.y() + clock.MARGIN + ctrl.bodyHeight <= ide_top)

        t0 = time.time()
        at._run_on_main(lambda: at._ide_app.minimize_to_pill())
        hid = wait_for(lambda: not win.isVisible(), 2.0)
        took = time.time() - t0
        check(f"IDE minimized to its pill -> the clock is gone at once (took {took:.2f}s)",
              hid and took < 0.6)

        # (the pill only exists once the IDE's 150 ms hide finishes; the
        # clock is already gone by then -- restore via the pill, as a user would)
        check("...and the IDE's pill is up",
              wait_for(lambda: at._ide_app._pill is not None, 2.0))
        at._run_on_main(lambda: at._ide_app.restore_from_pill())
        check("IDE restored -> the clock is back", wait_for(win.isVisible, 2.0))

        t0 = time.time()
        at.agent_mode_off()
        hid = wait_for(lambda: not win.isVisible(), 2.5)
        took = time.time() - t0
        check(f"IDE closed -> the clock is gone at once (took {took:.2f}s)",
              hid and took < 0.6)
    finally:
        try:
            at.agent_mode_off()
        except Exception:  # noqa: BLE001
            pass
        at.set_circle_rect_provider(None)
        clock.uninstall()
        pump(0.3)


def check_todo_bridge():
    """Dated to-do tasks show up in the clock's calendar: a dot on the
    due day, a task row in the day detail (checkbox glyph, strikethrough
    when done), live via todo_data's listener, and the listener is gone
    after shutdown."""
    import todo_data as td

    box = {}

    class _Mem:                       # minimal memory-like store (tasks too)
        def kv_get(self, k, d=None):
            return box.get(k, d)

        def kv_set(self, k, v):
            box[k] = v

        def __init__(self):
            self.tasks = []

        def add_task(self, text, due_date="", **extra):
            tid = 100 + len(self.tasks)
            obj = {"id": tid, "text": text, "due_date": due_date,
                   "status": "pending", "created_at": 0.0,
                   "completed_at": None}
            obj.update(extra)
            self.tasks.append(obj)
            return tid

        def list_tasks(self, status="pending"):
            return [dict(t) for t in self.tasks
                    if status == "all" or t["status"] == status]

        def get_task(self, tid):
            return next((dict(t) for t in self.tasks if t["id"] == tid), None)

        def update_task(self, tid, **fields):
            for t in self.tasks:
                if t["id"] == tid:
                    t.update(fields)
                    return dict(t)
            return None

        def delete_task(self, tid):
            self.tasks = [t for t in self.tasks if t["id"] != tid]

    td.use_memory(_Mem())
    ctrl = controller()
    try:
        task = td.add("Water the plants", due_date="2026-03-05",
                      due_time="07:30")
        check("a dated to-do task dots its day in the calendar",
              5 in ctrl.logDays(2026, 3))
        rows = ctrl.logsFor("2026-03-05")
        check("the day detail lists the task with task=True",
              any(r.get("task") and r["text"] == "Water the plants"
                  for r in rows))
        check("the task's time is rendered in the clock's format",
              any(r.get("task") and r["time"] == "7:30 AM" for r in rows))
        before = ctrl.revision
        td.set_done(task["id"], True)
        pump(0.1)
        check("completing the task in the panel bumps the clock live",
              ctrl.revision != before
              and any(r.get("task") and r.get("done")
                      for r in ctrl.logsFor("2026-03-05")))
        ctrl.addLog("2026-03-05", "", "", "Note to self")
        both = ctrl.logsFor("2026-03-05")
        check("clock logs and task rows share the day (timed first)",
              sum(1 for r in both if r.get("task")) == 1
              and sum(1 for r in both if not r.get("task")) == 1
              and both[0]["time"] == "7:30 AM")
        check("the task row never offers the log's remove button",
              all(not r.get("task") or r.get("id", "").startswith("todo-")
                  for r in both))
    finally:
        close(ctrl)
        td.use_memory(None)           # back to the real store


def main():
    check_visibility_rules()
    check_panels_on_screen()
    check_placement()
    check_time_and_date()
    check_theme()
    check_clock_data()
    check_menu()
    check_alerts()
    check_todo_bridge()
    check_app_panel_records()
    check_qml_panel_window_resolution()
    check_clock_reuses_window_across_panels()
    check_with_the_real_ide()
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.stdout.flush()
    os._exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
