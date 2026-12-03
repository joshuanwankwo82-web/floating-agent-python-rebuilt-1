"""Active-panel border pulse for Friday's Tk app panels.

Used by app_panels.py, conversation_panels.py and
settings_panel.py. It used to live inside the IDE package (ide.py's
_ActiveGlowAnimator); the IDE is pure Qt/QML now and draws its own glow in
QML, so this Tk-only helper lives here instead.

The owner only needs Tk's .after()/.after_cancel()/.winfo_exists().
Colours come from Friday's shared palette (ide.C).
"""
import math
import time


def _palette():
    import ide
    return ide.C


def _rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _status_color(state, is_error=False):
    import ide
    return ide._friday_status_color(state, is_error)


class ActiveGlowAnimator:
    PERIOD_S = 2.6
    TICK_MS = 50
    MIN_BRIGHTNESS = 0.78
    MAX_BRIGHTNESS = 1.0

    def __init__(self, owner, set_color):
        self._owner = owner
        self._set_color = set_color
        self._job = None
        self._t0 = None

    def start(self):
        if self._job is not None:
            return
        self._t0 = time.monotonic()
        self._tick()

    def stop(self):
        if self._job is not None:
            try:
                self._owner.after_cancel(self._job)
            except Exception:  # noqa: BLE001
                pass
            self._job = None

    @property
    def running(self):
        return self._job is not None

    def _tick(self):
        self._job = None
        try:
            if not self._owner.winfo_exists():
                return
        except Exception:  # noqa: BLE001
            return
        phase = (time.monotonic() - self._t0) % self.PERIOD_S / self.PERIOD_S
        span = self.MAX_BRIGHTNESS - self.MIN_BRIGHTNESS
        k = self.MIN_BRIGHTNESS + span * (0.5 - 0.5 * math.cos(phase * 2 * math.pi))
        r, g, b = _rgb(_palette()["accent"])
        try:
            self._set_color("#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k)))
        except Exception:  # noqa: BLE001
            pass
        try:
            self._job = self._owner.after(self.TICK_MS, self._tick)
        except Exception:  # noqa: BLE001
            pass


def update_active_panel_glow(panel):
    """Keep an app panel's frame synchronized with Friday's live state."""
    active = getattr(panel, "_is_active_panel", False)
    state = getattr(panel, "_friday_glow_state", "idle")
    animator = panel._active_glow
    if active and state == "idle":
        animator.start()
        return
    animator.stop()
    color = (_status_color(state, getattr(panel, "_friday_glow_is_error", False))
             if active else _palette()["border_hi"])
    try:
        panel.configure(bg=color)
    except Exception:  # noqa: BLE001
        pass
