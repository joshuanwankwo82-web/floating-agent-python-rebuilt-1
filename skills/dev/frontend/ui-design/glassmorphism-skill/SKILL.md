---
name: glassmorphism-ui
description: Implements frosted-glass (glassmorphism) UI surfaces in CSS with accessibility fallbacks, performance budgets, and real-world platform rules. Use when building translucent cards, overlays, navbars, modals, or hero panels, or when asked for "glass", "frosted", or "blurred background" effects. Triggers on: "glassmorphism", "frosted glass", "glass card", "backdrop-filter", "blur overlay UI". Do not use for flat/solid design systems, neumorphism, or long-form reading surfaces.
license: MIT
compatibility: Any web stack (vanilla CSS, Tailwind, React/Next, Vue, Svelte). Needs `backdrop-filter` for the effect (Chrome 76+, Edge 17+, Firefox 103+, Safari 9+ prefixed, Opera 64+, Samsung 12+); degrades via `@supports` fallback. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, glassmorphism, backdrop-filter, accessibility, performance]
  updated: "2026-12-01"
---

# Glassmorphism UI

## Overview

Glassmorphism is a UI style that simulates frosted glass by combining four CSS ingredients: `backdrop-filter: blur()`, a semi-transparent background fill, a thin translucent border, and a soft shadow, usually placed over a vivid, controlled background. The name was coined by Michal Malewicz (Hype4 Academy) in November 2020; the underlying look traces back to Windows Vista Aero (2007) and iOS 7 (2013), and is now a mainstream material language used by Apple (macOS Big Sur, Liquid Glass in iOS 26) and Microsoft (Fluent Acrylic/Mica). This skill produces a production-ready glass surface: design tokens, an enhanced-with-`@supports` component, WCAG-compliant text treatment, and accessibility/performance escape hatches. Success looks like: a glass pane that is readable over its **worst-case** background, renders in every target browser (frost optional, readability never optional), costs a bounded amount of GPU, and follows the same layer-discipline rules Apple and Microsoft enforce in their own systems.

## When to Use

Use this skill when:

- A user asks for "frosted glass", "glass card", "glassmorphism", "blur behind the navbar/modal", or a translucent overlay panel.
- Building surfaces that float above content: modals/dialogs, command palettes, context menus, sticky navigation bars, floating toolbars, players.
- Building hero sections, pricing cards, or dashboard widgets over a **vivid gradient, artwork, or media** the team controls (static or slow-moving, never dense user-generated content behind text glass).
- Designing a system that needs a "functional layer" look — controls and navigation visually separated from the content layer (Apple's Liquid Glass model, Microsoft's Acrylic-on-transient-surfaces model).

Do NOT use this skill when:

- The surface hosts **long-form reading** (articles, docs bodies, terms of text) — glass backgrounds measurably hurt reading performance and fail contrast testing over shifting content; use a solid surface instead.
- The page background is plain/flat (solid white, single flat color) — there is nothing behind the pane to blur, so glass reads as a washed-out gray box; use flat cards or elevation shadows.
- The product is clarity-critical (medical software, emergency tooling, dense data/finance grids) or the audience is concentrated on low-end devices — blur cost is highest exactly where GPU headroom is lowest (see Quality Standards → Performance).
- The request is for a **different** stylized-surface trend — use a neumorphism/claymorphism skill instead.
- A design lead must approve the visual language first (glass is a brand-level decision; implement only after sign-off).

## Verify With What the Project Has

- [ ] Read `package.json` (or equivalent) — is it plain CSS, Tailwind, CSS Modules, styled-components, or a component library? Reuse the project's token mechanism (CSS variables, Tailwind config, theme object) instead of inventing a parallel one.
- [ ] Search the codebase for existing `backdrop-filter` usage — if a glass token/recipe already exists, extend it; do not fork a second recipe.
- [ ] Check for an existing dark-mode mechanism (`prefers-color-scheme`, `data-theme`, `class="dark"`, next-themes) and wire glass tokens into it.
- [ ] Check `.browserslistrc` / `browserslist` in `package.json` / analytics for real browser targets — this decides whether the `-webkit-` prefix line is required and how heavy the fallback must be.
- [ ] Check existing accessibility conventions (scrim components, focus-ring tokens, contrast-check tooling) and reuse them.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Background treatment behind the glass | Yes | Gradient / image / media, must be vivid but **not busy** | `linear-gradient(135deg, #5b2ff7, #f107a3)` |
| Glass tokens | Yes | CSS custom properties | `--glass-blur: 14px; --glass-fill-alpha: 0.12` |
| Browser support targets | No | browserslist / analytics | `chrome >= 90, safari >= 14` |
| Text contrast plan | Yes | Scrim layer or high-alpha variant + font weight | `.glass__scrim { background: rgb(255 255 255 / 0.35) }` |
| Reduce-transparency behavior | No | Media query + solid fallback | `@media (prefers-reduced-transparency: reduce)` |

**Prerequisites:**

- [ ] A background with visual interest behind every glass pane (blur over a flat color is invisible and the fill just looks muddy).
- [ ] A contrast-checking step (WebAIM checker, DevTools color picker, or axe) available in the workflow.
- [ ] Agreement that glass is an **accent**, not a full-page foundation (cap: glass on ≤ 2–3 surface *types* per screen — see Guardrails).

## Outputs

| Output | Format | Location |
|---|---|---|
| Glass token block + component CSS | CSS (with `@supports`, variants, 4 accessibility media queries) | `glassmorphism-skill/examples/glass.css` |
| Framework component (optional) | React TSX | `glassmorphism-skill/examples/GlassCard.tsx` |
| Standalone visual demo | HTML (self-contained, opens anywhere) | `glassmorphism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`glass-card.js`) | `glassmorphism-skill/examples/glass-card.js` |
| Usage decisions | This skill file's rules | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Audit the surface's context:** Identify what sits *behind* the pane (gradient? scrolling content? video?) and what sits *on* it (text? controls?). Decide the variant: `subtle` (alpha ≈ 0.08) for decorative cards over rich art, `card` (≈ 0.15) for default content, `surface` (≈ 0.30–0.40) for anything carrying body text or navigation. Text-heavy or clarity-critical content never gets the lowest alpha.
2. **Step 2 — Tokenize, then build fallback-first:** Write all knobs as CSS custom properties. Author the near-opaque fallback background **before** the `@supports (backdrop-filter…)` enhancement block — the pane must be fully usable with blur disabled (old browsers, forced-colors, reduced transparency, low-end hardware). Always ship the paired `-webkit-backdrop-filter` declaration for Safari < 18.
3. **Step 3 — Apply the layer-discipline and performance rules:** Glass only on floating/transient/functional layers, never glass-on-glass, never a full-viewport blurred pane, blur 8–16 px (cap ≈ 20 px), one blur budget per screen (≤ 2–3 concurrent backdrop-filter surfaces), never animate `backdrop-filter` (animate `transform`/`opacity` only). Check no ancestor creates a **backdrop root** (see Loading, Errors & Edge Cases).
4. **Step 4 — Accessibility pass:** Add the scrim or raise alpha until text clears **4.5:1** (body) / **3:1** (large ≥ 24 px or ≥ 18.66 px bold) against the *worst-case* background position, add `:focus-visible` styling, and add the `prefers-reduced-transparency`, `prefers-contrast: more`, `forced-colors`, and `prefers-reduced-motion` blocks from `glass.css` L91–L120.
5. **Step 5 — Verify:** Run the Verification checklist at the bottom of this file.

## Architecture / Design Principles

### Principle 1 — Progressive enhancement: readable first, frosted second

**Prefer a near-opaque fallback enhanced by `@supports` over dropping translucency on every browser:**

```css
/* Good: fallback first, glass only where backdrop-filter exists */
.glass {
  background: rgb(255 255 255 / 0.92);          /* readable everywhere */
}
@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass {
    background: rgb(255 255 255 / 0.14);
    -webkit-backdrop-filter: blur(14px) saturate(160%);
    backdrop-filter: blur(14px) saturate(160%);
  }
}

/* Avoid: translucent fill with no fallback — Safari-less/old engines get
   washed-out, low-contrast mush, and IE/Opera Mini get unreadable panes */
.glass {
  background: rgba(255, 255, 255, 0.14);
  backdrop-filter: blur(14px);
}
```

Rationale: `backdrop-filter` reached Baseline "Newly available" only in **September 2024** (MDN), Opera Mini and IE never supported it, and Firefox only since 103 (Aug 2022). Support is broad but not universal — the *fallback* is what makes glass safe to ship.

### Principle 2 — Glass is a layer role, not a page-wide skin

Real-world systems converge on the same rule: glass marks the **functional layer** (controls, navigation, transient surfaces), and content stays on solid/standard materials. Apple's HIG explicitly says "Don't use Liquid Glass in the content layer," to apply it "sparingly," and to avoid stacking glass on glass; Windows 11 reserves translucent **Acrylic** for transient surfaces (menus, tooltips) and uses the *opaque, wallpaper-tinted* **Mica** for long-lived primary surfaces — and both materials are **disabled system-wide** when the user turns transparency off, battery saver is on, or hardware is low-end. Copy that discipline:

```css
/* Good: one translucent functional layer over an opaque content layer */
.navbar   { /* glass--surface */ }
.content  { background: var(--page-bg); }   /* solid, hosts the reading text */
dialog::backdrop { background: rgb(0 0 0 / 0.35); backdrop-filter: blur(8px); }

/* Avoid: glass on glass — hierarchy collapses into fog */
.glass-modal { backdrop-filter: blur(20px); }
.glass-modal .glass-toolbar { backdrop-filter: blur(20px); }  /* ❌ */
```

### Principle 3 — Control what is behind the glass

The single most common 2020-era failure: readability that depends on whatever happens to scroll under the pane. Contrast must hold against the **worst case** (dark image, saturated gradient, video frame), not the mockup. Use vivid but controlled backgrounds (static gradients, brand artwork), add a scrim or raise fill alpha behind text, and prefer heavier type weights over thin fonts on glass.

```css
/* Good: text scrim lifts contrast without killing the frost */
.glass__scrim { position: absolute; inset: 0; border-radius: inherit;
                background: rgb(255 255 255 / 0.35); }

/* Avoid: alpha 0.05 + thin white text over user-generated imagery —
   contrast becomes random as content scrolls (measured ~2:1 in the wild
   vs. the required 4.5:1) */
```

### Principle 4 — The recipe is four ingredients, tuned not stacked

Fill `rgba()` alpha **0.08–0.25** · blur **8–16 px** (+ `saturate(150–160%)` for the rich Apple-style tint) · border **1 px translucent** alpha 0.2–0.3 · soft outer shadow **plus** an `inset 0 1px 0 rgba(255,255,255,0.4)` top highlight that sells the glass edge. Radius 12–24 px — glass is rarely sharp. If a design asks for blur > 20 px, step the blur down and raise alpha instead: perceptual gain shrinks while GPU cost grows super-linearly.

## State Management / Data Handling

Glass state is **CSS-state, not app-state**. All visual state lives in custom properties so React/Vue/Svelte components never inline style values (this skill's TSX component only maps a `variant` prop to a class):

```tsx
// GlassCard.tsx — component state is a variant name, nothing more
const variantClass: Record<GlassVariant, string> = {
  subtle: 'glass--subtle',   // alpha 0.08 — decorative cards over rich art
  card:   'glass--card',     // alpha 0.15 — default
  surface:'glass--surface',  // alpha 0.30 — navbars & text-bearing panels
};
```

```css
/* Theme + state handled entirely in CSS */
[data-theme="dark"] { --glass-fill: 24 26 36; --glass-fill-alpha: 0.35; }
@media (prefers-reduced-transparency: reduce) { .glass { backdrop-filter: none; } }
.glass--interactive { transition: transform 200ms ease; }  /* NOT backdrop-filter */
```

**Rules:**

- Never put `opacity`, `filter`, `transform`-creating compositing hints, or `will-change: opacity` on the glass pane's *ancestor* chain at runtime — each one creates a **backdrop root** that silently clips what the pane's blur can see (most common "my blur vanished" bug in SPAs; MDN calls it "a common source of confusion when `backdrop-filter` appears to have no visible effect despite being correctly applied"). Animate entrance with the pane's own `transform`/`opacity`, or blur a dedicated backdrop `<div>` instead.
- Never animate/tween `backdrop-filter` or the blur radius — every frame forces a full backdrop re-sample. Interaction feedback = `transform` + `box-shadow` transitions.
- If the pane's visibility is app state (modal open, drawer open), mount/unmount it rather than tweening its blur in.

## Quality Standards

### Contrast (WCAG 2.2 SC 1.4.3 — hard gate)

Text over glass: **≥ 4.5:1** body text, **≥ 3:1** large text (≥ 18 pt / 24 px, or 14 pt bold ≈ 18.66 px). Ratios are thresholds — 4.49:1 fails, no rounding. Non-text UI (control borders, icons on glass) follows SC 1.4.11's 3:1 rule. Verify with a contrast checker against a screenshot of the pane over its **darkest** and **lightest** possible background state (including mid-scroll positions), not just the default.

```css
/* Escape hatch when contrast can't be guaranteed: raise the fill */
.glass--text-safe { --glass-fill-alpha: 0.40; }  /* 0.30–0.40 for body text */
```

### Performance (blur budget — hard gate)

`backdrop-filter` is a render-time image op: the browser keeps a separate GPU buffer for everything behind the pane and runs a blur kernel over it each composite (10–50+ pixel samples per pixel). Community measurements: a single static glass card is free (60 fps on mid-range Android), but **3+ blurred panes scrolling drop below 60 fps** on mid-range Android, and a full-viewport blurred layer is "the canonical mistake" (15–25 fps scroll loss on mid-range phones; a desktop app case measured 400–470 MB extra GPU memory and ~25 % GPU cost from one persistent blur). Budget: **≤ 2–3 concurrent backdrop-filter surfaces per screen, blur ≤ 16 px, no full-viewport panes, no animated blur** — and test on real mid-range Android, not just a dev MacBook.

### Focus visibility

Glass must not be the focus indicator. Every interactive glass element carries a high-opacity `:focus-visible` outline (see `glass.css` L82–L85): `outline: 3px solid rgb(59 130 246 / 0.9); outline-offset: 2px;`. Verify by tabbing through the surface.

## Responsive / Compatibility / Portability

- Browser support (caniuse, verified 2026-12-01): Chrome 76+, Edge 17+ (prefixed ≤ 18), Firefox 103+, Safari 9+ (**`-webkit-backdrop-filter` required until Safari 18**), Opera 64+, Samsung Internet 12+, iOS Safari 9+ prefixed. No IE, no Opera Mini. → Always ship the prefixed pair; the `@supports` fallback covers the rest.
- `prefers-reduced-transparency`: **partial** — Chrome/Edge 118+, Opera 104+, Samsung 25+; **not** Safari, not Firefox (flagged only). Wire the OS setting (Windows: Settings → Personalization → Colors → Transparency effects; macOS: Accessibility → Display → Reduce transparency; iOS: Accessibility → Display & Text Size → Reduce Transparency) but treat it as enhancement; the opaque `@supports` fallback is the true baseline.
- `backdrop-filter` behavior is identical across engines since Baseline 2024, but blur over large scroll areas still costs more on low-DPI mobile GPUs — re-test mobile after any layout change.
- Test at: **320 px, 768 px, 1024 px, 1440 px**. On ≤ 480 px widths shrink glass *padding* and *count*, not readability — small screens waste effect perception and have the least GPU headroom.
- Portability: the recipe is plain CSS with zero dependencies; the token block ports to Tailwind (`backdrop-blur-*`/`bg-white/10` utilities map 1:1 to `--glass-blur`/`--glass-fill-alpha`) and to any framework.

## Loading, Errors & Edge Cases

```css
/* Unsupported browser: the fallback IS the design — near-opaque, readable.
   Already handled by fallback-first + @supports (glass.css L38–L59).      */

/* Blur silently not rendering? Check the ancestor chain for backdrop roots:
   filter, opacity < 1, mask / mask-image / mask-border, clip-path,
   backdrop-filter, mix-blend-mode, will-change of any of these.
   Fix: remove the property from ancestors, or blur a dedicated fixed
   backdrop layer instead of the panel. */

/* Busy/uncontrolled background (photos, UGC, video): add a scrim, not blur */
.unsafe-bg .glass__scrim { background: rgb(0 0 0 / 0.35); }  /* dimming layer */

/* Forced-colors (Windows High Contrast): backgrounds are stripped anyway —
   keep a 1px CanvasText border so the surface still has an edge (L110–L115). */
```

**Rules:** loading skeletons and empty states keep the same glass recipe with placeholder shimmer on `transform`/`opacity` only; if content behind a pane changes while visible (carousel, video), re-verify contrast for the new states or lock the pane's `surface` variant; modal glass blurs via `dialog::backdrop` rather than a nested glass-on-glass toolbar.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Glassmorphism in user interfaces — Michał Malewicz, Hype4 Academy | https://hype4.academy/articles/design/glassmorphism-in-user-interfaces | Origin of the term + the 4 defining characteristics (transparency/blur, floating layers, vivid colors, light border) | 2026-12-01 | Official (author's site; later parts PRO-gated) |
| 2 | Same article, UX Collective mirror | https://uxdesign.cc/glassmorphism-in-user-interfaces-1f39bb1308c9 | Free intro + characteristic list; **Medium member-only after the intro — paywalled** | 2026-12-01 | Reputable (paywalled) |
| 3 | MDN — `backdrop-filter` | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/backdrop-filter | Canonical property docs; Baseline 2024 status; **backdrop-root list** (the #1 debugging rule) | 2026-12-01 | Official |
| 4 | caniuse — `css-backdrop-filter` | https://caniuse.com/css-backdrop-filter | Exact version matrix (Chrome 76+, Edge 17+, FF 103+, Safari 9+ prefixed, Opera 64+, Samsung 12+) | 2026-12-01 | Official |
| 5 | MDN — `prefers-reduced-transparency` | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-transparency | Accessibility media query syntax + real support state (Chrome/Edge 118+, no Safari/Firefox) + OS setting paths | 2026-12-01 | Official (marked Experimental/Limited) |
| 6 | W3C — Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | The 4.5:1 / 3:1 thresholds, large-text definition, no-rounding rule | 2026-12-01 | Official |
| 7 | Apple HIG — Materials (Liquid Glass & standard materials) | https://developer.apple.com/design/human-interface-guidelines/materials | Real-world layer rules: no glass in content layer, use sparingly, clear-variant conditions, 35 % dimming layer, respect reduce-transparency | 2026-12-01 | Official |
| 8 | Apple WWDC25 — "Meet Liquid Glass" | https://developer.apple.com/videos/play/wwdc2025/219/ | Adaptive legibility layers, "avoid glass on glass", dimming-layer guidance | 2026-12-01 | Official |
| 9 | Wikipedia — Fluent Design System | https://en.wikipedia.org/wiki/Fluent_Design_System | Microsoft Acrylic (transient surfaces) vs Mica (opaque primary); materials disabled on battery-saver/low-end | 2026-12-01 | Reputable (tertiary) |
| 10 | Hype4 — Glassmorphism CSS Generator | https://hype4.academy/tools/glassmorphism-generator | Original generator tool from the term's author; quick token tuning | 2026-12-01 | Official |
| 11 | ui.glass generator | https://ui.glass/generator/ | Alternative CSS glass generator | 2026-12-01 | Community |
| 12 | Smashing Magazine — CSS And Accessibility: Inclusion Through User Choice | https://www.smashingmagazine.com/2023/08/css-accessibility-inclusion-user-choice/ | Deep dive on `prefers-reduced-transparency` behavior + Firefox flag emulation | 2026-12-01 | Reputable |
| 13 | Social Animal — Glassmorphism UI: CSS, Performance, Pitfalls | https://socialanimal.dev/blog/glassmorphism-web-design-css/ | Frame-rate table (1 vs 3 vs 5 blurred panes), blur-radius guidance, alpha-bump fix | 2026-12-01 | Community |
| 14 | Clay — Why Everything Is Going Glassmorphism | https://clay.global/blog/glassmorphism-ui | Agency view: glass as accent, 8–16 px norm, Spotify's selective use, worst-case contrast testing | 2026-12-01 | Reputable (agency) |
| 15 | CSS-Tricks — `@media` almanac (user-preference features) | https://css-tricks.com/almanac/rules/m/media/ | Quick syntax reference for the four accessibility media queries | 2026-12-01 | Reputable |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Ref #2 is member-only beyond the intro; the free Hype4 version is Ref #1.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/glass.css` | `L13–L35` | `:root` / `[data-theme="dark"]` | Token block — every glass knob (fill, alpha, blur, saturation, border, radius, shadows, fallback fill) as CSS custom properties; dark theme = token override only |
| 2 | `examples/glass.css` | `L38–L59` | `.glass` + `@supports` | **Reuse as-is** — the canonical fallback-first glass recipe with paired `-webkit-` prefix |
| 3 | `examples/glass.css` | `L62–L73` | `.glass--subtle/-card/-surface`, `.glass__scrim` | **Adapt** — alpha variants + WCAG scrim pattern for text on glass |
| 4 | `examples/glass.css` | `L91–L120` | four `@media` blocks | **Reuse as-is** — reduced-transparency, prefers-contrast, forced-colors, reduced-motion escape hatches |
| 5 | `examples/GlassCard.tsx` | `L15–L46` | `GlassCardProps` / `GlassCard` | **Adapt** — typed React wrapper; variant mapping only, zero inline visual values |
| 6 | `examples/GlassCard.tsx` | `L51–L68` | usage doc comment | Rules: scrim for text, focus-visible, never create backdrop roots in ancestors |
| 7 | `examples/index.html` | `L27–L43` | `.glass` demo styles | **Do not copy — pattern only** — same recipe inlined for a dependency-free demo |
| 8 | `examples/index.html` | `L65–L71` | `dialog.glass::backdrop` | **Adapt** — modal-overlay glass via `::backdrop` (the idiomatic glass surface) |
| 9 | `examples/index.html` | `L80–L82` | `@media (max-width: 480px)` | Mobile adjustments: shrink padding/margins, keep readability |

| 10 | `examples/glass-card.js` | `L15–L98` | createGlassCard / GlassCardElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (glass.css L38–L59) — Reuse as-is */
.glass {
  background: rgb(var(--glass-fallback-fill) / var(--glass-fallback-alpha)); /* readable everywhere */
  border: 1px solid rgb(var(--glass-fill) / var(--glass-border-alpha));
  border-radius: var(--glass-radius);
  box-shadow: var(--glass-shadow), var(--glass-inset-highlight);
}
@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass {
    background: rgb(var(--glass-fill) / var(--glass-fill-alpha));
    -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(var(--glass-saturation));
    backdrop-filter: blur(var(--glass-blur)) saturate(var(--glass-saturation));
  }
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit existing tokens, dependencies, prior `backdrop-filter` usage before writing |
| `write_file` | Write | Create/extend `glass.css`, component files, demo page |
| `bash` | Execute | Grep line numbers for code refs; sanity-check syntax; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast checker (WebAIM / DevTools / axe) | External UI | Verify 4.5:1 / 3:1 against worst-case backgrounds |
| `fetch_page` / `web_search` | Network (agent) | Re-verify caniuse/MDN claims before citing in this doc |

**Never:** ship a glass surface whose fallback state (blur off) fails contrast; introduce `backdrop-filter` inside an animated ancestor chain; or edit project-wide theme files without reading them first.

## Guardrails & Constraints

- **Hard rule 1 — Fallback first:** no glass ships without a near-opaque `@supports`-gated fallback. The un-blurred state must be a finished design, not an accident.
- **Hard rule 2 — Contrast is non-negotiable:** 4.5:1 body / 3:1 large text against the worst-case background, verified with a checker. Text-bearing panes use `surface` alpha or a scrim.
- **Hard rule 3 — Blur budget:** ≤ 2–3 concurrent `backdrop-filter` surfaces per screen; blur 8–16 px (hard cap ≈ 20 px); never a full-viewport blurred pane; never animate `backdrop-filter`.
- **Hard rule 4 — Layer discipline:** glass on floating/transient/functional surfaces only; no glass on glass; content and reading surfaces stay on solid materials.
- **Hard rule 5 — Prefix pair:** every `backdrop-filter` ships with `-webkit-backdrop-filter` (Safari < 18) inside a combined `@supports` test.
- **Hard rule 6 — Ship all four accessibility media queries** (`prefers-reduced-transparency`, `prefers-contrast: more`, `forced-colors`, `prefers-reduced-motion`) with any glass component.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Can I use says ~97 % support — skip the fallback" | Support ≠ guaranteed: Opera Mini/IE never supported it, Firefox only since 2022, and the effect silently *fails* under backdrop roots. The opaque fallback is cheap (one declaration) and is also your reduced-transparency and low-end-device path. |
| "The blur will make the text readable" | Blur softens the background but contrast still collapses over dark/saturated regions — measured wild implementations sat near 2:1 against the required 4.5:1. Contrast comes from fill alpha + scrim + font weight, never from blur. |
| "I'll animate the blur on hover/scroll for a nice effect" | Animating `backdrop-filter` re-samples the backdrop every frame → guaranteed jank on mid-range devices. Animate `transform`/`opacity`/`box-shadow` only. |
| "It looked fine in the Figma mockup" | A mockup freezes one background. Real pages scroll UGC, gradients, and video under the pane — test contrast at the worst scroll position, then add the scrim. |
| "Apple uses glass everywhere, so I can too" | Apple restricts Liquid Glass to the functional layer, bans it in the content layer, adds 35 % dimming layers for legibility, and auto-disables materials on Reduce Transparency/low-end hardware. The look is selective; the discipline is what makes it work. |
| "Full-viewport hero blur looks premium" | That's the canonical performance mistake (15–25 fps scroll loss mid-range; hundreds of MB GPU memory in desktop apps). Keep panes bounded (e.g. ≤ 600×400 class) or blur a small strip. |

## Red Flags

Stop and reconsider if you see:

- **Blur that doesn't render** while the property is clearly applied → an ancestor is a backdrop root (`opacity < 1`, `filter`, `mask`, `clip-path`, `mix-blend-mode`, `will-change`, nested `backdrop-filter`). MDN flags this as the classic false-negative.
- **More than three glass panes on one screen**, or a blurred pane covering the viewport → blur budget blown; demote some surfaces to solid.
- **Glass behind body text / long-form reading** → move the text to a solid surface; glass is for functional/transient layers.
- **Thin (≤ 300 weight) white text at alpha ≤ 0.10 fill** over uncontrolled imagery → contrast will fail; raise alpha or add scrim before anything else ships.
- **Animated `backdrop-filter`, or glass inside a transforming/fading carousel/SPA transition** → backdrop-root + repaint storm; restructure the animation.
- **Glass panes stacked on glass panes** (modal toolbar inside a glass modal) → hierarchy fog; make the top layer a plain fill/vibrancy overlay instead.
- **No `-webkit-` prefix and `@supports (backdrop-filter…)` only** → pre-18 Safari renders translucent fill with *no* blur: washed out and low contrast.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Toggle blur off (devtools override / unsupported UA) → fallback is readable and complete; nothing depends on the frost.
- [ ] Contrast check passes at 4.5:1 (body) and 3:1 (large) for text over each glass surface, measured against the worst-case background state, not the default.
- [ ] `prefers-reduced-transparency: reduce`, `prefers-contrast: more`, `forced-colors: active`, and `prefers-reduced-motion: reduce` each produce a usable surface (DevTools rendering emulation).
- [ ] Keyboard-only pass: every interactive glass element shows its `:focus-visible` outline over both light and dark background regions.
- [ ] Performance spot-check on a mid-range Android or CPU-throttled desktop Chrome: scroll with all glass surfaces present, no sustained frame drops (target: steady 60 fps; investigate below ~50).
- [ ] No ancestor in the mount path sets `opacity < 1`, `filter`, `mask`, `clip-path`, `mix-blend-mode`, or relevant `will-change` on the glass pane's chain.
- [ ] Prefixed + unprefixed declarations present; `@supports` test covers both.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: real-device GPU frame profiling and OS-level Reduce Transparency toggles — these need hardware; the media-query emulation path above is the substitute.)*

## See Also

- Related skill: `liquid-glass-ios` — when the target is native iOS 26+/SwiftUI (`glassEffect`, GlassEffectContainer) instead of web CSS.
- Related skill: `neumorphism-ui` / `claymorphism-ui` — when the user asks for extruded-soft or puffy surfaces instead of translucency.
- Related skill: `wcag-contrast-audit` — dedicated contrast checking workflow for text over any non-solid background.
- Reference doc: `examples/glass.css` (tokens + recipe + media queries), `examples/GlassCard.tsx` (React wrapper), `examples/index.html` (open-in-browser demo with navbar, card, and `dialog::backdrop` modal).
