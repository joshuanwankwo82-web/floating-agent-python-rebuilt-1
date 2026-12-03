"""The IDE must stay OFF the OS taskbar -- the same taskbar law the other
panels already obey.

Inside Friday the QML workspace window is a Qt.Tool window (Qt maps that
to WS_EX_TOOLWINDOW on Windows: no taskbar button, no Alt-Tab entry),
exactly like the chat/settings/browser panels. A plain OS minimize gives
it a temporary taskbar button (otherwise there is nothing to restore it
from) and the restore drops it again. A standalone IDE (launch_ide.py,
no Friday) keeps a normal taskbar window.

    DISPLAY=:99 python3 dev_tests/test_ide_taskbar_hidden.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "ide"))
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def pump(app, seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.process_events()
        time.sleep(0.01)


def main():
    import friday_theme
    friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))
    from PySide6.QtCore import Qt
    import ide as ide_mod

    def is_tool(app):
        return app._win.flags() & Qt.Tool == Qt.Tool

    agent = ide_mod.IDEApp(tempfile.mkdtemp(), agent_controlled=True)
    pump(agent)
    check("agent-controlled workspace is a Qt.Tool window (no taskbar button)",
          is_tool(agent))
    check("...and still frameless",
          agent._win.flags() & Qt.FramelessWindowHint == Qt.FramelessWindowHint)
    ok = True
    try:
        agent._hide_from_taskbar()
        agent._hide_from_taskbar()
    except Exception:  # noqa: BLE001
        ok = False
    check("_hide_from_taskbar() is safe and repeatable", ok and is_tool(agent))

    seen = []
    agent._win.windowStateChanged.connect(lambda st: seen.append(is_tool(agent)))
    agent.minimize_window()
    flags_during = not is_tool(agent)
    pump(agent)
    # (Xvfb has no window manager, so the minimize may bounce straight back --
    # what matters is the taskbar button existed while it was minimized.)
    check("a plain minimize gives it a temporary taskbar button",
          flags_during and (not seen or seen[0] is False))
    agent._win.showNormal()
    pump(agent, 0.5)
    check("restoring drops the taskbar button again", is_tool(agent))

    agent.toggle_topmost()
    pump(agent)
    check("always-on-top keeps the tool flag", is_tool(agent) and agent._topmost)
    agent.toggle_topmost()

    standalone = ide_mod.IDEApp(tempfile.mkdtemp())
    pump(standalone)
    check("a standalone IDE keeps a normal taskbar window", not is_tool(standalone))
    standalone._hide_from_taskbar()
    check("...and _hide_from_taskbar leaves it alone", not is_tool(standalone))

    agent.destroy()
    standalone.destroy()
    fails = [c for c in CHECKS if not c[1]]
    print(f"{len(CHECKS) - len(fails)}/{len(CHECKS)} checks passed")
    sys.stdout.flush()
    os._exit(1 if fails else 0)


if __name__ == "__main__":
    main()
