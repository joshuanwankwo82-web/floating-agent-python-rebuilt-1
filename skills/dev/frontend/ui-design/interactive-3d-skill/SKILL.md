---
name: interactive-3d-websites
description: Build interactive 3D websites — scroll-driven camera flights, pointer-tilt scenes, drag-to-orbit carousels, and canvas/WebGL scenes with frame budgets and full accessibility — in CSS 3D + a zero-dependency software-canvas tier + a Three.js WebGL tier, as CSS + React TSX + universal JS + Web Component with a self-contained master demo. Use when [the user asks for an interactive 3D website, 3D scroll experience, WebGL hero scene, 3D carousel, drag-to-rotate object, scroll camera flight, a Three.js-style site, or loading .glb/.fbx 3D models into a scene]. Triggers on: "interactive 3D", "3D website", "WebGL", "three.js", "scroll camera", "3D carousel", "drag to rotate", "3D hero", "glb", "fbx", "3D model". Do not use for [2.5D parallax without perspective (parallax-scrolling-skill), flat spatial layout systems (spatial-ui-skill), material/surface styling (soft-realism-skill), or game development].
license: MIT
compatibility: Any modern browser (perspective, transform-style, custom properties; IntersectionObserver, Pointer Events). Tier 3 (WebGL + .glb/.fbx models) requires `three` (npm i three, or an in-browser import map + `fflate` for FBX) — tiers 1–2 need nothing.
metadata:
  version: "1.1.0"
  author: "Arena Agent — measured UI trend series"
  tags: [interactive-3d, webgl, threejs, css-3d, scroll-camera, canvas, carousel, performance-budget, accessibility, web-components]
  updated: "2026-12-01"
---

# Interactive 3D Websites

## Overview

Interactive 3D websites make the user's input drive a camera: scroll flies it along a path, the pointer tilts the world, drag orbits an object. This skill ships THREE tiers so the trend never depends on a dependency: **CSS 3D** (`perspective` + `preserve-3d` — carousels, scroll stages, tilt), a **software-canvas tier** (real 3D math — rotation matrices, perspective divide, depth shading — on a plain 2D canvas, zero deps), and a **WebGL tier** (Three.js patterns with the production discipline: DPR caps, draw-call budgets, offscreen pausing, poster fallbacks). Success: 60fps or a graceful degrade, every word of content in real DOM, every motion mapped to user input (or consented and pauseable), WCAG pairs measured at the scene's worst spot, and a demo that runs offline with zero dependencies.

## When to Use

Use this skill when:

- "Make the hero 3D — it should react to my mouse / scroll" — CSS or canvas tier first.
- "Build a scroll experience where the camera flies through the product" — scroll stage (one eased progress value).
- "A 3D carousel / orbit of cards I can drag" — desandro math orbit gallery.
- "A rotating 3D object with no WebGL / no Three.js bundle" — software-canvas tier.
- "Three.js product spin with a fallback" — WebGL tier discipline (lazy-load + poster).

Do NOT use this skill when:

- The effect is layer translation without perspective (use `parallax-scrolling-skill` — no camera, no z).
- The user wants a flat spatial layout system (use `spatial-ui-skill`).
- The ask is material/photoreal surface styling (use `soft-realism-skill` — this skill's z-depth, not its materials).
- Full game development (physics, collision, game loops) — out of scope; use Babylon.js/PlayCanvas outside this skill.

## Verify With What the Project Has

- [ ] Check for an existing `three` / `@react-three/fiber` dependency — reuse the project's renderer setup and only add the discipline (DPR cap, IO pause, poster fallback) rather than a second pipeline.
- [ ] Check the existing dark-mode + reduced-motion mechanisms; this skill's ESC layers must plug into them.
- [ ] Check whether React, vanilla, or Web Components fit the codebase — all three ports here write the SAME custom properties (`--i3d-progress`, `--i3d-tilt-x/y`, `--i3d-turn`), so behavior ports, not just CSS.
- [ ] Check the deploy budget: the software-canvas tier ships zero bytes of 3D library; the WebGL tier must be lazy-loaded after content (never in the critical path).
- [ ] Audit existing canvases: uncapped `devicePixelRatio` and always-on rAF loops are the two most common pre-existing violations (the corpus has both).

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Tier choice | No | `css` (default) / `canvas` / `webgl` / mix | "canvas so no dep" |
| Scene content | Yes | DOM copy + scene intent | "3 layers that unfold on scroll" |
| Motion consent | No | reduced-motion default + manual toggle | toggle button in demo |
| Orbit cell count | No | integer ≥ 4 | 6 |
| Model (webgl tier) | No | .glb (binary glTF) + poster image | `model.glb` + `poster.webp` |

**Prerequisites:**

- [ ] Node ≥ 18 for audits; no build step needed for tiers 1–2.
- [ ] Browser targets: current Chrome/Edge/Firefox/Safari (perspective, pointer events, IntersectionObserver); CSS scroll timelines (`animation-timeline: scroll()`) are progressive enhancement ONLY — section-local camera tracks always keep the JS driver.
- [ ] WebGL tier: `npm i three @types/three` as peer dependency, loaded via dynamic import.

## Outputs

| Output | Format | Location |
|---|---|---|
| 3D system stylesheet (room, camera, world, scroll stage, orbit, canvas, escapes) | CSS | `examples/interactive-3d.css` |
| React port (Scene3D, ScrollStage, OrbitGallery, Canvas3D, WebGLScene) | TSX | `examples/Interactive3D.tsx` |
| Universal JS port (engines + auto-init + Web Components) | JS (ESM) | `examples/interactive-3d.js` |
| Master visual demo (self-contained: hero tilt, scroll flight, orbit, canvas lab) | HTML | `examples/index.html` |
| Model-tier loader (.glb/.gltf/.fbx → fit-normalized, budgeted scene) | JS (ESM · peer: three) | `examples/interactive-3d-models.js` |
| Model-tier demo (import map, progress, poster fallback) + sample asset | HTML + GLB | `examples/model-viewer.html` · `examples/assets/sample-cube.glb` (+ generator `make-sample-glb.py`) |
| Corpus (interactive 3D planet site: three.js scenes + DOM sections) | JS/HTML/CSS | `research/funtion.js`, `research/index.html`, `research/style.css` |

## Execution Protocol

1. **Step 1 — Pick the tier by budget:** CSS 3D when depth is structural (carousel, layered stage); software canvas when a single wireframe object suffices (0 deps); Three.js when you need real materials/models — and then lazy-load it. Write the decision (and the poster-fallback asset) down before coding.
2. **Step 2 — Build the room and the camera:** scene root paints the space (deep gradient + two glow halos, or the light alt); ONE `perspective` per scene (`.i3d__stage3d`), a `preserve-3d` world that reads tilt/progress from custom properties. The camera is the interface — nothing moves without an input.
3. **Step 3 — Wire input → camera:** scroll stage (260vh track, sticky view, eased `--i3d-progress` written by a self-stopping rAF), pointer tilt (±6° cap, one style write), orbit gallery (drag + prev/next + arrow keys + live region — the WCAG 2.5.7 non-drag alternatives).
4. **Step 4 — Wire the object tier:** canvas engine or Three.js with the frame budget baked in (DPR ≤ 2, pause offscreen + hidden tab, clamp dt, dispose on teardown) and the DOM/content split enforced (canvas `aria-hidden` or `role="img"` + label; text beside, never inside). For real assets, load `.glb`/`.gltf` via GLTFLoader or `.fbx` via FBXLoader (`createModelScene` / `ModelScene`) — fit-normalized, progress events, poster fallback on any failure.
5. **Step 5 — Verify:** run the Verification checklist — recompute contrast at the glow worst-spot, confirm the rAF loop actually stops when settled (log it), and test reduced-motion (snap, no auto-spin) plus the manual motion toggle.

## Architecture / Design Principles

### Law 1 — Depth is information

3D earns its place by explaining structure — "users learn through visual discovery rather than reading descriptions"; "interactive 3D should never be used simply because it looks impressive." Start with one interactive model on an otherwise static page. The corpus's DOM pattern is the rule: every scene section pairs `.info` text with its `.canvas-box` — copy beside the scene, never trapped inside it. If a flat layout communicates the same thing faster, ship the flat layout.

### Law 2 — Camera is the interface

Every motion maps to user input: scroll = camera path, pointer = capped tilt, drag = orbit. The scroll camera is **a pure function of ONE normalized progress value** — target read from scroll (passive listener), eased in the render loop (`progress += (target - progress) * 0.085`), never computed inside the handler; per-section ranges clamp so shots don't bleed. Pointer tilt caps at ±6° ("a subtle grip on the scene, not a toy"). Drag-to-orbit always ships with button + keyboard alternatives (WCAG 2.5.7 Dragging Movements). Auto-motion is the ONLY unrequested motion, and Law 5 governs it.

### Law 3 — Frame budget

60fps or degrade. Budget (mobile / desktop): DPR cap **1.25–1.5 / 1.5–2**; draw calls **50–90 / 90–160**; visible triangles **150k–300k / 500k–1.2M**; steady frame time **≤ 16.7ms**. Rules: one rAF loop per page (the corpus's 8 parallel loops is the measured anti-pattern), pause offscreen (IntersectionObserver) and on `document.hidden`, clamp dt to 1/30s after stalls, render-on-demand when nothing changed, cap DPR (the corpus's uncapped `setPixelRatio(window.devicePixelRatio)` renders 3×-resolution frames on retina phones). DOM tier: transform/opacity only, values arrive as custom properties. Dispose geometries, materials, listeners, observers, and the rAF on teardown.

### Law 4 — DOM carries content, canvas carries spectacle

"Search engines cannot see content inside a WebGL canvas." All text is HTML beside/over the scene; the canvas is `aria-hidden="true"` when decorative or `role="img"` + `aria-label` + a text/data alternative when meaningful (WCAG 1.1.1). WebGL unavailable or context lost → static poster image of the same state (this is also what crawlers and social previews see). Load the 3D bundle AFTER the content; never lock the page behind it.

### Law 5 — Consent & control

Reduced motion = static first frame + instant camera + no auto-rotate/parallax — but user-initiated drag still works (the input is the exception, not the automation). A manual motion toggle mirrors the media query (reduced motion is a preference, not a verdict). WCAG mapping: 1.1.1 text alternative + data table; 2.1.1 keyboard for all drag affordances; 2.2.2 pause/stop/hide for auto-motion; 2.3.1 no flashing; 2.5.1 single-pointer alternatives to pinch; 2.5.7 non-drag alternatives; 4.1.2 name/role/value on controls. Contrast is measured at the scene's worst spot — over a glow halo: dark caption fails there (3.66:1) so captions never sit over glows (muted passes at 5.61:1; ink 10.11:1).

### The model pipeline (glb / fbx tier)

**Prefer .glb over .fbx:** glTF 2.0 is the web standard — PBR materials, Y-up meters, one binary container (Khronos GLB: 12-byte header + JSON chunk + BIN chunk, 4-byte padding), Draco/KTX2 compression opt-in. FBX is legacy DCC interchange (Mixamo, old pipelines): FBXLoader pulls in `fflate`, supports only Lambert/Phong, requires ≥ FBX 7.0 ASCII / ≥ 6400 binary, and files are centimeter-scale. Convert to .glb for production when you can.

```js
// Fit-normalize ANY model — scale + center from its bounding box, so a
// cm-scale FBX and a meter-scale glb land identically in frame:
const box = new THREE.Box3().setFromObject(model);
const size = box.getSize(new THREE.Vector3());
const center = box.getCenter(new THREE.Vector3());
const s = fit / (Math.max(size.x, size.y, size.z) || 1);
model.scale.setScalar(s);
model.position.set(-center.x * s, -center.y * s, -center.z * s);
```

**Rules:** lazy-load with progress events + poster fallback on ANY failure (three import, WebGL, 404); normalize scale/center from the bbox (never hand-tune per asset); dispose geometries/materials/textures on teardown; the rest of the discipline is unchanged (DPR ≤ 2, IO pause, dt clamp, drag orbit + inertia, reduced-motion keeps drag). Animations (`gltf.animations` / FBX clips) need an AnimationMixer — out of scope for this tier.

## State Management / Data Handling

```js
// The scroll camera: one progress value, eased in the loop, loop self-stops
// when the damping settles (render-on-demand — zero work while the user reads).
const frame = () => {
  progress += (target - progress) * 0.085;
  if (Math.abs(target - progress) < 0.0005) {
    progress = target; paint(); raf = 0; return;      /* settled → STOP */
  }
  paint();
  raf = requestAnimationFrame(frame);
};
```

**Rules:**

- Camera inputs cross into CSS as custom properties (`--i3d-progress`, `--i3d-tilt-x/y`, `--i3d-turn`) — one style write per change; CSS `calc()` does the transform. Never per-frame React state, never per-frame attribute writes.
- Orbit state is an integer index; `turn = -index * 360/n`; drag releases snap to `round(delta)` nearest cell. Announce via a polite live region ("Slide 2 of 6: Name").
- Reduced motion: snap `progress = target` (the user is still the one scrolling — nothing animates by itself); freeze auto-spin; keep drag deltas live.
- Canvas engine state is angles + inertial velocities only; per-move drag deltas are consumed (reset to 0) every frame — no unbounded accumulation.

## Quality Standards

### Measured contrast at the worst spot

[Rule: measure text against the BRIGHTEST scene region it can overlap — glow halo at 22% cyan (`#094249` dark), not the room base.] Dark room `#0b0f16`: ink `#f2f4f8` 17.43 (10.11 worst-spot), muted `#aeb9c9` 9.67 (5.61 worst), caption `#8296ad` 6.32 room but **3.66 over the glow — captions banned over glows**; accent `#7dd3fc` 11.51, link `#5ec8f7` 10.13; focus `#8fdcff` 12.66; action bright `#22d3ee` + ink `#06202c` = 9.29, deep `#0e7490` + white = 5.36. Light alt `#eef1f6`: ink `#10141b` 16.30, muted 6.84, caption 4.77 room / **4.16 over glow (large-only)**, link `#0b5c8f` 6.31, action 7.14, focus `#075985` 6.68. Verification: blend the glow alpha over the room in code and recompute.

### Frame-budget audit

[Rule: DPR capped, loop pausable, dt clamped.] Verification: log rAF start/stop — the scroll loop must stop ≤ ~1s after scrolling stops; verify with devtools performance panel that a scrolled-away canvas draws 0 frames; `renderer.getPixelRatio()` (or `ctx.getTransform()`) ≤ 2.

### Semantics audit

[Rule: orbit = `role="group"` + `aria-roledescription="carousel"` + arrow keys; canvas labeled or hidden; every drag has a button; motion toggle is `aria-pressed`.] Verification: tab through the demo — every affordance reachable and announced; drag each control with keyboard only.

## Responsive / Compatibility / Portability

- Test at: 360px, 480px, 768px, 1024px, 1440px. At ≤ 900px the copy/scene duo stacks; at ≤ 480px the orbit radius drops 320→210px (depth scales, text doesn't) and orbit height 300px.
- `touch-action: pan-y` on canvases: horizontal drag orbits, vertical scroll survives — touch users are never trapped.
- `prefers-color-scheme: light` swaps the whole token set (room, ink, glow triplet, action fills); the canvas engine re-reads ink/accent from computed styles each draw.
- ESC layers: reduced-motion (static pose, no twinkle, snap camera), a manual `.i3d-motion-off` toggle mirroring it, `prefers-contrast: more` (solid room, hairline borders, stars hidden), `forced-colors` (Canvas/CanvasText/Highlight).
- Portability: CSS is framework-free; TSX and JS ports emit identical class names + custom properties; `<i3d-orbit>` / `<i3d-canvas>` wrap the same engines.

## Loading, Errors & Edge Cases

```js
// WebGL tier: lazy import, poster fallback — content first, spectacle second.
try {
  const THREE = await import('three');            // never in the critical path
  // …renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); pause offscreen…
} catch {
  showPosterFallback();                           // no WebGL / context lost / crawler
}
```

- No-JS: the room, cards, copy, and laws table are static HTML — the page reads fully with zero scripts.
- `IntersectionObserver` missing: fall back to always-on loop at reduced DPR (log it).
- Context loss (webgl): listen `webglcontextlost` → show poster; `webglcontextrestored` → rebuild.
- Model 404 / huge file: `i3d:model-progress` events (pct or KB) + a `[data-i3d-progress]` element; on error the poster fallback renders and `i3d:model-error` fires with the reason — re-mount to retry.
- `file://` blocks ES modules (and import maps resolve nothing offline) — serve the folder over http; the import map then resolves `three`, `three/addons/`, and `fflate`.
- Pointer capture lost (drag interrupted by alt-tab): `pointerup`/`pointercancel` both end drags; dt clamp prevents the post-stall rotation jump.
- Many scenes: each registers its own IO; only visible scenes ever hold a live rAF.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Using WebGL & Three.js Without Hurting Performance | https://www.elitewebtechnologies.com/visual-storytelling-integrating-interactive-3d-elements-without-sacrificing-performance/ | glTF/LOD/lazy-load/draw-call discipline; "never use 3D just because it looks impressive"; scroll storytelling | 2026-12-01 | Community |
| 2 | Three.js and WebGL Development in 2026: A Practical Guide | https://arvucore.com/en/blog/webgl-and-three-js-3d-web-application-development/ | Draw-call/instancing/LOD budgets; DPR resolution scaling; THE accessibility contract (buttons for every drag, live regions, poster fallbacks, lazy bundles) | 2026-12-01 | Community |
| 3 | 3D Websites: A Complete Guide | https://www.tripo3d.ai/blog/explore/3d-websites | Start small (one model on a static page); button-based rotation alternatives; SEO — crawlers can't see inside canvas; avoid dizzy auto-rotation | 2026-12-01 | Community |
| 4 | WebGL and Three.js for Cinematic 3D Websites | https://mdx.so/blog/webgl-threejs-cinematic-3d-websites | Decouple 3D from DOM layout; centralize time; scroll→timeline with damping + shot boundaries; DPR clamp 1.5–2; UI overlay = readability layer | 2026-12-01 | Community |
| 5 | Scroll-Driven Camera Animation in Three.js | https://aetumi.app/news/threejs-camera-scroll-animation/ | Canon: camera = pure function of ONE progress value; damping 0.07; per-section clamped remaps; reduced motion → final shot; render-on-demand | 2026-12-01 | Community |
| 6 | vectra PR #1 — scroll-driven 3D, offscreen pausing, reduced motion | https://github.com/m-m4h4d/vectra/pull/1 | Working-repo evidence: per-canvas IO pausing, DPR cap 1.5, lazy three, dt clamp, reduced-motion still frames, passive scroll | 2026-12-01 | Reputable |
| 7 | The Big List of three.js Tips and Tricks | https://discoverthreejs.com/tips-and-tricks/ | Classic tips: no allocations in loops, small frustum, powerPreference high-performance, pixel-ratio caps, baked lighting, fewer draw calls | 2026-12-01 | Reputable |
| 8 | Build Three.js Scroll Worlds | https://www.getclaudeskills.com/skills/build-three-js-scroll-worlds-mengto | The budget table (DPR, draw calls, triangles, frame time per device tier); dt clamp; dispose list; verification journey | 2026-12-01 | Community |
| 9 | Accessible 3D Interfaces: Three.js and WebGL | https://www.intelligentgraphicandcode.com/development/threejs-interfaces/accessibility | WCAG↔three.js mapping table (1.1.1, 2.1.1, 2.3.1, 2.5.1, 2.5.7, 4.1.2); manual motion toggle; matchMedia live checking | 2026-12-01 | Community |
| 10 | Animated Content and Timing | https://usability.yale.edu/digital-accessibility/accessibility-resources/accessibility-articles/animated-content-and-timing | WCAG 2.2.1/2.2.2/2.3.1/2.3.3 obligations for motion; vestibular risks of parallax | 2026-12-01 | Reputable |
| 11 | Accessibility Animation: Designing Motion for Inclusion | https://educationalvoice.co.uk/accessibility-animation/ | Play/pause controls for complex animation; static alternatives; reduced-motion blanket pattern | 2026-12-01 | Community |
| 12 | Carousel — Intro to CSS 3D transforms | https://3dtransforms.desandro.com/carousel | THE carousel math: cell i = rotateY(i·40°) translateZ(288px); ring = translateZ(−r) rotateY(−θ); backface discipline | 2026-12-01 | Reputable |
| 13 | Animate elements on scroll with Scroll-driven animations | https://developer.chrome.google.cn/docs/css-ui/scroll-driven-animations | Official scroll() / named timelines reference — why section-local camera tracks still keep the JS driver | 2026-12-01 | Official |
| 14 | Motion — Modern Web Guidance | https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/motion | Keep motion on the compositor; scroll-driven for non-essential effects; focus indicators + clip-path interplay | 2026-12-01 | Official |
| 15 | transform-style — MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/transform-style | preserve-3d semantics + grouping properties that force flat (why filters/overflow break 3D worlds) | 2026-12-01 | Official |
| 16 | WebGL and 3D on the Web — Immersive Experiences | https://dev.to/okoye_ndidiamaka_5e3b7d30/webgl-and-3d-on-the-web-how-to-create-immersive-3d-experiences-that-wow-users-2d2j | Interaction design: drag/zoom/hover invitations; test on low-end devices first | 2026-12-01 | Community |
| 17 | GLTFLoader — three.js docs | https://threejs.org/docs/#examples/en/loaders/GLTFLoader | glb/gltf loading API: load(url, onLoad, onProgress, onError), DRACOLoader wiring, gltf.scene/animations contract | 2026-12-01 | Official |
| 18 | FBXLoader — three.js docs | https://threejs.org/docs/#examples/en/loaders/FBXLoader | .fbx loading path; requires fflate; FBX ≥ 7.0 ASCII / ≥ 6400 binary; Lambert/Phong materials only | 2026-12-01 | Official |
| 19 | glTF 2.0 Specification — Khronos Registry | https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html | THE glb container spec (header + JSON/BIN chunks, padding rules) behind the sample-cube generator | 2026-12-01 | Official |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.
- The corpus repo (mhhridoy7907/3D-Planet-Website, found via GitHub API repo search) is preserved locally at `research/` — cite the local files, not a reconstructed remote URL.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/interactive-3d.css` | `L31–L82` | `:root` + light override | Token system incl. camera inputs (`--i3d-progress`, `--i3d-tilt-*`, `--i3d-turn`, `--i3d-orbit-r`) and the glow RGB triplet |
| 2 | `examples/interactive-3d.css` | `L83–L89` | `.i3d` | The room: deep-space gradient + two glow halos — the worst-spot backdrop |
| 3 | `examples/interactive-3d.css` | `L118–L128` | `.i3d__stage3d` + `.i3d__world` | ONE perspective (camera) + preserve-3d world driven by tilt vars (Reuse as-is) |
| 4 | `examples/interactive-3d.css` | `L145–L168` | `.i3d-scroll*` | 260vh track + sticky view + camera flight from `--i3d-progress`; `@supports` whole-page drift enhancement |
| 5 | `examples/interactive-3d.css` | `L170–L192` | `.i3d-orbit*` | desandro math: ring `translateZ(−r) rotateY(turn)`, cell `rotateY(i·360/n) translateZ(r)`, backface hidden, drag class |
| 6 | `examples/interactive-3d.css` | `L194–L201` | `.i3d-canvas` | Canvas wrapper; `touch-action: pan-y` so vertical scroll survives horizontal drag |
| 7 | `examples/interactive-3d.css` | `L236–L271` | escapes | reduced-motion static pose (L236), manual `.i3d-motion-off` mirror (L245), contrast-more (L250), forced-colors (L257), 480px orbit shrink (L263) |
| 8 | `examples/interactive-3d.js` | `L29–L50` | `createPointerParallax()` | ±6° tilt + perspective-origin, one style write per move, inert under reduced motion |
| 9 | `examples/interactive-3d.js` | `L67–L130` | `createScrollStage()` | THE camera function: eased progress, self-stopping rAF, IO pause, reduced-motion snap (Reuse as-is) |
| 10 | `examples/interactive-3d.js` | `L132–L206` | `createOrbitGallery()` | Cell/ring var wiring, drag-with-snap, buttons + arrows + live region (WCAG 2.5.7) |
| 11 | `examples/interactive-3d.js` | `L208–L340` | `createCanvasScene()` | Software 3D: rotation matrices, perspective divide, depth-shaded wireframe; DPR cap 2, IO + visibility pause, dt clamp, inertia drag |
| 12 | `examples/interactive-3d.js` | `L342–L382` | `initInteractive3D` + WC classes | `[data-i3d-*]` auto-init + `<i3d-orbit>` / `<i3d-canvas>` light-DOM elements |
| 13 | `examples/Interactive3D.tsx` | `L31–L66` | `Scene3D` | Scene root + optional parallax wiring + Starfield slot |
| 14 | `examples/Interactive3D.tsx` | `L99–L146` | `ScrollStage` | React port of the camera function with full cleanup |
| 15 | `examples/Interactive3D.tsx` | `L160–L211` | `OrbitGallery` | role=group + roledescription, arrow keys, live region, typed cells |
| 16 | `examples/Interactive3D.tsx` | `L228–L360` | `Canvas3D` | Engine-in-effect pattern: deps [shape, reduced], IO pause, drag inertia |
| 17 | `examples/Interactive3D.tsx` | `L363–L394` | `WebGLScene` | Tier-3 pattern: dynamic `import('three')`, DPR cap, poster fallback on failure (Adapt — needs `three`) |
| 18 | `examples/index.html` | `L154–L322` | demo sections | Hero tilt scene (L154), scroll flight (L175), orbit carousel (L213), canvas lab (L273), WebGL note (L280), laws table (L295) |
| 19 | `examples/index.html` | `L325–L544` | inline driver | Mirrors all four engines; logs `[interactive-3d] ready — stars 90, cells 6, torus edges 338` |
| 20 | `research/funtion.js` | `L14–L60` | `createPlanet()` | Corpus canon + anti-patterns: per-planet scene/camera/renderer, UNCAPPED pixelRatio (L23), 8 parallel rAF loops, no reduced-motion check — every violation Law 3 fixes |
| 21 | `research/index.html` | `L18–L103` | section pattern | Law 1/4 evidence: `.info` DOM copy beside every `.canvas-box` scene; modal discipline |
| 22 | `examples/interactive-3d-models.js` | `L31–L39` | `loadThree()` + `loadLoader()` | Import resolution: bare `import('three')` + addons (bundler or import map); no static imports — failure falls to the poster path (Reuse as-is) |
| 23 | `examples/interactive-3d-models.js` | `L42–L245` | `createModelScene()` | Model engine: fit-normalize, progress/error/ready events, DPR cap, IO + visibility pause, drag inertia, full dispose (Reuse as-is) |
| 24 | `examples/Interactive3D.tsx` | `L397–L570` | `ModelScene` + `ModelSceneProps` | React model tier: typed GLTF/FBX path, live status text, poster fallback, complete cleanup (Adapt) |
| 25 | `examples/model-viewer.html` | `L11–L20` + `L109–L164` | import map + driver | How `three`, `three/addons/`, `fflate` resolve in-browser; glb demo wiring + the format decision table |
| 26 | `examples/assets/make-sample-glb.py` | `L1–L106` | generator | Hand-built spec-valid GLB (24 verts / 36 indices, chunk validation on build) — the asset `model-viewer.html` loads |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The one snippet every implementation needs — the scroll camera (**Reuse as-is**):

```js
let target = 0, progress = 0, raf = 0;
const measure = () => {
  const rect = track.getBoundingClientRect();
  const span = rect.height - window.innerHeight;
  target = span > 0 ? clamp(-rect.top / span, 0, 1) : 0;
};
const frame = () => {              /* eased; loop self-stops when settled */
  progress += (target - progress) * 0.085;
  if (Math.abs(target - progress) < 0.0005) { progress = target; paint(); raf = 0; return; }
  paint(); raf = requestAnimationFrame(frame);
};
window.addEventListener('scroll', () => {
  measure();
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { progress = target; paint(); return; }
  if (!raf) raf = requestAnimationFrame(frame);
}, { passive: true });
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `web_search` / `fetch_page` | Read-only | Trend canon, budgets, WCAG mapping (URL References) |
| `bash` (curl → api.github.com / raw.githubusercontent.com) | Network read | Mine corpus repos; never write outside the skill directory |
| `bash` (node --check, python) | Execute | Syntax/balance audits; WCAG contrast computation incl. glow-blend worst spots |
| `write_file` / `edit_file` | Write | Create the skill's own files only |

**Never:** ship an uncapped `devicePixelRatio` or an always-on render loop; put page content only inside a canvas; enable auto-motion without a reduced-motion path and a pause control; install packages or modify files outside `/home/user/interactive-3d-skill/` without explicit user approval.

## Guardrails & Constraints

- One `perspective` (camera) per scene; camera inputs only via the documented custom properties.
- DPR cap 2 (1.5 on mobile-first builds); one rAF per page section, paused offscreen + on `document.hidden`, dt clamped to 1/30s.
- Every drag affordance ships a non-drag alternative (buttons + arrow keys) and a live announcement.
- Text is DOM; canvases are `aria-hidden` or `role="img"` + label + description; WebGL ships a poster fallback and lazy-loads.
- Auto-motion requires reduced-motion handling AND a manual pause/motion toggle (WCAG 2.2.2).
- Captions never sit over glow halos (measured 3.66:1 dark / 4.16:1 light) — use muted there.
- The master demo stays self-contained: no CDN, no `three` in the demo bundle, no external fonts (the model tier lives in `model-viewer.html`, which by design lazy-loads three and degrades to the poster offline).
- Models: .glb default (.fbx only for legacy/Mixamo, noting the `fflate` dependency); fit-normalize from the bbox; lazy load with progress; poster fallback on any failure; dispose geometries/materials/textures on teardown.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "It looks impressive, so performance can come later" | Budget is a design input, not a cleanup task: DPR, draw calls, and loop count decide before the first render. A scene that stutters has lost half the audience. |
| "devicePixelRatio default is fine" | The corpus ships uncapped DPR: retina phones render 3×-resolution frames × 8 loops. Cap at 2 (1.5 mobile). |
| "Put the headline in the canvas — it looks cooler" | Crawlers and screen readers see nothing there. Text is DOM beside/over the scene (Law 4); canvas gets `role="img"` + label at best. |
| "Users will figure out the drag" | WCAG 2.5.7 requires a non-drag alternative — buttons + arrow keys + a visible hint. Drag-only 3D excludes keyboard and many motor-impaired users. |
| "Auto-rotate shows off the model" | Unrequested motion — vestibular trigger (Law 5). Off under reduced motion, pauseable (2.2.2), and slow enough to read. |
| "CSS scroll timelines can drive the camera" | They can drive whole-page (root) progress — the section-local 260vh camera track still needs the tiny JS driver. Ship the driver; keep CSS timelines as enhancement. |
| "Reduced motion should kill ALL 3D" | It kills AUTO motion. User-initiated drag/scroll-camera input stays — snap the easing, keep the control. |
| "Just ship the artist's FBX straight to the browser" | FBX needs `fflate`, supports Lambert/Phong only, and ships cm-scale axis quirks. Convert to .glb (PBR, meters, Draco) — or fit-normalize as a stopgap. |

## Red Flags

Stop and reconsider if you see:

- More than one always-on rAF loop, or a loop that never stops when the scene is offscreen.
- `setPixelRatio(window.devicePixelRatio)` without `Math.min(…, 2)`.
- Page content that exists ONLY inside a canvas or a WebGL scene.
- A carousel/scene draggable by pointer with no buttons/arrow-key path.
- Text measured against the room base but sitting over a glow halo.
- The 3D bundle in the critical path (no dynamic import), or no poster fallback asset.
- `perspective` on every container (many cameras) instead of one per scene.
- `overflow`, `filter`, or `opacity` hacks on `preserve-3d` containers (grouping properties force `flat` — MDN).

## Verification

- [ ] `node --input-type=module --check < examples/interactive-3d.js` passes; extracted inline driver passes `node --check` (219 lines).
- [ ] TSX paren/brace balance (264/264, 112/112); `index.html` body tag deltas zero; CSS braces 79/79.
- [ ] Line counts: css 271, tsx 570, js 387 + models 248, html 546 + viewer 164 (+ research 442).
- [ ] `sample-cube.glb` chunk validation passes (magic/version/length, JSON+BIN chunk types, BIN ≥ buffer.byteLength — the generator asserts this on every build).
- [ ] Model tier: `node --input-type=module --check < examples/interactive-3d-models.js` passes; offline the viewer shows the poster fallback and logs the reason; online it loads the cube (drag, inertia, DPR ≤ 2).
- [ ] Contrast recomputed incl. glow-blend worst spots: ink 17.43/10.11, muted 9.67/5.61, caption 6.32 but 3.66-over-glow (banned), action 9.29/5.36, focus 12.66; light set verified.
- [ ] Frame budget: scroll rAF self-stops after settle (log or devtools); offscreen canvas draws 0 frames; DPR ≤ 2 (`ctx.getTransform()` a/d ≤ 2).
- [ ] Keyboard pass: tab reaches every control; arrows drive the orbit; motion + spin toggles announce via `aria-pressed`; live region announces slides.
- [ ] ESC layers in devtools emulation: dark/light, reduced-motion (snap + static pose), contrast-more, forced-colors, 480px orbit radius.
- [ ] Reference check: every URL verified this session (16 rows); every code ref exists at the stated lines (grep-audited before writing).
- [ ] Demo opens offline with zero network requests and logs `[interactive-3d] ready`.

## See Also

- `parallax-scrolling-skill` — 2.5D layer translation without perspective; use when there's no camera and no z, only offsets.
- `spatial-ui-skill` — visionOS layout/depth system; pairs with this skill's camera laws for spatial product pages.
- `soft-realism-skill` — material behavior (light, squish, shaders); combine when the 3D objects must feel like physical matter.
- `progressive-blur-skill` — scroll-bound band effects; the cheap, flat alternative when depth isn't carrying information.
- `aurora-ui-skill` — atmospheric gradient light without objecthood or input mapping.
