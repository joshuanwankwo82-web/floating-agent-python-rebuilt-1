"""The Chat panel's Python side: one QObject the QML window talks to.

It owns the conversations (friday_chat.model), saves them to Friday's
encrypted store (friday_chat.storage), runs each reply on a worker thread
through the reply handler (friday_chat.live.settings_reply_handler inside
Friday -- the same Settings -> Keys & Connect models as the voice assistant),
and keeps the model picker and the presence badge in sync with Settings
through qt_panel_bridge.events().

Everything here runs on the Qt GUI thread except the reply/handoff worker
threads, which only hold plain data and report back through queued signals.
"""
from __future__ import annotations

import os
import sys
import threading
import re
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, Qt, QUrl,
                            Property, Signal, Slot)

from . import attachments as _files
from . import imagegen as _imagegen
from .model import (Conversation, Message, ReplyError, demo_conversations,
                    demo_reply, export_text)

from .palette import CHAT_COLORS  # noqa: F401  (re-exported)

SUGGESTIONS = [
    {"icon": "sun", "title": "Plan my day", "prompt": "Help me plan a calmer day."},
    {"icon": "pen", "title": "Draft something",
     "prompt": "Help me write something clear and simple."},
    {"icon": "spark", "title": "Explore an idea",
     "prompt": "Help me explore an idea I\u2019d like to make."},
]

FAILED_REPLY = ("The reply couldn\u2019t be loaded.\n\n"
                "Check Settings \u2192 Keys & Connect and your model connection, then try again.")

_MD_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_MD_CODE_BLOCK = re.compile(r"```.*?(?:```|$)", re.S)


def speakable_text(markdown: str) -> str:
    """A reply as it should be read aloud: no Markdown symbols, links read
    as their text, code blocks skipped (announced), URLs not spelled out."""
    text = _MD_CODE_BLOCK.sub(" (code block omitted) ", markdown or "")
    text = _MD_LINK.sub(r"\1", text)
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)", "", line)
        line = re.sub(r"^\s*(?:[-*_]\s*){3,}$", "", line)        # rules
        line = line.replace("|", " ").strip()
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    text = text.replace("\u201c", "\"").replace("\u201d", "\"")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def _default_speech_worker(text):
    """Friday's own voice (overlay_speech.SpeechWorker: Piper, else the
    Windows voice) -- the same one the circle speaks with."""
    from overlay_speech import SpeechWorker
    return SpeechWorker(text, parent=None)


def speech_failure_notice(errors) -> str:
    """What to tell the user when no voice could read a reply -- with the
    actual reasons each voice gave, so it can be fixed."""
    friendly = (
        ("Kokoro voice model not found", "Kokoro: voice not downloaded (python setup_kokoro_voice.py)"),
        ("No module named 'kokoro_onnx'", "Kokoro: not installed (python setup_kokoro_voice.py)"),
        ("Kokoro: No module named 'onnxruntime'", "Kokoro: not installed (python setup_kokoro_voice.py)"),
        ("No module named 'sherpa_onnx'", "Kokoro: not installed (python setup_kokoro_voice.py)"),
        ("is too old -- run", "Kokoro: needs an update (python setup_kokoro_voice.py)"),
        ("voice model not found", "Piper: voice not downloaded (python setup_piper_voice.py)"),
        ("No module named 'piper'", "Piper: not installed (pip install piper-tts)"),
        ("No module named 'pyttsx3'", "pyttsx3: not installed (pip install pyttsx3)"),
    )
    reasons = []
    for err in errors or []:
        err = str(err).strip()
        for needle, nicer in friendly:
            if needle in err:
                err = nicer
                break
        if err and err not in reasons:
            reasons.append(err if len(err) <= 110 else err[:107] + "\u2026")
    text = "Couldn\u2019t read this aloud \u2014 no voice could start on this computer."
    if reasons:
        text += " " + "  \u2022  ".join(reasons[:3])
    return text


class _Stopped(Exception):
    """The user pressed Stop while this reply was being prepared."""


def _accepts_kw(handler, name) -> bool:
    import inspect
    try:
        params = inspect.signature(handler).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


def _accepts_cancel(handler) -> bool:
    import inspect
    try:
        params = inspect.signature(handler).parameters
    except (TypeError, ValueError):
        return False
    return "cancel_event" in params or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


AUTO_MODEL = {"id": "", "name": "Auto", "model": "Best fit from Settings",
              "status": "auto"}


def _quick_kind(path: str) -> str:
    """A kind for the chip icon before the file has been read."""
    ext = Path(path).suffix.lower()
    if ext in _files.IMAGE_EXT or ext in (".svg", ".svgz"):
        return "image"
    if ext == ".pdf":
        return "pdf"
    if ext in _files.AUDIO_EXT:
        return "audio"
    if ext in _files.VIDEO_EXT:
        return "video"
    if ext in _files.ARCHIVE_EXT:
        return "archive"
    if ext in _files.EXCEL_EXT or ext in (".csv", ".tsv", ".ods"):
        return "spreadsheet"
    if ext in _files.PPT_EXT or ext == ".odp":
        return "presentation"
    if ext in _files.CODE_EXT:
        return "code"
    return "document"


def _time_label(stamp: str) -> str:
    try:
        when = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return ""
    now = datetime.now(when.tzinfo)
    days = (now.date() - when.date()).days
    if days <= 0:
        return when.strftime("%H:%M")
    if days == 1:
        return "Yesterday"
    if days < 7:
        return when.strftime("%A")
    return when.strftime("%d %b")


_LIST_OR_BLOCK = re.compile(r"^\s*([-*+]\s|\d+[.)]\s|#|>|\||```|~~~)")


def _hard_breaks(text: str) -> str:
    """Markdown joins single newlines into one paragraph; chat replies mean
    them as line breaks. Keep them (outside code fences and list/heading/
    quote/table syntax)."""
    out, fenced = [], False
    lines = (text or "").replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (not fenced and line.strip() and nxt.strip()
                and not _LIST_OR_BLOCK.match(nxt) and not _LIST_OR_BLOCK.match(line)):
            out.append(line.rstrip() + "\u2028")   # a line break inside the paragraph
            continue
        out.append(line + "\n")
    return "".join(out).rstrip("\n")


def _reply_colors(theme_name):
    from .palette import chat_colors
    return chat_colors(theme_name)


def reply_html(text: str, theme_name=None) -> str:
    """Friday's reply (Markdown) as rich text with calm chat typography:
    paragraph spacing, modest heading sizes, tinted code blocks and links
    -- coloured for Friday's current theme (grey/black/white)."""
    if theme_name is None:
        try:
            import friday_theme
            theme_name = friday_theme.live()
        except Exception:  # noqa: BLE001
            theme_name = "grey"
    return _reply_html(text, theme_name)


@lru_cache(maxsize=512)
def _reply_html(text: str, theme_name: str) -> str:
    colors = _reply_colors(theme_name)
    from PySide6.QtGui import (QColor, QFont, QTextBlockFormat, QTextCharFormat,
                               QTextCursor, QTextDocument, QTextFormat)
    doc = QTextDocument()
    font = QFont("Segoe UI")
    font.setPixelSize(14)
    doc.setDefaultFont(font)
    doc.setMarkdown(_hard_breaks(text), QTextDocument.MarkdownDialectGitHub)
    first = doc.begin()
    block = first
    while block.isValid():
        cursor = QTextCursor(block)
        fmt = block.blockFormat()
        level = fmt.headingLevel()
        code = block.charFormat().fontFixedPitch() or fmt.hasProperty(QTextFormat.BlockCodeFence)
        if level:
            fmt.setTopMargin(0 if block == first else 8)
            fmt.setBottomMargin(6)
            cursor.select(QTextCursor.BlockUnderCursor)
            heading = QTextCharFormat()
            heading.setProperty(QTextFormat.FontSizeAdjustment, 1 if level <= 2 else 0)
            heading.setForeground(QColor(colors["text"]))
            cursor.mergeCharFormat(heading)
        elif code:
            fmt.setBackground(QColor(colors["surface"]))
            fmt.setLeftMargin(2)
            fmt.setBottomMargin(0 if block.next().isValid() and
                                block.next().charFormat().fontFixedPitch() else 10)
        elif block.textList() is not None:
            nxt = block.next()
            fmt.setBottomMargin(4 if nxt.isValid() and nxt.textList() is not None else 10)
        else:
            fmt.setBottomMargin(10)
        if not code:
            fmt.setLineHeight(130, int(QTextBlockFormat.LineHeightTypes.ProportionalHeight.value))
        if not block.next().isValid():
            fmt.setBottomMargin(0)
        cursor = QTextCursor(block)
        cursor.setBlockFormat(fmt)
        # links in the chat accent
        it = block.begin()
        while not it.atEnd():
            frag = it.fragment()
            if frag.isValid() and frag.charFormat().isAnchor():
                c = QTextCursor(doc)
                c.setPosition(frag.position())
                c.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                link = QTextCharFormat()
                link.setForeground(QColor(colors["accent_hover"]))
                link.setFontUnderline(True)
                c.mergeCharFormat(link)
            it += 1
        block = block.next()
    return doc.toHtml()


def _is_today(stamp: str) -> bool:
    return isinstance(stamp, str) and stamp.startswith(datetime.now().date().isoformat())


# ---------------------------------------------------------------------------
# List models
# ---------------------------------------------------------------------------
class ConversationModel(QAbstractListModel):
    """The sidebar list (optionally filtered by the search box)."""

    IdRole = Qt.UserRole + 1
    TitleRole = Qt.UserRole + 2
    WhenRole = Qt.UserRole + 3
    ActiveRole = Qt.UserRole + 4
    PendingRole = Qt.UserRole + 5
    PreviewRole = Qt.UserRole + 6

    def __init__(self, backend):
        super().__init__(backend)
        self._backend = backend
        self._rows: list[Conversation] = []

    def roleNames(self):
        return {self.IdRole: b"convId", self.TitleRole: b"title",
                self.WhenRole: b"when", self.ActiveRole: b"active",
                self.PendingRole: b"pending", self.PreviewRole: b"preview"}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        c = self._rows[index.row()]
        if role in (self.TitleRole, Qt.DisplayRole):
            return c.title
        if role == self.IdRole:
            return c.id
        if role == self.WhenRole:
            return _time_label(c.updated_at)
        if role == self.ActiveRole:
            return c.id == self._backend._active_id
        if role == self.PendingRole:
            return c.id in self._backend._pending
        if role == self.PreviewRole:
            last = c.messages[-1] if c.messages else None
            if last is None:
                return "No messages yet"
            text = " ".join(last.content.replace("## ", "").replace("**", "").replace("*", "").split())
            if not text and last.attachments:
                text = ", ".join(last.attachments)
            return (("You: " if last.role == "user" else "") + text)[:80]
        return None

    def sync(self, conversations, needle=""):
        needle = (needle or "").strip().lower()
        rows = [c for c in conversations
                if not needle or needle in c.title.lower()
                or any(needle in m.content.lower() for m in c.messages)]
        if [c.id for c in rows] == [c.id for c in self._rows]:
            self._rows = rows
            if rows:
                self.dataChanged.emit(self.index(0), self.index(len(rows) - 1))
            return
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def ids(self):
        return [c.id for c in self._rows]


class MessageModel(QAbstractListModel):
    """The open conversation's transcript. Appends are row inserts, so the
    QML list animates each new message in instead of rebuilding."""

    RoleRole = Qt.UserRole + 1
    ContentRole = Qt.UserRole + 2
    AttachmentsRole = Qt.UserRole + 3
    TimeRole = Qt.UserRole + 4
    LastRole = Qt.UserRole + 5
    HtmlRole = Qt.UserRole + 6
    FilesRole = Qt.UserRole + 7

    def __init__(self, parent=None):
        super().__init__(parent)
        self._messages: list[Message] = []

    def roleNames(self):
        return {self.RoleRole: b"sender", self.ContentRole: b"content",
                self.AttachmentsRole: b"attachments", self.TimeRole: b"time",
                self.LastRole: b"isLast", self.HtmlRole: b"html",
                self.FilesRole: b"files"}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._messages)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._messages):
            return None
        m = self._messages[index.row()]
        if role == self.RoleRole:
            return m.role
        if role in (self.ContentRole, Qt.DisplayRole):
            return m.content
        if role == self.AttachmentsRole:
            return list(m.attachments)
        if role == self.TimeRole:
            return _time_label(m.created_at)
        if role == self.LastRole:
            return index.row() == len(self._messages) - 1
        if role == self.HtmlRole:
            return reply_html(m.content) if m.role == "assistant" else ""
        if role == self.FilesRole:
            if m.files:
                out = []
                for f in m.files:
                    item = dict(f)
                    path = item.get("path") or ""
                    item["url"] = QUrl.fromLocalFile(path).toString() if path else ""
                    if item.get("origin") == "generated":
                        # a moved/deleted render shows its saved preview
                        item["missing"] = not (path and os.path.isfile(path))
                    out.append(item)
                return out
            return [{"id": "", "name": n, "kind": "file", "summary": "", "thumb": "",
                     "path": "", "imageCount": 0, "note": ""} for n in m.attachments]
        return None

    def restyle(self):
        """Re-render every reply for Friday's new theme."""
        if self._messages:
            self.dataChanged.emit(self.index(0), self.index(len(self._messages) - 1),
                                  [self.HtmlRole])

    def reset_to(self, messages):
        self.beginResetModel()
        self._messages = list(messages)
        self.endResetModel()

    def remove_last(self):
        n = len(self._messages)
        if not n:
            return
        self.beginRemoveRows(QModelIndex(), n - 1, n - 1)
        self._messages.pop()
        self.endRemoveRows()
        if n > 1:
            prev = self.index(n - 2)
            self.dataChanged.emit(prev, prev, [self.LastRole])

    def append(self, message):
        n = len(self._messages)
        self.beginInsertRows(QModelIndex(), n, n)
        self._messages.append(message)
        self.endInsertRows()
        if n:
            prev = self.index(n - 1)
            self.dataChanged.emit(prev, prev, [self.LastRole])


# ---------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------
class ChatBackend(QObject):
    notice = Signal(str)                 # toast text
    composerReplaced = Signal(str)       # QML sets the composer to this text
    messageAdded = Signal(str)           # "user" / "assistant" (scroll + animate)
    conversationShown = Signal()         # the transcript was swapped
    titleChanged = Signal()
    pendingChanged = Signal()
    attachmentsChanged = Signal()
    storageChanged = Signal()
    modelsChanged = Signal()
    presenceChanged = Signal()
    handoffChanged = Signal()
    emptyChanged = Signal()
    searchChanged = Signal()
    waitingChanged = Signal()
    streamingChanged = Signal()
    speakingChanged = Signal()
    imageGenerated = Signal(str)         # output path (tests / integrators)

    # cross-thread: worker -> GUI thread (queued)
    _replyReady = Signal(str, str, bool, object, str)   # id, text, failed, payloads, token
    _workStatus = Signal(str, str, str)            # id, kind, text
    _streamUpdate = Signal(str, str)               # id, full_streamed_text_so_far
    _speechDone = Signal(object)                    # a speech worker finished
    _speechThreadDone = Signal(object)              # ... and its thread exited
    _handoffDone = Signal(bool, str)
    _attachmentRead = Signal(str, object, str)   # chip id, payload, error

    def __init__(self, reply_handler=None, storage=None, handoff_handler=None,
                 seed_demo=True, image_engine=None, speech_factory=None, parent=None):
        super().__init__(parent)
        # Read-aloud (the speaker under Friday's latest reply / "Read aloud"
        # in the right-click menu): one reply at a time, Friday's voice.
        self._speech_factory = speech_factory or _default_speech_worker
        self._speech = None              # the active worker
        self._speech_workers = set()     # retained until each finishes
        self._speaking = (None, -1)      # (conversation id, message index)
        self._speech_started = False
        # The Image Generation panel's engine (friday_chat.imagegen): image
        # requests typed here are rendered by it and shown in the transcript.
        self._image = image_engine
        self._status: dict[str, tuple[str, str]] = {}   # conversation -> (kind, text)
        self._streaming: dict[str, str] = {}            # conversation -> live partial text
        self._cancels: set[threading.Event] = set()
        # conversation -> (token, cancel event) of the reply being waited on;
        # Stop drops it, so a late answer for a stopped turn is ignored.
        self._turns: dict[str, tuple[str, threading.Event]] = {}
        self._storage = storage
        self._handler = reply_handler or demo_reply
        self._is_demo = reply_handler is None
        self._settings_backed = bool(getattr(reply_handler, "_friday_settings_backed", False))
        self._handoff = handoff_handler
        self._handoff_pending = False
        self._pending: set[str] = set()
        self._drafts: dict[str, tuple[str, list[str]]] = {}
        self._attachments: list[dict] = []    # composer chips (see addAttachments)
        self._chips: dict[str, dict] = {}       # every chip still being shown
        self._payloads: dict[str, dict] = {}    # attachment id -> read contents
        self._closed = False
        self._load_warning = False
        self._can_save = storage is not None
        self._search = ""
        self._models: list[dict] = []
        self._model_id = ""
        self._presence = {"name": "", "photo": "", "initials": ""}
        self._event_links = []
        self.last_notice = ""

        self._conversations, active = self._load(seed_demo)
        self._active_id = active or self._conversations[0].id
        self._conv_model = ConversationModel(self)
        self._msg_model = MessageModel(self)
        self._conv_model.sync(self._conversations)
        self._msg_model.reset_to(self.current.messages)

        self._replyReady.connect(self._on_reply)
        self._workStatus.connect(self._on_work_status)
        self._streamUpdate.connect(self._on_stream_update)
        self._speechDone.connect(self._on_speech_finished)
        self._speechThreadDone.connect(self._release_speech_worker)
        self._handoffDone.connect(self._on_handoff)
        self._attachmentRead.connect(self._on_attachment_read)
        self.notice.connect(self._remember_notice)

        if storage is not None and hasattr(storage, "load_prefs"):
            self._model_id = str(storage.load_prefs().get("model_id") or "")
        self.refreshModels()
        self.refreshPresence()
        self._connect_events()

    # -- loading / saving ---------------------------------------------------
    def _load(self, seed_demo):
        if self._storage is not None:
            try:
                conversations, active = self._storage.load()
                if conversations:
                    return conversations, active
            except Exception:  # noqa: BLE001 -- keep unreadable history untouched
                self._storage = None
                self._can_save = False
                self._load_warning = True
                fresh = [Conversation()]
                return fresh, fresh[0].id
        conversations = demo_conversations() if seed_demo else [Conversation()]
        return conversations, conversations[0].id

    def _persist(self):
        if self._storage is None:
            return
        before = self._can_save
        try:
            self._storage.save(self._conversations, self._active_id)
            self._can_save = True
        except Exception:  # noqa: BLE001
            self._can_save = False
            if not self._closed:
                self.notice.emit("Couldn\u2019t save encrypted history. "
                                 "This session is still available.")
        if before != self._can_save:
            self.storageChanged.emit()

    def _remember_notice(self, text):
        self.last_notice = text

    @Slot()
    def announceLoadProblems(self):
        """Called by the window once it is showing."""
        if self._load_warning:
            self._load_warning = False
            self.notice.emit("History couldn\u2019t be read. Started a temporary session.")

    # -- Settings / Profile link ---------------------------------------------
    def _connect_events(self):
        try:
            import qt_panel_bridge
            hub = qt_panel_bridge.events()
        except Exception:  # noqa: BLE001
            return
        hub.profileChanged.connect(self.refreshPresence)
        hub.modelsChanged.connect(self.refreshModels)
        self._event_links = [(hub.profileChanged, self.refreshPresence),
                             (hub.modelsChanged, self.refreshModels)]

    def _disconnect_events(self):
        for signal, slot in self._event_links:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._event_links = []

    @Slot()
    def refreshPresence(self):
        """Re-read the user's name and photo from Settings -> Profile."""
        if self._closed:
            return
        name, photo = "", ""
        try:
            import user_profile
            profile = user_profile.load()
            name = user_profile.display_name(profile) or ""
            source = (profile.get("photo") or "").strip()
            if source.lower().startswith(("http://", "https://", "file:")):
                photo = source
            elif source and os.path.isfile(os.path.expanduser(source)):
                photo = QUrl.fromLocalFile(os.path.expanduser(source)).toString()
        except Exception:  # noqa: BLE001
            pass
        initials = "".join(part[0] for part in name.split()[:2]).upper()
        new = {"name": name, "photo": photo, "initials": initials}
        if new != self._presence:
            self._presence = new
            self.presenceChanged.emit()

    @Slot()
    def refreshModels(self):
        """Re-read the chat models from Settings (names, status, order)."""
        if self._closed:
            return
        models = []
        if self._settings_backed:
            try:
                from .live import chat_models
                models = chat_models()
            except Exception:  # noqa: BLE001
                models = []
        previous = self._model_id
        if previous and previous not in {m["id"] for m in models}:
            self._model_id = ""
            if self._models:       # it existed before: say why it changed
                self.notice.emit("That model was removed in Settings. "
                                 "Chat is back on Auto.")
            self._save_prefs()
        if models != self._models or previous != self._model_id:
            self._models = models
            self.modelsChanged.emit()

    def _save_prefs(self):
        if self._storage is not None and hasattr(self._storage, "save_prefs"):
            try:
                self._storage.save_prefs({"model_id": self._model_id})
            except Exception:  # noqa: BLE001
                pass

    @Slot(str)
    def selectModel(self, model_id):
        model_id = str(model_id or "")
        if model_id and model_id not in {m["id"] for m in self._models}:
            return
        if model_id == self._model_id:
            return
        self._model_id = model_id
        self._save_prefs()
        self.modelsChanged.emit()
        self.notice.emit(f"Replies now use {self.modelName}."
                         if model_id else "Replies use the best fit from your Settings models.")

    # -- properties -----------------------------------------------------------
    @property
    def current(self) -> Conversation:
        return next(c for c in self._conversations if c.id == self._active_id)

    @property
    def conversations(self):
        return list(self._conversations)

    @Property(QObject, constant=True)
    def conversationList(self):
        return self._conv_model

    @Property(QObject, constant=True)
    def messages(self):
        return self._msg_model

    @Property(str, notify=titleChanged)
    def title(self):
        return self.current.title

    @Property(str, notify=titleChanged)
    def activeId(self):
        return self._active_id

    @Property(bool, notify=emptyChanged)
    def empty(self):
        return not self.current.messages

    @Property(str, notify=emptyChanged)
    def dayLabel(self):
        msgs = self.current.messages
        return "Today" if msgs and _is_today(msgs[-1].created_at) else "Your conversation"

    @Property(bool, notify=pendingChanged)
    def pending(self):
        return self._active_id in self._pending

    @Property(bool, constant=True)
    def isDemo(self):
        return self._is_demo

    @Property(bool, constant=True)
    def isSettingsBacked(self):
        return self._settings_backed

    @Property(str, constant=True)
    def responderLabel(self):
        return ("Local UI demo" if self._is_demo else
                "Settings \u2192 Keys & Connect" if self._settings_backed else
                "Connected responder")

    @Property(str, notify=waitingChanged)
    def waitingText(self):
        status = self._status.get(self._active_id)
        if status and status[1]:
            return status[1]
        return "Preparing a sample reply\u2026" if self._is_demo else "Waiting for a reply\u2026"

    @Property(str, notify=waitingChanged)
    def waitingKind(self):
        """"image" while the Image Generation engine is rendering, else "reply"."""
        status = self._status.get(self._active_id)
        return status[0] if status else "reply"

    @Property(str, notify=streamingChanged)
    def streamingText(self):
        """Live partial assistant reply streamed over SSE while `pending` is true."""
        return self._streaming.get(self._active_id, "")

    @Slot(str, str)
    def _on_stream_update(self, identifier, full_text):
        if identifier not in self._pending:
            return
        if full_text:
            self._streaming[identifier] = full_text
        else:
            self._streaming.pop(identifier, None)
        if identifier == self._active_id:
            self.streamingChanged.emit()

    @Property(bool, constant=True)
    def canGenerateImages(self):
        return self._image is not None

    @Slot(str, str, str)
    def _on_work_status(self, identifier, kind, text):
        if identifier not in self._pending:
            return
        self._status[identifier] = (kind, text)
        if identifier == self._active_id:
            self.waitingChanged.emit()

    @Property(bool, notify=storageChanged)
    def canSave(self):
        return self._can_save

    @Property(str, notify=storageChanged)
    def storageLabel(self):
        return "Encrypted locally" if self._can_save else "Session only"

    @Property(str, notify=storageChanged)
    def privacyText(self):
        if self._is_demo:
            return ("Local UI demo \u00b7 History encrypted on this device" if self._can_save
                    else "Local UI demo \u00b7 Session only")
        if self._settings_backed:
            return ("Settings \u2192 Keys & Connect models \u00b7 Conversation history encrypted on this device"
                    if self._can_save else "Settings \u2192 Keys & Connect models \u00b7 Session only")
        return "Connected responder \u00b7 Check its data policy"

    @Property(str, constant=True)
    def aboutText(self):
        if self._is_demo:
            return ("This version uses simulated sample replies. No AI service is "
                    "connected. Attached files are still read on this device so you "
                    "can see what a model would receive.")
        if self._settings_backed:
            return ("Replies come from the chat models you set up in Settings \u2192 "
                    "Keys & Connect, picked automatically for each reply (or the model "
                    "you pick in the header first). Conversations are encrypted on this "
                    "device. Attached files and images are read on this device; "
                    "their text \u2014 and the images, for models that can see \u2014 "
                    "is sent with your message to the model that answers.")
        return ("This version uses your custom reply handler. Your integration "
                "determines which services receive messages and attached files.")

    @Property("QVariantList", notify=attachmentsChanged)
    def attachments(self):
        return [dict(c) for c in self._attachments]

    @Property(bool, notify=attachmentsChanged)
    def attachmentsBusy(self):
        return any(c["state"] == "reading" for c in self._attachments)

    @Property(int, constant=True)
    def maxAttachments(self):
        return _files.MAX_ATTACHMENTS

    @Property("QVariantList", constant=True)
    def suggestions(self):
        return list(SUGGESTIONS)

    @Property("QVariantList", notify=modelsChanged)
    def models(self):
        return [dict(AUTO_MODEL)] + [dict(m) for m in self._models]

    @Property(str, notify=modelsChanged)
    def modelId(self):
        return self._model_id

    @Property(str, notify=modelsChanged)
    def modelName(self):
        if self._model_id:
            for m in self._models:
                if m["id"] == self._model_id:
                    return m["name"]
        return "Auto" if self._models or not self._settings_backed else "No models"

    @Property(str, notify=modelsChanged)
    def modelStatus(self):
        for m in self._models:
            if m["id"] == self._model_id:
                return m["status"]
        return "auto" if self._models or not self._settings_backed else "none"

    @Property(int, notify=modelsChanged)
    def modelCount(self):
        return len(self._models)

    @Property(str, notify=presenceChanged)
    def presenceName(self):
        return self._presence["name"]

    @Property(str, notify=presenceChanged)
    def presencePhoto(self):
        return self._presence["photo"]

    @Property(str, notify=presenceChanged)
    def presenceInitials(self):
        return self._presence["initials"]

    @Property(bool, constant=True)
    def canHandoff(self):
        return self._handoff is not None

    @Property(bool, notify=handoffChanged)
    def handoffPending(self):
        return self._handoff_pending

    @Property(str, notify=searchChanged)
    def search(self):
        return self._search

    # -- sidebar ---------------------------------------------------------------
    def _resync(self):
        self._conv_model.sync(self._conversations, self._search)

    @Slot(str)
    def setSearch(self, text):
        text = str(text or "")
        if text != self._search:
            self._search = text
            self._resync()
            self.searchChanged.emit()

    def _show_current(self, draft_text=None):
        self.stopSpeaking(quiet=True)
        self._msg_model.reset_to(self.current.messages)
        text, files = self._drafts.get(self._active_id, ("", []))
        self._attachments = list(files)
        self.attachmentsChanged.emit()
        self.composerReplaced.emit(text if draft_text is None else draft_text)
        self.titleChanged.emit()
        self.emptyChanged.emit()
        self.pendingChanged.emit()
        self.waitingChanged.emit()
        self.streamingChanged.emit()
        self.conversationShown.emit()
        self._resync()

    @Slot(str, str)
    def switchConversation(self, identifier, current_draft=""):
        if identifier == self._active_id or not any(
                c.id == identifier for c in self._conversations):
            return
        self._drafts[self._active_id] = (current_draft or "", list(self._attachments))
        self._active_id = identifier
        self._show_current()
        self._persist()

    @Slot(str)
    def newConversation(self, current_draft=""):
        self._drafts[self._active_id] = (current_draft or "", list(self._attachments))
        conversation = Conversation()
        self._conversations.insert(0, conversation)
        if self._search:
            self._search = ""
            self.searchChanged.emit()
        self._active_id = conversation.id
        self._show_current()
        self._persist()

    @Slot(str)
    def deleteConversation(self, identifier):
        identifier = identifier or self._active_id
        if not any(c.id == identifier for c in self._conversations):
            return
        doomed = next(c for c in self._conversations if c.id == identifier)
        self._forget_files([f.get("id") for m in doomed.messages for f in m.files])
        self._conversations = [c for c in self._conversations if c.id != identifier]
        for chip in (self._drafts.pop(identifier, ("", []))[1]):
            self._chips.pop(chip.get("id"), None)
        self._pending.discard(identifier)
        self._streaming.pop(identifier, None)
        turn = self._turns.pop(identifier, None)
        if turn is not None:
            turn[1].set()
        if not self._conversations:
            self._conversations = [Conversation()]
        if self._active_id == identifier:
            self._active_id = self._conversations[0].id
            self._show_current()
        else:
            self._resync()
        self._persist()
        self.notice.emit("Conversation deleted.")

    # -- composer --------------------------------------------------------------
    @Slot(str)
    def usePrompt(self, prompt):
        """Put text in the composer as an unsent draft (suggestions,
        initial_content from the panel manager)."""
        self.composerReplaced.emit(str(prompt or ""))

    @Slot("QVariantList")
    def addAttachments(self, urls):
        """Attach files (paths or file: URLs) from the picker, drag-and-drop
        or paste. Each one is read on a worker thread; its chip shows
        "Reading..." until then."""
        paths = []
        for url in urls or []:
            text = url.toString() if isinstance(url, QUrl) else str(url or "")
            local = QUrl(text).toLocalFile() if text.startswith("file:") else text
            if local and local not in paths:
                paths.append(local)
        known = {c["path"] for c in self._attachments}
        paths = [p for p in paths if p not in known]
        if not paths:
            return
        room = _files.MAX_ATTACHMENTS - len(self._attachments)
        if room <= 0:
            self.notice.emit(f"You can attach up to {_files.MAX_ATTACHMENTS} files "
                             "to one message.")
            return
        if len(paths) > room:
            self.notice.emit(f"Only {room} more file" + ("s" if room != 1 else "")
                             + f" fit in one message (limit {_files.MAX_ATTACHMENTS}).")
            paths = paths[:room]
        for path in paths:
            chip = {"id": uuid4().hex, "name": Path(path).name or path, "path": path,
                    "state": "reading", "kind": _quick_kind(path),
                    "summary": "Reading\u2026", "thumb": "", "note": ""}
            self._attachments.append(chip)
            self._chips[chip["id"]] = chip
            self._read_in_background(chip["id"], path)
        self.attachmentsChanged.emit()

    def _read_in_background(self, chip_id, path):
        done = self._attachmentRead

        def worker():
            try:
                payload, error = _files.read_attachment(path), ""
            except _files.AttachmentError as exc:
                payload, error = None, str(exc)
            except Exception as exc:  # noqa: BLE001
                payload, error = None, (f"{Path(path).name} couldn't be read "
                                        f"({type(exc).__name__}).")
            try:
                done.emit(chip_id, payload, error)
            except RuntimeError:       # the window closed meanwhile
                pass

        threading.Thread(target=worker, name="Friday-Chat-ReadFile", daemon=True).start()

    @Slot(str, object, str)
    def _on_attachment_read(self, chip_id, payload, error):
        chip = self._chips.get(chip_id)
        if chip is None:
            return                      # removed while it was being read
        if payload is None:
            self._chips.pop(chip_id, None)
            for chips in [self._attachments] + [d[1] for d in self._drafts.values()]:
                if chip in chips:
                    chips.remove(chip)
            self.notice.emit(error or "That file couldn\u2019t be read.")
            self.attachmentsChanged.emit()
            return
        payload["id"] = chip_id
        self._payloads[chip_id] = payload
        chip.update(state="ready", kind=payload.get("kind", "file"),
                    summary=payload.get("summary", ""), thumb=payload.get("thumb", ""),
                    note=" ".join(payload.get("notes") or [])[:300])
        self.attachmentsChanged.emit()

    @Slot(str)
    def removeAttachment(self, key):
        """Remove a composer chip by its id (or, for old callers, its name)."""
        for chip in list(self._attachments):
            if chip["id"] == key or chip["name"] == key:
                self._attachments.remove(chip)
                self._chips.pop(chip["id"], None)
                self._payloads.pop(chip["id"], None)
                self.attachmentsChanged.emit()
                return

    @Slot()
    def clearAttachments(self):
        if self._attachments:
            for chip in self._attachments:
                self._chips.pop(chip["id"], None)
                self._payloads.pop(chip["id"], None)
            self._attachments = []
            self.attachmentsChanged.emit()

    @Slot(result=bool)
    def pasteFromClipboard(self):
        """Ctrl+V in the composer: attach copied files or a copied image
        (screenshots). Returns False when the clipboard only has text, so
        the text box pastes it normally."""
        from PySide6.QtGui import QGuiApplication
        clip = QGuiApplication.clipboard()
        data = clip.mimeData() if clip is not None else None
        if data is None:
            return False
        if data.hasUrls():
            local = [u.toLocalFile() for u in data.urls() if u.isLocalFile()]
            if local:
                self.addAttachments(local)
                return True
        if data.hasImage():
            image = clip.image()
            if image is not None and not image.isNull():
                try:
                    path = _files.save_clipboard_image(image)
                except Exception:  # noqa: BLE001
                    self.notice.emit("The pasted image couldn\u2019t be attached.")
                    return True
                self.addAttachments([path])
                return True
        return False

    @Slot(str)
    def openFile(self, path):
        """Open an attached file (from the transcript) with its default app."""
        from PySide6.QtGui import QDesktopServices
        if path and os.path.isfile(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self.notice.emit("That file isn\u2019t at its original location anymore.")

    @Slot(str)
    def openLink(self, link):
        """A link in a reply: web pages open in Friday's own Browser panel
        (a new tab); anything else (mailto:, files) goes to the OS."""
        link = str(link or "").strip()
        if not link:
            return
        friday = sys.modules.get("agent_tools")
        opener = getattr(friday, "open_in_friday_browser", None)
        if opener is not None and link.lower().startswith(("http://", "https://")):
            def go():
                msg = opener(link)
                if msg.startswith("Couldn't"):
                    self.notice.emit(msg)
            # the panel manager waits for the Qt thread -- never block it
            threading.Thread(target=go, name="ChatOpenLink", daemon=True).start()
            return
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(link))

    # -- read aloud ---------------------------------------------------------------
    @Property(int, notify=speakingChanged)
    def speakingIndex(self):
        conv, index = self._speaking
        return index if conv == self._active_id else -1

    @Slot(int)
    def speakMessage(self, index):
        """Read one of Friday's replies aloud; the same reply again stops it."""
        message = self._message_at(index)
        if message is None or message.role != "assistant":
            return
        if self._speaking == (self._active_id, int(index)):
            self.stopSpeaking()
            return
        self.stopSpeaking(quiet=True)
        text = speakable_text(message.content)
        if not text:
            self.notice.emit("There\u2019s nothing to read in this reply.")
            return
        try:
            worker = self._speech_factory(text)
        except Exception:  # noqa: BLE001
            self.notice.emit("Reading aloud isn\u2019t available on this computer.")
            return
        self._speech = worker
        self._speech_started = False
        self._speech_workers.add(worker)
        self._speaking = (self._active_id, int(index))
        worker.started_speaking.connect(self._on_speech_started)
        done = self._speechDone     # emitted from the worker thread -> queued here
        def finished(w=worker):
            try:
                done.emit(w)
            except RuntimeError:      # the window closed meanwhile
                pass
        worker.finished_speaking.connect(finished)
        released = self._speechThreadDone

        def thread_done(w=worker):
            try:
                released.emit(w)
            except RuntimeError:
                pass
        if hasattr(worker, "finished"):
            # keep the QThread referenced until run() has really returned
            worker.finished.connect(thread_done)
        worker.start()
        self.speakingChanged.emit()

    @Slot()
    def stopSpeaking(self, quiet=False):
        worker = self._speech
        self._speech = None
        if worker is not None:
            try:
                worker.request_stop()
            except Exception:  # noqa: BLE001
                pass
        if self._speaking != (None, -1):
            self._speaking = (None, -1)
            self.speakingChanged.emit()

    @Slot()
    def _on_speech_started(self):
        self._speech_started = True

    @Slot(object)
    def _release_speech_worker(self, worker):
        self._speech_workers.discard(worker)

    @Slot(object)
    def _on_speech_finished(self, worker):
        if worker is not self._speech:
            return              # stopped or replaced meanwhile
        self._speech = None
        silent = not self._speech_started
        self._speaking = (None, -1)
        self.speakingChanged.emit()
        if silent and not self._closed:
            self.notice.emit(speech_failure_notice(getattr(worker, "errors", None)))

    # -- per-message actions (the right-click menu) ----------------------------
    def _message_at(self, index):
        messages = self.current.messages
        try:
            index = int(index)
        except (TypeError, ValueError):
            return None
        return messages[index] if 0 <= index < len(messages) else None

    @Slot(int)
    def copyMessage(self, index):
        message = self._message_at(index)
        if message is None:
            return
        from PySide6.QtGui import QGuiApplication
        text = message.content
        if not text.strip() and message.attachments:
            text = ", ".join(message.attachments)
        clip = QGuiApplication.clipboard()
        if clip is not None:
            clip.setText(text)
        self.notice.emit("Message copied." if message.role == "user" else "Reply copied.")

    @Slot(int, result=bool)
    def resendMessage(self, index):
        """Send one of your earlier messages again (text only)."""
        message = self._message_at(index)
        if message is None or message.role != "user" or not message.content.strip():
            if message is not None and message.role == "user":
                self.notice.emit("Only a message with text can be sent again.")
            return False
        if self.pending:
            return False
        return self.send(message.content)

    @Slot(result=bool)
    def regenerate(self):
        """Ask again for the last reply: it is replaced by a new one."""
        conversation = self.current
        messages = conversation.messages
        if self.pending or len(messages) < 2 or messages[-1].role != "assistant" \
                or messages[-2].role != "user":
            return False
        if self._speaking[0] == conversation.id:
            self.stopSpeaking(quiet=True)
        old = messages.pop()
        self._forget_files([f.get("id", "") for f in old.files])
        self._msg_model.remove_last()
        user = messages[-1]
        self._pending.add(conversation.id)
        self._persist()
        self.pendingChanged.emit()
        self._resync()
        self._start_reply(conversation.id, user.content, [m.wire() for m in messages])
        return True

    @Slot()
    def stopReply(self):
        """Stop waiting for Friday's answer to the open conversation (the
        send arrow's Stop mode, or Esc). An image render is cancelled; a
        model call that already started is abandoned and its answer
        ignored. Your message stays, so you can edit or resend it."""
        identifier = self._active_id
        turn = self._turns.pop(identifier, None)
        if identifier not in self._pending and turn is None:
            return
        if turn is not None:
            turn[1].set()
        self._pending.discard(identifier)
        self._status.pop(identifier, None)
        self._streaming.pop(identifier, None)
        self.pendingChanged.emit()
        self.waitingChanged.emit()
        self.streamingChanged.emit()
        self._resync()
        self.notice.emit("Response stopped.")

    @Slot(str)
    def revealFile(self, path):
        """Show a file (a generated image) in the system file manager."""
        from PySide6.QtGui import QDesktopServices
        if not path or not os.path.exists(path):
            self.notice.emit("That file isn\u2019t at its original location anymore.")
            return
        folder = os.path.dirname(os.path.abspath(path))
        try:
            if sys.platform.startswith("win"):
                import subprocess
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
                return
            if sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", "-R", path])
                return
        except Exception:  # noqa: BLE001 -- fall back to opening the folder
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    @Slot(str)
    def copyPrompt(self, prompt):
        from PySide6.QtGui import QGuiApplication
        clip = QGuiApplication.clipboard()
        if clip is not None:
            clip.setText(prompt or "")
        self.notice.emit("Image prompt copied.")

    def _payload(self, attachment_id):
        """The read contents of an attached file (memory first, then the
        encrypted store). Safe to call from a worker thread."""
        if not attachment_id:
            return None
        payload = self._payloads.get(attachment_id)
        if payload is None and self._storage is not None and hasattr(
                self._storage, "load_attachment"):
            payload = self._storage.load_attachment(attachment_id)
            if payload is not None:
                self._payloads[attachment_id] = payload
        return payload

    def _save_files(self, payloads):
        storage = self._storage
        if storage is None or not hasattr(storage, "save_attachment") or not payloads:
            return

        def worker():
            for payload in payloads:
                try:
                    storage.save_attachment(payload["id"], payload)
                except Exception:  # noqa: BLE001
                    print("Friday Chat couldn't save an attached file.", file=sys.stderr)

        threading.Thread(target=worker, name="Friday-Chat-SaveFiles", daemon=True).start()

    def _forget_files(self, ids):
        ids = [i for i in ids if i]
        for attachment_id in ids:
            self._payloads.pop(attachment_id, None)
        storage = self._storage
        if storage is None or not hasattr(storage, "delete_attachment") or not ids:
            return
        threading.Thread(target=lambda: [storage.delete_attachment(i) for i in ids],
                         name="Friday-Chat-ForgetFiles", daemon=True).start()

    @Slot(str, result=bool)
    def canSend(self, text):
        ready = any(c["state"] == "ready" for c in self._attachments)
        busy = any(c["state"] == "reading" for c in self._attachments)
        return bool((text or "").strip() or ready) and not self.pending and not busy

    @Slot(str, result=bool)
    def send(self, text):
        """Send the composer text and the attached files. Returns True when
        the message was accepted (the QML clears the composer then)."""
        text = (text or "").strip()
        if not self.canSend(text):
            return False
        conversation = self.current
        was_empty = not conversation.messages
        old_title = conversation.title
        ready = [c for c in self._attachments
                 if c["state"] == "ready" and c["id"] in self._payloads]
        payloads = [self._payloads[c["id"]] for c in ready]
        message = Message("user", text, attachments=[p["name"] for p in payloads],
                          files=[_files.meta_of(p) for p in payloads])
        conversation.add(message)
        for chip in self._attachments:
            self._chips.pop(chip["id"], None)
        self._attachments = []
        self._save_files(payloads)
        self._drafts.pop(conversation.id, None)
        self.attachmentsChanged.emit()
        self._pending.add(conversation.id)
        self.composerReplaced.emit("")
        history = [m.wire() for m in conversation.messages]
        self._msg_model.append(message)
        self._persist()
        if was_empty:
            self.emptyChanged.emit()
        if old_title != conversation.title:
            self.titleChanged.emit()
        self.pendingChanged.emit()
        self._resync()
        self.messageAdded.emit("user")
        self._start_reply(conversation.id, text, history)
        return True

    def _start_reply(self, identifier, text, history):
        # The worker holds plain data and a bound signal only -- never a QML
        # object -- so closing the window mid-reply frees everything.
        handler, demo = self._handler, self._is_demo
        model_id, settings_backed = self._model_id, self._settings_backed
        ready, status = self._replyReady, self._workStatus
        stream_sig = self._streamUpdate
        resolve = self._payload
        engine = self._image
        cancel = threading.Event()
        self._cancels.add(cancel)
        cancels = self._cancels
        token = uuid4().hex
        self._turns[identifier] = (token, cancel)
        takes_cancel = _accepts_cancel(handler)
        takes_status = settings_backed and _accepts_kw(handler, "on_status")
        takes_delta = _accepts_kw(handler, "on_delta")
        stream_acc = {"buf": "", "last_emit": 0.0}

        def say(kind, line):
            try:
                status.emit(identifier, kind, line)
            except RuntimeError:
                pass

        def push_delta(chunk):
            if cancel.is_set():
                return
            if chunk is None:
                stream_acc["buf"] = ""
                stream_acc["last_emit"] = 0.0
                try:
                    stream_sig.emit(identifier, "")
                except RuntimeError:
                    pass
                return
            stream_acc["buf"] += str(chunk)
            now = time.monotonic()
            # Coalesce UI updates to ~60 fps so fast SSE streams never flood Qt.
            if now - stream_acc["last_emit"] >= 0.016:
                stream_acc["last_emit"] = now
                try:
                    stream_sig.emit(identifier, stream_acc["buf"])
                except RuntimeError:
                    pass

        def make_image(intent, lead=""):
            """Render on the Image Generation engine -> (text, failed, payloads)."""
            label = {"name": "the Image Generation engine"}

            def on_backend(name):
                label["name"] = name
                say("image", f"Generating your image with {name}\u2026")

            def progress(done, total):
                if total > 0:
                    pct = max(0, min(100, int(round(100.0 * done / total))))
                    say("image", f"Generating your image with {label['name']}\u2026 {pct}%")

            say("image", "Generating your image\u2026")
            try:
                image = engine.generate(intent.prompt, intent.aspect, progress=progress,
                                        cancel_event=cancel, on_backend=on_backend)
            except _imagegen.ImageGenerationError as error:
                return _imagegen.failure_text(str(error), intent.prompt, lead), False, []
            except Exception as error:  # noqa: BLE001
                print(f"Friday Chat image job failed ({type(error).__name__}).",
                      file=sys.stderr)
                return _imagegen.failure_text(
                    f"{type(error).__name__}: {error}", intent.prompt, lead), False, []
            try:
                payload = _files.read_attachment(image.path)
            except Exception:  # noqa: BLE001 -- still show it as a file
                payload = {"id": uuid4().hex, "name": Path(image.path).name,
                           "path": image.path, "kind": "image", "mime": "image/png",
                           "size": image.size_bytes, "summary": "Generated image",
                           "thumb": "", "text": "", "images": [], "notes": []}
            payload.update(origin="generated", prompt=image.prompt, engine=image.engine)
            payload["summary"] = " \u00b7 ".join(
                x for x in ("Generated by " + image.engine, payload.get("summary", "")) if x)
            return _imagegen.caption(image, lead), False, [payload]

        def worker():
            payloads = []
            try:
                for item in history:
                    if item.get("files"):
                        item["payloads"] = [resolve(f.get("id")) for f in item["files"]]
                intent = _imagegen.detect_image_request(text) if engine is not None else None
                if intent is not None:
                    content, failed, payloads = make_image(intent)
                    outcome = (content, failed)
                else:
                    if demo:
                        time.sleep(0.65)
                    extra = {"cancel_event": cancel} if takes_cancel else {}
                    if takes_status:
                        extra["on_status"] = lambda line: say("route", line)
                    if takes_delta:
                        extra["on_delta"] = push_delta
                    if settings_backed:
                        result = handler(text, history, model_id, **extra)
                    else:
                        result = handler(text, history, **extra)
                    if cancel.is_set():
                        raise _Stopped()
                    if not isinstance(result, str) or not result.strip():
                        raise ValueError("A reply handler must return a nonempty string")
                    outcome = (result, False)
                    if engine is not None:
                        visible, marked = _imagegen.extract_image_marker(result)
                        if marked is not None:
                            content, failed, payloads = make_image(marked, visible)
                            outcome = (content, failed)
                    if not outcome[1] and outcome[0]:
                        from .live import sanitize_chat_reply
                        outcome = (sanitize_chat_reply(outcome[0]), False)
            except ReplyError as error:
                outcome = (str(error), True)
            except _Stopped:
                outcome = ("", True)
            except Exception as error:  # noqa: BLE001
                if cancel.is_set():
                    outcome = ("", True)
                else:
                    print(f"Friday Chat responder failed ({type(error).__name__}).",
                          file=sys.stderr)
                    outcome = (FAILED_REPLY, True)
            finally:
                cancels.discard(cancel)
            try:
                ready.emit(identifier, outcome[0], outcome[1], payloads, token)
            except RuntimeError:       # the window (and backend) already closed
                pass

        threading.Thread(target=worker, name="Friday-Chat-Reply", daemon=True).start()

    @Slot(str, str, bool, object, str)
    def _on_reply(self, identifier, content, failed, payloads=None, token=""):
        turn = self._turns.get(identifier)
        if turn is None or (token and turn[0] != token):
            return          # this turn was stopped (or superseded): drop it
        del self._turns[identifier]
        self._pending.discard(identifier)
        had_status = self._status.pop(identifier, None) is not None
        had_stream = self._streaming.pop(identifier, None) is not None
        conversation = next((c for c in self._conversations if c.id == identifier), None)
        if conversation is None:
            return          # a deleted conversation must not be recreated by a late reply
        payloads = [p for p in (payloads or []) if isinstance(p, dict) and p.get("id")]
        files = []
        for payload in payloads:
            self._payloads[payload["id"]] = payload
            meta = _files.meta_of(payload)
            for key in ("origin", "prompt", "engine"):
                if payload.get(key):
                    meta[key] = str(payload[key])
            files.append(meta)
        message = Message("assistant", content, attachments=[p["name"] for p in payloads],
                          files=files)
        conversation.add(message)
        self._save_files(payloads)
        self._persist()
        if identifier == self._active_id:
            if had_status:
                self.waitingChanged.emit()
            if had_stream:
                self.streamingChanged.emit()
            self._msg_model.append(message)
            self.emptyChanged.emit()
            self.pendingChanged.emit()
            self.messageAdded.emit("assistant")
            for payload in payloads:
                self.imageGenerated.emit(payload.get("path", ""))
            if failed:
                self.notice.emit("Couldn\u2019t load a reply. Your message is still here.")
        self._resync()

    # -- actions ----------------------------------------------------------------
    @Slot(str)
    def copyText(self, text):
        from PySide6.QtGui import QGuiApplication
        clip = QGuiApplication.clipboard()
        if clip is not None:
            clip.setText(text or "")
        self.notice.emit("Reply copied.")

    @Slot(result=str)
    def exportFileName(self):
        safe = "".join(ch for ch in self.current.title if ch.isalnum() or ch in " -_").strip()
        return (safe or "conversation") + ".txt"

    @Slot(str, result=bool)
    def exportTo(self, url):
        path = QUrl(url).toLocalFile() if str(url).startswith("file:") else str(url)
        if not path:
            return False
        if not path.lower().endswith(".txt"):
            path += ".txt"
        try:
            Path(path).write_text(export_text(self.current), encoding="utf-8")
        except OSError:
            self.notice.emit("Couldn\u2019t write that file. Try a different location.")
            return False
        self.notice.emit("Conversation exported.")
        return True

    @Slot(str)
    def handoffToIde(self, draft=""):
        """Move a snapshot of this conversation into the IDE's coding chat."""
        if self._handoff is None or self._handoff_pending:
            return
        conversation = self.current
        history = [m.wire() for m in conversation.messages]
        draft = (draft or "").strip()
        if not history and not draft:
            self.notice.emit("Start a conversation before moving it to the IDE.")
            return
        self._handoff_pending = True
        self.handoffChanged.emit()
        self.notice.emit("Moving this conversation to the IDE\u2026")
        handler, title, done = self._handoff, conversation.title, self._handoffDone
        resolve = self._payload

        def worker():
            try:
                for item in history:
                    if item.get("files"):
                        item["payloads"] = [resolve(f.get("id")) for f in item["files"]]
                outcome = (True, str(handler(title, history, draft)))
            except Exception:  # noqa: BLE001
                outcome = (False, "Couldn't open the IDE or transfer this "
                                  "conversation. Try again.")
            try:
                done.emit(*outcome)
            except RuntimeError:
                pass

        threading.Thread(target=worker, name="Friday-Chat-IDE-Handoff", daemon=True).start()

    @Slot(bool, str)
    def _on_handoff(self, ok, message):
        self._handoff_pending = False
        self.handoffChanged.emit()
        self.notice.emit(message)

    @Slot(str)
    def openSettings(self, page):
        """Standalone path for "Manage models" (inside Friday the panel
        host routes this through the panel manager instead)."""
        import friday_chat
        threading.Thread(target=lambda: friday_chat._open_settings_page(page or "keys"),
                         name="Friday-Chat-OpenSettings", daemon=True).start()

    @Slot()
    def voiceUnavailable(self):
        self.notice.emit("Voice input isn\u2019t connected to this panel yet. "
                         "Talk to Friday\u2019s circle instead.")

    @Slot()
    def speechUnavailable(self):
        self.notice.emit("Spoken replies aren\u2019t connected to this panel yet.")

    # -- lifecycle ----------------------------------------------------------------
    @Slot()
    def shutdown(self):
        if self._closed:
            return
        self._persist()
        self._closed = True
        for cancel in list(self._cancels):
            cancel.set()
        self._turns.clear()
        self.stopSpeaking(quiet=True)
        for worker in list(self._speech_workers):
            # a still-running QThread must not be destroyed with the window
            try:
                worker.request_stop()
                if hasattr(worker, "wait"):
                    worker.wait(2500)
            except Exception:  # noqa: BLE001
                pass
        self._disconnect_events()
