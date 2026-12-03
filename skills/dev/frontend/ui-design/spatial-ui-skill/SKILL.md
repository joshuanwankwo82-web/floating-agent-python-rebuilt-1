---
name: spatial-ui
description: Implements Spatial UI — depth-layered interfaces on a CSS 3D perspective stage (floating panels, parallax rigs, visionOS-derived hierarchy) with consent-gated motion. Use when asked for "spatial UI", "spatial design", "visionOS style", "3D depth UI", "parallax layers", or "floating panels". Triggers on: "spatial ui", "depth layers", "z-axis hierarchy", "3D panels". Do not use for dense dashboards, forms, long-form reading, or any context where motion cannot be disabled.
license: MIT
compatibility: Pure CSS 3D transforms (`perspective`, `transform-style: preserve-3d`, `translateZ`) — Baseline everywhere since September 2015. Pointer parallax adds a few lines of rAF-throttled JS. No WebGL, no Three.js required. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, spatial-ui, css-3d, perspective, parallax, motion-accessibility]
  updated: "2026-12-01"
---

# Spatial UI

## Overview

Spatial UI is the web translation of spatial computing — the paradigm Apple carried from research (Simon Greenwold's 2003 MIT thesis coined the term) to mainstream with Vision Pro and visionOS in 2023. visionOS organizes every experience into **windows** (familiar 2D planes floating in space), **volumes** (3D content viewable from any angle), and **spaces** (Shared, alongside other apps, or Full and immersive), and Apple's own guidance says to *"find the minimum level of immersion that suits it best — don't assume that every moment needs to be fully immersive."* On a flat screen, that philosophy becomes a CSS discipline: one `perspective` viewport (the camera), one `preserve-3d` scene (the rig), and panels placed at measured depths on the Z axis (`translateZ`), with pointer parallax tilting the rig a comfortable ±3°. It is the first trend in this series whose accessibility core is **motion, not color**: interaction-triggered parallax is exactly what WCAG 2.3.3 *Animation from Interactions* (Level AAA) exists to police — vestibular disorders affect roughly 35% of adults over 40, and parallax scrolling is the criterion's most-cited violation. The skill therefore ships two contracts in one: the camera chain (depth scale, grouping-property trap, hover raise) and the consent gate (`prefers-reduced-motion` honored in CSS **and** JS, fades-are-fine rule, static depth preserved). Measured this session: ink 15.55:1 / muted 8.29:1 on dark panels, ring 7.21–8.34:1, ink-over-glow 11.99:1, and the community-favorite blue `#3b82f6` flagged at 3.68:1 for text. Success looks like: a scene where the nearest layer earns the closest reading, the rig moves only with consent, and flattening the scene at 640 px loses decoration — never information.

## When to Use

Use this skill when:

- A user asks for "spatial UI", "spatial design", "visionOS style", "3D depth", "parallax layers", "floating panels", or shows a reference with panels floating over an environment at different depths.
- Building **hero sections, product showcases, storytelling/scrollytelling moments, immersive galleries, or launch pages** — a single designed scene with 3–5 depth layers where Z-position encodes hierarchy.
- An environment/stage concept is the point ("workspace floating in space", "deck of panels in a void").

Do NOT use this skill when:

- The page is **dense with interactive data** (dashboards, tables, editors) — 3D depth multiplies hit-testing ambiguity and motion triggers.
- The content is **forms, checkout, documentation, or long-form reading** — text belongs on flat, front-facing planes; spatial is a showcase grammar.
- The audience is primarily **motion-sensitive or reduced-motion by default** — ship the flat variant instead; it is the same layout minus the camera.
- Depth would be the **only carrier of meaning** (which panel is "primary" must survive without the Z axis — pair depth with size/typography).
- The user needs WebGL-level 3D (rotatable models, true occlusion) — that is a volumes/Three.js/`<model-viewer>` project, not CSS 3D.

## Verify With What the Project Has

- [ ] Read `package.json` — animation libraries present (framer-motion, GSAP)? Route the parallax through them or keep the rAF hook, but never both.
- [ ] Check input reality: pointer parallax only matters for `pointer: fine` devices — verify the project has no touch-only assumption, and gate accordingly.
- [ ] Check the existing stacking conventions (z-index scales, portals/modals) — `perspective` creates a stacking context and becomes the containing block for `position: fixed` descendants; nested modals inside the scene will anchor to it.
- [ ] Check existing material tokens — a glass/liquid-glass system pairs naturally with spatial panels; reuse rather than inventing a second surface system.
- [ ] Check the motion policy: does the project already have a reduced-motion strategy or a site-level motion toggle? Extend it; don't fork it.
- [ ] Check performance budget: dozens of simultaneously 3D-transformed elements exhaust entry-level mobile GPU budgets — one scene per viewport, ≤ 6 layers.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Content manifest with depth assignment | Yes | Each item tagged hero / near / mid / far | `[hero: value prop, near: stat, far: backdrop media]` |
| Depth scale + perspective | Yes | Four Z tokens + one camera distance | `-40 / 40 / 80 / 120` at `perspective: 1200px` |
| Motion policy | Yes | What parallax is allowed to do, and its off state | ±3° pointer tilt, none under reduced motion |
| Measured palette | Yes | Panel/ink/muted/ring/accent ratios | ink 15.55:1, ring 8.34:1 |
| Environment/backdrop media | No | Image or gradient stage | horizon glow `rgb(110 168 255 / 0.25)` |

**Prerequisites:**

- [ ] The **hero layer** is decided before code: exactly one nearest layer carries the primary message.
- [ ] A reduced-motion verification path (OS setting or Chrome DevTools → Rendering → emulate `prefers-reduced-motion`).
- [ ] A fine-pointer device for the parallax test (or DevTools pointer emulation).

## Outputs

| Output | Format | Location |
|---|---|---|
| Stage + camera chain + depth layers + panels + escape hatches | CSS | `spatial-ui-skill/examples/spatial.css` |
| Consent-gated parallax rig (optional) | React TSX (`SpatialScene`, `SpatialLayer`) | `spatial-ui-skill/examples/SpatialScene.tsx` |
| Standalone visual demo (depth deck, dark/light, parallax, 3 breakpoints) | HTML (self-contained) | `spatial-ui-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`spatial-scene.js`) | `spatial-ui-skill/examples/spatial-scene.js` |
| Usage decisions + measured contrast + motion-safety gates | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Manifest with depth assignment:** Tag every item hero/near/mid/far. One hero. The far layer carries backdrop media only — never body text. Decide the reading order now; it becomes the DOM order (depth rearranges eyes, never tab/speech order).
2. **Step 2 — Build the camera chain:** viewport (`perspective: 1200px`) → scene (`preserve-3d`, tilt rig) → layers (`preserve-3d` + one depth token each) → panels (children flatten — that's the text plane). Audit the first three for grouping properties (`overflow`, `opacity < 1`, `filter`, `mask`, non-normal blend) — any one silently forces the used value of `transform-style` back to `flat`.
3. **Step 3 — Author DOM in reading order:** semantic panels, real headings, alt text; interactive targets ≥ 44 px (HIG's spatial guidance is ~60 pt-class). Depth is decoration on top of a correct flat layout — never a substitute for it.
4. **Step 4 — Dress the stage:** environment gradients/glow behind content (verify text-over-glow worst case: ink over 25% glow measured 11.99:1), float shadows scaled to depth, media clipped *inside* panels (safe flattening zone).
5. **Step 5 — Wire consent-gated motion:** rAF-throttled pointer handler clamps tilt to the token maximum, writes CSS custom properties (no per-move re-renders), and disables itself when `prefers-reduced-motion: reduce` matches — plus the CSS gate as belt-and-braces. Fades/opacity are fine under reduced motion; movement is not.
6. **Step 6 — Verify:** flatten test at 640 px (nothing lost but decoration), grouping-property audit, reduced-motion emulation, tab order = reading order, contrast re-run per theme and per glow/media backdrop.

## Architecture / Design Principles

### Principle 1 — Depth is meaning; the nearest layer earns the closest reading

**Assign Z-position as a hierarchy decision, not decoration:**

```html
<!-- Good: hero nearest, context mid, backdrop far — readable flat, too -->
<div class="space__viewport">                 <!-- camera -->
  <div class="space__scene">                  <!-- rig: preserve-3d -->
    <div class="space__layer space__layer--hero">…primary message…</div>
    <div class="space__layer space__layer--mid">…stat / support…</div>
    <div class="space__layer space__layer--far">…backdrop media, no text…</div>
  </div>
</div>
```

Rationale: visionOS's own containers encode role in placement (windows vs volumes vs spaces), Apple says to prefer the *minimum* immersion that works, and the spatial style guides agree — anchor panels along a gentle viewing arc and **never stack content along the same sightline** (two interactive elements on one Z ray = hit-testing ambiguity). On a flat screen: one hero layer, contextual layers behind it, and if the scene flattens, the page must still read correctly top-to-bottom.

### Principle 2 — The camera chain and the grouping-property trap

The third dimension has a chain of custody — each element owns exactly one job:

```css
.space__viewport { perspective: 1200px; }        /* the camera (MDN: distance to z=0 plane) */
.space__scene    { transform-style: preserve-3d; /* the rig: tilt rotates THIS */
                   transform: rotateX(var(--tilt-y, 0deg)) rotateY(var(--tilt-x, 0deg)); }
.space__layer    { transform-style: preserve-3d; /* the shelf: one depth token */
                   transform: translateZ(var(--sp-z-near)); }
.space__panel    { /* children flatten here — the text plane */ }
```

The trap (spec-normative via MDN): `overflow` other than `visible`/`clip`, `opacity` below 1, any `filter`, `clip`, `mask`, or a non-normal blend mode on any element between the camera and a 3D child **forces the used value of `transform-style` to `flat`** — the scene silently collapses and no error appears. Clip media *inside* panels (their children don't need 3D); use `overflow-x: clip` on the stage, never `hidden` above the chain. Also from MDN: `perspective` values are clamped to a 1 px minimum, elements with z beyond the perspective distance are not drawn, and a non-`none` perspective creates a stacking context + fixed-position containing block.

### Principle 3 — Motion is consent-based (WCAG 2.3.3 is the law of this trend)

Pointer parallax, hover drift toward the viewer, and scroll-linked depth are all *interaction-triggered motion* — 2.3.3 requires them disableable unless essential, and technique **C39** (the reduce-motion query) is the named approach. Gate in both layers:

```css
@media (prefers-reduced-motion: reduce) {
  .space__scene { transform: none; transition: none; }   /* CSS gate */
  .space__panel:hover { transform: none; }               /* shadow bloom stays */
}
```

```ts
const mq = window.matchMedia('(prefers-reduced-motion: reduce)');  // JS gate
if (mq.matches) return;                     // parallax silently disables
```

Rationale: vestibular disorders affect ~35% of adults over 40; parallax is the most-cited 2.3.3 violation; movement across the visual field is the harm model, while opacity fades are explicitly *not* motion animation and remain allowed. Clamp tilt (±3° here — comfort, not wow), throttle through `requestAnimationFrame`, keep static depth under reduced motion (a fixed `translateZ` is composition, not motion), and see also 2.2.2 Pause/Stop/Hide for anything that moves on its own.

### Principle 4 — Text lives on front planes; DOM order is the reading order

Body text sits on the flattest, nearest plane. Apple's system keeps window content legible at any distance via *dynamic scaling* — on the web you do that by simply not putting paragraphs on tilted or distant layers (the spatial style guides: sparse planes, no long paragraphs on distant or curved planes). And the layout-series law carries over unchanged: 3D placement is **visual-only reordering** — screen readers and Tab follow the DOM (WCAG 1.3.2/2.4.3, technique C27), so author HTML in reading order and let depth rearrange only the eye path.

## State Management / Data Handling

Spatial state is **three CSS custom properties and one boolean** — nothing else.

```tsx
// SpatialScene.tsx — parallax writes vars via rAF; zero re-renders
const onPointerMove = (e) => {
  if (!active || e.pointerType !== 'mouse') return;   // consent + input gate
  cancelAnimationFrame(frame.current);
  frame.current = requestAnimationFrame(() => {
    scene.style.setProperty('--tilt-x', `${clampedX * 3}deg`);
    scene.style.setProperty('--tilt-y', `${clampedY * -3}deg`);
  });
};
```

**Rules:**

- Never store pointer position in component state — every pointermove would re-render the tree; rAF + refs + custom properties keep it compositor-only.
- Depth is a **prop-time decision** (`<SpatialLayer depth="hero">`), not runtime state; a scene never re-flows its depth map.
- `matchMedia('(prefers-reduced-motion: reduce)')` is live state: listen for changes and toggle the rig mid-session (OS setting flipped while the page is open).
- No-JS is a supported state: the custom properties stay at `0deg` and the scene is a static, correct, flat-stacked layout.
- Depth must never gate information: if the only way to know a panel is "primary" is that it's closer, the meaning fails without the camera (pair depth with size/typography — same family as WCAG 1.3.1's don't-convey-by-presentation-alone).

## Quality Standards

### Motion-safety gate (SC 2.3.3 / 2.2.2 — the spatial law)

Every moving thing answers: triggered by interaction? → disableable via `prefers-reduced-motion`, verified in DevTools emulation; self-running? → needs pause/stop/hide; opacity/color fade? → allowed. The JS gate and the CSS gate must agree (belt and braces — a JS-only gate misses CSS transitions; a CSS-only gate misses JS-driven transforms). Tilt is clamped to the token maximum; no unclamped `rotateY(pointer)` ever ships.

### Contrast (SC 1.4.3 — measured, both themes + worst-case backdrops)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#eef2ff` on dark panel `#151a26` | **15.55:1** | AAA |
| muted `#a8b3cf` on dark panel | **8.29:1** | AAA |
| ink on dark stage `#05070f` | **17.99:1** | AAA |
| ring `#6ea8ff` on stage / panel | **8.34 / 7.21:1** | ≥ 3:1 UI ✓ |
| white on CTA `#2563eb` | **5.17:1** | passes AA body |
| white on `#3b82f6` (community-favorite blue) | **3.68:1** | fails body — UI/large only |
| light: ink `#101528` on panel `#ffffff` | **18.10:1** | AAA |
| light: muted `#5a6478` on panel / stage | **5.95 / 5.26:1** | AA body ✓ |
| light: ring/CTA `#1d4ed8` on stage | **5.93:1** | ✓ |
| ink over 25% horizon glow on stage (worst case) | **11.99:1** | AAA |
| white on 0.55 scrim over white media | **4.74:1** | AA ✓ (0.50 = 3.95:1 — do not ship) |

### Camera-chain integrity (structural gate)

Exactly one `perspective` root per scene; `preserve-3d` on scene and every intermediate layer; zero grouping properties on the chain (audited by grep, not by eye — the failure is silent); one hero layer; far layer carries no body text; tilt clamped; flattening at ≤ 640 px loses decoration only.

## Responsive / Compatibility / Portability

- `perspective`/`preserve-3d`/`translateZ` are Baseline, widely available since **September 2015** — no prefixes, no `@supports` ladder required (add `@supports (perspective: 1px)` only to *upgrade* a flat default, the progressive-enhancement direction).
- Depth budget scales down: **≤ 900 px** halve the Z tokens (60 px hero reads as depth, not distortion); **≤ 640 px** switch the camera off entirely (`perspective: none`, layers `transform: none`) — phone-width spatial is motion for its own sake.
- Known platform quirk (from the parallax literature): the classic perspective+translateZ scroll technique (Keith Clark's) is prone to **iOS Safari overflow bugs** — test scroll containers on real iOS; wrapper-level `overflow-x: clip` is the safe form.
- `prefers-color-scheme` swaps tokens (stage/panel/ink/ring); `prefers-contrast: more` strengthens borders; `forced-colors: active` drops glows and shadows to Canvas/CanvasText. `will-change: transform` only on elements that actually animate, and only when profiling shows a need — it is a GPU allocation hint, not a free lunch.
- Test at **320 px, 768 px, 1024 px, 1440 px** + reduced-motion emulation at one of them. Portability: the camera chain ports to Tailwind (arbitrary values) and to Vue/Svelte as plain class bindings; `SpatialScene`/`SpatialLayer` are prop→class mappers like every other component in this series.

## Loading, Errors & Edge Cases

```css
/* No-JS / no-parallax state: vars stay 0 — static scene is the default */
.space__scene { transform: rotateX(var(--tilt-y, 0deg)) rotateY(var(--tilt-x, 0deg)); }

/* Media fails: the gradient stage-in keeps the far layer composed */
.space__media-fill { position: absolute; inset: 0; }
```

**Rules:** the flat layout is the fallback for *everything* — no JS, touch-only, reduced motion, ≤ 640 px, forced colors — and all five paths must converge on the same readable page; a scene that renders `flat` when `preserve-3d` is declared is a grouping-property bug — audit the chain before touching transforms; if elements vanish entirely, check z beyond the perspective distance (not drawn) and perspective < the 1 px clamp.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Apple HIG — Designing for visionOS | https://developer.apple.com/design/human-interface-guidelines/designing-for-visionos | **The canon**: windows/volumes/spaces, Shared vs Full Space, "minimum level of immersion", comfort motion rules, eyes+hands model | 2026-12-01 | Official |
| 2 | MDN — `perspective` (CSS Transforms L2) | https://developer.mozilla.org/en-US/docs/Web/CSS/perspective | The camera: definition, Baseline since 2015, z>perspective not drawn, 1px clamp, stacking-context + fixed-containing-block side effects | 2026-12-01 | Official |
| 3 | MDN — `transform-style` | https://developer.mozilla.org/en-US/docs/Web/CSS/transform-style | **The trap**: grouping property values (overflow ≠ visible/clip, opacity < 1, filter, clip) force used value `flat` | 2026-12-01 | Official |
| 4 | daisyUI Trends — Spatial UI design style | https://trends.daisyui.com/trend/spatial-ui/ | Style contract: floating panels, gentle viewing arc, no stacking on one sightline, luminous focus rings, sparse planes, Greenwold-2003 origin | 2026-12-01 | Reputable (fact-checked trend ref) |
| 5 | W3C — Understanding SC 2.3.3 Animation from Interactions | https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html | The criterion (Level AAA): interaction-triggered motion must be disableable (content verified via fetched secondary summaries; page not fetched directly this session) | 2026-12-01 | Official |
| 6 | accessibility.build — WCAG 2.3.3 in practice | https://accessibility.build/wcag/2-3-3 | Implementation: CSS+JS gates, site-level toggle, fades-vs-motion definition, DevTools emulation test steps | 2026-12-01 | Reputable |
| 7 | W3C CSS Transforms Module Level 2 | https://drafts.csswg.org/css-transforms-2/ | Normative source for `perspective`, `preserve-3d`, and grouping-property flattening (quote verified via Ref 3; anchor not fetched directly) | 2026-12-01 | Official (normative) |
| 8 | The Afrodity — Spatial UX: Vision Pro and the Next Web | https://www.theafrodity.com/post/spatial-ux-designing-interfaces-for-apple-vision-pro-and-the-next-web | Gaze/gesture/voice input model, ~60×60 pt gaze targets, pinch vocabulary, "start with windows" doctrine | 2026-12-01 | Community (expert) |
| 9 | Interpix — Spatial UX: Vision Pro, MR, and Screenless Interfaces | https://www.interpixdesign.com/blog-spatial-ux-vision-pro | visionOS 26 unified Liquid Glass across platforms; flat-vs-spatial comparison table; comfort as primary constraint | 2026-12-01 | Community (agency) |
| 10 | Persistent — Spatial Design for XR Experiences | https://www.persistent.com/blogs/spatial-design-designing-with-dimension-for-apple-vision-pro/ | Windows/volumes/spaces build breakdown, field-of-view layout rule, 60-point control sizing | 2026-12-01 | Community (vendor) |
| 11 | Effect.Labs — CSS 3D: Perspective, Rotations and Depth | https://effect-labs.com/en/pages/blog/css-3d-perspective.html | The depth-layer recipe this skill's scale derives from (Z 0/40/80/120 + hover expansion), cube mechanics | 2026-12-01 | Community |
| 12 | FreeFrontend — 30+ CSS Parallax Effects | https://freefrontend.com/css-parallax/ | Keith Clark technique lineage, `view-timeline` scroll-linked future, GPU-compositor/INP framing, `@supports` progressive enhancement, iOS Safari overflow caveat | 2026-12-01 | Community (curated) |
| 13 | ExpertBeacon — Mastering Parallax 3D Scrolling with CSS | https://expertbeacon.com/mastering-parallax-3d-scrolling-with-css/ | `will-change` GPU allocation, perspective 800px-class scenes, scene/card translateZ structure | 2026-12-01 | Community |
| 14 | TestParty — How to Meet WCAG 2.3.3 | https://testparty.ai/blog/wcag-animation-interactions-guide | The 35%-of-adults-40+ vestibular prevalence figure; parallax as top violation; framework patterns | 2026-12-01 | Community (vendor) |
| 15 | FixTools — CSS 3D Transform reference | https://www.fixtools.io/css-tool/css-3d-transform-css | Grouping-property flattening FAQ + mobile GPU texture budget warning (dozens of 3D elements ≈ ceiling on entry-level Android) | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #1–#4 were fetched this session; #5 and #7 are official anchors whose key content was verified through fetched/searched secondary sources — marked as such.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/spatial.css` | `L31–L68` | `:root` + light scheme | Token block — perspective/tilt/depth-scale/raise/radius + measured palette, every value annotated |
| 2 | `examples/spatial.css` | `L70–L111` | `.space` → `.space__layer--hero` | **Reuse as-is** — the camera chain: stage, viewport, rig, four depth shelves, grouping-property warning inline |
| 3 | `examples/spatial.css` | `L116–L140` | `.space__panel` + hover + CTA | **Reuse as-is** — floating plate, raise-on-hover with shadow bloom, 44px-class CTA |
| 4 | `examples/spatial.css` | `L145–L162` | media volume | **Reuse as-is** — clipped-inside-panel media, stage-in gradient, 0.55 scrim caption |
| 5 | `examples/spatial.css` | `L164–L169` | `:focus-visible` | **Reuse as-is** — luminous ring on panel controls |
| 6 | `examples/spatial.css` | `L172–L190` | escape hatches | **Reuse as-is** — reduced-motion (CSS gate), prefers-contrast, forced-colors |
| 7 | `examples/spatial.css` | `L192–L209` | breakpoint ladder | **Reuse as-is** — halve depth ≤ 900px; flatten camera ≤ 640px |
| 8 | `examples/SpatialScene.tsx` | `L26–L44` | types + `layerClass` | **Adapt** — `SpatialDepth` union, props, depth→class map |
| 9 | `examples/SpatialScene.tsx` | `L46–L109` | `usePrefersReducedMotion` + `SpatialScene` | **Adapt** — consent gate (live matchMedia listener) + rAF parallax writing tilt vars, zero re-renders |
| 10 | `examples/SpatialScene.tsx` | `L112–L138` | `SpatialLayer` + usage doc | **Adapt** — depth prop → class; the three laws in the usage comment |
| 11 | `examples/index.html` | `L18–L50` | stage + camera chain + layers | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 12 | `examples/index.html` | `L53–L89` | panels + media volume | **Adapt** — floating plates, stat panel, scrim caption |
| 13 | `examples/index.html` | `L97–L135` | light scheme + consent escapes | **Adapt** — token swaps + reduced-motion/contrast/forced-colors |
| 14 | `examples/index.html` | `L137–L150` | breakpoint ladder | **Adapt** — halve-then-flatten exactly as specified |
| 15 | `examples/index.html` | `L211–L240` | parallax script | **Adapt** — consent-gated, rAF-throttled, clamped pointer rig in vanilla JS |

| 16 | `examples/spatial-scene.js` | `L14–L113` | createSpatialScene + createSpatialLayer / SpatialSceneElement + SpatialLayerElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (spatial.css L70–L111) — Reuse as-is */
.space__viewport { perspective: var(--sp-persp); }          /* camera  */
.space__scene {
  transform-style: preserve-3d;                              /* rig     */
  transform: rotateX(var(--tilt-y, 0deg)) rotateY(var(--tilt-x, 0deg));
}
.space__layer { transform-style: preserve-3d; }              /* shelf   */
.space__layer--hero { transform: translateZ(var(--sp-z-hero)); }
/* No grouping properties (overflow/opacity<1/filter/mask) on any of
   the above — each one forces the used value of transform-style: flat. */
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit animation libs, stacking conventions, grouping-property scan of the camera chain |
| `write_file` | Write | Create/extend `spatial.css`, components, demo |
| `bash` (python) | Execute | Contrast scripts (themes + glow/media worst cases); grep audits; **must never** delete files, install packages, or touch anything outside the skill folder |
| DevTools Rendering panel | External UI | Emulate `prefers-reduced-motion` (the 2.3.3 verification), pointer emulation |
| Keyboard (manual tab test) | External | Confirm depth rearranged eyes only — tab order = reading order |
| `fetch_page` / `web_search` | Network (agent) | Re-verify HIG guidance, MDN property semantics, and the 2.3.3 criterion before citing |

**Never:** ship interaction-triggered motion without a `prefers-reduced-motion` gate in both CSS and JS; place grouping properties on the camera chain; put body text on far or tilted planes; let depth be the only carrier of hierarchy; exceed the tilt clamp.

## Guardrails & Constraints

- **Hard rule 1 — Motion is consent-based:** every interaction-triggered movement (parallax, hover drift, scroll-depth) is disabled under `prefers-reduced-motion` via CSS **and** JS gates (2.3.3/C39); opacity fades are the allowed vocabulary under reduced motion.
- **Hard rule 2 — Depth is meaning:** one hero layer; far layer = backdrop only, no body text; hierarchy must survive flattening (pair depth with size/typography).
- **Hard rule 3 — Camera-chain integrity:** one perspective root; `preserve-3d` on scene + shelves; zero grouping properties on the chain; clip media *inside* panels.
- **Hard rule 4 — Comfort bounds:** tilt clamped (±3° token), rAF-throttled, fine-pointer-gated; targets ≥ 44 px; no stacking interactive elements on one sightline.
- **Hard rule 5 — Measured contrast, worst cases included:** themes + glow backdrops + scrimmed captions (0.55 alpha floor over white media — 0.50 measured 3.95:1).
- **Hard rule 6 — DOM order is the reading order** (1.3.2/2.4.3, C27); depth reorders eyes only; no `order`/`tabindex` tricks to "fix" 3D layouts.
- **Hard rule 7 — Escape hatches on every scene:** reduced-motion, prefers-contrast, forced-colors, prefers-color-scheme.
- **Hard rule 8 — Responsive ladder:** halve depth ≤ 900 px, flatten ≤ 640 px; the flat page must be complete, not degraded.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Depth is just decoration, no one gets hurt" | The harm model is vestibular: ~35% of adults over 40 have vestibular disorders and movement across the visual field triggers dizziness/nausea — that is why 2.3.3 exists and why parallax is its most-cited violation. Decoration still moves, so decoration still needs consent. |
| "I'll add `preserve-3d` again further down the tree to fix the flattening" | You can't out-declare a grouping property: `overflow` (≠ visible/clip), `opacity < 1`, `filter`, `mask` force the *used value* to `flat` regardless of what you specified. Remove the property from the chain or move the effect inside a panel. |
| "`perspective` goes on the scene element, right?" | The property applies to the *children* of the element it's set on — the tilt rig must be a separate child inside a perspective viewport, or use the `perspective()` transform function on the rig itself and lose the shared vanishing point. One camera per scene. |
| "The caption is readable on the backdrop layer" | Far planes are smaller (foreshortened), often tilted, and often sit on variable backdrops — exactly what visionOS's dynamic scaling exists to prevent. Body text stays on the nearest flat plane; captions over media sit on measured scrims. |
| "`z-index` and `translateZ` are the same thing" | `z-index` is paint order in a flat plane — no foreshortening, no parallax, no shadow scaling. Only `translateZ` inside a perspective context creates depth, and it silently does nothing once a grouping property flattens the context. |
| "Mobile users would love the gyro parallax" | Device-orientation-driven motion on a moving/transport device is a motion-sickness multiplier, and most phones are touch-only (no pointer to parallax with). The ≤ 640 px ladder flattens the scene; the flat layout is the product. |
| "Reduced motion means deleting the depth tokens" | Reduced motion removes *movement*, not *composition*: static `translateZ` depth, shadows, and the flat reading order all stay — only the rig tilt, transitions, and self-running animation stop. (Fades/opacity are explicitly not motion animation.) |

## Red Flags

Stop and reconsider if you see:

- **`preserve-3d` declared but the scene renders flat** — a grouping property (overflow/opacity<1/filter/mask/blend) is somewhere on the chain; audit by grep, the failure is silent.
- **Pointer parallax with no `prefers-reduced-motion` check** — the classic 2.3.3 violation; gate in JS *and* CSS.
- **Body text on the far layer or on a steep tilt** — legibility dies at distance; promote it or cut it.
- **Two hero layers** — hierarchy is now ambiguous; demote one to near.
- **Unclamped tilt (> 5° or raw pointer math)** — comfort bound violated; clamp to the token.
- **Interactive elements stacked on the same sightline** — hit-testing ambiguity; offset in X/Y as well as Z.
- **Contrast measured only at rest** — the tilt brings brighter backdrop regions behind translucent panels; measure worst-case backdrops (glow, media) too.
- **A self-running scene animation with no pause control** — 2.2.2 territory; add pause/stop/hide or make it interaction-triggered and consent-gated.
- **Dozens of `preserve-3d` elements on a mobile page** — entry-level GPU budgets flatten the frame rate; one scene, ≤ 6 layers.
- **Modals/portals breaking inside the scene** — `perspective` creates a stacking context and a `position: fixed` containing block; render overlays outside the viewport element.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Flatten test: at ≤ 640 px (or `perspective: none`) the page reads complete — decoration lost, information intact.
- [ ] Reduced-motion emulation: rig static, transitions gone, shadow bloom retained; JS handler confirmed inert (no `--tilt-*` writes).
- [ ] Tab test: focus order equals reading order at every breakpoint; depth changed nothing.
- [ ] Grouping-property audit: grep the camera chain for `overflow|opacity|filter|mask|clip|mix-blend` — only sanctioned hits.
- [ ] Contrast re-run: both themes, ink/muted/ring/CTA, plus worst-case glow backdrop and scrimmed caption.
- [ ] Camera audit: one perspective root, one hero layer, tilt clamped, far layer text-free.
- [ ] Touch/no-JS: parallax inert, scene static, layout correct (custom-property defaults).
- [ ] `prefers-color-scheme`, `prefers-contrast: more`, `forced-colors` each produce a correct state.
- [ ] Performance spot-check: no long-frame jank while parallaxing (compositor-only writes).
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: real headset/OS-level reduce-motion toggles and device-farm GPU profiling — DevTools emulation of `prefers-reduced-motion`, the consent-gate code review, and the compositor-only transform design are the substitutes.)*

## See Also

- Related skill: `liquid-glass-ui` — visionOS's glass *material* is the natural surface for spatial panels; keep the blur-budget and `@supports` frost-fallback rules when combining.
- Related skill: `bento-grid-ui` — spatial decks frequently compose bento content; the two share the DOM-order law (depth and grid maps are both visual-only reordering).
- Related skill: `glassmorphism-ui` — translucent spatial panels inherit its contrast rules (text-over-translucency needs a measured scrim).
- Reference doc: `examples/spatial.css` (camera chain + tokens + escape hatches), `examples/SpatialScene.tsx` (consent-gated parallax rig), `examples/index.html` (depth-deck demo with dark/light and 3 breakpoints).
