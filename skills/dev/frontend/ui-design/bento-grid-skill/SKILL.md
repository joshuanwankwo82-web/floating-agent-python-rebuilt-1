---
name: bento-grid-ui
description: Implements bento grid layouts — compartmentalized, uneven-footprint feature grids with CSS Grid (areas maps, span families, shared row units) and spec-compliant reading order. Use when asked for "bento grid", "bento box layout", "Apple-style feature grid", or tile showcases/dashboards. Triggers on: "bento grid", "bento layout", "feature tiles", "grid showcase", "modular cards". Do not use for uniform card grids, masonry feeds, narrative long-form content, or infinite lists (a feed is not a bento).
license: MIT
compatibility: Any web stack. Pure CSS Grid (`grid-template-areas`, spans, `grid-auto-rows`) — Baseline everywhere; no prefixes, no filters, near-zero GPU cost. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, bento-grid, css-grid, layout, accessibility]
  updated: "2026-12-01"
---

# Bento Grid UI

## Overview

A bento grid packs content into cells of different sizes inside one shared frame — named after the Japanese bento lunchbox, where rice, protein, and pickles each get their own compartment. Apple popularized the pattern (M1-chip marketing pages as the early prototype, WWDC 2023 keynote slides as the breakout), and it became the default feature-showcase grammar for Stripe, Linear, Vercel, Notion, Framer, and Raycast. It is **math, not vibes**: a qualifying bento has five properties at once (Setproduct's definition) — uneven footprints on one grid, one gap-and-radius system, heights snapped to a shared row unit, size encoding importance, and a closed fixed set of cells ("an infinitely scrolling grid is a feed, not a bento"). It is also the layout trend where accessibility law bites hardest: the CSS Grid specification states that placement gives "great powers of rearrangement" that "are not a substitute for correct ordering of the document source," and — normatively — *"authors must use order and the grid-placement properties only for visual, not logical, reordering of content. Style sheets that use these features to perform logical reordering are non-conforming."* Screen readers and the Tab key follow the DOM; only the eyes follow the map. This skill produces both halves of that contract: the grid math (footprint family 1×1/2×1/1×2/2×2, gap-radius formula, shared row unit, nested-radius rule, per-breakpoint ASCII maps) and the reading-order discipline (DOM authored in mobile reading order, `grid-auto-flow: dense` banned with interactive cells, per-cell scrim contrast for text-over-media — measured: 0.55 alpha passes AA over white media where 0.45 fails). Success looks like: a feature grid that reads as one object, survives 320 px, and tabs in the same order the eye travels.

## When to Use

Use this skill when:

- A user asks for "bento grid", "bento box layout", "Apple-style feature grid", or shows a reference screenshot of mixed-size rounded tiles.
- Building **feature showcases, product highlights, pricing/plan summaries, analytics overview pages, or personal/link-in-bio hubs** — scannable, hierarchical, closed-set content.
- A section must communicate 5–8 distinct ideas where size can encode importance ("show, don't tell" marketing sections).

Do NOT use this skill when:

- The cells are all the same size — that is a **card grid** (simpler CSS, no row-span math needed).
- Heights vary freely per item — that is **masonry** (photo feeds, Pinterest-style); do not fake it with row units.
- Cells hold live, user-resizable data — that is a **dashboard widget grid**, which needs resizable/persisted layout, not editorial hierarchy.
- Content is narrative/long-form or an infinite list — a bento is a closed composition with a start and end; appending forever is a feed and breaks the row-unit contract.
- Every tile would need identical priority (no hero) — without size-as-hierarchy, bento degenerates into "a card grid wearing a costume."

## Verify With What the Project Has

- [ ] Read `package.json` — plain CSS, Tailwind (arbitrary `grid-template-areas` or plugin), CSS Modules, or a component library? Reuse the project's token mechanism before adding classes.
- [ ] Check the page grid: bento sections usually run 4 or 6 units across; on a 12-column page grid, one bento unit = 3 columns (4-unit) or 2 columns (6-unit) — align or you get off-grid gutters.
- [ ] Check the design system's spacing base (4 px/8 px) — every cell dimension and the row unit must be whole multiples of it.
- [ ] Check existing heading structure — tiles need real headings inside them (heading levels carry the outline; the grid is visual only).
- [ ] Check CMS/content reality: a bento needs a **closed set** — if content count varies per load, design the fixed layouts per count or fall back to a card grid.
- [ ] Check contrast tooling — every text-over-media cell needs its own measured scrim; nothing over media ships unmeasured.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Content manifest with priorities | Yes | Ordered list: hero proof → supporting stats → media → quote | `[hero, stat, stat, media, quote]` |
| Unit system | Yes | Columns × row unit × gap × radius | 4 cols · `160px` rows · `16px` gap · `24px` radius |
| Footprint family | Yes | Allowed spans (keep ratio families 1:1, 2:1, 1:2, +banner) | `1×1, 2×1, 1×2, 2×2` |
| Reading order | Yes | The mobile stacking sequence (= DOM order) | hero first, quote last |
| Media + captions | No | Images with alt text; scrim value if text overlays | `rgb(0 0 0 / 0.55)` |

**Prerequisites:**

- [ ] Agreement on the **hero**: exactly one 2×2-class cell carrying the primary proof point — before any code exists.
- [ ] A contrast checker (per-cell, for media overlays) — the shipped scrim value was computed against white media; yours must be computed against your real worst case.
- [ ] A keyboard for the tab test (MDN's own verification method) — no bento ships without one.

## Outputs

| Output | Format | Location |
|---|---|---|
| Grid tokens + container + footprint family + areas maps + hatches | CSS | `bento-grid-skill/examples/bento.css` |
| Framework components (optional) | React TSX (`BentoGrid`, `BentoCell`) | `bento-grid-skill/examples/BentoGrid.tsx` |
| Standalone visual demo (feature showcase, 3 breakpoints, dark mode) | HTML (self-contained) | `bento-grid-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`bento-grid.js`) | `bento-grid-skill/examples/bento-grid.js` |
| Usage decisions + measured contrast table | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Manifest before markup:** List every cell with its priority and one-job description ("hero: launch proof", "stat1: uptime"). If any cell has two jobs, split it or cut it. Decide the mobile reading order now — it becomes the DOM order and never changes afterward.
2. **Step 2 — Choose the unit system:** Columns (4 or 6), row unit (`grid-auto-rows`, multiple of the spacing base), gap within `[radius/2, radius]` (24 px radius → 12–20 px gap), one radius token, padding ≈ gap. Inner rounded elements use outer radius − padding (floor 4 px) — two equal concentric radii read as a rendering bug.
3. **Step 3 — Author the DOM in reading order:** Semantic cells (`article`/`figure`/`blockquote`), real headings inside tiles, alt text on media, interactive tiles as ONE cell-level link. No line numbers, no `order`, no `tabindex`, no `dense`.
4. **Step 4 — Draw the maps:** Desktop `grid-template-areas` as an ASCII picture (cells claim names); re-declare the map per breakpoint (tablet 2-col, mobile 1-col with `grid-template-areas: none`, `grid-area: auto`, spans reset, fixed rows relaxed to `auto` so `overflow: hidden` cannot clip). Areas must form rectangles — an L-shaped area silently invalidates the whole declaration.
5. **Step 5 — Media + contrast pass:** Full-bleed media clipped to the cell radius; every text-over-media caption sits on a measured scrim (white text worst case: 0.55 alpha = 4.74:1 over white media; 0.45 = 3.36:1, fails). Stat cells state the metric AND its context in the accessible name where needed.
6. **Step 6 — Verify:** run the checklist — tab test, 320 px reflow, per-cell contrast, rectangle validity, closed set.

## Architecture / Design Principles

### Principle 1 — DOM order is reading order; the map is visual-only

**Prefer authoring HTML in mobile reading order over CSS-reordering for desktop:**

```html
<!-- Good: source order = reading order; desktop map rearranges VISUALLY -->
<section class="bento bento--named" aria-label="Product highlights">
  <article class="bento__cell--hero">…</article>   <!-- read 1st -->
  <article class="bento__cell--stat1">…</article>  <!-- read 2nd -->
  <figure class="bento__cell--media">…</figure>    <!-- read 4th -->
</section>
```

```css
/* The map may rearrange what the EYE sees — not what gets read/tabbed */
.bento--named {
  grid-template-areas:
    "hero  hero  stat1 stat2"
    "hero  hero  media media";
}
```

Rationale (spec-normative, via MDN): *"Authors must use order and the grid-placement properties only for visual, not logical, reordering of content."* Tab order follows the DOM, so a scrambled source makes keyboard users leap from the top to the bottom of the layout — WCAG 1.3.2 (Meaningful Sequence) and 2.4.3 (Focus Order) both rest on source order, and technique **C27 ("Making the DOM order match the visual order")** is the named sufficient technique.

### Principle 2 — Grid math: footprints, one row unit, the gap-radius pair

Footprints are measured in bento units (not page columns): the legal family is **1×1, 2×1, 1×2, 2×2**, occasionally a 3×1/4×1 banner — keeping ratio families to 1:1, 2:1, 1:2. Every height snaps to one `grid-auto-rows` unit (or per-cell `aspect-ratio` — pick one, never mix); content height must never drive row height or the bottom edge stops being flat. Gap and radius are one system, not two choices: gap within half-radius to full-radius (24 px radius → 12–20 px gap), padding ≈ gap, inner radius = outer − padding (floor 4 px).

```css
.bento {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-auto-rows: 160px;                    /* the shared row unit */
  gap: 16px;                                /* 24px radius -> 12-20px */
}
.bento__cell--hero { grid-column: span 2; grid-row: span 2; }  /* 2x2 */
.bento__cell--wide { grid-column: span 2; }                    /* 2x1 */
```

**Never `grid-auto-flow: dense` with interactive cells:** dense back-fills holes with items that come later in the DOM, visually jumping them ahead of their reading position — the exact mismatch the spec prohibits (reserve it, if ever, for non-interactive media walls; fix gaps by changing a footprint instead).

### Principle 3 — Size encodes importance; one job per cell

The 2×2 hero carries the primary proof point — not the item with the most copy. A grid of identical rounded rectangles is a card grid in costume. Cells hold ONE message: 1×1 tiles take a stat or a short label, never paragraphs; two messages in one cell ends the bento ("card soup"). Keep the set closed and small (≈ 5–8 cells) — beyond that, scannability dies into a noisy mosaic.

### Principle 4 — Per-cell contrast for text over media (measured, every cell)

Bentos invite full-bleed imagery with captions on top — a per-cell contrast minefield, since each tile's media differs. The shipped pattern: a bottom gradient scrim ending in `rgb(0 0 0 / 0.55)`, computed against **white media** (the worst case) — 4.74:1 for white text, passing AA body; 0.45 alpha measures 3.36:1 and fails. Every overlay caption gets the same treatment as a text color: measured against its actual backdrop, per cell, both themes.

## State Management / Data Handling

Bento state is **content-state, not layout-state**: the grid map lives in CSS, components carry only semantics and footprints.

```tsx
// BentoCell.tsx — footprint + area are props; reading order lives in JSX order
<BentoGrid named aria-label="Product highlights">
  <BentoCell area="hero"  footprint="hero">…</BentoCell>   {/* read 1st */}
  <BentoCell area="stat1">…one metric…</BentoCell>          {/* read 2nd */}
  <BentoCell area="media" footprint="wide">…media…</BentoCell>
</BentoGrid>
```

**Rules:**

- The DOM order in JSX/HTML is the contract; never reorder cells to fix the desktop layout — change the map or the footprint instead.
- Dashboard-flavored bentos: put the full meaning in the accessible name (`aria-label="Monthly recurring revenue: $142,000"` on the tile container), because a bare number announces without context.
- A whole-cell link = one focus target per tile (never link + buttons inside one tile); if a tile needs two actions, split the tile.
- No layout-affecting state in JS: breakpoints are CSS; if a framework demands dynamic cells (CMS), map fixed layouts per known count and fall back to a card grid beyond the family.

## Quality Standards

### Reading order & focus (SC 1.3.2 / 2.4.3 — the bento law)

DOM order equals the mobile reading order; visual reordering exists only inside desktop/tablet maps; no `order`, no `tabindex > 0`, no `dense` with interactive cells. Verification is MDN's own method: **tab through the section** and confirm focus never leaps across the layout; then read it with a screen reader at the mobile width (source order) — both must match the eye's path.

### Per-cell contrast (SC 1.4.3 — measured, both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#1d1d1f` on light tile `#f5f5f7` | **15.46:1** | AAA |
| muted `#6e6e73` on light tile | **4.66:1** | passes AA body |
| text `#f5f5f7` on dark tile `#161617` | **16.61:1** | AAA |
| muted `#a1a1a6` on dark tile | **7.03:1** | AAA |
| white on 0.55 black scrim over **white media** (worst case) | **4.74:1** | passes AA body |
| white on 0.45 scrim over white media | **3.36:1** | fails — do not ship |
| Apple-blue ring `#0071e3` on light tile | **4.31:1** | passes 3:1 UI (ring use OK) |

### Grid-math integrity (structural gate)

Areas form rectangles (an L-shape invalidates the declaration silently); all spans are from the legal family; one gap, one radius, one row unit everywhere; the bottom edge is flat; exactly one hero per grid. On mobile the fixed row unit relaxes to `auto` — a fixed 160 px row + `overflow: hidden` silently clips any cell that needs more height (the most common mobile bento bug).

## Responsive / Compatibility / Portability

- Browser support: CSS Grid with `grid-template-areas`, spans, and `grid-auto-rows` is Baseline — universal modern support, no prefixes, no fallback design needed.
- Reflow strategy: **one re-drawn map per breakpoint** — desktop 4-col → tablet 2-col (re-declared `grid-template-areas`) → mobile 1-col (`areas: none`, `grid-area: auto`, spans reset, rows auto). Because cells claim names, only the map changes; no per-tile edits.
- `prefers-color-scheme` swaps token values (tile/ink/muted/ring) — the map is theme-independent; `prefers-reduced-motion` strips the hover scale; `prefers-contrast: more` strengthens borders; `forced-colors` falls back to Canvas/CanvasText.
- Test at **320 px, 768 px, 1024 px, 1440 px** (the skill's standard set) — plus MDN's tab test at each breakpoint, because a map that reorders visual flow can quietly change the eye path while DOM stays fixed (acceptable only if the DOM order remains a *correct* reading sequence per 1.3.2).
- Portability: tokens + maps port to Tailwind (arbitrary `grid-template-areas` values or `@theme`); `BentoGrid`/`BentoCell` adapt to Vue/Svelte/SvelteKit by mapping props to classes; the ASCII map doubles as the design-to-agent handoff artifact (print it, get it approved, then generate).

## Loading, Errors & Edge Cases

```css
/* CMS returns fewer/more cells than the map expects: fall back to flow */
.bento--auto-fallback { grid-template-areas: none; }
.bento--auto-fallback > .bento__cell { grid-area: auto; }

/* Media fails to load: the gradient stand-in keeps the tile composed
   (never let a broken img collapse a row unit). */
.bento__media-fallback { position: absolute; inset: 0; }
```

**Rules:** skeleton states keep footprints (placeholder tiles at the exact same spans — layout is the promise); a count mismatch between map and DOM is a build error — validate that every area name in the map is claimed exactly once; content appended dynamically (feeds) must not enter a bento — paginate or switch pattern.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | MDN — Grid layout and accessibility | https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_grid_layout/Grid_layout_and_accessibility | **The law**: spec quote on visual-not-logical reordering, tab-leap example, `grid-auto-flow: dense` warning, tab test | 2026-12-01 | Official |
| 2 | Setproduct — Bento grid layout explained with grid math | https://www.setproduct.com/blog/bento-grid-layout-design-guide | The definition + math: 5 qualifying properties, footprint family, gap-radius formula, nested-radius rule, row unit, dense prohibition, AI-agent briefing loop | 2026-12-01 | Reputable (deep technical) |
| 3 | W3C — Understanding SC 1.3.2 Meaningful Sequence, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/meaningful-sequence.html | The criterion behind DOM-order: technique C27 (DOM = visual order), failure F1 (CSS positioning changing meaning) | 2026-12-01 | Official |
| 4 | W3C — Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 4.5:1/3:1 thresholds behind the per-cell scrim math | 2026-12-01 | Official |
| 5 | W3C CSS Grid spec — Reordering and Accessibility | https://drafts.csswg.org/css-grid/#order-accessibility | The normative source of the "non-conforming" rule (quote verified verbatim via Ref 1; anchor not fetched directly this session) | 2026-12-01 | Official (normative) |
| 6 | Codefronts — 6 CSS Bento Grid Layouts | https://codefronts.com/layouts/css-bento-grid-layouts/ | Use-case catalog (keynote showcase, SaaS matrix, dashboard, portfolio, link-in-bio) + adoption list (Stripe/Linear/Vercel/Notion/Framer/Raycast) | 2026-12-01 | Community |
| 7 | superdesign.dev — Bento Grid style contract | https://superdesign.dev/styles/bento-grid | Paste-into-agent style contract (row 180px, radius 24px, max 8 cells, scrim 0.55, dense caveat) + Tailwind mapping | 2026-12-01 | Community |
| 8 | brainy.ink — Bento Grid Design: layout, sizes, spacing | https://brainy.ink/paper/bento-grid-design-guide | MDN-grounded a11y checklist (tab test, phone rules, one link per cell) + when-not-to list | 2026-12-01 | Community |
| 9 | effect-labs — Bento Grid Layouts: The Complete CSS Guide | https://effect-labs.com/en/pages/blog/bento-grid-layouts.html | Spans vs `grid-template-areas` comparison + responsive re-map examples | 2026-12-01 | Community |
| 10 | freeCodeCamp — How to Use Bento Grids in Web Projects | https://www.freecodecamp.org/news/bento-grids-in-web-design/ | Step-by-step `grid-template-areas` tutorial with tablet/mobile re-maps | 2026-12-01 | Reputable |
| 11 | The Plus Addons — Bento Grid Layouts in 2026 | https://theplusaddons.com/blog/bento-grid-layout/ | The rectangle rule (L-shaped areas invalid) + builder-vs-CSS comparison | 2026-12-01 | Community |
| 12 | Vikilinks — Bento Grid Web Design: The 2026 Guide | https://vikilinks.com.au/bento-grid-web-design | Origin narrative (bento box → Apple), pros/cons incl. genericness risk, SEO answer | 2026-12-01 | Community |
| 13 | Orbix — Bento Grid Dashboard Design | https://www.orbix.studio/blogs/bento-grid-dashboard-design-aesthetics | Dashboard-specific a11y: aria-label on tile containers, WCAG 2.1 AA checklist for grids | 2026-12-01 | Community |
| 14 | UX StackExchange — Bento Grid Trend: Interactive Dashboards | https://ux.stackexchange.com/questions/149367/bento-grid-trend-interactive-dashboards | The structural critique: bentos must fill all space; remove one block and it breaks — the closed-set argument from the UX side | 2026-12-01 | Community (expert Q&A) |
| 15 | Synmek — Bento Design for Websites | https://synmek.com/bento-design-for-websites-benefits-intuitiveness-and-examples | Mobile stacking discipline ("the collapse must still tell the story") + three implementation rules | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #4–#5 were fetched/verified across this working session; #5's normative quote is verified verbatim through Ref 1.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/bento.css` | `L24–L49` | `:root` + dark scheme | Token block — gap/radius/row/cols, tile/ink/muted/border/ring/scrim, every value annotated with measured ratios and the gap-radius formula |
| 2 | `examples/bento.css` | `L52–L59` | `.bento` | **Reuse as-is** — container: `repeat(var(--bento-cols), minmax(0,1fr))` + shared `grid-auto-rows` |
| 3 | `examples/bento.css` | `L64–L84` | `.bento__cell` + footprints | **Reuse as-is** — the legal span family (hero/wide/tall/banner) + typography classes (no paragraphs in 1×1) |
| 4 | `examples/bento.css` | `L86–L104` | `.bento--named` + area claims | **Reuse as-is** — the ASCII areas map pattern with the visual-only reordering note |
| 5 | `examples/bento.css` | `L106–L127` | media cell + scrim | **Reuse as-is** — full-bleed media, gradient stand-in, measured 0.55 scrim caption |
| 6 | `examples/bento.css` | `L132–L138` | hover + `:focus-visible` | **Adapt** — scale-1.02 hover (motion-safe) + per-theme ring |
| 7 | `examples/bento.css` | `L141–L160` | three `@media` preference blocks | **Reuse as-is** — prefers-contrast, forced-colors, reduced-motion |
| 8 | `examples/bento.css` | `L162–L180` | breakpoint maps | **Reuse as-is** — tablet re-declared map; mobile `areas: none`, spans reset, rows auto |
| 9 | `examples/BentoGrid.tsx` | `L15–L43` | types + footprint map | **Adapt** — `BentoFootprint`/`BentoArea`/props with the reading-order law in the header |
| 10 | `examples/BentoGrid.tsx` | `L45–L90` | `BentoGrid`, `BentoCell` + usage doc | **Adapt** — semantic `as` defaults, named/span modes, rules list |
| 11 | `examples/index.html` | `L20–L53` | `.bento` + cells demo styles | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 12 | `examples/index.html` | `L100–L119` | tablet + mobile re-maps | **Adapt** — the two-breakpoint reflow exactly as specified |
| 13 | `examples/index.html` | `L133–L171` | section markup | **Adapt** — DOM authored in mobile reading order with the order comment + semantic cells |

| 14 | `examples/bento-grid.js` | `L14–L103` | createBentoGrid + createBentoCell / BentoGridElement + BentoCellElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (bento.css L52–L62 + L86–L104) — Reuse as-is */
.bento {
  display: grid;
  grid-template-columns: repeat(var(--bento-cols), minmax(0, 1fr));
  grid-auto-rows: var(--bento-row);   /* shared row unit — never content-driven */
  gap: var(--bento-gap);
}
.bento--named {
  grid-template-areas:
    "hero  hero  stat1 stat2"
    "hero  hero  media media"
    "quote quote media media";        /* rectangles only; DOM stays in reading order */
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit frameworks, page grid, spacing base, heading structure |
| `write_file` | Write | Create/extend `bento.css`, components, demo |
| `bash` (python) | Execute | Run contrast scripts (per-cell scrims); grep line refs; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast checker (WebAIM / axe / script) | External UI | Measure every text-over-media cell and theme pair |
| Keyboard (manual tab test) | External | MDN's verification: tab through the section at each breakpoint |
| `fetch_page` / `web_search` | Network (agent) | Re-verify spec quotes, MDN guidance, and pattern definitions before citing |

**Never:** use `grid-auto-flow: dense` in a section with interactive cells; use grid placement to change logical reading order; ship a text-over-media cell without a measured scrim; or leave an areas map whose rectangles don't validate.

## Guardrails & Constraints

- **Hard rule 1 — Reading order is law:** DOM order = mobile reading order = a correct reading sequence (1.3.2); maps reorder visually only; `dense` + interactive cells prohibited (spec-normative).
- **Hard rule 2 — Five qualifying properties or rename the pattern:** uneven footprints, one gap+radius system, shared row unit, size-as-importance, closed set — else build a card grid/masonry/dashboard instead.
- **Hard rule 3 — Grid math:** footprints from the legal family; exactly one hero; gap ∈ [radius/2, radius]; inner radius = outer − padding (floor 4 px); fixed rows relax to auto on mobile.
- **Hard rule 4 — One job per cell; no paragraphs in 1×1 tiles; ≈ 5–8 cells per section.**
- **Hard rule 5 — Per-cell measured contrast** for every text-over-media overlay (shipped scrim: 0.55 = 4.74:1 worst case; 0.45 fails).
- **Hard rule 6 — Semantics inside tiles:** real headings, alt text, aria-labels on data tiles; whole-cell links are single focus targets.
- **Hard rule 7 — Motion + theme consent:** hover-only micro-motion under `prefers-reduced-motion`; dark theme via token swap; contrast/forced-colors hatches on every component.
- **Hard rule 8 — The map must validate:** every area is a rectangle claimed exactly once; DOM count matches the map count.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I'll fix desktop gaps with `grid-auto-flow: dense`" | Dense back-fills holes with *later* DOM items, visually jumping them ahead of their reading position — the exact mismatch the spec prohibits and MDN warns about. Change a footprint instead; reserve dense (if ever) for non-interactive media walls. |
| "It's just visual reordering, screen readers will figure it out" | They will not: speech and Tab follow the DOM, spec-normatively ("non-conforming" to use placement for logical reordering). Tab through the section — the leap from top to bottom is the failure, and it fails WCAG 1.3.2/2.4.3. |
| "Same-size cards with rounded corners = bento" | A grid of identical rounded rectangles is "a card grid wearing a costume" (Setproduct). Without ≥ 2 footprints, size-as-hierarchy, and the shared row unit, it's a different pattern with different (simpler) CSS. |
| "I'll let content decide the row heights" | Content-driven heights break the shared row unit — the bottom edge stops being flat and tiles stop snapping. Fix rows with `grid-auto-rows` (or `aspect-ratio` everywhere, never mixed) and edit the copy to fit. |
| "The caption over the photo looks readable enough" | Per-cell contrast is a measurement, not a vibe: white text over white media with a 0.45 scrim measured 3.36:1 (fails); the shipped 0.55 scrim measures 4.74:1. Every media cell gets its own check against its own worst-case pixel. |
| "More tiles = more features shown = better" | Past ~8 cells the mosaic becomes noise and scannability dies; and every added footprint multiplies the rectangle-validation burden. Cut to the manifest's priorities; if everything is priority one, nothing is. |
| "This infinite feed should be a bento too" | A bento is a closed composition with a start and an end — an infinitely appending grid is a feed (Setproduct property #5, UX-SE critique). Feeds get card grids; the bento stays editorial. |

## Red Flags

Stop and reconsider if you see:

- **Tab order zig-zagging across the grid** — DOM order ≠ visual path; re-author the source, never fix with `tabindex`.
- **`grid-auto-flow: dense` in a section with links/buttons** — visual order has silently diverged from focus order; replace with planned spans.
- **An L-shaped area in any `grid-template-areas`** — the declaration is invalid and the layout silently falls apart; re-draw with rectangles.
- **Uneven gaps or mixed radii between cells** — the "one object" read is gone; enforce the two tokens.
- **Paragraphs inside 1×1 cells** — one job per cell; promote the tile or cut the copy.
- **Two hero (2×2) cells** — hierarchy is now a coin flip; demote one to wide.
- **Text over media with no measured scrim** — the most common bento contrast failure; measure per cell.
- **More cells than the map claims, or unclaimed area names** — map/DOM mismatch; validate count both ways.
- **Content appending infinitely into the section** — it's a feed now; switch patterns.
- **A bento used for narrative or compliance text** — wrong tool: linear content wants linear layout.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Tab test at every breakpoint: focus order matches the eye's reading path; no top-to-bottom leaps.
- [ ] DOM order equals mobile reading order; desktop reordering exists only inside `grid-template-areas` maps.
- [ ] Every area in every map is a rectangle, claimed exactly once; DOM count matches map count.
- [ ] Contrast re-run per theme and per media cell: ink ≥ 4.5:1, muted ≥ 4.5:1 (or ≥ 3:1 large), every scrim ≥ 4.5:1 against its cell's worst-case pixel.
- [ ] Mobile (≤ 640 px): rows are `auto`, no fixed-row clipping, cells stack in story order.
- [ ] Grid-math audit: one gap, one radius, one row unit; legal footprints only; exactly one hero; bottom edge flat.
- [ ] `prefers-reduced-motion`, `prefers-contrast: more`, `forced-colors`, and `prefers-color-scheme` each produce a correct state.
- [ ] Closed-set check: no infinite append path can inject cells into the bento.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: full screen-reader passes and OS-level High Contrast toggles — the tab-test protocol, forced-colors emulation, and the measured contrast table are the substitutes.)*

## See Also

- Related skill: `glassmorphism-ui` — bento tiles are the most common host for glass cells; combine with the blur-budget rule (≤ 2–3 glass tiles per grid).
- Related skill: `claymorphism-ui` — pastel clay tiles inside a bento frame (the setproduct cover shows exactly this hybrid).
- Related skill: `liquid-glass-ui` — Apple's keynote aesthetic pairs its material with bento composition; keep the functional-layer rule.
- Related skill: `neumorphism-ui` — soft-UI tiles work in bentos only with their boundary layer; contrast rules stack.
- Reference doc: `examples/bento.css` (tokens + maps + hatches), `examples/BentoGrid.tsx` (React components with the reading-order contract), `examples/index.html` (three-breakpoint showcase demo).
