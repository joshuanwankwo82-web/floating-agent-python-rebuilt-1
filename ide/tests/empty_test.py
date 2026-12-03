"""Empty state, create, rename (QML IDE)."""
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _fixtures import make_fs_workspace
from _qt import T, V

t = T("ideempty", fixture=make_fs_workspace)
app, W = t.app, t.W


def empty_visible():
    it = t.find("emptyState")
    return it is not None and it.isVisible()


def tab_labels():
    out = []
    for it in t.items():
        if it.metaObject().className().startswith("IdeMenuItem") and it.isVisible() \
                and it.height() > 0:
            out.append(it.property("text"))
    return out


def tab_item(name):
    bar = t.find("editorTabs")
    stack = [bar] if bar else []
    while stack:
        it = stack.pop()
        if it.property("name") == name and it.property("path") is not None:
            return it
        stack.extend(it.childItems())
    return None


def body(t):
    t.chk("no buffer at startup", len(app.buffers) == 0)
    t.chk("no untitled tab", app.tabs.rowCount() == 0)
    t.chk("empty surface shown", empty_visible() and app._st["currentKind"] == "")
    t.chk("current index is -1", app.current == -1)
    t.chk("current_buffer() is None", app.current_buffer() is None)
    t.chk("title has no filename", app.title().endswith("— IDE") and "b.txt" not in app.title(),
          app.title())

    app.open_file(f"{W}/b.txt"); t.pump()
    t.chk("opening a file hides empty state", not empty_visible() and app._st["currentKind"] == "file")
    t.chk("one buffer open", len(app.buffers) == 1)
    app.close_current_tab(); t.pump()
    t.chk("closing last tab -> empty", empty_visible() and app.current == -1)
    t.chk("no untitled resurrected", len(app.buffers) == 0)

    app._win.requestActivate(); t.pump(0.2)
    QTest.keyClick(app._win, Qt.Key_N, Qt.ControlModifier); t.pump(0.3)
    t.chk("Ctrl+N creates a scratch buffer", len(app.buffers) == 1
          and app.current_buffer()["path"] is None)
    app.insert_text(at="start", text="scratch!"); t.pump(0.2)
    t.chk("scratch buffer is editable", t.text() == "scratch!" and app.current_buffer()["modified"])
    app.current_buffer()["modified"] = False
    app.close_current_tab(); t.pump()

    p = app.fs.create_file("made.py", "print('made')\n")
    t.chk("fs.create_file writes", os.path.isfile(p))
    t.answers("fresh.py")
    app.fs_new_file(W); t.pump()
    t.chk("new file opens", app.current_buffer() is not None
          and app.current_buffer()["name"] == "fresh.py")
    t.chk("content correct", os.path.isfile(f"{W}/fresh.py") and t.text() == "")

    t.answers("renamed.py")
    app.fs_rename(f"{W}/fresh.py"); t.pump(0.2)
    t.chk("rename on disk", os.path.isfile(f"{W}/renamed.py") and not os.path.exists(f"{W}/fresh.py"))
    t.chk("open tab follows rename", app.current_buffer()["name"] == "renamed.py")
    t.chk("rename_current exists", callable(getattr(app, "rename_current", None)))
    t.answers("renamed2.py")
    app.rename_current(); t.pump(0.2)
    t.chk("rename_current renames the active tab's file", os.path.isfile(f"{W}/renamed2.py")
          and app.current_buffer()["name"] == "renamed2.py")

    t.answers("hdr.txt")
    app.fs_new_file(); t.pump()
    t.chk("header target dir defaults to root", os.path.isfile(f"{W}/hdr.txt"))
    app.toggle_folder(f"{W}/src"); t.pump()
    t.chk("collapse_all callable", callable(getattr(app, "collapse_all", None)))
    app.collapse_all(); t.pump()
    t.chk("collapse_all runs", not any(r["expanded"] for r in app.tree.rows))

    # tab context menu (real right-click on the tab)
    t.pump(0.3)
    tab = tab_item(app.current_buffer()["name"])
    t.chk("tab found", tab is not None)
    if tab is not None:
        pos = tab.mapToScene(QPointF(tab.width() / 2, tab.height() / 2)).toPoint()
        QTest.mouseClick(app._win, Qt.RightButton, Qt.NoModifier, pos); t.pump(0.4)
        labs = tab_labels()
        t.chk("tab menu opens", "Close" in labs and "Close All" in labs, labs[:4])
        t.chk("tab menu has Rename", "Rename…" in labs)
        QTest.keyClick(app._win, Qt.Key_Escape); t.pump(0.2)

    app.close_all_tabs(); t.pump()
    t.chk("close_all -> empty", len(app.buffers) == 0 and empty_visible())
    app.rename_current(); t.pump()
    t.chk("rename_current safe with no buffer", app._alive)
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
    app.set_theme(V.DEFAULT_THEME); t.pump(0.2)
    t.chk("empty state after theme switch", empty_visible())
    app.open_file(f"{W}/made.py"); t.pump()
    t.chk("still opens files after theme switch", t.text().startswith("print('made')"))


t.run(body)
