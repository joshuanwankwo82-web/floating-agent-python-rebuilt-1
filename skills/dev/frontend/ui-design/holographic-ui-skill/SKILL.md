---
name: holographic-ui
description: Build holographic/iridescent UI — foil surfaces, chromatic gradient text, and pointer-tilt collectible cards with measured scrims, motion escapes, and multi-framework ports. Use when [building spectrum-shifting surfaces, foil cards, rainbow gradient text, Y2K/prism aesthetics]. Triggers on: "holographic", "iridescent", "foil", "prism UI", "rainbow gradient card", "Y2K gradient", "chrome/pearl sheen". Do not use for [data-dense surfaces, long-form reading, whole-site identity — use minimalism or flat-design].
license: MIT
compatibility: Any modern browser (conic-gradient, background-clip: text); React 18+ for the TSX port; zero-dependency vanilla JS + Web Components port; Node (for `node --check`)
metadata:
  version: "1.0.0"
  author: "Arena Agent Series"
  tags: [holographic, iridescent, foil, gradient-text, tilt-card, css-effects, accessibility]
  updated: "2026-12-01"
---

# Holographic / Iridescent UI

## Overview

This skill builds spectrum surfaces that shift with angle and pointer — the foil-sticker look, from Y2K packaging to Spotify Wrapped 2025. It ships one recipe (dark space stage → clustered conic foil → specular sheen → grain → glass panel/plate), one pointer engine (tilt + glare driven by CSS custom properties), and two measured a11y patches discovered the hard way: **panel alpha 0.78 over raw foil** (the canon 0.55 and even aurora's 0.70 both fail body text over the brightest stop) and **plates sit above the glare layer** (a glare sweeping under text re-breaks its worst spot). Success: a hero and collectible cards that read correctly at the worst spot under every gradient, freeze cleanly under reduced motion, and degrade to solid ink without `background-clip: text`.

## When to Use

Use this skill when:

- "Make a foil/holographic collectible card" — trading cards, NFT-style reveals, rare-item moments
- "Iridescent hero / prism landing page" — Gen Z-facing product, music/fashion drop, celebratory moment
- "Rainbow gradient headline that is actually accessible" — chromatic clip:text with measured stops
- "Y2K aesthetic" — chrome, gloss, and CD-era iridescence revived as a seasonal accent

Do NOT use this skill when:

- The surface carries tables, dashboards, or long-form reading — use `flat-design` or `minimalism` and keep holo to a badge
- The user wants the whole product identity holo — the trend canon is explicit: "great for Gen Z-facing products, exhausting for anything else"; redirect to one hero + one accent
- Rapid flashing is requested (sheen/rotation faster than 3 flashes/sec) — photosensitivity law; slow it and offer the pause toggle

## Verify With What the Project Has

- [ ] Read existing design tokens: is there a dark stage + glass panel vocabulary to hang the spectrum on (see `glassmorphism`)?
- [ ] Check for an existing tilt/pointer library (react-spring, motion) — reuse its pointer loop instead of the vanilla engine
- [ ] Check `prefers-color-scheme` handling: this recipe ships dark + pearl modes; don't fork the project's scheme system
- [ ] Check the global reduce-motion reset: if globals already kill CSS animation, the component still needs its own escape (an installed copy never receives the site's reset)

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Stage darkness | Yes | hex | `#06030c` (canon) |
| Foil palette | No | 5 hex stops | `#ff61d2 → #67cfff` (css-gradient.com canon) |
| Chroma text palette | No | 5 hex stops | corpus `CHROMATIC_PALETTE` |
| Content | Yes | strings | card titles, rarity meta, hero copy |
| Motion policy | Yes | enum | `ambient+pointer`, `pointer-only`, `static` |

**Prerequisites:**

- [ ] Modern browser targets (conic-gradient is universal since 2021-era engines; `background-clip: text` needs the `@supports` gate)
- [ ] Contrast-measurement step available (WCAG relative luminance math — a 20-line script)
- [ ] No dependency required for the vanilla port; React 18+ for `HolographicUI.tsx`

## Outputs

| Output | Format | Location |
|---|---|---|
| Token + layer stylesheet | CSS | `examples/holographic.css` |
| React components | TSX | `examples/HolographicUI.tsx` |
| Universal JS port | JS (vanilla + Web Components) | `examples/holographic.js` |
| Master visual demo | HTML (self-contained) | `examples/index.html` |
| Corpus research copies | TSX | `research/tilt-card.tsx`, `research/chromatic-text-reveal.tsx`, `research/text-shimmer.tsx` |
| Skill document | Markdown | `SKILL.md` |

## Execution Protocol

1. **Step 1 — Measure before building:** run the contrast lab against the actual stage. Measure (a) every gradient text stop vs stage, (b) a panel-alpha sweep 0.55→0.78 composited over the WORST (brightest) foil stop — not the average, (c) ink vs white on raw foil, (d) the same over panel+glare. Record the patch point. This skill's measurements: white-on-foil 1.21–2.66:1 (never ship), ink-on-foil 7.46–16.42:1 (fine), muted body over panel at α 0.55 → 2.29:1 FAIL, α 0.70 → 3.84:1 FAIL, **α 0.78 → 5.10:1 PASS**.
2. **Step 2 — Build the layer stack in order:** stage (near-black + static violet bloom) → foil (clustered conic, banding plateaus, oversize `inset: -45%`, one saturate/brightness filter) → sheen (narrow skewed stripe, transform-only slide) → grain (feTurbulence tile @ 5%) → glare (pointer radial, z 1) → content/plates (z 3). Decoration layers all `aria-hidden`.
3. **Step 3 — Wire the pointer engine:** normalized pointer → target rx/ry (±max°, center→edge) + glare gx/gy → rAF lerp (0.18/frame) → CSS custom properties. Re-check `prefers-reduced-motion` and `(hover: hover) and (pointer: fine)` on every event; skip touch (phantom hover). Class `is-live` swaps the smooth-return transition for snappy tracking.
4. **Step 4 — Verify:** run the Verification checklist (syntax, worst-spot re-measure, escape hatches, refs).

## Architecture / Design Principles

### 1. Accent, not identity (the restraint law)

The 2026 trend canon is blunt: holographic UI is "great for Gen Z-facing products, exhausting for anything else." Ship ONE holo surface per screen (hero backdrop or one card row); the rest of the UI stays on the project's base style. A site that is entirely iridescent has no accent left.

### 2. Banding IS the cue (clustered conic, not a smooth rainbow)

A real foil sticker is not a smooth gradient: it has bright plateaus and sudden jumps (the "single biggest visual cue," per gradients.design). Fake it with dead stops — two identical neighbors — inside the conic:

```css
background: conic-gradient(
  from 315deg at 50% 50%,
  var(--foil-1) 0deg 34deg,   /* plateau + jump pattern */
  var(--foil-2) 52deg 84deg,
  var(--foil-3) 102deg 138deg /* …clusters, not a hue sweep */
);
filter: saturate(0.9) brightness(1.02);  /* tame the neon once */
```

Avoid the smooth full-spectrum conic — it reads as "rainbow flag", not "foil".

### 3. Two layers on purpose (foil + specular), glare a third

The foil and the sharp specular stripe are separate layers by design — merging them into one gradient kills the depth illusion (CodeFronts gotcha). The pointer glare is a third layer with its own law:

```css
.hol__glare  { z-index: 1; }  /* pointer radial highlight */
.hol__plate  { z-index: 3; }  /* text plate sits ABOVE the glare */
```

**Prefer z-order over alpha:** measured — glare over a 0.78 panel at the worst foil stop drops muted text to 3.22:1. Don't tune panel alpha to survive glare; stack the plate above it.

### 4. The scrim scales with what is underneath (α 0.78, not 0.70)

Panel alpha is not a style constant — it is a function of the brightest thing behind it. Foil's peak stop (#9dffb0, luminance 0.818) is the brightest surface in this whole skill series: canon α 0.55 → muted 2.29:1; aurora's α 0.70 patch → 3.84:1, still failing; **α 0.78 → muted 5.10:1, white 10.48:1**. Re-measure whenever the foil palette changes.

### 5. Ambient motion is transform-only; text-sized sweeps may animate background-position

The foil rotates and the sheen slides by `transform` alone — a full-bleed layer animating `background-position` repaints the whole surface per frame (series law, carried from liquid-glass/aurora). Gradient-clipped TEXT is the exception: text-sized repaints are cheap, so the headline slide (`hol-slide`) and the corpus text-shimmer both animate `background-position`, sized to the tile for a seamless loop.

### 6. Escape hatches are part of the layer stack

`prefers-reduced-motion` freezes foil/sheen/headline and disables tilt+glare entirely; `prefers-contrast: more` strips the spectrum to a solid stage; `forced-colors: active` removes all decorative layers and hands back system colors. The pause toggle (`aria-pressed`) is the WCAG 2.3.3 user control for the ambient drift.

## State Management / Data Handling

```tsx
// Pointer → CSS vars, written straight to the element. No per-frame state.
const onMove = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
  const el = ref.current;
  if (!el || !enabled) return;
  const r = el.getBoundingClientRect();
  const px = (e.clientX - r.left) / r.width;
  const py = (e.clientY - r.top) / r.height;
  el.style.setProperty('--holo-ry', `${((px - 0.5) * 2 * max).toFixed(2)}deg`);
  el.style.setProperty('--holo-rx', `${((0.5 - py) * 2 * max).toFixed(2)}deg`);
  el.classList.add('is-live');           // DOM-side: no re-render at pointer rate
}, [enabled, max]);
```

**Rules:**

- One derived flag governs all ambient motion: `drifting = !reduced && !userPaused` → the `.is-paused` class flips `animation-play-state` on every ambient layer at once
- Pointer rotation/glare are CSS custom properties, never React state — a re-render per pointermove is the classic holo-card performance bug
- `useHoverCapable()` mirrors the media query live: plugging in a mouse mid-session enables tilt; `createHoloCard` re-checks the same queries per event

## Quality Standards

### Measured contrast (dark stage `#06030c`)

| Token | Value | vs stage | Note |
|---|---|---|---|
| Ink | `#f4f5fa` | 18.80:1 | body on stage/panels |
| Muted | `#a7acc9` | 9.15:1 | 5.10:1 over α-0.78 panel @ worst foil |
| Focus | `#67e8f9` | 14.12:1 | 3px ring, offsets |
| Action | `#7c3aed` | 3.59:1 boundary | white-on 5.70:1 |
| Chroma stops ×5 | `#60a5fa…#fbbf24` | 7.60–12.26:1 | every clip:text frame ≥ 4.5:1 |
| Foil stops ×5 | `#ff61d2…#67cfff` | 7.69–16.92:1 | #9dffb0 = series' brightest (lum 0.818) |

Pearl mode (light scheme `#eef0f6`): ink 15.83:1, muted 6.71:1, focus `#8a5a00` 5.20:1, action `#6d28d9` (white-on 7.10:1), foil reduced to a 14% wash (ink over any wash 13.92–15.61:1), white panel 0.78 over wash → ink 17.47:1 / muted 7.41:1, headline stops `#0e7490`/`#6d28d9`/`#be185d` 4.70–6.24:1. Iridescence over light is nearly free — the scrim math only bites in dark mode.

### Gradient-text fallback-first

```css
.hol__headline { color: var(--holo-ink); }            /* readable WITHOUT @supports */
@supports ((background-clip: text) or (-webkit-background-clip: text)) {
  .hol__headline {
    background-image: linear-gradient(90deg, var(--chroma-1) 0%, …, var(--chroma-1) 100%);
    background-size: 250% 100%;                        /* slide distance = tile → seamless */
    -webkit-background-clip: text; background-clip: text;
    color: transparent; -webkit-text-fill-color: transparent;  /* Safari needs both */
  }
}
```

Verification method: the text node stays a real DOM node (screen readers/copy/search see the string); under reduced motion the gradient pins at `55% 50%` — a middle frame, still rainbow, not sliding; unsupported engines and forced-colors render solid ink. Omit the `@supports` gate and Firefox-without-clip renders invisible text.

## Responsive / Compatibility / Portability

- Test at: 320px, 768px, 1024px, 1440px; dark AND light (pearl) schemes; Safari (`-webkit-text-fill-color`, `-webkit-background-clip`), Firefox (`@supports` path), Chrome/Edge
- ≤ 640px: foil budget shrinks (`inset: -20%`), tilt is force-disabled in CSS and skipped by the engine on coarse pointers, cards drop to one column
- 8-bit display banding: expect visible banding steps on cheap panels — the clustered design uses banding deliberately; test one hero on a low-gamut screen
- Touch: no tilt, no glare (phantom-hover rule from the corpus TiltCard); the foil still drifts — that is the ambient identity, and the pause toggle covers it
- Portability: the JS port is light-DOM (no shadow root), so the page's stylesheet styles the components; `window.HolographicUI` exposes the same API the framework ports use

## Loading, Errors & Edge Cases

```js
// No JS: the hero foil/sheen are CSS-only and still render (build them in markup,
// as index.html does). The JS-built stage (createHoloStage) is an enhancement.
if (typeof window !== 'undefined') window.HolographicUI = HolographicUI;
```

- Old engine without `conic-gradient`: falls back to the radial violet bloom on the stage — panels keep full contrast (the scrim math never depends on the foil rendering)
- No `backdrop-filter` support: panels are alpha scrims and still pass (blur is progressive, contrast is not — series law)
- Forced colors / print: decorative layers `display: none`, system colors take over
- Blend-mode gotcha: `mix-blend-mode` (grain) needs a stacking context — the tilt transform provides it; re-test after any structural edit (CodeFronts gotcha)

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | The Y2K Aesthetic is Fully Back (AIGA Eye on Design) | https://www.aiga.org/eye-on-design/the-y2k-aesthetic-is-fully-back-but-can-it-stick-around | History canon: iridescence as THE Y2K word; McBling → post-recession flatness → mid-2010s fashion revival | 2026-12-01 | Reputable |
| 2 | Y2K Holographic Text Effect (Fontvibe) | https://fontvibe.ai/styles/y2k-holographic | CD-diffraction physics origin — pit-diffracted rainbow; 1999 Photoshop-gradient migration | 2026-12-01 | Community |
| 3 | Spotify Wrapped 2025 aesthetic breakdown (Envato) | https://elements.envato.com/learn/spotify-wrapped-design-aesthetic | Modern revival: retro holographics + analog texture in a mainstream product | 2026-12-01 | Reputable |
| 4 | 50+ UI Design Trends 2026 (Techy Heaven) | https://techyheaven.com/ui-design-trends-2026/ | The restraint law: "great for Gen Z-facing products, exhausting for anything else"; seasonal accent, not identity | 2026-12-01 | Community |
| 5 | Holographic UI Style — Prompts & Tokens (StyleKit) | https://www.stylekit.top/en/styles/holographic | Token bundle + vocabulary (prismatic, pearlescent, color-shifting) | 2026-12-01 | Community |
| 6 | Creating Holographic Effects in CSS (OpenReplay) | https://blog.openreplay.com/creating-holographic-effects-css/ | Layered gradient construction, OKLCH stops, JS cursor custom-properties + throttle, progressive enhancement order | 2026-12-01 | Reputable |
| 7 | Holographic Foil Gradient (CSS Gradient) | https://www.css-gradient.com/gradients/holographic-foil | THE foil palette canon: conic from 315deg, #ff61d2 → #fe9090 → #ffd076 → #9dffb0 → #67cfff (+ oklch variant) | 2026-12-01 | Reputable |
| 8 | Holographic Gradient Generator (gradients.design) | https://gradients.design/holographic-gradient | The banding law: uneven clusters are THE visual cue; saturate(.85) brightness(1.05); holo-text sweep pattern | 2026-12-01 | Community |
| 9 | Holographic NFT Collectible Card (CodeFronts) | https://codefronts.com/components/css-3d-tilt-hover-cards/holographic-nft-collectible-card/ | Two-layer law (foil + specular on purpose), tilt perspective(900px) ±20°, blend-mode stacking gotcha, "handful per viewport" cost rule | 2026-12-01 | Community |
| 10 | Holographic card foil experiment (CodePen q51) | https://codepen.io/q51/pen/bGoRVOj | Early JS tilt + three shine layers pattern — the lineage of the pointer engine | 2026-12-01 | Community |
| 11 | Multi Color Rainbow Text Gradient CSS (CodeFronts) | https://codefronts.com/motion/css-text-gradient-effect/multi-color-rainbow-text-gradient-css/ | Chroma text stops + the #06030c stage used as this skill's dark base; reduced-motion pin | 2026-12-01 | Community |
| 12 | Gradient-Clipped Rainbow Text (Animation Patterns) | https://animationpatterns.art/animations/gradient-clipped-rainbow-text/ | Clip:text a11y canon: real text node, @supports non-negotiable, Safari fill-color prefix, pin at 55%, test rest AND peak frames | 2026-12-01 | Reputable |
| 13 | Gradients and Accessibility (Upliftorch) | https://upliftorch.com/tools/css-gradient/en/blog/gradient-accessibility.html | Photosensitivity law: no effect flashes > 3/sec; WCAG AA/AAA table; reduced-motion mechanism | 2026-12-01 | Community |
| 14 | Making Gradient Backgrounds Accessible (InstantGradient) | https://instantgradient.com/blog/accessible_gradient_guide | Worst-spot law restated for gradients + the mobile bright-light test | 2026-12-01 | Community |
| 15 | Magical Rainbow Gradients with CSS Houdini (Josh W. Comeau) | https://www.joshwcomeau.com/react/rainbow-button/ | The static-default-outside-`no-preference` structure; honest contrast during animated states | 2026-12-01 | Reputable |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/holographic.css` | `L20–L51` | `:root` tokens | Measured dark tokens: stage/ink/muted/focus/action + foil & chroma spectra + the α-0.78 patch rationale — **Adapt** |
| 2 | `examples/holographic.css` | `L56–L67` | pearl mode | Light-scheme overrides: 14% wash math, panel 0.78 white — **Reuse as-is** |
| 3 | `examples/holographic.css` | `L70–L77` | `.hol` stage | Near-black base + static violet bloom; no blur on the stage — **Adapt** |
| 4 | `examples/holographic.css` | `L83–L102` | `.hol__foil` | Clustered conic with dead stops, `inset: -45%`, one filter, transform rotation — **Reuse as-is** |
| 5 | `examples/holographic.css` | `L107–L134` | `.hol__sheen` + `.hol__grain` | Transform-only specular stripe; feTurbulence grain @ 5% — **Reuse as-is** |
| 6 | `examples/holographic.css` | `L137–L160` | `.hol__tilt` + `.hol__glare` | Var-driven tilt + is-live transition swap; glare z 1 (the glare law) — **Reuse as-is** |
| 7 | `examples/holographic.css` | `L166–L185` | `.hol__panel` / `.hol__plate` | Static panel keeps backdrop-filter; transforming plate uses scrim only — **Reuse as-is** |
| 8 | `examples/holographic.css` | `L191–L219` | `.hol__headline` | Fallback-first clip:text over measured chroma stops, seamless 250% slide — **Reuse as-is** |
| 9 | `examples/holographic.css` | `L222–L234` | `.hol__shimmer` | One highlight band over muted copy (corpus text-shimmer pattern) — **Adapt** |
| 10 | `examples/holographic.css` | `L237–L271` | controls | Action/ghost buttons, focus rings, fields on panels — **Adapt** |
| 11 | `examples/holographic.css` | `L274–L323` | pause + escapes + mobile | `.is-paused`, reduce/contrast/forced-colors hatches, ≤640px budget — **Reuse as-is** |
| 12 | `examples/HolographicUI.tsx` | `L1–L15` | `CHROMATIC` | Corpus chroma palette constant with measured ratios — **Reuse as-is** |
| 13 | `examples/HolographicUI.tsx` | `L18–L41` | `usePrefersReducedMotion` / `useHoverCapable` | Live media-query hooks (OS flips respected mid-session) — **Reuse as-is** |
| 14 | `examples/HolographicUI.tsx` | `L43–L99` | `HoloCard` | Pointer → CSS-var engine, no re-render; glare gated on enabled — **Adapt** |
| 15 | `examples/HolographicUI.tsx` | `L101–L135` | `HoloStage` | Layer stack + owned pause toggle; derived `drifting` flag — **Reuse as-is** |
| 16 | `examples/HolographicUI.tsx` | `L138–L155` | `HoloPanel` / `HoloHeadline` / `HoloShimmer` | Text surfaces: panel, clipped headline, shimmer span — **Adapt** |
| 17 | `examples/HolographicUI.tsx` | `L157–L170` | usage doc | Composition example: stage → panel → card — **Reference** |
| 18 | `examples/holographic.js` | `L1–L13` | header | API surface + the "content never moves into decoration" contract — **Reference** |
| 19 | `examples/holographic.js` | `L15–L77` | `createHoloCard` | rAF lerp engine, live media-query re-check, is-live class, destroy() — **Reuse as-is** |
| 20 | `examples/holographic.js` | `L79–L111` | `createHoloStage` | Capture-originals-then-re-home stage builder (never wraps content in decoration) — **Reuse as-is** |
| 21 | `examples/holographic.js` | `L113–L121` | `initHolo` | `data-holo-stage` / `data-holo-card` auto-init with dataset options — **Reuse as-is** |
| 22 | `examples/holographic.js` | `L123–L140` | Web Components + exports | `<holo-stage>` / `<holo-card>` light-DOM, `window.HolographicUI` — **Reuse as-is** |
| 23 | `examples/index.html` | `L7–L180` | inline stylesheet | Condensed full recipe: tokens → layers → controls → escapes → demo layout — **Reference** |
| 24 | `examples/index.html` | `L184–L209` | hero | Stage + veiled foil + sheen + grain + panel with CTA/form + pause button — **Reference** |
| 25 | `examples/index.html` | `L212–L246` | collectible cards | Three tilt cards: art(foil+sheen) → glare → plate stacking in markup — **Reference** |
| 26 | `examples/index.html` | `L249–L333` | anatomy + driver | Layer/cost table + inline tilt engine + pause wiring, self-contained — **Reference** |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The core engine to reuse as-is (`examples/holographic.js` L60–L76, compressed):

```js
const onMove = (e) => {
  if (reduce.matches || !fine.matches) return;   // live re-check per event
  const r = el.getBoundingClientRect();
  const px = (e.clientX - r.left) / r.width;
  const py = (e.clientY - r.top) / r.height;
  target.ry = (px - 0.5) * 2 * max;              // ±max°, center → edge
  target.rx = (0.5 - py) * 2 * max;
  target.gx = px * 100; target.gy = py * 100;
  el.classList.add('is-live');
  wake();                                        // single rAF lerp loop (0.18/frame)
};
```

Corpus sources on disk (`research/`): `tilt-card.tsx` (pointer tilt + glare, hover-capable gate, opacity-15 glare — pattern reference), `chromatic-text-reveal.tsx` (chroma palette, `contain:paint` repaint bounding, sr-only real text — **Do not copy, pattern only**: it is motion-registry code), `text-shimmer.tsx` + its lib (reduced-motion rule travels with the component, `!important` beats inline styles).

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `bash` | Execute | Fetch corpus research via raw.githubusercontent.com; run contrast lab (python3); `node --check` syntax gates |
| `web_search` / `fetch_page` | Network | Verify recipe/history/a11y canon before canonizing |
| `write_file` / `edit_file` | Workspace write | Write `examples/` + `SKILL.md` inside the skill directory only |
| `present_file` | UI | Open the finished SKILL.md for the user |

**Never:** modify files outside the skill's own directory; install toolchains to verify (use `node --check` and balance checks that are already available); fetch a URL you are not prepared to cite.

## Guardrails & Constraints

- White text never sits on raw foil — measured 1.21–2.66:1 across all five stops; ink on foil (7.46–16.42:1) or a plate instead
- Text plates sit ABOVE the glare layer (z-order), and panels over raw foil run α 0.78 — re-measure if the foil palette changes
- Ambient cycles are slow weather: foil 46s, sheen 7s, headline 9s — nothing approaches 3 flashes/sec
- Never animate `backdrop-filter`, and never put it on a transforming surface (per-frame re-raster); plates use alpha scrims only
- Whole-bleed layers animate by transform only; `background-position` animation is reserved for text-sized gradient sweeps
- Keep holo cards to a handful per viewport — blend/tilt repaint every frame
- Every clip:text headline ships a fallback color BEFORE the `@supports` block, stays a real text node, and pins to a readable frame under reduced motion

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The average gradient contrast passes" | WCAG tests the worst spot under the text, not the average — foil's pale-green peak is the test case, and it fails every alpha below 0.78 |
| "0.55 alpha worked for glassmorphism" | Glass sat on dim photos; foil peaks at luminance 0.818 — measured muted 2.29:1 at 0.55, 3.84:1 at aurora's 0.70, 5.10:1 at 0.78 |
| "The glare is subtle, it can sweep under text" | Measured: 15% white glare over the patched panel drops muted text to 3.22:1 — stack plates above glare instead of brightening scrims |
| "I'll animate the foil's background-position for drift" | Full-bleed background-position repaints the viewport layer per frame; rotation/slide via transform is compositor-only |
| "A smooth hue-wheel rainbow looks more premium" | Smooth rainbows read as flags/clip-art; plateaus and jumps are what make foil read as foil (the banding law) |
| "Rainbow text everywhere reinforces the theme" | If every heading is spectrum, no heading is special — one clipped headline per screen; the rest stays ink |

## Red Flags

Stop and reconsider if you see:

- White text touching any foil stop (below ~3:1 — always fails here)
- `backdrop-filter` on a tilting card's plate, or any animated `backdrop-filter`
- Sheen/rotation cycles shorter than ~3s (photosensitive range) and no pause toggle
- `color: transparent` without a preceding fallback color or an `@supports` gate
- A grid of dozens of holo cards (per-frame blend repaint cost)
- Holo treatment applied to forms, tables, or body copy surfaces

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] `node --check` passes on the JS module and on the demo's extracted inline driver
- [ ] Brace/paren balance verified on all four example files
- [ ] Worst-spot re-measured after any palette edit: muted ≥ 4.5:1 over α-0.78 panel at the brightest foil stop; every chroma text stop ≥ 4.5:1 on stage
- [ ] Reduced motion: foil/sheen/headline frozen, tilt+glare absent, headline pinned at a readable frame
- [ ] `prefers-contrast: more` and `forced-colors: active` strip the spectrum and restore solid text
- [ ] Demo opens standalone (no network) in dark and light schemes
- [ ] Reference check: every URL verified, every code ref exists at the stated lines
- [ ] Could not run: real-browser paint profiling of blend/tilt cost — the "handful per viewport" rule is sourced from CodeFronts, not measured here

## See Also

- `glassmorphism` — static glass panels without the spectrum; the panel vocabulary this skill inherits
- `liquid-glass` — Apple-style specular highlights on transparent chrome; pointer sheen without the rainbow
- `aurora-ui` — the blur-melt ambient sibling: same dark stage, slower color fields, its own scrim law
- `maximalism-ui` — when the user wants MORE than one accent; the shared pause/2.3.3 discipline
- `liquid-cursor-reveal` — the other pointer-driven decoration engine; shares the hover-capable gate
