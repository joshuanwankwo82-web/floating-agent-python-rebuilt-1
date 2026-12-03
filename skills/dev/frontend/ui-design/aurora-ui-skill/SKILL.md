---
name: aurora-ui
description: Implements the Aurora UI — luminous multi-hue gradient fields (the "that Stripe look") behind calm content — built from stacked radial-gradient blooms + a blurred conic ribbon drifting on transform-only keyframes inside a slow hue-rotate sky, with grain overlay, glass panels carrying all text, and governed ambient motion. Use when asked for "aurora background", "aurora UI", "mesh gradient hero", "northern lights gradient", "glow gradient", or "Stripe-style gradient". Triggers on: "aurora", "luminous gradient", "glow backdrop". Do not use for content surfaces (tables, forms, long-form reading behind raw aurora), over light stages at full strength (aurora over white dies — ship the dawn variant), or without the worst-spot contrast patch and reduced-motion freeze.
license: MIT
compatibility: Pure CSS — `radial-gradient`/`conic-gradient` + `filter: blur()`/`saturate()` + `hue-rotate`, animated on transform only (compositor-safe; Baseline). `backdrop-filter` glass panels; `background-clip: text` gradient headlines behind a solid-fallback `@supports`. ~15 lines of vanilla JS for the pause toggle; zero dependencies, no canvas/WebGL needed.
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, aurora, mesh-gradient, conic-gradient, backdrop-filter, grain, stripe-look, wcag-1-4-3, wcag-2-3-3]
  updated: "2026-12-01"
---

# Aurora UI

## Overview

Aurora UI paints **luminous color fields behind calm content** — soft multi-hue gradients that read as northern lights, the look that flooded SaaS after **Stripe's 2020 landing page** shipped animated mesh gradients ("that Stripe look") and **Linear** made it an identity. The technique predates the web trend: mesh gradients existed in Illustrator for decades but CSS couldn't reproduce them until **stacked radial-gradient approximations**, Josh Comeau's gradient-animation writing, and **CSS Houdini `@property`** (animating custom properties — hence color stops) opened the door. By 2023 the trend matured: **slow won** — 8–12s+ cycles replaced the frantic early shifting. The recipe has a canon: a **mandatory dark base** (`#05010f` — "aurora over white dies"), **3–4 radial-gradient blooms** (indigo `#6366f1`, teal `#2dd4bf`, pink `#ec4899`, violet `#8b5cf6` — **capped at 4 hues or the blends muddy to brown**), and one motion layer — a **conic ribbon blurred `blur(80px) saturate(1.4)`** ("blur melts the stops; saturate keeps them from going gray") or oversized **blob layers** whose blur is applied **once** to a static gradient and then only **transform** animates ("never background-position — that repaints every frame"; the blurred texture rasterizes once and slides at 60fps — the performance contract), all wrapped in a **44s hue-rotate sky** that reads as weather, not strobe. A **grain overlay** (one SVG turbulence tile at 5%) kills the banding that betrays gradient renders. What makes this a skill rather than a template is the a11y core: **the worst-spot law** — gradients have uneven color distribution, so WCAG 1.4.3 is tested at the *lowest*-contrast spot under the text, never the average; the canon's `rgba(10,8,20,0.55)` glass panel passes white (6.91:1 over the teal bloom) but **fails muted body text (3.09:1)** — the measured patch is **alpha 0.70** (muted worst-case 4.76:1, white 10.65:1, even a white-hot core passes at 7.68:1). Text lives **on glass panels, never on the raw gradient**; aurora is an **accent backdrop, not a content surface** — never behind tables, forms, or long-form reading. And ambient drift is still motion: `prefers-reduced-motion` **freezes everything** (the static blooms ARE the flat design) and a visible **Pause-drift toggle** is the beyond-AAA user control (2.3.3). Success looks like: a sky that breathes slowly behind a headline nobody squints at — and a still, complete composition when the motion is off.

## When to Use

Use this skill when:

- A user asks for an "aurora background", "aurora UI", "mesh gradient hero", "northern lights gradient", "glow gradient", or the "Stripe/Linear look" — or shows a reference of luminous blurred color fields behind content.
- The surface is a **hero/showcase moment** — landing headers, product reveals, empty-state art — where the backdrop sets mood and all content sits on panels or the stable plane.
- Brand palettes can be expressed in **≤ 4 hues** with real dark/light variants (night + dawn).

Do NOT use this skill when:

- The backdrop would sit behind **tables, forms, or long-form reading** — aurora is an accent backdrop, not a content surface; those live on panels or plain sections.
- A **light stage** is required at full strength — aurora over white dies; ship the dawn variant (pastel blooms at 10–30% opacity) or choose another trend.
- The palette needs **more than 4 hues** — the blends muddy to brown; simplify or use flat surfaces.
- Motion can't be governed (no reduce fallback possible) or the product demands zero ambient animation.

## Verify With What the Project Has

- [ ] Read `package.json` — canvas/WebGL background libraries? Aurora is pure CSS here; do not add a shader for a gradient field. If a shader background exists, pick ONE engine per page.
- [ ] Check the stage: does the host section have a **dark base** (`background-color` fallback) under the blooms? The fallback IS the no-paint and reduced-motion state.
- [ ] Inventory text placement: every string over the aurora must sit on a panel or the stable plane — hunt for bare text on raw gradients.
- [ ] Check backdrop-filter usage: panels never animate `backdrop-filter` (the series law); count blur radii (multiple 70px+ blurs on one page need a budget).
- [ ] Check the motion story: `prefers-reduced-motion` freeze, a pause toggle if ambient drift ships, hue-rotate cycles ≥ 40s.
- [ ] Check hue count: > 4 hues (or heavy white cores) muddies the blend — consolidate before tuning anything else.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Stage base | Yes | Near-black `background-color` fallback | `#05010f` |
| Hue set | Yes | ≤ 4 aurora hues + alphas | indigo/teal/pink/violet at .55/.45/.40/.45 |
| Motion plan | Yes | Which layers drift + cycle lengths | blobs 20–34s, conic 18s, hue 44s |
| Text plan | Yes | Panel alpha measured at worst spot | rgba(10,8,20,**0.70**) |
| Accessible name | Yes | Stage region label | "Aurora hero" |

**Prerequisites:**

- [ ] The static bloom composition painted first (it IS the flat design).
- [ ] Worst-spot contrast computed: panel composite over the BRIGHTEST bloom (teal here) for every text token.
- [ ] DevTools reduced-motion + a mid-tier mobile device (blur cost) pass.

## Outputs

| Output | Format | Location |
|---|---|---|
| Tokens + stage/blooms/conic/grain/panel/headline/controls + dawn variant + escape hatches | CSS | `aurora-ui-skill/examples/aurora.css` |
| Stage component (blobs config, pause state, reduced-motion hook) + panel + headline | React TSX (`AuroraUI`) | `aurora-ui-skill/examples/AuroraUI.tsx` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`aurora.js`) | `aurora-ui-skill/examples/aurora.js` |
| Standalone visual demo (aurora hero + glass panels + form-on-panel + anatomy table) | HTML (self-contained) | `aurora-ui-skill/examples/index.html` |
| Absorbed reference sources | TSX (fetched) | `aurora-ui-skill/research/shader-background.tsx`, `research/text-shimmer.tsx` |
| Usage decisions + recipe + worst-spot table | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Paint the still sky:** dark base `background-color` + 3–4 radial blooms as `background-image` (static, never animated). This is the fallback, the no-JS state, and the reduced-motion design.
2. **Step 2 — Add the moving layers:** one `hue-rotate` sky wrapper; inside it, up to 3 blob layers (blur applied once, transform-only drift keyframes, staggered durations) and the conic ribbon (`blur(80px) saturate(1.4)`, 18s sweep). All `aria-hidden`, `pointer-events: none`.
3. **Step 3 — Measure the glass:** composite the panel color over the brightest bloom; raise alpha until EVERY text token passes at that worst spot (this session: 0.55 → **0.70**). Ship panel + border + backdrop-blur.
4. **Step 4 — Set the type:** headline as gradient text with a solid fallback color before `@supports (background-clip: text)`; body text only on panels; forms/tables live on panels, never on raw aurora.
5. **Step 5 — Govern the motion:** `prefers-reduced-motion: reduce` freezes sky/blobs/conic and clears the hue filter; a visible Pause-drift toggle (`aria-pressed`) flips `animation-play-state`; grain drops under `prefers-contrast: more`.
6. **Step 6 — Verify:** static composition reads complete with animation off; worst-spot contrast holds while the sky moves; blur cost sane on mobile (halve radii ≤ 640px); hue cycle ≥ 40s.

## Architecture / Design Principles

### Principle 1 — The dark base is mandatory; 4 hues is the ceiling

```css
.aur {
  background-color: var(--aur-stage);   /* #05010f — the fallback IS the design */
  background-image:
    radial-gradient(40% 50% at 20% 30%, var(--aur-indigo) 0%, transparent 70%),
    radial-gradient(45% 55% at 75% 25%, var(--aur-teal) 0%, transparent 70%),
    radial-gradient(50% 60% at 60% 75%, var(--aur-pink) 0%, transparent 70%),
    radial-gradient(40% 50% at 30% 80%, var(--aur-violet) 0%, transparent 70%);
}
```

Rationale (superdesign.dev's canon): the dark base is what makes aurora read as light in a night sky — "aurora over a light background dies" (the light theme ships as the *dawn* variant: pastel blooms at 10–30% opacity on a pale stage, blob blend flipped to `multiply`). The 4-hue cap is chemistry, not taste: more hues and the overlaps blend toward brown. The blooms are painted **once and never animated** — they are simultaneously the visual base, the paint-failure fallback, and the reduced-motion composition. Alphas sit at 0.40–0.55 over the dark base (the 10–30% guidance applies to the dawn variant).

### Principle 2 — Blur once, drift by transform (the performance contract)

```css
.aur__blob {
  filter: blur(var(--aur-blur));      /* rasterized ONCE */
  mix-blend-mode: screen;             /* light on dark */
  will-change: transform;
  animation: aur-drift-a var(--aur-drift) ease-in-out infinite alternate;
}
@keyframes aur-drift-a {
  from { transform: translate3d(-6%, -4%, 0) scale(1); }
  to   { transform: translate3d(9%, 6%, 0) scale(1.16); }
}
```

Rationale (CodeFronts' contract, verbatim): "blur is expensive, so it's applied once to a static gradient, and only transform animates — that's a compositor-only move, meaning the blurred texture is rasterized once and slid around at 60fps." Animating `background-position` repaints the gradient every frame; animating the `filter` re-runs the blur; both are banned. Three blobs at staggered durations (×1.0 / ×1.3 / ×0.8 of a 26s token) keep the field from reading as one rigid shape; the conic ribbon adds `saturate(1.4)` so the melted stops keep their color ("blur melts; saturate stops the gray"). The `hue-rotate` sky wrapper is the slowest layer (44s) — palette weather, never a strobe — and Houdini's `@property` is the upgrade path for animating the stops themselves.

### Principle 3 — The worst-spot law: text lives on measured glass

```css
.aur__panel {
  background: rgba(10, 8, 20, 0.70);  /* the measured patch (canon: 0.55) */
  -webkit-backdrop-filter: blur(14px);
  backdrop-filter: blur(14px);
}
```

Rationale (the gradient-a11y canon, verified across four sources): "gradients have uneven color distribution… WCAG requires you to test against the worst spot, not the best one" — for white text that's the lightest area under the content; the pass example is a dark overlay, the fail example is low-contrast text over a bright gradient region. This session's scan: the recipe's 0.55 panel passes white (6.91:1 over the teal bloom) but muted body text fails at **3.09:1**; at **0.70** every token passes (muted 4.76, white 10.65) and even a white-hot core composite passes (7.68:1). Panels never animate `backdrop-filter` (the series law); forms and tables ride panels too — "never put text directly on a live gradient."

### Principle 4 — Gradient headlines: clip:text over a real fallback

```css
.aur__headline { color: var(--aur-ink); }        /* readable without the clip */
@supports ((-webkit-background-clip: text) or (background-clip: text)) {
  .aur__headline {
    background-image: var(--aur-headline-grad);
    -webkit-background-clip: text; background-clip: text;
    color: transparent;
  }
}
```

Rationale (gradient-text canon): `color: transparent` without the clip and a fallback leaves *invisible text* — the fallback color is set first and the gradient only applies inside `@supports`. Every stop is measured on its own ("check each stop against the background… the lightest part failing means the letters there fail"): this session's dark stops read 12.38 / 7.58 / 7.79:1 on `#05010f`, the dawn stops 4.71–6.24:1 on the pale stage (4.05 worst on a washed pastel — compliant for large text, and headlines are large text by definition). Animated gradient text stops under reduced motion and never ships on long-form copy.

### Principle 5 — Governed ambient motion: freeze by default-able, pause by button

```css
@media (prefers-reduced-motion: reduce) {
  .aur__sky, .aur__blob, .aur__conic { animation: none !important; }
  .aur__sky { filter: none; }
}
.aur.is-paused .aur__sky,
.aur.is-paused .aur__blob,
.aur.is-paused .aur__conic { animation-play-state: paused; }
```

Rationale (2.3.3 canon): slow ambient drift is exactly the class of motion the reduced-motion setting exists to stop ("a continuously moving colour… is exactly the kind of ambient animation that setting exists to stop") — so the freeze is CSS-first and total (keyframes off, hue filter cleared), and the static blooms read as a finished composition, not a broken one. The visible Pause-drift toggle (`aria-pressed`, 44px, first control in the stage) is the beyond-AAA user control ("respect both OS preference and user toggle"); its label flips truthfully and a `aria-live` hint narrates the state. Grain drops under `prefers-contrast: more`; `forced-colors` strips the art entirely and keeps Canvas/CanvasText panels.

## State Management / Data Handling

Aurora state is one boolean (drifting) plus one media query — the sky itself is stateless CSS:

```tsx
const reduced = usePrefersReducedMotion();
const [userPaused, setUserPaused] = useState(false);
const drifting = !reduced && !userPaused;     // ONE derived flag drives everything
<section className={`aur${drifting ? '' : ' is-paused'}`} aria-label={label}>
```

**Rules:**

- No per-frame JS: every moving layer is a CSS keyframe; the engine only flips `is-paused`. The `aria-live` hint narrates drift state changes for screen readers.
- The reduced-motion preference is live state (the hook listens to `change`): flipping the OS setting mid-session freezes the sky and the toggle label follows.
- Blob geometry (positions, sizes, drift params) is declarative data (`blobs` prop / data attributes), never imperative style writes — re-render replaces the layer list cleanly.
- The toggle state is user-owned: the OS freeze overrides it but never un-pauses on the user's behalf beyond that (no auto-restart after an explicit pause).
- No layout reads in the hot path — nothing here measures; the CSS paints.

## Quality Standards

### The worst-spot gate (SC 1.4.3 — this trend's structural law)

Composite every text-bearing surface over the BRIGHTEST bloom region (teal here) and measure every token at that composite — not the average, not the dark corner. This session's table: white on the 0.70 panel over teal = **10.65:1**; muted = **4.76:1** (the 0.55 canon failed this at 3.09); even the white-hot-core composite passes at 7.68:1. The gate is verified with the sky *animating* — the worst spot is positional, and blooms drift.

### The accent-backdrop gate

Aurora appears behind heroes and showcase moments only; tables, forms, and long-form reading sit on panels or plain sections. Screen-reader output: the sky contributes nothing (all layers `aria-hidden`, `pointer-events: none`); focus never lands on art; the pause toggle is the first control in the stage.

### Contrast — the measured night palette (both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#f4f5fa` on stage `#05010f` | **18.95:1** | AAA |
| muted `#a7acc9` on stage / on worst-case panel | **9.22 / 4.76:1** | AA+ ✓ |
| focus ring `#ffd166` on stage | **14.31:1** | ✓ |
| white on action `#3d5af1` (+ boundary vs stage) | **5.34:1 (3.86:1)** | ✓ both tests |
| **canon panel 0.55: muted over teal composite** | **3.09:1** | **banned (body) — the near-miss trap** |
| patched panel 0.70: white / muted over teal composite | **10.65 / 4.76:1** | ✓ (white-hot core: 7.68 ✓) |
| headline stops (`#7dd3fc` / `#a78bfa` / `#f472b6`) on stage | **12.38 / 7.58 / 7.79:1** | ✓ (large text) |
| dawn: ink `#14161f` on stage `#eef0f8`; white panel 0.78 worst | **15.85 / 16.6+:1** | AAA |
| dawn: headline stops (`#0e7490` / `#6d28d9` / `#be185d`) | **4.71–6.24:1** (4.05 washed worst) | ✓ large text |
| dawn: muted `#4d5366` / focus `#8a5a00` | **6.72 / 5.21:1** | ✓ |
| bloom boundaries vs stage (teal/pink/violet/indigo) | **11.09 / 5.85 / 4.87 / 4.62:1** | decor ✓ |

### Motion & performance integrity (the engine gate)

Blur applied once per layer (never animated); drift is transform-only; hue cycle ≥ 40s; `prefers-reduced-motion` freezes everything (bloom composition remains); pause toggle present and truthful; blur radii halved ≤ 640px; ≤ 4 hues; grain is one tile, never animated.

## Responsive / Compatibility / Portability

- The recipe is Baseline CSS everywhere: gradients, `filter: blur()`, `hue-rotate`, transform keyframes; `backdrop-filter` needs the standard guard (panels degrade to higher-alpha solid fills — the 0.70 alpha alone still passes the worst-spot gate).
- `background-clip: text` is the one gated feature (`@supports` + WebKit prefix + solid fallback).
- Blur is the cost center: 3 blobs at 70px + one 80px conic is the desktop budget; ≤ 640px halves it (48px conic, larger-but-fewer-effective blobs). Dawn variant uses 56–64px.
- The stage uses `100svh` (mobile toolbar stability); `overflow: clip` keeps the oversized layers inside.
- Test at **320 px (blur budget), 768 px, 1024 px, 1440 px** + reduced-motion (still sky) + forced-colors (art stripped, panels solid) + a mid-tier phone (blur frame cost). Portability: `createAuroraStage`/`<aurora-stage>` mount the moving layers onto any element whose CSS already paints the base; Vue/Svelte wrap the same tag; React uses `AuroraUI.tsx`.

## Loading, Errors & Edge Cases

**Rules:** the `background-color` fallback is the no-paint state — if every gradient/filter fails, the stage is a readable dark surface with intact panels (never transparent-over-white); if the SVG grain fails to load, nothing breaks (it's a data URI and decorative); the pause state survives theme flips (`.is-paused` is theme-independent); reduced-motion flips mid-session freeze instantly (the `change` listener clears the hue filter too — a frozen hue-rotate at 200° would tint the whole design); `forced-colors` removes blobs/conic/grain and solid-ifies panels (the Canvas stage + CanvasText text is the accessible skeleton); on resize, blob `vmax` sizing self-corrects (no JS); multiple aurora stages on one page share tokens but budget their blurs (two full heroes at 70px blur is a mid-tier-phone jank generator — demote the second to static blooms).

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | DESIGN.md Library — Aurora UI | https://designmd.app/library/aurora-ui/ | **The history + spec**: Stripe 2020 mesh gradients → "that Stripe look"; Illustrator mesh lineage; Comeau; Houdini @property; 2023 maturity (8–12s cycles won); tokens/typography/layout spec | 2026-12-01 | Community (style library) |
| 2 | Aergos Glossary — Aurora Gradients | https://www.aergos.ai/glossary/aurora-gradients | The definition + Stripe/Linear popularization; "richness without competing for content"; anti-generic guidance (custom hues, considered motion) | 2026-12-01 | Community (glossary) |
| 3 | superdesign.dev — Aurora UI: The CSS Gradient Recipe | https://superdesign.dev/styles/aurora | **The recipe canon**: mandatory dark base #05010f; 4-hue cap ("muddies to brown"); conic + blur(80px) saturate(1.4) ("blur melts; saturate stops the gray"); text on panels; reduce fallback; accent-backdrop-not-content-surface rule | 2026-12-01 | Community (style library) |
| 4 | Empire UI — Aurora Gradient CSS: Three Ways | https://empire-ui.com/blog/aurora-gradient-css | The three construction paths (animated conic / stacked radials + blur / hue rotation) with code; the conic-spin 8s baseline; aurora-card composition (gradient border wrapper + glass) | 2026-12-01 | Community |
| 5 | Empire UI — Aurora Card Component in React | https://empire-ui.com/blog/aurora-card-react | Blob config pattern (rgba alphas .4–.6, sizes, positions); gradient-border 1px wrapper trick; aurora + glassmorphism pairing history | 2026-12-01 | Community |
| 6 | CodeFronts — Aurora Borealis Glow Background | https://codefronts.com/motion/css-background-animations/aurora-borealis-background-animation/ | The ribbon anatomy: conic + mask fade + blur(38px) + screen blend + drift/breathe/wave triple animation + ridge foreground + oklch masks | 2026-12-01 | Community (snippet library) |
| 7 | CodeFronts — Aurora Gradient Background Blockquote | https://codefronts.com/snippets/css-blockquotes/aurora-drift/ | **The performance contract**: "blur applied once to a static gradient, transform animates — compositor-only, rasterized once, slid at 60fps"; hue-rotate wrapper 44s; glass quote panel; reduce freeze as "designed still" | 2026-12-01 | Community (snippet library) |
| 8 | Colorion Kinetics — Aurora Drift | https://kinetics.colorion.co/effects/aurora-drift | The minimal 3-blob ::before recipe (inset -40%, blur 16px, 12s alternate) + React wrapper; color-mix variant | 2026-12-01 | Community |
| 9 | ColorPick — Gradient Design Guide 2026 | https://colorpick.app/blog/gradient-design-guide | Mesh-gradient definition; aurora characteristics (overlapping layers, 10–30% opacity blends, cool palettes); mesh needs SVG/canvas, CSS approximates with radials | 2026-12-01 | Community |
| 10 | Instant Gradient — Making Gradient Backgrounds Accessible | https://instantgradient.com/blog/accessible_gradient_guide | **The worst-spot law**: "test the lowest contrast area under the text, not the average"; 30–40% black overlay; dark-palette guidance; mesh = decoration not content surface; checklist incl. fallback background-color | 2026-12-01 | Community |
| 11 | Instant Gradient — Colorful Gradient Backgrounds | https://instantgradient.com/blog/colorful-gradient-backgrounds-accessible-performant-practica | WCAG formula framing; palette pairs for light text; 8–12% overlay stabilization; "animate opacity and transform on layered pseudo-elements"; avoid large-blur repaint animations | 2026-12-01 | Community |
| 12 | Acquia — Text over images/gradients minimum contrast | https://docs.acquia.com/web-governance/does-text-over-images-or-background-have-minimum-contrast | The 1.4.3 governance view: 4.5:1 over gradients; pass = dark overlay, fail = low-contrast text on bright regions; DevTools sampling workflow | 2026-12-01 | Reputable (vendor docs) |
| 13 | GradientDeck — Gradient text in CSS that stays readable | https://gradientdeck.com/blog/gradient-text-css | **The gradient-text canon**: fallback color before @supports; per-stop contrast (7.31–11.91:1 stops on near-black); ::selection; don't animate background-position on big headlines; reduce kills it | 2026-12-01 | Community |
| 14 | The Plus Addons — Gradient Text in WordPress | https://theplusaddons.com/blog/gradient-text-css/ | MDN quotes on gradient-text contrast + image-failure fallback; background-clip:text recipe + animated background-size variant; reduce block "not optional" | 2026-12-01 | Community (vendor) |
| 15 | starc007/ui-components — motion directory (shader-background.tsx) | https://github.com/starc007/ui-components/tree/main/components/motion | **The implementation corpus (user-directed)**: `shader-background.tsx` + `text-shimmer.tsx` fetched into `research/` — the animated-background + luminous-text companions from the same corpus | 2026-12-01 | Community (open-source, fetched) |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Ref #15's files fetched raw this session and saved to `research/`; the rest search-verified with content captured above.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/aurora.css` | `L40–L57` | `:root` tokens | **Reuse as-is** — the 4-hue palette + panel alpha + drift durations, measurements inline |
| 2 | `examples/aurora.css` | `L59–L77` | dawn scheme | **Reuse as-is** — pastel blooms (10–30%), multiply blend, re-measured rungs |
| 3 | `examples/aurora.css` | `L82–L94` | the stage | **Reuse as-is** — dark base + static blooms (fallback + flat design) |
| 4 | `examples/aurora.css` | `L95–L158` | moving layers | **Reuse as-is** — sky wrapper, blobs (blur-once), conic ribbon, drift/sweep/hue keyframes |
| 5 | `examples/aurora.css` | `L161–L168` | grain | **Reuse as-is** — the SVG turbulence tile, 5% overlay |
| 6 | `examples/aurora.css` | `L174–L186` | glass panel | **Reuse as-is** — the worst-spot patch (0.70) + backdrop-blur |
| 7 | `examples/aurora.css` | `L189–L205` | gradient headline | **Reuse as-is** — fallback-first `@supports` clip:text |
| 8 | `examples/aurora.css` | `L208–L237` | content plane + controls | **Reuse as-is** — z-layering, 44px toggle, live hint |
| 9 | `examples/aurora.css` | `L238–L250` | fields | **Reuse as-is** — form-on-panel (the canon law, shown) |
| 10 | `examples/aurora.css` | `L253–L257` | pause state | **Reuse as-is** — `animation-play-state` governor |
| 11 | `examples/aurora.css` | `L260–L291` | focus + escapes + mobile | **Reuse as-is** — measured ring, reduce freeze, contrast/forced-colors, blur budget |
| 12 | `examples/AuroraUI.tsx` | `L1–L30` | doctrine header | **Reuse as-is** — the law documented where it's implemented |
| 13 | `examples/AuroraUI.tsx` | `L32–L54` | blob types + motion hook | **Reuse as-is** — canon blob config + live reduced-motion |
| 14 | `examples/AuroraUI.tsx` | `L56–L67` | props contract | **Adapt** — blobs/conic/grain/label |
| 15 | `examples/AuroraUI.tsx` | `L69–L124` | `AuroraStage` | **Adapt** — layer assembly, derived `drifting` flag, pause toggle + live hint |
| 16 | `examples/AuroraUI.tsx` | `L127–L136` | `AuroraPanel` | **Adapt** — the worst-spot surface |
| 17 | `examples/AuroraUI.tsx` | `L138–L152` | `AuroraHeadline` + doc | **Adapt** — clip:text with fallback |
| 18 | `examples/AuroraUI.tsx` | `L155–L167` | usage doc | **Adapt** — the rules comment |
| 19 | `examples/aurora.js` | `L1–L13` | doctrine header | **Reuse as-is** — framework map + CSS-first note |
| 20 | `examples/aurora.js` | `L25–L105` | `createAuroraStage` | **Adapt** — sky/blob/conic/grain assembly, content-plane capture, toggle + live reduce sync |
| 21 | `examples/aurora.js` | `L108–L117` | `initAurora` | **Adapt** — `data-aurora` auto-init |
| 22 | `examples/aurora.js` | `L118–L144` | Web Components | **Adapt** — `<aurora-stage>` + `<aurora-panel>`, paused property |
| 23 | `examples/aurora.js` | `L146–L158` | usage doc | **Adapt** — plain-HTML snippet |
| 24 | `examples/index.html` | `L7–L191` | inline CSS | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 25 | `examples/index.html` | `L193–L256` | markup | **Adapt** — hero stage, glass panels, form-on-panel, anatomy table |
| 26 | `examples/index.html` | `L258–L283` | drift governor | **Adapt** — toggle + reduce sync (state flips a class only) |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (aurora.css L174–L186 + L253–L257) — Reuse as-is */
.aur__panel {
  background: rgba(10, 8, 20, 0.70);   /* worst-spot patch: muted 4.76:1 over teal */
  -webkit-backdrop-filter: blur(14px);
  backdrop-filter: blur(14px);          /* never animated — the panel never moves */
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 18px;
}
.aur.is-paused .aur__sky,
.aur.is-paused .aur__blob,
.aur.is-paused .aur__conic { animation-play-state: paused; }  /* 2.3.3 control */
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Text-placement audit (bare text on gradients), blur-cost inventory |
| `write_file` | Write | Create/extend `aurora.css`, engines, demo |
| `bash` (python/curl) | Execute + network | Worst-spot composite contrast scripts; grep audits; fetching reference sources (raw.githubusercontent) into `research/`; **must never** delete files, install packages, or touch anything outside the skill folder |
| Keyboard (manual) | External | Toggle operability, panel focus pass |
| DevTools Rendering panel | External UI | `prefers-reduced-motion` + `prefers-contrast` emulation, paint-stats for blur cost |
| `fetch_page` / `web_search` | Network (agent) | Re-verify the recipe canon, worst-spot law, and gradient-text rules before citing |

**Never:** put text directly on the raw aurora (panels only); use the unpatched 0.55 panel alpha without re-measuring YOUR blooms; exceed 4 hues; animate `filter`, `background-position`, or `backdrop-filter`; ship drift without the reduce freeze; run hue cycles below ~40s; place aurora behind tables/forms/long-form reading; use white-hot blob cores behind text panels without re-running the worst-spot math.

## Guardrails & Constraints

- **Hard rule 1 — The dark-base gate:** the stage always carries a solid `background-color` fallback that reads complete without any gradient/filter (it IS the reduced-motion and no-paint state).
- **Hard rule 2 — The worst-spot gate:** every text token measured against the panel-over-brightest-bloom composite; this session's patch is panel alpha **0.70** (the canon's 0.55 failed muted text at 3.09:1).
- **Hard rule 3 — The hue cap:** ≤ 4 aurora hues (indigo/teal/pink/violet canon); more muddies to brown.
- **Hard rule 4 — The performance contract:** blur applied once per layer; drift is transform-only keyframes; `hue-rotate` is the slowest layer (≥ 40s); `backdrop-filter` never animates.
- **Hard rule 5 — The accent-backdrop gate:** aurora decorates heroes/showcases only — tables, forms, and long-form reading live on panels or plain sections.
- **Hard rule 6 — The motion law:** `prefers-reduced-motion` freezes sky/blobs/conic and clears the hue filter; a visible Pause-drift toggle (`aria-pressed`) ships whenever drift does; grain drops under contrast-more; forced-colors strips the art.
- **Hard rule 7 — The fallback-first type law:** gradient headlines set a solid readable color BEFORE the `@supports` clip; every stop measured (large-text threshold for headlines).
- **Hard rule 8 — Measured surfaces:** both themes' ink/muted/panel-composite/focus/action/stop pairs measured; the table ships in SKILL.md.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The gradient looks fine with white text everywhere" | You tested the best spot. Gradients have uneven color distribution — WCAG is tested at the worst spot under the text (the teal bloom here), where the canon's own panel alpha fails body text at 3.09:1. Measure the composite, patch the alpha, ship the table. |
| "Aurora over white will look fresh and light" | The canon is blunt: aurora over a light background dies. Light themes ship the dawn variant — pastel blooms at 10–30% opacity, multiply blend — or a different trend. |
| "More hues = richer sky" | Past four hues the overlaps blend toward brown. The 4-hue cap is what keeps aurora luminous instead of muddy. |
| "I'll animate the gradient itself for smoothness" | Repaint every frame: animating `background-position` or `filter` re-renders the gradient/blur per frame. Blur once, then animate transform only — the texture rasterizes once and slides at 60fps. |
| "The drift is so slow it doesn't need a freeze" | Slow ambient motion is exactly what `prefers-reduced-motion` exists for ("a continuously moving colour is exactly the kind of ambient animation that setting exists to stop") — and 2.3.3 covers interaction-triggered motion. Freeze completely; add the pause toggle. |
| "Gradient text is just `color: transparent` + clip" | Without the fallback color and `@supports` guard, unsupported browsers render invisible text. Fallback first, clip second, every stop measured — and never on body copy. |
| "The grain is a detail I'll add later" | Grain is what hides the banding that betrays gradient renders on cheap panels — one SVG tile at 5% opacity. It's five lines; ship it with the sky. |

## Red Flags

Stop and reconsider if you see:

- **Bare text sitting directly on the aurora** — the accent-backdrop violation; move it to a panel.
- **A light background under full-strength blooms** — the dead aurora; ship the dawn variant.
- **Panel alpha ≤ 0.55 without a worst-spot measurement** — the measured trap; body text fails over the teal bloom.
- **`animation` on `filter`, `background-position`, or `backdrop-filter`** — the repaint contract broken; blur once, transform only.
- **More than 4 hues or white-hot cores behind text** — muddy blends and a failed worst spot.
- **A hue cycle under ~40s** — weather becomes strobe.
- **No reduce freeze or no pause toggle** — the 2.3.3 law skipped.
- **`color: transparent` headline without a solid fallback** — invisible text on unsupported browsers.
- **Aurora behind tables/forms/long-form reading** — content-surface misuse.
- **Multiple full heroes at 70px blur on one page** — the mobile jank budget blown; demote the second to static blooms.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Worst-spot test: panel composite over the brightest bloom measured for every text token, with the sky ANIMATING (blobs drift through the worst position).
- [ ] Flat test: reduced motion = completely still sky (keyframes off, hue filter cleared) and the bloom composition reads as a finished design.
- [ ] Pause test: the toggle flips `aria-pressed`, freezes every layer via `animation-play-state`, and the live hint narrates truthfully.
- [ ] Fallback test: gradients/filters/backdrop-filter unavailable — stage is a readable dark surface, panels solid, headline solid ink.
- [ ] Perf test: blur applied once per layer (inspect paint stats); drift is transform-only; ≤ 640px halves blur radii; hue cycle ≥ 40s.
- [ ] Content test: tables/forms/long-form live on panels or plain sections; sky layers `aria-hidden` + `pointer-events: none`; focus never lands on art.
- [ ] Contrast re-run both themes (stage, panel composites, headline stops, focus, action).
- [ ] Grain test: one tile, ~5% opacity, never animated, dropped under contrast-more.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: real device blur-cost profiling and vestibular user testing — DevTools paint stats, the CPU-throttle pass, and the gates above are the substitutes.)*

## See Also

- Related skill: `glassmorphism` — the panel sibling: the aurora glass surface shares its `backdrop-filter` discipline and scrim-contrast doctrine (never animate the blur).
- Related skill: `liquid-glass` — the material sibling: aurora fields are the classic backdrop under liquid-glass surfaces; its `@supports` gating and displacement cautions apply.
- Related skill: `maximalism-ui` — the motion-law sibling: its 2.2.2 pause doctrine and this skill's 2.3.3 freeze/pause are the same governance applied to ambient vs autonomous motion.
- Related skill: `spatial-ui` — the atmosphere sibling: aurora skies read as depth layers; its perspective/stacking caveats govern combining the two.
- Related skill: `parallax-scrolling` — the scroll-linked sibling: aurora blooms can drift on `view()` timelines there — the same blur-once/transform-only contract.
- Reference sources: `research/shader-background.tsx` (the animated-background companion, fetched), `research/text-shimmer.tsx` (luminous-text companion).
- Reference doc: `examples/aurora.css`, `examples/AuroraUI.tsx` (stage/panel/headline), `examples/aurora.js` (universal ports), `examples/index.html` (aurora hero + anatomy demo).
