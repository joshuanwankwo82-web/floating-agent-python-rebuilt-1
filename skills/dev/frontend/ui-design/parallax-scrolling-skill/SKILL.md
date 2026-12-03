---
name: parallax-scrolling-ui
description: Implements Parallax Scrolling — differential-rate depth where background layers drift slower than the stable content plane as the user scrolls, built on CSS scroll-driven animations (`animation-timeline: scroll()/view()`) with a rAF spring-parity engine fallback. Use when asked for "parallax scrolling", "parallax effect", "scrolling depth layers", "scroll-driven animation", "layered scroll", or a "reading progress bar". Triggers on: "parallax", "scroll timeline", "depth on scroll". Do not use for core content pages where motion serves no narrative purpose, for text/interactive elements (they ride the stable plane — never a layer), or without a reduced-motion flat fallback (WCAG 2.3.3 names parallax explicitly).
license: MIT
compatibility: Engine A (CSS scroll-driven) needs `animation-timeline: scroll()/view()` — Chrome/Edge 115+, Firefox 132+, Safari 18+, ~84% global, always `@supports`-gated. Engine B (rAF parity) is ~60 lines of vanilla JS (IntersectionObserver-gated, spring-integrated), zero dependencies. Both engines are transform/`translate`-only — no layout, no paint.
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, parallax, scroll-driven-animations, animation-timeline, depth, storytelling, wcag-2-3-3, vestibular, performance]
  updated: "2026-12-01"
---

# Parallax Scrolling UI

## Overview

Parallax scrolling creates depth through **velocity ratios**: as the user scrolls, background layers drift slower than the foreground, mimicking the depth perception of a landscape seen from a moving vehicle. The lineage runs from **Disney's multiplane camera** (1930s — artwork at different distances from the lens), through **side-scroller layers** (Super Mario Bros, 1980s), into web design around the late 2000s with mainstream attention in **2011–2012 (Nike's "Better World")**, then the library era (skrollr, ScrollMagic, Rellax, lax.js, GSAP ScrollTrigger, locomotive-scroll), and today's compositor era: **CSS scroll-driven animations** — `animation-timeline: scroll()` (root/container progress; parallax + reading bars) and `view()` (an element's crossing of the viewport; per-layer drift and reveals) — which swap the animation clock for scroll position, run **off the main thread** with zero listeners, cause no layout or paint on transform/opacity, and reverse automatically when you scroll up. The rate canon: 3–5 layers — distant background at **20–30%** of scroll speed, midground at **50–60%**, foreground content at **100%** (the stable plane, never transformed), optional overlay at **110–130%** passing through the scene. The engine math (starc007 `parallax.tsx`): progress p ∈ [0,1] as an element crosses the viewport (`offset: ["start end", "end start"]`), drift **symmetric around the element's natural position** — travel = speed × 100px, +travel at p=0, −travel at p=1; speed 0.1–0.5 reads best; positive = foreground (faster), negative = background (slower) — smoothed by a deliberately loose spring (stiffness 120, damping 30, mass 0.6). What makes this shippable rather than a 2012 relic is the a11y core: the W3C **names "parallax effects when scrolling" in WCAG 2.3.3 Animation from Interactions** (AAA) — vestibular disorders affect roughly 35% of adults over 40 — so motion is **opt-in** via `prefers-reduced-motion: no-preference`, reduced motion flattens the scene (layers hold still; the composition reads complete), and the motion is never the only route to content. And the perf law: transform/`translate` only, `background-attachment: fixed` **banned** (it renders as `scroll` on iOS Safari — the compositor has no fixed-position info at scroll time — and janks on desktop), ≤ 3 differential layers, listeners (when the CSS timeline is unsupported) feed one rAF loop. Success looks like: a landscape that breathes while the words stand still — and reads identically with the motion off.

## When to Use

Use this skill when:

- A user asks for "parallax scrolling", "parallax effect", "depth layers on scroll", "scroll-driven animation", or a reading-progress bar — or shows a reference of layered scenes drifting at different rates.
- The content is **storytelling/showcase** — campaign microsites, hero scenes, portfolio moments — where depth reinforces the narrative and the user controls pacing by scrolling (scroll-linked motion is user-driven by nature: the safer motion class).
- Motion is **decoration, not information**: every word, control, and focusable element rides the stable plane.

Do NOT use this skill when:

- The page is a **core content/utility surface** (docs, forms, checkout) — motion competes with the task and strains CWV for no narrative gain.
- **Text or interactive elements** would ride a moving layer — focus + differential motion is the vestibular trigger, and moving targets hurt reading; content NEVER rides a layer.
- The composition has no foreground/background separation — a flat image gains nothing from rate differences ("an image with no separation won't suddenly gain dimension because you set it to scroll slower").
- The motion would be **the only route to content** — hidden-behind-motion content is an SC 2.1.1-adjacent failure; parallax decorates, it never gates.
- SEO-critical or mobile-first pages where the effect outweighs the CWV budget.

## Verify With What the Project Has

- [ ] Read `package.json` — animation libs (GSAP ScrollTrigger, framer-motion `useScroll`, locomotive-scroll)? Route scroll through ONE engine: the CSS timeline, the parity rAF, OR the library — never two writers on one transform.
- [ ] Feature-detect `CSS.supports('animation-timeline: view()')` / `scroll()` — the CSS engine is primary; the rAF parity engine mounts only when missing.
- [ ] Check existing scroll effects site-wide: every `background-attachment: fixed` is an iOS bug waiting to ship — replace with transform layers or the pseudo-element `position: fixed` pattern.
- [ ] Count differential layers: ≤ 3 for frame rate (the first fix when frame rate is the complaint); oversized layered imagery strains CWV.
- [ ] Verify the content plane: is ALL reading + interactivity on the stable plane? Are scene layers decorative (`aria-hidden`, `pointer-events: none`)?
- [ ] Check the reduced-motion story: `@media (prefers-reduced-motion: no-preference)` opt-in wrapping the motion (CSS-first), plus a site-level motion toggle if one exists.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Scene composition | Yes | 2–3 art layers + 1 stable content plane | sky disc, far ridge, near ridge, headline |
| Layer rates | Yes | Drift fractions per layer (signed) | −0.15 / −0.25 / −0.45 / +0.15 |
| Scene height | Yes | Tall enough for the crossing to breathe | 70–100svh per scene |
| Motion policy | Yes | `no-preference` opt-in + flat fallback | static layers under reduce |
| Accessible name | Yes | Section/scene labels | "Parallax dusk scene" |

**Prerequisites:**

- [ ] Pixel-painted layers that read as a complete static composition (the flat fallback is the reduced-motion design, not a degradation).
- [ ] Feature detection + the parity engine staged (CSS timeline primary, rAF fallback).
- [ ] DevTools reduced-motion emulation + a CPU throttle pass (4× slowdown) for the frame-rate check.

## Outputs

| Output | Format | Location |
|---|---|---|
| Tokens + scene structure + art layers + drift engine (`view()`) + progress bar (`scroll()`) + flat fallback | CSS | `parallax-scrolling-skill/examples/parallax.css` |
| Parity engine component (progress math + loose spring + IO gate + progress-bar fallback) | React TSX (`ParallaxScene`) | `parallax-scrolling-skill/examples/ParallaxScene.tsx` |
| Universal framework ports — vanilla engine + light-DOM Web Component | JS module (`parallax.js`) | `parallax-scrolling-skill/examples/parallax.js` |
| Standalone visual demo (dusk strata ×2 scenes, rate table, dual-engine wiring) | HTML (self-contained) | `parallax-scrolling-skill/examples/index.html` |
| Absorbed reference sources | TSX (fetched) | `parallax-scrolling-skill/research/parallax.tsx`, `research/scroll-progress.tsx` |
| Usage decisions + rate canon + measured palette | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Compose the scene:** 2–3 art layers with real foreground/background separation + the stable content plane. Paint layers that read as a complete flat image (that's the reduced-motion design).
2. **Step 2 — Assign rates:** per the canon — background −0.2…−0.3, midground −0.4…−0.5, overlay +0.1…+0.3, content 0. Ship as tokens (`--plx-speed-*`); travel = speed × 100px, symmetric.
3. **Step 3 — Build the CSS engine:** `@media (prefers-reduced-motion: no-preference)` wraps `@supports (animation-timeline: view())` wrapping `animation: plx-drift linear both; animation-timeline: view();` — the keyframes run from `+travel` to `−travel` on `translate`. Add the `scroll(root block)` progress bar the same way.
4. **Step 4 — Stage the parity engine:** feature-detect; when `view()` is unsupported, mount the rAF engine (one loop, IO-gated layers, the loose spring, `translate` writes) on the same layers. Never both at once.
5. **Step 5 — Gate everything:** scene layers are `aria-hidden` + `pointer-events: none`; content rides the stable plane; ≤ 640px halves travel via `--plx-damp`; reduced motion kills animation + drift + resets the progress bar to a static state.
6. **Step 6 — Verify:** layers drift at visibly different rates and return exactly to rest at scene edges; scroll-up rewinds; reduced motion = flat complete composition; CPU-throttled scroll stays smooth; no iOS `background-attachment: fixed` anywhere.

## Architecture / Design Principles

### Principle 1 — Depth is a velocity ratio (the rate canon)

```css
.plx__layer--ridge-far  { --plx-speed: -0.25; }  /* distant: 20-30% canon  */
.plx__layer--ridge-near { --plx-speed: -0.45; }  /* midground: 50-60%      */
.plx__layer--overlay    { --plx-speed:  0.15; }  /* pass-through: 110-130% */
/* content: NO layer class — the stable plane moves at 100%, always */
```

Rationale (girardmedia's canon): the typical composition uses three to five layers — a distant background moving at 20–30% of scroll speed, a midground at 50–60%, foreground content at 100%, optional overlay at 110–130% creating the sense of passing through the scene. The drift is a **fraction of the element's travel through the viewport**, not a pixel constant — so the same token scales across scene heights and viewports. Speed 0.1–0.5 reads best (parallax.tsx's documented range); beyond ±0.5 the layer decouples from the scene and reads as a bug. Content at 100% is not a "slow layer" — it is the plane the scene is *about*.

### Principle 2 — The crossing math: symmetric drift around natural position

```tsx
const p = (window.innerHeight - rect.top) / (window.innerHeight + rect.height);
const target = speed * 100 * (1 - 2 * p);   // +travel at p=0, -travel at p=1
```

Rationale (parallax.tsx, ported verbatim): progress 0→1 as the element crosses the viewport (`offset: ["start end", "end start"]` — the element's start meets the viewport's end, then its end meets the viewport's start); the drift maps that progress to a **symmetric** range around the element's natural position, so the layer is exactly at rest when centered and at full offset at the scene edges. The CSS-native equivalent is the `view()` timeline: `@keyframes plx-drift { from { translate: 0 calc(var(--plx-speed) * var(--plx-damp) * 100px); } to { translate: 0 calc(… * -100px); } }` — one keyframe pair shared by every layer, individualized by a single custom property. The smoothing spring is deliberately loose (stiffness 120, damping 30, mass 0.6): it trails the scroll smoothly without the snap of UI springs.

### Principle 3 — Scroll is the clock; the compositor does the work

```css
@media (prefers-reduced-motion: no-preference) {
  @supports (animation-timeline: view()) {
    .plx__layer { animation: plx-drift linear both; animation-timeline: view(); }
  }
}
```

Rationale (the scroll-driven canon, verified across five sources): `animation-timeline: scroll()` ties an animation to a scroll container's position (root progress bars, scene-wide drift); `view()` tracks an element's visibility crossing (per-layer parallax, reveals); `animation-range` bounds the active window; named timelines (`scroll-timeline-name`) decouple the animated element from the scroller. These run **off the main thread** and "cause no layout or paint" on transform/opacity — the difference between 2012's janky scroll-listener parallax and a 60fps scene. The same `@keyframes` work time-based or scroll-driven (dual use); support is Chrome/Edge 115+, Firefox 132+, Safari 18+, ~84% globally — hence `@supports` with a visible fallback: without the gate, layers are simply static (which is also the no-JS story). `animation-timeline` must be set AFTER the `animation` shorthand (shorthand resets it).

### Principle 4 — The law: opt-in motion, flat fallback, stable plane

```css
@media (prefers-reduced-motion: reduce) {
  .plx__layer { animation: none !important; translate: 0 0 !important; }
  .plx__progress { animation: none !important; transform: scaleX(0.5); }
}
```

Rationale (WCAG 2.3.3, verified): the W3C names "parallax effects when scrolling" among animations from interactions that must be disableable — vestibular disorders affect ~35% of adults over 40, and differential-rate motion is a known trigger. The robust pattern is CSS-first opt-in: wrap the motion in `@media (prefers-reduced-motion: no-preference)` (not "add a reduce override later"), so unsupported/reduced contexts get the flat scene by default. The flat fallback must read as a complete composition — layers hold their natural positions (the drift is symmetric around rest, so rest IS the flat design). Two structural companions: content NEVER rides a moving layer (moving targets hurt reading; focus inside differential motion is the trigger), and the motion is never the only route to content. A site-level motion toggle ("respect both OS preference and user toggle") is the beyond-AAA enhancement.

### Principle 5 — The perf law: transforms, three layers, no fixed attachment

```css
.plx__layer { translate: 0 0; will-change: translate; }  /* compositor-only */
/* BANNED: background-attachment: fixed — iOS Safari renders it as scroll
   (compositor paint has no fixed info at scroll time); janks on desktop. */
```

Rationale (verified across three sources): parallax costs live in paint and scroll handlers — so animate ONLY transform/`translate`/opacity (never `background-position` — repaint; never `top`/`margin` — layout), cap differential layers at ~3 ("get layer count down to three or fewer first" when frame rate is the complaint), and replace `background-attachment: fixed` with transform-based layers or the pseudo-element `position: fixed` pattern (GPU-composited, iOS-consistent). When the JS engine runs, ONE rAF loop feeds all layers, each gated by IntersectionObserver (`rootMargin: '20% 0px'`) so off-screen layers cost nothing; scroll listeners, where unavoidable, are `{ passive: true }` and throttled by the loop. Mobile damps rather than removes: small viewports amplify perceived differential motion, so `--plx-damp: 0.5` halves travel at ≤ 640px (reduced motion still governs first).

## State Management / Data Handling

Parallax state is derived, per-layer, per-frame — never stored:

```tsx
// every layer, every frame (gated by IntersectionObserver visibility):
const p = (vh - rect.top) / (vh + rect.height);        // crossing progress
const target = speed * 100 * (1 - 2 * p);              // symmetric drift
// spring integrate (the loose follow), then write transform only:
const a = (120 * (target - drift) - 30 * vel) / 0.6;
vel += a * dt; drift += vel * dt;
el.style.transform = `translateY(${drift.toFixed(2)}px)`;
```

**Rules:**

- No scroll-position state: progress is recomputed from `getBoundingClientRect()` per frame — the rect IS the state; storing stale offsets desyncs on resize/reflow. (The rect read is per-layer in the loop — acceptable because layers are IO-gated to ~2–3 visible.)
- The reduced-motion preference is live state: flipping it mid-session clears transforms immediately (`el.style.transform = ''`).
- The CSS engine holds ALL state in the timeline — the JS engine exists only as parity; feature-detect once at mount, never run both writers.
- The progress bar derives from `scrollY / (scrollHeight − innerHeight)` — clamp the denominator against zero-height documents.
- Never write per-frame React state (60fps re-renders are waste): refs + direct style writes; React state only for mount/unmount decisions.

## Quality Standards

### The flat-fallback gate (WCAG 2.3.3 — this trend's structural law)

Enable reduced motion: every layer holds its natural position, the scene reads as a complete static composition, the progress bar rests at a visible static state, and every word/control is exactly where it was. Disable it: the layers drift at their assigned rates and return to rest at scene edges — scroll up rewinds. The fallback is verified as the *primary* design, not as an afterthought.

### The stable-plane gate (content safety)

Tab through the page: focus never lands inside a moving layer (scene art is `aria-hidden` + `pointer-events: none`). Screen-reader output: scene art contributes nothing; the content plane carries everything. Visually: text never sits on a plane whose velocity differs from the scroll (no reading against differential motion).

### Contrast — the measured dusk palette (SC 1.4.3, both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#f2f4fa` on stage `#0e1420` | **16.76:1** | AAA |
| muted `#9aa5bd` on stage | **7.45:1** | AA+ ✓ |
| sun accent `#f4b860` vs stage (both directions) | **10.42:1** | ✓ |
| focus ring `#ffd166` on stage | **12.78:1** | ✓ |
| white on action `#3d5af1` (+ boundary vs stage) | **5.34:1 (3.45:1)** | ✓ both tests |
| ridges `#1b2740` / `#263a5c` vs stage | **1.24 / 1.62:1** | scene art (decor — no text) |
| panel `#141c2c` vs stage | **1.08:1** | decorative only |
| light: ink `#151a24` on stage `#eef1f7` | **15.40:1** | AAA |
| light: muted `#4d5a72` on stage | **6.14:1** | AA+ ✓ |
| light: focus `#8a5a00` on stage | **5.24:1** | ✓ |
| light: sun `#b7791f` (scene boundary) | **3.22:1** | decor accent |

### Motion & performance integrity (the engine gate)

Feature detection decides the engine (CSS timeline primary; rAF parity only when missing — never both); ≤ 3 differential layers; transform/`translate`-only writes; zero `background-attachment: fixed`; scroll listeners passive + loop-throttled; IO-gated layers (off-screen = free); 4× CPU throttle keeps the scroll smooth.

## Responsive / Compatibility / Portability

- Engine A support: Chrome/Edge 115+ (Jul 2023), Firefox 132+ (Oct 2024), Safari 18+ — ~84% globally; `@supports` gates everything, and the fallback (static layers) is a valid design, not breakage.
- Engine B is vanilla rAF (~60 lines) — works everywhere IO works; the same file is the Web Component (`<plx-layer>`) usable from plain HTML/Vue/Svelte/Angular; React uses `ParallaxScene.tsx`.
- **≤ 640px: damp, don't remove** — `--plx-damp: 0.5` halves travel; scene min-height shrinks; reduced motion still governs first. Below that, 1–2 layers read better than 3 on low-end GPUs.
- Viewport-height instability on mobile (toolbar show/hide) argues for `svh` units on scenes — the drift derives from the rect each frame, so it self-corrects.
- Test at **320 px (damped), 768 px, 1024 px, 1440 px** + reduced-motion (flat) + CPU-throttled (smooth) + scroll-up rewinds. Portability: the CSS engine is framework-free; the parity engine is 60 lines with no dependencies; Vue/Svelte ports register the same `<plx-layer>` or call `createParallaxLayer`.

## Loading, Errors & Edge Cases

**Rules:** if layer images fail, the flat scene still reads (layers are painted gradients/shapes here — never let a broken asset hollow the scene); feature detection runs once at mount — a browser gaining mid-session support doesn't hot-swap engines (reload is fine); window resize re-derives everything (the per-frame rect read absorbs it — but a `ResizeObserver` on the scene can re-damp travel); `forced-colors` flattens art to Canvas + CanvasText borders (the scene becomes an outline drawing — still complete); the progress bar handles zero-height documents (clamp the denominator); **unthrottled scroll listeners are the 2012 bug** — if a listener must exist, it feeds the rAF loop and is `{ passive: true }`; never animate `translate` AND `transform` on the same element (they compose — pick one property family per layer; this skill uses `translate` in CSS keyframes and `transform: translateY()` in the JS parity path — never on the same element simultaneously, which the either/or engine switch guarantees).

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Girard Media — Parallax Scrolling for Storytelling | https://girardmedia.com/blog/parallax-scrolling-storytelling | **The rate canon**: distant 20–30% / midground 50–60% / foreground 100% / overlay 110–130%; 3–5 layers; IO + threshold reveals; GSAP ScrollTrigger + framer `useScroll`; pin + stagger patterns | 2026-12-01 | Community (studio blog) |
| 2 | Studio Liddell — What Is Parallax Scrolling and How Studios Use It | https://studioliddell.com/news/what-is-parallax-scrolling-and-how-studios-use-it | The multiplane lineage (1930s), the depth-perception explanation, mobile/CWV cost framing | 2026-12-01 | Community (studio blog) |
| 3 | Innerview — Parallax Scrolling in UX Design | https://innerview.co/blog/parallax-in-ux-design-enhancing-user-experience-with-dynamic-scrolling | **The web history**: late-2000s arrival, Nike "Better World" 2011–2012 mainstream, library era (skrollr/ScrollMagic/lax), rAF + throttle canon | 2026-12-01 | Community |
| 4 | Muffin Group — Parallax Scrolling Website Examples | https://muffingroup.com/blog/parallax-scrolling-websites/ | The Super Mario layer origin, the JS process (scroll → percentage → transform), library landscape (GSAP/Locomotive/Rellax/ScrollMagic), effect taxonomy | 2026-12-01 | Community (vendor) |
| 5 | CSS Awards — CSS Scroll-Driven Animations Guide (2026) | https://cssawwwards.com/blog/css-scroll-driven-animations-guide-2026 | **The support table + API canon**: Chrome 115+/FF 132+/Safari 18+, ~84%; scroll() vs view(); progress-bar recipe; @supports pattern | 2026-12-01 | Reputable (curator) |
| 6 | CSSTools — CSS Scroll-Driven Animations: No JavaScript Required | https://csstools.io/blog/css-scroll-driven-animations | Same @keyframes time/scroll dual use; multiple timelines per element; visible-by-default fallback; reduced-motion kill switch | 2026-12-01 | Community |
| 7 | Refract Tools — Scroll-Driven Animations: view(), scroll() and Ranges | https://refracttools.com/blog/css-techniques/scroll-driven-animations-css/ | animation-range entry/cover grammar; named timelines; off-main-thread framing; parallax = scroll() | 2026-12-01 | Community |
| 8 | disane.dev — CSS Scroll-Driven Animations (No JS) | https://blog.disane.dev/en/css-scroll-driven-animations-no-javascript-required | The pure-CSS parallax recipe (`view()` + translateY ±50px), scroll() axis/scroller grammar, progressive-enhancement block | 2026-12-01 | Community |
| 9 | Peasy — Scroll-Driven Animations Guide | https://peasytools.com/guides/scroll-driven-animations-css-guide/ | Spec overview: scroll()/view() timelines replace scroll listeners; IO still needed for non-CSS side effects | 2026-12-01 | Community |
| 10 | TestParty — How Do You Meet WCAG 2.3.3 Animation from Interactions? | https://testparty.ai/blog/wcag-animation-interactions-guide | **The a11y law**: parallax named as a top violation; vestibular disorders ~35% of adults 40+; `no-preference` opt-in pattern; OS toggle paths; toggle-implementation pattern | 2026-12-01 | Reputable (a11y vendor) |
| 11 | WPDean — What Is Parallax Scrolling in Web Design? | https://wpdean.com/what-is-parallax-scrolling-in-web-design/ | W3C names parallax in WCAG 2.1 (2018); background-attachment: fixed unreliable on iOS (caniuse); transform-based is current; **fix order: ≤3 layers first** | 2026-12-01 | Community |
| 12 | FixTools — CSS Fixed Background Attachment: Parallax Guide | https://www.fixtools.io/css-tool/css-fixed-background-attachment | **The iOS mechanics**: why fixed fails on iOS Safari (compositor paint lacks fixed info), the pseudo-element `position: fixed` GPU-composited alternative, mobile-disable breakpoint, reduced-motion wrap | 2026-12-01 | Community |
| 13 | Lovable — Scrolling Designs: 8 Patterns | https://lovable.dev/guides/scrolling-designs-patterns-when-to-use | When to use/avoid parallax (campaigns yes, core/mobile/SEO no); fixed-attachment fails iOS — transform-based per CSS-Tricks; single-direction alternatives at zoom (WCAG) | 2026-12-01 | Community |
| 14 | TheWCAG — 2.3.3 Animation from Interactions | https://thewcag.com/criteria/2.3.3 | AAA criterion text; the myth correction (**reduced motion governs ALL motion — JS included**); testing checklist | 2026-12-01 | Community (a11y reference) |
| 15 | starc007/ui-components — motion directory (parallax.tsx) | https://github.com/starc007/ui-components/tree/main/components/motion | **The implementation corpus absorbed into this skill (user-directed)**: `parallax.tsx` fetched — `offset: ["start end", "end start"]` crossing progress, symmetric ±travel = speed × 100, PARALLAX_SPRING {120, 30, 0.6}, speed 0.1–0.5 range, reduced motion → `style = {}`; saved to `research/` | 2026-12-01 | Community (open-source, fetched) |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Ref #15's `parallax.tsx` and `scroll-progress.tsx` fetched raw this session and saved to `research/`; the rest search-verified with content captured above.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/parallax.css` | `L45–L62` | `:root` tokens | **Reuse as-is** — layer rates as tokens, measured dusk palette |
| 2 | `examples/parallax.css` | `L64–L77` | light scheme | **Reuse as-is** — token retune with re-measured rungs |
| 3 | `examples/parallax.css` | `L79–L105` | scene structure | **Reuse as-is** — stable-plane discipline (content above art, z-layers) |
| 4 | `examples/parallax.css` | `L107–L146` | art layers | **Reuse as-is** — `translate: 0 0` at rest, clip-path ridges, sun/overlay art |
| 5 | `examples/parallax.css` | `L148–L168` | THE ENGINE | **Reuse as-is** — `no-preference` + `@supports view()` + symmetric `plx-drift` keyframes |
| 6 | `examples/parallax.css` | `L170–L189` | progress bar | **Reuse as-is** — `scroll(root block)` canon + static fallback |
| 7 | `examples/parallax.css` | `L191–L204` | content sections | **Reuse as-is** — the stable plane's typography + rate-table styles |
| 8 | `examples/parallax.css` | `L206–L209` | focus ring | **Reuse as-is** — measured ring both themes |
| 9 | `examples/parallax.css` | `L211–L230` | escape hatches | **Reuse as-is** — reduced-motion flat gate, contrast, forced-colors |
| 10 | `examples/parallax.css` | `L234–L237` | mobile damping | **Reuse as-is** — `--plx-damp: 0.5` at ≤ 640px |
| 11 | `examples/ParallaxScene.tsx` | `L1–L34` | doctrine header | **Reuse as-is** — the math + law documented where they're implemented |
| 12 | `examples/ParallaxScene.tsx` | `L35–L49` | spring + motion hook | **Reuse as-is** — the loose follow constants + live reduced-motion |
| 13 | `examples/ParallaxScene.tsx` | `L51–L65` | props contract | **Adapt** — signed speed, axis, spring toggle |
| 14 | `examples/ParallaxScene.tsx` | `L67–L121` | `ParallaxLayer` | **Adapt** — IO gate, crossing math, hand-integrated spring, transform-only writes |
| 15 | `examples/ParallaxScene.tsx` | `L123–L146` | `ParallaxProgressBar` | **Adapt** — scroll(root) CSS-first, rAF scaleX fallback |
| 16 | `examples/ParallaxScene.tsx` | `L148–L164` | usage doc | **Adapt** — the rules comment |
| 17 | `examples/parallax.js` | `L1–L18` | doctrine header | **Reuse as-is** — framework map + mount-when-missing rule |
| 18 | `examples/parallax.js` | `L20–L62` | spring + shared loop | **Adapt** — one rAF for all layers, per-layer spring state, reduced-motion clear |
| 19 | `examples/parallax.js` | `L63–L95` | `createParallaxLayer` | **Adapt** — the vanilla registration API + destroy |
| 20 | `examples/parallax.js` | `L97–L111` | `initParallax` + detect | **Adapt** — `data-plx` auto-init + `cssTimelineSupported()` |
| 21 | `examples/parallax.js` | `L111–L136` | `<plx-layer>` WC | **Adapt** — light-DOM layer, aria-hidden by contract |
| 22 | `examples/parallax.js` | `L138–L153` | usage doc | **Adapt** — mount-only-when-missing snippet |
| 23 | `examples/index.html` | `L7–L136` | inline CSS | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 24 | `examples/index.html` | `L139–L208` | markup | **Adapt** — two scenes + rate table, `data-plx` layers, aria-hidden art |
| 25 | `examples/index.html` | `L210–L269` | parity script | **Adapt** — feature detection + progress/layer fallbacks, the same spring |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (parallax.css L148–L168) — Reuse as-is */
@media (prefers-reduced-motion: no-preference) {   /* motion is OPT-IN  */
  @supports (animation-timeline: view()) {         /* support-gated     */
    .plx__layer {
      animation: plx-drift linear both;
      animation-timeline: view();                  /* scroll is the clock */
    }
  }
}
@keyframes plx-drift {
  from { translate: 0 calc(var(--plx-speed, -0.3) * var(--plx-damp, 1) * 100px); }
  to   { translate: 0 calc(var(--plx-speed, -0.3) * var(--plx-damp, 1) * -100px); }
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Engine inventory (which scroll libraries exist), `background-attachment: fixed` hunt |
| `write_file` | Write | Create/extend `parallax.css`, engines, demo |
| `bash` (python/curl) | Execute + network | Contrast scripts; grep audits; fetching reference sources (raw.githubusercontent) into `research/`; **must never** delete files, install packages, or touch anything outside the skill folder |
| Keyboard (manual) | External | Stable-plane pass (focus never inside a moving layer) |
| DevTools Rendering panel | External UI | `prefers-reduced-motion` emulation (flat gate), CPU throttle (frame-rate check) |
| `fetch_page` / `web_search` | Network (agent) | Re-verify the scroll-driven API surface, 2.3.3 text, and rate canon before citing |

**Never:** animate `background-position`, `top`, `margin`, or `width` for drift; ship `background-attachment: fixed` for parallax; put text/focusables on a moving layer; exceed ~3 differential layers; run two engines on one transform; let scroll handlers write styles directly (loop-throttle, passive); skip the `no-preference` opt-in wrap; let the motion gate any content.

## Guardrails & Constraints

- **Hard rule 1 — The flat-fallback gate:** motion is wrapped in `@media (prefers-reduced-motion: no-preference)`; reduced motion = layers at natural position, complete static composition, live-tracked.
- **Hard rule 2 — The stable-plane gate:** ALL content, controls, and focusables ride the 100% plane; scene layers are `aria-hidden` + `pointer-events: none` decoration.
- **Hard rule 3 — The rate canon:** background −0.2…−0.3, midground −0.4…−0.5, overlay +0.1…+0.3, content 0; travel = speed × 100px symmetric; speed beyond ±0.5 is a bug.
- **Hard rule 4 — The perf law:** transform/`translate`-only writes; ≤ 3 differential layers; `background-attachment: fixed` banned; one rAF loop, IO-gated layers, passive listeners.
- **Hard rule 5 — One engine:** CSS `view()/scroll()` timeline primary (`@supports`-gated); the rAF parity engine mounts only where unsupported; never both.
- **Hard rule 6 — Symmetric drift:** layers rest exactly at their natural position when scene-centered; the flat design IS the rest state.
- **Hard rule 7 — Mobile damping:** `--plx-damp: 0.5` at ≤ 640px; scene heights in `svh`.
- **Hard rule 8 — Measured surfaces:** both themes' ink/muted/sun/focus/action pairs measured; scene art is decoration (no text on ridges).

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "prefers-reduced-motion only affects CSS animations" | The WCAG myth, named verbatim in the criteria references: reduced motion governs ALL motion — JS parallax included. The parity engine checks the query every frame and clears transforms when it flips. |
| "background-attachment: fixed is one line — why layers?" | One broken line: iOS Safari renders it as `scroll` (the compositor has no fixed info at scroll time) and it janks desktop scrolling. Transform layers or the pseudo-element `position: fixed` pattern are the current canon. |
| "More layers = more depth" | Frame rate IS the depth. Past ~3 differential layers the scroll stutters and the illusion dies — the first fix when frame rate is the complaint is layer count. |
| "I'll listen to scroll and set styles directly" | That's the 2012 jank: unthrottled listeners fire dozens of times per second on the main thread. The CSS timeline runs off-thread with zero listeners; the JS fallback funnels every layer through ONE rAF loop with IO gates. |
| "Text can ride a slow layer, it's only a little slower" | Reading against differential motion is exactly the vestibular trigger and a comprehension killer. Content rides the stable plane — decoration moves, words don't. |
| "The animation needs a duration" | Scroll-driven animations swap the clock for scroll position — `animation: plx-drift linear both` with NO duration, then `animation-timeline: view()`. (And set the timeline AFTER the shorthand — the shorthand resets it.) |
| "Reduced-motion users can scroll, so they still get parallax" | Scroll-linked is user-triggered but still motion — 2.3.3 names parallax effects when scrolling explicitly. The flat fallback is the design, not a concession. |

## Red Flags

Stop and reconsider if you see:

- **`background-attachment: fixed` anywhere** — the iOS bug; replace with transform layers.
- **Text or focusable elements inside a transformed layer** — the stable-plane violation.
- **No `@media (prefers-reduced-motion: no-preference)` wrap** — the 2.3.3 failure; motion must be opt-in.
- **`animation-duration` on a scroll-driven animation** — the timeline IS the clock; a duration reintroduces time.
- **A scroll listener writing styles directly** — unthrottled main-thread churn; loop-throttle it or use the CSS engine.
- **More than ~3 differential layers** — the frame-rate killer; consolidate art.
- **Two engines writing one layer's transform** — feature-detect and pick one.
- **`animation-timeline` declared BEFORE the `animation` shorthand** — the shorthand resets it to `auto`.
- **Asymmetric drift (layer never at rest)** — the crossing math was skipped; layers must rest at natural position mid-scene.
- **A flat fallback that looks broken** (empty gaps where layers should be) — the rest state must be a complete composition.
- **`will-change` on every element on the page** — promote only the drifting layers; promotion costs memory.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Rate test: layers drift at visibly different rates; each rests exactly at natural position when scene-centered.
- [ ] Rewind test: scrolling up rewinds the scene (scroll is the clock).
- [ ] Flat test: reduced motion = complete static composition; layers at rest; progress bar static.
- [ ] Stable-plane test: tab-through never enters a moving layer; screen-reader output carries content only.
- [ ] Engine test: `@supports` detection mounts exactly one engine; toggling support (DevTools) swaps cleanly.
- [ ] Perf test: 4× CPU throttle + scroll = no jank; ≤ 3 differential layers; zero `background-attachment: fixed`.
- [ ] Progress test: the bar tracks root scroll and rests at its static state under reduce.
- [ ] Mobile test: ≤ 640px halves travel (`--plx-damp`); `svh` scene heights survive toolbar show/hide.
- [ ] Contrast re-run both themes (ink/muted/sun/focus/action).
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: real vestibular user testing and iOS device passes — the reduced-motion emulation, the flat-fallback gate, and the throttle check are the substitutes.)*

## See Also

- Related skill: `spatial-ui` — the depth sibling: the camera/transform discipline and the fixed-containing-block caveat apply to perspective-based parallax variants.
- Related skill: `liquid-cursor-reveal` — the motion-governance sibling: its reduced-motion gates and single-rAF discipline are the same law applied to pointer-following.
- Related skill: `maximalism-ui` — the 2.2.2 sibling: autonomous motion needs a pause control; scroll-linked motion needs a flat fallback — know which class your effect is in.
- Related skill: `bento-grid-ui` — the stable-plane sibling: both skills insist the reading order/content plane survives the visual treatment untouched.
- Related skill: `glassmorphism` — the hero-scene companion: frosted panels sit well ON the stable plane of a parallax scene (never on a moving layer).
- Reference sources: `research/parallax.tsx` (the crossing math + loose spring, fetched), `research/scroll-progress.tsx` (the scroll-progress companion pattern).
- Reference doc: `examples/parallax.css` (the dual-engine CSS), `examples/ParallaxScene.tsx` (parity React engine), `examples/parallax.js` (universal ports), `examples/index.html` (dusk-strata demo).
