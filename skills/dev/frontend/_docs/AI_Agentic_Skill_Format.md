# AI Agentic Skill Format — Master Template & Authoring Guide

> **Purpose:** A complete, copy-ready format for authoring **AI agentic skills** (`SKILL.md` files) that an AI agent can discover, trigger, and execute reliably.
> **Based on:** Your provided `skill format.md` (frontmatter + Overview → Verification structure), generalized for any domain — coding, research, data, ops, UI, automation, and more.
> **How to use:** Copy the **Blank Template (§5)** into a new `SKILL.md`, fill every section, and run the **Authoring Checklist (§18)** before publishing.

---

## Table of Contents

1. [What Is an Agentic Skill?](#1-what-is-an-agentic-skill)
2. [Anatomy of a Skill](#2-anatomy-of-a-skill)
3. [Frontmatter Specification](#3-frontmatter-specification)
4. [Naming & Description Rules (Triggering)](#4-naming--description-rules-triggering)
5. [Blank Template — Copy & Fill](#5-blank-template--copy--fill)
6. [Section-by-Section Authoring Guide](#6-section-by-section-authoring-guide)
7. [URL References — Dedicated Specification](#7-url-references--dedicated-specification)
8. [Code References — Dedicated Specification](#8-code-references--dedicated-specification)
9. [Execution Protocol (How the Agent Runs the Skill)](#9-execution-protocol-how-the-agent-runs-the-skill)
10. [Inputs, Outputs, Tools & Permissions](#10-inputs-outputs-tools--permissions)
11. [Guardrails, Constraints & Safety](#11-guardrails-constraints--safety)
12. [Error Handling, Edge Cases & Fallbacks](#12-error-handling-edge-cases--fallbacks)
13. [Examples: Good vs. Bad](#13-examples-good-vs-bad)
14. [Common Rationalizations](#14-common-rationalizations)
15. [Red Flags](#15-red-flags)
16. [Verification Checklist](#16-verification-checklist)
17. [Maintenance, Versioning & Lifecycle](#17-maintenance-versioning--lifecycle)
18. [AI Authoring Checklist (Use This Prompt)](#18-ai-authoring-checklist-use-this-prompt)
19. [Worked Example — Complete Filled Skill](#19-worked-example--complete-filled-skill)

---

## 1. What Is an Agentic Skill?

An **agentic skill** is a self-contained instruction package that teaches an AI agent *how* to perform a specific task to a consistent, high standard — every time, without re-explaining the process.

| Concept | Meaning |
|---|---|
| **Skill** | A folder containing `SKILL.md` (+ optional scripts, references, assets) that defines one capability. |
| **Triggering** | The agent reads the skill's `name` + `description` and decides whether the current task matches. |
| **Execution** | Once triggered, the agent follows the skill body step-by-step: workflow, rules, references, and verification. |
| **Progressive disclosure** | Keep `SKILL.md` lean; move heavy detail into linked reference files (`references/*.md`) loaded only when needed. |
| **Determinism** | Where possible, encode decisions as rules, checklists, and code — not vague advice. |

**A good skill answers, in order:**

1. *What is this?* → Overview
2. *When should I use it — and when NOT?* → When to Use
3. *What do I need before starting?* → Inputs / Prerequisites
4. *What exact steps do I follow?* → Execution Protocol
5. *What are the hard rules?* → Guardrails
6. *What does good output look like?* → Examples
7. *How do I know I succeeded?* → Verification

---

## 2. Anatomy of a Skill

```
my-skill/
├── SKILL.md                  # Required. Frontmatter + instructions (this format).
├── references/               # Optional. Deep-dive docs loaded on demand.
│   ├── urls.md               #   URL reference library (see §7).
│   ├── code-refs.md          #   Code reference index (see §8).
│   └── patterns.md           #   Extended patterns / anti-patterns.
├── scripts/                  # Optional. Deterministic helpers (Python, Bash, Node…).
│   └── helper.py
└── assets/                   # Optional. Templates, images, schemas.
    └── template.md
```

**File-size guidance:**

| Part | Target size | Why |
|---|---|---|
| `SKILL.md` frontmatter | < 500 chars | Must load fast for trigger matching. |
| `SKILL.md` body | 500–5,000 words | Enough to execute without external reads. |
| `references/*.md` | Unlimited | Loaded only when the task needs them. |
| `scripts/*` | As needed | Deterministic logic the agent should *run*, not re-derive. |

---

## 3. Frontmatter Specification

Every `SKILL.md` **must** start with YAML frontmatter between `---` fences.

```yaml
---
name: skill-name-in-kebab-case
description: One-to-three sentences: what it does + when to use it + key trigger phrases.
license: MIT
compatibility: Requires Python 3.11+, Node 20+, or [specific tool/API]
metadata:
  version: "1.0.0"
  author: "Your Name / Team"
  tags: [domain, task, stack]
  updated: "2026-12-01"
---
```

### Field reference

| Field | Required? | Type | Rules |
|---|---|---|---|
| `name` | ✅ Yes | string | Kebab-case, 1–64 chars, no spaces/underscores. Must match the parent folder name. |
| `description` | ✅ Yes | string | 1–3 sentences. State **what** + **when** + **trigger keywords**. This is the #1 factor in correct triggering. |
| `license` | Optional | string | SPDX identifier (e.g. `MIT`, `Apache-2.0`). |
| `compatibility` | Optional | string | Runtime/tool requirements the agent must check before starting. |
| `metadata.version` | Recommended | semver string | `MAJOR.MINOR.PATCH`. Bump on any behavioral change. |
| `metadata.author` | Recommended | string | Person/team accountable for maintenance. |
| `metadata.tags` | Recommended | list | 3–8 discovery tags. |
| `metadata.updated` | Recommended | date `YYYY-MM-DD` | Last substantive revision. |

### Frontmatter anti-patterns

```yaml
# ❌ BAD: vague, no triggers, underscores, too long
name: my_awesome_skill_for_doing_stuff
description: Helps with things.

# ✅ GOOD: specific, trigger-rich, kebab-case
name: react-component-builder
description: Builds accessible React components with Tailwind. Use when creating UI components, forms, dialogs, or pages in a React + Tailwind project.
```

---

## 4. Naming & Description Rules (Triggering)

The agent decides to load your skill **only** from `name` + `description`. Treat them as a search index entry.

### Name rules

- Kebab-case only: `pdf-form-filler`, `api-integration-helper`.
- Verb-led or domain-led, but consistent: pick one style per library (`*-builder`, `*-reviewer`, `*-generator`).
- Unique across the library. No `utils`, `helpers`, `misc`.
- ≤ 64 characters. Prefer ≤ 40.

### Description rules (critical)

Write the description as if you are writing a **search query the agent will match against**:

```text
[What it does] + [When to use it] + [Trigger phrases / synonyms] + [What it is NOT]
```

**Template:**

```markdown
description: <Does X>. Use when <user intent 1>, <intent 2>, or <intent 3>. Triggers on: "<phrase>", "<phrase>". Do not use for <nearby task that belongs to another skill>.
```

**Examples:**

| Skill | ✅ Good description |
|---|---|
| `web-research` | `Researches a topic on the web and returns cited findings. Use when the user asks to find, compare, or verify current information. Triggers on: "search for", "look up", "what is the latest". Do not use for local codebase questions.` |
| `sql-query-writer` | `Writes and optimizes SQL queries for Postgres/MySQL. Use when creating, debugging, or explaining database queries. Triggers on: "write a query", "SQL", "join", "index". Do not use for ORM code in application layers.` |

> **Rule:** If a human reading only the description cannot tell whether to use the skill, rewrite it.

---

## 5. Blank Template — Copy & Fill

Copy everything below into `SKILL.md` and fill each section. Delete sections that genuinely do not apply — but keep the order.

```markdown
---
name: your-skill-name
description: What it does. Use when [intents]. Triggers on: "[phrases]". Do not use for [exclusions].
license: MIT
compatibility: [runtime / tools required]
metadata:
  version: "1.0.0"
  author: "Your Name"
  tags: [tag1, tag2, tag3]
  updated: "2026-12-01"
---

# [Skill Title]

## Overview

[2–5 sentences: what this skill does, what it produces, and what success looks like.
State the outcome, not just the activity.]

## When to Use

Use this skill when:

- [Concrete trigger 1 — phrased as a user request]
- [Concrete trigger 2]
- [Concrete trigger 3]

Do NOT use this skill when:

- [Nearby task that belongs elsewhere — and where it belongs]
- [Task that needs human judgment / approval first]

## Verify With What the Project Has

[Before writing new code/config: inspect the existing project and reuse its
conventions, libraries, and patterns. List what to check.]

- [ ] [Check 1: e.g. read package.json / requirements.txt for existing deps]
- [ ] [Check 2: e.g. follow existing folder structure]
- [ ] [Check 3: e.g. reuse existing utilities before adding new ones]

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| [Input name] | Yes/No | [type / schema] | [example] |

**Prerequisites:**

- [ ] [Tool / access / file that must exist]
- [ ] [Version requirement]

## Outputs

| Output | Format | Location |
|---|---|---|
| [Deliverable] | [Markdown / code / file] | [path or response] |

## Execution Protocol

[Numbered, imperative steps. The agent follows these in order.]

1. **Step 1 — [Verb + object]:** [What to do, how, and what to check.]
2. **Step 2 — [Verb + object]:** [What to do, how, and what to check.]
3. **Step 3 — [Verb + object]:** [What to do, how, and what to check.]
4. **Step 4 — Verify:** [Run the Verification checklist in §Verification.]

## Architecture / Design Principles

[Domain principles the agent must obey. Use Good vs. Avoid code blocks.]

### [Principle 1]

**Prefer [X] over [Y]:**

```[lang]
// Good: [pattern]
[code]

// Avoid: [anti-pattern]
[code]
```

### [Principle 2]

[Rule + rationale + example.]

## State Management / Data Handling

[How state/data is stored, passed, validated, and persisted. Keep it simple.]

```[lang]
[minimal example]
```

**Rules:**

- [Rule 1]
- [Rule 2]

## Quality Standards

[Domain quality bar: accessibility, security, performance, style, etc.
Each standard gets: rule → example → how to check.]

### [Standard 1]

[Rule + code example + verification method.]

### [Standard 2]

[Rule + code example + verification method.]

## Responsive / Compatibility / Portability

[Where the output must work: devices, browsers, runtimes, regions. List test matrix.]

- Test at: [320px, 768px, 1024px, 1440px] / [browsers] / [versions]

## Loading, Errors & Edge Cases

[How to handle loading, empty, error, permission, and timeout states.]

```[lang]
// [example: skeleton / retry / fallback]
```

## URL References

[See §7 of the Master Format. Paste the table below and fill it.]

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | [Doc title] | [https://…] | [Why the agent needs it] | [YYYY-MM-DD] | [Official / Community / Unverified] |
| 2 |  |  |  |  |  |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

[See §8 of the Master Format. Paste the table below and fill it.]

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `path/to/file.ext` | `L10–L45` | `functionName()` | [What the agent should learn / reuse from here] |
| 2 |  |  |  |  |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| [e.g. `read_file`] | Read-only | [Why] |
| [e.g. `bash`] | Execute | [Why — and what it must NEVER do] |

**Never:** [destructive action the agent must not take without explicit user approval.]

## Guardrails & Constraints

- [Hard rule 1 — e.g. "Never delete user data without confirmation."]
- [Hard rule 2]
- [Hard rule 3]

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "[Tempting shortcut the agent might take]" | [Why it fails + what to do instead] |
| "[Another shortcut]" | [Reality + correct approach] |

## Red Flags

Stop and reconsider if you see:

- [Warning sign 1]
- [Warning sign 2]
- [Warning sign 3]

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] [Outcome check 1]
- [ ] [Outcome check 2]
- [ ] [Quality check 3]
- [ ] [Reference check: every URL verified, every code ref exists at the stated lines]
- [ ] [No console errors / no failing tests / no lint errors (as applicable)]

## See Also

- [Related skill: `other-skill-name` — when to use that instead]
- [Reference doc: `references/urls.md`]
- [Reference doc: `references/code-refs.md`]
```

---

## 6. Section-by-Section Authoring Guide

Each subsection below tells the **skill author (human or AI)** exactly what to write and how to write it. Follow these instructions when generating a skill with an AI.

### 6.1 Overview

- 2–5 sentences. Lead with the **outcome**: "Produces X that meets Y standard."
- Name the primary artifact (file, report, query, component, plan…).
- State the success criterion in one clause.
- ❌ Bad: "This skill helps with React." ✅ Good: "Produces production-ready React components that pass WCAG 2.1 AA and render without console errors."

### 6.2 When to Use / When NOT to Use

- List **concrete user intents**, phrased as requests: "User asks to 'build a login form'."
- Always include the **NOT** list — it prevents mis-triggering. Name the skill that *should* handle those cases.
- Include trigger phrases in quotes for the agent's matcher.

### 6.3 Verify With What the Project Has

Generalized from your original file. Before generating anything new:

1. Inspect the project: manifest (`package.json`, `pyproject.toml`, `go.mod`…), folder structure, existing utilities, style/config files.
2. Reuse existing libraries, helpers, and conventions. **Never** add a dependency that duplicates an existing one.
3. Match the project's naming, formatting, and error-handling style.
4. If the project has no convention, state the default this skill will introduce — explicitly.

### 6.4 Architecture / Design Principles

- State 3–7 principles max. Each principle: **rule → rationale → Good/Avoid code**.
- Prefer **composition over configuration**, **separation of concerns**, **single responsibility** — adapt to your domain.
- Every code block must be runnable or directly adaptable. No pseudo-code placeholders like `// do stuff here`.

### 6.5 State Management / Data Handling

- Name the simplest viable approach first; justify anything more complex.
- Define: where data lives, how it flows, how it is validated, how it persists.
- Set a complexity budget (e.g. "Avoid prop drilling deeper than 3 levels" → generalize: "Avoid passing data through more than 3 layers").

### 6.6 Quality Standards

Pick the standards relevant to your domain and specify each as **rule + example + check**:

| Domain | Typical standards |
|---|---|
| UI / Frontend | Accessibility (WCAG 2.1 AA), responsive breakpoints, design-system tokens, loading/empty/error states |
| Backend / API | Auth, input validation, idempotency, rate limits, error contracts |
| Data / SQL | Indexing, query plans, transaction safety, PII handling |
| Research | Source quality, recency, citation format, cross-verification |
| Automation / Ops | Dry-run mode, rollback plan, audit logging, least privilege |

### 6.7 Responsive / Compatibility / Portability

- List the exact test matrix (sizes, browsers, runtimes, OS, regions).
- State the default strategy (e.g. mobile-first, progressive enhancement, graceful degradation).

### 6.8 Loading, Errors & Edge Cases

- Cover at minimum: **loading, empty, error, permission-denied, timeout, partial failure**.
- For each: what the user sees, what the agent does, what gets logged.
- Prefer skeletons over spinners for content; prefer retries with backoff for transient failures.

### 6.9 See Also

- Cross-link sibling skills with a one-line "use that instead when…" note.
- Link `references/` files by relative path.

---

## 7. URL References — Dedicated Specification

> **Why this section exists:** Agents hallucinate URLs. This section forces every external claim to be traceable to a **verified** source, and gives the agent a controlled reading list instead of open-web guessing.

### 7.1 When to include URL References

Include this section whenever the skill depends on **any** external fact: documentation, APIs, standards, pricing, policies, datasets, or current events.

### 7.2 Required table format

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | React Docs — Hooks Overview | https://react.dev/reference/react | Authoritative API semantics for hooks | 2026-12-01 | Official |
| 2 | MDN — ARIA Roles | https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA | Correct ARIA usage | 2026-12-01 | Official |
| 3 | WCAG 2.1 Quick Reference | https://www.w3.org/WAI/WCAG21/quickref/ | Accessibility conformance criteria | 2026-12-01 | Official (W3C) |

### 7.3 Column rules

| Column | Rule |
|---|---|
| `Title` | Exact page title (or closest heading). Never invent a title. |
| `URL` | Full `https://` URL, copied from a fetched/searched page. **Never** typed from memory. |
| `Purpose` | One clause: what the agent must learn or verify from this page. |
| `Accessed` | Date the URL was actually verified (`YYYY-MM-DD`). |
| `Reliability` | `Official` (vendor/standards body) · `Reputable` (established publication) · `Community` (forum/blog — use with caution) · `Unverified` (must not be relied on for facts). |

### 7.4 URL handling rules (hard rules for the agent)

1. **Verify before citing.** Fetch or search every URL in this table before relying on it. If it 404s, is paywalled, or has moved, mark it `Unverified` and find a replacement — do not silently swap sources.
2. **Never fabricate a URL.** If you cannot find a source, write "No verified source found" instead of guessing a plausible-looking link.
3. **Prefer official sources.** Vendor docs and standards (W3C, RFCs, official API references) outrank blogs and forums.
4. **Cite inline.** When a claim comes from a URL reference, cite it as `[Title](URL)` at the point of use.
5. **Check recency.** For versioned APIs/docs, confirm the page matches the project's installed version.
6. **Respect access limits.** Do not bypass paywalls, login walls, or robots restrictions. Note the limitation instead.
7. **Keep the list tight.** 3–10 URLs. Move overflow to `references/urls.md`.

### 7.5 Extended URL library (`references/urls.md`)

For skills with many sources, move the full table to `references/urls.md` and keep only the top 3–5 in `SKILL.md`:

```markdown
# URL Reference Library — [Skill Name]

| # | Title | URL | Purpose | Accessed | Reliability | Notes |
|---|---|---|---|---|---|---|
| 1 | … | … | … | … | … | [e.g. "Section 4.2 covers retries"] |
```

### 7.6 URL verification snippet (for the agent)

```markdown
## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | [Verified title] | [verified https URL] | [purpose] | [date] | Official |

**Before using any URL above:** fetch it. If fetch fails, mark it Unverified
and do not rely on it. Never invent a replacement URL.
```

---

## 8. Code References — Dedicated Specification

> **Why this section exists:** Agents write better code when they copy **proven patterns from the actual codebase** instead of inventing new ones. This section pins those patterns to exact files and lines.

### 8.1 When to include Code References

Include this section whenever the skill operates inside an existing codebase or must match an existing style, API, or convention.

### 8.2 Required table format

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `src/components/Button.tsx` | `L12–L48` | `Button()` | Canonical button pattern — reuse props API and variants |
| 2 | `src/lib/api.ts` | `L90–L130` | `fetchWithRetry()` | Standard error/retry handling for all API calls |
| 3 | `src/hooks/useDebounce.ts` | `L1–L22` | `useDebounce()` | Debounce pattern for search inputs |

### 8.3 Column rules

| Column | Rule |
|---|---|
| `File` | Repo-relative path in backticks. Must exist in the project. |
| `Lines` | Exact range `Lstart–Lend`. Re-check after any edit — stale line numbers are a defect. |
| `Symbol` | The exported function/class/component/constant the agent should reuse or mirror. |
| `Purpose` | What to learn or reuse: API shape, naming, error handling, styling, etc. |

### 8.4 Snippet rules

For each code reference, include a **minimal snippet (≤ 30 lines)** showing the pattern, tagged with a reuse mode:

```tsx
// File: src/components/Button.tsx (L12–L48) — REUSE AS-IS
// Pattern: variant + size props, forwardRef, cn() for class merging

export function Button({ variant = "primary", size = "md", ...props }: ButtonProps) {
  return (
    <button
      className={cn(baseStyles, variants[variant], sizes[size])}
      {...props}
    />
  );
}
```

| Reuse mode | Meaning |
|---|---|
| **REUSE AS-IS** | Copy the code verbatim; only change names/values. |
| **ADAPT** | Follow the structure; adjust to the new context. |
| **PATTERN ONLY** | Learn the idea; do not copy the code. |

### 8.5 Code handling rules (hard rules for the agent)

1. **Read before writing.** Open every referenced file at the stated lines before generating code. Never trust the snippet alone.
2. **Reuse before reinventing.** If a referenced utility exists, use it. Duplicating it is a defect.
3. **Match the pattern.** New code must look like it was written by the same author: same naming, same error handling, same structure.
4. **Keep references fresh.** After editing a referenced file, update its line range in this table in the same change.
5. **No orphan references.** Every row must point to a real file + real lines. Delete rows that no longer resolve.
6. **Cite in output.** When generated code follows a reference, note it: `// Follows src/lib/api.ts fetchWithRetry pattern`.

### 8.6 Extended code index (`references/code-refs.md`)

For large codebases, move the full index to `references/code-refs.md`:

```markdown
# Code Reference Index — [Project Name]

## Components
| # | File | Lines | Symbol | Purpose | Reuse mode |
|---|---|---|---|---|---|

## Utilities
| # | File | Lines | Symbol | Purpose | Reuse mode |
|---|---|---|---|---|---|

## Tests
| # | File | Lines | Symbol | Purpose | Reuse mode |
|---|---|---|---|---|---|
```

---

## 9. Execution Protocol (How the Agent Runs the Skill)

Write the protocol as **numbered, imperative steps**. The agent executes them in order and must not skip verification.

```markdown
## Execution Protocol

1. **Confirm trigger:** Verify the request matches "When to Use". If not, stop and say so.
2. **Inspect the project:** Read the manifest, folder structure, and every file in Code References.
3. **Check prerequisites:** Confirm Inputs & Prerequisites are met. If not, ask the user — do not guess.
4. **Load references:** Fetch URL References you need; open Code References at the stated lines.
5. **Plan:** State your approach in 3–5 bullets before writing anything.
6. **Execute:** Follow Architecture / Design Principles and Quality Standards exactly.
7. **Handle edge cases:** Apply the Loading/Errors section for every state that occurs.
8. **Verify:** Run the Verification checklist. Report pass/fail per item.
9. **Report:** Summarize what was produced, which references were used, and any checks not run.
```

**Protocol rules:**

- Steps are **mandatory in order**. Verification is never optional.
- If a step cannot be completed, **stop and report** — do not silently skip it.
- The agent states its plan (step 5) before executing — this makes errors cheap to catch.

---

## 10. Inputs, Outputs, Tools & Permissions

### Inputs table

| Input | Required? | Format | Example |
|---|---|---|---|
| User request | Yes | Natural language | "Build a checkout form" |
| Target file/path | Yes | Repo-relative path | `src/pages/checkout.tsx` |
| Design tokens | No | JSON / CSS vars | `{"color.primary": "#…"}` |

### Outputs table

| Output | Format | Location |
|---|---|---|
| Component code | TSX | `src/components/CheckoutForm.tsx` |
| Summary report | Markdown | Chat response |

### Tools & permissions

| Tool / API | Permission | Purpose | Forbidden use |
|---|---|---|---|
| `read_file` | Read-only | Inspect project + code refs | — |
| `bash` | Execute | Run tests/lint/build | Never `rm -rf`, never install deps without approval |
| `fetch_page` | Network read | Verify URL references | Never bypass paywalls |

> **Least-privilege rule:** List only the tools the skill actually needs. If a tool can destroy data, say what it must never do.

---

## 11. Guardrails, Constraints & Safety

List **hard rules** the agent must never break. Phrase them as absolutes.

```markdown
## Guardrails & Constraints

- Never delete or overwrite user data without explicit confirmation.
- Never add a dependency that duplicates an existing one.
- Never invent a URL, API endpoint, or file path.
- Never claim a check passed that was not actually run.
- Never expose secrets, tokens, or PII in output or logs.
- Always ask before: [destructive / irreversible / costly action].
```

Add domain-specific guardrails (e.g. "Never render user input as raw HTML", "Never run migrations in production without a rollback plan").

---

## 12. Error Handling, Edge Cases & Fallbacks

| Situation | Agent behavior | User sees |
|---|---|---|
| Missing input | Ask for it; do not guess | A clear question |
| Reference URL unreachable | Mark Unverified; find alternative; disclose | Note in report |
| Code ref file missing/moved | Search for the symbol; update the table | Note in report |
| Tool/test failure | Show the error; fix or report — never hide it | Error + next step |
| Ambiguous requirement | State your assumption; proceed or ask | Assumption stated |
| Partial completion | Deliver what works; list what remains | Honest status |

**Fallback principle:** Degrade gracefully and disclose. A partial, honest result beats a confident fabrication.

---

## 13. Examples: Good vs. Bad

Every skill should include at least one **Good** and one **Avoid** example per major principle. Keep them short and concrete.

```tsx
// ✅ Good: Composable — small pieces, clear props, reusable
export function Card({ title, children }: CardProps) {
  return <section className="rounded border p-4"><h3>{title}</h3>{children}</section>;
}

// ❌ Avoid: Over-configured — 14 props, does data + layout + styling
export function Card({ data, style, theme, layout, ...rest }: any) {
  // ...
}
```

**Example quality bar:**

- Good examples are **copy-ready** (work with minimal edits).
- Avoid examples show the **specific failure**, not a strawman.
- Label every block `Good:` / `Avoid:` so the agent never confuses them.

---

## 14. Common Rationalizations

This table (from your original file) is one of the highest-value sections. It pre-empts the shortcuts agents actually take.

| Rationalization | Reality |
|---|---|
| "A spinner is fine for loading." | Content areas need skeletons; spinners hide layout shift and feel broken. |
| "I'll just add a new library for this." | The project already has one. Duplication creates maintenance debt. |
| "I couldn't verify the URL, but it looks right." | Unverified URLs are how agents hallucinate. Mark it and find a real source. |
| "The code reference is close enough." | Stale line numbers and unread files cause subtle bugs. Open the file. |
| "Tests would take too long." | Run the project's own checks. If you can't, say so explicitly. |
| "I'll skip the checklist — it looks done." | "Looks done" is not done. Verification is part of the task. |

> **Authoring tip:** Write rationalizations from *observed agent failures*, not imagination. Each row should name a real temptation and the concrete correction.

---

## 15. Red Flags

Stop and reconsider if you see:

- [ ] You are about to invent a URL, path, API, or statistic.
- [ ] You are adding a dependency without checking the manifest first.
- [ ] A code reference file does not exist at the stated lines.
- [ ] The output works but violates a Quality Standard.
- [ ] You cannot run a required verification check.
- [ ] The task no longer matches "When to Use".
- [ ] You are hiding an error, a failure, or an unverified claim.

> **Rule:** Any red flag = pause, disclose to the user, and get direction. Never push through a red flag silently.

---

## 16. Verification Checklist

After completing the task, check what you can with the project's own tooling. Do not add dependencies or install toolchains only to verify — state which checks you could not run.

### Universal checks

- [ ] Output matches the stated goal and "When to Use" scope.
- [ ] All Inputs were present or explicitly requested — none guessed.
- [ ] Every URL in URL References was fetched and is reachable.
- [ ] Every Code Reference file exists at the stated lines.
- [ ] No invented URLs, paths, APIs, or statistics anywhere in the output.
- [ ] No secrets, tokens, or PII in output or logs.
- [ ] Guardrails were not broken.

### Domain checks (adapt per skill)

- [ ] Renders / runs without console errors or failing tests.
- [ ] All interactive elements are keyboard accessible (Tab through the page).
- [ ] Screen reader can convey the page's content and structure.
- [ ] Responsive / compatible: works at 320px, 768px, 1024px, 1440px.
- [ ] Loading, empty, error, success, and permission states handled when applicable.
- [ ] Follows the project's design system (spacing, colors, typography).
- [ ] No accessibility warnings in dev tools or axe-core.
- [ ] Query returns correct results within performance budget.
- [ ] Sources are cited, current, and cross-verified.

### Reporting rule

Report each check as **Pass / Fail / Not run (reason)**. Never claim a check passed that was not run.

---

## 17. Maintenance, Versioning & Lifecycle

| Event | Action |
|---|---|
| Any behavioral change | Bump `metadata.version` (semver) and update `metadata.updated`. |
| URL goes stale / moves | Re-verify, update the table, bump PATCH. |
| Code ref file moves | Update path + lines in the same commit, bump PATCH. |
| New pattern discovered | Add to Architecture + Examples, bump MINOR. |
| Skill no longer needed | Deprecate: add `> ⚠️ Deprecated — use [other-skill] instead.` at the top. |

**Review cadence:** Re-verify all URL and code references at least quarterly, or after any major dependency/framework upgrade.

---

## 18. AI Authoring Checklist (Use This Prompt)

Paste this into an AI agent to generate a new skill from scratch:

```text
Create a SKILL.md file using the AI Agentic Skill Format.

Skill topic: [TOPIC]
Target project/stack: [STACK]
Primary output: [ARTIFACT]
Trigger phrases: [PHRASES]

Requirements:
1. Frontmatter: kebab-case name, trigger-rich description (what + when + phrases + NOT).
2. Sections in order: Overview, When to Use / NOT, Verify With What the Project Has,
   Inputs & Prerequisites, Outputs, Execution Protocol, Architecture / Design Principles
   (Good vs Avoid code), State/Data Handling, Quality Standards, Compatibility,
   Loading/Errors/Edge Cases, URL References, Code References, Tools & Permissions,
   Guardrails, Common Rationalizations, Red Flags, Verification, See Also.
3. URL References: table with Title | URL | Purpose | Accessed | Reliability.
   Only include URLs you verify by fetching/searching. Never invent a URL.
4. Code References: table with File | Lines | Symbol | Purpose + minimal snippets
   marked REUSE AS-IS / ADAPT / PATTERN ONLY. Only reference files that exist.
5. Execution Protocol: numbered imperative steps ending in Verification.
6. Verification: checkbox list with Pass/Fail/Not-run reporting rule.
7. Keep SKILL.md under 5,000 words; move overflow to references/.

Before finishing, self-check against §16 Verification and report any item you could not satisfy.
```

---

## 19. Worked Example — Complete Filled Skill

A complete, filled example (condensed) showing how all sections fit together:

```markdown
---
name: react-component-builder
description: Builds accessible React components with Tailwind. Use when creating UI components, forms, dialogs, or pages in a React + Tailwind project. Triggers on: "build a component", "create a form", "make a dialog". Do not use for backend API work.
license: MIT
compatibility: React 18+, Tailwind CSS 3+, TypeScript 5+
metadata:
  version: "1.0.0"
  author: "Frontend Team"
  tags: [react, tailwind, accessibility, ui]
  updated: "2026-12-01"
---

# React Component Builder

## Overview

Produces production-ready React + Tailwind components that meet WCAG 2.1 AA,
follow the project's design system, and render without console errors.

## When to Use

Use when the user asks to build/create/make a component, form, dialog, or page.
Do NOT use for API endpoints, database work, or non-React stacks.

## Verify With What the Project Has

- [ ] Read package.json for installed deps — reuse them, add none.
- [ ] Follow existing src/components structure and naming.
- [ ] Reuse src/lib/cn.ts for class merging.

## Execution Protocol

1. Confirm trigger. 2. Inspect project + code refs. 3. Check prerequisites.
4. Load URL refs. 5. State plan. 6. Build. 7. Handle states. 8. Verify. 9. Report.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | React Docs — Hooks | https://react.dev/reference/react | Hooks semantics | 2026-12-01 | Official |
| 2 | WCAG 2.1 Quick Ref | https://www.w3.org/WAI/WCAG21/quickref/ | AA criteria | 2026-12-01 | Official |

## Code References

| # | File | Lines | Symbol | Purpose |
|---|---|---|---|---|
| 1 | src/components/Button.tsx | L12–L48 | Button() | Canonical props/variants pattern |
| 2 | src/lib/cn.ts | L1–L10 | cn() | Class merging utility |

## Verification

- [ ] Renders without console errors
- [ ] Keyboard accessible (Tab through)
- [ ] Works at 320 / 768 / 1024 / 1440px
- [ ] All URLs fetched, all code refs exist at stated lines
```

---

## Appendix A — Section Order Cheat Sheet

```text
Frontmatter (name, description, license, compatibility, metadata)
→ Title
→ Overview
→ When to Use / When NOT to Use
→ Verify With What the Project Has
→ Inputs & Prerequisites
→ Outputs
→ Execution Protocol
→ Architecture / Design Principles
→ State Management / Data Handling
→ Quality Standards
→ Responsive / Compatibility / Portability
→ Loading, Errors & Edge Cases
→ URL References
→ Code References
→ Tools & Permissions
→ Guardrails & Constraints
→ Common Rationalizations
→ Red Flags
→ Verification
→ See Also
```

## Appendix B — Quick Validation (Run Before Publishing)

- [ ] Frontmatter parses as valid YAML; `name` matches folder name.
- [ ] Description contains what + when + trigger phrases + NOT clause.
- [ ] Every URL was fetched successfully and is dated.
- [ ] Every code reference file exists; line ranges are correct.
- [ ] All code blocks are labeled Good/Avoid or Reuse mode.
- [ ] Execution Protocol ends with Verification.
- [ ] Verification checklist is specific, not generic.
- [ ] File is under 5,000 words (overflow moved to `references/`).

---

*End of Master Format. Copy §5 to start a new skill. Keep this guide as your authoring reference.*
