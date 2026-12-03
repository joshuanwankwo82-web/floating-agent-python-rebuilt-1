"""Simulate a bare install: no Pillow, no external tools (poppler,
ImageMagick...) and no Qt PDF module (PySide6-Addons missing).

Images must still display (Qt's own decoders + the IDE's pure-Python
codecs) and a PDF must open as its extracted text, read-only, explaining
why the pages aren't drawn -- never a blank or broken tab.
"""
import builtins
import os
import shutil
import sys

# ---- block Pillow and Qt PDF for the whole run, hide every external tool ----
_real_import = builtins.__import__


def _blocked(name, *a, **k):
    if name == "PIL" or name.startswith("PIL.") or name == "PySide6.QtPdf" \
            or (name == "PySide6" and a and len(a) >= 3 and a[2] and "QtPdf" in a[2]):
        raise ImportError(f"{name} blocked for this test")
    return _real_import(name, *a, **k)


builtins.__import__ = _blocked
sys.modules.pop("PySide6.QtPdf", None)
sys.modules["PySide6.QtPdf"] = None          # importlib.import_module -> ImportError
shutil.which = lambda *a, **k: None

from _fixtures import make_image_workspace, make_pdf  # noqa: E402
from _qt import T  # noqa: E402


def fixture(w):
    make_image_workspace(w)
    make_pdf(os.path.join(w, "doc.pdf"), ["PAGE ONE TOKEN", "PAGE TWO TOKEN"])
    with open(os.path.join(w, "notes.py"), "w") as fh:
        fh.write("x = 1\n")
    return w


t = T("idenodeps", fixture=fixture)
app, W = t.app, t.W


def body(t):
    t.chk("no external tools visible", shutil.which("pdftoppm") is None
          and shutil.which("magick") is None)
    try:
        import PIL  # noqa: F401
        t.chk("Pillow blocked", False)
    except ImportError:
        t.chk("Pillow blocked", True)
    t.chk("no pdf renderer visible", not app._pdf_renderer_available())

    for fn in ("a.png", "a.bmp", "a.tga", "a.jpg"):
        app.open_file(os.path.join(W, fn)); t.pump(0.1)
        ok = t.wait_for(lambda: t.find("mediaImage") is not None
                        and t.find("mediaImage").property("loadStatus") == 1, 4)
        t.chk(f"{fn} still displays without Pillow", ok)

    pdf = os.path.join(W, "doc.pdf")
    with open(pdf, "rb") as fh:
        original = fh.read()
    app.open_file(pdf); t.pump()
    buf = app.current_buffer()
    txt = t.text()
    t.chk("pdf opens as text", app._st["currentKind"] == "file" and buf.get("pdf_text_of") == pdf)
    t.chk("pdf text extracted", "PAGE ONE TOKEN" in txt, repr(txt[-50:]))
    t.chk("pdf page 2 text", "PAGE TWO TOKEN" in txt)
    t.chk("pdf explains itself", "PDF renderer" in txt and "isn't installed" in txt)
    t.chk("pdf marked read-only", buf.get("readonly") is True and app._st["readOnly"])
    t.answers()
    t.chk("read-only save refused", app.save_file() is False
          and any(k == "message" for k, _ in t.asked))
    with open(pdf, "rb") as fh:
        t.chk("original pdf untouched", fh.read() == original)
    app.open_file(pdf); t.pump()
    t.chk("re-opening reuses the text tab",
          sum(1 for b in app.buffers if b.get("pdf_text_of") == pdf) == 1)
    app.open_file(os.path.join(W, "notes.py")); t.pump()
    t.chk("returns to code view", app._st["currentKind"] == "file"
          and t.text().startswith("x = 1") and not app._st["readOnly"])


t.run(body)
