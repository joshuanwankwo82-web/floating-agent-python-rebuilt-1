"""Terminal, tasks, Problems, Output and the debugger for IDEApp.

Processes run on worker threads; their output goes through a queue that
a GUI-thread timer drains into the list models (terminalModel,
outputModel, debugModel, problemsModel), so nothing touches Qt off the
GUI thread. One interactive shell command
at a time (`cd`/`clear` built in), one task (run/build/serve) at a time,
dev-server URLs detected and opened in Friday's Browser.
"""
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QTimer

from .core import detect_file_task, detect_project_tasks, find_url
from .models import RowsModel

MAX_LINES = 5000
OUTPUT_CHANNELS = ("Run", "Diagnostics", "Debug", "Friday")


def _popen_kwargs(new_group=False):
    kw = {}
    if os.name == "posix":
        if new_group:
            kw["start_new_session"] = True
    else:
        flags = 0x08000000                       # CREATE_NO_WINDOW
        if new_group:
            flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        kw["creationflags"] = flags
    return kw


class _Lines:
    """Line buffer behind a RowsModel ({text, tag}); merges partial lines."""

    def __init__(self, model):
        self.model = model
        self.lines = []          # [[text, tag]]
        self.open = False        # last line has no newline yet

    def write(self, text, tag=""):
        if not text:
            return
        parts = text.split("\n")
        if self.open and self.lines:
            self.lines[-1][0] += parts[0]
            self.model.update(len(self.lines) - 1, text=self.lines[-1][0])
            parts = parts[1:]
        if parts and parts[-1] == "":
            parts = parts[:-1]
        for part in parts:
            self.lines.append([part, tag])
            self.model.append({"text": part, "tag": tag})
        self.open = not text.endswith("\n")
        overflow = len(self.lines) - MAX_LINES
        if overflow > 0:
            del self.lines[:overflow]
            self.model.remove(0, overflow)

    def clear(self):
        self.lines = []
        self.open = False
        self.model.clear()

    def text(self):
        return "\n".join(t for t, _ in self.lines)


class RunMixin:
    def _init_runner(self):
        self.terminalModel = RowsModel(["text", "tag"], self)
        self.outputModel = RowsModel(["text", "tag"], self)
        self.debugModel = RowsModel(["text", "tag"], self)
        self.problemsModel = RowsModel(["kind", "path", "name", "line", "col",
                                        "severity", "message", "code", "count"], self)
        self.callStackModel = RowsModel(["file", "name", "line", "func"], self)
        self.variablesModel = RowsModel(["name", "value"], self)
        self.tasksModel = RowsModel(["label", "cmd", "kind", "cwd"], self)
        self.breakpointsModel = RowsModel(["path", "name", "line"], self)
        self._more_models.update({
            "terminalModel": self.terminalModel, "outputModel": self.outputModel,
            "debugModel": self.debugModel, "problemsModel": self.problemsModel,
            "callStackModel": self.callStackModel, "variablesModel": self.variablesModel,
            "tasksModel": self.tasksModel,
            "breakpointsModel": self.breakpointsModel})
        self._term = _Lines(self.terminalModel)
        self._dbg = _Lines(self.debugModel)
        self._out = _Lines(self.outputModel)
        self.output_log = {ch: [] for ch in OUTPUT_CHANNELS}
        self._out_channel = "Run"
        self._q = queue.Queue()
        self.term_proc = None
        self.history = []
        self._task_url_opened = False
        self.breakpoints = {}
        self.debug = None
        self.debug_state = ("idle", "")
        self.debug_paused_loc = None
        self.problems = {}
        self.problems_backend = ""
        self._diag_busy = False
        self._diag_again = False
        self._diag_started = 0.0        # monotonic start of the running scan
        self._diag_file_stamp = {}      # path -> monotonic time of its last lint
        self._pump = QTimer(self)
        self._pump.setInterval(40)
        self._pump.timeout.connect(self._drain)
        self._pump.start()
        self._stop_hooks.append(self._stop_all_processes)
        self._set(termCwd=self.root_dir, outputChannel="Run",
                  outputChannels=list(OUTPUT_CHANNELS), debugState="idle",
                  debugDetail="", taskLabel="", serverUrl="", errorCount=0,
                  warningCount=0, problemsBackend="", termBusy=False,
                  gitBranch="", pausedPath="", pausedLine=0, bpVersion=0)
        QTimer.singleShot(900, self.rescan_problems)

    # ------------------------------------------------------------------
    # queue -> models (GUI thread)
    # ------------------------------------------------------------------
    def _post(self, kind, *payload):
        """Any thread: queue an event for the GUI thread."""
        self._q.put((kind, payload))

    def _drain(self):
        for _ in range(400):
            try:
                kind, payload = self._q.get_nowait()
            except queue.Empty:
                break
            try:
                self._handle(kind, payload)
            except Exception as exc:  # noqa: BLE001
                print(f"[IDE] {kind}: {exc}", file=sys.stderr)

    def _handle(self, kind, payload):
        if kind == "term":
            self._term.write(*payload)
        elif kind == "out":
            channel, text = payload
            buf = self.output_log.setdefault(channel, [])
            buf.append(text)
            del buf[:-800]
            if channel == self._out_channel:
                self._out.write(text)
        elif kind == "call":
            payload[0]()
        elif kind == "diag":
            self._on_diag(*payload)
        elif kind == "debug":
            kind_, data, *src = payload
            if src and src[0] is not None and src[0] is not self.debug:
                return            # from a session that was stopped / replaced
            self._on_debug_event(kind_, data)

    # ------------------------------------------------------------------
    # terminal
    # ------------------------------------------------------------------
    def terminal_write(self, text, tag=""):
        self._post("term", text, tag)

    def terminal_note(self, text):
        self.terminal_write(text + "\n", "info")

    def panel_error(self, msg):
        self.show_panel("terminal")
        self.terminal_write(str(msg) + "\n", "err")
        return None

    def clear_terminal(self):
        self._term.clear()

    def clear_panel(self, tab=None):
        tab = tab or self._st.get("panelTab")
        if tab == "terminal":
            self.clear_terminal()
        elif tab == "output":
            self.output_log[self._out_channel] = []
            self._out.clear()
        elif tab == "debug":
            self._dbg.clear()
        elif tab == "problems":
            self.rescan_problems()

    # agent_tools calls ide.panel.clear()
    @property
    def panel(self):
        app = self

        class _PanelShim:
            def clear(self):
                app.clear_terminal()

            def write(self, text, tag=None):
                app.terminal_write(text, tag or "")
        return _PanelShim()

    def toggle_panel_maximized(self):
        self._set(panelMaximized=not self._st["panelMaximized"], panelVisible=True)

    def history_item(self, index):
        if 0 <= int(index) < len(self.history):
            return self.history[int(index)]
        return ""

    def terminal_submit(self, cmd):
        """The terminal's input line (Enter)."""
        cmd = str(cmd)
        self.terminal_write(f"{self._shell_prompt()}{cmd}\n", "cwd")
        if cmd.strip():
            self.history.append(cmd)
            del self.history[:-200]
        self._set(historyCount=len(self.history))
        s = cmd.strip()
        if not s:
            return
        if s in ("clear", "cls"):
            self.clear_terminal()
            return
        if s == "cd" or s.startswith("cd "):
            tgt = os.path.expanduser(s[3:].strip().strip('"') or "~")
            tgt = tgt if os.path.isabs(tgt) else os.path.join(self.term_cwd, tgt)
            if os.path.isdir(tgt):
                self.term_cwd = os.path.abspath(tgt)
                self._set(termCwd=self.term_cwd)
            else:
                self.terminal_write(f"cd: no such directory: {tgt}\n", "err")
            return
        if self.term_proc is not None:
            self.terminal_write("…a process is still running (Stop it first)\n", "info")
            return
        self._spawn_shell(cmd)

    def _shell_prompt(self):
        return f"{os.path.basename(self.term_cwd.rstrip(os.sep)) or self.term_cwd} $ "

    def _spawn_shell(self, cmd, collected=None, done=None):
        self._set(termBusy=True)

        def worker():
            try:
                self.term_proc = subprocess.Popen(
                    cmd, shell=True, cwd=self.term_cwd, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    bufsize=1, errors="replace",
                    env={**os.environ, "TERM": "dumb", "PYTHONUNBUFFERED": "1"},
                    **_popen_kwargs(new_group=True))
                for line in self.term_proc.stdout:
                    if collected is not None:
                        collected.append(line)
                    self._post("term", line, "")
                rc = self.term_proc.wait()
                self.term_proc.stdout.close()
                if rc:
                    msg = f"(exit code {rc})\n"
                    if collected is not None:
                        collected.append(msg)
                    self._post("term", msg, "err")
            except Exception as ex:  # noqa: BLE001
                if collected is not None:
                    collected.append(f"{ex}\n")
                self._post("term", f"{ex}\n", "err")
            finally:
                self.term_proc = None
                self._post("call", lambda: self._set(termBusy=False))
                if done is not None:
                    done.set()
        threading.Thread(target=worker, daemon=True, name="IDETerminal").start()

    def interrupt_terminal(self):
        proc = self.term_proc
        if proc is not None:
            _kill_tree(proc)
            self.terminal_write("^C\n", "err")

    def run_terminal_command(self, cmd, timeout=60.0):
        """Run `cmd` visibly in the terminal and wait for its output.
        Safe from any thread except the GUI thread's own blocking callers
        (it never blocks when called on the GUI thread: returns at once)."""
        if self.term_proc is not None:
            return ("A command is already running in the terminal -- "
                    "wait for it to finish or stop it first.")
        on_gui = threading.current_thread() is self._gui_thread

        def echo():
            self.show_panel("terminal")
            self.history.append(cmd)
            self._term.write(f"{self._shell_prompt()}{cmd}\n", "cwd")
        if on_gui:
            echo()
        else:
            self._post("call", echo)
        done = threading.Event()
        collected = []
        self.term_proc = True          # reserve until the worker starts
        self._spawn_shell(cmd, collected, done)
        if on_gui:
            return "(started in the terminal)"
        finished = done.wait(timeout)
        output = "".join(collected)
        if not finished:
            return (output + f"\n(still running after {timeout:.0f}s -- output above "
                    "is partial; it keeps streaming into the terminal panel)")
        return output or "(no output)"

    def get_terminal_output(self):
        return self._term.text()

    # ------------------------------------------------------------------
    # tasks
    # ------------------------------------------------------------------
    def _subst(self, cmd):
        return cmd.replace("{py}", sys.executable)

    def all_tasks(self):
        tasks = []
        ft = detect_file_task(self._current_path(), sys.executable)
        if ft:
            tasks.append(ft)
        tasks.extend(detect_project_tasks(self.root_dir))
        return tasks

    def run_file(self):
        buf = self.current_buffer()
        if not buf or buf["kind"] != "file":
            return self.panel_error("Open a file first.")
        if not buf.get("path"):
            self.save_file_as()
            return None
        self.save_file()
        task = detect_file_task(buf["path"], sys.executable)
        if not task:
            ext = buf["name"].rsplit(".", 1)[-1] if "." in buf["name"] else "?"
            return self.panel_error(f"No run command known for .{ext} files. "
                                    "Use Run > Tasks… to pick a project task.")
        return self.run_task(task)

    def run_project(self):
        for t in detect_project_tasks(self.root_dir):
            if t["kind"] in ("run", "serve"):
                return self.run_task(t)
        return self.run_file()

    def build_project(self):
        for t in detect_project_tasks(self.root_dir):
            if t["kind"] == "build":
                return self.run_task(t)
        return self.panel_error("No build task detected in this workspace.")

    def run_task(self, task):
        if isinstance(task, int):
            tasks = self.all_tasks()
            if not 0 <= task < len(tasks):
                return None
            task = tasks[task]
        if task["cmd"] == "__OPEN_BROWSER__":
            return self.open_in_browser()
        if self.task_proc is not None:
            self.stop_task()
        self.show_panel("terminal")
        cmd = self._subst(task["cmd"])
        self._term.write(f"\n[Run] {task['label']}\n", "info")
        self._term.write(f"$ {cmd}\n", "cwd")
        self.log_output("Run", f"$ {task['label']}: {cmd}\n")
        self._set(taskLabel=task["label"])
        self._task_url_opened = False

        def worker():
            try:
                proc = subprocess.Popen(
                    cmd, shell=True, cwd=task.get("cwd") or self.root_dir,
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, bufsize=1, errors="replace",
                    env={**os.environ, "PYTHONUNBUFFERED": "1", "FORCE_COLOR": "0",
                         "TERM": "dumb"}, **_popen_kwargs(new_group=True))
                self.task_proc = proc
                for line in proc.stdout:
                    self._post("term", line, "")
                    if not self._task_url_opened and task["kind"] in ("run", "serve"):
                        url = find_url(line)
                        if url:
                            self._task_url_opened = True
                            self.server_url = url
                            self._post("call", lambda u=url: self._server_ready(u))
                rc = proc.wait()
                proc.stdout.close()
                self._post("term", f"[Done] {task['label']} exited with code {rc}\n",
                           "err" if rc else "info")
                self.log_output("Run", f"[task] done, exit code {rc}\n\n")
            except Exception as ex:  # noqa: BLE001
                self._post("term", f"{ex}\n", "err")
            finally:
                self.task_proc = None
                self._post("call", lambda: self._set(taskLabel="", serverUrl=""
                                                     if not self.server_url else self.server_url))
        threading.Thread(target=worker, daemon=True, name="IDETask").start()
        return task

    def _server_ready(self, url):
        self.server_url = url
        self._term.write(f"[Server] {url}  (Run > Open in Browser)\n", "info")
        self._set(serverUrl=url)
        if self.auto_open_browser:
            self.open_url(url)

    def open_url(self, url):
        def _desktop_open(u=url):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl(u))

        friday = sys.modules.get("agent_tools")
        opener = getattr(friday, "open_in_friday_browser", None)
        if opener is not None:
            def go():
                try:
                    msg = opener(url)
                except Exception as exc:  # noqa: BLE001
                    msg = f"Couldn't open {url} in Friday's browser: {exc}"
                if msg and str(msg).startswith("Couldn't"):
                    # Standalone launch_ide.py (or panels not running):
                    # open in the user's system browser instead of failing.
                    self._post("call", _desktop_open)
            threading.Thread(target=go, name="IDEOpenInBrowser", daemon=True).start()
            return
        _desktop_open()

    def _find_workspace_html(self):
        for rel in ("index.html", "public/index.html", "dist/index.html",
                    "frontend/index.html", "web/index.html", "src/index.html"):
            cand = os.path.join(self.root_dir, *rel.split("/"))
            if os.path.isfile(cand):
                return cand
        return None

    def open_in_browser(self):
        if self.server_url:
            return self.open_url(self.server_url)
        p = self._current_path()
        if not (p and p.lower().endswith((".html", ".htm", ".svg"))):
            p = self._find_workspace_html()
        if p and p.lower().endswith((".html", ".htm", ".svg")):
            # Prefer serving over HTTP from its directory so module scripts,
            # fetch(), relative assets and 3D models work without file:// CORS.
            for t in detect_project_tasks(self.root_dir):
                if t["kind"] in ("serve", "run"):
                    return self.run_task(t)
            from PySide6.QtCore import QUrl
            return self.open_url(QUrl.fromLocalFile(os.path.abspath(p)).toString())
        return self.panel_error("No running server or HTML file to open.")

    def stop_task(self):
        proc = self.task_proc
        if proc is None:
            if self.term_proc not in (None, True):
                self.interrupt_terminal()
                return None
            return self.panel_error("Nothing is running.")
        _kill_tree(proc)
        self._term.write("[Stopped]\n", "err")
        self.server_url = None
        self._set(taskLabel="", serverUrl="")
        return None

    def show_tasks(self):
        rows = [{"label": t["label"], "cmd": self._subst(t["cmd"]),
                 "kind": t["kind"], "cwd": t.get("cwd") or ""} for t in self.all_tasks()]
        self.tasksModel.set_rows(rows)
        self._ask("tasks", lambda i: i is not None and int(i) >= 0 and self.run_task(int(i)))

    def _stop_all_processes(self):
        self._pump.stop()
        for proc in (self.task_proc, self.term_proc):
            if proc not in (None, True):
                _kill_tree(proc)
        self.stop_debugging(quiet=True)

    # ------------------------------------------------------------------
    # output channels
    # ------------------------------------------------------------------
    def log_output(self, channel, text):
        self._post("out", channel, text)

    def set_output_channel(self, channel):
        self._out_channel = channel
        self._out.clear()
        self._out.write("".join(self.output_log.get(channel, [])))
        self._set(outputChannel=channel)

    # ------------------------------------------------------------------
    # problems
    # ------------------------------------------------------------------
    def rescan_problems(self):
        if not self.root_dir:
            return
        if self._diag_busy:
            # a scan is already running (e.g. the one started when the
            # workspace opened) and may have read the tree before the newest
            # changes: run exactly one more scan when it lands, never drop it
            self._diag_again = True
            return
        self._diag_busy = True
        self._diag_again = False
        self._diag_started = time.monotonic()
        root = self.root_dir

        def work():
            try:
                from .services.diagnostics import analyze_workspace
                findings, label = analyze_workspace(root, limit=400)
                self._post("diag", "workspace", (root, findings), label)
            except Exception as ex:  # noqa: BLE001
                self._post("diag", "error", str(ex), None)
        threading.Thread(target=work, daemon=True, name="IDEDiagnostics").start()

    def scan_file_problems(self, path):
        if not path or not str(path).endswith(".py"):
            return

        def work():
            try:
                from .services.diagnostics import analyze_file
                findings, _info = analyze_file(path)
                self._post("diag", "file", (os.path.abspath(path), findings), None)
            except Exception:  # noqa: BLE001
                pass
        threading.Thread(target=work, daemon=True, name="IDELint").start()

    def _on_diag(self, kind, payload, backend):
        if kind == "workspace":
            root, payload = payload
            self._diag_busy = False
            if getattr(self, "_diag_again", False) or root != self.root_dir:
                # superseded: newer changes, or the user switched workspace
                self._diag_again = False
                self.rescan_problems()
                return
            fresh = dict(payload)
            # a file linted (on save) after this scan began is newer than
            # what the scan read: keep that file's own result
            for path, stamp in self._diag_file_stamp.items():
                if stamp >= self._diag_started:
                    if path in self.problems:
                        fresh[path] = self.problems[path]
                    else:
                        fresh.pop(path, None)
            self.problems = fresh
            self.problems_backend = backend or "syntax only"
            n = sum(len(v) for v in self.problems.values())
            self.log_output("Diagnostics", f"[scan] {os.path.basename(self.root_dir)}: "
                            f"{n} finding(s) via {self.problems_backend}\n")
        elif kind == "file":
            abs_path, findings = payload
            self._diag_file_stamp[abs_path] = time.monotonic()
            if findings:
                self.problems[abs_path] = findings
            else:
                self.problems.pop(abs_path, None)
            if findings:
                errs = sum(1 for f in findings if f.severity == "error")
                self.log_output("Diagnostics", f"[lint] {os.path.basename(abs_path)}: "
                                f"{errs} error(s), {len(findings) - errs} warning(s)\n")
        else:
            self._diag_busy = False
            self.log_output("Diagnostics", f"[scan] failed: {payload}\n")
            if getattr(self, "_diag_again", False):
                self._diag_again = False
                self.rescan_problems()
        self._render_problems()

    def _render_problems(self):
        rows, errors, warnings = [], 0, 0
        for path in sorted(self.problems):
            findings = self.problems[path]
            if not findings:
                continue
            try:
                rel = os.path.relpath(path, self.root_dir)
            except ValueError:
                rel = path
            rows.append({"kind": "file", "path": path, "name": rel, "line": 0, "col": 0,
                         "severity": "", "message": "", "code": "", "count": len(findings)})
            for f in sorted(findings, key=lambda f: (f.line, f.col)):
                if f.severity == "error":
                    errors += 1
                else:
                    warnings += 1
                rows.append({"kind": "item", "path": path, "name": rel, "line": int(f.line),
                             "col": int(f.col), "severity": f.severity,
                             "message": f.message, "code": f.code, "count": 0})
        self.problemsModel.set_rows(rows)
        self._set(errorCount=errors, warningCount=warnings,
                  problemsBackend=self.problems_backend)

    def problems_summary(self):
        lines = []
        for path, findings in sorted(self.problems.items()):
            for f in findings:
                lines.append(f"{os.path.relpath(path, self.root_dir)}:{f.line}:{f.col}: "
                             f"{f.severity}: {f.message} [{f.code}]")
        return "\n".join(lines) or "No problems detected."

    def open_problem(self, path, line, col=0):
        self.open_file(path)
        self.goto_line(int(line) or 1, max(0, int(col) - 1))

    # ------------------------------------------------------------------
    # breakpoints + debugger
    # ------------------------------------------------------------------
    def breakpoint_lines(self, path=None):
        path = path or self._current_path()
        return sorted(self.breakpoints.get(os.path.abspath(path), ())) if path else []

    def toggle_breakpoint(self, path, line):
        path = os.path.abspath(path)
        line = int(line)
        lines = self.breakpoints.setdefault(path, set())
        if line in lines:
            lines.discard(line)
            present = False
            if not lines:
                self.breakpoints.pop(path, None)
        else:
            lines.add(line)
            present = True
        if self.debug is not None:
            self.debug.set_breakpoint(path, line, present)
        self.log_output("Debug", f"[breakpoint] {'set' if present else 'cleared'} "
                        f"{os.path.basename(path)}:{line}\n")
        self._set(bpVersion=self._st["bpVersion"] + 1)
        self.breakpointsModel.set_rows(
            [{"path": p, "name": os.path.basename(p), "line": ln}
             for p in sorted(self.breakpoints) for ln in sorted(self.breakpoints[p])])
        return present

    def current_path_str(self):
        return self._current_path() or ""

    def toggle_breakpoint_current(self):
        buf = self.current_buffer()
        if not buf or not buf.get("path") or buf.get("kind") != "file":
            return None
        return self.toggle_breakpoint(buf["path"], self.cursor_line_col()[0])

    def debug_continue_or_start(self):
        sess = self.debug
        if sess is not None and sess.paused:
            self.debug_command("continue")
        elif sess is None:
            self.start_debugging()

    def start_debugging(self):
        buf = self.current_buffer()
        if not buf or buf.get("kind") != "file":
            return self.panel_error("Open a Python file first.")
        if not buf.get("path") or not str(buf["path"]).endswith(".py"):
            return self.panel_error("To start debugging, the active tab must be a "
                                    "saved .py file.")
        if not self.save_file():
            return None
        self.stop_debugging(quiet=True)
        from .services.debug_session import DebugSession
        holder = []
        # events are tagged with their session: a killed session's late
        # "terminated" must not overwrite the state of the one after it
        sess = DebugSession(on_event=lambda kind, payload: self._post(
            "debug", kind, payload, holder[0] if holder else None))
        holder.append(sess)
        for bp_path, lines in self.breakpoints.items():
            for ln in sorted(lines):
                sess.set_breakpoint(bp_path, ln, True)
        self.debug = sess
        self.show_panel("debug")
        self._dbg.write(f"[Debug] starting {buf['path']}\n", "info")
        self.log_output("Debug", f"[session] start {buf['path']}\n")
        self._debug_set_state("running", os.path.basename(buf["path"]))
        try:
            sess.start(buf["path"], cwd=self.root_dir or os.path.dirname(buf["path"]))
        except Exception as ex:  # noqa: BLE001
            self._dbg.write(f"[Debug] launch failed: {ex}\n", "err")
            self._debug_set_state("error", str(ex)[:60])
            self.debug = None
        return None

    def stop_debugging(self, quiet=False):
        sess, self.debug = self.debug, None
        if sess is not None:
            try:
                sess.kill()
            except Exception:  # noqa: BLE001
                pass
        self._dbg_clear_pause()
        if not quiet and self.debug_state[0] not in ("idle", "ended"):
            self._dbg.write("[Debug] stopped\n", "info")
            self.log_output("Debug", "[session] stopped\n")
        if self._alive:
            self._debug_set_state("idle", "")

    def debug_command(self, name):
        if name == "stop":
            return self.stop_debugging()
        if name == "start":
            return self.debug_continue_or_start()
        sess = self.debug
        if sess is None or not sess.paused:
            return None
        verb = {"continue": sess.continue_, "next": sess.step_over,
                "step": sess.step_into, "out": sess.step_out}.get(name)
        if verb is None:
            return None
        self._dbg_clear_pause()
        self._debug_set_state("running", "")
        verb()
        return None

    def debug_eval(self, expr):
        self._dbg.write(f"> {expr}\n", "info")
        sess = self.debug
        if sess is None or not sess.paused:
            self._dbg.write("  (no paused debug session — press F6 and hit a "
                            "breakpoint)\n", "err")
            return
        sess.evaluate_async(expr)

    def _debug_set_state(self, state, detail=""):
        self.debug_state = (state, detail)
        self._set(debugState=state, debugDetail=detail)

    def _dbg_show_pause(self, path, line):
        if not path or not line:
            return
        self.debug_paused_loc = (path, line)
        self.open_file(path, line=line)
        self._set(pausedPath=os.path.abspath(path), pausedLine=int(line))

    def _dbg_clear_pause(self):
        self.debug_paused_loc = None
        self._set(pausedPath="", pausedLine=0)
        self.callStackModel.clear()
        self.variablesModel.clear()

    def _on_debug_event(self, kind, payload):
        if kind == "ready":
            self._dbg.write(f"[Debug] driver ready — {payload.get('target', '')}\n", "info")
        elif kind == "stopped":
            loc = f"{os.path.basename(payload.get('file', ''))}:{payload.get('line')}"
            reason = payload.get("reason", "step")
            self._dbg.write(f"\n■ stopped at {loc} ({reason})\n", "ok")
            variables = payload.get("vars") or payload.get("locals") or []
            self.variablesModel.set_rows([{"name": v.get("name", ""),
                                           "value": str(v.get("value", ""))}
                                          for v in variables])
            self.callStackModel.set_rows([{"file": s.get("file", ""),
                                           "name": os.path.basename(s.get("file", "")),
                                           "line": int(s.get("line") or 0),
                                           "func": s.get("func", "")}
                                          for s in reversed(payload.get("stack") or [])])
            self._dbg_show_pause(payload.get("file"), payload.get("line"))
            self._debug_set_state("paused", loc)
            self.log_output("Debug", f"[stopped] {loc} ({reason})\n")
        elif kind == "vars":
            self.variablesModel.set_rows([{"name": v.get("name", ""),
                                           "value": str(v.get("value", ""))}
                                          for v in payload.get("vars") or []])
        elif kind == "output":
            data = payload.get("text", payload.get("data", ""))
            if data:
                self._dbg.write(data, "out" if payload.get("stream", "stdout") == "stdout"
                                else "err")
                self.log_output("Debug", data)
        elif kind == "eval":
            text = payload.get("printed", "") or ""
            ok = payload.get("ok")
            text += (payload.get("value", "") if ok else payload.get("error", "")) or ""
            if text:
                self._dbg.write(text + ("" if text.endswith("\n") else "\n"),
                                "ok" if ok else "err")
        elif kind == "terminated":
            code = payload.get("code")
            self._dbg.write(f"[Debug] target exited with code {code}\n", "info")
            self.log_output("Debug", f"[terminated] code={code}\n\n")
            self._dbg_clear_pause()
            self._debug_set_state("ended", f"exit {code}")
            self.debug = None
        elif kind == "error":
            self._dbg.write(f"[Debug] {payload.get('message', 'unknown error')}\n", "err")
            self._debug_set_state("error", "")

    # ------------------------------------------------------------------
    # git branch for the status bar
    # ------------------------------------------------------------------
    def _refresh_branch(self):
        branch = ""
        if shutil.which("git") and os.path.isdir(os.path.join(self.root_dir, ".git")):
            try:
                out = subprocess.run(["git", "symbolic-ref", "--short", "-q", "HEAD"],
                                     cwd=self.root_dir, capture_output=True, text=True,
                                     timeout=3, **_popen_kwargs())
                branch = out.stdout.strip() if out.returncode == 0 else ""
                if not branch:      # detached HEAD
                    out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                         cwd=self.root_dir, capture_output=True, text=True,
                                         timeout=3, **_popen_kwargs())
                    branch = out.stdout.strip() if out.returncode == 0 else ""
            except Exception:  # noqa: BLE001
                branch = ""
        self._set(gitBranch=branch)


def _kill_tree(proc):
    try:
        if os.name == "posix":
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        else:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, **_popen_kwargs())
    except Exception:  # noqa: BLE001
        try:
            proc.terminate()
        except Exception:  # noqa: BLE001
            pass
