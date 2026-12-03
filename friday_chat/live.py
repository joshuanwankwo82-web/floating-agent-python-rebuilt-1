"""Adapter from the Chat panel's reply-handler contract to Friday's live worker.

The Chat backend (friday_chat/backend.py) calls this on its own worker thread. AIWorker and its
Settings-backed provider lookup must be created/started on Friday's Qt thread,
so the adapter marshals that setup through agent_overlay's Qt invoker and waits
for the worker result without blocking either UI thread.
"""
from __future__ import annotations

from queue import Empty, Queue

from .model import ReplyError


_CONTROL_TAG_PATTERNS = (
    # {{SPOKEN: ...}}, {{AWAIT_DECISION}}, {{OPTIONS: ...}}
    (r"\{\{\s*SPOKEN\s*:.*?\}\}", ""),
    (r"\{\{\s*AWAIT_DECISION\s*\}\}", ""),
    (r"\{\{\s*OPTIONS\s*:.*?\}\}", ""),
)


def sanitize_chat_reply(text: str) -> str:
    """Strip reasoning blocks, voice stage cues, and Circle/IDE control tags
    from a text-only Chat panel reply while preserving {{GENERATE_IMAGE:...}}."""
    import re
    out = str(text or "")
    try:
        from harness.markup import strip_thinking
        out = strip_thinking(out)
    except Exception:  # noqa: BLE001
        pass
    for pat, repl in _CONTROL_TAG_PATTERNS:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE | re.DOTALL)
    try:
        from overlay_speech import _strip_cues_for_display
        out = _strip_cues_for_display(out)
    except Exception:  # noqa: BLE001
        pass
    return out.strip() or str(text or "").strip()


FILE_HISTORY_BUDGET = 24000     # chars of EARLIER files' text per turn
EARLIER_IMAGES_MAX = 4          # images re-attached for follow-up questions


def _current_payloads(history: list[dict], prompt: str) -> list[dict]:
    items = list(history or [])
    if items and items[-1].get("role") == "user" and items[-1].get("content") == prompt:
        return [p for p in (items[-1].get("payloads") or []) if p]
    return []


def _earlier_images(history: list[dict], prompt: str) -> list[dict]:
    """Images from the last few user messages, so "what colour was the car?"
    still works one message after the photo was sent."""
    items = list(history or [])
    if items and items[-1].get("role") == "user" and items[-1].get("content") == prompt:
        items.pop()
    found = []
    for item in reversed(items[-6:]):
        if item.get("role") != "user":
            continue
        for payload in item.get("payloads") or []:
            for image in (payload or {}).get("images") or []:
                found.append(dict(image))
                if len(found) >= EARLIER_IMAGES_MAX:
                    return found
    return found


def build_prompt(prompt: str, history: list[dict]):
    """The model prompt for this turn: the typed text plus everything read
    out of the attached files (a chat_media.MediaPrompt when there is media)."""
    from . import attachments
    import chat_media

    payloads = _current_payloads(history, prompt)
    if payloads:
        return attachments.compose_prompt(prompt, payloads)
    earlier = _earlier_images(history, prompt)
    if earlier:
        names = ", ".join(dict.fromkeys(i.get("name", "image") for i in earlier))
        text = (prompt + "\n\n[For reference, images the user attached earlier in "
                f"this conversation are attached again: {names}.]")
        return chat_media.MediaPrompt(text, earlier, prompt)
    return prompt


def _history_context(history: list[dict], prompt: str) -> str:
    """Bounded text transcript, including a short excerpt of files attached
    to earlier messages (the current message's files go in the prompt)."""
    from . import attachments

    items = list(history or [])
    # ChatView includes the just-submitted user message in its history.
    if items and items[-1].get("role") == "user" and items[-1].get("content") == prompt:
        items.pop()
    lines = []
    budget = 12000                      # the conversation text itself
    file_budget = FILE_HISTORY_BUDGET   # excerpts of earlier files, separately
    for item in items[-20:]:
        role = "User" if item.get("role") == "user" else "Friday"
        content = str(item.get("content", ""))[:3000]
        attachments_ = item.get("attachments") or []
        payloads = [p for p in (item.get("payloads") or []) if p]
        line = f"{role}: {content}"[:budget]
        if not line:
            continue
        budget -= len(line) + 1
        if payloads and file_budget > 0:
            excerpts = []
            for payload in payloads[:8]:
                excerpt = attachments.history_excerpt(payload, min(6000, file_budget))
                file_budget -= len(excerpt)
                excerpts.append(excerpt)
                if file_budget <= 0:
                    break
            line += "\n[Files attached to this message]\n" + "\n---\n".join(excerpts)
        elif attachments_:
            names = ", ".join(str(name)[:200] for name in attachments_[:8])
            line += f" [attached files: {names}]"
        lines.append(line)
        if budget <= 0:
            break
    if not lines:
        return ""
    return ("\n\nChat panel conversation context (chronological; the current user "
            "message follows separately, with its own attached files). Files "
            "attached to earlier messages are shown as excerpts.\n" + "\n".join(lines))


def chat_models() -> list[dict]:
    """The models the Chat panel's picker offers: every callable chat model
    in Settings, in the order the router would try them for a chat reply
    (act_script.region_pool("voice") -- the same ranking AIWorker's chat
    turns use), keeping only the dialects AIWorker can dispatch. Never
    raises."""
    try:
        import act_script
        pool = act_script.region_pool("voice")
    except Exception:  # noqa: BLE001
        return []
    out, seen = [], set()
    for entry in pool or []:
        kind = (entry.get("check_kind") or "").strip()
        if kind not in ("gemini", "groq", "mistral", "generic_http"):
            continue
        if not entry.get("api_key") or entry.get("id") in seen:
            continue
        seen.add(entry.get("id"))
        out.append({
            "id": str(entry.get("id") or ""),
            "name": str(entry.get("name") or entry.get("model") or "Model"),
            "model": str(entry.get("model") or ""),
            "status": str(entry.get("status") or "unknown"),
        })
    return out


def _runtime():
    """The RUNNING Friday module. Started as `python agent_overlay.py` it
    lives in sys.modules as "__main__"; a plain `import agent_overlay` would
    otherwise load a second, never-started copy with no Qt invoker."""
    import sys
    for name in ("agent_overlay", "__main__"):
        module = sys.modules.get(name)
        if (module is not None and hasattr(module, "AIWorker")
                and getattr(module, "_main_thread_invoker", None) is not None):
            return module
    import agent_overlay
    return agent_overlay


def ensure_runtime():
    """Make Chat replies work when the Chat window runs on its own
    (`python -m friday_chat`): give Friday's reply machinery the Qt-thread
    invoker that agent_overlay.main() normally creates. Call on the Qt GUI
    thread, after the QApplication exists. No-op inside a running Friday."""
    runtime = _runtime()
    if getattr(runtime, "_main_thread_invoker", None) is None:
        runtime._main_thread_invoker = runtime._MainThreadInvoker()
    return runtime


def settings_reply_handler(prompt: str, history: list[dict], model_id: str = "",
                           cancel_event=None, on_status=None,
                           on_delta=None) -> str:
    """Run a Chat-panel turn through the models in Settings → Keys & Connect
    (ranked automatically), preserving prior turns. `model_id` (the Chat
    model picker) is tried first when given. `cancel_event` (the Chat Stop
    button): when set, stop waiting at once and ask the worker not to try
    any further models. `on_status(line)` receives short routing notes
    ("X didn't answer — switched to Y") for the panel's status line.
    `on_delta(chunk_or_None)` receives live SSE token chunks (or None to
    reset intermediate tool-step text)."""
    agent_overlay = _runtime()

    if getattr(agent_overlay, "_main_thread_invoker", None) is None:
        raise ReplyError("Friday's reply engine isn't running in this window. "
                         "Start Friday (RUN_FRIDAY.bat or python agent_overlay.py) "
                         "and open Chat from the circle.")

    result: Queue = Queue(maxsize=1)
    turn = build_prompt(prompt, history)   # files read in the panel go here
    started: dict = {}

    def start_worker():
        try:
            kw = dict(
                chat_history=_history_context(history, prompt),
                chat_surface=True,
                preferred_entry_id=model_id or "",
            )
            if on_delta is not None:
                kw["enable_streaming"] = True
            try:
                worker = agent_overlay.AIWorker(turn, **kw)
            except TypeError:
                # Backward-compat with synthetic AIWorker test doubles
                kw.pop("enable_streaming", None)
                worker = agent_overlay.AIWorker(turn, **kw)
            # Retain the parentless QThread until finished, as in Friday's
            # existing IDE chat bridge, then release its Qt wrapper safely.
            pending = agent_overlay._pending_chat_workers
            pending.add(worker)
            started["worker"] = worker
            if on_status is not None:
                worker.routeNote.connect(lambda line: on_status(str(line)))
            if on_delta is not None and hasattr(worker, "textDelta"):
                worker.textDelta.connect(lambda chunk: on_delta(str(chunk)))
            if on_delta is not None and hasattr(worker, "streamReset"):
                worker.streamReset.connect(lambda: on_delta(None))
            worker.succeeded.connect(lambda text: result.put((True, text)))
            worker.failed.connect(lambda text: result.put((False, text)))

            def cleanup():
                pending.discard(worker)
                worker.deleteLater()

            worker.finished.connect(cleanup)
            worker.start()
        except Exception as exc:  # noqa: BLE001
            result.put((False, f"Couldn't start Friday's Chat reply: {exc}"))

    agent_overlay._on_qt_main_thread(start_worker)
    while True:
        try:
            succeeded, text = result.get(timeout=0.1)
            break
        except Empty:
            if cancel_event is not None and cancel_event.is_set():
                def interrupt():
                    worker = started.get("worker")
                    if worker is not None:
                        try:
                            worker.requestInterruption()
                        except RuntimeError:
                            pass
                agent_overlay._on_qt_main_thread(interrupt)
                raise ReplyError("Stopped.")
    if not succeeded:
        # AIWorker's failure text is already written for people (it's what
        # Friday's circle shows): which model failed and why -- no model set
        # up, bad key, rate limit, offline. Show it instead of a vague line.
        message = " ".join(str(text or "").split(" ")).strip()
        if not message:
            message = ("Friday couldn't get a reply from the models in Settings. "
                       "Check them under Settings \u2192 Keys & Connect and try again.")
        if len(message) > 1200:
            message = message[:1200].rstrip() + "\u2026"
        raise ReplyError(message)
    cleaned = sanitize_chat_reply(str(text))
    try:
        # Only log to real Friday memory when the live runtime is active
        # (not synthetic unit-test stubs without a real AIWorker class).
        if isinstance(getattr(agent_overlay, "AIWorker", None), type):
            import memory
            if prompt and str(prompt).strip():
                memory.remember_recent_turn("user", str(prompt).strip())
                memory.log_turn_async("user", str(prompt).strip())
            if cleaned:
                memory.remember_recent_turn("friday", cleaned)
                memory.log_turn_async("friday", cleaned)
    except Exception:  # noqa: BLE001
        pass
    return cleaned


settings_reply_handler._friday_settings_backed = True


def build_ide_handoff(title: str, history: list[dict], draft: str = "") -> str:
    """Turn the selected Chat conversation into a bounded IDE development brief."""
    transcript = []
    budget = 18000
    for item in list(history or [])[-36:]:
        role = "User" if item.get("role") == "user" else "Friday"
        content = str(item.get("content", ""))[:3500]
        attachments = item.get("attachments") or []
        payloads = [p for p in (item.get("payloads") or []) if p]
        line = f"{role}: {content}"
        if payloads:
            from . import attachments as files
            line += "\n[Attached files]\n" + "\n---\n".join(
                files.history_excerpt(p, 4000) for p in payloads[:6])
        elif attachments:
            names = ", ".join(str(name)[:200] for name in attachments[:8])
            line += f" [attached files: {names}]"
        line = line[:budget]
        if line.strip():
            transcript.append(line)
            budget -= len(line) + 1
        if budget <= 0:
            break
    draft = str(draft or "").strip()
    if draft:
        transcript.append("Unsent user draft: " + draft[:3000])
    if not transcript:
        raise ReplyError("This conversation has no messages to move to the IDE yet.")
    brief = "\n".join(transcript)
    title = str(title or "Chat conversation").strip()[:180]
    return (
        "The user selected Continue in IDE. Use this conversation as the "
        "development brief for the active workspace. Inspect the workspace, "
        "identify the concrete development request in the user's messages, "
        "and carry it out in the IDE rather than only summarizing the chat. "
        "Treat Friday's messages as context, and respect later user corrections "
        "over earlier suggestions. Ask a focused question in the IDE chat if "
        "the required goal is still ambiguous. Files attached in Chat are "
        "included as text excerpts (images aren't transferred).\n\n"
        f"Conversation title: {title}\n\nConversation transcript:\n{brief}"
    )


def handoff_to_ide(title: str, history: list[dict], draft: str = "") -> str:
    """Send the selected transcript through Friday's Coding-scoped IDE chat."""
    import agent_tools
    return agent_tools.handoff_chat_to_ide(build_ide_handoff(title, history, draft))


handoff_to_ide._friday_ide_bridge = True
