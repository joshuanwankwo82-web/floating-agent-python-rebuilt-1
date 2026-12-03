"""Filesystem, sandbox and Explorer context menu (QML IDE)."""
import os
import threading

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from _fixtures import make_fs_workspace
from _qt import T

t = T("idefs", fixture=make_fs_workspace)
app, W = t.app, t.W
fs = app.fs


def tree_names():
    return [r["name"] for r in app.tree.rows]


def row_item(path):
    lv = t.find("explorerTree")
    for it in lv.property("contentItem").childItems() if lv else ():
        if it.property("path") == os.path.normpath(path):
            return it
    return None


def menu_labels():
    """Texts of the visible context-menu entries (Menu lives in the overlay)."""
    out = []
    for it in t.items():
        if it.metaObject().className().startswith("IdeMenuItem") and it.isVisible() \
                and it.height() > 0:
            out.append(it.property("text"))
    return out


def body(t):
    app.show_sidebar_mode("explorer"); t.pump()
    names = tree_names()
    t.chk("OPEN EDITORS removed", not any(it.property("title") == "Open Editors"
                                           for it in t.items()))
    t.chk("tree still lists files", "b.txt" in names, names)

    # ---------- create ----------
    fs.create_file("new1.py", "x=1\n"); t.pump()
    t.chk("create_file", os.path.isfile(f"{W}/new1.py"))
    fs.create_folder("pkg/sub"); t.pump()
    t.chk("create_folder nested", os.path.isdir(f"{W}/pkg/sub"))
    fs.create_file("pkg/sub/deep.txt", "d"); t.pump()
    t.chk("create in subfolder", os.path.isfile(f"{W}/pkg/sub/deep.txt"))
    try:
        fs.create_file("new1.py"); t.chk("duplicate name rejected", False)
    except FileExistsError:
        t.chk("duplicate name rejected", True)
    t.chk("explorer shows new entries", t.wait_for(lambda: {"new1.py", "pkg"} <= set(tree_names())))

    # ---------- read / write ----------
    fs.write("new1.py", "y=2\n"); t.chk("write+read", fs.read("new1.py") == "y=2\n")
    t.chk("list", "b.txt" in fs.list("."))
    t.chk("tree listing", any(p.endswith("deep.txt") for p in fs.tree()))

    # ---------- rename with an open buffer ----------
    app.open_file(f"{W}/b.txt"); t.pump()
    fs.rename("b.txt", "renamed.txt"); t.pump(0.3)
    t.chk("rename on disk", os.path.isfile(f"{W}/renamed.txt") and not os.path.exists(f"{W}/b.txt"))
    t.chk("open buffer retargeted",
          any((b.get("path") or "").endswith("renamed.txt") for b in app.buffers))
    t.chk("tab label updated", any(r["name"] == "renamed.txt" for r in app.tabs.rows))

    # ---------- rename a folder containing an open file ----------
    app.open_file(f"{W}/src/a.py"); t.pump()
    fs.rename("src", "source"); t.pump(0.3)
    t.chk("folder rename", os.path.isdir(f"{W}/source"))
    t.chk("nested buffer retargeted",
          any((b.get("path") or "").endswith(os.path.join("source", "a.py")) for b in app.buffers))

    # ---------- copy / duplicate / move ----------
    fs.copy("new1.py", dst_dir="pkg"); t.pump()
    t.chk("copy into folder", os.path.isfile(f"{W}/pkg/new1.py"))
    d = fs.copy("new1.py", dst_dir="."); t.pump()
    t.chk("duplicate auto-renames", os.path.basename(d) == "new1 copy.py", os.path.basename(d))
    fs.move("new1 copy.py", "pkg/sub"); t.pump()
    t.chk("move", os.path.isfile(f"{W}/pkg/sub/new1 copy.py"))

    # ---------- delete ----------
    fs.delete("pkg/sub/new1 copy.py"); t.pump()
    t.chk("delete file", not os.path.exists(f"{W}/pkg/sub/new1 copy.py"))
    app.open_file(f"{W}/pkg/new1.py"); t.pump()
    before = len(app.buffers)
    fs.delete("pkg"); t.pump(0.4)
    t.chk("delete folder recursive", not os.path.exists(f"{W}/pkg"))
    t.chk("buffers of deleted files closed", len(app.buffers) < before,
          f"{before} -> {len(app.buffers)}")

    # ---------- sandbox ----------
    for bad in ("../escape.txt", "/etc/passwd", "../../tmp/x", "src/../../out.txt"):
        try:
            fs.create_file(bad, "x"); t.chk(f"blocked {bad}", False)
        except PermissionError:
            t.chk(f"blocked {bad}", True)
        except Exception as e:  # noqa: BLE001
            t.chk(f"blocked {bad}", False, type(e).__name__)
    try:
        fs.delete("."); t.chk("root delete blocked", False)
    except PermissionError:
        t.chk("root delete blocked", True)

    # ---------- context menu: a real right-click on a row ----------
    t.pump(0.3)
    item = row_item(f"{W}/renamed.txt")
    t.chk("ctx target resolves row", item is not None)
    if item is not None:
        pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(app._win, Qt.RightButton, Qt.NoModifier, pos)
        t.pump(0.4)
        labs = menu_labels()
        t.chk("ctx menu opens", len(labs) >= 10, f"{len(labs)} items")
        need = ["New File…", "New Folder…", "Rename…", "Delete", "Copy Path",
                "Copy Relative Path", "Paste", "Open in Terminal",
                "Reveal in File Manager", "Duplicate"]
        miss = [x for x in need if x not in labs]
        t.chk("menu has required items", not miss, miss or labs[:3])
        QTest.keyClick(app._win, Qt.Key_Escape); t.pump(0.3)
        folder = row_item(f"{W}/source")
        pos = folder.mapToScene(QPointF(folder.width() / 2, folder.height() / 2)).toPoint()
        QTest.mouseClick(app._win, Qt.RightButton, Qt.NoModifier, pos); t.pump(0.4)
        t.chk("ctx menu opens", "Find in Folder…" in menu_labels(),
              "folders also offer Find in Folder")
        QTest.keyClick(app._win, Qt.Key_Escape); t.pump(0.3)

        # ---------- F2 / Delete on the keyboard-selected row ----------
        item = row_item(f"{W}/renamed.txt")
        pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(app._win, Qt.LeftButton, Qt.NoModifier, pos); t.pump(0.3)
        t.answers(None)                       # cancel the rename prompt
        QTest.keyClick(app._win, Qt.Key_F2); t.pump(0.2)
        f2 = [a for a in t.asked if a[0] == "prompt" and a[1].get("title") == "Rename"]
        t.answers(False)                      # decline the delete confirm
        QTest.keyClick(app._win, Qt.Key_Delete); t.pump(0.2)
        dl = [a for a in t.asked if a[0] == "confirm"]
        t.chk("F2/Del bound", bool(f2) and bool(dl) and os.path.exists(f"{W}/renamed.txt"),
              [a[0] for a in t.asked])
    t.chk("context menu closes on Escape", bool(menu_labels() == [] and item is not None))

    # ---------- helpers ----------
    app.copy_path(os.path.join(W, "renamed.txt"), True)
    t.chk("copy relative path", app.clipboard_get() == "renamed.txt", app.clipboard_get())
    app.copy_path(os.path.join(W, "renamed.txt"), False)
    t.chk("copy absolute path",
          os.path.normcase(app.clipboard_get())
          == os.path.normcase(os.path.abspath(os.path.join(W, "renamed.txt"))),
          app.clipboard_get())
    app.open_in_terminal(f"{W}/source"); t.pump()
    t.chk("open in terminal sets cwd", app.term_cwd.endswith("source"), app.term_cwd)
    app.find_in_folder(f"{W}/source"); t.pump()
    t.chk("find in folder sets scope", app.search_scope.endswith("source")
          and app._st["sidebarMode"] == "search", app._st.get("searchScope"))
    app.show_sidebar_mode("explorer"); t.pump()

    # ---------- agent-style background thread ----------
    err = {}

    def bg():
        try:
            fs.create_file("from_thread.py", "# agent wrote this\n")
        except Exception as ex:  # noqa: BLE001
            err["e"] = ex
    th = threading.Thread(target=bg); th.start(); th.join()
    t.chk("agent thread write", os.path.isfile(f"{W}/from_thread.py") and not err, err)
    t.chk("explorer picks up the agent's file",
          t.wait_for(lambda: "from_thread.py" in tree_names()))


t.run(body)
