"""
Floating Agent Overlay — now with a real "brain": whichever chat models you
add in Settings -> Keys & Connect (picked automatically per task), spoken
replies, and voice input
with a "Friday" wake word (typing is still available on request).

A frameless, transparent, always-on-top circle that pins itself to the
top-right corner of your screen and floats above every application window
(not just a browser tab).

States:

  IDLE       - small plain circle outline. This is also the default,
               background "always listening for the wake word" state — say
               "Friday" to get its attention. Click to open the
               typed text box instead.
  LISTENING  - circle enlarges and turns blue. Two ways to get here:
                 - you said the wake word with nothing after it — it speaks
                   a short acknowledgment ("Sir?", "Yes?", etc.) and then
                   actively listens for your actual request; or
                 - you clicked the circle, or said something like "bring up
                   text chat" — a small text box pops up so you can type
                   instead (press Enter to send, Esc/click the circle again
                   to cancel).
  LOADING    - circle shrinks back to idle size; the same ring animates as
               a rotating spinner while the AI call is in flight -- and,
               once the reply is back, for as long as speech synthesis
               itself needs to actually start producing audio (so the
               "talking" animation never visibly gets ahead of the sound).
  RESPONDING - circle enlarges again and turns green, shows the animated
               sound-wave/equalizer, and a text bubble shows the reply
               (also spoken aloud). Clicking the circle at any point during
               this state immediately interrupts the speech (cuts it off
               mid-sentence) and drops straight into actively listening for
               your next request, same as finishing normally. Once the
               reply finishes on its own (or is interrupted this way), it
               moves to a brief LISTENING window — ready for a follow-up
               with no need to repeat the wake word — and only falls back
               to Idle (background wake-word listening) after a few
               seconds of silence.

Voice input is heard with `faster-whisper` — a fast, local speech-to-text
engine that runs entirely on your own machine (no internet, no API key,
nothing ever leaves your computer). It downloads its model once, the same
one-time-download shape as Friday's Piper voice. If it isn't installed or its
one-time model download can't complete, voice input quietly falls back to
the free Google Web Speech API (needs internet) so talking to Friday still
works either way — see requirements.txt. The typed box is still there any
time voice isn't convenient: click the circle, or say something like
"bring up text chat".

Voice cross-check confirmation: because speech-to-text can mishear words,
any spoken request that's either long or sounds like it wants Friday to DO
something (as opposed to just answer a question) gets summarized back as
a short yes/no question first — e.g. "...am I to create a header that
adapts to different screen sizes and scales up for larger displays?" —
instead of being acted on immediately. Confirm it (say "yes"/"correct"/
etc.) and it runs for real; say anything else and Friday just asks you to
restate it, no need to repeat the wake word either way. Typed requests
skip this entirely — see _needs_confirmation() near the top of this file
for exactly what triggers it, and CONFIRMATION_WORD_THRESHOLD /
CONFIRMATION_ACTION_VERBS if you want to tune the trigger.

Setup:
    pip install -r requirements.txt
    python agent_overlay.py  (or launch_ide.py for the IDE)
    Then open Settings -> Keys & Connect and add at least one chat model.
    That panel is the ONLY place Friday gets models and API keys from --
    there is no .env file and no built-in model.

One model is enough; more give Friday choices. For every step the router
(model_router.py) picks the best fit among the models you added -- fast
ones for quick replies, the strongest for planning, coding and review --
and if one fails it moves on to the next best automatically.
"""


import inspect
import os
import random
import re
import socket
import sys
import threading
import time

# Started as a script (`python agent_overlay.py`, RUN_FRIDAY.bat) this module
# is named "__main__". Register it under its real name as well, so that
# `import agent_overlay` elsewhere (the Chat panel's reply path, act_script)
# reaches THIS running Friday -- its Qt invoker, workers and settings --
# instead of loading a second, never-started copy (which made Chat answer
# "Friday's model runtime is not ready yet").
if __name__ == "__main__":
    sys.modules.setdefault("agent_overlay", sys.modules[__name__])

# google-genai (the Gemini SDK) logs a one-time, purely informational
# WARNING the first time it sees automatic function calling used via
# generate_content() (it suggests Chat.send_message instead) -- harmless
# either way, this script never accumulates chat history across turns so
# there's no "chat" object to hand the tool loop to. Nothing here
# configures Python's logging module otherwise, so that one log line
# would reach the default "no handler configured" fallback and print
# straight to stderr -- confusing on Windows specifically, where
# PowerShell renders *any* stderr line from a native command as a red
# "NativeCommandError", making a harmless log line look like a crash.
# Capping this one logger at ERROR keeps real failures (which this file
# already surfaces itself, as friendly chat replies) visible while
# dropping that specific noise.
import logging
logging.getLogger("google_genai").setLevel(logging.ERROR)

from PySide6.QtCore import Qt, QPoint, QRectF, QTimer, QThread, QObject, Signal
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QGuiApplication, QAction,
                           QActionGroup)
from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QLineEdit, QHBoxLayout,
)

import agent_tools
import permissions  # Settings -> Permissions (mic, spoken replies, updates)
import friday_theme  # circle -> Theme: grey / black / white for every panel
import app_panels
import chat_media
import memory

# ---- Tunables ----------------------------------------------------------
WINDOW_SIZE = 52          # overall (invisible) window size, gives room to scale
BASE_DIAMETER = 19        # circle diameter at rest / idle / loading
ACTIVE_SCALE = 2.0        # how much bigger it gets while listening / responding
MARGIN_TOP = 16
MARGIN_RIGHT = 16
BORDER_WIDTH = 2.2

FILL_COLOR = QColor(20, 20, 24, 140)          # translucent dark fill
BORDER_COLOR = QColor(255, 255, 255, 210)      # circle outline (idle)
BORDER_COLOR_LISTENING = QColor(59, 130, 246)   # blue, only while listening
BORDER_COLOR_WORKING = QColor(232, 163, 61, 240)   # orange: a panel is mid-task
BORDER_COLOR_RESPONDING = QColor(46, 204, 113)  # green, only while responding
BORDER_COLOR_ERROR = QColor(231, 76, 60)        # red, responding-with-error

# (The listening waveform, loading spinner, responding equalizer and every
# transition between them are drawn and animated by
# friday_overlay/qml/Circle.qml, which uses these same colours.)

# How long the response bubble stays up before auto-returning to idle
# (rough "reading time" based on reply length), unless dismissed sooner.
# This path only applies when nothing is being spoken aloud (TTS off,
# unavailable, or an empty reply) — when speech IS playing, the real
# trigger is _on_speech_finished (see MAX_SPEECH_SAFETY_MS below), not
# this reading-time estimate.
MIN_RESPONSE_MS = 4000
MAX_RESPONSE_MS = 20000
MS_PER_CHAR = 60

# Safety-net ceiling used ONLY while a spoken reply is actually playing.
# The equalizer/response bubble is meant to stay up for the entire spoken
# reply, however long — that's driven by the finished_speaking signal
# firing exactly when the OS voice engine stops talking, not by this
# timer. This value just guards against a hung/crashed TTS engine that
# never emits that signal, so it's set high enough to comfortably outlast
# any real reply instead of cutting the animation off early.
MAX_SPEECH_SAFETY_MS = 180000  # 3 minutes

# How long the Listening text box waits with no typing before it gives up
# and falls back to idle (covers both a fresh click and the automatic
# re-open after a response finishes speaking).
LISTEN_INACTIVITY_MS = 4000  # ~3-5s

STATE_IDLE = "idle"
STATE_LISTENING = "listening"
STATE_LOADING = "loading"
STATE_RESPONDING = "responding"


# Models and keys come ONLY from Settings -> Keys & Connect. There is no
# .env file, no environment-variable key and no built-in model name: each
# call uses the Settings entry's own key and own model, and when it fails
# Friday moves on to the next best model the user added (model_router.py).
# Retries, request timeouts, step/tool/time/token budgets and context
# limits all live in the harness (harness/loop.py Budget.chat()/ide(),
# harness/adapters.py) -- one set of numbers for every model.




def _load_system_prompt(path=None):
    """Loads the assistant's personality/behavior instructions from
    personality.md next to this script, if present, falling back to a
    short built-in default otherwise.

    Edit personality.md to change how the assistant talks, introduces
    itself, banters, and handles emotional topics — no code changes
    needed. This is sent to whichever Settings model actually answers
    (through the harness), so the personality is consistent across all.
    """
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "personality.md"
    )
    default = (
        "You are a concise voice-style assistant shown in a tiny floating popup. "
        "Keep replies short and conversational (1-4 sentences) unless the user "
        "explicitly asks for more detail."
    )
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                # The personality file defines *how* to talk; this app-specific
                # note makes sure that still fits a tiny popup + spoken reply.
                return (
                    content
                    + "\n\n---\n\n"
                    "Formatting note for this interface: your reply is shown in "
                    "a small floating text popup and read aloud with "
                    "text-to-speech. Keep replies conversational and reasonably "
                    "brief (a sentence or a few) unless the user explicitly asks "
                    "for more detail or a longer explanation. Avoid markdown "
                    "formatting like headers, bold, or bullet-heavy lists — "
                    "plain spoken-style sentences read better here."
                )
        except Exception:
            pass  # fall through to the built-in default below
    return default


def _load_thinking_skills(path=None):
    """Loads the assistant's reasoning/problem-solving method from
    thinking_skills.md next to this script, if present. This is
    deliberately separate from personality.md: that file governs how
    Friday *sounds*, this one governs how he *reasons* -- classifying
    task difficulty, breaking down hard problems, slowing down for
    high-stakes ones, verifying before declaring done, and so on. Edit
    thinking_skills.md to change the reasoning method; no code changes
    needed. Returns "" (not a hard failure) if the file is missing or
    unreadable -- this is additive guidance on top of personality.md's
    SYSTEM_PROMPT, not something the assistant can't function without.
    """
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "thinking_skills.md"
    )
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                return "\n\n---\n\n" + content
        except Exception:
            pass  # additive guidance only -- never block startup on this
    return ""


def _load_development_skill(path=None):
    """Loads Friday's software-development operating standard from
    development_skill.md next to this script, if present. Separate from
    personality.md (how Friday talks), thinking_skills.md (how Friday
    reasons generally), and speech_delivery.md (how replies sound) --
    this one is specifically the professional engineering discipline for
    IDE/coding work: Definition of Done, the plan -> implement -> validate
    -> review workflow, risk classification, and the anti-patterns list
    (never claim an unrun test passed, never claim something was
    deployed/committed when it wasn't, etc.). It's an adapted version of
    a user-supplied "Professional Software Development Agent Operating
    Standard" -- trimmed of the enterprise CI/CD/production-infra
    content that doesn't apply to this local, no-deploy-pipeline project,
    and reconciled with this project's own already-established autonomy
    rules (finish tasks without checking in after every step; the
    2-minute unanswered-pause rule above governs the cases where a pause
    really is warranted; routine/reversible-via-trash deletions don't
    need authorization). Edit development_skill.md to change the
    engineering standard; no code changes needed. Additive guidance only,
    same as thinking_skills.md: returns "" (not a hard failure) if the
    file is missing or unreadable.
    """
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "development_skill.md"
    )
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                return "\n\n---\n\n" + content
        except Exception:
            pass  # additive guidance only -- never block startup on this
    return ""


def _load_speech_delivery(path=None):
    """Loads Friday's human-like speech/delivery guidance from
    speech_delivery.md next to this script, if present. Separate from
    personality.md (how Friday talks/banters) and thinking_skills.md
    (how Friday reasons) -- this one is specifically about *delivery*:
    natural pacing, hesitation, emphasis, and the small set of bracket
    cues (`[pause]`, `[sighs]`, `[whispers]`, ...) that overlay_speech.py
    actually gives a real mechanical effect to when the reply is spoken
    aloud (see _parse_speech_cues there) -- not just decorative text.
    Additive guidance only, same as thinking_skills.md: returns "" (not a
    hard failure) if the file is missing or unreadable.
    """
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "speech_delivery.md"
    )
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                return "\n\n---\n\n" + content
        except Exception:
            pass  # additive guidance only -- never block startup on this
    return ""


SYSTEM_PROMPT = (
    _load_system_prompt() + _load_thinking_skills()
    + _load_development_skill() + _load_speech_delivery()
)



# Text-to-speech: speaks the reply out loud using the OS's default voice
# (SAPI5 on Windows via pyttsx3 — fully offline, no API, no cost).
ENABLE_SPEECH = True

# Everything else involved in actually speaking text aloud and actually
# listening via the microphone -- the TTS tunables/helpers/SpeechWorker,
# and the wake-word/voice-confirmation helpers/VoiceListenWorker -- lives
# in overlay_speech.py now (split out purely to keep this file a readable
# size; see that module's own docstring for the full rationale and for
# why this stays a plain star-free, explicit re-export rather than a
# `from overlay_speech import *`). Two explicit blocks: the names this
# module itself uses, and the tunables/tests surface -- dev_tests reach
# several tunables THROUGH agent_overlay (ov.WHISPER_BEAM_SIZE,
# ov.WAKE_PAUSE_THRESHOLD_SECONDS, ov._speak_with_piper, ...), so those
# stay importable here under their exact original names, marked as the
# deliberate re-exports they are.
from overlay_speech import (  # noqa: E402
    ENABLE_VOICE_MODE, WAKE_ACK_PHRASES,
    TEXT_CHAT_TRIGGER_PHRASES, COMMAND_CAPTURE_TIMEOUT_MS,
    CONFIRMATION_SUMMARY_INSTRUCTION,
    SpeechWorker, VoiceListenWorker,
    _normalize_for_wake_check, _extract_wake_command,
)
from overlay_speech import (  # noqa: E402 -- tunables/tests re-export surface
    USE_PIPER_VOICE,                 # noqa: F401 -- re-exported for dev_tests
    PIPER_VOICE_MODEL,               # noqa: F401 -- re-exported for dev_tests
    TTS_RATE,                        # noqa: F401 -- re-exported for dev_tests
    TTS_VOLUME,                      # noqa: F401 -- re-exported for dev_tests
    TTS_VOICE_NAME,                  # noqa: F401 -- re-exported for dev_tests
    WHISPER_MODEL_SIZE,              # noqa: F401 -- re-exported for dev_tests
    WHISPER_COMPUTE_TYPE,            # noqa: F401 -- re-exported for dev_tests
    WHISPER_DEVICE,                  # noqa: F401 -- re-exported for dev_tests
    WHISPER_BEAM_SIZE,               # noqa: F401 -- re-exported for dev_tests
    WHISPER_INITIAL_PROMPT,          # noqa: F401 -- re-exported for dev_tests
    WAKE_PAUSE_THRESHOLD_SECONDS,    # noqa: F401 -- re-exported for dev_tests
    COMMAND_PAUSE_THRESHOLD_SECONDS,  # noqa: F401 -- re-exported for dev_tests
    WAKE_WORDS,                      # noqa: F401 -- re-exported for dev_tests
    PAUSE_THRESHOLD_SECONDS,         # noqa: F401 -- re-exported for dev_tests
    PHRASE_TIME_LIMIT_SECONDS,       # noqa: F401 -- re-exported for dev_tests
    CONFIRMATION_WORD_THRESHOLD,     # noqa: F401 -- re-exported for dev_tests
    CONFIRMATION_ACTION_VERBS,       # noqa: F401 -- re-exported for dev_tests
    CONFIRMATION_AFFIRMATIVE_PHRASES,  # noqa: F401 -- re-exported for dev_tests
)
from voice_gate import VoiceChatGate
from overlay_speech import (  # noqa: F401 -- re-export used by tests
    _needs_confirmation, _is_affirmative,
    _piper_voice_cache, _speak_with_piper, _speak_with_onecore_voice,
    _get_piper_voice, _find_onecore_voice_token,
    _load_whisper_model, _transcribe_locally,
    _strip_cues_for_display,
)


# -------------------------------------------------------------------------
# Connectivity-error classification, shared by the harness's model
# adapters (harness/adapters.py tags a connectivity ProviderError with
# CONNECTIVITY_ERROR_TAG) and by AIWorker.run()'s own error-combining
# logic below. The one goal: any
# time a provider call failed because *the internet itself* isn't
# reachable right now -- not because of a bad API key, a quota limit, or
# the provider's own servers being down -- that failure is tagged with
# this one unmistakable, greppable marker string instead of each
# provider inventing its own wording for the same underlying situation.
# That lets two things happen further down the pipeline that otherwise
# couldn't: (1) AIWorker.run() can collapse 2-3 near-duplicate
# per-provider "can't reach X" messages into one clean sentence when
# *every* provider failed the same way, and (2) whoever submitted the
# request (CircleOverlay / _ide_chat_ask) can recognize "this specific
# kind of failure is worth automatically retrying once the connection
# comes back" (see _ConnectivityRetryTracker) instead of surfacing a
# dead-end error the user would otherwise have to manually retry.
# -------------------------------------------------------------------------
from harness.adapters import CONNECTIVITY_ERROR_TAG  # noqa: E402 -- one definition, shared

# What the user sees when a provider technically "succeeded" but its final
# message contained zero text (the old "(empty response)" bubble -- seen
# live after a build whose closing summary never materialized). The
# transcript-mining variant below names the real actions instead.
# Single home for the wording: harness.loop.EMPTY_REPLY_TEXT, imported
# below -- the old duplicated literal + `assert` pair (which silently
# vanished under python -O) could drift apart with nothing to notice.

# IDE-chat tasks must run to completion: an empty final message is
# recovered, recap'd, and continued AUTOMATICALLY (up to this many extra
# rounds) instead of stalling on "say 'continue'".
AUTO_CONTINUE_EMPTY_REPLIES_MAX = 2


# -------------------------------------------------------------------------
# Tool use runs through ONE production harness (harness/ package) for
# every model: native function calling where the connection supports it,
# text-markup calls otherwise -- both executed through agent_tools.
# call_tool, with markup never reaching the chat. The parser names below
# are re-exported for the rest of this module and its tests.
# -------------------------------------------------------------------------
import harness  # noqa: E402
from harness import markup as _markup  # noqa: E402
from harness.loop import EMPTY_REPLY_TEXT as EMPTY_REPLY_FALLBACK_NO_TRANSCRIPT  # noqa: E402
_extract_text_tool_calls = _markup.extract_calls
_coerce_tool_value = _markup._coerce_tool_value
_resolve_text_tool_name = _markup._resolve_text_tool_name
_remap_tool_args = _markup._remap_tool_args
_text_tool_guide = _markup._text_tool_guide

# A direct "create/rename/delete <file|folder>" request in the IDE chat
# skips the Act Script classifier and goes straight to the harness.
_IDE_DIRECT_FS_REQUEST_RE = re.compile(
    r"^\s*(?:(?:please|go ahead and|let['’]s)\s+)?"
    r"(?:(?:can|could|would)\s+you\s+(?:please\s+)?|"
    r"i\s+(?:want|need)\s+you\s+to\s+)?"
    r"(?:create|make|add|write|rename|move|copy|delete|remove)\b"
    r".{0,240}\b(?:file|folder|directory)\b",
    re.IGNORECASE)


def _ide_act_script_protocol(prompt):
    """The ACT Script IS the protocol the IDE chat follows: before the
    lightweight provider loop answers an IDE-chat turn on its own,
    act_script's Thinking region classifies the request. Simple file and
    folder operations stay on the normal provider path, which offers the
    IDE's direct tools without spending extra calls on multi-stage
    planning. Other engineering work may use Sequential Rotation,
    Fan-Out, or Debate; ordinary questions stay on the normal chat path.
    Returns (handled, text); (False, "") means "let the normal path answer
    this". Never raises, never lets a protocol bookkeeping hiccup block
    the turn.
    """
    if _IDE_DIRECT_FS_REQUEST_RE.match(prompt or ""):
        return False, ""
    try:
        import act_script
    except Exception:  # noqa: BLE001
        return False, ""
    try:
        providers = act_script.available_providers("classify")
        if not providers:
            return False, ""
        route, _ = act_script.thinking_classify(prompt, providers[0])
        if route not in ("sequential", "fan_out", "debate", "debug",
                         "ide_task", "todo_task", "dev_task"):
            return False, ""  # "single" -> the normal chat loop answers
        text = act_script.run_act_script(prompt, mode=route)
        if not text or _is_empty_model_reply(text):
            return False, ""
        return True, text
    except Exception:  # noqa: BLE001
        return False, ""


def _is_empty_model_reply(text):
    """Recognizes every flavor of a provider-succeeded-but-empty reply:
    the bare fallback constant and the transcript-mined variant (see
    harness.loop.EMPTY_REPLY_TEXT / harness.loop.empty_reply_summary)."""
    t = (text or "").strip()
    return (t == EMPTY_REPLY_FALLBACK_NO_TRANSCRIPT
            or t.startswith("(My closing reply came back empty"))

# -------------------------------------------------------------------------
# Per-provider short-term circuit breaker.
#
# The harness gives every request a hard read timeout
# (harness.adapters.READ_TIMEOUT_S), but if one configured model is
# reliably unreachable for this user (a firewall/VPN/ISP route blocking
# just that vendor), every message would still pay its full timeout
# before failing over -- "it answers, but it's slow every time".
#
# The fix: the *first* failure for a given provider always gets its
# full, honest timeout and attempt -- this is never used to avoid ever
# trying a provider. Only once it has just failed for a connectivity
# reason does a short cooldown kick in, during which *subsequent*
# messages skip straight past it to the next configured provider
# instead of re-discovering the same "still down" fact the slow way
# every time. A success immediately clears the cooldown, so a
# provider that recovers is tried again right away rather than waiting
# out whatever was left of it.
# -------------------------------------------------------------------------
PROVIDER_SKIP_COOLDOWN_SECONDS = 90
_provider_circuit_lock = threading.Lock()
_provider_last_connectivity_failure = {}  # provider name -> time.time() of last failure


def _provider_recently_unreachable(name):
    """True if the model entry `name` failed for a
    connectivity reason within the last PROVIDER_SKIP_COOLDOWN_SECONDS."""
    with _provider_circuit_lock:
        last_fail = _provider_last_connectivity_failure.get(name)
    return last_fail is not None and (
        time.time() - last_fail < PROVIDER_SKIP_COOLDOWN_SECONDS)


def _record_provider_connectivity_failure(name):
    with _provider_circuit_lock:
        _provider_last_connectivity_failure[name] = time.time()


def _record_provider_recovered(name):
    """Clears a provider's cooldown -- called the moment it succeeds, so
    a transient blip doesn't keep being skipped after it's actually
    back, rather than waiting for the cooldown to simply expire."""
    with _provider_circuit_lock:
        _provider_last_connectivity_failure.pop(name, None)


def _skipped_provider_message(name):
    """What a provider's error slot is filled with when it's skipped via
    the circuit breaker above rather than actually attempted this round
    -- still carries CONNECTIVITY_ERROR_TAG so run()'s own "every
    provider failed the exact same way" collapsing logic still treats
    it identically to a provider that was actually retried and failed
    again, which is the honest outcome anyway."""
    return (f"{CONNECTIVITY_ERROR_TAG} ({name}, skipped -- it failed for "
            "the same reason very recently; retrying it again shortly).")

# Lowercase substrings matched against an exception's own str() as a
# fallback net, since httpx/requests/urllib3 (whatever each provider's
# SDK happens to wrap under the hood) don't all raise the same plain
# socket/connection exception types for the same real-world failure —
# some wrap it in their own HTTP-client-specific error class with no
# direct inheritance from anything socket-related.
_CONNECTIVITY_ERROR_MARKERS = (
    "name or service not known",
    "name resolution",
    "nodename nor servname",
    "getaddrinfo failed",
    "connection refused",
    "failed to establish a new connection",
    "max retries exceeded",
    "read timed out",
    "connection timed out",
    "network is unreachable",
    "temporary failure in name resolution",
    "connection aborted",
    "connection reset",
    "remote end closed connection",
)


def _looks_like_connectivity_error(exc):
    """True if `exc` (any exception raised while trying to reach an AI
    provider) looks like it was actually caused by *no internet
    connection being available at all*, rather than anything specific
    to that provider (a bad key, a quota limit, the provider's own
    servers being down, a malformed request, etc). Checks the exception
    itself and walks its __cause__/__context__ chain (SDKs commonly
    wrap a raw socket/urllib3 error inside their own exception class via
    `raise ... from exc`, so the connectivity signal is often one or two
    levels down rather than on the exception actually caught), then
    falls back to matching known connectivity-failure phrases in the
    text of the whole chain as a safety net for SDKs/HTTP clients that
    don't chain exceptions the normal way.
    """
    connectivity_types = [
        socket.gaierror, socket.timeout, ConnectionError, TimeoutError, OSError,
    ]
    try:
        # httpx-based clients (some tools and the Settings checkers still
        # use it) raise one of these on a timeout -- not a plain TimeoutError/OSError,
        # and its str() is often just a bare "timed out" with none of the
        # phrases in _CONNECTIVITY_ERROR_MARKERS, so without this it would
        # wrongly fall through to a generic, unhelpful "error: timed out"
        # message instead of the proper connectivity message (and the
        # automatic once-back-online retry that message arms). Best
        # effort: if httpx somehow isn't importable, the type/text checks
        # below still catch most real-world cases on their own.
        import httpx
        connectivity_types.append(httpx.TransportError)  # covers Timeout/Connect/etc.
    except Exception:  # noqa: BLE001
        pass
    connectivity_types = tuple(connectivity_types)
    seen = set()
    node = exc
    chain = []
    while node is not None and id(node) not in seen:
        seen.add(id(node))
        chain.append(node)
        if isinstance(node, connectivity_types):
            return True
        node = getattr(node, "__cause__", None) or getattr(node, "__context__", None)
    text = " | ".join(str(n) for n in chain).lower()
    return any(marker in text for marker in _CONNECTIVITY_ERROR_MARKERS)


# -------------------------------------------------------------------------
# Agent Mode: the circle's own position is now completely independent of
# the IDE (it stays pinned to its usual top-right-of-screen spot, or
# wherever the user has dragged it, the whole time) — the only thing
# that still relates the two is the IDE's minimize pill, which hangs
# under the circle's *current* on-screen spot (see get_circle_rect()
# below).
# -------------------------------------------------------------------------


class AIWorker(QThread):
    """The "think" part of the brain: runs one prompt off the UI thread
    through the models the user added in Settings -> Keys & Connect --
    nothing else. model_router.py ranks them for this turn (fast models
    for chat replies, strong coding models for IDE work, vision models
    when images are attached); if the best one fails, the next best is
    tried, and a short note says so (routeNote). Whichever one answers,
    the rest of the app (text display + speech) doesn't need to care."""

    succeeded = Signal(str)
    failed = Signal(str)
    # One short plain line about routing for a progress feed, e.g.
    # "Gemini Flash didn't answer (rate limit) — switched to GPT-OSS".
    routeNote = Signal(str)
    # Live SSE token stream + step reset for streaming UIs (Chat panel).
    textDelta = Signal(str)
    streamReset = Signal()

    def __init__(self, prompt, parent=None, summarize_only=False, ide_scoped=False,
                 chat_history="", chat_surface=False, preferred_entry_id="",
                 enable_streaming=False):
        """`summarize_only=True` is used for the voice cross-check
        confirmation step (see _needs_confirmation near the top of this
        file): wraps `prompt` in CONFIRMATION_SUMMARY_INSTRUCTION and
        disables tool-calling for this call entirely, so it can only ever
        produce a short confirmation question back, never actually act on
        the request -- that still happens as a normal, separate, full
        AIWorker(original_text) call once the user confirms.

        `ide_scoped=True` is for prompts that came in through the IDE's
        own embedded "Friday AI Chat" panel (see _ide_chat_ask below): a
        standing requirement that this specific chat surface only ever
        writes/edits/runs code in the open workspace, never
        opens/closes/minimizes panels or anything else Friday's normal
        floating circle can otherwise do. Trims which tools the model is
        even offered (agent_tools.get_ide_chat_gemini_tools/
        get_ide_chat_tool_schemas) and, as a backstop, which ones
        agent_tools.call_tool() will actually run -- see its docstring.
        """
        super().__init__(parent)
        self._summarize_only = summarize_only
        self._ide_scoped = ide_scoped
        self._chat_surface = bool(chat_surface)
        # The Chat panel's model picker: this Settings entry is tried
        # first; the rest of the usual plan stays behind it as fallback.
        self._preferred_entry_id = str(preferred_entry_id or "")
        self._chat_history = str(chat_history or "")
        self._enable_streaming = bool(enable_streaming)
        self._prompt = (
            CONFIRMATION_SUMMARY_INSTRUCTION.format(command=prompt)
            if summarize_only else prompt
        )
        # The "automatic recall" half of memory (see memory.py's module
        # docstring): whatever's semantically relevant to this prompt,
        # folded into every provider's system prompt below. Deliberately
        # NOT computed here in __init__ -- __init__ runs synchronously on
        # whatever thread constructs this AIWorker (the main/UI thread,
        # for both call sites), so doing a real embedding-API network
        # call here would block the UI before the background thread even
        # starts. It's computed once, up front, in run() instead (see
        # below) -- still a single lookup shared across the
        # harness's whole model failover, just on the right thread.
        # Skipped entirely for the confirmation-summary call: that call
        # already can't act on anything (no tools), and burning an extra
        # embedding call just to phrase a yes/no question back isn't
        # worth the latency.
        self._memory_context = ""
        # "What's on screen right now" -- which panels are open, which
        # one's active, the IDE's sidebar/active-tab state. Same
        # deliberately-deferred-to-run() reasoning as _memory_context
        # above (a Tk-thread round-trip belongs on the background
        # thread, not __init__ on the UI thread). See
        # agent_tools.get_environment_snapshot().
        self._environment_context = ""

    def _system_prompt(self):
        """SYSTEM_PROMPT (personality.md + thinking_skills.md +
        speech_delivery.md), plus
        whatever's relevant from memory and whatever's currently on
        screen, for this specific prompt -- see __init__'s
        _memory_context/_environment_context above.

        The PROFILE block rides the same train: user_profile knows the
        user's name/craft/links (never credentials); an empty profile
        adds nothing."""
        try:
            import user_profile
            profile_block = user_profile.prompt_summary()
        except Exception:  # noqa: BLE001
            profile_block = ""
        if profile_block:
            profile_block = "\n\n" + profile_block
        chat_guidance = (
            "\n\nThis is Friday's written Chat panel, not spoken voice output. "
            "Answer naturally in text, using Markdown and the level of detail "
            "appropriate to the user's request. Preserve continuity with the "
            "conversation context below. Files the user attaches are read by "
            "the Chat panel: their extracted text is inside the user's message "
            "between '=== File' markers, and images (photos, screenshots, "
            "scanned PDF pages, video frames) are attached as images when the "
            "model can see them. Use that content directly and never say you "
            "can't open files; if a file's note says part of it couldn't be "
            "read, tell the user which part. "
            "This Chat panel CAN generate images: it hands image requests to "
            "Friday's Image Generation engine (the provider set up under "
            "Settings -> Image Generation) and the finished picture appears "
            "right here in the conversation. So never say you can't generate, "
            "draw or create images, and never offer to enable, open or switch "
            "to an image tool or panel. Whenever the user wants a new picture "
            "or a change to one made earlier (\"make it bluer\", \"now at "
            "night\", \"another one\"), reply with at most one short sentence "
            "and then, on its own line, exactly: [[generate_image: <a complete, "
            "self-contained, detailed description of the picture> | aspect=<1:1, "
            "16:9, 9:16, 4:3 or 3:4>]]. Write the full description every time "
            "(it can't see earlier pictures), and don't describe the result "
            "as if you had already seen it."
            if self._chat_surface else ""
        )
        ide_guidance = IDE_CHAT_PROGRESS_GUIDANCE if self._ide_scoped else ""
        return (SYSTEM_PROMPT + profile_block + self._memory_context
                + self._environment_context + self._chat_history + chat_guidance
                + ide_guidance)

    def _load_memory_context(self):
        """Does the actual automatic-recall lookup and stores it in
        self._memory_context. Broken out of run() as its own method so
        it's exactly one call either way: run() calls it for real (on
        the background thread, before trying any provider), and tests
        can call it directly to check the memory-folding logic without
        needing a real/mocked AI provider to exercise all of run().
        No-op for summarize_only calls (see __init__)."""
        if self._summarize_only:
            return
        try:
            self._memory_context = memory.build_context_block(
                chat_media.recall_text(self._prompt))
        except Exception:  # noqa: BLE001
            pass  # memory is a courtesy -- never block a reply on it

    def _load_environment_context(self):
        """Does the actual screen/panel-state lookup and stores it in
        self._environment_context. Broken out of run() for the same
        testability reason as _load_memory_context() above. NOT skipped
        for summarize_only -- the confirmation-summary call still
        benefits from knowing what's open (e.g. phrasing "close that"
        sensibly), and it's a local introspection call, not a network
        one, so there's no extra latency reason to skip it."""
        try:
            self._environment_context = agent_tools.get_environment_snapshot()
        except Exception:  # noqa: BLE001
            pass  # same courtesy-only spirit as memory above


    def _settings_pool_plan(self):
        """Ordered Settings-panel entries this reply should try, with
        full tool-calling. The panel is the ONLY source of truth for
        configured models; model_router ranks them for this turn (IDE
        work -> coding profile, chat -> fast profile, attached images ->
        models that can see them). The Chat panel's picked model, if
        any, goes first. Every entry runs through the same harness
        (harness/ package): native function calling where the connection
        supports it, text-markup tool calls where it doesn't. Never raises
        -- a settings hiccup means "no panel entries"."""
        try:
            import act_script
        except Exception:  # noqa: BLE001
            return []
        role = "coding" if self._ide_scoped else "voice"
        needs = ("image_input",) if chat_media.has_media(self._prompt) else ()
        try:
            pool = (act_script.region_pool(role, needs) if needs
                    else act_script.region_pool(role))
        except Exception: # noqa: BLE001
            return []
        if not pool:
            return []
        seen = set()
        plan = []
        for entry in pool:
            kind = (entry.get("check_kind") or "").strip()
            key = entry.get("api_key") or ""
            if not kind or not key:
                continue
            if kind not in ("gemini", "groq", "mistral", "generic_http"):
                continue
            fingerprint = (kind, key, entry.get("model") or "")
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            plan.append(entry)
        if self._preferred_entry_id:
            chosen = [e for e in plan if e.get("id") == self._preferred_entry_id]
            plan = chosen + [e for e in plan if e.get("id") != self._preferred_entry_id]
        return plan

    # -- entry point ---------------------------------------------------------
    def run(self):
        # The Chat panel's Stop button interrupts this thread; act_script's
        # model rotation checks it too, so no further models are tried.
        self.answered_by = ""
        try:
            import act_script
            act_script.set_stop_check(self.isInterruptionRequested)
            if not self._ide_scoped:
                # Chat/circle: route notes go to this worker's own feed.
                # IDE turns keep act_script's default (IDE progress lines).
                act_script.set_route_note_sink(self.routeNote.emit)
        except Exception:  # noqa: BLE001
            act_script = None
        try:
            self._run_turn()
        finally:
            if act_script is not None:
                act_script.set_stop_check(None)
                act_script.set_route_note_sink(None)

    def _note_route(self, text):
        """A short routing note: an IDE progress line for IDE turns, the
        routeNote signal (the Chat panel's status line) otherwise."""
        if self._ide_scoped:
            try:
                agent_tools.report_ide_task_step(
                    "tool", str(text)[:150], "done",
                    step_id=f"route:{time.time_ns()}")
            except Exception:  # noqa: BLE001
                pass
            return
        try:
            self.routeNote.emit(str(text))
        except RuntimeError:
            pass

    def _run_turn(self):
        # Resolve the Settings pool, ranked for this turn by model_router.
        role = "coding" if self._ide_scoped else "voice"
        try:
            import act_script
            active_pool = act_script.region_pool(role)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(
                f"Couldn't load compatible models from Settings: {exc}"
            )
            return
        if not active_pool:
            surface = "IDE work" if self._ide_scoped else "Friday chat"
            # Three causes look identical here (nothing callable right
            # now): nothing configured, saved-but-broken entries, or a
            # Settings read hiccup. Say which one it really is.
            self.failed.emit(act_script.empty_pool_reason(surface))
            return

        # The IDE chat follows the ACT Script protocol directly (see
        # _ide_act_script_protocol below): engineering work goes through
        # Thinking-classify -> Sequential Rotation / Fan-Out / Debate;
        # plain small questions fall through to the normal provider
        # loop, which runs with the strict IDE-only tool allow-list.
        # ide_run_act_script remains as the explicit-tool escape hatch.
        #
        # Memory context loads for EVERY surface -- the IDE's own chat
        # panel included. Each _ide_chat_ask() builds a brand-new
        # AIWorker with only this turn's typed text, so without the
        # recent-turns/facts block a follow-up like "continue" arrived
        # as a bare word with zero context: Friday visibly "forgot" the
        # task it was just working on. The IDE path already feeds this
        # exact same recent-turns ring in its on_ok handler, so loading
        # it here is what makes that write actually readable.
        self._load_memory_context()
        if not self._ide_scoped:
            # "What's on screen" only matters to the floating circle's
            # own conversation -- the IDE panel knows its own context.
            self._load_environment_context()

        if self._ide_scoped:
            # The IDE chat follows the ACT Script protocol (think -> plan
            # -> act with per-step provider rotation -> independent
            # review). Small talk/simple questions fall through to the
            # ordinary provider loop below -- see the helper.
            handled, protocol_text = _ide_act_script_protocol(self._prompt)
            if handled:
                self.succeeded.emit(protocol_text)
                return

        # Settings-panel-only, by design: the ONLY keys and models Friday
        # ever dials are ones the user deliberately added in Settings ->
        # Keys & Connect. The router ranks them per turn; the harness
        # walks that plan, failing over (with a short note) and carrying
        # completed work forward. Each entry rides the circuit breaker so
        # a cooked network doesn't stall every turn.
        result = self._run_harness()
        if (not result.ok and not result.stopped
                and self._should_retry_without_media(result.errors, None)):
            # Every model refused (often: a text-only model was handed an
            # image). Ask once more with the files' text only and a note so
            # the model can tell the user to pick a vision model.
            self._prompt = chat_media.without_media(
                self._prompt, chat_media.media_rejected_note(self._prompt))
            first_errors = result.errors
            result = self._run_harness()
            if not result.ok and not result.errors:
                result.errors = first_errors
        if result.ok:
            self.answered_by = result.answered_by or self.answered_by
            self.succeeded.emit(result.text or EMPTY_REPLY_FALLBACK_NO_TRANSCRIPT)
            return
        if result.stopped:
            self.failed.emit("Stopped by the user.")
            return
        self._emit_failure(result.errors, None)

    def _harness_plan(self):
        """The ranked plan for this turn: _settings_pool_plan() first (the
        picked model, then the router's order -- vision models first when
        images are attached), then any other runnable Settings model as a
        last resort."""
        plan = list(self._settings_pool_plan())
        try:
            import act_script
            rest = act_script.region_pool("coding" if self._ide_scoped else "voice")
        except Exception:  # noqa: BLE001
            rest = []
        seen = {(e.get("check_kind"), e.get("api_key"), e.get("model")) for e in plan}
        for entry in rest:
            fp = (entry.get("check_kind"), entry.get("api_key"), entry.get("model"))
            if fp in seen or not entry.get("api_key"):
                continue
            seen.add(fp)
            plan.append(entry)
        return plan

    def _harness_config(self):
        """Everything the harness needs for this turn."""
        import model_router

        def gate(label):
            if _provider_recently_unreachable(label):
                return _skipped_provider_message(label)
            return None

        def report(label, ok, err):
            if ok:
                _record_provider_recovered(label)
            elif err and CONNECTIVITY_ERROR_TAG in err:
                _record_provider_connectivity_failure(label)

        def thought(text):
            agent_tools.report_ide_task_step("thought", text, "done")

        def label_of(entry):
            return (entry.get("name") or model_router.label(entry)
                    or entry.get("check_kind") or "Settings model").strip()

        def emit_delta(chunk):
            try:
                self.textDelta.emit(str(chunk))
            except RuntimeError:
                pass

        def emit_reset():
            try:
                self.streamReset.emit()
            except RuntimeError:
                pass

        return harness.RunConfig(
            system=self._system_prompt(),
            prompt=self._prompt,
            plan=self._harness_plan(),
            ide_scoped=self._ide_scoped,
            # The voice cross-check summary call is physically unable to
            # act: no tools offered, no markup executed.
            tools_enabled=not self._summarize_only,
            # The Chat panel makes pictures with its own [[generate_image]]
            # line (see _system_prompt), not the tool.
            exclude_tools=("generate_image",) if self._chat_surface else (),
            budget=harness.Budget.ide() if self._ide_scoped else harness.Budget.chat(),
            surface=("ide" if self._ide_scoped else
                     "summary" if self._summarize_only else
                     "chat" if self._chat_surface else "voice"),
            stop_check=self.isInterruptionRequested,
            on_route_note=self._note_route,
            on_thought=thought if self._ide_scoped else None,
            on_text_delta=emit_delta if self._enable_streaming else None,
            on_stream_reset=emit_reset if self._enable_streaming else None,
            entry_gate=gate,
            entry_report=report,
            label_of=label_of,
        )

    def _run_harness(self):
        return harness.run(self._harness_config())

    def _should_retry_without_media(self, panel_errors, extra_err):
        """True when this turn carried media and at least one model's
        refusal looks like it was about that media (e.g. a text-only model
        given an image) rather than a key, quota or network problem."""
        if not chat_media.has_media(self._prompt):
            return False
        errors = [err for _name, err in panel_errors if err] + (
            [extra_err] if extra_err else [])
        if not errors:
            return False
        return any(chat_media.looks_like_media_rejection(err) or " 400" in err
                   or "400 " in err for err in errors)

    def _emit_failure(self, panel_errors, extra_err):
        # Everything the user actually configured in Settings failed (or
        # nothing is configured) — surface the most useful combination
        # of messages we have.
        tried_errors = [
            *panel_errors,
            ("Other connected models", extra_err),
        ]
        tried_errors = [(name, err) for name, err in tried_errors if err]

        if not tried_errors:
            final_error = "All providers failed."
        elif len(tried_errors) == 1:
            final_error = tried_errors[0][1]
        elif all(CONNECTIVITY_ERROR_TAG in err for _, err in tried_errors):
            # Every provider failed the exact same underlying way — there's
            # no internet, full stop — so 2-3 near-identical "can't reach
            # X" lines would just be noise. One clean message instead,
            # plus a nod to the fact this gets retried automatically (see
            # _ConnectivityRetryTracker) rather than needing the user to
            # ask again once the connection is back.
            final_error = (
                f"{CONNECTIVITY_ERROR_TAG} — I'll keep retrying "
                "automatically once it's back."
            )
        else:
            first_name, first_err = tried_errors[0]
            rest = "\n\n".join(
                f"Also tried {name}: {err}" for name, err in tried_errors[1:]
            )
            final_error = f"{first_err}\n\n{rest}"
        self.failed.emit(final_error)


# ---- Instant panel opening (zero AI round trip) -----------------------
# Asking the circle to "open settings" used to mean a full AIWorker run:
# classify, a real model call, an open_app tool call, THEN the panel --
# several seconds of intelligence spent on a purely local UI action that
# needs none. Two fast paths now skip the model entirely (with the AI
# path still there untouched for everything genuinely conversational):
# this command recognizer (typed **and** spoken input, see
# CircleOverlay._on_query_submitted) and the circle's right-click "Open
# panel" menu.
_PANEL_OPEN_FILLERS = {
    "the", "a", "an", "my", "please", "panel", "app", "window",
    "again", "now", "for", "me", "ok", "okay",
}


def _resolve_panel_open_command(text):
    """Maps a bare "open/launch/show <panel>" request -- typed or said
    out loud -- to an app_panels key WITHOUT calling any model. Returns
    the key, or None when the message is anything else (the caller then
    runs perfectly normal AI path).

    Conservative by design on two fronts, because a false positive here
    would steal a genuine conversation from the model:

    * The message must START with the open intent -- "open settings"
    matches, "tell me how to open settings" is a real question for the
    model and stays one.
    * The remainder must resolve through app_panels.resolve_app_key to
    exactly ONE known key (via the same alias table the AI's open_app
    tool itself uses -- no parallel vocabulary to drift out of sync).
    Anything ambiguous or unknown returns None and goes to the AI.
    """
    chars = []
    for ch in (text or "").strip().lower():
        chars.append(ch if (ch.isalnum() or ch.isspace()) else " ")
    tokens = [w for w in "".join(chars).split() if w and w not in _PANEL_OPEN_FILLERS]
    if not tokens:
        return None
    if tokens[0] in ("open", "launch", "show"):
        rest = tokens[1:]
    elif len(tokens) >= 2 and tokens[:2] in (["pull", "up"], ["bring", "up"]):
        rest = tokens[2:]
    else:
        return None
    if not rest:
        return None
    matches = set()
    for size in range(len(rest), 0, -1):
        for i in range(len(rest) - size + 1):
            key = app_panels.resolve_app_key(" ".join(rest[i:i + size]))
            if key:
                matches.add(key)
    return matches.pop() if len(matches) == 1 else None


def _translucent_panel(widget):
    """Give a frameless QWidget a rounded, semi-opaque dark panel look."""
    widget.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
    widget.setAttribute(Qt.WA_TranslucentBackground)
    widget.setAttribute(Qt.WA_StyledBackground, True)
    widget.setAttribute(Qt.WA_ShowWithoutActivating, False)
    widget.setStyleSheet(
        "QWidget { background-color: rgba(24, 24, 28, 235); border-radius: 14px; }"
        "QLineEdit { background: transparent; color: white; border: none; "
        "font-size: 13px; }"
        "QLabel { background: transparent; color: white; font-size: 13px; }"
    )


class InputPopup(QWidget):
    """Small text box that appears while LISTENING, replacing mic input."""

    submitted = Signal(str)
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        _translucent_panel(self)
        self.setFixedSize(230, 42)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        self.edit = QLineEdit(self)
        self.edit.setPlaceholderText("Type your question…")
        self.edit.returnPressed.connect(self._on_return)
        layout.addWidget(self.edit)

    def _on_return(self):
        text = self.edit.text().strip()
        if text:
            self.submitted.emit(text)
        else:
            self.cancelled.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
        else:
            super().keyPressEvent(event)

    def show_near(self, circle_geo):
        x = circle_geo.x() + circle_geo.width() - self.width()
        y = circle_geo.y() + circle_geo.height() + 8
        self.move(x, y)
        self.edit.clear()
        self.show()
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()


_circle_overlay = None  # the one live CircleOverlay instance, set by its
                        # own __init__ -- used by _ide_chat_ask() below


class _MainThreadInvoker(QObject):
    """A persistent QObject constructed on, and living on, the real Qt
    GUI thread -- its only job is running an arbitrary callable there on
    request, no matter which thread asked. See _on_qt_main_thread()'s
    docstring for why this exists: _ide_chat_ask() can be entered from a
    a thread Qt doesn't own at all (Friday's background tool-calling
    thread, for instance), and even the AIWorker
    callbacks it sets up for itself run on AIWorker's own background
    QThread rather than this one (see that docstring too). A signal
    connected with Qt.QueuedConnection is the standard, supported way to
    post a call onto a specific QObject's own thread regardless of which
    thread emits it -- unlike connecting straight to a plain Python
    closure (what this file used to do here), which Qt can't detect any
    thread affinity for and so always just runs directly, synchronously,
    on whichever thread emitted the signal.
    """
    _invoke = Signal(object)

    def __init__(self):
        super().__init__()
        self._invoke.connect(self._run, Qt.QueuedConnection)

    def _run(self, fn):
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


_main_thread_invoker = None  # built in main() below, on the real Qt
                             # thread, once a QApplication exists


def _apply_theme_everywhere(name, source=None):
    """friday_theme listener (any thread): restyle everything that's open
    to `name`. ide.C has already been switched in place, so anything
    opened from now on builds in the new theme too.

      * IDE windows -- re-themed in place on the GUI thread (set_theme keeps
        the buffers, cursor, terminal and geometry); `source` is skipped when
        it's the IDE window whose own menu started the switch.
      * app panels -- Settings/Chat/To-do (QML) re-read their palette;
        Image/Video Generation and embedded apps are recoloured in place.
      * the minimized-panel pills.
    """
    for app in list(getattr(agent_tools, "_ide_apps", None) or []):
        if app is source:
            continue
        try:
            app.run_later(0, lambda a=app: a.set_theme(name, _from_friday=True))
        except Exception:  # noqa: BLE001 -- window already gone
            pass
    manager = getattr(agent_tools, "_panel_manager", None)
    if manager is not None and hasattr(manager, "apply_theme"):
        try:
            manager.apply_theme(name)
        except Exception:  # noqa: BLE001
            pass
    try:
        from friday_overlay import pills as _pills
        _pills.apply_theme(name)
    except Exception:  # noqa: BLE001
        pass


_MENU_ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "friday_overlay", "icons")


def _menu_stylesheet(name=None, arrow_side="right"):
    """The circle's right-click menu in Friday's theme. `arrow_side` is
    where the submenu arrows sit and which way they face: "left" when the
    circle is on the right half of the screen (menus open toward the
    middle), "right" otherwise."""
    c = friday_theme.qml_colors(name)
    side = "left" if arrow_side == "left" else "right"
    tone = "dark" if (name or friday_theme.live()) == "white" else "light"
    icon = os.path.join(_MENU_ICONS, f"menu_arrow_{side}_{tone}.svg").replace("\\", "/")
    icon_hi = os.path.join(_MENU_ICONS, f"menu_arrow_{side}_{tone}hi.svg").replace("\\", "/")
    arrows = (
        f"QMenu::right-arrow {{ image: url({icon}); width: 10px; height: 10px;"
        f" subcontrol-origin: padding; subcontrol-position: {side} center;"
        f" margin-{side}: 7px; }}"
        f"QMenu::right-arrow:selected {{ image: url({icon_hi}); }}"
    )
    return arrows + (
        f"QMenu {{ background: {c['panel']}; color: {c['fg']};"
        f" border: 1px solid {c['border']}; border-radius: 8px; padding: 4px; }}"
        f"QMenu::item {{ padding: 5px 22px 5px 22px; border-radius: 5px; }}"
        f"QMenu::item:selected {{ background: {c['hover']}; color: {c['fg_bright']}; }}"
        f"QMenu::item:disabled {{ color: {c['fg_faint']}; }}"
        f"QMenu::separator {{ height: 1px; background: {c['border_soft']}; margin: 4px 8px; }}"
        f"QMenu::indicator {{ width: 12px; height: 12px; left: 6px; }}"
    )


class _SubmenuSide(QObject):
    """Opens a submenu on the chosen side of its parent menu ("left" when
    Friday's circle is on the right half of the screen), as long as it
    fits on that screen."""

    def __init__(self, submenu, side):
        super().__init__(submenu)
        self.side = side
        submenu.installEventFilter(self)

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Show:
            QTimer.singleShot(0, lambda m=obj: self._place(m))
        return False

    def _place(self, sub):
        try:
            parent = sub.parentWidget()
            while parent is not None and not isinstance(parent, QMenu):
                parent = parent.parentWidget()
            if parent is None or not parent.isVisible():
                return
            pg, sg = parent.geometry(), sub.geometry()
            screen = QGuiApplication.screenAt(pg.center()) or QGuiApplication.primaryScreen()
            area = screen.availableGeometry()
            if self.side == "left":
                x = pg.left() - sg.width() + 3
                if x < area.left():
                    return
            else:
                x = pg.right() - 3
                if x + sg.width() > area.right() + 1:
                    return
            if x != sg.x():
                sub.move(x, sg.y())
        except RuntimeError:
            pass


def _on_qt_main_thread(fn):
    """Runs fn() on the Qt GUI thread -- safe to call from any thread,
    including ones Qt has never heard of (e.g. the IDE's own dedicated
    Tk thread).

    This matters because CircleOverlay (`ov`, below) is a QWidget: its
    timers, animations, and repaints are only safe to touch from the one
    thread that owns it. Before this existed, _ide_chat_ask() called
    straight into `ov._enter_state(...)` from whatever thread invoked it
    -- a background thread, in the worst case -- and `_settle()` below did the same thing again from
    AIWorker's own background QThread once the AI call finished. Both
    are genuine Qt threading violations, not just theoretical: calling
    QTimer.singleShot() from a thread with no Qt event dispatcher of its
    own (confirmed by direct reproduction, not guessed) silently
    schedules a callback that never fires -- which is exactly how the
    IDE's chat panel could look "frozen" (an exchange that never
    resolves, or a reply bubble that lands but leaves the circle stuck
    mid-response) depending on exactly when the dropped callback would
    otherwise have run.

    A silent no-op if there's no QApplication/invoker yet (e.g. a unit
    test exercising _ide_chat_ask in isolation without calling main()) --
    there's then no main thread worth marshaling onto anyway.
    """
    if _main_thread_invoker is None:
        return
    _main_thread_invoker._invoke.emit(fn)


# -------------------------------------------------------------------------
# 2-minute unanswered-pause autonomy rule (personality.md's Agent Mode
# section): when Friday pauses mid-task to ask about a major decision --
# sharing a plan, flagging a risk, asking which of several reasonable
# options to take -- that pause must not block forever. If 120 seconds
# pass with no reply on the same conversation surface, Friday is expected
# to stop waiting, pick the most professional option itself, say so out
# loud, and actually carry the work out.
#
# The one piece of this a model reply alone can never supply is real
# wall-clock awareness -- a single request/response turn has no sense of
# how much time elapses afterward. So the contract is split in two:
#   - the model signals "this reply is a pause I'm waiting on an answer
#     for" by ending it with the literal control tag {{AWAIT_DECISION}}
#     (see personality.md) -- never shown or spoken, stripped by
#     _extract_await_decision below before the reply ever reaches the
#     user, same spirit as speech_delivery.md's bracket cues but a
#     deliberately different bracket style so the two can never collide
#     or be mistaken for one another (see _CUE_TAG_RE in
#     overlay_speech.py);
#   - this file supplies the actual clock: _PendingDecisionTracker arms a
#     real QTimer the moment that tag is seen, and -- if nothing
#     cancels it first, which any new message on that same surface does
#     -- fires a synthetic continuation prompt once the timeout elapses,
#     telling Friday no one answered and to decide and proceed, then
#     delivers whatever it comes back with the normal way (spoken for
#     the circle, a new chat bubble for the IDE's embedded "Friday AI
#     Chat" panel).
#
# Two independent trackers exist -- one per conversation surface (see
# CircleOverlay._decision_tracker and _ide_chat_decision_tracker below) --
# so a pause on one surface never auto-resolves just because the *other*
# surface happens to see activity.
_AWAIT_DECISION_TAG_RE = re.compile(
    r"\{\{\s*AWAIT[_ -]DECISION\s*\}\}\s*", re.IGNORECASE)
AWAIT_DECISION_TIMEOUT_MS = 120_000  # 2 minutes, per the user's standing rule


def _extract_await_decision(text):
    """Returns (clean_text, is_pending_decision). `clean_text` has the
    {{AWAIT_DECISION}} control tag removed -- it's a pure signal to this
    code, never literal content a user should see or hear.
    `is_pending_decision` is True only when the tag was actually present.
    """
    if not text:
        return text, False
    if not _AWAIT_DECISION_TAG_RE.search(text):
        return text, False
    cleaned = _AWAIT_DECISION_TAG_RE.sub("", text).rstrip()
    return cleaned, True


# -------------------------------------------------------------------------
# Inline decision options (Task 65's Permission mechanism): the IDE's own
# embedded "Friday AI Chat" panel renders a pending {{AWAIT_DECISION}}
# pause as clickable option buttons -- plus the chat box's own always-
# present text entry as the free-text "custom option" -- instead of
# leaving the user to retype an answer from scratch, the same spirit as
# this agent's own ask_user tool presenting predefined options alongside
# a custom-response field. A reply signals this by also including
# {{OPTIONS: "Option A" | "Option B" | "Option C"}} right alongside
# {{AWAIT_DECISION}} (see personality.md) -- 2 to 4 short option labels,
# pipe-separated, double-quoted.
#
# IDE-chat-only, deliberately: the floating circle's conversation is
# voice/spoken, where clickable buttons have no meaning -- its own
# decision path (CircleOverlay._decision_tracker) never looks for this
# tag and is never offered it in personality.md's instructions, but as a
# defense-in-depth backstop against a model emitting it somewhere it was
# never asked to, the circle path still runs text through
# _extract_decision_options() and discards the parsed options, purely
# so the raw tag text itself is never spoken aloud or shown (see
# AIWorker._on_reply_ok below).
_OPTIONS_TAG_RE = re.compile(
    r"\{\{\s*OPTIONS\s*:\s*(.*?)\s*\}\}\s*", re.IGNORECASE | re.DOTALL)
_OPTIONS_ITEM_RE = re.compile(r'"([^"]*)"')


def _extract_decision_options(text):
    """Returns (clean_text, options_or_None). `clean_text` has the
    {{OPTIONS: ...}} control tag removed -- same pure-signal spirit as
    _extract_await_decision. `options` is a list of 2-4 short strings
    when the tag was present and parsed at least one quoted option,
    otherwise None (a malformed/empty tag is treated as absent rather
    than raising or showing the user a broken tag).
    """
    if not text:
        return text, None
    m = _OPTIONS_TAG_RE.search(text)
    if not m:
        return text, None
    cleaned = _OPTIONS_TAG_RE.sub("", text).rstrip()
    items = [s.strip() for s in _OPTIONS_ITEM_RE.findall(m.group(1))]
    items = [s for s in items if s][:4]
    return cleaned, (items if items else None)


# Follow-up 23: the IDE chat's closing reply = a formal written summary
# (shown) + {{SPOKEN: ...}} -- a short conversational version Friday
# reads out loud. The tag is a pure signal, never shown or stored.
_SPOKEN_TAG_RE = re.compile(r"\{\{\s*SPOKEN\s*:\s*(.*?)\}\}", re.IGNORECASE | re.DOTALL)
_SUMMARY_HEAD_RE = re.compile(
    r"(?im)^\s*(?:#{1,6}\s*|\*\*|__)?\s*(?:summary|what i did|what was done|work summary)\b")


def _extract_spoken_summary(text):
    """Returns (clean_text, spoken_or_None): every {{SPOKEN: ...}} tag is
    removed from the text; the first non-empty one is the spoken line."""
    if not text:
        return text, None
    spoken = None
    for m in _SPOKEN_TAG_RE.finditer(text):
        said = " ".join(m.group(1).split()).strip().strip('"').strip()
        if said and spoken is None:
            spoken = said
    if not _SPOKEN_TAG_RE.search(text):
        return text, None
    return _SPOKEN_TAG_RE.sub("", text).strip(), spoken


def _has_written_summary(text):
    """True when the reply already carries its own Summary section."""
    return bool(text and _SUMMARY_HEAD_RE.search(text))


def _ide_closing_reply(reply, facts):
    """(display_text, spoken_or_None) for a FINISHED IDE-chat task: strip
    {{SPOKEN}}; when the model left out the written summary or the spoken
    line, fill them in from the real work log (agent_tools.ide_turn_facts)
    so the user always gets both after real work."""
    reply, spoken = _extract_spoken_summary(reply or "")
    if facts.get("did_work"):
        if not _has_written_summary(reply):
            ledger = agent_tools.compose_ide_work_summary(facts)
            if ledger:
                reply = (reply.rstrip() + "\n\n" + ledger) if reply.strip() else ledger
        if not spoken:
            spoken = agent_tools.compose_ide_spoken_summary(facts) or None
    return reply, spoken


def _accepts_options_arg(fn):
    """True if `fn` can be called with a 3rd positional argument --
    used to decide whether an on_done-shaped callback gets the new
    `options` parameter or the original 2-arg (ok, text) call, without
    ever actually attempting (and possibly double-performing) the call
    itself to find out. Any callable this can't introspect (some C
    builtins, bound methods wrapping them, etc.) is assumed to accept
    it -- genuinely bare 2-arg callbacks are always plain Python
    functions/lambdas in this codebase, so that case is the one this
    needs to actually detect; the fallback only ever broadens, it never
    narrows, what already worked before this parameter existed.
    """
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return True
    if any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params):
        return True
    positional = [
        p for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY,
                      inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 3


class _PendingDecisionTracker:
    """One per conversation surface -- see module comment above. Owns at
    most one in-flight 2-minute timer at a time; arming a new one (a
    fresh pause) or cancelling (a new real user message arrived)
    invalidates whatever was pending before via a generation counter,
    rather than holding an actual QTimer handle to stop -- simpler, and
    safe even though arm()/cancel() happen from different call sites
    over the tracker's lifetime.
    """

    def __init__(self, resume, timeout_ms=AWAIT_DECISION_TIMEOUT_MS):
        self._generation = 0
        self._question = None
        self._resume = resume  # resume(question_text) -- called once the timeout fires
        self._timeout_ms = timeout_ms

    def arm(self, question_text):
        """Call only from the Qt main thread (QTimer requirement -- see
        _on_qt_main_thread's docstring for exactly what goes wrong
        otherwise). Starts, or restarts, the clock on `question_text` --
        the cleaned reply Friday just gave, kept only as context for the
        eventual auto-continuation prompt."""
        self._generation += 1
        gen = self._generation
        self._question = question_text
        QTimer.singleShot(self._timeout_ms, lambda: self._fire(gen))

    def cancel(self):
        """Call whenever a new real user message arrives on this
        surface -- the user came back, so whatever was pending no longer
        needs an automatic decision; Friday's ordinary reply to that new
        message handles it instead."""
        self._generation += 1
        self._question = None

    def _fire(self, gen):
        if gen != self._generation:
            return  # answered, or superseded by a newer pause -- stale
        question = self._question
        self._generation += 1
        self._question = None
        if question:
            self._resume(question)


CONNECTIVITY_POLL_MS = 5000  # how often to re-check for a working connection


class _ConnectivityRetryTracker:
    """One per conversation surface (circle / IDE chat panel) -- same
    reasoning as _PendingDecisionTracker's own module comment: a stalled
    request on one surface should never auto-resolve just because
    activity happens on the *other* one. Armed exactly once a request
    fails with CONNECTIVITY_ERROR_TAG in its error message (see
    AIWorker.run() and the three _try_* providers above) -- polls
    agent_tools.has_internet_connectivity() every CONNECTIVITY_POLL_MS
    and, the instant it comes back True, resubmits the *original*
    request text through the normal pipeline exactly once.

    Deliberately re-runs the original request rather than sending a
    synthetic "you're back online, continue" nudge the way the 2-minute
    unanswered-pause rule's auto-continue does: that request never
    actually ran at all (the call failed before the model ever saw it),
    so there's nothing to "continue" -- just retry it for real, with the
    exact text the user (or whatever system event) originally asked for.

    Same generation-counter cancellation pattern as
    _PendingDecisionTracker, but polling on a fixed interval rather than
    firing once after a fixed delay -- "is the internet back yet" is
    inherently a thing that has to be kept checking, not something with
    a single deadline to time out into.
    """

    def __init__(self, resume, poll_ms=CONNECTIVITY_POLL_MS):
        self._generation = 0
        self._resume = resume  # resume(original_text) -- called once connectivity returns
        self._poll_ms = poll_ms

    def arm(self, original_text):
        """Call only from the Qt main thread (QTimer requirement -- see
        _PendingDecisionTracker.arm's docstring). Starts, or restarts,
        polling for connectivity on `original_text`'s behalf."""
        self._generation += 1
        gen = self._generation
        self._schedule_poll(gen, original_text)

    def cancel(self):
        """Call whenever a new real request supersedes the stalled one
        (same trigger point _PendingDecisionTracker.cancel() uses) --
        once the user has moved on, the old stalled request is abandoned
        rather than retried behind their back."""
        self._generation += 1

    def _schedule_poll(self, gen, original_text):
        QTimer.singleShot(self._poll_ms, lambda: self._poll(gen, original_text))

    def _poll(self, gen, original_text):
        if gen != self._generation:
            return  # cancelled, or superseded by a newer arm() -- stale
        if agent_tools.has_internet_connectivity():
            self._generation += 1
            self._resume(original_text)
        else:
            self._schedule_poll(gen, original_text)


_pending_chat_workers = set()  # keeps each _ide_chat_ask() AIWorker alive
                               # until it finishes -- it has no QObject
                               # parent to rely on for that when no
                               # circle is on screen to own it (parent=
                               # the circle would otherwise do this, the
                               # same way the circle's own chat path
                               # keeps its worker alive via self._worker)


# Follow-up 23: how Friday reports on work in the IDE chat (step-by-step
# progress messages instead of a task card, then a formal summary and a
# spoken version). Appended to the system prompt of every IDE-scoped turn.
IDE_CHAT_PROGRESS_GUIDANCE = (
    "\n\nIDE CHAT -- HOW YOU REPORT YOUR WORK. The user follows your work as "
    "messages in the IDE chat; there is no task card. "
    "1) While you work, keep them informed with ide_progress_update(message): "
    "one to three plain first-person sentences saying what you're doing next "
    "and why, what you noticed in the last results (an error, a missing tool "
    "or package, something surprising), the approach you chose, and how "
    "you'll test it. Call it in the SAME turn as the action calls it "
    "describes (never on a turn of its own) -- at the start, whenever your "
    "plan changes, after a failure (say what the error actually means and "
    "how you'll fix it), before running tests, and before installing "
    "anything. Your real actions (writing files, running commands, tests) "
    "already appear under your message by themselves, with their results, "
    "so don't repeat file contents or list every file there. "
    "2) MANDATORY BUILD WORKFLOW: For ANY new website, portfolio, landing "
    "page, web app, backend, database, or multi-file software build, ALWAYS "
    "delegate to ide_run_dev_task(task=<the user's request>) FIRST instead of "
    "manually improvising files out of order. ide_run_dev_task enforces "
    "Friday's strict 8-step engineering sequence: (1) analyse request -> "
    "(2) record Friday's private internal build journal & open the compulsory "
    "Build Clarification Pop Modal in the chat box -> (3) save/analyse "
    "answers & draft next steps in Friday's private journal -> (4) read all "
    "provided skills for Front-end or Full-stack, read the selected design "
    "system SKILL.md, and randomize complementary UI elements & motion "
    "components across sections -> (5) draft the full development structure "
    "-> (6) create all folders and empty files in the IDE Explorer FIRST -> "
    "(7) write all file contents -> (8) generate bespoke AI project images "
    "via Settings -> Image -> run verification checks (asking via a Framework "
    "Install Pop Modal with your reason before installing any framework/"
    "package). UNFINISHED BUILD CONTINUATION: If a build in the open "
    "workspace was interrupted and has 0-byte empty skeleton files (or the "
    "user says 'the other files are missing', 'the other build files are "
    "empty', 'the portfolio/website work isn't complete', or 'finish the CSS "
    "and JS'), call ide_run_dev_task(task=<the user's message>) to resume and "
    "populate those remaining empty files -- NEVER send missing/empty "
    "skeleton files to ide_run_act_script(mode='debug'), NEVER invent a "
    "Makefile for a static web project, and NEVER route IDE coding work to a "
    "To-Do list. On Windows hosts, NEVER run Unix `find`, `grep`, `ls -la`, "
    "or `cat` in ide_run_terminal_command (Windows `find.exe` is NOT GNU "
    "find); use ide_workspace_tree, ide_list_folder, ide_search_workspace, "
    "ide_read_file, or `python -c` instead. Even on targeted follow-up edits "
    "in an existing project: create new files/folders in Explorer first, "
    "write code contents before calling ide_generate_image, ask permission "
    "before installing any framework, and NEVER ship unstyled white-and-blue "
    "boilerplate. "
    "LIVE PREVIEW RULE: NEVER call ide_open_in_browser automatically during "
    "or at the end of a build -- live preview MUST ONLY open when the user "
    "clicks the ▶ Run program (Play) button next to 'Review changes' in the "
    "IDE chat box (or explicitly asks to open it in the browser). Verify web "
    "pages headlessly via terminal syntax/HTTP checks instead. "
    "POP MODAL PAUSE RULE: When ide_run_dev_task or ide_workspace_task "
    "returns 'PAUSED (...)', STOP calling tools immediately and reply with "
    "ONE short friendly sentence telling the user to complete the modal in "
    "the chat box above -- NEVER copy 'PAUSED (...)' or 'call "
    "ide_run_dev_task(...)' into your reply (the IDE chat renders the "
    "interactive Pop Modal automatically). "
    "3) When the request is finished, your final reply is a formal written "
    "summary under a '### Summary' heading: what you built or changed (real "
    "paths), anything you installed and why, the problems you found and how "
    "you fixed them, how you verified it (commands and results), anything "
    "NOT verified, and how to run or use it. Then, on its own last line, "
    "add {{SPOKEN: ...}} -- two or three natural spoken sentences Friday "
    "reads aloud, first person, no Markdown, no file paths or code, ending "
    "by asking whether any changes are needed. Example: {{SPOKEN: I've built "
    "the calculator, checked the code and made sure it runs in the browser. "
    "Your machine didn't have Node installed, so I installed it, and I fixed "
    "a couple of errors along the way. Tell me if there's anything you'd "
    "like changed.}} Leave out the summary and SPOKEN tag when you're only "
    "asking the user a question or pausing for their decision."
)

# Whether the IDE chat's last reply paused for the user's decision (see
# _ide_chat_ask: the next real message continues that same task).
_ide_chat_task_state = {"awaiting_decision": False}


def _speak_ide_summary(text):
    """Main thread only. Friday reads the IDE task's spoken summary out
    loud through the circle (queued until he's idle, so it never talks
    over a live exchange). Settings -> Permissions "voice replies" off =
    nothing is spoken; the written summary is in the chat either way."""
    ov = _circle_overlay
    if ov is None or not text:
        return
    if not permissions.is_allowed("voice_replies"):
        return
    speak = getattr(ov, "speak_panel_summary", None)
    if speak is not None:
        speak(text)


def _ide_chat_ask(text, on_done, is_auto_continue=False,
                   _empty_retry=0):
    """Registered with agent_tools.set_chat_handler() in main() below.
    Runs `text` through Friday's normal AI brain -- the exact same AIWorker
    a spoken/typed command goes through -- and calls on_done(ok, result)

    once finished. This is called directly, in-process, by the IDE's own
    embedded 'Friday AI Chat' panel (friday_ide/chat_ops.py) -- no socket,
    no separate process, just a plain function call. It may be entered
    from a thread other than the Qt GUI thread, so any touch of `ov`
    (CircleOverlay, a QWidget) below goes through _on_qt_main_thread()
    rather than calling it directly. The AIWorker itself is built (and its signals
    connected, and started) entirely on the Qt main thread too, for a
    more subtle reason than ov -- see _start_worker()'s own docstring
    below, this is what was actually silently swallowing every reply
    that came in through this panel.

    Also drives the floating circle's own state (loading -> responding),
    exactly as a chat message typed inside the IDE should visibly
    register on the circle too -- but only when the circle is otherwise
    idle, so it never interrupts an unrelated live voice/typed
    conversation already in progress.

    Standing scope restriction: this AIWorker is constructed with
    ide_scoped=True, so it's only ever offered (and will only ever run)
    the ide_* coding tools -- never the app/window/panel-management
    tools (open_app/minimize_app/etc.) or anything else Friday's normal
    floating circle can do. This chat box is strictly for coding tasks
    in the open workspace; see AIWorker.__init__ and
    agent_tools.get_ide_chat_gemini_tools/call_tool for where that's
    actually enforced.

    `is_auto_continue=True` only for the 2-minute unanswered-pause
    autonomy rule's own synthetic follow-up call (see
    _ide_chat_auto_continue below) -- a real message typed by the user
    into the chat box never sets this. It skips re-cancelling the pause
    timer (the timer firing is *why* this call is happening) and tells
    on_ok/on_fail below not to misattribute the synthetic nudge text to
    the user in memory.
    """
    if not is_auto_continue:
        # A real message just arrived in this chat panel -- any
        # previously-armed 2-minute pause timer for it no longer needs
        # to fire; this message (whether or not it actually answers the
        # pending question) is handled the normal way below instead.
        _ide_chat_decision_tracker.cancel()
        # Same for a stalled connectivity retry -- the user re-engaging
        # with this chat panel (whether or not their new message is
        # actually related to whatever previously failed) supersedes it.
        _ide_chat_connectivity_retry.cancel()
        # A genuine new message clears any stale waiting/done/error pill
        # color from a previous turn immediately -- see
        # agent_tools.report_panel_status's own docstring. Auto-continue/
        # retry calls skip this so *their* own eventual outcome (not a
        # premature reset back to "normal" the instant they start) is
        # what the user sees reflected on the pill.
        agent_tools.report_panel_status("ide", "normal")
    ov = _circle_overlay
    drive_state = (ov is not None and ov._state == STATE_IDLE)
    if drive_state:
        _on_qt_main_thread(lambda: ov._enter_state(STATE_LOADING))

    def _settle(ok):
        if not drive_state:
            return

        def _apply():
            ov._last_was_error = not ok
            if ov._state == STATE_LOADING:
                ov._enter_state(STATE_RESPONDING)
                # Scheduled from right here, inside the main-thread
                # invoker's own callback, so this QTimer is created on
                # the thread that actually runs a Qt event dispatcher --
                # scheduling it from AIWorker's own background thread
                # (as this used to, before _on_qt_main_thread existed)
                # silently drops the callback forever instead of firing
                # it, since that thread has no Qt event loop of its own.
                QTimer.singleShot(2000, ov._finish_responding)

        _on_qt_main_thread(_apply)


    def on_ok(reply):
        if _is_empty_model_reply(reply) and _empty_retry < AUTO_CONTINUE_EMPTY_REPLIES_MAX:
            # The task was mid-flight and the provider's closing message
            # contained no text at all. Never park the user's task on
            # "say continue" -- keep driving it ourselves, with an honest
            # spoken note so it never looks like magic silence.
            _on_qt_main_thread(lambda: _announce_panel_event(
                "Sir, the model went quiet mid-task — continuing it "
                "automatically."))
            _ide_chat_ask(
                "continue",
                on_done,
                is_auto_continue=True,
                _empty_retry=_empty_retry + 1)
            return
        _settle(True)
        # 2-minute unanswered-pause autonomy rule: strip the control tag
        # before the reply ever reaches memory or the chat bubble (it's
        # a pure signal, never literal content -- see
        # _extract_await_decision's docstring), and arm this panel's own
        # pause timer when it was present. Done up front, before any of
        # the cue-stripping/memory/display steps below, same as the
        # circle's own _on_reply_ok.
        reply, is_pending_decision = _extract_await_decision(reply)
        # Task 65's Permission mechanism: a companion {{OPTIONS: ...}}
        # tag, only ever meaningful alongside {{AWAIT_DECISION}} on this
        # IDE-chat surface (see _extract_decision_options's module
        # comment) -- parsed here, before display/memory, same reasoning
        # as the await-decision tag just above. `decision_options` is
        # None unless the model actually offered concrete choices.
        reply, decision_options = _extract_decision_options(reply)
        # Follow-up 23: a finished task closes with the formal written
        # summary (shown) and a conversational spoken version (read out).
        # A reply that pauses for the user's decision isn't the end of
        # the task -- no summary/speech yet, the tag is just dropped.
        spoken_summary = None
        if is_pending_decision:
            reply, _unused = _extract_spoken_summary(reply)
        else:
            try:
                facts = agent_tools.ide_turn_facts()
            except Exception:  # noqa: BLE001 -- never lose the reply over this
                facts = {}
            if "Files changed: (none)" in str(reply or ""):
                # Read-only IdeScript investigation report: never tack on
                # stale mutation facts from an abandoned prior decision turn.
                facts = {}
            reply, spoken_summary = _ide_closing_reply(reply, facts)
        _ide_chat_task_state["awaiting_decision"] = bool(is_pending_decision)
        # Unlike the circle's own voice/typed chat path, this reply is
        # never spoken -- the IDE's "Friday AI Chat" panel is a plain
        # text bubble (friday_ide/chat_ops.py) -- so
        # speech_delivery.md's bracket cues ([pause]/[sighs]/[whispers]/
        # ...) would just show up as literal bracket noise here instead
        # of doing anything useful. Clean them out once, up front, and
        # use that same cleaned text for both the visible bubble and
        # memory, so conversation history never carries them either.
        clean_reply = _strip_cues_for_display(reply) if reply else reply
        # Same automatic memory logging the circle's own chat path does
        # (_on_reply_ok above) -- the IDE's chat panel is a second front
        # door onto the exact same AIWorker/"think" stage, so it should
        # feed the same memory rather than being a silent blind spot.
        # remember_recent_turn() is synchronous/instant (no embedding, no
        # disk) so the very next message -- even one typed a second later
        # -- already sees this exchange; log_turn_async() is the slower,
        # permanent, embedded copy for long-term/cross-session recall.
        if text:
            memory.remember_recent_turn("user", text)
            memory.log_turn_async("user", text)
        if clean_reply:
            memory.remember_recent_turn("friday", clean_reply)
            memory.log_turn_async("friday", clean_reply)
        if is_pending_decision:
            # arm() creates a QTimer -- must happen on the Qt main
            # thread (see _on_qt_main_thread's docstring); on_ok itself
            # runs on AIWorker's own background QThread (a plain Python
            # closure connected to a QThread signal runs synchronously
            # on whichever thread emitted it, same reason _settle above
            # marshals its own ov-touching work).
            _on_qt_main_thread(
                lambda: _ide_chat_decision_tracker.arm(clean_reply or reply))
        # Minimized-panel pill color + proactive voice cue (see
        # agent_tools.report_panel_status/CircleOverlay.announce_panel_event):
        # "waiting" (orange) when this reply paused for the user's
        # permission to proceed, "done" (green) otherwise. Scoped
        # deliberately to this chat panel's own worker completions, not
        # the circle's general conversation touching ide_* tools --
        # same per-surface boundary the 2-minute pause rule above
        # already draws.
        agent_tools.report_panel_status("ide", "waiting" if is_pending_decision else "done")
        # The panel's FULL report: this reply text is exactly what the
        # user finds back in the IDE chat on restore; the circle also
        # speaks it then (see _on_panel_restored).
        # (A spoken summary, when there is one, is what's read back on
        # restore -- the formal Markdown version stays in the chat.)
        agent_tools.store_panel_report(
            "ide",
            spoken_summary or clean_reply or "The IDE finished its task.")
        if spoken_summary and not agent_tools.is_panel_minimized("ide"):
            _on_qt_main_thread(lambda: _speak_ide_summary(spoken_summary))
        if agent_tools.is_panel_minimized("ide"):
            announcement = (
                "Sir, the IDE needs your permission before proceeding."
                if is_pending_decision else
                "The IDE is done with its task, sir."
            )
            _on_qt_main_thread(lambda: _announce_panel_event(announcement))
        # Options only ever make sense alongside an actual pending
        # decision -- a stray {{OPTIONS: ...}} tag on an otherwise
        # finished reply (no {{AWAIT_DECISION}}) is ignored rather than
        # rendered, since there would be nothing live to resolve by
        # clicking it.
        _opts = decision_options if is_pending_decision else None
        if _accepts_options_arg(on_done):
            on_done(True, clean_reply, _opts)
        else:
            # Backward-compatible with any `on_done` written before the
            # `options` parameter existed (2-arg signature) -- the IDE's
            # real callback always accepts it, but tests/other callers
            # that only ever cared about (ok, text) shouldn't have to be
            # rewritten just because a feature they don't exercise grew
            # an extra, optional piece of information. Checked by
            # inspecting the signature up front, deliberately not a
            # bare try/except TypeError around the call itself -- that
            # would risk silently double-invoking (and so double-acting
            # on) a callback whose *body* happens to raise its own
            # unrelated TypeError, rather than one that just doesn't
            # accept a 3rd argument.
            on_done(True, clean_reply)

    def on_fail(err):
        _settle(False)
        # Same pill-color treatment for a failure -- red either way, but
        # only a *connectivity* failure also arms the automatic retry
        # (see _ide_chat_connectivity_retry/_ConnectivityRetryTracker):
        # retrying a bad API key or a quota error on its own would just
        # fail again the exact same way, so that's left for the user to
        # actually address.
        agent_tools.report_panel_status("ide", "error")
        if err:
            agent_tools.store_panel_report(
                "ide", f"The task did not complete: {err}")
        is_connectivity = err and CONNECTIVITY_ERROR_TAG in err
        if is_connectivity:
            _on_qt_main_thread(
                lambda: _ide_chat_connectivity_retry.arm(text))
        if agent_tools.is_panel_minimized("ide"):
            announcement = (
                "Sir, the IDE's work has stalled — no internet "
                "connection. I'll resume it automatically once it's "
                "back."
                if is_connectivity else
                "Sir, the IDE ran into a problem and couldn't continue."
            )
            _on_qt_main_thread(lambda: _announce_panel_event(announcement))
        on_done(False, err)

    def _start_worker():
        """Builds, wires up, and starts the AIWorker -- run entirely on
        the Qt main thread via _on_qt_main_thread() below, same as every
        other Qt-touching step in this function, but for a sharper
        reason here: a QThread subclass's OWN signals (succeeded/failed)
        auto-connected to a plain Python callable (on_ok/on_fail below,
        not a bound QObject slot) get delivered via a queued call
        targeting the QThread *object's* own thread affinity -- i.e.
        wherever it was constructed -- not wherever run() itself
        actually executes, and not wherever .connect() happened to be
        called from either. Build it on a thread with no Qt event
        dispatcher of its own (a plain Python worker thread, say) and
        that queued delivery is silently never pumped: on_ok/on_fail
        then never fire at all, which is the actual, complete
        explanation for messages typed into the IDE's chat panel
        appearing to freeze/never go through -- confirmed by direct
        reproduction (a QThread built on a plain background thread,
        emitting a signal connected to a plain function, simply never
        calls it, no error, no warning).

        No QObject parent passed to AIWorker() on purpose -- the circle
        (when there is one) isn't a meaningful "owner" of a chat-panel
        request, and in tests it may not even be a real QObject.
        _pending_chat_workers is what actually keeps this alive until it
        finishes.
        """
        # ide_scoped=True: standing requirement -- the IDE's embedded
        # chat panel is strictly for coding tasks (writing/editing/
        # running code in the open workspace). It must never be able to
        # open/close/minimize panels or do anything else Friday's normal
        # floating circle can otherwise do -- see AIWorker.__init__'s
        # docstring.
        worker = AIWorker(text, parent=None, ide_scoped=True)
        _pending_chat_workers.add(worker)

        def _cleanup():
            _pending_chat_workers.discard(worker)
            worker.deleteLater()

        worker.succeeded.connect(on_ok)
        worker.failed.connect(on_fail)
        worker.finished.connect(_cleanup)
        worker.start()

    if not is_auto_continue:
        # A real user message = a genuinely new task: start a fresh work
        # log (what the closing summary reports) and mark the panel as
        # actively WORKING so the circle spinner + orange panel/pill
        # borders light up (see agent_tools.register_panel_status_listener
        # + the circle's working ring). Auto-continue/retry rounds skip
        # this -- they belong to the same ongoing task -- and so does the
        # user's answer to a question Friday paused on: the summary at
        # the end must cover the whole request, not just the part after
        # "yes, go ahead". Done BEFORE the worker starts so its first
        # action can't be wiped by the reset.
        _looks_like_new_standalone_task = bool(
            len((text or "").split()) > 16
            or re.match(
                r"^\s*(?:re-?scan|scan\s+the|explain\s+|build\s+me|create\s+a\s+new)\b",
                str(text or ""),
                re.I,
            )
        )
        if (not _ide_chat_task_state.get("awaiting_decision")) or _looks_like_new_standalone_task:
            agent_tools.begin_ide_task_step_sequence()
        _ide_chat_task_state["awaiting_decision"] = False
        agent_tools.report_panel_status("ide", "working")
    _on_qt_main_thread(_start_worker)


def _ide_chat_stop():
    """Called when the user clicks Stop (or presses Esc) in the IDE's
    embedded chat composer. Interrupts every in-flight IDE-scoped
    AIWorker (stopping both the harness loop and any running Act Script),
    cancels pending pause/retry timers, and settles the circle."""
    _ide_chat_decision_tracker.cancel()
    _ide_chat_connectivity_retry.cancel()
    _ide_chat_task_state["awaiting_decision"] = False
    try:
        from act_scripts import engine as _act_engine
        _act_engine.request_stop()
    except Exception:  # noqa: BLE001
        pass
    for worker in list(_pending_chat_workers):
        try:
            worker.requestInterruption()
        except Exception:  # noqa: BLE001
            pass
    agent_tools.report_panel_status("ide", "normal")
    ov = _circle_overlay
    if ov is not None:
        def _reset():
            if ov._state in (STATE_LOADING, STATE_RESPONDING):
                ov._finish_responding()
        _on_qt_main_thread(_reset)


def _ide_chat_auto_continue(question):
    """Fires when _ide_chat_decision_tracker's 2-minute no-reply timeout
    elapses -- the user never replied to Friday's last pause-for-a-
    major-decision question in the IDE's embedded chat panel. Per
    personality.md's Agent Mode section, re-runs _ide_chat_ask with a
    synthetic system-level nudge standing in for the user's own next
    message, so the usual AIWorker -> on_ok -> memory flow handles the
    follow-through -- the only difference is where the eventual reply
    lands: nobody is sitting on a `host.ask(...)` call waiting for this
    one (the timer fired on its own, not in response to anything typed
    just now), so it's delivered with agent_tools.notify_ide_chat
    instead of an on_done callback a caller is already holding.
    """
    synthetic = (
        "(System note, not from the user: about two minutes have passed "
        "with no reply to your last question in this chat panel — \"%s\". "
        "No one is coming back to answer it right now. Per the 2-minute "
        "unanswered-pause rule, decide the most professional, reasonable "
        "option yourself, say plainly that you're proceeding without a "
        "reply and why, and then actually carry out the pending work.)"
        % question
    )

    def _deliver(ok, result, options=None):
        agent_tools.notify_ide_chat(
            result if ok else "\u26a0 %s" % result, options if ok else None)

    _ide_chat_ask(synthetic, _deliver, is_auto_continue=True)


def _ide_chat_retry_after_connectivity(original_text):
    """Fires when _ide_chat_connectivity_retry detects the internet is
    back after a request in the IDE's embedded chat panel failed with
    CONNECTIVITY_ERROR_TAG (see _ide_chat_ask's on_fail below). Simply
    re-runs the exact original request -- it never actually went through
    the first time, so this is a real retry, not a continuation -- and
    delivers the eventual result via agent_tools.notify_ide_chat, same
    as _ide_chat_auto_continue above, since nobody is sitting on an
    on_done callback waiting for it any more (the original caller's
    on_done already fired once, with the failure).
    """
    def _deliver(ok, result, options=None):
        agent_tools.notify_ide_chat(
            result if ok else "\u26a0 %s" % result, options if ok else None)

    _ide_chat_ask(original_text, _deliver, is_auto_continue=True)


# One shared tracker for the IDE's embedded chat panel -- see the
# _PendingDecisionTracker/_extract_await_decision block near
# _on_qt_main_thread above for the full story. The circle's own
# voice/typed chat gets its own separate instance per CircleOverlay (see
# CircleOverlay.__init__'s self._decision_tracker) so a pause on one
# surface never auto-resolves just because the other sees activity.
_ide_chat_decision_tracker = _PendingDecisionTracker(_ide_chat_auto_continue)

# Same one-per-surface reasoning, for the "lost internet mid-task, retry
# once it's back" behavior (see _ConnectivityRetryTracker above). The
# circle's own voice/typed chat gets its own separate instance too (see
# CircleOverlay.__init__'s self._connectivity_retry).
_ide_chat_connectivity_retry = _ConnectivityRetryTracker(
    _ide_chat_retry_after_connectivity)


_pending_label_workers = set()  # keeps each _ide_speak_label() SpeechWorker
                               # alive until it finishes, same reason as
                               # _pending_chat_workers above.


def _ide_speak_label(text):
    """Registered with agent_tools.set_speak_label_handler() in main()
    below. Speaks `text` aloud through Friday's own configured voice --
    called directly, in-process, by a minimized-panel "pill" (see
    friday_overlay/pills.py's MinimizedPill) when
    it's hovered, to announce which panel it represents (e.g. "IDE").

    Deliberately silent (not an error, just a no-op) if speech is off,
    if there's no circle at all (e.g. the IDE running standalone), or if
    Friday is already mid-conversation (not idle) -- this is a minor
    cosmetic cue and must never interrupt, queue behind, or compete with
    a real voice/typed exchange already in progress. Also silently
    ignores a new request while a previous label announcement is still
    playing, rather than piling them up.
    """
    if not (ENABLE_SPEECH and text and text.strip()):
        return
    if not permissions.is_allowed("announcements"):
        return
    ov = _circle_overlay
    if ov is None or ov._state != STATE_IDLE:
        return
    if _pending_label_workers:
        return  # already announcing a label -- don't stack another on top

    worker = SpeechWorker(text, parent=None)
    _pending_label_workers.add(worker)

    def _cleanup():
        _pending_label_workers.discard(worker)
        worker.deleteLater()

    worker.finished.connect(_cleanup)
    worker.start()


def _announce_panel_event(text):
    """Best-effort: hands `text` to the circle's own proactive
    panel-status announcement queue (see CircleOverlay.announce_panel_event)
    if a circle is actually on screen right now. No-ops otherwise (e.g.
    a standalone `python launch_ide.py` run with no Friday circle at all).
    Always call this via _on_qt_main_thread(...) from a non-Qt thread --
    announce_panel_event can start a QTimer.
    """
    ov = _circle_overlay
    if ov is not None:
        ov.announce_panel_event(text)


class CircleOverlay(QWidget):
    def __init__(self):
        super().__init__()
        global _circle_overlay
        _circle_overlay = self  # lets _ide_chat_ask() reach the one live
        # circle instance without a constructor-injected reference —
        # there's only ever one of these per process.
        # Panels restored (from a pill, etc.) hand the circle the panel's
        # stored full work report for spoken delivery -- per-panel
        # reports are written by report sources in agent_tools and the
        # chat workers above.
        agent_tools.register_panel_restore_listener(self._on_panel_restored)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.resize(WINDOW_SIZE, WINDOW_SIZE)

        self._state = STATE_IDLE
        # Panels currently executing work (IDE builds etc). While any
        # exist and the circle itself is idle, the ring just spins --
        # the full wave/equalizer animation stays reserved for actual
        # circle interactions (asked a question / answering).
        self._panels_working = set()
        agent_tools.register_panel_status_listener(self._on_panel_status)
        self._drag_offset = None
        self._press_global_pos = None
        self._dragged = False
        self._drag_suspended_panel = None
        self._worker = None
        self._speech_worker = None
        # True whenever the most recent reply (from either the circle's own
        # voice/typed flow, or a chat message relayed in from the IDE's
        # right-side panel) ended in an error, so STATE_RESPONDING can be
        # painted red instead of green -- and so _push_ide_status() can
        # tell the IDE which color its own border glow should be.
        self._error_flag = False

        # Every visual state and transition of the circle lives in QML
        # (friday_overlay/qml/Circle.qml); this widget only tells it what
        # to show -- see _sync_visual(). If QtQuick can't load at all, a
        # plain painted circle stands in (see paintEvent).
        self._pressed = False
        self._visual = None
        self._visual_view = None
        try:
            from friday_overlay import circle as _circle_qml
            self._visual_view, self._visual = _circle_qml.create_circle_view(
                self, BASE_DIAMETER, ACTIVE_SCALE)
        except Exception as exc:  # noqa: BLE001
            print(f"[Friday] circle animations unavailable ({exc}); "
                  "showing a plain circle", file=sys.stderr, flush=True)

        # Safety-net: guarantees we move on from Responding even if speech
        # fails/hangs/is disabled (normally _on_speech_finished beats it).
        self._transition_timer = QTimer(self)
        self._transition_timer.setSingleShot(True)
        self._transition_timer.timeout.connect(self._finish_responding)

        # While the typed text box is open, closes it back to idle if the
        # user doesn't type anything for a few seconds. Restarted on every
        # keystroke, and every time the text box is (re-)opened.
        self._inactivity_timer = QTimer(self)
        self._inactivity_timer.setSingleShot(True)
        self._inactivity_timer.timeout.connect(self._on_listen_inactivity)

        self.input_popup = InputPopup()
        self.input_popup.submitted.connect(self._on_query_submitted)
        self.input_popup.cancelled.connect(lambda: self._enter_state(STATE_IDLE))
        self.input_popup.edit.textChanged.connect(self._on_listen_activity)

        # -- voice input: wake word + speech-to-text --------------------
        self._voice_worker = None
        self._voice_worker_ok = False   # True once the mic has been confirmed usable
        self._capturing_voice_command = False  # True only during the post-ack listen window
        self._voice_ack_worker = None

        # -- voice cross-check confirmation (see _needs_confirmation) ----
        # Long or action-sounding spoken requests get summarized back for
        # a quick yes/no before Friday actually acts on them, to catch
        # speech-to-text mistakes before they become the wrong file edit
        # or command. _awaiting_confirmation is True only during the
        # follow-up listen window right after Friday asks "...is that right?";
        # _pending_confirmation_text holds the original (verbatim, not
        # summarized) request that runs for real once confirmed.
        self._awaiting_confirmation = False
        self._pending_confirmation_text = None
        # 2-minute unanswered-pause autonomy rule -- see the
        # _PendingDecisionTracker/_extract_await_decision block above.
        self._decision_tracker = _PendingDecisionTracker(
            self._auto_continue_pending_decision)
        # "Lost internet mid-task, retry once it's back" -- see
        # _ConnectivityRetryTracker above. Independent of the IDE chat
        # panel's own instance (_ide_chat_connectivity_retry) -- each
        # conversation surface tracks its own stalled request.
        self._connectivity_retry = _ConnectivityRetryTracker(
            self._retry_after_connectivity)
        # Queued proactive notifications about some OTHER minimized
        # panel's status changing (paused for a decision / done / hit an
        # error) -- see announce_panel_event/_flush_panel_announcements.
        self._pending_panel_announcements = []
        self._confirm_worker = None

        self._command_timeout_timer = QTimer(self)
        self._command_timeout_timer.setSingleShot(True)
        self._command_timeout_timer.timeout.connect(self._on_command_capture_timeout)

        # Voice chat (STT/mic listening) is OFF by default: Friday runs
        # text-to-text until the user explicitly asks for voice -- here,
        # that ask is a long-press on the circle (see mousePressEvent).
        # The gate lazily builds the VoiceListenWorker only on first
        # enable, so no mic is ever opened at startup.
        self._voice_gate = VoiceChatGate(
            self._voice_driver_factory,
            announce=self.announce_panel_event,
            on_changed=self._on_voice_chat_changed)
        self._long_press_fired = False
        self._long_press_timer = QTimer(self)
        self._long_press_timer.setSingleShot(True)
        self._long_press_timer.timeout.connect(self._on_long_press)

        self._pill_reposition_timer = QTimer(self)
        self._pill_reposition_timer.setSingleShot(True)
        self._pill_reposition_timer.setInterval(24)
        self._pill_reposition_timer.timeout.connect(
            agent_tools.reposition_minimized_pills)
        self._drag_panel_restore_timer = QTimer(self)
        self._drag_panel_restore_timer.setSingleShot(True)
        self._drag_panel_restore_timer.setInterval(30)
        self._drag_panel_restore_timer.timeout.connect(
            self._restore_drag_suspended_panel)

        if 0:  # was: if ENABLE_VOICE_MODE -- worker now starts on demand
            pass

        app_ = QApplication.instance()
        if app_ is not None:
            app_.aboutToQuit.connect(self._shutdown_voice_worker)

        # Switching the microphone off in Settings closes a mic that's
        # already listening (listeners can fire on any thread).
        self._permissions_listener = lambda changed: (
            "microphone" in changed and _on_qt_main_thread(self._apply_mic_permission))
        permissions.add_listener(self._permissions_listener)
        self.destroyed.connect(
            lambda *_a, fn=self._permissions_listener: permissions.remove_listener(fn))

        if ENABLE_SPEECH and permissions.is_allowed("voice_replies"):
            try:
                import overlay_speech
                overlay_speech.warm_kokoro_async()
            except Exception:  # noqa: BLE001
                pass

        # Theme (right-click -> Theme): one choice restyles every open panel.
        friday_theme.add_listener(_apply_theme_everywhere)
        self.destroyed.connect(
            lambda *_a: friday_theme.remove_listener(_apply_theme_everywhere))

        self._position_top_right()
        self.setMouseTracking(True)
        # Minimized-panel pills: one QML stack pinned under this circle
        # (friday_overlay/pills.py) -- the IDE and the app panels hand
        # their pills to it from their own Tk threads.
        try:
            from friday_overlay import pills as _pills
            _pills.install(self)
        except Exception as exc:  # noqa: BLE001
            print(f"[Friday] minimized-panel pills unavailable ({exc})",
                  file=sys.stderr, flush=True)
        # Panel clock: a small separate panel just above the open panel,
        # shown while any panel is on screen (friday_overlay/clock.py).
        try:
            from friday_overlay import clock as _clock
            _clock.install(speaker=self.announce_panel_event)   # alarms / reminders out loud
        except Exception as exc:  # noqa: BLE001
            print(f"[Friday] panel clock unavailable ({exc})",
                  file=sys.stderr, flush=True)

    # -- voice chat gate (STT on demand only) ------------------------------
    def _voice_driver_factory(self):
        """Called by the gate ONLY when the user explicitly turns voice
        chat on -- the mic is otherwise never touched."""
        if not permissions.is_allowed("microphone"):
            return {"ok": False,
                    "reason": ("microphone access is turned off in "
                               "Settings -> Permissions")}
        if not ENABLE_VOICE_MODE:
            return {"ok": False,
                    "reason": ("voice input isn't available in this "
                               "environment (Needs SpeechRecognition, "
                               "PyAudio and faster-whisper)")}
        if self._voice_worker is not None:
            return {"ok": True, "worker": self._voice_worker}
        try:
            worker = VoiceListenWorker(self)
            worker.heard.connect(self._on_voice_heard)
            worker.mic_unavailable.connect(self._on_mic_unavailable)
            self._voice_worker = worker
            self._voice_worker_ok = True
            return {"ok": True, "worker": worker}
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "reason": str(ex)}

    def _apply_mic_permission(self):
        if not permissions.is_allowed("microphone"):
            try:
                if self._voice_gate.enabled:
                    self._voice_gate.set_enabled(False)
            except Exception:  # noqa: BLE001
                pass

    def _on_voice_chat_changed(self, enabled):
        """Gate-compatible UI hook: voice-listening flags get reset when
        the mic powers down mid-capture."""
        if not enabled:
            self._capturing_voice_command = False
            self._awaiting_confirmation = False
            self._pending_confirmation_text = None
            self._command_timeout_timer.stop()

    def voice_chat_enabled(self):
        """Public query used by settings/handlers/tests."""
        return self._voice_gate.enabled

    def set_voice_chat_enabled(self, enabled):
        """Programmatic path mirroring the long-press toggle."""
        return self._voice_gate.set_enabled(enabled)

    def _on_long_press(self):
        """Held-down long enough: this press is the voice-chat toggle,
        not a click."""
        self._long_press_fired = True
        self._voice_gate.toggle()

    def _shutdown_voice_worker(self):
        # Stops the background mic thread cleanly on quit instead of
        # letting Qt tear it down mid-listen.
        if self._voice_worker is not None:
            self._voice_worker.stop()
            self._voice_worker.resume()  # in case it was paused, so the loop can see _stop_requested
            self._voice_worker.wait(2000)

    # -- positioning -------------------------------------------------
    def _position_top_right(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        bounds = screen.availableGeometry()
        x = bounds.right() - self.width() - MARGIN_RIGHT
        y = bounds.top() + MARGIN_TOP
        self.move(x, y)

    def _available_screen_geometry(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else None

    def _snap_to_nearest_corner(self):
        bounds = self._available_screen_geometry()
        if bounds is None:
            return
        side = "left" if self.geometry().center().x() < bounds.center().x() else "right"
        x = (bounds.left() + MARGIN_RIGHT if side == "left" else
             bounds.right() - self.width() - MARGIN_RIGHT)
        y = bounds.top() + MARGIN_TOP
        self.move(x, y)

    def _restore_drag_suspended_panel(self):
        key = self._drag_suspended_panel
        if key is None:
            return
        if agent_tools.restore_circle_drag_panel(key):
            self._drag_suspended_panel = None
        else:
            self._drag_panel_restore_timer.start()

    def moveEvent(self, event):
        if hasattr(self, "_pill_reposition_timer"):
            self._pill_reposition_timer.start()
        super().moveEvent(event)

    def _physical_pixel_ratio(self):
        """Best-effort devicePixelRatio for whichever screen this circle
        is currently on — used by get_circle_rect() below to convert its
        own logical-pixel geometry into physical screen pixels, the space
        Friday's panel placement works in (see _declare_dpi_awareness).
        Returns 1.0 (a no-op) on anything that fails, which is also
        simply the correct value on Linux/macOS."""
        try:
            screen = self.screen() if hasattr(self, "screen") else None
            if screen is None:
                screen = QGuiApplication.primaryScreen()
            if screen is not None:
                dpr = screen.devicePixelRatio()
                if dpr and dpr > 0:
                    return dpr
        except Exception:  # noqa: BLE001
            pass
        return 1.0

    def get_circle_rect(self):
        """(center_x, center_y, diameter) of this circle on screen right
        now, in *physical* screen pixels — the space Friday's panel
        placement works in, not Qt's own logical pixels (see
        _physical_pixel_ratio). Used by agent_tools._AgentHost.
        get_circle_rect() to hang minimized-panel pills under the
        circle. None if, for any reason, a sane rect can't be worked out —
        the pills just fall back to a default spot, Agent Mode
        itself is entirely unaffected either way."""
        try:
            dpr = self._physical_pixel_ratio()
            g = self.geometry()
            cx = (g.x() + g.width() / 2.0) * dpr
            cy = (g.y() + g.height() / 2.0) * dpr
            diameter = max(g.width(), g.height()) * dpr
            return (cx, cy, diameter)
        except Exception:  # noqa: BLE001
            return None

    # -- what the QML circle shows -----------------------------------------
    @property
    def _last_was_error(self):
        return self._error_flag

    @_last_was_error.setter
    def _last_was_error(self, value):
        self._error_flag = bool(value)
        self._sync_visual()

    def _sync_visual(self):
        """Hand the current state to the QML circle (which animates every
        change itself); repaint the plain fallback circle otherwise."""
        if getattr(self, "_visual", None) is not None:
            self._visual.update(
                state=self._state,
                pressed=bool(getattr(self, "_pressed", False)),
                error=bool(self._error_flag),
                working=bool(self._panels_working))
        else:
            self.update()

    # -- state machine -----------------------------------------------------
    def _enter_state(self, state, show_input=True):
        self._state = state
        self._transition_timer.stop()
        self._inactivity_timer.stop()
        self._command_timeout_timer.stop()

        if state == STATE_IDLE:
            # (a panel still mid-task keeps the idle working ring spinning
            # -- Circle.qml shows it whenever state is idle and working)
            self.input_popup.hide()
            self._capturing_voice_command = False
            if self._voice_worker is not None:
                self._voice_worker.set_command_capture(False)
            # Any pending cross-check confirmation is abandoned the moment
            # we land back in Idle for any reason (cancel click, timeout,
            # inactivity) — never let a stale "yes/no" expectation survive
            # into an unrelated future interaction.
            self._awaiting_confirmation = False
            self._pending_confirmation_text = None
            # Idle is the default "ready" state now — the mic is quietly
            # listening in the background for the wake word the whole time.
            if (self._voice_worker is not None and self._voice_worker_ok
                    and self._voice_gate.enabled):
                self._voice_worker.resume()
            # Flush any proactive panel-status announcement that was
            # queued while Friday was busy (see announce_panel_event) --
            # deferred to right after this method returns (QTimer(0))
            # rather than called straight from inside _enter_state
            # itself, since _flush_panel_announcements ultimately calls
            # _show_response, which calls _enter_state again -- calling
            # back into this same method while it's still running would
            # re-enter it instead of starting a clean new call.
            if self._pending_panel_announcements:
                QTimer.singleShot(0, self._flush_panel_announcements)

        elif state == STATE_LISTENING:
            if show_input:
                # Typed text box (manual click, or the "bring up text chat"
                # voice command) — mic stays paused while you type.
                self.input_popup.show_near(self.geometry())
                self._inactivity_timer.start(LISTEN_INACTIVITY_MS)
                if self._voice_worker is not None:
                    self._voice_worker.pause()
            else:
                # Waiting for a spoken command right after the wake-word
                # acknowledgment — same waveform visual, no text box.
                self.input_popup.hide()

        elif state == STATE_LOADING:
            self.input_popup.hide()
            if self._voice_worker is not None:
                self._voice_worker.pause()

        elif state == STATE_RESPONDING:
            # Mic stays paused through the whole reply so it never hears
            # (and reacts to) Friday's own voice coming out of the speakers.
            if self._voice_worker is not None:
                self._voice_worker.pause()

        self._sync_visual()
        self._push_ide_status()

    def _push_ide_status(self):
        """Push this state into the IDE and active app-panel borders.
        self._state/_last_was_error are already current by the time
        _enter_state calls this.

        App-panel updates are posted to their Tk host without waiting;
        the IDE update is separately posted to the Qt GUI thread. This
        method can run on Qt's main thread or another thread, so neither
        path touches a window directly."""
        state, is_error = self._state, bool(self._last_was_error)
        agent_tools.report_friday_status(state, is_error)
        app = agent_tools._ide_app
        if app is None:
            return

        def _push():
            try:
                app.set_friday_status(state, is_error)
            except Exception:  # noqa: BLE001
                pass

        try:
            agent_tools._post_on_main(_push)
        except Exception:  # noqa: BLE001
            pass

    def _cancel_active_workers(self):
        """Interrupt and detach any in-flight AIWorker / confirmation worker
        so a late signal from a cancelled turn can never overwrite a new turn."""
        for attr, ok_slot, err_slot in (
            ("_worker", self._on_reply_ok, self._on_reply_err),
            ("_confirm_worker", self._on_confirmation_summary_ok, self._on_confirmation_summary_err),
        ):
            worker = getattr(self, attr, None)
            setattr(self, attr, None)
            if worker is None:
                continue
            for sig_name, slot in (("succeeded", ok_slot), ("failed", err_slot)):
                sig = getattr(worker, sig_name, None)
                if sig is not None and hasattr(sig, "disconnect"):
                    try:
                        sig.disconnect(slot)
                    except Exception:  # noqa: BLE001
                        pass
            req_stop = getattr(worker, "requestInterruption", None)
            if callable(req_stop):
                try:
                    req_stop()
                except Exception:  # noqa: BLE001
                    pass

    def toggle(self):
        if self._state == STATE_IDLE:
            self._enter_state(STATE_LISTENING)  # manual click always opens the typed box
        elif self._state == STATE_RESPONDING:
            # Interrupt whatever Friday is saying right now and drop
            # straight into actively listening for the next request --
            # no need to repeat the wake word right after cutting it off.
            self._stop_speaking()
            self._enter_state(STATE_LISTENING, show_input=False)
            self._begin_command_capture()
        else:
            # Clicking again at any point cancels back to idle -- this
            # also covers the brief Loading window where a reply has
            # arrived and speech is already being synthesized/started but
            # hasn't audibly begun yet (see _show_response), so it can't
            # keep talking a moment later after being "cancelled".
            self._cancel_active_workers()
            self._stop_speaking()
            self._enter_state(STATE_IDLE)

    def _stop_speaking(self):
        """Immediately cuts off whatever Friday is currently saying (or about
        to say). Best-effort: whichever TTS backend is actually active
        gets asked to stop right away -- see SpeechWorker.request_stop().
        Never blocks: the state machine moves on the instant this
        returns, regardless of whether the underlying audio actually
        managed to stop immediately. Safe to call even when nothing is
        speaking (e.g. plain cancel-to-idle clicks) -- it's just a no-op
        then."""
        worker = self._speech_worker
        self._speech_worker = None
        if worker is not None:
            try:
                worker.request_stop()
            except Exception:  # noqa: BLE001
                pass

    def _on_listen_activity(self, _text=None):
        # Any keystroke in the text box resets the inactivity countdown.
        if self._state == STATE_LISTENING:
            self._inactivity_timer.start(LISTEN_INACTIVITY_MS)

    def _on_listen_inactivity(self):
        if self._state == STATE_LISTENING:
            self._enter_state(STATE_IDLE)

    # -- voice input: wake word + speech-to-text ---------------------------
    def _on_voice_heard(self, text):
        """Fires for every phrase VoiceListenWorker understands, any time
        it isn't paused. Only acts on it if we're idle/background-listening
        (the wake word) or specifically waiting for the command right after
        a wake-word acknowledgment — otherwise (mid-reply, typing, etc.) it
        shouldn't be possible to get here since the mic is paused, but the
        state check is kept as a defensive no-op just in case."""
        if self._capturing_voice_command:
            self._capturing_voice_command = False
            self._command_timeout_timer.stop()
            if self._voice_worker is not None:
                self._voice_worker.set_command_capture(False)
            if self._awaiting_confirmation:
                self._on_confirmation_reply(text)
            else:
                self._handle_voice_command(text)
            return

        if self._state != STATE_IDLE:
            return  # busy with something else — ignore stray mic input

        hit, trailing = _extract_wake_command(text)
        if not hit:
            return  # not the wake word — keep quietly listening in the background

        if self._voice_worker is not None:
            self._voice_worker.pause()

        if trailing:
            # Said the whole request in one breath, e.g. "Friday, what's the
            # weather?" — skip the acknowledgment and act immediately.
            self._handle_voice_command(trailing)
        else:
            self._speak_wake_ack_then_capture()

    def _speak_wake_ack_then_capture(self):
        self._enter_state(STATE_LISTENING, show_input=False)
        ack = random.choice(WAKE_ACK_PHRASES)
        self._voice_ack_worker = SpeechWorker(ack, parent=self)
        self._voice_ack_worker.finished_speaking.connect(self._begin_command_capture)
        self._voice_ack_worker.finished.connect(self._voice_ack_worker.deleteLater)
        self._voice_ack_worker.start()

    def _begin_command_capture(self):
        if self._state != STATE_LISTENING:
            return  # cancelled (e.g. clicked away) while the ack was playing
        self._capturing_voice_command = True
        self._command_timeout_timer.start(COMMAND_CAPTURE_TIMEOUT_MS)
        if self._voice_worker is not None:
            self._voice_worker.set_command_capture(True)
            self._voice_worker.resume()

    def _on_command_capture_timeout(self):
        # Waited long enough after the acknowledgment and heard nothing
        # usable — quietly go back to background wake-word listening rather
        # than leaving the waveform up indefinitely.
        if self._capturing_voice_command:
            self._capturing_voice_command = False
            if self._voice_worker is not None:
                self._voice_worker.set_command_capture(False)
            self._enter_state(STATE_IDLE)

    def _handle_voice_command(self, text):
        normalized = _normalize_for_wake_check(text)
        if any(phrase in normalized for phrase in TEXT_CHAT_TRIGGER_PHRASES):
            self._enter_state(STATE_LISTENING)  # typed box (show_input defaults True)
            return
        if not text.strip():
            self._enter_state(STATE_IDLE)
            return
        if _needs_confirmation(text):
            self._start_confirmation(text)
            return
        self._on_query_submitted(text)

    # -- voice cross-check confirmation -------------------------------------
    def _start_confirmation(self, text):
        """Kicks off the summary call for a long/action-sounding spoken
        request (see _needs_confirmation) instead of acting on it right
        away. `text` is kept verbatim in _pending_confirmation_text and is
        what actually runs, unmodified, once the user confirms -- the
        summary is only ever used for the spoken question back to them."""
        self._cancel_active_workers()
        self._pending_confirmation_text = text
        self._enter_state(STATE_LOADING)
        self._confirm_worker = AIWorker(text, parent=self, summarize_only=True)
        self._confirm_worker.succeeded.connect(self._on_confirmation_summary_ok)
        self._confirm_worker.failed.connect(self._on_confirmation_summary_err)
        self._confirm_worker.finished.connect(self._confirm_worker.deleteLater)
        self._confirm_worker.start()

    def _on_confirmation_summary_ok(self, summary_text):
        sender = self.sender() if hasattr(self, "sender") else None
        if sender is not None and sender is not self._confirm_worker:
            return
        if self._state != STATE_LOADING:
            return  # cancelled while the summary call was in flight
        if not summary_text or not summary_text.strip():
            # Nothing usable came back for the question itself -- don't
            # leave the user waiting on a confirmation that was never
            # actually asked; just run the request for real instead.
            pending = self._pending_confirmation_text
            self._pending_confirmation_text = None
            if pending:
                self._on_query_submitted(pending)
            else:
                self._enter_state(STATE_IDLE)
            return
        self._awaiting_confirmation = True
        self._last_was_error = False
        # Logged as its own real exchange -- a genuine question Friday
        # asked out loud -- even though the pending action itself (the
        # original verbatim request) gets logged separately, as its own
        # normal turn, once it actually runs for real (see
        # _on_confirmation_reply below / _on_reply_ok above). Without
        # this, the cross-check question-and-answer dance would be a
        # silent gap in "every conversation."
        memory.remember_recent_turn("friday", summary_text)
        memory.log_turn_async("friday", summary_text)
        # Reuses the normal speak-then-listen-for-a-follow-up machinery
        # (_show_response -> ... -> _finish_responding -> LISTENING +
        # _begin_command_capture) unchanged -- the only difference is what
        # happens to whatever gets captured next, handled by the
        # _awaiting_confirmation check in _on_voice_heard above.
        self._show_response(summary_text, speak=True)

    def _on_confirmation_summary_err(self, _message):
        # The summary call itself failed for a technical reason (provider
        # hiccup, no key, etc.) -- rather than making the user repeat their
        # whole request, just run it for real without the cross-check this
        # one time, same graceful-degradation spirit as every other
        # fallback in this file.
        if self._state != STATE_LOADING:
            return
        pending = self._pending_confirmation_text
        self._pending_confirmation_text = None
        if pending:
            self._on_query_submitted(pending)
        else:
            self._enter_state(STATE_IDLE)

    def _on_confirmation_reply(self, text):
        """Fires once for whatever's captured right after Friday asks its
        cross-check question. Confirmed -> the original verbatim request
        runs for real (full tool access, same as any other command);
        anything else (plain "no", a correction, an unrelated reply) ->
        asked to just restate it fresh, no need to repeat the wake word."""
        self._awaiting_confirmation = False
        original = self._pending_confirmation_text
        self._pending_confirmation_text = None
        # The user's actual spoken reply to the cross-check question --
        # logged here regardless of which branch runs next, same
        # "complete the dialogue" reasoning as the question itself above.
        if text:
            memory.remember_recent_turn("user", text)
            memory.log_turn_async("user", text)
        if original and _is_affirmative(text):
            self._on_query_submitted(original)
        else:
            self._last_was_error = False
            reply = "My mistake — go ahead and say that again."
            memory.remember_recent_turn("friday", reply)
            memory.log_turn_async("friday", reply)
            self._show_response(reply, speak=True)

    def _on_mic_unavailable(self, reason):
        # `reason` is already a complete, friendly sentence from
        # VoiceListenWorker (e.g. "...voice mode is disabled; click the
        # circle to type instead."), so it's shown/spoken as-is.
        self._voice_worker_ok = False
        self._show_response(reason, speak=True)

    def _auto_continue_pending_decision(self, question):
        """Fires when self._decision_tracker's 2-minute no-reply timeout
        elapses (see the _PendingDecisionTracker block near
        _on_qt_main_thread) -- nobody answered Friday's last
        pause-for-a-major-decision question. Per personality.md's Agent
        Mode section, re-enters the normal query pipeline with a
        synthetic system-level nudge standing in for the user's own next
        message, so the usual AIWorker -> _show_response -> memory flow
        handles the follow-through -- spoken aloud exactly like any
        other reply.
        """
        if self._state != STATE_IDLE:
            # Something else is already happening on this surface (a new
            # real command, mid-reply, etc.) -- don't barge in; whatever
            # that is already superseded the stale pause.
            return
        synthetic = (
            "(System note, not from the user: about two minutes have "
            "passed with no reply to your last question — \"%s\". No one "
            "is coming back to answer it right now. Per the 2-minute "
            "unanswered-pause rule, decide the most professional, "
            "reasonable option yourself, say plainly that you're "
            "proceeding without a reply and why, and then actually carry "
            "out the pending work.)" % question
        )
        self._on_query_submitted(synthetic, is_auto_continue=True)

    def _retry_after_connectivity(self, original_text):
        """Fires when self._connectivity_retry detects the internet is
        back after the circle's own query failed with
        CONNECTIVITY_ERROR_TAG (see _on_reply_err below). Re-submits the
        exact original query -- it never actually ran the first time, so
        this is a genuine retry, not a continuation -- through the
        normal pipeline, so it ends up spoken/remembered exactly like
        any other reply once it succeeds.
        """
        if self._state != STATE_IDLE:
            return  # something else already superseded the stalled request
        self._on_query_submitted(original_text, is_auto_continue=True)

    def _on_panel_status(self, key, status):
        """agent_tools register_panel_status_listener hook: keep the set
        of panels currently mid-task and the idle working-ring spinner
        in sync. Never raises into agent_tools (it iterates listeners
        inside try/except anyway)."""
        if status in agent_tools.PANEL_WORKING_STATUSES:
            self._panels_working.add(key)
        else:
            self._panels_working.discard(key)
        self._sync_working_ring()

    def _sync_working_ring(self):
        """The orange working ring shows while Friday is idle and a panel
        is mid-task. During any real circle interaction that state's own
        animation supersedes it -- the panel keeps working, the ring
        pauses visually, and resumes the moment Friday is idle again
        (all decided in Circle.qml from state + working)."""
        self._sync_visual()

    def _on_panel_restored(self, key):
        """A tracked panel just became visible again: if Friday finished
        work there while it was minimized, speak the FULL report now (the
        short 'Sir, the IDE is done...' cue already fired when the work
        completed). The panel itself still displays its own reply, so the
        report lands in both places, per the agreed design."""
        text = agent_tools.take_panel_report(key)
        if not text:
            return
        label = "IDE" if key == "ide" else str(key).title()
        # Voice has a practical upper bound; the full text stays on the
        # panel for anything longer.
        spoken = text if len(text) <= 1200 else text[:1200].rsplit(" ", 1)[0] + " …(full report on the panel)"
        self.announce_panel_event(
            f"Reporting what was done in the {label}, sir. {spoken}")

    def announce_panel_event(self, text):
        """Best-effort proactive notification that some OTHER minimized
        panel's status just changed -- e.g. "Sir, the IDE needs your
        permission before proceeding." or "The IDE is done with its
        task, sir." Only ever worth calling for a panel that's actually
        minimized right now (see agent_tools.is_panel_minimized): the
        whole premise is that its real window isn't on screen, so there
        is nothing else to cue the user that something happened.

        Unlike _ide_speak_label's purely cosmetic hover announcement
        (silently dropped whenever Friday isn't idle, never queued),
        these are substantive enough to be worth not losing: queued in
        self._pending_panel_announcements and spoken either right away
        (if idle right now) or the next time _enter_state naturally
        lands back in Idle (see there), oldest first.
        """
        if not text:
            return
        if not permissions.is_allowed("announcements"):
            return  # Settings -> Permissions: spoken status updates off
        if (self._pending_panel_announcements
                and self._pending_panel_announcements[-1] == text):
            return  # the exact same announcement is already queued
        self._pending_panel_announcements.append(text)
        if self._state == STATE_IDLE:
            self._flush_panel_announcements()

    def speak_panel_summary(self, text):
        """A panel's spoken task summary (e.g. the IDE's "I've built and
        checked the calculator..."). Same idle-aware queue as
        announce_panel_event, but it's a reply to the user's own request,
        so it follows "voice replies" (checked by the caller and again
        in _show_response) rather than the "announcements" switch."""
        if not text:
            return
        if (self._pending_panel_announcements
                and self._pending_panel_announcements[-1] == text):
            return
        self._pending_panel_announcements.append(text)
        if self._state == STATE_IDLE:
            self._flush_panel_announcements()

    def _flush_panel_announcements(self):
        """Speaks the oldest still-pending panel-status announcement, if
        Friday is actually idle right now (never interrupts a live
        voice/typed exchange or a reply already in flight) and there is
        one -- see announce_panel_event. More than one queued
        announcement drains naturally over time: _finish_responding's
        own path back through _enter_state(STATE_IDLE) calls this again
        once each one finishes.
        """
        if self._state != STATE_IDLE or not self._pending_panel_announcements:
            return
        text = self._pending_panel_announcements.pop(0)
        self._last_was_error = False
        self._show_response(text, speak=True)
        memory.remember_recent_turn("friday", text)
        memory.log_turn_async("friday", text)

    # -- talking to Gemini ---------------------------------------------------
    def _on_query_submitted(self, text, is_auto_continue=False):
        if not is_auto_continue:
            # A real message just arrived on this surface -- any
            # previously-armed 2-minute pause timer no longer needs to
            # fire; this message (whether or not it actually answers the
            # pending question) is handled the normal way below instead.
            self._decision_tracker.cancel()
            # Same for a stalled connectivity retry -- the user sending
            # a new request supersedes whatever previously failed.
            self._connectivity_retry.cancel()
        self.input_popup.hide()
        if not is_auto_continue:
            # Zero-AI fast path: a bare "open <panel>" request opens
            # the panel locally RIGHT NOW -- no worker, no model call,
            # no seconds of latency for what is a purely local UI
            # action. Anything else falls through to AIWorker below
            # exactly as before.
            if self._open_panel_instant_if_recognized(text) is not None:
                return
        self._cancel_active_workers()
        self._enter_state(STATE_LOADING)

        # Remembered so _on_reply_ok below can log *both* sides of this
        # exchange to the conversation log once the reply actually comes
        # back -- AIWorker's own succeeded signal only carries the reply
        # text, not the original query.
        self._last_query_text = text

        self._worker = AIWorker(text, parent=self)
        self._worker.succeeded.connect(self._on_reply_ok)
        self._worker.failed.connect(self._on_reply_err)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_reply_ok(self, text):
        sender = self.sender() if hasattr(self, "sender") else None
        if sender is not None and sender is not self._worker:
            return
        if self._state != STATE_LOADING:
            return  # user cancelled while we were waiting
        self._last_was_error = False
        # Strip {{SPOKEN: ...}} so the raw tag is never spoken aloud or
        # logged into memory when a model emits the IDE-style summary tag.
        text, spoken_summary = _extract_spoken_summary(text)
        # 2-minute unanswered-pause autonomy rule: strip the control tag
        # before anything below ever speaks it, shows it, or feeds it
        # back into memory -- it's a pure signal, never literal content
        # (see _extract_await_decision's docstring) -- and remember
        # whether to arm this surface's own pause timer once the reply
        # has actually gone out.
        text, is_pending_decision = _extract_await_decision(text)
        # Defense-in-depth only -- the circle is voice/spoken, where
        # {{OPTIONS: ...}} (Task 65's IDE-chat-only Permission tag) has
        # no meaning; personality.md never tells the model to use it
        # here. Still run it and discard the parsed list so the raw tag
        # itself is stripped and never spoken aloud if a model ever
        # emits it on this surface anyway (see _extract_decision_options's
        # module comment).
        text, _unused_decision_options = _extract_decision_options(text)
        spoken_text = spoken_summary if spoken_summary else text
        self._show_response(spoken_text, speak=True)
        # Memory logging below uses the cue-stripped text (speech_delivery.md's
        # bracket "stage directions" like [pause]/[sighs] removed), not the
        # raw reply handed to _show_response/SpeechWorker above -- those cues
        # only mean something as timing/volume instructions for speech, and
        # would otherwise sit as literal bracket noise in conversation
        # history that gets fed back to the model as future context.
        clean_text = _strip_cues_for_display(text) if text else text
        # Automatic half of memory (see memory.py's module docstring):
        # every successful exchange is logged + embedded in the
        # background, with no tool call needed, so Friday can recall it
        # later even if nothing in it was ever explicitly "remembered".
        # Fire-and-forget and started only *after* _show_response above
        # -- logging must never add latency to a reply the user is
        # already waiting on. Error replies are deliberately not logged
        # here (see _on_reply_err) -- nothing about a quota/auth error
        # message is worth recalling later.
        #
        # remember_recent_turn() runs first and synchronously (no
        # embedding, no disk I/O) -- it's what makes the *very next*
        # message, even one typed a second later, already able to see
        # this exchange, without waiting on log_turn_async()'s slower
        # background embedding call to actually land. See memory.py's
        # "Recent-turns buffer" section for the full story -- this is
        # what closes the "I just told you X and you forgot" gap.
        query = getattr(self, "_last_query_text", "")
        if query:
            memory.remember_recent_turn("user", query)
            memory.log_turn_async("user", query)
        if clean_text:
            memory.remember_recent_turn("friday", clean_text)
            memory.log_turn_async("friday", clean_text)
        if is_pending_decision:
            # Already on the Qt main thread here (see _on_reply_ok's own
            # callers -- AIWorker.succeeded is connected to this bound
            # method, which Qt auto-delivers via a queued connection
            # onto CircleOverlay's own thread), so arm() -- which starts
            # a real QTimer -- can be called directly, no
            # _on_qt_main_thread marshaling needed (unlike the IDE
            # chat's own on_ok, which runs on a plain background thread).
            self._decision_tracker.arm(clean_text or text)

    def _on_reply_err(self, message):
        sender = self.sender() if hasattr(self, "sender") else None
        if sender is not None and sender is not self._worker:
            return
        if self._state != STATE_LOADING:
            return
        # `message` already comes with a friendly emoji/context prefix
        # from AIWorker (e.g. quota/auth/model errors from either provider).
        self._last_was_error = True
        self._show_response(message, speak=False)
        # "Lost internet mid-task, retry once it's back" -- only for a
        # genuine connectivity failure (see CONNECTIVITY_ERROR_TAG); a
        # bad API key or quota limit would just fail the same way again,
        # so those are left for the user to actually address instead of
        # being silently retried forever.
        if message and CONNECTIVITY_ERROR_TAG in message:
            query = getattr(self, "_last_query_text", "")
            if query:
                # Already on the Qt main thread here (see _on_reply_ok's
                # own comment just above for why) -- arm() can be called
                # directly, no _on_qt_main_thread marshaling needed.
                self._connectivity_retry.arm(query)

    def _show_response(self, text, speak):
        """Deliberately never displays `text` anywhere on screen: the
        reply is audible only (via the TTS call below), never shown as
        a readable bubble, by design -- nothing in this method renders
        `text` itself, it's only used to size the speech-safety timer
        below.

        When speech is going to play, this stays in Loading (the
        spinner) rather than jumping straight to Responding: Piper's
        one-time voice-model warm-up and its actual synthesis both take
        a visible beat, and switching to the "talking" animation before
        there's any sound to go with it looks like it's lying. Instead,
        _on_speech_started -- fired the instant the speech worker is
        actually about to produce audio -- is what flips it to
        Responding, keeping the animation in sync with the sound.
        """
        will_speak = (speak and ENABLE_SPEECH and bool(text.strip())
                      and permissions.is_allowed("voice_replies"))

        if not will_speak:
            # Nothing will be spoken (TTS off/unavailable/empty reply) —
            # no speech signals are coming, so just show Responding right
            # away, timed as a rough "reading time" instead.
            self._enter_state(STATE_RESPONDING)
            duration = max(MIN_RESPONSE_MS, min(
                MAX_RESPONSE_MS,
                len(_strip_cues_for_display(text)) * MS_PER_CHAR))
            self._transition_timer.start(duration)
            return

        # Speech is coming -- stay in Loading until it actually starts.
        # This timer is a generous fallback covering both "waiting for
        # speech to start" and (once it has) "waiting for it to finish",
        # in case TTS hangs or crashes without ever emitting its signals.
        self._enter_state(STATE_LOADING)
        self._transition_timer.start(MAX_SPEECH_SAFETY_MS)

        self._speech_worker = SpeechWorker(text, parent=self)
        self._speech_worker.started_speaking.connect(self._on_speech_started)
        self._speech_worker.finished_speaking.connect(self._on_speech_finished)
        self._speech_worker.finished.connect(self._speech_worker.deleteLater)
        self._speech_worker.start()

    def _on_speech_started(self):
        # The active speech worker is actually about to produce audio --
        # this is what flips the circle into its "talking" animation, in
        # sync with the sound instead of ahead of it.
        if self._state == STATE_LOADING and self._speech_worker is not None:
            self._enter_state(STATE_RESPONDING)
            # Restart the safety net now that real speaking has begun, in
            # case finished_speaking never arrives for some reason.
            self._transition_timer.start(MAX_SPEECH_SAFETY_MS)

    def _on_speech_finished(self):
        # As soon as speaking wraps up, move on right away instead of
        # waiting out the full safety-net timer.
        self._finish_responding()

    def _finish_responding(self):
        # The response bubble/equalizer stays up for as long as it's
        # speaking (or, before that, the spinner stays up while speech is
        # still starting -- see _show_response/_on_speech_started). Once
        # done (or the safety-net timer fires either way), move into a
        # brief actively-listening window instead of dropping straight
        # back to idle — same place clicking mid-response jumps to, and
        # the same mechanism the wake-word ack uses: no need to repeat the
        # wake word for a quick follow-up. If nothing comes in within
        # COMMAND_CAPTURE_TIMEOUT_MS, _on_command_capture_timeout() falls
        # back to Idle (background wake-word listening) on its own.
        if self._state in (STATE_RESPONDING, STATE_LOADING):
            self._enter_state(STATE_LISTENING, show_input=False)
            self._begin_command_capture()

    # -- painting ------------------------------------------------------
    def paintEvent(self, event):
        """Only used when QtQuick couldn't load: a plain, static circle in
        the state's colour so Friday is still visible and clickable. The
        real visuals and animations are in friday_overlay/qml/Circle.qml."""
        if self._visual is not None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        big = self._state in (STATE_LISTENING, STATE_RESPONDING)
        diameter = BASE_DIAMETER * (ACTIVE_SCALE if big else 1.0)
        rect = QRectF(0, 0, diameter, diameter)
        rect.moveCenter(QRectF(0, 0, self.width(), self.height()).center())
        if self._state == STATE_RESPONDING:
            border = BORDER_COLOR_ERROR if self._error_flag else BORDER_COLOR_RESPONDING
        elif self._state == STATE_LISTENING:
            border = BORDER_COLOR_LISTENING
        elif self._state == STATE_IDLE and self._panels_working:
            border = BORDER_COLOR_WORKING
        else:
            border = BORDER_COLOR
        painter.setBrush(QBrush(FILL_COLOR))
        painter.setPen(QPen(border, BORDER_WIDTH))
        painter.drawEllipse(rect)

    def resizeEvent(self, event):
        if self._visual_view is not None:
            self._visual_view.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    # -- pointer ---------------------------------------------------------
    def leaveEvent(self, event):
        # The circle doesn't react to hovering; only a press shows (and is
        # released if the pointer slips off mid-press).
        if self._pressed:
            self._pressed = False
            self._sync_visual()

    # -- click to toggle state / drag to move -----------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._press_global_pos = event.globalPosition().toPoint()
            self._dragged = False
            # potential long-press (hold to toggle voice chat) -- canceled
            # by mouse movement (drag) or an early release (normal click)
            self._long_press_fired = False
            self._long_press_timer.start(LONG_PRESS_MS)
            self._pressed = True
            self._sync_visual()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None:
            current = event.globalPosition().toPoint()
            if (not self._dragged and
                    (current - self._press_global_pos).manhattanLength() > 4):
                self._dragged = True
                self._long_press_timer.stop()  # gesture became a drag
                self._pressed = False
                self._sync_visual()
                self._drag_panel_restore_timer.stop()
                if self._drag_suspended_panel is None:
                    self._drag_suspended_panel = (
                        agent_tools.minimize_active_panel_for_circle_drag())
            if self._dragged:
                pos = current - self._drag_offset
                bounds = self._available_screen_geometry()
                if bounds is not None:
                    max_x = max(bounds.left(), bounds.right() - self.width() + 1)
                    max_y = max(bounds.top(), bounds.bottom() - self.height() + 1)
                    pos.setX(max(bounds.left(), min(pos.x(), max_x)))
                    pos.setY(max(bounds.top(), min(pos.y(), max_y)))
                self.move(pos)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._long_press_timer.stop()
            self._pressed = False
            self._sync_visual()
            if self._long_press_fired:
                # that press already toggled voice chat at the timeout --
                # it must not also open the input popup on release
                self._long_press_fired = False
            elif not self._dragged:
                self.toggle()
            if self._dragged:
                self._snap_to_nearest_corner()
                if self._drag_suspended_panel is not None:
                    self._drag_panel_restore_timer.start()
            self._drag_offset = None
            self._press_global_pos = None
            self._dragged = False

    def _open_panel_instant_if_recognized(self, text, speak=True):
        """Zero-AI "open <panel>" path (see _resolve_panel_open_command):
        opens the panel right here -- no AIWorker, no model round trip --
        and mirrors _on_reply_ok's own memory bookkeeping so the exchange
        is recallable next turn exactly like a model-answered one would
        be. Returns the open result message, or None when `text` isn't a
        recognized bare panel request (caller then runs the AI path)."""
        key = _resolve_panel_open_command(text)
        if not key:
            return None
        msg = agent_tools.open_app(key)
        self._last_query_text = text
        self._show_response(msg or "", speak=speak)
        memory.remember_recent_turn("user", text)
        memory.log_turn_async("user", text)
        clean = _strip_cues_for_display(msg) if msg else msg
        if clean:
            memory.remember_recent_turn("friday", clean)
            memory.log_turn_async("friday", clean)
        return msg

    def _open_panel_by_key(self, key):
        """Point-and-click half of the instant-open path (right-click
        menu): open it, and don't speak or narrate
        anything -- the panel popping up IS the feedback."""
        agent_tools.open_app(key)

    # -- right-click menu --------------------------------------------------
    def _menu_side(self):
        """Where the right-click menu's arrows point: toward the middle of
        the screen -- "left" with the circle on the right half."""
        from friday_overlay.side import widget_on_right
        return "left" if widget_on_right(self) else "right"

    def _build_context_menu(self):
        side = self._menu_side()
        menu = QMenu(self)
        menu.setProperty("fridayArrowSide", side)
        menu.setStyleSheet(_menu_stylesheet(arrow_side=side))
        open_menu = menu.addMenu("Open panel (instant -- no AI)")
        _SubmenuSide(open_menu, side)
        for key, meta in app_panels.KNOWN_APPS.items():
            act = open_menu.addAction(meta["label"])
            act.triggered.connect(lambda _=False, k=key: self._open_panel_by_key(k))
        theme_menu = self._build_theme_menu(menu)
        _SubmenuSide(theme_menu, side)
        menu.addMenu(theme_menu)
        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_action)
        return menu

    def _build_theme_menu(self, parent):
        """Theme > Grey (default) / Black / White -- every open panel
        follows, and the choice is remembered."""
        theme_menu = QMenu("Theme", parent)
        theme_menu.setStyleSheet(_menu_stylesheet(
            arrow_side=parent.property("fridayArrowSide") or "right"))
        group = QActionGroup(theme_menu)
        group.setExclusive(True)
        now = friday_theme.live()
        for name in friday_theme.THEME_NAMES:
            label = friday_theme.LABELS[name]
            if name == friday_theme.DEFAULT:
                label += " (default)"
            act = QAction(label, theme_menu)
            act.setCheckable(True)
            act.setChecked(name == now)
            act.setData(name)
            act.triggered.connect(lambda _=False, n=name: self.set_theme(n))
            group.addAction(act)
            theme_menu.addAction(act)
        return theme_menu

    def set_theme(self, name):
        """Switch Friday's theme for every open panel (grey/black/white)."""
        return friday_theme.set_theme(name)

    def contextMenuEvent(self, event):
        menu = self._build_context_menu()
        pos = event.globalPos()
        if menu.property("fridayArrowSide") == "left":
            # open toward the middle of the screen: to the left of the pointer
            pos = pos - QPoint(menu.sizeHint().width(), 0)
        menu.exec(pos)


# How long the circle must be HELD (not clicked, not dragged) before
# the press counts as the voice-chat toggle gesture -- long enough to
# be deliberate, short enough not to feel sluggish.
LONG_PRESS_MS = 900


def _declare_dpi_awareness():
    """Windows only: explicitly request Per-Monitor-V2 DPI awareness for
    this process, so that —
    Win32 APIs return coordinates *virtualized* (i.e. silently rescaled)
    to whatever DPI the *calling* process claims to be aware of, not the
    real physical pixels, unless the caller has actually opted in.
    Without this, on any display with Windows scaling other than 100%
    CircleOverlay.get_circle_rect() (which converts its own logical
    on-screen position into physical pixels, for panel placement and the
    minimize pills)
    would drift or land in the wrong place entirely — this must run
    before QApplication() so Qt doesn't get to decide DPI awareness for
    us first."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(
                ctypes.c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        except (AttributeError, OSError):
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_DPI_AWARE
            except (AttributeError, OSError):
                ctypes.windll.user32.SetProcessDPIAware()  # Vista+ fallback
    except Exception:  # noqa: BLE001
        pass  # never let a platform quirk here block startup


def _hide_console_window():
    """Hide the console attached to python.exe without hiding Qt windows."""
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_console_window = kernel32.GetConsoleWindow
    get_console_window.restype = wintypes.HWND
    console = get_console_window()
    if console:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        show_window = user32.ShowWindow
        show_window.argtypes = (wintypes.HWND, ctypes.c_int)
        show_window.restype = wintypes.BOOL
        show_window(console, 0)


def _force_close_ide():
    """Wired to QApplication.aboutToQuit: whatever is quitting Friday --
    the right-click Quit action, Ctrl+C, a hard process kill via the
    task manager, anything -- takes the IDE down with it too, since it's
    one of Friday's own windows now and not a separate process that could
    be left orphaned behind. No panel Friday ever creates should be able to
    outlive Friday itself.

    The IDE windows live on the Qt GUI thread; closing them is posted
    there (agent_tools._post_on_main), same as every other cross-thread
    call into the IDE. Bounded wait so a wedged event loop can never
    hang Friday's own shutdown.
    """
    if not agent_tools._ide_apps:
        return
    try:
        # Fire-and-forget on the GUI thread; close the full workspace
        # group before Friday's Qt process exits.
        agent_tools._post_on_main(agent_tools._close_workspace_group)
        app_ = QApplication.instance()
        deadline = time.time() + 2.0
        while time.time() < deadline and agent_tools._ide_apps:
            if app_ is not None:
                try:
                    app_.processEvents()
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(0.05)
    except Exception:  # noqa: BLE001
        pass


def _running_qthreads():
    """Every Python-created QThread that is still running (speech, AI calls,
    the mic listener, the Chat's read-aloud ...)."""
    import gc
    found = []
    for obj in gc.get_objects():
        try:
            if isinstance(obj, QThread) and obj.isRunning():
                found.append(obj)
        except (RuntimeError, ReferenceError):   # C++ side already gone
            continue
    return found


def _stop_background_threads(timeout=3.0):
    """Wired to QApplication.aboutToQuit (and run once more after the event
    loop ends): ask Friday's speech threads to stop and give every running
    QThread a moment to finish. Qt aborts the whole process with "QThread:
    Destroyed while thread is still running" if one is torn down mid-run --
    e.g. quitting while Kokoro is still loading its model. Returns the
    threads that are still running afterwards."""
    threads = _running_qthreads()
    for thread in threads:
        stop = getattr(thread, "request_stop", None)      # SpeechWorker
        if callable(stop):
            try:
                stop()
            except Exception:  # noqa: BLE001
                pass
    deadline = time.monotonic() + timeout
    for thread in threads:
        remaining = int((deadline - time.monotonic()) * 1000)
        if remaining <= 0:
            break
        try:
            thread.wait(remaining)
        except (RuntimeError, ReferenceError):
            pass
    return _running_qthreads()


def _exit_without_thread_abort(code):
    """Leave the process. If a background thread is still busy (a slow AI
    request, a model that is still loading) end the process directly --
    the OS stops the thread -- instead of letting Qt abort on it."""
    if _stop_background_threads(timeout=1.0):
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:  # noqa: BLE001
            pass
        os._exit(code if isinstance(code, int) else 0)
    sys.exit(code)


def _init_web_engine():
    """Qt WebEngine (the Browser panel's Chromium) has to be initialised
    before the QApplication exists. Never blocks startup if it's missing."""
    try:
        import friday_browser
        friday_browser.initialize_web_engine()
    except Exception as exc:  # noqa: BLE001
        print(f"[Friday] Browser panel unavailable: {exc}")


def main():
    _declare_dpi_awareness()
    _init_web_engine()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    # Built here, on the real Qt GUI thread, before anything else can
    # possibly need it -- see _on_qt_main_thread()'s docstring. Must be
    # constructed on this thread specifically (a QObject's thread
    # affinity is whichever thread creates it); it then lives for the
    # rest of the process.
    global _main_thread_invoker
    _main_thread_invoker = _MainThreadInvoker()

    overlay = CircleOverlay()

    # Lets the IDE's embedded "Friday AI Chat" panel (shown only while
    # agent-controlled) talk to the exact same AI brain this circle
    # uses. agent_tools' own IDE-lifecycle tools reach across onto
    # the Qt GUI thread by themselves (see agent_mode_on()/
    # _QtThreadBridge) -- nothing
    # to wire up here for that any more.
    agent_tools.set_chat_handler(_ide_chat_ask)
    agent_tools.set_chat_stop_handler(_ide_chat_stop)

    # Lets the IDE's minimize pill know where this circle currently is on
    # screen, so it hangs right under it -- see get_circle_rect()'s
    # docstring for the None-is-fine fallback.
    agent_tools.set_circle_rect_provider(overlay.get_circle_rect)

    # Lets the IDE's minimized-panel "pill" (shown near the circle while
    # the IDE is minimized) speak its own name aloud on hover, through
    # Friday's own voice -- purely cosmetic, see set_speak_label_handler's
    # docstring for the silent-no-op fallback.
    agent_tools.set_speak_label_handler(_ide_speak_label)

    app.aboutToQuit.connect(_force_close_ide)
    app.aboutToQuit.connect(_stop_background_threads)
    import token_meter
    app.aboutToQuit.connect(token_meter.flush)   # usage is batched to disk

    overlay.show()
    _hide_console_window()
    _exit_without_thread_abort(app.exec())


if __name__ == "__main__":
    main()
