---
name: light-ray-ui
description: Build light-ray interfaces — god-ray discs, light shafts, cursor-tracking spotlight cards, shine sweeps, and slow-pulse beacons — pure CSS layers animated transform-only, with a measured luminance budget and WCAG 2.3.1 flash compliance, in CSS + React TSX + universal JS + Web Component with a self-contained master demo. Use when [the user asks for god rays, sunburst, light shafts/beams, spotlight or glow-tracking cards, shine/shimmer sweep buttons, pulsing status beacons, or radiant hero backgrounds]. Triggers on: "light ray", "god rays", "sunburst", "light beam", "spotlight card", "glow follows cursor", "shine sweep", "beacon pulse". Do not use for [flowing gradient atmosphere (aurora-ui-skill — aurora is diffuse, rays are discrete), rainbow diffraction (holographic-ui-skill), material surfaces (soft-realism-skill), or glass translucency (glassmorphism/liquid-glass-skill)].
license: MIT
compatibility: Any modern browser (conic gradients, mask-image + mask-composite, custom properties). No dependencies; no build step.
metadata:
  version: "1.0.0"
  author: "Arena Agent — measured UI trend series"
  tags: [light-ray, god-rays, sunburst, spotlight, glow, sweep, beacon, css, react, web-components, accessibility]
  updated: "2026-12-01"
---

# Light Ray UI

## Overview

Light-ray UI treats light as a first-class material: a sunburst disc radiating god rays behind a hero, shafts falling diagonally from a source, a spotlight that follows the cursor across a card grid, a shine sweeping a button, a beacon pulsing status. Every layer is pure CSS (repeating-conic gradients, radial masks, gradient border rings) and every animation is transform-only. This skill ships it measured: a **luminance budget** (ray peak alpha ≤ 0.20 — ink passes over the brightest blend at 9.62:1; captions only under rays ≤ 0.125), **flash-rate compliance** (beacon at 0.42 flashes/s vs the WCAG 2.3.1 limit of 3/s), and the **rotate-the-box rule** (rays turn via transform of a pre-rendered disc, never per-frame gradient interpolation). Success: the light reads as coming FROM something, text passes contrast at the worst ray position, the demo runs offline with zero dependencies, and every light layer can be deleted (contrast-more / forced-colors / "Lights: dim") without breaking the page.

## When to Use

Use this skill when:

- "Add god rays / sunburst behind the hero" — the ray disc (Law 3).
- "Cards that light up where my cursor is, with the border glowing" — spotlight grid (Law 5).
- "A shine sweep across the primary button on hover" — sweep strips.
- "A pulsing status dot / beacon" — slow pulse at a compliant flash rate.
- "Diagonal light beams from the top of the page" — shafts.

Do NOT use this skill when:

- The user wants soft flowing atmosphere (use `aurora-ui-skill` — aurora is diffuse washes, not discrete rays).
- The effect is rainbow/prismatic diffraction (use `holographic-ui-skill`).
- The "light" is really material shading or specular highlights on surfaces (use `soft-realism-skill` — one key light on objects, not rays through a scene).
- The user needs strobing/rapid-flash effects — that direction fails WCAG 2.3.1 by design here; the law is slow, dim, and stoppable.

## Verify With What the Project Has

- [ ] Check the existing dark-mode mechanism; the ray system plugs into it via tokens (`--lr-ray` / `--lr-ray-warm` rgb triplets) — recolor rays from tokens, not per-rule hexes.
- [ ] Check for existing hover/pointer handlers on cards — extend ONE container listener rather than adding per-card listeners (the grid pattern below).
- [ ] Check whether React, vanilla, or Web Components fit the codebase — all three ports write the same custom properties (`--lr-mx/--lr-my/--lr-o`), so behavior ports, not just CSS.
- [ ] Audit existing glow effects against the luminance budget: any light layer ≥ 0.30 alpha under text is a contrast defect waiting to be measured.
- [ ] Reuse existing focus-visible styles; this skill's focus color is per-room (dark `#ffd98a` 13.95:1, light `#a5730f` 3.72:1 non-text).

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Ray intent | Yes | natural language | "god rays behind the headline" |
| Ray color | No | rgb triplet token or hex | `255 255 255` (white) / warm gold |
| Flash rate | No | seconds per pulse (≥ 0.34s for compliance) | 2.4s beacon |
| Spotlight scope | No | single card or grid container | `[data-lr-spotlight]` |
| Framework target | No | react / vanilla / web-component / all | "vanilla + WC" |

**Prerequisites:**

- [ ] Node ≥ 18 for audits; no dependencies, no build step, no network assets.
- [ ] Browser targets: current Chrome/Edge/Firefox/Safari (conic gradients, `mask-composite: exclude`, custom properties). Where masks are unsupported, cards keep their solid borders — the light is enhancement, never structure.
- [ ] Text content is HTML in the DOM (Law 4) — light layers are `aria-hidden` decorations.

## Outputs

| Output | Format | Location |
|---|---|---|
| Light system stylesheet (tokens, room, ray disc, shafts, spotlight, sweep, beacon, escapes) | CSS | `examples/light-ray.css` |
| React port (Scene, RayDisc, Beams, SpotlightCard, SweepButton, Beacon, LightsToggle) | TSX | `examples/LightRay.tsx` |
| Universal JS port (spotlight grid, lights toggle, auto-init, Web Component) | JS (ESM) | `examples/light-ray.js` |
| Master visual demo (self-contained: hero rays + shafts, spotlight grid, beacons, laws) | HTML | `examples/index.html` |
| Corpus (react-spotlight-card: production spotlight discipline) | TSX/CSS | `research/SpotlightCard.tsx`, `research/SpotlightCard.css` |

## Execution Protocol

1. **Step 1 — Name the source:** every ray effect starts from an emitter — sun disc (hero), status dot (beacon), cursor (spotlight), sweep direction (button). Write the source and its direction down; the CSS geometry hangs off it.
2. **Step 2 — Budget the light before drawing it:** pick ray peak alpha from the luminance budget table (≤ 0.20 under body text, ≤ 0.125 under captions), verify the ink/gold pairs over the peak blend in a luminance script, then bake the alphas into tokens.
3. **Step 3 — Build the layers:** ray disc (`repeating-conic-gradient` + radial `mask-image`, `transform: rotate` animation), shafts (static blurred strips), spotlight cards (`::before` surface glow + `::after` masked border ring reading `--lr-mx/--lr-my/--lr-o`), sweep (`::after` strip on `transform`), beacon (`::before` ring at ≥ 0.34s per pulse).
4. **Step 4 — Wire attention:** one pointermove listener on the grid (rAF-throttled, position-before-opacity), focusin parks the light on the focused card, touch gated off, and a manual "Lights" toggle mirroring reduced motion.
5. **Step 5 — Verify:** run the Verification checklist — recompute the worst-spot blends, count flashes per second, confirm the page still works with every light layer deleted.

## Architecture / Design Principles

### Law 1 — Light has a source

Rays radiate FROM something and fade WITH distance: the disc's optical center sits at the room's glow (top, 50% −6%); radial masks fade rays at both center and rim ("so they do not start hard at the center or stop hard at the rim"); shafts lean consistently from the source direction; the spotlight's light is the cursor; the beacon's light is the dot. A scene with rays from two directions, or rays with hard edges and no falloff, reads as pattern, not light.

### Law 2 — Luminance budget (measure text over the brightest blend)

Light layers raise background luminance, so contrast is measured at the **peak ray position text can reach** — the worst-spot rule again, now over light. Measured on the dark room `#14110a`:

| Ray (white over room) | Blend | ink `#f4efe4` | muted `#cdc2a6` | caption `#a89d82` | gold `#f5c04e` |
|---|---|---|---|---|---|
| α 0.08 | `#27241e` | 13.49 | 8.74 | 5.75 | 9.23 |
| α 0.125 (canon `#ffffff20`) | `#312f29` | 11.67 | 7.56 | 4.98 | 7.99 |
| α 0.20 (cap) | `#3e3c36` | 9.62 | 6.23 | **4.10 ✗** | 6.58 |
| MAX α for ≥ 4.5 | — | 0.389 | 0.267 | 0.17 | 0.283 |

**Rules:** ray peak alpha ≤ 0.20 where body text can travel; captions only where rays ≤ 0.125 (or keep captions clear of ray zones); gold text over rays survives to α 0.283; colored (gold) rays are gentler — ink 9.20 at α 0.25. Light alt room: ink ≥ 13.85 even at α 0.30, muted 5.65, caption fails ≥ ~0.25. The same budget governs motion: WCAG 2.3.1 forbids more than 3 flashes/s (a flash = a ≥ 10% relative-luminance swing) — the beacon's 2.4s cycle is 0.42 flashes/s, 7× under the limit, and danger lives at 3–30 Hz.

### Law 3 — Rotate the box, not the gradient

A gradient angle does not interpolate per frame — animating it repaints the layer every frame (and only interpolates at all if registered via `@property`). The ray disc pre-renders its rays (`repeating-conic-gradient(from 0deg, rgba(ray,0.16) 0 4deg, transparent 4deg 14deg)` ≈ 25 rays, radial-masked) and **the box turns**: `transform: rotate` 0→360° over 36s, with a finer counter-rotating layer at 52s so rays never read as one solid wheel. Blur (`filter`) is paid once on static shafts, never on animated layers. One disc per scene; `will-change: transform` on the animated layer only.

### Law 4 — Light is decoration, never state

Spotlights, sweeps, and pulses carry zero information on their own: focus shows a real 3px ring, pressed state lives in `aria-pressed` + an inset ring, beacon state is written in the label text, disabled buttons flatten. `prefers-contrast: more` and `forced-colors: active` **delete every light layer** (rays, shafts, glows, sweeps, pulses) and the page still works — hairline borders and fills carry the structure. A no-JS or no-hover visitor gets the same content with calm borders (the `hover: none` gate).

### Law 5 — Light follows attention (with consent)

The spotlight tracks the pointer as two custom properties — one container listener, rAF-throttled, position written to every card relative to its own box so light bleeds across card edges like one lamp; **position first, then opacity** ("otherwise the glow appears for one frame wherever the cursor left it last time"). Tracking is gated to `(hover: hover) and (pointer: fine)` — on touch the glow would light on tap and sit there. Keyboard users get the light: focus moves it onto the focused card (CSS `:focus-within` parks it without JS). Autonomous light is consented: reduced-motion freezes rotation/sway/pulse (tracking stays but snaps — "the card still works, it just snaps instead of animating"), and a manual **Lights: dim** toggle pauses all of it (WCAG 2.2.2).

## State Management / Data Handling

```js
// The grid spotlight: ONE listener, rAF-throttled, per-card vars.
// Position BEFORE opacity — never a stale-position frame.
grid.addEventListener('pointermove', (e) => {
  if (!fine.matches) return;
  ev = e;
  if (!raf) raf = requestAnimationFrame(paint);   /* one frame max in flight */
}, { passive: true });
function paint() {
  raf = 0;
  for (const card of cards) {
    const r = card.getBoundingClientRect();
    card.style.setProperty('--lr-mx', (ev.clientX - r.left) + 'px');
    card.style.setProperty('--lr-my', (ev.clientY - r.top) + 'px');
    card.style.setProperty('--lr-o', inside ? '1' : '0');
  }
}
```

**Rules:**

- Spotlight state is three custom properties per card (`--lr-mx`, `--lr-my`, `--lr-o`) — never React state, never class churn. "In a grid of a hundred cards that is the difference between smooth and not."
- Focus is the keyboard path: `focusin` → center the light + opacity 1; CSS `:focus-within` covers no-JS.
- The lights toggle is one class on the scene root (`.lr-lights-off`) + `aria-pressed` — mirrors the reduced-motion media query instead of duplicating it.
- Beacon "paused" is an attribute (`data-live="false"`), not a removed element — layout never jumps when the pulse stops.

## Quality Standards

### Luminance budget audit

[Rule: recompute text contrast over the peak ray blend whenever rays, room, or text tokens change.] Verification: blend ray color at peak alpha over the room in a script (the same relative-luminance math as WCAG) and require ≥ 4.5 for body text, ≥ 3 for large text; keep the peak-alpha cap in tokens; captions never under rays > 0.125.

### Flash-rate audit

[Rule: every repeating light animation declares its cycle; cycles < 0.34s are rejected (that is > 3 flashes/s).] Verification: `grep` animation durations; compute flashes/s = 1/cycle for each; the shipped beacon (2.4s) logs 0.42/s; no animation swings luminance ≥ 10% more than 3× per second.

### Deletion audit (Law 4)

[Rule: the page must survive with all light layers removed.] Verification: devtools emulation of `prefers-contrast: more` and `forced-colors: active` — rays/shafts/glows/sweeps/pulses disappear, borders/fills/focus remain; then click "Lights: dim" — same result via the manual path.

## Responsive / Compatibility / Portability

- Test at: 360px, 480px, 768px, 1024px, 1440px. Grid: 3 → 2 (≤ 900px) → 1 column (≤ 480px); hero paddings tighten at 480px.
- `hover: none` (touch): spotlight overlays hidden entirely — calm hairline cards, no half-lit tap states.
- `prefers-color-scheme: light`: warm paper room with gold ray triplets (`--lr-ray: 232 176 74`) — the same geometry, re-budgeted (light rooms tolerate brighter rays: ink passes at α 0.30).
- `prefers-reduced-motion: reduce`: rotation/sway/pulse stop; sweep strips don't travel; spotlight fades snap to instant.
- `prefers-contrast: more` + `forced-colors: active`: light layers deleted; Canvas/CanvasText/Highlight.
- Portability: CSS is framework-free; TSX and JS emit the same class names + custom properties; `<lr-spotlight>` wraps the grid engine.

## Loading, Errors & Edge Cases

```css
/* The light is enhancement: if masks or conic gradients are unsupported,
   the card keeps its solid border and the page loses nothing. */
.lr-spot { border: 1px solid var(--lr-line); }
@supports (mask-composite: exclude) or (-webkit-mask-composite: xor) {
  /* the lit border seam only exists where masks work */
}
```

- No-JS: ray discs, shafts, sweeps (hover), and beacons run pure CSS; the spotlight parks via `:focus-within` and stays calm for pointers — nothing else on the page depends on the driver.
- Unsupported masks: the `::after` seam degrades to invisible; the card border remains.
- Rapid custom pulses: reject any `lr-pulse` duration < 0.34s in review (fails Law 2's flash budget).
- Many cards: one container listener — per-card listeners are the corpus's measured anti-optimization at scale.
- Tab hidden: CSS animations throttle with the renderer; nothing keeps painting for an invisible page.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | CSS-only god rays (CodePen) | https://codepen.io/patrikgrinsvall/pen/GRzRdor | Working god-ray recipe: repeating-conic rays on oversized pseudo-elements, counter-rotating layers, 10s linear | 2026-12-01 | Community |
| 2 | Heatwave: An Animated CSS Sun Illustration | https://css-irl.info/heatwave-animated-sun-illustration/ | conic-gradient rays + `mask-image` radial for soft edges; browser-support notes; duplicated mask on pseudos | 2026-12-01 | Reputable |
| 3 | CSS Rotating Starburst, No JavaScript | https://purecss.com/examples/starburst/ | THE starburst math (repetition width → ray count), rotate-the-box rule, center+rim mask fade, reduced-motion off | 2026-12-01 | Community |
| 4 | Gradient sun rays (CodePen, thebabydino) | https://codepen.io/thebabydino/pen/PpxJdP | One-element rays via `mask: repeating-conic-gradient` — the minimal recipe | 2026-12-01 | Community |
| 5 | 1 HTML Element + 5 CSS Properties = Magic! | https://css-tricks.com/1-html-element-5-css-properties-magic/ | Ray math write-up; @property alpha animation caveat (Blink flag) — why Law 3 rotates the box instead | 2026-12-01 | Reputable |
| 6 | Radial Spotlight / Cursor-Tracking Card | https://codefronts.com/design-styles/css-gradient-ui/radial-spotlight-cursor-tracking-card/ | Grid spotlight canon: one listener → `--x/--y` per card, border seam via mask, rAF throttle, hover+fine gate | 2026-12-01 | Community |
| 7 | Interactive Glowing Grid Cards | https://freefrontend.com/code/interactive-glowing-grid-cards-2026-03-09/ | The famous grid pattern: container onmousemove loops all cards; ::before surface + ::after border; light bleeds across edges | 2026-12-01 | Community |
| 8 | Spotlight Effect — Cards | https://effect-labs.com/en/effects/cards/spotlight-effect.html | Spotlight parameterization: color/falloff/size table; mousemove → setProperty discipline | 2026-12-01 | Community |
| 9 | Spotlight Product Card | https://webdevpuneet.com/ui-snippets/spotlight-product-card/ | Lit-border technique: `mask-composite: exclude` cuts a 1px gradient ring — the border seam method this skill ships | 2026-12-01 | Community |
| 10 | Cursor Spotlight: Visual Effect | https://kinetics.colorion.co/effects/cursor-spotlight | Alternative spotlight builds (glow element vs var-driven), React snippet | 2026-12-01 | Community |
| 11 | Three Flashes or Below Threshold (EN 301 549) | https://corpowid.ai/eaa-checklist/three-flashes-or-below-threshold | WCAG 2.3.1 legal mapping (EAA/EN 301 549 9.2.3.1); flash definition; area + thresholds; G15 testing | 2026-12-01 | Community |
| 12 | Seizures and physical reactions — BC Gov | https://digital.gov.bc.ca/design/wcag/physical-reactions/ | General/red flash thresholds; 3–50 Hz risk band; CSS flashing examples | 2026-12-01 | Official (gov) |
| 13 | WCAG 2.2 2.3.1 — Complete Guide | https://www.thewcag.com/criteria/2.3.1 | Criterion deep-dive: luminance swing definition, PEAT verification, reduced-motion guidance | 2026-12-01 | Community |
| 14 | The 3-Flash Rule — 2026 Guide | https://video-audit.com/blog/3-flash-rule | Photosensitivity science: 3–30 Hz danger zone, relative-luminance flash math, remediation strategies | 2026-12-01 | Community |
| 15 | WCAG 2.3.1 — Three Flashes or Below Threshold | https://callingallminds.com/resources/wcag/2.3.1-three-flashes-or-below-threshold | Plain-language criterion summary + common failures (strobing banners, GIFs, CSS animation) | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.
- The corpus repo (godwire/react-spotlight-card, found via GitHub API repo search) is preserved locally at `research/` — cite the local files, not a reconstructed remote URL.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/light-ray.css` | `L37–L81` | `:root` + light override | Token system: room, ink/gold ramp, ray rgb triplets, action, focus (Reuse as-is) |
| 2 | `examples/light-ray.css` | `L83–L95` | `.lr` | The room: source glow at 50% −6% + vignette — the worst-spot backdrop |
| 3 | `examples/light-ray.css` | `L97–L119` | `.lr-rays__disc` + keyframes | THE ray disc: repeating-conic rays + radial mask + transform rotation, fine counter-layer (Reuse as-is) |
| 4 | `examples/light-ray.css` | `L123–L135` | `.lr-beams__shaft` | Static blurred shafts with slow 9s sway (rotate-only) |
| 5 | `examples/light-ray.css` | `L138–L164` | `.lr-spot` + `::before`/`::after` | Spotlight card: surface glow + masked 1px border seam + `:focus-within` park + data gates (Reuse as-is) |
| 6 | `examples/light-ray.css` | `L172–L195` | `.lr-sweep` | Shine sweep strip — skewX + translateX on hover/focus, transform-only |
| 7 | `examples/light-ray.css` | `L198–L211` | `.lr-beacon` | Pulse dot: 2.4s ring (0.42 flashes/s) + `data-live="false"` stop |
| 8 | `examples/light-ray.css` | `L236–L276` | escapes | reduced-motion (L236), `.lr-lights-off` mirror (L244), contrast-more (L251), forced-colors (L258), hover:none (L266), 480px (L272) |
| 9 | `examples/light-ray.js` | `L30–L102` | `createSpotlight()` | Grid spotlight engine: one listener, rAF throttle, position-before-opacity, focus path (Reuse as-is) |
| 10 | `examples/light-ray.js` | `L105–L120` | `createLightsToggle()` | Manual pause: `.lr-lights-off` + aria-pressed label sync |
| 11 | `examples/light-ray.js` | `L122–L133` | `initLightRay()` | `[data-lr-spotlight]` / `[data-lr-toggle]` auto-init |
| 12 | `examples/light-ray.js` | `L135–L145` | `<lr-spotlight>` WC | Light-DOM Web Component wrapping the grid engine |
| 13 | `examples/LightRay.tsx` | `L37–L66` | `Scene` + `LightsToggle` | Scene root owns lights state via context; toggle mirrors the media query |
| 14 | `examples/LightRay.tsx` | `L68–L86` | `RayDisc` + `Beams` | Pure-CSS light layers as aria-hidden components |
| 15 | `examples/LightRay.tsx` | `L108–L144` | `SpotlightCard` | Corpus discipline in React: no state per move, position-first, touch gate (Adapt) |
| 16 | `examples/LightRay.tsx` | `L170–L183` | `Beacon` | Compliant pulse with live/paused attribute |
| 17 | `examples/index.html` | `L167–L191` | hero | Ray disc + shafts behind headline — text z-layered clear of the peak zone |
| 18 | `examples/index.html` | `L194–L255` | spotlight grid | Six cards with tabindex, one container listener |
| 19 | `examples/index.html` | `L301–L364` | inline driver | Mirrors createSpotlight + lights toggle; logs ready line |
| 20 | `research/SpotlightCard.tsx` | `L92–L165` | `place()` + enter/leave handlers | Corpus canon: position-first `place()` (L92–L96), chase-on-leave (L98–L119), touch gate `pointerType !== 'touch'` (L121–L124), enter/leave with opacity discipline (L137–L165) — zero React state per move |
| 21 | `research/SpotlightCard.css` | `L8–L46` | `.rsc-overlay` + border glow | Production spotlight CSS: radial at vars (L8), `mask-composite: exclude` 1px ring (L23–L45), reduced-motion snap (L58) |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The one snippet every implementation needs — the ray disc (**Reuse as-is**):

```css
.lr-rays__disc {
  position: absolute; left: 50%; top: -18vmax; width: 130vmax; height: 130vmax;
  translate: -50% 0; border-radius: 50%;
  /* ≈25 rays: color 4°, gap 10°; peak alpha 0.16 ≤ the 0.20 budget */
  background: repeating-conic-gradient(from 0deg,
    rgba(var(--lr-ray), 0.16) 0deg 4deg,
    rgba(var(--lr-ray), 0)   4deg 14deg);
  /* fade at BOTH center and rim — rays need distance falloff */
  mask-image: radial-gradient(circle at 50% 50%,
    rgba(0,0,0,0.55) 0%, #000 22%, #000 46%, transparent 68%);
  animation: lr-turn 36s linear infinite;   /* the BOX turns, not the gradient */
  will-change: transform;
}
@keyframes lr-turn { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `web_search` / `fetch_page` | Read-only | Trend canon, spotlight recipes, WCAG 2.3.1 (URL References) |
| `bash` (curl → api.github.com / raw.githubusercontent.com) | Network read | Mine corpus repos; never write outside the skill directory |
| `bash` (node --check, python) | Execute | Syntax/balance audits; WCAG luminance + flash-rate computation |
| `write_file` / `edit_file` | Write | Create the skill's own files only |

**Never:** ship a light layer above the luminance budget under text; ship a repeating light animation faster than 0.34s per cycle; make the spotlight pointer-only (focus path required); install packages or modify files outside `/home/user/light-ray-skill/` without explicit user approval.

## Guardrails & Constraints

- Every ray effect declares its source and fades with distance (masks); one disc per scene.
- Ray peak alpha ≤ 0.20 under body text, ≤ 0.125 under captions (measured budget; recompute on token changes).
- Animated rays rotate via `transform` of pre-rendered layers; no per-frame gradient interpolation; blur only on static layers.
- Spotlight: one container listener, rAF-throttled, position-before-opacity, `(hover: hover) and (pointer: fine)` gate, focus-in parks the light.
- Flash budget: no repeating light animation faster than 3 flashes/s; shipped beacon = 0.42/s; state never lives in light alone.
- Reduced-motion + manual Lights toggle both stop autonomous light; contrast-more + forced-colors delete all light layers; the page works without them.
- The master demo stays self-contained: no CDN, no external fonts, no network calls.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The glow looks fine behind the text" | Measure it: at α 0.25 caption contrast is 3.18 — a fail. The budget table exists because "looks fine" is not luminance math. |
| "I'll animate the conic gradient angle for a smoother spin" | Gradient angles don't interpolate without `@property` — and either way you repaint every frame. Rotate the pre-rendered box (Law 3). |
| "It's a pulse, not a flash — 2.3.1 doesn't apply" | The criterion counts luminance swings, not semantics. Stay ≤ 3 flashes/s; the shipped beacon runs 0.42/s so there's headroom for slower hardware. |
| "The spotlight is the hover state — keyboard users don't need it" | Then state is pointer-only. Focus parks the light on the focused card (Law 5); `:focus-within` does it with zero JS. |
| "Touch users will love the glow on tap" | It lights on tap and then sits there — there's no cursor to leave. Gate tracking to fine pointers; keep touch calm. |
| "Per-card mousemove listeners are fine for six cards" | They're fine at six and a jank farm at a hundred. One container listener writes every card (the corpus ships this as its core optimization). |
| "Aurora and light rays are the same trend" | Aurora is diffuse atmosphere; rays are discrete, sourced, and directional. Mixing them reads as mush — pick per scene. |

## Red Flags

Stop and reconsider if you see:

- Rays from two directions in one scene, or ray layers without distance falloff.
- A light layer at α ≥ 0.30 anywhere text can travel, or captions sitting in a peak-ray zone.
- `@keyframes` animating a gradient angle or a `filter: blur` on an animated layer.
- Spotlight code inside per-card listeners, or `getBoundingClientRect` outside a rAF.
- Any repeating light animation under 0.34s per cycle.
- State (focus, active, status) that lives only in a glow.
- A "lights" experience with no reduced-motion path and no manual pause.

## Verification

- [ ] `node --input-type=module --check < examples/light-ray.js` passes; extracted inline driver passes `node --check` (63 lines).
- [ ] TSX paren/brace balance (54/54, 57/57); `index.html` tag deltas zero; CSS braces 96/96.
- [ ] Line counts: css 276, tsx 183, js 149, html 366 (+ research 255).
- [ ] Luminance budget recomputed: ink 9.62 / muted 6.23 / gold 6.58 over the α 0.20 blend; caption 4.10 fails → capped at 0.125 zones; max alphas logged (ink 0.389 / gold 0.283 / muted 0.267).
- [ ] Flash audit: all light animation cycles ≥ 0.34s; beacon 2.4s = 0.42 flashes/s (7× under the limit).
- [ ] Deletion audit: contrast-more + forced-colors emulation remove every light layer; borders/fills/focus survive; "Lights: dim" does the same manually.
- [ ] Keyboard pass: tab into the grid parks the spotlight on the focused card; sweep triggers on `:focus-visible`; toggle announces via `aria-pressed`.
- [ ] Reference check: every URL verified this session (15 rows); every code ref exists at the stated lines (grep-audited before writing).
- [ ] Demo opens offline, zero network requests, logs `[light-ray] ready`.

## See Also

- `aurora-ui-skill` — diffuse gradient atmosphere; use when the mood is soft washes rather than sourced, directional rays.
- `holographic-ui-skill` — rainbow diffraction; pairs with sweeps when the light needs spectral edges.
- `soft-realism-skill` — one key light ON objects (materials); this skill is light THROUGH the scene (rays).
- `liquid-glass-skill` / `glassmorphism-skill` — translucent panels that refract; combine with shafts for lensed light.
- `interactive-3d-skill` — cursor-driven camera; its "light follows attention" spotlight is the flat-space cousin of pointer tilt.
