"""Chat attachments: every kind of file can be attached and its contents
reach the model.

Covers friday_chat/attachments.py (reading images, PDF, Word, Excel,
PowerPoint, OpenDocument, EPUB, RTF, text/code in any encoding, audio,
video, archives and unknown binaries), chat_media.py (the multimodal request
shapes for OpenAI-style, Mistral, Anthropic and Gemini), the prompt built for
a turn (friday_chat.live), encrypted storage of file contents, and the QML
window (attachment tiles, paste, the files shown in a sent message).

Run: python dev_tests/test_friday_chat_attachments.py   (needs a display / Xvfb)
Every fixture is generated here; no network, model or optional library is
needed (video frames are tested only when ffmpeg is available).
"""
from pathlib import Path
import base64
import gzip
import json
import math
import os
import struct
import sys
import tarfile
import tempfile
import unittest
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-chat-files-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QMimeData, QRect, Qt, QTimer, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QImage, QPainter,  # noqa: E402
                           QPageSize, QPdfWriter)
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
QML_MESSAGES = []
qInstallMessageHandler(lambda _m, _c, msg: None if msg.startswith("This plugin does not support")
                       else QML_MESSAGES.append(msg))

import chat_media  # noqa: E402
import provider_autodetect  # noqa: E402
import friday_chat  # noqa: E402
import friday_chat.live as live  # noqa: E402
from friday_chat import attachments as A  # noqa: E402
from friday_chat.backend import ChatBackend  # noqa: E402
from friday_chat.model import Message, decode_state, encode_state, Conversation  # noqa: E402
from friday_chat.storage import EncryptedChatStore  # noqa: E402

FIX = Path(tempfile.mkdtemp(prefix="chat-fixtures-"))


def pump(ms=50, until=None, timeout=8000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
def fx(name):
    return FIX / name


def make_image(name="photo.png", text="HELLO 42", size=(640, 400)):
    img = QImage(size[0], size[1], QImage.Format_ARGB32)
    img.fill(QColor("#2a6"))
    p = QPainter(img)
    p.setPen(QColor("white"))
    f = QFont()
    f.setPixelSize(48)
    p.setFont(f)
    p.drawText(QRect(0, 0, size[0], size[1]), Qt.AlignCenter, text)
    p.end()
    img.save(str(fx(name)))
    return fx(name)


def make_pdf():
    w = QPdfWriter(str(fx("report.pdf")))
    w.setPageSize(QPageSize(QPageSize.A4))
    p = QPainter(w)
    f = QFont()
    f.setPointSize(14)
    p.setFont(f)
    p.drawText(200, 400, "Quarterly revenue grew 17 percent.")
    w.newPage()
    p.drawText(200, 400, "Page two lists the risks.")
    p.end()
    # a "scanned" PDF: one page that is only a picture
    w = QPdfWriter(str(fx("scanned.pdf")))
    p = QPainter(w)
    p.drawImage(QRect(0, 0, 8000, 5000), QImage(str(make_image("page.png"))))
    p.end()


def make_zip(name, members):
    with zipfile.ZipFile(fx(name), "w") as z:
        for member, data in members.items():
            z.writestr(member, data)
    return fx(name)


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_office():
    make_zip("plan.docx", {
        "[Content_Types].xml": "<Types/>",
        "word/document.xml": (
            f'<w:document {W}><w:body>'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Project Plan</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Launch is on</w:t></w:r><w:r><w:t xml:space="preserve"> March 3.</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Task</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Owner</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>Design</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Ada</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '</w:body></w:document>'),
        "word/media/image1.png": fx("photo.png").read_bytes(),
    })
    S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    make_zip("sales.xlsx", {
        "xl/workbook.xml": f'<workbook {S} {R}><sheets><sheet name="Sales" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>',
        "xl/sharedStrings.xml": f'<sst {S}><si><t>Region</t></si><si><t>North</t></si></sst>',
        "xl/worksheets/sheet1.xml": (
            f'<worksheet {S}><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="inlineStr"><is><t>Q1</t></is></c></row>'
            '<row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2"><v>120</v></c><c r="D2" t="b"><v>1</v></c></row>'
            '</sheetData></worksheet>'),
    })
    D = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    make_zip("deck.pptx", {
        "ppt/presentation.xml": "<p/>",
        "ppt/slides/slide2.xml": f'<sld {D}><a:p><a:r><a:t>Second slide</a:t></a:r></a:p></sld>',
        "ppt/slides/slide1.xml": f'<sld {D}><a:p><a:r><a:t>Roadmap 2027</a:t></a:r></a:p></sld>',
        "ppt/slides/_rels/slide1.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                            '<Relationship Id="r1" Type="http://x/notesSlide" Target="../notesSlides/notesSlide1.xml"/></Relationships>',
        "ppt/notesSlides/notesSlide1.xml": f'<notes {D}><a:p><a:r><a:t>Mention the deadline</a:t></a:r></a:p></notes>',
    })
    T = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
         'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
         'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"')
    make_zip("notes.odt", {
        "mimetype": "application/vnd.oasis.opendocument.text",
        "content.xml": f'<office:document-content {T}><office:body><office:text>'
                       '<text:h text:outline-level="1">ODT Title</text:h>'
                       '<text:p>Open<text:s/>document body.</text:p>'
                       '</office:text></office:body></office:document-content>',
    })
    make_zip("budget.ods", {
        "mimetype": "application/vnd.oasis.opendocument.spreadsheet",
        "content.xml": f'<office:document-content {T}><office:body><office:spreadsheet>'
                       '<table:table table:name="Budget"><table:table-row>'
                       '<table:table-cell><text:p>Rent</text:p></table:table-cell>'
                       '<table:table-cell><text:p>900</text:p></table:table-cell>'
                       '<table:table-cell table:number-columns-repeated="1000"/>'
                       '</table:table-row></table:table>'
                       '</office:spreadsheet></office:body></office:document-content>',
    })
    make_zip("book.epub", {
        "mimetype": "application/epub+zip",
        "META-INF/container.xml": '<container><rootfiles><rootfile full-path="OEBPS/c.opf"/></rootfiles></container>',
        "OEBPS/c.opf": '<package><manifest><item id="c2" href="two.xhtml"/><item id="c1" href="one.xhtml"/></manifest>'
                       '<spine><itemref idref="c1"/><itemref idref="c2"/></spine></package>',
        "OEBPS/one.xhtml": "<html><body><h1>Chapter One</h1><p>It was a calm day.</p></body></html>",
        "OEBPS/two.xhtml": "<html><body><p>The end.</p></body></html>",
    })


def make_text_family():
    fx("notes.txt").write_text("Plain notes. Caf\u00e9 \u4e16\u754c\n", encoding="utf-8")
    fx("utf16.txt").write_bytes("UTF16 text works".encode("utf-16"))
    fx("cp1252.txt").write_bytes("price \x80 5".encode("latin-1"))
    fx("data.csv").write_text("a,b\n1,2\n")
    fx("app.py").write_text("def main():\n    return 42\n")
    fx("page.html").write_text("<h1>Title</h1><p>Hello</p>")
    fx("doc.rtf").write_text(r"{\rtf1\ansi{\fonttbl\f0 Arial;}\f0 Hello \b bold\b0  world\par Caf\'e9}")
    fx("README").write_text("No extension, still text.")
    fx("nb.ipynb").write_text(json.dumps({"cells": [{"cell_type": "code", "source": ["print(1)"],
                                                     "outputs": [{"text": ["1\n"]}]}]}))
    fx("empty.txt").write_text("")


def make_media():
    with wave.open(str(fx("tone.wav")), "w") as wv:
        wv.setnchannels(1)
        wv.setsampwidth(2)
        wv.setframerate(16000)
        wv.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i / 10)))
                                for i in range(32000)))


def make_archives():
    with zipfile.ZipFile(fx("bundle.zip"), "w") as z:
        z.write(fx("notes.txt"), "notes.txt")
        z.write(fx("photo.png"), "img/photo.png")
        z.writestr("src/main.c", "int main(){return 7;}")
    with tarfile.open(fx("bundle.tar.gz"), "w:gz") as t:
        t.add(fx("app.py"), "app.py")
    fx("log.txt.gz").write_bytes(gzip.compress(b"compressed log line\n" * 3))
    fx("blob.bin").write_bytes(os.urandom(300) + b"SECRET_MARKER_STRING here" + os.urandom(200))
    fx("legacy.doc").write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 64
                                 + "Legacy Word text".encode("utf-16-le") + b"\x00" * 32)


def setUpModule():
    make_image()
    make_image("photo.jpg")
    make_image("photo.bmp")
    fx("logo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
                              '<rect width="200" height="100" fill="red"/></svg>')
    make_pdf()
    make_office()
    make_text_family()
    make_media()
    make_archives()


def read(name):
    return A.read_attachment(fx(name))


# ---------------------------------------------------------------------------
class ReaderTests(unittest.TestCase):
    def assert_text(self, name, *needles, kind=None):
        p = read(name)
        for needle in needles:
            self.assertIn(needle, p["text"], f"{name}: {needle!r} missing from {p['text'][:300]!r}")
        if kind:
            self.assertEqual(p["kind"], kind, name)
        return p

    def test_images_become_real_images_with_a_thumbnail(self):
        for name in ("photo.png", "photo.jpg", "photo.bmp", "logo.svg"):
            p = read(name)
            self.assertEqual(p["kind"], "image", name)
            self.assertEqual(len(p["images"]), 1, name)
            self.assertEqual(p["images"][0]["mime"], "image/jpeg")
            raw = base64.b64decode(p["images"][0]["data"])
            self.assertTrue(raw.startswith(b"\xff\xd8"), name)
            self.assertTrue(p["thumb"].startswith("data:image/jpeg;base64,"), name)
        self.assertIn("640\u00d7400", read("photo.png")["summary"])

    def test_big_images_are_shrunk_for_the_model(self):
        path = make_image("huge.png", size=(4000, 3000))
        p = A.read_attachment(path)
        img = QImage.fromData(base64.b64decode(p["images"][0]["data"]))
        self.assertLessEqual(max(img.width(), img.height()), A.MAX_IMAGE_EDGE)
        self.assertIn("4000\u00d73000", p["summary"])

    def test_pdf_text_per_page_and_scanned_pages_as_images(self):
        p = self.assert_text("report.pdf", "Quarterly revenue grew 17 percent",
                             "--- Page 2 ---", "risks", kind="pdf")
        self.assertIn("2 pages", p["summary"])
        self.assertEqual(p["images"], [])
        self.assertTrue(p["thumb"])
        scanned = read("scanned.pdf")
        self.assertEqual(len(scanned["images"]), 1)
        self.assertTrue(any("scanned" in n for n in scanned["notes"]))
        self.assertEqual(scanned["native"][0]["mime"], "application/pdf")

    def test_office_documents(self):
        p = self.assert_text("plan.docx", "# Project Plan", "Launch is on March 3.",
                             "| Task | Owner |", "| Design | Ada |", kind="document")
        self.assertEqual(len(p["images"]), 1)                  # the embedded picture
        self.assert_text("sales.xlsx", "Sheet: Sales", "Region,Q1", "North,120,,TRUE",
                         kind="spreadsheet")
        p = self.assert_text("deck.pptx", "## Slide 1\nRoadmap 2027", "Speaker notes: Mention the deadline",
                             "## Slide 2\nSecond slide", kind="presentation")
        self.assertLess(p["text"].index("Roadmap"), p["text"].index("Second slide"))
        self.assert_text("notes.odt", "# ODT Title", "Open document body.", kind="document")
        p = self.assert_text("budget.ods", "Rent,900", kind="spreadsheet")
        self.assertLess(len(p["text"]), 200)                  # repeated empty cells collapsed
        p = self.assert_text("book.epub", "Chapter One", "calm day", "The end.")
        self.assertLess(p["text"].index("Chapter One"), p["text"].index("The end."))

    def test_text_and_code_in_any_encoding(self):
        self.assert_text("notes.txt", "Caf\u00e9 \u4e16\u754c", kind="text")
        self.assert_text("utf16.txt", "UTF16 text works")
        self.assert_text("cp1252.txt", "price \u20ac 5")
        self.assert_text("data.csv", "a,b\n1,2", kind="spreadsheet")
        self.assert_text("app.py", "return 42", kind="code")
        self.assert_text("page.html", "<h1>Title</h1>", kind="code")
        self.assert_text("doc.rtf", "Hello bold world", "Caf\u00e9", kind="document")
        self.assert_text("README", "No extension, still text.")
        self.assert_text("nb.ipynb", "print(1)", "# output:")
        self.assertTrue(any("empty" in n for n in read("empty.txt")["notes"]))

    def test_audio_is_attached_for_listening_models_and_explains_transcripts(self):
        p = read("tone.wav")
        self.assertEqual(p["kind"], "audio")
        self.assertIn("0:02", p["summary"])
        self.assertEqual(p["native"][0]["mime"], "audio/wav")
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            self.assertTrue(any("faster-whisper" in n for n in p["notes"]))

    @unittest.skipUnless(A.ffmpeg_exe(), "ffmpeg not available")
    def test_video_frames_are_sampled(self):
        import subprocess
        out = fx("clip.mp4")
        subprocess.run([A.ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc=duration=12:size=320x240:rate=10", "-pix_fmt", "yuv420p",
                        str(out)], check=True)
        p = A.read_attachment(out)
        self.assertEqual(p["kind"], "video")
        self.assertGreaterEqual(len(p["images"]), 2)
        self.assertIn("0:12", p["summary"])
        self.assertTrue(p["thumb"])
        self.assertEqual(p["native"][0]["mime"], "video/mp4")

    def test_archives_list_and_read_their_contents(self):
        p = self.assert_text("bundle.zip", "src/main.c", "return 7", "Caf\u00e9", kind="archive")
        self.assertEqual(len(p["images"]), 1)
        self.assert_text("bundle.tar.gz", "app.py", "return 42", kind="archive")
        self.assert_text("log.txt.gz", "compressed log line")

    def test_unknown_binaries_give_their_readable_strings(self):
        p = self.assert_text("blob.bin", "SECRET_MARKER_STRING", kind="binary")
        self.assertTrue(p["notes"])
        p = self.assert_text("legacy.doc", "Legacy Word text", kind="binary")
        self.assertIn("Word 97-2003", p["summary"])

    def test_unopenable_paths_raise_a_clear_error(self):
        with self.assertRaises(A.AttachmentError):
            A.read_attachment(FIX / "missing.pdf")
        with self.assertRaises(A.AttachmentError):
            A.read_attachment(FIX)


# ---------------------------------------------------------------------------
class PromptTests(unittest.TestCase):
    def test_compose_puts_file_text_in_and_images_alongside(self):
        payloads = [read("report.pdf"), read("photo.png"), read("data.csv")]
        mp = A.compose_prompt("Summarise these", payloads)
        self.assertIsInstance(mp, chat_media.MediaPrompt)
        self.assertTrue(str(mp).startswith("Summarise these"))
        self.assertEqual(mp.recall_text, "Summarise these")
        for needle in ("=== File 1: report.pdf", "Quarterly revenue", "=== File 2: photo.png",
                       "(Attached as image #1 of this message.)", "a,b\n1,2", "=== End of data.csv ==="):
            self.assertIn(needle, mp)
        self.assertEqual([m["mime"] for m in mp.media], ["image/jpeg"])

    def test_file_only_message_gets_a_default_request(self):
        mp = A.compose_prompt("", [read("notes.txt")])
        self.assertTrue(str(mp).startswith("Please look at the attached file."))

    def test_budget_is_shared_fairly_and_cuts_are_announced(self):
        big = dict(read("notes.txt"), name="big.txt", text="x" * 50_000)
        small = dict(read("notes.txt"), name="small.txt", text="SMALL_FILE_TEXT")
        mp = A.compose_prompt("go", [big, small], char_budget=10_000)
        self.assertIn("SMALL_FILE_TEXT", mp)
        self.assertIn("the rest of big.txt was cut", mp)
        self.assertLess(len(mp), 12_000)

    def test_image_cap(self):
        many = [read("photo.png") for _ in range(5)]
        mp = A.compose_prompt("go", many, max_images=3)
        self.assertEqual(len(chat_media.images_of(mp)), 3)
        self.assertIn("2 more image(s) were left out", mp)

    def test_live_prompt_uses_the_current_files_and_earlier_excerpts(self):
        cur, old = read("photo.png"), read("notes.txt")
        history = [
            {"role": "user", "content": "notes", "attachments": ["notes.txt"],
             "files": [A.meta_of(old)], "payloads": [old]},
            {"role": "assistant", "content": "ok"},
            {"role": "user", "content": "and this?", "attachments": ["photo.png"],
             "files": [A.meta_of(cur)], "payloads": [cur]},
        ]
        turn = live.build_prompt("and this?", history)
        self.assertEqual(len(chat_media.images_of(turn)), 1)
        context = live._history_context(history, "and this?")
        self.assertIn("Plain notes. Caf\u00e9", context)
        self.assertNotIn("names only", context)
        # a follow-up without files still sees the earlier image
        history.append({"role": "assistant", "content": "a green card"})
        history.append({"role": "user", "content": "what colour?"})
        follow = live.build_prompt("what colour?", history)
        self.assertEqual(len(chat_media.images_of(follow)), 1)
        self.assertIn("attached again", follow)

    def test_ide_handoff_carries_file_excerpts(self):
        p = read("app.py")
        brief = live.build_ide_handoff("t", [{"role": "user", "content": "fix this",
                                              "attachments": ["app.py"], "payloads": [p]}])
        self.assertIn("return 42", brief)


# ---------------------------------------------------------------------------
class ProviderShapeTests(unittest.TestCase):
    def setUp(self):
        self.mp = chat_media.MediaPrompt("look", [
            {"name": "a.png", "mime": "image/jpeg", "data": "QUJD"},
            {"name": "s.pdf", "mime": "application/pdf", "data": "UERG"},
            {"name": "t.wav", "mime": "audio/wav", "data": "V0FW"}], "look")

    def test_plain_prompts_are_unchanged_everywhere(self):
        self.assertEqual(chat_media.openai_user_content("hi"), "hi")
        self.assertEqual(chat_media.mistral_user_content("hi"), "hi")
        self.assertEqual(chat_media.gemini_contents("hi"), "hi")
        body = provider_autodetect.chat_payload("openai", "m", "sys", "hi")
        self.assertEqual(body["messages"][-1]["content"], "hi")

    def test_openai_and_mistral_get_image_parts_only(self):
        parts = chat_media.openai_user_content(self.mp)
        self.assertEqual(parts[0], {"type": "text", "text": "look"})
        self.assertEqual(parts[1]["image_url"]["url"], "data:image/jpeg;base64,QUJD")
        self.assertEqual(len(parts), 2)
        self.assertEqual(chat_media.mistral_user_content(self.mp)[1]["image_url"],
                         "data:image/jpeg;base64,QUJD")
        body = provider_autodetect.chat_payload("openai", "m", "sys", self.mp)
        self.assertEqual(body["messages"][-1]["content"][1]["type"], "image_url")

    def test_anthropic_gets_images_and_pdfs(self):
        body = provider_autodetect.chat_payload(provider_autodetect.ANTHROPIC_API_STYLE,
                                                "claude", "sys", self.mp)
        blocks = body["messages"][0]["content"]
        self.assertEqual([b["type"] for b in blocks], ["image", "document", "text"])
        self.assertEqual(blocks[0]["source"]["media_type"], "image/jpeg")

    def test_gemini_gets_every_media_part_inline(self):
        class Part:
            @staticmethod
            def from_bytes(data, mime_type):
                return ("part", data, mime_type)

        class Types:
            pass
        Types.Part = Part
        contents = chat_media.gemini_contents(self.mp, Types)
        self.assertEqual([c[2] for c in contents[:-1]],
                         ["image/jpeg", "application/pdf", "audio/wav"])
        self.assertEqual(contents[0][1], b"ABC")
        self.assertEqual(contents[-1], "look")

    def test_media_prompt_behaves_like_a_string(self):
        self.assertEqual(self.mp + "!", "look!")
        self.assertEqual(chat_media.recall_text(self.mp), "look")
        self.assertEqual(chat_media.without_media(self.mp, "note"), "look\n\nnote")
        self.assertTrue(chat_media.looks_like_media_rejection(
            "HTTP 400 -- this model does not support image input"))

    def test_aiworker_memory_lookup_uses_the_typed_text(self):
        import agent_overlay
        seen = []
        with unittest.mock.patch.object(agent_overlay.memory, "build_context_block",
                                        side_effect=lambda q: seen.append(q) or ""):
            worker = agent_overlay.AIWorker(chat_media.MediaPrompt("FULL FILE DUMP", (), "typed"),
                                            chat_surface=True)
            worker._load_memory_context()
        self.assertEqual(seen, ["typed"])
        self.assertIn("'=== File' markers", worker._system_prompt())


import unittest.mock  # noqa: E402


# ---------------------------------------------------------------------------
class StorageTests(unittest.TestCase):
    def test_contents_are_stored_encrypted_and_survive_a_restart(self):
        store = EncryptedChatStore()
        payload = read("notes.txt")
        payload["id"] = "abc123"
        store.save_attachment("abc123", payload)
        raw = Path(__import__("memory")._kv_path(store.ATTACHMENT_PREFIX + "abc123")).read_bytes()
        self.assertNotIn(b"Plain notes", raw)
        self.assertEqual(store.load_attachment("abc123")["text"], payload["text"])
        store.delete_attachment("abc123")
        self.assertIsNone(store.load_attachment("abc123"))

    def test_message_files_round_trip_and_bad_thumbs_are_dropped(self):
        meta = A.meta_of(read("photo.png"))
        conv = Conversation(messages=[Message("user", "", attachments=["photo.png"], files=[meta])])
        back, _active = decode_state(encode_state([conv], conv.id))
        self.assertEqual(back[0].messages[0].files[0]["name"], "photo.png")
        self.assertTrue(back[0].messages[0].files[0]["thumb"].startswith("data:image/"))
        state = encode_state([conv], conv.id)
        state["conversations"][0]["messages"][0]["files"][0]["thumb"] = "http://evil/x.png"
        back, _ = decode_state(state)
        self.assertEqual(back[0].messages[0].files[0]["thumb"], "")
        # history saved before attachments had contents still loads
        state["conversations"][0]["messages"][0].pop("files")
        back, _ = decode_state(state)
        self.assertEqual(back[0].messages[0].files, [])

    def test_a_reopened_chat_still_sends_earlier_file_contents(self):
        calls = []

        def handler(text, history, model_id=""):
            calls.append(history)
            return "ok"
        handler._friday_settings_backed = True
        store = EncryptedChatStore()
        b = ChatBackend(reply_handler=handler, storage=store, seed_demo=False)
        b.addAttachments([str(fx("app.py"))])
        pump(until=lambda: not b.attachmentsBusy)
        b.send("review this")
        pump(until=lambda: calls and not b.pending)
        pump(300)                                  # background save of the contents
        b.shutdown()
        b2 = ChatBackend(reply_handler=handler, storage=store, seed_demo=False)
        b2.send("and now?")
        pump(until=lambda: len(calls) == 2 and not b2.pending)
        first_user = calls[1][0]
        self.assertEqual(first_user["attachments"], ["app.py"])
        self.assertIn("return 42", first_user["payloads"][0]["text"])
        # deleting the conversation deletes the stored contents
        file_id = first_user["files"][0]["id"]
        b2.deleteConversation(b2.activeId)
        pump(300)
        self.assertIsNone(store.load_attachment(file_id))
        b2.shutdown()


# ---------------------------------------------------------------------------
class BackendAttachmentTests(unittest.TestCase):
    def test_limit_and_duplicates(self):
        b = ChatBackend(seed_demo=False)
        notices = []
        b.notice.connect(notices.append)
        b.addAttachments([str(fx("notes.txt")), str(fx("notes.txt"))])
        self.assertEqual(len(b.attachments), 1)
        b.addAttachments([str(fx("photo.png"))] + [str(fx(f"x{i}.txt")) for i in range(30)])
        self.assertEqual(len(b.attachments), A.MAX_ATTACHMENTS)
        self.assertTrue(any("fit in one message" in n for n in notices))
        pump(until=lambda: not b.attachmentsBusy)

    def test_removing_while_reading_ignores_the_late_result(self):
        b = ChatBackend(seed_demo=False)
        b.addAttachments([str(fx("report.pdf"))])
        b.clearAttachments()
        pump(400)
        self.assertEqual(b.attachments, [])

    def test_demo_reply_describes_what_was_read(self):
        b = ChatBackend(seed_demo=False)
        b.addAttachments([str(fx("report.pdf")), str(fx("photo.png"))])
        pump(until=lambda: not b.attachmentsBusy)
        b.send("")
        pump(until=lambda: not b.pending)
        reply = b.current.messages[-1].content
        self.assertIn("report.pdf", reply)
        self.assertIn("Quarterly revenue", reply)
        self.assertIn("1 image(s) for the model", reply)

    def test_paste_attaches_a_copied_image_or_files_but_not_plain_text(self):
        b = ChatBackend(seed_demo=False)
        clip = QGuiApplication.clipboard()
        clip.setText("just words")
        self.assertFalse(b.pasteFromClipboard())
        clip.setImage(QImage(str(fx("photo.png"))))
        self.assertTrue(b.pasteFromClipboard())
        pump(until=lambda: b.attachments and not b.attachmentsBusy)
        self.assertTrue(b.attachments[0]["name"].startswith("Pasted image"))
        self.assertEqual(b.attachments[0]["kind"], "image")
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(fx("app.py")))])
        clip.setMimeData(data)
        self.assertTrue(b.pasteFromClipboard())
        self.assertEqual(b.attachments[-1]["name"], "app.py")
        pump(until=lambda: not b.attachmentsBusy)


# ---------------------------------------------------------------------------
class WindowTests(unittest.TestCase):
    def setUp(self):
        QML_MESSAGES.clear()
        self.backend = ChatBackend(seed_demo=False)
        self.engine, _b, self.win = friday_chat.create_window(backend=self.backend)
        self.win.show()
        pump(400)

    def tearDown(self):
        self.win.close()
        self.backend.shutdown()
        pump(100)
        self.assertEqual([m for m in QML_MESSAGES if "QML" in m or "qml" in m], [])

    def find(self, name):
        """Walk the visual tree (ListView delegates aren't QObject children)."""
        stack = [self.win.contentItem()]
        while stack:
            item = stack.pop()
            if item.objectName() == name:
                return item
            stack.extend(item.childItems())
        return None

    def find_all(self, name):
        found, stack = [], [self.win.contentItem()]
        while stack:
            item = stack.pop()
            if item.objectName() == name:
                found.append(item)
            stack.extend(item.childItems())
        return found

    def tiles(self, root):
        return [c for c in root.childItems() if c.property("fileId") is not None]

    def test_attached_files_show_as_tiles_then_in_the_sent_message(self):
        self.backend.addAttachments([str(fx("photo.png")), str(fx("report.pdf")),
                                     str(fx("sales.xlsx"))])
        pump(until=lambda: not self.backend.attachmentsBusy)
        pump(400)
        chips = self.find("attachmentChips")
        self.assertTrue(chips.isVisible())
        tiles = self.tiles(chips)
        self.assertEqual(len(tiles), 3)
        self.assertTrue(tiles[0].property("photo"))           # image -> photo tile
        self.assertEqual(tiles[1].property("kind"), "pdf")
        self.assertIn("2 pages", tiles[1].property("summary"))
        self.assertTrue(self.find("sendButton").property("live"))
        QTest.mouseClick(self.win, Qt.LeftButton, pos=self.find("sendButton").mapToScene(
            self.find("sendButton").boundingRect().center()).toPoint())
        pump(until=lambda: not self.backend.pending)
        pump(500)
        self.assertFalse(chips.isVisible())
        sent = [f for f in self.find_all("messageFiles") if self.tiles(f)]
        self.assertEqual(len(sent), 1)                # only the user's message has files
        self.assertEqual([t.property("name") for t in self.tiles(sent[0])],
                         ["photo.png", "report.pdf", "sales.xlsx"])
        self.assertTrue(self.tiles(sent[0])[0].property("photo"))
        self.win.grabWindow().save(str(FIX / "attachments_window.png"))

    def test_drop_area_and_overlay_exist(self):
        self.assertIsNotNone(self.find("fileDrop"))
        overlay = self.find("dropOverlay")
        self.assertIsNotNone(overlay)
        self.assertFalse(overlay.isVisible())


if __name__ == "__main__":
    unittest.main(verbosity=2)
