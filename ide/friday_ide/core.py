"""Friday IDE core: everything that isn't UI.

Themes (the live palette `C`), language lexers used by the syntax
highlighter, file-type data for Explorer icons, the sandboxed workspace
filesystem (WorkspaceFS -- Friday's own file API), build/run task detection
and dev-server URL sniffing. Shared by the QML IDE (ide/friday_ide/app.py), Friday's
agent tools and the Tk app panels. No GUI toolkit import.
"""
import json
import os
import re
import shutil
import sys
import time


THEMES = {
    # ---------------- 1. GREY (default) ----------------
    "grey": {
        "text_fg":       "#d8d8de",
        "caret":         "#6ea8fe",
        "sel_inactive":  "#2b3344",
        "term_cwd":      "#7fcbbd",
        "term_err":      "#f14c4c",
        "term_info":     "#6fa8dc",
        "editor":        "#232326",
        "sidebar":       "#1c1c1f",
        "activity":      "#141416",
        "menubar":       "#19191c",
        "menubar_hover": "#2a2a2f",
        "panel":         "#1a1a1e",
        "chat":          "#1e1e23",
        "terminal":      "#18181b",
        "statusbar":     "#17171a",
        "status_fg":     "#a8a8b2",
        "success":       "#49b870",
        "warn":          "#d7a23c",
        "danger":        "#f14c4c",
        "fg":            "#e6e6ea",
        "fg_dim":        "#9d9da7",
        "fg_faint":      "#6b6b75",
        "fg_bright":     "#ffffff",
        "border":        "#2f2f35",
        "border_soft":   "#26262a",
        "border_hi":     "#3c3c44",
        "tabbar":        "#1c1c1f",
        "tab_active":    "#232326",
        "tab_inactive":  "#1c1c1f",
        "tab_in_fg":     "#8d8d97",
        "hover":         "#2a2a2f",
        "list_sel":      "#2f2f37",
        "input":         "#232327",
        "accent":        "#6ea8fe",
        "accent_btn":    "#2f2f37",
        "accent_hover":  "#3a3a44",
        "link":          "#8ab4f8",
        "scroll":        "#35353d",
        "scroll_hover":  "#484852",
        "cur_line":      "#28282c",
        "sel":           "#2f4a6d",
        "gutter":        "#5c5c66",
        "gutter_cur":    "#d8d8de",
        "kw":     "#7cb7f0",
        "str":    "#d8a07a",
        "com":    "#7fa87f",
        "num":    "#bcd4a8",
        "fn":     "#e3e3a8",
        "cls":    "#7fcbbd",
        "dec":    "#dcc58c",
        "findall": "#5a5a5a",
        "findcur": "#7a7a7a",
    },
    # ---------------- 2. BLACK (high contrast dark) ----------------
    "black": {
        "text_fg":       "#dcdce2",
        "caret":         "#7aa2f7",
        "sel_inactive":  "#1a1f2b",
        "term_cwd":      "#6fd0bd",
        "term_err":      "#ff5f5f",
        "term_info":     "#6fa8dc",
        "editor":        "#000000",
        "sidebar":       "#07070a",
        "activity":      "#000000",
        "menubar":       "#030305",
        "menubar_hover": "#141418",
        "panel":         "#09090c",
        "chat":          "#0c0c10",
        "terminal":      "#000000",
        "statusbar":     "#030305",
        "status_fg":     "#9a9aa4",
        "success":       "#49d88a",
        "warn":          "#e0b35a",
        "danger":        "#ff5f5f",
        "fg":            "#e8e8ec",
        "fg_dim":        "#9a9aa4",
        "fg_faint":      "#63636c",
        "fg_bright":     "#ffffff",
        "border":        "#222228",
        "border_soft":   "#151519",
        "border_hi":     "#33333c",
        "tabbar":        "#000000",
        "tab_active":    "#0d0d10",
        "tab_inactive":  "#000000",
        "tab_in_fg":     "#84848e",
        "hover":         "#141418",
        "list_sel":      "#1c1c23",
        "input":         "#0d0d10",
        "accent":        "#7aa2f7",
        "accent_btn":    "#1c1c23",
        "accent_hover":  "#26262f",
        "link":          "#7aa2f7",
        "scroll":        "#26262e",
        "scroll_hover":  "#3a3a45",
        "cur_line":      "#0e0e11",
        "sel":           "#1f3050",
        "gutter":        "#55555f",
        "gutter_cur":    "#e8e8ec",
        "kw":     "#6fb0ee",
        "str":    "#e0956b",
        "com":    "#6f9e6f",
        "num":    "#b5d49a",
        "fn":     "#ece9a0",
        "cls":    "#6fd0bd",
        "dec":    "#e0c37f",
        "findall": "#3a3a1f",
        "findcur": "#6b5a1f",
    },
    # ---------------- 3. WHITE (light) ----------------
    "white": {
        "text_fg":       "#1f2328",
        "caret":         "#2563eb",
        "sel_inactive":  "#e4e9f0",
        "term_cwd":      "#0f6f5c",
        "term_err":      "#b31a1a",
        "term_info":     "#0066b8",
        "editor":        "#ffffff",
        "sidebar":       "#f7f8fa",
        "activity":      "#eef0f4",
        "menubar":       "#f2f4f7",
        "menubar_hover": "#e9ecf1",
        "panel":         "#f1f3f6",
        "chat":          "#f5f6f9",
        "terminal":      "#ffffff",
        "statusbar":     "#eef0f4",
        "status_fg":     "#5a626d",
        "success":       "#0f6f3c",
        "warn":          "#8a5a0c",
        "danger":        "#b31a1a",
        "fg":            "#1f2328",
        "fg_dim":        "#5a626d",
        "fg_faint":      "#8b939e",
        "fg_bright":     "#0b0d0f",
        "border":        "#e3e5ea",
        "border_soft":   "#edeff3",
        "border_hi":     "#ced3da",
        "tabbar":        "#f0f2f5",
        "tab_active":    "#ffffff",
        "tab_inactive":  "#f0f2f5",
        "tab_in_fg":     "#5a626d",
        "hover":         "#e9ecf1",
        "list_sel":      "#e2e9f5",
        "input":         "#ffffff",
        "accent":        "#2563eb",
        "accent_btn":    "#e6eaf1",
        "accent_hover":  "#d8dee9",
        "link":          "#1d4ed8",
        "scroll":        "#d4d8de",
        "scroll_hover":  "#b8bec8",
        "cur_line":      "#f4f6f9",
        "sel":           "#cfe0fb",
        "gutter":        "#a7aeb9",
        "gutter_cur":    "#1f2328",
        "kw":     "#0000ff",
        "str":    "#a31515",
        "com":    "#008000",
        "num":    "#098658",
        "fn":     "#795e26",
        "cls":    "#267f99",
        "dec":    "#8a6d1c",
        "findall": "#ffe08a",
        "findcur": "#ffb700",
    },
}

# The "Quiet" grey: Friday's default IDE look (same values the Chat and
# Settings panels use). Black/white keep their original palettes.
THEMES['grey'].update({
    'text_fg': '#D8D7DA', 'caret': '#C7C3BC', 'sel_inactive': '#34343B',
    'term_cwd': '#B2B7AA', 'term_err': '#D39B9E', 'term_info': '#B2B1B8',
    'editor': '#151517', 'sidebar': '#1B1B1E', 'activity': '#151517',
    'menubar': '#151517', 'menubar_hover': '#303035', 'panel': '#1B1B1E',
    'chat': '#151517', 'terminal': '#18181B', 'statusbar': '#151517',
    'status_fg': '#A6A5AE', 'success': '#A9BDA6', 'warn': '#C4B598',
    'danger': '#D39B9E', 'fg': '#E7E6E3', 'fg_dim': '#B2B1B8',
    'fg_faint': '#909098', 'fg_bright': '#F0EFEC', 'border': '#35353B',
    'border_soft': '#29292E', 'border_hi': '#29292E', 'tabbar': '#151517',
    'tab_active': '#28282D', 'tab_inactive': '#151517',
    'tab_in_fg': '#A1A0A9', 'hover': '#303035', 'list_sel': '#2A2A2F',
    'input': '#1E1E21', 'accent': '#C7C3BC', 'accent_btn': '#29292E',
    'accent_hover': '#37373D', 'link': '#C6C6D0', 'scroll': '#35353B',
    'scroll_hover': '#53535B', 'cur_line': '#1D1D21', 'sel': '#3A3A43',
    'gutter': '#787780', 'gutter_cur': '#C7C3BC', 'kw': '#ABB9CB',
    'str': '#C9B59C', 'com': '#8F9A8D', 'num': '#B6BBA8',
    'fn': '#CDC6AE', 'cls': '#A5B8B2', 'dec': '#BEB2C5',
    'findall': '#404048', 'findcur': '#66616A',
})
# Window backdrop behind the rounded shell (the Chat panel's `outside`).
THEMES['grey']['outside'] = '#101012'
THEMES['black']['outside'] = '#000000'
THEMES['white']['outside'] = '#e9ecf1'
for _palette in THEMES.values():
    for _k, _v in _palette.items():
        _palette[_k] = _v.lower()

DEFAULT_THEME = "grey"

# Live palette. Widgets read from this dict, so a theme switch mutates it
# in place and then rebuilds the widget tree.
C = dict(THEMES[DEFAULT_THEME])

# The theme Friday is using right now (Friday's circle -> Theme sets it for
# every panel at once; see friday_theme.py). New IDE windows start in it.
def _saved_theme():
    try:
        import friday_theme
        name = friday_theme.current()
        return name if name in THEMES else DEFAULT_THEME
    except Exception:  # noqa: BLE001 -- run standalone without the repo root
        return DEFAULT_THEME


_ACTIVE_THEME = _saved_theme()
C.update(THEMES[_ACTIVE_THEME])


def active_theme():
    return _ACTIVE_THEME


def apply_palette(name):
    """Make `name` the live palette for everything that reads C (the IDE
    and the Tk app panels). Updates C in place -- every theme has the same
    keys, so readers on other threads never see a half-empty dict."""
    global _ACTIVE_THEME
    name = str(name).strip().lower()
    if name not in THEMES:
        raise ValueError(f"unknown theme {name!r}; expected one of {list(THEMES)}")
    _ACTIVE_THEME = name
    C.update(THEMES[name])
    try:
        TAG_COLOR.clear()
        TAG_COLOR.update(_tag_colors())
        _refresh_guide_color()
    except NameError:      # called before those are defined (import time)
        pass
    return name

LANG_NAMES = {
    "py": "Python", "js": "JavaScript", "ts": "TypeScript", "html": "HTML",
    "css": "CSS", "json": "JSON", "md": "Markdown", "sh": "Shell Script",
    "c": "C", "cpp": "C++", "java": "Java", "go": "Go", "rs": "Rust",
    "rb": "Ruby", "php": "PHP", "sql": "SQL", "yml": "YAML", "yaml": "YAML",
    "xml": "XML", "toml": "TOML", "txt": "Plain Text", "csv": "CSV",
}

# ------------------------------------------------------------------ #
#  Language definitions                                               #
# ------------------------------------------------------------------ #
KW = {
 "python": "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return self cls try while with yield match case",
 "javascript": "abstract arguments await async break case catch class const continue debugger default delete do else enum export extends false finally for from function get if implements import in instanceof interface let new null of package private protected public return set static super switch this throw true try typeof var void while with yield",
 "typescript": "abstract any as asserts async await bigint boolean break case catch class const constructor continue declare default delete do else enum export extends false finally for from function get if implements import in infer instanceof interface is keyof let module namespace never new null number object of package private protected public readonly return satisfies set static string super switch symbol this throw true try type typeof undefined unique unknown var void while yield",
 "java": "abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int interface long native new package private protected public record return short static strictfp super switch synchronized this throw throws transient try var void volatile while true false null",
 "c": "auto break case char const continue default do double else enum extern float for goto if inline int long register restrict return short signed sizeof static struct switch typedef union unsigned void volatile while NULL true false",
 "cpp": "alignas alignof and asm auto bool break case catch char class co_await co_return co_yield concept const consteval constexpr const_cast continue decltype default delete do double dynamic_cast else enum explicit export extern false float for friend goto if inline int long mutable namespace new noexcept nullptr operator or private protected public register reinterpret_cast requires return short signed sizeof static static_assert static_cast struct switch template this thread_local throw true try typedef typeid typename union unsigned using virtual void volatile while",
 "go": "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var nil true false iota",
 "rust": "as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while",
 "ruby": "BEGIN END alias and begin break case class def defined? do else elsif end ensure false for if in module next nil not or redo rescue retry return self super then true undef unless until when while yield require require_relative attr_accessor attr_reader puts",
 "php": "abstract and array as break callable case catch class clone const continue declare default do echo else elseif empty enddeclare endfor endforeach endif endswitch endwhile enum extends final finally fn for foreach function global goto if implements include include_once instanceof insteadof interface isset list match namespace new or print private protected public readonly require require_once return static switch throw trait try unset use var while xor yield true false null",
 "shell": "if then else elif fi case esac for while until do done in function select time coproc return break continue local export readonly declare typeset unset shift eval exec exit trap source alias echo cd set",
 "sql": "SELECT FROM WHERE INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE ALTER DROP INDEX VIEW JOIN INNER LEFT RIGHT FULL OUTER ON GROUP BY ORDER HAVING LIMIT OFFSET UNION ALL DISTINCT AS AND OR NOT NULL IS IN BETWEEN LIKE EXISTS CASE WHEN THEN ELSE END PRIMARY KEY FOREIGN REFERENCES DEFAULT CONSTRAINT UNIQUE CHECK CASCADE WITH RETURNING",
 "yaml": "true false null yes no on off",
 "json": "true false null",
 "toml": "true false",
 "lua": "and break do else elseif end false for function goto if in local nil not or repeat return then true until while",
 "kotlin": "as break class continue do else false for fun if in interface is null object package return super this throw true try typealias val var when while by get set import data sealed suspend override private public internal",
 "swift": "associatedtype class deinit enum extension fileprivate func import init inout internal let open operator private protocol public rethrows static struct subscript typealias var break case continue default defer do else fallthrough for guard if in repeat return switch where while as catch false is nil super self throw throws true try",
 "csharp": "abstract as base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using var virtual void volatile while async await record",
}
BUILTINS = {
 "python": "print len range type isinstance issubclass str int float bool list dict set tuple frozenset bytes bytearray open enumerate zip map filter sorted reversed sum min max abs round super getattr setattr hasattr callable iter next input vars dir repr format chr ord hex id object Exception ValueError TypeError KeyError IndexError RuntimeError AttributeError OSError FileNotFoundError StopIteration",
 "javascript": "console window document Object Array String Number Boolean Math JSON Promise Map Set WeakMap Symbol Date RegExp Error TypeError fetch setTimeout setInterval require module exports process Buffer __dirname __filename globalThis localStorage alert",
 "typescript": "console window document Object Array String Number Boolean Math JSON Promise Map Set Symbol Date RegExp Error fetch setTimeout setInterval require module exports process Record Partial Pick Omit Readonly Array Promise",
 "go": "append cap close complex copy delete imag len make new panic print println real recover string int int8 int16 int32 int64 uint uintptr float32 float64 byte rune bool error fmt",
 "rust": "Vec String Option Result Some None Ok Err Box Rc Arc HashMap HashSet println print format vec panic assert write writeln Default Clone Copy Debug",
 "java": "System String Integer Double Boolean Long Object List Map Set ArrayList HashMap HashSet Exception RuntimeException Math Arrays Collections Optional Stream",
 "shell": "echo printf read test cat ls cd pwd grep sed awk find xargs curl wget git npm node python pip make docker chmod mkdir rm cp mv touch kill ps sudo apt tar",
}

SPECS = {
 "python":     dict(exts=("py","pyw","pyi"), line="#", triple=True, decorator=True),
 "javascript": dict(exts=("js","mjs","cjs","jsx"), line="//", block=("/*","*/"), template=True, regex_lit=True),
 "typescript": dict(exts=("ts","tsx","mts","cts"), line="//", block=("/*","*/"), template=True, regex_lit=True),
 "java":       dict(exts=("java",), line="//", block=("/*","*/"), annot=True),
 "c":          dict(exts=("c","h"), line="//", block=("/*","*/"), preproc=True),
 "cpp":        dict(exts=("cpp","cc","cxx","hpp","hh","hxx","ino"), line="//", block=("/*","*/"), preproc=True),
 "csharp":     dict(exts=("cs",), line="//", block=("/*","*/"), annot=True),
 "go":         dict(exts=("go",), line="//", block=("/*","*/"), template=True),
 "rust":       dict(exts=("rs",), line="//", block=("/*","*/"), annot=True),
 "ruby":       dict(exts=("rb","rake","gemspec"), line="#", symbol=True),
 "php":        dict(exts=("php","phtml"), line="//", block=("/*","*/"), variable=True),
 "shell":      dict(exts=("sh","bash","zsh","ksh","bashrc","zshrc"), line="#", variable=True),
 "sql":        dict(exts=("sql",), line="--", block=("/*","*/"), ci_keywords=True),
 "lua":        dict(exts=("lua",), line="--"),
 "kotlin":     dict(exts=("kt","kts"), line="//", block=("/*","*/"), annot=True),
 "swift":      dict(exts=("swift",), line="//", block=("/*","*/"), annot=True),
 "json":       dict(exts=("json","jsonc","webmanifest"), block=("/*","*/"), keys=True),
 "yaml":       dict(exts=("yml","yaml"), line="#", keys=True),
 "toml":       dict(exts=("toml","ini","cfg","conf","properties"), line="#", keys=True, section=True),
 "html":       dict(exts=("html","htm","xhtml","vue","svelte"), markup=True),
 "xml":        dict(exts=("xml","svg","xsl","plist","storyboard"), markup=True),
 "css":        dict(exts=("css","scss","sass","less"), block=("/*","*/"), css=True),
 "markdown":   dict(exts=("md","markdown","mdx"), md=True),
 "dockerfile": dict(exts=("dockerfile",), line="#", dockerfile=True),
 "make":       dict(exts=("mk","makefile"), line="#", make=True),
}

GROUP_TAG = {
    "cblock": "comment", "cline": "comment", "string": "string",
    "number": "number", "keyword": "keyword", "builtin": "builtin",
    "funcall": "funcall", "decorator": "decorator", "clsname": "clsname",
    "tagname": "tagname", "attrname": "attrname", "key": "key",
    "heading": "keyword", "mdcode": "string", "mdlink": "funcall",
    "preproc": "decorator", "variable": "builtin", "symbol": "number",
}

LANG_BY_EXT = {}
for _n, _s in SPECS.items():
    for _e in _s["exts"]:
        LANG_BY_EXT[_e] = _n
FILENAME_LANG = {"makefile": "make", "dockerfile": "dockerfile",
                 "gemfile": "ruby", "rakefile": "ruby", "vagrantfile": "ruby",
                 "cmakelists.txt": "make", ".gitignore": "shell",
                 ".env": "shell", ".bashrc": "shell", ".zshrc": "shell"}

_CACHE = {}

def _words(s):
    return "|".join(sorted((re.escape(w) for w in s.split()), key=len, reverse=True))

def get_lexer(lang):
    if lang in _CACHE:
        return _CACHE[lang]
    sp = SPECS.get(lang)
    if not sp:
        _CACHE[lang] = None
        return None
    p = []
    # ---- comments first ----
    if sp.get("md"):
        p.append(r"(?P<cblock>^\s*>.*$)")
    if sp.get("markup"):
        p.append(r"(?P<cblock><!--(?:.|\n)*?-->)")
    if sp.get("block"):
        o, c = sp["block"]
        p.append(r"(?P<cblock>%s(?:.|\n)*?%s)" % (re.escape(o), re.escape(c)))
    if sp.get("line"):
        p.append(r"(?P<cline>%s[^\n]*)" % re.escape(sp["line"]))
    # ---- markdown specials ----
    if sp.get("md"):
        p.append(r"(?P<heading>^\#{1,6}[^\n]*)")
        p.append(r"(?P<mdcode>```(?:.|\n)*?```|`[^`\n]+`)")
        p.append(r"(?P<mdlink>\[[^\]\n]*\]\([^)\n]*\))")
        p.append(r"(?P<keyword>\*\*[^*\n]+\*\*|__[^_\n]+__)")
    # ---- keys before strings: a quoted key must not be eaten as a string ----
    if sp.get("keys"):
        p.append(r'(?P<key>(?<=^)[ \t]*[\"\']?[\w.\-/]+[\"\']?(?=[ \t]*:)|(?<=[{,\n])[ \t]*\"[^\"\n]+\"(?=[ \t]*:))')
    if sp.get("section"):
        p.append(r"(?P<tagname>^\s*\[[^\]\n]+\])")
    if sp.get("make"):
        p.append(r"(?P<key>^[A-Za-z_][\w.-]*(?=\s*:))")
    # ---- strings ----
    st = []
    if sp.get("triple"):
        st += [r'"""(?:\\.|[^\\])*?"""', r"'''(?:\\.|[^\\])*?'''"]
    if sp.get("template"):
        st += [r"`(?:\\.|[^`\\])*`"]
    st += [r'"(?:\\.|[^"\\\n])*"', r"'(?:\\.|[^'\\\n])*'"]
    p.append(r"(?P<string>%s)" % "|".join(st))
    # ---- markup ----
    if sp.get("markup"):
        p.append(r"(?P<tagname></?[A-Za-z][\w:.-]*)")
        p.append(r"(?P<attrname>[A-Za-z_:@#\[\(][\w:.\-\)\]]*)(?=\s*=)")
    if sp.get("css"):
        p.append(r"(?P<attrname>[-A-Za-z]+)(?=\s*:)")
        p.append(r"(?P<tagname>[.#][A-Za-z_][\w-]*|@[a-z-]+|:{1,2}[a-z-]+)")
        p.append(r"(?P<number>-?\d*\.?\d+(?:px|em|rem|%|vh|vw|s|ms|pt|fr|deg)?|\#[0-9a-fA-F]{3,8})")
    if sp.get("preproc"):
        p.append(r"(?P<preproc>^[ \t]*\#[a-z_]+)")
    if sp.get("annot") or sp.get("decorator"):
        p.append(r"(?P<decorator>@[\w.]+)")
    if sp.get("variable"):
        p.append(r"(?P<variable>\$\{?[A-Za-z_]\w*\}?)")
    if sp.get("symbol"):
        p.append(r"(?P<symbol>:[A-Za-z_]\w*)")
    if sp.get("dockerfile"):
        p.append(r"(?P<keyword>^\s*(?:FROM|RUN|CMD|LABEL|EXPOSE|ENV|ADD|COPY|ENTRYPOINT|VOLUME|USER|WORKDIR|ARG|ONBUILD|STOPSIGNAL|HEALTHCHECK|SHELL|AS)\b)")
    # ---- numbers ----
    if not sp.get("css"):
        p.append(r"(?P<number>\b0[xXbBoO][0-9a-fA-F_]+\b|\b\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?\b)")
    # ---- keywords / builtins ----
    kw = KW.get(lang)
    if kw:
        if sp.get("ci_keywords"):      # scoped flag: (?i) must not be mid-pattern
            p.append(r"(?P<keyword>\b(?i:%s)\b)" % _words(kw))
        else:
            p.append(r"(?P<keyword>\b(?:%s)\b)" % _words(kw))
    bi = BUILTINS.get(lang)
    if bi:
        p.append(r"(?P<builtin>\b(?:%s)\b)" % _words(bi))
    # ---- declarations & calls ----
    p.append(r"(?P<clsname>(?<=\bclass\s)[A-Za-z_]\w*|(?<=\bstruct\s)[A-Za-z_]\w*|(?<=\binterface\s)[A-Za-z_]\w*)")
    if not sp.get("md") and not sp.get("markup"):
        p.append(r"(?P<funcall>\b[A-Za-z_]\w*(?=\s*\())")
    rx = re.compile("|".join(p), re.M)
    _CACHE[lang] = rx
    return rx

def lang_for(filename):
    base = filename.lower()
    if base in FILENAME_LANG:
        return FILENAME_LANG[base]
    if "." in base:
        return LANG_BY_EXT.get(base.rsplit(".", 1)[-1])
    return None


GUIDE_COLOR = "#3a3a42"          # recomputed on every theme change


def _tag_colors():
    """Editor tag -> colour, rebuilt whenever the theme changes."""
    return {"keyword": C["kw"], "builtin": C["cls"], "string": C["str"],
            "comment": C["com"], "number": C["num"], "funcall": C["fn"],
            "decorator": C["dec"], "clsname": C["cls"],
            # markup / config token kinds
            "tagname": C["kw"], "attrname": C["fn"], "key": C["cls"]}


TAG_COLOR = _tag_colors()


def _refresh_guide_color():
    """Subtle guide colour derived from the active theme."""
    global GUIDE_COLOR
    try:
        GUIDE_COLOR = mix(C["fg_faint"], C["sidebar"], 0.62)
    except NameError:          # called before the motion helpers exist
        GUIDE_COLOR = C.get("border_hi", "#3a3a42")


# Python word lists reused by the autocomplete engine
PY_KEYWORDS = KW["python"].split()
PY_BUILTINS = BUILTINS["python"].split()


def _human_size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n / 1:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


# bytes that legitimately appear in text files
_TEXT_BYTES = bytes({7, 8, 9, 10, 12, 13, 27}
                    | set(range(0x20, 0x7F)) | set(range(0x80, 0x100)))


def _looks_binary(raw, sniff=8192):
    """True if the data should not be shown in a text editor.

    A NUL anywhere in the sample is decisive; otherwise fall back on the
    proportion of control bytes, which catches formats such as JPEG that
    can begin without a NUL.
    """
    if not raw:
        return False
    chunk = raw[:sniff]
    if b"\x00" in chunk:
        return True
    if chunk.startswith((b"\x89PNG", b"GIF8", b"\xff\xd8\xff", b"%PDF",
                         b"PK\x03\x04", b"\x7fELF", b"MZ", b"RIFF",
                         b"\x1f\x8b", b"BM", b"OggS", b"fLaC")):
        return True
    try:
        chunk.decode("utf-8")
    except UnicodeDecodeError:
        nontext = sum(1 for b in chunk if b not in _TEXT_BYTES)
        return nontext / len(chunk) > 0.10
    return False


# ------------------------------------------------------------------ #
#  File-type icons (drawn at runtime; no image assets needed)         #
# ------------------------------------------------------------------ #
# ------------------------------------------------------------------ #
#  3x5 pixel font                                                     #
# ------------------------------------------------------------------ #

# ------------------------------------------------------------------ #
#  Per-extension colour + monogram (Explorer icons)                   #
# ------------------------------------------------------------------ #
# (colour, monogram)
SPEC = {
    # web
    "js": ("#f1e05a", "JS"), "mjs": ("#f1e05a", "JS"),
    "cjs": ("#f1e05a", "JS"), "jsx": ("#61dafb", "JSX"),
    "ts": ("#3178c6", "TS"), "tsx": ("#3178c6", "TSX"),
    "mts": ("#3178c6", "TS"), "cts": ("#3178c6", "TS"),
    "html": ("#e34c26", "HTM"), "htm": ("#e34c26", "HTM"),
    "xhtml": ("#e34c26", "HTM"),
    "css": ("#563d7c", "CSS"), "scss": ("#c6538c", "SCS"),
    "sass": ("#c6538c", "SAS"), "less": ("#1d365d", "LES"),
    "vue": ("#41b883", "VUE"), "svelte": ("#ff3e00", "SVT"),
    "astro": ("#ff5d01", "AST"),
    # python & friends
    "py": ("#3572A5", "PY"), "pyi": ("#3572A5", "PY"),
    "pyw": ("#3572A5", "PY"), "ipynb": ("#f37726", "IPY"),
    # systems
    "c": ("#649ad2", "C"), "h": ("#649ad2", "H"),
    "cpp": ("#f34b7d", "CPP"), "cc": ("#f34b7d", "CPP"),
    "cxx": ("#f34b7d", "CPP"), "hpp": ("#f34b7d", "HPP"),
    "rs": ("#dea584", "RS"), "go": ("#00add8", "GO"),
    "swift": ("#f05138", "SFT"), "zig": ("#f7a41d", "ZIG"),
    # jvm / .net
    "java": ("#b07219", "JAV"), "kt": ("#a97bff", "KT"),
    "kts": ("#a97bff", "KT"), "cs": ("#68217a", "CS"),
    "scala": ("#c22d40", "SCL"), "groovy": ("#4298b8", "GRV"),
    # scripting
    "rb": ("#cc342d", "RB"), "php": ("#4f5d95", "PHP"),
    "lua": ("#000080", "LUA"), "pl": ("#0298c3", "PL"),
    "r": ("#198ce7", "R"), "dart": ("#00b4ab", "DRT"),
    "sh": ("#89e051", "SH"), "bash": ("#89e051", "SH"),
    "zsh": ("#89e051", "SH"), "fish": ("#89e051", "SH"),
    "ps1": ("#012456", "PS"), "bat": ("#c1f12e", "BAT"),
    "cmd": ("#c1f12e", "CMD"),
    # data / config
    "json": ("#cbcb41", "JSN"), "jsonc": ("#cbcb41", "JSN"),
    "yml": ("#cb171e", "YML"), "yaml": ("#cb171e", "YML"),
    "toml": ("#9c4221", "TML"), "ini": ("#6b8e23", "INI"),
    "cfg": ("#6b8e23", "CFG"), "conf": ("#6b8e23", "CNF"),
    "env": ("#edd812", "ENV"), "properties": ("#6b8e23", "PRP"),
    "xml": ("#e37933", "XML"), "csv": ("#237346", "CSV"),
    "tsv": ("#237346", "TSV"), "sql": ("#e38c00", "SQL"),
    "db": ("#e38c00", "DB"), "sqlite": ("#e38c00", "DB"),
    "graphql": ("#e10098", "GQL"), "proto": ("#4285f4", "PRT"),
    # docs
    "md": ("#519aba", "MD"), "markdown": ("#519aba", "MD"),
    "mdx": ("#519aba", "MDX"), "rst": ("#519aba", "RST"),
    "txt": ("#9aa0a6", "TXT"), "log": ("#8d8d8d", "LOG"),
    "tex": ("#3d6117", "TEX"),
    # build / tooling
    "dockerfile": ("#2496ed", "DK"), "mk": ("#6d8086", "MK"),
    "makefile": ("#6d8086", "MK"), "cmake": ("#064f8c", "CMK"),
    "gradle": ("#02303a", "GRD"), "lock": ("#6b6b6b", "LCK"),
    "gitignore": ("#f14e32", "GIT"), "gitattributes": ("#f14e32", "GIT"),
    "editorconfig": ("#6b6b6b", "EC"),
}

# categories that get a bespoke glyph instead of a monogram
IMAGE_EXT = {"png", "jpg", "jpeg", "jpe", "jfif", "gif", "bmp", "dib",
             "tga", "webp", "tif", "tiff", "ico", "avif", "heic", "heif",
             "ppm", "pgm", "pbm", "pnm", "jp2", "psd", "xcf", "svg", "svgz"}
ARCHIVE_EXT = {"zip", "tar", "gz", "tgz", "bz2", "xz", "7z", "rar", "jar",
               "war", "whl", "deb", "rpm", "dmg", "iso"}
AUDIO_EXT = {"mp3", "wav", "ogg", "flac", "aac", "m4a", "opus", "aiff", "mid"}
VIDEO_EXT = {"mp4", "mkv", "mov", "avi", "webm", "wmv", "flv", "m4v"}
FONT_EXT = {"ttf", "otf", "woff", "woff2", "eot"}
BINARY_EXT = {"exe", "dll", "so", "dylib", "bin", "o", "a", "class", "pyc",
              "wasm"}
# 3D models the IDE opens in its 3D viewer pane (Viewer3D.qml): glTF/GLB
# via Qt's glTF scene importer, FBX + OBJ via Qt's assimp scene importer.
VIEWER_3D_EXT = {"glb", "gltf", "fbx", "obj"}

CAT_COLOR = {
    "image": "#26a69a", "archive": "#c9a227", "audio": "#8e6bd6",
    "video": "#d16ba5", "font": "#7e8ba3", "binary": "#7a7a7a",
    "pdf": "#e5252a", "folder": "#aaa8a4", "3d": "#3d8bfd",
    "default": "#9aa0a6",
}

# filenames without a useful extension
BY_NAME = {
    "dockerfile": "dockerfile", "makefile": "makefile",
    "cmakelists.txt": "cmake", "gemfile": "rb", "rakefile": "rb",
    "vagrantfile": "rb", "procfile": "txt", "license": "txt",
    "licence": "txt", "readme": "md", "changelog": "md",
    ".gitignore": "gitignore", ".gitattributes": "gitattributes",
    ".env": "env", ".editorconfig": "editorconfig",
    ".bashrc": "sh", ".zshrc": "sh", ".profile": "sh",
    "package.json": "json", "tsconfig.json": "json",
}


def category(ext):
    if ext == "pdf":
        return "pdf"
    if ext in IMAGE_EXT:
        return "image"
    if ext in ARCHIVE_EXT:
        return "archive"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in VIDEO_EXT:
        return "video"
    if ext in FONT_EXT:
        return "font"
    if ext in VIEWER_3D_EXT:
        return "3d"
    if ext in BINARY_EXT:
        return "binary"
    return "code" if ext in SPEC else "default"


def key_for(filename):
    """Extension (or pseudo-extension) used to pick an icon."""
    low = filename.lower()
    if low in BY_NAME:
        return BY_NAME[low]
    stem = low.rsplit(".", 1)
    if low.startswith(".") and len(stem) == 1:
        return "cfg"
    if len(stem) == 2:
        ext = stem[1]
        if stem[0] in ("readme", "changelog", "license") and ext in ("md", "txt"):
            return ext
        return ext
    return ""


_CAT_MONO = {"image": "IMG", "archive": "ZIP", "audio": "AUD", "video": "VID",
             "font": "FNT", "binary": "BIN", "pdf": "PDF", "3d": "3D",
             "default": ""}


def file_icon(filename, is_dir=False):
    """(colour, monogram) for an Explorer row / editor tab."""
    if is_dir:
        return CAT_COLOR["folder"], ""
    key = key_for(filename)
    if key in SPEC:
        return SPEC[key]
    cat = category(key)
    return CAT_COLOR.get(cat, CAT_COLOR["default"]), _CAT_MONO.get(cat, "")


class WorkspaceFS:
    """File operations confined to the open workspace folder.

    Every path is resolved and checked against the workspace root, so a
    caller - including an AI agent - cannot touch anything outside it.
    Disk work happens on the calling thread. Agent-facing mutation tools
    marshal calls onto the Qt GUI thread before invoking these methods;
    UI follow-ups go through app.run_later(0, fn), which is thread-safe.
    """

    def __init__(self, app):
        self.app = app

    # ---- internals ----
    @property
    def root(self):
        return os.path.abspath(self.app.root_dir)

    def resolve(self, path):
        # Self-nesting guard: the single most common agent structure bug --
        # the workspace root IS "contact-form", and the model then writes
        # "contact-form/index.html" *inside it*, manufacturing a second
        # nested contact-form/ and eventually two diverging index.html
        # copies. If a relative path's first segment merely repeats the
        # root's own name, collapse it (the join below makes that plain
        # root/index.html -- one canonical file, one truth).
        if path and not os.path.isabs(path):
            parts = [seg for seg in path.replace("\\", "/").split("/")
                     if seg not in ("", ".")]
            if len(parts) > 1 and parts[0] == os.path.basename(self.root):
                path = os.path.join(*parts[1:])
        p = path if os.path.isabs(path) else os.path.join(self.root, path)
        p = os.path.abspath(p)
        root = self.root
        if p != root and not p.startswith(root + os.sep):
            raise PermissionError(
                f"path escapes the workspace: {path}")
        return p

    def _sync(self):
        """Refresh tree + quick-open index on the main thread."""
        def do():
            try:
                self.app.refresh_explorer()
                self.app._index_workspace()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.app.run_later(0, do)
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _unique(path):
        if not os.path.exists(path):
            return path
        stem, ext = os.path.splitext(path)
        i = 1
        while os.path.exists(f"{stem} copy{'' if i == 1 else ' ' + str(i)}{ext}"):
            i += 1
        return f"{stem} copy{'' if i == 1 else ' ' + str(i)}{ext}"

    # ---- queries ----
    def exists(self, path):
        return os.path.exists(self.resolve(path))

    def is_dir(self, path):
        return os.path.isdir(self.resolve(path))

    def list(self, path="."):
        p = self.resolve(path)
        if not os.path.isdir(p):
            return []
        # Friday's own metadata (.friday history, .friday_trash) and the
        # other noise dirs are invisible here: agent listings show the
        # USER'S project, not Friday's bookkeeping (tree() already
        # filters the same set).
        return sorted(n for n in os.listdir(p) if n not in SKIP_DIRS)

    def tree(self, path=".", max_entries=2000):
        """Recursive listing of workspace-relative file paths."""
        base = self.resolve(path)
        out = []
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for f in filenames:
                out.append(os.path.relpath(os.path.join(dirpath, f), self.root))
                if len(out) >= max_entries:
                    return out
        return out

    def read(self, path):
        with open(self.resolve(path), encoding="utf-8", errors="replace") as fh:
            return fh.read()

    # ---- mutations ----
    def write(self, path, content, create_dirs=True, agent=False):
        p = self.resolve(path)
        if create_dirs:
            os.makedirs(os.path.dirname(p) or self.root, exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
        if agent:
            # Registered synchronously, right here, on whatever thread
            # called write() -- the disk write above already finished,
            # so this must be visible immediately, before the GUI-thread
            # animation has even been scheduled, let alone started.
            self.app._pending_agent_writes[os.path.normpath(p)] = content
            self.app.run_later(0, lambda: self.app.animate_agent_write_file(
                p, content))
        else:
            self._sync()
        return p

    def create_file(self, path, content="", overwrite=False, agent=False):
        p = self.resolve(path)
        if os.path.exists(p) and not overwrite:
            raise FileExistsError(
                f"file already exists: {os.path.relpath(p, self.root)} -- "
                f"use ide_write_file to overwrite it on purpose")
        os.makedirs(os.path.dirname(p) or self.root, exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
        if agent:
            self.app._pending_agent_writes[os.path.normpath(p)] = content
            self.app.run_later(0, lambda: self.app.animate_agent_create(
                p, content))
        else:
            self._sync()
        return p

    def create_folder(self, path, agent=False):
        p = self.resolve(path)
        os.makedirs(p, exist_ok=True)
        if agent:
            self.app.run_later(0, lambda: self.app.animate_agent_create(
                p, is_folder=True))
        else:
            self._sync()
        return p

    def delete(self, path):
        p = self.resolve(path)
        if p == self.root:
            raise PermissionError("refusing to delete the workspace root")
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
        try:
            self.app.run_later(0, lambda: self.app._forget_paths(p))
        except Exception:  # noqa: BLE001
            pass
        self._sync()
        return p

    def _ensure_trash_gitignored(self):
        """Make sure `.friday_trash/` is listed in the workspace's root
        .gitignore, so ide_git_add's default "git add -A" never sweeps a
        deleted file's content back into a commit -- that would silently
        defeat the entire point of a recoverable trash folder. Creates
        .gitignore if it doesn't exist yet; appends the line only if it
        isn't already present (idempotent, safe to call on every trash()).
        Best-effort: a failure here must never block the actual deletion.
        """
        try:
            gi_path = os.path.join(self.root, ".gitignore")
            existing = ""
            if os.path.exists(gi_path):
                with open(gi_path, encoding="utf-8", errors="replace") as fh:
                    existing = fh.read()
            if FRIDAY_TRASH_DIR in existing:
                return
            with open(gi_path, "a", encoding="utf-8") as fh:
                if existing and not existing.endswith("\n"):
                    fh.write("\n")
                fh.write(f"{FRIDAY_TRASH_DIR}/\n")
        except Exception:  # noqa: BLE001
            pass

    def trash(self, path, allow_folder=False):
        """Move a file (or, with allow_folder=True, a whole folder) into
        the recoverable `.friday_trash` folder instead of permanently
        deleting it.

        This is the only deletion path ever exposed to the agent (see
        agent_tools.py: ide_analyze_file_for_deletion/ide_delete_file and
        ide_analyze_folder_for_deletion/ide_delete_folder). The human-
        driven right-click "Delete" in the UI still calls delete() above
        and removes the file for real after its own confirm dialog --
        that is unchanged and stays human-only. This method is
        deliberately non-destructive: the file/folder is moved,
        timestamped, under <workspace_root>/.friday_trash/ with its
        relative path folded into the name, so a wrong agent deletion can
        always be undone by moving it back out by hand. `.friday_trash`
        is skipped everywhere else (explorer, search, workspace tree, git
        tools) via SKIP_DIRS, so it never clutters the project.

        allow_folder defaults to False -- a plain trash(path) call still
        refuses a directory exactly like before, so nothing outside the
        one new, deliberate agent folder-deletion tool can ever trash a
        whole folder by accident. Infrastructure folders (.git,
        node_modules, venvs, build/cache output -- anything already in
        SKIP_DIRS) are refused even with allow_folder=True: those are
        regenerable/critical project plumbing, never the kind of "dead
        code left lying around" cleanup this is for.
        """
        p = self.resolve(path)
        if p == self.root:
            raise PermissionError("refusing to delete the workspace root")
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        is_dir = os.path.isdir(p)
        if is_dir and not allow_folder:
            raise IsADirectoryError(
                "Friday can only delete individual files, not whole "
                "folders, through this call")
        if is_dir and os.path.basename(p.rstrip(os.sep)) in SKIP_DIRS:
            raise PermissionError(
                f"refusing to delete '{os.path.basename(p)}' -- that's "
                f"project infrastructure (version control/dependencies/"
                f"build output), not dead code to clean up")
        trash_root = os.path.join(self.root, FRIDAY_TRASH_DIR)
        os.makedirs(trash_root, exist_ok=True)
        self._ensure_trash_gitignored()
        rel = os.path.relpath(p, self.root)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        safe_name = rel.replace(os.sep, "__").replace("/", "__")
        dest = os.path.join(trash_root, f"{stamp}__{safe_name}")
        # Extremely unlikely collision (same file trashed twice inside the
        # same second) -- disambiguate rather than overwrite a previous
        # trash entry.
        n = 1
        base_dest = dest
        while os.path.exists(dest):
            dest = f"{base_dest}.{n}"
            n += 1
        shutil.move(p, dest)
        try:
            self.app.run_later(0, lambda: self.app._forget_paths(p))
        except Exception:  # noqa: BLE001
            pass
        self._sync()
        return dest


    def rename(self, path, new_name):
        p = self.resolve(path)
        if os.sep in new_name or (os.altsep and os.altsep in new_name):
            dst = self.resolve(new_name)
        else:
            dst = os.path.join(os.path.dirname(p), new_name)
            dst = self.resolve(dst)
        if os.path.exists(dst):
            raise FileExistsError(dst)
        os.rename(p, dst)
        try:
            self.app.run_later(0, lambda: self.app._repath(p, dst))
        except Exception:  # noqa: BLE001
            pass
        self._sync()
        return dst

    def copy(self, src, dst_dir=None, dst=None):
        s_ = self.resolve(src)
        target = (self.resolve(dst) if dst else
                  os.path.join(self.resolve(dst_dir or "."),
                               os.path.basename(s_)))
        target = self._unique(self.resolve(target))
        if os.path.isdir(s_):
            shutil.copytree(s_, target)
        else:
            shutil.copy2(s_, target)
        self._sync()
        return target

    def move(self, src, dst_dir):
        s_ = self.resolve(src)
        target = os.path.join(self.resolve(dst_dir), os.path.basename(s_))
        target = self.resolve(target)
        if os.path.exists(target):
            raise FileExistsError(target)
        shutil.move(s_, target)
        try:
            self.app.run_later(0, lambda: self.app._repath(s_, target))
        except Exception:  # noqa: BLE001
            pass
        self._sync()
        return target

    def edit(self, path, old_text, new_text, agent=False):
        """Replace the first occurrence of `old_text` with `new_text` in
        an existing file. Raises ValueError if `old_text` isn't found."""
        current = self.read(path)
        if old_text not in current:
            raise ValueError("old_text not found in file")
        updated = current.replace(old_text, new_text, 1)
        self.write(path, updated, agent=agent)
        return self.resolve(path)

    def search(self, query, scope=".", max_hits=200):
        """Plain-text, case-insensitive search across every file under
        `scope` (workspace-relative, defaults to the whole workspace).
        Returns a list of (workspace-relative path, 1-based line number,
        stripped line text) tuples -- the same logic the Search sidebar
        view uses, factored out here so it's also usable headlessly (no
        UI touched), e.g. from a background thread or an agent
        tool, with no risk of the two ever drifting apart."""
        base = self.resolve(scope)
        ql = query.lower()
        hits = []
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fn in files:
                p = os.path.join(dirpath, fn)
                try:
                    with open(p, "r", encoding="utf-8", errors="ignore") as fh:
                        for ln, line in enumerate(fh, 1):
                            if ql in line.lower():
                                hits.append((os.path.relpath(p, self.root),
                                            ln, line.strip()))
                                if len(hits) >= max_hits:
                                    return hits
                except OSError:
                    continue
        return hits


# ------------------------------------------------------------------ #
#  Friday drives this IDE directly, in-process -- no socket/subprocess   #
#  layer anymore (see agent_tools.py's ide_* tools and agent_host     #
#  below). Every file operation Friday can call is just a thin pass-     #
#  through to WorkspaceFS above, so it inherits the exact same        #
#  sandboxing (a path can never resolve outside the open workspace)   #
#  and the same "no delete" posture -- deletion is deliberately not   #
#  exposed to the agent anywhere.                                     #
# ------------------------------------------------------------------ #
# ------------------------------------------------------------------ #
#  Build / run task detection (all project types)                     #
# ------------------------------------------------------------------ #

RUN_BY_EXT = {
    "py":   '"{py}" -u "{file}"',
    "pyw":  '"{py}" -u "{file}"',
    "js":   'node "{file}"',
    "mjs":  'node "{file}"',
    "cjs":  'node "{file}"',
    "ts":   'npx --yes tsx "{file}"',
    "tsx":  'npx --yes tsx "{file}"',
    "sh":   'bash "{file}"',
    "bash": 'bash "{file}"',
    "zsh":  'zsh "{file}"',
    "rb":   'ruby "{file}"',
    "php":  'php "{file}"',
    "pl":   'perl "{file}"',
    "lua":  'lua "{file}"',
    "r":    'Rscript "{file}"',
    "go":   'go run "{file}"',
    "rs":   'rustc "{file}" -o "{tmp}" && "{tmp}"',
    "java": 'java "{file}"',
    "kt":   'kotlinc "{file}" -include-runtime -d "{tmp}.jar" && java -jar "{tmp}.jar"',
    "swift": 'swift "{file}"',
    "c":    'cc "{file}" -o "{tmp}" && "{tmp}"',
    "cpp":  'c++ "{file}" -o "{tmp}" && "{tmp}"',
    "cc":   'c++ "{file}" -o "{tmp}" && "{tmp}"',
    "cs":   'dotnet run',
    "html": '__OPEN_BROWSER__',
    "htm":  '__OPEN_BROWSER__',
}

def _pm(root):
    """Which node package manager this project uses."""
    if os.path.exists(os.path.join(root, "pnpm-lock.yaml")):
        return "pnpm"
    if os.path.exists(os.path.join(root, "yarn.lock")):
        return "yarn"
    if os.path.exists(os.path.join(root, "bun.lockb")):
        return "bun"
    return "npm"

def _has(root, *names):
    return any(os.path.exists(os.path.join(root, n)) for n in names)

_STATIC_SERVE_CMD = (
    '"{py}" -u -c "import http.server,socketserver; '
    "s=socketserver.ThreadingTCPServer(('127.0.0.1',0),"
    "http.server.SimpleHTTPRequestHandler); "
    "print(f'Serving HTTP at http://127.0.0.1:{s.server_address[1]}/',"
    'flush=True); s.serve_forever()"'
)

_RUN_SUBDIRS = ("frontend", "web", "client", "app", "backend", "server",
                "public", "dist", "src")


def detect_project_tasks(root, _sub=False):
    """Every build/run task we can infer from the workspace root (or a
    runnable child directory when the root itself only holds docs/config)."""
    T = []

    def add(label, cmd, kind="run", cwd=None):
        T.append({"label": label, "cmd": cmd, "cwd": cwd or root, "kind": kind})

    # ---------------- Node / web ----------------
    pj = os.path.join(root, "package.json")
    if os.path.exists(pj):
        pm = _pm(root)
        pm_available = shutil.which(pm) is not None
        runner = f"{pm} run" if pm != "bun" else "bun run"
        try:
            with open(pj, encoding="utf-8") as _fh:
                data = json.load(_fh)
        except Exception:
            data = {}
        scripts = data.get("scripts", {}) or {}
        if pm_available:
            order = ["dev", "start", "serve", "build", "preview", "test", "lint"]
            seen = []
            for name in order:
                if name in scripts:
                    seen.append(name)
            for name in scripts:
                if name not in seen:
                    seen.append(name)
            for name in seen:
                kind = ("build" if name in ("build", "compile", "dist")
                        else "test" if name in ("test", "lint") else "run")
                add(f"{pm}: {name}", f"{runner} {name}", kind)
            if not scripts:
                add(f"{pm}: install", f"{pm} install", "build")
            if not _has(root, "node_modules"):
                add(f"{pm}: install deps", f"{pm} install", "build")

    # ---------------- Python ----------------
    if _has(root, "manage.py"):
        add("Django: runserver", '"{py}" manage.py runserver', "run")
        add("Django: migrate", '"{py}" manage.py migrate', "build")
    for entry in ("main.py", "app.py", "run.py", "__main__.py", "server.py"):
        if os.path.exists(os.path.join(root, entry)):
            add(f"Python: {entry}", f'"{{py}}" -u {entry}', "run")
            break
    if _has(root, "pyproject.toml"):
        add("Python: build package", '"{py}" -m build', "build")
    if _has(root, "requirements.txt"):
        add("pip: install requirements",
            '"{py}" -m pip install -r requirements.txt', "build")
    if _has(root, "pytest.ini", "tox.ini") or _has(root, "tests"):
        add("pytest", '"{py}" -m pytest', "test")

    # ---------------- Go / Rust / Java / .NET ----------------
    if _has(root, "go.mod"):
        add("Go: run", "go run .", "run")
        add("Go: build", "go build ./...", "build")
        add("Go: test", "go test ./...", "test")
    if _has(root, "Cargo.toml"):
        add("Cargo: run", "cargo run", "run")
        add("Cargo: build", "cargo build --release", "build")
        add("Cargo: test", "cargo test", "test")
    if _has(root, "pom.xml"):
        add("Maven: compile", "mvn -q compile", "build")
        add("Maven: exec", "mvn -q exec:java", "run")
        add("Maven: package", "mvn -q package", "build")
    if _has(root, "build.gradle", "build.gradle.kts"):
        g = "./gradlew" if _has(root, "gradlew") else "gradle"
        add("Gradle: run", f"{g} run", "run")
        add("Gradle: build", f"{g} build", "build")
    for f in os.listdir(root) if os.path.isdir(root) else []:
        if f.endswith((".csproj", ".sln")):
            add("dotnet: run", "dotnet run", "run")
            add("dotnet: build", "dotnet build", "build")
            break

    # ---------------- Ruby / PHP ----------------
    if _has(root, "Gemfile"):
        add("Bundler: install", "bundle install", "build")
        if _has(root, "config.ru"):
            add("Rack: server", "bundle exec rackup", "run")
    if _has(root, "composer.json"):
        add("Composer: install", "composer install", "build")
        add("PHP: dev server", "php -S localhost:8000", "run")

    # ---------------- Make / CMake / Docker ----------------
    mk = os.path.join(root, "Makefile")
    if os.path.exists(mk):
        add("make", "make", "build")
        try:
            targets = re.findall(r"(?m)^([A-Za-z_][\w.-]*)\s*:(?!=)",
                                 open(mk, encoding="utf-8", errors="ignore").read())
            for t in list(dict.fromkeys(targets))[:8]:
                if t not in ("PHONY",):
                    add(f"make {t}", f"make {t}",
                        "run" if t in ("run", "start", "dev", "serve") else "build")
        except OSError:
            pass
    if _has(root, "CMakeLists.txt"):
        add("CMake: configure", "cmake -B build", "build")
        add("CMake: build", "cmake --build build", "build")
    if _has(root, "docker-compose.yml", "docker-compose.yaml", "compose.yaml"):
        add("Docker Compose: up", "docker compose up", "run")
    if _has(root, "Dockerfile"):
        add("Docker: build image",
            f"docker build -t {os.path.basename(root).lower()} .", "build")

    # ---------------- static site ----------------
    has_runnable = any(t["kind"] in ("run", "serve") for t in T)
    if _has(root, "index.html") and not has_runnable:
        add("Serve static site", _STATIC_SERVE_CMD, "serve", cwd=root)
        has_runnable = True

    # ---------------- runnable subdirectory fallback ----------------
    if not _sub and not has_runnable and os.path.isdir(root):
        for sub_name in _RUN_SUBDIRS:
            sub_dir = os.path.join(root, sub_name)
            if not os.path.isdir(sub_dir):
                continue
            for st in detect_project_tasks(sub_dir, _sub=True):
                if st["kind"] in ("run", "serve"):
                    add(f"{st['label']} ({sub_name}/)", st["cmd"],
                        st["kind"], cwd=st["cwd"])
                    has_runnable = True
            if has_runnable:
                break
    return T

def detect_file_task(path, py=None):
    """How to run this one file."""
    if not path:
        return None
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    tpl = RUN_BY_EXT.get(ext)
    if not tpl:
        return None
    if tpl == "__OPEN_BROWSER__":
        return {"label": f"Open {os.path.basename(path)} in browser",
                "cmd": "__OPEN_BROWSER__", "cwd": os.path.dirname(path),
                "kind": "browser"}
    tmp = os.path.splitext(path)[0] + "_build"
    cmd = tpl.format(py=py or sys.executable, file=path, tmp=tmp)
    return {"label": f"Run {os.path.basename(path)}", "cmd": cmd,
            "cwd": os.path.dirname(path) or ".", "kind": "run"}

URL_RE = re.compile(r"https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0)(?::\d+)?[^\s\"'<>]*")
PORT_RE = re.compile(r"(?:port|listening on|running at|Local:)\D{0,20}(\d{4,5})", re.I)

def find_url(text):
    m = URL_RE.search(text)
    if m:
        return m.group(0).rstrip(".,)")
    m = PORT_RE.search(text)
    if m:
        return f"http://localhost:{m.group(1)}"
    return None


SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
             ".idea", ".vscode", "dist", "build", ".mypy_cache",
             ".friday_trash", ".friday"}

# Name of the recoverable-trash folder Friday moves agent-deleted files into
# (see WorkspaceFS.trash()) instead of ever permanently unlinking something
# itself. Kept as a constant so agent_tools.py and WorkspaceFS always agree
# on the same folder name.
FRIDAY_TRASH_DIR = ".friday_trash"

APP_NAME = "IDE"

# ---- typography -----------------------------------------------------
EDITOR_FONT_SIZE = 12       # code editor 100% baseline, in points
# (chrome sizes, spacing and motion live in the QML files themselves)


# ---- colour helpers --------------------------------------------------
def _rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(t):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in t)


def mix(a, b, t):
    """Blend two colours; t=0 -> a, t=1 -> b."""
    try:
        ra, ga, ba = _rgb(a)
        rb, gb, bb = _rgb(b)
    except Exception:  # noqa: BLE001
        return b
    return _hex((ra + (rb - ra) * t, ga + (gb - ga) * t, ba + (bb - ba) * t))


DEFAULT_ZOOM = 0.75         # editor opens at 75% (= 9pt), Ctrl+0 returns here
# Fully opaque by default so the IDE is readable over any desktop
# background/wallpaper. Opacity remains a live, user-adjustable setting
# (status bar "Opacity" chip / fade()) -- this only changes what it starts
# at on launch; it can still be lowered down to 45% afterwards.
DEFAULT_OPACITY = 1.0

# shown on the blank editor surface; set to "" for nothing at all
EMPTY_HINT = ("Ctrl+N  new file        "
              "Ctrl+P  go to file\n"
              "Ctrl+O  open file       "
              "Ctrl+Shift+P  commands")

# performance ceilings (large files stay responsive)
MAX_HIGHLIGHT_CHARS = 400_000   # skip syntax colouring above this


def zoomed_pt(zoom=DEFAULT_ZOOM):
    """Point size for a zoom factor against the 12pt baseline."""
    return max(6, round(EDITOR_FONT_SIZE * zoom))


def _friday_status_color(state, is_error=False):
    if state == "responding" and is_error:
        return "#e74c3c"
    if state in ("listening", "loading"):
        return "#3b82f6"
    if state == "responding":
        return "#2ecc71"
    return C["border_hi"]


def compute_agent_controlled_bounds(sw, sh):
    """(x, y, w, h) for Friday's own agent-controlled IDE layout --
    nearly fills the screen, but leaves a clear, deliberate margin on
    every edge -- with extra room on the right for Friday's floating
    circle and minimized-pill stack. The panel is shifted slightly left
    to keep that stack clear. Expressed as fractions of the actual
    screen size, not a fixed pixel size scaled by DPI, so it lands in
    exactly the same relative spot on any monitor.

    Pulled out of IDEApp.__init__ into its own free function so
    agent_tools.py's unified panel-placement system can compute "the
    IDE's own natural/default size" -- the shared reference every panel
    maximizes to fill -- as a fixed, nameable concept, without needing
    a live IDEApp instance to measure (the IDE might not even be open
    right now, or might currently be shrunk down into one of the
    smaller side slots because something else is the active/maximized
    panel instead).
    """
    w = int(sw * 0.897)
    h = int(sh * 0.894)
    x = int(sw * 0.034)
    y = int(sh * 0.074)
    return (x, y, w, h)
