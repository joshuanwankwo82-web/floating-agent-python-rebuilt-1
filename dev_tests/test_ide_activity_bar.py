"""Task 28 sub-requirement (a) coverage: the Activity Bar (the narrow
icon rail along the window's left edge) and the Source Control sidebar
view it exposes.

Every view the Activity Bar switches to (Explorer, Search, Source
Control, Run and Debug, Extensions) already existed in SideBar before
this; this only gives them a visible way in, matching the reference
screenshot's layout, using nothing invented for the occasion. Also
covers the Source Control view actually listing real git changes (with
the same M/C badges Explorer shows) and the "Initialize Repository"
button, which used to be inert dead code and now really runs `git init`.

Ported to the QML IDE: the rail, the Source Control rows and the
Initialize button are found in the live QML scene and clicked with real
mouse events (QTest), on the real Qt event loop.

Requires a display:
    DISPLAY=:99 python3 dev_tests/test_ide_activity_bar.py
"""

import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def items(app):
    """Every visible item of the window's QML scene (GUI thread)."""
    out = []

    def walk(item):
        if not item.isVisible():
            return
        out.append(item)
        for child in item.childItems():
            walk(child)
    walk(app._win.contentItem())
    return out


def texts(app, inside=None):
    out = []
    for it in items(app):
        t = it.property("text")
        if isinstance(t, str) and t:
            out.append(t)
    return out


def click(app, item):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest
    c = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))
    app.process_events()


def rail_button(app, icon):
    for it in items(app):
        if it.property("icon") == icon and (it.property("tip") or "") and it.x() >= 0 \
                and it.mapToScene(it.position()).x() < 50:
            return it
    return None


def main():
    import agent_tools as at
    on = at._run_on_main
    msg = at.agent_mode_on()
    check("agent_mode_on() succeeded", "Agent Mode is on" in msg)
    app = at._ide_app
    time.sleep(0.4)

    rail = {"explorer": "files", "search": "search", "git": "git",
            "run": "debug", "extensions": "extensions"}
    found = on(lambda: {m: rail_button(app, ic) is not None for m, ic in rail.items()})
    check("activity bar has one button per sidebar view", all(found.values()))

    for mode in ("search", "git", "run", "extensions", "explorer"):
        def _click(m=mode):
            if app._st["sidebarMode"] == m and app._st["sidebarVisible"]:
                app.show_sidebar_mode("explorer" if m != "explorer" else "search")
                app.process_events()
            click(app, rail_button(app, rail[m]))
            time.sleep(0.05)
            app.process_events()
            btns = {k: rail_button(app, ic) for k, ic in rail.items()}
            return app.sidebar_mode, {k: bool(b.property("active")) for k, b in btns.items()}
        got, active = on(_click)
        check(f"clicking the {mode} icon switches SideBar to {mode}", got == mode)
        check(f"the {mode} icon lights up (and only it)",
              active[mode] and not any(v for k, v in active.items() if k != mode))

    # ---- Source Control: no repo yet -> Initialize Repository ----
    plain_dir = tempfile.mkdtemp(prefix="friday-actbar-")

    def show_git_on(d):
        app.set_root(d)
        app.show_sidebar_mode("explorer")
        app.show_sidebar_mode("git")
        app.process_events()
        return texts(app)
    before = on(lambda: show_git_on(plain_dir))
    check("fresh folder has no .git yet", not os.path.isdir(os.path.join(plain_dir, ".git")))
    check("Source Control view offers to Initialize Repository",
          "Initialize Repository" in before)

    def click_init():
        btn = next(it for it in items(app) if it.property("text") == "Initialize Repository")
        click(app, btn)
    on(click_init)
    time.sleep(0.4)
    check("clicking Initialize Repository really runs `git init`",
          os.path.isdir(os.path.join(plain_dir, ".git")))

    # ---- Source Control: a real repo with real changes ----
    repo = tempfile.mkdtemp(prefix="friday-actbar-repo-")
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "friday@example.com")
    git(repo, "config", "user.name", "Friday Test")
    os.makedirs(os.path.join(repo, "src"))
    with open(os.path.join(repo, "src", "main.py"), "w") as fh:
        fh.write("print('hi')\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "baseline")
    with open(os.path.join(repo, "src", "main.py"), "w") as fh:
        fh.write("print('hi there')\n")
    with open(os.path.join(repo, "src", "new_feature.py"), "w") as fh:
        fh.write("x = 1\n")
    on(lambda: show_git_on(repo))
    time.sleep(0.3)
    rows = on(lambda: [(r["rel"].replace("\\", "/"), r["code"]) for r in app.changesModel.rows])
    shown = on(lambda: texts(app))
    check("Source Control view lists the modified file",
          ("src/main.py", "M") in rows and "main.py" in shown)
    check("Source Control view lists the newly created file",
          any(r == "src/new_feature.py" for r, _ in rows) and "new_feature.py" in shown)
    check("Source Control view shows a change count heading",
          any(t.startswith("CHANGES") for t in shown))

    def click_row():
        lbl = next(it for it in items(app) if it.property("text") == "main.py")
        click(app, lbl)
        buf = app.current_buffer()
        return bool(buf and buf.get("path", "").endswith(os.path.join("src", "main.py")))
    check("clicking a Source Control row opens that file in the editor", on(click_row))

    off_msg = at.agent_mode_off()
    check("agent_mode_off() succeeded", "off" in off_msg.lower() or "closed" in off_msg.lower())
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    return 1 if n_fail else 0


if __name__ == "__main__":
    from _qt_harness import run_in_worker
    run_in_worker(main)
