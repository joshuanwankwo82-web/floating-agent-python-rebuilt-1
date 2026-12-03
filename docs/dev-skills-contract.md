# The Development Skills Contract

Friday's **Development Act Script** (`ide_run_dev_task`) carries out
software builds phase by phase — scaffold → frontend → backend →
database → contracts → integrate → verify for a full-stack build (a
final **deploy** phase is appended only when the ask asks to deploy).
Each phase is guided by **your own hand-written skill** for that
structure. The old bundled frontend skill is not used by this script.

## Where the skills live

In the **open workspace** (visible in Friday's IDE Explorer), under:

```
skills/
  dev/
    fullstack/    <- guides the whole build + integrate + verify phases
    database/     <- guides the database phase (and database-only builds)
    backend/      <- guides the backend phase (and backend-only builds)
    frontend/     <- guides the frontend phase (and frontend-only builds)
      00-frontend-dev-skill.md             <- the build roadmap, injected
      grid-spacing-system/SKILL.md         <- 13 design systems, one
      visual-hierarchy-system/SKILL.md        SKILL.md each: INDEXED,
      ...                                     read on demand
      _docs/                               <- reference-only, never read
```

## File rules

- Plain Markdown, `.md` only. **One file per structure is the
  pattern** (e.g. `frontend/00-frontend-dev-skill.md`); if you do
  split one, numbered filenames run in order: `00-overview.md`,
  `10-structure.md`, …
- **Skill subfolders** (one level deep) work in two layers:
  - a subfolder's **`SKILL.md`** (the AI Agentic Skill Format —
    frontmatter `name` + `description`, then the body) is **indexed,
    not pre-loaded**: the loader lists its trigger description, and
    Friday reads the full `SKILL.md` with `read_file` when a step
    matches it. This is what lets a 34-system, ~2.7MB skill library
    exist without blowing the per-step prompt.
  - any other `.md` file directly in the subfolder is injected in
    full.
- **Group folders** (a subfolder with no `SKILL.md` of its own, e.g.
  `frontend/ui-design/` holding 21 trend skills) are recursed one
  level further: each skill folder's `SKILL.md` inside is indexed the
  same way; everything else in the group (`examples/`, `research/`,
  reference `README`s) stays on disk for on-demand reads.
- **Reference component libraries** (e.g. `frontend/motion/`, 143
  animated React components) carry no SKILL.md at all — the loader
  injects nothing from them. They are linked through an injected
  **catalog** file instead (e.g. `frontend/10-motion-library.md`:
  what the library is, its dependencies, the read-the-.tsx-on-demand
  rule, and the full component list). Keep catalogs compact — every
  character rides every build step.
- **Folders starting with `_`** (e.g. `frontend/_docs/`) and
  **reference code** (`.css`/`.js`/`.html`, `src/`, `demo/`,
  `references/`) are never injected — they stay on disk; Friday reads
  them on demand with `read_file` when a skill names their path.
- The injected skill rides every Act step of the matching phase, up
  to **20,000 characters** — anything beyond the cap is cut. Keep the
  always-injected files within the cap and imperative.
- The file content is injected verbatim, with the file path as a
  header, so you can reference files from each other by name.

## What each structure should cover

Write these as **your** standard — Friday follows them over its own
defaults. A sensible senior-engineer outline per structure:

- `fullstack/` — build order (frontend first, against a mocked API
  client; backend, then database; contracts before integrate; deploy
  only when asked), how the pieces connect (the mocked API client the
  frontend builds against, the shared shapes the contracts phase
  locks, where the frontend calls the backend), the project tree you
  want, when to stop and ask, what "done" means.
- `database/` — naming conventions (tables, columns, keys), migration
  rules (one file per change, never edit an applied migration), seed
  data policy, indexes.
- `backend/` — layering (routes → services → models), input validation,
  error shape, auth, configuration (env vars, no secrets in code),
  test layout.
- `frontend/` — folder structure, component conventions, state and
  data-fetching rules, styling system, accessibility floor.

Plus, for every structure: the **compulsory files** are enforced in
code regardless — `README.md` (what it is + how to run),
`.gitignore`, and a dependency manifest (`package.json`,
`requirements.txt`, `pyproject.toml`, `go.mod`, `pom.xml`,
`build.gradle`, `Cargo.toml`, `composer.json` or `Gemfile`) — and
backend/full-stack builds must actually **run their tests** before
Friday accepts "done". Your skill adds to that floor; it can't go
below it.

## How Friday behaves with and without skills

- **Skills present**: the matching structure's files are injected into
  every Act step of the phase and stated as the standard to follow.
- **No skills yet**: Friday says so ("no skill files yet — expected at
  `skills/dev/<structure>/`"), then uses its built-in senior-engineer
  baseline (frontend first against a mocked API client, one
  responsibility per file, tests alongside code, no dead files).
- Anything **breaking** — destructive commands, schema-breaking SQL
  (`DROP`/`TRUNCATE`), overwriting a file the build didn't create,
  `git push` — pauses and asks you first, always.

## Snapshots (and resuming a build)

Every completed phase is snapshotted to **Friday's memory** (never
into your project): phase, summary, handoff note for the next phase,
files touched. The handoff note is what connects the phases in
sequence — the frontend phase's handoff (screens, mocked API client)
is what the backend phase reads first, and so on. The history (key
`dev_builds_v1`) is what a follow-up "continue the build" resumes
from.
