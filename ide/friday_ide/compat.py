"""Tk-shaped views over the QML IDE, for older callers and tests.

The Tk IDE exposed ``app.editor.text`` (a tk.Text) and ``app.sidebar``.
These small adapters keep that surface alive on top of the QML editor's
QTextDocument, so code written against the old widgets keeps working:

    app.editor.text.get("1.0", "end-1c")   app.editor.text.index("insert")
    app.editor.text.insert("end", "x")      app.editor.text.tag_ranges("sel")
    app.sidebar.show("git")                 app.sidebar.mode
"""
import re

from PySide6.QtGui import QTextCursor


class _TextShim:
    def __init__(self, app):
        self._app = app

    # -- index helpers -------------------------------------------------
    def _doc(self):
        return self._app._doc

    def _pos(self, index):
        """Tk index ('1.0', 'end', 'end-1c', 'insert', 'sel.first') -> offset."""
        app, doc = self._app, self._doc()
        if doc is None:
            return 0
        last = max(0, doc.characterCount() - 1)
        index = str(index).strip()
        m = re.fullmatch(r"(.+?)\s*([+-])\s*(\d+)\s*c(?:hars?)?", index)
        delta = 0
        if m:
            index, sign, n = m.group(1), m.group(2), int(m.group(3))
            delta = n if sign == "+" else -n
        if index == "end":
            pos = last + 1
        elif index == "insert":
            pos = int(app._ed.property("cursorPosition") or 0) if app._ed else 0
        elif index in ("sel.first", "sel.last"):
            c = app._cursor()
            pos = c.selectionStart() if index == "sel.first" else c.selectionEnd()
        else:
            line, _, col = index.partition(".")
            block = doc.findBlockByNumber(max(0, int(line) - 1))
            if not block.isValid():
                return last
            col = block.length() - 1 if col == "end" else int(col or 0)
            pos = block.position() + min(col, block.length() - 1)
        return max(0, min(pos + delta, last))

    def index(self, index):
        doc = self._doc()
        if doc is None:
            return "1.0"
        pos = self._pos(index)
        block = doc.findBlock(pos)
        return f"{block.blockNumber() + 1}.{pos - block.position()}"

    # -- text ------------------------------------------------------------
    def get(self, start="1.0", end="end-1c"):
        doc = self._doc()
        if doc is None:
            return self._app.editor_text()
        text = doc.toPlainText()
        return text[self._pos(start):self._pos(end)]

    def insert(self, index, text):
        doc = self._doc()
        if doc is None or not text:
            return
        c = QTextCursor(doc)
        c.setPosition(self._pos(index))
        c.insertText(str(text))

    def delete(self, start, end=None):
        doc = self._doc()
        if doc is None:
            return
        a = self._pos(start)
        b = self._pos(end) if end is not None else a + 1
        c = QTextCursor(doc)
        c.setPosition(a)
        c.setPosition(max(a, b), QTextCursor.KeepAnchor)
        c.removeSelectedText()

    def tag_ranges(self, tag):
        if tag != "sel" or self._app._ed is None:
            return ()
        c = self._app._cursor()
        if not c.hasSelection():
            return ()
        return (self.index("sel.first"), self.index("sel.last"))

    def mark_set(self, mark, index):
        if mark == "insert":
            self._app._set_cursor(self._pos(index))

    def see(self, _index):
        self._app.editorCommand.emit("reveal", [])

    def focus_set(self):
        self._app.focusEditorRequested.emit()

    def winfo_ismapped(self):
        return self._app._ed is not None and self._app._st.get("currentKind") == "file"

    def event_generate(self, sequence):
        app = self._app
        {"<<Cut>>": app.editor_cut, "<<Copy>>": app.editor_copy,
         "<<Paste>>": app.editor_paste, "<<Undo>>": app._undo,
         "<<Redo>>": app._redo, "<<SelectAll>>": app._select_all}.get(
            sequence, lambda: None)()


class EditorShim:
    def __init__(self, app):
        self._app = app
        self.text = _TextShim(app)

    def show_find(self, replace=False):
        self._app.show_find(replace=replace)

    def do_find(self):
        return self._app.find_update(self._app._st.get("findText", ""))


class SidebarShim:
    def __init__(self, app):
        self._app = app

    @property
    def mode(self):
        return self._app._st.get("sidebarMode")

    def show(self, view):
        self._app.show_sidebar_mode(view)
