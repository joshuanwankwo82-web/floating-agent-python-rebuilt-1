"""Regression test for two follow-up requests, both from the same
reference screenshot of the user's own screen:

  (a) the agent-controlled IDE window must open at the *exact* on-screen
      position/size measured from that screenshot -- expressed as
      fractions of the real screen size (not a fixed pixel size scaled
      by DPI), so it lands in the same relative spot on any monitor:
      left margin ~5.4% of screen width, top margin ~7.4% of screen
      height, width ~89.7% of screen width, height ~89.4% of screen
      height. Standalone (non agent-controlled) runs must be completely
      unaffected -- still centered on screen as before.

  (b) when Agent Mode starts with no real folder open, agent_tools.py
      auto-creates a throwaway temp directory (prefixed "friday-empty-") so
      there's somewhere real on disk to write to right away. That raw,
      meaningless temp-folder name must never be shown to the user:
      while it's still genuinely empty, the Explorer shows a rich
      VS-Code-style "no folder open" empty state (Open Folder / Clone
      Repository) instead of a one-node tree; once it's no longer empty
      (or once set_root() points elsewhere), the window title and the
      Explorer's root label fall back to a friendly "Open Folder or
      Create New Workspace" prompt instead of the raw name. A real,
      explicitly-opened folder's own name must still be shown normally.

Ported to the QML IDE: the Explorer's empty state and root label are
read from the live QML scene / IDE state instead of Tk widgets.

Kept in the persisted workspace (not /tmp) so it survives a fresh
sandbox session.

Run with:
    DISPLAY=:99 python3 dev_tests/test_ide_geometry_and_placeholder_label.py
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

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def close(app):
    try:
        app.destroy()
    except Exception:  # noqa: BLE001
        pass


def pump(app, seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.process_events()
        time.sleep(0.01)


def visible_texts(app):
    """Every visible Text/Button label in the window's QML scene."""
    out = []

    def walk(item):
        try:
            if not item.isVisible():
                return
            t = item.property("text")
            if isinstance(t, str) and t:
                out.append(t)
            t = item.property("title")
            if isinstance(t, str) and t:
                out.append(t)
            for child in item.childItems():
                walk(child)
        except RuntimeError:
            pass
    walk(app._win.contentItem())
    return out


def main():
    real_dir = tempfile.mkdtemp(prefix="geomtest-real-")
    placeholder_dir = tempfile.mkdtemp(prefix="friday-empty-")

    # ---------------- (a) exact agent-controlled geometry ----------------
    agent_app = ide_mod.IDEApp(start_dir=placeholder_dir, agent_controlled=True)
    try:
        pump(agent_app)
        sw = agent_app.screen_size()[0]
        sh = agent_app.screen_size()[1]
        x, y, w, h = agent_app._final_geom
        exp_w, exp_h = int(sw * 0.897), int(sh * 0.894)
        exp_x, exp_y = int(sw * 0.034), int(sh * 0.074)
        check("agent-controlled width matches the measured layout exactly", w == exp_w)
        check("agent-controlled height matches the measured layout exactly", h == exp_h)
        check("agent-controlled x position matches the measured layout exactly", x == exp_x)
        check("agent-controlled y position matches the measured layout exactly", y == exp_y)
        check("a real margin is left on the left edge", x > 0)
        check("a real margin is left on the top edge", y > 0)
        check("a real margin is left on the right edge", x + w < sw)
        check("a real margin is left on the bottom edge", y + h < sh)
        check("the right-side clearance exceeds the left-side clearance", sw - (x + w) > x)
    finally:
        close(agent_app)

    # ---------------- (a) standalone geometry is unaffected ----------------
    standalone_app = ide_mod.IDEApp(start_dir=real_dir, agent_controlled=False)
    try:
        pump(standalone_app)
        sw = standalone_app.screen_size()[0]
        sh = standalone_app.screen_size()[1]
        x, y, w, h = standalone_app._final_geom
        check("standalone window is still centered horizontally",
              abs((x + w / 2) - sw / 2) <= 1)
        check("standalone window is not pinned to the agent-mode exact spot",
              not (x == int(sw * 0.034) and y == int(sh * 0.074)))
    finally:
        close(standalone_app)

    # ---------------- (b) placeholder workspace label ----------------
    ph_app = ide_mod.IDEApp(start_dir=placeholder_dir, agent_controlled=True)
    try:
        pump(ph_app)
        check("workspace_display_name() hides the raw friday-empty-* temp name",
              ph_app.workspace_display_name() == "Open Folder or Create New Workspace")
        ph_app._refresh_title()
        check("window title shows the friendly prompt, not the raw temp name",
              "Open Folder or Create New Workspace" in ph_app.title()
              and os.path.basename(placeholder_dir) not in ph_app.title())

        ph_app.show_sidebar_mode("explorer")
        pump(ph_app)
        check("a genuinely empty placeholder shows the rich empty state, "
              "not a one-node tree",
              ph_app._st["noFolder"] and ph_app.tree.count == 0)
        texts = visible_texts(ph_app)
        check("empty state shows the 'NO FOLDER OPENED' header",
              any(t.upper() == "NO FOLDER OPENED" for t in texts))
        check("empty state shows the 'not yet opened a folder' message",
              "You have not yet opened a folder." in texts)
        check("empty state has an 'Open Folder' button", "Open Folder" in texts)
        check("empty state shows the clone-locally message",
              "You can clone a repository locally." in texts)
        check("empty state has a 'Clone Repository' button", "Clone Repository" in texts)
        check("empty state never leaks the raw temp folder name",
              not any(os.path.basename(placeholder_dir) in t for t in texts))

        with open(os.path.join(placeholder_dir, "hello.py"), "w") as fh:
            fh.write("print('hi')\n")
        ph_app.refresh_explorer()
        pump(ph_app)
        check("writing a file switches out of the empty state",
              not ph_app._st["noFolder"] and ph_app.tree.count >= 1)
        check("Explorer root label still hides the raw name once populated",
              ph_app._st["workspaceName"].upper() == "OPEN FOLDER OR CREATE NEW WORKSPACE")
    finally:
        close(ph_app)

    # ---------------- (b) a real, explicitly-opened folder is unaffected ----------------
    real_app = ide_mod.IDEApp(start_dir=real_dir, agent_controlled=True)
    try:
        pump(real_app)
        real_name = os.path.basename(real_dir)
        check("workspace_display_name() returns the real folder's own name",
              real_app.workspace_display_name() == real_name)
        real_app.show_sidebar_mode("explorer")
        check("Explorer root label shows the real folder's own name",
              real_app._st["workspaceName"] == real_name)
        real_app.set_root(placeholder_dir)
        check("set_root() to a friday-empty-* dir also shows the friendly prompt",
              real_app.workspace_display_name() == "Open Folder or Create New Workspace")
        real_app.set_root(real_dir)
        check("set_root() back to a real folder restores its own name",
              real_app.workspace_display_name() == real_name)
    finally:
        close(real_app)

    total = len(CHECKS)
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{total} checks passed")
    sys.stdout.flush()
    os._exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
