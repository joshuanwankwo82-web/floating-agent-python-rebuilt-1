"""model_router.py -- Friday's automatic model router.

The models the user adds in Settings -> Keys & Connect are the only
models Friday ever calls. There are no built-in model names and no .env
keys. The user never assigns a model to a job either: for every step
(classify a request, chat, plan, code, review, write) this module ranks
the chat models that are actually configured and picks the best fit.

How a step's models are ranked (best first):

1. Capability -- only callable chat models take part (a known dialect,
   a key and a model name; act_script filters those). A model whose name
   says it is not a chat model (an embedding or image model put in a
   text slot) drops out unless nothing else is left. Steps that carry
   images prefer models that can see them. A model that stores its
   context length gets a nudge for very long inputs.
2. Score -- model_rank's standing among all scored text models
   (0..100). A measured score (Artificial Analysis / Arena) beats an
   estimate (from price or family): estimates are pulled halfway toward
   "unscored" and docked a little. An unscored model counts as a bit
   below average rather than as zero.
3. Health -- the last Settings check (connected / error) and this
   session's recent failures. A model that just failed sinks for a few
   minutes; a success clears that at once.
4. Balanced cost and speed, per step profile:
     fast    -- classify, chat replies: light, quick models win,
                still weighted by quality so a tiny model doesn't.
     strong  -- understanding, planning, verifying, reviewing, judging:
                the strongest model wins.
     coding  -- strong plus tool calling, with a nudge for code models.
     writing -- the best text quality.
5. Independence -- callers pass the producer as `exclude`, so a
   reviewer is never the model that did the work. When that is
   impossible (one model configured) the pick is flagged `degraded` and
   callers say so plainly.

Ties keep the order the user added the models in, so with no scores at
all routing is predictable. Nothing here makes a network call or raises
into callers. Scripts and pipelines name a role, never a model.
"""
from __future__ import annotations

import re
import threading
import time

# -- step profiles -------------------------------------------------------------

# Role (what a pipeline step is doing) -> profile (what it needs).
ROLE_PROFILE = {
    "classify": "fast",     # route a request: sequential / fan_out / debate
    "voice": "fast",        # Friday's own chat replies (circle, Chat panel)
    "chat": "fast",
    "thinking": "strong",   # understand the task, write the contract
    "planning": "strong",
    "verify": "strong",
    "reasoning": "strong",  # review, critic, adjudicator, aggregator
    "review": "strong",
    "coding": "coding",     # IDE work: strong + tool calling
    "debug": "coding",      # the debugging worker: same needs as coding
                            # (strongest + tools), its own ROLE so logs,
                            # labels and future debug-specific tuning have
                            # a name to hang on -- see act_script.run_debug
    "writing": "writing",   # whole-artifact drafting (Debate's author)
    "understand": "fast",   # Act Scripts: read the task, pick kind + effort
    "browse": "browse",     # Act Scripts: drive a web page one action at a time
}

PROFILE_LABELS = {
    "fast": "fast pick",
    "strong": "strongest pick",
    "coding": "coding pick",
    "writing": "writing pick",
    "browse": "browsing pick",
}

# Dialects and major gateways whose harness path drives native function
# calling. Arbitrary unknown custom servers stay unbonused until verified,
# while endpoints that fell back to text mode at runtime lose the bonus.
NATIVE_TOOL_KINDS = ("gemini", "groq", "mistral", "ollama")
_KNOWN_NATIVE_TOOL_HOSTS = (
    "api.openai.com",
    "api.anthropic.com",
    "openrouter.ai",
    "api.deepseek.com",
    "api.x.ai",
    "api.together.xyz",
    "api.fireworks.ai",
    "generativelanguage.googleapis.com",
    "api.groq.com",
    "api.mistral.ai",
)


def _has_native_tools(entry: dict) -> bool:
    kind = str(entry.get("check_kind") or "").strip().lower()
    base = str(entry.get("base_url") or "").strip()
    model = str(entry.get("model") or "").strip()
    style = str(entry.get("api_style") or "").strip().lower()
    try:
        from harness import adapters as _adapters  # noqa: PLC0415
        norm_base = base.rstrip("/")
        for cache_key, active in list(_adapters._TEXT_MODE_CACHE.items()):
            if active and len(cache_key) == 3 and cache_key[2] == model and cache_key[1] == norm_base:
                return False
    except Exception:  # noqa: BLE001
        pass
    if kind in NATIVE_TOOL_KINDS or style == "anthropic":
        return True
    if base:
        from urllib.parse import urlsplit  # noqa: PLC0415
        raw = base if "://" in base else f"https://{base}"
        host = (urlsplit(raw).hostname or "").lower()
        if any(host == h or host.endswith("." + h) for h in _KNOWN_NATIVE_TOOL_HOSTS):
            return True
    return False

UNSCORED_STANDING = 35.0     # an unscored model ranks a little below average
ESTIMATE_PENALTY = 5.0       # measured beats estimated at a similar standing
FAILURE_WINDOW_SECONDS = 600  # how long a failure keeps a model sunk
FAILURE_PENALTY = 30.0
FAILURE_PENALTY_MAX = 90.0

_LIGHT_WORDS = ("flash", "lite", "mini", "nano", "small", "haiku", "instant",
                "turbo", "fast", "tiny", "air", "ministral", "8b", "7b", "3b")
_HEAVY_WORDS = ("pro", "opus", "large", "ultra", "max", "reasoner", "thinking",
                "r1", "405b", "sonnet", "k2")
_CODE_WORDS = ("coder", "codestral", "devstral", "code", "codex")
_VISION_WORDS = ("gemini", "gpt-4o", "gpt-4-1", "gpt-5", "claude", "pixtral",
                 "llava", "vision", "-vl", "vl-", "llama-4", "gemma-3",
                 "grok-4", "mistral-medium", "mistral-small", "glm-4-5v",
                 "qwen3-vl", "qwen2-5-vl", "omni")
_TEXT_ONLY_WORDS = ("gpt-oss", "deepseek", "qwq", "llama-3-1", "llama-3-3",
                    "mixtral", "codestral", "ministral", "kimi-k2")
_NON_CHAT_KINDS = ("image", "video", "audio", "transcription", "embedding")


# -- session health ------------------------------------------------------------

_lock = threading.Lock()
_failures: dict[str, list[float]] = {}


def record_failure(entry_id, error=""):  # noqa: ARG001 -- error kept for callers' logs
    """Note that `entry_id` just failed, so it sinks for a few minutes."""
    if not entry_id:
        return
    now = time.time()
    with _lock:
        recent = [t for t in _failures.get(entry_id, ()) if now - t < FAILURE_WINDOW_SECONDS]
        recent.append(now)
        _failures[entry_id] = recent[-5:]


def record_success(entry_id):
    """A model answered: forget its recent failures at once."""
    with _lock:
        _failures.pop(entry_id, None)


def recent_failures(entry_id):
    now = time.time()
    with _lock:
        return sum(1 for t in _failures.get(entry_id, ()) if now - t < FAILURE_WINDOW_SECONDS)


def reset_health():
    """Tests: forget every recorded failure."""
    with _lock:
        _failures.clear()


# -- model facts ---------------------------------------------------------------

def _name(entry):
    model = str((entry or {}).get("model") or "")
    try:
        import model_rank
        return model_rank.norm(model)
    except Exception:  # noqa: BLE001
        return model.strip().lower().split("/")[-1]


def _tokens(name):
    return set(re.split(r"[-/_.:\s]+", name))


def _has_word(name, words):
    """True when a plain word is one of the name's tokens, or a hyphenated
    word ("llama-4", "-vl") appears in the hyphen-padded name."""
    toks = _tokens(name)
    padded = f"-{name}-"
    for word in words:
        if "-" in word:
            if word in padded:
                return True
        elif word in toks:
            return True
    return False


def _size_b(name):
    try:
        import model_rank
        return model_rank._size_b(name)  # noqa: SLF001 -- shared name parser
    except Exception:  # noqa: BLE001
        return None


def standing(entry):
    """(0..100 standing, measured?) for an entry's model."""
    model = str((entry or {}).get("model") or "")
    try:
        import model_rank
        pct = model_rank.percentile(model, "text")
        hit = model_rank.score_for(model, "text") if pct is not None else None
    except Exception:  # noqa: BLE001
        pct, hit = None, None
    if pct is None:
        return UNSCORED_STANDING, False
    measured = bool(hit) and not _is_estimate(hit[1])
    return float(pct), measured


def effective_quality(entry):
    """Standing as the router trusts it: measured as is; an estimate is
    pulled halfway toward the unscored value and then docked a little,
    so a guessed score never outranks a similar measured one."""
    quality, measured = standing(entry)
    if measured or quality == UNSCORED_STANDING:
        return quality
    return UNSCORED_STANDING + 0.5 * (quality - UNSCORED_STANDING) - ESTIMATE_PENALTY


def _is_estimate(source):
    try:
        import model_rank
        return model_rank.is_estimate(source)
    except Exception:  # noqa: BLE001
        return True


def speed_class(entry):
    """"light", "heavy" or "medium", from the model name and size."""
    name = _name(entry)
    size = _size_b(name)
    if _has_word(name, _LIGHT_WORDS) or (size is not None and size <= 32):
        return "light"
    if _has_word(name, _HEAVY_WORDS) or (size is not None and size >= 200):
        return "heavy"
    return "medium"


def is_chat_model(entry):
    """False only when the model's name clearly says it isn't a chat
    model (e.g. an embedding or image model in a text slot)."""
    try:
        import model_kinds
        kind = model_kinds.classify_name(entry.get("model") or "")
    except Exception:  # noqa: BLE001
        return True
    return kind not in _NON_CHAT_KINDS


def sees_images(entry):
    """True / False when the name tells, None when it doesn't."""
    name = _name(entry)
    if _has_word(name, _TEXT_ONLY_WORDS):
        return False
    if _has_word(name, _VISION_WORDS):
        return True
    return None


def _context_length(entry):
    for key in ("context_length", "context_window", "max_context"):
        try:
            value = int((entry or {}).get(key) or 0)
        except (TypeError, ValueError):
            value = 0
        if value > 0:
            return value
    return 0


# -- scoring -------------------------------------------------------------------

def profile_for(role):
    return ROLE_PROFILE.get(str(role or "").lower(), "strong")


def score(entry, role, needs=()):
    """One number per (entry, role): higher is a better fit."""
    profile = profile_for(role)
    quality = effective_quality(entry)
    speed = speed_class(entry)
    name = _name(entry)

    if profile == "fast":
        total = 0.5 * quality + {"light": 30.0, "medium": 10.0, "heavy": -25.0}[speed]
    elif profile == "coding":
        total = quality
        if _has_native_tools(entry):
            total += 8.0
        if _has_word(name, _CODE_WORDS):
            total += 10.0
        total += {"light": -10.0, "medium": 0.0, "heavy": 3.0}[speed]
    elif profile == "browse":
        # Strong, and good at structured tool-style answers: driving a
        # page is a long chain of exact actions, so weak/light models and
        # sloppy JSON cost more than a little speed does.
        total = quality
        if _has_native_tools(entry):
            total += 8.0
        total += {"light": -10.0, "medium": 0.0, "heavy": 3.0}[speed]
    elif profile == "writing":
        total = quality + (3.0 if speed == "heavy" else 0.0)
    else:  # strong
        total = quality + {"heavy": 5.0, "medium": 0.0, "light": -5.0}[speed]

    status = str(entry.get("status") or "unknown")
    total += {"connected": 8.0, "error": -50.0}.get(status, 0.0)
    total -= min(FAILURE_PENALTY_MAX, FAILURE_PENALTY * recent_failures(entry.get("id")))

    needs = set(needs or ())
    if "image_input" in needs:
        vision = sees_images(entry)
        total += 25.0 if vision else (-25.0 if vision is False else 0.0)
    if "long_context" in needs:
        ctx = _context_length(entry)
        total += 10.0 if ctx >= 200_000 else (-10.0 if 0 < ctx < 64_000 else 0.0)
    return total


def rank(role, entries, needs=()):
    """`entries` (already callable chat models) best first for `role`.
    Stable: equal scores keep the order the user added them in."""
    entries = list(entries or [])
    chat = [e for e in entries if is_chat_model(e)]
    pool = chat or entries   # never route to nothing just because of a name guess
    scored = [(-score(e, role, needs), i, e) for i, e in enumerate(pool)]
    scored.sort(key=lambda t: (t[0], t[1]))
    return [e for _s, _i, e in scored]


def pick(ranked_ids, after=None, exclude=None):
    """Next model from an already-ranked id list for a step that must
    differ from `exclude` (the producer) and, when possible, from `after`
    (the previous holder of this step -- keeps work rotating between the
    best models). Returns (id_or_None, degraded); degraded is True when
    `exclude` covered every model, so independence was impossible."""
    ids = list(ranked_ids or [])
    if not ids:
        return None, True
    exclude = set(exclude or ())
    order = [i for i in ids if i != after] + ([after] if after in ids else [])
    for pid in order:
        if pid not in exclude:
            return pid, False
    return order[0], True


def reason(entry, role):
    """A short plain reason for the pick, for progress lines."""
    bits = [PROFILE_LABELS.get(profile_for(role), "best pick")]
    if entry.get("status") == "error":
        bits.append("last check failed")
    elif recent_failures(entry.get("id")):
        bits.append("failed recently")
    return ", ".join(bits)


def label(entry):
    """The name to show for a model: its Settings name, else its model id."""
    entry = entry or {}
    return str(entry.get("name") or entry.get("model") or entry.get("id") or "model").strip()


def short_error(error, limit=90):
    text = " ".join(str(error or "no answer").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"
