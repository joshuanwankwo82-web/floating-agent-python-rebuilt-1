"""Regression test for: "separate Friday's circle from the IDE + add
open/close animations" --

  (a) the floating circle must no longer dock onto/track the IDE window
      at all -- it starts at the top-right and docks to the nearest
      top-left or top-right corner after a drag;
  (b) every minimized panel pill follows the circle, and dragging the
      circle temporarily minimizes/restores the active panel;
  (c) opening the IDE plays the same animation as the other QML panels
      (Chat, Settings): the window is placed at its real size once and
      only its content fades/scales in (opacity 0 -> 1, scale 0.97 -> 1)
      -- the window geometry never changes mid-animation (resizing the
      real window every frame is what made the old open look glitchy);
  (d) closing it plays the reverse (fade + scale to 0.97) before the
      window goes; Friday closing a whole workspace group closes at once.

Also locks in that every bit of the old docking machinery, the old
per-frame geometry "pop" and the Tk-shaped window API are gone.

Kept in the persisted workspace (not /tmp) so it survives a fresh
sandbox session.

Run with:
    DISPLAY=:99 python3 dev_tests/test_circle_open_close_animation.py
"""
import os
import sys
import tempfile
import time
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ide"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import agent_overlay as ov  # noqa: E402
import agent_tools as at  # noqa: E402
import ide as ide_mod  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def alive(app):
    return bool(app.is_alive())


# ---------------------------------------------------------------------
# Part 1: the old docking machinery is actually gone, not just unused.
# ---------------------------------------------------------------------
def check_dead_docking_code_is_gone():
    for name in ("_dock_position_for_rect", "_dock_position_for_zone",
                 "_physical_rect_to_logical", "_find_window_rect_by_pid",
                 "_user32_functions", "_enum_visible_windows",
                 "_IDE_WINDOW_TITLE_SUFFIX", "_USER32_CACHE"):
        check(f"agent_overlay.{name} was removed", not hasattr(ov, name))

    for name in ("_track_agent_mode_window",):
        check(f"CircleOverlay.{name} was removed",
              not hasattr(ov.CircleOverlay, name))

    check("agent_tools.get_ide_dock_rect() was removed",
          not hasattr(at, "get_ide_dock_rect"))
    check("ide.IDEApp.get_dock_rect() was removed",
          not hasattr(ide_mod.IDEApp, "get_dock_rect"))

    check("CircleOverlay still has get_circle_rect()",
          hasattr(ov.CircleOverlay, "get_circle_rect"))
    check("CircleOverlay still has _position_top_right()",
          hasattr(ov.CircleOverlay, "_position_top_right"))
    check("agent_tools has set_circle_rect_provider()",
          hasattr(at, "set_circle_rect_provider"))
    check("_AgentHost has get_circle_rect()",
          hasattr(at._AgentHost, "get_circle_rect"))
    for name in ("reveal_window", "close_window", "minimize_to_pill",
                 "restore_from_pill", "_circle_pop_origin"):
        check(f"ide.IDEApp.{name}() exists",
              hasattr(ide_mod.IDEApp, name))
    # the per-frame geometry animation and the Tk-shaped window API are gone
    for name in ("_animate", "play_open_animation", "_animate_geometry",
                 "_geom_anim_job", "after", "after_idle", "after_cancel",
                 "update", "update_idletasks", "mainloop", "winfo_exists",
                 "winfo_width", "winfo_x", "winfo_viewable", "lift",
                 "focus_force", "deiconify", "withdraw", "iconify", "bind",
                 "protocol", "cget", "editor", "sidebar"):
        check(f"ide.IDEApp.{name} is gone (no Tk-shaped API left)",
              not hasattr(ide_mod.IDEApp, name))


# ---------------------------------------------------------------------
# Part 2: get_circle_rect()'s DPI-conversion math, exercised directly on
# a lightweight stand-in (no real QWidget/QApplication needed for the
# pure math itself).
# ---------------------------------------------------------------------
class _FakeGeom:
    def __init__(self, x, y, w, h):
        self._x, self._y, self._w, self._h = x, y, w, h

    def x(self): return self._x
    def y(self): return self._y
    def width(self): return self._w
    def height(self): return self._h


class FakeOverlayForRect:
    def __init__(self, geom, dpr):
        self._geom = geom
        self._dpr = dpr

    def geometry(self):
        return self._geom

    def screen(self):
        return None

    def _physical_pixel_ratio(self):
        return self._dpr


def check_get_circle_rect_math():
    # 100% scaling -- a 40x40 circle at (100, 50) in logical pixels
    # should report its center/diameter unscaled.
    fake = FakeOverlayForRect(_FakeGeom(100, 50, 40, 40), 1.0)
    rect = ov.CircleOverlay.get_circle_rect(fake)
    check("get_circle_rect centers correctly at 100% scaling",
          rect == (120.0, 70.0, 40.0))

    # 150% scaling: the physical-pixel rect must come back scaled up by
    # the device pixel ratio.
    fake2 = FakeOverlayForRect(_FakeGeom(100, 50, 40, 40), 1.5)
    rect2 = ov.CircleOverlay.get_circle_rect(fake2)
    check("get_circle_rect scales up by the device pixel ratio",
          rect2 == (180.0, 105.0, 60.0))

    # A raising geometry() (or any other failure) must come back None,
    # not raise -- this is purely cosmetic plumbing.
    class Boom:
        def geometry(self):
            raise RuntimeError("no screen")

    check("get_circle_rect() swallows exceptions and returns None",
          ov.CircleOverlay.get_circle_rect(Boom()) is None)


# ---------------------------------------------------------------------
# Part 3: the real circle, on a real (offscreen-capable) QApplication --
# confirms it starts top-right and genuinely never moves on its own,
# whether or not Agent Mode is "on".
# ---------------------------------------------------------------------
def check_real_circle_stays_put():
    app = QApplication.instance() or QApplication(sys.argv)
    with mock.patch.object(ov, "ENABLE_VOICE_MODE", False):
        overlay = ov.CircleOverlay()
    try:
        overlay.show()
        app.processEvents()
        pos1 = (overlay.x(), overlay.y())

        check("circle has no docking timer at all",
              not hasattr(overlay, "_ide_dock_timer"))
        check("circle has no 'docked' flag at all",
              not hasattr(overlay, "_agent_mode_docked"))

        rect = overlay.get_circle_rect()
        check("get_circle_rect() returns a sane 3-tuple on a real circle",
              isinstance(rect, tuple) and len(rect) == 3)
        if rect:
            cx, cy, diameter = rect
            expected_diameter = max(overlay.width(), overlay.height()) * \
                overlay._physical_pixel_ratio()
            check("reported diameter matches the circle's real size",
                  abs(diameter - expected_diameter) < 2)

        # Simulate "Agent Mode is on" exactly the way the old docking
        # timer used to check it (agent_tools.get_ide_pid() returning a
        # real pid) -- with the docking code gone, this must have zero
        # effect on the circle's position.
        with mock.patch.object(at, "get_ide_pid", lambda: os.getpid()):
            for _ in range(5):
                app.processEvents()
                time.sleep(0.05)
        pos2 = (overlay.x(), overlay.y())
        check("circle does not move while 'Agent Mode' is simulated on",
              pos1 == pos2)

        # Re-asserting the top-right position (what agent_mode_on() /
        # open used to indirectly perturb via docking) must still land
        # it in the same spot it already was -- it's a fixed corner.
        overlay._position_top_right()
        app.processEvents()
        pos3 = (overlay.x(), overlay.y())
        check("_position_top_right() is idempotent / stays top-right",
              pos3 == pos1)

        class FakeGlobalPosition:
            def __init__(self, point):
                self._point = point

            def toPoint(self):
                return self._point

        class FakeMouseEvent:
            def __init__(self, point):
                self._point = point

            def globalPosition(self):
                return FakeGlobalPosition(self._point)

            def button(self):
                return Qt.LeftButton

        bounds = overlay._available_screen_geometry()
        left_drop = QPoint(bounds.left() + bounds.width() // 4,
                           bounds.top() + bounds.height() // 2)
        overlay._drag_offset = QPoint(0, 0)
        overlay._press_global_pos = QPoint(bounds.center())
        overlay._dragged = False
        with mock.patch.object(
                at, "minimize_active_panel_for_circle_drag",
                return_value="todo") as minimize_active, \
                mock.patch.object(
                    at, "restore_circle_drag_panel",
                    return_value=True) as restore_active:
            overlay.mouseMoveEvent(FakeMouseEvent(left_drop))
            check("starting a circle drag temporarily minimizes the active panel",
                  overlay._dragged and minimize_active.call_count == 1)
            overlay.mouseReleaseEvent(FakeMouseEvent(left_drop))
            app.processEvents()
            check("dropping on the left docks the circle in the top-left corner",
                  overlay.x() == bounds.left() + ov.MARGIN_RIGHT
                  and overlay.y() == bounds.top() + ov.MARGIN_TOP)
            deadline = time.time() + 0.5
            while time.time() < deadline and restore_active.call_count == 0:
                app.processEvents()
                time.sleep(0.01)
            check("releasing the circle restores the panel that was minimized",
                  restore_active.call_args == mock.call("todo"))

        saved_stack = list(at._MINIMIZED_STACK)
        at._MINIMIZED_STACK[:] = ["todo", "ide"]
        repositioned = []
        try:
            with mock.patch.object(
                    at._AGENT_HOST, "reposition_pill",
                    side_effect=lambda key, slot: repositioned.append((key, slot))):
                overlay.move(bounds.left() + 30, bounds.top() + 30)
                deadline = time.time() + 0.5
                while time.time() < deadline and len(repositioned) < 2:
                    app.processEvents()
                    time.sleep(0.01)
            check("moving the circle repositions every minimized child pill",
                  repositioned == [("todo", 0), ("ide", 1)])
        finally:
            at._MINIMIZED_STACK[:] = saved_stack
    finally:
        overlay.close()
        overlay.deleteLater()
        app.processEvents()


# ---------------------------------------------------------------------
# Part 4: the IDE's open/close animation -- the Chat panel's, in QML.
# ---------------------------------------------------------------------
class FakeHostWithCircle:
    def __init__(self, rect):
        self._rect = rect

    def get_circle_rect(self):
        return self._rect

    def ask(self, text, on_done):
        on_done(True, "ok")

    def on_ide_closed(self):
        pass


def pump(app, ms, step=15):
    end = time.time() + ms / 1000.0
    while time.time() < end:
        if not app.is_alive():
            return
        app.process_events()
        time.sleep(step / 1000.0)


def _frame(app):
    from PySide6.QtQuick import QQuickItem
    return app._win.findChild(QQuickItem, "ideFrame")


def _sample_open(app, ms=500):
    """(window rects seen, frame opacities seen) while the open plays."""
    rects, opacities = set(), []
    frame = _frame(app)
    end = time.time() + ms / 1000.0
    while time.time() < end:
        app.process_events()
        rects.add(app.window_rect())
        opacities.append(round(frame.opacity(), 3))
        time.sleep(0.01)
    return rects, opacities


def check_open_animation_like_chat(agent_controlled, label):
    d = tempfile.mkdtemp(prefix="friday-anim-")
    host = FakeHostWithCircle((40.0, 40.0, 56.0)) if agent_controlled else None
    app = ide_mod.IDEApp(d, agent_controlled=agent_controlled, agent_host=host)
    try:
        frame = _frame(app)
        check(f"{label}: Main.qml has the animated frame (ideFrame)", frame is not None)
        if frame is None:
            return
        check(f"{label}: open animation is running right after construction",
              app._anim == "open")
        check(f"{label}: content starts transparent and slightly scaled down "
              "(like Chat's reveal)",
              frame.opacity() < 0.05 and abs(frame.scale() - 0.97) < 0.005)
        first = app.window_rect()
        rects, opacities = _sample_open(app)
        _x, _y, final_w, final_h = app._final_geom
        check(f"{label}: window is at its real size from the first frame "
              "(no tiny-square start)",
              first[2] >= 400 and first[3] >= 300)
        check(f"{label}: window geometry never changes while the open plays",
              rects == {first})
        check(f"{label}: content ends fully shown (opacity 1, scale 1)",
              abs(frame.opacity() - 1) < 1e-6 and abs(frame.scale() - 1) < 1e-6)
        check(f"{label}: animation state is cleared once it settles",
              app._anim is None and app._anim_done is None)
        check(f"{label}: Main.qml exposes reveal/animatedHide/animatedClose/settle",
              all(app._win.metaObject().indexOfMethod(m + "()") >= 0
                  for m in ("reveal", "animatedHide", "animatedClose", "settle")))
    finally:
        if alive(app):
            app.destroy()
            pump(app, 50)


def check_close_animation_delays_then_destroys():
    d = tempfile.mkdtemp(prefix="friday-anim-close-")
    host = FakeHostWithCircle((40.0, 40.0, 56.0))
    app = ide_mod.IDEApp(d, agent_controlled=True, agent_host=host)
    try:
        pump(app, 450)  # let the open animation finish first
        rect = app.window_rect()
        app.close_window()
        check("window is not destroyed the instant close_window() returns "
              "(it fades out first)", alive(app) and app._anim == "close")
        check("close keeps the window geometry (only the content animates)",
              app.window_rect() == rect)
        pump(app, 600)
        check("window is actually destroyed once the close animation settles",
              not alive(app))
    finally:
        if alive(app):
            app.destroy()


def check_close_without_animation():
    """Friday closing a whole workspace group must be synchronous."""
    d = tempfile.mkdtemp(prefix="friday-anim-now-")
    app = ide_mod.IDEApp(d, agent_controlled=True,
                         agent_host=FakeHostWithCircle(None))
    pump(app, 100)
    app.close_window(animate=False)
    check("close_window(animate=False) destroys immediately", not alive(app))
    pump(app, 50)


def check_minimize_and_restore_keep_geometry():
    d = tempfile.mkdtemp(prefix="friday-anim-pill-")
    host = FakeHostWithCircle((960.0, 60.0, 48.0))
    host.get_pill_slot = lambda key: 0
    app = ide_mod.IDEApp(d, agent_controlled=True, agent_host=host)
    try:
        pump(app, 450)
        rect = app.window_rect()
        app.minimize_to_pill()
        check("minimize plays the hide animation (no geometry collapse)",
              app._anim == "hide" and app.window_rect() == rect)
        pump(app, 500)
        check("after the hide animation the window is hidden and a pill shows",
              not app.is_window_visible() and app._pill is not None)
        app.restore_from_pill(assign_slot=False)
        check("restore shows the window at its old size and plays the open "
              "animation", app.is_window_visible() and app._anim == "open"
              and app.window_rect() == rect)
        rects, _ops = _sample_open(app, 450)
        check("restore never resizes the window mid-animation", rects == {rect})
        check("restore settles fully shown",
              abs(_frame(app).opacity() - 1) < 1e-6)
    finally:
        if alive(app):
            app.destroy()
            pump(app, 50)


def main():
    check_dead_docking_code_is_gone()
    check_get_circle_rect_math()
    check_real_circle_stays_put()
    check_open_animation_like_chat(True, "agent-controlled")
    check_open_animation_like_chat(False, "standalone")
    check_close_animation_delays_then_destroys()
    check_close_without_animation()
    check_minimize_and_restore_keep_geometry()

    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.stdout.flush()
    os._exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
