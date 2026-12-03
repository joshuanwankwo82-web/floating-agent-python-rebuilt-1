"""IDE chat mic (QML IDE): click to record -> click to stop -> transcript
lands editable in the composer; Enter (existing flow) sends it. Backends
are faked through chat_voice's sealed injection points -- no mic needed.
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _qt import T
from friday_ide import core
from friday_ide.services import chat_voice

t = T("idemic")
app, W = t.app, t.W
BLUE = "#3b82f6"


def click(item):
    pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos)
    t.pump(0.25)


def composer():
    return t.find("chatComposer")


def body(t):
    app._set(chatVisible=True); t.pump(0.4)
    mic = t.find("chatMic")
    t.chk("mic button built", mic is not None and mic.isVisible())

    # ---- composer cosmetics: blue focus glow, a real blinking caret ----
    frame = t.find("chatComposerFrame")
    click(composer())
    caret = t.find("chatCaret")
    t.chk("blinking text cursor configured", caret is not None and caret.width() >= 2
          and caret.isVisible(), caret.width() if caret else None)
    t.chk("cursor is accent blue", caret is not None and caret.property("color").name() == BLUE)
    t.chk("click border glows blue", frame.property("glow").name() == BLUE,
          frame.property("glow").name())
    t.pump(0.4)
    t.chk("focus keeps glow", composer().hasActiveFocus() and frame.property("glow").name() == BLUE)
    app.open_file(f"{W}/notes.txt"); app.focus_editor(); t.pump(0.3)
    t.chk("unfocused border returns", not composer().hasActiveFocus()
          and frame.property("glow").name() == core.C["border"].lower(), frame.property("glow").name())
    panel = t.find("chatPanel")
    speaker = [it for it in t.items()
               if it.metaObject().className().startswith("IconButton") and panel.isAncestorOf(it)
               and ("speak" in (it.property("tip") or "").lower() or it.property("icon") == "speaker")]
    t.chk("speaker button removed", not speaker)

    # ---- happy path with a fake recorder ----
    class _FakeRec:
        def __init__(self, wav_path):
            self.error = None
            self.wav_path = wav_path

        def start(self):
            return True

        def stop(self, join_timeout=1.0):
            with open(self.wav_path, "wb") as fh:
                fh.write(b"RIFFfake")

    fake = chat_voice.ChatVoiceRecorder(
        audio_source_factory=lambda path: _FakeRec(path),
        transcriber=lambda p: ("make a hello world script", None))
    app._mic_rec = fake
    avail_orig = chat_voice.availability
    chat_voice.availability = lambda: (True, "")
    try:
        click(t.find("chatMic"))
        t.chk("recording starts on first click", fake.recording)
        t.chk("recording notice shown", "Recording" in app._st["chatNotice"], app._st["chatNotice"])
        t.chk("mic button turns blue while recording",
              t.find("chatMic").property("iconColor").name() == BLUE)
        click(t.find("chatMic"))                     # second click: stop + transcribe
        got = t.wait_for(lambda: "hello world" in composer().property("text"), 5)
        t.chk("transcript lands editable in composer", got, composer().property("text"))
        t.chk("send enabled once text present", t.find("chatSend").property("can") is True)
        t.chk("mic back to normal after transcribing", not app._st["chatMic"]
              and t.find("chatMic").property("iconColor").name() != BLUE)
    finally:
        chat_voice.availability = avail_orig

    # ---- unavailable stack reports honestly ----
    chat_voice.availability = lambda: (False, "no microphone here sir")
    built = []
    real_cls = chat_voice.ChatVoiceRecorder

    def boom(**kw):
        built.append(True)
        raise AssertionError("recorder must not be built when unavailable")
    app._mic_rec = None
    chat_voice.ChatVoiceRecorder = boom
    try:
        click(t.find("chatMic"))
        t.chk("no recorder built when stack unavailable", not built)
        t.chk("honest unavailable message posted", "no microphone here sir" in app._st["chatNotice"],
              app._st["chatNotice"])
    finally:
        chat_voice.availability = avail_orig
        chat_voice.ChatVoiceRecorder = real_cls


t.run(body)
