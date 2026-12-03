---
name: progressive-blur-ui
description: Build progressive (variable) blur UI — banded backdrop-filter stacks that dissolve content toward sticky bars, with measured tints carrying text contrast, gradient-only fallbacks for reduced transparency, and a hard static-glass cost budget. Use when [iOS-style dissolving header/footer edges, scroll scrics, sheet edges, glass ramps]. Triggers on: "progressive blur", "variable blur", "blur gradient", "dissolving edge", "backdrop blur ramp", "glass fade". Do not use for [animated blur effects, full-screen frosted panels — cost law forbids; glass cards with uniform blur — use glassmorphism or liquid-glass].
license: MIT
compatibility: Modern browsers with backdrop-filter + mask-image (graceful gradient-only fallback without); React 18+ for the TSX port; zero-dependency vanilla JS + Web Components port; Node (for `node --check`)
metadata:
  version: "1.0.0"
  author: "Arena Agent Series"
  tags: [progressive-blur, backdrop-filter, mask-image, glass, scroll, performance, accessibility]
  updated: "2026-12-01"
---

# Progressive Blur UI

## Overview

This skill builds the variable-blur edge — content that dissolves as it approaches a sticky bar, the way iOS/visionOS surfaces fade into their chrome. The mechanism is a **banded stack**: seven absolutely-positioned layers, each a `backdrop-filter: blur(Npx)` with radii 48→32→16→8→4→2→1px, each confined to one 12.5% band of the edge by a `mask-image` gradient whose opaque core is one band and whose fade overlaps the neighbors — no seams, a perceptually linear ramp. Its five laws: **the band law** (the banded stack IS the effect; one big blur behind one gradient mask is not progressive); **the cost law** (the band is small, static, and the only glass in its edge — never animate a blur radius); **the tint law, measured** (the tint, not the blur, carries text contrast: light white α 0.55 → ink ≥ 17.01:1, dark **black α 0.66** → 6.48:1 — the canon's "swap the rgb" trap composites to mid-gray and fails at 3.30:1); **the mode law** (auto drops the stack under `prefers-reduced-transparency: reduce` or missing `backdrop-filter`, doubling the gradient tint); and **the tablecloth law** (the band is `pointer-events: none`, `aria-hidden`, and no content ever lives inside it). Success: an edge that reads as native glass, keeps bar text AA in every mode and scheme, and costs nothing when scrolled — because nothing in it animates.

## When to Use

Use this skill when:

- "Dissolving header/footer edge" — scroll content softens under a sticky bar instead of fading under a flat color wash
- "iOS-style glass ramp" — sheet edges, bottom bars, visionOS-flavored chrome
- "Blur that increases toward an edge" — the literal request, in any direction
- "Make scrolling feel native" — the contained-scope pattern (scroller + sibling bands)

Do NOT use this skill when:

- The blur should ANIMATE (radius transitions, hover ramps) — the cost law forbids animated backdrop-filter; fade opacity instead, or use `liquid-cursor-reveal`
- A uniform frosted CARD is wanted — that is `glassmorphism` / `liquid-glass`, one layer, not a stack
- The surface is long-form reading with no bars — a dissolving edge needs chrome to dissolve toward

## Verify With What the Project Has

- [ ] Read existing glass tokens: if the project already ships `backdrop-filter` panels, match their radius vocabulary and `-webkit-` prefixing
- [ ] Check for an existing scroll-header component — the band slides UNDER it; extend it rather than forking a second bar
- [ ] Check `prefers-reduced-transparency` handling elsewhere (Safari 17+/Chromium MQ) — reuse the project's opt-out pattern if one exists
- [ ] Check the scroll container: bands must sibling the scroller (or the scroller must be the positioning context) — never nest the band inside transformed ancestors

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Edge position | Yes | enum | `top` / `bottom` (also `left`/`right` via rotated masks) |
| Band height | No | px | 96 desktop / 72 mobile |
| Max blur | No | px | 48 (canon top radius) |
| Layers | No | 1–8 | 7 desktop / 5 mobile budget |
| Mode | Yes | enum | `auto` / `blur` / `gradient` |
| Scheme | Yes | enum | light (white tint) / dark (black tint) |

**Prerequisites:**

- [ ] Contrast-measurement step available (WCAG relative luminance — used on the TINT composite over worst-case content, per scheme)
- [ ] Modern browser targets (`mask-image` universal; `backdrop-filter` ~96% — the fallback is designed in, not an afterthought)
- [ ] No dependency required for the vanilla port; React 18+ for `ProgressiveBlur.tsx`

## Outputs

| Output | Format | Location |
|---|---|---|
| Token + band + mode stylesheet | CSS | `examples/progressive-blur.css` |
| React components (hooks + edge + shell) | TSX | `examples/ProgressiveBlur.tsx` |
| Universal JS port (edge GENERATOR) | JS (vanilla + Web Components) | `examples/progressive-blur.js` |
| Master visual demo | HTML (self-contained) | `examples/index.html` |
| Corpus research copies | TSX | `research/bottom-sheet.tsx`, `research/action-swap-blur.tsx` |
| Skill document | Markdown | `SKILL.md` |

## Execution Protocol

1. **Step 1 — Sweep the tint before styling:** run the tint law per scheme against WORST-CASE content (palest for light, palest for dark-with-black-tint). This skill's lab: light white tint 0.55 over palest → ink 17.01:1, over darkest → 5.98:1 (dark ink is tint-friendly); dark paper tint 0.55 over dark content → ink **3.30:1 FAIL** (the swap-the-rgb trap) → black tint **0.66** over palest → ink **6.48:1 PASS** (0.55 with black tint over palest fails at 4.25 — sweep, don't guess). Also patch the action blue: iOS `#007aff` white-on 4.02 fails AA → `#0062cc` 5.80:1.
2. **Step 2 — Build the band as siblings of the scroller:** scroller (`overflow-y: auto`) in a positioned scope; the band absolutely positioned over the edge; the sticky/absolute bar ABOVE it (z 3 > band 2 > scroller 1). Seven layers per the canon arrays; the tint layer last; the hairline `::after` where glass meets content.
3. **Step 3 — Wire the modes:** `auto` gates the stack on `backdrop-filter` support AND `prefers-reduced-transparency`; gradient-only DOUBLES the tint (capped 1.0); `blur` force-renders (`pb-force-blur` is the explicit opt-in that overrides the MQ). The JS port generates layers from the arrays — layers/radii/height are options, not hand-written CSS.
4. **Step 4 — Verify:** run the Verification checklist (syntax, tint re-sweep per scheme, mode/escape passes, refs).

## Architecture / Design Principles

### 1. The band law (banded stack, overlapping fades)

Seven layers; radii double downward (48→1) which reads as a perceptually linear ramp; each mask's opaque core is one 12.5% band with a one-band fade on each side — the overlaps are what hide the seams:

```css
.pb-band--top .pb-band__layer:nth-child(3) {
  backdrop-filter: blur(16px);
  mask-image: linear-gradient(to bottom,
    transparent 12.5%, #000 25%, #000 37.5%, transparent 50%);
}
```

Avoid the single-blur shortcut: "the banded stack is what makes the falloff look natural" (detail.design). One `blur(48px)` behind one gradient mask produces a dead zone, not a ramp.

### 2. The cost law (small, static, alone)

Every layer is a backdrop-filter surface — the canon caps glass at 3–4 layers per viewport and forbids animating the blur radius (full re-composite per frame ≈ 30fps on phones). The band obeys by construction: 96px tall (72 mobile), zero animations, one edge per viewport region, and the mobile budget drops to 5 layers. Entry/exit fades use opacity — never blur.

### 3. The tint law (measured, per scheme)

The tint — not the blur — carries text contrast at the strong end. Light mode: white tint α 0.55 (ink ≥ 17.01 over palest, 5.98 over darkest — dark ink is tint-friendly). Dark mode: BLACK tint α 0.66 (ink 6.48 over palest). The trap: "swap the rgb values" gives paper-tint-in-dark, which over dark content composites to mid-gray and FAILS at 3.30:1; even black at 0.55 fails over palest (4.25). Sweep the alpha against worst-case content per scheme; the alpha is a measured token, not a style constant.

### 4. The mode law (auto / blur / gradient)

`auto` renders the stack and drops it under `prefers-reduced-transparency: reduce` or missing `backdrop-filter`, DOUBLING the gradient tint (capped at 1.0) so text keeps its contrast without the blur (the lobehub canon). `blur` force-renders (explicit opt-in). `gradient` never renders the stack — the cheap mode for long lists and low-end devices. Forced-colors also drops the stack: the band becomes a Canvas gradient plus its hairline.

### 5. The tablecloth law (content never inside the band)

The band is `pointer-events: none` and `aria-hidden` — a tablecloth, not a plate. Bars anchor their text to the STRONG (most-opaque) end; the fade end dissolves into untouched content. And the containing-block trap: an ancestor with `backdrop-filter` or `transform` becomes the containing block for `position: fixed` descendants — viewport-pinned bars portal OUT of the band's ancestor (the corpus bottom-sheet's documented reason for portal-to-body).

## State Management / Data Handling

```tsx
// The stack is computed from canon arrays; the mode gate is two live media/feature checks.
const stackAllowed =
  mode === 'blur' || (mode === 'auto' && supported && !reducedTransparency);
```

**Rules:**

- Layers derive from `RADII = [48, 32, 16, 8, 4, 2, 1]` and band math (`core = i*step → (i+1)*step`, fade one `step` each side) — change the arrays, not markup
- `usePrefersReducedTransparency` is a LIVE hook (OS flips respected mid-session); `useBackdropFilterSupport` is computed once (engines don't unship features)
- Zero per-frame state anywhere: no scroll listeners are REQUIRED for the band (it is pure CSS positioning); the optional scroll-gate (drop the band when its edge leaves the viewport) is a static toggle, not a loop
- The mode is user choice (`aria-pressed` buttons in the demo) + system preference — both compose: user `blur` overrides the transparency MQ explicitly

## Quality Standards

### Measured contrast

| Token | Light (`#f2f2f7`) | Dark (`#0b0b10`) | Note |
|---|---|---|---|
| Ink | `#1c1c1e` — 15.25:1 | `#f2f2f7` — 17.60:1 | bars, body |
| Muted | `#55555f` — 6.60:1 | `#a0a0ab` — 7.58:1 | meta |
| Caption | `#6e6e78` — 4.52:1 | `#8a8a94` | folios |
| Action | `#0062cc` — white-on 5.80:1 | `#6aa9ff` — 8.16:1 | THE PATCH: iOS #007aff fails (4.02) |
| Focus | accent — 5.20:1 | `#d4b35a` — 9.72:1 | 3px ring |
| Tint (band) | white α 0.55 → ink ≥ 17.01:1 over palest | black α 0.66 → ink 6.48:1 over palest | measured per scheme |
| Fallback tint | white 1.0 → 17.01:1 | black 1.0 | gradient-only mode |

### Mode + escape matrix (verification method)

Test each combination: light+blur, dark+blur, light+gradient, dark+gradient, `prefers-reduced-transparency` (stack drops), no-backdrop-filter engine (stack drops), `forced-colors` (stack drops, Canvas gradient + hairline). Bar text must measure ≥ 4.5:1 in EVERY cell — the tint sweep guarantees it; the blur contributes nothing to the number (it averages the background, which the tint already dominates at the strong end).

## Responsive / Compatibility / Portability

- Test at: 320px, 768px, 1024px, 1440px; light AND dark; Chrome/Safari/Firefox + forced-colors + reduced-transparency emulation
- ≤ 480px: band 96→72px, layers trimmed to 5 (`:nth-child(n+6)` display:none) — the mobile budget
- Safari: `-webkit-backdrop-filter` + `-webkit-mask-image` alongside the unprefixed pair (skipping the prefix silently kills iPhone users' effect)
- Firefox: backdrop-filter works but scroll jank on heavy backdrops is documented — one static band per edge is inside the budget
- Contained scopes (sheets/dialogs): bands + bars as siblings of the scroller inside a positioned wrapper; page-level use: `position: sticky` bars with the band in the same positioned context
- Portability: light-DOM Web Components (`<progressive-edge>`), page stylesheet styles them; `window.ProgressiveBlur` exposes the generator

## Loading, Errors & Edge Cases

```js
// No JS: author the 7 layers in CSS (they ship in progressive-blur.css as nth-child rules).
// With JS: the band host is EMPTY and the generator builds it — same visual, one source of truth.
window.ProgressiveBlur.createProgressiveEdge(el, { position: 'top', maxBlur: 48, layers: 7 });
```

- No `backdrop-filter` (old Firefox/Linux-NG): `@supports not` drops the layers — the doubled tint IS the treatment (readable, not broken)
- `prefers-reduced-transparency: reduce`: stack drops, tint doubles — transparency-averse users get a stronger scrim, never a bare edge
- Containing-block trap: if bars vanish or pin to the wrong ancestor, an ancestor of the band carries `backdrop-filter`/`transform` — portal the bars out (corpus fix)
- Very long feeds: the band cost is constant (it is fixed-size); do NOT add one band per card — one edge per viewport region
- Forced colors: stack drops, band = Canvas gradient, hairline = CanvasText — the boundary survives without glass

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | progressive blur in css (Kenneth Nym) | https://kennethnym.com/blog/progressive-blur-in-css/ | THE layered approach: 7 layers, doubling radii 1→64, stepped masks, gradient tint on top, scroll-container positioning | 2026-12-01 | Community |
| 2 | Progressive Blur Edge · Detail (detail.design) | https://detail.design/detail/progressive-blur-edge | The banded spec (48/32/16/8/4/2/1 with shifted bands), @jh3yy sin() formula, tint for header readability, "the banded stack is what makes the falloff look natural" | 2026-12-01 | Community |
| 3 | Blur Gradients with CSS (EXORD) | https://exord.de/en/blog/blur-gradients-mit-css | Header-edge variant: per-layer 0.5px steps, SCSS loop over layerCount, dynamic --gradient-height | 2026-12-01 | Community |
| 4 | CSS Blur Gradient guide (CopyProgramming) | https://copyprogramming.com/howto/can-you-css-blur-based-on-a-gradient-mask | Method 1 (single masked backdrop) vs Method 2 (stacked layers); Chrome border-radius + mask gotcha; "requires 6-8 divs for smooth transitions" | 2026-12-01 | Community |
| 5 | Add a gradually increasing blur (Stack Overflow) | https://stackoverflow.com/questions/64886612/add-a-gradually-increasing-blur-to-a-block-of-text | The lineage thread: mask+backdrop-filter combos, ::after overlay pattern, @supports fallback to a fade without blur | 2026-12-01 | Community |
| 6 | Liquid Glass CSS: backdrop-filter Recipes + Guardrails (BuildMVPFast) | https://www.buildmvpfast.com/blog/liquid-glass-css-backdrop-filter-recipes-2026 | THE cost law: never animate blur radius (~30fps phones), cap ~20px large surfaces, 3–4 glass layers/viewport, Firefox scroll-jank, ship-it checklist | 2026-12-01 | Reputable |
| 7 | Background Blur in CSS (Empire UI) | https://empire-ui.com/blog/blur-background-css | backdrop-filter vs filter jobs; per-pixel per-frame cost; 3–4 static cap; @supports fallback; ~96% support; will-change sparingly | 2026-12-01 | Reputable |
| 8 | CSS Glassmorphism in 2026 (ToolboxHubs) | https://toolboxhubs.com/en/blog/css-glassmorphism-guide | Scrim-as-contrast-carrier; glass area is per-pixel; -webkit- prefix FAQ ("silently disappears for every iPhone"); Adreno 6xx reality; text-on-glass techniques | 2026-12-01 | Reputable |
| 9 | ProgressiveBlur (Lobe UI) | https://ui.lobehub.com/components/progressive-blur | THE mode canon: auto drops layers under prefers-reduced-transparency OR no support, gradient fallback DOUBLES opacity, layers 1–8, height 64, mode=gradient for long lists | 2026-12-01 | Reputable |
| 10 | Liquid Glass UI components (liquid-glass-ui) | https://liquid-glass-ui.vercel.app/ | visionOS/iOS 26 framing; GPU-accelerated backdrop-filter; browser support matrix (Chrome 76+/FF 72+/Safari 14+) | 2026-12-01 | Community |
| 11 | react-native-liquid-glass-lite (GitHub) | https://github.com/tanvirfaysal11/react-native-liquid-glass-lite | ProgressiveBlurView props (blurAmount/direction/startOffset); VariableBlur credit; web impl "stacks several masked backdrop-filter layers… degrade gracefully to the tint alone" | 2026-12-01 | Community |
| 12 | react-native-blur (GitHub, sbaiahmed1) | https://github.com/sbaiahmed1/react-native-blur | Cross-platform confirmation: ProgressiveBlurView web support "including a real progressive-blur ramp" via CSS backdrop-filter | 2026-12-01 | Community |
| 13 | Progressive Blur React Component (Craftwork/Smooth UI) | https://craftwork.design/components/smooth-ui/progressive-blur | Component-market framing: "stacked backdrop-filter layers, each masked by a shifted gradient, so the blur ramps smoothly instead of cutting off at a hard edge" | 2026-12-01 | Community |
| 14 | BottomSheet (starc007/ui-components, raw) | https://raw.githubusercontent.com/starc007/ui-components/main/components/motion/bottom-sheet.tsx | Corpus gotchas: portal-to-body BECAUSE ancestor backdrop-filter/transform hijacks fixed positioning; scrim = "small radius plus more opacity"; focus trap; scroll lock | 2026-12-01 | Community |
| 15 | ActionSwapBlur (starc007/ui-components, raw) | https://raw.githubusercontent.com/starc007/ui-components/main/components/motion/action-swap-blur.tsx | Corpus companion: blur as a discrete swap animation variant — animation context, not ambient edge | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/progressive-blur.css` | `L40–L63` | `:root` tokens | Measured palette + THE tint tokens (white 0.55 / black 0.66) + band dims — **Adapt** |
| 2 | `examples/progressive-blur.css` | `L66–L107` | stage/bars/cards | Shell, transparent sticky bars, feed card fills with measured ink — **Adapt** |
| 3 | `examples/progressive-blur.css` | `L109–L118` | `.pb-band` | Band container: absolute, pointer-events none, edge variants — **Reuse as-is** |
| 4 | `examples/progressive-blur.css` | `L119–L198` | 14 layer rules | The canon banded stack, authored per nth-child, both directions — **Reuse as-is** |
| 5 | `examples/progressive-blur.css` | `L199–L227` | tint + hairline | THE tint (contrast carrier) + boundary hairline — **Reuse as-is** |
| 6 | `examples/progressive-blur.css` | `L229–L241` | gradient-only mode | Layers dropped, tint doubled/capped — **Reuse as-is** |
| 7 | `examples/progressive-blur.css` | `L242–L265` | reduced-transparency + @supports | MQ + no-support escapes with the same doubled tint — **Reuse as-is** |
| 8 | `examples/progressive-blur.css` | `L268–L289` | controls + focus | Action button (patched blue), ghost, ink-safe focus ring — **Adapt** |
| 9 | `examples/progressive-blur.css` | `L291–L307` | escapes | Reduced-motion kill, forced-colors Canvas band, mobile 5-layer budget — **Reuse as-is** |
| 10 | `examples/ProgressiveBlur.tsx` | `L1–L14` | header | Laws summary + component contract — **Reference** |
| 11 | `examples/ProgressiveBlur.tsx` | `L15–L40` | `usePrefersReducedTransparency` / `useBackdropFilterSupport` | Live MQ hook + one-shot feature check — **Reuse as-is** |
| 12 | `examples/ProgressiveBlur.tsx` | `L41–L59` | `PBMode` + props | auto/blur/gradient + edge options — **Reference** |
| 13 | `examples/ProgressiveBlur.tsx` | `L60–L103` | `ProgressiveEdge` | Generated layer stack + mode gate + tint — **Reuse as-is** |
| 14 | `examples/ProgressiveBlur.tsx` | `L105–L134` | `PBShell` | Scroll shell: bars + both edges + feed — **Reuse as-is** |
| 15 | `examples/ProgressiveBlur.tsx` | `L136–L143` | usage doc | Composition example — **Reference** |
| 16 | `examples/progressive-blur.js` | `L1–L11` | header | API surface + generated-not-authored contract — **Reference** |
| 17 | `examples/progressive-blur.js` | `L13–L25` | RADII + options | Canon radii array + option/dataset parsing — **Reuse as-is** |
| 18 | `examples/progressive-blur.js` | `L26–L63` | layer construction | The generator loop: radii scaled, masks computed, prefixed pairs — **Reuse as-is** |
| 19 | `examples/progressive-blur.js` | `L64–L77` | tint + return | Tint layer + destroy() (originals restored) — **Reuse as-is** |
| 20 | `examples/progressive-blur.js` | `L79–L99` | init + WC + exports | `[data-pb-edge]` auto-init + `<progressive-edge>` + namespace — **Reuse as-is** |
| 21 | `examples/index.html` | `L7–L169` | inline stylesheet | Condensed full system, self-contained — **Reference** |
| 22 | `examples/index.html` | `L171–L188` | page header + mode buttons | Auto/blur/gradient toggle row with aria-pressed — **Reference** |
| 23 | `examples/index.html` | `L189–L220` | scope + scroller + cards | Content scrolls UNDER the glass (sibling architecture) — **Reference** |
| 24 | `examples/index.html` | `L221–L233` | bands + bars | Band hosts (JS-filled) + strong-end-anchored bars — **Reference** |
| 25 | `examples/index.html` | `L235–L261` | laws table | The five laws with measured values + blue-patch footnote — **Reference** |
| 26 | `examples/index.html` | `L263–L334` | inline driver | Edge generator + mode toggle + capability console check — **Reference** |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The pattern to reuse as-is (`examples/progressive-blur.js` L26–L63, compressed):

```js
export function createProgressiveEdge(el, opts = {}) {
  const position = opts.position ?? el.dataset.pbEdge ?? 'top';
  const maxBlur = opts.maxBlur ?? 48;
  const layers = opts.layers ?? 7;
  const step = 100 / layers;
  for (let i = 0; i < layers; i++) {
    const layer = document.createElement('div');
    layer.className = 'pb-band__layer';
    const r = Math.max(1, Math.round((RADII[i] / 48) * maxBlur));
    const mask = `linear-gradient(${position === 'top' ? 'to bottom' : 'to top'},
      transparent ${Math.max(0, i * step - step)}%, #000 ${i * step}%,
      #000 ${(i + 1) * step}%, transparent ${Math.min(100, (i + 1) * step + step)}%)`;
    layer.style.backdropFilter = `blur(${r}px)`;
    layer.style.webkitBackdropFilter = `blur(${r}px)`;
    layer.style.webkitMaskImage = mask;
    layer.style.maskImage = mask;
    el.appendChild(layer);
  }
  // tint layer last — the contrast carrier (see the tint law)
}
```

Corpus sources on disk (`research/`): `bottom-sheet.tsx` (241L — **Adapt** the two gotchas, not the sheet: portal-to-body because ancestor `backdrop-filter`/`transform` hijacks fixed positioning; scrim "small radius plus more opacity keeps the glass look without the jank"; plus focus-trap/scroll-lock discipline for sheet contexts), `action-swap-blur.tsx` (33L — fetched companion; blur as a discrete swap animation, pattern only).

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `bash` | Execute | Fetch corpus research via raw.githubusercontent.com; run tint/contrast lab (python3); `node --check` syntax gates |
| `web_search` / `fetch_page` | Network | Verify recipe/cost/mode canon before canonizing |
| `write_file` / `edit_file` | Workspace write | Write `examples/` + `SKILL.md` inside the skill directory only |
| `present_file` | UI | Open the finished SKILL.md for the user |

**Never:** modify files outside the skill's own directory; install toolchains to verify (use `node --check` and balance checks that are already available); fetch a URL you are not prepared to cite.

## Guardrails & Constraints

- The band is the banded stack — never one large blur behind one gradient mask
- Never animate a blur radius; the band is static; entry fades use opacity; blur stays ≤ ~48px on a ≤96px band and glass layers stay within the 3–4-per-viewport canon
- The tint alpha is swept per scheme against worst-case content — light white 0.55, dark black 0.66 (never "swap the rgb" and keep the alpha)
- The stack drops (tint doubles) under `prefers-reduced-transparency: reduce`, missing `backdrop-filter`, gradient mode, and forced colors — bar text must pass in EVERY cell of the mode × scheme matrix
- The band is pointer-events:none + aria-hidden; no content lives inside it; bars anchor to the strong end
- Bars that pin to the viewport portal out of any ancestor carrying `backdrop-filter` or `transform`
- `-webkit-` prefixes ship alongside every unprefixed `backdrop-filter` and `mask-image`

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "One blur + one gradient mask is the same effect, cheaper" | It produces a dead zone, not a ramp — the banded stack's overlapping fades ARE the falloff; the cost difference is nil at this band size |
| "The blur makes text readable, so the tint is optional" | Measured: at the strong end the tint carries the contrast (17.01 / 6.48); the blur only averages the background — without the tint the dark-mode composite fails at 3.30 |
| "Dark mode = swap the tint rgb, keep 0.55" | Measured FAIL: paper tint in dark mode composites to mid-gray (3.30); even black at 0.55 fails over palest content (4.25) — dark ships black at 0.66 |
| "Animating the blur radius on scroll looks premium" | The canon's hardest rule: animated radius re-composites every frame ≈ 30fps on phones — fade opacity, or animate nothing |
| "prefers-reduced-transparency is niche, skip it" | It is one media query and the fallback is already built (doubled tint) — skipping it hands transparency-averse users an unreadable edge |
| "I'll put the badge inside the band, it looks integrated" | Tablecloth law: the band is pointer-events-none and aria-hidden — anything inside it is invisible to readers and unclickable; content rides the strong-end bar |

## Red Flags

Stop and reconsider if you see:

- A single `backdrop-filter` with one gradient `mask-image` presented as progressive blur
- Any `transition` or `animation` touching `backdrop-filter` values
- Text or interactive elements inside the band, or bars below the band's z-index
- The same tint alpha in both schemes, or no measured tint composite at all
- Bands on every card in a long list (cost law: one edge per viewport region)
- Bars pinned `fixed` inside an ancestor that carries `backdrop-filter`/`transform` (containing-block trap)

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] `node --check` passes on the JS module and on the demo's extracted inline driver
- [ ] Brace/paren balance verified on all four example files
- [ ] Tint re-swept after any palette/scheme edit: bar ink ≥ 4.5:1 over [tint over worst-case content] in BOTH schemes and ALL modes (blur/gradient/forced-colors)
- [ ] Mode matrix passes: auto, blur, gradient × light, dark × reduced-transparency, no-backdrop-filter, forced-colors
- [ ] Band audit: no animations on any layer; band ≤ 96px; layers ≤ 7 desktop / 5 mobile; one edge per viewport region
- [ ] Reference check: every URL verified, every code ref exists at the stated lines
- [ ] Could not run: real-device frame profiling (the 30fps animated-radius figure is canon-sourced) and a live forced-colors session — both are spec/canon-based here

## See Also

- `glassmorphism` — uniform frosted panels: one backdrop-filter layer, the scrim α sweep law this tint law generalizes
- `liquid-glass` — specular glass chrome with the same @supports-gated, never-animated-backdrop discipline
- `aurora-ui` — ambient dark scenes with the same compositor-only motion budget
