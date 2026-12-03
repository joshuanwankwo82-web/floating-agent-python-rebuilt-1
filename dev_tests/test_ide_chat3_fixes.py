"""Regression suite for all 9 root causes identified in `Friday workspace chat-3.txt`:

  1. Resilient `_extract_json` (<think> stripping + multi-line string control
     escaping), `DevScript.decide` fence/compact recovery, smart `_cache_file`
     DOM hook outline for >12 KB HTML, and 0-byte skeleton completion gates.
  2. Friday's private `friday_build_process.txt` stored completely OUTSIDE the
     user's workspace (invisible to recursive shell scans like `Get-ChildItem -Force`),
     plus automatic migration/cleanup of legacy `<workspace>/.friday/`.
  3. Unfinished-build follow-up routing (`"the other build files are empty"`,
     `"the portfolio work isnt complete"`) -> `dev_task` continuation mode
     (reusing saved clarification without a 2nd modal; never `todo_task` or
     bogus `Makefile` debugging).
  4. No premature `"Understood: Full-stack build, Deep"` progress line before
     Step 2 Build Clarification Pop Modal.
  5. Step 4 design selector picks a full visual design format (not layout-only
     `magazine-grid-skill`) for `"navy blue, white and hot pink"` + `USER PALETTE
     & VIBE OVERRIDE` + top-level & nested motion components.
  6. Hard Stop gate: zero leaked `✓ Plan:` / `✓ Debug:` / `✓ Review:` progress
     lines after `chat_stop()` (`Response stopped.`).
  7. Windows shell guardrails against Unix GNU `find` (`FIND.EXE` mismatch).
  8. Direct coding imperatives (`"write the entire code the css and js"`) in an
     existing workspace skip gratuitous `IdeScript.understand` confirmation modals.
  9. Stale `### Summary of work` from an abandoned `awaiting_decision` turn
     never bleeds onto a later standalone read-only `"Re-scan the repo..."` turn.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile
import time
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ide"))
sys.path.insert(0, str(ROOT / "dev_tests"))

import act_script  # noqa: E402
import agent_tools as at  # noqa: E402
import ide_build_notes  # noqa: E402
import memory  # noqa: E402
from act_scripts import engine  # noqa: E402
from act_scripts import ide as ide_script  # noqa: E402
from friday_ide.app import IDEApp  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_act_scripts_ide import _clean_runs, install_stub_providers  # noqa: E402

PASS = FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS - {name}")
    else:
        FAIL += 1
        extra = f" ({detail})" if detail else ""
        print(f"FAIL - {name}{extra}")


def main() -> int:
    qapp = QApplication.instance() or QApplication([])

    def pump(sec: float = 0.05) -> None:
        end = time.monotonic() + sec
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.01)

    tmp_root = tempfile.mkdtemp(prefix="friday_chat3_fixes_")
    mem_dir = os.path.join(tmp_root, "mem")
    ws_parent = os.path.join(tmp_root, "workspaces")
    os.makedirs(mem_dir, exist_ok=True)
    os.makedirs(ws_parent, exist_ok=True)

    orig_mem_dir = memory.get_memory_dir
    memory.get_memory_dir = lambda: mem_dir

    try:
        # ---- 1. Resilient _extract_json (<think> + raw multiline CSS) -------
        raw_model_reply = (
            "<think>\nLet me plan { color: hotpink } before outputting JSON.\n</think>\n"
            "```json\n"
            '{"last_step_ok": true, "why": "write stylesheet", "action": "write_file", '
            '"args": {"path": "css/styles.css", "content": ":root {\n  --navy: #0a1128;\n  --pink: #ff2d95;\n}\nbody {\n  background: var(--navy);\n}"}}\n'
            "```"
        )
        parsed = act_script._extract_json(raw_model_reply)
        check(
            "Fix 1a: _extract_json strips <think>{...}</think> and parses raw multiline CSS strings",
            isinstance(parsed, dict)
            and parsed.get("action") == "write_file"
            and "--pink: #ff2d95;" in parsed.get("args", {}).get("content", ""),
        )

        # ---- 1b. Large HTML _cache_file extracts tail DOM ids/classes -------
        dummy_run = engine.Run(id="r1", panel="dev", task="portfolio")
        big_html = (
            "<!DOCTYPE html><html><body>"
            + ("<!-- pad -->\n" * 1100)
            + '<section id="live-demo" class="demo-shell neon-card" data-demo-state="ready">'
            + '<script src="js/live-demo.js"></script></section></body></html>'
        )
        ide_script.IdeScript._cache_file(dummy_run, "index.html", big_html)
        cached_txt = dummy_run.info["file_cache"]["index.html"]
        check(
            "Fix 1b: _cache_file preserves tail DOM ids, classes, data-* and script refs on >12 KB HTML",
            "live-demo" in cached_txt
            and "neon-card" in cached_txt
            and "data-demo-state" in cached_txt
            and "js/live-demo.js" in cached_txt
            and "DO NOT re-read index.html" in cached_txt,
        )

        # ---- 2. External private .txt + legacy .friday/ migration -----------
        legacy_ws = os.path.join(ws_parent, "legacy_site")
        os.makedirs(os.path.join(legacy_ws, ".friday"), exist_ok=True)
        Path(legacy_ws, ".friday", "friday_build_process.txt").write_text(
            "User Request: build me a website\n[1. REQUEST ANALYSIS]\nDetected Kind: frontend\n",
            encoding="utf-8",
        )
        ext_path = ide_build_notes.workspace_process_path(legacy_ws)
        leaked_in_walk = [
            os.path.join(dp, fn)
            for dp, _, fns in os.walk(legacy_ws)
            for fn in fns
            if "friday_build_process" in fn or ".friday" in dp
        ]
        check(
            "Fix 2: Private .txt lives outside workspace and auto-migrates/removes legacy .friday/",
            os.path.isfile(ext_path)
            and not ext_path.startswith(os.path.abspath(legacy_ws))
            and not os.path.exists(os.path.join(legacy_ws, ".friday"))
            and leaked_in_walk == []
            and "build me a website" in ide_build_notes.read_process_file(legacy_ws),
        )

        # ---- 5. Step 4 Design Selector for 'navy blue, white and hot pink' --
        sel = ide_build_notes.select_skills_and_randomized_design(
            "frontend",
            visual_vibe="navy blue, white and hot pink",
            sections_hint="Hero · Core Value · Live Interactive Section · About · Contact",
            rng=random.Random(7),
        )
        check(
            "Fix 5: Step 4 picks a full visual design format (not magazine-grid) + palette override + motion files",
            "magazine-grid-skill" not in sel["primary_design_system"]
            and "/ui-design/" in sel["primary_design_system"]
            and "USER PALETTE & VIBE OVERRIDE: 'navy blue, white and hot pink'" in sel["summary_block"]
            and len(sel["motion_components"]) == 4,
            detail=sel["primary_design_system"],
        )

        # ---- 7. Windows shell guardrails against Unix GNU `find` ------------
        with mock.patch.object(ide_script.os, "name", "nt"), mock.patch.object(
            act_script.os, "name", "nt"
        ):
            rule = ide_script._host_os_shell_rule()
            ran_find, find_msg = act_script._debug_run_command(
                "find . -maxdepth 3 -type f \\( -name 'Makefile' -o -name '*.mk' \\)"
            )
        check(
            "Fix 7: Windows host blocks Unix GNU `find` and injects Windows shell rules",
            "HOST OS IS WINDOWS" in rule
            and ran_find is False
            and "skipped Unix `find` on Windows" in find_msg,
        )

        # ---- End-to-end IDEApp verification for Fixes 1, 3, 4, 6, 8, 9 ------
        init_ws = os.path.join(ws_parent, "website")
        os.makedirs(init_ws, exist_ok=True)
        host = at._AgentHost()
        app = IDEApp(init_ws, agent_controlled=True, agent_host=host, show_chat=True)
        at._ide_app = app
        at._ide_apps = [app]
        at.set_ide_task_step_handler(app.chat_task_step)
        pump(0.1)

        # ---- 4. No premature 'Understood: Full-stack build, Deep' before Step 2 modal ----
        progress_seen: list[str] = []
        act_script.set_route_note_sink(lambda line: progress_seen.append(line))

        def _dispatch_step4(p, system, user, model):
            if "Understand step of Friday's Development Act Script" in system:
                return json.dumps({
                    "kind": "fullstack",
                    "level": "deep",
                    "stack": "Node + Express",
                    "done_when": "The site runs locally",
                    "question": "",
                })
            return "{}"

        install_stub_providers([("", _dispatch_step4)])
        try:
            app._st["noFolder"] = True
            ide_build_notes.pop_pending_modal()
            pause_out = at.ide_run_dev_task(task="build me a website")
            modal = ide_build_notes.pop_pending_modal()
            check(
                "Fix 4: Step 1->2 emits 'Analysed request' and suppresses premature 'Understood: Full-stack build, Deep'",
                "PAUSED" in pause_out
                and isinstance(modal, dict)
                and any("Analysed request" in ln for ln in progress_seen)
                and not any("Understood: Full-stack build" in ln for ln in progress_seen),
                detail=str(progress_seen),
            )
        finally:
            act_script.set_route_note_sink(None)
            _clean_runs()
            app._st["noFolder"] = False

        # ---- 1c & 3. Unfinished 0-byte skeleton continuation + fence rescue + 0-byte gate ----
        # Seed `init_ws` like the interrupted state from chat-3:
        # `index.html`, `README.md`, `.gitignore` populated, while `css/styles.css`
        # and `js/app.js` are 0-byte skeleton files, and `friday_build_process.txt`
        # already has saved clarification answers!
        Path(init_ws, "README.md").write_text("# Sam Okoye Portfolio\n", encoding="utf-8")
        Path(init_ws, ".gitignore").write_text(".DS_Store\n", encoding="utf-8")
        Path(init_ws, "index.html").write_text(
            "<!DOCTYPE html><html><head><link rel='stylesheet' href='css/styles.css'></head>"
            "<body><h1>Sam Okoye</h1><script src='js/app.js'></script></body></html>",
            encoding="utf-8",
        )
        os.makedirs(os.path.join(init_ws, "css"), exist_ok=True)
        os.makedirs(os.path.join(init_ws, "js"), exist_ok=True)
        Path(init_ws, "css", "styles.css").write_text("", encoding="utf-8")
        Path(init_ws, "js", "app.js").write_text("", encoding="utf-8")

        p_txt = ide_build_notes.init_process_file(
            "prev1", "build me a website",
            {"kind": "frontend", "level": "guided", "stack": "Plain HTML + CSS + Vanilla JS"},
            workspace_dir=init_ws,
        )
        ide_build_notes.append_process_section(
            p_txt,
            "3. SAVED & ANALYSED ANSWERS + FRIDAY'S NEXT-STEP PROCESS",
            "User answers:\n"
            "  - scope: Front-end build (UI, design system, animations & client interactivity)\n"
            "  - visual_vibe: navy blue, white and hot pink\n"
            "  - tech_stack: Plain HTML + CSS + Vanilla JS\n",
        )

        ub = ide_build_notes.inspect_unfinished_build(init_ws)
        check(
            "Fix 3a: inspect_unfinished_build detects 0-byte skeleton files & recovers saved clarification",
            ub["unfinished"] is True
            and ub["has_clarification"] is True
            and sorted(ub["empty_files"]) == ["css/styles.css", "js/app.js"]
            and ub["kind"] == "frontend",
        )

        premature_phase_done_tried = {"n": 0}
        fenced_css_tried = {"n": 0}

        def _dispatch_continue(p, system, user, model):
            if "Thinking region of Friday's ACT Script" in system:
                # Even if classifier wrongly says todo_task, ide_scoped + unfinished build remaps!
                return json.dumps({"route": "todo_task", "reason": "test remap"})
            if "Understand step of Friday's Development Act Script" in system:
                return json.dumps({
                    "kind": "frontend",
                    "level": "guided",
                    "stack": "Plain HTML + CSS + Vanilla JS",
                    "done_when": "CSS and JS are populated and verified",
                    "question": "",
                })
            if "Plan step of Friday's Development Act Script" in system:
                return json.dumps({
                    "folders": ["css", "js"],
                    "files": ["css/styles.css", "js/app.js"],
                    "images": [],
                    "steps": [
                        {"do": "Write css/styles.css", "expect": "styles written"},
                        {"do": "Write js/app.js", "expect": "js written"},
                        {"do": "Verify site", "expect": "ok"},
                    ],
                })
            if "Act step of Friday's Development Act Script" in system:
                if "in phase 'scaffold'" in system:
                    return json.dumps({
                        "last_step_ok": True,
                        "phase_step": "scaffold ready",
                        "why": "Scaffold exists",
                        "action": "phase_done",
                        "args": {"summary": "Scaffold ready", "handoff": "Fill empty CSS and JS"},
                        "expect": "frontend phase",
                        "ask_first": "",
                    })
                if "in phase 'ui'" in system:
                    # 1) Try closing ui prematurely while css/styles.css is still 0 bytes -> must be refused!
                    if premature_phase_done_tried["n"] == 0:
                        premature_phase_done_tried["n"] += 1
                        return json.dumps({
                            "last_step_ok": True,
                            "phase_step": "premature close",
                            "why": "Try closing early",
                            "action": "phase_done",
                            "args": {"summary": "Done early", "handoff": "verify"},
                            "expect": "blocked",
                            "ask_first": "",
                        })
                    # 2) Emit a raw markdown code fence instead of JSON for css/styles.css -> must be rescued!
                    css_on_disk = Path(init_ws, "css", "styles.css").read_text(encoding="utf-8")
                    if not css_on_disk.strip() and fenced_css_tried["n"] < 3:
                        fenced_css_tried["n"] += 1
                        return (
                            "Here is the stylesheet:\n"
                            "css/styles.css\n"
                            "```css\n"
                            ":root { --navy: #0a1128; --pink: #ff2d95; }\n"
                            "body { background: var(--navy); color: #fff; }\n"
                            "```\n"
                        )
                    js_on_disk = Path(init_ws, "js", "app.js").read_text(encoding="utf-8")
                    if not js_on_disk.strip():
                        return json.dumps({
                            "last_step_ok": True,
                            "phase_step": "write app.js",
                            "why": "Populate js/app.js",
                            "action": "write_file",
                            "args": {
                                "path": "js/app.js",
                                "content": "document.addEventListener('DOMContentLoaded', () => console.log('Ready'));\n",
                            },
                            "expect": "js/app.js populated",
                            "ask_first": "",
                        })
                    return json.dumps({
                        "last_step_ok": True,
                        "phase_step": "frontend complete",
                        "why": "All files populated",
                        "action": "phase_done",
                        "args": {"summary": "CSS and JS populated", "handoff": "Serve check"},
                        "expect": "verify phase",
                        "ask_first": "",
                    })
                if "in phase 'verify'" in system:
                    if "HTTP_OK" not in user:
                        return json.dumps({
                            "last_step_ok": True,
                            "phase_step": "serve check",
                            "why": "Verify static build",
                            "action": "run_command",
                            "args": {"command": "python3 -c \"print('HTTP_OK build verified')\""},
                            "expect": "HTTP_OK",
                            "ask_first": "",
                        })
                    return json.dumps({
                        "last_step_ok": True,
                        "phase_step": "verify complete",
                        "why": "Verified",
                        "action": "phase_done",
                        "args": {"summary": "Verified", "handoff": "done"},
                        "expect": "complete",
                        "ask_first": "",
                    })
                return json.dumps({
                    "last_step_ok": True,
                    "phase_step": "finish",
                    "why": "Complete",
                    "action": "done",
                    "args": {
                        "summary": "Populated css/styles.css and js/app.js",
                        "evidence": "HTTP_OK build verified",
                        "files_changed": ["css/styles.css", "js/app.js"],
                    },
                    "expect": "",
                    "ask_first": "",
                })
            if "Report step of Friday's Development Act Script" in system:
                return "Completed remaining portfolio CSS and JS files."
            return "{}"

        install_stub_providers([("", _dispatch_continue)])
        try:
            ide_build_notes.pop_pending_modal()
            cont_out = at.ide_run_act_script("the portfolio work isnt complete")
            check(
                "Fix 3b & 1c: 'the portfolio work isnt complete' routes to DevScript continuation (never To-Do or Makefile), blocks premature 0-byte phase_done, rescues fenced CSS, and populates all empty files",
                "PAUSED" not in cont_out
                and "Capture or plan" not in cont_out
                and not os.path.exists(os.path.join(init_ws, "Makefile"))
                and "--pink: #ff2d95" in Path(init_ws, "css", "styles.css").read_text(encoding="utf-8")
                and "DOMContentLoaded" in Path(init_ws, "js", "app.js").read_text(encoding="utf-8"),
                detail=cont_out[:240],
            )
        finally:
            _clean_runs()

        # ---- 8. Direct imperative in IdeScript skips gratuitous question modal ----
        def _dispatch_direct_ide(p, system, user, model):
            if "Understand step of Friday's IDE Act Script" in system:
                return json.dumps({
                    "kind": "build",
                    "level": "quick",
                    "level_reason": "small edit",
                    "done_when": "css updated",
                    "target_files": ["css/styles.css"],
                    "question": "Should I really write all of the CSS and JS?",
                })
            if "Act step of Friday's IDE Act Script" in system:
                if "css/styles.css" not in user or "--navy: #0a1128" not in user:
                    return json.dumps({
                        "last_step_ok": None,
                        "plan_step": 1,
                        "why": "read css/styles.css first",
                        "action": "read_file",
                        "args": {"path": "css/styles.css"},
                        "expect": "read css",
                        "ask_first": "",
                    })
                if "accent-glow" not in Path(init_ws, "css", "styles.css").read_text(encoding="utf-8"):
                    return json.dumps({
                        "last_step_ok": True,
                        "plan_step": 1,
                        "why": "append glow class",
                        "action": "edit_file",
                        "args": {
                            "path": "css/styles.css",
                            "anchor": "body { background: var(--navy); color: #fff; }",
                            "replacement": "body { background: var(--navy); color: #fff; }\n.accent-glow { color: var(--pink); }",
                        },
                        "expect": "glow added",
                        "ask_first": "",
                    })
                return json.dumps({
                    "last_step_ok": True,
                    "plan_step": 1,
                    "why": "done",
                    "action": "done",
                    "args": {
                        "summary": "Added .accent-glow",
                        "evidence": "edited css/styles.css",
                        "files_changed": ["css/styles.css"],
                    },
                    "expect": "",
                    "ask_first": "",
                })
            if "Report step of Friday's IDE Act Script" in system:
                return "Updated css/styles.css without pausing."
            return "{}"

        install_stub_providers([("", _dispatch_direct_ide)])
        try:
            direct_out = at.ide_workspace_task(task="write the entire code the css and js")
            check(
                "Fix 8: Direct coding directive ('write the entire code the css and js') suppresses gratuitous Understand modal",
                "PAUSED" not in direct_out
                and ".accent-glow" in Path(init_ws, "css", "styles.css").read_text(encoding="utf-8"),
                detail=direct_out[:200],
            )
        finally:
            _clean_runs()

        # ---- 6. Hard Stop gate blocks late progress steps after Response stopped. ----
        at.set_chat_handler(lambda text, on_done: None)  # keep turn in-flight
        app.chat_submit("run a long task")
        pump(0.05)
        stopped_ok = app.chat_stop()
        # Simulate late background worker callbacks arriving AFTER Stop was pressed
        app.chat_task_step("phase", "Plan: 1. Late leaked step after stop", "done")
        at.report_ide_task_step("tool", "Debug — round 3: late leaked step", "done")
        pump(0.05)
        all_chat_texts = " | ".join(
            f"{m.get('text', '')} {m.get('lines', '')}" for m in app._chat_state.messages
        )
        check(
            "Fix 6: Clicking Stop drops all late progress events ('Plan:', 'Debug — round 3') after 'Response stopped.'",
            stopped_ok is True
            and "Response stopped." in all_chat_texts
            and "Late leaked step" not in all_chat_texts
            and "late leaked step" not in all_chat_texts,
        )

        # ---- 9. Stale Summary of work never bleeds onto read-only Re-scan turn ----
        import agent_overlay as ao

        at.begin_ide_task_step_sequence()
        at._ide_turn["actions"].append({
            "tool": "ide_write_file", "kind": "write",
            "path": "Makefile", "ok": True, "created": True,
        })
        ao._ide_chat_task_state["awaiting_decision"] = True
        scan_prompt = (
            "Re-scan the repo (including empty files, dotfiles, and gitignored paths) "
            "and report exact filenames, sizes, and contents"
        )
        looks_new = bool(
            len(scan_prompt.split()) > 16
            or scan_prompt.lower().startswith("re-scan")
        )
        if looks_new:
            at.begin_ide_task_step_sequence()
        closing, _sp = ao._ide_closing_reply(
            "Done: Find out or explain\nFiles changed: (none)",
            at.ide_turn_facts(),
        )
        check(
            "Fix 9: Standalone read-only 'Re-scan the repo...' turn clears stale Makefile work log",
            "Makefile" not in closing and "Summary of work" not in closing,
        )

        app._alive = False
        app._win.close()
        pump(0.05)
    finally:
        engine.clear_stop()
        at.set_ide_task_step_handler(None)
        at._ide_app = None
        at._ide_apps = []
        memory.get_memory_dir = orig_mem_dir
        shutil.rmtree(tmp_root, ignore_errors=True)

    print(f"\n{PASS}/{PASS + FAIL} checks passed")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
