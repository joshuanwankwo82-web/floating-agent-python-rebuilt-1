"""Buffers, tabs and editing for IDEApp (GUI thread).

The QML window has one code TextEdit (EditorView.qml); switching tabs
swaps its text. Python reaches the live text
through the TextEdit's QTextDocument, so line operations, smart
indentation and Friday's typewriter writes are plain QTextCursor edits
that join the editor's own undo stack.
"""
import os
import sys
import time

from PySide6.QtCore import Q_ARG, QMetaObject, QTimer
from PySide6.QtGui import QTextCursor

from . import core
from .core import _human_size, _looks_binary

INDENT = "    "
PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'", "`": "`"}
CLOSERS = set(")]}\"'`")
MEDIA_AV = core.AUDIO_EXT | core.VIDEO_EXT
VIEWER_3D = core.VIEWER_3D_EXT


class EditorMixin:
    def _init_editor(self):
        self._ed = None             # the QML TextEdit item
        self._doc = None            # its QTextDocument
        self.highlighter = None
        self._loading = False
        self._write_anim = {}       # id(buf) -> {"timer", "flush"}
        self._agent_status = ""

    # ------------------------------------------------------------------
    # QML hooks
    # ------------------------------------------------------------------
    def attach_editor(self, item):
        """EditorView.qml hands over its TextEdit once it exists."""
        from .highlighter import CodeHighlighter
        self._ed = item
        # keep the QQuickTextDocument wrapper alive with the document
        self._qtd = item.property("textDocument")
        self._doc = self._qtd.textDocument()
        self._doc.setUndoRedoEnabled(True)
        self.highlighter = CodeHighlighter(self._doc)
        self._load_current()

    def _ed_call(self, method, *args):
        """Call a TextEdit method (cut/copy/paste/undo/select...)."""
        if self._ed is None:
            return
        QMetaObject.invokeMethod(self._ed, method,
                                 *[Q_ARG(type(a), a) for a in args])

    def _editor_edited(self):
        # textChanged also fires for re-highlighting; only real edits flip
        # the document's modified flag.
        if self._loading or self._doc is None or not self._doc.isModified():
            return
        self.mark_dirty()

    def _cursor_moved(self, *_):
        if getattr(self, "_typing", False):
            return          # Friday's typewriter: one status update at the end
        # Coalesced and deferred: a cursor move often happens *inside* a QML
        # binding update (e.g. readOnly flipping on a tab switch); emitting
        # stateChanged synchronously there is a binding loop.
        timer = getattr(self, "_status_timer", None)
        if timer is None:
            timer = self._status_timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(0)
            timer.timeout.connect(lambda: self._alive and self.update_status())
        timer.start()

    # ------------------------------------------------------------------
    # live text access
    # ------------------------------------------------------------------
    def editor_text(self):
        """The visible editor's text (the current buffer if no editor yet)."""
        if self._doc is not None:
            return self._doc.toPlainText()
        buf = self.current_buffer()
        return buf.get("content", "") if buf else ""

    def _cursor(self):
        c = QTextCursor(self._doc)
        pos = int(self._ed.property("cursorPosition") or 0)
        a = self._ed.property("selectionStart")
        b = self._ed.property("selectionEnd")
        a = pos if a is None else int(a)
        b = pos if b is None else int(b)
        if a != b:
            other = a if pos == b else b
            c.setPosition(other)
            c.setPosition(pos, QTextCursor.KeepAnchor)
        else:
            c.setPosition(pos)
        return c

    def _set_cursor(self, pos, anchor=None):
        if self._ed is None:
            return
        pos = max(0, min(pos, self._doc.characterCount() - 1))
        if anchor is not None and anchor != pos:
            self._ed_call("select", int(anchor), int(pos))
        else:
            self._ed.setProperty("cursorPosition", pos)
        self.editorCommand.emit("reveal", [])

    def _set_editor_text(self, text, keep_view=False):
        if self._ed is None:
            return
        pos = int(self._ed.property("cursorPosition") or 0) if keep_view else 0
        self._loading = True
        try:
            self._ed.setProperty("text", text)
            self._doc.clearUndoRedoStacks()
            self._doc.setModified(False)
        finally:
            self._loading = False
        self._set_cursor(min(pos, len(text)))

    # ------------------------------------------------------------------
    # buffers
    # ------------------------------------------------------------------
    def current_buffer(self):
        if 0 <= self.current < len(self.buffers):
            return self.buffers[self.current]
        return None

    def _current_path(self):
        buf = self.current_buffer()
        return buf.get("path") if buf else None

    def _stash(self):
        buf = self.current_buffer()
        if buf and buf["kind"] == "file" and self._doc is not None \
                and id(buf) not in self._write_anim:
            buf["content"] = self._doc.toPlainText()

    @staticmethod
    def _mtime(path):
        try:
            return os.path.getmtime(path)
        except OSError:
            return None

    def _sync_tabs(self):
        rows = []
        for b in self.buffers:
            color, mono = core.file_icon(b["name"])
            rows.append({"name": b["name"], "path": b.get("path") or "",
                         "modified": bool(b.get("modified")),
                         "kind": b.get("kind", "file"), "tint": color,
                         "mono": mono, "conflict": bool(b.get("conflict"))})
        if [(r["name"], r["path"], r["modified"], r["conflict"]) for r in rows] != \
                [(r["name"], r["path"], r["modified"], r["conflict"]) for r in self.tabs.rows]:
            self.tabs.set_rows(rows)
        self._set(currentIndex=self.current)

    def new_file(self):
        self.untitled_n += 1
        self._add_buffer({"name": f"untitled-{self.untitled_n}", "path": None,
                          "kind": "file", "content": "", "modified": False})

    def open_file(self, path, line=None):
        path = os.path.abspath(path)
        for i, buf in enumerate(self.buffers):
            if buf.get("path") == path:
                self.switch_tab(i)
                if line:
                    self.goto_line(line)
                return
        ext = path.rsplit(".", 1)[-1].lower() if "." in os.path.basename(path) else ""
        media = ("image" if ext in core.IMAGE_EXT else "pdf" if ext == "pdf"
                 else "av" if ext in MEDIA_AV else None)
        if media and not os.path.isfile(path):
            self.message("Open File", f"File not found:\n{path}", "error")
            return
        if media == "pdf" and not self._pdf_renderer_available():
            self.pdf_show_text(path, reason="Qt's PDF renderer (PySide6-Addons) isn't "
                                            "installed, so the pages can't be drawn.")
            return
        if media:
            self._add_buffer({"name": os.path.basename(path), "path": path,
                              "kind": "media", "media": media, "content": "",
                              "modified": False, "mtime": self._mtime(path)})
            return
        if ext in VIEWER_3D:
            if not os.path.isfile(path):
                self.message("Open File", f"File not found:\n{path}", "error")
                return
            self._add_buffer({"name": os.path.basename(path), "path": path,
                              "kind": "3d", "content": "",
                              "modified": False, "mtime": self._mtime(path)})
            return
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as ex:
            self.message("Open File", str(ex), "error")
            return
        readonly = False
        content = raw.decode("utf-8", errors="replace")
        if _looks_binary(raw):
            readonly = True
            content = (f"⚠ Binary file — not shown as text\n\n"
                       f"    {os.path.basename(path)}\n"
                       f"    {_human_size(len(raw))}\n\n"
                       f"Editing it here would corrupt it, so the contents are "
                       f"withheld.")
        self._add_buffer({"name": os.path.basename(path), "path": path,
                          "kind": "file", "content": content, "modified": False,
                          "readonly": readonly, "mtime": self._mtime(path)})
        scan = getattr(self, "scan_file_problems", None)
        if callable(scan):
            scan(path)
        if line:
            self.goto_line(line)

    def _add_buffer(self, buf):
        self._stash()
        self.buffers.append(buf)
        self.current = len(self.buffers) - 1
        self._load_current()

    def switch_tab(self, i):
        i = int(i)
        if i == self.current or not 0 <= i < len(self.buffers):
            return
        self._stash()
        self.current = i
        self._load_current()

    def close_tab(self, i, prompt=True):
        i = int(i)
        if not 0 <= i < len(self.buffers):
            return
        if i == self.current:
            self._stash()
        buf = self.buffers[i]
        if buf.get("modified") and prompt:
            def answer(choice):
                if choice == "save":
                    self.switch_tab(i)
                    if not self.save_file():
                        return
                elif choice != "discard":
                    return
                if i < len(self.buffers) and self.buffers[i] is buf:
                    buf["modified"] = False
                    self.close_tab(i, prompt=False)
            self._ask("unsaved", answer, names=[buf["name"]])
            return
        self._cancel_write_anim(buf)
        del self.buffers[i]
        if not self.buffers:
            self.current = -1
        else:
            if i < self.current or self.current >= len(self.buffers):
                self.current = max(0, self.current - 1)
        self._load_current()

    def close_current_tab(self):
        self.close_tab(self.current)

    def close_others(self, keep):
        keep = int(keep)
        if not 0 <= keep < len(self.buffers):
            return
        self._stash()
        kept = self.buffers[keep]
        self.buffers = [b for b in self.buffers if b is kept or b.get("modified")]
        self.current = self.buffers.index(kept)
        self._load_current()

    def close_all_tabs(self):
        self._stash()
        self.buffers = [b for b in self.buffers if b.get("modified")]
        self.current = len(self.buffers) - 1 if self.buffers else -1
        self._load_current()

    def _load_current(self, force=False):
        buf = self.current_buffer()
        self._sync_tabs()
        guides = getattr(self, "_update_guides", None)
        if callable(guides):
            guides()
        self.completion_hide()
        if not buf:
            self._set(currentKind="", crumb="", statusPos="", statusLang="",
                      statusEnc="", readOnly=False, mediaKind="",
                      mediaPath="", modelPath="", modelUrl="")
            self._set_editor_text("")
            self._refresh_title()
            return
        crumb = self._crumb_text(buf)
        if buf.get("kind") == "media":
            from PySide6.QtCore import QUrl
            self._set(currentKind="media", mediaKind=buf.get("media", ""),
                      mediaPath=buf.get("path") or "", crumb=crumb,
                      mediaUrl=QUrl.fromLocalFile(buf.get("path") or "").toString(),
                      readOnly=True)
            self._refresh_title()
            self.update_status()
            return
        if buf.get("kind") == "3d":
            from PySide6.QtCore import QUrl
            self._set(currentKind="3d", mediaKind="", mediaPath="",
                      mediaUrl="", modelPath=buf.get("path") or "",
                      modelUrl=QUrl.fromLocalFile(
                          buf.get("path") or "").toString(),
                      crumb=crumb, readOnly=True)
            self._refresh_title()
            self.update_status()
            return
        lang = core.lang_for(buf["name"]) if buf.get("name") else None
        self._set(currentKind="file", mediaKind="", mediaPath="",
                  modelPath="", modelUrl="", crumb=crumb,
                  readOnly=bool(buf.get("readonly")), langId=lang or "",
                  lang=self._lang_label(buf["name"], lang))
        if self.highlighter is not None:
            big = len(buf.get("content", "")) > core.MAX_HIGHLIGHT_CHARS
            # no repaint of the OLD text: setting the new text highlights it
            self.highlighter.set_language(None if big else lang, repaint=False)
        self._set_editor_text(buf.get("content", ""))
        if self._st.get("findVisible"):
            self.find_update(self._st.get("findText", ""), select=False)
        self._refresh_title()
        self.update_status()
        self.focus_editor()

    @staticmethod
    def _lang_label(name, lang):
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in core.LANG_NAMES:
            return core.LANG_NAMES[ext]
        if lang:
            return lang.capitalize()
        return ext.upper() if ext else "Plain Text"

    def _crumb_text(self, buf):
        p = buf.get("path")
        if not p:
            return buf.get("name", "")
        try:
            rel = os.path.relpath(p, self.root_dir)
        except ValueError:
            rel = p
        if rel.startswith(".."):
            rel = p
        return "  \u203a  ".join(rel.split(os.sep))

    def open_externally(self, path=None):
        """Open a file with the system's default app (audio/video/...)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        path = path or self._current_path()
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ---- PDF: rendered by Qt PDF, or (always available) its extracted text ----
    @staticmethod
    def _pdf_renderer_available():
        try:
            import importlib
            importlib.import_module("PySide6.QtPdf")
            return True
        except Exception:  # noqa: BLE001
            return False

    def pdf_show_text(self, path=None, reason=""):
        """Open a PDF's extracted text as a read-only tab (pure Python, no
        dependencies) -- the fallback when pages can't be rendered, and the
        PDF toolbar's "Text" button otherwise."""
        path = os.path.abspath(path or self._current_path() or "")
        if not os.path.isfile(path):
            return
        try:
            import media_codecs as mc
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            import media_codecs as mc
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
        except OSError as ex:
            self.message("Open File", str(ex), "error")
            return
        name = os.path.basename(path)
        label = f"{name} (text)"
        for i, b in enumerate(self.buffers):
            if b.get("pdf_text_of") == path:
                self.switch_tab(i)
                return
        header = [name, "=" * len(name), "", mc.pdf_summary(path)[0]]
        if mc.pdf_is_encrypted(raw):
            header.append("This PDF is encrypted; text may be unavailable.")
        if reason:
            header += ["", reason]
        header += ["Extracted text follows.", "-" * 60, ""]
        text, found = mc.pdf_extract_text(raw)
        if not found or not text.strip():
            text = ("(No extractable text - this PDF is probably scanned images. "
                    "Use \u201cOpen with the system viewer\u201d to see the pages.)")
        self._add_buffer({"name": label, "path": None, "pdf_text_of": path,
                          "kind": "file", "content": "\n".join(header) + text,
                          "modified": False, "readonly": True,
                          "mtime": self._mtime(path)})

    def media_fallback_url(self):
        """Qt couldn't decode the image (e.g. a TGA variant its plugin rejects):
        decode it with the IDE's own pure-Python codecs into a temporary PPM
        Qt can always read. Returns a file URL, or "" when that fails too."""
        buf = self.current_buffer()
        path = buf.get("path") if buf else None
        if not path or buf.get("kind") != "media":
            return ""
        try:
            import media_codecs as mc
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            import media_codecs as mc
        ext = path.rsplit(".", 1)[-1].lower()
        decoder = {"tga": mc.decode_tga, "bmp": mc.decode_bmp,
                   "jpg": mc.decode_jpeg, "jpeg": mc.decode_jpeg}.get(ext)
        if decoder is None:
            return ""
        try:
            with open(path, "rb") as fh:
                w, h, rgb = decoder(fh.read())[:3]
            import tempfile
            out = os.path.join(tempfile.mkdtemp(prefix="ide-media-"), "decoded.ppm")
            with open(out, "wb") as fh:
                fh.write(mc.to_ppm(w, h, rgb))
        except Exception:  # noqa: BLE001
            return ""
        from PySide6.QtCore import QUrl
        return QUrl.fromLocalFile(out).toString()

    def set_media_info(self, text):
        """MediaView / Viewer3D report e.g. '1920 x 1080 px' / 'PDF · 9
        pages' / '3D · 4 parts'. Kept on
        the buffer (tab switches restore it) and applied on the next turn of
        the event loop -- QML calls this from inside a binding update."""
        buf = self.current_buffer()
        if buf is not None and buf.get("kind") in ("media", "3d"):
            buf["media_info"] = str(text)
        QTimer.singleShot(0, lambda: self._alive and self.update_status())

    def reload_current(self):
        buf = self.current_buffer()
        if buf and buf.get("path") and buf["kind"] == "file":
            try:
                with open(buf["path"], encoding="utf-8", errors="replace") as fh:
                    buf["content"] = fh.read()
            except OSError:
                return
            buf["modified"] = False
            buf["conflict"] = False
            buf["mtime"] = self._mtime(buf["path"])
            self._load_current(force=True)

    def mark_dirty(self):
        buf = self.current_buffer()
        if buf and buf["kind"] == "file" and not buf.get("modified") \
                and not buf.get("readonly"):
            buf["modified"] = True
            self._sync_tabs()
            self._refresh_title()

    def focus_editor(self):
        self.focusEditorRequested.emit()

    # ------------------------------------------------------------------
    # saving
    # ------------------------------------------------------------------
    def save_file(self):
        buf = self.current_buffer()
        self._flush_agent_write(buf)
        if not buf or buf["kind"] != "file":
            return False
        if buf.get("readonly"):
            self.message("Read Only", f"{buf['name']} can't be saved from here "
                         "(it is shown read-only).")
            return False
        if not buf.get("path"):
            self.save_file_as()
            return False
        content = self.editor_text()
        try:
            with open(buf["path"], "w", encoding="utf-8", newline="") as fh:
                fh.write(content)
        except OSError as ex:
            self.message("Save", str(ex), "error")
            return False
        buf.update(content=content, modified=False, conflict=False,
                   mtime=self._mtime(buf["path"]))
        if self._doc is not None:
            self._doc.setModified(False)
        self._sync_tabs()
        self._refresh_title()
        scan = getattr(self, "scan_file_problems", None)
        if callable(scan):
            scan(buf["path"])
        return True

    def save_file_as(self):
        buf = self.current_buffer()
        if not buf or buf["kind"] != "file":
            return False

        def chosen(path):
            if not path or buf not in self.buffers:
                return
            buf["path"] = os.path.abspath(path)
            buf["name"] = os.path.basename(path)
            self.current = self.buffers.index(buf)
            self.save_file()
            self._load_current()
            self.refresh_explorer()
        self._ask("saveFile", chosen, folder=self.root_dir, name=buf["name"])
        return False

    def save_all_then(self, done):
        """Save EVERY dirty buffer -- untitled ones through a Save As dialog,
        one at a time -- then call done(True). Cancelling any Save As stops
        and calls done(False), leaving that buffer's edits in place.
        Returns done's result when the whole chain finished synchronously
        (nothing needed asking, or a test answered inline), else None."""
        self._stash()
        self.save_all()
        keep = self.current_buffer()
        box = {}

        def finish(ok):
            if keep in self.buffers and self.current_buffer() is not keep:
                self.switch_tab(self.buffers.index(keep))
            box["result"] = done(ok)

        def next_untitled():
            pending = [b for b in self.buffers
                       if b.get("modified") and b["kind"] == "file" and not b.get("path")]
            if not pending:
                finish(True)
                return
            buf = pending[0]
            self.switch_tab(self.buffers.index(buf))

            def chosen(path):
                if not path or buf not in self.buffers:
                    finish(False)
                    return
                buf["path"] = os.path.abspath(path)
                buf["name"] = os.path.basename(path)
                self.current = self.buffers.index(buf)
                if not self.save_file():
                    finish(False)
                    return
                self._load_current()
                self.refresh_explorer()
                next_untitled()
            self._ask("saveFile", chosen, folder=self.root_dir, name=buf["name"])
        next_untitled()
        return box.get("result")

    def save_all(self):
        """Save every dirty buffer that has a path. Returns how many."""
        self._stash()
        saved = 0
        cur = self.current_buffer()
        for buf in self.buffers:
            if not (buf.get("modified") and buf.get("path")) or buf is cur:
                continue
            try:
                with open(buf["path"], "w", encoding="utf-8", newline="") as fh:
                    fh.write(buf.get("content", ""))
                buf.update(modified=False, mtime=self._mtime(buf["path"]))
                saved += 1
            except OSError:
                pass
        if cur is not None and cur.get("modified") and cur.get("path") \
                and self.save_file():
            saved += 1
        self._sync_tabs()
        self._refresh_title()
        return saved

    # ------------------------------------------------------------------
    # navigation + status
    # ------------------------------------------------------------------
    def goto_line(self, n, col=0):
        buf = self.current_buffer()
        if not buf or buf["kind"] != "file" or self._doc is None:
            return
        n = max(1, int(n))
        block = self._doc.findBlockByNumber(min(n, self._doc.blockCount()) - 1)
        self._set_cursor(block.position() + max(0, min(int(col), block.length() - 1)))
        self.focus_editor()
        self.update_status()

    def goto_line_dialog(self):
        quick = getattr(self, "quick_open", None)
        if callable(quick):
            quick(":")
        else:
            self._ask("prompt", lambda v: v and str(v).strip().isdigit()
                      and self.goto_line(int(v)), title="Go to Line",
                      label="Line number")

    def update_status(self):
        buf = self.current_buffer()
        if buf and buf.get("kind") == "media":
            media = buf.get("media")
            ext = buf["name"].rsplit(".", 1)[-1].upper() if "." in buf["name"] else ""
            self._set(statusPos=buf.get("media_info") or "media", statusEnc="binary",
                      statusLang="PDF" if media == "pdf" else (ext or "Media"))
            return
        if buf and buf.get("kind") == "3d":
            ext = buf["name"].rsplit(".", 1)[-1].upper() if "." in buf["name"] else ""
            self._set(statusPos=buf.get("media_info") or "3D", statusEnc="binary",
                      statusLang=ext or "3D")
            return
        self._update_status_text()

    def _update_status_text(self):
        buf = self.current_buffer()
        if not buf or self._ed is None:
            self._set(statusPos="", statusLang="", statusEnc="")
            return
        pos = int(self._ed.property("cursorPosition") or 0)
        block = self._doc.findBlock(pos)
        line, col = block.blockNumber() + 1, pos - block.position() + 1
        a = int(self._ed.property("selectionStart") or 0)
        b = int(self._ed.property("selectionEnd") or 0)
        sel = f" ({abs(b - a)} selected)" if a != b else ""
        self._set(statusPos=f"Ln {line}, Col {col}{sel}", statusEnc="UTF-8",
                  statusLang=self._st.get("lang") or "Plain Text")

    def cursor_line_col(self):
        if self._ed is None:
            return (1, 1)
        pos = int(self._ed.property("cursorPosition") or 0)
        block = self._doc.findBlock(pos)
        return block.blockNumber() + 1, pos - block.position() + 1

    # ------------------------------------------------------------------
    # document API (Friday's tools, scripts and tests)
    #   positions are an int offset, "start", "end", "cursor", or a
    #   (line, col) pair -- both 1-based, like the status bar shows.
    # ------------------------------------------------------------------
    def _offset(self, at):
        doc = self._doc
        if doc is None:
            return 0
        last = max(0, doc.characterCount() - 1)
        if at is None or at == "cursor":
            pos = int(self._ed.property("cursorPosition") or 0) if self._ed is not None else 0
        elif at == "start":
            pos = 0
        elif at == "end":
            pos = last
        elif isinstance(at, (tuple, list)):
            line, col = at
            block = doc.findBlockByNumber(max(0, int(line) - 1))
            if not block.isValid():
                return last
            pos = block.position() + min(max(0, int(col) - 1), block.length() - 1)
        else:
            pos = int(at)
        return max(0, min(pos, last))

    def get_text(self, start="start", end="end"):
        """Text of the open editor between two positions (all by default)."""
        text = self.editor_text()
        if self._doc is None:
            return text
        return text[self._offset(start):self._offset(end)]

    def insert_text(self, text, at="cursor"):
        """Insert into the open editor (an undoable edit, like typing)."""
        if self._doc is None or not text:
            return
        c = QTextCursor(self._doc)
        c.setPosition(self._offset(at))
        c.insertText(str(text))

    def delete_text(self, start="start", end="end"):
        if self._doc is None:
            return
        a, b = self._offset(start), self._offset(end)
        c = QTextCursor(self._doc)
        c.setPosition(min(a, b))
        c.setPosition(max(a, b), QTextCursor.KeepAnchor)
        c.removeSelectedText()

    def set_cursor(self, at):
        self._set_cursor(self._offset(at))

    def has_selection(self):
        return self._ed is not None and self._cursor().hasSelection()

    @property
    def sidebar_mode(self):
        return self._st.get("sidebarMode")

    # ------------------------------------------------------------------
    # edit helpers (menus, shortcuts and Friday's tools)
    # ------------------------------------------------------------------
    def _editable(self):
        buf = self.current_buffer()
        return (self._ed is not None and buf is not None
                and buf["kind"] == "file" and not buf.get("readonly"))

    def _undo(self):
        if self._ed is not None:
            self._ed_call("undo")

    def _redo(self):
        if self._ed is not None:
            self._ed_call("redo")

    def _select_all(self):
        if self._ed is not None:
            self._ed_call("selectAll")

    def editor_cut(self):
        if self._editable():
            self._ed_call("cut")

    def editor_copy(self):
        if self._ed is not None:
            self._ed_call("copy")

    def editor_paste(self):
        if self._editable():
            self._ed_call("paste")

    def _line_span(self, c):
        """Cursor covering the whole lines of c's selection (incl. newline)."""
        doc = self._doc
        a, b = sorted((c.anchor(), c.position()))
        first = doc.findBlock(a)
        last = doc.findBlock(b)
        if b > a and b == last.position() and last.blockNumber() > first.blockNumber():
            last = last.previous()
        span = QTextCursor(doc)
        span.setPosition(first.position())
        span.setPosition(last.position() + last.length() - 1, QTextCursor.KeepAnchor)
        return span, first, last

    def _duplicate_line(self):
        if not self._editable():
            return
        c = self._cursor()
        span, _first, _last = self._line_span(c)
        text = span.selectedText().replace("\u2029", "\n")
        end = span.selectionEnd()
        offset = c.position() - span.selectionStart()
        ins = QTextCursor(self._doc)
        ins.setPosition(end)
        ins.insertText("\n" + text)
        self._set_cursor(end + 1 + offset)

    def _move_line(self, d):
        if not self._editable():
            return
        d = -1 if int(d) < 0 else 1
        c = self._cursor()
        span, first, last = self._line_span(c)
        if (d < 0 and first.blockNumber() == 0) or \
                (d > 0 and last.blockNumber() >= self._doc.blockCount() - 1):
            return
        text = span.selectedText().replace("\u2029", "\n")
        offset = c.position() - span.selectionStart()
        edit = QTextCursor(self._doc)
        edit.beginEditBlock()
        if d < 0:
            prev = first.previous()
            prev_text = prev.text()
            edit.setPosition(prev.position())
            edit.setPosition(span.selectionEnd(), QTextCursor.KeepAnchor)
            edit.insertText(text + "\n" + prev_text)
            new_start = prev.position()
        else:
            nxt = last.next()
            next_text = nxt.text()
            edit.setPosition(span.selectionStart())
            edit.setPosition(nxt.position() + nxt.length() - 1, QTextCursor.KeepAnchor)
            edit.insertText(next_text + "\n" + text)
            new_start = span.selectionStart() + len(next_text) + 1
        edit.endEditBlock()
        self._set_cursor(new_start + offset)

    def indent_selection(self, outdent=False):
        if not self._editable():
            return
        c = self._cursor()
        _span, first, last = self._line_span(c)
        edit = QTextCursor(self._doc)
        edit.beginEditBlock()
        block = first
        while block.isValid() and block.blockNumber() <= last.blockNumber():
            edit.setPosition(block.position())
            if outdent:
                lead = len(block.text()) - len(block.text().lstrip(" "))
                n = min(len(INDENT), lead) or (1 if block.text().startswith("\t") else 0)
                if n:
                    edit.setPosition(block.position() + n, QTextCursor.KeepAnchor)
                    edit.removeSelectedText()
            else:
                edit.insertText(INDENT)
            block = block.next()
        edit.endEditBlock()

    def handle_key(self, key, text, shift=False, ctrl=False):
        """Smart editing from EditorView's Keys.onPressed. True = handled."""
        if not self._editable() or ctrl:
            return False
        c = self._cursor()
        has_sel = c.hasSelection()
        pos = c.position()
        block = self._doc.findBlock(pos)
        line = block.text()
        col = pos - block.position()
        before, after = line[:col], line[col:]
        if key == "return":
            indent = before[:len(before) - len(before.lstrip())]
            stripped = before.rstrip()
            extra = INDENT if stripped.endswith((":", "{", "[", "(")) else ""
            if has_sel:
                c.removeSelectedText()
            if extra and after[:1] in (")", "]", "}") and stripped[-1:] in "{[(":
                c.insertText("\n" + indent + extra + "\n" + indent)
                self._set_cursor(c.position() - len(indent) - 1)
            else:
                c.insertText("\n" + indent + extra)
                self._set_cursor(c.position())
            return True
        if key == "tab":
            if has_sel or shift:
                self.indent_selection(outdent=shift)
            else:
                c.insertText(INDENT)
                self._set_cursor(c.position())
            return True
        if key == "backspace" and not has_sel and col > 0:
            if before[-1:] in PAIRS and PAIRS[before[-1]] == after[:1]:
                c.setPosition(pos - 1)
                c.setPosition(pos + 1, QTextCursor.KeepAnchor)
                c.removeSelectedText()
                return True
            if before and not before.strip(" ") and len(before) % len(INDENT) == 0:
                c.setPosition(pos - len(INDENT), QTextCursor.KeepAnchor)
                c.removeSelectedText()
                return True
            return False
        if text and len(text) == 1:
            ch = text
            if ch in CLOSERS and not has_sel and after[:1] == ch:
                self._set_cursor(pos + 1)           # skip over
                return True
            if ch in PAIRS:
                if has_sel:
                    a, b = c.selectionStart(), c.selectionEnd()
                    inner = c.selectedText()
                    c.insertText(ch + inner + PAIRS[ch])
                    self._set_cursor(b + 2, a + 1)
                    return True
                quote = ch in "\"'`"
                if quote and (before[-1:].isalnum() or before[-1:] == ch):
                    return False
                if after[:1] and after[:1].isalnum():
                    return False
                c.insertText(ch + PAIRS[ch])
                self._set_cursor(pos + 1)
                return True
        return False

    # ------------------------------------------------------------------
    # Friday's writes: typewriter + explorer highlight
    # ------------------------------------------------------------------
    def _cancel_write_anim(self, buf):
        job = self._write_anim.pop(id(buf), None)
        if job:
            job["timer"].stop()
        self._typing = bool(self._write_anim)

    def _flush_agent_write(self, buf=None):
        buf = buf if buf is not None else self.current_buffer()
        if buf is None:
            return
        job = self._write_anim.get(id(buf))
        if job:
            job["flush"]()
            return
        p = buf.get("path")
        if p:
            pending = self._pending_agent_writes.pop(
                os.path.normpath(os.path.abspath(p)), None)
            if pending is not None:
                self._apply_content_now(buf, pending)

    def _apply_content_now(self, buf, content):
        buf.update(content=content, modified=False, conflict=False)
        if buf.get("path"):
            buf["mtime"] = self._mtime(buf["path"])
        if self.current_buffer() is buf:
            self._set_editor_text(content, keep_view=True)
        self._sync_tabs()
        self._refresh_title()

    def _run_typewriter(self, buf, content, on_done=None):
        self._cancel_write_anim(buf)
        if self.current_buffer() is not buf or self._doc is None:
            self._apply_content_now(buf, content)
            if on_done:
                on_done()
            return
        self._set_editor_text("")
        buf["content"] = ""
        # Time-budgeted: each tick types whatever is due for a fixed total
        # duration, so a big file or a slow machine gets bigger chunks --
        # never a longer animation (every insert re-lays out the editor).
        duration = min(1.4, 0.35 + len(content) / 8000.0)
        state = {"pos": 0, "done": False, "t0": time.monotonic()}
        timer = QTimer(self)
        timer.setInterval(16)

        def finish():
            if state["done"]:
                return
            state["done"] = True
            timer.stop()
            self._write_anim.pop(id(buf), None)
            self._typing = bool(self._write_anim)
            self._apply_content_now(buf, content)
            if buf.get("path"):
                self._pending_agent_writes.pop(
                    os.path.normpath(os.path.abspath(buf["path"])), None)
            self._update_status_text()
            if on_done:
                on_done()

        def step():
            if buf not in self.buffers or self.current_buffer() is not buf:
                finish()
                return
            frac = min(1.0, (time.monotonic() - state["t0"]) / duration)
            a = state["pos"]
            b = len(content) if frac >= 1.0 else max(a + 1, int(len(content) * frac))
            b = min(b, len(content))
            if b > a:
                cur = QTextCursor(self._doc)
                cur.movePosition(QTextCursor.End)
                self._loading = True
                try:
                    cur.insertText(content[a:b])
                finally:
                    self._loading = False
                self._ed.setProperty("cursorPosition", cur.position())
                self.editorCommand.emit("reveal", [])
                state["pos"] = b
            if b >= len(content):
                finish()

        timer.timeout.connect(step)
        self._write_anim[id(buf)] = {"timer": timer, "flush": finish}
        self._typing = True
        timer.start()

    def animate_agent_write(self, path, content, on_done=None):
        path = os.path.abspath(path)
        idx = next((i for i, b in enumerate(self.buffers)
                    if b.get("path") == path), None)
        if idx is None:
            self._stash()
            self.buffers.append({"name": os.path.basename(path), "path": path,
                                 "kind": "file", "content": "",
                                 "modified": False, "mtime": self._mtime(path)})
            idx = len(self.buffers) - 1
        else:
            self._stash()
        self.current = idx
        self._load_current()
        buf = self.buffers[idx]
        self._run_typewriter(buf, content, on_done=on_done)

    def set_agent_status(self, text, kind=""):
        self._agent_status = text
        self._set(agentStatus=text, agentKind=kind)

    def clear_agent_status(self):
        self.set_agent_status("", "")

    def animate_agent_write_file(self, path, content):
        name = os.path.basename(path)
        self.set_agent_status(f"Writing {name}…", "write")
        self._index_workspace()
        self.refresh_explorer()
        self.reveal_in_tree(path, agent=True)

        def done():
            self.run_later(300, lambda: self.tree_agent_mark(path, False))
            self.clear_agent_status()
        self.animate_agent_write(path, content, on_done=done)

    def animate_agent_create(self, path, content="", is_folder=False):
        name = os.path.basename(path)
        self.set_agent_status(f"Creating {'folder ' if is_folder else ''}{name}…",
                              "create")
        self._index_workspace()
        self.refresh_explorer()
        self.reveal_in_tree(path, agent=True)

        def settle():
            self.run_later(500, lambda: (self.tree_agent_mark(path, False),
                                     self.clear_agent_status()))
        if is_folder or not content:
            settle()
            return
        self.animate_agent_write(path, content, on_done=settle)

    # ------------------------------------------------------------------
    # filesystem follow-ups (WorkspaceFS calls these)
    # ------------------------------------------------------------------
    def _forget_paths(self, path):
        path = os.path.abspath(path)
        for i in range(len(self.buffers) - 1, -1, -1):
            bp = self.buffers[i].get("path")
            if not bp:
                continue
            bp = os.path.abspath(bp)
            if bp == path or bp.startswith(path + os.sep):
                self.buffers[i]["modified"] = False
                self.close_tab(i, prompt=False)

    def _repath(self, old, new):
        old, new = os.path.abspath(old), os.path.abspath(new)
        changed = False
        for buf in self.buffers:
            bp = buf.get("path")
            if not bp:
                continue
            bp = os.path.abspath(bp)
            if bp == old:
                buf["path"], buf["name"] = new, os.path.basename(new)
                changed = True
            elif bp.startswith(old + os.sep):
                buf["path"] = os.path.join(new, os.path.relpath(bp, old))
                buf["name"] = os.path.basename(buf["path"])
                changed = True
        if changed:
            self._sync_tabs()
            cur = self.current_buffer()
            if cur:
                self._set(crumb=self._crumb_text(cur))
            self._refresh_title()

    # ------------------------------------------------------------------
    # external change detection
    # ------------------------------------------------------------------
    def _start_watcher(self, interval=1500):
        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(interval)
        self._watch_timer.timeout.connect(self._watch_tick)
        self._watch_timer.start()

    def _watch_tick(self):
        try:
            self._check_external_changes()
        except Exception:  # noqa: BLE001
            pass

    def _check_external_changes(self):
        reloaded = []
        for i, buf in enumerate(self.buffers):
            p = buf.get("path")
            if not p or buf["kind"] != "file" or buf.get("readonly") \
                    or id(buf) in self._write_anim:
                continue
            m = self._mtime(p)
            if m is None or buf.get("mtime") is None:
                buf["mtime"] = m
                continue
            if m == buf["mtime"]:
                continue
            buf["mtime"] = m
            if buf.get("modified"):
                buf["conflict"] = True       # never clobber unsaved edits
                self._sync_tabs()
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            buf["content"] = text
            reloaded.append(i)
            if i == self.current:
                self._set_editor_text(text, keep_view=True)
        if reloaded:
            self.refresh_explorer()
        return reloaded
