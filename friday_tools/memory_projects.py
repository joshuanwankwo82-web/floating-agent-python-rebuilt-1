"""Long-term memory (`memory.py`) and project registry (`projects_data.py`) tools."""
from __future__ import annotations

import memory as _default_memory
import projects_data as _default_projects

from . import agent_tools_attr


def _mem():
    return agent_tools_attr("_memory", _default_memory)


def _proj():
    return agent_tools_attr("_projects", _default_projects)


def remember(text: str, category: str = "fact") -> str:
    """Saves something worth remembering long-term about the user — a
    fact, a stated preference, a one-off note — so it can be recalled
    automatically in later conversations, even in ones that never
    explicitly ask to look it up.

    Args:
        text: the thing to remember, written as a clear, self-contained
            statement (e.g. "The user's work folder is ~/projects/acme",
            not just "that folder").
        category: a short label for what kind of memory this is, e.g.
            "fact", "preference". Defaults to "fact".
    """
    try:
        memory_id = _mem().remember(text, category=category)
    except ValueError as exc:
        return f"Couldn't save that: {exc}"
    return f"Remembered (#{memory_id}): {text}"


def recall(query: str) -> str:
    """Searches Friday's long-term memory for anything relevant to
    `query`, by meaning rather than exact wording.

    Args:
        query: what to search memory for.
    """
    results = _mem().recall(query)
    if not results:
        return "Nothing relevant found in memory."
    lines = [f"#{r['id']}: {r['text']}" for r in results]
    return "Found in memory:\n" + "\n".join(lines)


def forget(which: str) -> str:
    """Deletes a saved memory. Pass either the exact memory number shown
    by remember()/recall() (e.g. "7"), or a word/phrase to search for —
    if that search matches more than one memory, this lists them and
    asks which one instead of guessing.

    Args:
        which: a memory id (as a number or numeric string), or text to
            search for among saved memories.
    """
    mem = _mem()
    which = (which or "").strip()
    if which.isdigit():
        return ("Deleted that memory." if mem.forget(int(which))
                else f"No memory #{which} found.")
    matches = mem.recall(which, max_results=5)
    if not matches:
        return f"No memory matching '{which}' found."
    if len(matches) > 1:
        lines = [f"#{m['id']}: {m['text']}" for m in matches]
        return ("More than one memory matches — tell me the exact number:\n"
                 + "\n".join(lines))
    mem.forget(matches[0]["id"])
    return f"Deleted: {matches[0]['text']}"


def _project_lines(projects):
    lines = []
    for p in projects:
        bits = [f"{p['id']}", p["name"], f"({p['kind']}/{p['status']})"]
        if p["path"]:
            bits.append(p["path"])
        if p["url"]:
            bits.append(p["url"])
        if p["tags"]:
            bits.append("#" + " #".join(p["tags"]))
        lines.append(" ".join(bits))
        if p["notes"]:
            lines.append(f"    notes: {p['notes'][:400]}")
    return lines


def remember_project(name: str, kind: str = "brainstorm", path: str = "",
                     url: str = "", notes: str = "", tags: str = "",
                     status: str = "") -> str:
    """Record a project in Friday's projects registry: something being
    built, a repo that was cloned, or a brainstormed idea worth keeping.

    Args:
        name: the project's name, e.g. "Voice Notebook".
        kind: "cloned", "developed", or "brainstorm".
        path: the project's folder on disk, if it has one yet.
        url: the git remote URL, if any.
        notes: free text -- the idea itself for a brainstorm, progress
            notes otherwise.
        tags: comma-separated freeform labels, e.g. "python, client-work".
        status: "idea", "active", "paused", "done" or "archived".
    """
    try:
        p = _proj().add(name, kind=kind, path=path, url=url,
                        notes=notes, tags=tags, status=status)
    except ValueError as exc:
        return f"Couldn't record that project: {exc}"
    return (f"Recorded {p['id']} '{p['name']}' ({p['kind']}, "
            f"{p['status']}). It will show up in list_projects.")


def list_projects(kind: str = "", status: str = "") -> str:
    """List Friday's registered projects -- cloned repositories, work in
    development, and brainstormed ideas.

    Args:
        kind: optional filter: "cloned", "developed" or "brainstorm".
        status: optional filter: "idea", "active", "paused", "done"
            or "archived".
    """
    projects = _proj().load()
    if kind.strip():
        projects = [p for p in projects if p["kind"] == kind.strip().lower()]
    if status.strip():
        projects = [p for p in projects if p["status"] == status.strip().lower()]
    if not projects:
        return ("No projects registered yet -- remember_project records one "
                "(clones register themselves automatically).")
    return "\n".join(_project_lines(projects))


def update_project(project: str, name: str = "", status: str = "",
                   notes: str = "", path: str = "", url: str = "",
                   tags: str = "") -> str:
    """Update a registered project: its status, notes, name, path, URL
    or tags.

    Args:
        project: id, id number, or exact name of the project.
        name: new display name (optional).
        status: "idea", "active", "paused", "done" or "archived" (optional).
        notes: replacement notes text (optional).
        path: the project's folder on disk (optional).
        url: the git remote URL (optional).
        tags: comma-separated labels (optional).
    """
    fields = {}
    if name.strip():
        fields["name"] = name
    if status.strip():
        fields["status"] = status
    if notes:
        fields["notes"] = notes
    if path.strip():
        fields["path"] = path
    if url.strip():
        fields["url"] = url
    if tags.strip():
        fields["tags"] = tags
    if not fields:
        return "Nothing to change -- pass at least one field to update."
    try:
        p = _proj().update(project, **fields)
    except ValueError as exc:
        return f"Couldn't update that project: {exc}"
    if p is None:
        return (f"No project matches '{project}' -- call list_projects "
                "for the current ids and names.")
    return (f"Updated {p['id']} '{p['name']}' -- now {p['kind']}/"
            f"{p['status']}.")


def forget_project(project: str) -> str:
    """Remove a project from the registry (by id, id number or exact
    name). Nothing on disk is deleted -- this only forgets the record.

    Args:
        project: id, id number, or exact name of the project.
    """
    removed = _proj().remove(project)
    if removed:
        return "Removed that project from the registry (files on disk, if any, are untouched)."
    return (f"No project matches '{project}' -- call list_projects "
            "for the current ids and names.")
