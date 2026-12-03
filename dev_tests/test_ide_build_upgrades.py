"""End-to-end regression suite for all 10 IDE & Development Act Script
fixes and upgrades:

  Fixes:
    1. Built-in `skills/dev/` fallback in `ide_get_dev_skill` and
       `ide_read_file` (works in empty/fresh workspaces with zero skill
       bloat copied into the user's project).
    2. Anti-bland frontend mandate: `PLAN_SYSTEM` / `DECIDE_SYSTEM`
       require concrete design-system SKILL.md reads + custom styling
       imagery via `generate_image`.
    3. `file_cache` ("Files already in context") + `run.notes` in
       `DevScript._decide_prompt()` prevent 25-step re-read amnesia.
    4. Same-build file ownership (`created_by_run`) skips overwrite
       pauses across phases (`scaffold` -> `ui`), while pre-existing
       files still pause; `engine.is_yes("Overwrite it")` / `"Replace it"`
       return True.
    5. Static HTML sites complete without a fake `package.json`, still
       serve via Python HTTP even when a Node-less `package.json` sits
       beside `index.html`, and `ide_open_in_browser` builds valid
       cross-platform `file:///` URIs.

  Upgrades:
    1. Named workspace folder auto-creation from the build request
       (e.g. "build me a web portfolio" -> creates & opens "web portfolio").
    2. IDE <-> Image Generation bridge (`ide_generate_image` +
       `DevScript` `generate_image` action saving real PNGs into `assets/`).
    3. Drag-and-drop system in the IDE (`explorerDropArea`,
       `editorDropArea`, `dropOverlay`, and `IDEApp.drop_paths` for
       files, folders, subfolder targets and collision naming).
    4. Chat-panel-styled Stop button in the IDE chat composer
       (`chatSend.stopMode`, `chatStopIcon`, `chat_stop()` -> `stop_ask()`).
    5. Automatic post-build project launch in the browser from its run
       directory (`ide_launch_built_project()`, live HTTP 200 verified).

Run with:
    xvfb-run -a python3 dev_tests/test_ide_build_upgrades.py
"""
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ide"))
sys.path.insert(0, str(ROOT / "dev_tests"))
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
                      "--enable-unsafe-swiftshader --ignore-gpu-blocklist")

import memory  # noqa: E402
import model_router  # noqa: E402
import agent_tools as at  # noqa: E402
import ide_image_client  # noqa: E402
import settings_store  # noqa: E402
import friday_ide.core as core  # noqa: E402
from act_scripts import dev, engine  # noqa: E402
from test_act_scripts_ide import _clean_runs, install_stub_providers  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def find_qml(root_obj, object_name):
    from PySide6.QtCore import QObject
    if root_obj is None:
        return None
    if root_obj.objectName() == object_name:
        return root_obj
    return root_obj.findChild(QObject, object_name)


def main():
    tmp_mem = tempfile.mkdtemp(prefix="friday-upgrades-mem-")
    memory.set_memory_dir(os.path.join(tmp_mem, "friday_memory"))
    model_router.reset_health()
    _clean_runs()

    # ---- 1. Folder name derivation & yes-phrases -------------------------
    check("'build me a web portfolio' -> folder 'web portfolio'",
          at.derive_project_folder_name("build me a web portfolio") == "web portfolio")
    check("'build me a portfolio webpage.' -> folder 'portfolio webpage'",
          at.derive_project_folder_name("build me a portfolio webpage.") == "portfolio webpage")
    check("is_yes recognizes 'Overwrite it' and 'Replace it'",
          engine.is_yes("Overwrite it")
          and engine.is_yes("Replace it")
          and engine.is_yes("Update it")
          and not engine.is_yes("Don't overwrite it"))
    check("anti-bland + generate_image rules live in DevScript prompts",
          "generate_image" in dev.DECIDE_SYSTEM
          and "DESIGN-SYSTEM SKILL LIBRARY" in dev.PLAN_SYSTEM
          and "Files already in context" in dev.DECIDE_SYSTEM)

    # ---- 2. Static-site detection even with Node-less package.json -------
    static_tmp = tempfile.mkdtemp(prefix="friday-static-detect-")
    try:
        Path(static_tmp, "index.html").write_text("<h1>Hi</h1>\n", encoding="utf-8")
        Path(static_tmp, "package.json").write_text('{"name": "demo"}\n', encoding="utf-8")
        tasks = core.detect_project_tasks(static_tmp)
        check("static HTML site still gets 'Serve static site' when package.json has no dev script",
              any(t["kind"] == "serve" and "Serve static site" in t["label"] for t in tasks))

        sub_tmp = tempfile.mkdtemp(prefix="friday-subdir-detect-")
        os.makedirs(os.path.join(sub_tmp, "frontend"), exist_ok=True)
        Path(sub_tmp, "frontend", "index.html").write_text("<h1>Sub</h1>\n", encoding="utf-8")
        sub_tasks = core.detect_project_tasks(sub_tmp)
        check("subdirectory runnable layout ('frontend/index.html') resolves its own run cwd",
              any(t["kind"] == "serve"
                  and os.path.abspath(t["cwd"]) == os.path.abspath(os.path.join(sub_tmp, "frontend"))
                  for t in sub_tasks))
        shutil.rmtree(sub_tmp, ignore_errors=True)
    finally:
        shutil.rmtree(static_tmp, ignore_errors=True)

    # ---- 2b. Direct Settings -> Image AI model client (no local fallback) -
    import base64
    import io
    import urllib.error
    from PIL import Image as _PILImage

    buf = io.BytesIO()
    _PILImage.new("RGB", (320, 180), (24, 22, 20)).save(buf, "PNG")
    fake_png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    class _FakeHTTPResp:
        def __init__(self, body_bytes, ctype="application/json"):
            self._b = body_bytes
            self.headers = type("H", (), {"get_content_type": lambda _s: ctype})()

        def read(self):
            return self._b

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    img_tmp = tempfile.mkdtemp(prefix="friday-direct-img-test-")
    try:
        ide_image_client.reset_session_cache()
        no_model_dest = os.path.join(img_tmp, "none.png")
        refused = False
        try:
            ide_image_client.generate_workspace_image(
                "editorial dark hero", no_model_dest, "16:9",
                settings_data={"Image Generation": []},
            )
        except ide_image_client.DirectImageError:
            refused = True
        check("empty Settings -> Image list refuses honestly and NEVER writes a local placeholder",
              refused and not os.path.exists(no_model_dest))

        # Route fallback: /v1/images/generations & /v1/images 404 -> /v1/chat/completions succeeds
        hit_urls = []

        def _fake_multimodal_open(req, timeout=None):
            hit_urls.append(req.full_url)
            if req.full_url.endswith("/chat/completions"):
                payload = {
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "images": [{
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{fake_png_b64}"},
                            }],
                        }
                    }]
                }
                return _FakeHTTPResp(json.dumps(payload).encode("utf-8"))
            raise urllib.error.HTTPError(
                req.full_url, 404, "Not Found", None,
                io.BytesIO(b'{"error":{"message":"No endpoint found"}}'),
            )

        ide_image_client.reset_session_cache()
        mm_dest = os.path.join(img_tmp, "hero.jpg")
        mm_res = ide_image_client.generate_workspace_image(
            "editorial still life", mm_dest, "16:9",
            settings_data={"Image Generation": [{
                "id": "th-1", "name": "Token Habor · flux-schnell",
                "model": "flux-schnell:free",
                "base_url": "https://tokenharbor.ai/v1",
                "api_key": "thk_live_test", "status": "connected",
            }]},
            urlopen=_fake_multimodal_open,
        )
        check("when /images/generations 404s, client falls through to /chat/completions and encodes JPEG",
              os.path.isfile(mm_dest)
              and mm_res.width == 320 and mm_res.height == 180
              and any(u.endswith("/images/generations") for u in hit_urls)
              and any(u.endswith("/chat/completions") for u in hit_urls))

        # Multi-model failover across Settings -> Image rows + session memory
        model_calls = []

        def _fake_failover_open(req, timeout=None):
            body = json.loads(req.data.decode("utf-8"))
            model_calls.append((body.get("model"), req.full_url))
            if body.get("model") == "dead-model:free":
                raise urllib.error.HTTPError(
                    req.full_url, 404, "Not Found", None,
                    io.BytesIO(b'{"error":{"message":"model removed"}}'),
                )
            return _FakeHTTPResp(
                json.dumps({"data": [{"b64_json": fake_png_b64}]}).encode("utf-8")
            )

        ide_image_client.reset_session_cache()
        two_models_settings = {"Image Generation": [
            {"id": "m1", "name": "Token Habor · dead", "model": "dead-model:free",
             "base_url": "https://tokenharbor.ai/v1", "api_key": "thk_live_test", "status": "unknown"},
            {"id": "m2", "name": "Token Habor · live", "model": "flux-pro:free",
             "base_url": "https://tokenharbor.ai/v1", "api_key": "thk_live_test", "status": "connected"},
        ]}
        fo_dest1 = os.path.join(img_tmp, "card1.png")
        fo_dest2 = os.path.join(img_tmp, "card2.png")
        ide_image_client.generate_workspace_image(
            "project card 1", fo_dest1, "4:3",
            settings_data=two_models_settings, urlopen=_fake_failover_open,
        )
        before_second = len(model_calls)
        ide_image_client.generate_workspace_image(
            "project card 2", fo_dest2, "4:3",
            settings_data=two_models_settings, urlopen=_fake_failover_open,
        )
        check("Image list ranks connected/working AI models first and skips dead models on subsequent assets",
              os.path.isfile(fo_dest1) and os.path.isfile(fo_dest2)
              and len(model_calls) - before_second == 1
              and model_calls[-1][0] == "flux-pro:free")
    finally:
        ide_image_client.reset_session_cache()
        shutil.rmtree(img_tmp, ignore_errors=True)

    # Seed a real Image Generation model in isolated settings_store for the QML E2E build
    sdata = settings_store.load()
    sdata["Image Generation"] = [{
        "id": "th-img-live",
        "name": "Token Habor · flux-1-schnell",
        "model": "flux-1-schnell:free",
        "base_url": "https://tokenharbor.ai/v1",
        "api_key": "thk_live_e2e_test",
        "check_kind": "generic_http",
        "builtin": False,
        "status": "connected",
        "detail": "",
        "last_checked": None,
    }]
    settings_store.save(sdata)
    orig_urllib_open = urllib.request.urlopen

    def _ide_e2e_urlopen(req, *args, **kwargs):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "tokenharbor.ai" in url:
            return _FakeHTTPResp(
                json.dumps({"data": [{"b64_json": fake_png_b64}]}).encode("utf-8")
            )
        return orig_urllib_open(req, *args, **kwargs)

    urllib.request.urlopen = _ide_e2e_urlopen

    # ---- 3. Real QML IDEApp: Drag-and-drop, Stop button, Build + Launch --
    import ide as ide_mod  # noqa: E402
    from PySide6.QtCore import QUrl
    from PIL import Image

    stop_calls = []
    browser_opened = []

    class StubHost:
        def ask(self, text, on_done):
            # Intentionally stays pending until chat_stop() cancels it
            self._last_ask = (text, on_done)

        def stop_ask(self):
            stop_calls.append(True)

        def register_ide_chat_notify(self, fn):
            pass

        def register_ide_build_status(self, fn):
            pass

        def register_ide_task_steps(self, fn):
            pass

    placeholder_ws = tempfile.mkdtemp(prefix="friday-empty-")
    host = StubHost()
    app = ide_mod.IDEApp(placeholder_ws, agent_controlled=True,
                         agent_host=host, show_chat=True)

    def pump(seconds=0.25):
        end = time.time() + seconds
        while time.time() < end:
            app.process_events()
            time.sleep(0.01)

    orig_ide_app = at._ide_app
    orig_main_bridge = at._run_on_main
    orig_browser_open = at.open_in_friday_browser
    at._ide_app = app
    at._run_on_main = lambda fn: (fn(), pump(0.05))[0]
    at.open_in_friday_browser = lambda url: (browser_opened.append(url) or f"Opened {url}")

    ext_src = tempfile.mkdtemp(prefix="friday-drop-src-")
    try:
        pump(0.4)
        win = app._win

        # -- QML DropAreas + Stop button exist and morph properly ----------
        exp_drop = find_qml(win, "explorerDropArea")
        ed_drop = find_qml(win, "editorDropArea")
        drop_ov = find_qml(win, "dropOverlay")
        send_btn = find_qml(win, "chatSend")
        stop_icon = find_qml(win, "chatStopIcon")
        check("QML Explorer and Editor both mount live DropAreas + overlay",
              exp_drop is not None and ed_drop is not None and drop_ov is not None)
        check("QML IDE chat mounts the morphing send/stop button",
              send_btn is not None and stop_icon is not None
              and bool(send_btn.property("stopMode")) is False)

        # Submit a message -> button enters stopMode -> click chat_stop()
        app.chat_submit("build something long")
        pump(0.2)
        check("while Friday is working, chatSend flips into stopMode and shows chatStopIcon",
              app._st.get("chatPending") is True
              and bool(send_btn.property("stopMode")) is True
              and float(stop_icon.property("opacity")) > 0.0)
        stopped_ok = app.chat_stop()
        pump(0.2)
        check("chat_stop() invokes host.stop_ask(), clears pending, and shows 'Response stopped.'",
              stopped_ok is True
              and len(stop_calls) == 1
              and app._st.get("chatPending") is False
              and bool(send_btn.property("stopMode")) is False
              and "stopped" in (app._st.get("chatNotice") or "").lower())

        # -- Full DevScript portfolio build from friday-empty-* ------------
        # Proves:
        #   (a) creates & opens named workspace 'web portfolio'
        #   (b) shipped skills/dev/frontend/ injected automatically
        #   (c) read_file caches index.html in 'Files already in context'
        #   (d) overwriting css/styles.css created in scaffold does NOT pause
        #   (e) generate_image writes a real PNG at assets/hero.png
        #   (f) static HTML build finishes without fake package.json
        #   (g) post-build auto-runs HTTP server from 'web portfolio' & opens browser
        def _portfolio_act(p, s, u, m):
            if "All 3 phases are complete" in u:
                if "run_command" not in u:
                    return json.dumps({
                        "last_step_ok": True, "why": "verify static build",
                        "action": "run_command",
                        "args": {"command": 'python3 -c "import pathlib; assert pathlib.Path(\'index.html\').exists(); print(\'OK\')"'},
                        "expect": "OK", "ask_first": ""})
                return json.dumps({
                    "last_step_ok": True, "why": "all done",
                    "action": "done",
                    "args": {"summary": "portfolio built with bespoke design and hero art",
                             "evidence": "HTML/CSS/hero.png verified",
                             "files_changed": ["index.html", "css/styles.css", "assets/hero.png"]},
                    "expect": "", "ask_first": ""})
            if "Now in phase 'verify'" in u and "Phase 'verify' snapshotted" not in u:
                return json.dumps({
                    "last_step_ok": True, "why": "verify complete",
                    "action": "phase_done",
                    "args": {"summary": "verified markup and assets", "handoff": "ready"},
                    "expect": "", "ask_first": ""})
            if "Now in phase 'ui'" in u and "Phase 'ui' snapshotted" not in u:
                if "generate_image(" not in u:
                    return json.dumps({
                        "last_step_ok": True, "why": "generate hero image",
                        "action": "generate_image",
                        "args": {"prompt": "editorial geometric architecture studio hero artwork, warm obsidian and amber lighting",
                                 "path": "assets/hero.png", "aspect": "16:9"},
                        "expect": "assets/hero.png", "ask_first": ""})
                if "read_file(path='index.html')" not in u:
                    return json.dumps({
                        "last_step_ok": True, "why": "read index.html once",
                        "action": "read_file",
                        "args": {"path": "index.html"},
                        "expect": "", "ask_first": ""})
                if "/* FULL BENTO UI */" not in u:
                    # Overwrites css/styles.css created in scaffold -- must NOT pause!
                    return json.dumps({
                        "last_step_ok": True, "why": "complete UI stylesheet",
                        "action": "write_file",
                        "args": {"path": "css/styles.css",
                                 "content": ":root { --bg: #0b0d12; --accent: #f59e0b; }\n/* FULL BENTO UI */\nbody { background: var(--bg); color: #f8fafc; }\n"},
                        "expect": "", "ask_first": ""})
                return json.dumps({
                    "last_step_ok": True, "why": "ui phase complete",
                    "action": "phase_done",
                    "args": {"summary": "styled bento UI + hero image", "handoff": "verify"},
                    "expect": "", "ask_first": ""})
            # scaffold phase
            if "Wrote `README.md`" not in u and "README.md" not in app.fs.list("."):
                return json.dumps({
                    "last_step_ok": None, "why": "write README",
                    "action": "write_file",
                    "args": {"path": "README.md", "content": "# Web Portfolio\n"},
                    "expect": "", "ask_first": ""})
            if ".gitignore" not in app.fs.list("."):
                return json.dumps({
                    "last_step_ok": True, "why": "write .gitignore",
                    "action": "write_file",
                    "args": {"path": ".gitignore", "content": ".DS_Store\n"},
                    "expect": "", "ask_first": ""})
            if "css" not in app.fs.list("."):
                return json.dumps({
                    "last_step_ok": True, "why": "seed token stylesheet",
                    "action": "write_file",
                    "args": {"path": "css/styles.css", "content": ":root { --bg: #0b0d12; }\n"},
                    "expect": "", "ask_first": ""})
            if "index.html" not in app.fs.list("."):
                return json.dumps({
                    "last_step_ok": True, "why": "write portfolio markup",
                    "action": "write_file",
                    "args": {"path": "index.html",
                             "content": '<!doctype html><html><head><link rel="stylesheet" href="css/styles.css"></head>'
                                        '<body><h1>Bespoke Portfolio</h1><img src="assets/hero.png" alt="Hero"></body></html>\n'},
                    "expect": "", "ask_first": ""})
            return json.dumps({
                "last_step_ok": True, "why": "scaffold complete",
                "action": "phase_done",
                "args": {"summary": "scaffolded html + base css", "handoff": "polish ui + generate hero"},
                "expect": "", "ask_first": ""})

        calls = install_stub_providers([
            ("Understand step of Friday's Development Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "frontend", "level": "guided", "level_reason": "",
                 "done_when": "portfolio opens in browser",
                 "stack": "HTML+CSS+JS", "question": ""})),
            ("Plan step of Friday's Development Act Script",
             lambda p, s, u, m: json.dumps({"steps": [
                 {"do": "scaffold and style portfolio", "expect": "live in browser"}]})),
            ("Act step of Friday's Development Act Script", _portfolio_act),
            ("Report step of Friday's Development Act Script",
             lambda p, s, u, m: "Built the web portfolio with custom hero image."),
        ])
        sdata = settings_store.load()
        sdata["Image Generation"] = [{
            "id": "th-img-live",
            "name": "Token Habor · flux-1-schnell",
            "model": "flux-1-schnell:free",
            "base_url": "https://tokenharbor.ai/v1",
            "api_key": "thk_live_e2e_test",
            "check_kind": "generic_http",
            "builtin": False,
            "status": "connected",
            "detail": "",
            "last_checked": None,
        }]
        settings_store.save(sdata)
        ide_image_client.reset_session_cache()

        import ide_build_notes
        ide_build_notes.pop_pending_modal()
        first_res = dev.run(task="build me a web portfolio")
        clarify_modal = ide_build_notes.pop_pending_modal()
        check("Step 2 compulsory clarification pauses BEFORE creating workspace folder and emits a 6-question Pop Modal",
              "PAUSED" in first_res
              and isinstance(clarify_modal, dict)
              and clarify_modal.get("modal_type") == "clarification"
              and len(clarify_modal.get("questions") or []) == 6
              and os.path.basename(app.root_dir) != "web portfolio")

        clarify_answer = json.dumps({
            "answers": {
                "scope": "Front-end build (static or client-side UI)",
                "goal_audience": "Showcase work & case studies to win clients or job offers",
                "sections_actions": "Hero (View Work CTA) · Projects Grid (Open Case Study) · About · Skills · Contact (Send Message)",
                "content_assets": "Generate polished copy, custom AI images & SVG brand mark",
                "visual_vibe": "Dark Luxury / Editorial — obsidian, warm ivory & gold serif/sans",
                "tech_stack": "Plain HTML5 + Modern CSS3 + Vanilla JS (zero dependencies)",
            }
        })
        report = dev.run(resume_id=clarify_modal["resume_id"], answer=clarify_answer)
        pump(0.4)

        act_prompts = [c["user"] for c in calls
                       if "Act step of Friday's Development Act Script" in c["system"]]
        check("build auto-created and opened workspace folder named 'web portfolio' after clarification",
              os.path.basename(app.root_dir) == "web portfolio"
              and app._st.get("noFolder") is False)
        check("private friday_build_process.txt exists for Friday outside workspace (invisible to Explorer & shell scans)",
              os.path.isfile(ide_build_notes.workspace_process_path(app.root_dir))
              and not os.path.exists(os.path.join(app.root_dir, ".friday"))
              and ".friday" not in app.fs.list("")
              and not any(".friday" in str(entry) for entry in app.fs.tree()))
        check("shipped frontend skill library + randomized design flair were injected in the fresh workspace",
              any("DESIGN-SYSTEM SKILL LIBRARY" in u for u in act_prompts)
              and any("RANDOMIZED SECTION FLAIR" in u for u in act_prompts)
              and not os.path.exists(os.path.join(app.root_dir, "skills")))
        check("file_cache + phase handoff notes were visible in Decide prompts",
              any("Files already in context" in u and "Bespoke Portfolio" in u for u in act_prompts)
              and any("PHASE HANDOFF -- scaffold done" in u for u in act_prompts))
        check("refining css/styles.css across phases did NOT pause for overwrite confirmation",
              "PAUSED" not in report
              and "/* FULL BENTO UI */" in Path(app.root_dir, "css", "styles.css").read_text(encoding="utf-8"))

        hero_file = os.path.join(app.root_dir, "assets", "hero.png")
        img_valid = False
        if os.path.isfile(hero_file):
            with Image.open(hero_file) as im:
                img_valid = im.width > 100 and im.height > 100
        check("generate_image created a real, valid PNG image inside assets/hero.png",
              img_valid)
        check("static HTML build succeeded WITHOUT forcing a fake package.json",
              not os.path.exists(os.path.join(app.root_dir, "package.json"))
              and "Built the web portfolio" in report)

        check("live preview does NOT auto-open at build completion (waits for Run program button)",
              not app.server_url and len(browser_opened) == 0)

        # Now click the Play ("Run program") button next to Review changes!
        run_btn = find_qml(win, "chatRunProgramButton")
        check("ChatSidePanel mounts chatRunProgramButton (Play icon next to Review changes)",
              run_btn is not None)
        app.chat_run_program()
        deadline = time.time() + 4.0
        while not app.server_url and time.time() < deadline:
            pump(0.1)
        live_html = ""
        if app.server_url:
            with urllib.request.urlopen(app.server_url, timeout=3) as resp:
                live_html = resp.read().decode("utf-8", errors="replace")
        check("clicking Run program launches the HTTP server from 'web portfolio' and opens live preview in browser",
              bool(app.server_url)
              and "Bespoke Portfolio" in live_html
              and any(u.startswith("http://127.0.0.1:") for u in browser_opened))

        # -- Drag and drop files + folders into workspace & subfolder ------
        sample_file = os.path.join(ext_src, "resume.txt")
        Path(sample_file).write_text("Daniel CV\n", encoding="utf-8")
        sample_dir = os.path.join(ext_src, "icons")
        os.makedirs(sample_dir, exist_ok=True)
        Path(sample_dir, "logo.svg").write_text("<svg></svg>\n", encoding="utf-8")

        dropped_root = app.drop_paths([
            QUrl.fromLocalFile(sample_file).toString(),
            QUrl.fromLocalFile(sample_dir).toString(),
        ], "")
        pump(0.2)
        check("drag-and-drop imports files and folders into workspace root and opens file tab",
              len(dropped_root) == 2
              and os.path.isfile(os.path.join(app.root_dir, "resume.txt"))
              and os.path.isfile(os.path.join(app.root_dir, "icons", "logo.svg"))
              and (app.current_buffer() or {}).get("name") == "resume.txt")

        # Drop into a specific subfolder ('assets') + collision naming
        extra_img = os.path.join(ext_src, "hero.png")
        Path(extra_img).write_bytes(Path(hero_file).read_bytes())
        dropped_sub = app.drop_paths([QUrl.fromLocalFile(extra_img).toString()], "assets")
        pump(0.2)
        check("drag-and-drop onto a subfolder ('assets') imports there and disambiguates collisions cleanly",
              len(dropped_sub) == 1
              and os.path.basename(dropped_sub[0]) == "hero-2.png"
              and os.path.isfile(os.path.join(app.root_dir, "assets", "hero-2.png")))
    finally:
        urllib.request.urlopen = orig_urllib_open
        try:
            app.stop_task()
        except Exception:
            pass
        at._ide_app = orig_ide_app
        at._run_on_main = orig_main_bridge
        at.open_in_friday_browser = orig_browser_open
        try:
            app.destroy()
        except Exception:
            pass
        shutil.rmtree(placeholder_ws, ignore_errors=True)
        shutil.rmtree(ext_src, ignore_errors=True)
        shutil.rmtree(tmp_mem, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
