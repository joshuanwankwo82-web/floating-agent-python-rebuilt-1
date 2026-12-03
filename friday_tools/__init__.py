"""Modular domain tool submodules extracted from `agent_tools.py`.

Each submodule focuses on one domain while `agent_tools.py` re-exports all
functions and preserves `TOOL_FUNCTIONS` / `TOOL_SCHEMAS` / `permissions`
1:1 parity and monkeypatch compatibility.
"""
from __future__ import annotations

import sys


def agent_tools_attr(name: str, default):
    """Look up `name` on `agent_tools` if loaded (honoring test monkeypatches)."""
    mod = sys.modules.get("agent_tools")
    if mod is not None and hasattr(mod, name):
        return getattr(mod, name)
    return default
