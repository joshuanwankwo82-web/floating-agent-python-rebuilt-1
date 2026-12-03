"""Shortcut + dialog fixes (QML IDE): chords, undo/redo without double
firing, replace edge cases and the Quick Open toggle -- all through real
key events on the window."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from _qt import T, V

t = T("ideshort")
app, W = t.app, t.W


def key(k, mod=Qt.NoModifier, wait=0.15):
    QTest.keyClick(app._win, k, mod); t.pump(wait)


def asked_kinds():
    return [k for k, _ in t.asked]


def body(t):
    app._win.requestActivate(); t.pump(0.3)
    t.answers(None, None, None)              # dialogs answered "cancel"
    key(Qt.Key_K, Qt.ControlModifier); key(Qt.Key_O, Qt.ControlModifier)
    t.chk("Ctrl+K Ctrl+O opens folder dialog", asked_kinds()[-1:] == ["openFolder"], asked_kinds())
    key(Qt.Key_O, Qt.ControlModifier)
    t.chk("plain Ctrl+O afterwards untouched", asked_kinds()[-1:] == ["openFile"], asked_kinds())

    # ---- undo / redo inside the editor ----
    app.open_file(f"{W}/notes.txt"); t.pump()
    app.focus_editor(); t.pump(0.2)
    app.set_cursor("start")
    for ch in "abc":
        QTest.keyClick(app._win, ch)
    t.pump(0.3)
    start = t.text()
    t.chk("typing reaches the editor", start.startswith("abc"), repr(start[:10]))
    key(Qt.Key_Z, Qt.ControlModifier, 0.3)
    undone = t.text()
    t.chk("Ctrl+Z undoes", not undone.startswith("abc"), repr(undone[:10]))
    key(Qt.Key_Y, Qt.ControlModifier, 0.3)
    t.chk("Ctrl+Y redoes", t.text() == start, repr(t.text()[:10]))
    key(Qt.Key_Z, Qt.ControlModifier, 0.3)
    key(Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier, 0.3)
    t.chk("Ctrl+Shift+Z redoes too", t.text() == start, repr(t.text()[:10]))
    # double-fire probe: two separate typed chunks; one Ctrl+Z, then one redo
    # must step exactly one chunk each (a doubled shortcut would skip one).
    app.set_cursor("end")
    QTest.keyClick(app._win, "X"); t.pump(0.6)
    QTest.keyClick(app._win, Qt.Key_Return); t.pump(0.6)
    QTest.keyClick(app._win, "Y"); t.pump(0.4)
    two = t.text()
    key(Qt.Key_Z, Qt.ControlModifier, 0.3)
    one = t.text()
    key(Qt.Key_Y, Qt.ControlModifier, 0.3)
    t.chk("exactly one redo each (no double-fire)", one == two[:-1] and t.text() == two,
          (repr(one[-4:]), repr(t.text()[-4:])))
    app.current_buffer()["modified"] = False

    # ---- replace edge cases ----
    with open(f"{W}/rep.txt", "w") as fh:
        fh.write("one two one\n")
    app.open_file(f"{W}/rep.txt"); t.pump()
    app.show_find(True); app.find_update("")
    app.replace_one("Z"); app.replace_all_in_editor("Z"); t.pump()
    t.chk("Replace click with empty query is a safe no-op", t.text() == "one two one\n")
    app.find_update("one")
    app.replace_one("1"); t.pump()
    t.chk("replace_one replaces the first match", t.text() == "1 two one\n", repr(t.text()))
    app.hide_find()
    app.current_buffer()["modified"] = False

    # ---- Quick Open toggle ----
    key(Qt.Key_P, Qt.ControlModifier, 0.3)
    t.chk("Quick Open opens", app._st["quickOpen"] is True)
    key(Qt.Key_P, Qt.ControlModifier, 0.3)
    t.chk("second invocation toggles it shut", app._st["quickOpen"] is False)
    key(Qt.Key_P, Qt.ControlModifier, 0.3)
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
    app.set_theme(V.DEFAULT_THEME); t.pump(0.2)
    qf = t.find("quickField")
    t.chk("palette flag stays in sync with the popup across a theme switch",
          app._st["quickOpen"] is True and qf is not None and qf.isVisible())
    key(Qt.Key_P, Qt.ControlModifier | Qt.ShiftModifier, 0.3)
    t.chk("Ctrl+Shift+P switches the open palette to commands",
          app._st["quickOpen"] and t.find("quickField").property("text") == ">")
    key(Qt.Key_Escape, wait=0.3)
    t.chk("Escape closes it and clears the flag", app._st["quickOpen"] is False)
    key(Qt.Key_P, Qt.ControlModifier, 0.3)
    t.chk("shortcuts survived theme rebuild", app._st["quickOpen"] is True)
    key(Qt.Key_Escape, wait=0.3)


t.run(body)
