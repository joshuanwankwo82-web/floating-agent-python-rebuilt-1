"""Friday's projects registry: every cloned, developed or brainstormed
project, in one encrypted place.

Data lives in Friday's encrypted kv memory (memory.kv_get/kv_set, key
KV_PROJECTS below) -- the same store the to-do lists and the clock use,
so the registry survives restarts and is unreadable without key.bin,
like the rest of Friday's database.

Why a registry: `git clone` used to leave no trace -- Friday could clone
a repo and later have no memory of where it (or any of his work) lives.
Now every clone auto-registers (see register_clone), and his tools
(remember_project / list_projects / update_project / forget_project --
they ride the "memory" permission) can record developed work and
brainstorms too.

A project is a dict:
    id          stable short id ("proj-0001"; never reused)
    name        display name; lookup by (case-insensitive) name is allowed
    kind        "cloned" | "developed" | "brainstorm"
    status      "idea" | "active" | "paused" | "done" | "archived"
                (kind default: brainstorm -> "idea", others -> "active")
    path        absolute folder on disk ("" for a pure brainstorm)
    url         git remote URL (cloned; optional for developed)
    notes       free text: brainstorm ideas, progress notes, next steps
    tags        [str] freeform ("fastapi", "client-work", ...)
    created_at / updated_at     epoch seconds

No Qt anywhere (same rule as todo_data.py): safe to import from any
thread or test. Listeners fire on every change so a future Projects
panel can live-refresh.
"""
import os
import re
import threading
import time

KV_PROJECTS = "projects_v1"

KINDS = ("cloned", "developed", "brainstorm")
STATUSES = ("idea", "active", "paused", "done", "archived")
_DEFAULT_STATUS = {"brainstorm": "idea", "cloned": "active", "developed": "active"}

_lock = threading.RLock()
_mem_override = None          # tests point this at a fake store
_seq_next = 1                 # next id number to hand out; kept strictly
                              # past the highest existing id of the CURRENT
                              # memory dir, so ids are never re-issued
                              # after a delete -- and a fresh dir starts
                              # at proj-0001 again
_seeded_dir = None


def _mem():
    if _mem_override is not None:
        return _mem_override
    import memory
    return memory


# ---------------------------------------------------------------------
# listeners (same shape as todo_data's)
# ---------------------------------------------------------------------
_listeners = []


def add_listener(fn):
    """fn() fires (no args, best-effort) after every change."""
    if fn not in _listeners:
        _listeners.append(fn)


def remove_listener(fn):
    if fn in _listeners:
        _listeners.remove(fn)


def _notify():
    for fn in list(_listeners):
        try:
            fn()
        except Exception:  # noqa: BLE001 -- a dead listener must not eat the write
            pass


# ---------------------------------------------------------------------
# load / save
# ---------------------------------------------------------------------
def _load():
    try:
        data = _mem().kv_get(KV_PROJECTS, None)
    except Exception:  # noqa: BLE001 -- unreadable store behaves like empty
        data = None
    projects = []
    if isinstance(data, dict) and isinstance(data.get("projects"), list):
        for row in data["projects"]:
            norm = _normalize(row)
            if norm is not None:
                projects.append(norm)
    _seed_seq(projects)
    return projects


def _save(projects):
    _mem().kv_set(KV_PROJECTS, {"version": 1, "projects": projects})


def _normalize(row):
    """Coerce one stored/ incoming row to the canonical shape; None if
    it isn't a project at all."""
    if not isinstance(row, dict):
        return None
    pid = str(row.get("id") or "").strip()
    name = str(row.get("name") or "").strip()
    if not pid or not name:
        return None
    kind = str(row.get("kind") or "brainstorm").strip().lower()
    if kind not in KINDS:
        kind = "brainstorm"
    status = str(row.get("status") or "").strip().lower()
    if status not in STATUSES:
        status = _DEFAULT_STATUS[kind]
    tags = row.get("tags") if isinstance(row.get("tags"), list) else []
    tags = [str(t).strip() for t in tags if str(t).strip()]
    try:
        created = float(row.get("created_at") or time.time())
    except (TypeError, ValueError):
        created = time.time()
    try:
        updated = float(row.get("updated_at") or created)
    except (TypeError, ValueError):
        updated = created
    return {
        "id": pid,
        "name": name,
        "kind": kind,
        "status": status,
        "path": str(row.get("path") or ""),
        "url": str(row.get("url") or ""),
        "notes": str(row.get("notes") or ""),
        "tags": tags,
        "created_at": created,
        "updated_at": updated,
    }


def _seed_seq(projects):
    """Keep the counter strictly past the highest id in the CURRENT
    memory dir (ids of removed projects stay retired); a dir switch
    re-bases from that dir's own contents."""
    global _seq_next, _seeded_dir
    try:
        cur = _mem().get_memory_dir()
    except Exception:  # noqa: BLE001
        cur = None
    highest = 0
    for p in projects:
        m = re.match(r"proj-(\d+)$", p["id"])
        if m:
            highest = max(highest, int(m.group(1)))
    if _seeded_dir == cur:
        _seq_next = max(_seq_next, highest + 1)
    else:
        _seeded_dir = cur
        _seq_next = highest + 1


def _next_id():
    global _seq_next
    pid = "proj-%04d" % _seq_next
    _seq_next += 1
    return pid


# ---------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------
def load():
    """All projects, registry order (oldest first)."""
    with _lock:
        return _load()


def get(pid):
    """One project by exact id, or None."""
    with _lock:
        for p in _load():
            if p["id"] == pid:
                return p
    return None


def find_by_path(path):
    """The project registered at `path` (exact, normalized), or None --
    how clone flows avoid double-registering the same folder."""
    path = os.path.abspath(os.path.expanduser(str(path or "")))
    if not path or path == ".":
        return None
    with _lock:
        for p in _load():
            if p["path"] and os.path.abspath(p["path"]) == path:
                return p
    return None


def _resolve(project, projects):
    """A selector -> project dict. Accepts an exact id, a unique id
    prefix ("proj-00", even just "7"), or an exact case-insensitive
    name. None if nothing (or several) match."""
    sel = str(project or "").strip()
    if not sel:
        return None
    lowered = sel.lower()
    for p in projects:
        if p["id"] == sel:
            return p
    if re.match(r"(proj-)?\d+$", lowered):
        num = lowered.rsplit("-", 1)[-1].lstrip("0") or "0"
        hits = [p for p in projects
                if (p["id"].split("-")[1].lstrip("0") or "0") == num]
        if len(hits) == 1:
            return hits[0]
        return None
    hits = [p for p in projects if p["name"].lower() == lowered]
    return hits[0] if len(hits) == 1 else None


def add(name, kind="brainstorm", path="", url="", notes="", tags=(),
        status=""):
    """Register a project; returns the stored dict. Raises ValueError on
    a bad kind/status or an empty name."""
    name = str(name or "").strip()
    if not name:
        raise ValueError("a project needs a name")
    kind = str(kind or "brainstorm").strip().lower()
    if kind not in KINDS:
        raise ValueError("kind must be one of %s" % (KINDS,))
    status = str(status or "").strip().lower() or _DEFAULT_STATUS[kind]
    if status not in STATUSES:
        raise ValueError("status must be one of %s" % (STATUSES,))
    if isinstance(tags, str):
        tags = [t for t in (x.strip() for x in tags.split(",")) if t]
    now = time.time()
    with _lock:
        projects = _load()
        project = {
            "id": _next_id(),
            "name": name,
            "kind": kind,
            "status": status,
            "path": os.path.abspath(os.path.expanduser(str(path))) if str(path).strip() else "",
            "url": str(url or "").strip(),
            "notes": str(notes or ""),
            "tags": [str(t).strip() for t in tags if str(t).strip()],
            "created_at": now,
            "updated_at": now,
        }
        projects.append(project)
        _save(projects)
    _notify()
    return project


def register_clone(url, dest):
    """The auto-registration a successful `git clone` flows through.
    Idempotent: a folder (or URL) already registered is updated in
    place (path/url refreshed), never duplicated. Returns the record."""
    url = str(url or "").strip()
    with _lock:
        projects = _load()
        existing = find_by_path(dest)
        if existing is None and url:
            existing = next((p for p in projects if p["url"] == url
                             and p["kind"] == "cloned"), None)
        if existing is not None:
            existing["url"] = url or existing["url"]
            existing["path"] = os.path.abspath(os.path.expanduser(str(dest)))
            existing["updated_at"] = time.time()
            _save(projects)
            _notify()
            return existing
        name = os.path.basename(os.path.normpath(str(dest))) or "cloned project"
        return add(name, kind="cloned", path=dest, url=url)


def update(project, **fields):
    """Patch one project (selector as in _resolve: id, id-prefix or
    name). Only the provided fields change; `updated_at` always bumps.
    Returns the updated dict, or None if nothing matched. Raises
    ValueError on a bad kind/status."""
    with _lock:
        projects = _load()
        target = _resolve(project, projects)
        if target is None:
            return None
        if "kind" in fields:
            kind = str(fields["kind"] or "").strip().lower()
            if kind not in KINDS:
                raise ValueError("kind must be one of %s" % (KINDS,))
            target["kind"] = kind
        if "status" in fields:
            status = str(fields["status"] or "").strip().lower()
            if status not in STATUSES:
                raise ValueError("status must be one of %s" % (STATUSES,))
            target["status"] = status
        if "name" in fields and str(fields["name"] or "").strip():
            target["name"] = str(fields["name"]).strip()
        for key in ("path", "url", "notes"):
            if key in fields:
                target[key] = str(fields[key] or "")
        if "tags" in fields:
            tags = fields["tags"]
            if isinstance(tags, str):
                tags = [t for t in (x.strip() for x in tags.split(",")) if t]
            target["tags"] = [str(t).strip() for t in (tags or []) if str(t).strip()]
        target["updated_at"] = time.time()
        _save(projects)
        out = dict(target)
    _notify()
    return out


def remove(project):
    """Forget one project (selector as in _resolve). True if removed.
    The folder on disk, if any, is left alone."""
    with _lock:
        projects = _load()
        target = _resolve(project, projects)
        if target is None:
            return False
        projects.remove(target)
        _save(projects)
    _notify()
    return True


def counts():
    """{"cloned": n, "developed": n, "brainstorm": n, "all": n}."""
    with _lock:
        projects = _load()
    out = {k: 0 for k in KINDS}
    for p in projects:
        out[p["kind"]] += 1
    out["all"] = len(projects)
    return out
