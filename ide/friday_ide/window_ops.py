"""Minimize-to-pill under Friday's circle, the open/hide/close animation,
and the multi-workspace hooks (WindowMixin).

The animation is the Chat panel's, run entirely in QML (Main.qml): the
window is placed at its real size first and only the content animates --
opacity 0 -> 1 and scale 0.97 -> 1 on the way in (200/260 ms, OutCubic),
back to 0 / 0.97 on the way out (150 ms, InCubic). Animators run on the
scene-graph render thread, so nothing is re-laid out mid-animation. (The
old approach resized the real window every frame from a tiny square at
Friday's circle -- every QML layout reflowed at each step, which is what
made the open look glitchy.)"""
import os
import subprocess
import sys

from PySide6.QtCore import QMetaObject, QRect, QTimer
from shiboken6 import isValid as shiboken_valid

OPEN_MS = 260        # Main.qml openAnim (opacity 200 ms + scale 260 ms)
HIDE_MS = 150        # Main.qml hideAnim / closeAnim
ANIM_MS = OPEN_MS
_QML_METHOD = {"open": "reveal", "hide": "animatedHide", "close": "animatedClose"}


class WindowMixin:
    def _init_window_ops(self):
        self._anim = None              # "open" / "hide" / "close" while running
        self._anim_done = None
        self._anim_token = 0
        self._pre_minimize_geom = None
        self._stop_hooks.append(self._destroy_pill)
        self._taskbar_minimized = False

    def _wire_window_ops(self):
        """Called by _build_window once the QML window exists."""
        self._hide_from_taskbar()
        self.run_later(100, self._hide_from_taskbar)   # Windows settles styles late
        self._win.windowStateChanged.connect(self._on_window_state)

    # ---- taskbar law -------------------------------------------------------
    def _hide_from_taskbar(self):
        """Keep Friday's workspace window OFF the OS taskbar, the same rule
        every other Friday panel follows (Qt.Tool = no taskbar button and
        no Alt-Tab entry; on Windows Qt maps it to WS_EX_TOOLWINDOW).
        Standalone IDE runs (launch_ide.py, no Friday) keep a normal
        taskbar window -- otherwise there'd be no way back to it."""
        from PySide6.QtCore import Qt
        win = getattr(self, "_win", None)
        if win is None or not self.agent_controlled:
            return
        flags = win.flags()
        if flags & Qt.Tool == Qt.Tool:
            return
        win.setFlags((flags & ~Qt.Window) | Qt.Tool | Qt.FramelessWindowHint)

    def _show_on_taskbar(self):
        from PySide6.QtCore import Qt
        win = self._win
        flags = win.flags()
        if flags & Qt.Tool == Qt.Tool:
            win.setFlags((flags & ~Qt.Tool) | Qt.Window | Qt.FramelessWindowHint)

    def _on_window_state(self, state):
        from PySide6.QtCore import Qt
        if getattr(self, "_minimizing_now", False):
            return
        if self._taskbar_minimized and not (state & Qt.WindowMinimized):
            self._taskbar_minimized = False
            self.run_later(0, self._rehide_if_restored)

    def _rehide_if_restored(self):
        from PySide6.QtCore import Qt
        if self._win is not None and not (self._win.windowState() & Qt.WindowMinimized):
            self._hide_from_taskbar()

    # ---- geometry helpers (physical px <-> Qt logical) --------------------
    def _circle_pop_origin(self):
        """(x, y, size) physical-px square on Friday's circle, or None."""
        if not self.agent_controlled or self._agent_host is None:
            return None
        try:
            rect = self._agent_host.get_circle_rect()
        except Exception:  # noqa: BLE001
            rect = None
        if not rect:
            return None
        try:
            cx, cy, diameter = rect
            size = max(24, int(diameter))
            return (int(cx - size / 2), int(cy - size / 2), size)
        except Exception:  # noqa: BLE001
            return None

    def _logical_rect(self, x, y, w, h):
        import qt_panel_bridge as bridge
        return QRect(*[int(v) for v in bridge.to_logical(x, y, w, h)])

    # ---- the QML animation (Main.qml reveal / animatedHide / animatedClose)
    def _play(self, kind, done=None):
        """Run one of Main.qml's animations; done() runs once it finishes.
        A timer backs up QML's completion call, so a window that never
        gets painted (minimised, off-screen) can't strand the callback."""
        self._anim_token += 1
        token = self._anim_token
        self._anim = kind
        self._anim_done = done
        if not self._alive or not shiboken_valid(self._win):
            self._anim_finished(kind, token)
            return
        if kind == "open":
            self._win.setOpacity(self._st.get("opacity", 1.0))
        QMetaObject.invokeMethod(self._win, _QML_METHOD[kind])
        wait = (OPEN_MS if kind == "open" else HIDE_MS) + 350
        QTimer.singleShot(wait, self, lambda: self._anim_finished(kind, token))

    def _window_anim_done(self, kind):
        """Main.qml: an animation reached its end. Called from inside a QML
        ScriptAction, so the follow-up (which may destroy the window and
        its engine) runs on the next event-loop turn, never re-entrantly."""
        token = self._anim_token
        QTimer.singleShot(0, self, lambda: self._anim_finished(kind, token))

    def _anim_finished(self, kind, token):
        if token != self._anim_token or self._anim != kind:
            return                      # superseded or cancelled meanwhile
        self._anim = None
        done, self._anim_done = self._anim_done, None
        if done is not None:
            done()

    def _cancel_anim(self):
        """Drop an in-flight animation WITHOUT running its done callback
        and snap the content to fully shown."""
        if self._anim == "hide":
            # a minimize that never reached its pill: it's not minimizing
            # any more, so the next minimize_to_pill() must be allowed
            self._workspace_minimizing = False
        self._anim_token += 1
        self._anim = None
        self._anim_done = None
        if self._alive and shiboken_valid(self._win):
            QMetaObject.invokeMethod(self._win, "settle")

    def reveal_window(self):
        """Show the window with the Chat panel's open animation."""
        self._play("open")

    def _geom_tuple(self):
        """Current geometry in physical px (what agent_tools stores)."""
        g = self._win.geometry()
        try:
            dpr = float(self._win.screen().devicePixelRatio()) or 1.0
        except Exception:  # noqa: BLE001
            dpr = 1.0
        return (int(g.x() * dpr), int(g.y() * dpr), int(g.width() * dpr), int(g.height() * dpr))

    # ---- minimize / restore ----------------------------------------------
    def minimize_window(self):
        """Plain OS minimize. A tool window has no taskbar button to come
        back from, so it gets a temporary one while minimized; the
        restore drops it again (_on_window_state)."""
        self._minimizing_now = True
        try:
            if self.agent_controlled:
                self._taskbar_minimized = True
                self._show_on_taskbar()
                self._win.show()
            self._win.showMinimized()
        finally:
            self._minimizing_now = False

    def minimize_to_pill(self):
        if self._pill is not None or self._workspace_hidden or self._workspace_minimizing:
            return
        origin = self._circle_pop_origin()
        if origin is None:
            self.minimize_window()
            return
        self._workspace_minimizing = True
        self._pre_minimize_geom = self._geom_tuple()
        if self._st.get("maximized"):
            self._win.showNormal()
            self._set(maximized=False)
        def collapsed():
            self._win.setVisible(False)
            self._show_pill()
        self._play("hide", collapsed)

    def _show_pill(self):
        from friday_overlay.pills import MinimizedPill
        origin = self._circle_pop_origin()
        if origin is None:
            self._workspace_minimizing = False
            self._workspace_hidden = False
            self.show_window()
            return
        cx, cy = origin[0] + origin[2] / 2, origin[1] + origin[2]
        slot = 0
        if self._agent_host is not None:
            try:
                slot = self._agent_host.get_pill_slot("ide")
            except Exception:  # noqa: BLE001
                slot = 0
        self._workspace_minimizing = False
        self._workspace_hidden = True
        self._pill = MinimizedPill(
            self, label=self.workspace_display_name(), agent_host=self._agent_host,
            circle_bottom=(cx, cy + slot * MinimizedPill.STACK_STEP),
            on_restore=self.restore_from_pill, slot=slot)
        self._pill.set_status(self._panel_status)
        self._set(minimizedToPill=True)
        if self._agent_host is not None:
            try:
                self._agent_host.register_workspace_pill(self, self._pill)
            except Exception:  # noqa: BLE001
                pass

    def reposition_pill_to_slot(self, slot_index):
        from friday_overlay.pills import MinimizedPill
        pill = self._pill
        origin = self._circle_pop_origin()
        if pill is None or origin is None:
            return
        cx, cy = origin[0] + origin[2] / 2, origin[1] + origin[2]
        pill.reposition((cx, cy + slot_index * MinimizedPill.STACK_STEP), slot=slot_index)

    def _notify_agent_restored(self):
        cb = self._agent_restore_notify
        if cb is not None:
            try:
                cb()
            except Exception:  # noqa: BLE001
                pass

    def restore_from_pill(self, assign_slot=True):
        pill = self._pill
        if pill is None:
            return ""
        note = ""
        host = self._agent_host
        get_placement = getattr(host, "get_panel_placement", None) if assign_slot and host else None
        if get_placement is not None:
            try:
                bounds, _maxed, note = get_placement("ide")
                if bounds is not None:
                    self._pre_minimize_geom = tuple(bounds)
            except Exception:  # noqa: BLE001
                pass
        self._pill = None
        self._workspace_hidden = False
        self._workspace_minimizing = False
        self._set(minimizedToPill=False)
        try:
            pill.destroy()
        except Exception:  # noqa: BLE001
            pass
        if host is not None:
            try:
                for key, idx in host.release_pill_slot("ide"):
                    host.reposition_pill(key, idx)
            except Exception:  # noqa: BLE001
                pass
        end = (self._logical_rect(*self._pre_minimize_geom) if self._pre_minimize_geom
               else self._win.geometry())
        self._win.setGeometry(end)       # real size first, then animate in
        self.reveal_window()
        self._notify_agent_restored()
        return note

    def _destroy_pill(self):
        pill, self._pill = self._pill, None
        if pill is not None:
            try:
                pill.destroy()
            except Exception:  # noqa: BLE001
                pass

    # ---- workspaces -------------------------------------------------------
    def new_workspace_window(self):
        """Save current edits, tuck this workspace under Friday's circle and
        open a second Friday-managed workspace window. A standalone IDE
        (no Friday) launches an independent launch_ide.py process instead.
        Returns False if a Save As was cancelled (nothing opens then)."""
        host = self._agent_host
        if host is not None:
            try:
                if not host.can_open_workspace_window():
                    self.panel_error("Friday supports up to two workspace windows for now.")
                    return False
            except Exception:  # noqa: BLE001
                pass

        def after_save(ok):
            if not ok:
                return False
            return self._open_new_workspace(host)
        result = self.save_all_then(after_save)
        return True if result is None else result   # None = dialog still open

    def _open_new_workspace(self, host):
        if host is not None:
            self.minimize_to_pill()
            # let the circle-to-pill animation finish before the second root
            self.run_later(HIDE_MS + 190, lambda: self._host_open_workspace(host))
            return True
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        launcher = os.path.join(root, "launch_ide.py")
        if not os.path.isfile(launcher):
            self.panel_error(f"Could not find Friday's IDE launcher:\n{launcher}")
            return False
        executable, flags = sys.executable, 0
        if os.name == "nt":
            pythonw = os.path.join(os.path.dirname(executable), "pythonw.exe")
            if os.path.isfile(pythonw):
                executable = pythonw   # no console flash beside the new window
            flags = (getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                     | getattr(subprocess, "DETACHED_PROCESS", 0))
        try:
            subprocess.Popen([executable, launcher, "--no-chat"], cwd=root,
                             close_fds=True, creationflags=flags)
            return True
        except Exception as exc:  # noqa: BLE001
            self.panel_error(f"Could not open a fresh IDE window:\n{exc}")
            return False

    def _host_open_workspace(self, host):
        try:
            host.open_workspace_window(self)
        except Exception as exc:  # noqa: BLE001
            self.panel_error(f"Could not open the new workspace: {exc}")
