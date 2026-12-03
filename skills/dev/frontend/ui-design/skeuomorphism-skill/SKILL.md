---
name: skeuomorphism-ui
description: Implements skeuomorphism — realistic material UI (brushed metal, paper, machined buttons, LEDs, mechanical switches) in pure CSS — with measured contrast, behavior-honest affordances, and escape hatches. Use when asked for "skeuomorphic", "realistic buttons", "hardware look", "console/analog UI", "retro iOS 6 style", or nostalgic tactile surfaces. Triggers on: "skeuomorphism", "skeuomorphic", "brushed metal UI", "analog console", "realistic switch". Do not use for glass/soft/clay styles (see sibling skills), dense enterprise dashboards, or when the asset budget can't fund quality realism.
license: MIT
compatibility: Any web stack. Uses gradients + box-shadow + border-radius (Baseline everywhere, IE9+); photographic realism optionally adds image/SVG assets. No prefixes, no @supports, no GPU-heavy filters. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, skeuomorphism, realism, textures, accessibility]
  updated: "2026-12-01"
---

# Skeuomorphism UI

## Overview

Skeuomorphism imitates real-world materials and objects so a new interface feels familiar: digital elements keep ornamental cues from their physical ancestors — rivets on pottery, wooden beam-ends carved in stone temples, a calendar that looks like a desk calendar. The term is far older than computing (applied to material objects since **1890**; Greek *skeuos* "tool" + *morphē* "form"), and its UI peak was Apple's iOS 1–6 era (2007–2013): leather stitching allegedly sampled from a Gulfstream jet, felt Game Center tables, iBooks wood shelves. Scott Forstall, "the most vocal and high-ranking proponent" of the style Jobs favored, was ousted in 2012; Jony Ive's iOS 7 (WWDC 2013) flattened everything — the so-called death of skeuomorphism. Jakob Nielsen's verdict brackets the whole debate: *"Apple's skeuomorphism is overkill … and the overly ornate design ends up distracting users"* while *"totally flat design is a terrible usability mistake because it removes the users' ability to see at a glance where they can click."* The modern chapter vindicates Norman's middle path: iOS 26's Liquid Glass and Airbnb's sculptural icons are widely read as neo-skeuomorphism — and the sharpest 2025 analysis argues iOS was **never** de-skeuomorphized at all, only de-*materialized*: iOS 7–18 kept the physical interaction metaphors (a calculator laid out like a calculator) while shedding the fake materials. This skill produces the CSS approximation with engineering discipline: gradient-built materials (brushed metal, paper, machined dark parts) instead of image assets, engraved/embossed label typography, behavior-honest controls (a mechanical-looking switch that actually slides and pairs with an LED — NN/g's failure mode #1 is copying the look without the behavior), a measured palette (ink-on-metal 9.48–12.62:1 AAA; two gradient worst-case fails caught and fixed during the build), and per-surface focus rings. Success looks like: a console-style panel that reads as hardware, passes AAA contrast, respects `prefers-*` preferences, and uses realism to *aid* affordance — never ornament for its own sake.

## When to Use

Use this skill when:

- A user asks for "skeuomorphic", "realistic/hardware/analog UI", "iOS 6 style", "retro console", or a nostalgic tactile product surface.
- Building domains where the physical metaphor is the *point*: audio/music production UIs (knobs, faders, switches, VU meters), smart-home dashboards, synthesizer/gear config panels, arcade/retro games, flight/vehicle instruments, collectible or "drop" experiences.
- The product targets users who benefit from strong perceived affordances (Don Norman's argument: realism "gives comfort and makes learning easier") — onboarding-heavy consumer tools, kids' education, hardware-companion apps that mirror a physical device.

Do NOT use this skill when:

- The surface is a dense enterprise/data UI or long-form reading — ornament taxes scanning speed, and half-realistic materials look cheaper than none (the "uncanny valley of materials").
- The brand is corporate-serious and has no heritage/hardware story to draw from — skeuomorphism is a loud voice; ambient enterprise software should stay quiet.
- The asset budget cannot fund *consistent* realism (photographic textures, matched light sources) — setproduct's 2026 comparison rates skeuomorphism "implementation difficulty: High"; do not ship a partial imitation.
- The user wants one of the modern depth styles instead — see `glassmorphism-ui`, `neumorphism-ui`, `claymorphism-ui`, `liquid-glass-ui` (Liquid Glass is the platform-native descendant of this very lineage).

## Verify With What the Project Has

- [ ] Read `package.json` (or equivalent) — framework, CSS pipeline, and whether an icon/illustration system exists whose style the materials must match (realistic UI next to flat line-art icons reads broken).
- [ ] Search for existing texture/gradient tokens and prior `-morphism` recipes — extend the token mechanism; never fork a second material system.
- [ ] Check dark-mode mechanism (`prefers-color-scheme`, `data-theme`) — hardware materials need a dark retune (dark alloys, dim LEDs), not an inversion.
- [ ] Check contrast tooling — gradients create *ranges* of background; every label must be measured against the worst (lightest-under-light-text) end, not the average.
- [ ] Check motion/a11y conventions (`prefers-reduced-motion`, focus-ring tokens, forced-colors handling) — the mechanical behaviors must integrate with them.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Material palette | Yes | Light/dark ends per material + ink + indicator colors | metal `#e2e6ea→#c3c9cf`, ink `#1e2328` |
| Component inventory | Yes | Which hardware metaphors the screen needs (panel/button/switch/LED/well/paper) | console demo set |
| Light-source direction | Yes | One global direction (convention: top) | top-lit bevels everywhere |
| Behavior spec | Yes | Each metaphor's physical behavior (slide, depress, glow, dim) | switch slides + LED pairs |
| Optional image assets | No | Photographic textures (wood, leather) with declared dimensions | leather card art |

**Prerequisites:**

- [ ] Agreement that realism is **functional** here: every material cue maps to a behavior; ornament (screws, gloss) is decorative-only, `aria-hidden`, and removable.
- [ ] A contrast checker or script — gradient worst-case measurement is mandatory (two shipped values failed it before patching; see Quality Standards).
- [ ] One consistent light source across every component on the screen — mixed lighting is the instant tell of amateur skeuomorphism.

## Outputs

| Output | Format | Location |
|---|---|---|
| Material tokens + panel/button/LED/well/paper recipes + hatches | CSS | `skeuomorphism-skill/examples/skeuo.css` |
| Framework component (optional) | React TSX (`SkeuSwitch`) | `skeuomorphism-skill/examples/SkeuSwitch.tsx` |
| Standalone visual demo (studio console) | HTML (self-contained) | `skeuomorphism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`skeu-switch.js`) | `skeuomorphism-skill/examples/skeu-switch.js` |
| Usage decisions + measured contrast table | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Cast the metaphor inventory:** List the hardware each screen needs and what it *does* (a switch slides, a button depresses, an LED glows/dims, a well receives input). Reject any metaphor whose behavior you can't implement honestly — NN/g failure mode #1 is copying the look without the behavior (their example: an address book that looks flippable but isn't).
2. **Step 2 — Build the material tokens:** Light/dark gradient ends per material, one global light direction, ink per material family, indicator colors. Measure every text/material pair against the gradient's **worst end** before writing components.
3. **Step 3 — Build the surfaces:** Panel = vertical gradient + ≤ 3 %-alpha repeating micro-texture + bevel insets; buttons = gradient + rim highlight + bottom occlusion + engraved labels (`text-shadow` white *below* ink); dark parts get engraved white labels with dark shadows; primary actions get the gloss cap via a clipped `::after` sheen.
4. **Step 4 — Wire behavior + a11y:** `:active` = 1 px travel + shadow collapse; switches slide via `translate` with `role="switch"`/`aria-checked`; LED state always pairs color + text label (WCAG 1.4.1 — color alone never carries state); per-surface focus rings (ink on light metal, white on dark housings); then the `prefers-contrast`, `forced-colors`, `prefers-reduced-motion` blocks.
5. **Step 5 — Verify:** run the checklist at the bottom (contrast ranges, behavior honesty, ornament budget).

## Architecture / Design Principles

### Principle 1 — Realism serves affordance, never decoration alone

**Prefer materials that signal what a control does over materials that merely look rich:**

```css
/* Good: bevel + travel + engraved label = "this is a physical button" */
.skeuo-button {
  background: linear-gradient(180deg, var(--skeuo-metal-hi), var(--skeuo-metal-lo));
  box-shadow: var(--skeuo-drop),
    inset 0 1px 0 rgb(255 255 255 / 0.9),   /* top rim: catches the light */
    inset 0 -2px 3px rgb(0 0 0 / 0.18);     /* bottom: sits in its socket */
  text-shadow: 0 1px 0 rgb(255 255 255 / 0.8);          /* engraved ink */
}
.skeuo-button:active { transform: translateY(1px); }   /* it DEPRESSES */

/* Avoid: ornament with no affordance — Nielsen's "overkill": texture,
   stitching, and gloss on something that behaves like a flat link */
.fancy { background: url(leather.jpg); border-image: url(stitch.png) 12; }  /* ❌ */
```

Rationale: Norman frames skeuomorphism as *cultural constraint* — the learned language that "gives comfort and makes learning easier." Every ornament must either teach the interaction or be demoted to decorative (removable under high-contrast).

### Principle 2 — The metaphor must behave like its material

NN/g documents three failure modes of skeuomorphic design: it copies the real object too loosely (wrong affordance), it clashes with digital mental models, or it makes users work more. The engineering translation: behavior-completeness per component. A switch slides (and its LED + text state change); a button travels 1 px and its shadow collapses; an LED dims when off instead of vanishing; a well reads as recessed and receives focus visibly. Any metaphor you cannot wire end-to-end gets replaced with a plainer control — a realistic-looking lie is worse than a flat truth.

### Principle 3 — Textures never tax text; measure gradients at their worst end

```css
/* Good: grain on the housing, ink on the label, both at full contrast */
.skeuo-panel {
  background:
    repeating-linear-gradient(0deg,           /* brushed grain, ~2.5% alpha */
      rgb(255 255 255 / 0.025) 0 1px, rgb(0 0 0 / 0.02) 1px 2px),
    linear-gradient(180deg, var(--skeuo-metal-hi), var(--skeuo-metal-lo));
}

/* Typography direction rules: engraved ink = light shadow BELOW the glyph;
   raised/embossed = dark shadow ABOVE. Reverse them and the illusion flips */
.engraved { color: var(--skeuo-ink); text-shadow: 0 1px 0 rgb(255 255 255 / 0.8); }
```

Gradient backgrounds are *ranges*: a label's real contrast is against the lightest pixel under light text and the darkest under dark text. This bit the build twice — the demo's original green primary (`#4d9147→#2f6d2b`) measured **3.85:1** at its light end (fails AA body) and was patched to `#316f36→#234f26` (**6.07:1** worst-case); the classic blue focus ring failed metal at **2.59:1** and was replaced with an ink ring (**10.92:1**). Measure ends, not averages.

### Principle 4 — Cheap materials first; photographic realism is a budget line

The 2013 original cost heavy image assets. Modern CSS reproduces convincing materials with gradients alone (brushed metal, machined parts, LEDs, paper) — zero network cost, Baseline rendering. Reserve images/SVG for what gradients genuinely can't do (photographic wood grain, leather) and declare their cost (bytes, requests, maintenance). setproduct's 2026 matrix still rates skeuomorphism "High" implementation difficulty — the discipline is keeping every material *consistent* (same light source, same grain scale, same ink family), which is harder than any single effect.

## State Management / Data Handling

Hardware state is ARIA state + CSS attribute state, paired with redundant signals:

```tsx
// SkeuSwitch.tsx — three redundant signals: slide, LED, text
<button role="switch" aria-checked={on} className="skeuo-switch">
  <span className="skeuo-switch__track" aria-hidden="true">
    <span className="skeuo-switch__thumb" data-on={on || undefined} />
  </span>
</button>
// + <span className="skeuo-switch__state"><span className="skeuo-led" data-on={on}/> ON</span>
```

**Rules:**

- `aria-checked` / `aria-pressed` is the source of truth; the thumb's `translate`, the LED, and the ON/OFF text are *renderings* of it — never independent state.
- Color alone never encodes state (WCAG 1.4.1): every LED pairs with a label; every toggle pairs travel with text.
- Transitions ≤ 120 ms on `transform`/`box-shadow`; `prefers-reduced-motion` removes the *transition* but keeps the instant travel — the jump is feedback, not decoration.
- Photographic states (recording) need a text change too ("Record" ↔ "Stop"), not only a red glow.

## Quality Standards

### Contrast on materials (WCAG 2.2 SC 1.4.3 — hard gate, measured at gradient worst-case)

Ink/light-text pairs measured this session with the WCAG formula:

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#1e2328` on brushed metal light end `#e2e6ea` | **12.62:1** | AAA |
| ink on metal dark end `#c3c9cf` | **9.48:1** | AAA |
| white on dark machined part, light end `#3e444c` | **9.83:1** | AAA |
| ink on paper label `#efe9da` | **13.07:1** | AAA |
| LED green `#33e070` on dark socket | **8.18:1** | AAA (indicator) |
| LED red `#ff5449` on socket | **4.49:1** | AA-UI only — indicator use, label-paired |
| ~~blue ring `#3f7dff` on metal~~ (rejected) | **2.59:1** | fails — replaced by ink ring |
| ~~white on `#4d9147` gradient end~~ (patched) | **3.85:1** | fails — green darkened to `#316f36` = 6.07:1 |

### Use of color (SC 1.4.1 — hard gate)

LEDs and color-coded states always pair with a text label and position; the off-state dims instead of disappearing. Under `forced-colors`, LEDs keep their hue via `forced-color-adjust: none` *only because* labels carry the state.

### Focus visibility (SC 2.4.11 — hard gate)

Focus rings are per-surface: ink-dark on light metal (10.92:1), near-white on dark housings (9.8:1+) — see `skeuo.css` L178–L186. Canonical anti-pattern documented in the wild: a popular beveled-push-button snippet ships `all: unset` with no focus replacement (freefrontend, URL #8) — never adopt ornamental resets without restoring indicators.

## Responsive / Compatibility / Portability

- Browser support: universal — gradients, `box-shadow`, `border-radius` are Baseline (IE9+); no `@supports`, no prefixes. Optional photographic assets are the only compatibility variable (declare `width`/`height`, provide AA text over them).
- Performance: CSS-gradient materials are cheap paint; the budget risk is *consistency labor*, not frame rate. Image textures add bytes — cap them (one material sheet, compressed) and never animate texture backgrounds.
- Dark theme: a retune (dark alloys `#4a5058→#2e333a`, dimmed LED glow, near-white ink) — hardware at night doesn't invert, it dims.
- Test at **320 px, 768 px, 1024 px, 1440 px**: consoles stack vertically on ≤ 480 px; ornament (screws, gloss caps) drops first; labels and state signals never drop.
- Portability: tokens port to Tailwind (`@theme` shadows/arbitrary values); the `SkeuSwitch` pattern adapts to any framework; the LED/well/paper recipes are framework-agnostic CSS.

## Loading, Errors & Edge Cases

```css
/* Forced colors strips every material: controls fall back to system colors
   with CanvasText borders — semantics survive, decoration doesn't. */
@media (forced-colors: active) {
  .skeuo-button { background: Canvas; color: CanvasText; box-shadow: none; border: 1px solid CanvasText; }
}

/* Image texture fails to load: the gradient beneath it IS the material —
   always author gradient-first, image as enhancement layer. */
.material--wood { background: linear-gradient(180deg, #6b4a2f, #53371f); }
.material--wood::after { background: url(wood.jpg); }  /* enhances, never defines */
```

**Rules:** loading states keep the same material with a mechanical indicator (LED blink ≤ motion budget, label "Loading"); error states pair engraved text + LED color + border — never glow alone; content injected dynamically inherits the per-surface focus-ring context (`.skeuo--dark-surface` scoping).

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Wikipedia — Skeuomorph | https://en.wikipedia.org/wiki/Skeuomorph | Canonical reference: 1890 etymology, pottery/temple examples, Don Norman (cultural constraints, perceived affordances), Forstall/Ive history | 2026-12-01 | Official (tertiary, cited) |
| 2 | Computerworld — Usability, not 'flat' design, key to iOS refresh (2013) | https://www.computerworld.com/article/1534897/usability-not-flat-design-key-to-monday-s-ios-refresh.html | The framing Nielsen/Tog quotes: skeuomorphism "overkill" AND flat "a terrible usability mistake" — the golden-middle thesis | 2026-12-01 | Reputable (press) |
| 3 | NN/g — Tablet Website and Application UX (report) | https://media.nngroup.com/media/reports/free/Tablet_Website_and_Application_UX.pdf | The three skeuomorphism failure modes + the Contacts wrong-affordance example + "golden middle ground" | 2026-12-01 | Official (authority) |
| 4 | iMore — Jony Ive killed skeuomorphic design with iOS 7 ten years ago | https://www.imore.com/ios/ios-7/jony-ive-killed-skeuomorphic-design-with-ios-7-ten-years-ago-and-he-was-right-to | The 2013 transition narrative: Forstall ousted, iOS 7 keynote, what flat kept | 2026-12-01 | Reputable (press) |
| 5 | Pratt ixd — Skeuomorphism And Crime: A Historical Perspective | https://ixd.prattsi.org/2015/11/skeuomorphism-and-crime-a-historical-perspective-on-reactionary-design/ | Academic view: the term's journey from obscurity to clickbait; cyclical design history | 2026-12-01 | Reputable (academic) |
| 6 | AppleInsider — Apple designers reportedly divided over skeuomorphic UIs (2012) | https://forums.appleinsider.com/discussion/152504/apple-designers-reportedly-divided-over-use-of-skeuomorphic-uis | Period source: internal division + the Gulfstream leather-stitching anecdote | 2026-12-01 | Community (forum; corroboration) |
| 7 | Setproduct — Glassmorphism, neumorphism, liquid glass, what to use in 2026 | https://www.setproduct.com/blog/liquid-glass-vs-glassmorphism | Five-style comparison matrix (skeuo: High difficulty, decent contrast, nostalgia/games; anti-pattern: heavy app UI) + minimal skeuo-button CSS | 2026-12-01 | Community |
| 8 | Freefrontend — 10+ CSS 3D Buttons | https://freefrontend.com/css-3d-buttons/ | Modern beveled-push-button pattern (7-tier insets, clip-path press) + the `all: unset` focus-flag anti-pattern | 2026-12-01 | Community (curator) |
| 9 | GeeksforGeeks — How to create Skeuomorphic Buttons | https://www.geeksforgeeks.org/css/how-to-create-skeuomorphic-buttons/ | Beginner recipe + the shadows/real-life-icons guidance | 2026-12-01 | Community |
| 10 | KodkodNapsu (Medium) — iOS 26 and the Return of Skeuomorphism (Sort of) | https://medium.com/@KodkodNapsu/ios-26-and-the-return-of-skeuomorphism-sort-of-5ce69ddba02d | The revival record: neo-skeuomorphism naming, Airbnb 2024 icons, Fluent/M3 hybrid depth, Liquid Glass readability caveat | 2026-12-01 | Community |
| 11 | 36kr — I saw the iPhones of the next decade in Apple's "Liquid Glass" | https://eu.36kr.com/en/p/3344305230135940 | The sharpest thesis: skeuomorphism in *principle* vs in *style*; iOS 7–18 was de-materialization, not de-skeuomorphization | 2026-12-01 | Community |
| 12 | Softway — Skeuomorphism: between reality and the digital | https://www.softway.net/blog/skeuomorphism-between-reality-and-the-digital/1500/ | Neo-skeuomorphism framing: the 2025 return of materiality "not through clutter or kitsch" | 2026-12-01 | Community |
| 13 | Dreamstime — The First Visual Trend Predictions For 2026 | https://www.dreamstime.com/blog/first-visual-trend-predictions-2026-76801 | Trend-cycle evidence: skeuomorphic/Frutiger-Aero motifs returning as "a soft rebellion against AI's sterile futurism" | 2026-12-01 | Community |
| 14 | MDN — `box-shadow` | https://developer.mozilla.org/en-US/docs/Web/CSS/box-shadow | Baseline status + syntax (the engine of bevels, sockets, LEDs) | 2026-12-01 | Official |
| 15 | W3C — Understanding SC 1.4.3 Contrast (Minimum), WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 4.5:1/3:1 thresholds behind the measured materials table | 2026-12-01 | Official |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #14–#15 were fetched earlier in this same working session for the sibling skills; #6 is a period forum source used for corroboration only.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/skeuo.css` | `L29–L59` | `:root` / `[data-theme="dark"]` | Material tokens — metal ends, socket, ink, paper, LEDs, ring; every pair annotated with measured ratios; dark retune (alloys dim, not invert) |
| 2 | `examples/skeuo.css` | `L61–L87` | `.skeuo-panel` + screws | **Reuse as-is** — brushed-metal recipe: micro-grain repeating gradient + bevels + decorative corner screws |
| 3 | `examples/skeuo.css` | `L90–L140` | `.skeuo-button` family | **Reuse as-is** — machined button: rim highlight, occlusion, engraved label, 1 px `:active` travel, dark variant, gloss-cap primary |
| 4 | `examples/skeuo.css` | `L142–L175` | `.skeuo-led` / `--off`, `.skeuo-well`, `.skeuo-paper` | **Reuse as-is** — glowing/dimming LED (label-paired), recessed well, paper label |
| 5 | `examples/skeuo.css` | `L178–L207` | per-surface focus + `@media` blocks | **Reuse as-is** — ink ring on light metal / white on dark; prefers-contrast, forced-colors, reduced-motion hatches |
| 6 | `examples/SkeuSwitch.tsx` | `L14–L49` | `SkeuSwitchProps` / `SkeuSwitch` | **Adapt** — `role="switch"` + `aria-checked` + LED/text state pairing; label required |
| 7 | `examples/SkeuSwitch.tsx` | `L52–L63` | usage doc | Rules: three redundant signals, reduced-motion keeps instant travel, WCAG 4.1.2 note |
| 8 | `examples/index.html` | `L19–L66` | `.console`, `.screw`, `.status-strip`, `.led` | **Do not copy — pattern only** — console demo materials inlined |
| 9 | `examples/index.html` | `L67–L91` | `.skeuo-switch` + thumb travel | **Adapt** — mechanical switch: `translate` on `[data-on]`, grip lines, engraved caption |
| 10 | `examples/index.html` | `L92–L131` | `.btn` family + `.paper` | **Adapt** — machined buttons (incl. patched green primary 6.07:1 worst-case), paper note |
| 11 | `examples/index.html` | `L133–L155` | `@media` escape hatches + mobile | Contrast/forced-colors/motion fallbacks; ornament drops first on ≤ 480 px |

| 12 | `examples/skeu-switch.js` | `L14–L120` | createSkeuSwitch / SkeuSwitchElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (skeuo.css L90–L107) — Reuse as-is */
.skeuo-button {
  display: inline-flex; align-items: center; justify-content: center;
  padding: 0.7rem 1.4rem;
  border: 1px solid rgb(0 0 0 / 0.35);
  border-radius: var(--skeuo-radius);
  font: inherit; font-weight: 700;
  color: var(--skeuo-ink);
  text-shadow: 0 1px 0 rgb(255 255 255 / 0.8);       /* engraved: light below */
  background: linear-gradient(180deg, var(--skeuo-metal-hi), var(--skeuo-metal-lo));
  box-shadow: var(--skeuo-drop),
    inset 0 1px 0 rgb(255 255 255 / 0.9),            /* top rim highlight */
    inset 0 -2px 3px rgb(0 0 0 / 0.18);              /* bottom occlusion  */
  transition: transform 90ms ease, box-shadow 90ms ease;
}
.skeuo-button:active { transform: translateY(1px); }  /* mechanical travel */
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit tokens, frameworks, existing material/texture systems, a11y conventions |
| `write_file` | Write | Create/extend `skeuo.css`, component files, demo page |
| `bash` (python) | Execute | Run WCAG contrast scripts (gradient worst-case); grep line refs; **must never** delete files, install packages, or touch anything outside the skill folder |
| Contrast checker (WebAIM / axe / script) | External UI | Measure ink/text against both gradient ends per theme |
| `fetch_page` / `web_search` | Network (agent) | Re-verify history claims, modern recipes, and revival reporting before citing |

**Never:** ship a metaphor whose behavior isn't implemented (look without behavior); leave `all: unset`-style resets without restored focus indicators; encode state in LED color alone; or paste tutorial gradients without worst-case measurement.

## Guardrails & Constraints

- **Hard rule 1 — Behavior-completeness:** every hardware metaphor ships with its full behavior (slide/depress/glow/dim + ARIA state + text signal); otherwise use a plain control.
- **Hard rule 2 — Worst-case contrast:** text on gradient materials is measured against the extreme ends, per theme; ≥ 4.5:1 body / ≥ 3:1 large. Averages are meaningless on gradients.
- **Hard rule 3 — One light source:** every bevel, shadow, and gloss on the screen shares the same direction; mixed lighting breaks the realism instantly.
- **Hard rule 4 — Texture budget:** micro-textures ≤ ~3 % alpha, never behind body text; ornament (screws, gloss, stitching) is `aria-hidden`, decorative-only, and first to drop under `prefers-contrast`.
- **Hard rule 5 — Use-of-color compliance:** LED/color states always pair with labels/text (WCAG 1.4.1); off-states dim, never vanish.
- **Hard rule 6 — Per-surface focus rings:** ink on light materials, near-white on dark housings; verified ≥ 3:1 at both.
- **Hard rule 7 — Escape hatches ship with the material:** `prefers-contrast: more`, `forced-colors`, `prefers-reduced-motion` — all three, every component.
- **Hard rule 8 — Assets declared:** photographic textures are enhancement layers over gradient-defined materials, with dimensions and byte budget stated.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "Skeuomorphism is dead — nobody uses it since iOS 7" | iOS 7–18 de-*materialized*, not de-skeuomorphized (calculator metaphors persist); 2025–26 revived materials wholesale via Liquid Glass and neo-skeuomorphism (Airbnb icons, trend forecasts). The style persists wherever the physical metaphor is the product: audio gear, smart home, games. |
| "Realistic = accessible, because real-world objects are familiar" | Familiarity aids *learning* (Norman), but ornament taxes *reading* — Nielsen: "overly ornate design ends up distracting users." The access win is perceived affordance, and it only holds when behavior matches appearance (NN/g failure modes). Measure text too: materials are gradient ranges. |
| "I'll just add a texture image and call it skeuomorphic" | One texture ≠ material system. Without matched light source, grain scale, and ink family it reads as clip-art. And a texture behind body text measurably taxes legibility — ornament stays off the text. |
| "LEDs are self-explanatory — green means on" | Color alone fails WCAG 1.4.1 (red-green blindness alone breaks it); the shipped red LED sits at 4.49:1 — indicator-grade only. Every LED pairs with a label and position; states also change text. |
| "The fancy 3D button from that CodePen will do" | The popular beveled-push pattern ships `all: unset` with no focus indicator — a keyboard trap for sighted keyboard users. Steal the shadow stack, restore the ring (per-surface), keep the press travel. |
| "Skeuomorphism failed, so realism is bad UX" | What failed was *ornament overkill* (Gulfstream leather). Realism that maps to behavior — a console that looks like a console and acts like one — is the pattern smart-home and audio UIs never abandoned. The failure mode is decoration without affordance, on both ends of the flat/glossy axis. |

## Red Flags

Stop and reconsider if you see:

- **A metaphor with no behavior** — flippable-looking pages that don't flip, switches that don't slide: NN/g failure mode #1; replace with plain controls.
- **Mixed light sources** — one component top-lit, another bottom-lit: the hardware illusion dies; audit every shadow direction.
- **Text sitting on textured/ornamented backgrounds** — grain behind body text taxes legibility; move texture to the housing.
- **Contrast measured against a gradient's average** — ranges need worst-end measurement; two shipped values failed exactly this way before patching.
- **Focus indicators removed by ornamental resets** (`all: unset` and friends) without a per-surface replacement.
- **State encoded in LED color alone** — fails 1.4.1; demand label + position + text.
- **Inconsistent ink families across materials** (a gray ink on metal, a brown ink on paper) — each material gets its measured ink token.
- **Skeuomorphic chrome creeping into data-dense screens** — consoles are instruments, not spreadsheets; demote to accent surfaces.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Every metaphor's behavior works end-to-end: switch slides + `aria-checked` + LED + text; buttons travel and collapse shadows; LEDs dim rather than vanish.
- [ ] Contrast re-run per theme at gradient **worst ends**: ink ≥ 4.5:1 everywhere; patched values documented next to numbers.
- [ ] Single light source audit: all bevels/shadows/gloss share one direction.
- [ ] `prefers-contrast: more`, `forced-colors: active`, and `prefers-reduced-motion: reduce` each produce a usable state (textures drop, borders/labels stay, travel survives as instant feedback).
- [ ] Keyboard pass: per-surface focus rings visible on light metal AND dark housings; no reset-stripped indicators.
- [ ] Color-alone audit: no state depends solely on hue (1.4.1).
- [ ] Ornament budget: screws/gloss/stitching are `aria-hidden`, decorative, and drop first on small screens/high contrast.
- [ ] Asset audit: any photographic texture is an enhancement layer over a gradient-defined material, dimensioned and budgeted.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: screen-reader user testing and OS-level High Contrast toggles — ARIA pattern review, forced-colors emulation, and the measured contrast table are the substitutes.)*

## See Also

- Related skill: `liquid-glass-ui` — the platform-native descendant of this lineage (Apple re-materialized what iOS 7 de-materialized); use when the target is Apple platforms.
- Related skill: `neumorphism-ui` — skeuomorphism's minimalist grandchild (soft extrusion); use for quiet embossing without materials.
- Related skill: `claymorphism-ui` — the playful inflated cousin; use when warmth matters more than realism.
- Related skill: `glassmorphism-ui` — the translucent middle chapter of the trend cycle; use for floating layered chrome.
- Reference doc: `examples/skeuo.css` (materials + hatches), `examples/SkeuSwitch.tsx` (behavior-honest switch), `examples/index.html` (studio console demo).
