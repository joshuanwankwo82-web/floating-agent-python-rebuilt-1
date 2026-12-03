"""IDEApp: the QML IDE's controller (a QObject living on the Qt GUI thread).

One IDEApp = one IDE window (ide/qml/Main.qml). Python owns all state --
buffers, workspace, tasks, terminal -- and QML is a view over it:

    ide.state.<key>       plain values (title, sidebarVisible, fontPt, ...)
    ide.colors.<key>      the live palette (core.C), re-emitted on theme change
    ide.call(name, args)  run a controller method from QML
    tabsModel / treeModel / ... list models (ide/models.py)

Every public method (open_file, save_file, run_file, ...) must run on the
GUI thread; agent_tools marshals there. `after(ms, fn)` is safe from any
thread.
"""
import os
import sys
import threading

from PySide6.QtCore import (QCoreApplication, QObject, QRect, Qt, QTimer, QUrl, Property, Signal,
                            Slot)

from . import core
from .core import C, APP_NAME, WorkspaceFS
from .menus import menu_model, shortcut_list, lookup as menu_lookup
from .models import RowsModel
from .editor_ops import EditorMixin
from .explorer import ExplorerMixin
from .runner import RunMixin
from .search_ops import SearchMixin
from .chat_ops import ChatMixin
from .window_ops import WindowMixin
from .git_ops import GitMixin

_QML_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")

# Destroyed IDEApps waiting for their QML engine to finish dying. The engine
# is deleted later (deleteLater), and until then its bindings can still read
# the "ide"/model context properties. If Python freed the controller first
# (last reference dropped, e.g. Agent Mode off, a finished test), QML would
# wrap a deleted QObject -> segfault in QV4::QObjectWrapper::wrap.
_DYING = set()

# Keys QML may read from ide.state (documented defaults).
_DEFAULT_STATE = {
    "title": APP_NAME, "rootDir": "", "workspaceName": "", "noFolder": False,
    "currentIndex": -1, "currentKind": "", "mediaKind": "", "mediaPath": "",
    "mediaUrl": "", "modelPath": "", "modelUrl": "",
    "agentStatus": "", "agentKind": "", "monoFamily": "monospace",
    "uiFamily": "sans-serif",
    "readOnly": False, "crumb": "", "lang": "", "langId": "",
    "statusPos": "", "statusLang": "", "statusEnc": "",
    "sidebarVisible": True, "sidebarMode": "explorer", "panelVisible": False,
    "panelMaximized": False, "panelTab": "terminal",
    "minimapVisible": True, "chatVisible": False,
    "fontPt": core.zoomed_pt(core.DEFAULT_ZOOM), "zoom": core.DEFAULT_ZOOM,
    "opacity": core.DEFAULT_OPACITY, "topmost": False, "maximized": False,
    "theme": core.DEFAULT_THEME, "emptyHint": core.EMPTY_HINT,
    "agentControlled": False, "glowThickness": 1,
    "activePanel": False, "fridayState": "idle", "fridayError": False,
    "panelStatus": "normal", "borderColor": "", "alive": True, "toast": "", "historyCount": 0,
}


_MONO_FONTS = ("JetBrains Mono", "Cascadia Code", "Consolas", "SF Mono",
               "Menlo", "DejaVu Sans Mono", "Liberation Mono", "Monospace")
_UI_FONTS = ("Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", "Ubuntu",
             "Cantarell", "DejaVu Sans", "Sans Serif")


def _pick_font(names):
    from PySide6.QtGui import QFontDatabase
    have = set(QFontDatabase.families())
    for n in names:
        if n in have:
            return n
    return names[-1]


_WEBENGINE = {"tried": False, "ok": False}


def ensure_webengine():
    """Initialize Qt WebEngine ONCE, BEFORE a QApplication exists, so the
    IDE's 3D viewer pane (GLB/FBX through the bundled three.js page) can
    exist. Returns True when usable; False leaves the IDE unaffected (the
    pane then explains what's missing). Mirrors friday_browser's init."""
    if _WEBENGINE["tried"]:
        return _WEBENGINE["ok"]
    _WEBENGINE["tried"] = True
    try:
        import qt_panel_bridge as _bridge
        _bridge.prepare_qt_libraries()
        os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
        from PySide6.QtWebEngineQuick import QtWebEngineQuick
        QtWebEngineQuick.initialize()
        _WEBENGINE["ok"] = True
    except Exception as exc:  # noqa: BLE001
        print(f"[IDE] 3D viewer: Qt WebEngine isn't available ({exc})")
    return _WEBENGINE["ok"]


def enable_webengine_file_access():
    """After the QApplication exists: let the local viewer page read local
    model files (three.js loads GLB/FBX via XHR from a file:// page).
    Default-profile scoped; harmless for the browser panel (remote pages
    still cannot touch local files)."""
    try:
        from PySide6.QtWebEngineCore import (QWebEngineProfile,  # noqa: F401
                                             QWebEngineSettings)
        s = QWebEngineProfile.defaultProfile().settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.
                       LocalContentCanAccessFileUrls, True)
        _WEBENGINE["ok"] = True
    except Exception:  # noqa: BLE001
        pass
    return _WEBENGINE["ok"]


def _qt_app():
    """Friday's running Qt app, or (standalone `python ide.py`) a new one."""
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance()
    if app is None:
        ensure_webengine()                     # BEFORE the QApplication
        import qt_panel_bridge as bridge
        bridge.prepare_qt_libraries()
        from PySide6.QtWidgets import QApplication
        app = QApplication(sys.argv[:1])
        app.setApplicationName(APP_NAME)
        app.setQuitOnLastWindowClosed(True)
    enable_webengine_file_access()             # after the app exists
    return app


class IDEApp(GitMixin, WindowMixin, ChatMixin, SearchMixin, EditorMixin, ExplorerMixin, RunMixin, QObject):
    stateChanged = Signal()
    colorsChanged = Signal()
    # QML-side requests (the window opens dialogs / moves focus)
    dialogRequested = Signal(str, "QVariantMap")   # kind, payload
    focusEditorRequested = Signal()
    editorCommand = Signal(str, "QVariantList")    # name, args (QML-only ops)

    _instances = []

    def __init__(self, start_dir=None, agent_controlled=False,
                 agent_host=None, initial_bounds=None, show_chat=None):
        QObject.__init__(self)
        self._qapp = _qt_app()
        self._gui_thread = threading.current_thread()
        self._st = dict(_DEFAULT_STATE)
        self._alive = True
        self._agent_host = agent_host
        self.agent_controlled = bool(agent_controlled)
        self._initial_bounds = tuple(initial_bounds) if initial_bounds else None
        self.root_dir = os.path.abspath(start_dir or os.getcwd())
        self.term_cwd = self.root_dir
        self.workspace_files = []
        self._workspace_label = None
        self.buffers = []
        self.current = -1
        self.untitled_n = 0
        self._pending_agent_writes = {}
        self.fs = WorkspaceFS(self)
        self.task_proc = None
        self.server_url = None
        self.auto_open_browser = True
        self._pill = None
        self._workspace_hidden = False
        self._workspace_minimizing = False
        self._agent_restore_notify = None
        self._panel_status = "normal"
        self._focus_callbacks = []
        self._close_callbacks = []
        self._close_prompt_open = False
        self._win = None
        self.sidebar_visible = True
        self._st["borderColor"] = C["border_hi"]

        self.tabs = RowsModel(["name", "path", "modified", "kind", "tint",
                               "mono", "conflict"], self)
        self.tree = RowsModel(["name", "path", "depth", "isDir", "expanded",
                               "tint", "mono", "badge", "agent", "guideHi"], self)
        self.menus = menu_model()
        self._colors = dict(C)
        self._theme_listener = None

        self._more_models = {}
        self._stop_hooks = []
        EditorMixin._init_editor(self)
        ExplorerMixin._init_explorer(self)
        RunMixin._init_runner(self)
        SearchMixin._init_search(self)
        ChatMixin._init_chat(self)
        WindowMixin._init_window_ops(self)
        GitMixin._init_git(self)

        if show_chat is not None and self.chat_panel is not None:
            self._set(chatVisible=bool(show_chat))
        elif show_chat:
            self.toggle_chat()
        self._set(monoFamily=_pick_font(_MONO_FONTS),
                  uiFamily=_pick_font(_UI_FONTS))
        self._set(agentControlled=self.agent_controlled,
                  glowThickness=4 if self.agent_controlled else 1,
                  theme=core.active_theme())
        self._build_window()
        self._watch_theme()
        self.set_root(self.root_dir)
        self._start_watcher()
        IDEApp._instances.append(self)
        if os.environ.get("IDE_DEMO") and not self.agent_controlled:
            self.run_later(300, self._plant_demo)

    # ------------------------------------------------------------------
    # QML surface
    # ------------------------------------------------------------------
    def _get_state(self):
        return self._st

    state = Property("QVariantMap", _get_state, notify=stateChanged)

    def _get_colors(self):
        return self._colors

    colors = Property("QVariantMap", _get_colors, notify=colorsChanged)

    def _set(self, **values):
        changed = False
        for k, v in values.items():
            if self._st.get(k) != v:
                self._st[k] = v
                changed = True
        if changed:
            self.stateChanged.emit()

    @Slot(str, "QVariantList", result="QVariant")
    def call(self, name, args):
        """QML -> controller. Only public names and known underscore helpers."""
        if name.startswith("__"):
            return None
        fn = getattr(self, name, None)
        if not callable(fn):
            self.toast(f"{name} isn't available")
            return None
        try:
            result = fn(*list(args or []))
        except Exception as exc:  # noqa: BLE001
            print(f"[IDE] {name}: {exc}", file=sys.stderr)
            self.toast(f"{name}: {exc}")
            return None
        return result if isinstance(result, (str, int, float, bool, list, dict,
                                             type(None))) else None

    @Slot(str)
    def invoke_menu(self, key):
        found = menu_lookup(key)
        if not found:
            return
        name, args = found
        args = tuple(self.root_dir if a == "@root" else a for a in args)
        self.call(name, list(args))

    @Slot(str, "QVariant")
    def dialogResult(self, kind, value):
        """QML dialogs answer here (see _ask)."""
        cb = self._dialog_callbacks.pop(kind, None)
        if cb is not None:
            try:
                cb(value)
            except Exception as exc:  # noqa: BLE001
                print(f"[IDE] dialog {kind}: {exc}", file=sys.stderr)

    def _ask(self, kind, callback=None, **payload):
        """Open a QML dialog; callback(value) gets the answer (None = cancel)."""
        if callback is not None:
            self._dialog_callbacks[kind] = callback
        self.dialogRequested.emit(kind, payload)

    def toast(self, text):
        self._set(toast="")
        self._set(toast=str(text))

    def message(self, title, text, level="info"):
        """messagebox replacement: a non-blocking in-window notice."""
        self._ask("message", None, title=title, text=text, level=level)

    # ------------------------------------------------------------------
    # window
    # ------------------------------------------------------------------
    def _build_window(self):
        from PySide6.QtQml import QQmlApplicationEngine
        import qt_panel_bridge as bridge
        bridge.ensure_style()
        self._dialog_callbacks = {}
        self.engine = QQmlApplicationEngine()
        ctx = self.engine.rootContext()
        ctx.setContextProperty("ide", self)
        ctx.setContextProperty("tabsModel", self.tabs)
        ctx.setContextProperty("treeModel", self.tree)
        ctx.setContextProperty("menuModel", self.menus)
        ctx.setContextProperty("shortcutModel", shortcut_list())
        for name, model in self._extra_models().items():
            ctx.setContextProperty(name, model)
        self.engine.load(QUrl.fromLocalFile(os.path.join(_QML_DIR, "Main.qml")))
        roots = self.engine.rootObjects()
        if not roots:
            raise RuntimeError("The IDE window failed to load (see QML errors above).")
        self._win = roots[0]
        self._place_window()
        self._win.activeChanged.connect(self._on_active_changed)
        self._wire_window_ops()
        # Shown the way the Chat panel shows itself: the window is placed at
        # its final size first, then the QML content fades and scales in.
        self.reveal_window()

    def _on_active_changed(self):
        if self._alive and self._win.isActive():
            for fn in list(self._focus_callbacks):
                try:
                    fn(self)
                except Exception:  # noqa: BLE001
                    pass

    def _extra_models(self):
        """Models added by the mixins: {context name: model}."""
        return self._more_models

    def _screen_physical(self):
        """(x, y, w, h) of the primary screen in physical px (what Friday's
        panel placement uses)."""
        from PySide6.QtGui import QGuiApplication
        scr = QGuiApplication.primaryScreen()
        g, dpr = scr.geometry(), scr.devicePixelRatio()
        return (int(g.x()), int(g.y()), int(round(g.width() * dpr)),
                int(round(g.height() * dpr)))

    def _place_window(self):
        """Explicit bounds win; else Friday's measured agent layout (fractions
        of the screen, see core.compute_agent_controlled_bounds); else a
        centred standalone window. _final_geom keeps the physical rect."""
        import qt_panel_bridge as bridge
        sx, sy, sw, sh = self._screen_physical()
        if self._initial_bounds:
            phys = tuple(int(v) for v in self._initial_bounds)
        elif self.agent_controlled:
            x, y, w, h = core.compute_agent_controlled_bounds(sw, sh)
            phys = (sx + x, sy + y, w, h)
        else:
            from PySide6.QtGui import QGuiApplication
            dpr = QGuiApplication.primaryScreen().devicePixelRatio()
            w = min(int(sw * 0.94), int(1680 * dpr))
            h = min(int(sh * 0.94), int(1050 * dpr))
            phys = (sx + (sw - w) // 2, sy + (sh - h) // 2, w, h)
        self._final_geom = phys
        rect = bridge.to_logical(*phys)
        self._win.setGeometry(QRect(*[int(v) for v in rect]))
        self._win.setMinimumWidth(900)
        self._win.setMinimumHeight(560)

    def _shutdown(self):
        if not self._alive:
            return
        self._alive = False
        self._st["alive"] = False      # Main.qml onClosing: let this close through
        self._anim_token = getattr(self, "_anim_token", 0) + 1   # drop any
        self._anim, self._anim_done = None, None                 # pending animation callback
        self._stop_background()
        if self._theme_listener is not None:
            try:
                import friday_theme
                friday_theme.remove_listener(self._theme_listener)
            except Exception:  # noqa: BLE001
                pass
        if self in IDEApp._instances:
            IDEApp._instances.remove(self)
        for cb in list(self._close_callbacks):
            try:
                cb()
            except Exception:  # noqa: BLE001
                pass
        host = self._agent_host
        if host is not None:
            try:
                host.on_ide_closed(self)
            except TypeError:
                try:
                    host.on_ide_closed()
                except Exception:  # noqa: BLE001
                    pass
            except Exception:  # noqa: BLE001
                pass

    def _stop_background(self):
        """Stop timers/processes (later mixins extend this)."""
        try:
            self._watch_timer.stop()
        except Exception:  # noqa: BLE001
            pass
        for fn in getattr(self, "_stop_hooks", ()):
            try:
                fn()
            except Exception:  # noqa: BLE001
                pass

    # ---- window API (Qt-native; Friday's agent tools use these) ---------
    py = sys.executable          # interpreter used for Run / tasks

    def run_later(self, ms, fn=None, *args):
        """Run fn on the GUI thread after `ms` ms. Safe from any thread."""
        if fn is None:
            return None
        call = (lambda: fn(*args)) if args else fn
        if threading.current_thread() is self._gui_thread:
            QTimer.singleShot(int(ms), self, call)
        else:
            import qt_panel_bridge as bridge
            if ms:
                bridge.post(lambda: QTimer.singleShot(int(ms), self, call))
            else:
                bridge.post(call)
        return None

    def process_events(self):
        """Flush pending GUI events (GUI thread only; tests and scripts)."""
        if threading.current_thread() is self._gui_thread:
            QCoreApplication.processEvents()

    def run(self):
        """Standalone runs: spin the Qt loop until this window closes."""
        from PySide6.QtCore import QEventLoop
        if not self._alive:
            return
        loop = QEventLoop()
        self._close_callbacks.append(loop.quit)
        loop.exec()

    def is_alive(self):
        return self._alive

    def is_window_visible(self):
        return self._alive and bool(self._win.isVisible())

    def window_rect(self):
        """(x, y, width, height) of the window in Qt logical px."""
        g = self._win.geometry()
        return (g.x(), g.y(), g.width(), g.height())

    def screen_size(self):
        """(width, height) of the primary screen in physical px."""
        return self._screen_physical()[2:]

    def title(self, text=None):
        if text is None:
            return self._st["title"]
        self._set(title=text)
        if getattr(self, "_win", None) is not None:
            self._win.setTitle(text)
        return text

    def raise_window(self, focus=True):
        """Bring the window to the front (and give it focus)."""
        if self._alive:
            self._win.raise_()
            if focus:
                self._win.requestActivate()

    def show_window(self):
        """Show a hidden window again at once (reveal_window animates)."""
        if self._alive:
            self._cancel_anim()
            self._win.setProperty("visible", True)
            self._win.raise_()

    def hide_window(self):
        if self._alive:
            self._win.setProperty("visible", False)

    def on_closed(self, fn):
        """Call fn(app) once, when this window closes for good."""
        self._close_callbacks.append(lambda: fn(self))

    def on_focus(self, fn):
        """Call fn(app) every time this window gains focus."""
        self._focus_callbacks.append(fn)

    def destroy(self):
        if not self._alive:
            return
        self._shutdown()
        try:
            self._win.close()
            engine = self.engine
            _DYING.add(self)            # outlive the engine (see _DYING)
            engine.destroyed.connect(lambda *_a, me=self: _DYING.discard(me))
            engine.deleteLater()
        except Exception:  # noqa: BLE001
            _DYING.discard(self)

    def close_window(self, animate=True):
        """Close (asks about unsaved edits first). The title bar's X and
        Alt+F4 fade the window out like the Chat panel before it goes;
        animate=False closes at once (Friday closing a workspace group)."""
        dirty = [b["name"] for b in self.buffers if b.get("modified")]
        finish = self._close_animated if animate else self.destroy
        if not dirty:
            finish()
            return

        def answer(choice):
            self._close_prompt_open = False
            if choice == "save":
                # untitled tabs go through Save As; a cancel keeps the window
                self.save_all_then(lambda ok: ok and finish())
            elif choice == "discard":
                finish()
        self._close_prompt_open = True
        self.raise_window(focus=False)
        self._ask("unsaved", answer, names=dirty)

    def _close_animated(self):
        if not self._alive:
            return
        if self._anim == "close":
            return
        self._play("close", self.destroy)

    _human_requested_close = close_window

    def resize_to_bounds(self, x, y, w, h):
        """Move/resize to a physical-px rect (Friday's panel placement).
        Cancels any in-flight hide animation first -- its stale
        'hidden -> pill' callback must never fire after a restore. A
        window tucked into a pill only has its bounds updated; a hidden
        one is placed first and then revealed with the open animation."""
        import qt_panel_bridge as bridge
        if not self._alive:
            return
        self._cancel_anim()
        rect = QRect(*[int(v) for v in bridge.to_logical(x, y, w, h)])
        if self._pill is not None or self._workspace_hidden:
            self._pre_minimize_geom = (int(x), int(y), int(w), int(h))
            return
        self._workspace_minimizing = False
        was_hidden = not self._win.isVisible()
        self._win.setOpacity(self._st.get("opacity", 1.0))
        if self._st.get("maximized") or self._win.windowState() != Qt.WindowNoState:
            self._win.showNormal()
        self._win.setGeometry(rect)
        self._set(maximized=False)
        if was_hidden:
            self.reveal_window()

    def toggle_maximize(self):
        if self._st["maximized"]:
            self._win.showNormal()
            self._set(maximized=False)
        else:
            self._win.showMaximized()
            self._set(maximized=True)

    def toggle_topmost(self):
        from PySide6.QtCore import Qt
        on = not self._st["topmost"]
        flags = self._win.flags()
        flags = (flags | Qt.WindowStaysOnTopHint) if on else (flags & ~Qt.WindowStaysOnTopHint)
        self._win.setFlags(flags)
        self._set(topmost=on)
        self._win.show()

    @property
    def opacity(self):
        return self._st["opacity"]

    def fade(self, delta):
        value = max(0.45, min(1.0, round(self._st["opacity"] + float(delta), 2)))
        self._set(opacity=value)
        self._win.setOpacity(value)
        return value

    def set_opacity(self, value):
        return self.fade(float(value) - self._st["opacity"])

    # ------------------------------------------------------------------
    # theme
    # ------------------------------------------------------------------
    def _watch_theme(self):
        try:
            import friday_theme
        except Exception:  # noqa: BLE001
            return

        def on_change(name, source):
            if source is self:
                return
            self.run_later(0, lambda: self._apply_theme(name))
        self._theme_listener = on_change
        friday_theme.add_listener(on_change)

    def _apply_theme(self, name):
        core.apply_palette(name)
        self._colors = dict(C)
        self._set(theme=core.active_theme())
        self._refresh_border()
        self.colorsChanged.emit()
        hl = getattr(self, "highlighter", None)
        if hl is not None:
            hl.refresh_palette()

    def set_theme(self, name):
        name = (name or "").lower()
        if name not in core.THEMES:
            return core.active_theme()
        self._apply_theme(name)
        try:
            import friday_theme
            friday_theme.set_theme(name, source=self)
        except Exception:  # noqa: BLE001
            pass
        return name

    def cycle_theme(self):
        names = list(core.THEMES)
        cur = core.active_theme()
        return self.set_theme(names[(names.index(cur) + 1) % len(names)]
                              if cur in names else names[0])

    # ------------------------------------------------------------------
    # layout toggles
    # ------------------------------------------------------------------
    def toggle_sidebar(self):
        self.sidebar_visible = not self._st["sidebarVisible"]
        self._set(sidebarVisible=self.sidebar_visible)

    def show_sidebar_mode(self, mode):
        self.sidebar_visible = True
        self._set(sidebarMode=mode, sidebarVisible=True)
        if mode == "explorer":
            self.refresh_explorer()
        hook = getattr(self, f"_on_show_{mode}", None)
        if callable(hook):
            hook()

    def toggle_panel(self, tab=None):
        if tab and (not self._st["panelVisible"] or tab != self._st["panelTab"]):
            self._set(panelVisible=True, panelTab=tab)
            return True
        self._set(panelVisible=not self._st["panelVisible"])
        return self._st["panelVisible"]

    # read-only conveniences used by agent tools and tests
    @property
    def panel_visible(self):
        return bool(self._st["panelVisible"])

    @property
    def _topmost(self):
        return bool(self._st["topmost"])

    @property
    def theme_name(self):
        return core.active_theme()

    @property
    def font_size(self):
        return self._st["fontPt"]

    def show_panel(self, tab="terminal"):
        self._set(panelVisible=True, panelTab=tab)

    def toggle_minimap(self):
        self._set(minimapVisible=not self._st["minimapVisible"])

    def set_chat_width(self, w):
        self._set(panelW=max(280, min(640, int(w))))

    def zoom(self, step):
        z = self._st["zoom"]
        z = max(0.5, min(3.0, round(z + 0.1 * (1 if step > 0 else -1), 2)))
        self._set(zoom=z, fontPt=core.zoomed_pt(z))
        return z

    def reset_zoom(self):
        z = core.DEFAULT_ZOOM
        self._set(zoom=z, fontPt=core.zoomed_pt(z))

    # ------------------------------------------------------------------
    # agent visuals (glow / status) -- the pill lives in a later mixin
    # ------------------------------------------------------------------
    _GLOW_BUSY = "#3b82f6"
    _GLOW_OK = "#2ecc71"
    _GLOW_ERR = "#e74c3c"

    @property
    def _GLOW_IDLE(self):
        return C["border_hi"]

    def status_border_color(self):
        """The window border's colour right now (the QML frame paints this):
        Friday's live state wins; otherwise orange while this workspace is
        working/waiting; otherwise the accent when it's the active panel."""
        st = self._st
        state = st.get("fridayState") or "idle"
        if state == "responding" and st.get("fridayError"):
            return self._GLOW_ERR
        if state in ("listening", "loading"):
            return self._GLOW_BUSY
        if state == "responding":
            return self._GLOW_OK
        if st.get("panelStatus") in ("working", "waiting"):
            return C["warn"]
        if st.get("activePanel"):
            return C["accent"]
        return self._GLOW_IDLE

    def _refresh_border(self):
        self._set(borderColor=self.status_border_color())

    def set_active_panel(self, active):
        self._set(activePanel=bool(active))
        self._refresh_border()

    def set_friday_status(self, state, is_error=False):
        self._set(fridayState=state or "idle", fridayError=bool(is_error))
        self._refresh_border()

    def set_panel_status(self, status):
        self._panel_status = status
        self._set(panelStatus=status or "normal")
        self._refresh_border()
        pill = self._pill
        if pill is not None:
            try:
                pill.set_status(status)
            except Exception:  # noqa: BLE001
                pass
        host = self._agent_host
        if host is not None:
            try:
                host.refresh_workspace_group()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------
    # titles
    # ------------------------------------------------------------------
    _PLACEHOLDER_WORKSPACE_PREFIX = "friday-empty-"

    def workspace_display_name(self):
        if self._workspace_label:
            return self._workspace_label
        name = os.path.basename(self.root_dir)
        if name.startswith(self._PLACEHOLDER_WORKSPACE_PREFIX):
            return "Open Folder or Create New Workspace"
        return name

    def _is_placeholder_workspace(self):
        return os.path.basename(self.root_dir).startswith(
            self._PLACEHOLDER_WORKSPACE_PREFIX)

    def _placeholder_workspace_is_empty(self):
        if not self._is_placeholder_workspace():
            return False
        try:
            return not os.listdir(self.root_dir)
        except OSError:
            return False

    def _refresh_title(self):
        buf = self.current_buffer()
        name = buf["name"] if buf else ""
        dot = "● " if buf and buf.get("modified") else ""
        folder = self.workspace_display_name()
        self.title(f"{dot}{name} — {folder} — {APP_NAME}" if name else
                   f"{folder} — {APP_NAME}")
        self._set(workspaceName=folder)

    # ------------------------------------------------------------------
    # dialogs that later phases flesh out
    # ------------------------------------------------------------------
    def open_file_dialog(self):
        self._ask("openFile", lambda p: p and self.open_file(p),
                  folder=self.root_dir)

    def open_folder_dialog(self):
        self._ask("openFolder", lambda d: d and self.set_root(d),
                  folder=self.root_dir)

    def show_about(self):
        self.message("About", f"{APP_NAME} — Friday's code editor.\n"
                     "Built with Qt Quick.")

    def _plant_demo(self):
        """IDE_DEMO=1: open a sample file so screenshots aren't empty."""
        for name in ("README.md", "main.py", "app.py"):
            p = os.path.join(self.root_dir, name)
            if os.path.isfile(p):
                self.open_file(p)
                return
