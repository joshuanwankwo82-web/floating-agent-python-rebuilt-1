"""Friday's docked chat for the QML IDE (ChatMixin).

Same contract as the IDE chat always had:
  * host.ask(text, on_done(ok, result, options=None))  -- one turn
  * host.register_ide_chat_notify(handler(text, options=None))
  * host.register_ide_build_status(handler(phase, status, detail))
  * host.register_ide_task_steps(handler(kind, label, status, detail, sid))
Handlers may fire on any thread; they only enqueue onto the runner's
event queue (RunMixin._post), the GUI thread applies them.

Progress messages (no task card): while Friday works a request, his
narration ("thought" events: what he's doing, what he noticed, his
approach) opens a new Friday message in the conversation, and every real
action he takes shows as a line under it -- "◷ Writing `app.js`" turning
into "✓ Wrote `app.js` — 84 lines" or "✗ Tested with `npm test` — 2
failed". Consecutive read-only actions share one line. The closing reply
(the formal summary) replaces the "thinking" bubble at the end.

`app.chat_panel` stays available for agent_tools / tests with the old
method names (_submit_text, receive_proactive_message, update_build_status,
update_task_step, use_prompt, state.messages/steps/task_title, notice).
"""
import os
import time
from dataclasses import dataclass, field
from uuid import uuid4

from .models import RowsModel

PHASES = (("frontend", "Frontend"), ("backend", "Backend"), ("storage", "Storage/Database"))
MAX_PROGRESS_LINES = 14      # per progress message; older ones fold into "N earlier"
MAX_READ_ITEMS = 3          # read-only actions listed on one merged line
WELCOME = ("A little room to think.\n\n"
           "Ask me to build, edit, or explain something in this workspace.")
FOOTER = "Enter to send · Shift + Enter for a new line"


@dataclass
class ChatState:
    messages: list = field(default_factory=list)
    pending_id: str = None
    draft: str = ""
    references: list = field(default_factory=list)
    options: list = field(default_factory=list)
    build: dict = field(default_factory=dict)
    progress: list = field(default_factory=list)   # this turn's progress messages
    progress_open: str = None                      # id of the one taking new lines
    task_title: str = ""
    task_started: float = None


class _ChatFacade:
    """What the rest of Friday calls `app.chat_panel`."""

    def __init__(self, app):
        self._app = app
        self.state = app._chat_state

    def _submit_text(self, text):
        return self._app.chat_submit(text, raw=True)

    def receive_proactive_message(self, text, options=None):
        self._app.chat_receive(text, options)

    def update_build_status(self, phase, status, detail=""):
        self._app.chat_build_status(phase, status, detail)

    def update_task_step(self, kind, label, status="in_progress", detail="", step_id=None):
        self._app.chat_task_step(kind, label, status, detail, step_id)

    def use_prompt(self, prompt):
        self._app.chat_use_prompt(prompt)

    def notice(self, text):
        self._app.chat_notice(text)

    @property
    def _last_notice(self):
        return self._app._st.get("chatNotice", "")

    def is_alive(self):
        return self._app._alive

    def _resolve_pending(self, text, ok, options=None):
        """Resolve the turn that's waiting on Friday (as the host's on_done does)."""
        if self.state.pending_id is not None:
            self._app._chat_resolve(self.state.pending_id, ok, text, options)

    def step_texts(self):
        return self._app.step_texts()

    def progress_messages(self):
        return self._app.progress_messages()


class ChatMixin:
    def _init_chat(self):
        self._chat_state = ChatState()
        self.chatModel = RowsModel(["id", "role", "text", "pending", "error",
                                    "kind", "lines", "head"], self)
        self._more_models.update({"chatModel": self.chatModel})
        self._mic_rec = None
        self._notice_timer = None
        self._active_modal = None
        self.chat_panel = _ChatFacade(self) if self.agent_controlled or self._agent_host else None
        self._set(chatVisible=self.chat_panel is not None, chatPending=False,
                  chatOptions=[], chatBuild=[], chatRefs=[], chatNotice=FOOTER,
                  chatMic=False, chatAgentLabel=self._chat_agent_label(), panelW=360,
                  chatModalOpen=False, chatModal={}, chatFeedbackOpen=False)
        self._chat_add("friday", WELCOME)
        if self.chat_panel is not None:
            self._register_chat()

    # ---- host wiring --------------------------------------------------
    def _register_chat(self):
        host = self._agent_host
        if host is None or self.chat_panel is None:
            return
        post = self._post

        def on_notify(text, options=None):
            post("call", lambda: self.chat_receive(text, options))

        def on_build(phase, status, detail=""):
            post("call", lambda: self.chat_build_status(phase, status, detail))

        def on_steps(kind, label, status, detail="", sid=None):
            post("call", lambda: self.chat_task_step(kind, label, status, detail, sid))
        for name, fn in (("register_ide_chat_notify", on_notify),
                         ("register_ide_build_status", on_build),
                         ("register_ide_task_steps", on_steps)):
            try:
                getattr(host, name)(fn)
            except (AttributeError, TypeError):
                pass

    def toggle_chat(self):
        if self.chat_panel is None:
            self.chat_panel = _ChatFacade(self)
            self._register_chat()
        self._set(chatVisible=not self._st["chatVisible"])

    def _chat_agent_label(self):
        host = self._agent_host
        if self._chat_state.pending_id if hasattr(self, "_chat_state") else False:
            return "Waiting for Friday…"
        if getattr(host, "is_preview", False):
            return "Preview · no AI service"
        return "Workspace agent" if host is not None else "Agent not connected"

    # ---- messages -----------------------------------------------------
    def _chat_add(self, role, text, pending=False, identifier=None, error=False):
        msgs = self._chat_state.messages
        head = role != "friday" or not msgs or msgs[-1]["role"] != "friday"
        rec = {"id": identifier or uuid4().hex, "role": role, "text": str(text),
               "pending": bool(pending), "error": bool(error), "kind": "message",
               "lines": [], "head": head}
        msgs.append(rec)
        self.chatModel.append(dict(rec))
        self.editorCommand.emit("chatScrollEnd", [])
        return rec

    def chat_submit(self, text, raw=False):
        """Send a turn. raw=True: exactly `text` (no reference footer)."""
        st = self._chat_state
        text = str(text or "").strip()
        if st.pending_id:
            return False
        if not raw and st.references:
            text += ("\n\nWorkspace file references (not uploads): "
                     + ", ".join(st.references))
            st.references = []
            self._set(chatRefs=[])
        if not text:
            return False
        st.stopped = False
        st.progress = []
        st.progress_open = None
        st.task_title = text.splitlines()[0][:64]
        st.task_started = time.monotonic()
        self._chat_dismiss_options()
        self._set(chatFeedbackOpen=False, chatModalOpen=False)
        # If this workspace already has Friday's private build `.txt`, log the
        # user's follow-up change/revert request inside it automatically, and
        # archive the work process into memory when the user accepts the build.
        try:
            import ide_build_notes
            if getattr(self, "root_dir", "") and ide_build_notes.read_process_file(self.root_dir):
                low = text.lower()
                accept_phrases = (
                    "looks good", "looks great", "love it", "perfect",
                    "accepted", "i accept", "keep the changes", "ship it",
                )
                if any(p in low for p in accept_phrases):
                    ide_build_notes.archive_process_to_memory(
                        self.root_dir, summary=f"User accepted build: {text}"
                    )
                else:
                    kind = "revert" if ("revert" in low or "undo" in low) else "change"
                    ide_build_notes.record_change_or_revert(self.root_dir, kind, text)
        except Exception:  # noqa: BLE001
            pass
        self._chat_add("you", text)
        ident = uuid4().hex
        st.pending_id = ident
        self._chat_add("friday", "Friday is thinking…", pending=True, identifier=ident)
        self._set(chatPending=True, chatAgentLabel=self._chat_agent_label())
        host = self._agent_host
        if host is None:
            self._chat_resolve(ident, False, "Friday's chat channel isn't available this run — "
                               "launch Friday to use the workspace agent.")
            return True
        post = self._post

        def on_done(ok, result, options=None):
            post("call", lambda: self._chat_resolve(ident, ok, result, options))
        try:
            host.ask(text, on_done)
        except Exception as exc:  # noqa: BLE001
            self._chat_resolve(ident, False, str(exc))
        return True

    def chat_stop(self):
        """Stop Friday's in-flight response in the IDE chat (the send
        button's Stop mode, or Esc). Cancels the running worker / Act
        Script and leaves the conversation ready for the next message."""
        st = self._chat_state
        ident = st.pending_id
        if not ident:
            return False
        st.stopped = True
        host = self._agent_host
        if host is not None:
            stopper = getattr(host, "stop_ask", None)
            if callable(stopper):
                try:
                    stopper()
                except Exception:  # noqa: BLE001
                    pass
        for rec in st.messages:
            if rec["id"] == ident:
                rec.update(text="Response stopped.", pending=False, error=False)
        i = self.chatModel.find("id", ident)
        if i >= 0:
            self.chatModel.update(i, text="Response stopped.", pending=False, error=False)
        st.pending_id = None
        self._progress_finish(False)
        self._set(chatPending=False, chatAgentLabel=self._chat_agent_label())
        self.chat_notice("Response stopped.")
        self.editorCommand.emit("chatScrollEnd", [])
        return True

    def _chat_resolve(self, ident, ok, text, options=None):
        st = self._chat_state
        if ident != st.pending_id:
            return
        display_text = str(text or "")
        modal_payload = None
        try:
            import ide_build_notes
            modal_payload = ide_build_notes.pop_pending_modal()
            cleaned, parsed_modal = ide_build_notes.extract_paused_as_modal(display_text)
            display_text = cleaned
            if modal_payload is None and parsed_modal is not None:
                modal_payload = parsed_modal
            elif modal_payload is not None and parsed_modal is not None:
                modal_payload.setdefault("resume_id", parsed_modal.get("resume_id", ""))
                modal_payload.setdefault("tool_name", parsed_modal.get("tool_name", ""))
        except Exception:  # noqa: BLE001
            pass

        if modal_payload is None and ok and options:
            try:
                import ide_build_notes
                modal_payload = ide_build_notes.build_pause_modal(
                    question=display_text, options=list(options)
                )
            except Exception:  # noqa: BLE001
                modal_payload = None

        for rec in st.messages:
            if rec["id"] == ident:
                rec.update(text=display_text, pending=False, error=not ok)
        i = self.chatModel.find("id", ident)
        if i >= 0:
            self.chatModel.update(i, text=display_text, pending=False, error=not ok)
        st.pending_id = None
        self._progress_finish(ok)
        self._set(chatPending=False, chatAgentLabel=self._chat_agent_label())
        if modal_payload is not None:
            self.chat_open_modal(modal_payload)
        elif ok:
            if options:
                self._chat_show_options(options)
            else:
                self._set(chatFeedbackOpen=True)
        self.editorCommand.emit("chatScrollEnd", [])

    def chat_receive(self, text, options=None):
        if not text or not self._alive:
            return
        self._chat_dismiss_options()
        self._chat_add("friday", text)
        if options:
            self._chat_show_options(options)

    def chat_use_prompt(self, prompt):
        self._chat_state.draft = str(prompt)
        self.editorCommand.emit("chatDraft", [str(prompt)])

    def chat_set_draft(self, text):
        self._chat_state.draft = str(text)

    # ---- decisions ----------------------------------------------------
    def _chat_show_options(self, options):
        self._chat_state.options = [str(o) for o in list(options)[:4]]
        self._set(chatOptions=list(self._chat_state.options))
        self.editorCommand.emit("chatScrollEnd", [])

    def _chat_dismiss_options(self):
        self._chat_state.options = []
        self._set(chatOptions=[])

    def chat_choose(self, text):
        self._chat_dismiss_options()
        self.chat_submit(str(text), raw=True)

    # ---- pop modals, Play (live preview) & post-task 👍/👎 feedback ----------
    def chat_open_modal(self, payload):
        if not isinstance(payload, dict):
            return False
        self._active_modal = dict(payload)
        self._chat_dismiss_options()
        self._set(chatFeedbackOpen=False, chatModal=dict(payload), chatModalOpen=True)
        return True

    def chat_cancel_modal(self):
        self._active_modal = None
        self._set(chatModalOpen=False)
        return True

    def chat_submit_modal(self, answers_json):
        modal = dict(self._active_modal or {})
        self._active_modal = None
        self._set(chatModalOpen=False)

        raw_str = str(answers_json or "").strip()
        human_bubble = raw_str
        forward_answer = raw_str
        try:
            import ide_build_notes
            parsed = ide_build_notes.parse_clarification_answers(raw_str)
            if parsed:
                human_bubble = ide_build_notes.format_answers_for_chat(parsed)
                if list(parsed.keys()) == ["decision"]:
                    forward_answer = parsed["decision"]
        except Exception:  # noqa: BLE001
            pass

        resume_id = str(modal.get("resume_id") or "").strip()
        tool_name = str(modal.get("tool_name") or "").strip()
        host = self._agent_host

        if resume_id and tool_name and host is not None and hasattr(host, "resume_modal"):
            st = self._chat_state
            if st.pending_id:
                return False
            st.stopped = False
            st.progress = []
            st.progress_open = None
            st.task_started = time.monotonic()
            self._chat_add("you", human_bubble)
            ident = uuid4().hex
            st.pending_id = ident
            self._chat_add("friday", "Friday is building…", pending=True, identifier=ident)
            self._set(chatPending=True, chatAgentLabel=self._chat_agent_label(),
                      chatFeedbackOpen=False)
            post = self._post

            def on_done(ok, result, options=None):
                post("call", lambda: self._chat_resolve(ident, ok, result, options))

            try:
                host.resume_modal(tool_name, resume_id, forward_answer, on_done)
            except Exception as exc:  # noqa: BLE001
                self._chat_resolve(ident, False, str(exc))
            return True

        return self.chat_submit(forward_answer or human_bubble, raw=True)

    def chat_run_program(self):
        """Play icon next to 'Review changes': launch the built project in
        the browser from its run directory ON USER CLICK ONLY."""
        try:
            import agent_tools
            if agent_tools._ide_app is self:
                msg = agent_tools.ide_launch_built_project()
                if msg:
                    self.chat_notice(msg)
                    return msg
        except Exception:  # noqa: BLE001
            pass
        opener = getattr(self, "open_in_browser", None)
        if callable(opener):
            opener()
            self.chat_notice("Opened workspace preview in browser.")
            return "Opened workspace preview in browser."
        self.chat_notice("No runnable entry found in this workspace yet.")
        return ""

    def chat_rate_task(self, liked):
        is_liked = bool(liked)
        self._set(chatFeedbackOpen=False)
        try:
            import ide_build_notes
            ctx = ide_build_notes.get_last_task_context()
            if not ctx.get("workspace_dir") and getattr(self, "root_dir", ""):
                ctx["workspace_dir"] = self.root_dir
            ide_build_notes.record_task_feedback(is_liked, ctx)
        except Exception:  # noqa: BLE001
            pass
        if is_liked:
            self.chat_notice("Liked! Saved as Friday's build preference & archived to memory.")
        else:
            self.chat_notice("Noted — Friday won't use that design style again.")
        return is_liked

    def chat_dismiss_feedback(self):
        self._set(chatFeedbackOpen=False)
        return True

    # ---- build status card ----------------------------------------------
    def chat_build_status(self, phase, status, detail=""):
        names = dict(PHASES)
        if phase not in names:
            return
        self._chat_state.build[phase] = (status, detail or "")
        rows = []
        for key, name in PHASES:
            s, d = self._chat_state.build.get(key, ("not_started", ""))
            rows.append({"key": key, "name": name, "status": s, "detail": d})
        self._set(chatBuild=rows)
        self.editorCommand.emit("chatScrollEnd", [])

    # ---- progress messages --------------------------------------------------
    def chat_task_step(self, kind, label, status="in_progress", detail="", step_id=None):
        """One progress event from Friday's work (see the module docstring):
        kind "thought" = his narration, which opens a new progress message;
        anything else = an action line under the current one (updated in
        place when the same step_id reports its outcome)."""
        if not self._alive:
            return
        st = self._chat_state
        if getattr(st, "stopped", False):
            return
        label = str(label or "").strip()
        if kind == "thought":
            if label:
                self._progress_new(label)
            return
        if not label:
            return
        sid = step_id or uuid4().hex
        for msg in reversed(st.progress):          # an outcome for a shown action?
            for line in msg["lines"]:
                if sid in line["sids"]:
                    self._progress_line_update(msg, line, sid, label, status, detail)
                    return
        msg = self._progress_current()
        lines = msg["lines"]
        last = lines[-1] if lines else None
        if kind == "read" and last is not None and last["kind"] == "read" \
                and len(last["items"]) < 12:
            last["sids"].append(sid)
            last["items"].append({"sid": sid, "label": label, "status": status})
            self._progress_render(msg)
            return
        lines.append({"sids": [sid], "kind": kind, "items": [
            {"sid": sid, "label": label, "status": status}],
            "detail": str(detail or ""), "status": status})
        self._progress_render(msg)

    def _progress_new(self, narration):
        st = self._chat_state
        msg = {"id": uuid4().hex, "narration": narration, "lines": []}
        st.progress.append(msg)
        st.progress_open = msg["id"]
        self._progress_insert(msg)
        return msg

    def _progress_current(self):
        st = self._chat_state
        for msg in st.progress:
            if msg["id"] == st.progress_open:
                return msg
        return self._progress_new("")

    def _progress_insert(self, msg):
        """Into the conversation just above the pending "thinking" bubble
        (so that bubble stays last and becomes the closing reply)."""
        st = self._chat_state
        msgs = st.messages
        at = len(msgs)
        if st.pending_id is not None:
            at = next((i for i, m in enumerate(msgs) if m["id"] == st.pending_id), at)
        head = at == 0 or msgs[at - 1]["role"] != "friday"
        rec = {"id": msg["id"], "role": "friday", "text": msg["narration"],
               "pending": False, "error": False, "kind": "progress", "lines": [],
               "head": head}
        msgs.insert(at, rec)
        self.chatModel.insert(at, dict(rec))
        if at + 1 < len(msgs) and msgs[at + 1]["role"] == "friday" and msgs[at + 1]["head"]:
            msgs[at + 1]["head"] = False               # the pending bubble below
            i = self.chatModel.find("id", msgs[at + 1]["id"])
            if i >= 0:
                self.chatModel.update(i, head=False)
        if st.pending_id is not None:
            i = self.chatModel.find("id", st.pending_id)
            if i >= 0 and self.chatModel.rows[i]["text"] == "Friday is thinking…":
                self.chatModel.update(i, text="Working on it…")
        self.editorCommand.emit("chatScrollEnd", [])

    def _progress_line_update(self, msg, line, sid, label, status, detail):
        for item in line["items"]:
            if item["sid"] == sid:
                item.update(label=label, status=status)
        if detail:
            line["detail"] = str(detail)
        states = [i["status"] for i in line["items"]]
        line["status"] = ("blocked" if "blocked" in states else
                          "in_progress" if "in_progress" in states else "done")
        self._progress_render(msg)

    @staticmethod
    def _line_text(line):
        items = line["items"]
        if line["kind"] == "read" and len(items) > 1:
            shown = [i["label"] for i in items[:MAX_READ_ITEMS]]
            more = len(items) - len(shown)
            return " · ".join(shown) + (f" · and {more} more" if more else "")
        text = items[0]["label"]
        return text + ("…" if line["status"] == "in_progress" else "")

    def _progress_render(self, msg):
        lines = msg["lines"]
        hidden = max(0, len(lines) - MAX_PROGRESS_LINES)
        rows = []
        if hidden:
            rows.append({"glyph": "···", "text": f"{hidden} earlier action"
                         + ("s" if hidden != 1 else ""), "detail": "", "status": "more"})
        for line in lines[hidden:]:
            rows.append({"glyph": {"in_progress": "◷", "done": "✓",
                                   "blocked": "✗"}.get(line["status"], "•"),
                         "text": self._line_text(line), "status": line["status"],
                         "detail": line["detail"] if line["status"] == "blocked" else
                         (line["detail"] if line["kind"] in ("run", "write") else "")})
        for rec in self._chat_state.messages:
            if rec["id"] == msg["id"]:
                rec["lines"] = rows
        i = self.chatModel.find("id", msg["id"])
        if i >= 0:
            self.chatModel.update(i, lines=[dict(r) for r in rows])
        self.editorCommand.emit("chatScrollEnd", [])

    def _progress_finish(self, ok):
        """The turn ended: no further lines join the last message; actions
        still showing as running are marked as not finished if it failed."""
        st = self._chat_state
        st.task_started = None
        st.progress_open = None
        if ok:
            return
        for msg in st.progress:
            touched = False
            for line in msg["lines"]:
                for item in line["items"]:
                    if item["status"] == "in_progress":
                        item["status"] = "blocked"
                        touched = True
                if touched:
                    line["status"] = "blocked"
            if touched:
                self._progress_render(msg)

    def progress_messages(self):
        """This turn's progress messages as plain text (tests/tools)."""
        out = []
        for msg in self._chat_state.progress:
            rec = next((m for m in self._chat_state.messages if m["id"] == msg["id"]), None)
            lines = [f"{r['glyph']}  {r['text']}" + (f" — {r['detail']}" if r["detail"] else "")
                     for r in (rec or {}).get("lines", [])]
            out.append({"narration": msg["narration"], "lines": lines})
        return out

    def step_texts(self):
        """Every narration and action line of this turn, in order, as
        'glyph  text — detail' ('»' marks Friday's narration)."""
        out = []
        for msg in self.progress_messages():
            if msg["narration"]:
                out.append("»  " + msg["narration"])
            out.extend(msg["lines"])
        return out

    # ---- references / export / notices -------------------------------------
    def chat_attach(self):
        def got(paths):
            if not paths:
                return
            if isinstance(paths, str):
                paths = [paths]
            refs, outside = [], False
            for p in paths:
                try:
                    full = self.fs.resolve(p)
                    refs.append(os.path.relpath(full, self.fs.root).replace("\\", "/"))
                except (PermissionError, ValueError):
                    outside = True
            st = self._chat_state
            st.references = list(dict.fromkeys(st.references + refs))
            self._set(chatRefs=list(st.references))
            self.chat_notice("Choose files inside the open workspace." if outside and not refs else
                             "Workspace references added. No file contents were read or uploaded.")
        self._ask("openFile", got, folder=self.root_dir, multi=True)

    def chat_clear_refs(self):
        self._chat_state.references = []
        self._set(chatRefs=[])

    def chat_export(self):
        def got(path):
            if not path:
                return
            try:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("\n\n".join(self._export_text(m)
                                         for m in self._chat_state.messages if not m["pending"]))
                self.chat_notice("Conversation exported.")
            except OSError:
                self.chat_notice("Couldn’t write that file. Choose another location.")
        self._ask("saveFile", got, folder=self.root_dir, name="Friday workspace chat.txt")

    @staticmethod
    def _export_text(m):
        body = m["text"]
        if m.get("kind") == "progress":
            lines = [f"  {r['glyph']} {r['text']}" + (f" — {r['detail']}" if r["detail"] else "")
                     for r in m.get("lines") or []]
            body = "\n".join(([body] if body else []) + lines)
        return ("You" if m["role"] == "you" else "Friday") + "\n" + body

    def chat_copy(self, text):
        self.set_clipboard(str(text))
        self.chat_notice("Reply copied.")

    def chat_notice(self, text):
        self._set(chatNotice=str(text))
        from PySide6.QtCore import QTimer
        if self._notice_timer is None:
            self._notice_timer = QTimer(self)
            self._notice_timer.setSingleShot(True)
            self._notice_timer.timeout.connect(lambda: self._set(chatNotice=FOOTER))
        self._notice_timer.start(3500)

    # ---- one-shot voice input ------------------------------------------------
    def chat_toggle_mic(self):
        from .services import chat_voice
        rec = self._mic_rec
        if rec is not None and rec.recording:
            self.chat_notice("… transcribing")
            rec.stop(lambda text, err, engine: self._post(
                "call", lambda: self._chat_mic_done(text, err)))
            return
        ok, reason = chat_voice.availability()
        if not ok:
            self.chat_notice(f"Voice input isn't ready on this machine: {reason}")
            return
        if rec is None:
            rec = self._mic_rec = chat_voice.ChatVoiceRecorder()
        started, err = rec.start()
        if not started:
            self.chat_notice(f"The microphone did not start: {err}")
            return
        self._set(chatMic=True)
        self.chat_notice(f"Recording ({chat_voice.engine_label()}) — click the mic again to stop.")

    def _chat_mic_done(self, text, err):
        self._set(chatMic=False)
        if err:
            self.chat_notice(f"I could not hear that properly: {err}")
            return
        self.chat_use_prompt(text)
        self.chat_notice("Transcribed — review and press Enter to send.")
