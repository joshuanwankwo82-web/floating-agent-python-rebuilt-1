"""To-do board tools backed by `todo_data.py`."""
from __future__ import annotations

import datetime
import re

import todo_data as _default_todo

from . import agent_tools_attr


def _td():
    return agent_tools_attr("_todo", _default_todo)


def _long_due(task):
    """'Monday 24 November 2026, 5:00 PM' (or the raw text for old tasks)."""
    todo = _td()
    if not task.get("due_date"):
        return ""
    if not todo.has_date(task):
        return task["due_date"]
    day = datetime.date.fromisoformat(task["due_date"])
    text = f"{day.strftime('%A')} {day.day} {day.strftime('%B %Y')}"
    if task.get("due_time"):
        text += ", " + todo.fmt_time(task["due_time"])
    return text


def _pick_task(which, status, verb):
    """(task, None) or (None, message) for a number or words from a title."""
    todo = _td()
    which = (which or "").strip()
    if not which:
        return None, f"Say which task to {verb} (its number or words from it)."
    matches = todo.find(which, status=status)
    scope = "pending " if status == "pending" else ""
    if not matches:
        if which.lstrip("#").isdigit():
            return None, f"No {scope}task #{which.lstrip('#')} found."
        return None, f"No {scope}task matching '{which}' found."
    if len(matches) > 1:
        lines = [f"#{m['id']}: {m['text']} ({todo.list_name(m['list_id'])})" for m in matches[:12]]
        return None, (f"More than one {scope}task matches — tell me the exact number:\n"
                      + "\n".join(lines))
    return matches[0], None


def add_task(text: str, due: str = "", list_name: str = "", priority: str = "",
             notes: str = "", subtask_of: str = "") -> str:
    """Adds a task to the user's to-do list (the same list the To-do panel
    shows, updated live).

    Args:
        text: what the task is, short ("Buy milk", "Send the invoice").
        due: optional due date/time in the user's words or ISO.
        list_name: which list, e.g. "Work" or "Personal".
        priority: "high", "medium", "low" or "" (none).
        notes: optional details.
        subtask_of: make this a subtask of that task.
    """
    todo = _td()
    parent_id = None
    if (subtask_of or "").strip():
        parent, err = _pick_task(subtask_of, "all", "add a subtask to")
        if err:
            return err
        parent_id = parent["id"]
    made_list = None
    list_name = (list_name or "").strip()
    try:
        if list_name and parent_id is None and todo.find_list(list_name) is None:
            bare = re.sub(r"\s+list$", "", list_name, flags=re.I).strip() or list_name
            if todo.find_list(bare) is None:
                made_list = todo.add_list(bare[:1].upper() + bare[1:])
            list_name = bare
        task = todo.add(text, list_id=list_name or None, due=due, priority=priority,
                        notes=notes, parent_id=parent_id)
    except ValueError as exc:
        return f"Couldn't add that task: {exc}"
    where = (f"as a subtask of #{parent_id}" if parent_id
             else f"to {todo.list_name(task['list_id'])}")
    msg = f"Added task #{task['id']} {where}: {task['text']}"
    if due:
        long_due = _long_due(task)
        msg += f" — due {due}" + (f" ({long_due})" if long_due and long_due != due else "")
        if not todo.has_date(task):
            msg += " (kept as written; not a date I could read, so no reminder)"
        elif task["due_time"]:
            msg += "; I'll remind you then"
    if task["priority"]:
        msg += f"; {task['priority']} priority"
    if made_list:
        msg += f" (I made a new list called {made_list['name']} for it)"
    return msg + "."


def list_tasks(status: str = "pending", list_name: str = "", view: str = "") -> str:
    """Lists the user's to-do tasks, grouped, with numbers, lists, due
    dates, priorities and subtask progress.

    Args:
        status: "pending", "in progress", "done", or "all".
        list_name: only this list (e.g. "Work").
        view: "today", "planned", or "" for the normal listing.
    """
    todo = _td()
    status = re.sub(r"[\s_\-]+", " ", (status or "pending").strip().lower())
    doing_only = status in ("in progress", "doing", "started", "progress")
    if doing_only:
        status = "pending"
    if status not in ("pending", "done", "all"):
        status = "pending"
    show = {"pending": "active", "done": "done", "all": "all"}[status]
    tasks = todo.all_tasks()
    if (view or "").strip().lower() in ("today", "planned"):
        name = view.strip().lower()
    elif (list_name or "").strip():
        found = todo.find_list(list_name)
        if found is None:
            names = ", ".join(i["name"] for i in todo.lists())
            return f"No list called {list_name}. The lists are: {names}."
        name = "list:" + found["id"]
    elif status == "done":
        name = "completed"
    else:
        name = "all"
    sections = todo.view(name, show=show, tasks=tasks)
    if doing_only:
        sections = [(title, [t for t in items if todo.column(t) == "doing"])
                    for title, items in sections]
        sections = [(title, items) for title, items in sections if items]
        if not sections:
            return "Nothing is in progress right now."
    if not sections:
        label = {"pending": "pending ", "done": "done "}.get(status, "")
        where = f" in {todo.find_list(list_name)['name']}" if name.startswith("list:") else ""
        return f"No {label}tasks{where}." if name not in ("today", "planned") \
            else f"Nothing {'due today or overdue' if name == 'today' else 'with a due date'}."
    lines = []
    for title, items in sections:
        if title:
            lines.append(f"{title}:")
        for t in items:
            lines.append(("  " if title else "") + todo.describe(
                t, with_list=not name.startswith("list:") and title not in
                {i["name"] for i in todo.lists()}, tasks=tasks))
            for sub in todo.subtasks(t["id"], tasks):
                if show == "active" and sub["status"] == "done":
                    continue
                mark = "✓" if sub["status"] == "done" else "-"
                lines.append(("    " if title else "  ") + f"{mark} #{sub['id']}: {sub['text']}")
    return "\n".join(lines)


def complete_task(which: str, undo: bool = False) -> str:
    """Ticks a task off (its subtasks too).

    Args:
        which: a task number ("12" or "#12") or words from its title.
        undo: True puts a done task back on the list instead.
    """
    todo = _td()
    task, err = _pick_task(which, "done" if undo else "pending",
                           "reopen" if undo else "tick off")
    if err:
        return err
    todo.set_done(task["id"], not undo)
    if undo:
        return f"Put task #{task['id']} back on the list: {task['text']}"
    return f"Marked task #{task['id']} done: {task['text']}"


def delete_task(which: str) -> str:
    """Deletes a task outright (with its subtasks).

    Args:
        which: a task number or words from its title (pending or done).
    """
    todo = _td()
    task, err = _pick_task(which, "all", "delete")
    if err:
        return err
    n = todo.delete(task["id"])
    extra = f" and its {n - 1} subtask{'s' if n > 2 else ''}" if n > 1 else ""
    return f"Deleted task #{task['id']}{extra}: {task['text']}"


def update_task(which: str, text: str = "", due: str = "", list_name: str = "",
                priority: str = "", notes: str = "", remind: str = "",
                status: str = "") -> str:
    """Changes a task: rename it, move it between columns, or edit due/list/priority/notes/remind.

    Args:
        which: the task number or words from its title.
        text: a new title.
        due: a new due date/time, or "none" to clear it.
        list_name: move it to this list.
        priority: "high", "medium", "low" or "none".
        notes: new notes ("none" clears them).
        remind: "on" or "off".
        status: "to do", "in progress" or "done".
    """
    todo = _td()
    task, err = _pick_task(which, "all", "change")
    if err:
        return err
    fields = {}
    if (text or "").strip():
        fields["text"] = text
    if (due or "").strip():
        fields["due"] = "" if due.strip().lower() in ("none", "no", "clear", "remove") else due
    if (list_name or "").strip():
        fields["list_id"] = list_name
    if (priority or "").strip():
        fields["priority"] = priority
    if (notes or "").strip():
        fields["notes"] = "" if notes.strip().lower() in ("none", "clear") else notes
    if (remind or "").strip():
        fields["remind"] = remind.strip().lower() in ("on", "yes", "true", "1")
    if (status or "").strip():
        try:
            fields["column"] = todo.normalize_column(status)
        except ValueError as exc:
            return f"Couldn't change task #{task['id']}: {exc}."
    if not fields:
        return "Tell me what to change (title, status, due, list, priority, notes or reminder)."
    try:
        updated = todo.update(task["id"], **fields)
    except ValueError as exc:
        return f"Couldn't change task #{task['id']}: {exc}"
    msg = f"Updated task #{updated['id']}: {todo.describe(updated)}"
    if "column" in fields:
        msg += f" — now in {todo.COLUMN_TITLES[todo.column(updated)]}"
    if fields.get("due") and not todo.has_date(updated):
        msg += " (the due text was kept as written; it isn't a date I could read)"
    return msg


def manage_task_lists(action: str = "show", name: str = "", new_name: str = "") -> str:
    """Shows or manages the to-do lists (e.g. Personal, Work, Groceries).

    Args:
        action: "show", "add", "rename", "delete", or "clear_completed".
        name: the list to act on (or the new list's name for "add").
        new_name: the new name, for "rename".
    """
    todo = _td()
    action = (action or "show").strip().lower().replace(" ", "_")
    try:
        if action in ("show", "list", ""):
            counts = todo.counts()["lists"]
            return "Lists: " + ", ".join(
                f"{i['name']} ({counts.get(i['id'], 0)} open)" for i in todo.lists())
        if action in ("add", "create", "new"):
            made = todo.add_list(name)
            return f"Created the list {made['name']}."
        if action == "clear_completed" and not (name or "").strip():
            return f"Cleared {todo.clear_completed()} completed task(s) from every list."
        found = todo.find_list(name)
        if found is None:
            names = ", ".join(i["name"] for i in todo.lists())
            return f"No list called {name!r}. The lists are: {names}."
        if action == "rename":
            todo.rename_list(found["id"], new_name)
            return f"Renamed {found['name']} to {new_name.strip()}."
        if action in ("delete", "remove"):
            n = todo.delete_list(found["id"])
            return f"Deleted the list {found['name']} and its {n} task(s)."
        if action == "clear_completed":
            n = todo.clear_completed(found["id"])
            return f"Cleared {n} completed task(s) from {found['name']}."
    except ValueError as exc:
        return f"Couldn't do that: {exc}"
    return "Unknown action — use show, add, rename, delete or clear_completed."
