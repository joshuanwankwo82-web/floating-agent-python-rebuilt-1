"""The panel clock's data: alarms, date logs (with optional reminder
times), the 12/24-hour setting and snoozes. Plain Python, no Qt.

Stored as one JSON-able dict through a (get, set) pair -- Friday's
encrypted kv store by default (memory.kv_get/kv_set, key "panel_clock"),
an in-memory dict when that isn't available (tests, standalone runs).

Times are kept as 24-hour (hour, minute) ints; dates as "YYYY-MM-DD".
"""
import datetime
import itertools
import re
import time

KV_KEY = "panel_clock"
SNOOZE_MIN = 5
_VERSION = 1

_ids = itertools.count(int(time.time() * 1000) % 1_000_000_000)


def _new_id(prefix):
    return f"{prefix}{next(_ids)}"


# ---------------------------------------------------------------------------
# time text
# ---------------------------------------------------------------------------
_HM = re.compile(r"^\s*(\d{1,2})(?:[:.h]?(\d{2}))?\s*([aApP][mM]?)?\s*$")


def parse_hm(text, meridiem=None, use24h=False):
    """'7:30', '07.30', '730', '7pm', '19:30' -> (hour, minute), 24-hour.

    `meridiem` ("AM"/"PM") applies when the text has none and the clock is
    in 12-hour mode. Raises ValueError with a short, user-facing reason."""
    m = _HM.match(str(text or ""))
    if not m:
        raise ValueError("Enter a time like 7:30")
    digits, minutes, suffix = m.group(1), m.group(2), m.group(3)
    if minutes is None and len(digits) > 2:
        raise ValueError("Enter a time like 7:30")
    hour, minute = int(digits), int(minutes or 0)
    if minute > 59:
        raise ValueError("Minutes go up to 59")
    mer = (suffix or "").upper()[:1] or (str(meridiem or "").upper()[:1] if not use24h else "")
    if mer in ("A", "P"):
        if not 1 <= hour <= 12:
            raise ValueError("With AM/PM the hour is 1 to 12")
        hour = hour % 12 + (12 if mer == "P" else 0)
    elif hour > 23:
        raise ValueError("Hours go up to 23")
    return hour, minute


def fmt_hm(hour, minute, use24h=False, ampm=True):
    """(19, 5) -> '7:05 PM' (12-hour) or '19:05' (24-hour)."""
    hour, minute = int(hour) % 24, int(minute) % 60
    if use24h:
        return f"{hour:02d}:{minute:02d}"
    text = f"{(hour % 12) or 12}:{minute:02d}"
    return f"{text} {'AM' if hour < 12 else 'PM'}" if ampm else text


def _today(now):
    return now.strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def default_store():
    """(get, set) on Friday's encrypted kv store, or an in-memory dict."""
    try:
        import memory

        def get():
            return memory.kv_get(KV_KEY, None)

        def put(value):
            memory.kv_set(KV_KEY, value)
        get()                       # fail here, not later, if unusable
        return get, put
    except Exception:  # noqa: BLE001
        box = {}
        return (lambda: box.get("v")), (lambda value: box.__setitem__("v", value))


class ClockData:
    def __init__(self, store=None, use24h_default=False):
        self._get, self._put = store or default_store()
        self.use24h = bool(use24h_default)
        self.alarms = []        # {id, hour, minute, label, repeat, enabled, last_fired}
        self.logs = []          # {id, date, time ("HH:MM" or ""), text, fired}
        self.snoozes = []       # in memory only: {id, at (epoch), title, text, source}
        self._load()

    # ---- persistence ------------------------------------------------------
    def _load(self):
        try:
            data = self._get() or {}
        except Exception:  # noqa: BLE001
            data = {}
        if not isinstance(data, dict):
            data = {}
        if "use24h" in data:
            self.use24h = bool(data["use24h"])
        self.alarms = [a for a in data.get("alarms", []) if isinstance(a, dict)]
        self.logs = [e for e in data.get("logs", []) if isinstance(e, dict)]

    def save(self):
        try:
            self._put({"version": _VERSION, "use24h": self.use24h,
                       "alarms": self.alarms, "logs": self.logs})
        except Exception:  # noqa: BLE001 -- read-only store: keep going in memory
            pass

    # ---- settings ---------------------------------------------------------
    def set_use24h(self, on):
        self.use24h = bool(on)
        self.save()

    # ---- alarms -----------------------------------------------------------
    def add_alarm(self, hour, minute, label="", repeat="once"):
        alarm = {"id": _new_id("a"), "hour": int(hour) % 24, "minute": int(minute) % 60,
                 "label": str(label or "").strip()[:80],
                 "repeat": "daily" if repeat == "daily" else "once",
                 "enabled": True, "last_fired": ""}
        self.alarms.append(alarm)
        self.alarms.sort(key=lambda a: (a["hour"], a["minute"]))
        self.save()
        return alarm

    def remove_alarm(self, alarm_id):
        before = len(self.alarms)
        self.alarms = [a for a in self.alarms if a.get("id") != alarm_id]
        self.save()
        return len(self.alarms) != before

    def set_alarm_enabled(self, alarm_id, on):
        for a in self.alarms:
            if a.get("id") == alarm_id:
                a["enabled"] = bool(on)
                if on:
                    a["last_fired"] = ""
        self.save()

    # ---- date logs --------------------------------------------------------
    def add_log(self, date, text, hm=None):
        text = str(text or "").strip()
        if not text:
            raise ValueError("Write something to log")
        datetime.date.fromisoformat(date)          # validates
        entry = {"id": _new_id("l"), "date": date,
                 "time": f"{hm[0]:02d}:{hm[1]:02d}" if hm else "",
                 "text": text[:500], "fired": False}
        self.logs.append(entry)
        self.logs.sort(key=lambda e: (e["date"], e["time"] or "99:99"))
        self.save()
        return entry

    def remove_log(self, log_id):
        before = len(self.logs)
        self.logs = [e for e in self.logs if e.get("id") != log_id]
        self.save()
        return len(self.logs) != before

    def logs_for(self, date):
        return [e for e in self.logs if e.get("date") == date]

    def log_days(self, year, month):
        prefix = f"{int(year):04d}-{int(month):02d}-"
        return sorted({int(e["date"][8:10]) for e in self.logs
                       if str(e.get("date", "")).startswith(prefix)})

    # ---- what rings now ---------------------------------------------------
    def due(self, now=None):
        """Events to ring at `now` (a datetime; default: the local time).
        Marks them fired so each rings once: a one-off alarm switches
        itself off, a daily one remembers today, a reminder is done."""
        now = now or datetime.datetime.now()
        today, hm = _today(now), (now.hour, now.minute)
        events, changed = [], False
        for a in self.alarms:
            if (a.get("enabled") and (a.get("hour"), a.get("minute")) == hm
                    and a.get("last_fired") != today):
                a["last_fired"] = today
                if a.get("repeat") != "daily":
                    a["enabled"] = False
                changed = True
                events.append({"kind": "alarm", "id": a["id"],
                               "title": a.get("label") or "Alarm",
                               "hour": a["hour"], "minute": a["minute"]})
        stamp = f"{now.hour:02d}:{now.minute:02d}"
        for e in self.logs:
            if (not e.get("fired") and e.get("time") and e.get("date") == today
                    and e["time"] <= stamp):
                e["fired"] = True
                changed = True
                if e["time"] == stamp:              # missed ones stay quiet
                    h, m = (int(x) for x in e["time"].split(":"))
                    events.append({"kind": "reminder", "id": e["id"],
                                   "title": e.get("text", "Reminder"),
                                   "hour": h, "minute": m})
        epoch = now.timestamp()
        for s in list(self.snoozes):
            if s["at"] <= epoch:
                self.snoozes.remove(s)
                events.append({"kind": s["source"], "id": s["id"], "title": s["title"],
                               "hour": now.hour, "minute": now.minute, "snoozed": True})
        if changed:
            self.save()
        return events

    def snooze(self, event, minutes=SNOOZE_MIN, now=None):
        now = now or datetime.datetime.now()
        self.snoozes.append({"id": event.get("id", _new_id("s")),
                             "at": now.timestamp() + minutes * 60,
                             "title": event.get("title", "Alarm"),
                             "source": event.get("kind", "alarm")})
