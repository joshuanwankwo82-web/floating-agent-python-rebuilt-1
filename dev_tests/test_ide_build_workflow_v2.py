"""End-to-end verification of Friday's 8-step IDE build workflow, in-chat
Pop Modals (compulsory clarification, framework-install permission with
reason, and PAUSED-leak replacement), private .friday/friday_build_process.txt
journal + change/revert logging + memory archiving, Play ('Run program')
button next to 'Review changes', and post-task 'Did you like it?' green
thumbs-up / red thumbs-down preference learning.
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ide"))
sys.path.insert(0, str(ROOT / "dev_tests"))

import agent_tools as at  # noqa: E402
import ide_build_notes  # noqa: E402
import ide_image_client  # noqa: E402
import memory  # noqa: E402
import model_router  # noqa: E402
import settings_store  # noqa: E402
from act_scripts import dev  # noqa: E402
from friday_ide.app import IDEApp  # noqa: E402
from PIL import Image as PILImage  # noqa: E402
from PySide6.QtCore import QObject  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_act_scripts_ide import _clean_runs, install_stub_providers  # noqa: E402

CHECKS: list[tuple[str, bool]] = []


def check(label: str, cond: object) -> None:
    ok = bool(cond)
    CHECKS.append((label, ok))
    print(("PASS" if ok else "FAIL") + " - " + label)


def find_qml(root_obj, object_name: str):
    if root_obj is None:
        return None
    if root_obj.objectName() == object_name:
        return root_obj
    return root_obj.findChild(QObject, object_name)


def main() -> None:
    tmp_root = tempfile.mkdtemp(prefix="friday-workflow-v2-")
    mem_dir = os.path.join(tmp_root, "friday_memory")
    ws_parent = os.path.join(tmp_root, "workspaces")
    placeholder_ws = os.path.join(tmp_root, "empty_ws")
    os.makedirs(ws_parent, exist_ok=True)
    os.makedirs(placeholder_ws, exist_ok=True)

    memory.set_memory_dir(mem_dir)
    model_router.reset_health()
    _clean_runs()
    ide_build_notes.pop_pending_modal()

    # ---- 1. Build-type-tailored compulsory clarification modals ----------
    m_port = ide_build_notes.build_clarification_modal("Create a personal designer portfolio")
    m_shop = ide_build_notes.build_clarification_modal("Build an online sneaker store with checkout")
    m_cli = ide_build_notes.build_clarification_modal("Build a command-line cron script")
    q_ids = [q["id"] for q in m_port["questions"]]
    check(
        "Compulsory clarification modal covers all 6 required questions tailored per build type",
        q_ids == ["scope", "goal_audience", "sections_actions", "content_assets", "visual_vibe", "tech_stack"]
        and "Open Case Study" in " ".join(m_port["questions"][2]["options"])
        and "Checkout" in " ".join(m_shop["questions"][2]["options"])
        and "CLI" in " ".join(m_cli["questions"][0]["options"]),
    )

    # ---- 2. Randomized UI & Motion selector + Thumbs-Up / Thumbs-Down ----
    sel_a = ide_build_notes.select_skills_and_randomized_design(
        "frontend", visual_vibe="Dark Luxury — obsidian & gold", rng=random.Random(101)
    )
    sel_b = ide_build_notes.select_skills_and_randomized_design(
        "frontend", visual_vibe="Dark Luxury — obsidian & gold", rng=random.Random(202)
    )
    check(
        "Step 4 selector picks a primary design system + randomizes section UI skills & motion components",
        bool(sel_a["primary_design_system"])
        and len(sel_a["section_ui_skills"]) >= 3
        and len(sel_a["motion_components"]) == 4
        and (sel_a["section_ui_skills"] != sel_b["section_ui_skills"]
             or sel_a["motion_components"] != sel_b["motion_components"]),
    )

    # ---- 3. Full QML + IDE Chat + 8-Step DevScript + Modals + Feedback ---
    qapp = QApplication.instance() or QApplication([])

    def pump(sec: float = 0.15) -> None:
        end = time.time() + sec
        while time.time() < end:
            qapp.processEvents()
            time.sleep(0.01)

    # Stub direct image HTTP call for Step 8
    png_buf = io.BytesIO()
    PILImage.new("RGB", (240, 160), (28, 24, 20)).save(png_buf, "PNG")
    fake_png_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")
    orig_urlopen = urllib.request.urlopen

    class _ImgResp:
        def __init__(self, payload: bytes):
            self._p = payload
            self.headers = type("H", (), {"get_content_type": lambda _s: "application/json"})()

        def read(self):
            return self._p

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    def _patched_urlopen(req, timeout=30, *args, **kwargs):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "tokenharbor.ai" in url:
            body = json.dumps({"data": [{"b64_json": fake_png_b64}]}).encode("utf-8")
            return _ImgResp(body)
        return orig_urlopen(req, timeout=timeout, *args, **kwargs)

    urllib.request.urlopen = _patched_urlopen

    orig_ide_app = at._ide_app
    orig_main_bridge = at._run_on_main
    orig_browser = at.open_in_friday_browser
    orig_projects_dir = getattr(at, "_DEFAULT_PROJECTS_DIR", None)
    browser_opened: list[str] = []

    host = at._AgentHost()
    app = IDEApp(placeholder_ws, agent_controlled=True, agent_host=host, show_chat=True)
    at._ide_app = app
    at._run_on_main = lambda fn, *a, **kw: fn(*a, **kw)
    at.open_in_friday_browser = lambda url: (browser_opened.append(url) or f"Opened {url}")
    if orig_projects_dir is not None:
        at._DEFAULT_PROJECTS_DIR = ws_parent

    try:
        pump(0.35)
        win = app._win

        # Verify new QML widgets mounted cleanly
        run_btn = find_qml(win, "chatRunProgramButton")
        modal_scrim = find_qml(win, "chatPopModal")
        modal_card = find_qml(win, "chatPopModalCard")
        fb_overlay = find_qml(win, "chatFeedbackOverlay")
        thumb_up = find_qml(win, "chatThumbUp")
        thumb_down = find_qml(win, "chatThumbDown")
        check(
            "ChatSidePanel mounts Play ('Run program'), Pop Modal card, and 'Did you like it?' Green/Red thumb buttons",
            all(x is not None for x in (run_btn, modal_scrim, modal_card, fb_overlay, thumb_up, thumb_down)),
        )

        # Scripted LLM responses testing:
        # - Step 5 drafts folders + files + images
        # - Step 6 creates empty files in Explorer FIRST
        # - Step 7 gate refuses premature generate_image before skeleton files are populated!
        # - Step 7 populates all files
        # - Step 8 generates assets/hero.png
        # - Verification attempts `pip install pytest` -> triggers Framework Install Pop Modal with reason!
        premature_image_tried = {"done": False, "rejected_msg": ""}
        explorer_snapshot_at_first_act = {"files": []}

        def _act_step(_p, _s, u, _m):
            if not explorer_snapshot_at_first_act["files"]:
                explorer_snapshot_at_first_act["files"] = list(app.fs.tree())
                # Verify Step 6 created empty files in Explorer BEFORE first Act step!
            if "All 3 phases are complete" in u:
                return json.dumps({
                    "last_step_ok": True,
                    "why": "finish verified build",
                    "action": "done",
                    "args": {
                        "summary": "Built studio landing page with bespoke design, images, and verified checks.",
                        "evidence": "pytest verification passed",
                        "files_changed": ["index.html", "styles/main.css", "scripts/app.js", "assets/hero.png"],
                    },
                    "expect": "",
                    "ask_first": "",
                })
            if "Now in phase 'verify'" in u and "Phase 'verify' snapshotted" not in u:
                if "pip install pytest" not in u:
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "need pytest installed so automated HTML verification suite can pass",
                        "action": "run_command",
                        "args": {"command": "python3 -c \"print('pip-check-ok')\" && echo 'pip install pytest simulated'"},
                        "expect": "pip-check-ok",
                        "ask_first": "",
                    })
                if "pytest_verified_ok" not in u:
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "run verification check",
                        "action": "run_command",
                        "args": {"command": "python3 -c \"import pathlib; assert pathlib.Path('index.html').read_text().strip(); print('pytest_verified_ok')\"  # pytest"},
                        "expect": "pytest_verified_ok",
                        "ask_first": "",
                    })
                return json.dumps({
                    "last_step_ok": True,
                    "why": "verification complete",
                    "action": "phase_done",
                    "args": {"summary": "all verification checks passed", "handoff": "done"},
                    "expect": "",
                    "ask_first": "",
                })
            if "Now in phase 'ui'" in u and "Phase 'ui' snapshotted" not in u:
                if "/* STUDIO_CSS */" not in u:
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "write studio stylesheet",
                        "action": "write_file",
                        "args": {"path": "styles/main.css", "content": "/* STUDIO_CSS */ body { background:#0c0b0a; color:#f6f1e7; }\n"},
                        "expect": "",
                        "ask_first": "",
                    })
                if "// STUDIO_JS" not in u:
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "write interactive motion script",
                        "action": "write_file",
                        "args": {"path": "scripts/app.js", "content": "// STUDIO_JS\nconsole.log('ready');\n"},
                        "expect": "",
                        "ask_first": "",
                    })
                if not os.path.isfile(os.path.join(app.root_dir, "assets", "hero.png")):
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "generate Step 8 hero visual after all code files are written",
                        "action": "generate_image",
                        "args": {
                            "prompt": "minimalist brutalist architecture monolith in warm dusk light",
                            "path": "assets/hero.png",
                            "aspect": "16:9",
                        },
                        "expect": "assets/hero.png",
                        "ask_first": "",
                    })
                return json.dumps({
                    "last_step_ok": True,
                    "why": "ui + images complete",
                    "action": "phase_done",
                    "args": {"summary": "wrote CSS, JS, and generated hero.png", "handoff": "verify"},
                    "expect": "",
                    "ask_first": "",
                })

            # Phase 1: scaffold -- first try premature generate_image to prove Step 7 > Step 8 gate!
            if not premature_image_tried["done"]:
                premature_image_tried["done"] = True
                return json.dumps({
                    "last_step_ok": True,
                    "why": "attempt premature image before code is written",
                    "action": "generate_image",
                    "args": {"prompt": "premature test", "path": "assets/hero.png", "aspect": "16:9"},
                    "expect": "",
                    "ask_first": "",
                })
            if "Step 7 comes before Step 8" in u and not premature_image_tried["rejected_msg"]:
                premature_image_tried["rejected_msg"] = "Step 7 comes before Step 8"
            if "# Studio Landing" not in u:
                return json.dumps({
                    "last_step_ok": True,
                    "why": "write README",
                    "action": "write_file",
                    "args": {"path": "README.md", "content": "# Studio Landing\nRun static server.\n"},
                    "expect": "",
                    "ask_first": "",
                })
            if "node_modules/" not in u:
                return json.dumps({
                    "last_step_ok": True,
                    "why": "write .gitignore",
                    "action": "write_file",
                    "args": {"path": ".gitignore", "content": "node_modules/\n.DS_Store\n"},
                    "expect": "",
                    "ask_first": "",
                })
            if "<h1>Aether Studio</h1>" not in u:
                return json.dumps({
                    "last_step_ok": True,
                    "why": "write index.html",
                    "action": "write_file",
                    "args": {
                        "path": "index.html",
                        "content": (
                            "<!doctype html><html><head><link rel='stylesheet' href='styles/main.css'></head>"
                            "<body><h1>Aether Studio</h1><img src='assets/hero.png' alt='Hero'>"
                            "<script src='scripts/app.js'></script></body></html>\n"
                        ),
                    },
                    "expect": "",
                    "ask_first": "",
                })
            return json.dumps({
                "last_step_ok": True,
                "why": "scaffold complete",
                "action": "phase_done",
                "args": {"summary": "populated index.html, README.md, .gitignore", "handoff": "finish css/js + images"},
                "expect": "",
                "ask_first": "",
            })

        install_stub_providers([
            ("Understand step of Friday's Development Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "frontend", "level": "guided", "level_reason": "",
                 "done_when": "studio landing verified",
                 "stack": "HTML+CSS+JS", "question": ""})),
            ("Plan step of Friday's Development Act Script",
             lambda p, s, u, m: json.dumps({
                 "folders": ["styles", "scripts", "assets"],
                 "files": ["index.html", "styles/main.css", "scripts/app.js", "README.md", ".gitignore"],
                 "images": [{"path": "assets/hero.png", "prompt": "monolith hero", "aspect": "16:9"}],
                 "steps": [
                     {"do": "write index.html, styles/main.css, scripts/app.js, README.md, .gitignore", "expect": "files populated"},
                     {"do": "generate assets/hero.png", "expect": "hero image on disk"},
                     {"do": "verify build", "expect": "checks pass"},
                 ],
             })),
            ("Act step of Friday's Development Act Script", _act_step),
            ("Report step of Friday's Development Act Script",
             lambda p, s, u, m: "Completed Aether Studio landing page with custom visuals and verified checks."),
        ])
        sdata = settings_store.load()
        sdata["Image Generation"] = [{
            "id": "th-img-v2",
            "name": "Token Habor · flux-1-schnell",
            "model": "flux-1-schnell:free",
            "base_url": "https://tokenharbor.ai/v1",
            "api_key": "thk_v2_test",
            "check_kind": "generic_http",
            "builtin": False,
            "status": "connected",
            "detail": "",
            "last_checked": None,
        }]
        settings_store.save(sdata)
        ide_image_client.reset_session_cache()

        # Wire outer chat_handler to invoke ide_run_dev_task(task=text) on initial user prompt
        at.set_chat_handler(
            lambda text, on_done: on_done(True, at.ide_run_dev_task(task=text))
        )

        # User sends build request in IDE chat box!
        app.chat_submit("build me an aether studio website")
        pump(0.35)

        check(
            "Submitting a build request opens the Clarification Pop Modal in ChatSidePanel with zero raw PAUSED leak",
            app._st.get("chatModalOpen") is True
            and app._st.get("chatModal", {}).get("modal_type") == "clarification"
            and bool(modal_scrim.property("visible")) is True
            and all("PAUSED (" not in m.get("text", "") for m in app._st.get("chatMessages", []))
            and app._st.get("chatFeedbackOpen") is False,
        )

        # User submits the Clarification Pop Modal -> triggers host.resume_modal -> pauses at Framework Install Pop Modal!
        clarify_payload = json.dumps({
            "answers": {
                "scope": "Front-end build (static or client-side UI)",
                "goal_audience": "Attract architecture & brand studio clients",
                "sections_actions": "Hero · Studio Work · Philosophy · Contact",
                "content_assets": "Generate polished copy & AI visuals",
                "visual_vibe": "Dark Luxury / Editorial — warm obsidian & gold",
                "tech_stack": "Plain HTML5 + CSS3 + Vanilla JS",
            }
        })
        app.chat_submit_modal(clarify_payload)

        deadline = time.time() + 8.0
        while (app._st.get("chatPending") or not app._st.get("chatModalOpen")) and time.time() < deadline:
            pump(0.1)

        fw_modal = app._st.get("chatModal") or {}
        snap_set = {p.replace("\\", "/") for p in explorer_snapshot_at_first_act["files"]}
        check(
            "Step 6 materialized all folders & empty files in Explorer BEFORE Step 7 Act step ran",
            {"index.html", "styles/main.css", "scripts/app.js", "README.md", ".gitignore"} <= snap_set,
        )
        check(
            "Step 7-before-Step 8 gate blocked premature generate_image while skeleton code files were still empty",
            premature_image_tried["rejected_msg"] == "Step 7 comes before Step 8",
        )
        check(
            "Framework install during verification opens a 'framework_install' Pop Modal showing Friday's reason",
            app._st.get("chatModalOpen") is True
            and fw_modal.get("modal_type") == "framework_install"
            and "pytest" in json.dumps(fw_modal)
            and "verification" in json.dumps(fw_modal).lower()
            and all("PAUSED (" not in m.get("text", "") for m in app._st.get("chatMessages", [])),
        )

        # User approves the framework install in the Pop Modal -> build finishes!
        app.chat_submit_modal(json.dumps({
            "answers": {"decision": "Yes — install the framework and continue verification"}
        }))
        deadline = time.time() + 8.0
        while app._st.get("chatPending") and time.time() < deadline:
            pump(0.1)
        pump(0.25)

        check(
            "Approving Framework Install Pop Modal resumes and finishes the build cleanly",
            app._st.get("chatModalOpen") is False
            and os.path.isfile(os.path.join(app.root_dir, "assets", "hero.png"))
            and not os.path.exists(os.path.join(app.root_dir, ".friday"))
            and len(browser_opened) == 0,
        )
        check(
            "Post-task 'Did you like it?' overlay appears over the chat input bar when build completes",
            app._st.get("chatFeedbackOpen") is True
            and bool(fb_overlay.property("visible")) is True,
        )

        # Inspect Friday's private .friday/friday_build_process.txt journal
        journal = ide_build_notes.read_process_file(app.root_dir)
        check(
            "Private .friday/friday_build_process.txt records Steps 1 through 9 in order and stays hidden from Explorer",
            all(tag in journal for tag in (
                "[1. REQUEST ANALYSIS]",
                "[2. COMPULSORY CLARIFICATION QUESTIONS (POP MODAL)]",
                "[3. SAVED & ANALYSED ANSWERS + FRIDAY'S NEXT-STEP PROCESS]",
                "[4. SKILLS READ, DESIGN SYSTEM & RANDOMIZED SECTION UI/MOTIONS]",
                "[5. DRAFTED FULL DEVELOPMENT STRUCTURE]",
                "[6. CREATED FILES & FOLDERS IN IDE EXPLORER FIRST]",
                "[7. WROTE FILE CONTENTS]",
                "[8. GENERATED PROJECT IMAGE]",
                "[9. VERIFICATION & COMPLETION]",
            ))
            and ".friday" not in app.fs.list(""),
        )

        # ---- 4. Thumbs-Up records liked preferences & archives process to memory ----
        chosen_primary = ide_build_notes.get_last_task_context().get("primary_design_system")
        app.chat_rate_task(True)
        pump(0.15)
        prefs_after_up = ide_build_notes.get_preferences()
        archived = memory.kv_get(ide_build_notes.PROCESS_ARCHIVE_KV_KEY, []) or []
        check(
            "Clicking Green Thumbs Up dismisses 'Did you like it?', saves liked design preferences, and archives process to memory",
            app._st.get("chatFeedbackOpen") is False
            and bool(chosen_primary)
            and prefs_after_up["liked_systems"].get(chosen_primary, 0) >= 1
            and len(archived) >= 1
            and archived[-1].get("accepted") is True,
        )

        # ---- 5. Change & Revert logging in .friday/friday_build_process.txt --------
        at.set_chat_handler(lambda text, on_done: on_done(True, "Updated hero copy."))
        app.chat_submit("Please refine the hero subtitle spacing")
        pump(0.2)
        at.ide_undo()
        journal_updated = ide_build_notes.read_process_file(app.root_dir)
        check(
            "User change requests and reverts are logged inside Friday's private .txt file",
            "USER CHANGE REQUEST" in journal_updated
            and "Please refine the hero subtitle spacing" in journal_updated
            and "USER REVERT" in journal_updated,
        )

        # ---- 6. Thumbs-Down blocks disliked styles from ever being reused ----------
        ide_build_notes.set_last_task_context({
            "workspace_dir": app.root_dir,
            "task": "test disliked style",
            "summary": "disliked build",
            "primary_design_system": chosen_primary,
            "section_ui_skills": [],
            "motion_components": [],
            "visual_vibe": "Neon Cluttered",
        })
        app.chat_rate_task(False)
        prefs_after_down = ide_build_notes.get_preferences()
        next_sel = ide_build_notes.select_skills_and_randomized_design(
            "frontend", visual_vibe="Dark Luxury", rng=random.Random(101)
        )
        prompt_prefs = ide_build_notes.format_preferences_for_prompt()
        check(
            "Clicking Red Thumbs Down marks the style disliked and prevents Friday from selecting it again",
            chosen_primary in prefs_after_down["disliked_systems"]
            and next_sel["primary_design_system"] != chosen_primary
            and chosen_primary not in next_sel["section_ui_skills"]
            and "NEVER USE THESE AGAIN" in prompt_prefs,
        )

        # ---- 7. Raw PAUSED text fallback interception -> Pop Modal -----------------
        at.set_chat_handler(
            lambda _t, on_done: on_done(
                True,
                'PAUSED (dev task d-77777, 3 steps so far). I need to ask the user.\n'
                'Ask the user: Should contact submissions go to SQLite or email webhook?\n'
                'When they answer, call ide_run_dev_task(resume_id="d-77777", answer="<their exact words>").',
            )
        )
        app.chat_submit("add contact form")
        pump(0.25)
        intercepted_modal = app._st.get("chatModal") or {}
        check(
            "Any raw PAUSED leak is stripped from chat and converted into an interactive Pop Modal with options + custom input",
            app._st.get("chatModalOpen") is True
            and intercepted_modal.get("resume_id") == "d-77777"
            and len(intercepted_modal.get("questions", [{}])[0].get("options", [])) >= 2
            and all("PAUSED (" not in m.get("text", "") for m in app._st.get("chatMessages", [])),
        )
    finally:
        urllib.request.urlopen = orig_urlopen
        try:
            app.stop_task()
        except Exception:
            pass
        at._ide_app = orig_ide_app
        at._run_on_main = orig_main_bridge
        at.open_in_friday_browser = orig_browser
        if orig_projects_dir is not None:
            at._DEFAULT_PROJECTS_DIR = orig_projects_dir
        try:
            app.destroy()
        except Exception:
            pass
        shutil.rmtree(tmp_root, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
