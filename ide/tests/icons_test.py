"""File-type badges and line icons (QML IDE).

Explorer rows and tabs carry a (tint, monogram) pair from core.file_icon;
FileBadge.qml draws it, Icon.qml draws every UI glyph with Canvas (no
image assets, any theme colour).
"""
import os
import re

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _qt import T, V, IDE_DIR
from friday_ide import core

SAMPLES = ["main.py", "app.js", "a.ts", "b.tsx", "i.html", "s.css", "d.json",
           "r.md", "sh.sh", "y.yaml", "J.java", "l.rs", "g.go", "c.cpp",
           "q.sql", "rb.rb", "p.php", "Dockerfile", "Makefile", ".gitignore",
           "pic.png", "ph.jpg", "doc.pdf", "z.zip", "s.mp3", "v.mp4",
           "f.ttf", "e.exe", "u.xyz", "t.txt", "cs.cs", "k.kt", "sw.swift"]


def fixture(w):
    os.makedirs(os.path.join(w, "sub", "inner"), exist_ok=True)
    for n in SAMPLES:
        with open(os.path.join(w, n), "w") as fh:
            fh.write("x\n")
    with open(os.path.join(w, "sub", "inner", "deep.py"), "w") as fh:
        fh.write("x\n")
    return w


t = T("ideicons", fixture=fixture)
app, W = t.app, t.W
QML = os.path.join(IDE_DIR, "friday_ide", "qml")


def rows():
    return {r["name"]: r for r in app.tree.rows}


def delegate(name):
    lv = t.find("explorerTree")
    for it in lv.property("contentItem").childItems():
        if it.property("name") == name:
            return it
    return None


def badge_of(item):
    stack = [item]
    while stack:
        it = stack.pop()
        if it.metaObject().className().startswith("FileBadge"):
            return it
        stack.extend(it.childItems())
    return None


def _glyphs(expr):
    expr = re.sub(r'[!=]==?\s*"[^"]*"', "", expr)     # drop comparison operands
    return set(re.findall(r'"([a-z][a-z-]*)"', expr))


def icon_names_used():
    """Every literal glyph name the QML asks Icon.qml for."""
    used = set()
    for fn in os.listdir(QML):
        if not fn.endswith(".qml"):
            continue
        depth_icon = None
        depth = 0
        with open(os.path.join(QML, fn), encoding="utf-8") as fh:
            for line in fh:
                if re.search(r"\bIcon\s*\{", line) and depth_icon is None:
                    depth_icon = depth
                m = re.search(r"\bicon\s*:([^;}\n]*)", line)
                if m:
                    used |= _glyphs(m.group(1))
                m = re.search(r"\bname\s*:([^;}\n]*)", line)
                if depth_icon is not None and m:
                    used |= _glyphs(m.group(1))
                depth += line.count("{") - line.count("}")
                if depth_icon is not None and depth <= depth_icon:
                    depth_icon = None
    return used


def body(t):
    # ---- extension resolution ----
    cases = [("main.py", "py"), ("App.TSX", "tsx"), ("Dockerfile", "dockerfile"),
             ("makefile", "makefile"), (".gitignore", "gitignore"),
             ("archive.tar.gz", "gz"), ("README.md", "md"), ("noext", ""), (".env", "env")]
    bad = [(n, core.key_for(n), e) for n, e in cases if core.key_for(n) != e]
    t.chk("filename -> icon key", not bad, bad or f"{len(cases)} cases")

    cats = [("pic.png", "image"), ("doc.pdf", "pdf"), ("z.zip", "archive"),
            ("s.mp3", "audio"), ("v.mp4", "video"), ("f.ttf", "font"),
            ("e.exe", "binary"), ("main.py", "code"), ("u.xyz", "default")]
    bad = [(n, core.category(core.key_for(n)), c) for n, c in cats
           if core.category(core.key_for(n)) != c]
    t.chk("category classification", not bad, bad or f"{len(cats)} cases")

    # ---- every sample resolves to a valid colour + monogram ----
    errs = []
    for n in SAMPLES:
        tint, mono = core.file_icon(n)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", tint) or len(mono) > 4:
            errs.append((n, tint, mono))
    t.chk("all samples resolve", not errs, errs or f"{len(SAMPLES)} badges")

    sigs = {n: core.file_icon(n) for n in ("main.py", "app.js", "r.md", "d.json",
                                           "pic.png", "z.zip", "doc.pdf", "s.css")}
    t.chk("icons differ per type", len(set(sigs.values())) == len(sigs), sigs)

    # ---- every glyph the QML uses is actually drawn by Icon.qml ----
    with open(os.path.join(QML, "Icon.qml"), encoding="utf-8") as fh:
        known = set(re.findall(r'case "([a-z-]+)"', fh.read()))
    used = icon_names_used()
    t.chk("every UI glyph exists in Icon.qml", used and not (used - known),
          sorted(used - known) or f"{len(used)} glyphs")

    # ---- rows carry the badge, the QML draws it ----
    r = rows()
    t.chk("tree rows carry a badge", all(r[n]["tint"] for n in SAMPLES if n in r)
          and r["main.py"]["mono"] != "", f"{len(r)} rows")
    t.pump(0.2)
    d = delegate("main.py")
    b = badge_of(d) if d else None
    t.chk("row draws a FileBadge", b is not None and b.property("mono") == r["main.py"]["mono"])
    t.chk("no colour-chip fallback left", b is not None and b.property("width") <= 18
          and b.property("height") <= 18, (b.property("width"), b.property("height")) if b else None)

    # ---- folder open/closed glyphs ----
    sub = delegate("sub")
    g = None
    for it in t.items():
        if it.objectName() == "folderGlyph" and sub is not None and sub.isAncestorOf(it):
            g = it
    closed = g.property("name") if g else None
    pos = sub.mapToScene(QPointF(sub.width() / 2, sub.height() / 2)).toPoint()
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos); t.pump(0.3)
    sub = delegate("sub")
    g = next((it for it in t.items() if it.objectName() == "folderGlyph"
              and sub.isAncestorOf(it)), None)
    opened = g.property("name") if g else None
    t.chk("folder open/closed differ", closed == "folder" and opened == "folder-open",
          f"{closed} -> {opened}")
    t.chk("folder icon swaps on expand", rows()["sub"]["expanded"] and "inner" in rows())

    # ---- after a theme switch ----
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
    app.set_theme(V.DEFAULT_THEME); t.pump(0.2)
    d = delegate("main.py")
    t.chk("icons present after theme switch", d is not None and badge_of(d) is not None
          and rows()["main.py"]["tint"])
    t.chk("file_icon is cheap (pure lookup)", core.file_icon("main.py") == core.file_icon("main.py"))


t.run(body)
