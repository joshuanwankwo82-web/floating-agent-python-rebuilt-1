"""Read files attached in the Chat panel so Friday's models can use them.

`read_attachment(path)` accepts any file and always returns something useful:

* Images: phone photos (EXIF orientation fixed), screenshots, GIF, WebP, BMP,
  TIFF, ICO, SVG, HEIC (when pillow-heif is installed), ... are shrunk to a
  model-friendly size and attached as real images. A thumbnail is kept for
  the transcript.
* PDF: the text of every page. For scanned pages with no text layer, the
  pages are rendered to images so a vision model can read them.
* Word, Excel, PowerPoint, OpenDocument (odt/ods/odp), EPUB, RTF: their
  text, tables and slides, plus up to a few images embedded in them.
* Text and code of any kind (txt, md, csv, json, xml, html, yaml, logs,
  .py/.js/.ts/.java/.c/.go/.rs/... and unknown extensions that turn out
  to be text). The encoding is detected.
* Audio: transcribed on this PC when faster-whisper is installed. The audio
  itself is also attached for models that can listen (Gemini).
* Video: frames are sampled and the soundtrack transcribed when ffmpeg is
  available (imageio-ffmpeg ships one). The clip is also attached for
  Gemini when it is small enough.
* Archives (zip/tar/gz/bz2/xz): the file list plus the text and images inside.
* Anything else (legacy .doc/.xls/.ppt, executables, databases...): the
  readable text strings and a short header description.

Everything runs on the caller's thread (the Chat backend uses a worker
thread). PySide6 is only imported lazily, inside the functions that need it.
"""
from __future__ import annotations

import base64
import csv
import gzip
import bz2
import io
import lzma
import mimetypes
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import uuid
import wave
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

# -- limits ---------------------------------------------------------------
MAX_TEXT_CHARS = 400_000         # text kept per file
MAX_READ_BYTES = 32 * 1024 * 1024  # bytes read from a text-like file
MAX_IMAGE_EDGE = 1568            # longest edge sent to a model
THUMB_EDGE = 240
MAX_IMAGES_PER_FILE = 6
NATIVE_MAX_BYTES = 15 * 1024 * 1024  # raw audio/video/PDF for Gemini
MAX_ARCHIVE_MEMBERS_READ = 15
MAX_ATTACHMENTS = 20

# The text sent with ONE message (all files together). Roughly 25k tokens,
# so it fits the context of small/free models too.
MAX_TURN_FILE_CHARS = 100_000
MAX_TURN_IMAGES = 12
MAX_TURN_NATIVE_BYTES = 18 * 1024 * 1024

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".gif", ".webp", ".bmp",
             ".dib", ".tif", ".tiff", ".ico", ".heic", ".heif", ".avif",
             ".psd", ".tga", ".ppm", ".pgm", ".pbm", ".pnm", ".jp2", ".icns",
             ".pcx", ".dds", ".xbm", ".xpm"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac",
             ".wma", ".aiff", ".aif", ".amr", ".mid", ".midi", ".weba"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".wmv", ".flv",
             ".mpeg", ".mpg", ".3gp", ".ts", ".mts", ".m2ts", ".ogv"}
WORD_EXT = {".docx", ".docm", ".dotx", ".dotm"}
EXCEL_EXT = {".xlsx", ".xlsm", ".xltx", ".xltm"}
PPT_EXT = {".pptx", ".pptm", ".potx", ".ppsx"}
ODF_EXT = {".odt", ".ods", ".odp", ".ott", ".ots", ".otp", ".odg"}
ARCHIVE_EXT = {".zip", ".jar", ".war", ".apk", ".whl", ".nupkg", ".tar", ".tgz",
               ".tbz2", ".txz", ".gz", ".bz2", ".xz"}
CODE_EXT = {".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java",
            ".kt", ".kts", ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".cs",
            ".go", ".rs", ".rb", ".php", ".swift", ".m", ".mm", ".scala", ".r",
            ".lua", ".pl", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd",
            ".sql", ".dart", ".vue", ".svelte", ".qml", ".gradle", ".cmake",
            ".asm", ".s", ".hs", ".ex", ".exs", ".erl", ".clj", ".fs", ".vb",
            ".groovy", ".tf", ".sol", ".zig", ".nim", ".jl", ".ipynb"}

# Gemini accepts these inline.
GEMINI_AUDIO_MIMES = {"audio/wav", "audio/mp3", "audio/mpeg", "audio/aiff",
                      "audio/aac", "audio/ogg", "audio/flac", "audio/x-wav",
                      "audio/mp4", "audio/webm"}
GEMINI_VIDEO_MIMES = {"video/mp4", "video/mpeg", "video/quicktime", "video/mov",
                      "video/avi", "video/x-msvideo", "video/x-flv", "video/mpg",
                      "video/webm", "video/x-ms-wmv", "video/wmv", "video/3gpp"}

_EXTRA_MIMES = {".md": "text/markdown", ".heic": "image/heic",
                ".heif": "image/heif", ".webp": "image/webp",
                ".avif": "image/avif", ".m4a": "audio/mp4",
                ".opus": "audio/ogg", ".flac": "audio/flac",
                ".mkv": "video/x-matroska", ".webm": "video/webm",
                ".ts": "text/plain", ".tsx": "text/plain", ".py": "text/x-python",
                ".docx": "application/vnd.openxmlformats-officedocument."
                         "wordprocessingml.document",
                ".xlsx": "application/vnd.openxmlformats-officedocument."
                         "spreadsheetml.sheet",
                ".pptx": "application/vnd.openxmlformats-officedocument."
                         "presentationml.presentation"}


class AttachmentError(Exception):
    """A file that couldn't be opened at all (missing, no permission)."""


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def human_size(n: int) -> str:
    n = float(n or 0)
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            if unit == "bytes":
                return f"{int(n)} bytes"
            return f"{n:.1f} {unit}".replace(".0 ", " ")
        n /= 1024
    return f"{n:.1f} TB"


def _duration(seconds) -> str:
    seconds = int(round(seconds or 0))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def guess_mime(name: str) -> str:
    ext = Path(name).suffix.lower()
    return _EXTRA_MIMES.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _cap(text: str, limit: int = MAX_TEXT_CHARS) -> tuple[str, bool]:
    text = text or ""
    if len(text) <= limit:
        return text, False
    return text[:limit], True


def _clean_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{4,}", "\n\n\n", text).strip()


def decode_text(data: bytes) -> str:
    """Bytes -> str, detecting BOMs, UTF-16 without BOM, UTF-8, then cp1252."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    sample = data[:4096]
    if sample and sample.count(b"\x00") > len(sample) // 4:
        odd = sample[1::2].count(b"\x00")
        even = sample[0::2].count(b"\x00")
        return data.decode("utf-16-le" if odd > even else "utf-16-be", "replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError:
        return data.decode("latin-1", "replace")


def looks_textual(data: bytes) -> bool:
    sample = data[:8192]
    if not sample:
        return True
    if sample.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
        return True
    if b"\x00" in sample:
        # UTF-16 text without a BOM has a zero in every other byte
        odd, even = sample[1::2].count(b"\x00"), sample[0::2].count(b"\x00")
        half = len(sample) // 2
        return half > 8 and (odd > half * 0.9 or even > half * 0.9)
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError as exc:
        if exc.start > len(sample) - 4:  # a character cut at the edge
            return True
    control = sum(1 for b in sample if b < 32 and b not in (9, 10, 12, 13, 27))
    return control / len(sample) < 0.02


def binary_strings(data: bytes, limit: int = 60_000) -> str:
    """Readable strings in a binary file (ASCII and UTF-16LE runs)."""
    ascii_runs = re.findall(rb"[\x20-\x7e\t]{5,}", data)
    utf16_runs = re.findall(rb"(?:[\x20-\x7e]\x00){5,}", data)
    out, seen, total = [], set(), 0
    runs = [r.decode("ascii", "ignore") for r in ascii_runs]
    runs += [r.decode("utf-16-le", "ignore") for r in utf16_runs]
    for run in runs:
        run = run.strip()
        if len(run) < 5 or run in seen:
            continue
        # skip runs that are mostly punctuation / noise
        letters = sum(c.isalnum() or c == " " for c in run)
        if letters < len(run) * 0.6:
            continue
        seen.add(run)
        out.append(run)
        total += len(run) + 1
        if total >= limit:
            break
    return "\n".join(out)


class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "section", "article", "header", "footer", "table", "ul", "ol",
             "blockquote", "pre", "hr", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag in ("td", "th"):
            self.parts.append(" | ")
        if tag == "li":
            self.parts.append("• ")
        if tag == "img":
            alt = dict(attrs).get("alt")
            if alt:
                self.parts.append(f"[image: {alt}]")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = max(0, self._skip - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    parser = _HTMLText()
    try:
        parser.feed(markup)
        parser.close()
    except Exception:  # noqa: BLE001
        return re.sub(r"<[^>]+>", " ", markup)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return _clean_text(re.sub(r"\n\s*\n\s*\n+", "\n\n", text))


# ---------------------------------------------------------------------------
# images
# ---------------------------------------------------------------------------
def _pil_image(data: bytes):
    try:
        from PIL import Image, ImageOps
    except Exception:  # noqa: BLE001
        return None
    try:
        try:
            import pillow_heif  # noqa: PLC0415
            pillow_heif.register_heif_opener()
        except Exception:  # noqa: BLE001
            pass
        img = Image.open(io.BytesIO(data))
        img.seek(0)
        img.load()
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:  # noqa: BLE001
            pass
        return img
    except Exception:  # noqa: BLE001
        return None


def _pil_encode(img, edge: int, quality: int) -> tuple[bytes, int, int]:
    from PIL import Image
    w, h = img.size
    if img.mode in ("RGBA", "LA", "P", "PA") or "transparency" in img.info:
        rgba = img.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.split()[-1])
        img = canvas
    elif img.mode != "RGB":
        img = img.convert("RGB")
    if max(img.size) > edge:
        img = img.copy()
        img.thumbnail((edge, edge), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue(), w, h


def _qt_image(data: bytes):
    try:
        from PySide6.QtGui import QImage
    except Exception:  # noqa: BLE001
        return None
    img = QImage.fromData(data)
    return None if img.isNull() else img


def _qt_encode(img, edge: int, quality: int) -> tuple[bytes, int, int]:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    w, h = img.width(), img.height()
    if max(w, h) > edge:
        img = img.scaled(edge, edge, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    flat = QImage(img.size(), QImage.Format_RGB32)
    flat.fill(QColor("white"))
    painter = QPainter(flat)
    painter.drawImage(0, 0, img)
    painter.end()
    raw = QByteArray()
    buf = QBuffer(raw)
    buf.open(QIODevice.WriteOnly)
    if not flat.save(buf, "JPG", quality):
        buf.close()
        raw = QByteArray()
        buf = QBuffer(raw)
        buf.open(QIODevice.WriteOnly)
        flat.save(buf, "PNG")
    buf.close()
    return bytes(raw.data()), w, h


def _svg_image(data: bytes, edge: int = MAX_IMAGE_EDGE):
    try:
        from PySide6.QtCore import QByteArray, QSize, Qt
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer
    except Exception:  # noqa: BLE001
        return _qt_image(data)
    renderer = QSvgRenderer(QByteArray(data))
    if not renderer.isValid():
        return None
    size = renderer.defaultSize()
    if size.isEmpty():
        size = QSize(1024, 1024)
    size.scale(edge, edge, Qt.KeepAspectRatio)
    img = QImage(size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    painter = QPainter(img)
    renderer.render(painter)
    painter.end()
    return img


def encode_image(data: bytes, svg: bool = False):
    """Image bytes -> (model_jpeg, thumb_jpeg, width, height) or None."""
    if not svg:
        img = _pil_image(data)
        if img is not None:
            try:
                model, w, h = _pil_encode(img, MAX_IMAGE_EDGE, 85)
                thumb, _w, _h = _pil_encode(img, THUMB_EDGE, 72)
                return model, thumb, w, h
            except Exception:  # noqa: BLE001
                pass
    img = _svg_image(data) if svg else _qt_image(data)
    if img is None:
        return None
    try:
        model, w, h = _qt_encode(img, MAX_IMAGE_EDGE, 85)
        thumb, _w, _h = _qt_encode(img, THUMB_EDGE, 72)
        return model, thumb, w, h
    except Exception:  # noqa: BLE001
        return None


def _image_item(name: str, jpeg: bytes) -> dict:
    return {"name": name, "mime": "image/jpeg", "data": _b64(jpeg)}


def _thumb_uri(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + _b64(jpeg)


# ---------------------------------------------------------------------------
# the result being built
# ---------------------------------------------------------------------------
class _Result:
    def __init__(self, path: Path, size: int):
        self.path = path
        self.name = path.name
        self.size = size
        self.kind = "file"
        self.mime = guess_mime(path.name)
        self.label = "File"
        self.details: list[str] = []
        self.text = ""
        self.truncated = False
        self.images: list[dict] = []
        self.native: list[dict] = []
        self.notes: list[str] = []
        self.thumb = ""

    def set_text(self, text: str):
        self.text, self.truncated = _cap(_clean_text(text))

    def add_image(self, label: str, data: bytes, svg=False, thumb=False) -> bool:
        if len(self.images) >= MAX_IMAGES_PER_FILE:
            return False
        encoded = encode_image(data, svg=svg)
        if encoded is None:
            return False
        model, small, _w, _h = encoded
        self.images.append(_image_item(label, model))
        if thumb and not self.thumb:
            self.thumb = _thumb_uri(small)
        return True

    def payload(self) -> dict:
        summary = " \u00b7 ".join([self.label] + [d for d in self.details if d]
                                  + [human_size(self.size)])
        return {
            "id": uuid.uuid4().hex,
            "name": self.name,
            "path": str(self.path),
            "kind": self.kind,
            "mime": self.mime,
            "size": self.size,
            "summary": summary,
            "thumb": self.thumb,
            "text": self.text,
            "truncated": self.truncated,
            "images": self.images,
            "native": self.native,
            "notes": self.notes,
        }


# ---------------------------------------------------------------------------
# readers
# ---------------------------------------------------------------------------
def _read_bytes(path: Path, limit: int = MAX_READ_BYTES) -> bytes:
    with open(path, "rb") as handle:
        return handle.read(limit)


def _read_image(r: _Result, data: bytes):
    r.kind, r.label = "image", "Image"
    svg = r.path.suffix.lower() in (".svg", ".svgz")
    if r.path.suffix.lower() == ".svgz":
        try:
            data = gzip.decompress(data)
        except Exception:  # noqa: BLE001
            pass
    encoded = encode_image(data, svg=svg)
    if encoded is None:
        r.notes.append("This image format couldn't be decoded on this PC"
                       + (" (install pillow-heif for HEIC/HEIF photos)"
                          if r.path.suffix.lower() in (".heic", ".heif", ".avif") else "")
                       + ", so only its details are available.")
        r.set_text(binary_strings(data, 4000))
        return
    model, small, w, h = encoded
    r.details.append(f"{w}\u00d7{h}")
    r.images.append(_image_item(r.name, model))
    r.thumb = _thumb_uri(small)
    if svg:
        r.set_text(decode_text(data))
    else:
        exif = _exif_text(data)
        if exif:
            r.set_text(exif)


def _exif_text(data: bytes) -> str:
    try:
        from PIL import ExifTags, Image
        img = Image.open(io.BytesIO(data))
        exif = img.getexif()
    except Exception:  # noqa: BLE001
        return ""
    wanted = {"Make", "Model", "DateTime", "DateTimeOriginal", "Software",
              "ImageDescription", "Artist", "LensModel"}
    lines = []
    for tag, value in (exif or {}).items():
        name = ExifTags.TAGS.get(tag, str(tag))
        if name in wanted and isinstance(value, (str, int, float)):
            lines.append(f"{name}: {value}")
    return ("Photo details (EXIF):\n" + "\n".join(lines)) if lines else ""


def _read_pdf(r: _Result):
    r.kind, r.label = "pdf", "PDF"
    pages, scanned = _pdf_qt(r)
    if pages is None:
        pages = _pdf_pypdf(r.path)
    if pages is None:
        data = _read_bytes(r.path)
        r.notes.append("The PDF reader isn't available on this PC, so only the "
                       "text strings found in the file are included.")
        r.set_text(binary_strings(data))
        return
    r.details.append(f"{len(pages)} page" + ("s" if len(pages) != 1 else ""))
    text = "\n\n".join(f"--- Page {i + 1} ---\n{t.strip()}" for i, t in enumerate(pages))
    r.set_text(text)
    if scanned:
        r.notes.append(f"{scanned} page(s) have no text layer (scanned); they are "
                       "attached as images so a vision model can read them.")
    if r.size <= NATIVE_MAX_BYTES and (scanned or not r.text.strip()):
        r.native.append({"name": r.name, "mime": "application/pdf",
                         "data": _b64(_read_bytes(r.path, NATIVE_MAX_BYTES))})


def _pdf_qt(r: _Result):
    """(page_texts, scanned_page_count) via Qt's PDF module, or (None, 0)."""
    try:
        from PySide6.QtCore import QSize
        from PySide6.QtPdf import QPdfDocument
    except Exception:  # noqa: BLE001
        return None, 0
    doc = QPdfDocument()
    try:
        doc.load(str(r.path))
        count = doc.pageCount()
        if count <= 0:
            status = str(getattr(doc, "error", lambda: "")())
            if "Password" in status:
                r.notes.append("This PDF is password-protected, so its pages "
                               "can't be read.")
                return [], 0
            return None, 0
        texts, scanned = [], 0
        for i in range(count):
            try:
                text = doc.getAllText(i).text()
            except Exception:  # noqa: BLE001
                text = ""
            texts.append(text or "")
            needs_image = len((text or "").strip()) < 25
            want_thumb = i == 0 and not r.thumb
            if needs_image and len(r.images) < MAX_IMAGES_PER_FILE or want_thumb:
                point = doc.pagePointSize(i)
                scale = 1568 / max(point.width(), point.height(), 1)
                img = doc.render(i, QSize(int(point.width() * scale),
                                          int(point.height() * scale)))
                if img.isNull():
                    continue
                try:
                    model, _w, _h = _qt_encode(img, MAX_IMAGE_EDGE, 82)
                    thumb, _w, _h = _qt_encode(img, THUMB_EDGE, 72)
                except Exception:  # noqa: BLE001
                    continue
                if want_thumb:
                    r.thumb = _thumb_uri(thumb)
                if needs_image:
                    scanned += 1
                    r.images.append(_image_item(f"{r.name} \u00b7 page {i + 1}", model))
            elif needs_image:
                scanned += 1
        return texts, scanned
    finally:
        doc.close()


def _pdf_pypdf(path: Path):
    try:
        from pypdf import PdfReader
    except Exception:  # noqa: BLE001
        return None
    try:
        reader = PdfReader(str(path))
        return [(page.extract_text() or "") for page in reader.pages]
    except Exception:  # noqa: BLE001
        return None


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
S_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PR_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _xml(zf: zipfile.ZipFile, name: str):
    try:
        return ET.fromstring(zf.read(name))
    except (KeyError, ET.ParseError):
        return None


def _zip_images(r: _Result, zf: zipfile.ZipFile, folder: str, limit: int = 4):
    names = [n for n in zf.namelist()
             if n.startswith(folder) and Path(n).suffix.lower() in
             {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"}]
    names = [n for n in names if zf.getinfo(n).file_size > 4096]  # skip icons/bullets
    added = 0
    for name in names[:limit * 2]:
        if added >= limit:
            break
        if r.add_image(f"{r.name} \u00b7 {Path(name).name}", zf.read(name),
                       thumb=added == 0):
            added += 1
    if added:
        r.notes.append(f"{added} image(s) embedded in the file are attached as images.")


def _docx_paragraph(p) -> str:
    out = []
    for node in p.iter():
        if node.tag == W_NS + "t" and node.text:
            out.append(node.text)
        elif node.tag == W_NS + "tab":
            out.append("\t")
        elif node.tag in (W_NS + "br", W_NS + "cr"):
            out.append("\n")
    text = "".join(out)
    style = p.find(f"{W_NS}pPr/{W_NS}pStyle")
    val = (style.get(W_NS + "val") if style is not None else "") or ""
    m = re.match(r"(?i)heading\s*(\d)", val)
    if m and text.strip():
        return "#" * int(m.group(1)) + " " + text
    if val.lower() == "title" and text.strip():
        return "# " + text
    if p.find(f"{W_NS}pPr/{W_NS}numPr") is not None and text.strip():
        return "\u2022 " + text
    return text


def _docx_body(root) -> str:
    body = root.find(W_NS + "body") if root is not None else None
    if body is None:
        return ""
    lines = []
    for child in body:
        if child.tag == W_NS + "p":
            lines.append(_docx_paragraph(child))
        elif child.tag == W_NS + "tbl":
            for tr in child.iter(W_NS + "tr"):
                cells = [" ".join(_docx_paragraph(p) for p in tc.iter(W_NS + "p")).strip()
                         for tc in tr.findall(W_NS + "tc")]
                lines.append("| " + " | ".join(cells) + " |")
            lines.append("")
    return "\n".join(lines)


def _read_docx(r: _Result, zf: zipfile.ZipFile):
    r.kind, r.label = "document", "Word document"
    parts = [_docx_body(_xml(zf, "word/document.xml"))]
    for name in sorted(zf.namelist()):
        if re.match(r"word/(header|footer)\d*\.xml$", name):
            root = _xml(zf, name)
            if root is not None:
                text = "\n".join(_docx_paragraph(p) for p in root.iter(W_NS + "p")).strip()
                if text:
                    parts.append(f"[{Path(name).stem}] {text}")
    for name, title in (("word/footnotes.xml", "Footnotes"),
                        ("word/endnotes.xml", "Endnotes"),
                        ("word/comments.xml", "Comments")):
        root = _xml(zf, name)
        if root is not None:
            text = "\n".join(_docx_paragraph(p) for p in root.iter(W_NS + "p")).strip()
            if text:
                parts.append(f"## {title}\n{text}")
    r.set_text("\n\n".join(p for p in parts if p))
    words = len(r.text.split())
    r.details.append(f"{words:,} words")
    _zip_images(r, zf, "word/media/")


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref or "")
    if not letters:
        return 0
    n = 0
    for ch in letters.group(0):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _read_xlsx(r: _Result, zf: zipfile.ZipFile):
    r.kind, r.label = "spreadsheet", "Spreadsheet"
    shared = []
    root = _xml(zf, "xl/sharedStrings.xml")
    if root is not None:
        for si in root.findall(S_NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(S_NS + "t")))
    rels = {}
    rel_root = _xml(zf, "xl/_rels/workbook.xml.rels")
    if rel_root is not None:
        for rel in rel_root:
            target = rel.get("Target", "")
            target = target.lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            rels[rel.get("Id")] = target
    sheets = []
    wb = _xml(zf, "xl/workbook.xml")
    if wb is not None:
        for sheet in wb.iter(S_NS + "sheet"):
            sheets.append((sheet.get("name"), rels.get(sheet.get(R_NS + "id"))))
    if not sheets:
        sheets = [(Path(n).stem, n) for n in sorted(zf.namelist())
                  if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
    out = []
    budget = MAX_TEXT_CHARS
    for name, target in sheets:
        if not target:
            continue
        root = _xml(zf, target)
        if root is None:
            continue
        rows = []
        for row in root.iter(S_NS + "row"):
            values = {}
            for c in row.findall(S_NS + "c"):
                kind = c.get("t")
                v = c.find(S_NS + "v")
                value = v.text if v is not None and v.text is not None else ""
                if kind == "s" and value.isdigit():
                    value = shared[int(value)] if int(value) < len(shared) else ""
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(S_NS + "t"))
                elif kind == "b":
                    value = "TRUE" if value == "1" else "FALSE"
                if value != "":
                    values[_col_index(c.get("r", ""))] = value
            if values:
                width = max(values) + 1
                rows.append([values.get(i, "") for i in range(width)])
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        shown = rows[:5000]
        writer.writerows(shown)
        cols = max((len(x) for x in rows), default=0)
        block = f"## Sheet: {name} ({len(rows)} rows \u00d7 {cols} columns)\n" + buf.getvalue()
        if len(rows) > len(shown):
            block += f"\n(only the first {len(shown)} rows are included)\n"
        out.append(block[:budget])
        budget -= len(out[-1])
        if budget <= 0:
            break
    r.details.append(f"{len(sheets)} sheet" + ("s" if len(sheets) != 1 else ""))
    r.set_text("\n\n".join(out))
    _zip_images(r, zf, "xl/media/", limit=3)


def _slide_number(name: str) -> int:
    m = re.search(r"(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def _drawing_text(root) -> str:
    lines = []
    for p in root.iter(A_NS + "p"):
        text = "".join(t.text or "" for t in p.iter(A_NS + "t"))
        if text.strip():
            lines.append(text)
    return "\n".join(lines)


def _read_pptx(r: _Result, zf: zipfile.ZipFile):
    r.kind, r.label = "presentation", "Presentation"
    slides = sorted((n for n in zf.namelist()
                     if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=_slide_number)
    out = []
    for index, name in enumerate(slides, 1):
        root = _xml(zf, name)
        block = f"## Slide {index}\n" + (_drawing_text(root) if root is not None else "")
        rels = _xml(zf, f"ppt/slides/_rels/{Path(name).name}.rels")
        if rels is not None:
            for rel in rels:
                if rel.get("Type", "").endswith("/notesSlide"):
                    target = os.path.normpath(os.path.join("ppt/slides", rel.get("Target", "")))
                    notes = _xml(zf, target.replace("\\", "/"))
                    text = _drawing_text(notes) if notes is not None else ""
                    # notes pages repeat the slide number placeholder; skip bare digits
                    text = "\n".join(l for l in text.splitlines() if not l.strip().isdigit())
                    if text.strip():
                        block += f"\nSpeaker notes: {text}"
        out.append(block)
    r.details.append(f"{len(slides)} slide" + ("s" if len(slides) != 1 else ""))
    r.set_text("\n\n".join(out))
    _zip_images(r, zf, "ppt/media/")


ODF_NS = {
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
}


def _odf_text(node) -> str:
    T = "{%s}" % ODF_NS["text"]
    out = [node.text or ""]
    for child in node:
        if child.tag == T + "s":
            out.append(" " * int(child.get(T + "c", "1") or 1))
        elif child.tag == T + "tab":
            out.append("\t")
        elif child.tag == T + "line-break":
            out.append("\n")
        else:
            out.append(_odf_text(child))
        out.append(child.tail or "")
    return "".join(out)


def _read_odf(r: _Result, zf: zipfile.ZipFile):
    T = "{%s}" % ODF_NS["text"]
    TB = "{%s}" % ODF_NS["table"]
    D = "{%s}" % ODF_NS["draw"]
    ext = r.path.suffix.lower()
    r.kind, r.label = {
        ".ods": ("spreadsheet", "Spreadsheet"), ".ots": ("spreadsheet", "Spreadsheet"),
        ".odp": ("presentation", "Presentation"), ".otp": ("presentation", "Presentation"),
        ".odg": ("document", "Drawing"),
    }.get(ext, ("document", "Document"))
    root = _xml(zf, "content.xml")
    if root is None:
        r.notes.append("This OpenDocument file has no readable content.")
        return
    lines = []
    slide = 0

    def walk(node):
        nonlocal slide
        for child in node:
            tag = child.tag
            if tag == D + "page":
                slide += 1
                lines.append(f"\n## Slide {slide}")
                walk(child)
            elif tag == TB + "table":
                lines.append(f"\n## Table: {child.get(TB + 'name', '')}")
                for row in child.iter(TB + "table-row"):
                    cells = []
                    for cell in row:
                        if cell.tag not in (TB + "table-cell", TB + "covered-table-cell"):
                            continue
                        value = " ".join(_odf_text(p) for p in cell.iter(T + "p")).strip()
                        repeat = int(cell.get(TB + "number-columns-repeated", "1") or 1)
                        cells.extend([value] * (min(repeat, 50) if value else 1))
                    while cells and not cells[-1]:
                        cells.pop()
                    if cells:
                        lines.append(",".join(
                            f'"{c}"' if ("," in c or '"' in c) else c for c in cells))
            elif tag == T + "h":
                level = int(child.get(T + "outline-level", "1") or 1)
                lines.append("#" * min(level, 6) + " " + _odf_text(child))
            elif tag == T + "p":
                lines.append(_odf_text(child))
            elif tag == T + "list-item":
                for p in child.iter(T + "p"):
                    lines.append("\u2022 " + _odf_text(p))
            else:
                walk(child)

    walk(root)
    r.set_text("\n".join(lines))
    if slide:
        r.details.append(f"{slide} slides")
    else:
        r.details.append(f"{len(r.text.split()):,} words")
    _zip_images(r, zf, "Pictures/")


def _read_epub(r: _Result, zf: zipfile.ZipFile):
    r.kind, r.label = "document", "E-book"
    container = _xml(zf, "META-INF/container.xml")
    opf_path = None
    if container is not None:
        for node in container.iter():
            if node.tag.endswith("rootfile"):
                opf_path = node.get("full-path")
                break
    order = []
    if opf_path:
        opf = _xml(zf, opf_path)
        base = os.path.dirname(opf_path)
        if opf is not None:
            manifest = {i.get("id"): i.get("href") for i in opf.iter() if i.tag.endswith("item")}
            for ref in opf.iter():
                if ref.tag.endswith("itemref") and manifest.get(ref.get("idref")):
                    order.append(os.path.normpath(os.path.join(base, manifest[ref.get("idref")])).replace("\\", "/"))
    if not order:
        order = sorted(n for n in zf.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")))
    out, total = [], 0
    for name in order:
        try:
            text = html_to_text(decode_text(zf.read(name)))
        except KeyError:
            continue
        out.append(text)
        total += len(text)
        if total > MAX_TEXT_CHARS:
            break
    r.details.append(f"{len(order)} sections")
    r.set_text("\n\n".join(out))


def rtf_to_text(data: str) -> str:
    """Small RTF reader: drops control groups, keeps paragraphs and \\uN chars."""
    data = re.sub(r"\{\\\*[^{}]*(\{[^{}]*\}[^{}]*)*\}", "", data)
    for group in ("fonttbl", "colortbl", "stylesheet", "info", "pict"):
        data = re.sub(r"\{\\" + group + r"(?:[^{}]|\{[^{}]*\})*\}", "", data)
    data = re.sub(r"\\(par|line|row)\b ?", "\n", data)
    data = re.sub(r"\\(tab|cell)\b ?", "\t", data)
    data = re.sub(r"\\'([0-9a-fA-F]{2})",
                  lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", "replace"), data)
    data = re.sub(r"\\u(-?\d+)\??",
                  lambda m: chr(int(m.group(1)) % 65536), data)
    data = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", data)
    data = data.replace("\\{", "{").replace("\\}", "}").replace("\\\\", "\\")
    return data.replace("{", "").replace("}", "")


def _read_text(r: _Result, data: bytes):
    ext = r.path.suffix.lower()
    text = decode_text(data)
    lines = text.count("\n") + 1
    if ext in CODE_EXT:
        r.kind, r.label = "code", "Code"
        if ext == ".ipynb":
            text = _notebook_text(text) or text
    elif ext in (".csv", ".tsv"):
        r.kind, r.label = "spreadsheet", "CSV" if ext == ".csv" else "TSV"
    elif ext in (".html", ".htm", ".xhtml"):
        r.kind, r.label = "code", "HTML"
    elif ext in (".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env"):
        r.kind, r.label = "code", ext.lstrip(".").upper()
    elif ext == ".rtf" or text.startswith("{\\rtf"):
        r.kind, r.label = "document", "Rich text"
        text = rtf_to_text(text)
    elif ext in (".md", ".markdown"):
        r.kind, r.label = "text", "Markdown"
    elif ext == ".svg":
        r.kind, r.label = "image", "SVG"
    else:
        r.kind, r.label = "text", "Text"
    r.details.append(f"{lines:,} lines")
    if len(data) >= MAX_READ_BYTES:
        r.notes.append(f"Only the first {human_size(MAX_READ_BYTES)} of this file were read.")
    r.set_text(text)


def _notebook_text(raw: str) -> str:
    import json
    try:
        nb = json.loads(raw)
    except ValueError:
        return ""
    out = []
    for i, cell in enumerate(nb.get("cells", []), 1):
        src = "".join(cell.get("source", []))
        out.append(f"# [{cell.get('cell_type', 'cell')} {i}]\n{src}")
        for output in cell.get("outputs", [])[:3]:
            text = "".join(output.get("text", [])) or "".join(
                (output.get("data", {}) or {}).get("text/plain", []))
            if text:
                out.append("# output:\n" + text[:2000])
    return "\n\n".join(out)


def _archive_entry(r: _Result, name: str, data: bytes, read_count: list) -> str:
    ext = Path(name).suffix.lower()
    if ext in IMAGE_EXT and len(r.images) < 3:
        if r.add_image(f"{r.name} \u00b7 {name}", data, thumb=not r.thumb):
            return f"(image attached: {name})"
    if read_count[0] >= MAX_ARCHIVE_MEMBERS_READ or not data:
        return ""
    if looks_textual(data):
        read_count[0] += 1
        return f"--- {name} ---\n{decode_text(data)[:20_000]}"
    return ""


def _read_zip_archive(r: _Result, zf: zipfile.ZipFile):
    r.kind, r.label = "archive", "ZIP archive"
    infos = [i for i in zf.infolist() if not i.is_dir()]
    listing = "\n".join(f"{i.filename}  ({human_size(i.file_size)})" for i in infos[:500])
    blocks, count = [], [0]
    for info in infos:
        if info.file_size > 2 * 1024 * 1024:
            continue
        try:
            data = zf.read(info)
        except Exception:  # noqa: BLE001 -- encrypted member, bad CRC...
            continue
        block = _archive_entry(r, info.filename, data, count)
        if block:
            blocks.append(block)
    r.details.append(f"{len(infos)} files")
    r.set_text("Files in the archive:\n" + listing
               + ("\n\n" + "\n\n".join(blocks) if blocks else ""))


def _read_tar(r: _Result, tf: tarfile.TarFile):
    r.kind, r.label = "archive", "TAR archive"
    members = [m for m in tf.getmembers() if m.isfile()]
    listing = "\n".join(f"{m.name}  ({human_size(m.size)})" for m in members[:500])
    blocks, count = [], [0]
    for m in members:
        if m.size > 2 * 1024 * 1024:
            continue
        handle = tf.extractfile(m)
        if handle is None:
            continue
        block = _archive_entry(r, m.name, handle.read(), count)
        if block:
            blocks.append(block)
    r.details.append(f"{len(members)} files")
    r.set_text("Files in the archive:\n" + listing
               + ("\n\n" + "\n\n".join(blocks) if blocks else ""))


# -- audio / video ----------------------------------------------------------
_whisper_lock = threading.Lock()
_whisper_model = None


def _transcribe(path: str) -> tuple[str | None, str]:
    """(transcript, problem). Uses faster-whisper on this PC when installed."""
    global _whisper_model
    try:
        from faster_whisper import WhisperModel
    except Exception:  # noqa: BLE001
        return None, ("couldn't be transcribed on this PC (install "
                      "faster-whisper: python -m pip install faster-whisper)")
    try:
        with _whisper_lock:
            if _whisper_model is None:
                size = os.environ.get("WHISPER_MODEL_SIZE", "base")
                _whisper_model = WhisperModel(size, device="cpu", compute_type="int8")
            segments, _info = _whisper_model.transcribe(path, beam_size=5)
            lines = [f"[{_duration(s.start)}] {s.text.strip()}" for s in segments]
        return "\n".join(lines).strip(), ""
    except Exception as exc:  # noqa: BLE001
        return None, f"couldn't be transcribed ({type(exc).__name__}: {str(exc)[:160]})"


def ffmpeg_exe() -> str | None:
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:  # noqa: BLE001
        pass
    return shutil.which("ffmpeg")


def _probe(exe: str, path: Path) -> dict:
    try:
        proc = subprocess.run([exe, "-hide_banner", "-i", str(path)],
                              capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        return {}
    err = proc.stderr.decode("utf-8", "replace")
    info = {}
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"Video: [^\n]*?(\d{2,5})x(\d{2,5})", err)
    if m:
        info["size"] = (int(m.group(1)), int(m.group(2)))
    info["audio"] = "Audio:" in err
    return info


def _ffmpeg_frame(exe: str, path: Path, at: float) -> bytes:
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(path),
             "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", "-f", "image2pipe",
             "-vcodec", "mjpeg", "-"],
            capture_output=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return proc.stdout if proc.returncode == 0 else b""
    except Exception:  # noqa: BLE001
        return b""


def _ffmpeg_wav(exe: str, path: Path) -> str | None:
    fd, out = tempfile.mkstemp(prefix="friday-chat-audio-", suffix=".wav")
    os.close(fd)
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(path), "-vn",
             "-ac", "1", "-ar", "16000", "-t", "3600", out],
            capture_output=True, timeout=600,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode == 0 and os.path.getsize(out) > 1000:
            return out
    except Exception:  # noqa: BLE001
        pass
    try:
        os.remove(out)
    except OSError:
        pass
    return None


def _read_audio(r: _Result):
    r.kind, r.label = "audio", "Audio"
    seconds = None
    if r.path.suffix.lower() == ".wav":
        try:
            with wave.open(str(r.path)) as w:
                seconds = w.getnframes() / float(w.getframerate() or 1)
        except Exception:  # noqa: BLE001
            pass
    exe = ffmpeg_exe()
    if seconds is None and exe:
        seconds = _probe(exe, r.path).get("duration")
    if seconds:
        r.details.append(_duration(seconds))
    transcript, problem = _transcribe(str(r.path))
    if transcript is None and exe and r.path.suffix.lower() not in (".wav",):
        wav = _ffmpeg_wav(exe, r.path)
        if wav:
            try:
                transcript, problem = _transcribe(wav)
            finally:
                os.remove(wav)
    if transcript is not None:
        r.details.append("transcribed")
        r.set_text("Transcript:\n" + (transcript or "(no speech detected)"))
    mime = r.mime if r.mime != "audio/x-wav" else "audio/wav"
    if r.size <= NATIVE_MAX_BYTES and mime in GEMINI_AUDIO_MIMES:
        r.native.append({"name": r.name, "mime": mime,
                         "data": _b64(_read_bytes(r.path, NATIVE_MAX_BYTES))})
    if transcript is None:
        r.notes.append("This is an audio file, but it " + problem + "."
                       + (" Gemini models can still listen to it directly."
                          if r.native else ""))


def _read_video(r: _Result):
    r.kind, r.label = "video", "Video"
    exe = ffmpeg_exe()
    transcript = None
    if exe:
        info = _probe(exe, r.path)
        seconds = info.get("duration") or 0
        if seconds:
            r.details.append(_duration(seconds))
        if info.get("size"):
            r.details.append("%d\u00d7%d" % info["size"])
        count = 1 if seconds < 2 else min(MAX_IMAGES_PER_FILE, max(2, int(seconds // 5) + 1))
        times = [seconds * (i + 0.5) / count for i in range(count)] if seconds else [0.0]
        for i, at in enumerate(times):
            frame = _ffmpeg_frame(exe, r.path, at)
            if frame:
                r.add_image(f"{r.name} \u00b7 frame at {_duration(at)}", frame, thumb=i == 0)
        if r.images:
            r.details.append(f"{len(r.images)} frames")
        if info.get("audio"):
            wav = _ffmpeg_wav(exe, r.path)
            if wav:
                try:
                    transcript, problem = _transcribe(wav)
                finally:
                    os.remove(wav)
                if transcript is None:
                    r.notes.append("The soundtrack " + problem + ".")
    else:
        r.notes.append("Video frames couldn't be extracted because ffmpeg isn't "
                       "available (python -m pip install imageio-ffmpeg).")
    if transcript is not None:
        r.set_text("Soundtrack transcript:\n" + (transcript or "(no speech detected)"))
    if r.images:
        r.notes.append(f"{len(r.images)} frames sampled evenly through the video "
                       "are attached as images, in order.")
    mime = {"video/x-matroska": "", "video/x-m4v": "video/mp4"}.get(r.mime, r.mime)
    if r.size <= NATIVE_MAX_BYTES and mime in GEMINI_VIDEO_MIMES:
        r.native.append({"name": r.name, "mime": mime,
                         "data": _b64(_read_bytes(r.path, NATIVE_MAX_BYTES))})


def _read_binary(r: _Result, data: bytes):
    r.kind, r.label = "binary", _binary_label(r.path, data)
    strings = binary_strings(data)
    head = " ".join(f"{b:02x}" for b in data[:32])
    text = f"File header (hex): {head}"
    if strings:
        text += "\n\nReadable text found in the file:\n" + strings
    r.set_text(text)
    r.notes.append("This is a binary file; the readable text inside it was "
                   "extracted on a best-effort basis.")


_MAGIC = [(b"\xd0\xcf\x11\xe0", "Legacy Office file"), (b"MZ", "Windows program"),
          (b"\x7fELF", "Linux program"), (b"SQLite format 3", "SQLite database"),
          (b"7z\xbc\xaf", "7-Zip archive"), (b"Rar!", "RAR archive"),
          (b"%PDF", "PDF"), (b"\x00\x01\x00\x00", "Font"), (b"OTTO", "Font"),
          (b"wOFF", "Web font"), (b"\xca\xfe\xba\xbe", "Java class")]


def _binary_label(path: Path, data: bytes) -> str:
    ext = path.suffix.lower()
    named = {".doc": "Word 97-2003 document", ".xls": "Excel 97-2003 workbook",
             ".ppt": "PowerPoint 97-2003 file", ".msg": "Outlook message",
             ".exe": "Windows program", ".dll": "Windows library",
             ".db": "Database", ".sqlite": "SQLite database",
             ".7z": "7-Zip archive", ".rar": "RAR archive", ".iso": "Disk image",
             ".ttf": "Font", ".otf": "Font", ".woff": "Web font", ".woff2": "Web font"}
    if ext in named:
        return named[ext]
    for magic, label in _MAGIC:
        if data.startswith(magic):
            return label
    return (ext.lstrip(".").upper() + " file") if ext else "Binary file"


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def read_attachment(path) -> dict:
    """Read any file into a payload dict (see module docstring). Raises
    AttachmentError only when the file can't be opened at all."""
    p = Path(os.path.expanduser(str(path)))
    if not p.exists():
        raise AttachmentError(f"{p.name or path} wasn't found.")
    if p.is_dir():
        raise AttachmentError(f"{p.name} is a folder. Attach the files inside it, "
                              "or zip it first.")
    try:
        size = p.stat().st_size
        with open(p, "rb") as handle:
            head = handle.read(8192)
    except OSError as exc:
        raise AttachmentError(f"{p.name} couldn't be opened ({exc.strerror or exc}).") from exc

    r = _Result(p, size)
    ext = p.suffix.lower()
    try:
        _dispatch(r, p, ext, head)
    except AttachmentError:
        raise
    except Exception as exc:  # noqa: BLE001 -- never lose the attachment
        r.notes.append(f"Reading this file hit a problem ({type(exc).__name__}); "
                       "only part of it may be included.")
        if not r.text:
            try:
                data = _read_bytes(p)
                r.set_text(decode_text(data) if looks_textual(data) else binary_strings(data))
            except Exception:  # noqa: BLE001
                pass
    if size == 0:
        r.notes.append("The file is empty.")
    return r.payload()


def _dispatch(r: _Result, p: Path, ext: str, head: bytes):
    if ext in IMAGE_EXT or (head.startswith((b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"BM"))
                            and ext not in CODE_EXT):
        _read_image(r, _read_bytes(p, 256 * 1024 * 1024))
        if r.images or r.notes:
            return
    if ext in (".svg", ".svgz"):
        data = _read_bytes(p)
        _read_image(r, data)
        if not r.text:
            r.set_text(decode_text(data))
        return
    if ext == ".pdf" or head.startswith(b"%PDF"):
        _read_pdf(r)
        return
    if ext in AUDIO_EXT or r.mime.startswith("audio/"):
        _read_audio(r)
        return
    if ext in VIDEO_EXT or (r.mime.startswith("video/") and ext != ".ts"):
        _read_video(r)
        return
    if head.startswith(b"PK\x03\x04") or ext in WORD_EXT | EXCEL_EXT | PPT_EXT | ODF_EXT | {".epub"}:
        try:
            with zipfile.ZipFile(p) as zf:
                names = set(zf.namelist())
                if "word/document.xml" in names:
                    return _read_docx(r, zf)
                if "xl/workbook.xml" in names:
                    return _read_xlsx(r, zf)
                if "ppt/presentation.xml" in names:
                    return _read_pptx(r, zf)
                if "content.xml" in names and "mimetype" in names:
                    if b"epub" not in zf.read("mimetype"):
                        return _read_odf(r, zf)
                if ext == ".epub" or "META-INF/container.xml" in names:
                    return _read_epub(r, zf)
                return _read_zip_archive(r, zf)
        except zipfile.BadZipFile:
            pass
    if ext in (".tar", ".tgz", ".tbz2", ".txz") or p.name.lower().endswith(
            (".tar.gz", ".tar.bz2", ".tar.xz")):
        try:
            with tarfile.open(p) as tf:
                return _read_tar(r, tf)
        except tarfile.TarError:
            pass
    for magic, opener, label in ((b"\x1f\x8b", gzip.open, "GZIP"),
                                 (b"BZh", bz2.open, "BZIP2"),
                                 (b"\xfd7zXZ", lzma.open, "XZ")):
        if head.startswith(magic):
            with opener(p, "rb") as handle:
                inner = handle.read(MAX_READ_BYTES)
            r.kind, r.label = "archive", f"{label} file"
            inner_name = p.stem
            if inner.startswith(b"ustar", 257) or inner[257:262] == b"ustar":
                with tarfile.open(fileobj=io.BytesIO(inner)) as tf:
                    return _read_tar(r, tf)
            if looks_textual(inner):
                r.set_text(f"Decompressed {inner_name}:\n" + decode_text(inner))
            else:
                r.set_text(f"Decompressed {inner_name} (binary):\n" + binary_strings(inner))
            return
    data = _read_bytes(p)
    known_binary = any(head.startswith(magic) for magic, _label in _MAGIC)
    if not known_binary and looks_textual(data):
        _read_text(r, data)
        return
    _read_binary(r, data)


# ---------------------------------------------------------------------------
# meta (what the transcript shows / history stores) vs payload (contents)
# ---------------------------------------------------------------------------
META_KEYS = ("id", "name", "kind", "mime", "size", "summary", "thumb", "path")


def meta_of(payload: dict) -> dict:
    meta = {k: payload.get(k) for k in META_KEYS}
    meta["imageCount"] = len(payload.get("images") or [])
    meta["note"] = " ".join(payload.get("notes") or [])[:400]
    return meta


def _file_block(index: int, payload: dict, text: str, cut: bool,
                image_numbers: list[int], native: bool) -> str:
    name = payload.get("name", "file")
    lines = [f"=== File {index}: {name} \u2014 {payload.get('summary', '')} ==="]
    if image_numbers:
        span = (f"#{image_numbers[0]}" if len(image_numbers) == 1
                else f"#{image_numbers[0]}\u2013#{image_numbers[-1]}")
        lines.append(f"(Attached as image {span} of this message.)")
    if native:
        lines.append("(The original file is also attached for models that "
                     "accept it directly.)")
    for note in payload.get("notes") or []:
        lines.append(f"Note: {note}")
    if text:
        lines.append(text)
    if cut or payload.get("truncated"):
        lines.append(f"[\u2026 the rest of {name} was cut to fit the model's "
                     "context. Ask about a specific part to see more.]")
    lines.append(f"=== End of {name} ===")
    return "\n".join(lines)


def _shares(lengths: list[int], budget: int) -> list[int]:
    """Split `budget` chars across texts fairly (short ones keep everything)."""
    shares = [0] * len(lengths)
    remaining = budget
    order = sorted(range(len(lengths)), key=lambda i: lengths[i])
    left = len(lengths)
    for i in order:
        fair = remaining // max(left, 1)
        shares[i] = min(lengths[i], fair)
        remaining -= shares[i]
        left -= 1
    return shares


def compose_prompt(user_text: str, payloads: list[dict], *,
                   char_budget: int = MAX_TURN_FILE_CHARS,
                   max_images: int = MAX_TURN_IMAGES):
    """The user's message plus every attached file, as a MediaPrompt."""
    import chat_media

    user_text = (user_text or "").strip()
    payloads = [p for p in payloads or [] if p]
    if not payloads:
        return chat_media.MediaPrompt(user_text, (), user_text)
    shares = _shares([len(p.get("text") or "") for p in payloads], char_budget)
    media, blocks, native_bytes = [], [], 0
    image_no = 0
    for index, (payload, share) in enumerate(zip(payloads, shares), 1):
        numbers = []
        for item in payload.get("images") or []:
            if image_no >= max_images:
                break
            image_no += 1
            numbers.append(image_no)
            media.append(dict(item))
        native = False
        for item in payload.get("native") or []:
            size = len(item.get("data") or "") * 3 // 4
            if native_bytes + size <= MAX_TURN_NATIVE_BYTES:
                native_bytes += size
                media.append(dict(item))
                native = True
        text = payload.get("text") or ""
        blocks.append(_file_block(index, payload, text[:share], len(text) > share,
                                  numbers, native))
    skipped = sum(len(p.get("images") or []) for p in payloads) - image_no
    intro = user_text or ("Please look at the attached file"
                          + ("s" if len(payloads) > 1 else "") + ".")
    header = (f"[The user attached {len(payloads)} file"
              + ("s" if len(payloads) > 1 else "")
              + ". The Chat panel read them on the user's PC; their contents follow.]")
    if skipped > 0:
        header += f"\n[{skipped} more image(s) were left out to keep the request small.]"
    text = intro + "\n\n" + header + "\n\n" + "\n\n".join(blocks)
    return chat_media.MediaPrompt(text, media, user_text or intro)


def history_excerpt(payload: dict, limit: int = 6000) -> str:
    """A short reminder of an EARLIER message's file for the context block."""
    text = (payload.get("text") or "").strip()
    head = f"{payload.get('name', 'file')} ({payload.get('summary', '')})"
    if not text:
        return head
    cut = text[:limit]
    return head + ":\n" + cut + ("\n[\u2026]" if len(text) > limit else "")


def save_clipboard_image(qimage, folder: str | None = None) -> str:
    """Write a pasted QImage to a PNG file and return its path."""
    from datetime import datetime
    folder = folder or os.path.join(tempfile.gettempdir(), "friday-chat-pastes")
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H.%M.%S")
    path = os.path.join(folder, f"Pasted image {stamp}.png")
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"Pasted image {stamp} ({n}).png")
        n += 1
    if not qimage.save(path, "PNG"):
        raise AttachmentError("The pasted image couldn't be saved.")
    return path


__all__ = ["read_attachment", "compose_prompt", "meta_of", "history_excerpt",
           "AttachmentError", "MAX_ATTACHMENTS", "html_to_text", "rtf_to_text",
           "decode_text", "looks_textual", "human_size", "save_clipboard_image",
           "ffmpeg_exe"]
