---
name: claymorphism-ui
description: Implements claymorphism — puffy, inflated, pastel 3D surfaces via one outer + two hue-matched inner box-shadows — with measured contrast, squash-press interactions, and escape hatches. Use when asked for "claymorphism", "clay UI", "puffy buttons", "fluffy 3D cards", or friendly toy-like surfaces. Triggers on: "claymorphism", "clay card", "puffy button", "fluffy 3D", "inflated UI". Do not use for translucent glass (glassmorphism-ui), extruded same-color surfaces (neumorphism-ui), dense data UIs, or serious enterprise tools.
license: MIT
compatibility: Any web stack. Needs only `box-shadow` + `border-radius` — Baseline everywhere including IE9+; no prefixes, no `@supports`, no GPU cost. The most portable of the -morphism family. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, claymorphism, box-shadow, 3d, accessibility]
  updated: "2026-12-01"
---

# Claymorphism UI

## Overview

Claymorphism makes UI elements look like soft, inflated modeling clay: a colored pastel fill, oversized rounded corners (24–48 px class, "usually beyond 50 % roundness" per the coiner), and a signature three-layer shadow — one outer drop shadow plus **two hue-matched inner shadows** (light sheen at the top-left, darker thickness at the bottom-right). Michał Malewicz coined it in December 2021 as the friendly successor to Neumorphism, rising out of the "fluffy 3D" art wave (Pitch key visuals, Amrit Pal Singh, Icons8, NFT avatars, Spline, Meta's Horizon Worlds). Its structural advantage over its sibling trends: the fill is **independent of the page background**, so contrast comes from the element itself — colored clay on tinted pages passes WCAG where same-color neumorphism and translucent glass struggle, and the whole effect needs only `box-shadow` + `border-radius` (Baseline since IE9, zero GPU cost). Honest limits, from the sources themselves: true inflated silhouettes "cannot be easily achieved with CSS" (Smashing; Malewicz pointed to SVG workarounds), and overuse turns the UI childish — Malewicz's own remedy is "minimal typography, strong accent colors good contrast." This skill produces the CSS approximation with engineering discipline: hue-matched token families (never gray shadows), size-scaled depth variants, a squash-on-press interaction, a measured palette (his signature `#6C63FF` fails AA at 4.32:1 with white — the shipped accent passes at 6.29:1), dark-theme retune, and the four accessibility escape hatches. Success looks like: a friendly onboarding/CTA surface that reads as molded clay, passes contrast in both themes, and renders identically in every browser.

## When to Use

Use this skill when:

- A user asks for "claymorphism", "clay/puffy/fluffy buttons or cards", "toy-like 3D UI", or a friendly onboarding aesthetic.
- Building **celebratory and low-density surfaces**: onboarding flows, empty states, feature highlights, kid/education products, friendly fintech (savings apps), landing-page heroes, badge/chip systems.
- A brand wants the soft-3D illustration trend reflected in its actual controls (matching clay-style artwork to UI).
- Combining with the soft-3D illustration assets (clay renders from Spline/Blender-style art) so UI and artwork share one material language.

Do NOT use this skill when:

- The screen is dense or serious: data tables, analytics dashboards, trading/medical/developer tools, enterprise admin — chunky radii and pastel depth read as noise where information density matters.
- The page is text-heavy/long-form — oversized radii waste room and the playfulness fights reading.
- Multiple saturated CTAs would compete on one screen (clay amplifies emphasis; more than one hero clay element per viewport dilutes it).
- The user wants translucency (use `glassmorphism-ui` / `liquid-glass-ui`), same-color extrusion (`neumorphism-ui`), or an Apple-native material (`liquid-glass-ui` native section).
- Brand guidelines require corporate/neutral tone — the style is inherently warm and slightly child-like; Malewicz's own mitigation (minimal type, strong accents) is a design constraint, not a fix.

## Verify With What the Project Has

- [ ] Read `package.json` (or equivalent) — plain CSS, Tailwind, CSS Modules, styled-components? Reuse the project's token mechanism; Tailwind v4 can carry the whole recipe as one arbitrary `shadow-[…]` value.
- [ ] Search for existing `box-shadow` tokens/utilities and any prior clay/neumorphism recipe — extend, don't fork a second recipe.
- [ ] Check the illustration/brand asset pipeline — if clay-style 3D artwork exists, sample its palette for the clay fills and hue-matched shadow family.
- [ ] Check dark-mode mechanism (`prefers-color-scheme`, `data-theme`, class toggle) — clay needs a dark retune (faint sheen alpha, darker page), not an inversion.
- [ ] Check contrast tooling — every clay fill + ink pair gets measured; tutorial palettes fail AA more often than not (see Quality Standards).

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Tinted page background | Yes | Pastel/brand-tinted hex — never pure `#fff`/`#000` | `#f3e8ff` |
| Clay fill family | Yes | Plain (white/near-white) + accent pastel + CTA accent hex | `#ffffff` / `#c9b6ff` / `#4f46e5` |
| Hue-matched shadow family | Yes | Dark RGB channels of the fill's hue + light (white) | `76 29 149` (violet) |
| Ink | Yes | Dark hex ≥ 4.5:1 on every fill it touches | `#2d3557` (9.67–11.94:1) |
| Radius scale | Yes | Cards 24–32 px, buttons ≥ 16 px, chips = pill | `--clay-radius: 28px` |
| Depth knobs | No | Inset offset/blur, drop offset/blur per variant | `--clay-depth: 10px` |

**Prerequisites:**

- [ ] Agreement that clay is a **hero/accent treatment** — roughly one clay cluster per viewport, flat/neutral surfaces around it.
- [ ] A contrast checker wired in (WebAIM/axe/script) — both themes.
- [ ] Rounded or rounded-friendly typography; sharp grotesks fight the mood (community consensus, see URL #6).

## Outputs

| Output | Format | Location |
|---|---|---|
| Clay token block + recipe + variants + escape hatches | CSS | `claymorphism-skill/examples/clay.css` |
| Framework component (optional) | React TSX | `claymorphism-skill/examples/ClayCard.tsx` |
| Standalone visual demo (onboarding card, CTA, badge, inset field) | HTML (self-contained) | `claymorphism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`clay-card.js`) | `claymorphism-skill/examples/clay-card.js` |
| Usage decisions + measured contrast table | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Pick the battlefield:** Confirm the surface is celebratory/low-density (onboarding, CTA hero, empty state, kids/fintech). Choose the tinted page color and the clay fill family — fills and shadows must share one hue family; gray/neutral shadows kill the molded feel (community rule #1).
2. **Step 2 — Tokenize the shadow family:** Dark shadow RGB = the fill's hue darkened; light = white. Depth knobs scale with element size (cards 10 px/22 px blur, buttons 6 px/12 px, chips 4 px/8 px). Radius ≥ 16 px everywhere, pills for chips.
3. **Step 3 — Build the 3-layer recipe:** outer drop (Y-axis, optional playful X-offset — Malewicz: it "breaks conventional UI shadow rules", allowed here) + `inset` dark bottom-right + `inset` light top-left. No `@supports`, no prefixes — but never ship it without the measured text pass below.
4. **Step 4 — Apply the measurement pass:** dark ink on clay fills; white text **only** on accent fills measured ≥ 4.5:1 (shipped: `#4f46e5` = 6.29:1; Malewicz's famous `#6C63FF` = 4.32:1 → decorative/large-only, flagged). Add `:focus-visible` ring (≥ 3:1, shipped 6.70:1), squash-on-press `:active`, `prefers-reduced-motion`, `prefers-contrast: more`, `forced-colors` blocks.
5. **Step 5 — Dark-theme retune:** new page/fill family (dark plum, not black), faint sheen (`--clay-light-alpha: 0.14`), re-measure ink and CTA text — then run the Verification checklist.

## Architecture / Design Principles

### Principle 1 — The fill carries the contrast (the neumorphism lesson, fixed)

**Prefer colored fills on tinted pages over same-color extrusion:**

```css
/* Good: colored clay, hue-matched shadows, dark ink — contrast is real */
.clay {
  background: var(--clay-fill);        /* own color, independent of page */
  color: var(--clay-ink);              /* 9.67–11.94:1, measured */
  box-shadow:
    0 24px 48px rgb(var(--clay-shade) / 0.30),      /* float */
    inset -10px -10px 22px rgb(var(--clay-shade) / 0.28),  /* thickness */
    inset 10px 10px 22px rgb(255 255 255 / 0.75);   /* sheen */
}

/* Avoid: gray shadows + white text on pastel — the two classic fails */
.clay { box-shadow: 0 24px 48px rgba(0,0,0,.25), inset 0 0 20px rgba(0,0,0,.2); }
.clay-pastel { color: #fff; }  /* ❌ 1.2–2.5:1 territory on pastels */
```

Rationale: Smashing's analysis names "any background color, independent of the background" as the fix for neumorphism's fatal flaw — exploit it by keeping text dark on clay and reserving white for measured accent fills only.

### Principle 2 — Two inner shadows make the volume; scale depth with size

The inflation illusion is the inset pair: light at the top-left, darker at the bottom-right (Malewicz's directional rule — this is what separates clay from neumorphism's outer-pair extrusion and from plain Material shadows). Depth must scale with element size or buttons look over-inflated and cards look flat:

```css
.clay--card   { --clay-depth: 10px; --clay-blur: 22px; --clay-drop-y: 24px; --clay-drop-blur: 48px; }
.clay--button { --clay-depth: 6px;  --clay-blur: 12px; --clay-drop-y: 12px; --clay-drop-blur: 24px; }
.clay--chip   { --clay-depth: 4px;  --clay-blur: 8px;  --clay-drop-y: 6px;  --clay-drop-blur: 14px; }
```

And the honest boundary from both primary sources: CSS approximates the **volume**, not the inflated **silhouette** (curved outlines need SVG/vector assets). Do not promise true inflation from a CSS box-shadow stack.

### Principle 3 — Press squashes the clay; motion respects the user

The signature interaction compresses: outer shadow shrinks toward the surface, the dark inset deepens, the sheen dims — the object reads as squeezed. Unlike the neumorphism inset-swap (which cannot interpolate because the `inset` keyword appears/disappears), clay's `:active` keeps the same shadow structure on both ends, so the transition animates smoothly — keep it ≤ 140 ms and strip it under `prefers-reduced-motion`.

```css
.clay--button:active {
  box-shadow:
    0 4px 12px rgb(var(--clay-shade) / 0.30),        /* drop collapses */
    inset -6px -6px 12px rgb(var(--clay-shade) / 0.40),  /* dark deepens */
    inset 6px 3px 12px rgb(255 255 255 / 0.35);      /* sheen dims */
}
@media (prefers-reduced-motion: reduce) { .clay--interactive { transition: none; transform: none; } }
```

### Principle 4 — One clay hero per viewport; minimal type, strong accents

Malewicz's own usage guidance: the shape-friendliness "creates a slightly child-like interface. To counter it, it's good to use minimal typography, strong accent colors good contrast." Community practice adds depth discipline: one clay hero element per viewport, neutral surfaces around it, no clay-on-clay stacks 3+ deep, and never let two saturated clay CTAs compete on one screen.

## State Management / Data Handling

Clay state is CSS-class state; components map variants and tones, never inline shadows:

```tsx
// ClayCard.tsx — variant + tone mapping only
const variantClass: Record<ClayVariant, string> = { card: 'clay--card', button: 'clay--button', chip: 'clay--chip' };
const toneClass: Record<ClayTone, string | null> = { plain: null, accent: 'clay--accent', cta: 'clay--button--cta' };
```

```css
[data-theme="dark"] {
  --clay-page: #2a2438; --clay-fill: #37304a;      /* retune, not invert */
  --clay-light-alpha: 0.14;                         /* faint sheen on dark */
  --clay-shade-alpha: 0.55;                         /* deeper thickness */
}
```

**Rules:**

- Shadow colors always come from the hue-matched token family — a hardcoded gray or a mismatched hue is a bug (it visually detaches the shadow from the clay).
- Selection/toggle state pairs fill change + ARIA state (`aria-pressed`/`aria-selected`); the squash is interaction feedback, not state encoding.
- Transitions ≤ 140 ms on `transform`/`box-shadow`; `prefers-reduced-motion` removes lift/squash (shadow swaps remain instant — acceptable as press feedback but never as the only state signal).
- Form fields use the inset pair as a **well** (both shadows `inset`) with a visible `:focus-visible` ring — inset shadows alone cannot encode focus or error states; pair with color/icon/message.

## Quality Standards

### Text contrast on clay (WCAG 2.2 SC 1.4.3 — hard gate, measured)

Ink on every clay fill ≥ 4.5:1; white text only on fills measured ≥ 4.5:1. This session's measured table (WCAG formula, both themes):

| Pair | Ratio | Verdict |
|---|---|---|
| white on `#6C63FF` (Malewicz's signature example) | **4.32:1** | fails AA body — decorative/large-only |
| white on `#4f46e5` (shipped CTA) | **6.29:1** | passes AA body |
| `#2d3557` ink on white clay | **11.94:1** | AAA |
| `#2d3557` ink on page `#f3e8ff` | **10.12:1** | AAA |
| `#2d3557` ink on pastel `#ffe3c1` | **9.67:1** | AAA |
| dark theme: `#efe9ff` ink on page `#2a2438` | **12.62:1** | AAA |
| dark theme: `#efe9ff` on CTA `#4f46e5` | **5.32:1** | passes AA body |

### Non-text contrast & focus (SC 1.4.11 / 2.4.11 — hard gate)

Clay's colored fill against a tinted page usually clears the 3:1 component boundary naturally (accent `#4338ca` ring = 6.70:1 on the shipped page) — but verify per pair; focus indicators always get the explicit `:focus-visible` ring (outline 3 px, offset 3 px), never shadow-only. Under `forced-colors`, the recipe collapses to `Canvas`/`CanvasText` + `ButtonFace`/`ButtonText` and shadows are dropped.

### Portability & performance (structural guarantee)

Only `box-shadow` + `border-radius` are required — Baseline "widely available" (MDN; IE9+ per the Hype4 audit) — so clay ships with **no** `@supports` gate, no prefixes, and no GPU cost; it is the only member of the -morphism family with universal rendering and the cheapest paint. The budget risk is **visual**, not technical: depth sparsity (Principle 4) is the audit gate.

## Responsive / Compatibility / Portability

- Browser support: universal — `box-shadow` + `border-radius` render in every browser including legacy IE9+ (Hype4/Can-I-Use audit). No fallback state to design; the recipe IS the baseline.
- Performance: pure paint, no compositor layer or backdrop sampling — clay is the cheapest depth style on low-end devices (refracttools comparison: "Cheap").
- Dark mode is a retune: dark-plum page (`#2a2438`), darker fill family, sheen alpha 0.14, drop/shade alphas up, ink re-measured (12.62:1).
- Test at **320 px, 768 px, 1024 px, 1440 px**: on ≤ 480 px, reduce drop blur (48→32 px) and padding; radius stays oversized (it is the style's identity), actions stack vertically.
- Portability: the recipe is one `box-shadow` declaration — Tailwind v4 `@theme { --shadow-clay: … }` or an arbitrary `shadow-[…]` class carries it verbatim; the TSX component adapts to any framework.

## Loading, Errors & Edge Cases

```css
/* Forced-colors strips shadows: clay becomes Canvas + CanvasText edge. */
@media (forced-colors: active) {
  .clay { background: Canvas; border: 1px solid CanvasText; box-shadow: none; }
  .clay--button--cta { background: ButtonFace; color: ButtonText; }
}

/* Inset "well" fields: validation must pair color + message —
   an inset shadow cannot encode error state. */
.clay-field[aria-invalid="true"] { border: 2px solid #c0392b; }
```

**Rules:** skeleton/placeholder states keep the clay recipe with a static desaturated fill (no animated shadow pulses); long lists of clay cards (feeds) collapse to every-other-card clay or plain cards — depth sparsity beats uniform puffiness; content injected after load gets audited for the ink-on-fill pair (clay fills are solid, so contrast is stable — an advantage over glass, but pastel palettes drift).

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Claymorphism in User Interfaces — Michał Malewicz, Hype4 | https://hype4.academy/articles/design/claymorphism-in-user-interfaces | The coining article (Dec 2021): fluffy-3D lineage, inflated-neumorphism model, shadow recipe + directions, child-like caveat quote, "not really possible in CSS yet", generator link | 2026-12-01 | Official (author's site) |
| 2 | How To Create Claymorphism Using CSS — Albert Walicki, Hype4 | https://hype4.academy/articles/coding/how-to-create-claymorphism-using-css | Developer recipe (outer `rgba(170,63,254,.42)` + inner), browser support audit (IE9+), clay+glass hybrid, CodePen examples | 2026-12-01 | Official (companion tutorial) |
| 3 | Claymorphism: Will It Stick Around? — Adrian Bece, Smashing Magazine | https://www.smashingmagazine.com/2022/03/claymorphism-css-ui-design-trend/ | Full technical treatment: history, Horizon Worlds, neumorphism comparison (background independence), use cases (CTAs/selects/charts/cards), CSS recipe, inflation caveat | 2026-12-01 | Reputable |
| 4 | Hype4 Claymorphism Generator | https://hype4.academy/tools/claymorphism-generator | The original generator (from the coiner's team); verified via multiple independent references | 2026-12-01 | Official (tool) |
| 5 | claymorphism.com generator | https://claymorphism.com/ | Generator linked directly inside the coining article ("We created a simple CSS generator") | 2026-12-01 | Official (referenced by primary source) |
| 6 | Claymorphism UI, a 26-line CSS recipe — Setproduct | https://www.setproduct.com/blog/claymorphism-design-guide | Don'ts list (gray shadows, radius < 16, #fff pages, clay stacks), use/avoid lists, 2026 relevance, AI-agent brief format | 2026-12-01 | Community |
| 7 | Neumorphism vs glassmorphism vs claymorphism — Refract | https://refracttools.com/blog/ui-design/neumorphism-vs-glassmorphism-vs-claymorphism/ | Three-style comparison table; "clay is cheap" performance verdict; per-style a11y guidance | 2026-12-01 | Community |
| 8 | What Is Claymorphism? The Playful 3D UI Trend in React — Empire UI | https://empire-ui.com/blog/what-is-claymorphism | Production guidance ("one clay hero per viewport"), accessibility comparison ("wins outright" with verification caveat) | 2026-12-01 | Community |
| 9 | Claymorphism – 2022 UI trend — DEV Community | https://dev.to/omeal/claymorphism-2022-ui-trend-ekn | Element breakdown (big radii, inner shadow tones/placement, outer shadow) + starter code | 2026-12-01 | Community |
| 10 | Claymorphism — NameThatUI | https://namethatui.com/styles/claymorphism | Defining signals (2 inner + 1 outer; radii ≈ ⅓ of height), paste-into-agent style brief | 2026-12-01 | Community |
| 11 | Claymorphism Shadow Recipe Reference Build — Codefronts | https://codefronts.com/design-styles/css-claymorphism/claymorphism-shadow-recipe-reference-build/ | Layer-by-layer build (fill → drop → shade → sheen), token-file advice | 2026-12-01 | Community |
| 12 | Claymorphism: design provenance — Mayur Chaudhary | https://mayurchaudhary.com/design-provenance/styles/claymorphism/ | Lineage + source cross-check (Smashing 2022, UX Collective 2021) | 2026-12-01 | Community |
| 13 | MDN — `box-shadow` | https://developer.mozilla.org/en-US/docs/Web/CSS/box-shadow | Baseline status; syntax (inset/offsets/blur/spread); interpolation rules (clay's `:active` animates because shadow structure matches) | 2026-12-01 | Official |
| 14 | W3C — Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 4.5:1 / 3:1 thresholds behind the ink/CTA measurements | 2026-12-01 | Official |
| 15 | W3C — Understanding SC 1.4.11 Non-text Contrast, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html | 3:1 rule for component boundaries/focus indicators | 2026-12-01 | Official |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #13–#15 were fetched earlier in this same working session for the sibling skills; #5 is cited as linked from the fetched primary source rather than fetched directly.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/clay.css` | `L23–L53` | `:root` / `[data-theme="dark"]` | Token block — page, fill family, hue-matched shade RGB, alphas, radius/depth knobs, accent + ring, every color annotated with measured ratios |
| 2 | `examples/clay.css` | `L55–L69` | `.clay` + `--accent`/`--pill` | **Reuse as-is** — the canonical 3-layer shadow recipe with `calc()`-derived insets |
| 3 | `examples/clay.css` | `L72–L78` | `--card` / `--button` / `--chip` | **Reuse as-is** — depth-scaled variants (volume scales with size) |
| 4 | `examples/clay.css` | `L84–L97` | `:hover`, `:active` squash, `--cta` | **Reuse as-is** — squash-on-press shadow choreography + measured CTA fill |
| 5 | `examples/clay.css` | `L99–L121` | `:focus-visible` + three `@media` blocks | **Reuse as-is** — ring + prefers-contrast, forced-colors, reduced-motion hatches |
| 6 | `examples/ClayCard.tsx` | `L20–L44` | `ClayVariant` / `ClayTone` / class maps | **Adapt** — typed variant+tone API; zero inline visual values |
| 7 | `examples/ClayCard.tsx` | `L47–L87` | `ClayCard` + usage doc | Rules: ink on clay, CTA measurement, CSS-only press, no `@supports` needed |
| 8 | `examples/index.html` | `L20–L30` | `.clay` demo recipe | **Do not copy — pattern only** — values inlined for a dependency-free demo |
| 9 | `examples/index.html` | `L32–L56` | `.signup`, `.badge`, `.field` | **Adapt** — badge (chip clay), inset well field with focus ring |
| 10 | `examples/index.html` | `L57–L76` | `.btn` / `:active` squash / `--cta` | **Adapt** — interactive clay with measured CTA (6.29:1) |
| 11 | `examples/index.html` | `L79–L92` | `@media` escape hatches | Contrast/forced-colors/motion fallbacks |

| 12 | `examples/clay-card.js` | `L13–L98` | createClayCard / ClayCardElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (clay.css L55–L67) — Reuse as-is */
.clay {
  background: var(--clay-fill);
  color: var(--clay-ink);
  border: 0;
  border-radius: var(--clay-radius);
  box-shadow:
    0 var(--clay-drop-y) var(--clay-drop-blur) rgb(var(--clay-shade) / var(--clay-drop-alpha)),
    inset calc(-1 * var(--clay-depth)) calc(-1 * var(--clay-depth)) var(--clay-blur)
      rgb(var(--clay-shade) / var(--clay-shade-alpha)),
    inset var(--clay-depth) var(--clay-depth) var(--clay-blur)
      rgb(255 255 255 / var(--clay-light-alpha));
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit tokens, frameworks, existing shadow recipes, illustration palette |
| `write_file` | Write | Create/extend `clay.css`, component files, demo page |
| `bash` (python) | Execute | Run WCAG contrast scripts; grep line refs; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast checker (WebAIM / axe / script) | External UI | Measure ink-on-fill and CTA pairs per theme before shipping |
| Generators (hype4 / claymorphism.com) | External UI | Prototype shadow values quickly; paste output into tokens, never commit raw |
| `fetch_page` / `web_search` | Network (agent) | Re-verify coining articles, tutorials, and contrast claims before citing |

**Never:** ship a clay palette whose ink/CTA pairs were not measured; use gray/neutral shadows; or apply clay to dense data/enterprise surfaces without a design sign-off.

## Guardrails & Constraints

- **Hard rule 1 — Measured contrast only:** dark ink on clay fills; white text only on fills ≥ 4.5:1 (verified per theme). Tutorial palettes are suspects until measured — including the coiner's own signature hex.
- **Hard rule 2 — Hue-matched shadows, never gray:** the inner+outer shadow family shares the fill's hue; neutral shadows visibly break the molded feel.
- **Hard rule 3 — Depth sparsity:** one clay hero cluster per viewport; no clay-on-clay stacks 3+ deep; dense/data/enterprise surfaces get none.
- **Hard rule 4 — Radius floor:** ≥ 16 px on buttons, 24–32 px cards, pills for chips — small radii read as flat-with-shadow, not clay.
- **Hard rule 5 — One accent CTA:** a single saturated clay CTA per screen; competing saturated fills are prohibited.
- **Hard rule 6 — Motion consent:** squash/lift transitions ≤ 140 ms, removed under `prefers-reduced-motion`; state changes pair fill/color + ARIA, never shadow-only.
- **Hard rule 7 — Ship all escape hatches:** `prefers-contrast: more`, `forced-colors`, `prefers-reduced-motion`, and a visible `:focus-visible` ring with every clay component.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Claymorphism has no accessibility problems" (community claim) | It has fewer *structural* problems than neumorphism (colored fills = real contrast) — but pastel fills with white text still fail hard (the coiner's own `#6C63FF` = 4.32:1). "Fewer issues" ≠ "no measurement needed"; every pair gets checked. |
| "I'll use gray shadows like Material does" | Hue-matched shadows are the style. Gray shadows instantly read as a plain floating box with a highlight — the molded feel dies (top community don't). |
| "I can inflate the outline with CSS too" | Both primary sources say you can't (easily): CSS approximates the *volume* (shadow stack), not curved inflated silhouettes — those need SVG/vector assets. Ship the shadow recipe; don't fake blob outlines with hacks. |
| "Every card should be clay for consistency" | Depth sparsity beats uniform puffiness: one clay hero per viewport, neutral surfaces around it. Full-clay screens read childish and destroy hierarchy (documented criticism + Malewicz's own mitigation). |
| "More radius = more clay" | Radius below ~16 px on interactive elements breaks the illusion entirely (reads as flat-with-shadow), but unbounded radius on large cards turns blobs into noise — scale radius and depth to element size (variant tokens). |
| "It's just shadows, no need for a motion pass" | The squash-press is the style's personality — and it animates `box-shadow` + `transform`, both of which need the ≤ 140 ms cap and the `prefers-reduced-motion` strip. MDN confirms the interpolation works only because the inset structure matches on both ends; keep that structure if you tune values. |

## Red Flags

Stop and reconsider if you see:

- **Gray/black/neutral shadow colors** anywhere in a clay component — the signature hue-matching is missing; re-derive from the fill.
- **White text on a pastel clay fill** — measure it; anything under 4.5:1 is a defect (this includes the style's most famous example hex).
- **Radius < 16 px on a button or < 24 px on a card** — reads as flat-with-shadow; bump the variant tokens.
- **Clay on a pure `#fff` page** — the tinted glow disappears; tint the page with the shadow hue at low alpha.
- **Two saturated clay CTAs competing on one screen** — demote one to ghost/plain.
- **Clay chips stacked inside clay cards inside clay panels** — 3+ deep is mush; flatten inner layers.
- **Sharp grotesk typography over clay surfaces** — clashes with the rounded mood; use rounded-friendly type.
- **Shadow-only state changes** (selected/pressed encoded purely in shadows) — imperceptible to low-vision users and to audit tooling; pair with fill/color + ARIA.
- **Clay creeping into dashboards, tables, or checkout flows** — style drift into density; move it back to onboarding/empty-state/hero surfaces.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Contrast table re-run per theme: ink ≥ 4.5:1 on every fill; CTA white-text ≥ 4.5:1; focus ring ≥ 3:1 vs page.
- [ ] Shadow hues sampled against fills — same family (no grays); inset directions correct (light top-left, dark bottom-right).
- [ ] Squash-press works and animates (shadow structure identical on both ends) and dies under `prefers-reduced-motion`.
- [ ] `prefers-contrast: more` and `forced-colors: active` each produce a usable, identifiable surface (borders/rings intact, shadows dropped safely).
- [ ] Keyboard pass: every clay control shows its `:focus-visible` ring.
- [ ] Depth-sparsity audit: one clay hero per viewport; no 3+ clay stacks; single accent CTA.
- [ ] Cross-browser spot check (the recipe needs none, but verify custom paint order in legacy targets if you support them).
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: real low-vision user testing and OS-level High Contrast toggles — DevTools rendering emulation plus the measured contrast table are the substitutes.)*

## See Also

- Related skill: `neumorphism-ui` — the same-color extruded ancestor; use when the design demands monochrome embossing (with its strict boundary rules).
- Related skill: `glassmorphism-ui` — translucent frosted surfaces; Walicki's tutorial shows a clay+glass hybrid (backdrop-filter + translucent fill) if the design wants both.
- Related skill: `liquid-glass-ui` — Apple's adaptive refracting material; the platform-native option where Liquid Glass semantics (functional layer) matter.
- Reference doc: `examples/clay.css` (tokens + recipe + variants + hatches), `examples/ClayCard.tsx` (React wrapper), `examples/index.html` (onboarding demo: badge, inset field, squash CTA).
