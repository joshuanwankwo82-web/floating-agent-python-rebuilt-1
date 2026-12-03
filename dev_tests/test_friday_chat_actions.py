"""Chat message actions: the right-click menu on every message (no more
hover Copy button) and the Stop button on the send arrow.

Run: python dev_tests/test_friday_chat_actions.py   (needs a display / Xvfb)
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
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-chat-actions-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, Qt, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
QML_MESSAGES = []
qInstallMessageHandler(lambda mode, ctx, msg: QML_MESSAGES.append(msg))

import friday_chat  # noqa: E402
from friday_chat import imagegen as G  # noqa: E402
from friday_chat.backend import ChatBackend  # noqa: E402
from friday_image.model import AppSettings, ImageProject  # noqa: E402
from friday_image.renderer import RenderCancelled  # noqa: E402

OUT = Path(tempfile.mkdtemp(prefix="chat-actions-"))


def pump(ms=50, until=None, timeout=8000):
    deadline = time.monotonic() + timeout / 1000.0
    while True:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        if until is None or until() or time.monotonic() > deadline:
            return


class Gated:
    """A settings-backed handler that waits until released; records the
    cancel event it was handed."""
    _friday_settings_backed = True

    def __init__(self, replies=("first answer", "second answer", "third answer")):
        self.gate = threading.Event()
        self.replies = list(replies)
        self.calls = []
        self.cancels = []

    def __call__(self, text, history, model_id="", cancel_event=None):
        self.calls.append(text)
        self.cancels.append(cancel_event)
        n = len(self.calls)
        self.gate.wait(5)
        return self.replies[min(n, len(self.replies)) - 1]


def counting():
    calls = []

    def handler(text, history):
        calls.append(text)
        return f"answer {len(calls)}"
    return handler, calls


class SlowProvider:
    name = "Slow Images"
    badge = "cloud"

    def __init__(self):
        self.cancelled = threading.Event()

    def render(self, request, output_dir, progress_callback=None, cancel_event=None):
        for i in range(100):
            if cancel_event is not None and cancel_event.is_set():
                self.cancelled.set()
                raise RenderCancelled("Render cancelled.")
            if progress_callback:
                progress_callback(min(i, 9), 10)
            time.sleep(0.05)
        raise AssertionError("should have been cancelled")


class Store:
    def __init__(self):
        self.p = [ImageProject()]
        self.s = AppSettings(output_dir=str(OUT))

    def default_output_dir(self):
        return str(OUT)

    def load(self):
        return list(self.p), self.p[0].id, self.s

    def save(self, p, a, s):
        self.p = list(p)


from PySide6.QtCore import QObject, QThread, Signal  # noqa: E402
from friday_chat.backend import speakable_text  # noqa: E402

SPOKEN = []


class FakeSpeech(QThread):
    """Stands in for overlay_speech.SpeechWorker (no audio device needed)."""
    started_speaking = Signal()
    finished_speaking = Signal()
    hold = threading.Event()
    silent = False

    def __init__(self, text):
        super().__init__()
        self.text = text
        self.stopped = threading.Event()
        SPOKEN.append(self)

    def request_stop(self):
        self.stopped.set()

    @property
    def errors(self):
        return ["Piper: voice model not found", "pyttsx3: No module named 'pyttsx3'"] \
            if FakeSpeech.silent else []

    def run(self):
        if not FakeSpeech.silent:
            self.started_speaking.emit()
        deadline = time.monotonic() + 5
        while not self.stopped.is_set() and not FakeSpeech.hold.is_set() \
                and time.monotonic() < deadline:
            time.sleep(0.02)
        self.finished_speaking.emit()


def speech_backend(replies=("Here is **the plan**:\n- buy rice\n- see [the docs](https://x.y)",
                            "Second reply.", "Third reply.")):
    it = iter(replies)
    FakeSpeech.hold.clear()
    FakeSpeech.silent = False
    SPOKEN.clear()
    return ChatBackend(reply_handler=lambda t, h: next(it), seed_demo=False,
                       speech_factory=FakeSpeech)


class ReadAloudTests(unittest.TestCase):
    def test_markdown_is_read_as_plain_words(self):
        text = speakable_text("## Title\n**Bold** and *soft* with `code`.\n"
                              "- one\n1. two\n```py\nprint(1)\n```\nSee [docs](https://a.b) "
                              "or https://c.d/e")
        self.assertEqual(text, "Title\nBold and soft with code.\none\ntwo\n"
                               "(code block omitted)\nSee docs or a link")

    def test_speak_toggle_and_finish(self):
        b = speech_backend()
        b.send("plan?")
        pump(until=lambda: not b.pending)
        b.speakMessage(1)
        self.assertEqual(b.speakingIndex, 1)
        self.assertEqual(SPOKEN[-1].text, "Here is the plan:\nbuy rice\nsee the docs")
        b.speakMessage(1)                         # same reply again = stop
        self.assertEqual(b.speakingIndex, -1)
        self.assertTrue(SPOKEN[-1].stopped.is_set())
        b.speakMessage(1)
        FakeSpeech.hold.set()                     # finishes by itself
        pump(until=lambda: b.speakingIndex == -1)
        self.assertEqual(b.speakingIndex, -1)
        b.speakMessage(0)                         # your own message isn't read
        self.assertEqual(b.speakingIndex, -1)
        b.shutdown()

    def test_starting_another_reply_stops_the_first(self):
        b = speech_backend()
        b.send("a")
        pump(until=lambda: not b.pending)
        b.send("b")
        pump(until=lambda: not b.pending)
        b.speakMessage(1)
        first = SPOKEN[-1]
        b.speakMessage(3)
        self.assertTrue(first.stopped.is_set())
        self.assertEqual(b.speakingIndex, 3)
        b.newConversation("")                     # switching away stops reading
        self.assertEqual(b.speakingIndex, -1)
        self.assertTrue(SPOKEN[-1].stopped.is_set())
        b.shutdown()

    def test_no_voice_installed_says_so(self):
        b = speech_backend()
        notices = []
        b.notice.connect(notices.append)
        b.send("a")
        pump(until=lambda: not b.pending)
        FakeSpeech.silent = True
        FakeSpeech.hold.set()
        b.speakMessage(1)
        pump(until=lambda: b.speakingIndex == -1)
        pump(100)
        self.assertTrue(any("no voice could start" in n for n in notices), notices)
        self.assertTrue(any("pyttsx3: not installed (pip install pyttsx3)" in n for n in notices), notices)
        b.shutdown()


# ---------------------------------------------------------------------------
class StopTests(unittest.TestCase):
    def test_stop_ends_waiting_and_the_late_answer_is_dropped(self):
        h = Gated()
        b = ChatBackend(reply_handler=h, seed_demo=False)
        notices = []
        b.notice.connect(notices.append)
        b.send("tell me a long story")
        pump(until=lambda: h.calls)
        self.assertTrue(b.pending)
        b.stopReply()
        self.assertFalse(b.pending)
        self.assertTrue(h.cancels[0].is_set())        # the live handler is told to stop
        self.assertIn("Response stopped.", notices)
        h.gate.set()
        pump(400)
        self.assertEqual([m.role for m in b.current.messages], ["user"])   # nothing late
        self.assertEqual(b.current.messages[0].content, "tell me a long story")
        b.shutdown()

    def test_after_stop_a_new_question_gets_its_own_answer(self):
        h = Gated(replies=("stale answer", "fresh answer"))
        b = ChatBackend(reply_handler=h, seed_demo=False)
        b.send("first question")
        pump(until=lambda: h.calls)
        b.stopReply()
        b.send("second question")
        pump(until=lambda: len(h.calls) == 2)
        h.gate.set()
        pump(until=lambda: not b.pending)
        pump(200)
        contents = [m.content for m in b.current.messages]
        self.assertEqual(contents, ["first question", "second question", "fresh answer"])
        b.shutdown()

    def test_stop_cancels_an_image_render(self):
        provider = SlowProvider()
        engine = G.ChatImageEngine(resolver=lambda e: provider, store=Store())
        b = ChatBackend(reply_handler=lambda t, h: "unused", seed_demo=False, image_engine=engine)
        b.send("generate an image of a slow turtle")
        pump(until=lambda: b.waitingKind == "image")
        b.stopReply()
        self.assertEqual(b.waitingKind, "reply")
        self.assertTrue(provider.cancelled.wait(3))
        pump(300)
        self.assertEqual([m.role for m in b.current.messages], ["user"])
        b.shutdown()

    def test_stop_with_nothing_pending_does_nothing(self):
        b = ChatBackend(reply_handler=lambda t, h: "x", seed_demo=False)
        notices = []
        b.notice.connect(notices.append)
        b.stopReply()
        self.assertEqual(notices, [])
        b.shutdown()


class MessageActionTests(unittest.TestCase):
    def test_regenerate_replaces_the_last_reply(self):
        handler, calls = counting()
        b = ChatBackend(reply_handler=handler, seed_demo=False)
        b.send("hello")
        pump(until=lambda: not b.pending)
        self.assertEqual(b.current.messages[-1].content, "answer 1")
        self.assertTrue(b.regenerate())
        pump(until=lambda: not b.pending)
        self.assertEqual([m.content for m in b.current.messages], ["hello", "answer 2"])
        self.assertEqual(calls, ["hello", "hello"])
        self.assertEqual(b.messages.rowCount(), 2)
        b.shutdown()

    def test_send_again_and_copy(self):
        handler, calls = counting()
        b = ChatBackend(reply_handler=handler, seed_demo=False)
        b.send("what time is it in Lagos?")
        pump(until=lambda: not b.pending)
        self.assertTrue(b.resendMessage(0))
        pump(until=lambda: not b.pending)
        self.assertEqual(calls, ["what time is it in Lagos?"] * 2)
        b.copyMessage(0)
        self.assertEqual(QGuiApplication.clipboard().text(), "what time is it in Lagos?")
        b.copyMessage(1)
        self.assertEqual(QGuiApplication.clipboard().text(), "answer 1")
        self.assertFalse(b.resendMessage(1))      # a reply can't be "sent again"
        b.shutdown()


# ---------------------------------------------------------------------------
class WindowTests(unittest.TestCase):
    def setUp(self):
        QML_MESSAGES.clear()
        self.h = Gated()
        self.backend = ChatBackend(reply_handler=self.h, seed_demo=False)
        self.engine, _b, self.win = friday_chat.create_window(backend=self.backend)
        self.win.resize(1100, 820)
        self.win.show()
        pump(400)

    def tearDown(self):
        self.h.gate.set()
        self.win.close()
        self.backend.shutdown()
        pump(100)
        self.assertEqual([m for m in QML_MESSAGES if "qml" in m.lower()], [])

    def find_all(self, name, visible_only=False):
        found, stack = [], [self.win.contentItem()]
        while stack:
            item = stack.pop()
            if item.objectName() == name and (item.isVisible() or not visible_only):
                found.append(item)
            stack.extend(item.childItems())
        return found

    def find(self, name, visible_only=False):
        items = self.find_all(name, visible_only)
        return items[0] if items else None

    def center(self, item):
        return item.mapToScene(item.boundingRect().center()).toPoint()

    def menu_row(self, name):
        return self.find(name)

    def answered(self, text="hello friday"):
        self.h.gate.set()
        self.backend.send(text)
        pump(until=lambda: not self.backend.pending)
        pump(500)

    def test_no_hover_copy_button_on_replies(self):
        self.answered()
        self.assertIsNone(self.find("copyButton"))

    def test_right_click_a_reply_shows_copy_and_regenerate(self):
        self.answered()
        area = self.find("replyMessageArea", visible_only=True)
        self.assertIsNotNone(area)
        QTest.mouseClick(self.win, Qt.RightButton, Qt.NoModifier, self.center(area))
        pump(400)
        from PySide6.QtCore import QObject
        menu = self.win.findChild(QObject, "messageMenu")     # a Popup, not an Item
        self.assertIsNotNone(menu)
        self.assertTrue(menu.property("visible"))
        self.assertEqual(self.menu_row("menuCopy").property("label"), "Copy reply")
        self.assertTrue(self.menu_row("menuRegenerate").isVisible())
        self.assertFalse(self.menu_row("menuEdit").isVisible())
        self.assertFalse(self.menu_row("menuCopySelection").isVisible())
        self.win.grabWindow().save(str(OUT / "reply_menu.png"))
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(self.menu_row("menuCopy")))
        pump(300)
        self.assertEqual(QGuiApplication.clipboard().text(), "first answer")
        self.assertFalse(menu.property("visible"))

    def test_right_click_your_own_message_offers_copy_edit_and_send_again(self):
        self.answered("plan my weekend in Lagos")
        area = self.find("userMessageArea", visible_only=True)
        QTest.mouseClick(self.win, Qt.RightButton, Qt.NoModifier, self.center(area))
        pump(400)
        self.assertEqual(self.menu_row("menuCopy").property("label"), "Copy message")
        self.assertTrue(self.menu_row("menuEdit").isVisible())
        self.assertTrue(self.menu_row("menuResend").isVisible())
        self.assertFalse(self.menu_row("menuRegenerate").isVisible())
        self.win.grabWindow().save(str(OUT / "user_menu.png"))
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(self.menu_row("menuEdit")))
        pump(300)
        self.assertEqual(self.find("messageInput").property("text"), "plan my weekend in Lagos")

    def test_selected_text_can_be_copied_from_the_menu(self):
        self.answered()
        reply = self.find("replyText", visible_only=True)
        reply.setProperty("selectByMouse", True)
        from PySide6.QtCore import QMetaObject, Q_ARG
        QMetaObject.invokeMethod(reply, "select", Q_ARG(int, 0), Q_ARG(int, 5))
        pump(100)
        area = self.find("replyMessageArea", visible_only=True)
        QTest.mouseClick(self.win, Qt.RightButton, Qt.NoModifier, self.center(area))
        pump(400)
        row = self.menu_row("menuCopySelection")
        self.assertTrue(row.isVisible())
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(row))
        pump(300)
        self.assertEqual(QGuiApplication.clipboard().text(), "first")

    def test_send_arrow_turns_into_stop_while_friday_answers(self):
        send = self.find("sendButton")
        stop_icon = self.find("stopIcon")
        self.assertFalse(send.property("stopMode"))
        self.backend.send("a slow question")
        pump(until=lambda: self.h.calls)
        pump(400)
        self.assertTrue(send.property("stopMode"))
        self.assertTrue(send.property("live"))
        self.assertGreater(stop_icon.property("opacity"), 0.9)
        self.win.grabWindow().save(str(OUT / "stop_button.png"))
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(send))
        pump(400)
        self.assertFalse(self.backend.pending)
        self.assertFalse(send.property("stopMode"))
        self.assertTrue(self.h.cancels[0].is_set())

    def test_speaker_under_the_latest_reply_only_and_read_aloud_in_past_menus(self):
        self.backend._speech_factory = FakeSpeech
        FakeSpeech.hold.clear()
        FakeSpeech.silent = False
        self.h.gate.set()
        self.backend.send("first question")
        pump(until=lambda: not self.backend.pending)
        self.backend.send("second question")
        pump(until=lambda: not self.backend.pending)
        pump(500)
        buttons = self.find_all("speakButton", visible_only=True)
        self.assertEqual(len(buttons), 1)          # only under the latest reply
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(buttons[0]))
        pump(300)
        self.assertEqual(self.backend.speakingIndex, 3)
        self.assertTrue(buttons[0].property("speaking"))
        self.win.grabWindow().save(str(OUT / "speaker.png"))
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(buttons[0]))
        pump(300)
        self.assertEqual(self.backend.speakingIndex, -1)
        # the latest reply's menu has no Read aloud ...
        areas = sorted(self.find_all("replyMessageArea", visible_only=True),
                       key=lambda a: a.mapToScene(a.boundingRect().topLeft()).y())
        self.assertEqual(len(areas), 2)
        QTest.mouseClick(self.win, Qt.RightButton, Qt.NoModifier, self.center(areas[1]))
        pump(400)
        self.assertFalse(self.find("menuReadAloud").isVisible())
        QTest.keyClick(self.win, Qt.Key_Escape)
        pump(300)
        # ... a past reply's does
        QTest.mouseClick(self.win, Qt.RightButton, Qt.NoModifier, self.center(areas[0]))
        pump(400)
        row = self.find("menuReadAloud")
        self.assertTrue(row.isVisible())
        self.assertEqual(row.property("label"), "Read aloud")
        self.win.grabWindow().save(str(OUT / "past_reply_menu.png"))
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, self.center(row))
        pump(300)
        self.assertEqual(self.backend.speakingIndex, 1)
        QTest.keyClick(self.win, Qt.Key_Escape)    # Esc stops reading too
        pump(300)
        self.assertEqual(self.backend.speakingIndex, -1)
        self.assertIsNone(self.win.findChild(QObject, "speakerButton"))   # gone from the box

    def test_escape_stops_too(self):
        self.backend.send("another slow question")
        pump(until=lambda: self.h.calls)
        pump(200)
        self.find("messageInput").forceActiveFocus()
        QTest.keyClick(self.win, Qt.Key_Escape)
        pump(300)
        self.assertFalse(self.backend.pending)


if __name__ == "__main__":
    unittest.main(verbosity=2)
