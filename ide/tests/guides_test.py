"""Explorer indent guides (QML IDE)."""
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _qt import T, V
from friday_ide import core


def fixture(w):
    for d in ("pkg/sub/deep", "other/inner"):
        os.makedirs(os.path.join(w, d), exist_ok=True)
    for f in ("pkg/a.py", "pkg/sub/b.py", "pkg/sub/deep/c.py", "other/inner/x.py", "top.py"):
        with open(os.path.join(w, f), "w") as fh:
            fh.write("x = 1\n")
    return w


t = T("ideguides", fixture=fixture)
app, W = t.app, t.W
P = lambda rel: os.path.normpath(os.path.join(W, rel))  # noqa: E731


def delegates():
    lv = t.find("explorerTree")
    return {it.property("path"): it for it in lv.property("contentItem").childItems()
            if it.property("path")}


def guides(path):
    d = delegates().get(P(path))
    if d is None:
        return []
    return sorted((it for it in d.childItems() if it.objectName() == "indentGuide"),
                  key=lambda g: g.x())


def all_guides():
    return [g for d in delegates().values() for g in d.childItems()
            if g.objectName() == "indentGuide" and d.isVisible()]


def active(path):
    return [g.property("active") for g in guides(path)]


def body(t):
    app.show_sidebar_mode("explorer"); t.pump(0.2)
    t.chk("guide pool exists (top level has none)", len(all_guides()) == 0)
    for rel in ("pkg", "pkg/sub", "pkg/sub/deep", "other", "other/inner"):
        app.toggle_folder(P(rel))
    t.pump(0.3)
    n = len(all_guides())
    t.chk("expanding draws more guides", n >= 8, n)
    g = guides("pkg/sub/deep/c.py")
    t.chk("guides are thin", g and all(x.width() <= 1 for x in g))
    t.chk("guides sit on indent columns", [x.x() for x in g] == [17, 31, 45], [x.x() for x in g])
    row = delegates()[P("pkg/sub/deep/c.py")]
    content_left = 8 + row.property("depth") * 14
    t.chk("guides stay left of the deepest icon", g and max(x.x() for x in g) < content_left)
    t.chk("guides span rows", g and all(abs(x.height() - row.height()) < 0.5 for x in g))

    app.open_file(P("pkg/sub/deep/c.py")); t.pump(0.3)
    t.chk("nested file found", app.tree.find("path", P("pkg/sub/deep/c.py")) >= 0)
    t.chk("selection highlights its folder chain",
          active("pkg/sub/deep/c.py") == [True, True, True]
          and active("pkg/sub/b.py") == [True, True], (active("pkg/sub/deep/c.py"),
                                                      active("pkg/sub/b.py")))
    t.chk("unrelated folders stay neutral",
          active("other/inner/x.py") == [False, False], active("other/inner/x.py"))
    app.open_file(P("pkg/a.py")); t.pump(0.3)
    t.chk("switching tabs moves the highlight",
          active("pkg/a.py") == [True] and active("pkg/sub/deep/c.py") == [True, False, False],
          active("pkg/sub/deep/c.py"))
    app.open_file(P("top.py")); t.pump(0.3)
    t.chk("top-level selection highlights nothing", not any(x.property("active") for x in all_guides()))

    app.toggle_folder(P("other")); t.pump(0.3)
    t.chk("collapsing removes guides", not guides("other/inner/x.py") and len(all_guides()) < n)

    app.open_file(P("pkg/sub/b.py")); t.pump(0.3)
    gb = guides("pkg/sub/b.py")
    on, off = gb[0].property("color").name(), None
    gc = guides("pkg/sub/deep/c.py")
    off = next((x.property("color").name() for x in gc if not x.property("active")), None)
    t.chk("guide colour follows the theme", on == core.C["fg_faint"].lower()
          and off == core.C["border_soft"].lower(), (on, off))
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
    app.set_theme("white"); t.pump(0.2)
    gc = guides("pkg/sub/deep/c.py")
    t.chk("guides survive a theme rebuild", len(gc) == 3
          and gc[2].property("color").name() == V.THEMES["white"]["border_soft"].lower(),
          [x.property("color").name() for x in gc])
    app.set_theme(V.DEFAULT_THEME); t.pump(0.1)

    app.show_sidebar_mode("search"); t.pump(0.2)
    t.chk("guides hidden outside the explorer",
          not any(x.isVisible() and t.find("explorerTree").isVisible() for x in all_guides()))
    app.show_sidebar_mode("explorer"); t.pump(0.2)

    # a click right on a guide line still reaches the row underneath
    row = delegates()[P("pkg/sub/deep")]
    g = guides("pkg/sub/deep")[1]
    pos = row.mapToScene(QPointF(g.x(), row.height() / 2)).toPoint()
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos); t.pump(0.3)
    t.chk("clicking a guide reaches the tree", P("pkg/sub/deep") not in app._expanded)
    QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos); t.pump(0.3)
    t.chk("clicking a guide reaches the tree", P("pkg/sub/deep") in app._expanded,
          "second click re-expands")

    before = [(r["path"], r["guideHi"]) for r in app.tree.rows]
    for _ in range(5):
        app.refresh_explorer(); t.pump(0.05)
    t.chk("repeated refresh is stable", before == [(r["path"], r["guideHi"]) for r in app.tree.rows])


t.run(body)
