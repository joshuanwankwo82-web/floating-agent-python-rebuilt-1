# IDE — Walkthrough & Evaluation

Friday's code editor, written in Qt Quick (QML) on PySide6. It runs inside
Friday's own QApplication, next to the Chat, Browser and Settings panels.

- **Code:** `ide/friday_ide/`: the `app.py` controller, its mixins and `qml/`
  views. `ide/ide.py` is the small public entry point (`import ide`).
- **Requires:** Python 3.10+ with PySide6 ≥ 6.5 and Pillow
  (`pip install -r requirements-ide.txt`). pyflakes is optional.
- **Recommended:** JetBrains Mono font (falls back gracefully)

---

## 1. Running it

```bash
python3 launch_ide.py                  # empty scratch workspace
python3 launch_ide.py ~/my-project     # opens a specific folder
python3 launch_ide.py --no-chat        # without the Friday chat pane
python3 ide/ide.py ~/my-project        # the same, from the module itself
```

Windows: use `python` instead of `python3`. Inside Friday, the IDE opens as
the Agent Mode workspace ("turn on Agent Mode" / "open the IDE").

If you get `ModuleNotFoundError: No module named 'PySide6'`, run
`python -m pip install -r requirements-ide.txt`. On a bare Linux box, Qt also
needs the usual X11/xcb libraries; on Debian/Ubuntu,
`sudo apt install libxcb-cursor0` covers the most common missing one.

Optional font:

| OS | Command |
|---|---|
| Debian / Ubuntu | `sudo apt install fonts-jetbrains-mono` |
| macOS | `brew install --cask font-jetbrains-mono` |
| Windows | [jetbrains.com/lp/mono](https://www.jetbrains.com/lp/mono/) |

---

## 2. First 60 seconds

1. The window opens frameless and floating, with an empty `untitled-1` tab.
2. **Left** — the EXPLORER file tree. **Click a folder** to expand it, **click a
   file once** to open it (single click, like VS Code).
3. **Ctrl+`** opens the integrated terminal at the bottom. It runs real shell
   commands in your workspace folder.
4. Open a `.py` file and press **F5** to run it; output streams into the terminal.
5. Click **Theme: Grey** in the status bar to cycle grey → black → white.
6. Drag the **title bar** to move the window; drag any **edge** to resize. Like
   the Chat panel there is no maximize button: the title bar only has
   minimize (tucks the window into the pill under Friday's circle) and close.

---

## 3. Layout

```
┌──────────────────────────────────────────────────────────────┐
│ </>  File Edit Selection View Go Run Terminal Help   ─ □ ✕    │  menu bar / drag handle
├──────────────┬───────────────────────────────────────────────┤
│ EXPLORER     │  untitled-1 │ main.py ×                        │  tab strip
│              ├───────────────────────────────────────────────┤
│ MY_PROJECT   │  src › main.py                                 │  breadcrumb
│   src        ├──┬─────────────────────────────────────┬──────┤
│              │ 1│ """Demo module."""                  │▓▒░   │  gutter │ code │ minimap
│ MY_PROJECT   │ 2│ import math                         │      │
│   src        │ 3│                                     │      │
│   README.md  │  │                                     │      │
│              ├──┴─────────────────────────────────────┴──────┤
│              │ PROBLEMS OUTPUT DEBUG CONSOLE TERMINAL   + ^ ✕ │  panel
│              │ my-project $ █                                 │
├──────────────┴───────────────────────────────────────────────┤
│ ⎇ main ✖0 ⚠0        Theme: Grey  Opacity 97%  75%  UTF-8 ... │  status bar
└──────────────────────────────────────────────────────────────┘
```

---

## 4. Keyboard reference

### Files
| Shortcut | Action |
|---|---|
| `Ctrl+N` | New buffer (in memory until saved) |
| `Ctrl+O` | Open file… |
| `Ctrl+K`, `Ctrl+O` | Open folder… (a two-key chord) |
| `Ctrl+S` | Save |
| `Ctrl+Shift+S` | Save As… |
| `Ctrl+Alt+S` | **Save All** |
| `Ctrl+W` | Close editor (prompts if unsaved) |

### Navigation
| Shortcut | Action |
|---|---|
| `Ctrl+P` | Quick Open (fuzzy file finder); press again to close it |
| `Ctrl+Shift+P` | Command Palette (every menu action); press again to close it, or switch modes while it's open |
| `Ctrl+G` | Go to line |
| `Ctrl+Shift+E` | Explorer view |
| `Ctrl+Shift+F` | Search across the workspace |
| `F2` / `Delete` / `Enter` | In the Explorer: rename / delete / open the focused row |

### Editing
| Shortcut | Action |
|---|---|
| `Ctrl+F` / `Ctrl+H` | Find / Replace (smart case) |
| `Ctrl+Space` | Trigger suggestions |
| `Ctrl+Z` / `Ctrl+Y` or `Ctrl+Shift+Z` | Undo / Redo |
| `Tab` / `Shift+Tab` | Indent / outdent selection |
| `Alt+↑` / `Alt+↓` | Move line |
| `Shift+Alt+↓` | Duplicate line |

### View & window
| Shortcut | Action |
|---|---|
| `Ctrl+B` | Toggle sidebar |
| `Ctrl+`` ` | Toggle terminal |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Zoom in / out / reset to 75% |
| `Ctrl+Shift+T` | Cycle theme |
| `Ctrl+Shift+=` / `Ctrl+Shift+-` | More / less opaque |
| `F5` | Run the current Python file |

---

## 5. Features in detail

**Editor** — syntax highlighting for 25+ languages, line numbers, current-line highlight,
auto-indent (after `:`), auto-closing brackets/quotes, bracket skip-over,
undo/redo, word-based autocomplete with Python keywords and builtins.

**Explorer** — lazy-loaded tree, **a real icon per file type** (see 5g),
single-click to open, full right-click menu (below). Skips `.git`,
`node_modules`, `__pycache__`, `.venv`, `dist`, `build` and similar.

**Tabs** — dirty dot for unsaved changes, close button, middle-click to close,
prompts before discarding changes.

**Terminal** — real subprocess execution with streaming output, `cd` tracking,
command history (↑/↓), `Ctrl+C` to interrupt, `clear`.

**Search** — in-file find/replace with smart case (lowercase query =
case-insensitive), plus workspace-wide search and replace-across-files.

**Themes** — three hard-coded palettes, switchable at runtime without losing
open files, cursor position, or terminal history.

**Media** — images and PDFs open in a zoomable viewer tab (see 5f), with
built-in JPEG/BMP/TGA decoders so no extra packages are required.

**Window** — frameless floating panel, translucent (97%), drag to move, edge
resize, minimize-to-pill and close (no maximize, same as the Chat panel),
optional always-on-top. It uses the same design language as the Chat,
Settings and Browser panels: a rounded frame, a 36 px title bar (bold title,
menus, a command-centre pill), and one rounded shell that holds clearly
separated cards: activity rail, side bar (bold title, muted subtitle, rule),
editor, bottom panel (segmented tabs) and Friday chat. Icons are drawn with a
bold 2.0 stroke. A slim status strip sits under the shell.

**External change detection** — a 1.5s watcher reloads files edited outside the
IDE. If you have unsaved edits in that file, it will **not** clobber them; it
flags a conflict instead.

---

## 5b. Languages

Syntax highlighting is driven by a per-language lexer, picked from the file
extension (or filename, for `Makefile`, `Dockerfile`, `Gemfile`, …):

| Group | Languages |
|---|---|
| Web | JavaScript, TypeScript, JSX/TSX, HTML, Vue, Svelte, CSS/SCSS/Less |
| Systems | C, C++, Rust, Go, Swift |
| JVM / .NET | Java, Kotlin, C# |
| Scripting | Python, Ruby, PHP, Lua, Shell (bash/zsh), Perl, R |
| Data / config | JSON, YAML, TOML, INI, XML, SVG, SQL, Markdown |
| Build | Dockerfile, Makefile, CMake |

Anything else opens as plain text — every file is readable, nothing is refused
except true binaries, which show a guard message instead of garbage.

## 5c. Building and running

The IDE inspects the workspace and offers the right commands automatically.

| Detected | Tasks offered |
|---|---|
| `package.json` | every npm script (`dev`, `build`, `start`, `test`, …) using the right package manager — npm / pnpm / yarn / bun, chosen from the lockfile |
| `manage.py` | Django runserver, migrate |
| `requirements.txt` / `pyproject.toml` | run entry point, pip install, build, pytest |
| `go.mod` | go run / build / test |
| `Cargo.toml` | cargo run / build --release / test |
| `pom.xml`, `build.gradle` | Maven, Gradle (uses `./gradlew` when present) |
| `*.csproj`, `*.sln` | dotnet run / build |
| `Gemfile`, `composer.json` | bundler, composer, PHP dev server |
| `Makefile` | `make` plus each discovered target |
| `CMakeLists.txt` | configure + build |
| `Dockerfile`, `docker-compose.yml` | docker build, compose up |
| `index.html` (no package.json) | static server on :5500 |

**Single files** run directly with `F5`, whatever the language — `.py`, `.js`,
`.ts` (via `tsx`), `.sh`, `.rb`, `.php`, `.lua`, `.go`, `.rs`, `.c`, `.cpp`,
`.java`, `.swift`, `.kt`, `.R`. HTML opens in your browser.

**Web development** — when a dev server starts, the IDE sniffs the URL out of
the output (`http://localhost:5173`, `listening on port 3000`, …), shows it in
the status bar, and opens your browser. Set `app.auto_open_browser = False` to
disable.

| Shortcut | Action |
|---|---|
| `F5` | Run the current file |
| `Ctrl+F5` | Run the project (npm dev / cargo run / …) |
| `Ctrl+Shift+B` | Build the project |
| `Ctrl+Shift+R` | Tasks… (pick from everything detected) |
| `Ctrl+.` | Stop the running process |
| `Ctrl+Shift+V` | Open in browser |

Processes start in their own process group, so **Stop** kills the whole tree —
a dev server and its children die together.

## 5d. Managing files

Right-click anywhere in the Explorer:

| Item | Shortcut | Notes |
|---|---|---|
| New File… | | created next to the clicked item, then opened |
| New Folder… | | nested paths like `src/utils` work |
| Open / Run File | `F5` | files only |
| Reveal in File Explorer | `Shift+Alt+R` | Explorer / Finder / `xdg-open` |
| Open in Integrated Terminal | | points the terminal at that folder |
| Find in Folder… | `Shift+Alt+F` | narrows workspace search to that subtree |
| Cut / Copy / Paste | `Ctrl+X/C/V` | real file moves and copies |
| Duplicate | | auto-names `file copy.py` |
| Copy Path / Copy Relative Path | `Shift+Alt+C` | |
| Rename… | `F2` | |
| Delete | `Del` | confirms first; folders delete recursively |
| Refresh Explorer | | |

`Ctrl+X/C/V` are bound to the tree only, so they never shadow the editor's own
cut/copy/paste.

Open tabs stay correct through all of this: **renaming a file retargets its
tab**, renaming a folder retargets every file open beneath it, and deleting
something closes its tab instead of leaving a phantom buffer.

The **OPEN EDITORS** section has been removed — open files are in the tab strip.

## 5e. Agent file API

Every operation above runs through one sandboxed object, `app.fs`, which is
also the interface an AI agent will use:

```python
app.fs.create_file("src/utils.py", "def helper():\n    pass\n")
app.fs.create_folder("tests")
app.fs.write("README.md", text)      # overwrites
app.fs.read("src/main.py")
app.fs.rename("old.py", "new.py")
app.fs.move("a.py", "src")
app.fs.copy("a.py", dst_dir="backup")
app.fs.delete("scratch")             # recursive for folders
app.fs.list("src")                   # names in one folder
app.fs.tree()                        # all files, workspace-relative
app.fs.exists(p) / app.fs.is_dir(p)
```

Two guarantees:

- **Sandboxed.** Paths resolve against the workspace root and are rejected if
  they escape it — `../`, absolute paths and symlink tricks all raise
  `PermissionError`. Deleting the workspace root is refused.
- **Thread-safe to call.** Disk work happens on the calling thread; the tree
  refresh, quick-open re-index and tab updates are marshalled onto the Qt GUI
  thread. A background agent thread (Friday's AI worker) can call these
  directly; `agent_tools` routes its IDE calls through `_run_on_main`.

## 5f. Viewing images and PDFs

Click any image or PDF in the Explorer and it opens in a viewer tab instead of
as garbled text. The toolbar gives zoom out / percentage / zoom in, **Fit**,
**1:1**, the pixel dimensions, and **Open externally**. Drag to pan,
`Ctrl`+wheel to zoom, wheel to scroll. PDFs also get `◀ page n/N ▶`.

### Images

Qt's image plugins decode PNG, JPEG, GIF, BMP, WebP, ICO, SVG and (with the
plugin) TGA/TIFF directly. When Qt can't read a file (for example a TGA variant
its plugin rejects), the viewer falls back to the IDE's own decoders and shows
the result anyway:

| Tier | Needs | Formats |
|---|---|---|
| Qt image plugins | nothing extra | PNG, JPEG, GIF, BMP, WebP, ICO, SVG, … |
| **Bundled pure-Python decoders** (`ide/media_codecs.py`) | nothing | **JPEG** (baseline), **BMP** (1/4/8/16/24/32-bit), **TGA** (raw + RLE), used when Qt fails |
| Pillow, if installed | `pip install pillow` | image size/info and extra formats |

The status bar shows the pixel size (e.g. `140 x 90 px`). Formats that can't
be decoded at all show a clear message rather than failing silently.

### PDFs

| Situation | Behaviour |
|---|---|
| Qt PDF is available (`PySide6.QtPdf`) | pages render with page navigation and zoom; the toolbar's **Text** button opens the extracted text |
| No PDF renderer | the viewer says so and offers **Show the text**: pure-Python extraction (object parsing, Flate decompression, `Tj`/`TJ` operators) |
| Scanned/image-only PDF and no renderer | says so explicitly instead of showing an empty page |

The extracted text opens in a **read-only** tab named `NAME (text)`, so the
original file can never be overwritten with its own text dump. The status bar
shows `PDF · N pages`.

## 5g. File-type icons

Every row in the Explorer carries an icon drawn to the left of the name.
They are generated at runtime as `PhotoImage` pixels - **no image files, no
icon font, no dependency** - so nothing can go missing on another machine.

| Kind | Icon |
|---|---|
| Source code | document in the language's brand colour with a monogram: `PY`, `JS`, `TS`, `TSX`, `HTM`, `CSS`, `GO`, `RS`, `CPP`, `JAV`, `PHP`, `SQL`… |
| Images | teal document with a mountains-and-sun glyph |
| PDF | red `PDF` document |
| Archives | amber document with a zipper |
| Audio / video | quaver / play triangle |
| Fonts, binaries | `F` / `BIN` |
| Folders | folder with a tab, switching to an open variant when expanded |
| Unknown | grey document with the extension, e.g. `XYZ` |

Around 90 extensions are mapped, plus extension-less names such as
`Dockerfile`, `Makefile`, `Gemfile`, `.gitignore`, `.env` and `LICENSE`.
Anything unmapped still gets a readable icon from its own extension, so the
list never has to be exhaustive.

Monograms use a small built-in pixel font. Letters are variable width -
`N`, `M` and `W` are wider than the rest, because at three pixels they are
indistinguishable from `K`, `H` and `H`. Icons scale with `UI_SCALE` and are
cached per (type, size), so each one is drawn once.

## 5h. Task progress — Friday reports as he works

There is no task card. When you send a request in the Friday chat panel,
Friday posts progress messages into the conversation itself while he
works. Each message is his own narration: what he's doing next and why,
what he noticed, the approach he chose, how he's testing it, and anything
you should know. The actions he actually takes appear under it as live
lines:

```
You    Build me a web calculator

Friday I'll build this as a plain HTML/CSS/JS page — no framework needed.
       Starting with the layout and the button grid.
       │ ✓ Looked over the workspace
       │ ✓ Wrote calculator/index.html — 48 lines
       │ ✓ Wrote calculator/app.js — 61 lines

       Next I'll add tests for the maths. Node isn't on this machine, so
       I'm installing it first.
       │ ✗ Tried running node --version — node isn't installed on this machine
       │ ✓ Installed with brew install node
       │ ✗ Tried testing with npm test — 1 failed, 5 passed

       The failing test is 0.1 + 0.2 showing 0.30000000000000004 — I'll
       round results and test again.
       │ ✓ Wrote calculator/app.js — 64 lines
       │ ✓ Tested with npm test — 6 passed
       │ ◷ Opening it in the browser…

       ### Summary
       - Built: calculator/index.html, style.css, app.js
       - Installed: Node (it wasn't on your machine)
       - Fixed: floating-point display; Verified: npm test — 6 passed …
```

How it works:

- **Narration.** Friday calls `ide_progress_update(message)` in the same
  turn as the actions it describes. With Groq or Mistral, any text the
  model writes beside its tool calls also counts as narration. ACT Script
  runs narrate their thinking ("Here's how I read the task: …") and their
  plan ("My approach: …").
- **Action lines.** Every real tool call shows the moment it starts
  (`◷ Writing app.js…`) and then updates in place to `✓ Wrote app.js — 61
  lines`, or to a red `✗ Tried testing with npm test — 1 failed`. Details
  come from the real output: test tallies, the failing line, a missing
  program. A row of reads collapses into one line. Past 14 lines, the
  oldest fold into "··· N earlier actions".
- **Closing.** The last reply is a formal written summary (`### Summary`:
  built or changed, installed, problems fixed, how it was verified, what
  wasn't, and how to use it). Friday also reads a short spoken version
  aloud, for example: "I've built the calculator and made sure it runs in
  the browser. Node wasn't installed on your machine, so I installed it,
  and I fixed an error along the way. Tell me if you'd like any changes."
  The model writes that line as `{{SPOKEN: …}}`. The tag is never shown.
  It is spoken only when Settings → Permissions → voice replies is on,
  and it waits until Friday is idle. If the IDE is minimized, the usual
  "done" cue plays and the spoken version is read when you restore it.
- **Honest fallbacks.** Every action goes into a work log
  (`agent_tools.ide_turn_facts`). If the model leaves out the summary or
  the spoken line, they're written from that log
  (`compose_ide_work_summary` and `compose_ide_spoken_summary`): files,
  installs, missing programs, checks that failed and later passed, checks
  still failing, and untested work.
- **One request, one log.** A new request starts a fresh log. Replying to
  a question Friday paused on continues the same log, so the final summary
  covers the whole request.

The BUILD STATUS checklist (`ide_report_build_status`) and the YOUR CHOICE
options are unchanged.

## 5i. Frontend skill: how Friday designs and builds a front end

For websites and app screens, Friday follows the `frontend_skill/` folder (in the repo
root, beside `FRONTEND_SKILL.md`). It holds taste-skill (MIT, Leonxlnx) split into separate
skills, plus senior-practice skills for states, feedback, controls, data and delivery.
Everything is organised into three pillars of numbered, compulsory steps:

| Step | Where | What it settles |
|---|---|---|
| 1 | `PROJECT_TYPE.md` | landing page, marketing site, SPA or web app, and which steps apply |
| 2 | `OPERATING_RULES.md` | house rules, the never list, definition of done |
| 3 | `workflow/01_architecture_setup/` | brief and kind, redesign audit, project setup, page plan, section recipes |
| 4 | `workflow/02_content_strategy/` | copy rules, voice, registers, moves, self-edit |
| 5 | `workflow/03_state_and_data/` | state model, data and async, routing and URLs |
| 6 | `appearance/01_design_tokens/` | tokens, colour, typography (dealt) |
| 7 | `appearance/02_layout_geometry/` | grid and edges, the hero, nav and footer |
| 8 | `appearance/03_motion_effects/` | motion system, moments, effects (tech only) |
| 9 | `appearance/04_visual_assets/` | photographs, backgrounds, icons and logos, diagrams |
| 10 | `interface/01_component_states/` | cards and panels, the state matrix |
| 11 | `interface/02_user_feedback/` | feedback patterns, forms and validation |
| 12 | `interface/03_accessibility/` | the accessibility checklist |
| 13 | `interface/04_dynamic_controls/` | interactive controls and the app shell, responsive and touch |
| 14 | `workflow/04_build_and_verify/` | build sequence, performance budget, finish gate |
| 15 | `workflow/05_delivery_hygiene/` | head and SEO, code hygiene, the report |

The heading of every skill file says which project types must do that step. Named looks
(soft high-end, minimalist, brutalist, GPT taste, Stitch, taste v1/v2) sit in
`appearance/05_named_styles/` and load only when you name one, for example "make it
brutalist".

**The flow in the IDE chat:**

1. `ide_get_frontend_skill()` loads the engineering standard plus the INDEX and the
   PROJECT_TYPE selector.
2. Friday picks the project type and writes the project card (type, kind, stack, skipped
   steps). If it can't tell an SPA from a web app, it asks.
3. It loads each skill as it reaches that step (`ide_get_frontend_skill_doc("state
   matrix")`, `("forms")`, `("heroes")`, …).
4. `ide_frontend_deal(kind, trade, has, long_page, project_type)` deals the palettes, type,
   radius and buttons. Landing and marketing pages also get a hero, section parts and
   moments. Friday takes the first of each. Each workspace remembers its deals in
   `.friday/design-history.json`.
5. `ide_frontend_install_kit()` copies the CSS/JS system into `assets/`. Effects are
   included only with `include_effects=True`, on tech pages.
6. Friday builds in layers (structure, system, layout, content, behaviour, polish) and runs
   `ide_frontend_check_page(path, kind, project_type)` after each, fixing every FAIL. It
   then walks the gate (three rounds at most), cleans up, and writes the report.

The engine is `frontend_kit.py`, which uses only the Python standard library. Tests:
`dev_tests/test_frontend_skill_folder.py`.

## 6. Evaluation results

> **Historical:** sections 6–8 record the audit of the earlier Tk IDE. The behaviours
> were carried over to the QML rewrite and are covered by the suites in section 9.
> The rewrite's own log is in `QML_IDE_PLAN.md`.

Automated audit, 29 checks, all passing:

| Area | Checks | Result |
|---|---|---|
| File I/O | open, unicode, binary guard, 4k-line file, missing file | 5/5 |
| Editing | dirty flag, save to disk, clean after save, undo | 4/4 |
| Tabs | new, close | 2/2 |
| Search | find, find-next, replace-all, workspace search | 4/4 |
| Navigation | go-to-line, workspace index, autocomplete | 3/3 |
| Terminal | command, `cd`, failing command | 3/3 |
| Run | F5 produces correct program output | 1/1 |
| Languages | 18 languages highlight correctly | 18/18 |
| Build/run | JS, shell, Python files; web server start/serve/stop | 5/5 |
| Filesystem | create/rename/move/copy/delete, tab retargeting | 20/20 |
| Sandbox | `../`, absolute paths, root deletion all blocked | 5/5 |
| Context menu | menu builds and contains every required item | 4/4 |
| Binary sniffing | 13 formats + 300 random samples | 14/14 |
| Image viewing | 8 formats, zoom, fit, 1:1, big-JPEG preview | 26/26 |
| No-dependency mode | Pillow blocked + all external tools hidden | 17/17 |
| Decoder accuracy | JPEG/BMP/TGA compared against libjpeg/Pillow | exact for BMP+TGA, mean error 0.89/255 for JPEG |
| PDF | page count, metadata, text extraction, rendering | 15/15 |
| File icons | mapping, categories, drawing, caching, tree use | 12/12 |
| View | zoom reset, minimap, themes, opacity, sidebar | 6/6 |
| Safety | external reload, conflict guard, save-all, close protocol | 10/10 |

### Bugs found and fixed during this audit

1. **Quadratic syntax highlighting.** `highlight()` addressed tags with
   character offsets (`"1.0+12345c"`), which Tk resolves by walking the buffer
   — O(n) per tag. A 4,000-line file took **10.3 seconds** to open and froze
   the UI. Now precomputes line starts and emits `line.col` indices, batching
   one `tag_add` per tag type: **0.10s** (~100× faster).
2. **Minimap tag copying.** Duplicated every syntax tag range into the 2px
   preview. Now renders as plain text.
3. **`File ▸ Exit` discarded unsaved work** — it called `destroy()` directly,
   bypassing the save prompt.
4. **No `WM_DELETE_WINDOW` handler** — Alt+F4 / window-manager close silently
   lost unsaved changes.
5. **No external-change detection** — a file edited by an agent or `git
   checkout` would be silently overwritten by the stale buffer on next save.
6. **Weak binary detection** — it required a NUL in the first 256 bytes, so a
   JPEG (and ~37% of random data) opened as garbage text. Now sniffs 8 KB,
   checks magic numbers, and falls back on a control-byte ratio.
7. **Context menu crashed on a missing palette key** (`menu_bg`). The
   functional test only asserted the handler was callable — a screenshot
   caught it. The test now builds and posts the menu and asserts its items.

---

## 7. Known limitations

- **Terminal is not a PTY.** Programs that wait for interactive input
  (`input()`, `sudo` password, `vim`) will hang. Run those in a real terminal.
- **Toolchains must be installed.** The IDE detects and invokes `node`, `go`,
  `cargo`, `mvn`, `docker` and friends, but does not install them; a missing
  tool surfaces as "command not found" in the terminal.
- **Progressive JPEGs are rejected** by the built-in decoder (baseline only).
  They fall through to Pillow or an external converter if available.
- **Animated GIFs show the first frame**; there is no playback.
- **The built-in JPEG decoder is pure python**, so a full-resolution decode of
  a multi-megapixel photo takes a second or two. Install Pillow if you work
  with large images constantly.
- **PDF text extraction is best-effort.** It handles ordinary text PDFs but
  not unusual encodings or scanned pages; install a renderer for fidelity.
- **Highlighting is regex-based, not a parser.** It is fast and good enough
  for reading and writing code, but it will not catch every edge case (e.g.
  JS regex literals vs division, HTML embedded in template strings).
- **Highlighting/minimap disable above 400,000 characters** to stay responsive.
- **Rounded corners are Windows-only** (DWM). X11 has no equivalent without
  XShape masking; the window stays square on Linux.
- **Translucency needs a compositor.** Standard on Windows/macOS; on a bare X
  session without picom/xcompmgr the window renders opaque.
- **Problems / Output / Debug Console panel tabs are decorative** — only
  TERMINAL is wired up.
- **No Git integration.** The Source Control view is a placeholder and the
  `⎇ main` status item is static text.
- **Minimize flickers** — an `overrideredirect` window can't iconify directly,
  so it briefly restores the native frame.

---

## 8. Not yet built

1. **The agent connection itself** — transport to a model, and a chat/diff
   surface in the IDE. The file and theme APIs it needs are now in place.
2. **Not carried over from the reference menu:** "Open in Images Preview"
   (no image viewer), "Add/Remove Folder from Workspace" (single-root
   workspace), "Open Folder Settings" (no settings store) and "Add Folder to
   Chat" (no chat yet).

The theme API is already agent-ready:

```python
app.list_themes()        # ['grey', 'black', 'white']
app.set_theme("black")
app.cycle_theme()
```

---

## 9. Regression suite

```
tests/
  core_test.py            27  file I/O, editing, search, nav, view, safety,
                              languages, the runner
  fs_test.py              38  create/rename/move/copy/delete, sandbox escapes,
                              context menus, tab retargeting
  media_test.py           30  image formats, zoom/fit, PDF pages or text
                              fallback, missing-file handling
  media_nodeps_test.py    16  same, with Pillow/QtPdf blocked and every
                              external tool hidden: the bare-Python path
  icons_test.py           12  file-type icon mapping, folder open/close glyphs
  empty_test.py           29  empty state, create, rename (incl. tab Rename…)
  dialog_test.py          18  prompts driven by real keystrokes, name validation
  design_test.py          26  design system: palette, spacing, components
  guides_test.py          18  explorer indent guides, active-guide highlight
  shortcut_fixes_test.py  15  shortcut chords, Quick Open toggle, undo/redo
  debug_panels_test.py    34  Problems / Output / Debug Console, a real bdb session,
                              rescans queued (never dropped) during a running scan
  chat_mic_test.py        15  chat composer caret/glow, mic record -> transcript
  _qt.py                      shared harness: one QML IDE per suite, chk/pump/wait_for
  _fixtures.py                workspace, image and PDF builders
  run_all.py                  runs every suite, prints one table
```

Each suite builds its own throwaway workspace under the system temp
directory and deletes it afterwards, so the suites are order-independent and
repeatable. **The fixtures themselves need no third-party packages**:
PNG/BMP/TGA/PPM are written by pure-Python encoders in `_fixtures.py`.

```bash
python3 tests/run_all.py            # 278 checks

# headless:
Xvfb :99 -screen 0 1600x1000x24 &
DISPLAY=:99 python3 tests/run_all.py
```

```
suite                               pass  fail   status
core, languages, runner               27     0   ok
filesystem, sandbox, menu             38     0   ok
images and PDFs                       30     0   ok
bare-python fallbacks                 16     0   ok
file-type icons                       12     0   ok
empty state, create, rename           29     0   ok
dialogs (real keystrokes)             18     0   ok
design system                         26     0   ok
explorer indent guides                18     0   ok
shortcut + dialog fixes               15     0   ok
problems/output/debug tabs            34     0   ok
IDE chat voice input                  15     0   ok
TOTAL                                278     0
```

The table prints a short hash of each test file. If two machines disagree on
the number of checks, compare those hashes first; it's almost always a
stale copy rather than a real difference.

`run_all.py` exits non-zero on any failure, so it drops straight into CI.

## 10. Tunable constants

```python
# ide/friday_ide/core.py
EDITOR_FONT_SIZE = 12          # code editor 100% baseline, points
DEFAULT_ZOOM = 0.75            # editor opens at 75%; Ctrl+0 returns here
DEFAULT_THEME = "grey"         # grey | black | white
MAX_HIGHLIGHT_CHARS = 400_000  # skip syntax colouring above this
MAX_MINIMAP_CHARS = 400_000    # skip the minimap preview above this

# elsewhere in ide/friday_ide/
ANIM_MS = 220                  # window_ops.py: open/close/minimize animation
MAX_TREE_ROWS = 5000           # explorer.py: rows shown in the file tree
MAX_LINES = 5000               # runner.py: lines kept per terminal/output log
MAX_SEARCH_HITS = 2000         # search_ops.py: workspace search cap
MAX_PROGRESS_LINES = 14        # chat_ops.py: action lines per progress message
```
