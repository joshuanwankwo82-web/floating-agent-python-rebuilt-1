"""Problems / Output / Debug Console panels and a real debug session
(QML IDE). The debugger is the real bdb subprocess driven through the
same controller methods the QML buttons call."""
import os

from _qt import T


def fixture(w):
    from _fixtures import make_code_workspace
    make_code_workspace(w)
    with open(os.path.join(w, "debug_me.py"), "w", encoding="utf-8") as fh:
        # LINE MAP matters: the breakpoint line must be a real statement.
        fh.write("def add(a, b):\n"        # 1
                 "    s = a + b\n"          # 2
                 "    return s\n"           # 3  <- breakpoint here
                 "\n"                       # 4
                 "\n"                       # 5
                 "total = add(10, 13)\n"    # 6
                 "print('sum =', total)\n")  # 7
    return w


t = T("idedbg", fixture=fixture)
app, W = t.app, t.W
TARGET = os.path.abspath(os.path.join(W, "debug_me.py"))


def console_text():
    return "".join(r["text"] for r in app.debugModel.rows)


def output_text():
    return "".join(r["text"] for r in app.outputModel.rows)


def page(name):
    return next((it for it in t.items() if it.metaObject().className().startswith(name)), None)


def body(t):
    # ---- four real, distinct pages --------------------------------------
    views = {"terminal": "TerminalView", "problems": "ProblemsView",
             "output": "OutputView", "debug": "DebugConsoleView"}
    t.chk("4 paged tabs", all(page(v) is not None for v in views.values()))
    app.show_panel("problems"); t.pump(0.2)
    t.chk("problems page shown", page("ProblemsView").isVisible()
          and not page("TerminalView").isVisible())
    app.show_panel("output"); t.pump(0.2)
    t.chk("output page shown", page("OutputView").isVisible()
          and not page("ProblemsView").isVisible())
    app.show_panel("terminal"); t.pump(0.2)

    # ---- problems: workspace scan must find a seeded bug ------------------
    with open(os.path.join(W, "buggy_scan.py"), "w") as fh:
        fh.write("x = (\n")
    app.rescan_problems()
    t.chk("workspace scan finds syntax bug",
          t.wait_for(lambda: any(p.endswith("buggy_scan.py") for p in app.problems), 12))
    t.chk("honest backend label", bool(app.problems_backend), app.problems_backend)
    rows = [r for r in app.problemsModel.rows if r.get("name") == "buggy_scan.py"
            and r.get("kind") != "file"]
    t.chk("problems row shows file:line:col", rows and rows[0]["line"] >= 1 and rows[0]["col"] >= 0,
          rows[:1])
    t.chk("problems summary shows error count", "error" in app.problems_summary().lower()
          and app._st["errorCount"] >= 1, app.problems_summary()[:60])

    # ---- a rescan asked for mid-scan is queued, never dropped ----------------
    t.wait_for(lambda: not app._diag_busy, 12)
    app.rescan_problems()                      # scan #1 starts...
    t.chk("scan running", app._diag_busy)
    with open(os.path.join(W, "late_bug.py"), "w") as fh:
        fh.write("def f(:\n")
    app.rescan_problems()                      # ...asked again while busy
    t.chk("mid-scan rescan is queued", app._diag_again or not app._diag_busy)
    t.chk("queued rescan sees the newer file",
          t.wait_for(lambda: any(p.endswith("late_bug.py") for p in app.problems)
                     and not app._diag_busy, 15))
    os.remove(os.path.join(W, "late_bug.py"))

    # ---- save-triggered scan: break then fix a file -------------------------
    target = os.path.join(W, "src", "main.py")
    app.open_file(target); t.pump()
    orig = t.text()
    app.insert_text(at="end", text="\ndef broken(:\n"); t.pump(0.2)
    app.save_file()
    t.chk("save of broken file adds problems",
          t.wait_for(lambda: os.path.abspath(target) in app.problems, 12))
    app.delete_text("start", "end"); app.insert_text(at="start", text=orig); t.pump(0.2)
    app.save_file()
    t.chk("save of fixed file clears problems",
          t.wait_for(lambda: os.path.abspath(target) not in app.problems, 12))

    # ---- output channels -----------------------------------------------------
    app.log_output("Run", "[test-marker] hello-from-run\n")
    app.show_panel("output")
    app.set_output_channel("Run"); t.pump(0.2)
    t.chk("Run channel visible text", "hello-from-run" in output_text())
    app.set_output_channel("Diagnostics"); t.pump(0.2)
    t.chk("channels are isolated", "hello-from-run" not in output_text())
    app.set_output_channel("Run"); t.pump(0.2)
    t.chk("channel switch repaints", "hello-from-run" in output_text())

    # ---- a real debug session ------------------------------------------------
    app.toggle_breakpoint(TARGET, 3)
    t.chk("toggle arms one breakpoint", app.breakpoints.get(TARGET) == {3})
    app.open_file(TARGET); t.pump()
    app.start_debugging()
    t.chk("session starts and hits entry stop",
          t.wait_for(lambda: app.debug_state[0] == "paused", 15), app.debug_state)
    app.debug_command("continue")
    t.chk("breakpoint fires with right location",
          t.wait_for(lambda: app.debug_state == ("paused", "debug_me.py:3"), 15), app.debug_state)
    t.chk("console logged the stop", "stopped at debug_me.py:3 (breakpoint)" in console_text())
    t.chk("paused line highlighted in editor", app._st["pausedLine"] == 3
          and app._st["pausedPath"] == TARGET and app.cursor_line_col()[0] == 3)
    t.chk("toolbar says paused", app._st["debugState"] == "paused")
    t.chk("call stack and variables filled", app.callStackModel.rowCount() >= 1
          and any(r["name"] == "s" for r in app.variablesModel.rows),
          [r["name"] for r in app.variablesModel.rows])
    t.chk("gutter map unchanged", app.breakpoints[TARGET] == {3})
    app.debug_eval("a * 1000 + b")
    t.chk("debug console evaluates in live frame", t.wait_for(lambda: "10013" in console_text(), 8))
    app.debug_command("continue")
    t.chk("target runs to completion", t.wait_for(lambda: "code 0" in console_text(), 15))
    t.chk("program stdout reached console", "sum = 23" in console_text())
    t.chk("pause highlight cleared after exit", app._st["pausedLine"] == 0)
    t.chk("session object released", app.debug is None)
    t.chk("state shows ended", app.debug_state[0] == "ended", app.debug_state)

    # ---- explicit stop ---------------------------------------------------------
    app.start_debugging()
    t.chk("second session starts", t.wait_for(lambda: app.debug_state[0] == "paused", 15))
    app.stop_debugging(); t.pump()
    t.chk("stop returns to idle", app.debug_state[0] == "idle")
    t.chk("stop clears editor marker", app.debug_paused_loc is None and app._st["pausedLine"] == 0)

    # ---- live breakpoint toggling mid-session ------------------------------------
    app.start_debugging()
    t.wait_for(lambda: app.debug_state[0] == "paused", 15)
    sess = app.debug
    app.toggle_breakpoint(TARGET, 3)
    t.chk("removing bp updates live session map", TARGET not in sess.breakpoints())
    app.toggle_breakpoint(TARGET, 3)
    t.chk("re-adding bp updates live session map", sess.breakpoints().get(TARGET) == [3])
    app.debug_command("continue")
    t.wait_for(lambda: app.debug_state == ("paused", "debug_me.py:3"), 15)
    app.debug_command("continue")
    t.wait_for(lambda: "code 0" in console_text(), 15)


t.run(body)
