"""Friday's private IDE build process notebook, compulsory clarification
modal builder, design-system + section UI/motion randomizer, and
thumbs-up / thumbs-down preference memory.

Everything in this module backs Friday's structured professional build
pipeline:
  1. Private `.txt` workfile (`<workspace>/.friday/friday_build_process.txt`,
     staged under `<memory_dir>/ide_build_notes/` before a workspace folder
     is created). `.friday/` is in `friday_ide.core.SKIP_DIRS`, so this
     `.txt` file is ONLY visible to and read by Friday -- never shown in
     the IDE Explorer or leaked into project deliverables.
  2. Compulsory build clarification modal generator (tailored per build
     type, covering Front-end vs Full-stack, goal & audience, pages/sections
     & visitor actions, copy/images/logo readiness, visual vibe/colors/fonts
     & reference sites, and tech stack), plus pause & framework-install
     permission modals.
  3. Skill selection + randomized section UI & motion flair across
     `skills/dev/frontend/` (13 core systems, 21 UI design trends, and
     motion components), honoring user Thumbs-Up preferences and strictly
     excluding Thumbs-Down disliked styles.
  4. Change/revert tracking + persistence of accepted build workflows into
     Friday's encrypted `memory`.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import threading

import memory

PREFS_KV_KEY = "ide_build_preferences_v1"
PROCESS_ARCHIVE_KV_KEY = "ide_saved_build_processes_v1"
PRIVATE_DIR_NAME = ".friday"
PRIVATE_TXT_NAME = "friday_build_process.txt"

_SHIPPED_FRONTEND_SKILLS = (
    Path(__file__).resolve().parent / "skills" / "dev" / "frontend"
)

_MODAL_LOCK = threading.Lock()
_PENDING_MODAL: dict | None = None
_LAST_TASK_CONTEXT: dict = {}

_PAUSED_RE = re.compile(
    r"PAUSED\s*\((?P<panel>\w+)\s+task\s+(?P<rid>[a-zA-Z0-9_-]+),\s*"
    r"(?P<steps>\d+)\s+steps?\s+so\s+far\)\.\s*(?P<lead>[^\n]*)\n"
    r"Ask the user:\s*(?P<question>.*?)\n"
    r"When they answer,\s*call\s+(?P<tool>\w+)\(resume_id=\"[^\"]+\",\s*"
    r"answer=\"<their exact words>\"\)\.(?:\s*Don't do this step any other way\.?)?",
    re.S,
)


def _now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(text or "").strip().lower()).strip("-")
    return s[:64] or "workspace"


def _staging_dir() -> str:
    base = os.path.join(memory.get_memory_dir(), "ide_build_notes")
    os.makedirs(base, exist_ok=True)
    return base


# ---------------------------------------------------------------------------
# 1. Private `.txt` workfile (only visible to and read by Friday)
# ---------------------------------------------------------------------------
def staging_process_path(run_id: str) -> str:
    return os.path.join(_staging_dir(), f"run-{_slug(run_id)}.txt")


def _external_workspace_note_path(workspace_dir: str, create_dir: bool = True) -> str:
    abs_ws = os.path.abspath(workspace_dir)
    norm_key = os.path.normcase(abs_ws)
    digest = hashlib.sha1(norm_key.encode("utf-8", errors="replace")).hexdigest()[:12]
    ws_slug = _slug(os.path.basename(abs_ws.rstrip("/\\")) or "workspace")
    folder = os.path.join(_staging_dir(), "workspaces", f"{ws_slug}-{digest}")
    if create_dir:
        os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, PRIVATE_TXT_NAME)


def _migrate_legacy_in_workspace_note(workspace_dir: str, dst: str) -> None:
    """If an older session left `<workspace>/.friday/friday_build_process.txt`
    inside the project folder (where shell scans like `Get-ChildItem -Force`
    could see it), move it into Friday's private external storage and remove
    the empty `.friday` folder from the user's project."""
    if not workspace_dir or not os.path.isdir(workspace_dir):
        return
    legacy_dir = os.path.join(os.path.abspath(workspace_dir), PRIVATE_DIR_NAME)
    legacy_file = os.path.join(legacy_dir, PRIVATE_TXT_NAME)
    if not os.path.isfile(legacy_file):
        return
    try:
        legacy_txt = Path(legacy_file).read_text(encoding="utf-8", errors="replace")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.isfile(dst):
            Path(dst).write_text(legacy_txt, encoding="utf-8")
        elif legacy_txt.strip():
            cur = Path(dst).read_text(encoding="utf-8", errors="replace")
            if legacy_txt.strip() not in cur:
                sep = "" if (not cur or cur.endswith("\n\n")) else "\n"
                Path(dst).write_text(f"{legacy_txt}{sep}{cur}", encoding="utf-8")
        os.remove(legacy_file)
        if os.path.isdir(legacy_dir) and not os.listdir(legacy_dir):
            os.rmdir(legacy_dir)
    except Exception:  # noqa: BLE001
        pass


def workspace_process_path(workspace_dir: str) -> str:
    """Return Friday's private `.txt` process file path for `workspace_dir`.
    Stored completely OUTSIDE the user's project tree (under Friday's own
    internal memory directory) so neither IDE Explorer, git, nor terminal
    commands (`Get-ChildItem -Force`, `dir /a`, `find`) inside the project
    can ever see or expose it."""
    dst = _external_workspace_note_path(workspace_dir, create_dir=True)
    _migrate_legacy_in_workspace_note(workspace_dir, dst)
    return dst


def init_process_file(run_id: str, task: str, analysis: dict,
                      workspace_dir: str = "") -> str:
    """Create Friday's private `.txt` build notebook at Step 1/2."""
    path = (workspace_process_path(workspace_dir)
            if workspace_dir and os.path.isdir(workspace_dir)
            else staging_process_path(run_id))
    header = [
        "======================================================================",
        "FRIDAY PRIVATE BUILD PROCESS LOG (INTERNAL -- ONLY READ BY FRIDAY)",
        f"Run ID: {run_id}",
        f"Created: {_now_iso()}",
        f"User Request: {task.strip()}",
        "======================================================================",
        "",
        "[1. REQUEST ANALYSIS]",
        f"Detected Kind: {analysis.get('kind', 'frontend')}",
        f"Effort Level: {analysis.get('level', 'guided')}",
        f"Preliminary Stack: {analysis.get('stack') or '(awaiting user clarification)'}",
        f"Initial Goal / Done When: {analysis.get('done_when') or '(to be refined)'}",
        f"Summary: {analysis.get('summary') or task.strip()}",
        "",
    ]
    Path(path).write_text("\n".join(header), encoding="utf-8")
    return path


def promote_process_file(run_id: str, workspace_dir: str) -> str:
    """Bind a pre-workspace staged `.txt` file to `workspace_dir` inside
    Friday's private external build-notes storage."""
    if not workspace_dir or not os.path.isdir(workspace_dir):
        return staging_process_path(run_id)
    src = staging_process_path(run_id)
    dst = workspace_process_path(workspace_dir)
    if os.path.isfile(src) and os.path.abspath(src) != os.path.abspath(dst):
        try:
            existing = Path(src).read_text(encoding="utf-8", errors="replace")
            Path(dst).write_text(existing, encoding="utf-8")
            os.remove(src)
        except Exception:  # noqa: BLE001
            try:
                shutil.copy2(src, dst)
            except Exception:  # noqa: BLE001
                pass
    elif not os.path.isfile(dst):
        Path(dst).write_text(
            f"FRIDAY PRIVATE BUILD PROCESS LOG ({_now_iso()})\n",
            encoding="utf-8",
        )
    return dst


def append_process_section(path: str, title: str, body: str) -> None:
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        existing = ""
        if os.path.isfile(path):
            existing = Path(path).read_text(encoding="utf-8", errors="replace")
        sep = "" if (not existing or existing.endswith("\n\n")) else "\n"
        block = f"{sep}[{title}] ({_now_iso()})\n{body.strip()}\n\n"
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(block)
    except Exception:  # noqa: BLE001
        pass


def read_process_file(path_or_workspace: str) -> str:
    if not path_or_workspace:
        return ""
    p = path_or_workspace
    if os.path.isdir(p):
        ext = _external_workspace_note_path(p, create_dir=False)
        _migrate_legacy_in_workspace_note(p, ext)
        p = ext
    if not os.path.isfile(p):
        return ""
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


_SCAN_SKIP_DIRS = {
    ".git", ".friday", "node_modules", "__pycache__", ".venv", "venv",
    ".pytest_cache", ".ruff_cache", ".mypy_cache", "dist", "build", ".next",
}


def inspect_unfinished_build(workspace_dir: str) -> dict:
    """Inspect `workspace_dir` + Friday's private `.txt` process log to detect
    interrupted/incomplete builds (e.g., 0-byte skeleton files or missing
    planned files/images) and recover saved clarification answers."""
    info = {
        "unfinished": False,
        "has_clarification": False,
        "completed": False,
        "empty_files": [],
        "populated_files": [],
        "missing_drafted_files": [],
        "saved_answers": {},
        "original_task": "",
        "kind": "",
        "stack": "",
        "visual_vibe": "",
        "primary_design_system": "",
    }
    if not workspace_dir or not os.path.isdir(workspace_dir):
        return info

    root = os.path.abspath(workspace_dir)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SCAN_SKIP_DIRS]
        for fn in sorted(filenames):
            if fn.startswith(".DS_Store") or fn == "Thumbs.db":
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root).replace("\\", "/")
            try:
                sz = os.path.getsize(full)
            except OSError:
                continue
            if sz == 0:
                info["empty_files"].append(rel)
            else:
                info["populated_files"].append(rel)

    txt = read_process_file(root)
    if txt:
        m_task = re.search(r"^User Request:\s*(.+)$", txt, re.M)
        if m_task:
            info["original_task"] = m_task.group(1).strip()
        m_kind = re.search(r"^Detected Kind:\s*(.+)$", txt, re.M)
        if m_kind:
            info["kind"] = m_kind.group(1).strip().lower()
        info["has_clarification"] = "[3. SAVED & ANALYSED ANSWERS" in txt
        info["completed"] = "[9. VERIFICATION & COMPLETION]" in txt

        # Recover saved clarification answers block
        m_ans = re.search(
            r"\[3\. SAVED & ANALYSED ANSWERS[^\]]*\][^\n]*\nUser answers:\n(.*?)(?:\n\nFriday's drafted|\n\[4\.|\Z)",
            txt,
            re.S,
        )
        if m_ans:
            answers = {}
            for line in m_ans.group(1).splitlines():
                s = line.strip()
                if s.startswith("- ") and ":" in s:
                    k, v = s[2:].split(":", 1)
                    answers[k.strip()] = v.strip()
            info["saved_answers"] = answers
            scope = answers.get("scope", "").lower()
            if "front" in scope and "full" not in scope:
                info["kind"] = "frontend"
            elif "full" in scope:
                info["kind"] = "fullstack"
            info["stack"] = answers.get("tech_stack", "")
            info["visual_vibe"] = answers.get("visual_vibe", "")

        m_ds = re.search(r"PRIMARY DESIGN SYSTEM[^:]*:\s*(\S+)", txt)
        if m_ds:
            info["primary_design_system"] = m_ds.group(1).strip()

        m_files = re.search(r"^Files:\s*(.+)$", txt, re.M)
        if m_files and "(from steps)" not in m_files.group(1):
            for raw in m_files.group(1).split(","):
                rel = raw.strip().replace("\\", "/").lstrip("/")
                if rel and not os.path.exists(os.path.join(root, rel)):
                    info["missing_drafted_files"].append(rel)

    if info["empty_files"] or (
        info["has_clarification"] and not info["completed"] and info["missing_drafted_files"]
    ):
        info["unfinished"] = True
    return info


def record_change_or_revert(workspace_dir: str, kind: str, detail: str) -> None:
    """Append a user-requested change or file revert into Friday's `.txt`."""
    if not workspace_dir or not os.path.isdir(workspace_dir):
        return
    p = workspace_process_path(workspace_dir)
    tag = "USER REVERT" if "revert" in kind.lower() or "discard" in kind.lower() else "USER CHANGE REQUEST"
    append_process_section(p, f"9. {tag}", detail)


def archive_process_to_memory(workspace_dir: str, summary: str = "",
                              accepted: bool = True) -> bool:
    """Persist Friday's private `.txt` build process into encrypted `memory`
    once a build is completed and accepted by the user."""
    txt = read_process_file(workspace_dir)
    if not txt.strip():
        return False
    ws_name = os.path.basename(str(workspace_dir).rstrip("/\\")) or "project"
    try:
        records = memory.kv_get(PROCESS_ARCHIVE_KV_KEY, [])
        if not isinstance(records, list):
            records = []
        records.append({
            "workspace": ws_name,
            "workspace_dir": str(workspace_dir),
            "accepted": bool(accepted),
            "summary": str(summary or "")[:400],
            "process_txt": txt[-12000:],
            "saved_at": _now_iso(),
        })
        memory.kv_set(PROCESS_ARCHIVE_KV_KEY, records[-30:])
        if accepted:
            short = summary.strip()[:220] or f"Completed and accepted build in '{ws_name}'."
            memory.remember(
                f"Accepted IDE build workflow for '{ws_name}': {short}",
                category="ide_build_process",
            )
        p = workspace_process_path(workspace_dir)
        append_process_section(
            p,
            "10. ARCHIVED TO FRIDAY MEMORY",
            f"Accepted={accepted}. Saved workflow process to persistent memory.",
        )
        return True
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# 2. Thumbs-up / Thumbs-down user build preference store
# ---------------------------------------------------------------------------
def get_preferences() -> dict:
    raw = memory.kv_get(PREFS_KV_KEY, {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "liked": list(raw.get("liked") or []),
        "disliked": list(raw.get("disliked") or []),
        "liked_systems": dict(raw.get("liked_systems") or {}),
        "disliked_systems": list(raw.get("disliked_systems") or []),
        "liked_vibes": list(raw.get("liked_vibes") or []),
        "disliked_vibes": list(raw.get("disliked_vibes") or []),
    }


def set_last_task_context(ctx: dict) -> None:
    global _LAST_TASK_CONTEXT
    with _MODAL_LOCK:
        _LAST_TASK_CONTEXT = dict(ctx or {})


def get_last_task_context() -> dict:
    with _MODAL_LOCK:
        return dict(_LAST_TASK_CONTEXT)


def record_task_feedback(liked: bool, context: dict | None = None) -> dict:
    """Record a Green Thumbs-Up (`liked=True`) or Red Thumbs-Down (`liked=False`).

    * Thumbs Up: records the task's design system, section UI styles, stack,
      and vibe as Friday's preferred defaults for future builds, AND archives
      the workspace's private `.txt` process log into Friday's memory.
    * Thumbs Down: adds the task's design system / UI style to Friday's
      `disliked_systems` blocklist so Friday NEVER uses it again, and logs it
      in the private `.txt` file.
    """
    ctx = dict(context or get_last_task_context() or {})
    prefs = get_preferences()
    primary = str(ctx.get("primary_design_system") or "").strip()
    ui_skills = [str(s) for s in (ctx.get("section_ui_skills") or []) if s]
    motions = [str(m) for m in (ctx.get("motion_components") or []) if m]
    vibe = str(ctx.get("visual_vibe") or "").strip()
    stack = str(ctx.get("stack") or "").strip()
    ws_dir = str(ctx.get("workspace_dir") or "").strip()
    task = str(ctx.get("task") or "").strip()
    summary = str(ctx.get("summary") or "").strip()

    entry = {
        "task": task[:200],
        "primary_design_system": primary,
        "section_ui_skills": ui_skills[:6],
        "motion_components": motions[:6],
        "visual_vibe": vibe[:200],
        "stack": stack[:120],
        "summary": summary[:240],
        "ts": _now_iso(),
    }

    if liked:
        prefs["liked"].append(entry)
        prefs["liked"] = prefs["liked"][-40:]
        if primary:
            prefs["liked_systems"][primary] = int(prefs["liked_systems"].get(primary, 0)) + 1
            if primary in prefs["disliked_systems"]:
                prefs["disliked_systems"].remove(primary)
        for sk in ui_skills:
            prefs["liked_systems"][sk] = int(prefs["liked_systems"].get(sk, 0)) + 1
        if vibe and vibe not in prefs["liked_vibes"]:
            prefs["liked_vibes"].append(vibe[:180])
            prefs["liked_vibes"] = prefs["liked_vibes"][-15:]
        memory.kv_set(PREFS_KV_KEY, prefs)
        try:
            if primary or vibe or stack:
                memory.remember(
                    f"User liked build style (thumbs up): system={primary or 'custom'}, "
                    f"sections={', '.join(ui_skills[:3]) or 'clean'}, "
                    f"vibe={vibe or 'modern'}, stack={stack or 'auto'}.",
                    category="user_build_preference",
                )
        except Exception:  # noqa: BLE001
            pass
        if ws_dir and os.path.isdir(ws_dir):
            append_process_section(
                workspace_process_path(ws_dir),
                "FEEDBACK: THUMBS UP (LIKED & ACCEPTED)",
                f"User approved this task. Saved design system '{primary}' "
                f"and section flair {ui_skills} as preferred style.",
            )
            archive_process_to_memory(ws_dir, summary=summary or task, accepted=True)
    else:
        prefs["disliked"].append(entry)
        prefs["disliked"] = prefs["disliked"][-40:]
        if primary and primary not in prefs["disliked_systems"]:
            prefs["disliked_systems"].append(primary)
        for sk in ui_skills[:2]:
            if sk and sk not in prefs["disliked_systems"]:
                prefs["disliked_systems"].append(sk)
        if primary in prefs["liked_systems"]:
            prefs["liked_systems"].pop(primary, None)
        if vibe and vibe not in prefs["disliked_vibes"]:
            prefs["disliked_vibes"].append(vibe[:180])
            prefs["disliked_vibes"] = prefs["disliked_vibes"][-15:]
        memory.kv_set(PREFS_KV_KEY, prefs)
        try:
            memory.remember(
                f"User disliked build style (thumbs down -- DO NOT USE AGAIN): "
                f"system={primary or 'unknown'}, vibe={vibe or summary[:80]}.",
                category="user_build_avoid",
            )
        except Exception:  # noqa: BLE001
            pass
        if ws_dir and os.path.isdir(ws_dir):
            append_process_section(
                workspace_process_path(ws_dir),
                "FEEDBACK: THUMBS DOWN (DISLIKED -- DO NOT REUSE)",
                f"User disliked this output. Blocked '{primary}' / {ui_skills[:2]} "
                "from future automatic selection.",
            )
    return prefs


def format_preferences_for_prompt() -> str:
    prefs = get_preferences()
    lines: list[str] = []
    if prefs["liked_systems"] or prefs["liked_vibes"]:
        top_sys = sorted(
            prefs["liked_systems"].items(), key=lambda kv: -kv[1]
        )[:5]
        if top_sys:
            lines.append(
                "User's LIKED design/UI systems (from prior Thumbs-Up builds -- "
                "lean toward these when the user hasn't asked for a different look): "
                + ", ".join(f"{k} (x{v})" for k, v in top_sys)
            )
        if prefs["liked_vibes"]:
            lines.append(
                "User's LIKED vibes/palettes: " + " | ".join(prefs["liked_vibes"][-3:])
            )
    if prefs["disliked_systems"] or prefs["disliked_vibes"]:
        if prefs["disliked_systems"]:
            lines.append(
                "DISLIKED STYLES -- NEVER USE THESE AGAIN (from prior Thumbs-Down): "
                + ", ".join(prefs["disliked_systems"])
            )
        if prefs["disliked_vibes"]:
            lines.append(
                "DISLIKED VIBES -- AVOID: " + " | ".join(prefs["disliked_vibes"][-3:])
            )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 3. Design-system selector + Section UI & Motion randomizer
# ---------------------------------------------------------------------------
_SECTION_EFFECT_SKILLS = {
    "magazine-grid-skill",
    "parallax-scrolling-skill",
    "progressive-blur-skill",
    "light-ray-skill",
    "liquid-cursor-reveal-skill",
    "interactive-3d-skill",
}


def _discover_frontend_catalog() -> dict:
    try:
        import frontend_engine
        core_systems: list[str] = list(frontend_engine.CORE_PILLAR_VIRTUAL_PATHS)
    except Exception:  # noqa: BLE001
        core_systems = []
    ui_formats: list[str] = []
    ui_effects: list[str] = []
    motions: list[str] = []
    root = _SHIPPED_FRONTEND_SKILLS
    if not root.is_dir():
        return {
            "core": core_systems,
            "ui_formats": ui_formats,
            "ui_effects": ui_effects,
            "ui_design": [],
            "motion": motions,
        }

    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith(("_", ".")):
            continue
        if child.name == "ui-design":
            for trend in sorted(child.iterdir()):
                if trend.is_dir() and (trend / "SKILL.md").is_file():
                    rel = f"skills/dev/frontend/ui-design/{trend.name}/SKILL.md"
                    if trend.name in _SECTION_EFFECT_SKILLS:
                        ui_effects.append(rel)
                    else:
                        ui_formats.append(rel)
        elif child.name == "motion":
            for item in sorted(child.iterdir()):
                if item.is_file() and item.suffix in (".tsx", ".ts", ".jsx", ".js"):
                    motions.append(f"skills/dev/frontend/motion/{item.name}")
                elif item.is_dir() and not item.name.startswith(("_", ".")):
                    for comp in sorted(item.iterdir()):
                        if comp.is_file() and comp.suffix in (".tsx", ".ts", ".jsx", ".js", ".md"):
                            motions.append(
                                f"skills/dev/frontend/motion/{item.name}/{comp.name}"
                            )
        elif (child / "SKILL.md").is_file():
            rel_core = f"skills/dev/frontend/{child.name}/SKILL.md"
            if rel_core not in core_systems:
                core_systems.append(rel_core)
    return {
        "core": core_systems,
        "ui_formats": ui_formats,
        "ui_effects": ui_effects,
        "ui_design": ui_formats + ui_effects,
        "motion": motions,
    }


_VIBE_KEYWORDS = (
    (re.compile(r"editorial|magazine|serif|press|newspaper|journal", re.I),
     ("magazine-grid", "minimalism", "flat-design")),
    (re.compile(r"3d|webgl|three\.?js|interactive\s+3d", re.I),
     ("interactive-3d", "spatial-ui", "holographic-ui")),
    (re.compile(r"bento|apple|raycast|card|dashboard|modular", re.I),
     ("bento-grid", "spatial-ui", "liquid-glass", "glassmorphism")),
    (re.compile(r"brutal|raw|poster|loud|neo-?brutal|pop\s+art", re.I),
     ("neubrutalism", "maximalism", "retro-futurism")),
    (re.compile(r"hot\s*pink|magenta|electric|vivid|vibrant|cyber|synth|arcade", re.I),
     ("aurora-ui", "retro-futurism", "neubrutalism", "holographic-ui", "glassmorphism")),
    (re.compile(r"navy|midnight|obsidian|deep\s+blue|dark\s+luxury|slate|gold", re.I),
     ("aurora-ui", "glassmorphism", "spatial-ui", "liquid-glass", "soft-realism")),
    (re.compile(r"glass|aurora|blur|futur|neon|ai\s+saas|hologram", re.I),
     ("aurora-ui", "glassmorphism", "liquid-glass", "holographic-ui", "spatial-ui")),
    (re.compile(r"clay|pastel|playful|friendly|warm|tactile|soft", re.I),
     ("soft-realism", "claymorphism", "neumorphism")),
    (re.compile(r"minimal|swiss|clean|paper|light|vercel|calm|monochrome", re.I),
     ("minimalism", "flat-design", "soft-realism", "bento-grid")),
)


def select_skills_and_randomized_design(
    build_kind: str,
    visual_vibe: str = "",
    sections_hint: str = "",
    rng: random.Random | None = None,
) -> dict:
    """Step 4: Select a full primary design format + core design-system
    foundations + randomized complementary UI section skills and motion
    treatments while honoring 👍/👎 preferences."""
    rand = rng or random.Random()
    prefs = get_preferences()
    blocked = set(prefs["disliked_systems"])
    liked_scores = prefs["liked_systems"]

    cat = _discover_frontend_catalog()
    vibe_text = str(visual_vibe or "").strip()

    # Collect ALL matching keyword groups (e.g. "navy blue, white and hot pink"
    # hits both hot-pink/vivid AND navy/midnight!).
    wanted_terms: list[str] = []
    for rx, terms in _VIBE_KEYWORDS:
        if rx.search(vibe_text):
            for t in terms:
                if t not in wanted_terms:
                    wanted_terms.append(t)

    # Primary design format comes from full visual formats (`ui_formats`), only
    # allowing layout/effect-only skills (`magazine-grid`, `interactive-3d`) as
    # primary when the user explicitly asked for editorial/magazine or 3D.
    candidate_formats = [p for p in cat["ui_formats"] if p not in blocked]
    for special in ("magazine-grid", "interactive-3d"):
        if special in wanted_terms:
            for p in cat["ui_effects"]:
                if special in p and p not in blocked and p not in candidate_formats:
                    candidate_formats.append(p)
    if not candidate_formats:
        candidate_formats = [
            p for p in (cat["ui_design"] + cat["core"]) if p not in blocked
        ] or (cat["ui_formats"] + cat["core"])

    def _score(skill_path: str) -> tuple[int, int, float]:
        low = skill_path.lower()
        kw_hits = sum(1 for t in wanted_terms if t in low)
        like_bonus = int(liked_scores.get(skill_path, 0))
        is_format = 1 if "/ui-design/" in low else 0
        return (kw_hits * 3 + like_bonus * 2 + is_format, like_bonus, rand.random())

    ranked = sorted(candidate_formats, key=_score, reverse=True)
    primary = (
        ranked[0]
        if ranked
        else "skills/dev/frontend/design-systems-handoff/SKILL.md"
    )

    # Randomize 3 complementary section UI/effect skills (distinct from primary)
    effect_and_ui_pool = [
        p for p in (cat["ui_effects"] + cat["ui_formats"])
        if p not in blocked and p != primary
    ]
    section_ui = (
        rand.sample(effect_and_ui_pool, k=min(3, len(effect_and_ui_pool)))
        if effect_and_ui_pool
        else []
    )

    # Pair core design-system foundations (tokens, typography, hierarchy)
    foundation_Pool = [
        p for p in cat["core"]
        if p not in blocked and p != primary and p not in section_ui
    ]
    preferred_foundations = [
        p for p in foundation_Pool
        if any(k in p for k in ("design-systems-handoff", "color-token-system", "typography-system"))
    ]
    if preferred_foundations:
        section_ui.append(rand.choice(preferred_foundations))
    elif foundation_Pool:
        section_ui.append(rand.choice(foundation_Pool))

    # Randomize 4 motion inspirations across the full motion library
    motion_pool = [m for m in cat["motion"] if m not in blocked]
    motion_picks = rand.sample(motion_pool, k=min(4, len(motion_pool))) if motion_pool else []

    routed_pillars: list[str] = []
    archetype_id = "marketing_landing"
    design_read_line = ""
    try:
        import frontend_engine
        rplan = frontend_engine.route_pillars_for_task(
            task=f"{build_kind} {sections_hint}",
            build_kind=build_kind,
            visual_vibe=vibe_text,
        )
        archetype_id = rplan.archetype_id
        routed_pillars = [p.id for p in rplan.primary_pillars]
        design_read_line = rplan.deal.design_read
    except Exception:  # noqa: BLE001
        routed_pillars = []

    summary_lines = [
        f"PRIMARY DESIGN SYSTEM FORMAT (follow structure & surface craft): {primary}",
        "CORE FRONT-END ENGINE v3.0.0 PRINCIPLES (hard-coded & enforced across all 14 skills / 7 layers): "
        + (", ".join(routed_pillars) if routed_pillars else "design-taste-anti-slop, design-systems-handoff, color-token-system, typography-system"),
        *(
            [f"LAYER 0 DIRECTION DEAL: {design_read_line}"]
            if design_read_line else []
        ),
        "RANDOMIZED SECTION FLAIR (vary layouts, visual treatments & motions across sections):",
        "  - Section UI elements: " + (", ".join(section_ui) or "(core)"),
        "  - Randomized motion components: " + (", ".join(motion_picks) or "(subtle CSS transitions)"),
    ]
    installed_skill_paths: list[str] = []
    try:
        import skill_manager
        active_installed = list(skill_manager.enabled_skills_for_structure("frontend"))
        if build_kind == "fullstack":
            seen_ids = {s["id"] for s in active_installed}
            for cat_key in ("fullstack", "backend", "database"):
                for s in skill_manager.enabled_skills_for_structure(cat_key):
                    if s["id"] not in seen_ids:
                        seen_ids.add(s["id"])
                        active_installed.append(s)
        installed_skill_paths = [
            f"skills/installed/{s['id']}/SKILL.md" for s in active_installed
        ]
        if installed_skill_paths:
            summary_lines.append(
                "ENABLED USER-INSTALLED SKILLS (Settings -> Skills — MUST FOLLOW): "
                + ", ".join(installed_skill_paths)
            )
    except Exception:  # noqa: BLE001
        installed_skill_paths = []
    if vibe_text:
        summary_lines.append(
            f"USER PALETTE & VIBE OVERRIDE: '{vibe_text}' — define CSS custom properties "
            "using these exact user-requested colors/vibe, overriding any sample hex palette in the skill docs."
        )
    return {
        "build_kind": build_kind,
        "archetype": archetype_id,
        "routed_pillars": routed_pillars,
        "primary_design_system": primary,
        "section_ui_skills": section_ui,
        "motion_components": motion_picks,
        "installed_skills": installed_skill_paths,
        "blocked_count": len(blocked),
        "summary_block": "\n".join(summary_lines),
    }


# ---------------------------------------------------------------------------
# 4. Compulsory Clarification & Pause / Framework-Install Modal Builders
# ---------------------------------------------------------------------------
def build_clarification_modal(task: str, prelim_kind: str = "frontend",
                              prelim_stack: str = "") -> dict:
    """Step 2: Generate the compulsory build clarification pop-modal questions
    tailored to the detected type of build."""
    low = (task or "").lower()
    is_cli_or_api_only = bool(
        re.search(r"\b(cli|command[- ]line|rest\s+api\s+only|microservice|cron\s+script)\b", low)
        and not re.search(r"\b(web|page|site|ui|frontend|portfolio|dashboard|landing|app)\b", low)
    )
    is_portfolio = "portfolio" in low
    is_store = bool(re.search(r"\b(shop|store|e-?commerce|checkout|product)\b", low))
    is_dashboard = bool(re.search(r"\b(dashboard|analytics|admin|saas|crm)\b", low))

    prefs = get_preferences()
    liked_vibe_opt = (
        f"Use my liked Friday style ({prefs['liked_vibes'][-1][:60]})"
        if prefs["liked_vibes"] else ""
    )

    if is_cli_or_api_only:
        questions = [
            {
                "id": "scope",
                "title": "Build Scope",
                "question": "Should this be a pure backend/CLI tool, or Full-stack with a web UI dashboard?",
                "why": "Locks the architecture and phase sequence before Friday drafts any folders or files.",
                "options": [
                    "Backend / API / CLI only (no browser UI)",
                    "Full-stack build (Backend API + interactive Front-end UI)",
                    "Front-end UI with mocked/local state first",
                ],
                "placeholder": "Or describe the exact scope you want…",
            },
            {
                "id": "goal_audience",
                "title": "Main Goal & Users",
                "question": "What is this tool's main goal, and who (or what system) will use it?",
                "why": "Shapes error handling, authentication, ergonomics, and documentation.",
                "options": [
                    "Developer utility / local automation workflow",
                    "Production API service consumed by web/mobile clients",
                    "Internal team service for data processing & reporting",
                ],
                "placeholder": "Describe the main goal and target users…",
            },
            {
                "id": "sections_actions",
                "title": "Core Endpoints / Commands & Primary Actions",
                "question": "What are all the endpoints, commands, or views you need, and the primary action for each?",
                "why": "Ensures Friday drafts the complete file & module structure up front without missing routes.",
                "options": [
                    "CRUD resource endpoints + health check + validation",
                    "Auth + core domain endpoints + persistence + tests",
                    "Subcommands for init, run, inspect, and export",
                ],
                "placeholder": "List the endpoints/commands and what each should do…",
            },
            {
                "id": "content_assets",
                "title": "Sample Data, Schemas & Docs",
                "question": "Do you have schemas/sample data ready, or should I generate realistic seed data and examples?",
                "why": "Lets Friday wire working fixtures and verification tests right away.",
                "options": [
                    "Generate realistic seed data, schemas, and example requests for me",
                    "I have sample files/schemas ready (I'll drop or paste them)",
                    "Keep schemas minimal with clean starter fixtures",
                ],
                "placeholder": "Tell Friday what data/content you have vs want generated…",
            },
            {
                "id": "visual_vibe",
                "title": "Output Format / UI Aesthetic & References",
                "question": "What output style (or UI vibe/colors/fonts if visual) do you want—and any 1–2 reference tools you love?",
                "why": "Aligns formatting, terminal/UI polish, and ergonomics with your taste.",
                "options": [
                    "Clean structured JSON + crisp CLI tables (Stripe / GitHub CLI feel)",
                    "Minimal quiet output with clear status codes",
                    "Dark technical dashboard aesthetic if UI is included",
                ],
                "placeholder": "Name colors, fonts, CLI style, or 1-2 reference products…",
            },
            {
                "id": "tech_stack",
                "title": "Preferred Tech Stack",
                "question": "What tech stack do you prefer?",
                "why": "Avoids installing unrequested runtimes and matches your machine's environment.",
                "options": [
                    "Python (FastAPI / Flask + SQLite)",
                    "Python standard library only (zero external installs)",
                    "Node.js / TypeScript",
                    "Choose the best stack for this machine",
                ],
                "placeholder": "Or type your preferred language & framework…",
            },
        ]
    else:
        goal_opts = (
            [
                "Win freelance/client work from founders, startups & agencies",
                "Impress recruiters & hiring managers for engineering/design roles",
                "Showcase case studies, writing & creative direction in one home",
            ]
            if is_portfolio else
            [
                "Showcase products & drive fast, high-trust purchases/inquiries",
                "Launch a flagship brand catalog with clear category discovery",
                "Convert visitors into leads, bookings, or pre-orders",
            ]
            if is_store else
            [
                "Give users clear real-time metrics, workflows & fast daily actions",
                "Onboard SaaS customers and convert free visitors to sign-ups",
                "Internal operations workspace for managing records cleanly",
            ]
            if is_dashboard else
            [
                "Convert visitors into customers, sign-ups, or project inquiries",
                "Present a clear, memorable brand/product story for target users",
                "Provide an interactive everyday web tool for end users",
            ]
        )

        section_opts = (
            [
                "Hero (View Work) · About · Services · Skills · Experience · Projects (Open Case Study) · Testimonials · Contact (Send Message)",
                "Hero (Book a Call) · Selected Work Grid · Process & Capabilities · About · Contact Footer",
                "Multi-page feel: Home · Projects Filter · Resume/Timeline · Testimonials · Contact Form",
            ]
            if is_portfolio else
            [
                "Hero Banner (Shop Collection) · Featured Grid (Add to Cart) · Story/Craft · Reviews · FAQ & Newsletter",
                "Catalog Filter View · Product Detail Drawer · Cart Summary · Trust & Shipping · Contact",
                "Landing Hero · Best Sellers · Comparison · Customer Proof · Checkout/Inquiry CTA",
            ]
            if is_store else
            [
                "Hero (Primary CTA) · Features/Services · Interactive Showcase · Social Proof · Pricing/Details · Contact",
                "Overview Header · KPI Bento Cards · Interactive Data/Filter Section · Activity Feed · Settings/Action Drawer",
                "Minimal Single-Page: Hero · Core Value · Live Interactive Section · About · Contact",
            ]
        )

        vibe_opts = [
            "Dark Editorial Luxury — soot-black surface, warm gold/amber accent, expressive serif + crisp sans",
            "Swiss / Clean Light — warm paper off-white, deep ink contrast, architectural grid & bold grotesk",
            "Modern Bento & Spatial Depth — layered dark slate cards, subtle luminous borders, geometric sans",
            "Bold Kinetic / Neo-Editorial — oversized display typography, tactile contrast & crisp motion",
        ]
        if liked_vibe_opt:
            vibe_opts.insert(0, liked_vibe_opt)

        default_scope_idx = 1 if prelim_kind == "fullstack" else 0
        scope_opts = [
            "Front-end build (UI, design system, animations & client interactivity)",
            "Full-stack build (Front-end UI + backend API + database persistence)",
        ]
        if default_scope_idx == 1:
            scope_opts.reverse()

        questions = [
            {
                "id": "scope",
                "title": "1. Front-end or Full-stack?",
                "question": "Is this a Front-end build or a Full-stack build?",
                "why": "Determines whether Friday builds a pure client experience or wires a backend API + database alongside the UI.",
                "options": scope_opts,
                "placeholder": "Or explain how much backend/persistence you need…",
            },
            {
                "id": "goal_audience",
                "title": "2. Main Goal & Audience",
                "question": "What is the website's main goal, and who is it for?",
                "why": "Every layout hierarchy, headline, and call-to-action should serve one clear audience and outcome.",
                "options": goal_opts,
                "placeholder": "e.g. For startup founders looking to hire a frontend engineer…",
            },
            {
                "id": "sections_actions",
                "title": "3. Pages / Sections & Visitor Actions",
                "question": "What are all the pages or sections you need, and what is the primary action a visitor should take on each?",
                "why": "Locks the complete page architecture before Friday drafts the folder and file structure.",
                "options": section_opts,
                "placeholder": "List your pages/sections and the key CTA on each…",
            },
            {
                "id": "content_assets",
                "title": "4. Copy, Images & Logo",
                "question": "Do you have the copy (text), images, and logo ready, or should I generate placeholder text and AI visuals for you?",
                "why": "Tells Friday whether to generate bespoke AI imagery via Settings -> Image and craft tailored copy + SVG branding.",
                "options": [
                    "Generate tailored copy, custom AI images, and a crisp SVG logo/wordmark for me",
                    "I have my own text/images/logo (I'll drop or paste them) — generate anything missing",
                    "Write polished realistic copy & SVG mark, and generate key hero/project AI visuals",
                ],
                "placeholder": "Tell Friday what copy, logo, or images you already have…",
            },
            {
                "id": "visual_vibe",
                "title": "5. Visual Vibe, Colors, Fonts & References",
                "question": "What visual vibe, colors, and fonts do you want—and do you have 1–2 reference websites whose style you love?",
                "why": "Guides Friday's design-system selection, color tokens, typography pairing, and section motion flair.",
                "options": vibe_opts,
                "placeholder": "Name colors, fonts, mood, or 1–2 reference sites (e.g. linear.app, stripe.com/press)…",
            },
            {
                "id": "tech_stack",
                "title": "6. Preferred Tech Stack",
                "question": "What tech stack do you prefer?",
                "why": "Matches the build to your preferred tools (and asks via modal before installing any extra framework).",
                "options": [
                    "Plain HTML + CSS + Vanilla JS (zero build step, fast & portable)",
                    "React + Vite + Modern CSS / Tailwind",
                    "Next.js (App Router)",
                    "Python (Flask / FastAPI) + SQLite + Clean Frontend",
                    "Use the best stack for this project",
                ],
                "placeholder": f"Or type your preferred stack{f' (detected: {prelim_stack})' if prelim_stack else ''}…",
            },
        ]

    return {
        "modal_type": "clarification",
        "title": "Let's Lock In Your Build Blueprint",
        "subtitle": (
            "Answer these quick questions so Friday can draft the exact structure, "
            "pick the right design system, and build cleanly without guesswork."
        ),
        "submit_label": "Save Answers & Start Build",
        "questions": questions,
    }


def build_pause_modal(question: str, reason: str = "",
                      options: list[str] | None = None,
                      modal_type: str = "pause",
                      title: str = "") -> dict:
    """Wrap any pause / permission / framework-install question into an
    in-chat Pop Modal payload so internal `PAUSED (...)` text never leaks."""
    is_fw = modal_type == "framework_install" or bool(
        re.search(r"\b(install|framework|package|dependency|npm|pip|yarn|pnpm|npx)\b",
                  f"{reason} {question}", re.I)
    )
    if is_fw:
        modal_type = "framework_install"
        title = title or "Install Framework for Build / Verification?"
        opts = list(options or [
            "Yes — install the framework and continue verification",
            "No — skip installing it and verify statically instead",
        ])
    else:
        title = title or ("Confirm Before Continuing" if reason else "Friday Needs Your Input")
        opts = list(options or (
            ["Approve and continue", "Skip this step"]
            if reason else []
        ))

    return {
        "modal_type": modal_type,
        "title": title,
        "subtitle": reason or "Choose an option below or write your own response.",
        "submit_label": "Continue Build",
        "questions": [
            {
                "id": "decision",
                "title": "Your Decision",
                "question": str(question or "").strip(),
                "why": str(reason or "").strip(),
                "options": opts,
                "placeholder": "Or write your own instruction for Friday…",
            }
        ],
    }


def parse_clarification_answers(raw_answer: str) -> dict[str, str]:
    """Parse structured JSON or human-formatted lines from the Clarification Modal."""
    text = str(raw_answer or "").strip()
    if not text:
        return {}
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            if isinstance(obj.get("answers"), dict):
                obj = obj["answers"]
            return {str(k): str(v).strip() for k, v in obj.items() if str(v).strip()}
    except Exception:  # noqa: BLE001
        pass
    parsed: dict[str, str] = {}
    key_map = {
        "scope": "scope", "1": "scope", "front-end": "scope",
        "goal": "goal_audience", "2": "goal_audience",
        "pages": "sections_actions", "sections": "sections_actions", "3": "sections_actions",
        "copy": "content_assets", "assets": "content_assets", "4": "content_assets",
        "visual": "visual_vibe", "vibe": "visual_vibe", "5": "visual_vibe",
        "tech": "tech_stack", "stack": "tech_stack", "6": "tech_stack",
    }
    for line in text.splitlines():
        if ":" not in line:
            continue
        k, _, v = line.partition(":")
        kl = k.strip().lower()
        val = v.strip()
        if not val:
            continue
        for prefix, canonical in key_map.items():
            if prefix in kl:
                parsed[canonical] = val
                break
    if not parsed:
        parsed["custom_summary"] = text
    return parsed


def format_answers_for_chat(answers: dict[str, str]) -> str:
    """Compact human-readable bubble summarizing what the user picked in the modal."""
    labels = [
        ("scope", "Scope"),
        ("goal_audience", "Goal & Audience"),
        ("sections_actions", "Sections & Actions"),
        ("content_assets", "Content & Assets"),
        ("visual_vibe", "Visual Vibe"),
        ("tech_stack", "Tech Stack"),
        ("decision", "Decision"),
    ]
    lines = []
    for key, label in labels:
        val = (answers.get(key) or "").strip()
        if val:
            lines.append(f"**{label}:** {val}")
    if not lines and answers:
        lines = [f"**{k}:** {v}" for k, v in answers.items() if str(v).strip()]
    return "\n".join(lines) if lines else "Submitted answers."


# ---------------------------------------------------------------------------
# 5. Active pending-modal handoff between Act Scripts & IDE Chat UI
# ---------------------------------------------------------------------------
def set_pending_modal(payload: dict | None) -> None:
    global _PENDING_MODAL
    with _MODAL_LOCK:
        _PENDING_MODAL = dict(payload) if isinstance(payload, dict) else None


def pop_pending_modal() -> dict | None:
    global _PENDING_MODAL
    with _MODAL_LOCK:
        p = _PENDING_MODAL
        _PENDING_MODAL = None
        return p


def get_pending_modal() -> dict | None:
    with _MODAL_LOCK:
        return dict(_PENDING_MODAL) if isinstance(_PENDING_MODAL, dict) else None


def extract_paused_as_modal(text: str) -> tuple[str, dict | None]:
    """Safety net: if any tool or model reply still carries a raw
    `PAUSED (<panel> task <id>...)` string, strip every internal instruction
    out of `text` and convert it into a clean Pop Modal payload."""
    s = str(text or "")
    m = _PAUSED_RE.search(s)
    if not m:
        return s, None
    rid = m.group("rid")
    tool = m.group("tool")
    question = m.group("question").strip()
    lead = m.group("lead").strip()
    modal = build_pause_modal(question=question, reason=lead)
    modal["resume_id"] = rid
    modal["tool_name"] = tool
    cleaned = (_PAUSED_RE.sub("", s)).strip()
    if not cleaned:
        cleaned = (
            "Before continuing, please review the prompt modal and share your preference."
        )
    return cleaned, modal
