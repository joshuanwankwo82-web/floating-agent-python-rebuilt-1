"""Image and PDF viewing (QML IDE).

Images are decoded by Qt's image plugins, falling back to the IDE's own
pure-Python codecs (TGA/BMP/JPEG) when a plugin rejects a file; PDFs are drawn by Qt PDF
(QtQuick.Pdf), with the IDE's pure-Python text extraction always one
click away. Formats that need an optional Qt image plugin (webp, tiff) are allowed to either display *or* say clearly that they can't --
both are correct behaviour.
"""
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _fixtures import make_image_workspace, make_pdf
from _qt import T, V


def fixture(w):
    make_image_workspace(w)
    make_pdf(os.path.join(w, "doc.pdf"), ["PAGE ONE TOKEN", "PAGE TWO TOKEN", "PAGE THREE TOKEN"])
    with open(os.path.join(w, "notes.py"), "w") as fh:
        fh.write("x = 1\n")
    return w


t = T("idemedia", fixture=fixture)
app, W = t.app, t.W
READY, ERROR = 1, 3


def image():
    return t.find("mediaImage")


def button(tip, text=None):
    for it in t.items():
        if not it.isVisible():
            continue
        if (tip and it.property("tip") == tip) or (text and it.property("text") == text
                                                  and it.metaObject().className().startswith("FlatButton")):
            return it
    return None


def click(it):
    pos = it.mapToScene(QPointF(it.width() / 2, it.height() / 2)).toPoint()
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos)
    t.pump(0.15)


def open_image(fn):
    app.open_file(os.path.join(W, fn))
    t.pump(0.1)        # (a Qt decode error retries once with the built-in codecs)
    t.wait_for(lambda: image() is not None and image().property("loadStatus") in (READY, ERROR), 4)
    return image()


def body(t):
    # ---- formats Qt decodes out of the box ----
    for fn in ("a.png", "a.gif", "a.ppm", "a.jpg", "a420.jpg", "a.bmp", "a.tga"):
        img = open_image(fn)
        ok = (app._st["currentKind"] == "media" and app._st["mediaKind"] == "image"
              and img is not None and img.property("loadStatus") == READY)
        size = img.property("sourceSize") if img is not None else None
        t.chk(f"{fn} displayed", ok and size.width() > 0, size)
    # ---- optional-plugin formats: display OR explain, never crash ----
    for fn in ("a.webp", "a.tiff"):
        img = open_image(fn)
        st = img.property("loadStatus") if img is not None else None
        explained = any(it.isVisible() and it.property("text") == "This image can't be displayed."
                        for it in t.items())
        t.chk(f"{fn} handled", st == READY or (st == ERROR and explained),
              "displayed" if st == READY else "explained")

    # ---- zoom controls (real clicks) ----
    img = open_image("a.png"); t.pump(0.2)
    s0 = img.property("scale_")
    click(button("Zoom in"))
    s1 = img.property("scale_")
    t.chk("zoom in", s1 > s0, f"{s0:.2f} -> {s1:.2f}")
    click(button("Zoom out"))
    t.chk("zoom out", abs(img.property("scale_") - s0) < 0.01, img.property("scale_"))
    click(button(None, "100%"))
    t.chk("1:1", abs(img.property("scale_") - 1.0) < 0.01)
    click(button("Fit"))
    t.chk("fit", abs(img.property("scale_") - img.property("fitScale")) < 0.001)
    t.chk("photo rendered", img.property("width") > 0 and img.property("height") > 0)
    t.chk("status shows dimensions", t.wait_for(lambda: "140 x 90" in app._st["statusPos"]),
          app._st["statusPos"])

    # ---- PDF ----
    app.open_file(os.path.join(W, "doc.pdf"))
    t.chk("pdf renders", t.wait_for(lambda: t.find("pdfView") is not None, 5)
          and app._st["mediaKind"] == "pdf")
    t.chk("pdf page count", t.wait_for(lambda: "3 pages" in app._st["statusPos"], 5),
          app._st["statusPos"])
    view = t.find("pdfView")
    t.pump(0.4)
    click(button("Next page")); t.pump(0.3)
    t.chk("pdf next page", view.property("currentPage") == 1, view.property("currentPage"))
    click(button("Previous page")); t.pump(0.3)
    t.chk("pdf prev page", view.property("currentPage") == 0)
    click(button(None, "Text")); t.pump(0.2)
    buf = app.current_buffer()
    t.chk("pdf text view", "PAGE ONE TOKEN" in t.text() and "PAGE THREE TOKEN" in t.text(),
          repr(t.text()[-60:]))
    t.chk("pdf text is read-only", buf.get("readonly") is True and app._st["readOnly"])
    t.chk("pdf text tab named after the file", buf["name"] == "doc.pdf (text)")

    # ---- switching between media and code ----
    app.open_file(os.path.join(W, "notes.py")); t.pump()
    t.chk("code view restored", app._st["currentKind"] == "file")
    t.chk("text still editable", t.text().startswith("x = 1") and not app._st["readOnly"])
    app.open_file(os.path.join(W, "a.png")); t.pump()
    t.chk("media view again", app._st["currentKind"] == "media")
    app.open_file(os.path.join(W, "notes.py")); t.pump()
    t.chk("toggles cleanly", app._st["currentKind"] == "file" and t.text().startswith("x = 1"))
    app.open_file(os.path.join(W, "a.png")); t.pump()
    t.chk("save refuses media", app.save_file() is False)
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
    app.set_theme(V.DEFAULT_THEME); t.pump(0.2)
    t.chk("survives theme switch", app._st["currentKind"] == "media"
          and image() is not None and image().property("loadStatus") == READY)
    before = len(app.buffers)
    t.answers()
    app.open_file(os.path.join(W, "missing.png")); t.pump()
    t.chk("missing image rejected", len(app.buffers) == before
          and any(k == "message" for k, _ in t.asked), f"{before} -> {len(app.buffers)}")
    names = [r["name"] for r in app.tree.rows]
    t.chk("images listed in explorer", "a.png" in names and "doc.pdf" in names, names[:6])


t.run(body)
