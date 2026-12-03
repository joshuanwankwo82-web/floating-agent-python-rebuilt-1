"""Test-only native apps for the dormant real-OS-window machinery.

Chrome and Calculator were removed from Friday's panels (web work runs in
his own Browser panel), so no entry in app_panels.KNOWN_APPS launches a
native process any more. The generic plumbing for one (launch, find the
window, embed it in a Friday frame, OS-minimize it) is still in
app_panels/window_backend, and these suites keep exercising it through
Fake launchers -- so they register two stand-in native apps here, under
the old names, purely inside the test process:

  - "chrome":     a plain separate native window (never embedded)
  - "calculator": an embeddable native window

It also registers "scratchpad", a small Friday-drawn Tk custom panel (the
shared conversation_panels chrome). Notepad used to be the suites'
everyday custom panel; it was replaced by the QML To-do panel, which
needs Friday's Qt app, so the Tk-host window-management checks use this
stand-in instead.

Nothing here touches the real Friday app.
"""
import app_panels as ap

_SCRATCH = {"label": "Scratchpad", "aliases": ("scratchpad", "scratch pad", "scratch")}


def _scratch_class():
    import conversation_panels

    class ScratchPanel(conversation_panels._TextBoxPanel):
        """Test-only custom Tk panel (258x124 default, like every panel)."""
        PANEL_TITLE = "Scratchpad"
        EMPTY_STATE_TITLE = "Scratchpad"
        EMPTY_STATE_TEXT = "A test stand-in panel."

        def __init__(self, master, on_minimize, on_close, corner_index=0,
                     initial_content=None, bounds=None):
            super().__init__(master, on_minimize, on_close, corner_index,
                             initial_content, bounds)
            self.initial_content = initial_content

        # the manager's maximize/slot/restore protocol (the same three
        # methods the real Tk panels define)
        # Geometry is applied "firmly" (set, idle pass, set again) like
        # app_panels' Tk panels, so a read straight afterwards is exact.
        def _firm(self, geom):
            self.geometry(geom)
            self.update_idletasks()
            self.geometry(geom)
            self.update_idletasks()

        def maximize_to(self, x, y, width, height):
            self._firm(f"{width}x{height}+{x}+{y}")
            self.is_maximized = True

        def move_to_slot(self, x, y, width, height):
            self._firm(f"{width}x{height}+{x}+{y}")
            self.is_maximized = False

        def restore_default(self):
            self.restore_default_geometry()
            self.update_idletasks()

    return ScratchPanel


ScratchPanel = None

_NATIVE = {
    "chrome": {"label": "Chrome", "aliases": ("chrome",), "title_hint": "chrome"},
    "calculator": {"label": "Calculator", "aliases": ("calculator", "calc"),
                   "title_hint": "calculator"},
}


def install():
    global ScratchPanel
    for key, meta in _NATIVE.items():
        ap.KNOWN_APPS.setdefault(key, dict(meta))
    ap.EMBEDDABLE_APPS.add("calculator")
    if ScratchPanel is None:
        ScratchPanel = _scratch_class()
    ap.KNOWN_APPS.setdefault("scratchpad", dict(_SCRATCH))
    ap.CUSTOM_PANEL_APPS.add("scratchpad")
    ap._CUSTOM_PANEL_CLASSES["scratchpad"] = ScratchPanel


def uninstall():
    for key in _NATIVE:
        ap.KNOWN_APPS.pop(key, None)
    ap.EMBEDDABLE_APPS.discard("calculator")
    ap.KNOWN_APPS.pop("scratchpad", None)
    ap.CUSTOM_PANEL_APPS.discard("scratchpad")
    ap._CUSTOM_PANEL_CLASSES.pop("scratchpad", None)
