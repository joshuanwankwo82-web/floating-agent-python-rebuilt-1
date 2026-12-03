"""The QML Chat panel (friday_chat/): backend behaviour, the window, the
panel-manager adapter on the shared qt_panel_bridge, and the live link to
Settings (model picker + Profile presence).

Run: python dev_tests/test_friday_chat_qml.py   (needs a display / Xvfb)
No network, AI model, voice service or real file dialog is used.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-chat-qml-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QMetaObject, Qt, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
QML_MESSAGES = []
PLATFORM_NOISE = ("This plugin does not support",)
qInstallMessageHandler(lambda _mode, _ctx, msg: None if msg.startswith(PLATFORM_NOISE)
                       else QML_MESSAGES.append(msg))

import memory  # noqa: E402
import qt_panel_bridge  # noqa: E402
import friday_chat  # noqa: E402
import friday_chat.live as live  # noqa: E402
from friday_chat.backend import ChatBackend, reply_html, _hard_breaks  # noqa: E402
from friday_chat.model import ReplyError  # noqa: E402
from friday_chat.storage import EncryptedChatStore  # noqa: E402


def pump(ms=50, until=None, timeout=4000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


MODELS = [
    {"id": "g1", "name": "Gemini Flash", "model": "gemini-2.5-flash", "status": "connected"},
    {"id": "q2", "name": "Groq Llama", "model": "llama-3.3-70b", "status": "unknown"},
]


def settings_handler(calls, reply="A live answer"):
    def handler(text, history, model_id=""):
        calls.append((text, history, model_id))
        return reply
    handler._friday_settings_backed = True
    return handler


class MemoryStore:
    """In-memory stand-in for EncryptedChatStore."""
    def __init__(self, conversations=None, fail_save=False):
        self.saved = None
        self.prefs = {}
        self.conversations = conversations or []
        self.fail_save = fail_save

    def load(self):
        return list(self.conversations), (self.conversations[0].id if self.conversations else None)

    def save(self, conversations, active_id):
        if self.fail_save:
            raise OSError("disk full")
        self.saved = ([c.id for c in conversations], active_id)

    def load_prefs(self):
        return dict(self.prefs)

    def save_prefs(self, prefs):
        self.prefs = dict(prefs)


# ---------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------
class BackendTests(unittest.TestCase):
    def setUp(self):
        self.backends = []

    def tearDown(self):
        for b in self.backends:
            b.shutdown()

    def make(self, **kw):
        b = ChatBackend(**kw)
        self.backends.append(b)
        notices = []
        b.notice.connect(notices.append)
        return b, notices

    def test_demo_seeds_three_conversations_and_labels_itself_honestly(self):
        b, _ = self.make()
        self.assertEqual(len(b.conversations), 3)
        self.assertEqual(b.title, "A calmer workday")
        self.assertTrue(b.isDemo)
        self.assertEqual(b.responderLabel, "Local UI demo")
        self.assertIn("Local UI demo", b.privacyText)
        self.assertEqual(b.waitingText, "Preparing a sample reply\u2026")
        self.assertIn("simulated sample replies", b.aboutText)

    def test_send_is_pending_then_reply_arrives_on_the_gui_thread(self):
        calls = []
        b, _ = self.make(reply_handler=settings_handler(calls))
        b.newConversation("")
        self.assertFalse(b.send("   "))           # blank never sends
        self.assertTrue(b.send("Hello there"))
        self.assertTrue(b.pending)
        self.assertFalse(b.canSend("another"))      # one reply at a time
        self.assertEqual(b.title, "Hello there")
        pump(until=lambda: not b.pending)
        msgs = b.current.messages
        self.assertEqual([m.role for m in msgs], ["user", "assistant"])
        self.assertEqual(msgs[1].content, "A live answer")
        self.assertEqual(calls[0][0], "Hello there")
        self.assertEqual(calls[0][1][-1]["content"], "Hello there")
        self.assertEqual(b.messages.rowCount(), 2)

    def test_reply_targets_the_original_conversation_not_the_current_view(self):
        gate = threading.Event()

        def slow(text, history, model_id=""):
            gate.wait(3)
            return "late answer"
        slow._friday_settings_backed = True
        b, _ = self.make(reply_handler=slow)
        b.newConversation("")
        first = b.activeId
        b.send("question one")
        b.newConversation("")
        gate.set()
        pump(until=lambda: first not in b._pending)
        target = next(c for c in b.conversations if c.id == first)
        self.assertEqual(target.messages[-1].content, "late answer")
        self.assertEqual(b.current.messages, [])
        self.assertEqual(b.messages.rowCount(), 0)

    def test_deleted_conversation_is_not_resurrected_by_a_late_reply(self):
        gate = threading.Event()

        def slow(text, history, model_id=""):
            gate.wait(3)
            return "too late"
        slow._friday_settings_backed = True
        b, _ = self.make(reply_handler=slow)
        b.newConversation("")
        doomed = b.activeId
        b.send("bye")
        b.deleteConversation(doomed)
        gate.set()
        pump(300)
        self.assertNotIn(doomed, [c.id for c in b.conversations])

    def test_failures_stay_in_the_ui_without_leaking_exception_detail(self):
        def broken(text, history, model_id=""):
            raise RuntimeError("secret api key sk-123 exploded")
        broken._friday_settings_backed = True
        b, notices = self.make(reply_handler=broken)
        b.newConversation("")
        b.send("hi")
        pump(until=lambda: not b.pending)
        reply = b.current.messages[-1].content
        self.assertIn("Check Settings \u2192 Keys & Connect", reply)
        self.assertNotIn("sk-123", reply)
        self.assertIn("Couldn\u2019t load a reply. Your message is still here.", notices)

    def test_reply_error_text_is_shown_as_is(self):
        def missing(text, history, model_id=""):
            raise ReplyError("No runnable model is configured under Settings \u2192 Voice.")
        missing._friday_settings_backed = True
        b, _ = self.make(reply_handler=missing)
        b.newConversation("")
        b.send("hi")
        pump(until=lambda: not b.pending)
        self.assertIn("No runnable model", b.current.messages[-1].content)

    def _files(self, **named):
        folder = Path(tempfile.mkdtemp(prefix="chat-files-"))
        paths = {}
        for name, text in named.items():
            path = folder / name.replace("_", ".")
            path.write_text(text, encoding="utf-8")
            paths[name] = str(path)
        return paths

    def _names(self, b):
        return [a["name"] for a in b.attachments]

    def test_drafts_and_files_are_kept_per_conversation(self):
        b, notices = self.make()
        texts = []
        b.composerReplaced.connect(texts.append)
        first = b.activeId
        f = self._files(a_txt="alpha notes", b_md="# beta")
        b.addAttachments(["file://" + f["a_txt"], f["b_md"], "file://" + f["a_txt"]])
        self.assertEqual(self._names(b), ["a.txt", "b.md"])
        self.assertTrue(b.attachmentsBusy or all(a["state"] == "ready" for a in b.attachments))
        pump(until=lambda: not b.attachmentsBusy)
        self.assertEqual([a["state"] for a in b.attachments], ["ready", "ready"])
        b.newConversation("half-written thought")
        self.assertEqual(b.attachments, [])
        self.assertEqual(texts[-1], "")
        b.switchConversation(first, "")
        self.assertEqual(texts[-1], "half-written thought")
        self.assertEqual(self._names(b), ["a.txt", "b.md"])
        b.removeAttachment(b.attachments[0]["id"])
        self.assertEqual(self._names(b), ["b.md"])
        b.addAttachments([])                       # a cancelled dialog is a no-op
        self.assertEqual(self._names(b), ["b.md"])

    def test_missing_file_is_reported_and_dropped(self):
        b, notices = self.make()
        b.addAttachments(["/definitely/not/here.pdf"])
        pump(until=lambda: not b.attachments)
        self.assertTrue(any("wasn't found" in n for n in notices))

    def test_file_only_message_sends_the_read_contents(self):
        calls = []
        b, _ = self.make(reply_handler=settings_handler(calls))
        b.newConversation("")
        f = self._files(report_csv="region,total\nnorth,42\n")
        b.addAttachments([f["report_csv"]])
        self.assertFalse(b.canSend(""))            # still reading
        pump(until=lambda: not b.attachmentsBusy)
        self.assertTrue(b.canSend(""))
        self.assertTrue(b.send(""))
        pump(until=lambda: calls)
        last = calls[0][1][-1]
        self.assertEqual(last["attachments"], ["report.csv"])
        self.assertEqual(last["files"][0]["kind"], "spreadsheet")
        self.assertIn("north,42", last["payloads"][0]["text"])
        self.assertEqual(b.title, "report.csv")
        self.assertEqual(b.attachments, [])

    def test_delete_last_conversation_leaves_a_fresh_one(self):
        b, _ = self.make(seed_demo=False)
        only = b.activeId
        b.deleteConversation(only)
        self.assertEqual(len(b.conversations), 1)
        self.assertNotEqual(b.activeId, only)
        self.assertTrue(b.empty)

    def test_search_filters_the_sidebar(self):
        b, _ = self.make()
        self.assertEqual(b.conversationList.rowCount(), 3)
        b.setSearch("introduction")                # matches message text too
        self.assertEqual(b.conversationList.rowCount(), 1)
        b.setSearch("")
        self.assertEqual(b.conversationList.rowCount(), 3)

    def test_copy_and_export(self):
        b, notices = self.make()
        b.copyText("copied reply")
        self.assertEqual(QGuiApplication.clipboard().text(), "copied reply")
        self.assertIn("Reply copied.", notices)
        self.assertEqual(b.exportFileName(), "A calmer workday.txt")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "out"
            self.assertTrue(b.exportTo(target.as_uri()))
            text = (Path(folder) / "out.txt").read_text(encoding="utf-8")
            self.assertIn("A calmer workday", text)
            self.assertIn("Friday", text)
            self.assertFalse(b.exportTo(str(Path(folder) / "missing" / "x.txt")))
        self.assertIn("Couldn\u2019t write that file. Try a different location.", notices)

    def test_save_failure_reports_session_only_but_keeps_the_message(self):
        store = MemoryStore(fail_save=True)
        b, notices = self.make(storage=store)
        self.assertTrue(b.send("still here"))
        self.assertFalse(b.canSave)
        self.assertEqual(b.storageLabel, "Session only")
        self.assertTrue(any("Couldn\u2019t save encrypted history" in n for n in notices))
        self.assertEqual(b.current.messages[-1].content, "still here")
        pump(until=lambda: not b.pending)

    def test_corrupt_history_is_session_only_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            previous = memory._memory_dir
            memory.set_memory_dir(folder)
            try:
                path = memory._kv_path(EncryptedChatStore.KEY)
                Path(path).write_bytes(b"not encrypted json")
                b, notices = self.make(storage=EncryptedChatStore())
                b.announceLoadProblems()
                self.assertIn("History couldn\u2019t be read. Started a temporary session.", notices)
                self.assertFalse(b.canSave)
                b.send("temporary")
                self.assertEqual(Path(path).read_bytes(), b"not encrypted json")
                pump(until=lambda: not b.pending)
            finally:
                memory.set_memory_dir(previous)

    def test_history_survives_a_new_backend(self):
        with tempfile.TemporaryDirectory() as folder:
            previous = memory._memory_dir
            memory.set_memory_dir(folder)
            try:
                b, _ = self.make(storage=EncryptedChatStore(), seed_demo=False)
                b.send("remember me")
                pump(until=lambda: not b.pending)
                again, _ = self.make(storage=EncryptedChatStore())
                self.assertEqual(again.current.messages[0].content, "remember me")
            finally:
                memory.set_memory_dir(previous)

    def test_handoff_runs_off_thread_and_reports_back(self):
        got = []
        b, notices = self.make(handoff_handler=lambda title, history, draft: got.append(
            (title, len(history), draft)) or "Opened the IDE.")
        b.handoffToIde("and add tests")
        self.assertTrue(b.handoffPending)
        pump(until=lambda: not b.handoffPending)
        self.assertEqual(got[0], ("A calmer workday", 3, "and add tests"))
        self.assertIn("Opened the IDE.", notices)
        b.newConversation("")
        b.handoffToIde("")
        self.assertIn("Start a conversation before moving it to the IDE.", notices)

    def test_mic_and_speaker_are_honest(self):
        b, notices = self.make()
        b.voiceUnavailable()
        b.speechUnavailable()
        self.assertTrue(any("isn\u2019t connected" in n for n in notices))
        self.assertTrue(any("aren\u2019t connected" in n for n in notices))


class ReplyFormattingTests(unittest.TestCase):
    def test_single_newlines_stay_line_breaks_inside_a_paragraph(self):
        src = "01 one\n02 two\n\nnext paragraph\n- a\n- b"
        out = _hard_breaks(src)
        self.assertIn("01 one\u202802 two", out)
        self.assertIn("- a\n- b", out)

    def test_markdown_renders_headings_bold_lists_and_code(self):
        html = reply_html("## Title\n\nSome **bold** text.\n\n- one\n- two\n\n```\ncode()\n```")
        self.assertIn("Title", html)
        self.assertIn("font-weight:700", html)
        self.assertIn("<li", html)
        self.assertIn("code()", html)


# ---------------------------------------------------------------------------
# The Settings link: model picker + presence
# ---------------------------------------------------------------------------
class SettingsLinkTests(unittest.TestCase):
    def setUp(self):
        self.models = [dict(m) for m in MODELS]
        self.patch = patch.object(live, "chat_models", lambda: [dict(m) for m in self.models])
        self.patch.start()
        self.calls = []
        self.store = MemoryStore()
        self.b = ChatBackend(reply_handler=settings_handler(self.calls), storage=self.store)
        self.notices = []
        self.b.notice.connect(self.notices.append)

    def tearDown(self):
        self.b.shutdown()
        self.patch.stop()

    def test_picker_lists_auto_plus_settings_models(self):
        names = [m["name"] for m in self.b.models]
        self.assertEqual(names, ["Auto", "Gemini Flash", "Groq Llama"])
        self.assertEqual(self.b.modelId, "")
        self.assertEqual(self.b.modelName, "Auto")
        self.assertEqual(self.b.responderLabel, "Settings \u2192 Keys & Connect")

    def test_chosen_model_is_tried_first_and_remembered(self):
        self.b.selectModel("q2")
        self.assertEqual(self.b.modelName, "Groq Llama")
        self.assertEqual(self.store.prefs, {"model_id": "q2"})
        self.b.newConversation("")
        self.b.send("which model?")
        pump(until=lambda: self.calls)
        self.assertEqual(self.calls[0][2], "q2")
        self.b.selectModel("not-a-model")          # unknown ids are ignored
        self.assertEqual(self.b.modelId, "q2")
        pump(until=lambda: not self.b.pending)
        again = ChatBackend(reply_handler=settings_handler([]), storage=self.store)
        self.assertEqual(again.modelId, "q2")
        again.shutdown()

    def test_settings_model_changes_reach_an_open_chat_live(self):
        self.b.selectModel("q2")
        self.models = [MODELS[0], {"id": "n3", "name": "New One", "model": "x", "status": "connected"}]
        qt_panel_bridge.announce_models_changed()
        pump(until=lambda: "New One" in [m["name"] for m in self.b.models])
        self.assertEqual(self.b.modelId, "")       # the chosen one was removed
        self.assertTrue(any("back on Auto" in n for n in self.notices))

    def test_no_models_shows_an_honest_state(self):
        self.models = []
        qt_panel_bridge.announce_models_changed()
        pump(until=lambda: self.b.modelCount == 0)
        self.assertEqual(self.b.modelName, "No models")
        self.assertEqual(self.b.modelStatus, "none")

    def test_profile_saves_update_presence_live(self):
        import user_profile
        user_profile.save(dict(user_profile.default_profile(), name="Ada Lovelace"))
        try:
            qt_panel_bridge.announce_profile_changed()
            pump(until=lambda: self.b.presenceName == "Ada Lovelace")
            self.assertEqual(self.b.presenceInitials, "AL")
        finally:
            user_profile.save(user_profile.default_profile())
            qt_panel_bridge.announce_profile_changed()
            pump(until=lambda: self.b.presenceName == "")

    def test_settings_backend_announces_profile_and_model_changes(self):
        from settings_panel.backend import SettingsBackend
        hub = qt_panel_bridge.events()
        seen = []
        hub.profileChanged.connect(lambda: seen.append("profile"))
        hub.modelsChanged.connect(lambda: seen.append("models"))
        sb = SettingsBackend()
        try:
            seen.clear()
            sb.saveProfile({"name": ""})
            sb._rebuild()
            pump(until=lambda: "profile" in seen and "models" in seen)
        finally:
            sb.shutdown()

    def test_chat_models_reads_the_voice_pool_and_keeps_callable_kinds(self):
        self.patch.stop()
        try:
            pool = [
                {"id": "a", "name": "A", "check_kind": "gemini", "api_key": "k", "model": "m"},
                {"id": "b", "name": "B", "check_kind": "openai_images", "api_key": "k"},
                {"id": "c", "name": "C", "check_kind": "groq", "api_key": ""},
                {"id": "d", "name": "D", "check_kind": "generic_http", "api_key": "k2", "model": "x"},
            ]
            with patch("act_script.region_pool", lambda role: pool):
                ids = [m["id"] for m in live.chat_models()]
            self.assertEqual(ids, ["a", "d"])
        finally:
            self.patch.start()

    def test_live_handler_passes_the_choice_to_aiworker(self):
        workers = []

        class Sig:
            def __init__(self):
                self.cb = None

            def connect(self, cb):
                self.cb = cb

        class FakeWorker:
            def __init__(self, prompt, **kw):
                self.kw = kw
                self.succeeded, self.failed, self.finished = Sig(), Sig(), Sig()
                workers.append(self)

            def start(self):
                self.succeeded.cb("ok")
                self.finished.cb()

            def deleteLater(self):
                pass

        class Runtime:
            _main_thread_invoker = object()
            _pending_chat_workers = set()
            AIWorker = staticmethod(FakeWorker)

            @staticmethod
            def _on_qt_main_thread(cb):
                cb()
        with patch.dict(sys.modules, {"agent_overlay": Runtime()}):
            self.assertEqual(live.settings_reply_handler("hi", [], "q2"), "ok")
        self.assertEqual(workers[0].kw["preferred_entry_id"], "q2")

    def test_aiworker_puts_the_preferred_entry_first(self):
        src = (ROOT / "agent_overlay.py").read_text(encoding="utf-8")
        self.assertIn("preferred_entry_id=\"\"", src)
        seg = src[src.index("def _settings_pool_plan(self):"):]
        seg = seg[:seg.index("def _harness_plan")]
        self.assertIn("self._preferred_entry_id", seg)
        self.assertLess(seg.index("seen.add(fingerprint)"), seg.index("self._preferred_entry_id"))


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------
class WindowTests(unittest.TestCase):
    def setUp(self):
        QML_MESSAGES.clear()
        self.engine, self.backend, self.win = friday_chat.create_window(
            ChatBackend(), geometry=(40, 40, 1100, 740), initial_prompt="")
        pump(until=self.win.isVisible)
        pump(400)

    def tearDown(self):
        self.win.setProperty("isClosing", True)
        self.win.close()
        pump(200)
        self.assertEqual(QML_MESSAGES, [], "QML warnings: %r" % QML_MESSAGES)

    def find(self, name):
        item = self.win.findChild(object, name)
        self.assertIsNotNone(item, name)
        return item

    def test_loads_with_the_chat_layout(self):
        for name in ("sidebar", "conversationList", "transcript", "composer",
                     "messageInput", "sendButton", "attachButton", "micButton",
                     "modelPicker", "exportButton", "moreButton",
                     "privacyLabel", "storageLabel", "glowRing"):
            self.find(name)
        # read-aloud moved under Friday's replies; none in the message box
        self.assertIsNone(self.win.findChild(object, "speakerButton"))
        self.assertEqual(self.find("titleLabel").property("text"), "A calmer workday")
        self.assertFalse(self.win.property("canMinimize"))   # standalone

    def test_enter_sends_and_shift_enter_adds_a_line(self):
        self.backend.newConversation("")
        pump(300)
        field = self.find("messageInput")
        field.forceActiveFocus()
        for ch in "first line":
            QTest.keyClick(self.win, ch)
        QTest.keyClick(self.win, Qt.Key_Return, Qt.ShiftModifier)
        for ch in "second":
            QTest.keyClick(self.win, ch)
        pump(100)
        self.assertEqual(field.property("text"), "first line\nsecond")
        QTest.keyClick(self.win, Qt.Key_Return)
        pump(400)
        self.assertEqual(field.property("text"), "")
        self.assertEqual(self.backend.current.messages[0].content, "first line\nsecond")
        pump(until=lambda: not self.backend.pending)
        self.assertEqual(self.backend.messages.rowCount(), 2)

    def test_suggestion_and_initial_prompt_fill_the_draft_without_sending(self):
        self.backend.newConversation("")
        pump(300)
        self.backend.usePrompt("Help me plan a calmer day.")
        pump(200)
        self.assertEqual(self.find("messageInput").property("text"), "Help me plan a calmer day.")
        self.assertEqual(self.backend.current.messages, [])

    def test_switching_restores_each_draft_in_the_composer(self):
        field = self.find("messageInput")
        first = self.backend.activeId
        field.setProperty("text", "draft for the first")
        QMetaObject.invokeMethod(self.win, "newConversation")
        pump(300)
        self.assertEqual(field.property("text"), "")
        self.backend.switchConversation(first, "")
        pump(300)
        self.assertEqual(field.property("text"), "draft for the first")

    def test_compact_width_turns_the_history_into_a_drawer(self):
        side = self.find("sidebar")
        self.assertFalse(self.win.property("compact"))
        self.win.setWidth(760)
        pump(until=lambda: self.win.property("compact"))
        pump(500)
        self.assertLess(side.property("x"), 0)
        self.assertTrue(self.find("sidebarToggle").property("visible"))
        self.win.setProperty("sidebarOpen", True)
        pump(500)
        self.assertGreaterEqual(side.property("x"), 0)
        # the composer stays inside a short window
        self.win.setHeight(470)
        pump(400)
        comp = self.find("composer")
        bottom = comp.mapToScene(comp.boundingRect().bottomLeft()).y()
        self.assertLess(bottom, self.win.height())

    def test_model_menu_lists_auto_and_opens(self):
        menu = self.find("modelMenu")
        menu.open()
        pump(400)
        self.assertTrue(menu.property("opened"))
        menu.close()
        pump(300)


# ---------------------------------------------------------------------------
# Panel-manager adapter (shared qt_panel_bridge)
# ---------------------------------------------------------------------------
class AdapterTests(unittest.TestCase):
    def test_app_panels_uses_the_qml_chat(self):
        import app_panels
        self.assertIs(app_panels._CUSTOM_PANEL_CLASSES["chat"], friday_chat.ChatPanel)
        import settings_panel
        self.assertTrue(issubclass(friday_chat.ChatPanel, qt_panel_bridge.QmlPanelAdapter))
        self.assertTrue(issubclass(settings_panel.SettingsPanel, qt_panel_bridge.QmlPanelAdapter))

    def test_the_old_tk_chat_is_gone(self):
        self.assertFalse((ROOT / "friday_chat" / "view.py").exists())
        self.assertFalse((ROOT / "friday_chat" / "widgets.py").exists())
        import conversation_panels
        self.assertFalse(hasattr(conversation_panels, "ChatPanel"))

    def test_without_a_qt_app_it_fails_clearly(self):
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import friday_chat\n"
                "try:\n    friday_chat.ChatPanel()\n"
                "except RuntimeError as e:\n    print('ERR', e)\n") % str(ROOT)
        out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                             text=True, timeout=60).stdout
        self.assertIn("ERR Chat needs Friday's Qt app", out)

    def test_importing_the_package_does_not_import_qt(self):
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import friday_chat, qt_panel_bridge\n"
                "print('PySide6' in sys.modules)\n") % str(ROOT)
        out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                             text=True, timeout=60).stdout.strip()
        self.assertEqual(out, "False")

    def test_protocol_calls_from_another_thread_reach_the_window(self):
        QML_MESSAGES.clear()
        closed = []
        panel = friday_chat.ChatPanel(on_minimize=None, on_close=lambda: closed.append(1),
                                      bounds=(60, 40, 1000, 700),
                                      initial_content="Draft from the agent",
                                      backend=ChatBackend())
        pump(until=lambda: panel.window is not None and panel.window.isVisible())
        win = panel.window
        pump(300)
        self.assertTrue(win.property("canMinimize"))
        field = win.findChild(object, "messageInput")
        self.assertEqual(field.property("text"), "Draft from the agent")
        self.assertEqual(panel.backend.current.messages[0].role, "assistant")   # not sent

        def from_tk_thread():
            panel.set_active_panel(True)
            panel.set_friday_status("listening")
            panel.move_to_slot(100, 90, 900, 640)
            panel.use_prompt("replaced draft")
        t = threading.Thread(target=from_tk_thread)
        t.start()
        t.join()
        pump(until=lambda: win.property("fridayState") == "listening")
        pump(300)
        self.assertTrue(win.property("activePanel"))
        self.assertEqual(win.geometry().getRect(), qt_panel_bridge.to_logical(100, 90, 900, 640))
        self.assertEqual(field.property("text"), "replaced draft")
        threading.Thread(target=panel.withdraw).start()
        pump(until=lambda: not win.isVisible())
        threading.Thread(target=panel.deiconify).start()
        pump(until=win.isVisible)
        # Alt+F4 asks the manager instead of closing behind its back
        win.close()
        pump(until=lambda: closed)
        self.assertTrue(win.isVisible())
        threading.Thread(target=panel.destroy).start()
        pump(until=lambda: panel.window is None)
        self.assertFalse(panel.winfo_exists())
        self.assertEqual(QML_MESSAGES, [], "QML warnings: %r" % QML_MESSAGES)

    def test_closing_mid_reply_keeps_no_reference_and_saves_the_message(self):
        with tempfile.TemporaryDirectory() as folder:
            previous = memory._memory_dir
            memory.set_memory_dir(folder)
            try:
                backend = friday_chat.make_backend(live=False, storage=EncryptedChatStore(),
                                                   seed_demo=False)
                panel = friday_chat.ChatPanel(bounds=(60, 40, 900, 640), backend=backend)
                pump(until=lambda: panel.window is not None)
                backend.send("closed during the reply")
                identifier = backend.activeId
                threading.Thread(target=panel.destroy).start()
                pump(until=lambda: panel.window is None)
                time.sleep(0.9)
                pump(100)
                saved, _active = EncryptedChatStore().load()
                closed = next(c for c in saved if c.id == identifier)
                self.assertEqual([m.content for m in closed.messages], ["closed during the reply"])
            finally:
                memory.set_memory_dir(previous)


if __name__ == "__main__":
    unittest.main(verbosity=2)
