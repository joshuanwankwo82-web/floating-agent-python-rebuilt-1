"""Quick Open / Command Palette, workspace search & replace, the editor
find/replace bar and autocomplete for IDEApp (GUI thread)."""
import os
import re
import threading

from PySide6.QtGui import QTextCursor

from .core import PY_BUILTINS, PY_KEYWORDS, KW, SKIP_DIRS, FRIDAY_TRASH_DIR
from .menus import MENUS
from .models import RowsModel

K_ESC, K_TAB, K_RETURN, K_ENTER = 0x01000000, 0x01000001, 0x01000004, 0x01000005
K_UP, K_DOWN, K_SPACE = 0x01000013, 0x01000015, 0x20
MAX_SEARCH_HITS = 2000

SHORTCUTS = [
    ("Ctrl+N", "New Text File"), ("Ctrl+O", "Open File…"), ("Ctrl+S", "Save"),
    ("Ctrl+P", "Quick Open"), ("Ctrl+Shift+P", "Command Palette"),
    ("Ctrl+G", "Go to Line…"), ("Ctrl+F / Ctrl+H", "Find / Replace"),
    ("Ctrl+Shift+F", "Search in Files"), ("Ctrl+B", "Toggle Side Bar"),
    ("Ctrl+`", "Toggle Terminal"), ("F5", "Run File (any language)"),
    ("Ctrl+F5 / Ctrl+Shift+B", "Run / Build Project"), ("Ctrl+.", "Stop"),
    ("F6 / F9", "Debug / Toggle Breakpoint"), ("F10 / F11 / Shift+F11", "Step Over / Into / Out"),
    ("Ctrl+Space", "Trigger Suggestion"),
    ("Ctrl+= / Ctrl+- / Ctrl+0", "Zoom In / Out / Reset (75%)"),
    ("Alt+↑ / Alt+↓", "Move Line"), ("Shift+Alt+↓", "Copy Line Down"),
    ("Tab / Shift+Tab", "Indent / Outdent"),
    ("Ctrl+Shift+T", "Cycle Theme (grey/black/white)"), ("Ctrl+W", "Close Editor"),
]


def fuzzy_score(needle, text):
    """Higher is better; None = no match. Subsequence match favouring
    consecutive runs, word starts and the file name."""
    if not needle:
        return 0
    n, t = needle.lower(), text.lower()
    if n in t:
        return 1000 - t.index(n) - len(t) * 0.1 + (200 if t.startswith(n) else 0)
    score, ti, run, prev = 0, 0, 0, -2
    for ch in n:
        ti = t.find(ch, ti)
        if ti < 0:
            return None
        run = run + 1 if ti == prev + 1 else 0
        score += 5 + run * 4 + (6 if ti == 0 or t[ti - 1] in "/\\_-. " else 0)
        prev = ti
        ti += 1
    return score - len(t) * 0.1


def _compile(query, case=False, regex=False, whole=False):
    pat = query if regex else re.escape(query)
    if whole:
        pat = rf"\b(?:{pat})\b"
    return re.compile(pat, 0 if case else re.IGNORECASE)


class SearchMixin:
    def _init_search(self):
        self.quickModel = RowsModel(["kind", "label", "detail", "payload"], self)
        self.searchModel = RowsModel(["kind", "path", "rel", "line", "col", "text",
                                      "count"], self)
        self.completionModel = RowsModel(["word", "kind"], self)
        self.shortcutsModel = RowsModel(["keys", "label"], self)
        self.shortcutsModel.set_rows([{"keys": k, "label": v} for k, v in SHORTCUTS])
        self._more_models.update({"quickModel": self.quickModel,
                                  "searchModel": self.searchModel,
                                  "completionModel": self.completionModel,
                                  "shortcutsModel": self.shortcutsModel})
        self._quick_items = []
        self._find = {"matches": [], "index": -1}
        self._completion = {"prefix": "", "start": 0}
        self._search_gen = 0
        self._set(quickOpen=False, quickText="", findVisible=False, findReplace=False,
                  findText="", findCount=0, findIndex=0, findCase=False,
                  findRegex=False, findWhole=False, completionVisible=False,
                  completionIndex=0, searchBusy=False, searchSummary="",
                  searchScope="")

    # ------------------------------------------------------------------
    # Quick Open / Command Palette / Go to Line
    # ------------------------------------------------------------------
    def quick_open(self, initial=""):
        # pressing the same shortcut again closes it (Ctrl+P, Ctrl+P);
        # the other one switches mode (Ctrl+P then Ctrl+Shift+P)
        if self._st.get("quickOpen") and self._quick_mode == str(initial):
            self.quick_close()
            return
        self._quick_mode = str(initial)
        if not self.workspace_files:
            self._index_workspace()
        self._set(quickOpen=True, quickText=str(initial))
        self.quick_filter(str(initial))

    _quick_mode = None

    def quick_close(self):
        self._quick_mode = None
        self._set(quickOpen=False)
        self.focus_editor()

    def _commands(self):
        out = []
        for title, items in MENUS:
            for i, item in enumerate(items):
                if item is None:
                    continue
                out.append((f"{title}: {item[0]}", item[1], f"{title}/{i}"))
        out += [("View: Toggle Friday Chat", "", "@toggle_chat"),
                ("Source Control: Clone Repository…", "", "@clone_repository_dialog"),
                ("Source Control: Initialize Repository", "", "@git_init_repository"),
                ("Problems: Rescan Workspace", "", "@rescan_problems"),
                ("File: Reveal Active File in Explorer", "", "@reveal_active"),
                ("File: Copy Path of Active File", "", "@copy_path")]
        return out

    def quick_filter(self, text):
        text = str(text)
        self._set(quickText=text)
        rows = []
        if text.startswith(">"):
            needle = text[1:].strip()
            scored = []
            for label, keys, key in self._commands():
                sc = fuzzy_score(needle, label)
                if sc is not None:
                    scored.append((-sc, label, keys, key))
            scored.sort()
            rows = [{"kind": "cmd", "label": l, "detail": k, "payload": key}
                    for _s, l, k, key in scored[:80]]
        elif text.startswith(":"):
            arg = text[1:].strip()
            total = self._doc.blockCount() if self._doc is not None else 0
            rows = [{"kind": "line", "label": f"Go to line {arg or '…'}",
                     "detail": f"of {total}" if total else "", "payload": arg}]
        else:
            scored = []
            for p in self.workspace_files:
                rel = os.path.relpath(p, self.root_dir)
                base = os.path.basename(p)
                sc = fuzzy_score(text, base)
                if sc is not None:
                    sc += 50
                else:
                    sc = fuzzy_score(text, rel)
                if sc is not None:
                    scored.append((-sc, rel, p))
            scored.sort()
            rows = [{"kind": "file", "label": os.path.basename(p),
                     "detail": os.path.dirname(rel), "payload": p}
                    for _s, rel, p in scored[:60]]
        self.quickModel.set_rows(rows)
        return len(rows)

    def quick_accept(self, index):
        index = int(index)
        rows = self.quickModel.rows
        text = self._st.get("quickText", "")
        self._set(quickOpen=False)
        if text.startswith(":"):
            arg = text[1:].strip().split(":")
            if arg and arg[0].isdigit():
                self.goto_line(int(arg[0]), int(arg[1]) - 1 if len(arg) > 1 and arg[1].isdigit() else 0)
            return
        if not 0 <= index < len(rows):
            return
        row = rows[index]
        if row["kind"] == "file":
            self.open_file(row["payload"])
        elif row["kind"] == "cmd":
            key = row["payload"]
            if key.startswith("@"):
                self.run_later(1, lambda: self.call(key[1:], []))
            else:
                self.run_later(1, lambda: self.invoke_menu(key))

    def reveal_active(self):
        p = self._current_path()
        if p:
            self.show_sidebar_mode("explorer")
            self.reveal_in_tree(p)

    def show_shortcuts(self):
        self._ask("shortcuts")

    # ------------------------------------------------------------------
    # workspace search / replace
    # ------------------------------------------------------------------
    def _on_show_search(self):
        self._set(searchScope=os.path.relpath(self.search_scope, self.root_dir)
                  if self.search_scope and self.search_scope != self.root_dir else "")
        self.editorCommand.emit("focusSearch", [])

    def clear_search_scope(self):
        self.search_scope = None
        self._set(searchScope="")

    def _iter_files(self, base):
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and d != FRIDAY_TRASH_DIR]
            for fn in files:
                yield os.path.join(dirpath, fn)

    def search_workspace(self, query, case=False, regex=False, whole=False):
        """Search view: runs on a thread, results land in searchModel."""
        query = str(query)
        self._search_gen += 1
        gen = self._search_gen
        if not query:
            self.searchModel.clear()
            self._set(searchSummary="", searchBusy=False)
            return
        try:
            rx = _compile(query, case, regex, whole)
        except re.error as ex:
            self.searchModel.clear()
            self._set(searchSummary=f"Invalid pattern: {ex}", searchBusy=False)
            return
        base = self.search_scope or self.root_dir
        root = self.root_dir
        self._set(searchBusy=True)

        def work():
            groups, total = [], 0
            for p in self._iter_files(base):
                if gen != self._search_gen:
                    return
                hits = []
                try:
                    with open(p, encoding="utf-8", errors="strict") as fh:
                        for ln, line in enumerate(fh, 1):
                            m = rx.search(line)
                            if m:
                                hits.append((ln, m.start(), line.rstrip("\n")))
                except (OSError, UnicodeDecodeError, ValueError):
                    continue
                if hits:
                    groups.append((p, hits))
                    total += len(hits)
                    if total >= MAX_SEARCH_HITS:
                        break
            rows = []
            for p, hits in groups:
                rel = os.path.relpath(p, root)
                rows.append({"kind": "file", "path": p, "rel": rel, "line": 0, "col": 0,
                             "text": "", "count": len(hits)})
                for ln, col, text in hits:
                    rows.append({"kind": "hit", "path": p, "rel": rel, "line": ln,
                                 "col": col, "text": text.strip()[:240], "count": 0})
            summary = (f"{total} result{'s' if total != 1 else ''} in {len(groups)} "
                       f"file{'s' if len(groups) != 1 else ''}") if total else "No results found."

            def apply():
                if gen == self._search_gen:
                    self.searchModel.set_rows(rows)
                    self._set(searchSummary=summary, searchBusy=False)
            self._post("call", apply)
        threading.Thread(target=work, daemon=True, name="IDESearch").start()

    def replace_in_workspace(self, query, replacement, case=False, regex=False,
                             whole=False):
        """Replace every match under the search scope. Returns files changed."""
        if not query:
            return 0
        rx = _compile(str(query), case, regex, whole)
        repl = str(replacement) if regex else str(replacement).replace("\\", "\\\\")
        changed = 0
        open_paths = {b.get("path"): b for b in self.buffers if b.get("path")}
        self._stash()
        for p in self._iter_files(self.search_scope or self.root_dir):
            buf = open_paths.get(p)
            try:
                if buf is not None and buf.get("modified"):
                    text = buf.get("content", "")
                else:
                    with open(p, encoding="utf-8", errors="strict") as fh:
                        text = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            new, n = rx.subn(repl, text)
            if not n:
                continue
            try:
                self.fs.write(p, new)
            except Exception:  # noqa: BLE001
                continue
            changed += 1
            if buf is not None:
                buf["modified"] = False
                self._apply_content_now(buf, new)
        self.toast(f"Replaced in {changed} file{'s' if changed != 1 else ''}")
        self.search_workspace(query, case, regex, whole)
        return changed

    # ------------------------------------------------------------------
    # editor find / replace bar
    # ------------------------------------------------------------------
    def show_find(self, replace=False):
        buf = self.current_buffer()
        if not buf or buf["kind"] != "file":
            return
        seed = ""
        if self._ed is not None:
            c = self._cursor()
            if c.hasSelection() and "\u2029" not in c.selectedText():
                seed = c.selectedText()
        self._set(findVisible=True, findReplace=bool(replace))
        if seed:
            self._set(findText=seed)
        self.editorCommand.emit("focusFind", [seed or self._st.get("findText", "")])
        self.find_update(self._st.get("findText", ""))

    def hide_find(self):
        self._set(findVisible=False)
        self._find = {"matches": [], "index": -1}
        if self.highlighter is not None:
            self.highlighter.set_find_matches([])
        self.focus_editor()

    def set_find_option(self, name, value):
        self._set(**{name: bool(value)})
        self.find_update(self._st.get("findText", ""))

    def find_update(self, text, select=True):
        text = str(text)
        self._set(findText=text)
        if self._doc is None:
            return 0
        matches = []
        if text:
            st = self._st
            case = st["findCase"] or (not st["findRegex"] and text != text.lower())  # smart case
            try:
                rx = _compile(text, case, st["findRegex"], st["findWhole"])
                doc_text = self._doc.toPlainText()
                for m in rx.finditer(doc_text):
                    if m.end() > m.start():
                        matches.append((m.start(), m.end()))
                    if len(matches) >= 10000:
                        break
            except re.error:
                matches = []
        pos = int(self._ed.property("selectionStart") or 0) if self._ed is not None else 0
        index = next((i for i, (a, _b) in enumerate(matches) if a >= pos), 0) if matches else -1
        self._find = {"matches": matches, "index": index}
        self._apply_find(select)
        return len(matches)

    def _apply_find(self, select=True):
        matches, index = self._find["matches"], self._find["index"]
        if self.highlighter is not None:
            self.highlighter.set_find_matches(matches, index)
        self._set(findCount=len(matches), findIndex=index + 1 if matches else 0)
        if select and matches and 0 <= index < len(matches):
            a, b = matches[index]
            self._set_cursor(b, a)

    def find_next(self, step=1):
        m = self._find["matches"]
        if not m:
            return
        self._find["index"] = (self._find["index"] + int(step)) % len(m)
        self._apply_find()

    def replace_one(self, replacement):
        m, i = self._find["matches"], self._find["index"]
        if not m or not self._editable() or not 0 <= i < len(m):
            return
        a, b = m[i]
        c = QTextCursor(self._doc)
        c.setPosition(a)
        c.setPosition(b, QTextCursor.KeepAnchor)
        c.insertText(self._expand_replacement(c, a, b, str(replacement)))
        self._set_cursor(c.position())
        self.find_update(self._st["findText"])

    def _expand_replacement(self, _c, a, b, replacement):
        if not self._st["findRegex"]:
            return replacement
        text = self._doc.toPlainText()[a:b]
        try:
            st = self._st
            rx = _compile(st["findText"], st["findCase"], True, st["findWhole"])
            return rx.sub(replacement, text, count=1)
        except re.error:
            return replacement

    def replace_all_in_editor(self, replacement):
        m = self._find["matches"]
        if not m or not self._editable():
            return 0
        c = QTextCursor(self._doc)
        c.beginEditBlock()
        for a, b in reversed(m):
            c.setPosition(a)
            c.setPosition(b, QTextCursor.KeepAnchor)
            c.insertText(self._expand_replacement(c, a, b, str(replacement)))
        c.endEditBlock()
        n = len(m)
        self.find_update(self._st["findText"], select=False)
        self.toast(f"Replaced {n} occurrence{'s' if n != 1 else ''}")
        return n

    # ------------------------------------------------------------------
    # autocomplete
    # ------------------------------------------------------------------
    def completion_hide(self):
        if self._st.get("completionVisible"):
            self._set(completionVisible=False)

    def completion_key(self, key, text, shift=False, ctrl=False):
        key = int(key)
        visible = self._st.get("completionVisible")
        if ctrl and key == K_SPACE:
            self.autocomplete(trigger=True)
            return True
        if visible:
            n = self.completionModel.count
            if key in (K_UP, K_DOWN):
                i = self._st["completionIndex"] + (1 if key == K_DOWN else -1)
                self._set(completionIndex=max(0, min(n - 1, i)))
                return True
            if key in (K_RETURN, K_ENTER, K_TAB):
                self.completion_accept(self._st["completionIndex"])
                return True
            if key == K_ESC:
                self.completion_hide()
                return True
        if key == K_ESC and self._st.get("findVisible"):
            self.hide_find()
            return True
        if text and (text.isalnum() or text in "_.") and not ctrl:
            self.run_later(0, self.autocomplete)
        elif visible and key not in (0x01000020, 0x01000021, 0x01000023):  # modifiers
            self.run_later(0, self.autocomplete)
        return False

    def _completion_words(self, code):
        words = set(re.findall(r"[A-Za-z_]\w{2,}", code))
        lang = self._st.get("langId") or ""
        if lang == "python" or not lang:
            words |= set(PY_KEYWORDS) | set(PY_BUILTINS)
        elif lang in KW:
            words |= set(KW[lang].split())
        return words

    def autocomplete(self, trigger=False):
        if not self._editable() or self._ed is None:
            return
        pos = int(self._ed.property("cursorPosition") or 0)
        block = self._doc.findBlock(pos)
        before = block.text()[:pos - block.position()]
        m = re.search(r"[A-Za-z_]\w*$", before)
        prefix = m.group(0) if m else ""
        after_dot = before.endswith(".")
        if not trigger and not after_dot and len(prefix) < 2:
            self.completion_hide()
            return
        words = self._completion_words(self._doc.toPlainText())
        if after_dot and not prefix:
            matches = sorted(words)[:40]
        else:
            low = prefix.lower()
            matches = sorted((w for w in words if w.lower().startswith(low) and w != prefix),
                             key=lambda w: (not w.startswith(prefix), len(w), w))
        if not matches:
            self.completion_hide()
            return
        kw = set(PY_KEYWORDS)
        self.completionModel.set_rows([{"word": w, "kind": "kw" if w in kw else "word"}
                                       for w in matches[:30]])
        self._completion = {"prefix": prefix, "start": pos - len(prefix)}
        self._set(completionVisible=True, completionIndex=0)

    def completion_accept(self, index):
        rows = self.completionModel.rows
        index = int(index)
        if not 0 <= index < len(rows) or self._ed is None:
            return
        word = rows[index]["word"]
        start = self._completion["start"]
        pos = int(self._ed.property("cursorPosition") or 0)
        c = QTextCursor(self._doc)
        c.setPosition(start)
        c.setPosition(pos, QTextCursor.KeepAnchor)
        c.insertText(word)
        self._set_cursor(c.position())
        self.completion_hide()
        self.focus_editor()
