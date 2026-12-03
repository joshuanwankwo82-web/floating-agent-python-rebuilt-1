"""Friday's IDE -- public entry point.

The IDE is a Qt Quick (QML) application living in `friday_ide/`; this
module keeps the historical `import ide` surface that Friday's tools and
panels use:

    import ide
    app = ide.IDEApp(folder, agent_controlled=True, agent_host=host)
    ide.C / ide.THEMES / ide.active_theme() / ide.apply_palette(name)
    ide.MinimizedPill
    ide.SKIP_DIRS, ide.compute_agent_controlled_bounds(sw, sh)

Importing this module does NOT import Qt (IDEApp is loaded on first use),
so it is safe to import before Friday creates its QApplication.

Standalone:  python ide.py [folder]
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from friday_ide import core as _core  # noqa: E402
from friday_ide.core import (  # noqa: E402,F401
    APP_NAME, C, THEMES, DEFAULT_THEME, DEFAULT_ZOOM, SKIP_DIRS, LANG_BY_EXT,
    LANG_NAMES, WorkspaceFS, active_theme, apply_palette, category,
    compute_agent_controlled_bounds, detect_file_task, detect_project_tasks,
    file_icon, find_url, get_lexer, lang_for, mix, zoomed_pt,
    _friday_status_color, _looks_binary,
)
from friday_overlay.pills import MinimizedPill, set_palette as _set_pill_palette  # noqa: E402

_set_pill_palette(C)
THEME_NAMES = tuple(THEMES)

_LAZY = {"IDEApp": ("friday_ide.app", "IDEApp"),
         "ensure_webengine": ("friday_ide.app", "ensure_webengine"),
         "enable_webengine_file_access": ("friday_ide.app",
                                          "enable_webengine_file_access")}


def __getattr__(name):
    """Qt-backed names load on first access (keeps `import ide` Qt-free)."""
    target = _LAZY.get(name)
    if target is None:
        raise AttributeError(f"module 'ide' has no attribute {name!r}")
    import importlib
    value = getattr(importlib.import_module(target[0]), target[1])
    globals()[name] = value
    return value


def main(argv=None):
    import tempfile
    argv = list(sys.argv[1:] if argv is None else argv)
    folder = argv[0] if argv else None
    if folder and not os.path.isdir(folder):
        print(f"Not a folder: {folder}", file=sys.stderr)
        return 2
    scratch = None
    if folder is None:
        scratch = folder = tempfile.mkdtemp(prefix="friday-empty-")
    app = __getattr__("IDEApp")(folder, show_chat=False)
    app.run()
    if scratch:
        try:
            os.rmdir(scratch)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "main", "THEME_NAMES", "MinimizedPill", "C", "THEMES", "APP_NAME",
    "DEFAULT_THEME", "DEFAULT_ZOOM", "SKIP_DIRS", "LANG_BY_EXT", "LANG_NAMES",
    "WorkspaceFS", "active_theme", "apply_palette", "category",
    "compute_agent_controlled_bounds", "detect_file_task", "detect_project_tasks",
    "file_icon", "find_url", "get_lexer", "lang_for", "mix", "zoomed_pt",
    "_friday_status_color", "_looks_binary", "_core",
]
