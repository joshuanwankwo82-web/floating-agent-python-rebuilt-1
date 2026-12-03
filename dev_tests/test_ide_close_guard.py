"""Regression/behavior test for: the IDE's titlebar behaves like every
other Friday panel -- minimize tucks it into the pill under the circle,
there is no maximize button (Chat-panel chrome), and the X button REALLY closes it.

History: an older guard made the close/maximize glyphs inert
placeholders while Friday drove the IDE (agent_controlled) -- "the
window opens/closes only by Friday". Explicitly superseded by user
decision ("IT SHOULD BEHAVE LIKE OTHER PANELS - FOR MINIMIZE AND X FOR
CLOSE PANEL"): human close paths (the titlebar X, Alt+F4, File > Exit)
are REAL close paths again. The one safeguard every close path keeps is
close_window()'s unsaved-changes prompt, and destroy() still tells
Friday via agent_host.on_ide_closed() so its tracked IDE state can't go
stale after a human close.

Kept in the persisted workspace (not /tmp) so it survives a fresh
sandbox session.

Ported to the QML IDE (TitleBar.qml / Main.qml onClosing).

Run with:
    DISPLAY=:99 python3 dev_tests/test_ide_close_guard.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "ide"))
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

import friday_theme  # noqa: E402
friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))
import ide as ide_mod  # noqa: E402

QML = os.path.join(ROOT, "ide", "friday_ide", "qml")
CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def alive(app):
    return bool(app.is_alive())


def pump(app, seconds=0.25):
    end = time.time() + seconds
    while time.time() < end:
        app.process_events()
        time.sleep(0.01)


class _HostSpy:
    """Minimal stand-in for agent_tools._AgentHost."""

    def __init__(self):
        self.closed_calls = 0

    def on_ide_closed(self, *_):
        self.closed_calls += 1


def main():
    titlebar = open(os.path.join(QML, "TitleBar.qml"), encoding="utf-8").read()
    main_qml = open(os.path.join(QML, "Main.qml"), encoding="utf-8").read()
    menus = open(os.path.join(ROOT, "ide", "friday_ide", "menus.py"), encoding="utf-8").read()

    # 1. The titlebar carries REAL working buttons -- not placeholders.
    check("titlebar minimize button tucks the window into the pill",
          'act: "minimize_to_pill"' in titlebar)
    check("titlebar has no maximize button (same chrome as the Chat panel)",
          "toggle_maximize" not in titlebar and '"max"' not in titlebar)
    check("titlebar X button really binds close_window (a REAL close)",
          'act: "close_window"' in titlebar)
    check("File > Exit is wired through _human_requested_close",
          '("Exit", "", "_human_requested_close")' in menus)
    check("Alt+F4 / the OS close goes through the same guarded path",
          'ide.call("_human_requested_close", [])' in main_qml
          and "close.accepted = false" in main_qml)

    # 2. Agent-controlled: a human close really closes it, and Friday is told.
    host = _HostSpy()
    app = ide_mod.IDEApp(tempfile.mkdtemp(prefix="friday-close-btns-"),
                         agent_controlled=True, agent_host=host)
    pump(app)
    app._win.close()          # exactly what Alt+F4 / WM_DELETE_WINDOW does
    pump(app)
    check("agent-controlled: Alt+F4/WM_DELETE_WINDOW really closes it", not alive(app))
    check("...and Friday is told via on_ide_closed()", host.closed_calls == 1)

    # 3. The X button path, same notification.
    host2 = _HostSpy()
    app2 = ide_mod.IDEApp(tempfile.mkdtemp(prefix="friday-close-x-"),
                          agent_controlled=True, agent_host=host2)
    pump(app2)
    app2.close_window()
    pump(app2)
    check("agent-controlled: close_window() (the X button) really closes it", not alive(app2))
    check("...and that path notifies Friday too", host2.closed_calls == 1)

    # 4. Unsaved edits: Alt+F4 must ASK first, never silently drop them.
    d4 = tempfile.mkdtemp(prefix="friday-close-dirty-")
    path = os.path.join(d4, "a.txt")
    with open(path, "w") as fh:
        fh.write("one")
    app4 = ide_mod.IDEApp(d4, agent_controlled=True, agent_host=_HostSpy())
    pump(app4)
    app4.open_file(path)
    app4.insert_text(at="end", text=" two")
    app4.mark_dirty()
    asked = []
    app4._ask = lambda kind, cb, **kw: asked.append((kind, cb))
    app4._win.close()
    pump(app4)
    check("Alt+F4 with unsaved edits asks first (window stays open)",
          alive(app4) and asked and asked[0][0] == "unsaved")
    asked[0][1]("save")
    pump(app4)
    check("...choosing Save writes the file and then closes",
          not alive(app4) and open(path).read() == "one two")

    # 5. Standalone: closes normally through the same handler.
    app3 = ide_mod.IDEApp(tempfile.mkdtemp(prefix="friday-close-standalone-"),
                          agent_controlled=False)
    pump(app3)
    app3._human_requested_close()
    pump(app3)
    check("standalone: File > Exit / Alt+F4 closes normally", not alive(app3))

    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    sys.stdout.flush()
    os._exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
