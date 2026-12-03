"""Regression test for the right-side "Friday AI Chat" panel inside ide.py: it
should only appear when the IDE is agent-controlled (docked into
self.body next to the editor, not the bottom "Friday CHAT" tab the IDE used
to have -- that was replaced entirely by this panel), should exist
instead of (not alongside) any such bottom tab, and a message typed into
it should round-trip through app._agent_host.ask() (a fake stand-in for
Friday's real AI brain here) and land back in the panel as bubbles.

Friday and the IDE are one process now (Task 23), so there's no chat socket
left to fake out -- ChatSidePanel._send() calls self.app._agent_host.ask(
text, on_done) directly, exactly as agent_overlay.py's real _ide_chat_ask
does in production. FakeAgentHost below plays that part, replying from a
real background thread (same as a real AI call would finish on Friday's own
worker thread) so this still genuinely exercises the self.after(0, ...)
cross-thread marshaling inside ChatSidePanel._send's on_done callback.

Requires a display (Tkinter) and must drive a REAL app.mainloop() (not
manual .update() polling) for that same reason -- the Tcl interpreter
needs to actually be inside its event loop to safely marshal a
cross-thread after(0, ...) call, exactly like production.

Ported to the QML IDE: messages are read from IDEApp.chatModel (what
ChatSidePanel.qml renders) and the test runs on the real Qt event loop.

Run with:  DISPLAY=:99 python3 dev_tests/test_ide_chat_panel.py
"""

import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ide"))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

import friday_theme  # noqa: E402
import tempfile  # noqa: E402
friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def bubble_texts(app):
    return [r["text"] for r in app.chatModel.rows]


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.process_events()
        time.sleep(0.01)


class FakeAgentHost:
    """Replies "echo: <text>" from a genuine background thread, the same
    shape as a real AI call finishing on Friday's worker thread."""

    def __init__(self):
        self.asked = []
        self.notify_handler = None

    def ask(self, text, on_done):
        self.asked.append(text)

        def worker():
            time.sleep(0.05)
            on_done(True, f"echo: {text}")
        threading.Thread(target=worker, daemon=True).start()

    def register_ide_chat_notify(self, handler):
        self.notify_handler = handler

    def on_ide_closed(self, *_):
        pass


def run_agent_controlled_case(ide_mod):
    host = FakeAgentHost()
    app = ide_mod.IDEApp(None, agent_controlled=True, agent_host=host)
    pump(app, 0.3)
    check("chat side panel exists when agent-controlled", app.chat_panel is not None)
    check("chat side panel is shown docked beside the editor",
          app._st["chatVisible"] is True)
    check("bottom panel still defaults to TERMINAL", app._st["panelTab"] == "terminal")
    check("typing + Send round-trips through the host",
          app.chat_submit("hello there") is not False)
    pump(app, 1.0)
    check("the fake host actually received the message", host.asked == ["hello there"])
    texts = bubble_texts(app)
    check("your message appears in the scrollback", any("hello there" == t for t in texts))
    check("Friday's reply appears in the scrollback",
          any("echo: hello there" in t for t in texts))
    check("the 'thinking' bubble was replaced (nothing left pending)",
          not any(r["pending"] for r in app.chatModel.rows) and not app._st["chatPending"])
    check("the chat panel registered a proactive-notify handler", host.notify_handler is not None)
    host.notify_handler("No reply within 2 minutes -- going with SQLite, proceeding.")
    pump(app, 0.3)
    check("a proactively-notified message shows up as its own new 'friday' bubble",
          any("going with SQLite, proceeding" in r["text"] and r["role"] == "friday"
              for r in app.chatModel.rows))
    app.destroy()


def run_no_host_case(ide_mod):
    app = ide_mod.IDEApp(None, agent_controlled=True, agent_host=None)
    pump(app, 0.2)
    app.chat_submit("hello")
    pump(app, 0.3)
    check("a clear error shows when no agent_host is wired up",
          any("chat channel isn't available" in t for t in bubble_texts(app)))
    app.destroy()


def run_standalone_case(ide_mod):
    app = ide_mod.IDEApp(None, agent_controlled=False)
    pump(app, 0.2)
    check("no chat side panel in a standalone run", app.chat_panel is None)
    check("TERMINAL is still the default tab standalone", app._st["panelTab"] == "terminal")
    app.destroy()


def main():
    import ide as ide_mod
    run_agent_controlled_case(ide_mod)
    run_no_host_case(ide_mod)
    run_standalone_case(ide_mod)
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.stdout.flush()
    os._exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
