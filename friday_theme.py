"""Friday's one theme for every panel: "grey" (default), "black" or "white".

Picked from the floating circle's right-click menu (Theme >), or from the
IDE's own theme menu, and applied live to everything that's open:

    friday_theme.current()            -> "grey"
    friday_theme.set_theme("white")   saves it + tells every listener
    friday_theme.add_listener(fn)     fn(name, source) on each change

The choice is saved next to permissions.json (<memory dir>/theme.json) so
panels opened later -- and the next Friday session -- start in it.

set_theme() also switches ide.C (the palette every Tk panel and the IDE
read) in place when the IDE module is loaded. The listeners do the rest:
agent_overlay restyles the open IDE windows, app panels, Settings/Chat
(QML) and the pills on their own threads.

retheme_tk(widget, old, new) recolours an already-built Tk/CustomTkinter
window in place -- every colour that came from the old palette becomes
the same role's colour in the new one -- so a panel keeps its text,
cursor and size instead of being rebuilt.

No Qt or Tk import at module level.
"""
import json
import os
import re
import sys
import threading

THEME_NAMES = ("grey", "black", "white")
DEFAULT = "grey"
LABELS = {"grey": "Grey", "black": "Black", "white": "White"}

# The colours the QML panels (Settings, Chat's shared controls) need, for
# when the IDE module isn't loaded (e.g. a standalone Settings window).
# Same values as ide.THEMES (ide/friday_ide/core.py).
QML_PALETTES = {
    "grey": {
        "editor": "#151517", "panel": "#1b1b1e", "chat": "#151517",
        "input": "#1e1e21", "border": "#35353b", "border_soft": "#29292e",
        "fg": "#e7e6e3", "fg_bright": "#f0efec", "fg_dim": "#b2b1b8",
        "fg_faint": "#909098", "accent": "#c7c3bc", "accent_hover": "#37373d",
        "success": "#a9bda6", "danger": "#d39b9e", "warn": "#c4b598",
        "hover": "#303035", "caret": "#c7c3bc",
    },
    "black": {
        "editor": "#000000", "panel": "#09090c", "chat": "#0c0c10",
        "input": "#0d0d10", "border": "#222228", "border_soft": "#151519",
        "fg": "#e8e8ec", "fg_bright": "#ffffff", "fg_dim": "#9a9aa4",
        "fg_faint": "#63636c", "accent": "#7aa2f7", "accent_hover": "#26262f",
        "success": "#49d88a", "danger": "#ff5f5f", "warn": "#e0b35a",
        "hover": "#141418", "caret": "#7aa2f7",
    },
    "white": {
        "editor": "#ffffff", "panel": "#f1f3f6", "chat": "#f5f6f9",
        "input": "#ffffff", "border": "#e3e5ea", "border_soft": "#edeff3",
        "fg": "#1f2328", "fg_bright": "#0b0d0f", "fg_dim": "#5a626d",
        "fg_faint": "#8b939e", "accent": "#2563eb", "accent_hover": "#d8dee9",
        "success": "#0f6f3c", "danger": "#b31a1a", "warn": "#8a5a0c",
        "hover": "#e9ecf1", "caret": "#2563eb",
    },
}

# The minimized-panel pills beside the circle.
PILL_PALETTES = {
    "grey": {"fill": "#1c1c21", "fill_hover": "#2a2a30", "text": "#e6e6ea",
             "chevron": "#9d9da7", "chevron_hover": "#6ea8fe",
             "line": "#ffffff", "line_alpha": 0.28, "shadow_alpha": 0.45,
             "edge": "#3a3a42", "idle_dot": "#6b6b75", "sheen_alpha": 0.035},
    "black": {"fill": "#060608", "fill_hover": "#16161b", "text": "#ececf0",
              "chevron": "#8a8a94", "chevron_hover": "#7aa2f7",
              "line": "#ffffff", "line_alpha": 0.22, "shadow_alpha": 0.6,
              "edge": "#26262d", "idle_dot": "#5a5a64", "sheen_alpha": 0.02},
    "white": {"fill": "#ffffff", "fill_hover": "#eef1f5", "text": "#1f2328",
              "chevron": "#6b7280", "chevron_hover": "#2563eb",
              "line": "#8b939e", "line_alpha": 0.55, "shadow_alpha": 0.18,
              "edge": "#d4d8de", "idle_dot": "#a7aeb9", "sheen_alpha": 0.0},
}

# The panel clock above the open panel (friday_overlay/clock.py). "black"
# is the reference design (black frame, white time card); "grey" is the
# same in charcoal with a warm card; "white" inverts it (light frame, dark
# card) so it sits naturally on a light desktop.
CLOCK_PALETTES = {
    "grey": {"frameTop": "#303035", "frameMid": "#1f1f23", "frameBottom": "#141417",
             "frameBorder": "#0b0b0d", "frameHighlight": 0.10,
             "cardTop": "#f2f1ee", "cardMid": "#e9e8e4", "cardBottom": "#d6d5d0",
             "cardBorder": "#0d0d0f", "cardShade": 0.10,
             "digits": "#151517", "ampm": "#56565d", "label": "#d9d8d4",
             "day": "#f0efec", "accent": "#c7c3bc", "accentFg": "#151517",
             "shadow": 0.075},
    "black": {"frameTop": "#2a2a2a", "frameMid": "#121212", "frameBottom": "#020202",
              "frameBorder": "#000000", "frameHighlight": 0.14,
              "cardTop": "#ffffff", "cardMid": "#f6f6f6", "cardBottom": "#e4e4e4",
              "cardBorder": "#0d0d0d", "cardShade": 0.10,
              "digits": "#151515", "ampm": "#5a5a5a", "label": "#f2f2f2",
              "day": "#ffffff", "accent": "#7aa2f7", "accentFg": "#0b0d14",
              "shadow": 0.085},
    "white": {"frameTop": "#ffffff", "frameMid": "#f4f5f8", "frameBottom": "#e7eaef",
              "frameBorder": "#cfd4dc", "frameHighlight": 0.0,
              "cardTop": "#2a2e35", "cardMid": "#1f2328", "cardBottom": "#121417",
              "cardBorder": "#0b0d0f", "cardShade": 0.0,
              "digits": "#ffffff", "ampm": "#aab1bc", "label": "#3b424b",
              "day": "#0b0d0f", "accent": "#2563eb", "accentFg": "#ffffff",
              "shadow": 0.05},
}

_VERSION = 1
_LOCK = threading.RLock()
_listeners = []
_cache = None            # {"path", "mtime", "name"}
_path_override = None


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _data_dir():
    try:
        mem = sys.modules.get("memory")
        if mem is not None:
            return mem.get_memory_dir()
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("FRIDAY_MEMORY_PATH") or os.path.join(os.path.expanduser("~"), ".friday")


def path():
    return _path_override or os.path.join(_data_dir(), "theme.json")


def set_path(file_path):
    """Use another file (tests). None goes back to the default."""
    global _path_override, _cache
    with _LOCK:
        _path_override = file_path
        _cache = None


def normalize(name):
    name = str(name or "").strip().lower()
    aliases = {"gray": "grey", "default": "grey", "dark": "grey",
               "light": "white", "black (high contrast)": "black"}
    name = aliases.get(name, name)
    if name not in THEME_NAMES:
        raise ValueError(f"unknown theme {name!r}; expected one of {list(THEME_NAMES)}")
    return name


def current():
    """The saved theme (re-read if another process changed the file)."""
    global _cache
    file_path = path()
    try:
        mtime = os.path.getmtime(file_path)
    except OSError:
        mtime = None
    with _LOCK:
        if _cache is not None and _cache["path"] == file_path and _cache["mtime"] == mtime:
            return _cache["name"]
        name = DEFAULT
        if mtime is not None:
            try:
                with open(file_path, encoding="utf-8") as fh:
                    name = normalize(json.load(fh).get("theme", DEFAULT))
            except Exception:  # noqa: BLE001 -- unreadable: default
                name = DEFAULT
        _cache = {"path": file_path, "mtime": mtime, "name": name}
        return name


def _save(name):
    global _cache
    file_path = path()
    try:
        os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
        tmp = file_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"version": _VERSION, "theme": name}, fh, indent=2)
        os.replace(tmp, file_path)
        mtime = os.path.getmtime(file_path)
    except OSError:
        mtime = None        # read-only home: still switch for this session
    _cache = {"path": file_path, "mtime": mtime, "name": name}


# ---------------------------------------------------------------------------
# switching
# ---------------------------------------------------------------------------
def add_listener(fn):
    with _LOCK:
        if fn not in _listeners:
            _listeners.append(fn)


def remove_listener(fn):
    with _LOCK:
        if fn in _listeners:
            _listeners.remove(fn)


def apply_to_ide_palette(name):
    """Switch ide.C (shared by the IDE and every Tk panel) if it's loaded."""
    ide = sys.modules.get("ide")
    fn = getattr(ide, "apply_palette", None) if ide is not None else None
    if callable(fn):
        try:
            fn(name)
        except Exception:  # noqa: BLE001
            pass


def set_theme(name, source=None):
    """Save `name` and restyle everything open. `source` (optional) is the
    object that already switched itself (e.g. the IDE window whose own
    menu was used) -- listeners skip it. Returns the theme name."""
    name = normalize(name)
    with _LOCK:
        changed = name != current()
        _save(name)
        listeners = list(_listeners)
    apply_to_ide_palette(name)
    if changed or source is None:
        for fn in listeners:
            try:
                fn(name, source)
            except Exception:  # noqa: BLE001
                pass
    return name


def startup():
    """Load the saved theme into ide.C (call once the IDE module is imported)."""
    name = current()
    apply_to_ide_palette(name)
    return name


# ---------------------------------------------------------------------------
# colour sets for the Qt side
# ---------------------------------------------------------------------------
def live():
    """The theme the open panels are showing: the IDE palette's when that
    module is loaded (it's what every Tk panel paints with), else saved."""
    ide = sys.modules.get("ide")
    fn = getattr(ide, "active_theme", None) if ide is not None else None
    if callable(fn):
        try:
            return normalize(fn())
        except Exception:  # noqa: BLE001
            pass
    return current()


def qml_colors(name=None):
    """Colours for Settings/Chat's `theme` context property."""
    name = normalize(name or live())
    colors = dict(QML_PALETTES[name])
    ide = sys.modules.get("ide")
    themes = getattr(ide, "THEMES", None) if ide is not None else None
    if isinstance(themes, dict) and isinstance(themes.get(name), dict):
        colors.update({k: v for k, v in themes[name].items()
                       if k in colors and isinstance(v, str)})
    return colors


def pill_colors(name=None):
    return dict(PILL_PALETTES[normalize(name or live())])


def clock_colors(name=None):
    """Colours for the panel clock and its right-click menu: the clock's
    own set (CLOCK_PALETTES) plus the panel colours (qml_colors) the
    menu's surfaces, text and fields use."""
    name = normalize(name or live())
    colors = dict(qml_colors(name))
    colors.update(CLOCK_PALETTES[name])
    colors["name"] = name
    return colors


def status_palette(name=None):
    """The four status colours the pills use (border/warn/success/term_err)."""
    name = normalize(name or live())
    ide = sys.modules.get("ide")
    themes = getattr(ide, "THEMES", None) if ide is not None else None
    if isinstance(themes, dict) and name in themes:
        return themes[name]
    fallback = {"grey": {"border": "#35353b", "warn": "#c4b598", "success": "#a9bda6", "term_err": "#d39b9e"},
                "black": {"border": "#222228", "warn": "#e0b35a", "success": "#49d88a", "term_err": "#ff5f5f"},
                "white": {"border": "#e3e5ea", "warn": "#8a5a0c", "success": "#0f6f3c", "term_err": "#b31a1a"}}
    return fallback[name]


# ---------------------------------------------------------------------------
# recolouring an open Tk window
# ---------------------------------------------------------------------------
# When one colour plays several roles in the old palette (grey uses
# #151517 for the editor, menubar, status bar...), the first role here wins
# the first time; after that each widget remembers its role.
_ROLE_PRIORITY = (
    "editor", "panel", "fg", "fg_dim", "fg_faint", "fg_bright", "border",
    "border_soft", "border_hi", "input", "hover", "accent", "accent_btn",
    "accent_hover", "tabbar", "tab_active", "statusbar", "status_fg",
    "chat", "sidebar", "menubar", "menubar_hover", "terminal", "list_sel",
    "sel", "cur_line", "scroll", "scroll_hover", "link", "success", "warn",
    "danger", "text_fg", "caret", "gutter", "gutter_cur",
)

_TK_OPTIONS = ("background", "foreground", "activebackground", "activeforeground",
               "highlightbackground", "highlightcolor", "insertbackground",
               "selectbackground", "selectforeground", "disabledforeground",
               "troughcolor", "selectcolor", "readonlybackground",
               "inactiveselectbackground", "disabledbackground")
_CTK_OPTIONS = ("fg_color", "bg_color", "text_color", "hover_color", "border_color",
                "button_color", "button_hover_color", "progress_color",
                "scrollbar_button_color", "scrollbar_button_hover_color",
                "placeholder_text_color", "text_color_disabled",
                "selected_color", "selected_hover_color", "unselected_color",
                "unselected_hover_color", "dropdown_fg_color",
                "dropdown_hover_color", "dropdown_text_color", "checkmark_color")
_TEXT_TAG_OPTIONS = ("foreground", "background", "selectbackground",
                     "selectforeground", "underlinefg", "overstrikefg")
_CANVAS_ITEM_OPTIONS = ("fill", "outline", "activefill", "activeoutline")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _role_index(old, new):
    """{old colour (lower): role} with the priority order above."""
    roles = [k for k in _ROLE_PRIORITY if k in old and k in new]
    roles += [k for k in old if k not in roles and k in new]
    index = {}
    for key in roles:
        value = old.get(key)
        if isinstance(value, str) and _HEX.match(value):
            index.setdefault(value.lower(), key)
    return index


class _Recolor:
    def __init__(self, old, new):
        self.old = {k: v.lower() for k, v in old.items() if isinstance(v, str)}
        self.new = {k: v for k, v in new.items() if isinstance(v, str)}
        self.roles = _role_index(self.old, self.new)
        self.changed = 0

    def colour(self, holder, slot, value, prefer=()):
        """New colour for `value` (or None to leave it). `holder`/`slot`
        remember which role this exact spot had, so later switches keep it;
        `prefer` names the likely roles when the old palette is ambiguous."""
        if isinstance(value, (tuple, list)):
            mapped = [self.colour(holder, f"{slot}#{i}", v, prefer) for i, v in enumerate(value)]
            if not any(m is not None for m in mapped):
                return None
            out = [m if m is not None else v for m, v in zip(mapped, value)]
            return type(value)(out) if isinstance(value, tuple) else out
        if not isinstance(value, str) or not _HEX.match(value):
            return None
        low = value.lower()
        memo = holder.setdefault("__friday_roles__", {}) if isinstance(holder, dict) else None
        role = memo.get(slot) if memo is not None else None
        if role is None or self.old.get(role) != low:
            role = next((r for r in prefer if self.old.get(r) == low), None) or self.roles.get(low)
        if role is None:
            return None
        if memo is not None:
            memo[slot] = role
        target = self.new.get(role)
        if not target or target.lower() == low:
            return None
        return target

    def memo_for(self, widget):
        memo = getattr(widget, "_friday_theme_memo", None)
        if memo is None:
            memo = {}
            try:
                widget._friday_theme_memo = memo
            except Exception:  # noqa: BLE001
                pass
        return memo


# Likely roles by widget kind + option, for colours several roles share.
_HINTS = {
    ("Toplevel", "background"): ("border_hi", "border"),
    ("Tk", "background"): ("border_hi", "border"),
    ("Text", "background"): ("editor", "terminal", "input", "chat"),
    ("Text", "foreground"): ("text_fg", "fg"),
    ("Text", "insertbackground"): ("caret",),
    ("Text", "selectbackground"): ("sel",),
    ("Entry", "background"): ("input",),
    ("Entry", "insertbackground"): ("caret",),
    ("Menu", "background"): ("panel", "menubar"),
    ("Menu", "activebackground"): ("hover",),
}


def _is_ctk(widget):
    for cls in type(widget).__mro__:
        if cls.__name__ == "CTkBaseClass" and cls.__module__.startswith("customtkinter"):
            return True
    return False


def _is_library_class(obj):
    mod = type(obj).__module__ or ""
    return mod.startswith(("tkinter", "customtkinter", "_tkinter"))


def _ctk_internal(widget, parent):
    """True for the canvas/label/entry CTk draws itself (it repaints them)."""
    if parent is None or not _is_ctk(parent):
        return False
    try:
        return any(v is widget for v in vars(parent).values())
    except TypeError:
        return False


def _recolor_attrs(obj, rc, memo):
    """Colours a custom widget keeps in Python attributes (hover colours,
    glow colours...) follow the palette too."""
    if _is_library_class(obj):
        return
    try:
        items = list(vars(obj).items())
    except TypeError:
        return
    for attr, value in items:
        if attr.startswith("__") or attr in ("_friday_theme_memo", "_w", "_name"):
            continue
        if isinstance(value, (str, tuple)) and value:
            new = rc.colour(memo, "attr:" + attr, value)
            if new is not None:
                try:
                    setattr(obj, attr, new)
                    rc.changed += 1
                except Exception:  # noqa: BLE001
                    pass
        elif isinstance(value, dict) and attr.lower().endswith(("colors", "colours", "palette")):
            for key, v in list(value.items()):
                new = rc.colour(memo, f"attr:{attr}[{key}]", v)
                if new is not None:
                    value[key] = new
                    rc.changed += 1


def _plan_widget(widget, parent, rc, ops):
    """Work out (but don't apply) every colour change for one widget, from
    its colours as they are *now* -- applying later means a colour set by
    one change (e.g. CTk handing a frame's new colour to its children) is
    never mapped a second time."""
    memo = rc.memo_for(widget)

    def later(fn, *args, **kw):
        ops.append(lambda: fn(*args, **kw))

    if _is_ctk(widget):
        updates = {}
        for opt in _CTK_OPTIONS:
            if opt == "bg_color" and parent is not None:
                continue            # follows the parent below
            try:
                value = widget.cget(opt)
            except Exception:  # noqa: BLE001
                continue
            new = rc.colour(memo, opt, value)
            if new is not None:
                updates[opt] = new
        if updates:
            later(widget.configure, **updates)
            rc.changed += len(updates)
        if parent is not None:
            ops.append(lambda w=widget, p=parent: _follow_parent(w, p))
        _recolor_attrs(widget, rc, memo)
        return
    internal = _ctk_internal(widget, parent)
    cls = widget.winfo_class()
    if not internal:
        updates = {}
        for opt in _TK_OPTIONS:
            try:
                value = str(widget.cget(opt))
            except Exception:  # noqa: BLE001
                continue
            new = rc.colour(memo, opt, value, _HINTS.get((cls, opt), ()))
            if new is not None:
                updates[opt] = new
        if updates:
            later(widget.configure, **updates)
            rc.changed += len(updates)
    if cls == "Text":
        try:
            tags = widget.tag_names()
        except Exception:  # noqa: BLE001
            tags = ()
        for tag in tags:
            updates = {}
            for opt in _TEXT_TAG_OPTIONS:
                try:
                    value = str(widget.tag_cget(tag, opt))
                except Exception:  # noqa: BLE001
                    continue
                new = rc.colour(memo, f"tag:{tag}:{opt}", value)
                if new is not None:
                    updates[opt] = new
            if updates:
                later(widget.tag_configure, tag, **updates)
                rc.changed += len(updates)
    elif cls == "Canvas" and not internal:
        try:
            items = widget.find_all()
        except Exception:  # noqa: BLE001
            items = ()
        for item in items:
            updates = {}
            for opt in _CANVAS_ITEM_OPTIONS:
                try:
                    value = str(widget.itemcget(item, opt))
                except Exception:  # noqa: BLE001
                    continue
                new = rc.colour(memo, f"item:{opt}", value)
                if new is not None:
                    updates[opt] = new
            if updates:
                later(widget.itemconfigure, item, **updates)
                rc.changed += len(updates)
    _recolor_attrs(widget, rc, memo)


def _surface_of(widget):
    """The colour a widget paints behind its children."""
    if _is_ctk(widget):
        for opt in ("fg_color", "bg_color"):
            try:
                value = widget.cget(opt)
            except Exception:  # noqa: BLE001
                continue
            if value and value != "transparent":
                return value
        return None
    try:
        return str(widget.cget("background"))
    except Exception:  # noqa: BLE001
        return None


def _follow_parent(widget, parent):
    """CTk draws its rounded corners over bg_color: the parent's surface."""
    surface = _surface_of(parent)
    if surface is None:
        return
    try:
        if widget.cget("bg_color") != surface:
            widget.configure(bg_color=surface)
    except Exception:  # noqa: BLE001
        pass


def retheme_tk(widget, old, new):
    """Recolour `widget` and everything inside it from palette `old` to
    palette `new` (dicts of role -> "#rrggbb"). Call on the widget's own
    Tk thread. Returns how many colours changed."""
    rc = _Recolor(old, new)
    ops = []
    stack = [(widget, None)]
    while stack:                       # parents before children
        w, parent = stack.pop()
        try:
            if not w.winfo_exists():
                continue
        except Exception:  # noqa: BLE001
            continue
        try:
            _plan_widget(w, parent, rc, ops)
        except Exception:  # noqa: BLE001
            pass
        try:
            children = w.winfo_children()
        except Exception:  # noqa: BLE001
            children = []
        stack.extend((c, w) for c in reversed(children))
    for op in ops:
        try:
            op()
        except Exception:  # noqa: BLE001
            pass
    hook = getattr(widget, "on_theme_changed", None)
    if callable(hook):
        try:
            hook()
        except Exception:  # noqa: BLE001
            pass
    return rc.changed
