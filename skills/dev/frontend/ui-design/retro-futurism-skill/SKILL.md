---
name: retro-futurism-ui
description: Build retro-futurism UI — synthwave horizons (3D neon grid, slit-scan sun, chrome headlines) and cassette-futurism phosphor terminals (green/amber CRT, scanlines, typed transcripts) with glow-off contrast, a measured scanline tax, and full motion escapes. Use when [synthwave/outrun landings, CRT terminal panels, 80s/arcade brand moments, retro sci-fi products]. Triggers on: "retro-futurism", "synthwave", "outrun", "vaporwave", "CRT terminal", "phosphor", "cassette futurism", "neon grid", "80s UI". Do not use for [long-form reading surfaces, banking/health trust products, enterprise dashboards — costume reads as unserious; modern-minimal products — use minimalism].
license: MIT
compatibility: Any modern browser (3D transforms, masks, background-clip: text); React 18+ for the TSX port; zero-dependency vanilla JS + Web Components port; Node (for `node --check`)
metadata:
  version: "1.0.0"
  author: "Arena Agent Series"
  tags: [retro-futurism, synthwave, outrun, crt, phosphor, cassette-futurism, accessibility]
  updated: "2026-12-01"
---

# Retro-Futurism Design UI

## Overview

This skill builds *yesterday's vision of tomorrow* as a working UI system: the synthwave/outrun scene (sky gradient, slit-scan sun, a genuinely 3D neon grid drifting one cell per loop, chrome gradient headlines) and the cassette-futurism phosphor terminal (one hue — green or amber — on a near-black tube, scanlines, faint-breath flicker, typed transcripts). Its four measured laws: **the glow is a halo, not the color** (every base stop passes with the glow off — ink 16.71, cyan 10.18, magenta 7.75, yellow 14.42 on the stage; phosphor green 14.62, amber 10.49 on the tube); **the scanline tax** (contrast is measured THROUGH the 38% stripes: green 14.62 → 6.04:1, still AA); **the phosphor law** (one hue per tube, flicker as a faint breath, effects drop under more-contrast while colors stay); and **the grid law** (a real 3D plane whose vanishing point sits at the horizon, drifting exactly one cell per loop by transform). Success: a cinematic scene whose every text stop passes AA, whose CRT overlays never break readability, and whose motion dies cleanly under reduced-motion and forced-colors.

## When to Use

Use this skill when:

- "Synthwave / outrun landing" — music, gaming, events, creator brands, arcade moments
- "CRT terminal panel / hacker console" — status readouts, boot sequences, sci-fi HUD accents
- "Cassette futurism product UI" — dedicated-device feel: panels, mono labels, monochrome displays (Severance/Alien- Romulus energy)
- "Make it feel like the 80s future" — chrome type, neon tubes, horizon grids

Do NOT use this skill when:

- The surface carries long-form reading or data-dense work — glow + scanlines tax every glyph; use `flat-design` or `minimalism` and keep the scene to a hero
- The product sells trust (finance, health, legal) — the costume reads as unserious
- A real terminal/IDE is wanted (as a tool, not a look) — build a real terminal component; this skill is the aesthetic

## Verify With What the Project Has

- [ ] Read existing dark-mode tokens: the synthwave stage is a specific violet family — extend the project's dark tokens if a near-black violet ground already exists
- [ ] Check for an existing terminal/console component — reuse its transcript/aria approach; this skill's engine only adds the typed visual layer
- [ ] Check the global reduce-motion and forced-colors resets — the scene's escapes must compose with them, not duplicate them
- [ ] Check font availability: mono (phosphor) and a heavy sans (chrome) — system stacks ship in this recipe so nothing loads remotely

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Scene layers | No | flags | sun ✓ / grid ✓ / starfield ✓ |
| Phosphor tone | Yes (terminal) | enum | `green` / `amber` (ONE per tube) |
| Terminal lines | Yes | string[] | `$ boot --sequence retro` |
| Headline | No | string | `NIGHT DRIVE` (chrome gradient) |
| Motion policy | Yes | enum | `ambient+typed`, `static` |

**Prerequisites:**

- [ ] Contrast-measurement step available (WCAG relative luminance math — a 20-line script, used twice: with glow OFF and through the scanline stripes)
- [ ] Modern browser targets (3D transforms, `mask-image`, `background-clip: text` behind `@supports`)
- [ ] No dependency required for the vanilla port; React 18+ for `RetroFuture.tsx`

## Outputs

| Output | Format | Location |
|---|---|---|
| Token + scene + terminal stylesheet | CSS | `examples/retro-futurism.css` |
| React components | TSX | `examples/RetroFuture.tsx` |
| Universal JS port (typed CRT + starfield) | JS (vanilla + Web Components) | `examples/retro-futurism.js` |
| Master visual demo | HTML (self-contained) | `examples/index.html` |
| Corpus research copies | TSX | `research/terminal.tsx`, `research/glitch.tsx` |
| Skill document | Markdown | `SKILL.md` |

## Execution Protocol

1. **Step 1 — Measure twice:** (a) every base stop vs its ground with glow OFF — this skill's lab: stage `#180629` → ink `#f5ecff` 16.71, cyan `#01cdfe` 10.18, magenta `#ff71ce` 7.75, yellow `#fede5d` 14.42, muted `#b8a8d4` 8.74, pink `#ff2d95` 5.53 (borders/large only); tube `#0a100c` → green `#4dff88` 14.62, amber `#ffb000` 10.49. (b) the scanline tax: re-measure text through the 38% stripes — green drops to 6.04:1, still AA. If a stop fails with glow off, change the stop, never the glow.
2. **Step 2 — Build the scene as three aria-hidden layers:** sun (one circle, vertical heat gradient, slit-scan via `repeating-linear-gradient` mask, bloom behind), grid (one element, two repeating gradients, `perspective(340px) rotateX(62deg)`, vanishing point at the horizon, outline as the horizon line), starfield (JS-seeded dots, CSS twinkle). Content rides the `.rf__stage-content` plane above.
3. **Step 3 — Wire type and terminals:** chrome headline via measured five-stop gradient + stacked drop-shadow filters (fallback ink first); solid neon text via text-shadow; phosphor terminal via the typed engine — full transcript to a visually-hidden region, typed reveal to an aria-hidden visual layer, block caret, `speed ≤ 0` or reduce = instant.
4. **Step 4 — Verify:** run the Verification checklist (syntax, both measurements, reduce/more-contrast passes, transcript check, refs).

## Architecture / Design Principles

### 1. The glow law (halo, not color)

Glow sells the neon; contrast is carried by the base stop. Never count bloom as luminance:

```css
/* Solid neon text: text-shadow allowed — glyphs are solid-filled */
.rf__neon { color: var(--rf-cyan);            /* 10.18:1 with glow OFF */
  text-shadow: 0 0 10px rgba(1, 205, 254, 0.8); }

/* Gradient-clipped chrome: text-shadow BLEEDS through transparent fills —
   glow must be filter drop-shadows hugging the gradient glyphs */
.rf__chrome { filter: drop-shadow(0 0 6px rgba(255,255,255,.7))
                        drop-shadow(0 0 22px rgba(255,45,149,.55)); }
```

The Phosphor-theme canon states it best: the glow *haloes a glyph instead of thickening it*.

### 2. The scanline tax (measure THROUGH the stripes)

CRT stripes darken glyph rows too — the overlay is `2px transparent / 2px @38% black`, and the worst case is a glyph row under a stripe: phosphor green drops 14.62 → **6.04:1**, still AA. Two hard rules follow: never stack heavy scanlines over small text (the CRT-tool canon), and re-run the tax whenever the stripe alpha changes.

### 3. The phosphor law (one hue, faint breath)

A tube carries ONE phosphor — green OR amber — on near-black; no second chroma. Flicker is `steps(1)` with dips ≤ 8% (a faint breath, below the flash-danger zone), and dies with reduced motion. Under `prefers-contrast: more` the theme drops glow, scanlines, and bloom but KEEPS its colors and shapes. Pick phosphor pairs that pass AA outright — "classic" low-contrast green strands deuteranopia users (the Cathode critique).

### 4. The grid law (real 3D, one cell per loop)

The floor is a genuinely 3D plane — `perspective-origin` at the top edge puts the vanishing point exactly at the horizon — and its drift translates ONE CELL (42px) along the rotated axis per loop: seamless and compositor-only. Never animate `background-position` on the plane (the pre-3D lineage's trick; full-layer repaint).

```css
@keyframes rf-grid-drift {
  from { transform: perspective(340px) rotateX(62deg) translateY(0); }
  to   { transform: perspective(340px) rotateX(62deg) translateY(42px); }
}
```

The sun is slit-scanned by a `repeating-linear-gradient` MASK — not sliced into divs. The sun's heat (magenta bloom at the horizon) never desaturates: "the horizon anchor cannot lose its heat."

### 5. Chrome headline: measured stops, canon dark-band lifted

The canon's chrome gradient dips to a near-black band (`#7a1150 53%`) which fails 3:1 large-text on this stage — lifted to `#e9d5ff`; the horizon-slice look is carried by the hue jump (magenta→lavender), not a luminance dip. Every stop measures ≥ 3:1 (white 19.14, `#ffd9f4` 15.03, magenta 7.75, `#e9d5ff` 14.06), the text node stays real, and unsupported engines render solid ink.

### 6. Decoration is aria-hidden; transcripts ship for readers

Sun, grid, stars, scanlines, carets: `aria-hidden`. The typed terminal is the exception that proves the rule — its TYPING is decorative (aria-hidden visual layer), but its full transcript renders instantly to a visually-hidden region, so readers get the text without waiting for the animation.

## State Management / Data Handling

```tsx
// One derived flag drives every ambient layer; the terminal owns typing state.
const reduced = usePrefersReducedMotion();
const [userPaused, setUserPaused] = useState(false);
const drifting = !reduced && !userPaused;   // → .is-drifting / .is-paused
```

**Rules:**

- `drifting = !reduced && !userPaused` gates grid drift, star twinkle, scanline roll, flicker, and caret blink — one toggle (2.3.3), one class flip
- The typing engine keeps zero React state: timers + DOM text mutation inside an aria-hidden layer; transcripts are computed once from the authored lines
- Reduced-motion flips mid-session are live: the engine listens and renders instantly (no stale typing loop)
- No network, no images — the whole scene is gradients, masks, transforms, and six elements (the "no image, no script" canon for the scene)

## Quality Standards

### Measured contrast (stage `#180629`, tube `#0a100c`)

| Token | Value | Pair | Ratio |
|---|---|---|---|
| Ink | `#f5ecff` | body on stage | 16.71:1 |
| Muted | `#b8a8d4` | decks on stage | 8.74:1 |
| Cyan | `#01cdfe` | tube text, buttons | 10.18:1 (9.85 on fill) |
| Magenta | `#ff71ce` | accents, card heads | 7.75:1 |
| Yellow | `#fede5d` | focus ring, sun top | 14.42:1 |
| Pink | `#ff2d95` | borders/sun/large only | 5.53:1 |
| Phosphor green | `#4dff88` | green tube | 14.62:1 (→ 6.04 under stripes) |
| Phosphor amber | `#ffb000` | amber tube | 10.49:1 |
| Chrome stops ×5 | white→magenta→lavender | large text | 19.14 / 15.03 / 7.75 / 14.06 |
| Grid line | cyan @ 0.55 | non-text boundary | 3.61:1 |
| Focus ring | `#fede5d` | non-text, all grounds | 14.42:1 |

### The typed terminal (corpus-faithful)

Verification method: characters land at 18ms stagger (typed, not faded — the corpus `TextReveal` discipline); a solid block caret (0.55ch × 1.1em) parks after the last glyph; the caret blinks only while drifting and is solid under reduce; the transcript exists in the DOM from the first frame (grep for `[data-rf-transcript]` in the demo's console check).

## Responsive / Compatibility / Portability

- Test at: 320px, 768px, 1024px, 1440px; synthwave scene AND both phosphor tubes; Chrome/Firefox/Safari (`-webkit-` prefixes for clip:text and masks)
- ≤ 640px: grid height 46%→34%, cell 42→30px, sun 38→46vw, terminal font 0.92→0.85rem — the horizon stays below the headline
- Masks and 3D transforms: universally supported; `background-clip: text` gated by `@supports` (fallback ink)
- Touch: nothing here depends on hover; the pause toggle covers ambient motion on all input modes
- Portability: light-DOM Web Components (`<retro-terminal>`, `<retro-starfield>`), styled by the page stylesheet; `window.RetroFuture` exposes the engine

## Loading, Errors & Edge Cases

```js
// No JS: the scene renders statically (sun/grid are markup); the terminal shows
// its authored lines untyped; the starfield simply has no stars.
<div data-retro-terminal data-speed="18" data-title="● tty0 — boot">…lines…</div>
```

- No `mask-image` support (old engines): the sun renders as a full circle — still on-brand; the slit-scan is an enhancement
- Reduced motion: drift, roll, flicker, twinkle, and blink all stop; the scene is a static poster — still complete
- `prefers-contrast: more`: glow, scanlines, bloom, and card/button shadows drop; colors, borders, and text stay (the Phosphor canon — never leave the user with a blank void)
- Forced colors: scene gradients strip to Canvas; sun/grid hide; chrome falls back to CanvasText; tubes become plain bordered boxes — text survives everywhere
- Very long terminal transcripts: type time grows linearly — cap at ~12 lines or set `data-speed="0"` for instant render

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Retro Futurism In Web Design (Diverse Website Design) | https://diversewebsitedesign.com.au/retro-futurism-in-web-design-nostalgia-meets-next-gen-ux/ | Era research guide: 50s–60s atomic age, 80s neon grids, 90s–2000s early web; faux-CRT + nostalgic microinteractions | 2026-12-01 | Community |
| 2 | Retrofuturism Web Design · Visual Playground | https://drjulsgilliam.github.io/HTML-CSS-Visual-Playground/retrofuturism-design.html | THE CSS recipe set: scene gradients, sun glow, perspective grid, chrome via layered shadows, neon-edged cards, effect taxonomy | 2026-12-01 | Community |
| 3 | Cassette Futurism (Aesthetics Wiki) | https://aesthetics.fandom.com/wiki/Cassette_Futurism | Sub-style canon: 1970–mid-90s, boxy CRTs, green/amber mono displays, beige boxes, formicapunk, Blade Runner/Tron lineage | 2026-12-01 | Community |
| 4 | Aesthetics Exploration: Synthwave (aesdes) | https://www.aesdes.org/2024/01/24/aesthetics-exploration-synthwave/ | Synthwave history: pink+cyan from early-80s CG color limits (after green phosphor), striped sun, chrome sans + neon script | 2026-12-01 | Community |
| 5 | Retro UI: the aesthetics that inspired our kit (Indiebytes) | https://www.indiebytes.dev/blog/retro-ui-the-aesthetics-that-inspired-our-kit | Cassette futurism as tactile foundation: chunky buttons, segmented readouts, amber/green monochrome; Severance/Alien Romulus resurgence | 2026-12-01 | Reputable |
| 6 | 80s Retro Synthwave Neon Text (CodeFronts) | https://codefronts.com/motion/css-neon-text-effect/80s-retro-synthwave-neon-text/ | Chrome gradient recipe + stacked drop-shadow filters (not text-shadow) + cyan tube subhead + stage gradient stops | 2026-12-01 | Community |
| 7 | Synthwave Neon pricing (CodeFronts) | https://codefronts.com/layouts/css-pricing-sections/synthwave-neon/ | Three-layer scene assembly; grid crosshatch + rotateX(60deg); mask fade; "the sun stays magenta — the horizon anchor cannot lose its heat" | 2026-12-01 | Community |
| 8 | Synthwave 3D Retro Grid (CodeFronts) | https://codefronts.com/motion/css-background-animations/retro-cyberpunk-grid-synthwave-horizon/ | The grid law: genuinely 3D plane, perspective-origin 50% 0 = horizon, one-cell loop, slit-scan sun via mask, six elements no images | 2026-12-01 | Community |
| 9 | Synthwave Sunset (CodePen, CraftFire) | https://codepen.io/CraftFire/pen/zYxrVjg | Classic SCSS lineage: horizon gradient stops, background-position scroll (the pre-3D trick this skill replaced with transform) | 2026-12-01 | Community |
| 10 | CRT Effect & Filter Online (Vinxle) | https://www.vinxle.com/filters/crt | CRT canon: green/amber phosphor tones, scanline/glow settings, "avoid heavy scanlines when the image includes small text" | 2026-12-01 | Community |
| 11 | Phosphor CRT theme PR #107 (novadeck) | https://github.com/mzpkdev/novadeck/pull/107 | THE a11y framework: glow haloes glyphs, WCAG minimums per ground (4.5/3:1), reduced motion stills everything, more-contrast drops effects keeps colors, flicker as faint breath | 2026-12-01 | Community |
| 12 | Retro CRT Terminal Text Effect (Colorion) | https://text-effects.colorion.co/effects/crt-terminal-text-effect/ | Pure-CSS CRT: #4dff88 + text-shadow, scanlines 2px/4px @38%, roll 6s, flicker steps(1) 3.4s, respects reduce | 2026-12-01 | Community |
| 13 | Cathode terminal makeover review (Lifetips) | https://lifetips.alibaba.com/tech-efficiency/cathode-gives-terminal-a-retro-makeover-on-mac-and-ios | The critique this skill designs against: low-contrast phosphor green fails WCAG AA for deuteranopia; flicker below fusion threshold | 2026-12-01 | Community |
| 14 | Ghostty CRT shaders (thijskok) | https://github.com/thijskok/ghostty-shaders | Terminal-native lineage: amber/green/blue phosphor, subtle scanlines & flicker — the look professionals actually run | 2026-12-01 | Community |
| 15 | NotFoundTerminal (starc007/ui-components, raw) | https://raw.githubusercontent.com/starc007/ui-components/main/components/motion/not-found/terminal.tsx | Corpus typed-terminal pattern: per-char stagger 0.012–0.018s (typed not faded), block caret motion-safe pulse, terminal bar anatomy | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/retro-futurism.css` | `L30–L52` | `:root` tokens | Measured palette: stage/ink/neons/tubes + scan alpha + durations — **Adapt** |
| 2 | `examples/retro-futurism.css` | `L54–L63` | `.rf` stage | Sky gradient + content-plane stacking — **Reuse as-is** |
| 3 | `examples/retro-futurism.css` | `L65–L79` | `.rf__sun` | One circle + heat gradient + slit-scan mask + bloom — **Reuse as-is** |
| 4 | `examples/retro-futurism.css` | `L80–L99` | `.rf__grid` + drift | Real 3D plane, vanishing point at horizon, one-cell transform loop — **Reuse as-is** |
| 5 | `examples/retro-futurism.css` | `L102–L110` | `.rf__star` | JS-seeded dots + twinkle keyframes — **Adapt** |
| 6 | `examples/retro-futurism.css` | `L112–L137` | `.rf__chrome` | Measured five-stop gradient, filter glow, fallback-first @supports — **Reuse as-is** |
| 7 | `examples/retro-futurism.css` | `L139–L143` | `.rf__neon` | Solid neon text — text-shadow correct here — **Reuse as-is** |
| 8 | `examples/retro-futurism.css` | `L145–L179` | phosphor terminal | Tube + amber variant + bar; one hue per tube (the phosphor law) — **Reuse as-is** |
| 9 | `examples/retro-futurism.css` | `L180–L201` | scanlines + flicker | 2px/4px @38% overlay + roll + faint-breath steps(1) flicker — **Reuse as-is** |
| 10 | `examples/retro-futurism.css` | `L203–L214` | caret | Solid block caret; blink gated on drifting — **Reuse as-is** |
| 11 | `examples/retro-futurism.css` | `L216–L235` | neon buttons | Glow borders, hover lift, magenta/ghost variants — **Adapt** |
| 12 | `examples/retro-futurism.css` | `L237–L252` | focus + fields | Yellow ring (14.42:1) + tube-adjacent inputs — **Reuse as-is** |
| 13 | `examples/retro-futurism.css` | `L254–L262` | `.rf__card` | Neon-edged scene cards — **Adapt** |
| 14 | `examples/retro-futurism.css` | `L265–L312` | pause + escapes + mobile | is-paused, reduce/contrast-more/forced-colors, ≤640px budget — **Reuse as-is** |
| 15 | `examples/RetroFuture.tsx` | `L1–L27` | header + `usePrefersReducedMotion` | Live motion-preference hook (OS flips respected) — **Reuse as-is** |
| 16 | `examples/RetroFuture.tsx` | `L28–L68` | `RetroStage` | Scene layers + owned pause toggle; derived `drifting` flag — **Reuse as-is** |
| 17 | `examples/RetroFuture.tsx` | `L70–L83` | `ChromeHeadline` / `NeonText` | The two glow vehicles: filter vs text-shadow — **Reuse as-is** |
| 18 | `examples/RetroFuture.tsx` | `L84–L117` | `PhosphorTerminal` | Real-text lines + block caret + tone prop — **Reuse as-is** |
| 19 | `examples/RetroFuture.tsx` | `L118–L129` | `NeonButton` | Glow-edged control — **Adapt** |
| 20 | `examples/RetroFuture.tsx` | `L130–L138` | usage doc | Composition example — **Reference** |
| 21 | `examples/retro-futurism.js` | `L1–L108` | `createPhosphorTerminal` | Typed CRT engine: sr-only transcript + aria-hidden typing + reduce = instant — **Reuse as-is** |
| 22 | `examples/retro-futurism.js` | `L109–L149` | `createStarfield` + `initRetro` | Seeded dots + `[data-retro-terminal]`/`[data-starfield]` auto-init — **Reuse as-is** |
| 23 | `examples/retro-futurism.js` | `L150–L172` | WC + exports | `<retro-terminal>` / `<retro-starfield>` + `window.RetroFuture` — **Reuse as-is** |
| 24 | `examples/index.html` | `L7–L141` | inline stylesheet | Condensed full system, self-contained — **Reference** |
| 25 | `examples/index.html` | `L145–L169` | hero markup | Scene layers in order + chrome headline + neon controls + pause — **Reference** |
| 26 | `examples/index.html` | `L171–L302` | phosphor deck + laws table + driver | Typed green terminal, static amber readout, measured-laws table, inline engine — **Reference** |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The pattern to reuse as-is (`examples/retro-futurism.css` L82–L99, compressed):

```css
.rf__grid {
  position: absolute; left: -50%; right: -50%; bottom: -2px; height: 46%;
  background-image:
    linear-gradient(rgba(1, 205, 254, 0.55) 2px, transparent 2px),
    linear-gradient(90deg, rgba(1, 205, 254, 0.55) 2px, transparent 2px);
  background-size: 42px 42px;
  transform-origin: 50% 0;
  transform: perspective(340px) rotateX(62deg);   /* vanishing point = horizon */
  outline: 1px solid rgba(1, 205, 254, 0.35);     /* the horizon line */
}
@keyframes rf-grid-drift {                        /* one cell per loop, seamless */
  from { transform: perspective(340px) rotateX(62deg) translateY(0); }
  to   { transform: perspective(340px) rotateX(62deg) translateY(42px); }
}
```

Corpus sources on disk (`research/`): `terminal.tsx` (89L — **Adapt**: per-char typed stagger, block caret with `motion-safe` pulse, terminal-bar anatomy; its `TextReveal` dependency becomes this skill's JS typing engine), `glitch.tsx` (111L — fetched companion; RGB-split 404 pattern, not reused here).

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `bash` | Execute | Fetch corpus research via raw.githubusercontent.com; run contrast lab (python3, twice: glow-off + scanline tax); `node --check` syntax gates |
| `web_search` / `fetch_page` | Network | Verify recipe/history/a11y canon before canonizing |
| `write_file` / `edit_file` | Workspace write | Write `examples/` + `SKILL.md` inside the skill directory only |
| `present_file` | UI | Open the finished SKILL.md for the user |

**Never:** modify files outside the skill's own directory; install toolchains to verify (use `node --check` and balance checks that are already available); fetch a URL you are not prepared to cite.

## Guardrails & Constraints

- Never count glow as contrast — every base stop passes its ground with the glow off; re-measure after any palette change
- Text-shadow never touches background-clip:text glyphs — clipped text glows via filter drop-shadows only
- Scanline contrast is measured THROUGH the stripes; heavy scanlines never sit over small body text
- One phosphor hue per tube (green OR amber); both shipped pairs pass AA; flicker is steps(1) with dips ≤ 8% and dies under reduced motion
- The grid drifts one cell per loop by transform; background-position animation on the plane is forbidden (full-layer repaint)
- Sun, grid, stars, scanlines, and carets are aria-hidden; the terminal ships its full transcript to a visually-hidden region immediately
- `prefers-contrast: more` drops the effects but keeps the colors — never leave the user a blank void

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "The glow makes it readable" | Glow is blur, not luminance — measure the base stop with the glow off; cyan is 10.18:1 because of its color, not its halo |
| "Classic CRT green (#0f0 on black dimmed) is authentic" | Authentically low-contrast green fails AA and strands deuteranopia users (the Cathode critique) — pick a measured pair like #4dff88/#0a100c (14.62:1) |
| "Scanlines over everything sell the CRT" | The CRT canon is explicit: heavy scanlines over small text destroy legibility — scanlines belong to the tube, not the stage |
| "The grid can scroll via background-position" | The rotated plane would repaint the whole layer per frame — one cell per loop by transform is seamless and compositor-only |
| "Flicker with real opacity swings is authentic" | Full swings flirt with the flash-danger zone; a faint breath (steps(1), ≤8%) reads as CRT and stays safe, and reduce kills it entirely |
| "The sun needs thirty divs for the slit-scan" | One repeating-linear-gradient MASK does it — the canon's six-element scene had no images and no slices |

## Red Flags

Stop and reconsider if you see:

- `text-shadow` on a `background-clip: text` element (glow bleeds through transparent fills)
- Contrast claimed WITH glow, or never re-measured through the scanline stripes
- Scanlines or grain over body copy; two chroma colors in one tube
- `background-position` animation on the grid plane; sun built from sliced divs
- Flicker with large opacity swings or no reduced-motion guard; a scene whose more-contrast mode goes blank
- Content placed inside a decorative layer (sun/grid/starfield) instead of the stage-content plane

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] `node --check` passes on the JS module and on the demo's extracted inline driver
- [ ] Brace/paren balance verified on all four example files
- [ ] Both measurements re-run after any palette edit: base stops with glow OFF, and text through the scanline stripes (≥ 4.5:1 both ways)
- [ ] Reduced-motion pass: drift, twinkle, roll, flicker, and blink all stop; the poster still reads
- [ ] More-contrast pass: glow/scanlines/bloom/shadows drop, colors and borders stay
- [ ] Transcript check: `[data-rf-transcript]` exists with full text from the first frame
- [ ] Reference check: every URL verified, every code ref exists at the stated lines
- [ ] Could not run: real deuteranopia simulation and physical-CRT hardware checks — the phosphor-pair choices are WCAG-measured here, not vision-condition-simulated

## See Also

- `aurora-ui` — the dark ambient sibling: same compositor-only drift discipline, color fields instead of horizons
- `holographic-ui` — the Y2K branch of retro-futurism: chrome gradients and clip:text laws this skill shares
- `maximalism-ui` — loud palettes with the same pause/2.3.3 motion discipline
