"""Every IDE menu action, as data (labels, shortcuts, controller calls).

Each item is (label, shortcut, method_name, *args) or None for a separator.
IDEApp.invoke_menu() resolves the method on the controller, so QML only
deals in plain strings.
"""

MENUS = [
    ("File", [
        ("New Text File", "Ctrl+N", "new_file"),
        ("Open File…", "Ctrl+O", "open_file_dialog"),
        ("Open Folder…", "Ctrl+K Ctrl+O", "open_folder_dialog"),
        ("New Workspace Window…", "", "new_workspace_window"),
        None,
        ("Save", "Ctrl+S", "save_file"),
        ("Save As…", "Ctrl+Shift+S", "save_file_as"),
        ("Save All", "Ctrl+Alt+S", "save_all"),
        None,
        ("New File in Workspace…", "", "fs_new_file", "@root"),
        ("New Folder…", "", "fs_new_folder", "@root"),
        None,
        ("Close Editor", "Ctrl+W", "close_current_tab"),
        None,
        ("Exit", "", "_human_requested_close"),
    ]),
    ("Edit", [
        ("Undo", "Ctrl+Z", "_undo"),
        ("Redo", "Ctrl+Y", "_redo"),
        None,
        ("Cut", "Ctrl+X", "editor_cut"),
        ("Copy", "Ctrl+C", "editor_copy"),
        ("Paste", "Ctrl+V", "editor_paste"),
        None,
        ("Find", "Ctrl+F", "show_find", False),
        ("Replace", "Ctrl+H", "show_find", True),
        ("Select All", "Ctrl+A", "_select_all"),
    ]),
    ("Selection", [
        ("Select All", "Ctrl+A", "_select_all"),
        ("Copy Line Down", "Shift+Alt+Down", "_duplicate_line"),
        ("Move Line Up", "Alt+Up", "_move_line", -1),
        ("Move Line Down", "Alt+Down", "_move_line", 1),
    ]),
    ("View", [
        ("Command Palette…", "Ctrl+Shift+P", "quick_open", ">"),
        ("Quick Open…", "Ctrl+P", "quick_open", ""),
        None,
        ("Explorer", "Ctrl+Shift+E", "show_sidebar_mode", "explorer"),
        ("Search in Files", "Ctrl+Shift+F", "show_sidebar_mode", "search"),
        ("Refresh Explorer", "F5 (tree)", "refresh_explorer"),
        ("Toggle Side Bar", "Ctrl+B", "toggle_sidebar"),
        ("Toggle Panel", "Ctrl+`", "toggle_panel"),
        ("Toggle Minimap", "", "toggle_minimap"),
        None,
        ("Zoom In", "Ctrl+=", "zoom", 1),
        ("Zoom Out", "Ctrl+-", "zoom", -1),
        ("Reset Zoom", "Ctrl+0", "reset_zoom"),
        None,
        ("More Transparent", "Ctrl+Shift+-", "fade", -0.04),
        ("More Opaque", "Ctrl+Shift+=", "fade", 0.04),
        ("Toggle Always On Top", "", "toggle_topmost"),
        None,
        ("Cycle Theme", "Ctrl+Shift+T", "cycle_theme"),
        ("Theme: Grey", "", "set_theme", "grey"),
        ("Theme: Black", "", "set_theme", "black"),
        ("Theme: White", "", "set_theme", "white"),
    ]),
    ("Go", [
        ("Go to Line…", "Ctrl+G", "goto_line_dialog"),
        ("Back to Editor", "Esc", "focus_editor"),
        None,
        ("Open Editors View", "", "show_sidebar_mode", "explorer"),
    ]),
    ("Run", [
        ("Run File", "F5", "run_file"),
        ("Run Project", "Ctrl+F5", "run_project"),
        ("Build Project", "Ctrl+Shift+B", "build_project"),
        ("Tasks…", "Ctrl+Shift+R", "show_tasks"),
        None,
        ("Stop", "Ctrl+.", "stop_task"),
        ("Open in Browser", "Ctrl+Shift+V", "open_in_browser"),
        None,
        ("Start / Continue Debugging", "F6", "debug_continue_or_start"),
        ("Toggle Breakpoint", "F9", "toggle_breakpoint_current"),
        ("Step Over", "F10", "debug_command", "next"),
        ("Step Into", "F11", "debug_command", "step"),
        ("Step Out", "Shift+F11", "debug_command", "out"),
        ("Stop Debugging", "Shift+F5", "debug_command", "stop"),
        None,
        ("Toggle Terminal", "Ctrl+`", "toggle_panel"),
    ]),
    ("Terminal", [
        ("New Terminal", "Ctrl+`", "toggle_panel"),
        ("Clear Terminal", "", "clear_terminal"),
        None,
        ("Run File", "F5", "run_file"),
        ("Stop", "Ctrl+.", "stop_task"),
    ]),
    ("Help", [
        ("Keyboard Shortcuts", "", "show_shortcuts"),
        None,
        ("About", "", "show_about"),
    ]),
]


def menu_model():
    """[{title, items:[{label, shortcut, separator, key}]}] for QML."""
    out = []
    for title, items in MENUS:
        rows = []
        for i, item in enumerate(items):
            if item is None:
                rows.append({"label": "", "shortcut": "", "separator": True,
                             "key": ""})
            else:
                rows.append({"label": item[0], "shortcut": item[1],
                             "separator": False, "key": f"{title}/{i}"})
        out.append({"title": title, "items": rows})
    return out


def lookup(key):
    """'View/3' -> (method_name, args) or None."""
    try:
        title, idx = key.rsplit("/", 1)
        items = dict(MENUS)[title]
        item = items[int(idx)]
    except (ValueError, KeyError, IndexError):
        return None
    if item is None:
        return None
    return item[2], tuple(item[3:])


# Shortcuts the editor's TextEdit already handles natively (and that must
# keep working in every other text field), so no window-wide Shortcut.
_NATIVE = {"Ctrl+Z", "Ctrl+X", "Ctrl+C", "Ctrl+V", "Ctrl+A", "Esc"}


def shortcut_list():
    """[{seq, key}] -- one window Shortcut per distinct menu shortcut."""
    seen, out = set(), []
    for title, items in MENUS:
        for i, item in enumerate(items):
            if item is None:
                continue
            seq = item[1]
            if not seq or "(" in seq or seq in _NATIVE or seq in seen:
                continue
            seen.add(seq)
            # "Ctrl+K Ctrl+O" (menu text) -> "Ctrl+K, Ctrl+O" (QKeySequence chord)
            out.append({"seq": ", ".join(seq.split()), "key": f"{title}/{i}"})
    return out
