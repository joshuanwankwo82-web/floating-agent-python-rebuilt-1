"""Friday's persistent Agent Skills Installer, Store & Build Bridge.

Supports installing, saving, enabling/disabling, updating, and building with
standard Agent Skills (such as `Leonxlnx/taste-skill`, `npx skills add ...`,
Claude/Codex skill repos, local skill folders, `.zip` archives, or standalone
`.md` / `SKILL.md` files).

Storage layout (inside Friday's persistent user directory, e.g. `~/.friday/skills/`):
  - `manifest.json`            -- installed skills metadata & enabled state
  - `installed/<skill-id>/`    -- complete skill directory (`SKILL.md`,
                                  `references/`, `scripts/`, `assets/`,
                                  `library/`, etc.)

No Qt imports live here -- `settings_panel` imports this module lazily/safely
without pulling in GUI toolkits.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import memory

SKILL_CATEGORIES = (
    ("frontend", "Frontend"),
    ("ui-design", "UI Design"),
    ("backend", "Backend"),
    ("database", "Database"),
    ("fullstack", "Full-stack"),
)
CATEGORY_LABELS = dict(SKILL_CATEGORIES)
VALID_CATEGORIES = tuple(k for k, _ in SKILL_CATEGORIES)

_FRIDAY_ROOT = Path(__file__).resolve().parent
_SHIPPED_DEV_SKILLS = _FRIDAY_ROOT / "skills" / "dev"

_LOCK = threading.RLock()
_LISTENERS: list = []

_SAFE_ID_RE = re.compile(r"[^a-z0-9._-]+")
_GITHUB_URL_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)"
    r"(?:/(tree|blob)/([^/]+)(?:/(.*))?)?/?$",
    re.I,
)
_OWNER_REPO_RE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$")
_SKIP_SCAN_DIRS = {
    ".git", ".github", ".claude-plugin", ".codex-plugin", ".agents",
    "node_modules", "__pycache__", ".venv", "venv", "tests", "test",
    "examples", "_docs", "dist", "build",
}


# ---------------------------------------------------------------------------
# Paths, manifest I/O & listeners
# ---------------------------------------------------------------------------
def skills_root_dir() -> str:
    d = os.path.join(memory.get_memory_dir(), "skills")
    os.makedirs(d, exist_ok=True)
    return d


def installed_skills_dir() -> str:
    d = os.path.join(skills_root_dir(), "installed")
    os.makedirs(d, exist_ok=True)
    return d


def manifest_path() -> str:
    return os.path.join(skills_root_dir(), "manifest.json")


def add_listener(fn) -> None:
    with _LOCK:
        if fn not in _LISTENERS:
            _LISTENERS.append(fn)


def remove_listener(fn) -> None:
    with _LOCK:
        if fn in _LISTENERS:
            _LISTENERS.remove(fn)


def _notify() -> None:
    with _LOCK:
        listeners = list(_LISTENERS)
    for fn in listeners:
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


def _sanitize_skill_id(raw: str) -> str:
    cleaned = _SAFE_ID_RE.sub("-", str(raw or "").strip().lower()).strip(".-_")
    return cleaned[:72] or "custom-skill"


def load_manifest() -> dict:
    path = manifest_path()
    with _LOCK:
        if not os.path.isfile(path):
            return {"version": 1, "skills": {}}
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                return {"version": 1, "skills": {}}
            skills = data.get("skills")
            if not isinstance(skills, dict):
                data["skills"] = {}
            return data
        except Exception:  # noqa: BLE001
            return {"version": 1, "skills": {}}


def save_manifest(data: dict) -> None:
    path = manifest_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        "version": 1,
        "skills": dict(data.get("skills") or {}),
    }
    with _LOCK:
        fd, tmp = tempfile.mkstemp(
            prefix=".skills_manifest_", suffix=".json", dir=os.path.dirname(path)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, sort_keys=True)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    _notify()


# ---------------------------------------------------------------------------
# SKILL.md frontmatter & category classification
# ---------------------------------------------------------------------------
def parse_skill_frontmatter(text: str) -> tuple[str, str]:
    """Extract `(name, description)` from `SKILL.md` YAML frontmatter,
    supporting quoted strings as well as `>`, `>-`, `|`, and `|-` blocks."""
    raw = str(text or "").lstrip("\ufeff")
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", raw, re.S)
    if not m:
        return "", ""
    name = ""
    desc = ""
    lines = m.group(1).splitlines()
    i = 0
    while i < len(lines):
        km = re.match(r"^(name|description):\s*(.*)$", lines[i])
        if km:
            key = km.group(1)
            val = km.group(2).strip()
            if val in (">", ">-", "|", "|-"):
                joiner = "\n" if val.startswith("|") else " "
                folded: list[str] = []
                i += 1
                while i < len(lines) and (
                    not lines[i].strip() or lines[i][:1] in (" ", "\t")
                ):
                    if lines[i].strip():
                        folded.append(lines[i].strip())
                    i += 1
                val = joiner.join(folded).strip()
                i -= 1
            else:
                val = val.strip().strip("\"'")
            if key == "name":
                name = val.strip()
            else:
                desc = re.sub(r"\s+", " ", val).strip()
        i += 1
    return name, desc


def strip_skill_frontmatter(text: str) -> str:
    raw = str(text or "").lstrip("\ufeff")
    return re.sub(r"^---\s*\r?\n.*?\r?\n---\s*(?:\r?\n)?", "", raw, count=1, flags=re.S).strip()


def infer_skill_category(name: str, description: str, body: str = "") -> str:
    """Auto-classify a skill into `frontend`, `ui-design`, `backend`,
    `database`, or `fullstack` when the user leaves Category on Auto-detect."""
    hay = f"{name} {description} {body[:1600]}".lower()
    slug = (name or "").lower()

    if any(k in slug for k in ("database", "postgres", "sqlite", "sql", "prisma", "drizzle", "schema")):
        return "database"
    if any(k in slug for k in ("fullstack", "full-stack", "monorepo")):
        return "fullstack"
    if any(k in slug for k in ("backend", "fastapi", "django", "express-api", "rest-api", "graphql")):
        return "backend"

    has_ui_tokens = any(
        w in hay
        for w in (
            "frontend", "front-end", "landing page", "website", "css", "html",
            "react", "tailwind", "typography", "palette", "hero", "ui", "layout",
            "motion", "shader", "responsive", "design",
        )
    )
    has_db_tokens = any(
        w in hay
        for w in ("migration", "foreign key", "sql", "postgresql", "sqlite", "table schema", "indexing")
    )
    has_be_tokens = any(
        w in hay
        for w in ("endpoint", "middleware", "authentication", "jwt", "fastapi", "express", "microservice")
    )

    if has_db_tokens and not has_ui_tokens and not has_be_tokens:
        return "database"
    if has_be_tokens and has_ui_tokens:
        return "fullstack"
    if has_be_tokens and not has_ui_tokens:
        return "backend"

    # Pure visual aesthetic / UI trend vs full frontend engineering workflow
    if (
        any(k in slug for k in ("minimalist-ui", "brutalist-ui", "glassmorphism", "neubrutalism", "visual-design", "ui-style"))
        and "scripts/" not in body
        and "starter.html" not in body
    ):
        return "ui-design"
    return "frontend"


# ---------------------------------------------------------------------------
# Spec & CLI command parser (`npx skills add ...`, GitHub URL, local path)
# ---------------------------------------------------------------------------
def parse_install_spec(spec: str, explicit_skill_filter: str = "") -> dict:
    """Parse any user-entered skill source string into a normalized dict:
      - `npx skills add https://github.com/Leonxlnx/taste-skill --skill "design-taste-frontend"`
      - `/plugin marketplace add Leonxlnx/taste-skill`
      - `/plugin install taste-skill@taste-skill`
      - `https://github.com/Leonxlnx/taste-skill[/tree/main/skills/taste-skill]`
      - `Leonxlnx/taste-skill`
      - local directory, `.zip`, or `.md` / `SKILL.md` path (or `file://` URL)
    """
    raw = str(spec or "").strip()
    skill_filter = str(explicit_skill_filter or "").strip().strip("\"'")
    if not raw:
        return {"kind": "empty", "error": "Enter a GitHub URL, `npx skills add ...` command, or local path."}

    # Handle multi-line paste (e.g. two plugin lines from a README): pick first repo-bearing line
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) > 1:
        for ln in lines:
            if "github.com/" in ln or "/" in ln:
                raw = ln
                break
        else:
            raw = lines[0]

    # Strip `file://` URL if passed from QML Dialog
    if raw.lower().startswith("file://"):
        parsed_u = urllib.parse.urlparse(raw)
        local_p = urllib.request.url2pathname(parsed_u.path)
        if os.name == "nt" and local_p.startswith("\\") and len(local_p) > 2 and local_p[2] == ":":
            local_p = local_p.lstrip("\\")
        raw = local_p

    # Check if `raw` is already an existing local path before shell-splitting (preserves spaces!)
    expanded = os.path.expanduser(raw.strip("\"'"))
    if os.path.exists(expanded):
        return {
            "kind": "local",
            "path": os.path.abspath(expanded),
            "skill_filter": skill_filter,
            "original": raw,
        }

    # Parse CLI-style invocations (`npx skills add ...`, `skills add ...`, `/plugin ...`, `codex plugin ...`)
    lowered = raw.lower()
    if lowered.startswith(("npx ", "pnpm dlx ", "bunx ", "skills ", "/plugin ", "codex plugin ")):
        try:
            tokens = shlex.split(raw)
        except ValueError:
            tokens = raw.split()
        target_tok = ""
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok in ("--skill", "-s") and i + 1 < len(tokens):
                if not skill_filter:
                    skill_filter = tokens[i + 1].strip("\"'")
                i += 2
                continue
            if tok.startswith("--skill="):
                if not skill_filter:
                    skill_filter = tok.split("=", 1)[1].strip("\"'")
                i += 1
                continue
            if tok.startswith("-"):
                i += 1
                continue
            if tok.lower() in {
                "npx", "pnpm", "dlx", "bunx", "skills", "agent-skills",
                "add", "install", "i", "/plugin", "plugin", "marketplace", "codex",
            }:
                i += 1
                continue
            if not target_tok:
                target_tok = tok.strip("\"'")
            i += 1
        if target_tok:
            raw = target_tok

    # Re-check local path after stripping CLI wrapper
    expanded = os.path.expanduser(raw.strip("\"'"))
    if os.path.exists(expanded):
        return {
            "kind": "local",
            "path": os.path.abspath(expanded),
            "skill_filter": skill_filter,
            "original": raw,
        }

    # `owner/repo@skill` shorthand
    if "@" in raw and not raw.lower().startswith(("http://", "https://", "git@")):
        left, right = raw.split("@", 1)
        if _OWNER_REPO_RE.match(left.strip()) and right.strip() and not skill_filter:
            raw = left.strip()
            skill_filter = right.strip()

    # GitHub full URL
    gh = _GITHUB_URL_RE.match(raw.rstrip("/"))
    if gh:
        owner = gh.group(1)
        repo = gh.group(2)
        if repo.endswith(".git"):
            repo = repo[:-4]
        ref = gh.group(4) or ""
        subpath = (gh.group(5) or "").strip("/")
        if subpath.lower().endswith("/skill.md"):
            subpath = subpath[:-len("/skill.md")].strip("/")
        elif subpath.lower() == "skill.md":
            subpath = ""
        return {
            "kind": "github",
            "owner": owner,
            "repo": repo,
            "ref": ref,
            "subpath": subpath,
            "url": f"https://github.com/{owner}/{repo}",
            "skill_filter": skill_filter,
            "original": raw,
        }

    # `owner/repo` shorthand (e.g. `Leonxlnx/taste-skill`)
    orr = _OWNER_REPO_RE.match(raw.strip("/"))
    if orr:
        owner, repo = orr.group(1), orr.group(2)
        if repo.endswith(".git"):
            repo = repo[:-4]
        return {
            "kind": "github",
            "owner": owner,
            "repo": repo,
            "ref": "",
            "subpath": "",
            "url": f"https://github.com/{owner}/{repo}",
            "skill_filter": skill_filter,
            "original": raw,
        }

    # Direct raw `.md` or `.zip` HTTP(S) URL
    if raw.lower().startswith(("http://", "https://")):
        return {
            "kind": "url",
            "url": raw,
            "skill_filter": skill_filter,
            "original": raw,
        }

    return {
        "kind": "invalid",
        "error": (
            f"Could not find local path or GitHub repository '{raw}'. "
            "Paste a GitHub URL (e.g. https://github.com/Leonxlnx/taste-skill), "
            "`owner/repo`, an `npx skills add ...` command, or an existing local folder/file."
        ),
    }


# ---------------------------------------------------------------------------
# Safe archive extraction, streaming GitHub download & fast zip skill discovery
# ---------------------------------------------------------------------------
class InstallCancelledError(RuntimeError):
    """Raised when the user cancels an in-progress skill download/extraction."""


def _emit_progress(
    on_progress,
    phase: str,
    message: str,
    progress: float = -1.0,
    detail: str = "",
    downloaded_bytes: int = 0,
    total_bytes: int = 0,
    speed_bps: float = 0.0,
) -> None:
    if on_progress is None:
        return
    try:
        on_progress({
            "phase": phase,
            "message": message,
            "progress": float(progress),
            "detail": detail,
            "downloaded_bytes": int(downloaded_bytes),
            "total_bytes": int(total_bytes),
            "speed_bps": float(speed_bps),
        })
    except Exception:  # noqa: BLE001
        pass


def _format_bytes_short(num_bytes: float) -> str:
    if num_bytes < 1024:
        return f"{int(num_bytes)} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def _safe_extract_zip(zf: zipfile.ZipFile, dest_dir: str) -> str:
    dest_abs = os.path.abspath(dest_dir)
    os.makedirs(dest_abs, exist_ok=True)
    for member in zf.infolist():
        rel_name = member.filename.replace("\\", "/").lstrip("/")
        if not rel_name or ".." in rel_name.split("/"):
            continue
        target_path = os.path.abspath(os.path.join(dest_abs, *rel_name.split("/")))
        if not (target_path == dest_abs or target_path.startswith(dest_abs + os.sep)):
            continue
        if member.is_dir() or member.filename.endswith("/"):
            os.makedirs(target_path, exist_ok=True)
        else:
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            with zf.open(member, "r") as src, open(target_path, "wb") as out:
                shutil.copyfileobj(src, out)
    # Unwrap single top-level directory (standard GitHub zipball structure)
    entries = [e for e in os.listdir(dest_abs) if not e.startswith(".")]
    if len(entries) == 1 and os.path.isdir(os.path.join(dest_abs, entries[0])):
        return os.path.join(dest_abs, entries[0])
    return dest_abs


def _http_get_bytes(url: str, timeout: float = 45.0) -> bytes:
    return _http_stream_bytes(url, timeout=timeout)


def _http_stream_bytes(
    url: str,
    timeout: float = 60.0,
    on_progress=None,
    cancel_event: threading.Event | None = None,
    label: str = "",
) -> bytes:
    """Stream `url` in 256 KB chunks while emitting live MB & throughput telemetry.
    If `_http_get_bytes` was monkey-patched in a test, delegates to it seamlessly."""
    if _http_get_bytes is not _ORIG_HTTP_GET_BYTES:
        if cancel_event is not None and cancel_event.is_set():
            raise InstallCancelledError("Installation cancelled.")
        data = _http_get_bytes(url, timeout=timeout)
        _emit_progress(
            on_progress,
            phase="downloading",
            message=f"Downloaded {label or 'skill package'}",
            progress=0.5,
            detail=_format_bytes_short(len(data)),
            downloaded_bytes=len(data),
            total_bytes=len(data),
        )
        return data

    if cancel_event is not None and cancel_event.is_set():
        raise InstallCancelledError("Installation cancelled.")

    target_label = label or "skill package"
    _emit_progress(
        on_progress,
        phase="connecting",
        message=f"Connecting to {target_label}\u2026",
        progress=-1.0,
        detail="Opening HTTPS stream",
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Friday-Agent-SkillInstaller/2.0",
            "Accept": "*/*",
        },
    )
    t_start = time.monotonic()
    last_emit = 0.0
    chunks: list[bytes] = []
    downloaded = 0
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_len = resp.headers.get("Content-Length")
        total = int(raw_len) if raw_len and raw_len.isdigit() else 0
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise InstallCancelledError("Installation cancelled.")
            chunk = resp.read(262144)  # 256 KB chunks for high throughput
            if not chunk:
                break
            chunks.append(chunk)
            downloaded += len(chunk)
            now = time.monotonic()
            if on_progress is not None and (now - last_emit >= 0.08):
                last_emit = now
                elapsed = max(0.001, now - t_start)
                speed = downloaded / elapsed
                pct = (0.52 * (downloaded / total)) if total > 0 else -1.0
                detail = _format_bytes_short(downloaded)
                if total > 0:
                    detail += f" / {_format_bytes_short(total)}"
                if speed > 1024:
                    detail += f" \u00b7 {_format_bytes_short(speed)}/s"
                _emit_progress(
                    on_progress,
                    phase="downloading",
                    message=f"Downloading {target_label}\u2026",
                    progress=pct,
                    detail=detail,
                    downloaded_bytes=downloaded,
                    total_bytes=total,
                    speed_bps=speed,
                )
    raw = b"".join(chunks)
    elapsed = max(0.001, time.monotonic() - t_start)
    _emit_progress(
        on_progress,
        phase="downloading",
        message=f"Downloaded {target_label}",
        progress=0.52,
        detail=f"{_format_bytes_short(len(raw))} in {elapsed:.1f}s",
        downloaded_bytes=len(raw),
        total_bytes=len(raw),
        speed_bps=len(raw) / elapsed,
    )
    return raw


_ORIG_HTTP_GET_BYTES = _http_get_bytes


def _download_github_zip_bytes(
    owner: str,
    repo: str,
    ref: str = "",
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> tuple[bytes, str]:
    """Download `owner/repo` zip archive directly into memory without any slow
    `api.github.com` pre-flight round-trip (uses `zip/HEAD` first when `ref` is empty)."""
    candidates: list[tuple[str, str]] = []
    if ref:
        candidates.append((ref, f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{ref}"))
        candidates.append((ref, f"https://codeload.github.com/{owner}/{repo}/zip/refs/tags/{ref}"))
        candidates.append((ref, f"https://github.com/{owner}/{repo}/archive/{ref}.zip"))
    else:
        # `zip/HEAD` streams the repository's default branch directly in ONE request!
        candidates.append(("HEAD", f"https://codeload.github.com/{owner}/{repo}/zip/HEAD"))
        candidates.append(("main", f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/main"))
        candidates.append(("master", f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/master"))

    last_err = ""
    for cand_ref, url in candidates:
        if cancel_event is not None and cancel_event.is_set():
            raise InstallCancelledError("Installation cancelled.")
        try:
            raw_zip = _http_stream_bytes(
                url,
                timeout=90.0,
                on_progress=on_progress,
                cancel_event=cancel_event,
                label=f"{owner}/{repo}",
            )
            if raw_zip[:4] == b"PK\x03\x04":
                return raw_zip, cand_ref
            last_err = "Response was not a valid ZIP archive"
        except InstallCancelledError:
            raise
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code} fetching {owner}/{repo}"
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)

    raise RuntimeError(
        f"Could not download GitHub repository '{owner}/{repo}'"
        + (f" ({last_err})" if last_err else "")
    )


def _download_github_repo(
    owner: str,
    repo: str,
    ref: str = "",
    temp_dir: str = "",
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> tuple[str, str]:
    """Fallback tree downloader when `git clone` is needed."""
    try:
        raw_zip, resolved_ref = _download_github_zip_bytes(
            owner, repo, ref=ref, on_progress=on_progress, cancel_event=cancel_event
        )
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            root = _safe_extract_zip(zf, os.path.join(temp_dir, "extracted"))
            return root, resolved_ref
    except InstallCancelledError:
        raise
    except Exception as first_exc:  # noqa: BLE001
        last_err = str(first_exc)

    git_bin = shutil.which("git")
    if git_bin:
        _emit_progress(
            on_progress,
            phase="downloading",
            message=f"Cloning {owner}/{repo} via git\u2026",
            progress=-1.0,
        )
        clone_dir = os.path.join(temp_dir, "git_clone")
        cmd = [git_bin, "clone", "--depth", "1"]
        if ref:
            cmd.extend(["--branch", ref])
        cmd.extend([f"https://github.com/{owner}/{repo}.git", clone_dir])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode == 0 and os.path.isdir(clone_dir):
            return clone_dir, ref or "HEAD"

    raise RuntimeError(
        f"Could not download GitHub repository '{owner}/{repo}'"
        + (f" ({last_err})" if last_err else "")
    )


def _discover_skills_in_zip(raw_zip: bytes, subpath: str = "") -> list[dict]:
    """Inspect a ZIP archive in memory (< 5ms even for 1,800+ files) without
    extracting anything to `%TEMP%`. Reads only `SKILL.md` entries."""
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
        safe_files: list[str] = []
        info_by_norm: dict[str, zipfile.ZipInfo] = {}
        for info in zf.infolist():
            if info.is_dir() or info.filename.endswith("/"):
                continue
            norm = info.filename.replace("\\", "/").lstrip("/")
            if not norm or ".." in norm.split("/"):
                continue
            safe_files.append(norm)
            info_by_norm[norm] = info

        if not safe_files:
            return []

        # Detect standard GitHub single top-level wrapper folder (e.g. `taste-skill-HEAD/`)
        non_dot = [p for p in safe_files if not p.split("/", 1)[0].startswith(".")]
        top_roots = {p.split("/", 1)[0] for p in non_dot if "/" in p}
        has_root_level_files = any("/" not in p for p in non_dot)
        logical_root = (next(iter(top_roots)) + "/") if (len(top_roots) == 1 and not has_root_level_files) else ""

        sub_clean = subpath.strip("/")
        search_prefix = f"{logical_root}{sub_clean}/" if sub_clean else logical_root

        # Locate `SKILL.md` candidates in the exact 3-tier Agent Skills hierarchy
        md_rel_by_dir: dict[str, str] = {}
        for norm in safe_files:
            if not norm.startswith(search_prefix):
                continue
            rel = norm[len(search_prefix):]
            parts = rel.split("/")
            if parts[-1].lower() != "skill.md":
                continue
            dir_parts = parts[:-1]
            if any(seg in _SKIP_SCAN_DIRS or seg.startswith(".") for seg in dir_parts):
                continue
            rel_dir = "/".join(dir_parts)
            md_rel_by_dir[rel_dir] = norm

        ordered_rel_dirs: list[str] = []
        # 1. Direct `<search_prefix>SKILL.md`
        if "" in md_rel_by_dir:
            ordered_rel_dirs.append("")
        # 2. `<search_prefix>skills/<child>/SKILL.md` or `<search_prefix>skills/<group>/<child>/SKILL.md`
        for rd in sorted(md_rel_by_dir):
            segs = rd.split("/") if rd else []
            if len(segs) in (2, 3) and segs[0] == "skills" and rd not in ordered_rel_dirs:
                ordered_rel_dirs.append(rd)
        # 3. `<search_prefix><child>/SKILL.md`
        if not ordered_rel_dirs:
            for rd in sorted(md_rel_by_dir):
                segs = rd.split("/") if rd else []
                if len(segs) == 1 and rd:
                    ordered_rel_dirs.append(rd)

        results: list[dict] = []
        for rd in ordered_rel_dirs:
            md_norm = md_rel_by_dir[rd]
            content = zf.read(info_by_norm[md_norm]).decode("utf-8", errors="replace")
            fm_name, fm_desc = parse_skill_frontmatter(content)
            zip_skill_prefix = f"{search_prefix}{rd}/" if rd else search_prefix
            # Derive folder_name cleanly even when rd == ""
            trimmed_prefix = zip_skill_prefix.rstrip("/")
            folder_name = trimmed_prefix.split("/")[-1] if trimmed_prefix else "skill"
            install_name = fm_name or folder_name
            rel_subpath = zip_skill_prefix[len(logical_root):].strip("/")
            results.append({
                "zip_prefix": zip_skill_prefix,
                "folder_name": folder_name,
                "name": install_name,
                "id": _sanitize_skill_id(install_name),
                "description": fm_desc or strip_skill_frontmatter(content)[:220],
                "body": content,
                "subpath": rel_subpath,
            })
        return results


def _extract_zip_skill_direct(
    raw_zip: bytes,
    zip_prefix: str,
    dest_dir: str,
    skill_name: str = "",
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> dict:
    """Single-pass parallel extraction of ONLY `zip_prefix` straight into an
    atomic staging directory beside `dest_dir` (zero `%TEMP%` double-copy,
    zero `os.walk` recount, ~4-6x faster on Windows NTFS for 1,700+ files)."""
    dest_abs = os.path.abspath(dest_dir)
    parent_dir = os.path.dirname(dest_abs)
    os.makedirs(parent_dir, exist_ok=True)
    stage_dir = f"{dest_abs}.installing_{os.getpid()}_{int(time.monotonic() * 1000)}"
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir, ignore_errors=True)
    os.makedirs(stage_dir, exist_ok=True)

    try:
        tasks: list[tuple[str, str]] = []  # (zip_member_name, abs_out_path)
        unique_dirs: set[str] = {stage_dir}
        top_entries: set[str] = set()

        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            for info in zf.infolist():
                if info.is_dir() or info.filename.endswith("/"):
                    continue
                norm = info.filename.replace("\\", "/").lstrip("/")
                if not norm.startswith(zip_prefix):
                    continue
                rel = norm[len(zip_prefix):].lstrip("/")
                if not rel:
                    continue
                parts = rel.split("/")
                if ".." in parts or any(p in {".git", "__pycache__", "node_modules", ".DS_Store"} for p in parts):
                    continue
                if len(parts) == 1 and parts[0].lower() == "skill.md":
                    parts[0] = "SKILL.md"
                top_entries.add(parts[0].lower())
                out_path = os.path.abspath(os.path.join(stage_dir, *parts))
                if not out_path.startswith(stage_dir + os.sep):
                    continue
                unique_dirs.add(os.path.dirname(out_path))
                tasks.append((info.filename, out_path))

        for d in sorted(unique_dirs):
            os.makedirs(d, exist_ok=True)

        total_files = len(tasks)
        _emit_progress(
            on_progress,
            phase="extracting",
            message=f"Unpacking {skill_name or 'skill'}\u2026",
            progress=0.55,
            detail=f"0 / {total_files:,} files",
        )

        # Thread-local ZipFile over shared `raw_zip` bytes -> parallel inflate + NTFS writes!
        tls = threading.local()
        done_lock = threading.Lock()
        done_count = 0
        last_emit = 0.0

        def _write_one(item: tuple[str, str]) -> None:
            nonlocal done_count, last_emit
            if cancel_event is not None and cancel_event.is_set():
                raise InstallCancelledError("Installation cancelled.")
            member_name, out_path = item
            zlocal = getattr(tls, "zf", None)
            if zlocal is None:
                zlocal = zipfile.ZipFile(io.BytesIO(raw_zip))
                tls.zf = zlocal
            data = zlocal.read(member_name)
            with open(out_path, "wb") as fh:
                fh.write(data)
            if on_progress is not None:
                with done_lock:
                    done_count += 1
                    now = time.monotonic()
                    if done_count == total_files or (now - last_emit >= 0.06):
                        last_emit = now
                        frac = done_count / max(1, total_files)
                        _emit_progress(
                            on_progress,
                            phase="extracting",
                            message=f"Unpacking {skill_name or 'skill'}\u2026",
                            progress=0.55 + 0.40 * frac,
                            detail=f"{done_count:,} / {total_files:,} files",
                        )

        workers = min(8, max(1, total_files))
        if workers <= 1:
            for t in tasks:
                _write_one(t)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(_write_one, tasks))

        if cancel_event is not None and cancel_event.is_set():
            raise InstallCancelledError("Installation cancelled.")

        # Atomic directory swap so an interrupted update never breaks an existing skill
        backup_dir = f"{dest_abs}.prev_{os.getpid()}"
        if os.path.exists(backup_dir):
            shutil.rmtree(backup_dir, ignore_errors=True)
        if os.path.exists(dest_abs):
            os.replace(dest_abs, backup_dir)
        try:
            os.replace(stage_dir, dest_abs)
        except Exception:
            if os.path.exists(backup_dir) and not os.path.exists(dest_abs):
                os.replace(backup_dir, dest_abs)
            raise
        finally:
            if os.path.exists(backup_dir):
                shutil.rmtree(backup_dir, ignore_errors=True)

        return {
            "files_count": total_files,
            "has_scripts": "scripts" in top_entries,
            "has_references": "references" in top_entries,
            "has_assets": "assets" in top_entries,
            "has_library": "library" in top_entries,
        }
    except Exception:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def _find_skill_md_case_insensitive(folder: str) -> str:
    try:
        for entry in os.listdir(folder):
            if entry.lower() == "skill.md" and os.path.isfile(os.path.join(folder, entry)):
                return os.path.join(folder, entry)
    except OSError:
        pass
    return ""


def discover_skills_in_tree(root_dir: str, subpath: str = "") -> list[dict]:
    """Locate skill directories inside `root_dir` (optionally narrowed to `subpath`).
    Supports:
      1. `<search_root>/SKILL.md` (single skill folder)
      2. `<search_root>/skills/<name>/SKILL.md` (standard Agent Skills repo layout, e.g. `taste-skill`)
      3. `<search_root>/<name>/SKILL.md` and `<search_root>/<group>/<name>/SKILL.md`
    """
    base_root = os.path.abspath(root_dir)
    search_root = os.path.abspath(os.path.join(base_root, *subpath.split("/"))) if subpath else base_root
    if not os.path.exists(search_root):
        return []

    found_dirs: list[str] = []
    seen_abs: set[str] = set()

    def _add_candidate(d: str) -> None:
        ad = os.path.abspath(d)
        if ad in seen_abs:
            return
        md_file = _find_skill_md_case_insensitive(ad)
        if md_file:
            seen_abs.add(ad)
            found_dirs.append(ad)

    # 1. Direct skill folder
    _add_candidate(search_root)

    # 2. `skills/*/` (standard multi/single skill repo layout)
    skills_sub = os.path.join(search_root, "skills")
    if os.path.isdir(skills_sub):
        for child in sorted(os.listdir(skills_sub)):
            if child in _SKIP_SCAN_DIRS or child.startswith("."):
                continue
            cpath = os.path.join(skills_sub, child)
            if os.path.isdir(cpath):
                _add_candidate(cpath)
                # Also check 1 nested group level (`skills/<group>/<skill>/SKILL.md`)
                if os.path.abspath(cpath) not in seen_abs:
                    for grand in sorted(os.listdir(cpath)):
                        if grand in _SKIP_SCAN_DIRS or grand.startswith("."):
                            continue
                        gpath = os.path.join(cpath, grand)
                        if os.path.isdir(gpath):
                            _add_candidate(gpath)

    # 3. Direct children `<search_root>/<child>/SKILL.md`
    if not found_dirs and os.path.isdir(search_root):
        for child in sorted(os.listdir(search_root)):
            if child in _SKIP_SCAN_DIRS or child.startswith("."):
                continue
            cpath = os.path.join(search_root, child)
            if os.path.isdir(cpath):
                _add_candidate(cpath)

    results: list[dict] = []
    for sdir in found_dirs:
        md_file = _find_skill_md_case_insensitive(sdir)
        try:
            content = Path(md_file).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fm_name, fm_desc = parse_skill_frontmatter(content)
        folder_name = os.path.basename(sdir.rstrip("/\\"))
        install_name = fm_name or folder_name
        rel_subpath = os.path.relpath(sdir, base_root).replace("\\", "/")
        if rel_subpath == ".":
            rel_subpath = ""
        results.append({
            "folder": sdir,
            "folder_name": folder_name,
            "name": install_name,
            "id": _sanitize_skill_id(install_name),
            "description": fm_desc or strip_skill_frontmatter(content)[:220],
            "body": content,
            "subpath": rel_subpath,
        })
    return results


def _count_tree_stats(skill_dir: str) -> dict:
    files_count = 0
    for dp, dirs, files in os.walk(skill_dir):
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "node_modules"}]
        files_count += len(files)
    top_entries = {e.lower() for e in os.listdir(skill_dir)} if os.path.isdir(skill_dir) else set()
    return {
        "files_count": files_count,
        "has_scripts": "scripts" in top_entries,
        "has_references": "references" in top_entries,
        "has_assets": "assets" in top_entries,
        "has_library": "library" in top_entries,
    }


def _copy_skill_folder_clean(src_dir: str, dest_dir: str) -> None:
    if os.path.exists(dest_dir):
        shutil.rmtree(dest_dir)

    def _ignore(_dir: str, names: list[str]) -> set[str]:
        return {n for n in names if n in {".git", "__pycache__", "node_modules", ".DS_Store"}}

    shutil.copytree(src_dir, dest_dir, symlinks=False, ignore=_ignore)
    # Normalize `skill.md` -> `SKILL.md` if needed
    md = _find_skill_md_case_insensitive(dest_dir)
    if md and os.path.basename(md) != "SKILL.md":
        os.replace(md, os.path.join(dest_dir, "SKILL.md"))


# ---------------------------------------------------------------------------
# Public Install / Update / Toggle / Uninstall API
# ---------------------------------------------------------------------------
def install_skill(
    spec: str,
    category: str = "auto",
    skill_filter: str = "",
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> dict:
    """Install one or more Agent Skills from `spec` into Friday's persistent
    skill store (`~/.friday/skills/installed/<id>/`).

    Returns `{"ok": bool, "installed": list[dict], "message": str, "error": str}`.
    """
    parsed = parse_install_spec(spec, explicit_skill_filter=skill_filter)
    if parsed["kind"] in ("empty", "invalid"):
        return {"ok": False, "installed": [], "message": "", "error": parsed["error"]}

    cat_choice = str(category or "auto").strip().lower()
    if cat_choice not in VALID_CATEGORIES:
        cat_choice = "auto"

    wanted = str(parsed.get("skill_filter") or "").strip().lower()
    tmp_dir: str | None = None
    raw_zip_payload: bytes | None = None
    try:
        source_meta: dict = {}
        candidates: list[dict] = []

        if parsed["kind"] == "github":
            owner = parsed["owner"]
            repo = parsed["repo"]
            try:
                raw_zip_payload, resolved_ref = _download_github_zip_bytes(
                    owner,
                    repo,
                    ref=parsed.get("ref") or "",
                    on_progress=on_progress,
                    cancel_event=cancel_event,
                )
                _emit_progress(
                    on_progress,
                    phase="scanning",
                    message=f"Scanning {owner}/{repo} for Agent Skills\u2026",
                    progress=0.54,
                )
                candidates = _discover_skills_in_zip(
                    raw_zip_payload, subpath=parsed.get("subpath") or ""
                )
            except InstallCancelledError:
                raise
            except Exception:
                # Fallback to git clone if HTTPS zipball failed (e.g. private repo with local git auth)
                tmp_dir = tempfile.mkdtemp(prefix="friday_skill_install_")
                root, resolved_ref = _download_github_repo(
                    owner,
                    repo,
                    ref=parsed.get("ref") or "",
                    temp_dir=tmp_dir,
                    on_progress=on_progress,
                    cancel_event=cancel_event,
                )
                candidates = discover_skills_in_tree(root, subpath=parsed.get("subpath") or "")
            source_meta = {
                "source_type": "github",
                "source": parsed["url"],
                "repo": f"{owner}/{repo}",
                "ref": resolved_ref,
            }

        elif parsed["kind"] == "url":
            url = parsed["url"]
            url_path = urllib.parse.urlparse(url).path
            lower_p = url_path.lower()
            raw_bytes = _http_stream_bytes(
                url,
                timeout=60.0,
                on_progress=on_progress,
                cancel_event=cancel_event,
                label=os.path.basename(url_path) or url,
            )
            if lower_p.endswith(".zip") or raw_bytes[:4] == b"PK\x03\x04":
                raw_zip_payload = raw_bytes
                _emit_progress(
                    on_progress,
                    phase="scanning",
                    message="Scanning ZIP package\u2026",
                    progress=0.54,
                )
                candidates = _discover_skills_in_zip(raw_zip_payload)
                source_meta = {"source_type": "url", "source": url, "repo": "", "ref": ""}
            else:
                tmp_dir = tempfile.mkdtemp(prefix="friday_skill_install_")
                text = raw_bytes.decode("utf-8", errors="replace")
                fm_name, _fm_desc = parse_skill_frontmatter(text)
                stem = Path(url_path).stem
                if stem.lower() == "skill":
                    stem = Path(url_path).parent.name or "custom-skill"
                sname = fm_name or stem or "custom-skill"
                wrap_dir = os.path.join(tmp_dir, "single_url", _sanitize_skill_id(sname))
                os.makedirs(wrap_dir, exist_ok=True)
                if not fm_name:
                    text = f"---\nname: {sname}\ndescription: Custom skill imported from {url}\n---\n\n{text}"
                Path(wrap_dir, "SKILL.md").write_text(text, encoding="utf-8")
                candidates = discover_skills_in_tree(wrap_dir)
                source_meta = {"source_type": "url", "source": url, "repo": "", "ref": ""}

        elif parsed["kind"] == "local":
            lpath = parsed["path"]
            _emit_progress(
                on_progress,
                phase="scanning",
                message=f"Reading {os.path.basename(lpath) or lpath}\u2026",
                progress=0.35,
            )
            if os.path.isdir(lpath):
                candidates = discover_skills_in_tree(lpath)
                # Also support importing a plain folder of `.md` files that lacks `SKILL.md`
                if not candidates:
                    md_files = sorted(
                        f for f in os.listdir(lpath)
                        if f.lower().endswith(".md") and os.path.isfile(os.path.join(lpath, f))
                    )
                    if md_files:
                        tmp_dir = tempfile.mkdtemp(prefix="friday_skill_install_")
                        sname = os.path.basename(lpath.rstrip("/\\")) or "local-skill"
                        wrap_dir = os.path.join(tmp_dir, "wrapped_dir", _sanitize_skill_id(sname))
                        _copy_skill_folder_clean(lpath, wrap_dir)
                        combined = Path(lpath, md_files[0]).read_text(encoding="utf-8", errors="replace")
                        fm_name, _ = parse_skill_frontmatter(combined)
                        if not fm_name:
                            combined = f"---\nname: {sname}\ndescription: Local skill imported from {sname}\n---\n\n{combined}"
                        Path(wrap_dir, "SKILL.md").write_text(combined, encoding="utf-8")
                        candidates = discover_skills_in_tree(wrap_dir)
                source_meta = {"source_type": "local", "source": lpath, "repo": "", "ref": ""}
            elif lpath.lower().endswith(".zip"):
                raw_zip_payload = Path(lpath).read_bytes()
                candidates = _discover_skills_in_zip(raw_zip_payload)
                source_meta = {"source_type": "zip", "source": lpath, "repo": "", "ref": ""}
            elif lpath.lower().endswith(".md"):
                tmp_dir = tempfile.mkdtemp(prefix="friday_skill_install_")
                text = Path(lpath).read_text(encoding="utf-8", errors="replace")
                fm_name, _ = parse_skill_frontmatter(text)
                stem = Path(lpath).stem
                if stem.lower() == "skill":
                    stem = Path(lpath).parent.name or "local-skill"
                sname = fm_name or stem
                wrap_dir = os.path.join(tmp_dir, "single_md", _sanitize_skill_id(sname))
                os.makedirs(wrap_dir, exist_ok=True)
                if not fm_name:
                    text = f"---\nname: {sname}\ndescription: Custom skill imported from {os.path.basename(lpath)}\n---\n\n{text}"
                Path(wrap_dir, "SKILL.md").write_text(text, encoding="utf-8")
                candidates = discover_skills_in_tree(wrap_dir)
                source_meta = {"source_type": "local", "source": lpath, "repo": "", "ref": ""}
            else:
                return {
                    "ok": False,
                    "installed": [],
                    "message": "",
                    "error": "Unsupported file type. Pick a skill folder, `.zip` archive, or `.md` / `SKILL.md` file.",
                }

        if not candidates:
            return {
                "ok": False,
                "installed": [],
                "message": "",
                "error": "No `SKILL.md` (or `.md` skill file) was found in that source.",
            }

        available_names = [c["name"] for c in candidates]
        if wanted:
            matched = [
                c for c in candidates
                if wanted in {
                    c["name"].lower(),
                    c["id"].lower(),
                    c["folder_name"].lower(),
                }
            ]
            if not matched:
                return {
                    "ok": False,
                    "installed": [],
                    "message": "",
                    "error": (
                        f"No skill named '{wanted}' found. Available in this source: "
                        + ", ".join(available_names)
                    ),
                }
            candidates = matched

        manifest = load_manifest()
        skills_map = manifest.setdefault("skills", {})
        now = time.time()
        installed_records: list[dict] = []

        for cand in candidates:
            if cancel_event is not None and cancel_event.is_set():
                raise InstallCancelledError("Installation cancelled.")
            sid = cand["id"]
            dest = os.path.join(installed_skills_dir(), sid)
            if "zip_prefix" in cand and raw_zip_payload is not None:
                stats = _extract_zip_skill_direct(
                    raw_zip_payload,
                    cand["zip_prefix"],
                    dest,
                    skill_name=cand["name"],
                    on_progress=on_progress,
                    cancel_event=cancel_event,
                )
            else:
                _emit_progress(
                    on_progress,
                    phase="extracting",
                    message=f"Copying {cand['name']}\u2026",
                    progress=0.75,
                )
                _copy_skill_folder_clean(cand["folder"], dest)
                stats = _count_tree_stats(dest)
            prev = skills_map.get(sid) or {}
            resolved_cat = (
                cat_choice
                if cat_choice in VALID_CATEGORIES
                else (
                    prev.get("category")
                    if prev.get("category") in VALID_CATEGORIES
                    else infer_skill_category(cand["name"], cand["description"], cand["body"])
                )
            )
            rec = {
                "id": sid,
                "name": cand["name"],
                "description": cand["description"][:360],
                "category": resolved_cat,
                "enabled": bool(prev.get("enabled", True)),
                "source_type": source_meta.get("source_type", "local"),
                "source": source_meta.get("source", ""),
                "repo": source_meta.get("repo", ""),
                "ref": source_meta.get("ref", ""),
                "subpath": cand.get("subpath") or parsed.get("subpath") or "",
                "skill_filter": cand["name"],
                "installed_at": float(prev.get("installed_at") or now),
                "updated_at": now,
                **stats,
            }
            skills_map[sid] = rec
            installed_records.append(rec)

        _emit_progress(
            on_progress,
            phase="saving",
            message="Activating skill in Friday\u2026",
            progress=0.98,
        )
        save_manifest(manifest)
        names_str = ", ".join(r["name"] for r in installed_records)
        noun = "skill" if len(installed_records) == 1 else "skills"
        done_msg = f"Installed {len(installed_records)} {noun}: {names_str}. Friday will now use it automatically in matching builds."
        _emit_progress(
            on_progress,
            phase="done",
            message=done_msg,
            progress=1.0,
            detail="Ready",
        )
        return {
            "ok": True,
            "installed": installed_records,
            "message": done_msg,
            "error": "",
        }
    except InstallCancelledError:
        return {
            "ok": False,
            "cancelled": True,
            "installed": [],
            "message": "",
            "error": "Installation cancelled.",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "installed": [],
            "message": "",
            "error": str(exc) or exc.__class__.__name__,
        }
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def update_skill(
    skill_id: str,
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> dict:
    manifest = load_manifest()
    rec = (manifest.get("skills") or {}).get(skill_id)
    if not rec:
        return {"ok": False, "error": f"Skill '{skill_id}' is not installed."}
    stype = rec.get("source_type")
    source = str(rec.get("source") or "").strip()
    if stype == "github" and rec.get("repo"):
        target = f"https://github.com/{rec['repo']}"
    elif source and (stype in ("url", "local", "zip")):
        target = source
    else:
        return {"ok": False, "error": f"'{rec.get('name') or skill_id}' has no upstream source to update from."}
    res = install_skill(
        target,
        category=rec.get("category") or "auto",
        skill_filter=rec.get("skill_filter") or rec.get("name") or "",
        on_progress=on_progress,
        cancel_event=cancel_event,
    )
    if res.get("ok"):
        res["message"] = f"Updated '{rec.get('name') or skill_id}' cleanly."
    return res


def update_all_skills(
    on_progress=None,
    cancel_event: threading.Event | None = None,
) -> dict:
    manifest = load_manifest()
    skills_map = manifest.get("skills") or {}
    updatable = [
        sid for sid, r in skills_map.items()
        if r.get("source_type") in ("github", "url") or (
            r.get("source_type") in ("local", "zip") and os.path.exists(str(r.get("source") or ""))
        )
    ]
    if not updatable:
        return {"ok": True, "updated": 0, "failed": 0, "message": "No updatable skills installed yet."}
    ok_count = 0
    errors: list[str] = []
    for idx, sid in enumerate(updatable, start=1):
        if cancel_event is not None and cancel_event.is_set():
            return {"ok": False, "cancelled": True, "updated": ok_count, "failed": len(errors), "error": "Update cancelled."}
        _emit_progress(
            on_progress,
            phase="connecting",
            message=f"Updating {sid} ({idx}/{len(updatable)})\u2026",
            progress=(idx - 1) / len(updatable),
        )
        r = update_skill(sid, on_progress=on_progress, cancel_event=cancel_event)
        if r.get("cancelled"):
            return {"ok": False, "cancelled": True, "updated": ok_count, "failed": len(errors), "error": "Update cancelled."}
        if r.get("ok"):
            ok_count += 1
        else:
            errors.append(f"{sid}: {r.get('error')}")
    msg = f"Updated {ok_count} of {len(updatable)} skill(s)."
    if errors:
        msg += " Issues: " + "; ".join(errors[:3])
    return {"ok": len(errors) == 0, "updated": ok_count, "failed": len(errors), "message": msg}


def set_skill_enabled(skill_id: str, enabled: bool) -> bool:
    manifest = load_manifest()
    rec = (manifest.get("skills") or {}).get(skill_id)
    if not rec:
        return False
    rec["enabled"] = bool(enabled)
    save_manifest(manifest)
    return True


def set_skill_category(skill_id: str, category: str) -> bool:
    cat = str(category or "").strip().lower()
    if cat not in VALID_CATEGORIES:
        return False
    manifest = load_manifest()
    rec = (manifest.get("skills") or {}).get(skill_id)
    if not rec:
        return False
    rec["category"] = cat
    save_manifest(manifest)
    return True


def uninstall_skill(skill_id: str) -> bool:
    manifest = load_manifest()
    skills_map = manifest.get("skills") or {}
    if skill_id not in skills_map:
        return False
    del skills_map[skill_id]
    dest = os.path.join(installed_skills_dir(), _sanitize_skill_id(skill_id))
    if os.path.isdir(dest):
        shutil.rmtree(dest, ignore_errors=True)
    save_manifest(manifest)
    return True


def _format_source_display(rec: dict) -> str:
    stype = str(rec.get("source_type") or "local")
    if stype == "github":
        repo = rec.get("repo") or rec.get("source") or "GitHub"
        sub = rec.get("subpath") or ""
        ref = rec.get("ref") or ""
        parts = [f"GitHub · {repo}"]
        if ref:
            parts.append(f"@{ref}")
        if sub:
            parts.append(f"({sub})")
        return " ".join(parts)
    src = str(rec.get("source") or "")
    if stype == "zip":
        return f"ZIP archive · {os.path.basename(src) or src}"
    if stype == "url":
        return f"URL · {src}"
    return f"Local · {src}"


def list_installed_skills() -> list[dict]:
    """Return all user-installed skills sorted with enabled first, then by name."""
    manifest = load_manifest()
    skills_map = manifest.get("skills") or {}
    rows: list[dict] = []
    for sid, rec in skills_map.items():
        sdir = os.path.join(installed_skills_dir(), _sanitize_skill_id(sid))
        if not os.path.isdir(sdir):
            continue
        cat = rec.get("category") if rec.get("category") in VALID_CATEGORIES else "frontend"
        badges: list[str] = []
        if rec.get("has_references"):
            badges.append("references")
        if rec.get("has_scripts"):
            badges.append("scripts")
        if rec.get("has_assets"):
            badges.append("assets")
        if rec.get("has_library"):
            badges.append("library")
        stype = str(rec.get("source_type") or "local")
        updatable = stype in ("github", "url") or (
            stype in ("local", "zip") and os.path.exists(str(rec.get("source") or ""))
        )
        rows.append({
            "id": sid,
            "name": str(rec.get("name") or sid),
            "description": str(rec.get("description") or ""),
            "category": cat,
            "categoryLabel": CATEGORY_LABELS.get(cat, "Frontend"),
            "enabled": bool(rec.get("enabled", True)),
            "builtin": False,
            "updatable": bool(updatable),
            "sourceType": stype,
            "source": str(rec.get("source") or ""),
            "sourceDisplay": _format_source_display(rec),
            "path": sdir,
            "filesCount": int(rec.get("files_count") or 1),
            "badges": badges,
            "badgesText": " · ".join(badges),
            "updatedAt": float(rec.get("updated_at") or 0.0),
        })
    rows.sort(key=lambda r: (0 if r["enabled"] else 1, r["name"].lower()))
    return rows


def list_builtin_skills_summary() -> list[dict]:
    """Return summary cards for Friday's hard-coded `frontend_engine` and
    shipped `skills/dev/frontend/{ui-design,motion}` packs."""
    out: list[dict] = []
    fe_root = _SHIPPED_DEV_SKILLS / "frontend"
    try:
        import frontend_engine
        core_count = len(frontend_engine.PILLARS)
        engine_path = str(Path(frontend_engine.__file__).resolve().parent)
    except Exception:  # noqa: BLE001
        core_count = (
            sum(
                1 for c in fe_root.iterdir()
                if c.is_dir() and c.name not in ("_docs", "ui-design", "motion") and (c / "SKILL.md").is_file()
            )
            if fe_root.is_dir() else 0
        )
        engine_path = str(fe_root)

    ui_dir = fe_root / "ui-design"
    ui_count = (
        sum(1 for c in ui_dir.iterdir() if c.is_dir() and (c / "SKILL.md").is_file())
        if ui_dir.is_dir() else 0
    )
    motion_dir = fe_root / "motion"
    motion_count = 0
    if motion_dir.is_dir():
        for item in motion_dir.rglob("*"):
            if item.is_file() and item.suffix.lower() in (".tsx", ".jsx", ".js"):
                motion_count += 1

    if core_count:
        out.append({
            "id": "__builtin_frontend_core__",
            "name": "Friday Core Frontend & Design Systems",
            "description": (
                f"Hard-coded core engine front-end principles (`frontend_engine`) plus {core_count} "
                "executable design-system foundations & compliance gates (tokens, WCAG contrast, typography, spacing, layout, responsive, motion, a11y)."
            ),
            "category": "frontend",
            "categoryLabel": "Frontend",
            "enabled": True,
            "builtin": True,
            "updatable": False,
            "sourceType": "builtin",
            "source": engine_path,
            "sourceDisplay": "Core Engine · frontend_engine",
            "path": engine_path,
            "filesCount": core_count + 1,
            "badges": ["core engine", f"{core_count} systems"],
            "badgesText": f"core engine · {core_count} systems",
            "updatedAt": 0.0,
        })
    if ui_count:
        out.append({
            "id": "__builtin_ui_design__",
            "name": "Friday UI Design Formats & Section Effects",
            "description": (
                f"{ui_count} curated visual design formats and section effects "
                "(bento, glassmorphism, aurora, swiss, kinetic type, neubrutalism, spatial UI, and more)."
            ),
            "category": "ui-design",
            "categoryLabel": "UI Design",
            "enabled": True,
            "builtin": True,
            "updatable": False,
            "sourceType": "builtin",
            "source": str(ui_dir),
            "sourceDisplay": "Built-in · skills/dev/frontend/ui-design",
            "path": str(ui_dir),
            "filesCount": ui_count,
            "badges": [f"{ui_count} UI skills"],
            "badgesText": f"{ui_count} UI skills",
            "updatedAt": 0.0,
        })
    if motion_count:
        out.append({
            "id": "__builtin_motion_library__",
            "name": "Friday Interactive Motion Component Library",
            "description": (
                f"{motion_count} motion & micro-interaction reference components "
                "randomized per section during Step 4."
            ),
            "category": "frontend",
            "categoryLabel": "Frontend",
            "enabled": True,
            "builtin": True,
            "updatable": False,
            "sourceType": "builtin",
            "source": str(motion_dir),
            "sourceDisplay": "Built-in · skills/dev/frontend/motion",
            "path": str(motion_dir),
            "filesCount": motion_count,
            "badges": [f"{motion_count} components"],
            "badgesText": f"{motion_count} components",
            "updatedAt": 0.0,
        })
    return out


# ---------------------------------------------------------------------------
# Build-Engine Integration (`DevScript`, `ide_build_notes`, `ide_read_file`)
# ---------------------------------------------------------------------------
def enabled_skills_for_structure(structure: str) -> list[dict]:
    """Return enabled user-installed skills matching `structure`
    (`frontend`, `backend`, `database`, `fullstack`)."""
    st = str(structure or "").strip().lower()
    installed = [r for r in list_installed_skills() if r["enabled"]]
    if st == "frontend":
        return [r for r in installed if r["category"] in ("frontend", "ui-design")]
    if st == "ui-design":
        return [r for r in installed if r["category"] == "ui-design"]
    if st in ("backend", "database", "fullstack"):
        return [r for r in installed if r["category"] == st]
    return installed


def resolve_installed_skill_file(rel_path: str) -> str | None:
    """Resolve virtual skill paths so `ide_read_file` can read any file inside
    an installed skill folder (`SKILL.md`, `references/*.md`, `assets/*`,
    `library/*.json`, `scripts/*.mjs`):
      - `skills/installed/<skill-id>/<subpath>`
      - `skills/dev/<structure>/<skill-id>/<subpath>`
    Returns file text if found inside `installed_skills_dir()`, else `None`.
    """
    rel = str(rel_path or "").strip().replace("\\", "/").lstrip("/")
    if rel.startswith("./"):
        rel = rel[2:]
    base_installed = os.path.abspath(installed_skills_dir())

    sub = ""
    if rel.startswith("skills/installed/"):
        sub = rel[len("skills/installed/"):]
    elif rel.startswith("skills/dev/"):
        parts = rel.split("/", 3)
        # e.g. skills/dev/frontend/ui-design/<id>/SKILL.md or skills/dev/frontend/<id>/SKILL.md
        if len(parts) >= 4:
            rest = parts[3]
            if rest.startswith("ui-design/"):
                sub = rest[len("ui-design/"):]
            else:
                sub = rest
    if not sub or ".." in sub.split("/"):
        return None

    candidate = os.path.abspath(os.path.join(base_installed, *sub.split("/")))
    if not (candidate == base_installed or candidate.startswith(base_installed + os.sep)):
        return None
    if not os.path.isfile(candidate):
        return None
    try:
        with open(candidate, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def _list_companion_entries(skill_dir: str) -> str:
    """Compact summary of companion files (`references/`, `assets/`, `scripts/`,
    `library/`) inside an installed skill so Friday knows exact paths to read/use."""
    hints: list[str] = []
    for sub_name in ("references", "assets", "scripts", "library"):
        sub_dir = os.path.join(skill_dir, sub_name)
        if not os.path.isdir(sub_dir):
            continue
        try:
            items = sorted(os.listdir(sub_dir))[:10]
        except OSError:
            items = []
        if items:
            hints.append(f"{sub_name}/ ({', '.join(items)})")
    return "; ".join(hints)


def format_installed_skills_for_dev_prompt(structure: str, max_chars: int = 8000) -> str:
    """Build the prompt block injected into `ide_get_dev_skill(structure)` and
    `DevScript` for all enabled user-installed skills matching `structure`."""
    active = enabled_skills_for_structure(structure)
    if not active:
        return ""

    blocks: list[str] = [
        "[USER-INSTALLED AGENT SKILLS — SAVED IN SETTINGS -> SKILLS (FOLLOW THESE STANDARDS)]"
    ]
    per_skill_budget = max(1600, (max_chars - 300) // max(1, len(active)))

    for rec in active:
        sid = rec["id"]
        sdir = rec["path"]
        md_path = _find_skill_md_case_insensitive(sdir)
        body = ""
        if md_path:
            try:
                body = strip_skill_frontmatter(
                    Path(md_path).read_text(encoding="utf-8", errors="replace")
                )
            except OSError:
                body = ""
        excerpt = body[:per_skill_budget]
        if len(body) > per_skill_budget:
            nl = excerpt.rfind("\n")
            if nl > per_skill_budget // 2:
                excerpt = excerpt[:nl]
            excerpt += (
                f"\n... [clipped; read full file via read_file('skills/installed/{sid}/SKILL.md')]"
            )
        companions = _list_companion_entries(sdir)
        header = [
            f"### Skill: {rec['name']} ({rec['categoryLabel']})",
            f"- Virtual read root: `skills/installed/{sid}/` (e.g. `read_file('skills/installed/{sid}/SKILL.md')`)",
            f"- On-disk `<skill>` folder path: `{sdir}`",
        ]
        if companions:
            header.append(f"- Companion folders inside `<skill>`: {companions}")
        if rec["description"]:
            header.append(f"- Summary: {rec['description']}")
        if excerpt:
            header.append(excerpt)
        blocks.append("\n".join(header))

    joined = "\n\n".join(blocks)
    return joined[:max_chars]
