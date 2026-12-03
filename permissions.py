"""Friday's permissions: what he is allowed to do on this computer.

Settings -> Permissions shows every entry below with an on/off switch.
The choice is saved per user (``~/.friday/permissions.json``, next to
the rest of Friday's own data) and enforced where it matters:

* tool permissions -- a tool whose permission is off is not offered to
  any AI model (agent_tools.get_active_* / get_ide_chat_*), and
  agent_tools.call_tool() refuses it as a backstop with a short message
  the model can relay ("Running code is turned off in Settings ->
  Permissions");
* "microphone"     -- the voice-chat gate won't open the mic
  (agent_overlay.CircleOverlay._voice_driver_factory), and switching it
  off closes a mic that's already listening;
* "voice_replies"  -- Friday's answers are shown, not spoken (asking for
  Read aloud in Chat still works -- that's an explicit request);
* "announcements"  -- spoken pill names and "the IDE is done" updates.

Some permissions only make sense on top of another ("Run code" needs
the coding workspace): ``requires`` names that parent, and a child is
only effective while its parent is on too.

Everything defaults to on (Friday's behaviour before this existed).
This module is plain Python -- no Qt -- so any thread may ask.
"""
import json
import os
import threading

_VERSION = 1

# (id, title) -- the order Settings shows the groups in
GROUPS = [
    ("voice", "Voice"),
    ("internet", "Internet"),
    ("accounts", "Accounts & email"),
    ("files", "Files"),
    ("apps", "Apps & windows"),
    ("coding", "Coding workspace"),
    ("personal", "Personal data"),
]

# Every permission. `tools` lists the agent_tools tool names it covers;
# `sensitive` marks the ones worth a second thought (shown with a badge).
PERMISSIONS = [
    # -- voice --------------------------------------------------------------
    dict(id="microphone", group="voice", icon="mic",
         title="Microphone",
         description="Listen for your voice when you hold the circle to start voice chat.",
         off_note="Voice chat can't start — type to Friday instead.",
         tools=()),
    dict(id="voice_replies", group="voice", icon="speaker",
         title="Spoken replies",
         description="Read his answers aloud through your speakers.",
         off_note="Replies are shown as text. Read aloud in Chat still works when you ask.",
         tools=()),
    dict(id="announcements", group="voice", icon="bell",
         title="Spoken status updates",
         description="Say when a panel finishes work and name a pill when you hover it.",
         off_note="Panels still change colour — Friday just stays quiet.",
         tools=()),
    # -- internet -----------------------------------------------------------
    dict(id="web_search", group="internet", icon="search",
         title="Web research",
         description="Search and read websites in the background to answer your questions — nothing opens on your screen.",
         off_note="Answers come from the AI model alone.",
         tools=("web_search", "read_webpage")),
    dict(id="browser", group="internet", icon="globe", sensitive=True,
         title="Browser control",
         description="Do hands-on web tasks in the Browser panel while you watch: open pages, click, fill in forms.",
         off_note="Friday won't browse or act on websites.",
         tools=("browser_navigate", "browser_click", "browser_fill",
                "browser_select_option", "browser_press_key", "browser_wait_for",
                "browser_read_text", "browser_get_html", "browser_get_links",
                "browser_evaluate", "browser_get_console_logs", "browser_screenshot",
                "browser_go_back", "browser_current_state", "browser_close",
                "browser_search", "browser_run_task")),
    # -- accounts & email -----------------------------------------------------
    dict(id="web_logins", group="accounts", icon="lock", sensitive=True, requires="browser",
         title="Sign in to websites",
         description="Sign in with the logins in Profile › Web passwords, and save new ones you type in the Browser.",
         off_note="Friday won't use or save web passwords — he'll ask you to sign in yourself.",
         tools=("browser_login", "list_saved_logins")),
    dict(id="web_signup", group="accounts", icon="userplus", sensitive=True, requires="browser",
         title="Create website accounts",
         description="Sign up on websites with his own email and a password he makes up (saved to Web passwords).",
         off_note="Friday won't register new accounts anywhere.",
         tools=("create_web_account",)),
    dict(id="email_read", group="accounts", icon="mail",
         title="Read Friday's email",
         description="Check his own inbox (Profile › Friday's email) for verification codes and links.",
         off_note="Friday can't open his inbox — you'll confirm sign-ups yourself.",
         tools=("check_email", "read_email")),
    dict(id="email_send", group="accounts", icon="send", sensitive=True,
         title="Send email",
         description="Send messages from his own email address when you ask.",
         off_note="Friday won't send any email.",
         tools=("send_email",)),
    # -- files --------------------------------------------------------------
    dict(id="files_read", group="files", icon="document",
         title="Read files",
         description="Open and read files and list folders on this computer.",
         off_note="Friday can't look inside your files or folders.",
         tools=("read_file", "list_directory")),
    dict(id="files_write", group="files", icon="edit", sensitive=True,
         title="Create & change files",
         description="Write new files and edit existing ones outside the coding workspace.",
         off_note="Friday can't save or change your files.",
         tools=("write_file", "edit_file")),
    # -- apps ---------------------------------------------------------------
    dict(id="apps", group="apps", icon="apps",
         title="Open & arrange panels",
         description="Open, close, minimize, restore and maximize his panels and apps.",
         off_note="You open and arrange panels yourself (the circle's menu still works).",
         tools=("open_app", "list_open_apps", "minimize_app", "restore_app",
                "maximize_app", "close_app")),
    dict(id="media", group="apps", icon="image",
         title="Create images & videos",
         description="Make pictures and short clips with the Image and Video Generation engines.",
         off_note="Friday won't generate images or videos.",
         tools=("generate_image", "generate_video")),
    dict(id="appearance", group="apps", icon="palette",
         title="Change the theme",
         description="Switch every panel between the grey, black and white looks.",
         off_note="Only you change the theme.",
         tools=("set_app_theme",)),
    dict(id="ai_models", group="apps", icon="key", sensitive=True,
         title="Manage AI models & keys",
         description="See and check the models in Keys & Connect, and add or remove ones you give him.",
         off_note="Friday can't see or change Keys & Connect.",
         tools=("list_ai_models", "check_ai_models", "add_ai_model", "remove_ai_model")),
    # -- coding -------------------------------------------------------------
    dict(id="workspace", group="coding", icon="code",
         title="Coding workspace",
         description="Open the IDE, browse the project and write or edit code in it.",
         off_note="Friday can't open or work in the IDE.",
         tools=("agent_mode_on", "agent_mode_off", "ide_*")),
    dict(id="run_code", group="coding", icon="terminal", sensitive=True, requires="workspace",
         title="Run code & terminal commands",
         description="Run files, builds, tasks and commands in the IDE's terminal.",
         off_note="Friday writes code but you run it.",
         tools=("ide_run_file", "ide_run_project", "ide_build_project",
                "ide_run_terminal_command", "ide_run_task", "ide_run_act_script",
                "ide_open_in_integrated_terminal", "ide_stop_task")),
    dict(id="delete_files", group="coding", icon="trash", sensitive=True, requires="workspace",
         title="Delete files & folders",
         description="Remove files and folders from the workspace (always after checking what uses them).",
         off_note="Nothing gets deleted — Friday will tell you what to remove.",
         tools=("ide_delete_file", "ide_delete_folder",
                "ide_analyze_file_for_deletion", "ide_analyze_folder_for_deletion")),
    dict(id="git", group="coding", icon="branch", requires="workspace",
         title="Git & repositories",
         description="Clone repositories, commit, switch branches, push and pull.",
         off_note="Friday won't touch version control.",
         tools=("ide_git_init", "ide_git_status", "ide_git_add", "ide_git_commit",
                "ide_git_push", "ide_git_pull", "ide_git_branch", "ide_git_checkout",
                "ide_clone_repository")),
    # -- personal -----------------------------------------------------------
    dict(id="profile", group="personal", icon="user",
         title="Know your profile",
         description="Use Settings › Profile — your name, bio, interests, goals and links — to help you. Never passwords.",
         off_note="Friday won't read your profile; he'll treat you as a new user.",
         tools=("get_profile",)),
    dict(id="profile_edit", group="personal", icon="edit", requires="profile",
         title="Update your profile",
         description="Change your profile's text fields and links when you ask him to.",
         off_note="Only you edit your profile.",
         tools=("update_profile",)),
    dict(id="memory", group="personal", icon="memory",
         title="Memory",
         description="Remember things you tell him and recall them later, "
                     "including his projects registry (cloned, developed "
                     "and brainstormed work).",
         off_note="Friday won't save or look up memories.",
         tools=("remember", "recall", "forget",
                "remember_project", "list_projects", "update_project",
                "forget_project")),
    dict(id="calendar", group="personal", icon="calendar",
         title="Calendar",
         description="See your upcoming events and add new ones.",
         off_note="Friday can't read or change your calendar.",
         tools=("list_calendar_events", "create_calendar_event")),
    dict(id="tasks", group="personal", icon="check",
         title="To-do list",
         description="Add, change, tick off and organise your tasks and lists (the To-do panel).",
         off_note="Friday won't manage your to-dos (the To-do panel still works for you).",
         tools=("add_task", "list_tasks", "complete_task", "delete_task",
                "update_task", "manage_task_lists", "todo_run_task")),
]

# Tools that need no permission (harmless, read-only facts).
ALWAYS_ALLOWED = frozenset({"get_current_datetime"})

_BY_ID = {p["id"]: p for p in PERMISSIONS}
for _p in PERMISSIONS:
    _p.setdefault("sensitive", False)
    _p.setdefault("requires", "")
    _p.setdefault("default", True)
del _p

_LOCK = threading.RLock()
_cache = None            # {"path", "mtime", "allowed"}
_listeners = []
_path_override = None


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
def _data_dir():
    mem = None
    try:
        import sys
        mem = sys.modules.get("memory")
        if mem is not None:
            return mem.get_memory_dir()
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("FRIDAY_MEMORY_PATH") or os.path.join(os.path.expanduser("~"), ".friday")


def path():
    """Where the choices are saved."""
    return _path_override or os.path.join(_data_dir(), "permissions.json")


def set_path(file_path):
    """Use another file (tests). None goes back to the default."""
    global _path_override, _cache
    with _LOCK:
        _path_override = file_path
        _cache = None
        _usage["data"] = None


def _defaults():
    return {p["id"]: bool(p["default"]) for p in PERMISSIONS}


def _load():
    """The saved choices, re-read when the file changed (e.g. a standalone
    Settings window in another process saved them)."""
    global _cache
    file_path = path()
    try:
        mtime = os.path.getmtime(file_path)
    except OSError:
        mtime = None
    with _LOCK:
        if _cache is not None and _cache["path"] == file_path and _cache["mtime"] == mtime:
            return _cache["allowed"]
        allowed = _defaults()
        if mtime is not None:
            try:
                with open(file_path, encoding="utf-8") as fh:
                    saved = json.load(fh).get("allowed", {})
                for key, value in saved.items():
                    if key in allowed:
                        allowed[key] = bool(value)
            except Exception:  # noqa: BLE001 -- unreadable file: defaults
                pass
        _cache = {"path": file_path, "mtime": mtime, "allowed": allowed}
        return allowed


def _save(allowed):
    global _cache
    file_path = path()
    os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
    tmp = file_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"version": _VERSION, "allowed": allowed}, fh, indent=2, sort_keys=True)
    os.replace(tmp, file_path)
    try:
        mtime = os.path.getmtime(file_path)
    except OSError:
        mtime = None
    _cache = {"path": file_path, "mtime": mtime, "allowed": dict(allowed)}


def _notify(changed):
    for fn in list(_listeners):
        try:
            fn(changed)
        except Exception:  # noqa: BLE001
            pass
    try:
        import friday_bus
        friday_bus.publish("permissions.changed", {"changed": list(changed)}, source="permissions")
    except Exception:  # noqa: BLE001
        pass


def add_listener(fn):
    """fn(changed_ids) after any change made in this process."""
    if fn not in _listeners:
        _listeners.append(fn)


def remove_listener(fn):
    try:
        _listeners.remove(fn)
    except ValueError:
        pass


# ---------------------------------------------------------------------------
# queries
# ---------------------------------------------------------------------------
def get(permission_id):
    """The user's own switch for this permission (ignores `requires`)."""
    if permission_id not in _BY_ID:
        raise KeyError(permission_id)
    return _load()[permission_id]


def is_allowed(permission_id):
    """True when Friday may do this: its switch is on, and so is the
    switch of whatever it requires."""
    perm = _BY_ID.get(permission_id)
    if perm is None:
        return True
    allowed = _load()
    if not allowed.get(permission_id, True):
        return False
    parent = perm["requires"]
    return not parent or allowed.get(parent, True)


def set_allowed(permission_id, on):
    if permission_id not in _BY_ID:
        raise KeyError(permission_id)
    with _LOCK:
        allowed = dict(_load())
        if allowed[permission_id] == bool(on):
            return
        allowed[permission_id] = bool(on)
        _save(allowed)
    _notify([permission_id])


def set_many(values):
    """{id: bool, ...} in one save/notify."""
    with _LOCK:
        allowed = dict(_load())
        changed = [k for k, v in values.items() if k in allowed and allowed[k] != bool(v)]
        if not changed:
            return []
        for key in changed:
            allowed[key] = bool(values[key])
        _save(allowed)
    _notify(changed)
    return changed


def reset():
    """Everything back to its default (all on)."""
    return set_many(_defaults())


def snapshot():
    """{id: switch} for every permission."""
    return dict(_load())


def permission_for_tool(tool_name):
    """The permission id covering `tool_name`, or None (always allowed).
    A specific listing wins over the `ide_*` catch-all."""
    if tool_name in ALWAYS_ALLOWED:
        return None
    wildcard = None
    for perm in PERMISSIONS:
        for pattern in perm["tools"]:
            if pattern == tool_name:
                return perm["id"]
            if pattern.endswith("*") and tool_name.startswith(pattern[:-1]):
                wildcard = wildcard or perm["id"]
    return wildcard


def tool_allowed(tool_name):
    perm = permission_for_tool(tool_name)
    if perm is None:
        return True
    # an ide_* tool with its own permission also needs the workspace
    return is_allowed(perm) and (not tool_name.startswith("ide_") or is_allowed("workspace"))


def denied_message(tool_name):
    """What call_tool() hands back to the model for a refused tool."""
    perm = _BY_ID.get(permission_for_tool(tool_name) or "")
    if perm is None:
        return f"Error: '{tool_name}' isn't allowed."
    blocked = perm
    if perm["requires"] and not get(perm["requires"]):
        blocked = _BY_ID[perm["requires"]]
    elif tool_name.startswith("ide_") and not get("workspace"):
        blocked = _BY_ID["workspace"]
    return (f"Permission denied: \"{blocked['title']}\" is turned off in "
            "Settings -> Permissions, so Friday can't do this. Tell the user "
            "it's switched off and that they can turn it back on there if "
            "they want you to.")


# ---------------------------------------------------------------------------
# Permissions belong to the user: Friday can't read or change them
# ---------------------------------------------------------------------------
def protected_files():
    """Files no tool may touch (by path or by name)."""
    return [path(), usage_path()]


def _norm(text):
    return str(text).replace("\\", "/").lower()


def touches_protected(arguments):
    """True when a tool call's arguments point at a Permissions file -- a
    write_file / edit_file / terminal command aimed at Friday's own
    switches. The user changes them in Settings -> Permissions only.

    Matches the file's full path, or its name together with Friday's data
    folder (e.g. "cd ~/.friday && ... permissions.json"), so a project's
    own permissions.json elsewhere is not affected."""
    files = protected_files()
    full = [_norm(os.path.abspath(f)) for f in files]
    names = [os.path.basename(f).lower() for f in files]
    folder = _norm(os.path.abspath(os.path.dirname(files[0])))
    markers = {folder, "/" + os.path.basename(folder.rstrip("/")) + "/",
               "/" + os.path.basename(folder.rstrip("/")) + " "}

    def scan(value):
        if isinstance(value, str):
            low = _norm(os.path.expanduser(value)) if len(value) < 400 else _norm(value)
            if any(f in low for f in full):
                return True
            if any(n in low for n in names):
                return any(m in low or low.endswith(m.strip()) for m in markers) \
                    or any(m in _norm(value) for m in markers)
            return False
        if isinstance(value, dict):
            return any(scan(v) for v in value.values())
        if isinstance(value, (list, tuple)):
            return any(scan(v) for v in value)
        return False
    return scan(arguments or {})


PROTECTED_MESSAGE = ("Refused: that touches Settings -> Permissions, which only the user can "
                     "change (in the Settings panel). Friday never edits his own permissions -- "
                     "if something is switched off, tell the user and let them decide.")


# ---------------------------------------------------------------------------
# what Friday actually used (shown under each switch in Settings)
# ---------------------------------------------------------------------------
_usage = {"data": None}
_usage_listeners = []


def usage_path():
    return os.path.join(os.path.dirname(path()), "permission_usage.json")


def _usage_data():
    if _usage["data"] is None:
        try:
            with open(usage_path(), encoding="utf-8") as fh:
                data = json.load(fh)
            _usage["data"] = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            _usage["data"] = {}
    return _usage["data"]


def record_use(tool_name):
    """Count one use of `tool_name` against its permission."""
    perm = permission_for_tool(tool_name)
    if perm is None:
        return
    import time as _time
    with _LOCK:
        data = _usage_data()
        row = data.setdefault(perm, {"count": 0, "last": 0, "tool": ""})
        row["count"] = int(row.get("count", 0)) + 1
        row["last"] = _time.time()
        row["tool"] = tool_name
        try:
            os.makedirs(os.path.dirname(usage_path()), exist_ok=True)
            tmp = usage_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            os.replace(tmp, usage_path())
        except OSError:
            pass
        listeners = list(_usage_listeners)
    for fn in listeners:
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


def usage():
    """{permission id: {"count", "last" (unix time), "tool"}}"""
    with _LOCK:
        return {k: dict(v) for k, v in _usage_data().items()}


def clear_usage():
    with _LOCK:
        _usage["data"] = {}
        try:
            os.remove(usage_path())
        except OSError:
            pass
        listeners = list(_usage_listeners)
    for fn in listeners:
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


def add_usage_listener(fn):
    if fn not in _usage_listeners:
        _usage_listeners.append(fn)


def remove_usage_listener(fn):
    try:
        _usage_listeners.remove(fn)
    except ValueError:
        pass


def filter_tool_names(names):
    return [n for n in names if tool_allowed(n)]


def describe():
    """Groups with their permissions and live switch state (for Settings)."""
    allowed = _load()
    out = []
    for group_id, group_title in GROUPS:
        rows = []
        for perm in PERMISSIONS:
            if perm["group"] != group_id:
                continue
            parent = perm["requires"]
            rows.append(dict(
                id=perm["id"], title=perm["title"], description=perm["description"],
                offNote=perm["off_note"], icon=perm["icon"],
                sensitive=perm["sensitive"], on=allowed[perm["id"]],
                requires=parent,
                requiresTitle=_BY_ID[parent]["title"] if parent else "",
                blocked=bool(parent) and not allowed.get(parent, True),
                actions=_count_tools(perm)))
        out.append(dict(id=group_id, title=group_title, permissions=rows))
    return out


def _count_tools(perm):
    if perm["id"] == "workspace":
        # its own tools, minus those with a more specific permission
        try:
            import tool_schemas
            names = [s["function"]["name"] for s in tool_schemas.TOOL_SCHEMAS]
        except Exception:  # noqa: BLE001
            return 0
        return sum(1 for n in names if permission_for_tool(n) == "workspace")
    return len(perm["tools"])
