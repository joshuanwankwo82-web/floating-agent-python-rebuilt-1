"""Proof that Friday's projects registry works end to end
(projects_data.py + the tools in agent_tools.py + the clone hook):

  - the store keeps cloned / developed / brainstormed projects in the
    encrypted kv memory (key "projects_v1"), with kind-checked records,
    stable never-reissued ids, and listeners on every change;
  - register_clone() is idempotent: re-cloning the same URL or folder
    updates the existing record instead of duplicating it;
  - the tools (remember_project / list_projects / update_project /
    forget_project) return plain, model-friendly strings and ride the
    "memory" permission;
  - ide_clone_repository registers every successful clone (faked here --
    no network, no real git).

Run: python dev_tests/test_projects_data.py
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


def part_a():
    print("\n--- Part A: projects_data.py in isolation ---")
    import memory
    import projects_data as pd

    tmp = tempfile.mkdtemp(prefix="friday_projects_test_")
    try:
        memory.set_memory_dir(tmp)
        events = []
        pd.add_listener(lambda: events.append(1))

        a = pd.add("My App", kind="developed", path="~/dev/my-app",
                   notes="fastapi rewrite", tags="python, fastapi")
        check("add() returns a proj- id", a["id"].startswith("proj-"))
        check("ids are sequential from proj-0001", a["id"] == "proj-0001")
        check("a developed project defaults to active", a["status"] == "active")
        check("tags arrive as a parsed list", a["tags"] == ["python", "fastapi"])
        check("~ paths are stored expanded", a["path"] == os.path.abspath(os.path.expanduser("~/dev/my-app")))

        b = pd.add("Voice notebook", kind="brainstorm",
                   notes="wake word + local LLM")
        check("a brainstorm defaults to idea", b["status"] == "idea")

        check("load() returns every project",
              [p["id"] for p in pd.load()] == [a["id"], b["id"]])
        check("listeners fire on add", len(events) == 2)

        check("get() by exact id", pd.get(b["id"])["name"] == "Voice notebook")
        check("find_by_path() matches expanded paths",
              pd.find_by_path("~/dev/my-app")["id"] == a["id"])
        check("find_by_path() misses cleanly", pd.find_by_path("/nowhere") is None)

        u = pd.update("my app", status="paused", notes="waiting on review")
        check("update() matches by case-insensitive name", u["id"] == a["id"])
        check("update() bumps updated_at", u["updated_at"] >= a["updated_at"])
        check("update() keeps untouched fields", u["tags"] == ["python", "fastapi"])
        check("update() with an unknown selector is None",
              pd.update("proj-0099", status="done") is None)
        try:
            pd.update(a["id"], status="not-a-status")
            check("update() rejects a bad status", False)
        except ValueError:
            check("update() rejects a bad status", True)

        sel2 = pd.update("2", name="Voice Notebook 2")
        check("a unique id NUMBER selects too ('2' -> proj-0002)",
              sel2 is not None and sel2["id"] == b["id"])

        removed_id = pd.add("Temporary")["id"]
        check("remove() by selector works", pd.remove(removed_id) is True)
        check("...and the record is gone", pd.get(removed_id) is None)

        fresh = pd.add("Fresh after removal")
        n = int(fresh["id"].split("-")[1])
        check("ids of removed projects are never re-issued", n > 3)

        try:
            pd.add("x", kind="nope")
            check("add() rejects a bad kind", False)
        except ValueError:
            check("add() rejects a bad kind", True)
        try:
            pd.add("   ")
            check("add() rejects an empty name", False)
        except ValueError:
            check("add() rejects an empty name", True)

        c = pd.register_clone("https://github.com/me/repo.git",
                              tempfile.mkdtemp(prefix="clone_"))
        check("register_clone() records kind 'cloned'", c["kind"] == "cloned")
        check("...with the url and path attached",
              c["url"].endswith("repo.git") and bool(c["path"]))
        again = pd.register_clone("https://github.com/me/repo.git", c["path"])
        check("register_clone() is idempotent (same folder+url)",
              again["id"] == c["id"])
        check("...and doesn't duplicate the registry",
              sum(1 for p in pd.load() if p["kind"] == "cloned") == 1)
        moved = pd.register_clone("https://github.com/me/repo2.git", c["path"])
        check("re-cloning the same folder updates its record in place",
              moved["id"] == c["id"] and moved["url"].endswith("repo2.git"))

        counts = pd.counts()
        check("counts() buckets by kind",
              counts["developed"] == 1 and counts["brainstorm"] == 2
              and counts["cloned"] == 1 and counts["all"] == 4)

        # the store really is encrypted at rest
        with open(memory._kv_path(pd.KV_PROJECTS), "rb") as f:
            raw = f.read()
        check("the registry file is Fernet-encrypted, not plain JSON",
              b"projects" not in raw and b"My App" not in raw)
        check("every change notified the listener", len(events) >= 10)
    finally:
        memory.close()
        shutil.rmtree(tmp, ignore_errors=True)


def part_b():
    print("\n--- Part B: the tools (agent_tools.call_tool) ---")
    import memory
    import permissions
    import projects_data as pd

    tmp = tempfile.mkdtemp(prefix="friday_projects_tools_")
    try:
        memory.set_memory_dir(tmp)

        check("the project tools ride the 'memory' permission",
              all(permissions.permission_for_tool(t) == "memory"
                  for t in ("remember_project", "list_projects",
                            "update_project", "forget_project")))

        out = _call("remember_project", {"name": "Voice Notebook",
                                         "kind": "brainstorm",
                                         "notes": "wake word + local LLM",
                                         "tags": "python, voice"})
        check("remember_project answers in plain strings", "Recorded" in out)
        out = _call("remember_project", {"name": "Bad", "kind": "nope"})
        check("...and reports a bad kind instead of raising",
              out.startswith("Couldn't record"))

        out = _call("list_projects", {})
        check("list_projects shows id, name, kind and status",
              "proj-0001" in out and "Voice Notebook" in out
              and "brainstorm/idea" in out)
        out = _call("list_projects", {"kind": "cloned"})
        check("the kind filter works", "No projects registered" in out)

        _call("remember_project", {"name": "Second"})
        out = _call("update_project", {"project": "2", "status": "active"})
        check("update_project accepts an id number", "now brainstorm/active" in out)
        out = _call("update_project", {"project": "proj-0009", "status": "done"})
        check("...and points at list_projects for unknown selectors",
              "list_projects" in out)

        out = _call("forget_project", {"project": "Second"})
        check("forget_project removes and says files are untouched",
              out.startswith("Removed"))
        out = _call("forget_project", {"project": "Second"})
        check("...and reports a second attempt honestly",
              out.startswith("No project matches"))
    finally:
        memory.close()
        shutil.rmtree(tmp, ignore_errors=True)


def part_c():
    print("\n--- Part C: ide_clone_repository auto-registers ---")
    import agent_tools as at
    import memory
    import projects_data as pd

    tmp = tempfile.mkdtemp(prefix="friday_projects_clone_")
    try:
        memory.set_memory_dir(tmp)

        real_app = at._ide_app
        real_run = at._run_on_main

        dest_parent = os.path.join(tmp, "workspace", "cloned")
        os.makedirs(dest_parent, exist_ok=True)

        class FakeApp:
            """The IDE app stub: its run_terminal_command IS the faked
            `git clone` -- it lands a real .git folder like git would."""

            def set_root(self, _p):
                pass

            def refresh_explorer(self):
                pass

            def _index_workspace(self):
                pass

            def run_terminal_command(self, cmd, **k):
                dest = cmd.split('"')[3]  # git clone "<url>" "<dest>"
                os.makedirs(os.path.join(dest, ".git"), exist_ok=True)
                return "(faked clone output)"

        at._ide_app = FakeApp()
        at._run_on_main = lambda fn: fn()
        real_run_git_is_agent_mode = at.is_agent_mode_on
        at.is_agent_mode_on = lambda: True
        try:
            out = at.ide_clone_repository(
                "https://github.com/someuser/somerepo.git",
                dest_parent)
            check("the clone tool reports success", "Cloned" in out)
            check("...and says the registry learned about it",
                  "projects registry" in out)
            rows = pd.load()
            check("the clone registered itself automatically",
                  len(rows) == 1 and rows[0]["kind"] == "cloned"
                  and rows[0]["name"] == "somerepo"
                  and rows[0]["url"].endswith("somerepo.git"))
            out = at.ide_clone_repository(
                "https://github.com/someuser/somerepo.git", dest_parent)
            check("re-cloning into an existing folder is refused clearly",
                  "already exists" in out)
            check("...and still exactly one registry record", len(pd.load()) == 1)
        finally:
            at._ide_app = real_app
            at._run_on_main = real_run
            at.is_agent_mode_on = real_run_git_is_agent_mode
    finally:
        memory.close()
        shutil.rmtree(tmp, ignore_errors=True)


def _call(name, arguments):
    import agent_tools
    return agent_tools.call_tool(name, arguments)


def main():
    part_a()
    part_b()
    part_c()
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
