"""Task 28 regression coverage: the "agent activity" visualization layer
added on top of the real ide/ide.py IDEApp --

  * git-status badges (amber "M" checkbox for modified paths, green "C"
    checkbox for new/untracked paths, composited onto the existing
    hand-drawn file/folder icons)
  * the status-bar "agent status" chip
  * the Explorer-row highlight + filename typewriter used when Friday
    creates a file/folder
  * the editor-content typewriter used when Friday writes code, including
    the critical correctness guarantee that a half-typed on-screen
    animation can never be saved/run in place of the file's real,
    already-on-disk content (ide_write_file/create_file are instant on
    disk; only the on-screen "typing" catches up afterwards)

Built the same way as dev_tests/test_agent_tools_ide.py: the real QML
IDEApp via agent_tools.agent_mode_on(), the Qt event loop on the main
thread and this script on a worker -- nothing here is mocked. (The QML
Explorer marks Friday's row with a highlight instead of the old Tk
filename typewriter.)

Requires a display:
    DISPLAY=:99 python3 dev_tests/test_agent_activity_visualization.py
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


def on_ide_thread(fn):
    import agent_tools as at
    return at._run_on_main(fn)


def wait_until(pred, timeout=5.0, interval=0.03):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if on_ide_thread(pred):
            return True
        time.sleep(interval)
    return bool(on_ide_thread(pred))


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def make_git_repo():
    repo = tempfile.mkdtemp(prefix="friday-gitrepo-")
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "friday@example.com")
    git(repo, "config", "user.name", "Friday Test")
    os.makedirs(os.path.join(repo, "pkg"), exist_ok=True)
    os.makedirs(os.path.join(repo, "untouched_dir"), exist_ok=True)
    with open(os.path.join(repo, "pkg", "unchanged.py"), "w") as fh:
        fh.write("x = 1\n")
    with open(os.path.join(repo, "pkg", "to_modify.py"), "w") as fh:
        fh.write("x = 1\n")
    with open(os.path.join(repo, "untouched_dir", "also_unchanged.py"),
             "w") as fh:
        fh.write("z = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "baseline")
    return repo


def main():
    import agent_tools as at
    msg = at.agent_mode_on()
    check("agent_mode_on() succeeded", "Agent Mode is on" in msg)
    app = at._ide_app
    check("_ide_app is live", app is not None)

    # ---- 1. git status map against a REAL git repo ----
    repo = make_git_repo()
    with open(os.path.join(repo, "pkg", "to_modify.py"), "w") as fh:
        fh.write("x = 2\n")
    os.makedirs(os.path.join(repo, "new_feature"), exist_ok=True)
    with open(os.path.join(repo, "new_feature", "brand_new.py"), "w") as fh:
        fh.write("y = 1\n")

    def _set_root_and_scan():
        app.set_root(repo)
        return app.git_status_map()
    status = on_ide_thread(_set_root_and_scan)
    mod_path = os.path.normpath(os.path.join(repo, "pkg", "to_modify.py"))
    unchanged_path = os.path.normpath(os.path.join(repo, "pkg", "unchanged.py"))
    new_file_path = os.path.normpath(os.path.join(repo, "new_feature", "brand_new.py"))
    new_dir_path = os.path.normpath(os.path.join(repo, "new_feature"))
    pkg_dir_path = os.path.normpath(os.path.join(repo, "pkg"))
    untouched_dir_path = os.path.normpath(os.path.join(repo, "untouched_dir"))
    check("modified tracked file is flagged M", status.get(mod_path) == "M")
    check("unrelated tracked file has no badge", unchanged_path not in status)
    check("brand new untracked file is flagged C", status.get(new_file_path) == "C")
    check("new file's containing folder inherits the C badge", status.get(new_dir_path) == "C")
    check("modified file's containing folder inherits the M badge",
          status.get(pkg_dir_path) == "M")

    def _badges():
        app.refresh_explorer()
        rows = {r["path"]: r["badge"] for r in app.tree.rows}
        return rows.get(pkg_dir_path), rows.get(untouched_dir_path), rows.get(new_dir_path)
    pkg_badge, plain_badge, new_badge = on_ide_thread(_badges)
    check("Explorer badges the modified folder M (and the new one C)",
          pkg_badge == "M" and new_badge == "C")
    check("an unchanged folder gets no badge", not plain_badge)

    # ---- 2. status bar "agent status" chip ----
    def _status_chip_checks():
        app.set_agent_status("Creating demo.py…", "create")
        t1 = app._st["agentStatus"], app._st["agentKind"]
        app.set_agent_status("Writing demo.py…", "write")
        t2 = app._st["agentStatus"]
        app.clear_agent_status()
        return t1, t2, app._st["agentStatus"]
    (t1, kind1), t2, t3 = on_ide_thread(_status_chip_checks)
    check("agent status chip shows the 'create' message", "Creating" in t1 and kind1 == "create")
    check("agent status chip updates to the 'write' message", "Writing" in t2)
    check("clear_agent_status() empties the chip", t3 == "")

    # ---- 3. Explorer row highlight while Friday works on a file ----
    def _mark():
        idx = app.reveal_in_tree(mod_path, agent=True)
        on = idx >= 0 and app.tree.rows[idx]["agent"]
        app.tree_agent_mark(mod_path, False)
        off = not app.tree.rows[app.tree.find("path", mod_path)]["agent"]
        return on, off, mod_path in app._agent_marks
    on, off, still = on_ide_thread(_mark)
    check("reveal_in_tree(agent=True) expands to the row and highlights it", on)
    check("tree_agent_mark(False) removes the highlight again", off)
    check("no stray highlight left tracked after unhighlighting", not still)

    # ---- 4. editor typewriter + correctness guarantees ----
    target = os.path.join(repo, "typed.py")
    full_code = "".join(f"line_{i} = {i}\n" for i in range(400))
    with open(target, "w") as fh:
        fh.write(full_code)

    def _start():
        app.animate_agent_write(target, full_code)
        buf = app.current_buffer()
        return buf.get("path") == os.path.abspath(target), len(app.editor_text())
    opened, shown_len = on_ide_thread(_start)
    check("animate_agent_write opens a live buffer for the target file", opened)
    check("the editor text is still mid-typing just after starting", shown_len < len(full_code))
    check("typewriter eventually lands the exact full content on screen",
          wait_until(lambda: app.editor_text() == full_code))
    check("...and in the buffer, not marked modified",
          on_ide_thread(lambda: app.current_buffer()["content"] == full_code
                        and not app.current_buffer()["modified"]))
    with open(target) as fh:
        check("agent-written file is fully correct on disk immediately", fh.read() == full_code)

    # save mid-animation must flush the full content, never the half-typed text
    def _save_mid():
        app.animate_agent_write(target, full_code)
        mid = len(app.editor_text()) < len(full_code)
        app.save_file()
        return mid
    mid = on_ide_thread(_save_mid)
    with open(target) as fh:
        on_disk = fh.read()
    check("the animation really was still in flight when save_file() ran", mid)
    check("save_file() mid-animation flushes to the full content", on_disk == full_code)

    other = os.path.join(repo, "other.py")
    with open(other, "w") as fh:
        fh.write("other = 1\n")

    def _switch_mid():
        app.animate_agent_write(target, full_code)
        animated = app.current_buffer()
        app.open_file(other)
        return animated
    animated_buf = on_ide_thread(_switch_mid)
    check("switching tabs away mid-animation moves focus to the new tab",
          on_ide_thread(lambda: app.current_buffer() is not animated_buf))
    check("a buffer animated in the background still ends up with its full content",
          wait_until(lambda: animated_buf["content"] == full_code))

    on_ide_thread(lambda: [b.update(modified=False) for b in app.buffers])
    off_msg = at.agent_mode_off()
    check("agent_mode_off() succeeded", "off" in off_msg.lower() or "closed" in off_msg.lower())
    n_fail = sum(1 for _, ok in CHECKS if not ok)
    print(f"\n{len(CHECKS) - n_fail}/{len(CHECKS)} checks passed")
    return 1 if n_fail else 0


if __name__ == "__main__":
    from _qt_harness import run_in_worker
    run_in_worker(main)
