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

[2–5 sentences: what this skill does, what it produces, and what success looks like.]

## When to Use

Use this skill when:

- [Concrete trigger 1 — phrased as a user request]
- [Concrete trigger 2]
- [Concrete trigger 3]

Do NOT use this skill when:

- [Nearby task that belongs elsewhere — and where it belongs]
- [Task that needs human judgment / approval first]

## Verify With What the Project Has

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

1. **Step 1 — [Verb + object]:** [What to do, how, and what to check.]
2. **Step 2 — [Verb + object]:** [What to do, how, and what to check.]
3. **Step 3 — [Verb + object]:** [What to do, how, and what to check.]
4. **Step 4 — Verify:** [Run the Verification checklist below.]

## Architecture / Design Principles

### [Principle 1]

**Prefer [X] over [Y]:**

```tsx
// Good: [pattern]
[code]

// Avoid: [anti-pattern]
[code]
```

### [Principle 2]

[Rule + rationale + example.]

## State Management / Data Handling

```tsx
[minimal example]
```

**Rules:**

- [Rule 1]
- [Rule 2]

## Quality Standards

### [Standard 1]

[Rule + code example + verification method.]

### [Standard 2]

[Rule + code example + verification method.]

## Responsive / Compatibility / Portability

- Test at: [320px, 768px, 1024px, 1440px] / [browsers] / [versions]

## Loading, Errors & Edge Cases

```tsx
// [example: skeleton / retry / fallback]
```

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | [Doc title] | [https://…] | [Why the agent needs it] | [YYYY-MM-DD] | [Official / Reputable / Community / Unverified] |
| 2 |  |  |  |  |  |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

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

- [Hard rule 1]
- [Hard rule 2]
- [Hard rule 3]

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "[Tempting shortcut]" | [Why it fails + what to do instead] |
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
