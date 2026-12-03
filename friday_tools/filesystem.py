"""Filesystem and clock tools for Friday."""
from __future__ import annotations

import datetime
import os

from . import agent_tools_attr

_MAX_READ_CHARS = 20_000  # keep replies (and TTS) from choking on huge files


def read_file(path: str) -> str:
    """Read and return the text content of a file on disk.

    Args:
        path: Absolute or relative filesystem path to the file to read.
    """
    path = os.path.expanduser(path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except FileNotFoundError:
        return f"Error: file not found: {path}"
    except IsADirectoryError:
        return f"Error: {path} is a directory, not a file."
    except Exception as exc:  # noqa: BLE001
        return f"Error reading {path}: {exc}"

    max_chars = agent_tools_attr("_MAX_READ_CHARS", _MAX_READ_CHARS)
    if len(content) > max_chars:
        remaining = len(content) - max_chars
        return content[:max_chars] + f"\n\n...[truncated, {remaining} more characters]"
    return content


def write_file(path: str, content: str) -> str:
    """Create a new file or overwrite an existing one with the given text content.

    Args:
        path: Absolute or relative filesystem path to write to. Parent
            directories are created automatically if they don't exist.
        content: The full text content to write to the file.
    """
    path = os.path.expanduser(path)
    try:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Wrote {len(content)} characters to {path}."
    except Exception as exc:  # noqa: BLE001
        return f"Error writing {path}: {exc}"


def edit_file(path: str, old_text: str, new_text: str) -> str:
    """Edit an existing file by replacing the first occurrence of some exact text with new text.

    Args:
        path: Absolute or relative filesystem path to the file to edit.
        old_text: The exact text to search for in the file (only the
            first occurrence is replaced).
        new_text: The text to replace it with.
    """
    path = os.path.expanduser(path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading {path}: {exc}"

    if old_text not in content:
        return f"Error: the given old_text was not found in {path}. No changes made."

    content = content.replace(old_text, new_text, 1)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Edited {path} successfully."
    except Exception as exc:  # noqa: BLE001
        return f"Error writing {path}: {exc}"


def list_directory(path: str = ".") -> str:
    """List the files and subfolders inside a directory.

    Args:
        path: Absolute or relative filesystem path to the directory to
            list. Defaults to the current working directory.
    """
    path = os.path.expanduser(path)
    try:
        entries = sorted(os.listdir(path))
    except Exception as exc:  # noqa: BLE001
        return f"Error listing {path}: {exc}"

    if not entries:
        return f"{path} is empty."

    lines = []
    for name in entries:
        full = os.path.join(path, name)
        prefix = "[dir]  " if os.path.isdir(full) else "       "
        lines.append(prefix + name)
    return "\n".join(lines)


def get_current_datetime() -> str:
    """Get the current local date, time, and day of the week."""
    now = datetime.datetime.now().astimezone()
    return now.strftime("%A, %B %d, %Y, %I:%M %p (UTC%z)")
