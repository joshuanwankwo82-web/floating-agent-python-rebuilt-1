"""Name dialogs with real keystrokes (QML IDE).

The New File / New Folder / Rename prompts are QML popups. Every flow
here types into the actual TextField through the window's key-event
path (QTest), exactly like a user -- nothing calls the callback directly.

  * Qt-level  - always: QTest key events into the QQuickWindow.
  * OS-level  - if xdotool is present (X11) the create flow is repeated
                with real X keystrokes.
"""
import os
import shutil
import subprocess
import time

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from _fixtures import make_fs_workspace
from _qt import T

t = T("idedlg", fixture=make_fs_workspace)
app, W = t.app, t.W


def field():
    return t.find("promptField")


def popup_open():
    f = field()
    return f is not None and f.isVisible()


def error_text():
    e = t.find("promptError")
    return e.property("text") if e is not None and e.isVisible() else ""


def type_(text):
    for ch in text:                     # keyClicks() is QWidget-only
        QTest.keyClick(app._win, ch)
    t.pump(0.1)


def key(k, mod=Qt.NoModifier):
    QTest.keyClick(app._win, k, mod); t.pump(0.2)


def body(t):
    app._win.requestActivate(); t.pump(0.3)

    # ---- New File ----
    app.fs_new_file(W); t.pump(0.3)
    t.chk("dialog appears", popup_open())
    t.chk("focus lands on the text entry", field().hasActiveFocus())
    type_("typed.py")
    t.chk("typed characters reach the entry", field().property("text") == "typed.py",
          field().property("text"))
    key(Qt.Key_Return)
    t.chk("Return commits the name", not popup_open())
    t.chk("file created on disk", os.path.isfile(f"{W}/typed.py"))
    t.chk("file opened in a tab", app.current_buffer() is not None
          and app.current_buffer()["name"] == "typed.py")

    # ---- New Folder ----
    app.fs_new_folder(W); t.pump(0.3)
    type_("folderA")
    t.chk("folder dialog takes input", field().property("text") == "folderA")
    key(Qt.Key_Return)
    t.chk("folder created", os.path.isdir(f"{W}/folderA"))

    # ---- Rename: prefilled, stem selected ----
    app.fs_rename(f"{W}/typed.py"); t.pump(0.3)
    t.chk("rename dialog prefills the old name", field().property("text") == "typed.py"
          and field().property("selectedText") == "typed",
          (field().property("text"), field().property("selectedText")))
    type_("renamed")
    t.chk("typing replaces the stem, keeps the extension",
          field().property("text") == "renamed.py", field().property("text"))
    key(Qt.Key_Return)
    t.chk("rename applied on disk", os.path.isfile(f"{W}/renamed.py")
          and not os.path.exists(f"{W}/typed.py"))
    t.chk("open tab followed the rename", app.current_buffer()["name"] == "renamed.py")

    # ---- Escape cancels ----
    app.fs_new_file(W); t.pump(0.3)
    type_("nothing.py")
    key(Qt.Key_Escape)
    t.chk("Escape creates nothing", not popup_open() and not os.path.exists(f"{W}/nothing.py"))

    # ---- invalid / empty names keep the dialog open ----
    app.fs_new_file(W); t.pump(0.3)
    type_("bad:name.py")
    key(Qt.Key_Return)
    t.chk("invalid characters rejected", not os.path.exists(f"{W}/bad:name.py")
          and "can't contain" in error_text(), error_text())
    t.chk("dialog stays open on an invalid name", popup_open())
    key(Qt.Key_A, Qt.ControlModifier)
    key(Qt.Key_Backspace)
    key(Qt.Key_Return)
    t.chk("empty name refused, dialog stays open", popup_open()
          and "required" in error_text(), error_text())
    type_("good.py")
    t.chk("typing clears the error", error_text() == "")
    key(Qt.Key_Return)
    t.chk("a corrected name goes through", os.path.isfile(f"{W}/good.py") and not popup_open())

    # ---- OS-level pass, only where xdotool exists ----
    if not shutil.which("xdotool"):
        print("  skip  OS-level keystroke pass (xdotool not installed; "
              "the Qt-level pass above covers the same flows)", flush=True)
        return
    app.fs_new_file(W); t.pump(0.4)
    subprocess.run(["xdotool", "type", "--delay", "40", "os_typed.py"], check=False)
    t.pump(0.6)
    subprocess.run(["xdotool", "key", "Return"], check=False)
    end = time.time() + 3
    while time.time() < end and not os.path.isfile(f"{W}/os_typed.py"):
        t.pump(0.1)
    t.chk("real OS keystrokes reach the dialog", os.path.isfile(f"{W}/os_typed.py"))


t.run(body)
