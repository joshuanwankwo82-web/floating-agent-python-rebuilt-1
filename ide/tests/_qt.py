"""Shared harness for the QML IDE suites in ide/tests.

Each suite is a plain script (run_all.py runs them as subprocesses):

    from _qt import T
    t = T("idecore")            # temp workspace + IDEApp on the Qt loop
    t.chk("name", condition, detail)
    ...
    t.finish()                  # prints the "===== PASS n FAIL m =====" line

The IDE's dialogs are QML popups answered through IDEApp._ask; tests
either drive the real popup with keystrokes (dialog_test.py) or queue
answers with t.answers(...) so the next prompts resolve in order.
"""
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
IDE_DIR = os.path.dirname(HERE)
REPO = os.path.dirname(IDE_DIR)
for p in (REPO, IDE_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("DISPLAY", ":99")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

import friday_theme  # noqa: E402

friday_theme.set_path(os.path.join(tempfile.mkdtemp(prefix="idetheme"), "theme.json"))

import ide as V  # noqa: E402


class T:
    def __init__(self, prefix, fixture=None, app=True, **kw):
        from _fixtures import make_code_workspace
        self.P, self.F = [], []
        self.W = (fixture or make_code_workspace)(tempfile.mkdtemp(prefix=prefix))
        self._answers = []
        self.asked = []
        self.app = None
        if app:
            self.app = V.IDEApp(self.W, **kw)
            self.app.open_url = lambda *a, **k: None
            self.app._qapp.setQuitOnLastWindowClosed(False)
            self.pump(0.3)

    # ---- checks ---------------------------------------------------------
    def chk(self, name, cond, detail=""):
        (self.P if cond else self.F).append(f"{name} {detail}")
        print(("  OK   " if cond else "  FAIL ") + name + "  " + str(detail), flush=True)
        return bool(cond)

    def run(self, body):
        try:
            body(self)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            self.F.append("EXCEPTION")
        self.finish()

    def finish(self):
        print(f"\n===== PASS {len(self.P)}   FAIL {len(self.F)} =====", flush=True)
        for f in self.F:
            print("   XX", f, flush=True)
        try:
            if self.app is not None:
                for b in self.app.buffers:
                    b["modified"] = False
                self.app.destroy()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.W, ignore_errors=True)
        sys.stdout.flush()
        os._exit(1 if self.F else 0)

    # ---- event loop -------------------------------------------------------
    def pump(self, seconds=0.12):
        end = time.time() + seconds
        while True:
            self.app._qapp.processEvents()
            if time.time() >= end:
                break
            time.sleep(0.01)

    def wait_for(self, cond, timeout=6.0):
        end = time.time() + timeout
        while time.time() < end:
            self.pump(0.03)
            try:
                if cond():
                    return True
            except Exception:  # noqa: BLE001
                pass
        try:
            return bool(cond())
        except Exception:  # noqa: BLE001
            return False

    # ---- dialogs ----------------------------------------------------------
    def answers(self, *values):
        """Queue answers for the next _ask() prompts (instead of the popup)."""
        self._answers.extend(values)
        app = self.app
        if getattr(app, "_t_orig_ask", None) is None:
            app._t_orig_ask = app._ask

            def ask(kind, callback=None, **payload):
                self.asked.append((kind, payload))
                if kind == "message" or not self._answers:
                    if kind != "message":
                        return app._t_orig_ask(kind, callback, **payload)
                    return None
                value = self._answers.pop(0)
                if callback is not None:
                    callback(value)
                return None
            app._ask = ask

    # ---- QML tree helpers -------------------------------------------------
    def items(self):
        out, stack = [], [self.app._win.contentItem()]
        while stack:
            it = stack.pop()
            out.append(it)
            stack.extend(it.childItems())
        return out

    def find(self, object_name):
        for it in self.items():
            if it.objectName() == object_name:
                return it
        # popups live under the overlay; it's a child of the window's root item
        return None

    # ---- editor helpers -----------------------------------------------------
    def text(self):
        return self.app.editor_text()

    def term(self):
        return "".join(r["text"] for r in self.app.terminalModel.rows)
