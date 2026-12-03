"""The IDE Act Script (act_scripts/ide.py): Friday's focused, hands-on
workspace loop, governed in code like the Browser script.

Product rules proven here:
  * Four kinds (Build or change / Find out or explain / Run, test or
    verify / Commit or push), Friday picks the kind and effort himself;
    "go deep" / "just do it quickly" in the user's words win.
  * The read-only kinds CAN'T write: investigate/operate have no write
    actions in their vocabulary at all (the decide prompt restricts it
    and execute refuses).
  * Ask-first is enforced in code: overwriting an existing non-empty
    file, destructive shell commands, git push.
  * Anchored edits are mechanical: an anchor must match the file's real
    current content EXACTLY ONCE, or nothing is written.
  * "done" needs evidence from the run's own log: files actually
    written, commands that actually ran.
  * A done task's report cites the real log; the run pauses with
    resume_id when it needs the user's OK, and resumes on their answer.
  * The routing: thinking_classify offers the ide_task route,
    run_act_script(mode="ide_task") dispatches to it, and the IDE chat
    protocol accepts it.

Same honesty about scope as the browser/debug suites: the model is a
scripted fake (act_script._DISPATCH), while everything around it is
real -- real JSON/decision parsing, real file reads/writes through the
IDE tool surface against a real temp workspace, real engine loop,
pausing and resuming, real evidence logging into a throwaway encrypted
memory folder.

Run: python dev_tests/test_act_scripts_ide.py
"""
import json
import os
import re
import shutil
import sys
import tempfile

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import agent_tools as at  # noqa: E402
import act_script  # noqa: E402
import memory  # noqa: E402
import model_router  # noqa: E402
import settings_store  # noqa: E402
from act_scripts import engine, ide  # noqa: E402

CHECKS = []
_ORIG_SETTINGS_LOAD = settings_store.load


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def _stub_entry(id_):
    return {"id": id_, "name": id_.title(), "model": f"{id_}-model",
            "base_url": "", "api_key": "stub", "check_kind": id_,
            "builtin": True, "status": "unknown", "detail": "",
            "last_checked": None}


def install_stub_providers(behavior):
    """Scripted roster + dispatch keyed by system-prompt substrings."""
    call_log = []
    data = {fac: [] for fac in settings_store.FACULTIES}
    for fac in ("Thinking", "Planning", "Coding", "Verify", "Review",
                "Text Generation"):
        data[fac] = [_stub_entry(pid) for pid in ("gemini", "groq", "mistral")]
    settings_store.load = lambda: data

    def _factory(provider_id):
        def _dispatch(entry, system_prompt, user_prompt, model_name,
                      max_tokens=None):
            call_log.append({"provider": provider_id, "system": system_prompt,
                             "user": user_prompt, "max_tokens": max_tokens})
            for key, fn in behavior:
                if key in system_prompt:
                    return fn(provider_id, system_prompt, user_prompt, model_name)
            raise AssertionError(f"no stub matched: {system_prompt[:80]!r}")
        return _dispatch

    dispatch = {}
    for fac in ("Thinking", "Planning", "Coding", "Verify", "Review"):
        for e in data[fac]:
            dispatch[e["check_kind"]] = _factory(e["id"])
    act_script._DISPATCH = dispatch
    return call_log


class _FakeIDESurface:
    """Redirects the IDE tool surface at a real temp dir: reads/writes
    really touch disk, the terminal really 'runs' (scripted outputs),
    and every call is recorded."""

    def __init__(self, terminal_outputs=None):
        self.ws = tempfile.mkdtemp(prefix="friday-idews-")
        self.writes = []
        self.terminal_log = []
        self._terminal_outputs = terminal_outputs or []
        self._orig = {name: getattr(at, name) for name in
                      ("ide_read_file", "ide_write_file",
                       "ide_run_terminal_command", "ide_list_folder",
                       "ide_search_workspace")}

    def install(self):
        ws = self.ws

        def read_file(path):
            p = os.path.join(ws, path)
            if not os.path.isfile(p):
                return f"Error reading '{path}': no such file in the workspace"
            with open(p, encoding="utf-8") as f:
                return f.read()

        def write_file(path, content):
            p = os.path.join(ws, path)
            os.makedirs(os.path.dirname(p) or ws, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            self.writes.append((path, content))
            return f"Wrote `{path}` -- {len(content.splitlines())} lines."

        def run_terminal(command, timeout_seconds=60.0):
            self.terminal_log.append(command)
            for frag, out in self._terminal_outputs:
                if frag in command:
                    return out
            return "(exit 0)"

        def list_folder(path="."):
            base = os.path.join(ws, path or ".")
            if not os.path.isdir(base):
                return f"Error: '{path}' isn't a folder in the workspace"
            entries = sorted(os.listdir(base))
            return "\n".join(e + ("/" if os.path.isdir(os.path.join(base, e))
                                  else "") for e in entries) or "(empty)"

        def search_workspace(query, scope="."):
            hits = []
            for root, _dirs, files in os.walk(ws):
                for f in files:
                    p = os.path.join(root, f)
                    try:
                        with open(p, encoding="utf-8") as fh:
                            for i, line in enumerate(fh, 1):
                                if query.lower() in line.lower():
                                    hits.append(f"{os.path.relpath(p, ws)}:{i}: "
                                                + line.strip()[:80])
                    except OSError:
                        pass
            return "\n".join(hits[:20]) or f"No matches for '{query}'."

        # act_scripts/ide.py calls agent_tools.<name> as module attributes,
        # so patch the module namespace itself (and remember the originals).
        at.ide_read_file = read_file
        at.ide_write_file = write_file
        at.ide_run_terminal_command = run_terminal
        at.ide_list_folder = list_folder
        at.ide_search_workspace = search_workspace
        return self

    def restore(self):
        for name, orig in self._orig.items():
            if orig is not None:
                setattr(at, name, orig)

    def seed(self, relpath, content):
        p = os.path.join(self.ws, relpath)
        os.makedirs(os.path.dirname(p) or self.ws, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return p

    def read(self, relpath):
        with open(os.path.join(self.ws, relpath), encoding="utf-8") as f:
            return f.read()


def _clean_runs():
    with engine._RUNS_LOCK:
        engine._RUNS.clear()


def _resume_id(out):
    m = re.search(r'resume_id="([^"]+)"', out)
    return m.group(1) if m else None


def main():
    tmp_memory = tempfile.mkdtemp(prefix="friday-idescript-memory-")
    memory.set_memory_dir(tmp_memory)
    model_router.reset_health()

    try:
        # ---- Part A: the script's shape ---------------------------------
        check("four kinds with the right defaults",
              set(ide.KINDS) == {"build", "investigate", "operate", "ship"}
              and ide.KINDS["investigate"]["level"] == engine.QUICK
              and ide.KINDS["build"]["level"] == engine.GUIDED)
        check("the read-only kinds have no write actions at all",
              not ({"write_file", "edit_file"}
                   & set(ide._ACTIONS["investigate"]))
              and not ({"write_file", "edit_file"}
                       & set(ide._ACTIONS["operate"])))
        check("the build kind has them, and the decide prompt says which "
              "vocabulary applies",
              {"write_file", "edit_file"} <= set(ide._ACTIONS["build"])
              and "KIND-VOCABULARY-RULE" in ide.DECIDE_SYSTEM)
        check("the tool name is unique in the registry",
              at.TOOL_FUNCTIONS["ide_workspace_task"] is at.ide_workspace_task
              and at.TOOL_FUNCTIONS["ide_run_task"] is not at.ide_workspace_task)

        # ---- Part B: a build that writes, runs, and reports with evidence
        ws = _FakeIDESurface(
            terminal_outputs=[("greet.py", "Hello, Ada\n(exit 0)")])
        ws.install()
        calls = install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "guided",
                 "level_reason": "a couple of files",
                 "done_when": "greet.py runs and prints a greeting",
                 "target_files": ["greet.py"], "question": ""})),
            ("Plan step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({"steps": [
                 {"do": "write greet.py", "expect": "the file exists"},
                 {"do": "run it", "expect": "a greeting prints"}]})),
            ("Act step of Friday's IDE Act Script", lambda p, s, u, m: (
                json.dumps({"last_step_ok": None, "plan_step": 1,
                            "why": "run it", "action": "run_command",
                            "args": {"command": "python greet.py"},
                            "expect": "\"Hello, Ada\" prints",
                            "ask_first": ""})
                if "Wrote `greet.py`" in u and "Hello, Ada" not in u else
                json.dumps({"last_step_ok": True, "plan_step": 2,
                            "why": "report", "action": "done",
                            "args": {"summary": "greet.py written and run",
                                     "evidence": "python greet.py printed Hello, Ada",
                                     "files_changed": ["greet.py"]},
                            "expect": "", "ask_first": ""})
                if "Hello, Ada" in u else
                json.dumps({"last_step_ok": None, "plan_step": 1,
                            "why": "write the script", "action": "write_file",
                            "args": {"path": "greet.py",
                                     "content": "print('Hello, ' + NAME)\n"},
                            "expect": "the file exists", "ask_first": ""}))),
            ("Report step of Friday's IDE Act Script",
             lambda p, s, u, m: "Wrote and ran greet.py; it greets Ada."),
        ])
        try:
            out = ide.run(task="make a greet script for Ada")
            check("the build completes and reports",
                  "Wrote and ran greet.py" in out)
            check("the file really is on disk with the scripted content",
                  ws.read("greet.py") == "print('Hello, ' + NAME)\n")
            check("the command really ran through the IDE terminal",
                  ws.terminal_log == ["python greet.py"])
            check("the report step saw the REAL step log (files + commands)",
                  "greet.py" in calls[-1]["user"]
                  and "python greet.py" in calls[-1]["user"])
            act_calls_log = [c for c in calls
                             if "Act step of Friday's IDE Act Script" in c["system"]]
            check("a build's Act step gets an explicit output budget "
                  "(whole files ride inside one JSON reply)",
                  act_calls_log
                  and all((c["max_tokens"] or 0) >= 4096 for c in act_calls_log))
        finally:
            ws.restore()

        # ---- Part C: ask-first before overwriting an existing file -------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        ws.seed("notes.txt", "precious original content\n")
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "guided", "level_reason": "",
                 "done_when": "notes.txt has the new heading",
                 "target_files": ["notes.txt"], "question": ""})),
            ("Act step of Friday's IDE Act Script", lambda p, s, u, m: (
                json.dumps({"last_step_ok": None, "plan_step": 0,
                            "why": "rewrite the notes", "action": "write_file",
                            "args": {"path": "notes.txt",
                                     "content": "new heading\n"},
                            "expect": "the file says new heading",
                            "ask_first": "it replaces the user's content"}))),
        ])
        try:
            out = ide.run(task="update my notes file")
            rid = _resume_id(out)
            check("overwriting an existing file pauses to ask first",
                  bool(rid) and "OK to go ahead?" in out
                  and "overwrite notes.txt" in out)
            check("...and the file is untouched while paused",
                  ws.read("notes.txt") == "precious original content\n")
            check("...and the pause is resumable machinery (a real run id)",
                  bool(re.match(r"^i-\d+", rid or "")))
        finally:
            ws.restore()

        # ---- Part D: destructive commands ask first -----------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "operate", "level": "guided", "level_reason": "",
                 "done_when": "the cleanup ran",
                 "target_files": [], "question": ""})),
            ("Act step of Friday's IDE Act Script", lambda p, s, u, m:
             json.dumps({"last_step_ok": None, "plan_step": 0,
                         "why": "clean up", "action": "run_command",
                         "args": {"command": "rm -rf build"},
                         "expect": "build is gone",
                         "ask_first": ""})),
        ])
        try:
            out = ide.run(task="clean the build output")
            rid = _resume_id(out)
            check("a destructive command pauses even when the model didn't flag it",
                  bool(rid) and "delete or destroy" in out
                  and "rm -rf build" in out)
        finally:
            ws.restore()

        # ---- Part E: git push asks; commit doesn't -------------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "ship", "level": "guided", "level_reason": "",
                 "done_when": "the work is committed",
                 "target_files": [], "question": ""})),
            ("Act step of Friday's IDE Act Script", lambda p, s, u, m:
             json.dumps({"last_step_ok": None, "plan_step": 0,
                         "why": "publish", "action": "run_command",
                         "args": {"command": "git push origin main"},
                         "expect": "the remote accepts",
                         "ask_first": ""})),
        ])
        try:
            out = ide.run(task="ship my work")
            check("git push pauses (publishing needs an OK)",
                  "push your work to the remote" in out
                  and "OK to go ahead?" in out)
        finally:
            ws.restore()

        # ---- Part F: an anchored edit must match exactly once --------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        ws.seed("calc.py", "def add(a, b):\n    return a + b\n")
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "quick", "level_reason": "",
                 "done_when": "calc.py handles negatives",
                 "target_files": ["calc.py"], "question": ""})),
            ("Act step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": True, "plan_step": 0, "why": "report",
                 "action": "done",
                 "args": {"summary": "annotated add",
                          "evidence": "calc.py edited in place",
                          "files_changed": ["calc.py"]},
                 "expect": "", "ask_first": ""})
             if "replaced the anchored lines" in u else json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "surgical fix",
                 "action": "edit_file",
                 "args": {"path": "calc.py",
                          "anchor": "return a + b",
                          "replacement": "return a + b  # handles negatives"},
                 "expect": "'handles negatives' appears in calc.py",
                 "ask_first": ""})),
            ("Report step of Friday's IDE Act Script",
             lambda p, s, u, m: "Anchored edit applied."),
        ])
        try:
            out = ide.run(task="annotate the add function, just do it quickly")
            check("a unique anchored edit applies mechanically",
                  "handles negatives" in ws.read("calc.py")
                  and "Anchored edit applied" in out)
        finally:
            ws.restore()

        # ---- Part G: the ambiguity anchor fails loudly, writes nothing ------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        ws.seed("dup.py", "x = 1\nx = 1\n")
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "quick", "level_reason": "",
                 "done_when": "dup.py changed", "target_files": ["dup.py"],
                 "question": ""})),
            ("Act step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "patch",
                 "action": "edit_file",
                 "args": {"path": "dup.py", "anchor": "x = 1",
                          "replacement": "x = 2"},
                 "expect": "", "ask_first": ""})),
            ("Report step of Friday's IDE Act Script",
             lambda p, s, u, m: "report"),
        ])
        try:
            out = ide.run(task="change the x line, quickly")
            check("an ambiguous anchor refuses to write (0 hits would too)",
                  "ambiguous" in out and ws.read("dup.py") == "x = 1\nx = 1\n")
        finally:
            ws.restore()

        # ---- Part H: done without evidence is refused -----------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        calls = install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "quick", "level_reason": "",
                 "done_when": "the thing exists", "target_files": [],
                 "question": ""})),
            ("Act step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0, "why": "claim victory",
                 "action": "done",
                 "args": {"summary": "all done", "evidence": "",
                          "files_changed": []},
                 "expect": "", "ask_first": ""})),
            ("Report step of Friday's IDE Act Script",
             lambda p, s, u, m: "report"),
        ])
        try:
            out = ide.run(task="do the thing, quickly")
            check("an evidence-less done on an untouched workspace can't pass",
                  "nothing has been written or run" in out)
        finally:
            ws.restore()

        # ---- Part I: a failed run reports its RAW step log -------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.install()
        install_stub_providers([
            ("Understand step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "kind": "build", "level": "guided", "level_reason": "",
                 "done_when": "x", "target_files": [], "question": ""})),
            ("Act step of Friday's IDE Act Script",
             lambda p, s, u, m: json.dumps({
                 "last_step_ok": None, "plan_step": 0,
                 "why": "give up honestly", "action": "stuck",
                 "args": {"reason": "no way forward from here"},
                 "expect": "", "ask_first": ""})),
            ("Report step of Friday's IDE Act Script",
             lambda p, s, u, m: "I couldn't find a way forward."),
        ])
        try:
            out = ide.run(task="do something impossible")
            check("a failed run shows the RAW step log, not just prose",
                  "Step log (raw):" in out
                  and "no actions ran" in out
                  and "Stopped" in out)
        finally:
            ws.restore()

        # ---- Part I-bis: Friday's own dirs are invisible to listings ---------
        import tempfile as _tf
        from friday_ide.core import WorkspaceFS

        class _App:
            root_dir = _tf.mkdtemp(prefix="ide-fs-")

            def run_later(self, ms, fn):
                fn()

        fs = WorkspaceFS(_App())
        os.makedirs(os.path.join(_App.root_dir, ".friday"), exist_ok=True)
        os.makedirs(os.path.join(_App.root_dir, ".friday_trash"), exist_ok=True)
        with open(os.path.join(_App.root_dir, ".friday", "design-history.json"),
                  "w") as fh:
            fh.write("{}")
        with open(os.path.join(_App.root_dir, "index.html"), "w") as fh:
            fh.write("<html></html>")
        check("fs.list shows the user's project, never Friday's own dirs",
              fs.list(".") == ["index.html"] and fs.tree() == ["index.html"])

        # ---- Part II: routing -------------------------------------------------
        check("the classifier offers the ide_task route",
              '"ide_task"' in act_script.CLASSIFY_SYSTEM
              and "ide_task" in act_script._VALID_ROUTES)
        original = act_script._VALID_ROUTES
        sentinel = []
        real_run = ide.run
        ide_run_sentinel = lambda **kw: sentinel.append(kw) or "SENTINEL"
        act_script._VALID_ROUTES = set(original) | {"ide_task"}
        import act_scripts.ide as ide_mod
        ide_mod.run = lambda **kw: "SENTINEL"
        try:
            out = act_script.run_act_script("tidy the workspace",
                                            mode="ide_task")
            check("run_act_script(mode='ide_task') dispatches to the IDE script",
                  out == "SENTINEL")
        finally:
            act_script._VALID_ROUTES = original
            ide_mod.run = real_run

        model_router.reset_health()
    finally:
        settings_store.load = _ORIG_SETTINGS_LOAD
        shutil.rmtree(tmp_memory, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
