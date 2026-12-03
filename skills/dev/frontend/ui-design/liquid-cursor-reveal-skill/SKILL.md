---
name: liquid-cursor-reveal-ui
description: Implements the Liquid Cursor Reveal — a feathered, lagging mask that trails the pointer and reveals an aligned "liquid twin" of the content beneath, with velocity-stretched ellipse, optional goo-metaball trail, keyboard sweep control, and full pointer-independence. Use when asked for "liquid cursor reveal", "cursor reveal effect", "mask follows mouse", "spotlight reveal", "flashlight effect", "gooey cursor", or "hover to reveal". Triggers on: "liquid cursor", "cursor mask reveal", "mouse reveal", "x-ray reveal". Do not use when the reveal layer would carry the only copy of content (the base layer must stay complete), for essential content discovery flows, or on touch-only surfaces without a sweep fallback.
license: MIT
compatibility: CSS `mask-image` (radial-gradient with CSS custom properties) — Baseline; a `requestAnimationFrame` lerp follower (~80 lines vanilla JS, no dependencies). The goo trail variant uses one SVG filter (`feGaussianBlur` + `feColorMatrix` + `feComposite` + `feMorphology`). No WebGL, no animation libraries. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, liquid-cursor-reveal, mask-image, cursor-effects, spotlight-reveal, gooey-effect, svg-filters, wcag-1-4-13, wcag-2-1-1]
  updated: "2026-12-01"
---

# Liquid Cursor Reveal UI

## Overview

The liquid cursor reveal stacks an aligned **liquid twin** of the content above a visible base layer, hidden behind a feathered elliptical mask whose position, size, and *shape* follow the pointer: the mask **lags** (a `requestAnimationFrame` lerp gives it mass), **stretches along cursor velocity** (the ellipse's rx grows while ry shrinks as you move fast — the Framer-marketplace "Liquid Cursor Reveal" feature set: "magnetic liquid mask that stretches with cursor velocity", glassmorphism cursor ring, parallax drift on base and reveal layers), and **collapses on exit**. The lineage runs from hard-edged **spotlight/flashlight reveals** (`clip-path: circle(75px at var(--x) var(--y))` with an `aria-hidden` duplicate layer and a keyboard-functional base link — the FreeFrontend canon) through the **SVG goo effect** (blur the alpha, threshold it back: `feGaussianBlur` + `feColorMatrix` `18 -7` — CSS-Tricks' classic, refined by the starc007 `liquid.tsx` construction: `intercept = 0.5 − contrast × 5/12`, filter region padded `blur × 3`, feMorphology edge highlight, DOM item and SVG silhouette synced **on the same frame**) to today's premium variants — feathered `mask-image` radial gradients with 6-stop falloff (the MengTo canon), goo metaball trail cursors that stretch and melt, turbulence-displaced edges (Codrops' `feTurbulence` + `feDisplacementMap`). What makes this a skill rather than a Codepen is its a11y core: **the reveal layer is decorative duplication — `aria-hidden`, `pointer-events: none`, never focusable — while the BASE layer carries the semantics and stays complete without the effect** (a reveal that hides the only copy of content from keyboard/screen-reader users is a hard fail). Pointer-only discovery is banned (SC 2.1.1): a visible **sweep control** runs the mask for keyboard users and touch gets tap-to-sweep. Hover-triggered reveal is "content on hover" (SC 1.4.13): transient, dismissible, nothing obscured — so the mask collapses on pointer exit **and window blur** (never leave a stale spotlight). And the follower is **gated**: `enabled = hover-capable && !reduced-motion` (the `magnetic.tsx` guard — touch fires phantom hovers), with reduced motion meaning no lag, no stretch, no trail. Success looks like: a headline that turns liquid under the pointer and back to calm when it leaves — while the plain text underneath always carried the full message for everyone.

## When to Use

Use this skill when:

- A user asks for a "liquid cursor reveal", "cursor reveal", "mask follows mouse", "spotlight/flashlight reveal", "x-ray effect", or "gooey cursor" — or shows a reference of content that changes treatment inside a blob trailing the pointer.
- The content is **decorative duplication** — a headline that swaps muted→bright treatment, an image that gains color/texture beneath an aligned twin, before/after x-ray views — where the base layer alone is complete and readable.
- A hero or portfolio moment needs playful pointer feedback without hiding or gating any content.

Do NOT use this skill when:

- The reveal layer would carry **the only copy** of content (hidden navigation, primary text, forms) — pointer-only discovery is an SC 2.1.1 failure; duplicate it or redesign.
- The effect obscures or replaces content rather than decorating it — SC 1.4.13 requires the base stay usable while the reveal shows.
- The surface is touch-only with no sweep fallback — there is no cursor to follow; tap-to-sweep must exist.
- Fine pointer tracking matters for **accuracy** tasks (color pickers, sliders) — a lagging mask fights precision; this is showcase feedback, not a control.

## Verify With What the Project Has

- [ ] Read `package.json` — animation libs (motion/react, GSAP)? The follower is one rAF lerp; do not add a library for it. If `motion/react` exists, its springs may replace the lerp — route through ONE follower, never two.
- [ ] Check the hosting context: the mask repaints every frame (`will-change: mask-image`); `contain: paint` on the frame; verify no ancestor flattening/filtering breaks the goo trail's SVG filter region.
- [ ] Inventory cursor effects site-wide: multiple followers = multiple competing "masks"; centralize the pointer listener.
- [ ] Check the content contract: is the reveal layer a pure treatment twin (safe) or does it carry unique content (ban)? Does the base layer read complete on its own?
- [ ] Check input reality: `(hover: hover) and (pointer: fine)` gate, touch tap-to-sweep, keyboard sweep button, reduced-motion plan — all four before writing any mask math.
- [ ] Check performance budget: the mask repaint is paid per frame while the pointer moves; on low-end hardware shrink the feather or use `clip-path` (hard-edged but cheaper).

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Base content | Yes | Real DOM, semantically complete | headline + accent |
| Reveal twin | Yes | Aligned duplicate, treatment-only | same text, bright + accent |
| Mask profile | Yes | radius, feather stops, lag, stretch gain | 160px, 6 stops, 0.16, 0.5 |
| Input policy | Yes | hover gate + sweep + touch fallback | `(hover:hover)`, button, tap |
| Accessible name | Yes | Section/region label | "Liquid reveal demo" |

**Prerequisites:**

- [ ] Pixel-aligned twin (same text, same layout box — the mask reveals an *alignment*, not a new composition; MengTo's rule: identical dimensions, crop, focal point).
- [ ] Local coordinate space: pointer coords minus the frame's `getBoundingClientRect()` — the reveal begins under the pointer, not at the component center.
- [ ] DevTools reduced-motion + touch emulation for the gate pass.

## Outputs

| Output | Format | Location |
|---|---|---|
| Tokens + two-layer contract + feathered mask + goo trail + sweep + escape hatches | CSS | `liquid-cursor-reveal-skill/examples/liquid-cursor-reveal.css` |
| Mask-follower component (rAF lerp, velocity stretch, gates, sweep) | React TSX (`LiquidCursorReveal`) | `liquid-cursor-reveal-skill/examples/LiquidCursorReveal.tsx` |
| Standalone demo (two-layer hero + goo trail + SVG filter + sweep) | HTML (self-contained) | `liquid-cursor-reveal-skill/examples/index.html` |
| Absorbed reference sources | TSX (fetched) | `liquid-cursor-reveal-skill/research/liquid.tsx`, `research/magnetic.tsx` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`liquid-cursor-reveal.js`) | `liquid-cursor-reveal-skill/examples/liquid-cursor-reveal.js` |
| Usage decisions + goo recipe + measured palette | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Build the twin:** base layer = real content; reveal layer = aligned duplicate with the liquid treatment (`aria-hidden`, `pointer-events: none`). Verify pixel alignment at every breakpoint.
2. **Step 2 — Shape the mask:** feathered `radial-gradient(ellipse rx ry at x y, …)` with the 6-stop falloff on the reveal layer; CSS vars (`--lcr-x/--lcr-y/--lcr-rx/--lcr-ry`) written by JS; `contain: paint` on the frame; radii start at 0 (off).
3. **Step 3 — Wire the follower:** one rAF loop — `follower += (target − follower) × lag`; velocity from frame deltas stretches the ellipse (`rx = r(1+s)`, `ry = r(1 − 0.6s)`, `s` decays); enter expands the radius, exit and window blur collapse it.
4. **Step 4 — Gate it:** `enabled = (hover:hover) and (pointer:fine) && !reduced-motion`; reduced motion → no lag (instant follow), no stretch, no trail; touch → tap-to-sweep; keyboard → the sweep button runs the mask across the frame once.
5. **Step 5 — (Optional) the goo trail:** 3 lerped blobs at decayed rates under one SVG filter (blur → `18 -7` threshold → atop → morphology edge); aria-hidden, pointer-events none, hidden under reduced motion and touch.
6. **Step 6 — Verify:** reveal begins under a stationary cursor on first move; no stale spotlight after exit/tab-away; sweep covers keyboard; base reads complete with effects disabled; both contrast themes.

## Architecture / Design Principles

### Principle 1 — Two layers, one truth: the base carries the semantics

```html
<p class="lcr__layer lcr__layer--base">…the real content…</p>
<p class="lcr__layer lcr__layer--reveal" aria-hidden="true">…the liquid twin…</p>
```

Rationale (FreeFrontend's doctrine, verbatim practice): the duplicated overlay text uses `aria-hidden="true"` so screen readers announce the content once; the base link/layer "remains fully functional and visible for keyboard users"; if JS fails, "the user simply sees the standard" content — progressive enhancement. The reveal layer is a *treatment*, never a second source of truth: `pointer-events: none` lets clicks fall through to the base, and nothing inside it is focusable. The WCAG 2.1/2.2 keyboard checklist names the related failure ("hidden content does not remain in the tab order") — here the twin is decorative, so the rule is structural: unique content in the reveal layer is a redesign, not a fix.

### Principle 2 — The liquid mask: a feathered ellipse on CSS variables

```css
.lcr__layer--reveal {
  -webkit-mask-image: radial-gradient(
    ellipse var(--lcr-rx) var(--lcr-ry) at var(--lcr-x) var(--lcr-y),
    #000 0%, #000 var(--lcr-feather),
    rgb(0 0 0 / 0.75) 60%, rgb(0 0 0 / 0.4) 75%,
    rgb(0 0 0 / 0.12) 88%, transparent 100%);
  mask-repeat: no-repeat;
  will-change: mask-image;
}
```

Rationale (MengTo's reveal-hover canon): the feather is the liquid — "the full-strength core holds through 40% of the radius" and the falloff reaches full transparency "without a visible ring"; `mask-image` (not `clip-path`) because the soft edge is the point, while `contain: paint` on the frame does the clipping duty the cheaper `clip-path` demo gets from overflow. JS writes only the four variables — the gradient template never changes, so the browser repaints one alpha mask instead of recomputing styles. Radii start at 0: the reveal "begins under the pointer rather than sweeping in from the component center", and the first pointer movement works even when the page loads under a stationary cursor.

### Principle 3 — Lag is mass; velocity is stretch; exit is law

```tsx
f.fx += (f.tx - f.fx) * (reduced ? 1 : lag);        // lag = the mask's mass
const v = Math.hypot(f.fx - f.px, f.fy - f.py);      // px since last frame
f.s = Math.min(0.6, Math.max(f.s * 0.9, (v / 40) * stretch));  // decays
f.tr = enabled ? radius : 0;                         // enter expands, exit/blur collapses
```

Rationale: the lerp factor is the trend's entire feel — 0.16 reads as a heavy droplet; the velocity stretch (`rx` grows, `ry` shrinks proportionally, spring-decayed at ×0.9/frame) is what makes it *liquid* rather than a lagging circle (the Framer component's headline feature: "magnetic elliptical mask stretches and follows in real time"; axis-aligned here — an SVG `<mask>` with a rotated ellipse is the upgrade path for rotation-true stretch). The collapse rules are a11y law, not polish: pointer exit and `window blur` set the target radius to 0 — SC 1.4.13's persistence principle inverted at the boundary (the reveal is transient and dismissible by leaving; nothing stays obscured after the pointer or focus moves on). The whole follower is gated: `enabled = canHover && !reduced` (the `magnetic.tsx` guard — "decorative cursor-follow: skip on touch (phantom hover) and reduced motion"), and reduced motion also kills the lag and the stretch: the mask tracks instantly or the sweep toggles instantly.

### Principle 4 — Pointer-only discovery is banned: sweep and tap are the contract

```tsx
<button type="button" className="lcr__btn" onClick={sweep}>
  {sweeping ? 'Sweeping…' : sweepLabel}
</button>
// touch: the frame's pointerdown runs the same sweep from the tap point
```

Rationale (SC 2.1.1 + MengTo's fallback rule "touch users get a deliberate static or toggle fallback"): a cursor effect with no cursor-bearing alternative locks keyboard and touch users out of the *decorative* layer — acceptable only because the base is complete, but the treatment should still be reachable. The sweep button glides the mask across the frame once (eased, ~1.2s); touch fires it from the tap point; reduced motion turns the sweep into an instant toggle (no animation). The base layer's completeness is what makes this pattern shippable at all — the sweep is how the *twin* stops being pointer-exclusive.

### Principle 5 — The goo recipe: blur and threshold are a coupled pair

```html
<feGaussianBlur in="SourceGraphic" stdDeviation="8" result="blur" />
<feColorMatrix in="blur" type="matrix"
  values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7" result="goo" />
<feComposite in="SourceGraphic" in2="goo" operator="atop" result="shape" />
```

Rationale (the goo canon, verified across four sources): the blur decides how far neighboring shapes bleed together; the color matrix multiplies the blurred alpha by the contrast term and subtracts the intercept, snapping soft overlap into one hard metaball silhouette — `18 -7` (CSS-Tricks/starc007), `21 -7` or `22 -10` (tighter threshold, later bridge — tune against the blob size, "instead of copying one magic matrix into every SVG goo effect"). The starc007 `liquid.tsx` construction adds the production details: `intercept = round((0.5 − contrast × 5/12) × 100)/100` (contrast 18 → −7 exactly), filter region padded `ceil(blur × 3 + padding)` in `userSpaceOnUse` so the bleed isn't clipped, `colorInterpolationFilters="sRGB"`, an feMorphology-erode + feComposite-out edge highlight, and the sync discipline — DOM item and SVG silhouette are written **on the same frame** "so neither can visually outrun the other during a morph". The trail cursor is 3 blobs lerping at decayed rates (0.35 / 0.22 / 0.12) under that filter: fast movement stretches the chain, rest pulls it into one drop. It is garnish — aria-hidden, pointer-events none, display:none under reduced motion and touch.

## State Management / Data Handling

All follower state lives in refs — the 60fps loop never re-renders React:

```tsx
const st = useRef({ tx: 0, ty: 0, fx: 0, fy: 0, px: 0, py: 0, r: 0, tr: 0, s: 0, sweeping: false, sweepT: 0 });
// paint() writes ONLY CSS custom properties on the reveal layer:
el.style.setProperty('--lcr-x', `${f.fx}px`); el.style.setProperty('--lcr-rx', `${rx}px`);
```

**Rules:**

- Target vs follower: the pointer writes `tx/ty` (raw, local coords); the rAF loop owns `fx/fy`. Never write follower state from the event handler.
- `s` (stretch) decays multiplicatively (×0.9/frame) and is clamped ≤ 0.6 — a fast flick elongates, a stop pulls back to circular.
- `r` (radius) lerps toward `tr` (target radius): enter sets `radius`, exit/blur set 0 — the expansion/collapse is the same mechanism as the follow.
- The sweep is a mode flag with a timestamp, not a CSS transition on `mask-position` (custom properties don't transition without `@property`; the rAF owns it).
- Coordinates are always **local to the frame** (`clientX − rect.left`) — scrolling while hovered must not detach the spotlight (MengTo's quick check).
- Pointer listeners passively update targets; nothing in the hot path touches layout (no `getBoundingClientRect` per frame — rect is read in the handler, not the loop).

## Quality Standards

### The base-completeness gate (SC 1.3.1 / 2.1.1 / 1.4.13 — this trend's structural law)

Disable JS, disable hover, or use a screen reader: the base layer reads complete, focusable, and clickable — the reveal twin contributes nothing unique. Keyboard users get the sweep button (visible, 44px, first control in the frame's flow); touch users get tap-to-sweep; a pointer exit or window blur leaves NOTHING obscured. Verified with the effect fully off, not with it on.

### The no-stale-spotlight gate

Exit the frame with the pointer, tab away, or switch windows: the mask collapses to zero — never a frozen blob of reveal treatment stranded mid-frame. Same test on scroll (the mask stays glued to the frame coordinates) and on first-move under a stationary cursor (it appears under the pointer, not at the center).

### Contrast — the measured gallery palette (SC 1.4.3, both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| reveal ink `#f4f5fa` on stage `#0b0d12` | **17.85:1** | AAA |
| base text `#9aa2b8` on stage | **7.62:1** | AA+ ✓ |
| labels `#7d8499` on stage | **5.21:1** | AA ✓ |
| accent `#2dd4bf` vs stage (boundary/UI) | **10.44:1** | ✓ |
| white on action `#3d5af1` (+ boundary vs stage) | **5.34:1 (3.64:1)** | ✓ both tests |
| focus ring `#ffd166` on stage | **13.48:1** | ✓ |
| light: ink `#14161f` on stage `#eef0f6` | **15.83:1** | AAA |
| light: base `#4d5366` on stage | **6.71:1** | AAA ✓ |
| light: accent `#0e7490` (boundary 4.70; white on it 5.36) | **✓** | AA |
| light: focus `#8a5a00` on stage | **5.20:1** | ✓ |
| panel `#12151f` vs stage `#0b0d12` | **1.07:1** | decorative only — never text |

### Motion & input integrity (the gate table)

`(hover:hover) and (pointer:fine)` gates the follower; reduced motion kills lag + stretch + trail (sweep = instant toggle); `(hover:none)/(pointer:coarse)` hides the trail and swaps in tap-to-sweep; `prefers-contrast: more` upgrades base text to ink; `forced-colors` remaps both layers to system colors (the mask still works — it's alpha-based).

## Responsive / Compatibility / Portability

- `mask-image` with gradients is Baseline (unprefixed + `-webkit-` for the WebKit tail); `clip-path: circle()` is the cheap hard-edged fallback (FreeFrontend's variant) when the feather is unaffordable.
- The goo trail needs SVG filters — supported everywhere that matters, but expensive: 3 blobs max, blur 8, and it must die under reduced motion and touch (both media queries in the CSS).
- Touch: no follower, no trail — tap-to-sweep from the tap point. `(hover:none)` and `(pointer:coarse)` both gate (hybrids fire phantom hovers — the magnetic.tsx lesson).
- **≤ 640px:** the twin stays aligned (`max-width: none` on layers); the effect is tap-driven; feather tightens on small radii (the 88% stop needs ~120px+ to read).
- Test at **320 px (tap-sweep), 768 px, 1024 px, 1440 px** + reduced-motion + touch emulation + keyboard-only + window-blur pass. Portability: the component is self-contained; Vue/Svelte ports are the same rAF writing the same four CSS vars.

## Loading, Errors & Edge Cases

**Rules:** if the twin's images fail, the base still carries the content (the twin is decoration — never `alt`-critical); a stationary page-load cursor must reveal correctly on first move (initialize the follower at the first pointer position — "no sweep-in" from the corner); scrolling while hovered must not detach the mask (local coords + rect read per event, not per frame); `window blur` collapses the mask (tab-switch must not strand a spotlight); rapid enter/leave cycles must never wedge the radius lerp (single `tr` target, single loop); the SVG filter's region must cover the bleed (`blur × 3` padding) or blobs clip at the edges mid-stretch; if the frame resizes (ResizeObserver), re-read the rect — stale geometry misplaces the mask.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Framer Marketplace — Liquid Cursor Reveal | https://www.framer.com/marketplace/components/liquid-cursor-reveal/ | **The trend's name + premium feature set**: "magnetic elliptical mask stretches and follows in real time", reveal beneath soft blur, glassmorphism cursor ring, velocity stretch, parallax drift, touch-optimized drag | 2026-12-01 | Commercial (marketplace) |
| 2 | MengTo ui-skills — reveal-hover-effect | https://www.ui-skills.com/skills/mengto/reveal-hover-effect | **The feathered-mask canon**: 6-stop radial-gradient mask, rAF-eased follower, local coordinate space, collapse on exit + window blur, `(hover:none)/(pointer:coarse)` fallback, pixel-aligned twins, quick-checks list | 2026-12-01 | Reputable (skill library) |
| 3 | FreeFrontend — Cursor-Tracking Spotlight Reveal | https://freefrontend.com/code/cursor-tracking-spotlight-reveal-effect-2026-01-26/ | **The clip-path variant + a11y doctrine**: `clip-path: circle(75px at var(--x) var(--y))`, `aria-hidden` duplicate, image moves via transform vs text via clip, keyboard-functional base, progressive enhancement | 2026-12-01 | Reputable (curation) |
| 4 | Medium (radhemugdal) — Mask-cursor effect with Next.js + motion | https://medium.com/@radhemugdal/how-to-create-mask-cursor-effect-using-next-js-tailwind-and-motion-b1249d2caa71 | The two-layer mask-position tutorial: `mask-image` circular SVG mask on the top layer, `mask-position` animated from a mouse hook, size 40→300 on hover | 2026-12-01 | Community (tutorial) |
| 5 | Codrops — GooeyCursor | https://github.com/codrops/GooeyCursor/blob/main/index3.html | The displaced-goo cursor: `feTurbulence` + `feDisplacementMap` + blur + threshold — the organic-edge upgrade path | 2026-12-01 | Reputable (Codrops) |
| 6 | AnimationPatterns — SVG Gooey Blob Construction | https://animationpatterns.art/animations/gooey-blob-construction/ | **The blur/threshold coupling doctrine**: "feGaussianBlur decides how far shapes bleed, feColorMatrix decides where overlap snaps back"; 18 −7 vs 21 −7 tuning; reduced-motion stops | 2026-12-01 | Community (pattern library) |
| 7 | CodeKK — React Liquid Cursor | https://www.codekk.dev/components/react-liquid-cursor | The metaball trail behavior spec: blob chain trails the pointer, goo filter fuses them, stretches with velocity, swells over links, droplets on click | 2026-12-01 | Community |
| 8 | CodeFronts — Tailwind Gooey Menu with SVG Filter | https://codefronts.com/navigation/tailwind-css-circular-menus/tailwind-css-gooey-menu-with-svg-filter-animation/ | The filtered-layer/crisp-layer split: goo filter on the blob layer ONLY, icons ride unfiltered — plus the `22 -10` matrix variant | 2026-12-01 | Community |
| 9 | CSS-Tricks — Gooey Effect | https://css-tricks.com/gooey-effect/ | The classic that codified blur + alpha-threshold (referenced as canon by the Codepen gooey-loader lineage) | 2026-12-01 | Reputable |
| 10 | starc007/ui-components — motion directory | https://github.com/starc007/ui-components/tree/main/components/motion | **The implementation corpus absorbed into this skill (user-directed)**: `liquid.tsx` (goo-filter construction: intercept formula `0.5 − contrast × 5/12`, `blur × 3` filter padding, feMorphology edge, same-frame DOM/SVG sync, reduced-motion duration 0) and `magnetic.tsx` (the `!reduce && canHover` follower guard, strength displacement, reset on leave) — fetched into `research/` | 2026-12-01 | Community (open-source, fetched) |
| 11 | W3C — Understanding SC 1.4.13 Content on Hover or Focus | https://w3c.github.io/wcag/understanding/content-on-hover-or-focus.html | **The hover-content law**: dismissible, hoverable, persistent; applies to content triggered by hover/focus beyond the trigger itself | 2026-12-01 | Official |
| 12 | DigitalA11y — Understanding SC 1.4.13 | https://www.digitala11y.com/understanding-sc-1-4-13-content-on-hover-or-focus/ | The three-prong breakdown with interaction examples (hoverable: pointer can reach the content without it disappearing) | 2026-12-01 | Reputable (a11y org) |
| 13 | Get Stark — WCAG Content on Hover or Focus Explained | https://www.getstark.co/wcag-explained/perceivable/distinguishable/content-on-hover-or-focus/ | Compliance framing for hover-triggered reveals (tooltips/menus/popovers; dismissible without moving focus) | 2026-12-01 | Reputable (a11y vendor) |
| 14 | W3C — WCAG 3.0 Working Draft | https://www.w3.org/TR/wcag-3.0/ | The draft direction: keyboard interface input for pointer-operable components; hover/focus content dismissible + persistent — the doctrine this skill applies to cursor effects | 2026-12-01 | Official (draft) |
| 15 | Pluro — WCAG 2.1 & 2.2 Guidelines Explained | https://pluro.ai/wcag-2-1/ | The keyboard-testing canon: "hidden content does not remain in the tab order", focus management after dynamic changes, alternatives to motion activation | 2026-12-01 | Reputable (vendor) |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #10's `liquid.tsx` and `magnetic.tsx` fetched raw this session and saved to `research/`; the rest search-verified with content captured above.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/liquid-cursor-reveal.css` | `L33–L51` | `:root` tokens | **Reuse as-is** — mask vars, lag/radius/feather tokens, measured palette |
| 2 | `examples/liquid-cursor-reveal.css` | `L53–L65` | light scheme | **Reuse as-is** — token retune with re-measured rungs |
| 3 | `examples/liquid-cursor-reveal.css` | `L71–L86` | stage + frame | **Reuse as-is** — `contain: paint`, the clipping duty |
| 4 | `examples/liquid-cursor-reveal.css` | `L88–L120` | layers + the mask | **Reuse as-is** — base/reveal contract, 6-stop feathered ellipse on vars |
| 5 | `examples/liquid-cursor-reveal.css` | `L121–L127` | accent | **Reuse as-is** — decorative liquid accent bar |
| 6 | `examples/liquid-cursor-reveal.css` | `L135–L152` | goo trail | **Reuse as-is** — trail layer + blob geometry (filter hookup in markup) |
| 7 | `examples/liquid-cursor-reveal.css` | `L154–L172` | controls + hint | **Reuse as-is** — 44px sweep button, measured fill |
| 8 | `examples/liquid-cursor-reveal.css` | `L174–L178` | focus ring | **Reuse as-is** — measured ring both themes |
| 9 | `examples/liquid-cursor-reveal.css` | `L180–L206` | escape hatches | **Reuse as-is** — reduced-motion (trail off), contrast, forced-colors, touch |
| 10 | `examples/liquid-cursor-reveal.css` | `L208–L211` | small screens | **Reuse as-is** — layer width reset |
| 11 | `examples/LiquidCursorReveal.tsx` | `L1–L46` | doctrine header | **Reuse as-is** — the law documented where it's implemented |
| 12 | `examples/LiquidCursorReveal.tsx` | `L48–L52` | `FEATHER` | **Reuse as-is** — the mask template string (webkit + standard) |
| 13 | `examples/LiquidCursorReveal.tsx` | `L54–L64` | `useMedia` | **Reuse as-is** — live-tracked motion/input queries |
| 14 | `examples/LiquidCursorReveal.tsx` | `L66–L102` | props + refs + `paint` | **Adapt** — the var-writing paint loop, follower state ref |
| 15 | `examples/LiquidCursorReveal.tsx` | `L104–L142` | the rAF loop | **Adapt** — lag/velocity-stretch/expand-collapse/sweep in one integrator |
| 16 | `examples/LiquidCursorReveal.tsx` | `L144–L158` | pointer handlers | **Adapt** — local coords, enter/exit, blur collapse, tap-to-sweep |
| 17 | `examples/LiquidCursorReveal.tsx` | `L160–L173` | `sweep` | **Adapt** — keyboard sweep + reduced-motion instant toggle |
| 18 | `examples/LiquidCursorReveal.tsx` | `L175–L214` | render | **Adapt** — aria-hidden twin, sweep button, hint |
| 19 | `examples/LiquidCursorReveal.tsx` | `L215–L226` | usage doc | **Adapt** — the rules comment |
| 20 | `examples/index.html` | `L7–L119` | inline CSS | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 21 | `examples/index.html` | `L122–L145` | SVG goo filter | **Reuse as-is** — the `18 -7` + morphology-edge recipe (liquid.tsx construction) |
| 22 | `examples/index.html` | `L147–L165` | frame markup | **Adapt** — base/reveal/trail layers with the aria contract |
| 23 | `examples/index.html` | `L166–L173` | controls | **Adapt** — sweep button + hint |
| 24 | `examples/index.html` | `L176–L283` | follower script | **Adapt** — lerp/stretch/trail/collapse/sweep state machine, gates |

| 25 | `examples/liquid-cursor-reveal.js` | `L17–L167` | createLiquidReveal / LiquidRevealElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (liquid-cursor-reveal.css L88–L120) — Reuse as-is */
.lcr__layer--reveal {
  position: absolute; inset: 0;
  pointer-events: none;                 /* clicks fall through to the base   */
  -webkit-mask-image: radial-gradient(
    ellipse var(--lcr-rx) var(--lcr-ry) at var(--lcr-x) var(--lcr-y),
    #000 0%, #000 var(--lcr-feather),
    rgb(0 0 0 / 0.75) 60%, rgb(0 0 0 / 0.4) 75%,
    rgb(0 0 0 / 0.12) 88%, transparent 100%);
  mask-image: radial-gradient(/* …same… */);
  mask-repeat: no-repeat;
  will-change: mask-image;              /* the mask repaints every frame     */
}
/* JS writes ONLY --lcr-x/--lcr-y/--lcr-rx/--lcr-ry per frame. */
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Hosting-context audit (filters, containment), cursor-effect inventory |
| `write_file` | Write | Create/extend the CSS, component, demo |
| `bash` (python/curl) | Execute + network | Contrast scripts; grep audits; fetching reference sources (raw.githubusercontent) into `research/`; **must never** delete files, install packages, or touch anything outside the skill folder |
| Keyboard (manual) | External | Sweep-button reachability, base-layer completeness pass |
| Pointer/touch emulation (DevTools) | External UI | Follower lag/stretch feel, tap-to-sweep, phantom-hover check |
| DevTools Rendering panel | External UI | `prefers-reduced-motion` + `prefers-contrast` emulation |
| `fetch_page` / `web_search` | Network (agent) | Re-verify the goo recipe, feather canon, and 1.4.13 law before citing |

**Never:** put unique content only in the reveal layer; make the reveal layer focusable or clickable; leave a stale spotlight after exit/blur; run the follower on touch (phantom hover) or under reduced motion; animate `mask-position` via CSS transitions on custom properties (no `@property` registration — use the rAF); copy a magic goo matrix without tuning blur+threshold together; read layout (`getBoundingClientRect`) inside the rAF loop.

## Guardrails & Constraints

- **Hard rule 1 — The base-completeness gate:** the base layer is semantically complete and usable with the effect fully disabled; the reveal twin is `aria-hidden` + `pointer-events: none` + never focusable.
- **Hard rule 2 — Pointer-independence (2.1.1):** a visible sweep control covers keyboard; touch gets tap-to-sweep; the sweep is eased (~1.2s) or an instant toggle under reduced motion.
- **Hard rule 3 — The no-stale-spotlight gate:** pointer exit AND window blur collapse the mask to zero radius; scroll never detaches it from the frame coordinates.
- **Hard rule 4 — The follower is gated:** `enabled = (hover:hover) and (pointer:fine) && !reduced-motion`; reduced motion → no lag, no stretch, no trail; touch → no follower, no trail.
- **Hard rule 5 — One rAF, four variables:** the loop writes only `--lcr-x/--lcr-y/--lcr-rx/--lcr-ry`; no layout reads inside the loop; no React state in the hot path.
- **Hard rule 6 — Tuned goo, not copied goo:** blur + threshold are a coupled pair; filter region padded ≥ `blur × 3`; the goo layer is decoration-only and dies under reduce/touch.
- **Hard rule 7 — Measured surfaces:** both themes' base/reveal/label/accent/action/focus pairs measured; the reveal treatment must pass where it carries glyphs.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The reveal layer has the real text — the base is a placeholder" | Then keyboard, screen-reader, and no-JS users get the placeholder. The base is the content; the twin is a treatment (FreeFrontend's `aria-hidden` duplicate doctrine). If the reveal carries unique content, the design is an SC 2.1.1 failure — redesign it. |
| "It's hover-only decoration, so no keyboard path needed" | Decoration still deserves reachability, and SC 1.4.13 governs hover-triggered content. The sweep button costs 20 lines and makes the effect universal — and the base stays complete either way. |
| "I'll set the mask position directly on mousemove — why lerp?" | Direct tracking reads as a spotlight; the lag is what reads as *liquid*. The lerp (and the velocity stretch) IS the trend — without it you shipped a flashlight. |
| "The mask will be fine if I just transition mask-position in CSS" | Custom properties don't transition without `@property` registration, and animating `mask-image` position via transitions is janky across engines. One rAF writing four vars is the reliable contract. |
| "Copy the `18 -7` matrix from Codepen and go" | Blur and threshold are coupled — "tune the multiplier and stdDeviation together instead of copying one magic matrix" (AnimationPatterns). Wrong pair = mush or flicker; and the filter region needs `blur × 3` padding or the bleed clips. |
| "Touch users can just… move their finger" | There's no persistent cursor on touch, and finger-tracking hijacks scrolling. The follower is gated off (`canHover` — phantom hovers misfire) and tap-to-sweep takes over. |
| "I'll keep the mask visible where the pointer last was" | A frozen spotlight stranded mid-frame is exactly the SC 1.4.13 transient-content failure. Exit and blur collapse it — always. |

## Red Flags

Stop and reconsider if you see:

- **Unique content that exists only inside the mask** — the base-completeness failure; duplicate or redesign.
- **A mask that never collapses** — missing exit/blur collapse; stale spotlight, 1.4.13 failure.
- **The follower running on touch or under reduced motion** — the gate was skipped; phantom hovers and forced motion follow.
- **Lag-less direct tracking being called "liquid"** — the lerp and velocity stretch are the trend; a hard circle is the flashlight variant.
- **A goo matrix copied verbatim with a different blob size** — untuned blur/threshold pair; mush or flicker.
- **Layout reads (`getBoundingClientRect`) inside the rAF loop** — forced reflows at 60fps; read the rect per event.
- **Two followers** (a library spring AND the rAF lerp) fighting over the same mask — one owner.
- **`mask-image` without `mask-repeat: no-repeat`** — the gradient tiles and the "hole" appears at tile seams.
- **The sweep button hidden or < 44px** — keyboard users' only path to the treatment must be visible and operable.
- **A cursor-hiding `cursor: none` without a rendered replacement** — if you hide the OS cursor, the goo head IS the cursor; keep it visible under forced-colors too.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Base-completeness: JS off / hover off / screen reader — the base layer reads and works complete; the twin contributes nothing unique.
- [ ] First-move test: page loaded under a stationary cursor — first pointermove reveals under the pointer, no sweep-in from a corner.
- [ ] Collapse test: pointer exit, tab-away, and window blur each collapse the mask; nothing stays obscured.
- [ ] Scroll test: scrolling while hovered keeps the mask glued to the frame coordinates.
- [ ] Sweep test: the button runs the mask across once; touch tap starts it from the tap point; reduced motion = instant toggle.
- [ ] Gate test: `(hover:none)`/`(pointer:coarse)` disables follower + trail; reduced motion disables lag/stretch/trail.
- [ ] Feel test: fast movement elongates the ellipse and decays back; stop pulls it to circular; lag reads as mass at 0.16.
- [ ] Goo test: blobs fuse at overlap, no clipping at filter edges, edge highlight present; trail hidden under reduce/touch.
- [ ] Contrast re-run both themes (base/reveal/label/accent/action/focus).
- [ ] Alignment test: twin pixel-aligned with base at every breakpoint.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: screen-reader passes and real touch hardware — the keyboard pass, DevTools emulation, and the gates above are the substitutes.)*

## See Also

- Related skill: `liquid-glass` — the material sibling: the reveal layer's glass/blur treatment shares its `@supports` gating and never-animate-backdrop-filter law.
- Related skill: `spatial-ui` — the pointer-parallax sibling: the reveal layer's parallax drift and the follower's local coordinate space reuse its depth-scale discipline.
- Related skill: `maximalism-ui` — the 2.2.2 sibling: its pause doctrine and this skill's reduced-motion gates are the same law applied to pointer effects.
- Related skill: `minimalism` — the restraint sibling: the base layer's calm typography is what makes the reveal feel like an event.
- Reference sources: `research/liquid.tsx` (goo-filter construction + same-frame sync), `research/magnetic.tsx` (the hover-capable follower guard).
- Reference doc: `examples/liquid-cursor-reveal.css`, `examples/LiquidCursorReveal.tsx` (follower + gates + sweep), `examples/index.html` (two-layer hero + goo trail + SVG filter demo).
