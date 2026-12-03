"""The Development Act Script: how Friday carries out a real software
build in the open workspace, as a senior software engineer would --
screens first, one file per action, tests before "done".

Four kinds of build (Friday picks one from the user's ask):

    Full-stack build    scaffold -> frontend -> backend -> database
                        -> contracts -> integrate -> verify       Deep
    Database work       schema -> verify                          Guided
    Backend build       scaffold -> api -> verify                 Guided
    Frontend build      scaffold -> ui -> verify                  Guided

The sequence IS the engineering discipline: for a full-stack build the
FRONTEND comes first (the screens the user asked for, built against a
MOCKED API client), then the backend that implements them, then the
database that feeds them, then a contracts phase that locks the shared
shapes, then integration (the mocks swap for the real endpoints), then
verification. A final "deploy" phase (CI/CD, hosting, secrets) is
appended ONLY when the ask asks to deploy -- post-MVP by design. Each phase boundary is a SNAPSHOT
(what was built, which files, which commands -- saved to Friday's
memory so a follow-up "continue the build" resumes) and a HANDOFF
note the next phase's Act step must read. "Breaking" anything -- a
destructive command, overwriting a file this build didn't create,
dropping or truncating data -- asks the user first, exactly like the
IDE script.

Skills are the user's, hand-written, Friday-patterned: the loader
reads skills/dev/<structure>/*.md from the OPEN WORKSPACE -- top-level
files first, then one level of skill subfolders in alphabetical order
-- and injects the matching structure's skill into each phase. A
subfolder's SKILL.md (the user's 13-system UI design-skill library) is
INDEXED, not pre-loaded: the Act step reads the matching SKILL.md with
read_file when its work touches that system. The old bundled frontend skill is NOT used
here. With no skill files yet, a built-in senior-engineer baseline
guides the phase and Friday says so.

Compulsory files -- every build ends with them, no exceptions:
README.md (what it is + how to run it), .gitignore, and a dependency
manifest (package.json, requirements.txt, pyproject.toml, go.mod,
pom.xml, build.gradle, Cargo.toml, composer.json or Gemfile). The
finish gate refuses "done" while they're missing, and a full-stack or
backend build must have RUN its tests (a passing test command in the
step log) before it may claim done.

Runs on the shared engine, one action at a time, checked after each
step; the workspace actions (read/write/edit/run/list/search) are the
IDE script's own, inherited.
"""
from __future__ import annotations

import re
import time

from . import engine
from .engine import Outcome
from . import ide as ide_script
from .ide import BUILD  # noqa: F401 -- re-exported for tests

FULLSTACK, FRONTEND, BACKEND, DATABASE = ("fullstack", "frontend",
                                          "backend", "database")

DEV_KINDS = {
    FULLSTACK: {"label": "Full-stack build", "level": engine.DEEP},
    DATABASE: {"label": "Database work", "level": engine.GUIDED},
    BACKEND: {"label": "Backend build", "level": engine.GUIDED},
    FRONTEND: {"label": "Frontend build", "level": engine.GUIDED},
}

# The sequence. A full-stack build starts at the FRONTEND: the screens
# the user asked for, built against a MOCKED API client; the backend
# implements them, the database feeds them, and the contracts phase
# locks the shared shapes before integration swaps mocks for real
# endpoints. Each phase maps to the structure whose hand-written skill
# guides it. "deploy" is not listed here: understand() appends it only
# when the ask asks for deployment.
PHASES = {
    FULLSTACK: ("scaffold", "frontend", "backend", "database",
                "contracts", "integrate", "verify"),
    DATABASE: ("schema", "verify"),
    BACKEND: ("scaffold", "api", "verify"),
    FRONTEND: ("scaffold", "ui", "verify"),
}

_PHASE_STRUCTURE = {
    FULLSTACK: {"scaffold": FULLSTACK, "frontend": FRONTEND,
                "backend": BACKEND, "database": DATABASE,
                "contracts": FULLSTACK, "integrate": FULLSTACK,
                "verify": FULLSTACK, "deploy": FULLSTACK},
    DATABASE: {"schema": DATABASE, "verify": DATABASE},
    BACKEND: {"scaffold": BACKEND, "api": BACKEND, "verify": BACKEND},
    FRONTEND: {"scaffold": FRONTEND, "ui": FRONTEND, "verify": FRONTEND},
}

# Every build ends with these. The manifest may be any ONE of the
# common ones -- the stack decides which.
COMPULSORY_FILES = ("README.md", ".gitignore")
_MANIFESTS = ("package.json", "requirements.txt", "pyproject.toml",
              "go.mod", "pom.xml", "build.gradle", "Cargo.toml",
              "composer.json", "Gemfile")

_SKILL_ROOT = "skills/dev"
_SKILL_CAP = 28000         # chars of skill text injected per phase --
                           # sized for the user's one-file curriculum,
                           # the 34-system design/trend index and the
                           # 143-component motion catalog (frontend
                           # injects ~24.3k today)


def _clip_skill(skill, cap=_SKILL_CAP):
    """Cut injected skill text at a LINE BOUNDARY under the cap -- never
    mid-word, never silently: the reader is told what was dropped and
    that the files on disk remain complete."""
    if len(skill) <= cap:
        return skill
    cut = skill.rfind("\n", 0, cap)
    if cut <= 0:
        cut = cap
    dropped = len(skill) - cut
    return (skill[:cut]
            + f"\n\n[The injected skill was cut here to fit this prompt: "
              f"{dropped} characters were not shown. The files on disk "
              "are complete -- read the specific file(s) you need with "
              "read_file.]")

_TEST_RE = re.compile(
    r"\b(pytest|python\s+-m\s+pytest|unittest|manage\.py\s+test|"
    r"npm\s+(run\s+)?test|npx\s+(jest|vitest)|jest|vitest|"
    r"go\s+test|cargo\s+test|phpunit|mvn\s+test|gradle\s+test|"
    r"dotnet\s+test|rspec)\b", re.I)
_BUILD_OR_SERVE_RE = re.compile(
    r"\b(?:npm\s+run\s+(?:build|dev|start|serve)\b|yarn\s+(?:build|dev|start)\b|"
    r"vite\s+build\b|next\s+(?:build|dev|start)\b|flask\s+run\b|uvicorn\b|"
    r"gunicorn\b|http\.server\b|node\s+\S+\.(?:js|mjs|cjs)\b|"
    r"python3?\s+(?:-m\s+http\.server\b|-c\s|\S+\.py\b))", re.I)
_MIGRATE_RE = re.compile(
    r"\b(migrate|migrations?|alembic|prisma\s+(migrate|db)|"
    r"sequelize|knex|flyway|liquibase|CREATE\s+TABLE|ALTER\s+TABLE|"
    r"INSERT\s+INTO|sqlite3?\b|psql|mysql)\b", re.I)
# Working debris that must never ship inside the user's project:
# editor/temp leftovers, Friday's untitled buffers, the FS's own
# duplicate naming ("name copy", "name copy 2").
_JUNK_NAME_RE = re.compile(
    r"(^|[\\/])(untitled-[^\\/]*|scratch-[^\\/]*|copy of [^\\/]*|"
    r"[^\\/]*\.tmp|[^\\/]*\.bak|[^\\/]*\.swp|[^\\/]*\.orig|"
    r"[^\\/]* copy( \d+)?(\.[^\\/]*)?)$", re.I)
# "deploy" rides along only when the ask asks for it (post-MVP by
# design) -- never on a bare mention of the app's subject.
_DEPLOY_ASK_RE = re.compile(
    r"\b(deploy\w*|ci/cd|ci\b|docker\w*|hosting|publish\w*|vercel|"
    r"netlify|heroku|fly\.io|railway|put\s+it\s+online)\b", re.I)
# Evidence the deploy phase must produce: a real pipeline/hosting file.
_DEPLOY_EVIDENCE_RE = re.compile(
    r"(dockerfile|docker-compose|\.github/workflows|gitlab-ci|"
    r"vercel\.json|netlify\.toml|fly\.toml|railway\.(json|toml)|"
    r"procfile|nginx\.conf|cloudbuild\.yaml|\.circleci|deploy)", re.I)

_SNAPSHOT_KEY = "dev_builds_v1"
_SNAPSHOT_CAP = 20

_KNOWN_KINDS = set(DEV_KINDS)


def _guess_kind(task):
    t = ide_script._norm(task)
    if any(w in t for w in ("full stack", "full-stack", "fullstack",
                            "web app", "entire app", "whole app",
                            "end to end", "end-to-end", "mvp")):
        return FULLSTACK
    if any(w in t for w in ("database", "schema", "migration", "db ",
                            "tables", "sql")):
        return DATABASE
    if any(w in t for w in ("backend", "api ", "api.", "server",
                            "endpoint", "rest ", "rest.")):
        return BACKEND
    if any(w in t for w in ("frontend", "landing", "page", "ui ", "ui.",
                            "website", "web site", "dashboard")):
        return FRONTEND
    return FULLSTACK


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
UNDERSTAND_SYSTEM = """You are the Understand step of Friday's Development \
Act Script. Read the user's build request and reply with ONLY a JSON object:
{"kind": "fullstack" | "database" | "backend" | "frontend",
 "level": "quick" | "guided" | "deep",
 "level_reason": "a few words",
 "done_when": "the concrete evidence that shows the build is done (the pages exist, the tests pass, the API answers)",
 "stack": "the stack in a few words (e.g. 'plain HTML+CSS+JS', 'Flask+SQLite', 'Node+Express+Postgres') -- or empty if genuinely undecidable",
 "question": "ONE essential question when the build truly can't start without it (which stack, which framework), else empty"}

Kinds:
- fullstack: the WHOLE application -- frontend, backend, database, \
wired together and verified. Base sequence: scaffold -> frontend -> \
backend -> database -> contracts -> integrate -> verify; a "deploy" \
phase is appended ONLY when the ask asks to deploy (CI/CD, hosting).
- database: schema and data layer work (tables, migrations, seeds).
- backend: server, API, business logic -- no screens.
- frontend: screens, pages, styling -- calling existing or stubbed data.

Levels: guided = the normal build; deep = many files or high stakes \
(a full-stack build is deep by default); quick = a tiny focused change."""

PLAN_SYSTEM = """You are the Plan step of Friday's Development Act Script, \
planning like a senior software engineer. Reply with ONLY JSON: \
{"folders": ["assets", "src"], \
"files": ["index.html", "styles.css", "script.js", "README.md", ".gitignore"], \
"images": [{"path": "assets/hero.png", "prompt": "detailed visual prompt", "aspect": "16:9"}], \
"steps": [{"do": "one action in plain words, naming the exact file", \
"expect": "what the workspace shows after it"}]}. At most 12 steps, one \
action each, in order.

Plan like a senior engineer following Friday's strict build order:
- Draft the FULL development folder & file structure (`folders` and \
`files`) for the identified build status (Front-end or Full-stack). \
Friday automatically creates those folders and empty 0-byte files in \
the IDE Explorer in Step 6 BEFORE your `steps` run -- so DO NOT waste \
any step in `steps` creating folders or listing directories to check \
the scaffold; start `steps` directly with writing file contents!
- Schedule ALL file content writes (`write_file`) BEFORE image \
generation (`generate_image`): first populate README.md, .gitignore, \
markup, styles, scripts, backend/database modules, and any dependency \
manifest; ONLY AFTER all file contents are written, generate bespoke \
project images into `assets/` with `generate_image` (`images`), and \
finish with verification commands.
- Frontend FIRST on a full-stack build: build the screens the user \
asked for against a MOCKED API client (one interface module, typed \
stubs); the backend and database then implement it, the contracts \
phase locks the shared shapes, and integration swaps the mocks for \
real endpoints.
- On frontend/full-stack builds follow the selected primary design \
system from the DESIGN-SYSTEM SKILL LIBRARY AND apply the randomized \
section UI styles & motion components across sections so every section \
has distinct craft, visual depth, and motion -- NEVER bland unstyled \
boilerplate.
- One responsibility per file; small files that name their purpose.
- Name exact paths in each step ("write backend/models.py", not "add \
the models").
- A last step that RUNS the tests (or starts/checks the app) -- \
a build that was never run isn't finished (do NOT auto-open a browser \
preview; the user launches live preview with the Run program button).
- Include the compulsory files early: README.md and .gitignore (plus \
the dependency manifest when the stack uses a package manager -- do NOT \
invent a fake package.json or Makefile for a plain static HTML/CSS/JS site)."""

DECIDE_SYSTEM = """You are the Act step of Friday's Development Act Script, \
building in the folder open in Friday's IDE, one action at a time while \
the user watches. Reply with ONLY a JSON object:
{"last_step_ok": true | false | null,
 "phase_step": "what this action does inside the CURRENT phase, a few words",
 "why": "what you're doing, in plain words (shown to the user)",
 "action": "<action>", "args": {...},
 "expect": "what the workspace should show afterwards",
 "ask_first": "why this needs the user's OK first, or empty"}

Actions:
- read_file {"path"}            (relative to the workspace root)
- list_folder {"path"}          ("" or "." for the root)
- search_workspace {"query"}
- create_folder {"path"}        (create a directory in the IDE Explorer)
- write_file {"path", "content"}   (ONE file, full content)
- edit_file {"path", "anchor", "replacement"}  (anchor = lines copied \
EXACTLY from the file's current content; replaced once)
- generate_image {"prompt", "path", "aspect"}  (custom AI image via \
Settings -> Image models saved at `path`, e.g. "assets/hero.png", \
aspect "16:9"|"4:3"|"1:1"|"3:4"|"9:16")
- run_command {"command"}       (in the IDE's integrated terminal, visibly)
- phase_done {"summary", "handoff"}   -- the CURRENT phase is complete: \
summary = what it produced; handoff = what the NEXT phase must know \
(schema shapes, endpoints, screen list). The snapshot is taken and \
the next phase begins.
- done {"summary", "evidence", "files_changed": [...]}
- ask {"question"}   (only when you can't go on without the user)
- stuck {"reason"}

Rules:
- ONE action per reply. ONE file per write_file, with its full content. \
Keep each write_file focused and modular (if a stylesheet or HTML page \
needs >10 KB, write a complete working core with write_file first and \
append extra section styles/modules with edit_file so your JSON reply \
never hits output limits or breaks JSON escaping).
- STRICT ORDER: (1) Step 6 ALREADY created the folder & 0-byte file \
skeleton in Explorer (do NOT waste turns calling list_folder or \
create_folder to verify the skeleton -- write files immediately) -> \
(2) write ALL code & asset file contents FIRST (leave NO 0-byte empty \
skeleton files behind) -> (3) generate project images with \
`generate_image` AFTER the code files are written -> (4) run verification. \
Never open a browser preview automatically; the user clicks Run program.
- KIND-VOCABULARY-RULE
- OS-SHELL-RULE
- PHASE-RULE
- EXPLORER-POLICY
- Follow the structure skill, user preferences, primary design system, \
and randomized per-section UI/motion assignments shown below.
- On frontend/UI work: commit to the selected design system from the \
DESIGN-SYSTEM SKILL LIBRARY, honor the user's exact requested colors, \
pair expressive display + body typography, build rich layered surface \
tokens, atmospheric depth, card elevation and randomized section \
UI/motion elements, and once code files are written generate bespoke \
visual assets into assets/ with generate_image -- NEVER ship a bland \
unstyled white page with generic default blue pills.
- Never re-read a file whose current content (or DOM hook outline) is \
already shown under 'Files already in context' -- move straight to \
writing the next file.
- No leaks: never copy skill text or Friday's internal notes into \
files, replies or the report -- reference project files by path.
- If the last step failed, read the real file and fix it. If there's \
truly no way forward, use stuck."""

REPORT_SYSTEM = """You are the Report step of Friday's Development Act \
Script. Write a short, direct build report: what was built (per phase), \
how it's structured (the tree a senior engineer would draw), how to run \
it, what was tested and the result, what the user should check next. Use \
ONLY the step log, phase snapshots and receipts below -- no invention."""

REVIEW_SYSTEM = """You are the Review step of Friday's Development Act \
Script -- a different model checking another model's build before the \
user sees it. Reply with ONLY JSON: {{"verdict": "ok" | "fix", \
"problems": ["..."], "revised_report": "the corrected report when \
verdict is fix, else empty"}}. Check the report against the step log \
and snapshots: no claim the log doesn't support, no missing compulsory \
file claimed as present, nothing important left out."""


# ---------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------
class DevScript(ide_script.IdeScript):
    panel = "dev"
    tool_name = "ide_run_dev_task"
    kinds = DEV_KINDS

    # -- gates --------------------------------------------------------------
    def blocked(self, run):
        if not run.kind:
            if not ide_script._allowed("ide_read_file"):
                return ide_script._off("ide_read_file", "look at the workspace")
            return ""
        if not ide_script._allowed("ide_write_file"):
            return ide_script._off("ide_write_file", "build in the workspace")
        if not ide_script._allowed("ide_read_file"):
            return ide_script._off("ide_read_file", "read the workspace")
        return ""

    # -- Understand (Step 1: Analyse request + Step 2: Compulsory Clarification) --
    def understand(self, run):
        run.info.setdefault("original_task", run.task)
        pref_block = ""
        unfinished_info = {}
        open_ws_dir = ""
        try:
            import ide_build_notes
            pref_block = ide_build_notes.format_preferences_for_prompt()
            app = getattr(ide_script._tools(), "_ide_app", None)
            open_ws_dir = getattr(app, "root_dir", "") if app is not None else ""
            if open_ws_dir and not bool(getattr(app, "_st", {}).get("noFolder")):
                unfinished_info = ide_build_notes.inspect_unfinished_build(open_ws_dir)
        except Exception:  # noqa: BLE001
            pref_block = ""

        is_resume_request = bool(
            unfinished_info.get("unfinished")
            and unfinished_info.get("has_clarification")
            and not re.search(
                r"\bbuild\s+(?:me\s+)?a\s+(?:new|different|second|another)\b",
                run.task or "",
                re.I,
            )
            and re.search(
                r"\b(missing|empty|incomplete|finish|complete|continue|remaining|"
                r"other\s+(?:build\s+)?files|rest\s+of|css|js|javascript|styles|portfolio|work\s+isn'?t)\b",
                run.task or "",
                re.I,
            )
        )

        understand_user = f"Task: {run.task}"
        if is_resume_request and unfinished_info.get("empty_files"):
            understand_user += (
                "\nUnfinished build in open workspace -- empty 0-byte files still needing code: "
                + ", ".join(unfinished_info["empty_files"][:12])
            )
        if pref_block:
            understand_user += f"\n\n{pref_block}"
        data, res = engine.ask_json(run, "Understand", "understand",
                                    UNDERSTAND_SYSTEM, understand_user)
        if data is None and not res.ok:
            return f"Couldn't start the build: {res.error}"
        data = data or {}
        kind = str(data.get("kind") or "").strip().lower()
        if is_resume_request and unfinished_info.get("kind") in _KNOWN_KINDS:
            kind = unfinished_info["kind"]
        run.kind = kind if kind in _KNOWN_KINDS else _guess_kind(run.task)
        level = str(data.get("level") or "").strip().lower()
        run.level = level if level in engine.LEVELS else DEV_KINDS[run.kind]["level"]
        run.level_reason = str(data.get("level_reason") or "")[:120]
        run.done_when = str(data.get("done_when") or "")[:240]
        run.info["stack"] = (
            unfinished_info.get("stack")
            if is_resume_request and unfinished_info.get("stack")
            else str(data.get("stack") or "")[:120]
        )
        run.info["phases"] = list(PHASES[run.kind])
        if run.kind == FULLSTACK and _DEPLOY_ASK_RE.search(run.task or ""):
            run.info["phases"].append("deploy")   # only when the ask asked
        run.info["phase"] = PHASES[run.kind][0]
        run.info["phase_index"] = 0
        run.info["snapshots"] = []

        if is_resume_request and open_ws_dir:
            try:
                import ide_build_notes
                run.info["clarification_done"] = True
                run.info["clarification_answers"] = dict(
                    unfinished_info.get("saved_answers") or {}
                )
                if unfinished_info.get("visual_vibe"):
                    run.info["visual_vibe"] = unfinished_info["visual_vibe"]
                run.info["workspace_folder"] = open_ws_dir
                run.info["process_txt"] = ide_build_notes.workspace_process_path(
                    open_ws_dir
                )
                empty_list = list(unfinished_info.get("empty_files") or [])
                run.info["skeleton_code_pending"] = [
                    f for f in empty_list if f not in COMPULSORY_FILES
                ]
                run.info["created_by_run"] = list(empty_list)
                if unfinished_info.get("populated_files"):
                    run.info["wrote_code_content"] = True
                self._note_process(
                    run,
                    "CONTINUING UNFINISHED BUILD",
                    f"Follow-up request: {run.task}\n"
                    f"Remaining 0-byte files to populate: {', '.join(empty_list) or '(none)'}",
                )
                self._prepare_skills_and_design(run)
                run.question = ""
                return ""
            except Exception:  # noqa: BLE001
                pass

        # Create Friday's private .txt work journal (only visible to Friday).
        try:
            import ide_build_notes
            txt_path = ide_build_notes.init_process_file(
                run.id,
                run.info.get("original_task") or run.task,
                {
                    "kind": run.kind,
                    "level": run.level,
                    "stack": run.info["stack"] or "(awaiting clarification)",
                    "done_when": run.done_when,
                    "learned_preferences": pref_block or "(none recorded yet)",
                },
            )
            run.info["process_txt"] = txt_path
        except Exception:  # noqa: BLE001
            pass

        should_clarify = (
            (self._has_interactive_chat(run) or bool(run.info.get("force_clarify")))
            and not bool(run.info.get("clarification_done"))
        )
        if should_clarify:
            try:
                import ide_build_notes
                modal = ide_build_notes.build_clarification_modal(
                    run.info.get("original_task") or run.task,
                    prelim_kind=run.kind,
                    prelim_stack=run.info.get("stack") or "",
                )
                run.info["_clarification_modal"] = modal
                run.info["defer_understood_until_clarified"] = True
                q_lines = [
                    f"Q{idx}. [{q['id']}] {q['question']}"
                    for idx, q in enumerate(modal.get("questions") or [], 1)
                ]
                self._note_process(
                    run,
                    "2. COMPULSORY CLARIFICATION QUESTIONS (POP MODAL)",
                    "\n".join(q_lines),
                )
                run.question = (
                    "Before I create the project structure or write any code, "
                    "please complete the Build Clarification modal in the chat box."
                )
                return ""
            except Exception:  # noqa: BLE001
                pass

        self._ensure_workspace_and_promote_notes(run)
        question = str(data.get("question") or "").strip()
        run.question = question if question.lower() not in ("", "none", "null") else ""
        return ""

    def _note_process(self, run, heading, body):
        """Append to Friday's private .txt build file (never shown to Explorer)."""
        path = str(run.info.get("process_txt") or "")
        if not path:
            return
        try:
            import ide_build_notes
            ide_build_notes.append_process_section(path, heading, body)
        except Exception:  # noqa: BLE001
            pass

    def _ensure_workspace_and_promote_notes(self, run):
        ensure_ws = getattr(ide_script._tools(), "ensure_build_workspace", None)
        if callable(ensure_ws) and not run.info.get("workspace_folder"):
            ws_dir = ensure_ws(run.info.get("original_task") or run.task)
            if ws_dir:
                import os as _os
                ws_name = _os.path.basename(ws_dir.rstrip("/\\"))
                run.info["workspace_folder"] = ws_dir
                engine.progress(
                    run,
                    f"Workspace folder ready: {ws_name}",
                    "Understand",
                )
        ws_dir = run.info.get("workspace_folder")
        if ws_dir:
            try:
                import ide_build_notes
                run.info["process_txt"] = ide_build_notes.promote_process_file(
                    run.id, ws_dir
                )
            except Exception:  # noqa: BLE001
                pass

    def build_modal(self, run, question, pending=None, reason=""):
        modal = run.info.pop("_clarification_modal", None)
        if isinstance(modal, dict):
            modal["resume_id"] = run.id
            modal["tool_name"] = self.tool_name
            return modal
        return super().build_modal(run, question, pending=pending, reason=reason)

    # -- Step 3 & Step 4: Save/analyse answers, draft process, load skills & randomize design --
    def on_understand_answer(self, run, question, answer):
        run.info["clarification_done"] = True
        parsed = {}
        try:
            import ide_build_notes
            parsed = ide_build_notes.parse_clarification_answers(answer)
        except Exception:  # noqa: BLE001
            parsed = {"raw": str(answer or "")}
        run.info["clarification_answers"] = parsed

        scope = str(parsed.get("scope") or "").lower()
        if "full-stack" in scope or "fullstack" in scope or "full stack" in scope:
            run.kind = FULLSTACK
        elif "front-end" in scope or "frontend" in scope or "front end" in scope:
            run.kind = FRONTEND
        run.level = run.override or DEV_KINDS[run.kind]["level"]
        run.info["phases"] = list(PHASES[run.kind])
        if run.kind == FULLSTACK and _DEPLOY_ASK_RE.search(
            (run.info.get("original_task") or "") + " " + str(answer or "")
        ):
            run.info["phases"].append("deploy")
        run.info["phase"] = run.info["phases"][0]
        run.info["phase_index"] = 0

        if parsed.get("tech_stack"):
            run.info["stack"] = str(parsed["tech_stack"])[:160]
        if parsed.get("visual_vibe"):
            run.info["visual_vibe"] = str(parsed["visual_vibe"])[:260]
        if parsed.get("sections_actions"):
            run.info["sections_actions"] = str(parsed["sections_actions"])[:320]
        if parsed.get("goal_audience"):
            run.info["goal_audience"] = str(parsed["goal_audience"])[:260]
        if parsed.get("content_assets"):
            run.info["content_assets"] = str(parsed["content_assets"])[:260]

        # Open/create the project workspace folder now (named from original ask)
        # and move Friday's private .txt into <workspace>/.friday/friday_build_process.txt.
        self._ensure_workspace_and_promote_notes(run)

        ans_lines = [f"- {k}: {v}" for k, v in parsed.items()] or [str(answer)]
        draft_process = [
            f"Build status locked: {DEV_KINDS[run.kind]['label']} ({run.kind})",
            f"Preferred stack: {run.info.get('stack') or 'auto'}",
            "Next steps drafted by Friday:",
            "  Step 4 -> Read all skills for this build status + read design system + randomize section UI styles & motions.",
            "  Step 5 -> Draft full folder, file, and image asset structure.",
            "  Step 6 -> Create all folders and empty files in the IDE Explorer first.",
            "  Step 7 -> Write full contents of every project file.",
            "  Step 8 -> Generate custom AI project images via Settings -> Image.",
            "  Step 9 -> Run verification checks (ask via pop modal if any framework install is needed; wait for Run program button before opening live preview).",
        ]
        self._note_process(
            run,
            "3. SAVED & ANALYSED ANSWERS + FRIDAY'S NEXT-STEP PROCESS",
            "User answers:\n" + "\n".join(ans_lines) + "\n\n" + "\n".join(draft_process),
        )
        engine.progress(
            run,
            f"Clarification saved — {DEV_KINDS[run.kind]['label']} ({run.info.get('stack') or 'auto stack'})",
            "Understand",
        )
        self._prepare_skills_and_design(run)
        return ""

    def _prepare_skills_and_design(self, run):
        """Step 4: Read all provided skills for Front-end or Full-stack, read
        the chosen design system SKILL.md, and randomize complementary UI
        elements & motion components across sections."""
        if run.info.get("_skills_prepared"):
            return
        run.info["_skills_prepared"] = True
        structures = (
            (FRONTEND,)
            if run.kind == FRONTEND
            else (FULLSTACK, FRONTEND, BACKEND, DATABASE)
            if run.kind == FULLSTACK
            else (run.kind,)
        )
        loaded_structures = []
        for st in structures:
            try:
                txt = str(ide_script._tools().ide_get_dev_skill(st))
                if txt and not txt.startswith(("No skill", "Error", "Agent Mode")):
                    loaded_structures.append(f"{st} ({len(txt)} chars)")
            except Exception:  # noqa: BLE001
                pass

        if run.kind in (FRONTEND, FULLSTACK):
            try:
                import ide_build_notes
                sel = ide_build_notes.select_skills_and_randomized_design(
                    run.kind,
                    visual_vibe=run.info.get("visual_vibe") or run.task,
                    sections_hint=run.info.get("sections_actions") or "",
                )
                run.info["design_selection"] = sel
                primary_path = str(sel.get("primary_design_system") or "").strip()
                if primary_path:
                    body = self._read(primary_path)
                    if not body.startswith("Error reading"):
                        run.info["design_skill_excerpt"] = (
                            f"[{primary_path} excerpt]\n" + body[:2600]
                        )
                self._note_process(
                    run,
                    "4. SKILLS READ, DESIGN SYSTEM & RANDOMIZED SECTION UI/MOTIONS",
                    f"Skills read: {', '.join(loaded_structures) or '(baseline)'}\n"
                    + (sel.get("summary_block") or ""),
                )
                if primary_path:
                    engine.progress(
                        run,
                        f"Selected design system '{primary_path}' + randomized section UI & motion flair",
                        "Plan",
                    )
            except Exception:  # noqa: BLE001
                pass

    # -- Plan (Step 5: Draft full structure + Step 6: Materialize in Explorer first) --
    def plan(self, run):
        if run.info.get("clarification_done") and not run.info.get("_skills_prepared"):
            self._prepare_skills_and_design(run)
        phases = run.info.get("phases") or PHASES[run.kind]
        extra_context = []
        if run.info.get("clarification_answers"):
            ans = run.info["clarification_answers"]
            extra_context.append(
                "Clarified requirements:\n"
                + "\n".join(f"  - {k}: {v}" for k, v in ans.items())
            )
        if run.info.get("design_selection", {}).get("summary_block"):
            extra_context.append(run.info["design_selection"]["summary_block"])
        if run.kind in (FRONTEND, FULLSTACK):
            try:
                import frontend_engine
                extra_context.append(
                    frontend_engine.render_engine_prompt_directive(
                        build_kind=run.kind,
                        task=run.info.get("original_task") or run.task,
                        visual_vibe=run.info.get("visual_vibe") or "",
                    )
                )
            except Exception:  # noqa: BLE001
                pass
        try:
            import ide_build_notes
            pref_txt = ide_build_notes.format_preferences_for_prompt()
            if pref_txt:
                extra_context.append(pref_txt)
        except Exception:  # noqa: BLE001
            pass

        user = (f"Task: {run.info.get('original_task') or run.task}\n"
                f"Kind: {DEV_KINDS[run.kind]['label']}\n"
                f"Stack: {run.info.get('stack') or '(the model decides)'}\n"
                f"Effort: {engine.LEVEL_LABELS[run.level]}\n"
                f"Phase sequence: {' -> '.join(phases)}\n"
                f"Done when: {run.done_when or 'the build is finished and verified'}\n"
                + ("\n\n".join(extra_context) + "\n\n" if extra_context else "")
                + f"Workspace right now:\n{self._root_listing()}")
        data, _res = engine.ask_json(run, "Plan", "planning", PLAN_SYSTEM, user)
        data = data or {}
        steps = []
        for s in data.get("steps") or []:
            if isinstance(s, dict) and s.get("do"):
                steps.append({"do": str(s["do"])[:160],
                              "expect": str(s.get("expect") or "")[:160]})
            elif isinstance(s, str) and s.strip():
                steps.append({"do": s.strip()[:160], "expect": ""})

        folders = [
            self._norm_rel_path(f)
            for f in (data.get("folders") or [])
            if isinstance(f, str) and self._norm_rel_path(f)
        ]
        files = [
            self._norm_rel_path(f)
            for f in (data.get("files") or [])
            if isinstance(f, str) and self._norm_rel_path(f)
        ]
        images = [
            img for img in (data.get("images") or [])
            if isinstance(img, dict) and img.get("path")
        ]
        run.info["drafted_structure"] = {
            "folders": folders,
            "files": files,
            "images": images,
        }
        self._note_process(
            run,
            "5. DRAFTED FULL DEVELOPMENT STRUCTURE",
            f"Folders: {', '.join(folders) or '(root)'}\n"
            f"Files: {', '.join(files) or '(from steps)'}\n"
            f"Images: {', '.join(str(i.get('path')) for i in images) or '(none)'}\n"
            + "Steps:\n"
            + "\n".join(f"  {idx}. {st['do']}" for idx, st in enumerate(steps, 1)),
        )
        if folders or files:
            self._materialize_structure_in_explorer(run, folders, files)
        return steps

    def _materialize_structure_in_explorer(self, run, folders, files):
        """Step 6: Create all drafted folders and empty files in the IDE
        Explorer FIRST before Step 7 writes file contents."""
        tools = ide_script._tools()
        app = getattr(tools, "_ide_app", None)
        fs = getattr(app, "fs", None) if app is not None else None
        if fs is None or not (hasattr(fs, "resolve") or hasattr(fs, "abs")):
            return
        import os as _os
        created_folders = []
        created_files = []
        code_pending = list(run.info.get("skeleton_code_pending") or [])
        owned = run.info.setdefault("created_by_run", [])
        image_exts = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico")
        for folder in folders:
            if folder.startswith(".friday") or ".." in folder.split("/"):
                continue
            try:
                res = tools.ide_create_folder(folder)
                if not ide_script._is_error(res):
                    created_folders.append(folder)
            except Exception:  # noqa: BLE001
                pass
        for rel in files:
            if rel.startswith(".friday") or ".." in rel.split("/"):
                continue
            if rel.lower().endswith(image_exts):
                # Image binaries are created in Step 8 via generate_image;
                # ensure their parent folder exists in Explorer now.
                parent = _os.path.dirname(rel)
                if parent and parent not in created_folders:
                    try:
                        tools.ide_create_folder(parent)
                        created_folders.append(parent)
                    except Exception:  # noqa: BLE001
                        pass
                continue
            try:
                existing = self._read(rel)
                if existing.startswith("Error reading"):
                    res = tools.ide_create_file(rel, "")
                    if not ide_script._is_error(res):
                        created_files.append(rel)
                        if rel not in owned:
                            owned.append(rel)
                        if rel not in COMPULSORY_FILES and rel not in code_pending:
                            code_pending.append(rel)
                elif not existing.strip():
                    if rel not in owned:
                        owned.append(rel)
                    if rel not in COMPULSORY_FILES and rel not in code_pending:
                        code_pending.append(rel)
            except Exception:  # noqa: BLE001
                pass
        run.info["skeleton_code_pending"] = code_pending
        if created_folders or created_files:
            engine.progress(
                run,
                f"Created project skeleton in Explorer ({len(created_folders)} folder(s), {len(created_files)} file(s))",
                "Plan",
            )
            self._note_process(
                run,
                "6. CREATED FILES & FOLDERS IN IDE EXPLORER FIRST",
                f"Created folders: {', '.join(created_folders) or '(none)'}\n"
                f"Created empty files: {', '.join(created_files) or '(none)'}",
            )

    # -- Decide --------------------------------------------------------------------
    def decide(self, run, state):
        system = DECIDE_SYSTEM.replace(
            "KIND-VOCABULARY-RULE",
            ("This is a %s task. You may use only: %s."
             % (DEV_KINDS[run.kind]["label"], ", ".join(self._vocab(run)))))
        system = system.replace("OS-SHELL-RULE", ide_script._host_os_shell_rule())
        system = system.replace(
            "PHASE-RULE",
            ("PHASE SEQUENCE: %s. You are in phase '%s' (%d of %d). Do the "
             "current phase's work; when it is complete call phase_done "
             "with a summary and a handoff for the next phase. Do NOT "
             "start the next phase's work early."
             % (" -> ".join(run.info.get("phases") or ()),
                run.info.get("phase", "?"),
                (run.info.get("phase_index") or 0) + 1,
                len(run.info.get("phases") or ()))))
        system = system.replace(
            "EXPLORER-POLICY",
            ("WHAT BELONGS IN THE EXPLORER: the user's project only. "
             "Keep the root clean -- sources live under the stack's "
             "convention (src/, static/, templates/, backend/, frontend/, "
             "migrations/, tests/), no scratch, backup or dead files; "
             "Friday's own metadata dirs are hidden from you. The "
             "compulsory files (README.md, .gitignore, the dependency "
             "manifest) live at the root."))
        user = self._decide_prompt(run, state)
        pending_list = run.info.get("skeleton_code_pending") or []
        next_hint = pending_list[0] if pending_list else ""
        for _attempt in range(2):
            data, res = engine.ask_json(run, "Act", "coding", system, user,
                                        max_tokens=ide_script.ACT_MAX_TOKENS)
            if data is None:
                if res.ok:
                    rescued = self._rescue_action_from_raw(
                        run,
                        str(run.info.get("_last_raw_reply") or res.text or ""),
                        hint_file=next_hint,
                    )
                    if rescued is not None:
                        return rescued
                    target_note = f" ('{next_hint}')" if next_hint else ""
                    compact_user = (
                        user
                        + f"\n\nRECOVERY: Your previous reply{target_note} exceeded "
                        "the JSON output limit or contained unescaped characters "
                        "inside `content`. Write ONLY ONE file right now, keep "
                        "`content` clean and concise (under 8,500 chars -- you can "
                        "append additional sections via `edit_file` on the next "
                        "step), and reply with ONLY valid JSON."
                    )
                    data2, res2 = engine.ask_json(
                        run, "Act", "coding", system, compact_user,
                        max_tokens=ide_script.ACT_MAX_TOKENS,
                    )
                    if isinstance(data2, dict):
                        data, res = data2, res2
                    elif res2.ok:
                        rescued2 = self._rescue_action_from_raw(
                            run,
                            str(run.info.get("_last_raw_reply") or res2.text or ""),
                            hint_file=next_hint,
                        )
                        if rescued2 is not None:
                            return rescued2
                if data is None:
                    run.info["_decide_error"] = (res.error if not res.ok else
                                                 "the model's replies weren't usable JSON")
                    return None
            kind = str(data.get("action") or "").strip().lower()
            kind = ide_script._ALIASES.get(kind, kind)
            if kind in self._vocab(run):
                return self._action(kind, data)
            user += (f"\n\n'{kind}' isn't available for a "
                     f"{DEV_KINDS[run.kind]['label']} task. Choose one of: "
                     f"{', '.join(self._vocab(run))}.")
        run.info["_decide_error"] = "the model kept choosing actions that don't exist"
        return None

    def _vocab(self, run):
        """The IDE build vocabulary plus the phase machine's own action."""
        return tuple(ide_script._ACTIONS[BUILD]) + ("phase_done",)

    def _action(self, kind, data):
        action = super()._action(kind, data)
        if kind == "phase_done":
            action.args.setdefault("summary", "")
            action.args.setdefault("handoff", "")
        return action

    def _decide_prompt(self, run, state):
        lines = [f"Task: {run.info.get('original_task') or run.task}",
                 f"Kind: {DEV_KINDS[run.kind]['label']}",
                 f"Stack: {run.info.get('stack') or '(your call, from the ask)'}",
                 f"Done when: {run.done_when or 'the build is finished and verified'}"]
        if run.info.get("clarification_answers"):
            lines.append("User clarification answers (follow strictly):")
            for k, v in run.info["clarification_answers"].items():
                lines.append(f"  - {k}: {v}")
        try:
            import ide_build_notes
            pref_txt = ide_build_notes.format_preferences_for_prompt()
            if pref_txt:
                lines.append(pref_txt)
        except Exception:  # noqa: BLE001
            pass
        if run.info.get("design_selection", {}).get("summary_block"):
            lines.append(run.info["design_selection"]["summary_block"])
        if run.kind in (FRONTEND, FULLSTACK) and run.info.get("phase") in (
            "scaffold", "ui", "frontend", "integrate", "verify", "complete"
        ):
            try:
                import frontend_engine
                lines.append(
                    frontend_engine.render_engine_prompt_directive(
                        build_kind=run.kind,
                        task=run.info.get("original_task") or run.task,
                        visual_vibe=run.info.get("visual_vibe") or "",
                    )
                )
            except Exception:  # noqa: BLE001
                pass
        if run.info.get("design_skill_excerpt") and run.info.get("phase") in (
            "scaffold", "ui", "frontend", "integrate"
        ):
            lines.append(run.info["design_skill_excerpt"])
        fe_comp = run.info.get("frontend_compliance") or {}
        if fe_comp:
            flat_diag = [msg for msgs in fe_comp.values() for msg in msgs]
            if flat_diag:
                lines.append(
                    "Active Frontend Engine Compliance Diagnostics "
                    "(fix any FE-* errors before closing UI/frontend phase):\n  - "
                    + "\n  - ".join(flat_diag[:8])
                )
        ds = run.info.get("drafted_structure") or {}
        if ds.get("files") or ds.get("images"):
            pending_code = run.info.get("skeleton_code_pending") or []
            lines.append(
                "Drafted development structure:\n"
                f"  Files: {', '.join(ds.get('files') or [])}\n"
                f"  Empty skeleton files still needing content (write these BEFORE generate_image): "
                f"{', '.join(pending_code) or '(all populated — ready for Step 8 images / verification)'}\n"
                f"  Planned Step 8 images: "
                f"{', '.join(str(i.get('path')) for i in (ds.get('images') or [])) or '(as needed)'}"
            )
        if run.plan:
            lines.append("Plan:")
            lines += [f"  {i}. {s['do']}"
                      + (f" -> expect: {s['expect']}" if s.get("expect") else "")
                      for i, s in enumerate(run.plan, 1)]
        skill = self._skill_text(run)
        if skill:
            lines.append(f"Structure skill ({self._phase_structure(run)}) "
                         f"-- hand-written by the user; follow it:\n"
                         + _clip_skill(skill).replace("\n", "\n  "))
        else:
            lines.append(
                "Structure skill: none written yet "
                f"(expected at {_SKILL_ROOT}/{self._phase_structure(run)}/ "
                "in the workspace) -- use the senior-engineer baseline: "
                "one responsibility per file, small modules, tests "
                "alongside the code, no dead files; this layer's "
                "discipline: frontend = screens against a mocked API "
                "client, backend = routes -> services -> models with "
                "validated inputs, database = schema and migrations "
                "before the code that uses them.")
        snaps = run.info.get("snapshots") or []
        if snaps:
            lines.append("Phase snapshots so far:")
            for s in snaps[-4:]:
                lines.append(f"  [{s['phase']}] {s['summary']}"
                             + (f" | handoff: {s['handoff']}"
                                if s.get("handoff") else ""))
        if state.get("root"):
            lines.append("Workspace root:\n  "
                         + state["root"].replace("\n", "\n  ")[:1200])
        cached = self._format_file_cache(run)
        if cached:
            lines.append(cached)
        if run.notes:
            lines.append("Notes (follow these):")
            lines += [f"  - {n}" for n in run.notes[-6:]]
        if run.log:
            lines.append("Steps so far:")
            for e in run.log[-10:]:
                mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
                lines.append(f"  {e['n']}. {e['action']} -> {e['result'][:220]} [{mark}]")
            last = run.log[-1]
            if last.get("expect"):
                lines.append(f"Previous step expected: {last['expect']} "
                             "-- judge from the last result whether it happened.")
        if run.failures:
            lines.append(f"The last step failed: recovery try {run.failures} "
                         f"of {engine.MAX_RETRIES}. Read the real state and "
                         "try a different approach.")
        lines.append(f"Steps left before Friday must ask to continue: "
                     f"{max(0, run.step_budget - run.steps_used)}")
        return "\n".join(lines)

    # -- the skill loader + phase machine ------------------------------------------
    def _phase_structure(self, run):
        phase = str(run.info.get("phase") or "")
        return _PHASE_STRUCTURE.get(run.kind, {}).get(phase, run.kind)

    def _skill_text(self, run):
        """The hand-written skill for the CURRENT phase's structure:
        top-level skills/dev/<structure>/*.md first, then one level of
        skill subfolders (a SKILL.md is indexed for on-demand reading,
        not pre-loaded), concatenated."""
        try:
            text = str(ide_script._tools().ide_get_dev_skill(
                self._phase_structure(run)))
        except Exception:  # noqa: BLE001
            return ""
        if not text or text.startswith("No skill files") or \
                text.startswith("Error") or text.startswith("Agent Mode"):
            return ""
        return text

    def _leaked_files(self):
        """Working debris sitting inside the user's project (any folder,
        the user's own skills/ library excluded) -- a build ships clean."""
        try:
            text = str(ide_script._tools().ide_workspace_tree())
        except Exception:  # noqa: BLE001
            return []
        if text.startswith("Error") or text.startswith("(empty"):
            return []
        junk = []
        for line in text.splitlines():
            p = line.strip()
            if not p or p.startswith(("skills/", ".friday")):
                continue
            if _JUNK_NAME_RE.search(p):
                junk.append(p)
        return junk[:6]

    def _root_listing(self):
        try:
            text = str(ide_script._tools().ide_list_folder("."))
            return text if text and not text.startswith("Error") else "(empty)"
        except Exception:  # noqa: BLE001
            return "(unknown)"

    def _empty_skeleton_files(self, run):
        """Return any Step-6 skeleton files (or resumed 0-byte project files)
        that are still 0 bytes / whitespace-only on disk."""
        pending = list(run.info.get("skeleton_code_pending") or [])
        still_empty = []
        for rel in pending:
            body = self._read(rel)
            if body.startswith("Error reading") or not body.strip():
                still_empty.append(rel)
        run.info["skeleton_code_pending"] = still_empty
        return still_empty

    def _audit_frontend_build(self, run):
        """Run Friday's hard-coded `frontend_engine` compliance auditor across
        all frontend files created or modified in this build."""
        import frontend_engine

        candidates: set[str] = set()
        for p in (run.info.get("frontend_files") or {}):
            candidates.add(self._norm_rel_path(p))
        for p in (run.info.get("files_changed") or []):
            candidates.add(self._norm_rel_path(p))
        for snap in (run.info.get("snapshots") or []):
            for p in (snap.get("files") or []):
                candidates.add(self._norm_rel_path(p))
        for p in ((run.info.get("drafted_structure") or {}).get("files") or []):
            candidates.add(self._norm_rel_path(p))
        try:
            tree_txt = str(ide_script._tools().ide_workspace_tree())
            if tree_txt and not tree_txt.startswith(("Error", "(empty")):
                for line in tree_txt.splitlines():
                    norm_t = self._norm_rel_path(line.strip())
                    if norm_t:
                        candidates.add(norm_t)
        except Exception:  # noqa: BLE001
            pass

        file_map: dict[str, str] = {}
        tracked = run.info.get("frontend_files") or {}
        for rel in sorted(candidates):
            if not rel or not frontend_engine.is_frontend_auditable_path(rel):
                continue
            body = self._read(rel)
            if body.startswith("Error reading"):
                body = tracked.get(rel, "")
            if body and body.strip():
                file_map[rel] = body

        rep = frontend_engine.audit_workspace_files(file_map)
        run.info["last_frontend_compliance_summary"] = rep.summary_line()
        fe_comp: dict[str, list[str]] = {}
        for issue in rep.issues:
            fe_comp.setdefault(issue.path, []).append(issue.format_short())
        run.info["frontend_compliance"] = fe_comp
        try:
            import friday_bus
            friday_bus.publish(
                "frontend.compliance_gate",
                run_id=run.id,
                phase=str(run.info.get("phase") or ""),
                passed=rep.passed,
                files_audited=len(rep.files_audited),
                errors=len(rep.errors),
                warnings=len(rep.warnings),
            )
        except Exception:  # noqa: BLE001
            pass
        return rep

    def _do_phase_done(self, run, a):
        phases = run.info.get("phases") or []
        idx = int(run.info.get("phase_index") or 0)
        phase = str(run.info.get("phase") or "")
        summary = str(a.get("summary") or "").strip()
        handoff = str(a.get("handoff") or "").strip()
        if not summary:
            return Outcome(False, "phase_done needs a summary of what the "
                                  "phase produced")
        if phase in ("ui", "frontend"):
            still_empty = self._empty_skeleton_files(run)
            if still_empty:
                return Outcome(
                    False,
                    f"Cannot close '{phase}' phase while skeleton file(s) are "
                    f"still 0 bytes: {', '.join(still_empty[:8])}. Write their "
                    "full contents with write_file first.",
                )
            try:
                fe_rep = self._audit_frontend_build(run)
                self._note_process(
                    run,
                    "7b. FRONTEND ENGINE COMPLIANCE GATE",
                    fe_rep.summary_line()
                    + (
                        "\n" + "\n".join(f"  - {i.format_short()}" for i in fe_rep.issues[:10])
                        if fe_rep.issues else ""
                    ),
                )
                if not fe_rep.passed:
                    return Outcome(False, fe_rep.format_gate_failure())
            except Exception:  # noqa: BLE001
                pass
        snap = {"phase": phase, "summary": summary[:240],
                "handoff": handoff[:240],
                "files": list(run.info.get("files_changed") or [])[-12:],
                "commands": len(run.info.get("commands") or [])}
        run.info.setdefault("snapshots", []).append(snap)
        run.info["files_changed"] = []          # per-phase receipts
        run.notes.append(f"PHASE HANDOFF -- {phase} done: {summary}. "
                         f"Next phase {phases[idx + 1] if idx + 1 < len(phases) else '(last)'} "
                         f"must know: {handoff or summary}")
        self._save_snapshot(run, snap)
        if idx + 1 < len(phases):
            run.info["phase_index"] = idx + 1
            run.info["phase"] = phases[idx + 1]
            run.info["phase_started_at"] = run.steps_used
            return Outcome(True, f"Phase '{phase}' snapshotted ({summary[:80]}). "
                                 f"Now in phase '{phases[idx + 1]}' "
                                 f"({idx + 2} of {len(phases)}).")
        run.info["phase_index"] = len(phases)
        run.info["phase"] = "complete"
        return Outcome(True, f"Final phase '{phase}' snapshotted. All "
                             f"{len(phases)} phases are complete -- declare "
                             "done with your evidence when the gates pass.")

    def _save_snapshot(self, run, snap):
        """Milestone snapshots persist to Friday's memory (NOT the user's
        workspace) so 'continue the build' can resume from the history."""
        try:
            import memory
            history = memory.kv_get(_SNAPSHOT_KEY, []) or []
            history = [h for h in history if isinstance(h, dict)]
            history.append({"id": run.id, "task": run.task[:160],
                            "kind": run.kind,
                            "phase": snap["phase"],
                            "summary": snap["summary"],
                            "handoff": snap["handoff"],
                            "files": snap["files"],
                            "ts": time.time()})
            memory.kv_set(_SNAPSHOT_KEY, history[-_SNAPSHOT_CAP:])
        except Exception:  # noqa: BLE001
            pass

    def _do_write_file(self, run, a):
        path = str(a.get("path") or "")
        content = str(a.get("content") or "")
        norm = self._norm_rel_path(path)
        out = super()._do_write_file(run, a)
        if out.ok and norm:
            pending = run.info.get("skeleton_code_pending")
            if isinstance(pending, list) and norm in pending and content.strip():
                pending.remove(norm)
            if content.strip():
                run.info["wrote_code_content"] = True
            self._note_process(
                run,
                "7. WROTE FILE CONTENTS",
                f"Wrote {norm} ({len(content)} chars).",
            )
        return out

    def _do_edit_file(self, run, a):
        out = super()._do_edit_file(run, a)
        if out.ok:
            norm = self._norm_rel_path(a.get("path") or "")
            pending = run.info.get("skeleton_code_pending")
            if isinstance(pending, list) and norm in pending:
                pending.remove(norm)
            run.info["wrote_code_content"] = True
            self._note_process(
                run,
                "7. EDITED FILE CONTENTS",
                f"Edited {norm}.",
            )
        return out

    def _do_generate_image(self, run, a):
        pending = self._empty_skeleton_files(run)
        if pending:
            return Outcome(
                False,
                "Step 7 comes before Step 8: populate the empty skeleton files "
                f"({', '.join(pending[:5])}) with write_file BEFORE calling "
                "generate_image.",
            )
        if run.info.get("clarification_done") and not run.info.get("wrote_code_content"):
            return Outcome(
                False,
                "Step 7 comes before Step 8: write the project's code/markup "
                "files first, then generate project images with generate_image.",
            )
        out = super()._do_generate_image(run, a)
        if out.ok:
            img_path = self._norm_rel_path(a.get("path") or "assets/generated.png")
            run.info.setdefault("images_generated", []).append(img_path)
            self._note_process(
                run,
                "8. GENERATED PROJECT IMAGE",
                f"Generated {img_path} ({a.get('aspect') or '16:9'}): "
                f"{str(a.get('prompt') or '')[:140]}",
            )
        return out

    # -- Ask first --------------------------------------------------------------------
    def ask_first_reason(self, run, action, state):
        """Inherited gates (overwrite non-empty file, destructive command,
        push) plus the development-specific one: schema-breaking SQL."""
        if action.kind == "run_command":
            command = str(action.args.get("command") or "")
            if re.search(r"\b(drop\s+(table|database)|truncate\s+table|"
                         r"alter\s+table\s+\S+\s+drop|delete\s+from\s+\w+\s*;?\s*$)",
                         command, re.I):
                return f"run schema-breaking SQL ({command[:70]!r})"
        return super().ask_first_reason(run, action, state)

    # -- Check ---------------------------------------------------------------------------
    def accept_done(self, run, action, state):
        still_empty = self._empty_skeleton_files(run)
        if still_empty:
            return False, (
                "skeleton project file(s) are still 0 bytes on disk: "
                + ", ".join(still_empty[:8])
                + " -- write their full contents with write_file before declaring done"
            )
        # the phase sequence must actually be walked
        phases = run.info.get("phases") or []
        done_phases = [s["phase"] for s in (run.info.get("snapshots") or [])]
        missing_phases = [p for p in phases if p not in done_phases]
        if missing_phases:
            return False, (f"phase(s) {', '.join(missing_phases)} were never "
                           "completed -- finish them (phase_done) first")
        changed = run.info.get("files_changed") or []
        total_files = changed + [f for s in (run.info.get("snapshots") or [])
                                for f in (s.get("files") or [])]
        if not total_files and not (run.info.get("commands") or []):
            return False, ("nothing was built yet -- write the files, then "
                           "declare done")
        # compulsory files, verified against the real workspace
        missing = []
        for path in COMPULSORY_FILES:
            text = self._read(path)
            if text.startswith("Error reading") or not text.strip():
                missing.append(path)
        has_manifest = any(not self._read(m).startswith("Error reading")
                           for m in _MANIFESTS)
        has_static_html = (
            run.kind == FRONTEND
            and any(not self._read(h).startswith("Error reading")
                    for h in ("index.html", "public/index.html",
                              "dist/index.html", "src/index.html"))
        )
        if not has_manifest and not has_static_html:
            missing.append("a dependency manifest (" + ", ".join(_MANIFESTS[:4])
                           + ", ...)")
        if missing:
            return False, ("the build is missing compulsory file(s): "
                           + ", ".join(missing) + " -- every build ends with "
                           "README.md, .gitignore and a dependency manifest")
        junk = self._leaked_files()
        if junk:
            return False, ("leftover/scratch files are sitting inside the "
                           "project: " + ", ".join(junk)
                           + " -- a build ships clean with no working "
                           "debris: remove them (ask before deleting "
                           "anything) or move them out of the project")
        if "deploy" in phases:
            deploy_files = [f for s in (run.info.get("snapshots") or [])
                            if s.get("phase") == "deploy"
                            for f in (s.get("files") or [])]
            if not _DEPLOY_EVIDENCE_RE.search(" ".join(deploy_files)):
                return False, ("the deploy phase shipped nothing deployable "
                               "-- commit a CI/CD pipeline or hosting config "
                               "(.github/workflows/*.yml, Dockerfile, "
                               "vercel.json, netlify.toml, Procfile, ...)")
        commands = [c for c in (run.info.get("commands") or [])
                    if not ide_script._is_error(c["output"])]
        all_ok_commands = [c["command"] for c in commands] + [
            e["action"] for e in run.log
            if e["kind"] == "run_command" and e.get("ok")]
        cmds_text = " | ".join(all_ok_commands)
        if run.kind in (FULLSTACK, BACKEND):
            if not _TEST_RE.search(cmds_text):
                return False, ("no test command has run yet -- a backend or "
                               "full-stack build ends with tests actually "
                               "executed (pytest, npm test, ...)")
        elif run.kind == FRONTEND:
            if not (_TEST_RE.search(cmds_text) or _BUILD_OR_SERVE_RE.search(cmds_text)):
                return False, ("no test or build/serve command has run yet -- "
                               "a frontend build ends with the page actually "
                               "built or served")
        elif run.kind == DATABASE:
            if not _MIGRATE_RE.search(cmds_text):
                return False, ("no migration/SQL command has run yet -- "
                               "database work ends with the schema actually "
                               "applied or verified")
        if run.kind in (FRONTEND, FULLSTACK):
            try:
                fe_rep = self._audit_frontend_build(run)
                if not fe_rep.passed:
                    return False, fe_rep.format_gate_failure()
            except Exception:  # noqa: BLE001
                pass
        evidence = str(action.args.get("evidence") or "").strip()
        if not evidence:
            return False, ("give evidence: what was built per phase, the "
                           "test/run command and its outcome")
        return True, ""

    # -- Report ------------------------------------------------------------------------
    def report(self, run, state):
        log_lines = []
        for e in run.log:
            mark = "ok" if e.get("ok") else f"FAILED ({e.get('note') or 'error'})"
            log_lines.append(f"{e['n']}. {e['action']} -> {str(e['result'])[:300]} [{mark}]")
        snaps = run.info.get("snapshots") or []
        snap_lines = [f"  [{s['phase']}] {s['summary']}" for s in snaps]
        stack = run.info.get("stack") or "(the model's call)"
        user = (f"Task: {run.task}\nKind: {DEV_KINDS[run.kind]['label']}\n"
                f"Stack: {stack}\n"
                f"Phase snapshots:\n" + ("\n".join(snap_lines) or "  (none)")
                + "\n\nStep log:\n" + "\n".join(log_lines))
        res = engine.ask_model(run, "Report", "writing", REPORT_SYSTEM, user)
        if not res.ok:
            body = ("Here's what happened, from the step log:\n"
                    + "\n".join(log_lines[-8:]))
        else:
            run.info["_report_provider"] = res.provider
            body = res.text.strip()
        footer = []
        if run.info.get("workspace_folder"):
            import os as _os
            ws_p = run.info["workspace_folder"]
            ws_name = _os.path.basename(ws_p.rstrip("/\\"))
            footer.append(f"Workspace: {ws_name} ({ws_p})")
        if snaps:
            footer.append("Phases completed: "
                          + " -> ".join(s["phase"] for s in snaps))
        if run.status == "done":
            footer.append(
                "Live preview: Ready — click the ▶ Run program button next to "
                "'Review changes' in the IDE chat box when you want to launch it."
            )
            self._note_process(
                run,
                "9. VERIFICATION & COMPLETION",
                f"Status: {run.status}\n"
                f"Phases: {' -> '.join(s['phase'] for s in snaps)}\n"
                f"Images generated: {', '.join(run.info.get('images_generated') or []) or '(none)'}",
            )
            try:
                import ide_build_notes
                sel = run.info.get("design_selection") or {}
                primary_sys = str(sel.get("primary_design_system") or "")
                ws_dir = run.info.get("workspace_folder") or getattr(
                    getattr(ide_script._tools(), "_ide_app", None), "root_dir", ""
                )
                ide_build_notes.set_last_task_context({
                    "workspace_dir": ws_dir or "",
                    "task": (run.info.get("original_task") or run.task)[:200],
                    "summary": body[:240],
                    "kind": run.kind,
                    "primary_design_system": primary_sys,
                    "section_ui_skills": list(sel.get("section_ui_skills") or []),
                    "motion_components": list(sel.get("motion_components") or []),
                    "stack": run.info.get("stack") or "",
                    "visual_vibe": run.info.get("visual_vibe") or "",
                })
            except Exception:  # noqa: BLE001
                pass
        for c in (run.info.get("commands") or [])[-3:]:
            footer.append(f"Ran: {c['command']} -> "
                          + ide_script._norm(c["output"])[:160])
        if run.status != "done":
            footer.append("Step log (raw):")
            footer += [f"  {line}" for line in log_lines[-6:]] \
                if log_lines else ["  (no actions ran -- nothing was changed)"]
        return body + ("\n" + "\n".join(footer) if footer else "")


SCRIPT = DevScript()


def run(task="", effort="auto", resume_id="", answer=""):
    """Entry point used by agent_tools.ide_run_dev_task."""
    return engine.run_task(SCRIPT, task=task, effort=effort,
                           resume_id=resume_id, answer=answer)
