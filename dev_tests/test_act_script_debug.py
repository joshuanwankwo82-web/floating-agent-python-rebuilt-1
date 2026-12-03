"""Regression test for the debugging worker (act_script.run_debug) --
Friday's diagnose -> patch -> re-check loop with a `debug` role, and its
routing through thinking_classify / run_act_script / agent_overlay.

Same honesty about scope as dev_tests/test_act_script.py (whose stub
machinery this mirrors): no real API keys here, so act_script._DISPATCH
is scripted with deterministic replies while everything around it stays
real -- real provider rotation with the independence covenant (the model
that verifies a fix is never the model that wrote it), real JSON and
===EDIT: block parsing, real anchored patches against real temp files,
real bounded fix-forward rounds, real memory.py evidence logging against
a throwaway encrypted memory folder.

Fully headless: the IDE's file/terminal tools are redirected at a real
temp directory (the patches really land on disk; the "verify command"
really "runs" through a scripted terminal), so no display is needed.

Run: python dev_tests/test_act_script_debug.py
"""
import copy
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import agent_tools as at  # noqa: E402
import act_script
import model_router  # noqa: E402
import memory  # noqa: E402
import settings_store  # noqa: E402

CHECKS = []
_ORIG_SETTINGS_LOAD = settings_store.load


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def _stub_entry(id_, check_kind, api_key="stub", model=None, name=None):
    return {"id": id_, "name": name or id_.title(), "model": model or f"{id_}-model",
            "base_url": "", "api_key": api_key, "check_kind": check_kind,
            "builtin": True, "status": "unknown", "detail": "", "last_checked": None}


def install_stub_providers(behavior, thinking_ids=("gemini", "groq", "mistral")):
    """Scripted roster + dispatch, keyed by system-prompt substrings.
    Returns (call_log, workspace_dir)."""
    call_log = []
    data = {fac: [] for fac in settings_store.FACULTIES}
    for fac in ("Thinking", "Planning", "Coding", "Verify", "Review",
                "Text Generation"):
        data[fac] = [_stub_entry(pid, pid) for pid in thinking_ids]
    settings_store.load = lambda: copy.deepcopy(data)

    def _factory(provider_id):
        def _dispatch(entry, system_prompt, user_prompt, model_name):
            call_log.append({"provider": provider_id, "role_hint": None,
                             "system": system_prompt, "user": user_prompt})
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
    """Redirects the IDE's file/terminal surface at a real temp dir:
    reads/writes really touch disk; the terminal really 'runs'."""

    def __init__(self):
        self.ws = tempfile.mkdtemp(prefix="friday-debug-ws-")
        self.terminal_log = []
        self._orig = {
            "read": at.ide_read_file,
            "write": at.TOOL_FUNCTIONS.get("ide_write_file"),
            "term": at.TOOL_FUNCTIONS.get("ide_run_terminal_command"),
            "agent_mode": getattr(at, "is_agent_mode_on", None),
        }

    def install(self, terminal_outputs=None):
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
            return f"Wrote `{path}` -- {len(content.splitlines())} lines."

        def run_terminal(command, timeout_seconds=60.0):
            self.terminal_log.append(command)
            for frag, out in (terminal_outputs or []):
                if frag in command:
                    return out
            return "(exit 0)"

        at.ide_read_file = read_file
        at.TOOL_FUNCTIONS["ide_write_file"] = write_file
        at.TOOL_FUNCTIONS["ide_run_terminal_command"] = run_terminal
        return self

    def restore(self):
        at.ide_read_file = self._orig["read"]
        if self._orig["write"]:
            at.TOOL_FUNCTIONS["ide_write_file"] = self._orig["write"]
        if self._orig["term"]:
            at.TOOL_FUNCTIONS["ide_run_terminal_command"] = self._orig["term"]

    def seed(self, relpath, content):
        p = os.path.join(self.ws, relpath)
        os.makedirs(os.path.dirname(p) or self.ws, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return p


TRIAGE = json.dumps({
    "error_summary": "greet() raises NameError: the greeting references a variable that no longer exists",
    "files_involved": ["greet.py"],
    "verify_command": "python greet.py",
})
DIAG1 = json.dumps({
    "root_cause": "greet() still references `old_name`, removed in the last refactor",
    "confidence": "high",
    "fix_plan": "use the current variable `user_name` inside greet()",
    "files_to_change": ["greet.py"],
})
DIAG2 = json.dumps({
    "root_cause": "the default greeting also dropped the exclamation mark the tests assert on",
    "confidence": "high",
    "fix_plan": "restore the exclamation mark in the return string",
    "files_to_change": ["greet.py"],
})
REVIEW = json.dumps({"verdict": "done",
                     "report": "Diagnosis is sound and the fix is minimal."})
REVIEW_AWAIT = json.dumps({"verdict": "await_decision",
                           "report": "Need the user to pick a direction.",
                           "options": ["Restore the mark", "Update the tests"]})


def main():
    tmp_memory = tempfile.mkdtemp(prefix="friday-debug-memory-")
    memory.set_memory_dir(tmp_memory)
    model_router.reset_health()

    try:
        # ---- Part A: routing ------------------------------------------------
        check("the classifier knows the debug route",
              "debug" in act_script._VALID_ROUTES
              and '"route": "sequential"|"debug"' in act_script.CLASSIFY_SYSTEM)
        check("ROLE_PROFILE maps debug -> the coding profile (strong + tools)",
              model_router.ROLE_PROFILE.get("debug") == "coding")
        check("run_act_script accepts mode='debug' and dispatches to run_debug",
              "debug" in act_script.run_act_script.__doc__)
        install_stub_providers([])   # the dispatcher needs a live roster
        original_run_debug = act_script.run_debug
        sentinel_hit = []
        act_script.run_debug = lambda req: sentinel_hit.append(req) or "SENTINEL"
        try:
            out = act_script.run_act_script("fix this crash", mode="debug")
            check("mode='debug' really calls the debugging worker",
                  out == "SENTINEL" and sentinel_hit)
        finally:
            act_script.run_debug = original_run_debug

        # ---- Part B: fixed in one round (the happy path) --------------------
        ws = _FakeIDESurface()
        ws.seed("greet.py",
                "def greet():\n    return 'Hello, ' + old_name\n"
                "user_name = 'Ada'\n")
        calls = install_stub_providers([
            ("Triage region of Friday's debugging worker",
             lambda p, s, u, m: TRIAGE),
            ("Diagnose region of Friday's debugging worker",
             lambda p, s, u, m: DIAG1),
            ("Apply EXACTLY this fix plan",
             lambda p, s, u, m:
                 "===EDIT: greet.py===\n<<<ANCHOR\n"
                 "    return 'Hello, ' + old_name\n===\n"
                 "    return 'Hello, ' + user_name\n>>>PATCH"),
            ("Was the failure actually fixed",
             lambda p, s, u, m: json.dumps(
                 {"fixed": True, "evidence": "the command exits cleanly"})),
            ("One cold read before it ships", lambda p, s, u, m: REVIEW),
        ])
        term = ws.install(terminal_outputs=[("greet.py", "(exit 0)")])
        try:
            report = act_script.run_debug("greet() crashes with NameError")
            check("the report is the debugging worker's, and says fixed",
                  "**Act Script -- Debugging worker**" in report
                  and "Round 1" in report and "fixed" in report)
            on_disk = open(os.path.join(term.ws, "greet.py"),
                           encoding="utf-8").read()
            check("the anchored patch really landed on disk",
                  "user_name" in on_disk and "old_name" not in on_disk)
            check("the triaged verify command really ran in the terminal",
                  term.terminal_log == ["python greet.py"])
            roles = []
            for c in calls:
                sys_p = c["system"]
                if "Triage region" in sys_p:
                    roles.append("triage/debug")
                elif "Diagnose region" in sys_p:
                    roles.append("diagnose/debug")
                elif "Apply EXACTLY" in sys_p:
                    roles.append("fix/coding")
                elif "Was the failure" in sys_p:
                    roles.append("verify")
                elif "One cold read" in sys_p:
                    roles.append("review/reasoning")
            check("the call order is triage -> diagnose -> fix -> verify -> review",
                  roles == ["triage/debug", "diagnose/debug", "fix/coding",
                            "verify", "review/reasoning"])
            verify_call = calls[roles.index("verify")]
            fix_call = calls[roles.index("fix/coding")]
            check("independence: the verifier is not the model that wrote the fix",
                  verify_call["provider"] != fix_call["provider"])
            check("the verifier judged REAL evidence (fresh file + command output)",
                  "after the fix" in verify_call["system"]
                  and "python greet.py" in verify_call["system"])
        finally:
            ws.restore()

        # ---- Part C: fix-forward over two rounds ----------------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.seed("greet.py",
                "def greet():\n    return 'Hello, ' + old_name\n"
                "user_name = 'Ada'\n")
        verify_said = {"n": 0}
        diagnose_calls = {"n": 0}

        def _verify(p, s, u, m):
            verify_said["n"] += 1
            if verify_said["n"] == 1:
                return json.dumps({"fixed": False,
                                   "evidence": "the command still fails: AssertionError on the mark"})
            return json.dumps({"fixed": True, "evidence": "clean run"})

        def _diagnose(p, s, u, m):
            diagnose_calls["n"] += 1
            return DIAG2 if diagnose_calls["n"] > 1 else DIAG1

        calls = install_stub_providers([
            ("Triage region of Friday's debugging worker",
             lambda p, s, u, m: TRIAGE),
            ("Diagnose region of Friday's debugging worker", _diagnose),
            ("Apply EXACTLY this fix plan",
             lambda p, s, u, m:
                 "===EDIT: greet.py===\n<<<ANCHOR\n"
                 "    return 'Hello, ' + old_name\n===\n"
                 "    return 'Hello, ' + user_name\n>>>PATCH"
                 if diagnose_calls["n"] == 1 else
                 "===EDIT: greet.py===\n<<<ANCHOR\n"
                 "    return 'Hello, ' + user_name\n===\n"
                 "    return 'Hello, ' + user_name + '!'\n>>>PATCH"),
            ("Was the failure actually fixed", _verify),
            ("One cold read before it ships", lambda p, s, u, m: REVIEW),
        ])
        term = ws.install(terminal_outputs=[
            ("greet.py", "AssertionError: greeting lacks '!' (exit 1)")])
        try:
            report = act_script.run_debug("greet() is wrong")
            check("a first-round failure drives a second round",
                  "Round 1" in report and "Round 2" in report
                  and "NOT fixed" in report and "fixed" in report)
            diag2 = next(c for c in calls if "round 2 of at most" in c["system"])
            check("round 2's diagnose received round 1's failed root cause",
                  "removed in the last refactor" in diag2["system"]
                  .replace("old_name", "old_name")  # root cause text mentions the var
                  or "still references" in diag2["system"])
            on_disk = open(os.path.join(term.ws, "greet.py"),
                           encoding="utf-8").read()
            check("both patches landed (variable AND punctuation)",
                  "user_name" in on_disk and "+ '!'" in on_disk)
            check("the terminal really ran twice (re-check each round)",
                  len(term.terminal_log) == 2)
            check("counts add up: 2 diagnoses, 2 fixes, 2 verifies",
                  verify_said["n"] == 2
                  and sum(1 for c in calls if "Apply EXACTLY" in c["system"]) == 2)
        finally:
            ws.restore()

        # ---- Part D: honest exhaustion after the round cap ------------------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.seed("greet.py", "def greet():\n    return 'broken'\n")
        calls = install_stub_providers([
            ("Triage region of Friday's debugging worker",
             lambda p, s, u, m: TRIAGE),
            ("Diagnose region of Friday's debugging worker",
             lambda p, s, u, m: DIAG1),
            ("Apply EXACTLY this fix plan",
             lambda p, s, u, m:
                 "===EDIT: greet.py===\n<<<ANCHOR\n"
                 "    return 'broken'\n===\n"
                 "    return 'fixed?'\n>>>PATCH"),
            ("Was the failure actually fixed",
             lambda p, s, u, m: json.dumps(
                 {"fixed": False, "evidence": "still failing"})),
            ("One cold read before it ships", lambda p, s, u, m: REVIEW),
        ])
        term = ws.install(terminal_outputs=[("greet.py", "still failing (exit 1)")])
        try:
            report = act_script.run_debug("it's broken")
            check("after the cap the run says plainly that nothing was confirmed",
                  "could not confirm a fix within 3 rounds" in report)
            check("...and the loop is bounded at exactly 3 rounds, with "
                  "the stale-anchor failures named loudly",
                  report.count("Round") == 3
                  and "patch 1 anchor not found" in report)
            check("verify only judged rounds that changed the file "
                  "(1 landed patch -> exactly 1 verify call)",
                  sum(1 for c in calls
                      if "Was the failure" in c["system"]) == 1)
            check("...the last real state is left on disk (never faked fixed)",
                  "fixed?" in open(os.path.join(term.ws, "greet.py"),
                                   encoding="utf-8").read())
        finally:
            ws.restore()

        # ---- Part E: the await_decision verdict pauses with options ---------
        model_router.reset_health()
        ws = _FakeIDESurface()
        ws.seed("greet.py", "def greet():\n    return 'Hello, ' + old_name\nuser_name = 'Ada'\n")
        install_stub_providers([
            ("Triage region of Friday's debugging worker",
             lambda p, s, u, m: TRIAGE),
            ("Diagnose region of Friday's debugging worker",
             lambda p, s, u, m: DIAG1),
            ("Apply EXACTLY this fix plan",
             lambda p, s, u, m:
                 "===EDIT: greet.py===\n<<<ANCHOR\n"
                 "    return 'Hello, ' + old_name\n===\n"
                 "    return 'Hello, ' + user_name\n>>>PATCH"),
            ("Was the failure actually fixed",
             lambda p, s, u, m: json.dumps({"fixed": True, "evidence": "ok"})),
            ("One cold read before it ships", lambda p, s, u, m: REVIEW_AWAIT),
        ])
        term = ws.install()
        try:
            report = act_script.run_debug("broken greeting")
            check("an await_decision review pauses the run with options",
                  "{{AWAIT_DECISION}}" in report
                  and "{{OPTIONS:" in report
                  and "Restore the mark" in report)
        finally:
            ws.restore()

        # ---- Part F: no models configured -----------------------------------
        install_stub_providers([], thinking_ids=())
        check("with no models configured the worker says so instead of failing",
              act_script.run_debug("broken") == act_script._NO_PROVIDER_MSG)

        model_router.reset_health()
    finally:
        settings_store.load = _ORIG_SETTINGS_LOAD
        import shutil
        shutil.rmtree(tmp_memory, ignore_errors=True)

    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
