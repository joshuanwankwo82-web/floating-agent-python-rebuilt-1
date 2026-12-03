"""IDE chat progress: step-by-step messages instead of a task card.

Follow-up 23 replaced the IDE chat's live TASK card with progress
messages in the conversation itself, plus a formal summary and a spoken
read-out at the end. Covers the whole chain without any live model call:

  1. agent_tools._step_label_for_tool / _step_finish_from_result --
     friendly present/past-tense lines ("Writing `x`" -> "Wrote `x`",
     "Tried testing with `npm test`") and outcomes mined from real tool
     result strings (failing line, missing program, test tally).
  2. agent_tools.call_tool(..., ide_scoped=True) -- an in_progress ->
     done/blocked pair per action, ide_progress_update posts Friday's
     narration, silent tools post nothing, unscoped calls stay quiet; the
     Gemini wrapper (_ide_chat_narrated) routes automatic function calls
     through the same path with an identical declaration.
  3. The work log -> ide_turn_facts -> compose_ide_work_summary /
     compose_ide_spoken_summary (installs, missing programs, fixed and
     still-failing checks).
  4. act_script -- thinking/planning become narration, other phases
     action lines; its file writes are narrated and logged.
  5. The real QML IDE chat: narration opens a Friday message, actions
     land under it and update in place, reads merge, the closing reply
     stays last; there is no task card any more.
  6. The harness (every model, Follow-up 33) driven by AIWorker's real
     IDE RunConfig: text beside tool calls is narration; no double
     narration with ide_progress_update.
  7. agent_overlay's closing logic: {{SPOKEN}} stripped and spoken,
     summary/speech filled in from the work log when missing, nothing
     spoken when "voice replies" is off or the reply is only a question,
     and the work log survives a decision pause.

Run:
    xvfb-run -a python dev_tests/test_ide_task_steps.py
"""
import inspect
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "ide"))
os.environ.setdefault("DISPLAY", ":99")

import agent_tools  # noqa: E402

T = "ide_run_terminal_command"


def _scripted(script):
    """Run [(tool, args, result_string), ...] through call_tool
    (IDE-scoped) with the tools faked; returns the narration events."""
    events = []
    agent_tools.set_ide_task_step_handler(
        lambda kind, label, status, detail, sid: events.append(
            (kind, label, status, detail, sid)))
    originals = dict(agent_tools.TOOL_FUNCTIONS)
    # (ide_progress_update is answered by call_tool itself -- no result)
    outs = iter([r for n, _a, r in script if n != "ide_progress_update"])
    for name in {n for n, _a, _r in script}:
        agent_tools.TOOL_FUNCTIONS[name] = lambda **kw: next(outs)
    try:
        for name, args, _r in script:
            agent_tools.call_tool(name, args, ide_scoped=True)
    finally:
        agent_tools.TOOL_FUNCTIONS.clear()
        agent_tools.TOOL_FUNCTIONS.update(originals)
        agent_tools.set_ide_task_step_handler(None)
    return events


CALCULATOR_RUN = [
    ("ide_progress_update", {"message": "I'll start with the page layout."}, None),
    ("ide_write_file", {"path": "calc/index.html", "content": "a\nb\nc"}, "ok"),
    (T, {"command": "node test.js"}, "bash: node: command not found\n(exit code 127)"),
    (T, {"command": "brew install node"}, "==> installed"),
    (T, {"command": "npm install jest"}, "added 3 packages"),
    (T, {"command": "npm test"}, "FAIL\n1 failed, 3 passed\n(exit code 1)"),
    ("ide_write_file", {"path": "calc/app.js", "content": "x"}, "ok"),
    (T, {"command": "npm test"}, "4 passed"),
    ("ide_open_in_browser", {"path": "calc/index.html"}, "Opened"),
]


class LabelAndMiningTests(unittest.TestCase):
    L = staticmethod(agent_tools._step_label_for_tool)
    F = staticmethod(agent_tools._step_finish_from_result)

    def test_write_label_tense_follows_status(self):
        args = {"path": "src/app.py"}
        self.assertEqual(self.L("ide_write_file", args, "in_progress"), "Writing `src/app.py`")
        self.assertEqual(self.L("ide_write_file", args, "done"), "Wrote `src/app.py`")
        self.assertEqual(self.L("ide_write_file", args, "blocked"), "Tried writing `src/app.py`")

    def test_terminal_label_classifies_command(self):
        self.assertEqual(self.L(T, {"command": "python -m pytest -q"}, "in_progress"),
                         "Testing with `python -m pytest -q`")
        self.assertEqual(self.L(T, {"command": "npm install"}, "done"),
                         "Installed with `npm install`")
        self.assertEqual(self.L(T, {"command": "npm install"}, "blocked"),
                         "Tried installing with `npm install`")
        self.assertEqual(self.L(T, {"command": "ls -la"}, "done"), "Ran `ls -la`")

    def test_plain_tool_phrased(self):
        self.assertEqual(self.L("ide_run_file", {}, "in_progress"), "Running the current file")
        self.assertEqual(self.L("ide_open_in_browser", {}, "done"), "Opened it in the browser")

    def test_no_step_numbers(self):
        self.assertFalse(self.L("ide_write_file", {"path": "x"}, "done").startswith("Step"))

    def test_error_result_blocks(self):
        status, detail = self.F("ide_run_file", "Error calling ide_run_file: boom", {})
        self.assertEqual(status, "blocked")
        self.assertIn("boom", detail)

    def test_traceback_blocks_with_failing_line(self):
        result = ("some output\nTraceback (most recent call last):\n"
                  "  File \"x.py\", line 1, in <module>\nAssertionError: nope")
        self.assertEqual(self.F(T, result, {"command": "python x.py"}),
                         ("blocked", "AssertionError: nope"))

    def test_missing_program_explained(self):
        self.assertEqual(
            self.F(T, "bash: node: command not found\n(exit code 127)", {"command": "node a.js"}),
            ("blocked", "`node` isn't installed on this machine"))

    def test_nonzero_exit_blocks(self):
        status, _d = self.F(T, "something\n(exit code 2)", {"command": "make"})
        self.assertEqual(status, "blocked")

    def test_test_tally_and_clean_run(self):
        self.assertEqual(self.F(T, ".....\n12 passed in 0.42s\n", {"command": "pytest"}),
                         ("done", "12 passed"))
        self.assertEqual(self.F(T, "(no output)", {"command": "true"}),
                         ("done", "finished without errors"))

    def test_write_detail_counts_lines_and_reads_stay_quiet(self):
        self.assertEqual(self.F("ide_write_file", "Wrote", {"content": "a\nb\nc"}), ("done", "3 lines"))
        self.assertEqual(self.F("ide_read_file", "line one\nline two\n", {"path": "a"}), ("done", ""))

    def test_install_targets_and_program(self):
        self.assertEqual(agent_tools._install_targets("pip install flask requests==2.3"),
                         ["flask", "requests"])
        self.assertEqual(agent_tools._install_targets("npm i -D @types/node vite@5"),
                         ["@types/node", "vite"])
        self.assertEqual(agent_tools._install_targets("python -m pip install -r requirements.txt"), [])
        self.assertEqual(agent_tools._command_program("FOO=1 node app.js"), "node")


class CallToolNarrationTests(unittest.TestCase):
    def setUp(self):
        agent_tools.begin_ide_task_step_sequence()

    def test_start_finish_pair_same_step_id(self):
        events = _scripted([("ide_write_file", {"path": "x.py", "content": "a"}, "ok")])
        self.assertEqual([e[2] for e in events], ["in_progress", "done"])
        self.assertEqual(events[0][4], events[1][4])
        self.assertEqual((events[0][1], events[1][1]), ("Writing `x.py`", "Wrote `x.py`"))
        self.assertEqual(events[1][3], "1 line")

    def test_error_result_marks_step_blocked(self):
        events = _scripted([("ide_reveal_in_file_manager", {}, "Error calling ide_foo: broke")])
        self.assertEqual(events[-1][2], "blocked")
        self.assertIn("broke", events[-1][3])

    def test_progress_update_is_narration(self):
        events = _scripted([("ide_progress_update", {"message": "Checking the layout next."}, None)])
        self.assertEqual(events, [("thought", "Checking the layout next.", "done", "", None)])
        self.assertIn("Checking the layout next.", agent_tools.ide_turn_facts()["notes"])

    def test_progress_update_empty_rejected(self):
        events = []
        agent_tools.set_ide_task_step_handler(lambda *e: events.append(e))
        try:
            out = agent_tools.call_tool("ide_progress_update", {"message": "  "}, ide_scoped=True)
        finally:
            agent_tools.set_ide_task_step_handler(None)
        self.assertTrue(out.startswith("Error"))
        self.assertEqual(events, [])

    def test_silent_tools_post_nothing(self):
        self.assertEqual(agent_tools._step_kind_for_tool("ide_report_build_status"), "silent")
        self.assertEqual(agent_tools._step_kind_for_tool("ide_progress_update"), "silent")

    def test_not_ide_scoped_stays_silent(self):
        events = []
        agent_tools.set_ide_task_step_handler(lambda *e: events.append(e))
        try:
            agent_tools.call_tool("totally_unknown_tool", {}, ide_scoped=False)
        finally:
            agent_tools.set_ide_task_step_handler(None)
        self.assertEqual(events, [])

    def test_registered_everywhere(self):
        import tool_schemas
        self.assertIn("ide_progress_update", agent_tools.TOOL_FUNCTIONS)
        self.assertIn("ide_progress_update", agent_tools.IDE_CHAT_TOOL_NAMES)
        self.assertIn("ide_progress_update", {f.__name__ for f in agent_tools.GEMINI_TOOLS})
        self.assertIn("ide_progress_update",
                      {s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS})

    def test_gemini_wrapper_keeps_signature_and_narrates(self):
        raw = agent_tools.TOOL_FUNCTIONS["ide_write_file"]
        wrapped = agent_tools._ide_chat_narrated(raw)
        self.assertEqual(wrapped.__name__, raw.__name__)
        self.assertEqual(inspect.signature(wrapped), inspect.signature(raw))
        self.assertEqual(wrapped.__doc__, raw.__doc__)
        tools = agent_tools.get_ide_chat_gemini_tools()
        self.assertTrue(tools and all(hasattr(t, "__wrapped__") for t in tools))
        by_name = {t.__name__: t for t in tools}
        events = []
        agent_tools.set_ide_task_step_handler(lambda *e: events.append(e))
        try:
            out = by_name["ide_progress_update"](message="hello")
        finally:
            agent_tools.set_ide_task_step_handler(None)
        self.assertIn("Shown to the user", out)
        self.assertEqual(events[0][:3], ("thought", "hello", "done"))


class WorkLogSummaryTests(unittest.TestCase):
    def test_calculator_facts_and_summaries(self):
        agent_tools.begin_ide_task_step_sequence()
        _scripted(CALCULATOR_RUN)
        f = agent_tools.ide_turn_facts()
        self.assertTrue(f["did_work"])
        self.assertEqual(f["missing"], ["node"])
        self.assertEqual(f["missing_resolved"], ["node"])
        self.assertEqual(f["installed_packages"], ["node", "jest"])
        self.assertEqual(len(f["fixed"]), 1)
        self.assertEqual(f["still_failing"], [])
        self.assertTrue(f["opened_in_browser"])
        written = agent_tools.compose_ide_work_summary(f)
        self.assertTrue(written.startswith("### Summary of work"))
        self.assertIn("`npm test` was failing (1 failed, 3 passed) and now passes", written)
        self.assertIn("✓ Tested with `npm test` — 4 passed", written)
        self.assertIn("not installed at first: `node`", written)
        spoken = agent_tools.compose_ide_spoken_summary(f)
        self.assertIn("Node wasn't installed on your machine, so I installed it.", spoken)
        self.assertIn("I also installed jest.", spoken)
        self.assertIn("fixed it", spoken)
        self.assertIn("opens in the browser", spoken)
        self.assertTrue(spoken.endswith("Tell me if you'd like any changes."))
        self.assertNotIn("`", spoken)

    def test_still_missing_and_still_failing_are_honest(self):
        agent_tools.begin_ide_task_step_sequence()
        _scripted([("ide_write_file", {"path": "a.py", "content": "x"}, "ok"),
                   (T, {"command": "python3 a.py"}, "python3: command not found\n(exit code 127)"),
                   (T, {"command": "make test"}, "1 failed\n(exit code 1)")])
        f = agent_tools.ide_turn_facts()
        written = agent_tools.compose_ide_work_summary(f)
        self.assertIn("**still missing:** `python3`", written)
        self.assertIn("**Still failing:**", written)
        spoken = agent_tools.compose_ide_spoken_summary(f)
        self.assertIn("isn't installed on your machine", spoken)
        self.assertIn("still fails", spoken)
        self.assertNotIn("the tests pass", spoken)

    def test_untested_work_says_so(self):
        agent_tools.begin_ide_task_step_sequence()
        _scripted([("ide_write_file", {"path": "a.py", "content": "x"}, "ok")])
        f = agent_tools.ide_turn_facts()
        self.assertIn("Not run yet", agent_tools.compose_ide_work_summary(f))
        self.assertIn("haven't run it", agent_tools.compose_ide_spoken_summary(f))

    def test_nothing_done_means_no_summary(self):
        agent_tools.begin_ide_task_step_sequence()
        f = agent_tools.ide_turn_facts()
        self.assertFalse(f["did_work"])
        self.assertEqual(agent_tools.compose_ide_work_summary(f), "")
        self.assertEqual(agent_tools.compose_ide_spoken_summary(f), "")

    def test_new_task_resets_log(self):
        _scripted([("ide_write_file", {"path": "a.py", "content": "x"}, "ok")])
        agent_tools.begin_ide_task_step_sequence()
        self.assertFalse(agent_tools.ide_turn_facts()["did_work"])


class ActScriptForwardingTests(unittest.TestCase):
    def test_phases_become_narration_and_lines(self):
        import act_script
        events = []
        agent_tools.set_ide_task_step_handler(
            lambda kind, label, status, detail, sid: events.append((kind, label, status)))
        try:
            act_script._log_evidence("abc12345", "thinking", {"summary": "build a snake game"})
            act_script._log_evidence("abc12345", "planning", {"summary": "3 step(s) planned"})
            act_script._log_evidence("abc12345", "step", {
                "summary": "step 1: write game loop -> verify FAILED", "verify_passed": False})
            act_script._log_evidence("abc12345", "review", {"summary": "verdict ok"})
        finally:
            agent_tools.set_ide_task_step_handler(None)
        self.assertEqual([e[0] for e in events], ["thought", "thought", "tool", "verify"])
        self.assertEqual(events[0][1], "Here's how I read the task: build a snake game")
        self.assertEqual(events[1][1], "My approach: 3 step(s) planned")
        self.assertEqual(events[2][2], "blocked")     # failed verify shows as failed
        self.assertEqual(events[3][2], "done")

    def test_act_writes_are_narrated_and_logged(self):
        import act_script
        agent_tools.begin_ide_task_step_sequence()
        events = []
        agent_tools.set_ide_task_step_handler(lambda *e: events.append(e))
        original = agent_tools.TOOL_FUNCTIONS["ide_write_file"]
        agent_tools.TOOL_FUNCTIONS["ide_write_file"] = lambda **kw: "Wrote it"
        try:
            written = act_script._write_files([("snake/game.py", "print(1)\n")])
        finally:
            agent_tools.TOOL_FUNCTIONS["ide_write_file"] = original
            agent_tools.set_ide_task_step_handler(None)
        self.assertEqual(written, ["snake/game.py"])
        self.assertEqual([e[1] for e in events], ["Writing `snake/game.py`", "Wrote `snake/game.py`"])
        self.assertIn("snake/game.py", agent_tools.ide_turn_facts()["changed"]
                      + agent_tools.ide_turn_facts()["created"])

    def test_act_write_error_still_reported_as_failure(self):
        import act_script
        original = agent_tools.TOOL_FUNCTIONS["ide_write_file"]
        agent_tools.TOOL_FUNCTIONS["ide_write_file"] = lambda **kw: "Error writing x: disk full"
        try:
            self.assertEqual(act_script._write_files([("x.py", "a")]), [])
        finally:
            agent_tools.TOOL_FUNCTIONS["ide_write_file"] = original


class _Host:
    """Fake Friday: accepts asks but never resolves them on its own."""
    is_preview = True

    def __init__(self):
        self.asks = []

    def ask(self, text, on_done):
        self.asks.append((text, on_done))

    def register_ide_chat_notify(self, h):
        self.notify = h

    def register_ide_build_status(self, h):
        self.build = h

    def register_ide_task_steps(self, h):
        self.steps = h


def _find_all(item, name, out=None):
    out = [] if out is None else out
    if item is None:
        return out
    if item.objectName() == name:
        out.append(item)
    for child in item.childItems():
        _find_all(child, name, out)
    return out


class PanelRenderTests(unittest.TestCase):
    """The real QML IDE chat, driven the way the agent's events arrive."""

    @classmethod
    def setUpClass(cls):
        import ide as V
        cls.app = V.IDEApp(tempfile.mkdtemp(prefix="ideprogress"), agent_host=_Host())
        cls.app.process_events()

    @classmethod
    def tearDownClass(cls):
        cls.app.destroy()

    def _panel(self):
        panel = getattr(self.app, "chat_panel", None)
        if panel is None:
            self.app.toggle_chat()
            self.app.process_events()
            panel = self.app.chat_panel
        return panel

    def _rows(self):
        return [dict(r) for r in self.app.chatModel.rows]

    def test_progress_messages_render_and_finish(self):
        panel = self._panel()
        panel._submit_text("Build me a web calculator")
        self.app.process_events()
        self.assertEqual(panel.state.progress, [])
        self.assertEqual(panel.state.task_title, "Build me a web calculator")

        panel.update_task_step("thought", "I'll lay out the page first, then the maths.",
                               "done", "", None)
        panel.update_task_step("write", "Writing `calc/index.html`", "in_progress", "", "s1")
        panel.update_task_step("read", "Read `a.css`", "done", "", "r1")
        panel.update_task_step("read", "Read `b.css`", "done", "", "r2")
        self.app.process_events()
        msgs = panel.progress_messages()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["narration"], "I'll lay out the page first, then the maths.")
        self.assertEqual(msgs[0]["lines"][0], "◷  Writing `calc/index.html`…")
        self.assertEqual(msgs[0]["lines"][1], "✓  Read `a.css` · Read `b.css`")   # merged reads

        # the outcome updates the same line in place
        panel.update_task_step("write", "Wrote `calc/index.html`", "done", "40 lines", "s1")
        self.app.process_events()
        self.assertEqual(panel.progress_messages()[0]["lines"][0],
                         "✓  Wrote `calc/index.html` — 40 lines")

        # new narration -> a new message; a failure shows its error
        panel.update_task_step("thought", "Now testing it.", "done", "", None)
        panel.update_task_step("run", "Tried testing with `npm test`", "blocked",
                               "1 failed, 3 passed", "s2")
        self.app.process_events()
        msgs = panel.progress_messages()
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[1]["lines"], ["✗  Tried testing with `npm test` — 1 failed, 3 passed"])
        self.assertIn("»  Now testing it.", panel.step_texts())

        # conversation order: you, progress, progress, pending reply (last)
        rows = self._rows()
        tail = rows[-4:]
        self.assertEqual([r["role"] for r in tail], ["you", "friday", "friday", "friday"])
        self.assertEqual([r["kind"] for r in tail], ["message", "progress", "progress", "message"])
        self.assertTrue(tail[1]["head"])            # Friday's name shown once
        self.assertFalse(tail[2]["head"])
        self.assertFalse(tail[3]["head"])
        self.assertTrue(tail[3]["pending"])
        self.assertEqual(tail[3]["text"], "Working on it…")

        # resolving fills the closing reply into that last bubble
        panel.state.pending_id = tail[3]["id"]
        panel._resolve_pending("### Summary\nBuilt it.", True)
        self.app.process_events()
        last = self._rows()[-1]
        self.assertEqual((last["text"], last["pending"], last["kind"]),
                         ("### Summary\nBuilt it.", False, "message"))
        self.assertIsNone(panel.state.progress_open)

        # a late action after the turn starts a fresh progress message
        panel.update_task_step("write", "Wrote `late.txt`", "done", "", "late")
        self.app.process_events()
        self.assertEqual(len(panel.progress_messages()), 3)

    def test_failed_turn_marks_running_actions_failed(self):
        panel = self._panel()
        panel.state.pending_id = None
        panel._submit_text("Now fix the speed bug")
        self.app.process_events()
        self.assertEqual(panel.state.progress, [])
        panel.update_task_step("write", "Writing `snake.py`", "in_progress", "", "t1")
        ident = panel.state.pending_id
        panel._resolve_pending("the model quota ran out", False)
        self.app.process_events()
        self.assertEqual(panel.progress_messages()[0]["lines"], ["✗  Writing `snake.py`"])
        self.assertIsNotNone(ident)

    def test_long_turn_folds_older_lines(self):
        from friday_ide import chat_ops
        panel = self._panel()
        panel.state.pending_id = None
        panel._submit_text("Big refactor")
        panel.update_task_step("thought", "Going file by file.", "done", "", None)
        for i in range(chat_ops.MAX_PROGRESS_LINES + 3):
            panel.update_task_step("write", f"Wrote `f{i}.py`", "done", "", f"w{i}")
        self.app.process_events()
        lines = panel.progress_messages()[0]["lines"]
        self.assertEqual(lines[0], "···  3 earlier actions")
        self.assertEqual(len(lines), chat_ops.MAX_PROGRESS_LINES + 1)
        panel._resolve_pending("done", True)

    def test_no_task_card_and_progress_delegate_renders(self):
        panel = self._panel()
        self.assertFalse(hasattr(self.app, "stepsModel"))
        for gone in ("chatTaskTitle", "chatTaskSub", "chatHiddenSteps"):
            self.assertNotIn(gone, self.app._st)
        with open(os.path.join(ROOT, "ide", "friday_ide", "qml", "ChatSidePanel.qml"),
                  encoding="utf-8") as fh:
            qml = fh.read()
        self.assertNotIn("TASK ·", qml)
        self.assertNotIn("stepsModel", qml)
        self.assertIn("BUILD STATUS", qml)          # the build checklist stays
        panel.state.pending_id = None
        panel._submit_text("Render check")
        panel.update_task_step("thought", "Rendering a progress message.", "done", "", None)
        panel.update_task_step("run", "Ran `ls`", "done", "finished without errors", "x1")
        for _ in range(20):
            self.app.process_events()
        win = self.app._win
        root = win.contentItem() if hasattr(win, "contentItem") else win
        items = _find_all(root, "chatProgress")
        self.assertTrue(items, "no progress delegate rendered")
        line_cols = _find_all(root, "chatProgressLines")
        self.assertTrue(any(c.property("implicitHeight") > 0 for c in line_cols))
        panel._resolve_pending("ok", True)

    def test_export_includes_progress_lines(self):
        panel = self._panel()
        panel.state.pending_id = None
        panel._submit_text("Export check")
        panel.update_task_step("thought", "Exporting.", "done", "", None)
        panel.update_task_step("write", "Wrote `e.txt`", "done", "1 line", "e1")
        panel._resolve_pending("ok", True)
        rec = [m for m in panel.state.messages if m.get("kind") == "progress"][-1]
        text = self.app._export_text(rec)
        self.assertTrue(text.startswith("Friday\n"))
        self.assertEqual(text, "Friday\nExporting.\n  ✓ Wrote `e.txt` — 1 line")


class LoopNarrationE2ETests(unittest.TestCase):
    """The real harness, configured by the real AIWorker, with a scripted model."""

    def _run(self, replies_list, outcomes):
        import agent_overlay
        sys.path.insert(0, os.path.join(ROOT, "dev_tests"))
        from _harness_fakes import ScriptedModel, scripted
        from harness import adapters as ha
        os.environ.setdefault("FRIDAY_TRACE", "0")
        agent_tools.begin_ide_task_step_sequence()
        events = []
        agent_tools.set_ide_task_step_handler(
            lambda kind, label, status, detail, sid: events.append((kind, label, status, detail)))
        outs = iter(outcomes)
        scripts = {"ide_write_file": lambda **kw: next(outs), T: lambda **kw: next(outs)}
        originals = {k: agent_tools.TOOL_FUNCTIONS.get(k) for k in scripts}
        agent_tools.TOOL_FUNCTIONS.update(scripts)
        model = ScriptedModel([
            ha.ModelReply(text=m.content or "",
                          calls=[(c.function.name, c.function.arguments, c.id)
                                 for c in (m.tool_calls or [])])
            for m in replies_list])
        worker = agent_overlay.AIWorker("build me a game", parent=None, ide_scoped=True)
        worker._system_prompt = lambda: "sys"
        worker._harness_plan = lambda: [{"id": "m", "name": "M"}]
        try:
            with scripted(model):
                answer = worker._run_harness().text
        finally:
            agent_tools.TOOL_FUNCTIONS.update({k: v for k, v in originals.items() if v})
            agent_tools.set_ide_task_step_handler(None)
        return answer, events

    @staticmethod
    def _tc(call_id, name, args):
        from types import SimpleNamespace
        return SimpleNamespace(id=call_id, type="function",
                               function=SimpleNamespace(name=name, arguments=args))

    def test_thought_write_fail_fix_pass_sequence(self):
        from types import SimpleNamespace as N
        tc = self._tc
        answer, events = self._run([
            N(content="The game needs a loop and a self-test first.",
              tool_calls=[tc("c1", "ide_write_file", {"path": "game.py", "content": "x"})]),
            N(content="Now I'll check it runs.",
              tool_calls=[tc("c2", T, {"command": "python game.py --test"})]),
            N(content="The tick counter is off by one -- fixing it.",
              tool_calls=[tc("c3", "ide_write_file", {"path": "game.py", "content": "y"})]),
            N(content="And re-running the self-test.",
              tool_calls=[tc("c4", T, {"command": "python game.py --test"})]),
            N(content="Done -- the game works.", tool_calls=None),
        ], ["Wrote game.py", "python game.py --test\nAssertionError: ticks",
            "Fixed game.py", "python game.py --test\n12 passed"])
        self.assertEqual(answer, "Done -- the game works.")
        thoughts = [e for e in events if e[0] == "thought"]
        self.assertEqual([t[1] for t in thoughts][0], "The game needs a loop and a self-test first.")
        self.assertEqual(len(thoughts), 4)
        self.assertEqual(events[1], ("write", "Writing `game.py`", "in_progress", ""))
        self.assertEqual(events[2][:3], ("write", "Wrote `game.py`", "done"))
        self.assertEqual(events[5][:3], ("run", "Tried running `python game.py --test`",
                                         "blocked"))
        self.assertIn("AssertionError", events[5][3])
        self.assertTrue(any("12 passed" in e[3] for e in events if e[2] == "done"))
        f = agent_tools.ide_turn_facts()
        self.assertEqual(len(f["fixed"]), 1)
        self.assertEqual(f["still_failing"], [])

    def test_no_double_narration_with_progress_update(self):
        from types import SimpleNamespace as N
        tc = self._tc
        _answer, events = self._run([
            N(content="(internal) writing now",
              tool_calls=[tc("p1", "ide_progress_update", {"message": "Writing the game file."}),
                          tc("c1", "ide_write_file", {"path": "g.py", "content": "x"})]),
            N(content="All done.", tool_calls=None),
        ], ["ok"])
        thoughts = [e[1] for e in events if e[0] == "thought"]
        self.assertEqual(thoughts, ["Writing the game file."])


class OverlayClosingTests(unittest.TestCase):
    """agent_overlay's end-of-task handling for the IDE chat."""

    @classmethod
    def setUpClass(cls):
        import agent_overlay
        cls.ao = agent_overlay

    def test_extract_spoken(self):
        clean, spoken = self.ao._extract_spoken_summary(
            "### Summary\nDone.\n{{SPOKEN: I've built it.\n Tell me if you want changes.}}")
        self.assertEqual(clean, "### Summary\nDone.")
        self.assertEqual(spoken, "I've built it. Tell me if you want changes.")
        self.assertEqual(self.ao._extract_spoken_summary("plain"), ("plain", None))

    def test_closing_reply_fills_in_from_the_work_log(self):
        agent_tools.begin_ide_task_step_sequence()
        _scripted(CALCULATOR_RUN)
        facts = agent_tools.ide_turn_facts()
        text, spoken = self.ao._ide_closing_reply("The calculator is ready.", facts)
        self.assertIn("The calculator is ready.", text)
        self.assertIn("### Summary of work", text)
        self.assertTrue(spoken.endswith("Tell me if you'd like any changes."))
        own = "### Summary\n- Built it\n{{SPOKEN: All done, want changes?}}"
        text, spoken = self.ao._ide_closing_reply(own, facts)
        self.assertEqual(text, "### Summary\n- Built it")        # model's own kept as is
        self.assertEqual(spoken, "All done, want changes?")

    def test_closing_reply_without_work_adds_nothing(self):
        agent_tools.begin_ide_task_step_sequence()
        text, spoken = self.ao._ide_closing_reply("Python lists are ordered.",
                                                  agent_tools.ide_turn_facts())
        self.assertEqual((text, spoken), ("Python lists are ordered.", None))

    def test_guidance_in_ide_prompt_only(self):
        g = self.ao.IDE_CHAT_PROGRESS_GUIDANCE
        self.assertIn("ide_progress_update", g)
        self.assertIn("{{SPOKEN:", g)
        self.assertIn("### Summary", g)
        self.assertNotIn("task card.", g.replace("there is no task card.", ""))

    # -- the real _ide_chat_ask on_ok path, with a scripted worker ----------
    def _ask(self, reply, voice=True, minimized=False, text="build me a calculator",
             script=None):
        ao = self.ao
        spoken, done = [], []

        class Sig:
            def __init__(self):
                self.cbs = []

            def connect(self, cb):
                self.cbs.append(cb)

        class FakeWorker:
            def __init__(self, *a, **k):
                self.succeeded, self.failed, self.finished = Sig(), Sig(), Sig()

            def start(self):
                if script:
                    _scripted(script)
                for cb in self.succeeded.cbs:
                    cb(reply)

            def deleteLater(self):
                pass

        class FakeCircle:
            _state = "busy"

            def speak_panel_summary(self, t):
                spoken.append(t)

            def announce_panel_event(self, t):
                spoken.append(("cue", t))

        saved = (ao.AIWorker, ao._on_qt_main_thread, ao._circle_overlay,
                 ao.permissions.is_allowed, agent_tools.is_panel_minimized)
        ao.AIWorker = FakeWorker
        ao._on_qt_main_thread = lambda fn: fn()
        ao._circle_overlay = FakeCircle()
        real_allowed = saved[3]
        ao.permissions.is_allowed = lambda p: voice if p == "voice_replies" else real_allowed(p)
        agent_tools.is_panel_minimized = lambda key: minimized
        try:
            ao._ide_chat_ask(text, lambda ok, t, opts=None: done.append((ok, t, opts)))
        finally:
            (ao.AIWorker, ao._on_qt_main_thread, ao._circle_overlay,
             ao.permissions.is_allowed, agent_tools.is_panel_minimized) = saved
        return done, spoken

    def test_on_ok_strips_spoken_and_speaks_it(self):
        done, spoken = self._ask(
            "### Summary\n- Built `calc/`\n{{SPOKEN: I've built the calculator. Any changes?}}",
            script=CALCULATOR_RUN)
        self.assertEqual(done[0][:2], (True, "### Summary\n- Built `calc/`"))
        self.assertEqual(spoken, ["I've built the calculator. Any changes?"])
        self.assertEqual(agent_tools.take_panel_report("ide"),
                         "I've built the calculator. Any changes?")

    def test_on_ok_fills_missing_summary_and_speech(self):
        done, spoken = self._ask("Finished.", script=CALCULATOR_RUN)
        self.assertIn("### Summary of work", done[0][1])
        self.assertEqual(len(spoken), 1)
        self.assertIn("Node wasn't installed", spoken[0])
        agent_tools.take_panel_report("ide")

    def test_voice_replies_off_means_silent(self):
        done, spoken = self._ask("Done.\n{{SPOKEN: All set.}}", voice=False,
                                 script=CALCULATOR_RUN)
        self.assertTrue(done[0][1].startswith("Done."))
        self.assertNotIn("SPOKEN", done[0][1])
        self.assertEqual(spoken, [])
        agent_tools.take_panel_report("ide")

    def test_minimized_cues_then_reports_spoken_version(self):
        done, spoken = self._ask("Done.\n{{SPOKEN: All set, any changes?}}", minimized=True,
                                 script=CALCULATOR_RUN)
        self.assertEqual(spoken, [("cue", "The IDE is done with its task, sir.")])
        self.assertEqual(agent_tools.take_panel_report("ide"), "All set, any changes?")

    def test_decision_pause_no_summary_and_log_survives(self):
        done, spoken = self._ask(
            "Should I use React or plain JS?\n{{AWAIT_DECISION}}\n{{SPOKEN: x}}",
            script=[("ide_write_file", {"path": "calc/index.html", "content": "a"}, "ok")])
        self.assertNotIn("Summary", done[0][1])
        self.assertNotIn("SPOKEN", done[0][1])
        self.assertEqual(spoken, [])
        self.ao._ide_chat_decision_tracker.cancel()
        # the user's answer continues the same task: the earlier write is
        # still in the log when the final summary is written
        done, spoken = self._ask("Built it with plain JS.", text="plain JS please",
                                 script=[(T, {"command": "npm test"}, "3 passed")])
        self.assertIn("`calc/index.html`", done[0][1])
        self.assertIn("3 passed", done[0][1])
        agent_tools.take_panel_report("ide")

    def test_a_new_request_starts_a_fresh_log(self):
        self._ask("ok", script=[("ide_write_file", {"path": "old.py", "content": "a"}, "ok")])
        done, _s = self._ask("Done.", text="something else",
                             script=[("ide_write_file", {"path": "new.py", "content": "a"}, "ok")])
        self.assertIn("`new.py`", done[0][1])
        self.assertNotIn("old.py", done[0][1])
        agent_tools.take_panel_report("ide")


class QueueContractTests(unittest.TestCase):
    def test_report_forwards_unnumbered(self):
        seen = []
        agent_tools.begin_ide_task_step_sequence()
        agent_tools.set_ide_task_step_handler(lambda *a: seen.append(a))
        try:
            agent_tools.report_ide_task_step("write", "Writing `x.py`", "in_progress", "", "id9")
        finally:
            agent_tools.set_ide_task_step_handler(None)
        self.assertEqual(seen, [("write", "Writing `x.py`", "in_progress", "", "id9")])

    def test_report_never_raises_without_handler(self):
        agent_tools.set_ide_task_step_handler(None)
        agent_tools.report_ide_task_step("tool", "anything")


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False).result
    os._exit(0 if result.wasSuccessful() else 1)
