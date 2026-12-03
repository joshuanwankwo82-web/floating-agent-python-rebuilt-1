"""Intent-aware Capability Packs (Dynamic Tool RAG) for Friday's harness.

Sending all 130 tool schemas (~21k tokens) on every single voice/chat turn
wastes prefill latency, exhausts free-tier per-minute token budgets (e.g.
Groq 6k-12k TPM), and dilutes tool selection accuracy.

This module partitions Friday's catalog into cohesive Capability Packs:
  - `core` (always offered: search, memory, clock, panel management, and
    autonomous Browser/Todo/IDE/Dev task entrypoints)
  - Domain packs (`browser`, `tasks_calendar`, `files`, `mail_profile`,
    `settings_theme`, `media`, `projects`, `ide_core`, `ide_editor_ui`,
    `ide_git`) activated on demand from user prompt cues, open-IDE state,
    or prior tool calls (`expand_for_calls`).

Any custom/future tool not assigned to a known pack is treated as `core` so
new tools or test fixtures are never accidentally hidden.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CapabilityPack:
    name: str
    tools: frozenset[str]
    trigger_re: re.Pattern[str] | None = None


CORE_TOOLS = frozenset({
    "get_current_datetime",
    "web_search",
    "read_webpage",
    "remember",
    "recall",
    "forget",
    "open_app",
    "list_open_apps",
    "minimize_app",
    "restore_app",
    "maximize_app",
    "close_app",
    "agent_mode_on",
    "agent_mode_off",
    # High-level autonomous sub-agents stay reachable on every prompt:
    "browser_run_task",
    "todo_run_task",
    "ide_run_dev_task",
    "ide_workspace_task",
})

PACKS: tuple[CapabilityPack, ...] = (
    CapabilityPack(
        name="browser",
        tools=frozenset({
            "browser_navigate", "browser_click", "browser_fill",
            "browser_select_option", "browser_press_key", "browser_wait_for",
            "browser_read_text", "browser_get_html", "browser_get_links",
            "browser_evaluate", "browser_get_console_logs", "browser_screenshot",
            "browser_go_back", "browser_current_state", "browser_close",
            "browser_search", "browser_login", "list_saved_logins",
            "create_web_account",
        }),
        trigger_re=re.compile(
            r"(?:https?://|www\.|\b[a-z0-9-]+\.(?:com|org|net|io|ai|dev|gov|edu|co|app|gg|tv)\b|"
            r"\b(?:browser|chrome|web\s*page|web\s*site|site|url|link|tab|click|fill|"
            r"sign\s*(?:in|up|into)|log\s*(?:in|into)|login|register|account|password|"
            r"scrape|navigate|visit|go\s+to|screenshot|console|youtube|github|google|"
            r"reddit|amazon|twitter|x\.com|linkedin|anime|myanimelist)\b)",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="tasks_calendar",
        tools=frozenset({
            "add_task", "list_tasks", "complete_task", "delete_task",
            "update_task", "manage_task_lists",
            "list_calendar_events", "create_calendar_event",
        }),
        trigger_re=re.compile(
            r"\b(?:tasks?|to-?dos?|todos?|remind(?:er|ers)?|check\s*list|tick\s*off|"
            r"check\s*off|mark\s+(?:as\s+)?done|complete|calendar|events?|schedule|"
            r"meetings?|appointments?|deadlines?|agenda|notes?|notepad)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="files",
        tools=frozenset({
            "read_file", "write_file", "edit_file", "list_directory",
        }),
        trigger_re=re.compile(
            r"(?:[~/\\][A-Za-z0-9_.-]+|\.[a-z0-9]{1,5}\b|"
            r"\b(?:files?|folders?|director(?:y|ies)|paths?|disk|desktop|downloads?|"
            r"documents?|read|write|edit|save|create\s+a?\s*file|modify)\b)",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="mail_profile",
        tools=frozenset({
            "check_email", "read_email", "send_email",
            "get_profile", "update_profile",
        }),
        trigger_re=re.compile(
            r"(?:\S+@\S+\.\S+|\b(?:e-?mails?|mail|inbox|unread|send|reply|forward|"
            r"messages?|profile|bio|my\s+name|avatar|about\s+me|who\s+am\s+i)\b)",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="settings_theme",
        tools=frozenset({
            "list_ai_models", "check_ai_models", "add_ai_model", "remove_ai_model",
            "set_app_theme",
        }),
        trigger_re=re.compile(
            r"\b(?:models?|providers?|api\s*keys?|keys?|settings?|connect(?:ions?)?|"
            r"groq|gemini|mistral|openai|anthropic|claude|openrouter|deepseek|ollama|"
            r"theme|dark\s*mode|light\s*mode|appearance)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="media",
        tools=frozenset({
            "generate_image", "generate_video", "ide_generate_image",
        }),
        trigger_re=re.compile(
            r"\b(?:images?|pictures?|photos?|illustrations?|draw|paint|render|posters?|"
            r"logos?|icons?|wallpapers?|art|sketch|videos?|clips?|animations?|movies?)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="projects",
        tools=frozenset({
            "remember_project", "list_projects", "update_project", "forget_project",
        }),
        trigger_re=re.compile(
            r"\b(?:projects?|portfolio|codebases?|repositories|repos?|apps?\s+we\s+built)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="ide_core",
        tools=frozenset({
            "ide_open_folder", "ide_create_file", "ide_write_file", "ide_edit_file",
            "ide_create_folder", "ide_read_file", "ide_list_folder", "ide_workspace_tree",
            "ide_exists", "ide_rename", "ide_copy", "ide_move", "ide_search_workspace",
            "ide_analyze_file_for_deletion", "ide_delete_file",
            "ide_analyze_folder_for_deletion", "ide_delete_folder",
            "ide_run_file", "ide_run_project", "ide_build_project", "ide_stop_task",
            "ide_get_terminal_output", "ide_run_terminal_command",
            "ide_run_act_script", "ide_get_dev_skill",
            "ide_get_backend_skill", "ide_get_storage_skill",
            "ide_progress_update", "ide_report_build_status",
        }),
        trigger_re=re.compile(
            r"\b(?:ide|workspace|code|coding|program|script|function|class|bug|fix|"
            r"build|compile|test|pytest|terminal|shell|npm|pip|python|javascript|"
            r"typescript|react|qml|html|css|rust|go|refactor|implement|scaffold|"
            r"backend|frontend|database|api|server)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="ide_git",
        tools=frozenset({
            "ide_clone_repository", "ide_git_init", "ide_git_status", "ide_git_add",
            "ide_git_commit", "ide_git_push", "ide_git_pull", "ide_git_branch",
            "ide_git_checkout",
        }),
        trigger_re=re.compile(
            r"\b(?:git|github|gitlab|clone|commit|push|pull|branch|checkout|merge|diff|status|repo(?:sitory)?)\b",
            re.IGNORECASE,
        ),
    ),
    CapabilityPack(
        name="ide_editor_ui",
        tools=frozenset({
            "ide_set_theme", "ide_toggle_view", "ide_show_sidebar", "ide_open_in_browser",
            "ide_clear_terminal", "ide_list_tasks", "ide_run_task", "ide_zoom",
            "ide_set_opacity", "ide_toggle_always_on_top", "ide_toggle_maximize",
            "ide_undo", "ide_redo", "ide_editor_action", "ide_goto_line",
            "ide_find_replace", "ide_open_file", "ide_switch_tab",
            "ide_get_active_tab_content", "ide_save_file", "ide_save_all",
            "ide_list_open_tabs", "ide_close_tab", "ide_reveal_in_file_manager",
            "ide_open_in_integrated_terminal", "ide_copy_path",
        }),
        trigger_re=re.compile(
            r"\b(?:ide|tabs?|editor|sidebar|zoom|opacity|always\s+on\s+top|undo|redo|"
            r"goto\s+line|line\s+\d+|find\s+and\s+replace|active\s+tab|open\s+tabs?)\b",
            re.IGNORECASE,
        ),
    ),
)

_PACK_BY_NAME: dict[str, CapabilityPack] = {p.name: p for p in PACKS}
_TOOL_TO_PACK: dict[str, str] = {
    tool: pack.name for pack in PACKS for tool in pack.tools
}
_ALL_KNOWN_PACK_TOOLS: frozenset[str] = CORE_TOOLS | frozenset(_TOOL_TO_PACK.keys())

# Minimum catalog size before pack filtering engages (small test suites keep 100%).
MIN_CATALOG_FOR_ROUTING = 50


def active_pack_names_for_prompt(prompt_text: str, *, ide_open: bool = False) -> set[str]:
    """Determine which domain Capability Packs match `prompt_text`."""
    text = str(prompt_text or "")
    matched: set[str] = set()
    for pack in PACKS:
        if pack.trigger_re is not None and pack.trigger_re.search(text):
            matched.add(pack.name)
    if ide_open and ("files" in matched or "projects" in matched):
        matched.add("ide_core")
    return matched


def packs_unlocked_by_call(tool_name: str, args: dict | None = None) -> set[str]:
    """Packs that should unlock for subsequent steps after `tool_name` runs."""
    unlocked: set[str] = set()
    own = _TOOL_TO_PACK.get(tool_name)
    if own:
        unlocked.add(own)
    if tool_name in ("agent_mode_on", "ide_open_folder", "ide_clone_repository",
                     "ide_run_dev_task", "ide_workspace_task"):
        unlocked.update(("ide_core", "ide_git", "ide_editor_ui"))
    elif tool_name == "browser_run_task":
        unlocked.add("browser")
    elif tool_name == "todo_run_task":
        unlocked.add("tasks_calendar")
    elif tool_name == "open_app" and isinstance(args, dict):
        target = str(args.get("name") or "").strip().lower()
        if any(w in target for w in ("ide", "code")):
            unlocked.update(("ide_core", "ide_git", "ide_editor_ui"))
        elif any(w in target for w in ("browser", "chrome", "web")):
            unlocked.add("browser")
        elif any(w in target for w in ("todo", "to-do", "task", "note")):
            unlocked.add("tasks_calendar")
        elif "setting" in target:
            unlocked.add("settings_theme")
        elif any(w in target for w in ("image", "video")):
            unlocked.add("media")
    return unlocked


def select_specs(
    all_specs: list,
    prompt_text: str,
    *,
    ide_scoped: bool = False,
    extra_packs: set[str] | None = None,
    ide_open: bool = False,
) -> list:
    """Filter `all_specs` down to `core` + matched domain Capability Packs.

    Leaves `ide_scoped=True` runs and small catalogs (`< MIN_CATALOG_FOR_ROUTING`)
    untouched so IDE sessions and unit-test fakes see their exact schema list.
    """
    if ide_scoped or len(all_specs) < MIN_CATALOG_FOR_ROUTING:
        return list(all_specs)
    pack_names = active_pack_names_for_prompt(prompt_text, ide_open=ide_open)
    if extra_packs:
        pack_names |= set(extra_packs)
    allowed_names = set(CORE_TOOLS)
    for pname in pack_names:
        pack = _PACK_BY_NAME.get(pname)
        if pack is not None:
            allowed_names |= pack.tools
    # Any custom/unclassified tool stays visible by default.
    return [
        s for s in all_specs
        if s.name in allowed_names or s.name not in _ALL_KNOWN_PACK_TOOLS
    ]
