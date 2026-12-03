"""Chat asks for an image -> the Image Generation engine renders it -> the
picture appears inline in the Chat transcript.

Covers friday_chat/imagegen.py (request detection, the model's
[[generate_image: ...]] marker, ChatImageEngine on the Image panel's
resolver/output folder/history) and the ChatBackend + QML window path
(progress text, the shimmering placeholder, the inline GeneratedImage, the
honest no-provider reply). A fake provider backend stands in for the cloud.

Run: python dev_tests/test_friday_chat_imagegen.py   (needs a display / Xvfb)
"""
from pathlib import Path
import os
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-chat-img-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
QML_MESSAGES = []
qInstallMessageHandler(lambda mode, ctx, msg: QML_MESSAGES.append(msg))

import friday_chat  # noqa: E402
from friday_chat import imagegen as G  # noqa: E402
from friday_chat.backend import ChatBackend  # noqa: E402
from friday_chat.model import decode_state, encode_state  # noqa: E402
from friday_image.model import AppSettings, ImageProject  # noqa: E402
from friday_image.providers import MisconfiguredProviderBackend, NoProviderBackend  # noqa: E402
from friday_image.renderer import RenderedImage, RenderError  # noqa: E402

OUT = Path(tempfile.mkdtemp(prefix="chat-img-out-"))


def pump(ms=50, until=None, timeout=8000):
    deadline = time.monotonic() + timeout / 1000.0
    while True:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        if until is None or until() or time.monotonic() > deadline:
            return


class FakeProvider:
    """Behaves like a cloud adapter: progress, then a PNG on disk."""
    name = "Fake Cloud Images"
    badge = "cloud · fake-1"
    provider_kind = "cloud"

    def __init__(self, delay=0.0, gate=None):
        self.requests = []
        self.dirs = []
        self.delay = delay
        self.gate = gate

    def render(self, request, output_dir, progress_callback=None, cancel_event=None):
        self.requests.append(request)
        self.dirs.append(Path(output_dir))
        total = 4
        for i in range(1, total + 1):
            if self.gate is not None and i == 2:
                self.gate.wait(5)
            if progress_callback:
                progress_callback(i, total)
            time.sleep(self.delay)
        w, h = {"16:9": (320, 180), "9:16": (180, 320)}.get(request.aspect, (256, 256))
        img = QImage(w, h, QImage.Format_RGB32)
        img.fill(QColor("#c4693b"))
        path = Path(output_dir) / f"render-{len(self.requests)}.png"
        img.save(str(path))
        return RenderedImage(output_path=str(path), thumbnail_path=str(path),
                             detail_steps=total, elapsed_seconds=1.25,
                             size_bytes=path.stat().st_size, format="png")


class MemoryImageStore:
    """Stands in for friday_image.storage.EncryptedImageStore."""

    def __init__(self, engine="auto"):
        self.projects = [ImageProject(title="Poster ideas")]
        self.settings = AppSettings(output_dir=str(OUT), engine=engine)
        self.saves = 0

    def default_output_dir(self):
        return str(OUT)

    def load(self):
        return list(self.projects), self.projects[0].id, self.settings

    def save(self, projects, active_id, settings):
        self.projects = list(projects)
        self.saves += 1


def engine_with(provider, store=None, seen=None):
    def resolver(entry_id):
        if seen is not None:
            seen.append(entry_id)
        return provider
    return G.ChatImageEngine(resolver=resolver, store=store or MemoryImageStore())


def never_called(text, history):
    raise AssertionError("the chat model must not be called for a direct image request")


# ---------------------------------------------------------------------------
class DetectionTests(unittest.TestCase):
    def test_direct_requests_are_recognised_with_a_clean_prompt(self):
        cases = {
            "generate an image of a cat in space": ("a cat in space", "1:1"),
            "Can you draw a dragon flying over Lagos?": ("a dragon flying over Lagos", "1:1"),
            "make me a picture of a sunset over the ocean please": ("a sunset over the ocean", "1:1"),
            "Could you create a logo for my bakery called Ada's": ("a logo for my bakery called Ada's", "1:1"),
            "generate a desktop wallpaper of a neon city": ("a desktop wallpaper of a neon city", "16:9"),
            "create a phone wallpaper with mountains": ("a phone wallpaper with mountains", "9:16"),
            "I'd like a picture of a corgi in a spacesuit": ("a corgi in a spacesuit", "1:1"),
            "an image of a mountain at dawn, 16:9": ("a mountain at dawn, 16:9", "16:9"),
            "Hey Friday, paint me a portrait of a queen": ("a portrait of a queen", "1:1"),
        }
        for text, (prompt, aspect) in cases.items():
            intent = G.detect_image_request(text)
            self.assertIsNotNone(intent, text)
            self.assertEqual((intent.prompt, intent.aspect), (prompt, aspect), text)

    def test_questions_code_and_edits_are_left_to_the_model(self):
        for text in ("how do I generate an image in python", "describe this image",
                     "make this image smaller", "make the picture brighter",
                     "create an svg of a cat", "draw a chart of sales", "generate an image",
                     "show me pictures from my trip", "write a poem about a cat",
                     "can you explain how image generation works", "draw the curtains",
                     "What's in the attached picture?", "make me a sandwich"):
            self.assertIsNone(G.detect_image_request(text), text)

    def test_the_models_marker_is_parsed_and_hidden(self):
        visible, intent = G.extract_image_marker(
            "A bluer version coming up.\n[[generate_image: a blue fox in snow | aspect=16:9]]")
        self.assertEqual(visible, "A bluer version coming up.")
        self.assertEqual((intent.prompt, intent.aspect), ("a blue fox in snow", "16:9"))
        visible, intent = G.extract_image_marker("[[image: a red kite]]")
        self.assertEqual((visible, intent.prompt, intent.aspect), ("", "a red kite", "1:1"))
        self.assertEqual(G.extract_image_marker("plain reply"), ("plain reply", None))


class EngineTests(unittest.TestCase):
    def test_uses_the_panel_engine_choice_folder_and_records_history(self):
        provider, store, seen = FakeProvider(), MemoryImageStore(engine="entry-7"), []
        image = engine_with(provider, store, seen).generate("a lighthouse at night", "16:9")
        self.assertEqual(seen, ["entry-7"])                       # the panel's ENGINE pick
        self.assertEqual(provider.dirs, [OUT])                    # the panel's output folder
        self.assertEqual(provider.requests[0].aspect, "16:9")
        self.assertEqual(provider.requests[0].prompt, "a lighthouse at night")
        self.assertTrue(Path(image.path).is_file())
        self.assertEqual(image.engine, "Fake Cloud Images")
        chat = [p for p in store.projects if p.title == G.CHAT_PROJECT_TITLE]
        self.assertEqual(len(chat), 1)
        job = chat[0].jobs[0]
        self.assertEqual((job.status, job.output_path), ("succeeded", image.path))
        self.assertEqual(job.request["source"], "chat")
        self.assertEqual(job.request["engine_name"], "Fake Cloud Images")
        self.assertEqual(store.projects[0].title, "Poster ideas")   # existing work untouched

    def test_auto_choice_resolves_automatically(self):
        seen = []
        engine_with(FakeProvider(), MemoryImageStore(engine="auto"), seen).generate("a tree")
        self.assertEqual(seen, [None])

    def test_no_provider_raises_the_honest_setup_guidance(self):
        with self.assertRaises(G.ImageGenerationError) as ctx:
            engine_with(NoProviderBackend()).generate("a tree")
        self.assertIn("Settings -> Image Generation", str(ctx.exception))
        with self.assertRaises(G.ImageGenerationError) as ctx:
            engine_with(MisconfiguredProviderBackend("My key", "the base URL is empty")).generate("x y")
        self.assertIn("the base URL is empty", str(ctx.exception))

    def test_real_resolver_without_keys_is_the_no_provider_backend(self):
        import image_backend_resolver
        backend = image_backend_resolver.resolve_image_backend(settings_data={"Image Generation": []})
        self.assertIsInstance(backend, NoProviderBackend)


class BackendTests(unittest.TestCase):
    def test_direct_request_skips_the_model_and_attaches_the_image(self):
        provider = FakeProvider()
        b = ChatBackend(reply_handler=never_called, seed_demo=False,
                        image_engine=engine_with(provider))
        made = []
        b.imageGenerated.connect(made.append)
        self.assertTrue(b.canGenerateImages)
        b.send("generate an image of a fox reading a book")
        pump(until=lambda: not b.pending)
        reply = b.current.messages[-1]
        self.assertEqual(reply.role, "assistant")
        self.assertIn("a fox reading a book", reply.content)
        self.assertIn("Image Generation engine", reply.content)
        self.assertNotIn("can't", reply.content)
        self.assertEqual(len(reply.files), 1)
        f = reply.files[0]
        self.assertEqual((f["kind"], f["origin"], f["engine"]), ("image", "generated", "Fake Cloud Images"))
        self.assertEqual(f["prompt"], "a fox reading a book")
        self.assertTrue(f["thumb"].startswith("data:image/"))
        self.assertEqual(made, [f["path"]])
        # the model sees the generated picture's details on the next turn
        self.assertIsNotNone(b._payload(f["id"]))
        # survives a save/load round trip (the decoder keeps the new keys)
        convs, _active = decode_state(encode_state(b.conversations, b.activeId))
        self.assertEqual(convs[0].messages[-1].files[0]["origin"], "generated")
        b.shutdown()

    def test_marker_in_a_model_reply_is_rendered(self):
        provider = FakeProvider()

        def model(text, history):
            return "Here's the night version.\n[[generate_image: the same fox, at night | aspect=9:16]]"

        b = ChatBackend(reply_handler=model, seed_demo=False, image_engine=engine_with(provider))
        b.send("now make it at night")
        pump(until=lambda: not b.pending)
        reply = b.current.messages[-1]
        self.assertTrue(reply.content.startswith("Here's the night version."))
        self.assertNotIn("[[", reply.content)
        self.assertEqual(provider.requests[0].aspect, "9:16")
        self.assertEqual(len(reply.files), 1)
        b.shutdown()

    def test_progress_is_shown_while_rendering(self):
        gate = threading.Event()
        b = ChatBackend(reply_handler=never_called, seed_demo=False,
                        image_engine=engine_with(FakeProvider(gate=gate)))
        b.send("draw a paper boat on a pond")
        pump(until=lambda: "25%" in b.waitingText)
        self.assertEqual(b.waitingKind, "image")
        self.assertIn("Generating your image with Fake Cloud Images", b.waitingText)
        gate.set()
        pump(until=lambda: not b.pending)
        self.assertEqual(b.waitingKind, "reply")
        self.assertEqual(b.waitingText, "Waiting for a reply\u2026")
        b.shutdown()

    def test_without_a_provider_the_reply_says_how_to_set_one_up(self):
        b = ChatBackend(reply_handler=never_called, seed_demo=False,
                        image_engine=engine_with(NoProviderBackend()))
        b.send("generate an image of a castle")
        pump(until=lambda: not b.pending)
        reply = b.current.messages[-1]
        self.assertIn("Image Generation engine", reply.content)
        self.assertIn("Settings", reply.content)
        self.assertEqual(reply.files, [])
        self.assertNotIn("enable the image generation tool", reply.content)
        b.shutdown()

    def test_without_an_engine_chat_behaves_as_before(self):
        seen = []
        b = ChatBackend(reply_handler=lambda t, h: seen.append(t) or "ok", seed_demo=False)
        self.assertFalse(b.canGenerateImages)
        b.send("generate an image of a castle")
        pump(until=lambda: not b.pending)
        self.assertEqual(seen, ["generate an image of a castle"])
        b.shutdown()

    def test_live_backend_wires_the_image_engine(self):
        import inspect
        src = inspect.getsource(friday_chat.make_backend)
        self.assertIn("image_engine=ChatImageEngine()", src)

    def test_chat_guidance_tells_the_model_it_can_generate_images(self):
        src = (ROOT / "agent_overlay.py").read_text(encoding="utf-8")
        self.assertIn("This Chat panel CAN generate images", src)
        self.assertIn("[[generate_image:", src)
        self.assertIn("never offer to enable, open or switch", src)


class ProviderSizeTests(unittest.TestCase):
    """OpenAI-compatible gateways whose model rejects the asked size
    (live report: "Recraft V4.1 Flash V2 doesn't support 1024x1536 image size")."""

    def make(self, decide, model="recraft-v4.1-flash-v2", endpoint="http://gw.test/v1"):
        import io as _io
        import json as _json
        import urllib.error
        from friday_image import providers as P
        P._OPENAI_SIZE_MEMORY.clear()
        calls = []
        png = _io.BytesIO()
        img = QImage(64, 64, QImage.Format_RGB32)
        img.fill(QColor("#4a7"))
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
        import base64
        b64 = base64.b64encode(bytes(ba.data())).decode()

        class Resp:
            def __init__(self, body): self.body = body
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return self.body

        def urlopen(req, timeout=None):
            body = _json.loads(req.data.decode())
            calls.append(body)
            status, message = decide(body)
            if status != 200:
                raise urllib.error.HTTPError(req.full_url, status, "err", {},
                                             _io.BytesIO(_json.dumps({"error": {"message": message}}).encode()))
            return Resp(_json.dumps({"data": [{"b64_json": b64}]}).encode())

        backend = P.OpenAIImageBackend(api_key="k", base_url=endpoint, model=model, urlopen=urlopen)
        return backend, calls

    def render(self, backend, aspect="9:16"):
        from friday_image.model import ImageRequest
        return backend.render(ImageRequest(prompt="a calculator app design", aspect=aspect), OUT)

    def test_recraft_style_rejection_falls_back_to_a_size_the_model_takes(self):
        def decide(body):
            if body.get("size") == "1024x1024":
                return 200, ""
            return 400, f"Recraft V4.1 Flash V2 doesn't support {body.get('size')} image size"
        backend, calls = self.make(decide)
        result = self.render(backend)
        self.assertEqual([c.get("size") for c in calls],
                         ["1024x1536", "1024x1820", "1024x1792", "1024x1024"])
        self.assertTrue(Path(result.output_path).is_file())
        self.assertIn("1024×1024", result.note)
        self.assertNotIn("_tried", calls[-1])
        # remembered: the next request goes straight to the working size
        calls.clear()
        again = self.render(backend)
        self.assertEqual([c.get("size") for c in calls], ["1024x1024"])
        self.assertEqual(again.note, "")

    def test_sizes_listed_in_the_error_are_tried_closest_shape_first(self):
        def decide(body):
            if body.get("size") == "1024x1820":
                return 200, ""
            return 400, "Invalid size. Supported sizes: 1024x1024, 1820x1024, 1024x1820"
        backend, calls = self.make(decide, endpoint="http://gw2.test/v1")
        self.render(backend)
        self.assertEqual([c.get("size") for c in calls], ["1024x1536", "1024x1820"])

    def test_a_model_that_only_takes_its_default_size(self):
        def decide(body):
            return (200, "") if "size" not in body else (400, "size is not supported for this model")
        backend, calls = self.make(decide, endpoint="http://gw3.test/v1")
        result = self.render(backend, aspect="16:9")
        self.assertNotIn("size", calls[-1])
        self.assertLessEqual(len(calls), 6)
        self.assertIn("default size", result.note)

    def test_other_errors_are_not_retried(self):
        for status, message in ((400, "Your prompt was flagged by the content filter"),
                                (401, "invalid api key")):
            backend, calls = self.make(lambda body, s=status, m=message: (s, m),
                                       endpoint=f"http://gw-{status}.test/v1")
            with self.assertRaises(RenderError) as ctx:
                self.render(backend)
            self.assertEqual(len(calls), 1)
            self.assertIn(message, str(ctx.exception))

    def test_chat_caption_mentions_the_size_fallback_and_keeps_long_prompts_short(self):
        image = G.GeneratedImage(path="x.png", prompt="word " * 80, aspect="9:16",
                                 engine="OpenAI Images", elapsed_seconds=2.0, size_bytes=10,
                                 note="recraft doesn't offer 1024×1536, so Friday used 1024×1024.")
        text = G.caption(image)
        self.assertIn("Friday used 1024×1024", text)
        self.assertLess(len(text), 400)
        self.assertLess(len(G.failure_text("boom", "word " * 80)), 260)


# ---------------------------------------------------------------------------
class WindowTests(unittest.TestCase):
    def setUp(self):
        QML_MESSAGES.clear()
        self.gate = threading.Event()
        self.provider = FakeProvider(gate=self.gate)
        self.backend = ChatBackend(reply_handler=never_called, seed_demo=False,
                                   image_engine=engine_with(self.provider))
        self.engine, _b, self.win = friday_chat.create_window(backend=self.backend)
        self.win.resize(1100, 820)
        self.win.show()
        pump(400)

    def tearDown(self):
        self.gate.set()
        self.win.close()
        self.backend.shutdown()
        pump(100)
        self.assertEqual([m for m in QML_MESSAGES if "qml" in m.lower()], [])

    def find_all(self, name):
        found, stack = [], [self.win.contentItem()]
        while stack:
            item = stack.pop()
            if item.objectName() == name:
                found.append(item)
            stack.extend(item.childItems())
        return found

    def find(self, name):
        items = self.find_all(name)
        return items[0] if items else None

    def test_placeholder_while_rendering_then_the_picture_inline(self):
        self.backend.send("generate an image of a fox reading a book in a forest")
        pump(until=lambda: "25%" in self.backend.waitingText)
        pump(400)
        placeholder = self.find("imagePlaceholder")
        self.assertIsNotNone(placeholder)
        self.assertTrue(placeholder.isVisible())
        self.assertIn("Generating your image", self.find("waitingText").property("text"))
        self.win.grabWindow().save(str(OUT / "chat_image_generating.png"))
        self.gate.set()
        pump(until=lambda: not self.backend.pending)
        pump(900)
        pictures = self.find_all("generatedImage")
        self.assertEqual(len(pictures), 1)
        picture = pictures[0]
        self.assertTrue(picture.isVisible())
        self.assertTrue(picture.property("loaded"))
        self.assertFalse(picture.property("fileMissing"))
        self.assertTrue(picture.property("url").startswith("file:"))
        self.assertEqual(picture.property("engine"), "Fake Cloud Images")
        self.assertGreater(picture.width(), 300)                     # big, not a 64px chip
        self.assertTrue(self.find("replyFiles").isVisible())
        self.win.grabWindow().save(str(OUT / "chat_image_ready.png"))

    def test_a_moved_file_falls_back_to_the_saved_preview(self):
        self.gate.set()
        self.backend.send("draw a lantern on a windowsill")
        pump(until=lambda: not self.backend.pending)
        path = self.backend.current.messages[-1].files[0]["path"]
        original = self.backend.activeId
        pump(300)
        os.remove(path)
        self.backend.newConversation("")
        pump(200)
        self.backend.switchConversation(original, "")
        pump(900)
        pictures = self.find_all("generatedImage")
        self.assertEqual(len(pictures), 1)
        self.assertTrue(pictures[0].property("fileMissing"))
        self.assertTrue(pictures[0].property("loaded"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
