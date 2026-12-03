"""Direct AI image client for Friday's IDE (`ide_generate_image`).

Sends image generation requests DIRECTLY to the AI models listed under
Friday's Settings -> Image tab (`settings_store.load()["Image Generation"]`),
without going through the Image Generation UI panel (`ChatImageEngine`) and
NEVER falling back to the local procedural studio renderer.

Why multi-route + multi-model failover matters:
  * Users often populate `Settings -> Image` via "Add all FREE + TRIAL models"
    from gateways like Token Harbor, OpenRouter, NanoGPT, Together, SiliconFlow
    or Google AI Studio, producing multiple image rows in `"Image Generation"`.
  * Depending on the model family, the gateway serves image generation on:
      1. `POST {base}/images/generations`  (OpenAI, Flux, SDXL, Seedream, ...)
      2. `POST {base}/images`              (OpenRouter Image API, proxies)
      3. `POST {base}/chat/completions`    (multimodal image models such as
         `gemini-*-image*`, `gpt-5-image*`, `riverflow*`, etc., using
         `modalities: ["image", "text"]` and returning `message.images` or
         inline image content blocks)
      4. Dedicated native APIs (Cloudflare Workers AI, Stability AI, Ideogram,
         Google `google-genai` Imagen / Gemini).
  * If row #1 in the Image list is offline, rate-limited (429), out of quota
    (402) or 404s on every route, this client automatically tries the next AI
    model in the Image list and remembers whichever model worked so subsequent
    assets in the same build render immediately on the working model.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile
import time
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request

IMAGE_FACULTY = "Image Generation"
ASPECTS = ("16:9", "4:3", "1:1", "3:4", "9:16")
DEFAULT_TIMEOUT = 150

_ASPECT_SIZES = {
    "16:9": ("1536x1024", "1792x1024", "1280x720", "1024x1024"),
    "4:3": ("1365x1024", "1280x1024", "1024x768", "1024x1024"),
    "1:1": ("1024x1024", "512x512"),
    "3:4": ("1024x1365", "1024x1280", "768x1024", "1024x1024"),
    "9:16": ("1024x1536", "1024x1792", "720x1280", "1024x1024"),
}

_DATA_URI_RE = re.compile(
    r"data:image/[a-zA-Z0-9.+-]+;base64,([A-Za-z0-9+/=\s]+)"
)
_MD_IMG_URL_RE = re.compile(
    r"!\[[^\]]*\]\((https?://[^\s)]+)\)"
)
_CHAT_IMAGE_MODEL_RE = re.compile(
    r"(?:gemini.*image|gpt-4o|gpt-5.*image|omni|riverflow|nano-banana)",
    re.I,
)

# Session memory: remember models that worked (prefer them first) and put
# broken models on a short cooldown so multi-image builds don't re-hit a dead
# model 6 times in a row.
_WORKING_MODELS: dict[str, float] = {}     # entry_key -> monotonic ts
_COOLDOWN_UNTIL: dict[str, float] = {}     # entry_key -> monotonic ts


@dataclass(frozen=True)
class DirectImageResult:
    path: str
    provider_name: str
    model: str
    aspect: str
    width: int
    height: int
    size_bytes: int
    elapsed_seconds: float


class DirectImageError(RuntimeError):
    """Raised when no AI model in the Settings -> Image list could generate."""


def reset_session_cache() -> None:
    """Clear remembered working/cooldown state (used by tests)."""
    _WORKING_MODELS.clear()
    _COOLDOWN_UNTIL.clear()


def _entry_key(entry: dict) -> str:
    return "|".join(
        str(entry.get(k) or "").strip()
        for k in ("id", "base_url", "model", "check_kind")
    )


def _load_image_entries(settings_data: dict | None = None) -> list[dict]:
    if settings_data is None:
        import settings_store
        settings_data = settings_store.load()
    raw = (settings_data or {}).get(IMAGE_FACULTY) or []
    return [dict(e) for e in raw if isinstance(e, dict)]


def _usable_entries(entries: list[dict]) -> list[dict]:
    """Filter and rank entries from `Settings -> Image` (`Image Generation`)."""
    import provider_autodetect as pa

    keyed: list[dict] = []
    for e in entries:
        key = str(e.get("api_key") or "").strip()
        base = str(e.get("base_url") or "").strip()
        hint = pa.preset_for_base_url(base) if base else None
        no_key_ok = bool(hint and hint.get("no_key_ok"))
        if key or no_key_ok:
            keyed.append(e)

    now = time.monotonic()

    def _rank(item: tuple[int, dict]) -> tuple[int, float, int, int]:
        idx, e = item
        ek = _entry_key(e)
        cooling = 1 if _COOLDOWN_UNTIL.get(ek, 0.0) > now else 0
        worked_ts = _WORKING_MODELS.get(ek, 0.0)
        worked_rank = 0 if worked_ts > 0 else 1
        status = str(e.get("status") or "unknown").lower()
        status_rank = {"connected": 0, "unknown": 1}.get(status, 2)
        return (cooling, -worked_ts if worked_rank == 0 else 0.0, status_rank, idx)

    ranked = [e for _i, e in sorted(enumerate(keyed), key=_rank)]
    return ranked


def _clean_base(base_url: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    for suffix in ("/images/generations", "/images", "/chat/completions", "/messages"):
        if base.endswith(suffix):
            base = base[: -len(suffix)].rstrip("/")
    return base


def _decode_data_uri_or_b64(value: str) -> bytes | None:
    s = (value or "").strip()
    if not s:
        return None
    m = _DATA_URI_RE.search(s)
    if m:
        s = re.sub(r"\s+", "", m.group(1))
    elif s.startswith(("http://", "https://")):
        return None
    else:
        s = re.sub(r"\s+", "", s)
    try:
        raw = base64.b64decode(s, validate=False)
        return raw if len(raw) > 32 else None
    except Exception:  # noqa: BLE001
        return None


def _download_url(url: str, urlopen: Callable, timeout: int) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Friday-IDE/1.0", "Accept": "image/*,*/*;q=0.8"},
    )
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _extract_image_bytes_from_json(payload: object, urlopen: Callable,
                                   timeout: int) -> bytes | None:
    """Extract image bytes from any known JSON image or multimodal chat reply."""
    if not isinstance(payload, dict):
        return None

    # 1. OpenAI / OpenRouter / Ideogram: {"data": [{"b64_json" | "url" | "image": ...}]}
    items = payload.get("data")
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            for field in ("b64_json", "b64", "image", "base64"):
                val = item.get(field)
                if isinstance(val, str) and val.strip():
                    raw = _decode_data_uri_or_b64(val)
                    if raw:
                        return raw
            url = item.get("url")
            if isinstance(url, str) and url.strip():
                raw = _decode_data_uri_or_b64(url)
                if raw:
                    return raw
                if url.startswith(("http://", "https://")):
                    return _download_url(url, urlopen, timeout)

    # 2. Together / SiliconFlow / Fal-style: {"images": [{"url"|"b64_json": ...} | "b64"]}
    images = payload.get("images")
    if isinstance(images, list):
        for item in images:
            if isinstance(item, str) and item.strip():
                raw = _decode_data_uri_or_b64(item)
                if raw:
                    return raw
                if item.startswith(("http://", "https://")):
                    return _download_url(item, urlopen, timeout)
            elif isinstance(item, dict):
                u = item.get("url") or (
                    (item.get("image_url") or {}).get("url")
                    if isinstance(item.get("image_url"), dict) else None
                )
                if isinstance(u, str) and u.strip():
                    raw = _decode_data_uri_or_b64(u)
                    if raw:
                        return raw
                    if u.startswith(("http://", "https://")):
                        return _download_url(u, urlopen, timeout)
                for field in ("b64_json", "data", "image", "base64"):
                    val = item.get(field)
                    if isinstance(val, str) and val.strip():
                        raw = _decode_data_uri_or_b64(val)
                        if raw:
                            return raw

    # 3. Cloudflare-style envelope: {"result": {"image": "<b64>"}} or {"image": "<b64>"}
    res_obj = payload.get("result")
    if isinstance(res_obj, dict) and isinstance(res_obj.get("image"), str):
        raw = _decode_data_uri_or_b64(res_obj["image"])
        if raw:
            return raw
    if isinstance(payload.get("image"), str):
        raw = _decode_data_uri_or_b64(payload["image"])
        if raw:
            return raw

    # 4. Multimodal /chat/completions: choices[0].message.{images, content}
    choices = payload.get("choices")
    if isinstance(choices, list):
        for ch in choices:
            if not isinstance(ch, dict):
                continue
            msg = ch.get("message")
            if not isinstance(msg, dict):
                continue
            # 4a. message.images (OpenRouter / Token Harbor / LiteLLM standard)
            msg_imgs = msg.get("images")
            if isinstance(msg_imgs, list):
                for part in msg_imgs:
                    if isinstance(part, dict):
                        u = (
                            ((part.get("image_url") or {}).get("url")
                             if isinstance(part.get("image_url"), dict) else None)
                            or part.get("url")
                            or part.get("b64_json")
                            or part.get("data")
                        )
                        if isinstance(u, str) and u.strip():
                            raw = _decode_data_uri_or_b64(u)
                            if raw:
                                return raw
                            if u.startswith(("http://", "https://")):
                                return _download_url(u, urlopen, timeout)
            # 4b. message.content (list of blocks or string with data URI / URL)
            content = msg.get("content")
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    u = (
                        ((block.get("image_url") or {}).get("url")
                         if isinstance(block.get("image_url"), dict) else None)
                        or ((block.get("source") or {}).get("data")
                            if isinstance(block.get("source"), dict) else None)
                        or ((block.get("inline_data") or {}).get("data")
                            if isinstance(block.get("inline_data"), dict) else None)
                        or block.get("b64_json")
                        or block.get("data")
                        or block.get("url")
                    )
                    if isinstance(u, str) and u.strip():
                        raw = _decode_data_uri_or_b64(u)
                        if raw:
                            return raw
                        if u.startswith(("http://", "https://")):
                            return _download_url(u, urlopen, timeout)
                    txt = block.get("text")
                    if isinstance(txt, str):
                        raw = _decode_data_uri_or_b64(txt)
                        if raw:
                            return raw
            elif isinstance(content, str) and content.strip():
                raw = _decode_data_uri_or_b64(content)
                if raw:
                    return raw
                m_url = _MD_IMG_URL_RE.search(content)
                if m_url:
                    return _download_url(m_url.group(1), urlopen, timeout)

    return None


def _http_post_json(url: str, body: dict, headers: dict, urlopen: Callable,
                    timeout: int) -> tuple[int, str, bytes]:
    data = json.dumps(body).encode("utf-8")
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, image/*",
        "User-Agent": "Friday-IDE/1.0",
        **headers,
    }
    req = urllib.request.Request(url, data=data, method="POST", headers=req_headers)
    try:
        with urlopen(req, timeout=timeout) as resp:
            ctype = ""
            hdrs = getattr(resp, "headers", None)
            if hdrs is not None and hasattr(hdrs, "get_content_type"):
                ctype = hdrs.get_content_type() or ""
            return 200, ctype, resp.read()
    except urllib.error.HTTPError as err:
        try:
            err_bytes = err.read()
        except Exception:  # noqa: BLE001
            err_bytes = b""
        return int(err.code), "application/json", err_bytes


def _err_detail(raw: bytes) -> str:
    if not raw:
        return ""
    text = raw.decode("utf-8", errors="replace").strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            err = obj.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err.get("code") or "")[:180]
            if isinstance(err, str):
                return err[:180]
            if isinstance(obj.get("errors"), list) and obj["errors"]:
                first = obj["errors"][0]
                return (first.get("message") if isinstance(first, dict) else str(first))[:180]
            if isinstance(obj.get("message"), str):
                return obj["message"][:180]
    except Exception:  # noqa: BLE001
        pass
    return " ".join(text.split())[:160]


def _meter(base_url: str, model: str, payload: object) -> None:
    try:
        import token_meter
        if isinstance(payload, dict):
            token_meter.record(token_meter.host_of(base_url), model, payload)
    except Exception:  # noqa: BLE001
        pass


def _decode_and_meter(base_url: str, model: str, ctype: str, raw: bytes,
                      urlopen: Callable, timeout: int) -> bytes | None:
    if ctype.startswith("image/") and len(raw) > 32:
        return raw
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        # Some gateways omit Content-Type on raw image bytes
        if raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:3] == b"\xff\xd8\xff" or raw[:4] == b"RIFF":
            return raw
        return None
    _meter(base_url, model, payload)
    if isinstance(payload, dict) and payload.get("error") and not (
            payload.get("data") or payload.get("choices") or payload.get("images")):
        return None
    return _extract_image_bytes_from_json(payload, urlopen, timeout)


def _call_images_generations(base: str, model: str, prompt: str, aspect: str,
                             headers: dict, urlopen: Callable,
                             timeout: int) -> tuple[bytes | None, int, str]:
    url = f"{base}/images/generations"
    sizes = list(_ASPECT_SIZES.get(aspect, ("1024x1024",)))
    candidates = [
        {"model": model, "prompt": prompt, "n": 1, "size": sizes[0]},
        {"model": model, "prompt": prompt},
    ]
    if "1024x1024" != sizes[0]:
        candidates.insert(1, {"model": model, "prompt": prompt, "n": 1, "size": "1024x1024"})
    last_code, last_msg = 0, ""
    for idx, body in enumerate(candidates):
        code, ctype, raw = _http_post_json(url, body, headers, urlopen, timeout)
        if code == 200:
            img = _decode_and_meter(base, model, ctype, raw, urlopen, timeout)
            if img:
                return img, 200, ""
            return None, 200, "response contained no image data"
        last_code, last_msg = code, _err_detail(raw)
        # Auth, billing, rate-limit or missing route won't be fixed by tweaking `size`
        if code in (401, 402, 403, 404, 405, 429, 501):
            break
    return None, last_code, last_msg


def _call_openrouter_images(base: str, model: str, prompt: str, aspect: str,
                            headers: dict, urlopen: Callable,
                            timeout: int) -> tuple[bytes | None, int, str]:
    url = f"{base}/images"
    hdrs = {**headers, "X-Title": "Friday"}
    bodies = [
        {"model": model, "prompt": prompt, "aspect_ratio": aspect},
        {"model": model, "prompt": prompt},
    ]
    last_code, last_msg = 0, ""
    for idx, body in enumerate(bodies):
        code, ctype, raw = _http_post_json(url, body, hdrs, urlopen, timeout)
        if code == 200:
            img = _decode_and_meter(base, model, ctype, raw, urlopen, timeout)
            if img:
                return img, 200, ""
            return None, 200, "response contained no image data"
        last_code, last_msg = code, _err_detail(raw)
        if idx == 0 and code not in (400, 422):
            break
    return None, last_code, last_msg


def _call_chat_multimodal_image(base: str, model: str, prompt: str, aspect: str,
                                headers: dict, urlopen: Callable,
                                timeout: int) -> tuple[bytes | None, int, str]:
    url = f"{base}/chat/completions"
    sized_prompt = f"{prompt} (aspect ratio {aspect})"
    bodies = [
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "modalities": ["image", "text"],
            "image_config": {"aspect_ratio": aspect},
        },
        {
            "model": model,
            "messages": [{"role": "user", "content": sized_prompt}],
            "modalities": ["image", "text"],
        },
        {
            "model": model,
            "messages": [{"role": "user", "content": f"Generate an image: {sized_prompt}"}],
        },
    ]
    last_code, last_msg = 0, ""
    for idx, body in enumerate(bodies):
        code, ctype, raw = _http_post_json(url, body, headers, urlopen, timeout)
        if code == 200:
            img = _decode_and_meter(base, model, ctype, raw, urlopen, timeout)
            if img:
                return img, 200, ""
            # Model answered with plain text only -> not an image-output chat route
            last_code, last_msg = 200, "model returned text without an image"
            if idx >= 1:
                break
            continue
        last_code, last_msg = code, _err_detail(raw)
        if code in (401, 402, 403, 404, 405, 429):
            break
    return None, last_code, last_msg


def _call_native_gemini(entry: dict, prompt: str, aspect: str) -> bytes:
    from google import genai

    api_key = str(entry.get("api_key") or "").strip()
    model = str(entry.get("model") or "").strip()
    if not model:
        raise DirectImageError("Gemini Image entry has no model id set.")
    client = genai.Client(api_key=api_key)
    if "imagen" in model.lower():
        resp = client.models.generate_images(
            model=model,
            prompt=prompt,
            config={"number_of_images": 1, "aspect_ratio": aspect},
        )
        imgs = getattr(resp, "generated_images", None) or []
        if imgs:
            img_obj = getattr(imgs[0], "image", None)
            raw = getattr(img_obj, "image_bytes", None)
            if raw:
                return bytes(raw)
        raise DirectImageError(f"Gemini Imagen ({model}) returned no image bytes.")

    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config={"response_modalities": ["IMAGE", "TEXT"]},
    )
    for cand in getattr(resp, "candidates", None) or []:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            data = getattr(inline, "data", None) if inline is not None else None
            if data:
                return data if isinstance(data, (bytes, bytearray)) else base64.b64decode(data)
    raise DirectImageError(f"Gemini ({model}) returned no inline image part.")


def _generate_with_entry(entry: dict, prompt: str, aspect: str,
                         urlopen: Callable, timeout: int) -> bytes:
    """Attempt real AI image generation against one `Image Generation` entry."""
    from friday_image.model import ImageRequest
    from friday_image.providers import (
        CloudflareImageBackend,
        IdeogramImageBackend,
        StabilityImageBackend,
        detect_image_provider,
    )

    provider = detect_image_provider(entry)
    if provider in ("cloudflare", "stability", "ideogram"):
        cls_map = {
            "cloudflare": CloudflareImageBackend,
            "stability": StabilityImageBackend,
            "ideogram": IdeogramImageBackend,
        }
        backend = cls_map[provider].from_entry(entry, urlopen=urlopen)
        tmp = tempfile.mkdtemp(prefix="friday-direct-img-")
        try:
            req = ImageRequest(prompt=prompt, aspect=aspect,
                               quality="Studio", format="png").validated()
            rendered = backend.render(req, Path(tmp))
            return Path(rendered.output_path).read_bytes()
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

    base = _clean_base(str(entry.get("base_url") or ""))
    api_key = str(entry.get("api_key") or "").strip()
    model = str(entry.get("model") or "").strip()
    check_kind = str(entry.get("check_kind") or "").strip().lower()

    # Built-in Google Gemini key without an OpenAI-compat base URL
    if not base and check_kind == "gemini":
        return _call_native_gemini(entry, prompt, aspect)

    if not base:
        raise DirectImageError("missing API base URL")
    if not model:
        raise DirectImageError("missing model id")

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    host = urllib.parse.urlparse(base if "://" in base else f"https://{base}").netloc.lower()

    # Order routes according to provider & model family, falling through on 404/405
    if "openrouter." in host:
        routes = (
            (_call_chat_multimodal_image, _call_openrouter_images)
            if _CHAT_IMAGE_MODEL_RE.search(model)
            else (_call_openrouter_images, _call_chat_multimodal_image)
        )
    elif _CHAT_IMAGE_MODEL_RE.search(model):
        routes = (_call_chat_multimodal_image, _call_images_generations, _call_openrouter_images)
    else:
        routes = (_call_images_generations, _call_openrouter_images, _call_chat_multimodal_image)

    errors: list[str] = []
    for fn in routes:
        try:
            img, code, msg = fn(base, model, prompt, aspect, headers, urlopen, timeout)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise DirectImageError(f"network error ({reason})") from exc
        if img:
            return img
        route_tag = fn.__name__.replace("_call_", "")
        errors.append(f"{route_tag}: HTTP {code}" + (f" ({msg})" if msg else ""))
        # Hard auth or billing errors on this key won't succeed on sibling routes
        if code in (401, 402, 403):
            break

    raise DirectImageError("; ".join(errors) or "no image returned")


def _save_image_bytes(image_bytes: bytes, dest_abs: str) -> tuple[int, int, int]:
    """Validate `image_bytes` as a real image and encode to `dest_abs`."""
    from friday_image.model import ImageRequest
    from friday_image.providers import _open_image_bytes

    req = ImageRequest(prompt="asset", aspect="1:1", quality="Studio", format="png")
    img = _open_image_bytes(image_bytes, req)
    ext = os.path.splitext(dest_abs)[1].lower()
    os.makedirs(os.path.dirname(dest_abs) or ".", exist_ok=True)
    if ext in (".jpg", ".jpeg"):
        img.convert("RGB").save(dest_abs, "JPEG", quality=92, optimize=True)
    elif ext == ".webp":
        img.save(dest_abs, "WEBP", quality=92)
    else:
        img.save(dest_abs, "PNG", optimize=True)
    return img.width, img.height, os.path.getsize(dest_abs)


def generate_workspace_image(
    prompt: str,
    dest_abs: str,
    aspect: str = "16:9",
    *,
    settings_data: dict | None = None,
    urlopen: Callable | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> DirectImageResult:
    """Generate an AI image directly from `Settings -> Image` models and save to `dest_abs`.

    Never invokes the Image panel or the local procedural studio renderer.
    """
    aspect = aspect if aspect in ASPECTS else "16:9"
    http_open = urlopen or urllib.request.urlopen
    entries = _usable_entries(_load_image_entries(settings_data))
    if not entries:
        raise DirectImageError(
            "No AI image model is configured under Settings -> Image "
            "(Image Generation). Add an image model or provider key under "
            "Settings -> Keys & Connect -> Image and try again."
        )

    failures: list[str] = []
    started = time.monotonic()
    for entry in entries:
        label = str(entry.get("name") or entry.get("model") or "Image model").strip()
        model = str(entry.get("model") or "").strip()
        ek = _entry_key(entry)
        t0 = time.monotonic()
        try:
            raw_bytes = _generate_with_entry(entry, prompt, aspect, http_open, timeout)
            width, height, size_bytes = _save_image_bytes(raw_bytes, dest_abs)
            _WORKING_MODELS[ek] = time.monotonic()
            _COOLDOWN_UNTIL.pop(ek, None)
            return DirectImageResult(
                path=dest_abs,
                provider_name=label,
                model=model or label,
                aspect=aspect,
                width=width,
                height=height,
                size_bytes=size_bytes,
                elapsed_seconds=time.monotonic() - t0,
            )
        except Exception as exc:  # noqa: BLE001
            # Cool down failing models for 3 minutes so multi-asset builds skip straight
            # to a working AI image model on subsequent calls.
            _COOLDOWN_UNTIL[ek] = time.monotonic() + 180.0
            short_label = label if model in label else f"{label} ({model})"
            failures.append(f"{short_label}: {exc}")

    summary = " | ".join(failures[:4])
    if len(failures) > 4:
        summary += f" | (+{len(failures) - 4} more)"
    _ = started
    raise DirectImageError(
        f"Every AI model under Settings -> Image failed ({len(failures)} tried): {summary}"
    )
