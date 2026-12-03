"""Syntax colouring for the QML editor (GUI thread).

The lexers are the IDE's own (core.get_lexer): one regex over the *whole*
text, so multi-line strings and block
comments colour correctly. The token spans are mapped to text blocks and
QSyntaxHighlighter paints them block by block. Find matches ("findall",
"findcur") are painted as background on top.
"""
import re

from PySide6.QtCore import QTimer
from PySide6.QtGui import (QColor, QFont, QSyntaxHighlighter, QTextCharFormat,
                           QTextLayout)

from . import core

# colour key in core.C for each lexer group (core.GROUP_TAG -> tag -> colour)
_TAG_KEY = {"keyword": "kw", "builtin": "cls", "string": "str", "comment": "com",
            "number": "num", "funcall": "fn", "decorator": "dec", "clsname": "cls",
            "tagname": "kw", "attrname": "fn", "key": "cls"}

SYNC_LIMIT = 120_000      # re-lex synchronously below this many characters


def _u16(text, i):
    """Python index -> UTF-16 index (Qt counts surrogate pairs as two)."""
    return i + sum(1 for ch in text[:i] if ord(ch) > 0xFFFF)


class CodeHighlighter(QSyntaxHighlighter):
    def __init__(self, document, lang=None):
        self._spans = {}            # block number -> [(start, length, tag)]
        self._finds = {}            # block number -> [(start, length, current)]
        self._lang = None
        self._rx = None
        self._formats = {}
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._relex_and_apply)
        # our handler first: the span map is fresh when Qt reformats a block
        document.contentsChange.connect(self._on_change)
        super().__init__(document)
        self.refresh_palette(rehighlight=False)
        self.set_language(lang)

    # -- configuration ---------------------------------------------------
    def set_language(self, lang, repaint=True):
        self._lang = lang
        self._rx = core.get_lexer(lang) if lang else None
        self._relex()
        if repaint:
            self.repaint_all()

    @property
    def language(self):
        return self._lang

    def refresh_palette(self, rehighlight=True):
        self._formats = {}
        for tag, key in _TAG_KEY.items():
            f = QTextCharFormat()
            f.setForeground(QColor(core.C.get(key, core.C["fg"])))
            if tag == "comment":
                f.setFontItalic(True)
            if tag in ("clsname",):
                f.setFontWeight(QFont.DemiBold)
            self._formats[tag] = f
        for name in ("findall", "findcur"):
            f = QTextCharFormat()
            f.setBackground(QColor(core.C.get(name, "#5a5a5a")))
            self._formats[name] = f
        if rehighlight:
            self.repaint_all()

    # -- bulk painting -------------------------------------------------------
    # QSyntaxHighlighter.rehighlight() marks every block dirty one by one and
    # the QML TextEdit re-lays out after each -- O(n^2): ~10 s for an
    # 8000-line file. Writing the formats straight into each block's layout
    # and marking the document dirty ONCE is the same result in ~0.1 s.
    def _ranges(self, block):
        n = block.blockNumber()
        text = block.text()
        wide = any(ord(ch) > 0xFFFF for ch in text)
        out = []
        for start, length, tag in self._spans.get(n, ()):
            r = QTextLayout.FormatRange()
            if wide:
                a, b = _u16(text, start), _u16(text, start + length)
                r.start, r.length = a, b - a
            else:
                r.start, r.length = start, length
            r.format = self._formats[tag]
            out.append(r)
        for start, length, current in self._finds.get(n, ()):
            r = QTextLayout.FormatRange()      # overlapping ranges merge
            r.start, r.length = start, length
            f = QTextCharFormat()
            f.setBackground(self._formats["findcur" if current else "findall"].background())
            r.format = f
            out.append(r)
        return out

    def repaint_blocks(self, numbers=None):
        """Re-apply formats to the given block numbers (None = every block)."""
        doc = self.document()
        if doc is None:
            return
        if numbers is not None:
            numbers = sorted(n for n in set(numbers) if 0 <= n < doc.blockCount())
            if not numbers:
                return
            if len(numbers) <= 12:
                for n in numbers:
                    self.rehighlightBlock(doc.findBlockByNumber(n))
                return
            first = doc.findBlockByNumber(numbers[0])
            blocks = (doc.findBlockByNumber(n) for n in numbers)
        else:
            first = doc.begin()

            def every():
                b = doc.begin()
                while b.isValid():
                    yield b
                    b = b.next()
            blocks = every()
        last = first
        for b in blocks:
            b.layout().setFormats(self._ranges(b))
            last = b
        a = first.position()
        doc.markContentsDirty(a, last.position() + last.length() - a)

    def repaint_all(self):
        self.repaint_blocks(None)

    def set_find_matches(self, matches, current=-1):
        """matches: [(start, end)] document positions; `current` index."""
        doc = self.document()
        old = set(self._finds)
        self._finds = {}
        for i, (a, b) in enumerate(matches):
            block = doc.findBlock(a)
            if not block.isValid():
                continue
            self._finds.setdefault(block.blockNumber(), []).append(
                (a - block.position(), max(1, b - a), i == current))
        self.repaint_blocks(old | set(self._finds))

    # -- lexing ------------------------------------------------------------
    def _on_change(self, _pos, _removed, _added):
        if self._finds:
            self._finds = {}
        if self._rx is None:
            return
        if self.document().characterCount() <= SYNC_LIMIT:
            self._relex()
        else:
            self._timer.start()

    def _relex(self):
        self._spans = {}
        if self._rx is None:
            return
        text = self.document().toPlainText()
        if len(text) > core.MAX_HIGHLIGHT_CHARS:
            return
        starts = [0]
        for m in re.finditer("\n", text):
            starts.append(m.end())
        import bisect
        spans = self._spans
        for m in self._rx.finditer(text):
            group = m.lastgroup
            tag = core.GROUP_TAG.get(group, group)
            if tag not in self._formats:
                continue
            a, b = m.span()
            if a == b:
                continue
            line = bisect.bisect_right(starts, a) - 1
            while a < b and line < len(starts):
                line_start = starts[line]
                line_end = starts[line + 1] - 1 if line + 1 < len(starts) else len(text)
                seg_end = min(b, line_end)
                if seg_end > a:
                    spans.setdefault(line, []).append((a - line_start, seg_end - a, tag))
                line += 1
                a = line_end + 1

    def _relex_and_apply(self):
        old = self._spans
        self._relex()
        self.repaint_blocks([n for n in set(old) | set(self._spans)
                             if old.get(n) != self._spans.get(n)])

    # -- painting ----------------------------------------------------------
    def highlightBlock(self, text):
        n = self.currentBlock().blockNumber()
        wide = any(ord(ch) > 0xFFFF for ch in text)
        for start, length, tag in self._spans.get(n, ()):
            if wide:
                a, b = _u16(text, start), _u16(text, start + length)
                self.setFormat(a, b - a, self._formats[tag])
            else:
                self.setFormat(start, length, self._formats[tag])
        for start, length, current in self._finds.get(n, ()):
            fmt = self._formats["findcur" if current else "findall"]
            for i in range(start, min(start + length, len(text) + 1)):
                merged = QTextCharFormat(self.format(i))
                merged.setBackground(fmt.background())
                self.setFormat(i, 1, merged)
