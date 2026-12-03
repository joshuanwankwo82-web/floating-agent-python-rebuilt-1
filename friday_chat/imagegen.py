"""Image generation for the Chat panel, done by the Image Generation engine.

When someone asks Chat for a picture, Chat doesn't answer "I can't generate
images" -- it hands the job to the very engine the Image Generation panel
uses (``image_backend_resolver.resolve_image_backend`` -> the cloud provider
from Settings -> Image Generation, honouring the panel's ENGINE choice and
output folder) and shows the finished picture inline in the conversation.

Two ways a turn becomes an image job:

* ``detect_image_request(text)`` -- a direct request ("generate an image of
  ...", "draw a ...", "make me a logo for ...") is recognised before any
  chat model is called, so it works with every model, even ones that never
  follow instructions.
* ``extract_image_marker(reply)`` -- for everything subtler ("make it
  bluer", "now one at night"), the chat model is told (see the Chat
  guidance in agent_overlay.AIWorker) to answer with a
  ``[[generate_image: <full prompt> | aspect=16:9]]`` line, which is
  stripped from the visible reply and rendered.

Pure Python: importing this module never imports PySide6 or tkinter.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import threading
import time
from typing import Callable

DEFAULT_ASPECT = "1:1"
ASPECTS = ("16:9", "4:3", "1:1", "3:4", "9:16")
CHAT_PROJECT_TITLE = "From Chat"
MAX_PROMPT = 1_500


@dataclass(frozen=True)
class ImageIntent:
    prompt: str
    aspect: str = DEFAULT_ASPECT


@dataclass(frozen=True)
class GeneratedImage:
    path: str
    prompt: str
    aspect: str
    engine: str
    elapsed_seconds: float
    size_bytes: int
    note: str = ""


class ImageGenerationError(RuntimeError):
    """A user-facing reason an image couldn't be made (no provider set up,
    bad key, provider refused, ...). The text is shown in the chat."""


# ---------------------------------------------------------------------------
# intent detection
# ---------------------------------------------------------------------------
_VERBS = (r"generate|create|make|draw|paint|render|design|produce|sketch|"
          r"illustrate|imagine|visuali[sz]e|craft|whip\s+up|come\s+up\s+with|"
          r"give|show|send|get")
_DRAW_VERBS = r"draw|paint|sketch|illustrate|doodle"
# what is being made
_NOUNS = (r"images?|pictures?|pics?|photos?|photographs?|illustrations?|drawings?|"
          r"paintings?|artworks?|art|digital\s+art|renders?|renderings?|graphics?|"
          r"logos?|icons?|wallpapers?|posters?|portraits?|sketch(?:es)?|banners?|"
          r"avatars?|thumbnails?|covers?|album\s+covers?|book\s+covers?|"
          r"flyers?|stickers?|emojis?|memes?|mock-?ups?|concept\s+art|scenes?|"
          r"landscapes?|headshots?|profile\s+pictures?|pfps?|selfies?")
# nouns whose word is part of the content ("a logo for my bakery")
_CONTENT_NOUNS = re.compile(
    r"^(logos?|icons?|wallpapers?|posters?|portraits?|banners?|avatars?|thumbnails?|"
    r"covers?|album\s+covers?|book\s+covers?|flyers?|stickers?|emojis?|memes?|"
    r"mock-?ups?|concept\s+art|scenes?|landscapes?|headshots?|profile\s+pictures?|"
    r"pfps?|selfies?|sketch(?:es)?|paintings?|drawings?|illustrations?|"
    r"digital\s+art)$", re.I)
_DET = r"(?:an?|one|some|another|new|\d+|two|three|four|a\s+few|a\s+couple\s+of)"
_ADJ = r"(?:[\w'-]+\s+){0,4}?"
_POLITE = (r"(?:(?:hey|hi|ok(?:ay)?|so|now|friday|please|pls|kindly)[,!.]?\s+)*"
           r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|"
           r"(?:i\s+(?:want|need|would\s+like|'d\s+like)|i'?d\s+like|"
           r"i\s+wanna|let'?s|help\s+me)\s+(?:you\s+to\s+)?(?:to\s+)?|"
           r"(?:go\s+ahead\s+and|try\s+to|please)\s+)?")

_REQUEST = re.compile(
    r"^\s*" + _POLITE +
    r"(?P<verb>" + _VERBS + r")\s+(?:me\s+|us\s+|for\s+me\s+)?" +
    r"(?P<det>" + _DET + r"\s+)?" +
    r"(?P<adj>" + _ADJ + r")" +
    r"(?P<noun>" + _NOUNS + r")\b(?P<rest>.*)$",
    re.I | re.S)
_DRAW = re.compile(
    r"^\s*" + _POLITE +
    r"(?P<verb>" + _DRAW_VERBS + r")\s+(?:me\s+|us\s+|for\s+me\s+)?" +
    r"(?P<rest>(?:an?|the|some|my|our|\d+)\b.*)$", re.I | re.S)
_WANT = re.compile(
    r"^\s*(?:(?:please|pls|hey|friday)[,!.]?\s+)*"
    r"(?:i\s+(?:want|need|would\s+like|'d\s+like)|i'?d\s+like|give\s+me|show\s+me)\s+" +
    r"(?P<det>" + _DET + r"\s+)(?P<adj>" + _ADJ + r")" +
    r"(?P<noun>images?|pictures?|pics?|photos?|illustrations?|drawings?|paintings?|"
    r"artworks?|renders?|wallpapers?|logos?|posters?|portraits?)\s+"
    r"(?P<rest>(?:of|showing|depicting|with|for|that|where)\b.*)$", re.I | re.S)
_BARE = re.compile(
    r"^\s*(?:an?\s+)?(?P<adj>" + _ADJ + r")"
    r"(?P<noun>image|picture|photo|illustration|drawing|painting|render)\s+"
    r"(?P<rest>(?:of|showing|depicting)\b.*)$", re.I | re.S)

# questions/tasks that *mention* images without asking for one
_NOT_A_REQUEST = re.compile(
    r"^\s*(?:how|what|why|when|where|which|who|is|are|does|do|did|explain|"
    r"describe|tell\s+me\s+(?:about|how|why)|summari[sz]e|analy[sz]e|read|"
    r"translate|caption|identify|compare|review)\b", re.I)
_CODE_WORDS = re.compile(
    r"\b(?:html|css|svg|python|javascript|typescript|java|kotlin|swift|code|"
    r"function|script|class|component|tag|element|regex|sql|api|endpoint|"
    r"database|docker(?:file)?|markdown|latex|ascii|matplotlib|plot|chart|"
    r"graph|diagram|table|spreadsheet|slides?|powerpoint|website|webpage|app)\b",
    re.I)
_EDIT_EXISTING = re.compile(
    r"^\s*(?:the|this|that|these|those|my|our|your|its|it|attached|uploaded)\b",
    re.I)

_LEAD_IN = re.compile(r"^\s*(?:of|showing|depicting|that\s+shows|where|with|:|-|—)\s*",
                      re.I)
_TRAILERS = re.compile(
    r"(?:[\s,.;:!-]*(?:please|pls|for\s+me|thanks|thank\s+you|thx|"
    r"if\s+you\s+can|right\s+now|now|asap|real\s+quick|quickly))+[\s.!?]*$", re.I)


def _aspect_of(text: str) -> str:
    low = text.lower()
    m = re.search(r"\b(16\s*[:x×/]\s*9|4\s*[:x×/]\s*3|1\s*[:x×/]\s*1|3\s*[:x×/]\s*4|"
                  r"9\s*[:x×/]\s*16)\b", low)
    if m:
        a, b = re.split(r"\s*[:x×/]\s*", m.group(1))
        return f"{a}:{b}"
    if re.search(r"\b(phone\s+wallpaper|mobile\s+wallpaper|lock\s*screen|story|"
                 r"stories|reel|tiktok|vertical|tall|portrait\s+(?:orientation|"
                 r"format|mode))\b", low):
        return "9:16"
    if re.search(r"\b(desktop\s+wallpaper|wallpaper|landscape\s+(?:orientation|format|"
                 r"mode)|widescreen|wide|banner|header|youtube\s+thumbnail|"
                 r"thumbnail|cinematic|panorama|panoramic|horizontal)\b", low):
        return "16:9"
    if re.search(r"\b(poster|book\s+cover|flyer)\b", low):
        return "3:4"
    if re.search(r"\b(square|logo|icon|avatar|profile\s+picture|pfp|sticker|emoji|"
                 r"album\s+cover|instagram\s+post)\b", low):
        return "1:1"
    return DEFAULT_ASPECT


def _tidy(prompt: str) -> str:
    prompt = " ".join(prompt.split())
    prompt = _TRAILERS.sub("", prompt).strip(" ,.;:!?\"'“”")
    return prompt[:MAX_PROMPT].strip()


def detect_image_request(text: str) -> ImageIntent | None:
    """A direct request for a new picture -> ImageIntent(prompt, aspect).

    Deliberately conservative: questions about images, code that draws
    things (SVG, matplotlib, HTML), and edits of an attached/earlier image
    ("make this image smaller") are left to the chat model. An empty
    prompt ("generate an image") is also left to the model, which asks
    what to draw."""
    raw = " ".join(str(text or "").split())
    if not raw or len(raw) > 2_000 or "\n" in str(text or "").strip():
        return None
    if _NOT_A_REQUEST.match(raw) and not re.match(
            r"^\s*(?:can|could|would|will)\s+you\b", raw, re.I):
        return None
    if _CODE_WORDS.search(raw):
        return None

    prompt = ""
    for pattern in (_REQUEST, _WANT, _BARE):
        m = pattern.match(raw)
        if not m:
            continue
        groups = m.groupdict()
        verb = (groups.get("verb") or "").lower()
        det = (groups.get("det") or "").strip()
        adj = (groups.get("adj") or "").strip()
        noun = groups["noun"]
        rest = groups.get("rest") or ""
        if pattern is _REQUEST:
            # "make the image bigger" / "show me this picture" edit or point
            # at something that already exists -- not a new picture.
            if not det and adj and _EDIT_EXISTING.match(adj):
                return None
            if not det and not adj and verb in {"make", "give", "show", "send", "get"}:
                # "make images load faster", "show pictures from my trip"
                if not _LEAD_IN.match(rest) or not rest.strip():
                    return None
            if verb in {"give", "show", "send", "get"} and not (det or _LEAD_IN.match(rest)):
                return None
        if adj and _EDIT_EXISTING.match(adj):
            return None
        if _LEAD_IN.match(rest) and not _CONTENT_NOUNS.match(noun):
            # "an image of a cat" -> "a cat" (keep adjectives as style:
            # "a watercolor image of a cat" -> "watercolor, a cat").
            body = _LEAD_IN.sub("", rest, count=1)
            prompt = (f"{adj} style: {body}" if adj else body)
        else:
            prompt = " ".join(p for p in (det, adj, noun, rest.strip()) if p)
        break
    else:
        m = _DRAW.match(raw)
        if not m:
            return None
        rest = m.group("rest")
        if _EDIT_EXISTING.match(rest) and not re.match(r"^\s*(?:my|our)\b", rest, re.I):
            return None
        prompt = rest

    prompt = _tidy(prompt)
    words = re.findall(r"[\w'-]+", prompt)
    meaningful = [w for w in words if not re.fullmatch(
        r"(?:an?|the|some|one|another|new|\d+|of|" + _NOUNS + r")", w, re.I)]
    if not meaningful:
        return None
    return ImageIntent(prompt=prompt, aspect=_aspect_of(raw))


# ---------------------------------------------------------------------------
# the model's marker
# ---------------------------------------------------------------------------
_MARKER = re.compile(
    r"\[\[\s*(?:generate[_ ]image|image)\s*:\s*(?P<body>.+?)\s*\]\]"
    r"|<generate_image>\s*(?P<xml>.+?)\s*</generate_image>",
    re.I | re.S)


def extract_image_marker(reply: str) -> tuple[str, ImageIntent | None]:
    """Pull a ``[[generate_image: prompt | aspect=16:9]]`` line out of a
    model reply -> (visible text, ImageIntent or None)."""
    reply = str(reply or "")
    m = _MARKER.search(reply)
    if not m:
        return reply, None
    body = (m.group("body") or m.group("xml") or "").strip()
    aspect = ""
    am = re.search(r"\|\s*(?:aspect(?:[_ ]ratio)?\s*[=:]\s*)?(\d+\s*:\s*\d+)\s*$", body, re.I)
    if am:
        aspect = re.sub(r"\s+", "", am.group(1))
        body = body[:am.start()].strip()
    body = body.strip(" |\"'“”")
    visible = (_MARKER.sub("", reply)).strip()
    visible = re.sub(r"\n{3,}", "\n\n", visible)
    if not body:
        return visible, None
    if aspect not in ASPECTS:
        aspect = _aspect_of(body)
    return visible, ImageIntent(prompt=body[:MAX_PROMPT], aspect=aspect)


# ---------------------------------------------------------------------------
# the engine (the Image Generation panel's)
# ---------------------------------------------------------------------------
ProgressCallback = Callable[[int, int], None]


class ChatImageEngine:
    """Runs a chat image job on the Image Generation panel's engine.

    * backend: ``image_backend_resolver.resolve_image_backend`` with the
      panel's saved ENGINE choice (``AppSettings.engine``), so Chat uses
      exactly the provider the panel would;
    * output folder: the panel's render destination;
    * history: each finished image is also recorded in the panel's saved
      history, in a "From Chat" project.

    ``resolver``/``store`` are injectable for tests."""

    def __init__(self, resolver: Callable | None = None, store=None,
                 output_dir: str | None = None, record_history: bool = True):
        self._resolver = resolver
        self._store = store
        self._output_dir = output_dir
        self._record = record_history
        self._lock = threading.Lock()

    # -- panel state ------------------------------------------------------
    def _image_store(self):
        if self._store is not None:
            return self._store
        try:
            from friday_image.storage import EncryptedImageStore
            return EncryptedImageStore()
        except Exception:  # noqa: BLE001
            return None

    def _panel_state(self):
        store = self._image_store()
        if store is None:
            return None, None, None, store
        try:
            projects, active, settings = store.load()
            return projects, active, settings, store
        except Exception:  # noqa: BLE001 -- unreadable panel history: still render
            return None, None, None, store

    def _resolve(self, entry_id):
        if self._resolver is not None:
            return self._resolver(entry_id)
        from image_backend_resolver import resolve_image_backend
        return resolve_image_backend(entry_id=entry_id)

    def backend(self):
        _projects, _active, settings, _store = self._panel_state()
        choice = getattr(settings, "engine", "auto") if settings is not None else "auto"
        return self._resolve(None if choice in ("", "auto", None) else choice)

    def engine_label(self) -> str:
        try:
            backend = self.backend()
        except Exception:  # noqa: BLE001
            return "the Image Generation engine"
        return str(getattr(backend, "name", "") or "the Image Generation engine")

    def _target_dir(self, settings, store) -> Path:
        if self._output_dir:
            return Path(self._output_dir).expanduser()
        folder = getattr(settings, "output_dir", "") if settings is not None else ""
        if not folder and store is not None and hasattr(store, "default_output_dir"):
            try:
                folder = store.default_output_dir()
            except Exception:  # noqa: BLE001
                folder = ""
        if not folder:
            from friday_image.model import DEFAULT_OUTPUT_DIR
            folder = str(DEFAULT_OUTPUT_DIR)
        return Path(folder).expanduser()

    # -- the job ----------------------------------------------------------
    def generate(self, prompt: str, aspect: str = DEFAULT_ASPECT,
                 progress: ProgressCallback | None = None,
                 cancel_event: threading.Event | None = None,
                 on_backend: Callable[[str], None] | None = None) -> GeneratedImage:
        from friday_image.model import ImageJob, ImageRequest

        projects, active, settings, store = self._panel_state()
        choice = getattr(settings, "engine", "auto") if settings is not None else "auto"
        try:
            backend = self._resolve(None if choice in ("", "auto", None) else choice)
        except Exception as exc:  # noqa: BLE001
            raise ImageGenerationError(f"The Image Generation engine couldn't start: {exc}") from exc
        name = str(getattr(backend, "name", "") or "Image Generation")
        if on_backend is not None:
            on_backend(name)
        # NoProviderBackend / MisconfiguredProviderBackend raise their own
        # honest, fixable instruction from render() -- shown in the chat.
        aspect = aspect if aspect in ASPECTS else DEFAULT_ASPECT
        try:
            request = ImageRequest(prompt=prompt, aspect=aspect, quality="Studio",
                                   format="png").validated()
        except ValueError as exc:
            raise ImageGenerationError(str(exc)) from exc
        target = self._target_dir(settings, store)
        try:
            target.mkdir(parents=True, exist_ok=True, mode=0o700)
        except OSError as exc:
            raise ImageGenerationError(
                f"Couldn't prepare the image folder {target}: {exc.strerror or exc}") from exc

        started = time.monotonic()
        try:
            result = backend.render(request, target, progress_callback=progress,
                                    cancel_event=cancel_event)
        except Exception as exc:  # noqa: BLE001 -- RenderError, RenderCancelled, network
            if type(exc).__name__ == "RenderCancelled":
                raise ImageGenerationError("Image generation was cancelled.") from exc
            message = " ".join(str(exc).split()) or type(exc).__name__
            raise ImageGenerationError(message) from exc

        out = GeneratedImage(
            path=str(result.output_path), prompt=request.prompt, aspect=aspect,
            engine=name,
            elapsed_seconds=float(getattr(result, "elapsed_seconds", 0.0)
                                  or time.monotonic() - started),
            size_bytes=int(getattr(result, "size_bytes", 0) or 0),
            note=str(getattr(result, "note", "") or ""))

        if self._record and store is not None and projects is not None:
            try:
                job = ImageJob(request=dict(request.wire()), steps_total=request.steps_total)
                job.request["engine"] = getattr(backend, "badge", name)
                job.request["engine_name"] = name
                job.request["source"] = "chat"
                job.mark("succeeded", progress=1.0,
                         steps_done=int(getattr(result, "detail_steps", 0) or 0),
                         output_path=result.output_path,
                         thumbnail_path=getattr(result, "thumbnail_path", None),
                         elapsed_seconds=out.elapsed_seconds,
                         size_bytes=out.size_bytes)
                self._record_job(store, job, request.prompt)
            except Exception:  # noqa: BLE001 -- history is a bonus, the image exists
                pass
        return out

    def _record_job(self, store, job, prompt):
        from friday_image.model import ImageProject
        with self._lock:
            projects, active, settings = store.load()   # fresh: don't clobber
            project = next((p for p in projects if p.title == CHAT_PROJECT_TITLE), None)
            if project is None:
                project = ImageProject(title=CHAT_PROJECT_TITLE)
                projects.append(project)
            project.brief = prompt[:4_000]
            project.add_job(job)
            from friday_image.model import timestamp
            project.updated_at = timestamp()
            store.save(projects, active, settings)


def short_prompt(prompt: str, limit: int = 140) -> str:
    """Long model-written prompts are quoted briefly (Copy prompt has it all)."""
    prompt = " ".join(str(prompt or "").split())
    if len(prompt) <= limit:
        return prompt
    return prompt[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "\u2026"


def caption(image: GeneratedImage, lead: str = "") -> str:
    """The assistant message text shown above the picture."""
    lead = (lead or "").strip()
    seconds = f" in {image.elapsed_seconds:.1f}s" if image.elapsed_seconds else ""
    line = (f"*\u201c{short_prompt(image.prompt)}\u201d* \u2014 made by the Image "
            f"Generation engine ({image.engine}){seconds}.")
    if image.note:
        line += " " + image.note
    return (lead + "\n\n" + line) if lead else ("Here\u2019s your image.\n\n" + line)


def failure_text(problem: str, prompt: str, lead: str = "") -> str:
    lead = (lead or "").strip()
    body = (f"I asked the Image Generation engine for \u201c{short_prompt(prompt)}\u201d, "
            f"but it couldn\u2019t make the picture:\n\n{problem}")
    if re.search(r"settings|key|provider|configured", problem, re.I):
        body += ("\n\nOnce an image provider is set up under **Settings \u2192 Image "
                 "Generation**, ask again and the picture will appear right here.")
    return (lead + "\n\n" + body) if lead else body
