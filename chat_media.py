"""Images and other media riding along with a model prompt.

A Chat turn with attachments is still "a prompt string" everywhere in
Friday's provider plumbing (AIWorker, act_script.call_model,
provider_autodetect.chat_payload...). `MediaPrompt` is a `str` subclass,
so every existing path keeps working unchanged. The few places that
actually build a request body ask this module to turn it into that
provider's multimodal shape:

* OpenAI-compatible / Groq / Mistral: a content list with `image_url`
  parts (base64 data URLs).
* Anthropic: `image` blocks plus `document` blocks for PDFs.
* Gemini: inline `Part`s, for images and also audio, video and PDF.

The text part already carries everything that was read out of the files
(see friday_chat/attachments.py). Media is only the part a model has to
SEE or HEAR. A provider that can't take a given media type gets text only.
"""
from __future__ import annotations

import base64

# Image types every vision API accepts as inline data.
OPENAI_IMAGE_MIMES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ANTHROPIC_IMAGE_MIMES = OPENAI_IMAGE_MIMES
# Gemini takes these inline (images, PDFs, audio, video).
GEMINI_INLINE_PREFIXES = ("image/", "audio/", "video/", "application/pdf",
                          "text/")


class MediaPrompt(str):
    """A prompt string with media attached.

    `media` is a tuple of dicts: {"name", "mime", "data"}, where `data` is
    base64 text. `recall_text` is what the user actually typed (used for
    memory lookups and log lines instead of the full file dump)."""

    media: tuple = ()
    recall_text: str = ""

    def __new__(cls, text="", media=(), recall_text=None):
        obj = super().__new__(cls, text or "")
        obj.media = tuple(dict(m) for m in (media or ()) if m and m.get("data"))
        obj.recall_text = str(text if recall_text is None else recall_text)
        return obj

    def __reduce__(self):
        return (MediaPrompt, (str(self), self.media, self.recall_text))


def media_of(prompt) -> list[dict]:
    return list(getattr(prompt, "media", ()) or ())


def images_of(prompt) -> list[dict]:
    return [m for m in media_of(prompt)
            if str(m.get("mime", "")).startswith("image/")]


def has_media(prompt) -> bool:
    return bool(media_of(prompt))


def recall_text(prompt) -> str:
    """What the user typed. Falls back to the prompt itself."""
    value = getattr(prompt, "recall_text", None)
    return str(value) if value else str(prompt or "")


def without_media(prompt, note: str = "") -> str:
    """The same prompt as plain text (no media), with an optional note."""
    text = str(prompt or "")
    if note:
        text = text + "\n\n" + note
    return text


def media_rejected_note(prompt) -> str:
    names = [m.get("name") or "attachment" for m in media_of(prompt)]
    shown = ", ".join(dict.fromkeys(names))[:400]
    return ("[System note: the user attached media that has to be seen or heard "
            f"({shown}), but none of the configured models accepted it in this "
            "request, so only the text read out of the files is available to "
            "you. Tell the user plainly that the selected model can't view this "
            "media and suggest choosing a vision-capable model (for example a "
            "Gemini, GPT-4o, Claude, Pixtral or Llama 4 model) in the Chat "
            "header. Still help with everything else in their message.]")


def _data_url(item) -> str:
    return f"data:{item.get('mime', 'image/jpeg')};base64,{item.get('data', '')}"


def openai_user_content(prompt):
    """`content` for an OpenAI-style user message (also Groq)."""
    images = [m for m in images_of(prompt) if m.get("mime") in OPENAI_IMAGE_MIMES]
    if not images:
        return str(prompt or "")
    parts = [{"type": "text", "text": str(prompt or "") or " "}]
    for item in images:
        parts.append({"type": "image_url",
                      "image_url": {"url": _data_url(item)}})
    return parts


def mistral_user_content(prompt):
    """Mistral's chat API: the same idea, `image_url` is a plain string."""
    images = [m for m in images_of(prompt) if m.get("mime") in OPENAI_IMAGE_MIMES]
    if not images:
        return str(prompt or "")
    parts = [{"type": "text", "text": str(prompt or "") or " "}]
    for item in images:
        parts.append({"type": "image_url", "image_url": _data_url(item)})
    return parts


def anthropic_user_content(prompt):
    media = media_of(prompt)
    blocks = []
    for item in media:
        mime = item.get("mime", "")
        if mime in ANTHROPIC_IMAGE_MIMES:
            blocks.append({"type": "image", "source": {
                "type": "base64", "media_type": mime, "data": item["data"]}})
        elif mime == "application/pdf":
            blocks.append({"type": "document", "source": {
                "type": "base64", "media_type": mime, "data": item["data"]}})
    if not blocks:
        return str(prompt or "") or " "
    return blocks + [{"type": "text", "text": str(prompt or "") or " "}]


def gemini_contents(prompt, types=None):
    """`contents` for google-genai's generate_content."""
    media = [m for m in media_of(prompt)
             if str(m.get("mime", "")).startswith(GEMINI_INLINE_PREFIXES)]
    if not media:
        return str(prompt or "")
    if types is None:
        from google.genai import types  # noqa: PLC0415
    parts = []
    for item in media:
        try:
            parts.append(types.Part.from_bytes(
                data=base64.b64decode(item["data"]), mime_type=item["mime"]))
        except Exception:  # noqa: BLE001 -- a bad item never sinks the turn
            continue
    return parts + [str(prompt or "") or " "]


def looks_like_media_rejection(error_text) -> bool:
    """Best-effort: did a provider refuse the request BECAUSE of media?"""
    text = str(error_text or "").lower()
    return any(hint in text for hint in (
        "image", "vision", "multimodal", "content must be a string",
        "image_url", "does not support", "unsupported content",
        "invalid content type", "media", "modality"))
