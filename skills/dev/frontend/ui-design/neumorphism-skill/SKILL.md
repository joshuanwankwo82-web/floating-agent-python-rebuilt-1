---
name: neumorphism-ui
description: Implements neumorphism (soft UI) — extruded/pressed monochromatic surfaces with dual shadows — with the WCAG-required boundary, accent, and focus layer. Use when asked for "neumorphism", "soft UI", "soft shadows", or extruded/pressed control decks. Triggers on: "neumorphism", "soft UI", "soft button", "extruded card", "pressed input". Do not use for translucent/glass surfaces (use glassmorphism-ui), dense data UIs, checkout flows, or long-form reading.
license: MIT
compatibility: Any web stack. Uses only `box-shadow` (Baseline widely available since July 2015) — no prefixes, no `@supports`, no GPU cost. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, neumorphism, soft-ui, box-shadow, accessibility]
  updated: "2026-12-01"
---

# Neumorphism UI (Soft UI)

## Overview

Neumorphism ("new skeuomorphism", aka soft UI) makes elements look extruded from — or pressed into — a single monochromatic surface using two paired `box-shadow`s: a light one toward the top-left light source and a stage-darkened one away from it. The trend was sparked by Alexander Plyuto's December 2019 Dribbble banking-app shots, named in the comment thread of Michal Malewicz's Dec 17, 2019 article (Jason Kelley proposed "Neuomorphism"; Malewicz dropped the "o"), and is generatable at neumorphism.io (Adam Giebl). Unlike glassmorphism, it has **zero browser-support risk** (`box-shadow` is Baseline since 2015) and negligible GPU cost — but it carries a **structural accessibility failure**: the element boundary is shadow-only, and WCAG 2.2 SC 1.4.11 explicitly treats 3D shadows as subsumed into the adjacent color, so the classic recipe cannot pass audit. This skill produces a soft-UI system with the required engineering: derived shadow tokens, raised/flat/concave/convex/pressed surfaces, a measured 3:1 boundary, an accent state layer, focus rings, a dark-theme retune, and escape hatches. Success looks like: a control deck that reads as molded-from-the-stage *and* passes 1.4.11 — with the user aware that Malewicz himself now classifies the style as "a decoration", not a foundation.

## When to Use

Use this skill when:

- A user explicitly asks for "neumorphism", "soft UI", "soft/extruded buttons", or "pressed/inset inputs".
- Building small, non-critical control surfaces where physical context carries the affordance: music/audio players, calculators, smart-home panels, fitness rings, toggles, volume dials, badges.
- Decorating a simple, well-structured page (roughly ≤ 10 interactive elements, clear hierarchy) where the visual "wow" matters more than density.

Do NOT use this skill when:

- The element is a **primary CTA, checkout button, or anything where a missed click costs money** — keep CTAs flat and accent-filled (guardrail 3).
- The UI is dense: data tables, SaaS grids, deep navigation, e-commerce catalogs — low-contrast boundaries compound into "soft mush" at scale.
- The page hosts long-form text or must pass a strict WCAG audit with pure shadow-only styling — no compliant boundary exists without the border/accent layer this skill adds.
- The request is for translucent blurred panels — use the `glassmorphism-ui` skill instead.
- A design lead has not signed off: neumorphism is a brand-level decorative decision, and its own coiner publicly called it a "zombie trend" that real products abandoned.

## Verify With What the Project Has

- [ ] Read `package.json` (or equivalent) — plain CSS, Tailwind, CSS Modules, styled-components? Reuse the project's token mechanism rather than adding a parallel one.
- [ ] Search for existing `box-shadow` tokens/utilities (e.g. Tailwind `@theme { --shadow-* }`) — extend before adding new classes.
- [ ] Check for an existing dark-mode mechanism (`prefers-color-scheme`, `data-theme`, class toggle) and wire soft-UI tokens into it.
- [ ] Check existing focus-ring tokens and `:focus-visible` conventions — reuse the project's ring if it meets ≥ 3:1.
- [ ] Check whether a contrast-checking step exists (WebAIM, axe, DevTools) — neumorphism ships or dies on measured contrast, not eyeballing.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Stage color | Yes | Hex — off-white/off-black tinted with the brand; **never `#fff`/`#000`** | `#e0e5ec` |
| Shadow pair | Yes | Derived from stage (dark ≈ 15 % darker) | `#ffffff` / `#a3b1c6` |
| Accent | Yes | Hex passing ≥ 4.5:1 with white text | `#3553e0` (6.06:1) |
| Boundary color | Yes | Hex passing ≥ 3:1 vs stage | `#767f8e` (3.19:1) |
| Text ink | Yes | Hex passing ≥ 4.5:1 vs stage | `#2d3436` (10.02:1) |
| Dark-theme tokens | No | Retuned stage + pair | `#2d3239` / `#3b424c` / `#23272d` |

**Prerequisites:**

- [ ] A single-color stage — the page and elements share one exact background color; there is nothing to blur and no borders in the base recipe.
- [ ] A contrast checker available and *used* (this session's research found the community's popular "fixes" fail their own targets — see Quality Standards).
- [ ] Agreement that neumorphism is a decorative accent layer on a screen that already has clear hierarchy and contrast.

## Outputs

| Output | Format | Location |
|---|---|---|
| Soft-UI token block + surfaces + safety rails | CSS (raised/flat/concave/convex/pressed, boundary, accent, focus, media queries) | `neumorphism-skill/examples/soft-ui.css` |
| Framework component (optional) | React TSX | `neumorphism-skill/examples/SoftButton.tsx` |
| Standalone visual demo | HTML (control deck: player buttons, toggle, inset input) | `neumorphism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`soft-button.js`) | `neumorphism-skill/examples/soft-button.js` |
| Usage decisions + measured contrast table | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Audit density and pick the stage:** Count interactive elements on the screen. If > ~10, or content is dense/text-heavy, cut neumorphism down to one decorative cluster (a control deck, a widget). Choose a stage color tinted with the brand — never pure white or black (both kill one of the two shadows).
2. **Step 2 — Tokenize and derive:** Stage, light shadow (toward light), dark shadow (stage darkened ~15 %), distance + blur (blur ≈ 2× offset), radius 12–24 px, text ink, accent, boundary color — all as custom properties. Verify every accent/boundary number with a contrast script before writing components.
3. **Step 3 — Build surfaces:** Raised (default), flat (chips/badges), concave/convex (gradient-skinned wells/bulges), pressed (`inset` pair — wells, inputs, `:active`). Keep ONE light source (top-left) on every element; mixed directions break the physical illusion instantly.
4. **Step 4 — Apply the accessibility layer (non-negotiable):** every interactive element gets `soft-ui--boundary` (1 px ≥ 3:1 border), state changes paired with accent fill + icon/label change (never shadow-only), a `:focus-visible` ring offset ≥ 3 px outside the shadow field, and dark ink text ≥ 4.5:1.
5. **Step 5 — Add escape hatches + dark retune:** `prefers-contrast: more`, `forced-colors: active`, `prefers-reduced-motion: reduce` blocks, and the dark-theme token override — then run the Verification checklist.

## Architecture / Design Principles

### Principle 1 — One stage, two derived shadows, one light source

**Prefer derived-from-stage tokens over hand-picked shadow colors:**

```css
/* Good: stage-anchored, blur ≈ 2x offset, consistent top-left light */
.soft-ui--raised {
  background: var(--soft-stage);                 /* identical to the page */
  box-shadow:
    calc(-1 * var(--soft-dist)) calc(-1 * var(--soft-dist)) var(--soft-blur) var(--soft-light),
    var(--soft-dist) var(--soft-dist) var(--soft-blur) var(--soft-dark);
}

/* Avoid: pure-white stage (kills the light shadow), inverted dark mode
   (shadows become random grays), two light sources in one screen */
.card-a { background: #ffffff; box-shadow: 8px 8px 16px #eee, -8px -8px 16px #fff; }  /* light shadow invisible */
.card-b { box-shadow: -8px -8px 16px #333, 8px 8px 16px #111; }  /* light source flipped: reads broken */
```

Rationale: the entire illusion is physical light. MDN documents that shadow lists interpolate only when structure matches — and raised→inset swaps **never** interpolate (inset keyword mismatch), so presses read instantly by default. Do not fake softness with long transitions; keep them ≤ 150 ms and let the press jump.

### Principle 2 — The accessibility layer is part of the recipe, not a patch

Shadows cannot legally be a control's boundary. WCAG 2.2 SC 1.4.11's understanding doc states a "3D drop-shadow … is considered to be subsumed into the color closest in brightness (perceived luminance)" — meaning audit tools ignore your shadows entirely, and the measured numbers confirm: the classic pair sits at **1.41–1.72:1** against the stage, below even the 3:1 UI-component floor. The fix is engineered, and it is measured, not assumed:

```css
/* Good: boundary + paired accent state + real focus ring */
.soft-ui--boundary { border: 1px solid var(--soft-border); }   /* 3.19:1 vs stage */
.soft-ui--active   { background: var(--soft-accent); color:#fff; }  /* 6.06:1 text */
.soft-ui:focus-visible { outline: 3px solid var(--soft-accent-bright); outline-offset: 4px; }

/* Avoid: shadow-only toggle state — imperceptible to low-vision users
   and to audit tooling alike */
.toggle:checked { box-shadow: inset 2px 2px 4px #a3b1c6, inset -2px -2px 4px #fff; }  /* ❌ */
```

Dark mode needs **two** accent tokens: a fill accent judged by text contrast (white-on-fill ≥ 4.5:1) and a brighter ring accent judged against the stage (≥ 3:1) — no single blue passes both against an off-black stage (measured: `#5b78ff` hits 3.43:1 vs stage but only 3.77:1 with white text; `#3d5cf0` hits 5.27:1 with white but 2.45:1 vs stage).

### Principle 3 — Decoration, not foundation ("depth sparsity")

The style's coiner published two takedowns of his own trend ("Neumorphism will NOT be a huge trend in 2020"; "Neumorphism — the zombie trend": *"Neumorphic buttons are not accessible. It's like asking 'is the water wet?'"*). Real-world 2026 practice agrees: it sings on **non-critical control surfaces** (players, calculators, smart-home decks) and backfires anywhere a missed click matters. Keep the neumorphic-to-flat ratio around **1:5**, keep primary actions flat and accent-filled, and let content/reading surfaces stay conventional.

```css
/* Good: the deck is soft; the CTA stays flat + accent-filled */
.deck       { /* raised soft-UI cluster */ }
.cta-button { background: var(--soft-accent); color: #fff; box-shadow: none; }

/* Avoid: an entire dashboard extruded from the stage — hierarchy collapses
   into "a bowl of mashed potatoes" (featureless mush) */
.dashboard * { box-shadow: -8px -8px 16px #fff, 8px 8px 16px #a3b1c6; }  /* ❌ */
```

### Principle 4 — The recipe is one background + two shadows + soft corners

Element background **identical to the stage** · dark shadow offset toward bottom-right, light shadow mirrored top-left · blur ≈ 2× offset · radius 12–24 px (circular controls 50 %) · pressed = same pair with `inset` at shorter distance. Concave/convex variants skin the surface with a 145° linear gradient flipped in direction; flat variant shortens the distance instead. Nothing else — no borders in the base look, no gradients on plain raised surfaces.

## State Management / Data Handling

Soft-UI state is CSS-class state plus ARIA state; components map props to classes and never inline shadow values:

```tsx
// SoftButton.tsx — state = variant + pressed, shadows stay in CSS
const classes = [
  'soft-ui',
  variantClass[variant],       // raised | flat | concave | convex
  'soft-ui--boundary',         // the compliant edge, always on controls
  pressed && 'soft-ui--active', // accent fill pairs with aria-pressed
].filter(Boolean).join(' ');
return <button type="button" aria-pressed={pressed} className={classes} ... />;
```

**Rules:**

- State changes are **paired signals**: accent fill + icon/label change + `aria-pressed`/`aria-live`. The shadow swap alone is not a perceivable state change (fails SC 1.4.11's state requirement).
- All shadow values come from tokens; a hardcoded hex in a component is a bug — it breaks theme retuning and the derived-light-source model.
- Transitions ≤ 150 ms on `box-shadow`/`color`/`background-color`; `prefers-reduced-motion` removes them (the `:active` press still jumps instantly — MDN guarantees no interpolation on inset mismatch).
- Inputs/wells use the static `soft-ui--pressed` class; validation errors need color/icon signals (an inset shadow cannot encode state).

## Quality Standards

### Non-text contrast (WCAG 2.2 SC 1.4.11 — hard gate)

Visual information needed to identify a control or its state needs **≥ 3:1** against adjacent colors, and the spec's "subsumed shadow" note makes the boundary border mandatory. This session's measurements against the classic light stage `#e0e5ec`:

| Color | Role | Ratio vs stage | Verdict |
|---|---|---|---|
| `#bebebe` (neumorphism.io default) | dark shadow | **1.41:1** | fails everything |
| `#a3b1c6` (classic guide shadow) | dark shadow | **1.72:1** | fails everything |
| `#9aa3b0` (community "fix" border) | boundary | **2.01:1** | **still fails 3:1** |
| `#767f8e` (this skill) | boundary | **3.19:1** | passes 1.4.11 |
| `#2d3436` (this skill) | text ink | **10.02:1** | passes AAA text |

Verify with a contrast script or checker per theme — do not trust tutorial hex values (two of the three community standards above fail their own claims).

### Text contrast (WCAG 2.2 SC 1.4.3 — hard gate)

Body text ≥ 4.5:1, large text ≥ 3:1. White text on the active accent fill must be computed: this skill's `#3553e0` fill = **6.06:1** with white (passes AAA); the community-favorite `#4d6bfe` = **4.33:1** (fails body text). No light-gray-on-gray labels anywhere on a soft surface.

### Focus visibility (WCAG 2.2 SC 2.4.11 — hard gate)

Neumorphic elements are "notorious for having no focus ring". Every interactive element gets `outline: 3px solid var(--soft-accent-bright); outline-offset: 4px;` — offset ≥ 3 px keeps the ring outside the blur field. Verify by tabbing the whole deck (see `soft-ui.css` L122–L127).

## Responsive / Compatibility / Portability

- `box-shadow` is **Baseline "Widely available" since July 2015** (MDN) — no prefixes, no `@supports`, no fallback needed; renders in every browser that matters, including IE11 (excluding media queries).
- Performance: pure paint — no GPU buffer, no backdrop re-sampling. Neumorphism is *cheaper* than glassmorphism on low-end devices; the risk budget is contrast, not frame rate.
- Forced-colors / Windows High Contrast strips box-shadows entirely — the `forced-colors` block (`soft-ui.css` L141–L145) swaps to `Canvas`/`CanvasText` so semantics survive.
- Dark mode is a **retune**: off-black stage (e.g. `#2d3239`), highlight barely lighter (`#3b424c`, 1.27:1 — shadows are decoration only), boundary/ring re-verified against the dark stage (`#8d95a1` = 4.27:1).
- Test at: **320 px, 768 px, 1024 px, 1440 px**. Soft shadows scale with element size; on ≤ 480 px reduce distance (8→6 px) and panel padding, and keep the boundary (small screens + sunlight = worst case for low-contrast edges).
- Portability: tokens port 1:1 to Tailwind v4 `@theme { --shadow-soft: … }`; the TSX component adapts to any framework.

## Loading, Errors & Edge Cases

```css
/* Forced-colors strips shadows: keep an edge via system colors */
@media (forced-colors: active) {
  .soft-ui { background: Canvas; border: 1px solid CanvasText; box-shadow: none; }
}

/* New content injected dynamically must inherit the boundary rule —
   audit after any list/grid render: every control still has
   .soft-ui--boundary and a visible label. */

/* Validation on inset inputs: pair color + message; inset shadows
   cannot encode state. */
.soft-ui--pressed[aria-invalid="true"] { border-color: #c0392b; }
```

**Rules:** loading skeletons keep the raised pair (shimmer on `background-position` of a gradient overlay, not on shadows); if the stage color is themed per-user (brand switcher), re-run the contrast table — every derived number shifts; empty states stay flat with accent icons rather than extruding decorative nothings.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Neumorphism in user interfaces — Michał Malewicz, UX Collective | https://uxdesign.cc/neumorphism-in-user-interfaces-b47cef3bf3a6 | Origin article (Dec 17, 2019): naming story (Jason Kelley "Neuomorphism"), Plyuto's viral Dribbble shot; **Medium member-only after intro — paywalled** | 2026-12-01 | Reputable (primary; paywalled) |
| 2 | Neumorphism will NOT be a huge trend in 2020 — Malewicz | https://uxdesign.cc/neumorphism-will-not-be-a-huge-trend-in-2020-67a8c35e52cc | The author's own accessibility-driven prediction of the trend's failure; URL confirmed via his own article's inline links | 2026-12-01 | Reputable (paywalled) |
| 3 | Neumorphism — the zombie trend — Malewicz (Feb 18, 2020) | https://uxdesign.cc/neumorphism-the-zombie-trend-88cff23de46b | Postmortem: "Neumorphic buttons are not accessible — it's like asking is the water wet"; decoration-only doctrine | 2026-12-01 | Reputable |
| 4 | neumorphism.io — Soft-UI CSS generator (Adam Giebl) | https://neumorphism.io/ | Canonical generator; default output `#e0e0e0` + `20px 20px 60px #bebebe, -20px -20px 60px #ffffff`; GitHub 6.2k stars | 2026-12-01 | Official (tool) |
| 5 | MDN — `box-shadow` | https://developer.mozilla.org/en-US/docs/Web/CSS/box-shadow | Baseline status (widely available since July 2015); **interpolation rules** (inset mismatch = no animation) | 2026-12-01 | Official |
| 6 | W3C — Understanding SC 1.4.11 Non-text Contrast, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html | The 3:1 rule + the note that 3D drop-shadows are "subsumed" into adjacent colors (why shadow-only boundaries fail) | 2026-12-01 | Official |
| 7 | W3C — Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 4.5:1 / 3:1 text thresholds, no-rounding rule | 2026-12-01 | Official |
| 8 | CSS-Tricks — Neumorphism and CSS (Adrian Bece) | https://css-tricks.com/neumorphism-and-css/ | Reference implementation write-up; names contrast as "perhaps the biggest drawback"; verdict: use sparsely with another system | 2026-12-01 | Reputable |
| 9 | Axess Lab — Neumorphism (Hampus Sethfors) | https://axesslab.com/neumorphism/ | Low-vision simulator critique ("ghost UI"); icon-label removal problem | 2026-12-01 | Reputable (a11y org) |
| 10 | Speckyboy — 8 CSS & JavaScript Neumorphism Snippets | https://speckyboy.com/neumorphism-code-snippets/ | Curated snippets incl. Michael J. Fordham's accessible example (high-contrast borders + color changes) | 2026-12-01 | Reputable (curator) |
| 11 | Digital Heroes — Neumorphism Design Style 2026 | https://digitalheroes.co.in/styles/neumorphism/ | 2026 audit view: 1.7:1 shadow math, EAA/Section 508 compliance framing, where-it-works list | 2026-12-01 | Community |
| 12 | superdesign.dev — Neumorphism UI: CSS Recipe & the Honest 2026 Verdict | https://superdesign.dev/styles/neumorphism | Full recipe + guardrails (flat CTAs, focus rings, dark retune values) | 2026-12-01 | Community |
| 13 | Empire UI — Neumorphism and Accessibility: The Contrast Problem | https://empire-ui.com/blog/neumorphism-accessibility | Fix taxonomy (border/base/accent), focus-ring spec, dark-mode boundary note | 2026-12-01 | Community |
| 14 | Empire UI — Neumorphism in Tailwind CSS | https://empire-ui.com/blog/tailwind-neumorphism-guide | Token anchoring, dark-mode shadow values, focus offset ≥ 4px rationale | 2026-12-01 | Community |
| 15 | Masa Kudamatsu — UI design review: neumorphism | https://medium.com/masas-design-reviews/survey-neumorphism-for-ui-design-310f19ad26c0 | Independent design review; timeline corroboration; Dribbble adoption stats (967 tagged works by Feb 2020) | 2026-12-01 | Reputable |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #1–#2 are member-only beyond their intros; their key claims are corroborated by #3, #11, and #15.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/soft-ui.css` | `L20–L50` | `:root` / `[data-theme="dark"]` | Token block — stage, derived shadow pair, distances, accent + accent-bright, boundary, ink; every color annotated with its measured WCAG ratio; dark theme = retune with distinct fill/ring accents |
| 2 | `examples/soft-ui.css` | `L52–L91` | `.soft-ui` + `--raised/-flat/-convex/-concave` | **Reuse as-is** — the four extrusion variants with `calc()`-derived offsets and 145° gradient skins |
| 3 | `examples/soft-ui.css` | `L95–L106` | `.soft-ui--pressed`, `:active` swap | **Reuse as-is** — inset pair for wells/inputs/press states |
| 4 | `examples/soft-ui.css` | `L108–L127` | `--boundary`, `--active`, `:focus-visible` | **Reuse as-is** — the accessibility layer: 3:1 border, accent state fill, ring offset outside the blur field |
| 5 | `examples/soft-ui.css` | `L129–L150` | three `@media` blocks | **Reuse as-is** — prefers-contrast, forced-colors, reduced-motion escape hatches |
| 6 | `examples/SoftButton.tsx` | `L22–L56` | `SoftButtonProps` / `SoftButton` | **Adapt** — typed control; variant + pressed mapping, `aria-pressed`, boundary always on |
| 7 | `examples/SoftButton.tsx` | `L60–L73` | usage doc comment | Rules: instant press (MDN interpolation note), wells, never inline shadows |
| 8 | `examples/index.html` | `L20–L43` | `.soft-ui` demo styles | **Do not copy — pattern only** — recipe inlined for a dependency-free demo |
| 9 | `examples/index.html` | `L46–L79` | `.display`, `.btn`, `.toggle`, input | **Adapt** — state pairing in practice: accent+icon toggle, inset well, labeled input |
| 10 | `examples/index.html` | `L81–L94` | `@media` escape hatches + mobile | Contrast/forced-colors/motion fallbacks + ≤ 480 px tuning |

| 11 | `examples/soft-button.js` | `L13–L124` | createSoftButton / SoftButtonElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (soft-ui.css L62–L68, L108–L127) — Reuse as-is */
.soft-ui--raised {
  background: var(--soft-stage);
  box-shadow:
    calc(-1 * var(--soft-dist)) calc(-1 * var(--soft-dist)) var(--soft-blur) var(--soft-light),
    var(--soft-dist) var(--soft-dist) var(--soft-blur) var(--soft-dark);
}
.soft-ui--boundary     { border: 1px solid var(--soft-border); }      /* 3.19:1 */
.soft-ui--active       { background: var(--soft-accent); color:#fff; }/* 6.06:1 */
.soft-ui:focus-visible { outline: 3px solid var(--soft-accent-bright); outline-offset: 4px; }
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit tokens, frameworks, existing shadows and focus conventions |
| `write_file` | Write | Create/extend `soft-ui.css`, component files, demo page |
| `bash` | Execute | Grep line refs; run contrast-ratio scripts; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast checker / ratio script (WebAIM, axe, or computed WCAG formula) | External UI | Verify 3:1 boundaries and 4.5:1 text per theme — the community's hexes cannot be trusted unverified |
| `fetch_page` / `web_search` | Network (agent) | Re-verify cited articles, MDN, WCAG, and generator claims before citing |

**Never:** ship an interactive soft-UI element without its boundary border; assert a contrast ratio without computing it; or let a hardcoded shadow hex bypass the token block.

## Guardrails & Constraints

- **Hard rule 1 — Boundary on every control:** any interactive soft-UI element carries the ≥ 3:1 border, focus ring, and a text/icon signal. Shadow-only affordances are prohibited (SC 1.4.11).
- **Hard rule 2 — Measured contrast only:** text ≥ 4.5:1, boundaries/rings ≥ 3:1, verified per theme with a script or checker — never copied from tutorials (measured counter-examples in Quality Standards).
- **Hard rule 3 — CTAs stay flat:** primary actions are accent-filled with no soft shadow; neumorphism is decoration, never the affordance-critical layer.
- **Hard rule 4 — One stage, one light source:** element background exactly equals the stage; every shadow pair shares the same top-left light direction; stage is never `#fff`/`#000`.
- **Hard rule 5 — Depth sparsity:** soft surfaces on ≤ 1–2 clusters per screen (~1:5 ratio to flat elements); dense/data/checkout UIs get none.
- **Hard rule 6 — Dark mode is a retune:** new stage, new derived pair, separate fill-accent (text test) and ring-accent (stage test) tokens, re-verified numbers.
- **Hard rule 7 — State changes are paired:** accent fill + icon/label change (+ ARIA state); transitions ≤ 150 ms and removed under `prefers-reduced-motion`.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The shadows give enough contrast to see the button" | Measured: 1.41–1.72:1 — below the 3:1 floor, and WCAG 1.4.11 formally ignores 3D shadows as boundaries ("subsumed into the adjacent color"). Without the border the control legally and practically does not exist for low-vision users. |
| "It's decorative, so accessibility doesn't apply" | Decoration is exempt only when it carries no interaction. The moment the soft element is a button/toggle, it needs boundary, ring, and state signals — Malewicz's zombie-trend piece says the same: it's wall-poster material *only when not on essential objects*. |
| "I'll animate the press for a soft feel" | MDN: shadow lists with mismatched `inset` keywords don't interpolate — the swap jumps by design. Adding a long transition only delays hover feedback; keep ≤ 150 ms and let the press snap. |
| "Dark mode is just inverted colors" | Inversion produces random grays. Dark neumorphism retunes both shadows around an off-black stage (highlight 1.16–1.27:1 — decoration), and needs *two* accent tokens because no single blue passes both the ring test (≥ 3:1 vs stage) and the text test (≥ 4.5:1 with white) — measured in this skill. |
| "Pure white/black stage looks cleaner" | `#fff` erases the light shadow, `#000` erases the dark one — half the recipe disappears. Use a brand-tinted off-neutral (`#e0e5ec`, `#2d3239`). |
| "It went viral on Dribbble, so it's production-ready" | 3000+ likes on Plyuto's shot ≠ products. The style's own coiner tracked its abandonment in real shipped software within months; 2026 audits still rate it right for players/calculators and wrong for anything audited or dense. Prototype the boundary system first, then decide. |

## Red Flags

Stop and reconsider if you see:

- **Element background ≠ stage background** (even 1 shade off) — the molded illusion collapses into a floating gray box.
- **Two light sources** — one card lit top-left, another bottom-right reads as broken physics; check every pair's offset signs.
- **Gray text or gray-on-gray icons on the stage** — labels must use the dark ink token (≥ 4.5:1), never a mid-gray.
- **A toggle/checkbox whose only state change is the shadow swap** — imperceptible and non-compliant; demand accent + icon + ARIA.
- **A neumorphic primary CTA or checkout button** — violates the decoration-only guardrail; flatten it.
- **More than ~10 extruded controls on one screen** — depth sparsity blown; the page becomes featureless mush.
- **Missing `:focus-visible` rings, or rings under the shadow blur** (offset < 3 px) — keyboard users lose position.
- **Tutorial hexes pasted without measurement** — the three most-copied values in this style all fail their intended targets (see the table in Quality Standards).

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Every interactive soft-UI element has: boundary border, accent/icon state pairing, `:focus-visible` ring (tab through the whole screen).
- [ ] Contrast table re-run per theme: boundaries/rings ≥ 3:1 vs stage, white-on-accent ≥ 4.5:1, ink ≥ 4.5:1 vs stage (script or checker, both themes).
- [ ] `forced-colors: active` emulation: controls still identifiable (Canvas/CanvasText edges, Highlight rings) with shadows stripped.
- [ ] `prefers-contrast: more` and `prefers-reduced-motion: reduce` each produce a usable, perceivable state system.
- [ ] Dark theme: retuned tokens (not inverted), ring vs dark stage ≥ 3:1, fill + white text ≥ 4.5:1.
- [ ] Depth sparsity audit: soft clusters ≤ 1–2 per screen; CTAs flat; no shadow-only affordances.
- [ ] Element backgrounds exactly match the stage in both themes; all shadow offsets share the top-left light direction.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: OS-level High Contrast / Reduce Motion toggles and real low-vision user testing — use DevTools rendering emulation as the substitute, per the checklist above.)*

## See Also

- Related skill: `glassmorphism-ui` — the translucent sibling trend (same author lineage); use for blurred/frosted surfaces, which *do* need `@supports` fallbacks and a blur budget.
- Related skill: `claymorphism-ui` — the 2022 puffy-descendant style (soft shadows + large radius + inner highlight).
- Related skill: `wcag-contrast-audit` — the standalone contrast-verification workflow (this skill embeds a per-theme version).
- Reference doc: `examples/soft-ui.css` (tokens + variants + accessibility layer), `examples/SoftButton.tsx` (React control), `examples/index.html` (control-deck demo: player, toggle, inset input).
