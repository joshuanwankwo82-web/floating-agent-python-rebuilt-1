"""UI-free declarative registry for Friday's desktop panels.

Extracted from `app_panels.py` so callers (`launcher.py`, `agent_overlay.py`,
`agent_tools.py`, `harness/tool_packs.py`, plugin installers) can inspect or
register panels without importing Tkinter, Qt, or the IDE module.

`KNOWN_APPS`, `EMBEDDABLE_APPS`, and `CUSTOM_PANEL_APPS` are single shared
mutable containers re-exported verbatim by `app_panels.py`, so in-place test
registrations on `app_panels.KNOWN_APPS` stay 1:1 with `panel_registry`.
"""
from __future__ import annotations

from dataclasses import dataclass

import friday_bus


@dataclass(frozen=True)
class PanelSpec:
    key: str
    label: str
    aliases: tuple[str, ...]
    kind: str = "custom"  # "ide" | "custom" | "embeddable" | "native"


KNOWN_APPS: dict[str, dict] = {
    "ide": {
        "label": "IDE",
        "aliases": ("ide", "the ide", "friday ide", "fridays ide",
                    "code editor", "the code editor"),
    },
    "browser": {
        "label": "Browser",
        "aliases": ("browser", "web browser", "the browser", "friday browser",
                    "fridays browser", "friday's browser", "browser panel",
                    "internet", "the internet", "web",
                    "chrome", "google chrome", "chrome browser"),
    },
    "todo": {
        "label": "To-do",
        "aliases": ("todo", "to-do", "to do", "todo list", "to-do list", "to do list",
                    "todos", "to-dos", "tasks", "my tasks", "task list", "tasks panel",
                    "checklist", "reminders list",
                    "notepad", "note pad", "notes", "my notes"),
    },
    "settings": {
        "label": "Settings",
        "aliases": ("settings", "settings panel", "ai settings", "model settings",
                    "api settings", "ai models", "model manager"),
    },
    "chat": {
        "label": "Chat",
        "aliases": ("chat", "chat panel", "open chat", "new chat"),
    },
    "profile": {
        "label": "Profile",
        "aliases": ("profile", "profile panel", "my profile", "user profile"),
    },
    "image_gen": {
        "label": "Image Generation",
        "aliases": ("image generation", "image gen", "image gen panel",
                    "generate an image", "image generator"),
    },
    "video_gen": {
        "label": "Video Generation",
        "aliases": ("video generation", "video gen", "video gen panel",
                    "generate a video", "video generator"),
    },
}

EMBEDDABLE_APPS: set[str] = set()
CUSTOM_PANEL_APPS: set[str] = {
    "todo", "settings", "chat", "profile", "image_gen", "video_gen", "browser",
}


def resolve_app_key(name: str | None) -> str | None:
    """Turn a spoken/typed app name into a `KNOWN_APPS` key, or None."""
    n = (name or "").strip().lower()
    if not n:
        return None
    if n in KNOWN_APPS:
        return n
    for key, meta in KNOWN_APPS.items():
        if n in meta.get("aliases", ()):
            return key
    return None


def known_app_labels() -> str:
    return ", ".join(meta["label"] for meta in KNOWN_APPS.values())


def list_panel_specs() -> list[PanelSpec]:
    specs: list[PanelSpec] = []
    for key, meta in KNOWN_APPS.items():
        if key == "ide":
            kind = "ide"
        elif key in CUSTOM_PANEL_APPS:
            kind = "custom"
        elif key in EMBEDDABLE_APPS:
            kind = "embeddable"
        else:
            kind = "native"
        specs.append(PanelSpec(
            key=key,
            label=str(meta.get("label") or key),
            aliases=tuple(meta.get("aliases") or ()),
            kind=kind,
        ))
    return specs


def register_panel(
    key: str,
    label: str,
    aliases: tuple[str, ...] | list[str] = (),
    *,
    kind: str = "custom",
    extra: dict | None = None,
) -> PanelSpec:
    """Register or update a panel in `KNOWN_APPS` and emit `panels.registered`."""
    k = str(key or "").strip().lower()
    if not k:
        raise ValueError("Panel key must be non-empty")
    alias_tuple = tuple(str(a).strip().lower() for a in aliases if str(a).strip())
    entry = dict(extra or {})
    entry["label"] = str(label or k)
    entry["aliases"] = alias_tuple
    KNOWN_APPS[k] = entry
    if kind == "custom":
        CUSTOM_PANEL_APPS.add(k)
        EMBEDDABLE_APPS.discard(k)
    elif kind == "embeddable":
        EMBEDDABLE_APPS.add(k)
        CUSTOM_PANEL_APPS.discard(k)
    else:
        CUSTOM_PANEL_APPS.discard(k)
        EMBEDDABLE_APPS.discard(k)
    spec = PanelSpec(key=k, label=entry["label"], aliases=alias_tuple, kind=kind)
    friday_bus.publish("panels.registered", key=k, label=entry["label"], kind=kind)
    return spec


def unregister_panel(key: str) -> bool:
    """Remove a dynamically registered panel from `KNOWN_APPS`."""
    k = str(key or "").strip().lower()
    removed = KNOWN_APPS.pop(k, None) is not None
    CUSTOM_PANEL_APPS.discard(k)
    EMBEDDABLE_APPS.discard(k)
    if removed:
        friday_bus.publish("panels.unregistered", key=k)
    return removed
