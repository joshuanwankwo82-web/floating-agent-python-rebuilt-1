# Friday IDE (Qt Quick / QML)

Friday's IDE is a Qt Quick application in `ide/friday_ide/`. It runs in the
same QApplication as Friday's other panels, on the Qt GUI thread, and uses
the shared theme (`friday_theme`). It replaced the old Tk/CustomTkinter IDE
(`ide/ide.py` + `ide/quiet/`), which has been removed.

## Entry points

- `import ide` is the stable surface that Friday's tools and panels use:
  `ide.IDEApp(folder, agent_controlled=…, agent_host=…)`, `ide.C`,
  `ide.THEMES`, `ide.apply_palette(name)`, `ide.MinimizedPill`,
  `ide.compute_agent_controlled_bounds(sw, sh)`. Importing it does **not**
  import Qt. `IDEApp` loads on first access, so it's safe to import before
  Friday creates its QApplication.
- `python launch_ide.py [folder] [--no-chat]` opens a standalone window with
  no agent attached. The chat says **Agent not connected** instead of
  inventing replies.
- Full Agent Mode still starts with `python agent_overlay.py`. The IDE
  window is the Agent Mode workspace.

## Layout

| Path | What it is |
| --- | --- |
| `friday_ide/app.py` | `IDEApp`: the controller QObject (one per window). Holds `state` (a QVariantMap the QML binds to), `colors`, the list models, and `call(name, args)` / `invoke_menu(key)`, which every QML action goes through. Prompts use `_ask(kind, callback, **payload)` and are always async. |
| `friday_ide/core.py` | Non-UI pieces: themes/palette `C`, lexers, `file_icon`, the sandboxed `WorkspaceFS`, and project task detection. |
| `friday_ide/editor_ops.py` | Buffers, tabs, open/save/save-as, undo/redo, media buffers (image/PDF/AV with PIL and text fallbacks), and the agent typewriter. |
| `friday_ide/explorer.py` | Flat tree model, file actions (new/rename/delete/duplicate/paste), active indent guides. |
| `friday_ide/runner.py` | Terminal, tasks, Problems (python + pyflakes), Output channels, and the bdb debugger (`services/debug_session.py`). |
| `friday_ide/search_ops.py` | Quick Open / Command Palette (Ctrl+P toggles, Ctrl+Shift+P), workspace search & replace, find bar, autocomplete. |
| `friday_ide/git_ops.py` | Source Control plus Friday's GitHub flow through `git_bridge` (clone, commit, push, pull, publish, fork PRs). The token is env-scoped and never shown. |
| `friday_ide/chat_ops.py` | The docked Friday chat: progress messages (Friday's step-by-step narration with live action lines), decisions, mic input (`services/chat_voice.py`). |
| `friday_ide/window_ops.py` | Minimize-to-pill under Friday's circle, the open/hide/close animation (driven in `Main.qml`), multi-workspace windows. |
| `friday_ide/highlighter.py` | Incremental syntax colouring (never a full `rehighlight()`). |
| `friday_ide/menus.py` | Every menu item and shortcut as data. |
| `friday_ide/qml/` | The views: `Main.qml`, TitleBar, ActivityBar, SideBar (Explorer/Search/Git/Run/Extensions), EditorArea/EditorView, MediaView/PdfPane, BottomPanel (Terminal/Problems/Output/Debug Console), StatusBar, ChatSidePanel, Dialogs, QuickOpen, and others. |
| `ide/media_codecs.py` | Shared image/PDF decoding helpers (PDF text extraction, TGA/BMP fallbacks). |

## Open, hide and close animation

The IDE animates exactly like the Chat panel (`friday_chat/qml/Main.qml`).
The window is placed at its real size once; only the QML content moves:

| | opacity | scale | timing |
|---|---|---|---|
| open / restore from pill | 0 → 1 | 0.97 → 1 | 200 ms / 260 ms, OutCubic |
| minimize to pill / close | → 0 | → 0.97 | 150 ms, InCubic |

`Main.qml` has `reveal()`, `animatedHide()`, `animatedClose()` and
`settle()`; `window_ops.py` starts them (`reveal_window()`, `_play()`) and is
called back when they finish (`_window_anim_done`). They are Animators, so they
run on the render thread and never re-lay-out the window. The older version
resized the real window on every frame from a tiny square at Friday's circle,
which re-flowed every layout and made the open look glitchy.
`close_window(animate=False)` closes at once; Friday uses it to close a whole
workspace group.

## Window API (no Tk)

The IDE has no Tk-shaped API left: no `after`, `mainloop`, `winfo_*`,
`deiconify`, `lift` or `bind`. Use these instead:

| need | call |
|---|---|
| run on the GUI thread later (any thread) | `app.run_later(ms, fn, *args)` |
| flush events (tests/scripts) | `app.process_events()` |
| standalone event loop | `app.run()` |
| alive / visible | `app.is_alive()`, `app.is_window_visible()` |
| geometry | `app.window_rect()`, `app.screen_size()`, `app.resize_to_bounds(x, y, w, h)` |
| show / raise / hide | `app.reveal_window()` (animated), `app.show_window()`, `app.raise_window()`, `app.hide_window()` |
| events | `app.on_focus(fn)`, `app.on_closed(fn)` (fn gets the app) |
| editor text | `app.get_text(start, end)`, `app.insert_text(text, at)`, `app.delete_text(start, end)`, `app.set_cursor(at)`, `app.cursor_line_col()`, `app.has_selection()` |
| sidebar | `app.show_sidebar_mode(mode)`, `app.sidebar_mode` |

Editor positions are an int offset, `"start"`, `"end"`, `"cursor"` or a
1-based `(line, col)` tuple.

## Look

The IDE uses the same design language as the Chat, Settings and Browser
panels (`friday_chat/qml/Main.qml` is the reference):

- **Window:** a frameless rounded frame (radius 12) on the `outside` colour.
  The 36 px title bar has the code icon, a bold "IDE" title, the menus, a
  rounded command-centre pill (Quick Open), the chat toggle, and only
  **minimize** and **close**. Close has the danger hover.
- **No maximize.** There is no maximize button, double-click maximize or
  View > Toggle Maximize. `IDEApp.toggle_maximize` stays only for Friday's
  `ide_toggle_maximize` tool and window placement.
- **Shell and cards:** one inset shell (radius 18, `border_soft`) holds
  separate rounded cards: the activity rail, the side bar, the editor, the
  bottom panel and the Friday chat. The 8 px gaps between cards are the
  resize handles; a grip shows on hover.
- **Sections:** each side-bar view has a header with an icon tile, a bold
  title, a muted subtitle and a 1 px rule. Collapsible sections use small
  tracked caps with count pills. The bottom panel uses a segmented tab
  control with icons and an error/warning badge. Editor tabs are pills.
  Popups and menus use radius 12, with 32 px rows that have radius 8.
- **Icons:** `qml/Icon.qml` draws every icon on a 20-unit artboard with a
  bold 2.0 stroke. This includes `spark`, `code` and `output`.
- A slim status strip with pill chips sits under the shell.

## Frontend design work

For websites and app screens, Friday follows `frontend_skill/` (see
`ide/WALKTHROUGH.md` §5i). It starts with `PROJECT_TYPE.md` (landing, marketing, SPA or web
app), then works through the compulsory steps in three pillars: `appearance/`, `interface/`
and `workflow/`. It uses five tools: `ide_list_frontend_skills`, `ide_get_frontend_skill_doc`,
`ide_frontend_deal`, `ide_frontend_install_kit` and
`ide_frontend_check_page`. The engine is `frontend_kit.py`. The IDE chat
shows each as a normal progress line, such as "Dealt the palette, type
and hero" or "Checked `index.html` against the frontend skills".

## Tests

- `ide/tests/run_all.py`: 12 suites, 278 checks (core, filesystem, media,
  no-dependency fallbacks, icons, empty state, dialogs with real keystrokes,
  design system, indent guides, shortcuts, problems/output/debug, chat mic).
  The shared harness is `ide/tests/_qt.py`.
- `dev_tests/test_frontend_skill_folder.py` covers the skill folder and tools.
- `dev_tests/test_qml_ide_workbench.py`, `test_ide_*.py`, `test_git_bridge.py`
  and the other dev_tests drive the same `IDEApp`.

Run them under a display (`xvfb-run -a …` or `DISPLAY=:99`), one suite at a
time.

## Dependencies

`requirements-ide.txt`: PySide6 ≥ 6.5 and Pillow. pyflakes is optional; it
gives richer Problems diagnostics.
