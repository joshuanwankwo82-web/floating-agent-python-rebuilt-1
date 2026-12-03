---
name: liquid-glass-ui
description: Implements Apple's Liquid Glass material — adaptive, refracting glass for controls/navigation — with native SwiftUI/UIKit APIs and a Chromium-gated web emulation (SVG displacement in backdrop-filter) plus measured accessibility fallbacks. Use when asked for "liquid glass", "iOS 26 style", "glass with refraction/lensing", or adaptive Apple-style glass controls. Triggers on: "liquid glass", "glassEffect", "iOS 26 UI", "refraction glass", "lensing effect". Do not use for static frosted glass (use glassmorphism-ui), extruded soft UI (use neumorphism-ui), or content-layer surfaces.
license: MIT
compatibility: Web — frost layer everywhere (Chrome 76+, Edge 17+, Firefox 103+, Safari 9+ prefixed); true refraction needs `backdrop-filter: url(#svg)` = Chromium only (Chrome/Edge/Brave/Opera/Arc; NOT Safari/Firefox, incl. all iOS browsers). Native — iOS/iPadOS/macOS/watchOS/tvOS 26+, Xcode 26+ (SwiftUI glassEffect/GlassEffectContainer, UIKit). Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, svg-filters, liquid-glass, ios-26, apple, backdrop-filter, accessibility]
  updated: "2026-12-01"
---

# Liquid Glass UI

## Overview

Liquid Glass is Apple's dynamic material (announced WWDC 2025, shipping with iOS/iPadOS/macOS/watchOS/tvOS 26) that combines the optical properties of glass — blur, reflection, and above all **refraction/lensing at the edges** — with fluid, adaptive behavior: it reacts to touch, morphs between shapes, and flips light/dark based on what scrolls beneath it. Craig Federighi confirmed the look is fabricated from real physical glass studies and relies on Apple-silicon compute. Reception was mixed: legibility complaints from MKBHD and other reviewers, failing contrast grades from accessibility audits, Apple's own beta fixes that raised chrome opacity, and a WWDC 2026 revamp for OS 27 that reduced default transparency and added a user-facing slider. On the web the material is emulated, not reproduced: frost + specular layers work everywhere, while true edge refraction needs an SVG `feDisplacementMap` (driven by a signed-distance-field map) inside `backdrop-filter: url(#filter)` — a **Chromium-only** capability that Safari and Firefox (and every iOS browser) drop entirely. This skill produces both stacks: the native SwiftUI API mapping (glassEffect, GlassEffectContainer, glassEffectID, unions, variants, dimming layers) and a web emulation with a generated displacement map, `@supports`-gated refraction, a **measured** dimming layer (55 %, verified ≥ 5:1 against worst-case backdrops where Apple's suggested 35 % fails at 2.84:1), and full escape hatches. Success looks like: a glass control layer that refracts on Chromium, frosts gracefully elsewhere, keeps text ≥ 4.5:1 on every background, and follows Apple's functional-layer-only discipline.

## When to Use

Use this skill when:

- A user asks for "liquid glass", the iOS 26/macOS Tahoe look, "glass that refracts/bends the background", lensing edges, or Apple-style floating control clusters.
- Building a **functional layer** on the web: floating nav pill, FAB cluster, media-player controls, toolbar over rich media — the exact surfaces Apple reserves the material for.
- Targeting native Apple platforms and needing the SwiftUI/UIKit API surface, migration path from iOS 18 materials, or the HIG rules (variants, containers, unions, morphing) translated into an implementation plan.

Do NOT use this skill when:

- The user wants static frosted glass without adaptive/refraction behavior — use the simpler, fully cross-browser `glassmorphism-ui` skill instead.
- The surface is content (article text, cards grids, dashboards bodies) — Apple's HIG says it outright: "**Don't use Liquid Glass in the content layer**"; keep content on standard materials.
- The audience is Safari-first with no acceptable frost-only experience (the marquee refraction simply will not render there — Apple's own mobile OS refuses `url()` in backdrop-filter).
- The product must pass strict contrast audits with the *clear* variant over uncontrolled bright media without dimming layers — the default iOS 26 look demonstrably fails (9to5Mac's report card; Apple themselves walked it back in OS 27).
- Performance budget is tight on low-end devices — this stacks blur + displacement + sheen per pane; that cost is exactly why Apple restricts it to Apple silicon.

## Verify With What the Project Has

- [ ] Read `package.json` — framework (React/Vue/plain), bundler, and whether an SVG-filter pipeline or glass tokens already exist; reuse before adding.
- [ ] Search for existing `backdrop-filter` usage and any prior glass recipe (including `glassmorphism-ui` output) — Liquid Glass layers ON TOP of frost; do not fork a second frost recipe.
- [ ] Confirm the browser matrix (browserslist/analytics): if Safari/iOS > ~15 % of users, plan the frost fallback as a first-class state, not an afterthought.
- [ ] Check the contrast-testing tooling (WebAIM/axe/script) — this skill's dimming-layer value is computed, and any backdrop change re-triggers measurement.
- [ ] For native targets: confirm Xcode 26 / SDK and whether standard components (NavigationStack, TabView, Toolbars) already adopt the material automatically — custom `glassEffect()` is only needed for custom controls.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Vivid, controlled backdrop | Yes | Gradient/media that scrolls under the pane | `linear-gradient(160deg, #2b1e66, #7b2ff7, #f107a3)` |
| Displacement map (web) | Yes | PNG from rounded-rect SDF gradient; neutral-grey center | `examples/displacement-map.png` (360×360) |
| SVG filter (web) | Yes | `feImage` + `feDisplacementMap` (R=x, G=y channels) | `#lg-refract` in the demo |
| Dimming-layer value | Yes | Measured dark scrim alpha behind text | `rgb(15 12 38 / 0.55)` → 5.06:1 worst case |
| Native target + SDK | No | Xcode 26+, SwiftUI or UIKit | `.glassEffect()` / `UIVisualEffectView` |
| Reduce-transparency plan | No | Media query + solid fallback | `@media (prefers-reduced-transparency: reduce)` |

**Prerequisites:**

- [ ] Agreement that glass stays on the **functional layer** (controls/navigation), content stays on standard materials — the HIG rule this whole skill orbits.
- [ ] Web: acceptance that Safari/Firefox get frost-only (feature-detect + `@supports`, never a broken half-refraction).
- [ ] A contrast-checking step wired into the workflow — the demo's values were computed against the brightest backdrop blob, and yours must be too.

## Outputs

| Output | Format | Location |
|---|---|---|
| Web emulation: tokens + frost/refraction/underlay/focus/a11y CSS | CSS | `liquid-glass-skill/examples/liquid-glass.css` |
| Standalone demo (embedded filter + map, engine detection, toggle) | HTML (self-contained) | `liquid-glass-skill/examples/index.html` |
| Displacement map (rounded-rect SDF gradient) | PNG + base64 | `liquid-glass-skill/examples/displacement-map.png` / `.b64` |
| Map generator (retune radius/rim/strength) | Python | `liquid-glass-skill/examples/make_displacement_map.py` |
| Universal framework ports — vanilla engine + light-DOM Web Component | JS module (`liquid-glass.js`) | `liquid-glass-skill/examples/liquid-glass.js` |
| Native API mapping + HIG rules | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Classify the surface:** Confirm it belongs to the functional layer (floating controls/navigation/transient chrome). Pick the variant mindset: `regular` (frosts + adapts luminosity; anything with text) vs `clear` (highly translucent; only over rich media, needs a dimming layer — Apple suggests 35 % for bright content; measure your own, see Quality Standards). Content-layer surfaces are rejected here.
2. **Step 2 — Build the universal frost layer first:** tint (rgb white 0.06–0.12) + `backdrop-filter: blur(6–10px) saturate(170–190%) brightness(1.05–1.1)` (prefixed pair) + 1 px translucent border + inset specular highlights + large radius (28 px class) + soft shadow. This is the state every browser gets; nothing below may make it unreadable.
3. **Step 3 — Add Chromium-gated refraction:** generate a displacement map from your pane's rounded-rect SDF (script provided), wire `feImage → feDisplacementMap (scale 30–60, R/G channels)` into an SVG filter, and apply via `@supports (backdrop-filter: url('#f'))` only. Feature-detect at runtime for the UI notice. Never let the refraction state exist without the frost state.
4. **Step 4 — Apply the measurement + accessibility pass:** compute effective text contrast as *backdrop → brightness → tint → dimming layer* for the worst-case bright region; adjust the underlay alpha until white text ≥ 4.5:1 (this session: 35 % = 2.84:1 fails, 55 % = 5.06:1 passes). Add the two-tone focus ring (white core + dark halo — a single color cannot span bright and dark backdrops), then the `prefers-reduced-transparency`, `prefers-reduced-motion`, `forced-colors` blocks.
5. **Step 5 — Native mapping (if targeting Apple platforms):** standard components adopt the material automatically on recompile; custom controls get `.glassEffect()` (default `.regular` + capsule), grouped in `GlassEffectContainer(spacing:)` when multiple panes are near, `.glassEffectID(_:in:)` for morphing, `.glassEffectUnion` for shared capsules, `.interactive()` for touch response, `.tint()` for prominence — then verify with Reduce Transparency, Increase Contrast, and the OS 27 transparency slider.
6. **Step 6 — Verify:** run the checklist at the bottom.

## Architecture / Design Principles

### Principle 1 — Frost everywhere, refraction as Chromium enhancement

**Prefer the `@supports`-gated enhancement over shipping refraction to engines that drop it:**

```css
/* Good: universal frost base… */
.liquid-glass {
  background: rgb(255 255 255 / 0.08);
  -webkit-backdrop-filter: blur(8px) saturate(180%) brightness(1.08);
  backdrop-filter: blur(8px) saturate(180%) brightness(1.08);
}
/* …then Chromium-only lensing. Safari/Firefox DROP the url() declaration,
   so without the gate they'd lose frost AND get no refraction. */
@supports (backdrop-filter: url('#lg-refract')) {
  .liquid-glass--refract {
    backdrop-filter: blur(2px) saturate(180%) brightness(1.08) url('#lg-refract');
  }
}

/* Avoid: url() in the base declaration — Safari + every iOS browser
   discard the whole declaration list: no frost, no readability strategy */
.liquid-glass { backdrop-filter: url('#f') blur(8px); }  /* ❌ */
```

Rationale: refraction needs SVG filters inside `backdrop-filter`, which only Chromium runs ("for GPU stability reasons" per the Safari-side reports; the nordify implementation detects it and degrades; support matrix verified this session). The frost layer is the design; refraction is the delight.

### Principle 2 — Refraction is a displacement map, not more blur

Liquid Glass is not glassmorphism-with-more-blur. The signature look bends the backdrop at the rim while the center stays ~1:1. That is an `feDisplacementMap` fed by a map derived from the pane's rounded-rect **signed distance field**: neutral grey center (128 = no displacement), edge channels encoding outward pull (R = x, G = y).

```html
<!-- The filter: map image + displacement, referenced from CSS url(#lg-refract) -->
<filter id="lg-refract" x="0" y="0" width="100%" height="100%">
  <feImage href="data:image/png;base64,…" result="map"
           preserveAspectRatio="none" x="0" y="0" width="100%" height="100%" />
  <feDisplacementMap in="SourceGraphic" in2="map" scale="42"
                     xChannelSelector="R" yChannelSelector="G" />
</filter>
```

Regenerate the map per radius with `examples/make_displacement_map.py` (SDF → gradient → encoded rim pull; verified pixel probes: left edge R=253, right R=3, top G=253, bottom G=3, center 128). Mismatched map radius ↔ pane radius visibly warps the wrong pixels.

### Principle 3 — Apple's layer discipline + measured legibility (not suggested numbers)

Three Apple rules carry over verbatim to the web: glass lives on the **functional layer** ("Don't use Liquid Glass in the content layer"); use it **sparingly** (overuse distracts from content); avoid glass-on-glass (Apple's WWDC session: "always avoid glass on glass"). And the legibility rule that audits exposed: the *clear* variant over bright content needs a **dimming layer** — Apple suggests 35 %, but a measured CSS stack shows why you must compute your own numbers instead of copying suggested ones:

```css
/* Measured this session (white text, worst-case bright blob #ffd24d through
   blur+saturate+brightness+8% white tint — pipeline in SKILL.md table):
   no underlay 1.26:1 ❌ · Apple-35% 2.84:1 ❌ · 55% scrim 5.06:1 ✅ AA body */
.liquid-glass__underlay {
  position: absolute; inset: 0; border-radius: inherit;
  background: rgb(15 12 38 / 0.55);
}
```

The native materials get adaptive luminosity for free (the system darkens/lightens the glass itself); the CSS stack does not — so the scrim must do that job, and its value is a computed deliverable, not a style preference. Text-heavy panes use the `regular`-variant mindset (more frost + stronger scrim); icon-only media controls may run closer to `clear` with 35–45 %.

### Principle 4 — One pane per cluster; the container is the unit

Apple renders grouped glass through `GlassEffectContainer` — panes blend, morph, and share rendering; individual free-floating glass chips refract *each other* and produce artifacts (verified in the SwiftUI docs: "Use GlassEffectContainer … to achieve the best rendering performance" + blending/morphing semantics). Web translation: one glass pane per functional cluster (a nav pill, a toolbar, an FAB stack), with plain fills for items inside it. This also caps the blur/displacement budget: backdrop-filter re-samples per frame, and displacement adds another full-surface pass — a screenful of refraction is unshippable on anything without Apple-class silicon.

## State Management / Data Handling

Glass state stays CSS-class state; the only JS is capability detection and variant toggling:

```js
// Engine detection (demo L169–L176): url() accepted AND Chromium-family →
// refraction; otherwise frost-only. Drives a user-visible status, not a guess.
el.style.backdropFilter = "url('#x')";
const refractionOK = el.style.backdropFilter.includes('url');
status.textContent = refractionOK
  ? 'Refraction active (Chromium engine)'
  : 'Frost only — this engine drops url() in backdrop-filter';
```

**Rules:**

- The pane animates `transform`/`opacity` only — `backdrop-filter` changes re-sample the whole backdrop every frame (glassmorphism rule, doubled by displacement cost).
- Panes are position-stable while refracting: the map is baked per geometry; resizing/reshaping needs a regenerated map (native morphing has no web equivalent — don't fake it mid-flight).
- OS-level settings (`prefers-reduced-transparency`, Increase Contrast, the OS 27 slider) must be able to collapse the entire material to a solid surface; that solid state is a designed screen, not an accident.
- On native: state lives with SwiftUI (`glassEffectID` namespaces, unions) — never duplicate pane geometry in JS for Apple targets.

## Quality Standards

### Effective contrast on glass (WCAG 2.2 SC 1.4.3 — hard gate, computed)

Contrast is computed through the full pipeline — backdrop region → `brightness(1.08)` → white tint 8 % → dimming layer — against the **brightest** region that can scroll beneath the pane. This session's measured table (white text):

| Effective backdrop under text | Ratio | Verdict |
|---|---|---|
| Bright blob `#ffd24d`, no underlay | **1.26:1** | catastrophic fail (the beta-launch complaint) |
| Bright blob, Apple-suggested 35 % dim | **2.84:1** | fails body AND large text in a CSS stack |
| Bright blob, **55 %** dim (this skill) | **5.06:1** | passes AA body |
| Cyan `#4de3ff` at 55 % | 5.19:1 | passes AA body |
| Pink/purple regions at 55 % | 9.85–11.03:1 | AAA |

### Focus visibility (SC 2.4.11 — hard gate)

A single-color focus ring cannot span the backdrop's brightness range (white ring = 1.26:1 on bright blobs; dark ring fails on dark regions). Ship the **two-tone ring**: white 3 px core + dark 6 px halo — one of the two boundaries always clears 3:1 (see `liquid-glass.css` L105–L110).

### Refraction correctness + budget (web hard gate)

Map geometry must match pane geometry (regenerate on radius change; `preserveAspectRatio="none"` + 100 % sizing stretches the map to the pane). Refraction is applied only under `@supports (backdrop-filter: url(…))`, is limited to **≤ 2–3 glass panes per screen**, and panes avoid full-viewport area (same GPU-buffer logic as glassmorphism, plus a displacement pass). Native targets get this for free via the container.

## Responsive / Compatibility / Portability

- **Frost layer:** Chrome 76+, Edge 17+, Firefox 103+, Safari 9+ (prefixed until 18), Opera 64+, Samsung 12+ — identical support story to glassmorphism.
- **Refraction (`backdrop-filter: url(#svg)`):** Chromium-family only (Chrome/Edge/Brave/Opera/Arc). **Not** Safari (declaration dropped), **not** Firefox (unreliable — treat as no), and critically **not any iOS browser** (all use WebKit). Feature-detect + `@supports` + visible status text, as in the demo.
- **Native:** iOS/iPadOS 26+, macOS Tahoe 26+, watchOS/tvOS 26+; standard SwiftUI/UIKit/AppKit components adopt automatically on recompile with the iOS 26 SDK; custom surfaces need `glassEffect()`/`UIVisualEffectView`. OS 27 adds a system transparency slider — test the range.
- `prefers-reduced-transparency`: Chrome/Edge 118+, Opera 104+; not Safari/Firefox — the solid fallback must also be the no-support baseline.
- Test at **320 px, 768 px, 1024 px, 1440 px**: keep panes pill/compact on mobile, regenerate maps per geometry class, re-run the contrast table (backdrops crop differently per breakpoint).
- Portability: tokens + recipe are framework-agnostic; the SVG filter is plain HTML; the map script has no dependencies (pure Python).

## Loading, Errors & Edge Cases

```css
/* Engine drops url() → @supports never matches → frost stands. Done. */

/* Chromium accepted url() but the filter/map is missing or malformed:
   the pane keeps its blur passes — degradation, not breakage. Always
   order: blur() saturate() brightness() url(#f) — never url() alone. */

/* Video/animated content behind glass: refraction samples per frame —
   on media-heavy panes prefer the regular-variant mindset (more frost,
   stronger scrim) or accept the cost consciously. */
```

**Rules:** engine detection renders a status line (demo) so testers know which state they're judging; if the SVG filter id changes, update `@supports`, the CSS `url()`, and the detection string together; content injected under a pane (infinite scroll) re-triggers the worst-case contrast question — re-measure for new content classes; reduced-transparency state removes the sheen `::after` too (it's decoration).

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Apple Developer — Liquid Glass (collection) | https://developer.apple.com/documentation/TechnologyOverviews/liquid-glass | Official hub: adoption path, sample code (Landmarks), design principles, WWDC videos | 2026-12-01 | Official |
| 2 | Apple HIG — Materials | https://developer.apple.com/design/human-interface-guidelines/materials | Canonical rules: functional layer only, sparing use, regular-vs-clear variants, 35 % dimming guidance, vibrant labels | 2026-12-01 | Official |
| 3 | Apple — Applying Liquid Glass to custom views | https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views | Verified API reference: glassEffect defaults (regular + capsule), shapes, tint, interactive(), GlassEffectContainer spacing/blend/morph, glassEffectUnion | 2026-12-01 | Official |
| 4 | Apple WWDC25 — Meet Liquid Glass (video) | https://developer.apple.com/videos/play/wwdc2025/219/ | Adaptive layers, "avoid glass on glass", clear-variant conditions, dimming layers | 2026-12-01 | Official |
| 5 | Wikipedia — Liquid Glass | https://en.wikipedia.org/wiki/Liquid_Glass | Timeline + reception: beta legibility fixes, Federighi's glass-fabrication/Apple-silicon quotes, **WWDC 2026 OS 27 revamp + user slider** | 2026-12-01 | Reputable (tertiary) |
| 6 | nordify/css-liquid-glass (GitHub) | https://github.com/nordify/css-liquid-glass | Reference implementation: real refraction of the live page; **browser support table** (Chromium full; Safari/Firefox frost-only); Fresnel rim approach | 2026-12-01 | Community (reference impl) |
| 7 | emit-solution — Recreating Apple's Liquid Glass in CSS: physics, code, pitfalls | https://emit-solution.com/en/blog/recreate-apple-liquid-glass-css | SDF-derived displacement-map physics; @supports necessity; "Safari/iOS don't refract at all" | 2026-12-01 | Community |
| 8 | DEV — Liquid glass CSS (+ SVG refraction) | https://dev.to/vitalbadjo/liquid-glass-css-the-apple-liquid-glass-effect-with-css-only-plus-svg-refraction-1hkd | Layer table (tint/frost/rim/sheen/refraction) + verified support matrix for url() in backdrop-filter | 2026-12-01 | Community |
| 9 | freefrontend — 20+ CSS Liquid Glass Effects | https://freefrontend.com/css-liquid-glass/ | Pattern catalog: displacement clocks/docks/pills, chromatic aberration, zero-JS engines | 2026-12-01 | Community (curator) |
| 10 | LogRocket — Liquid Glass is here: how should designers respond? | https://blog.logrocket.com/ux-design/apple-liquid-glass-ui/ | Launch-criticism record: MKBHD/Maini/Fosudo quotes, readability + cognitive-load analysis | 2026-12-01 | Reputable |
| 11 | WebProNews — Liquid Glass accessibility report card | https://www.webpronews.com/apples-liquid-glass-looks-stunning-and-makes-iphones-harder-to-use-for-millions-of-people | 9to5Mac grades: contrast below WCAG AA/Level A in defaults; Increase Contrast gaps; "translucency as default, opacity as accommodation" critique | 2026-12-01 | Reputable (press) |
| 12 | W3C — Understanding SC 1.4.3 Contrast (Minimum) | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 4.5:1 / 3:1 thresholds backing the dimming-layer math | 2026-12-01 | Official |
| 13 | caniuse — CSS `backdrop-filter` | https://caniuse.com/css-backdrop-filter | Frost-layer version matrix (Chrome 76+/FF 103+/Safari 9+ prefixed) | 2026-12-01 | Official |
| 14 | superapp.dev — How to Design a Liquid Glass App for iOS 26 and 27 | https://superapp.dev/blog/how-to-design-a-liquid-glass-app-for-ios | Verified-current native guidance incl. iOS 27 transparency slider testing | 2026-12-01 | Community |
| 15 | MDN — `backdrop-filter` | https://developer.mozilla.org/en-US/docs/Web/CSS/backdrop-filter | Baseline 2024 status; backdrop-root gotchas that also break `url()` filters | 2026-12-01 | Official |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/liquid-glass.css` | `L35–L49` | `:root` | Token block — tint, frost, radius, underlay RGB+alpha, shadows; every visual knob tunable without touching rules |
| 2 | `examples/liquid-glass.css` | `L51–L77` | `.liquid-glass` + `::after` | **Reuse as-is** — universal frost + specular + sheen layers (the every-browser state) |
| 3 | `examples/liquid-glass.css` | `L80–L90` | `@supports` + `.liquid-glass--refract` | **Reuse as-is** — Chromium-gated refraction with reduced blur behind `url()` |
| 4 | `examples/liquid-glass.css` | `L92–L98` | `__underlay`, `__content` | **Reuse as-is** — the measured dimming layer pattern for text on glass |
| 5 | `examples/liquid-glass.css` | `L100–L110` | interactive + `:focus-visible` | **Adapt** — transform-only motion + two-tone focus ring (white core, dark halo) |
| 6 | `examples/liquid-glass.css` | `L114–L136` | three `@media` blocks | **Reuse as-is** — reduced-transparency, reduced-motion, forced-colors escape hatches |
| 7 | `examples/index.html` | `L104–L110` | `<filter id="lg-refract">` | **Adapt** — feImage(data-URI map) + feDisplacementMap wiring; scale 42, R/G channels |
| 8 | `examples/index.html` | `L23–L46` | `.liquid-glass` demo styles | **Do not copy — pattern only** — recipe inlined for dependency-free demo |
| 9 | `examples/index.html` | `L169–L177` | engine detection script | **Adapt** — runtime url() feature detect + user-visible status |
| 10 | `examples/make_displacement_map.py` | `L12–L53` | `sdf()`, ramp, PNG writer | **Reuse as-is** — SDF → gradient → displacement map; retune W/RADIUS/RIM/MAXDISP per design |
| 11 | `examples/displacement-map.png` | — | 360×360 map | Generated asset; pixel probes verified (edges pull toward interior, center neutral) |

| 12 | `examples/liquid-glass.js` | `L14–L88` | createLiquidGlass / LiquidGlassElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (liquid-glass.css L80–L90) — Reuse as-is */
@supports (backdrop-filter: url('#lg-refract')) {
  .liquid-glass--refract {
    -webkit-backdrop-filter: blur(2px) saturate(var(--lg-saturation))
                             brightness(var(--lg-brightness)) url('#lg-refract');
    backdrop-filter: blur(2px) saturate(var(--lg-saturation))
                     brightness(var(--lg-brightness)) url('#lg-refract');
  }
}
```

```swift
// Native mapping (verified: Apple "Applying Liquid Glass to custom views")
Text("Hello, World!")
    .font(.title)
    .padding()
    .glassEffect()                                  // regular + capsule
Text("Hello, World!")
    .glassEffect(in: .rect(cornerRadius: 16.0))     // custom shape
Text("Hello, World!")
    .glassEffect(.regular.tint(.orange).interactive()) // tint + touch response

GlassEffectContainer(spacing: 40.0) {               // blend + morph unit
    HStack(spacing: 40.0) {
        Image(systemName: "scribble.variable").frame(width: 80, height: 80).glassEffect()
        Image(systemName: "eraser.fill").frame(width: 80, height: 80).glassEffect()
    }
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit frameworks, existing glass recipes, browser targets |
| `write_file` | Write | Create/extend CSS, SVG filter wiring, demo, map script |
| `bash` (python) | Execute | Generate displacement maps; run contrast pipeline; grep line refs; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast pipeline / checker | External UI | Compute effective contrast through blur→tint→underlay per backdrop region |
| Chromium + Safari + Firefox (manual QA) | External | Verify refraction active / frost fallback / declaration-drop states |
| `fetch_page` / `web_search` | Network (agent) | Re-verify Apple docs, support matrices, and criticism records before citing |

**Never:** ship `url()` in an unguarded `backdrop-filter` declaration; claim refraction works in Safari/iOS; or ship a dimming-layer value that was not computed against the worst-case backdrop.

## Guardrails & Constraints

- **Hard rule 1 — Functional layer only:** glass on floating controls/navigation/transient chrome; content layers use standard/solid materials (HIG verbatim rule).
- **Hard rule 2 — Frost is the floor:** the every-browser state must be fully readable and complete before any refraction exists; refraction ships only inside `@supports (backdrop-filter: url(…))`.
- **Hard rule 3 — Measured dimming:** text-bearing panes carry a dimming layer computed through the full pipeline to ≥ 4.5:1 worst case; suggested numbers (even Apple's 35 %) are starting points, not answers.
- **Hard rule 4 — Map-geometry match:** displacement maps are generated per pane geometry (radius/size class); mismatched maps warp the wrong pixels.
- **Hard rule 5 — Budget:** ≤ 2–3 glass panes per screen; no full-viewport refracting panes; animate `transform`/`opacity` only.
- **Hard rule 6 — No glass-on-glass:** one pane per functional cluster; items inside the pane use plain fills (Apple's WWDC rule, web-translated).
- **Hard rule 7 — Escape hatches ship with the material:** reduced-transparency (solid state), reduced-motion, forced-colors, two-tone focus rings — all four, every pane.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "It's just glassmorphism with more blur" | Blur is frost; Liquid Glass's signature is rim **refraction** (displacement), adaptive light/dark flipping, and morphing — a different technique (SDF map + feDisplacementMap), a different support matrix (Chromium-only), and a stricter layer doctrine. |
| "Safari will catch up — ship url() everywhere now" | Safari drops the declaration for GPU-stability reasons and every iOS browser inherits WebKit. Unguarded url() means no frost at all there. The @supports gate costs one block. |
| "Apple suggests 35% dimming, I'll use that" | Measured: 35% lands at 2.84:1 for white text over a bright blob in a CSS stack — failing body *and* large text. Native glass adapts its own luminosity; your scrim must do that job. Compute per backdrop; this session needed 55%. |
| "The glass looks great in the mockup" | The beta launch looked great in keynotes too — and shipped failing contrast grades and a readability backlash that Apple itself walked back in OS 27. Test against the brightest and darkest regions that scroll beneath the pane. |
| "I'll glass the hero card and the content cards too" | HIG: don't use it in the content layer; WWDC: avoid glass on glass; audits: overuse reads as clutter and costs GPU. Glass marks the functional layer — nav, toolbars, FABs — and stays sparse. |
| "Displacement maps are a one-time asset" | The map is baked to a geometry (radius/size). New radii, breakpoints, or morph-ish resizes need regenerated maps (the provided script) — or visibly wrong refraction. |

## Red Flags

Stop and reconsider if you see:

- **`backdrop-filter` with `url()` outside an `@supports` gate** — Safari/Firefox drop the whole declaration and lose the frost too.
- **Refraction claimed as working in an iOS WebKit browser** — impossible today; the detection/demo must report frost-only there.
- **Text directly on glass with no measured underlay** over bright media — 1.26:1 is the measured reality, and it is the exact failure reviewers and audits documented.
- **A displacement map reused across different pane radii/sizes** — warped pixels at corners/edges; regenerate per geometry.
- **Glass panes on the content layer, or glass stacked on glass** — hierarchy fog + doubled GPU cost; violates Apple's core discipline.
- **Animating `backdrop-filter` values or morphing pane geometry in CSS** — full backdrop re-samples per frame and a stale map; animate transforms, regenerate maps.
- **A single-color focus ring on glass over a mixed-brightness page** — it fails 3:1 somewhere; use the two-tone ring.
- **More than ~3 refracting panes on one screen** — the blur+displacement budget is blown; demote some surfaces to frost or solid.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Chromium: refraction visibly bends the backdrop at pane rims while the center stays ~1:1; toggle-off returns clean frost.
- [ ] Safari + Firefox: frost state identical to design; no broken half-effects; status text reports the fallback honestly.
- [ ] Contrast pipeline re-run per backdrop region: text ≥ 4.5:1 (body) / ≥ 3:1 (large) in the worst case; dimming value documented next to the numbers.
- [ ] Two-tone focus ring verified over the brightest and darkest backdrop regions (one boundary always ≥ 3:1).
- [ ] `prefers-reduced-transparency`, `prefers-reduced-motion`, `forced-colors` each produce a designed solid/usable state.
- [ ] Map geometry matches every pane geometry class (radii audited; script rerun where needed).
- [ ] Budget audit: ≤ 3 glass panes/screen; no animated backdrop-filters; content layer untouched by glass.
- [ ] Native targets (if any): standard components adopt automatically; custom glassEffect panes grouped in GlassEffectContainer; Reduce Transparency + Increase Contrast + OS 27 slider states all usable.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: real Chromium/Safari rendering, native Xcode builds, and OS-level Reduce Transparency/Increase Contrast toggles — the map's pixel probes, the contrast pipeline, and the static analysis above are the substitutes.)*

## See Also

- Related skill: `glassmorphism-ui` — the static frosted-glass web pattern (fully cross-browser); use it when refraction/adaptivity is not required.
- Related skill: `neumorphism-ui` — extruded monochromatic surfaces; the anti-translucency sibling from the same author lineage.
- Related skill: `swiftui-liquid-glass-native` — a deeper native-only skill if the target is exclusively iOS 26+/SwiftUI (glassEffectID choreography, Icon Composer layers).
- Reference doc: `examples/liquid-glass.css` (tokens + frost + gated refraction + measured underlay), `examples/index.html` (self-contained demo with engine detection), `examples/make_displacement_map.py` (regenerate maps per geometry).
