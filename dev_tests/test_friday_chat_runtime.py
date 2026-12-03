"""Chat replies reach the RUNNING Friday.

Regression for: the Chat panel answered "Friday's model runtime is not ready
yet" in a normally started Friday. Started as `python agent_overlay.py`
(RUN_FRIDAY.bat) the running module is "__main__", and the Chat reply path's
`import agent_overlay` loaded a second, never-started copy with no Qt
invoker. Also covers: AIWorker's own failure reason is shown (not replaced
by a vague line), and the Chat model picker's choice is the model that
answers.

Run: python dev_tests/test_friday_chat_runtime.py   (needs a display / Xvfb)
A tiny local OpenAI-compatible server stands in for the model provider; no
real network or API key is used.
"""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]

CHILD = textwrap.dedent(r'''
    import json, os, runpy, socket, sys, tempfile, threading
    sys.path.insert(0, ROOT)
    from http.server import BaseHTTPRequestHandler, HTTPServer

    SEEN = []
    IMAGES = []

    def tiny_png(w, h):
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QImage, QColor
        img = QImage(w, h, QImage.Format_RGB32); img.fill(QColor("#3b6fd8"))
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        return bytes(ba.data())

    class Mock(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def reply_json(self, obj):
            body = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
            if self.path.endswith("/images/generations"):
                import base64
                IMAGES.append({"prompt": req.get("prompt"), "size": req.get("size"),
                               "auth": self.headers.get("Authorization")})
                w, h = (int(x) for x in str(req.get("size") or "64x64").split("x"))
                data = base64.b64encode(tiny_png(w // 16, h // 16)).decode()
                return self.reply_json({"created": 1, "data": [{"b64_json": data}]})
            user = [m for m in req.get("messages", []) if m.get("role") == "user"][-1]
            content = user.get("content")
            images = [p for p in content if p.get("type") == "image_url"] if isinstance(content, list) else []
            text = content if isinstance(content, str) else " ".join(
                p.get("text", "") for p in content if p.get("type") == "text")
            system = " ".join(m.get("content", "") for m in req.get("messages", [])
                              if m.get("role") == "system")
            SEEN.append({"model": req.get("model"), "images": len(images),
                         "image_ok": all(p["image_url"]["url"].startswith("data:image/jpeg;base64,")
                                         for p in images),
                         "file_text": "QUARTERLY_MARKER" in text,
                         "note": "can't view this media" in text,
                         "earlier_excerpt": "EARLIER_NOTES_MARKER" in system})
            if SCENARIO == "stop":
                import time as _t
                _t.sleep(2.5)
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error": {"message": "upstream timeout"}}')
                return
            if images and (req.get("model") == "alpha" or REJECT_ALL):
                body = json.dumps({"error": {"message": "This model does not support image input."}}).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
                return
            text = "Hello from the %s model." % req.get("model")
            if SCENARIO == "image":
                guided = "[[generate_image:" in system and "never say you can't generate" in system
                SEEN[-1]["guided"] = guided
                text = ("Here's a cozier take.\n[[generate_image: a sleeping fox curled up by a "
                        "fireplace, warm watercolor | aspect=16:9]]" if guided else
                        "I can't generate images directly. But I can enable the image generation tool.")
            body = json.dumps({"id": "x", "object": "chat.completion", "model": req.get("model"),
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": text}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Mock)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    import settings_store
    data = settings_store._default_data()
    if WITH_MODELS:
        for ident, model in (("ma", "alpha"), ("mb", "beta")):
            e = settings_store._entry(ident, "Mock " + model, model, "generic_http", "sk-test",
                                      builtin=False, base_url="http://127.0.0.1:%d/v1" % port)
            e["status"] = "connected"
            data["Voice"].append(e)
    if SCENARIO == "image":
        e = settings_store._entry("img1", "Mock images", "gpt-image-1", "generic_http", "sk-img",
                                  builtin=False, base_url="http://127.0.0.1:%d/v1" % port)
        data["Image Generation"].append(e)
    settings_store.save(data)

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    real_exec = QApplication.exec
    out = {}

    def finish():
        sys.stdout.write("RESULT " + json.dumps(out) + "\n")
        sys.stdout.flush()
        os._exit(0)

    def fake_exec(self):
        import agent_overlay
        out["same_module"] = agent_overlay is sys.modules["__main__"]
        import friday_chat.live as live
        out["picker"] = [m["id"] for m in live.chat_models()]

        def ask_files():
            from friday_chat import attachments
            from PySide6.QtGui import QImage, QColor
            folder = tempfile.mkdtemp()
            img = QImage(320, 200, QImage.Format_RGB32); img.fill(QColor("orange"))
            img.save(os.path.join(folder, "chart.png"))
            with open(os.path.join(folder, "report.txt"), "w") as fh:
                fh.write("QUARTERLY_MARKER revenue grew 17 percent")
            with open(os.path.join(folder, "old.md"), "w") as fh:
                fh.write("EARLIER_NOTES_MARKER from last week")
            current = [attachments.read_attachment(os.path.join(folder, n))
                       for n in ("chart.png", "report.txt")]
            earlier = attachments.read_attachment(os.path.join(folder, "old.md"))
            history = [
                {"role": "user", "content": "here are my notes", "attachments": ["old.md"],
                 "files": [attachments.meta_of(earlier)], "payloads": [earlier]},
                {"role": "assistant", "content": "Got them."},
                {"role": "user", "content": "what does the chart show?",
                 "attachments": ["chart.png", "report.txt"],
                 "files": [attachments.meta_of(p) for p in current], "payloads": current},
            ]
            for pick in (PICKS):
                del SEEN[:]
                try:
                    out["reply_" + (pick or "auto")] = live.settings_reply_handler(
                        "what does the chart show?", history, pick)
                except Exception as exc:  # noqa: BLE001
                    out["error_" + (pick or "auto")] = "%s: %s" % (type(exc).__name__, exc)
                out["seen_" + (pick or "auto")] = list(SEEN)
            finish()

        def ask_image():
            # The real Chat backend inside the running Friday, end to end.
            import friday_chat
            from friday_image.storage import EncryptedImageStore
            backend = friday_chat.make_backend(live=True, seed_demo=False)
            out["can_generate"] = backend.canGenerateImages
            turns = ["generate an image of a red fox at dawn",
                     "something cozy for a winter evening, please"]
            statuses = []
            backend.waitingChanged.connect(lambda: statuses.append(backend.waitingText))

            def collect(sender):
                if sender != "assistant":
                    return
                msg = backend.current.messages[-1]
                out.setdefault("replies", []).append(
                    {"text": msg.content, "files": [dict(f) for f in msg.files],
                     "chat_calls": len(SEEN)})
                if len(out["replies"]) < len(turns):
                    QTimer.singleShot(50, lambda: backend.send(turns[len(out["replies"])]))
                else:
                    out["images"] = list(IMAGES)
                    out["seen"] = list(SEEN)
                    out["statuses"] = statuses
                    out["files_exist"] = [os.path.isfile(f["path"]) for r in out["replies"]
                                          for f in r["files"]]
                    projects, _active, _settings = EncryptedImageStore().load()
                    chat = [p for p in projects if p.title == "From Chat"]
                    out["panel_history"] = [j.request.get("prompt") for p in chat for j in p.jobs]
                    out["panel_engine"] = [j.request.get("engine_name") for p in chat for j in p.jobs]
                    finish()
            backend.messageAdded.connect(collect)
            out["_keep"] = id(backend)
            fake_exec.backend = backend
            backend.send(turns[0])

        def ask_stop():
            import time as _t
            cancel = threading.Event()
            threading.Timer(0.4, cancel.set).start()
            started = _t.monotonic()
            try:
                live.settings_reply_handler("tell me a long story", [], "", cancel_event=cancel)
                out["error"] = None
            except Exception as exc:  # noqa: BLE001
                out["error"] = "%s: %s" % (type(exc).__name__, exc)
            out["stopped_after"] = _t.monotonic() - started
            _t.sleep(4.0)       # the first model fails at 2.5s; beta must not be tried
            out["models_called"] = [s["model"] for s in SEEN]
            finish()

        def ask():
            if SCENARIO == "files":
                return ask_files()
            if SCENARIO == "stop":
                return ask_stop()
            for pick in ("", "mb"):
                try:
                    out["reply_" + (pick or "auto")] = live.settings_reply_handler(
                        "good morning friday", [], pick)
                except Exception as exc:  # noqa: BLE001
                    out["error_" + (pick or "auto")] = "%s: %s" % (type(exc).__name__, exc)
            finish()
        if SCENARIO == "image":
            QTimer.singleShot(0, ask_image)
        else:
            threading.Thread(target=ask, daemon=True).start()
        QTimer.singleShot(60000, finish)
        return real_exec()

    QApplication.exec = fake_exec
    os.chdir(ROOT)
    runpy.run_path(os.path.join(ROOT, "agent_overlay.py"), run_name="__main__")
''')


def run_friday(with_models, scenario="basic", reject_all=False, picks=("", "mb")):
    code = ("ROOT = %r\nWITH_MODELS = %r\nSCENARIO = %r\nREJECT_ALL = %r\nPICKS = %r\n"
            % (str(ROOT), with_models, scenario, reject_all, tuple(picks)) + CHILD)
    env = dict(os.environ, FRIDAY_MEMORY_PATH=tempfile.mkdtemp(prefix="friday-chat-rt-"))
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          timeout=120, env=env, cwd=str(ROOT))
    for line in proc.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[len("RESULT "):])
    raise AssertionError("Friday child produced no result.\nstdout:\n%s\nstderr:\n%s"
                         % (proc.stdout[-3000:], proc.stderr[-3000:]))


class RunningFridayTests(unittest.TestCase):
    def test_script_start_registers_the_running_module(self):
        src = (ROOT / "agent_overlay.py").read_text(encoding="utf-8")
        alias = 'sys.modules.setdefault("agent_overlay", sys.modules[__name__])'
        self.assertIn(alias, src)
        self.assertLess(src.index(alias), src.index("\nimport agent_tools"))

    def test_chat_replies_come_from_the_running_friday_and_the_picker_choice(self):
        out = run_friday(with_models=True)
        self.assertTrue(out["same_module"])
        self.assertEqual(out["picker"], ["ma", "mb"])
        self.assertNotIn("error_auto", out, out)
        self.assertIn("alpha", out["reply_auto"])      # Auto = Voice order
        self.assertIn("beta", out["reply_mb"])         # the picked model answers

    def test_without_models_the_real_reason_is_shown(self):
        out = run_friday(with_models=False)
        self.assertTrue(out["same_module"])
        self.assertIn("No runnable model is configured", out["error_auto"])
        self.assertNotIn("not ready", out["error_auto"])


class AttachmentRuntimeTests(unittest.TestCase):
    """A Chat turn with an image and a text file, through the real Friday."""

    def test_picked_vision_model_gets_the_image_and_the_file_text(self):
        out = run_friday(True, "files", picks=("mb",))
        self.assertNotIn("error_mb", out, out)
        self.assertIn("beta", out["reply_mb"])
        first = out["seen_mb"][0]
        self.assertEqual(first["model"], "beta")
        self.assertEqual(first["images"], 1)
        self.assertTrue(first["image_ok"])
        self.assertTrue(first["file_text"])          # report.txt's text is in the message
        self.assertTrue(first["earlier_excerpt"])    # the earlier file is in the context

    def test_a_text_only_model_refusing_the_image_falls_through_to_the_next(self):
        out = run_friday(True, "files", picks=("",))
        self.assertNotIn("error_auto", out, out)
        self.assertIn("beta", out["reply_auto"])
        models = [s["model"] for s in out["seen_auto"]]
        self.assertEqual(models[:2], ["alpha", "beta"])

    def test_when_no_model_takes_images_it_retries_with_text_and_says_so(self):
        out = run_friday(True, "files", reject_all=True, picks=("",))
        self.assertNotIn("error_auto", out, out)
        self.assertIn("alpha", out["reply_auto"])
        last = out["seen_auto"][-1]
        self.assertEqual(last["images"], 0)
        self.assertTrue(last["file_text"])
        self.assertTrue(last["note"])


class StopRuntimeTests(unittest.TestCase):
    def test_stop_returns_at_once_and_no_further_models_are_tried(self):
        out = run_friday(True, "stop")
        self.assertIn("Stopped", out["error"] or "")
        self.assertLess(out["stopped_after"], 1.5)
        self.assertEqual(out["models_called"], ["alpha"])


class ImageGenerationRuntimeTests(unittest.TestCase):
    """Chat asks for pictures; the Image Generation engine makes them."""

    def test_chat_image_requests_are_rendered_by_the_image_engine(self):
        out = run_friday(True, "image")
        self.assertTrue(out["can_generate"])
        replies = out["replies"]
        self.assertEqual(len(replies), 2, out)
        # 1) a direct request goes straight to the engine -- no chat model call
        direct = replies[0]
        self.assertEqual(direct["chat_calls"], 0, out)
        self.assertEqual(out["images"][0]["prompt"], "a red fox at dawn")
        self.assertEqual(out["images"][0]["size"], "1024x1024")
        self.assertEqual(out["images"][0]["auth"], "Bearer sk-img")
        self.assertIn("a red fox at dawn", direct["text"])
        self.assertNotIn("can't generate", direct["text"])
        # 2) a subtler ask: the model (told it can) emits the marker, which
        #    is rendered and stripped from the visible reply
        marked = replies[1]
        self.assertTrue(out["seen"][-1]["guided"], out["seen"])
        self.assertIn("Here's a cozier take.", marked["text"])
        self.assertNotIn("[[generate_image", marked["text"])
        self.assertEqual(out["images"][1]["size"], "1536x1024")      # aspect=16:9
        self.assertIn("sleeping fox", out["images"][1]["prompt"])
        for reply in replies:
            self.assertEqual(len(reply["files"]), 1)
            f = reply["files"][0]
            self.assertEqual(f["kind"], "image")
            self.assertEqual(f["origin"], "generated")
            self.assertEqual(f["engine"], "OpenAI Images")
            self.assertTrue(f["thumb"].startswith("data:image/"))
        self.assertEqual(out["files_exist"], [True, True])
        self.assertTrue(any("Generating your image" in s for s in out["statuses"]), out["statuses"])
        # both renders are also in the Image Generation panel's history
        self.assertEqual(len(out["panel_history"]), 2)
        self.assertIn("a red fox at dawn", out["panel_history"])
        self.assertEqual(set(out["panel_engine"]), {"OpenAI Images"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
