---
name: neubrutalism-ui
description: Build neubrutalist/brutalist UI — thick black borders, hard offset shadows with zero blur, flat acid fills, and a press that physically pushes controls into their own ink, with measured per-fill text colors and forced-colors survival. Use when [bold flat UI, Gumroad-style landings, indie/creator brands, sticker-and-shadow components]. Triggers on: "neubrutalism", "neo brutalism", "brutalist UI", "hard shadow", "thick borders", "Gumroad style", "anti-design". Do not use for [banking/health/government trust surfaces, enterprise dashboards — the visual noise reads as unserious; soft-shadow aesthetics — use neumorphism or liquid-glass].
license: MIT
compatibility: Any modern browser (box-shadow, transforms); React 18+ for the TSX port; zero-dependency vanilla JS + Web Components port; Node (for `node --check`)
metadata:
  version: "1.0.0"
  author: "Arena Agent Series"
  tags: [neubrutalism, brutalism, hard-shadow, borders, flat-color, accessibility]
  updated: "2026-12-01"
---

# Neubrutalism / Brutalism

## Overview

This skill builds the neubrutalist system: thick black borders (3px), hard offset shadows with zero blur (`6px 6px 0 0` — any blur breaks the style), flat saturated acid fills, square corners, and motion that snaps (80ms linear). Its four measured laws: **ink passes on every fill (5.92–15.33:1) while white passes only on ink** (the per-fill law); **the focus ring is ink**, because the canon's accent ring fails non-text contrast on fills (blue-on-red 2.37:1); **the press translates the FULL shadow offset while the shadow drops to zero** — footprint never changes; and **the shadow carries no state alone**, because forced-colors mode deletes every box-shadow on the page. Success: a loud, obviously-clickable UI that stays AA everywhere, survives forced colors via its borders and underlines, and reads as deliberate rather than unfinished.

## When to Use

Use this skill when:

- "Gumroad-style landing / indie SaaS that wants to feel human and confident"
- "Bold flat components — buttons that visibly press, cards with stamped shadows"
- "Anti-corporate / creator / merch / event brand identity"
- "Brutalist portfolio" — pair this recipe with pure-brutalism tokens (mono type, monochrome, no fills)

Do NOT use this skill when:

- The product sells trust (banking, health, legal, government) — the canon is explicit that loud flat UI reads as unserious there; use `minimalism` or `flat-design`
- Enterprise dashboards or data-dense tools — use `bento-grid`
- The user wants soft shadows, gradients, or blur — that is `neumorphism` / `liquid-glass` territory, the exact opposite recipe

## Verify With What the Project Has

- [ ] Read existing tokens: neubrutalism needs a ground, an ink, and 2–3 acid fills — reuse brand fills if present, then MEASURE them (ink on fill, white on fill)
- [ ] Check the global focus-visible style: if the project already ships an outline system, extend it with the ink ring instead of forking
- [ ] Check for an existing marquee/ticker component — reuse its loop; the port here exists only because the seamless duplicate track needs JS
- [ ] Check `forced-colors` handling elsewhere in the product: if components elsewhere already map to Canvas/CanvasText, match that vocabulary

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Ground + ink | Yes | hex pair | `#f4f1e8` / `#0c0c0c` |
| Acid fills | No | 2–4 hex | `#ffe500`, `#ff4d2d`, `#00d3c1`, `#b7a6ff` |
| Accent ink (text on paper) | Yes | hex | `#1f3bd8` (6.95:1) |
| Shadow offset / border | No | px tokens | 6px / 3px (3px / 2px ≤480px) |
| Content | Yes | strings | cards, buttons, ticker items |

**Prerequisites:**

- [ ] Contrast-measurement step available (WCAG relative luminance math — a 20-line script)
- [ ] Modern browser targets (box-shadow + transform are universal; `inert` for the marquee duplicate)
- [ ] No dependency required for the vanilla port; React 18+ for `NeubrutalismUI.tsx`

## Outputs

| Output | Format | Location |
|---|---|---|
| Token + component stylesheet | CSS | `examples/neubrutalism.css` |
| React components | TSX | `examples/NeubrutalismUI.tsx` |
| Universal JS port (marquee engine) | JS (vanilla + Web Components) | `examples/neubrutalism.js` |
| Master visual demo | HTML (self-contained) | `examples/index.html` |
| Corpus research copies | TSX | `research/marquee.tsx`, `research/animated-badge.tsx` |
| Skill document | Markdown | `SKILL.md` |

## Execution Protocol

1. **Step 1 — Measure the palette before styling:** run every fill against ink AND white. This skill's lab: ink `#0c0c0c` on yellow 15.33, teal 10.33, lilac 9.23, red 5.92 (all pass); white on every acid fill 1.28–3.31 (all fail); white on ink 17.32 (white's only ground); accent-as-text on paper fails (yellow 1.13, red 2.93) → links/kickers use the dark accent `#1f3bd8` (6.95:1). If a proposed fill puts ink below 4.5:1, replace the fill, not the text color.
2. **Step 2 — Build the one primitive:** `.nb-box` = 3px solid ink border + `var(--nb-off) var(--nb-off) 0 0 var(--nb-ink)`. Every component (button, card, badge, panel, ticker) is this primitive with a fill or a state. Blur and spread stay 0 forever.
3. **Step 3 — Wire the press and the focus:** hover translates half the offset (shadow halves), active translates the FULL offset (shadow zero — footprint unchanged); focus-visible = 3px ink outline, offset 3px. Transition 80ms linear. Disabled = dashed border + no shadow (state survives without color).
4. **Step 4 — Verify:** run the Verification checklist (syntax, per-fill re-measure, forced-colors pass, refs).

## Architecture / Design Principles

### 1. The per-fill law (measured, then applied as tokens)

One text color across the whole system — ink `#0c0c0c` — passes on every ground in the palette; white is reserved for the ink ground. Text never sits on a fill that drops its pair below 4.5:1, and no fill re-colors its text:

```css
.nb-box--yellow { background: var(--nb-yellow); }   /* ink 15.33:1 */
.nb-box--red    { background: var(--nb-red); }      /* ink 5.92:1 — tightest pass */
/* white on any acid fill: 1.28–3.31:1 — never ships */
```

Avoid white-on-acid and dark fills under black text (the generator canon: dark navy / deep red fills make ink text unreadable).

### 2. The focus law (ink ring, offset, everywhere)

The canon's accent-colored focus ring fails non-text contrast on fills — measured blue-on-red 2.37:1. Ink passes on every ground (5.92–17.32:1), so the ring is ink on light ground and paper on the dark ground:

```css
.nb :is(a, button, input, [tabindex]):focus-visible {
  outline: 3px solid var(--nb-ink);   /* ≥ 5.92:1 on EVERY fill */
  outline-offset: 3px;                /* thick borders never swallow it (2.4.7) */
}
```

### 3. The press law (physical, footprint-stable)

Hover moves the control halfway into its shadow; active moves it the FULL offset while the shadow drops to zero. The element's footprint is identical in all three states — the shadow absorbs the displacement, so nothing reflows. Motion is `80ms linear` (snap, never ease — "hovers snap rather than ease, shadows jump"):

```css
.nb-btn:hover  { transform: translate(3px, 3px); box-shadow: 3px 3px 0 0 var(--nb-ink); }
.nb-btn:active { transform: translate(6px, 6px); box-shadow: 0 0 0 0 var(--nb-ink); }
```

Avoid shadow-only state changes: the transform IS the state; the shadow just follows it.

### 4. The shadow-carries-no-state law (forced colors survive)

Forced-colors mode deletes every `box-shadow` — the whole depth language vanishes. Structure therefore lives in the border, state in the transform + dashed disabled border, and links are underlined BY DEFAULT (never color-only):

```css
@media (forced-colors: active) {
  .nb-box, .nb-btn, .nb-badge, .nb-field input { box-shadow: none; border-color: CanvasText; }
  .nb-btn:active { transform: translate(var(--nb-off), var(--nb-off)); } /* press survives */
}
```

### 5. Marquee: the duplicate track is aria-hidden AND inert

The seamless loop is two identical tracks; the clone is decoration and must be unreachable to screen readers AND pointer events (`aria-hidden="true"` + `inert`), with the wrapper carrying the item gap so the seam is invisible (corpus Marquee pattern).

### 6. Restraint is still the hard part

Two or three fills plus black and white; one display voice (grotesk/system sans) and one mono for labels; borders shrink on phones (3px→2px, offset 6px→3px). The recipe is ten lines of CSS — the discipline is what ships.

## State Management / Data Handling

```tsx
// State lives in attributes and borders, not in shadow/color flips.
export function NBButton({ variant = 'primary', disabled, children, ...rest }: NBButtonProps) {
  return (
    <button
      type="button"
      className={`nb-btn ${variant === 'primary' ? '' : `nb-btn--${variant}`}`}
      aria-disabled={disabled || undefined}   /* dashed border mirrors it (1.4.1-safe) */
      disabled={disabled}
      {...rest}
    >
      {children}
    </button>
  );
}
```

**Rules:**

- Disabled = dashed border + no shadow + `aria-disabled`/`disabled` — three redundant channels, zero color-only signaling
- Form errors are red chips WITH words (`aria-describedby` + `aria-invalid`), and the input border goes dashed — glyph+word discipline, inherited from the flat-design skill
- The marquee keeps a `pause()/play()` handle (`is-paused` class) — the 2.3.3 pause discipline applies to any moving band
- No per-frame state anywhere: press states are pure CSS transforms; JS only builds the marquee tracks once

## Quality Standards

### Measured contrast (ground `#f4f1e8`, ink `#0c0c0c`)

| Token | Value | Pair | Ratio |
|---|---|---|---|
| Ink on paper | `#0c0c0c` / `#f4f1e8` | body text | 17.32:1 |
| Muted on paper | `#43413a` | meta | 9.04:1 |
| Accent ink on paper | `#1f3bd8` | links, kickers | 6.95:1 |
| Ink on yellow | `#ffe500` | fills | 15.33:1 |
| Ink on teal | `#00d3c1` | fills | 10.33:1 |
| Ink on lilac | `#b7a6ff` | fills | 9.23:1 |
| Ink on red | `#ff4d2d` | fills | 5.92:1 (tightest pass) |
| White on ink | `#ffffff` / `#0c0c0c` | dark ground | 17.32:1 |
| Focus ring (ink) | vs every ground | non-text | ≥ 5.92:1 |

### Target size and honest hit areas

Thick borders VISUALLY imply bigger targets than the code provides — the canon's "fake hit areas" failure. Padding + borders must reach ≥ 24×24px (WCAG 2.5.8), ideally 44px; the demo's buttons run 13px vertical padding + 3px borders + 1rem text. Verification method: measure the computed box of every control, not its shadow.

## Responsive / Compatibility / Portability

- Test at: 320px, 768px, 1024px, 1440px; light ground AND the `.nb--dark` ink ground; Chrome/Firefox/Safari + Windows High Contrast (forced-colors)
- ≤ 480px: border 3px→2px, offset 6px→3px (the recipe canon) — shadows stay hard, just smaller
- Cards stack single-column ≤ 760px; the ticker keeps its full-bleed band
- `inert` on the marquee clone: supported in all modern engines; without it the duplicate is still `aria-hidden` (reader-safe) but remains clickable — gate on support if clicks matter
- Portability: light-DOM Web Components (`<nb-marquee>`), page stylesheet styles them; `window.Neubrutalism` exposes the same API the framework port uses

## Loading, Errors & Edge Cases

```js
// No JS: buttons, cards, and press physics are pure CSS. Only the ticker needs JS.
var m = window.Neubrutalism.createNBMarquee(el, { speed: 22 });
m.pause(); m.play();
```

- No JS: the ticker stays a static band (its items are plain markup); nothing else degrades
- `forced-colors: active`: shadows vanish — borders (CanvasText) carry all structure; the press transform still runs; links stay underlined
- `prefers-reduced-motion`: transitions and hover transforms are removed but the SHADOW STAYS (the resting look is intact — the lobehub canon keeps the shadow and skips the shove); the ticker stops
- Very long ticker content: duration scales with content (`speed` = seconds per loop), so wider tracks move proportionally faster per pixel — pick 20–30s for readable bands
- Text-spacing overrides (1.4.12): paddings are generous and nothing depends on fixed heights

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Neubrutalism (Aesthetics Wiki) | https://aesthetics.fandom.com/wiki/Neubrutalism | History canon: namesake (Brutalism), alt name Neo Memphis, coined by Lin Duncan, late-2010s origin, 2022–23 mainstream | 2026-12-01 | Community |
| 2 | Brutalism (Web) lexicon (FreeDesignMD) | https://freedesignmd.com/lexicon/brutalism | béton brut → web; 2014–16 movement; the two-camp split (pure brutalism vs neo); Gumroad 2021 popularization | 2026-12-01 | Community |
| 3 | Brutalist Web Design 2026 (Digital Heroes) | https://digitalheroesco.com/styles/brutalist-web/ | brutalistwebsites.com 2014 (Pascal Deville) origin; "most commercial work shipped under the brutalist label since 2021 is actually neo" | 2026-12-01 | Community |
| 4 | Brutalist Web Design: Bold, Raw & Neobrutalism (Vikilinks) | https://vikilinks.com.au/brutalist-web-design | The distinction essay: "punk record vs polished single"; characteristics; brand fit and risk lists | 2026-12-01 | Community |
| 5 | 22 CSS Brutalism (CodeFronts) | https://codefronts.com/design-styles/css-brutalist/ | Collection canon: Gumroad 2022 redesign as THE reference; neubrutalism.dev / Bear Blog / Poolside FM family; brutalism suits uncompromising work | 2026-12-01 | Community |
| 6 | Neo Brutalism: CSS Recipe + 2026 Verdict (Gleam Studio) | https://www.gleamstudio.design/blog-post/neo-brutalism | THE recipe: traits table, 10-line token recipe, hover/active states, "any blur breaks the style", borders shrink on phones, focus-visible accent ring | 2026-12-01 | Reputable |
| 7 | Neubrutalism — Definitive Guide | https://neubrutalism.com/ | A11y canon: strengths vs failure modes; WCAG table (1.4.3/1.4.11/2.4.7/2.5.8/1.4.1); "Figma effect" system-friendly history; Space Mono; border/shadow cheat sheet | 2026-12-01 | Reputable |
| 8 | Neo Brutalist Component Board (CodeFronts) | https://codefronts.com/design-styles/css-retro-designs/neo-brutalist-ui-components-examples/ | "Every fill carries its own verified text colour. A single ink across five grounds does not pass"; press footprint unchanged; shadows as ink misregistration | 2026-12-01 | Community |
| 9 | Brutalist UI Components (Superdesign.dev) | https://superdesign.dev/styles/brutalism/components | Black ON acid, never white-on-acid; focus = bold 3px offset outline NOT a soft ring; press physics; acid-yellow single-accent system | 2026-12-01 | Community |
| 10 | Neobrutalism CSS Generator (ToolsHref) | https://toolshref.com/neobrutalism-css-generator/ | The hard shadow formula `[X] [Y] 0px 0px [color]`; push-down mechanics; dark-navy/deep-red fill warning | 2026-12-01 | Community |
| 11 | Neubrutalism design system skill (LobeHub telagod) | https://lobehub.com/skills/telagod-oh-pi-neubrutalism | Token-system canon: 3–5px borders, 0–8px radius, hover grow / active drop variants, input focus shadow, badge anatomy | 2026-12-01 | Community |
| 12 | Neobrutalist web designer skill (LobeHub erichowens) | https://lobehub.com/skills/erichowens-some_claude_skills-neobrutalist-web-designer | Decision tree (container/interactive/typography/status); reduced-motion keeps shadow skips transform; focus outline code | 2026-12-01 | Community |
| 13 | Retro, brutalist and Y2K UI in 2026 (SetProduct) | https://www.setproduct.com/blog/retro-brutalist-ui-design-2026 | Anti-pattern "low contrast text dressed as raw"; pixel fonts <16px wreck readability; brutalist brand-fit table | 2026-12-01 | Reputable |
| 14 | Brutalist theme & tokens (PromptsRush) | https://promptsrush.com/marketplace/designs/brutalist | Motion canon: 80ms base, linear, "snap, don't ease"; yellow primary keeps dark text; 44×44 targets | 2026-12-01 | Community |
| 15 | Marquee (starc007/ui-components, raw) | https://raw.githubusercontent.com/starc007/ui-components/main/components/motion/marquee.tsx | Corpus two-track pattern: duplicate aria-hidden + inert, gap on the wrapper for an even seam, speed in seconds, pause-on-hover | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/neubrutalism.css` | `L24–L42` | `:root` tokens | Measured palette + border/offset/snap tokens — **Adapt** |
| 2 | `examples/neubrutalism.css` | `L45–L57` | `.nb` ground | Ground + underlined links (6.95:1 accent ink) — **Reuse as-is** |
| 3 | `examples/neubrutalism.css` | `L60–L68` | `.nb--dark` | Dark ground: paper shadows, yellow links, paper focus ring — **Reuse as-is** |
| 4 | `examples/neubrutalism.css` | `L73–L79` | `.nb-box` | THE primitive: 3px border + hard offset shadow + fills — **Reuse as-is** |
| 5 | `examples/neubrutalism.css` | `L80–L113` | `.nb-btn` press system | Hover half-in, active flush, dashed disabled — **Reuse as-is** |
| 6 | `examples/neubrutalism.css` | `L119–L122` | focus law | Ink ring 3px offset 3px — the ring that fails nowhere — **Reuse as-is** |
| 7 | `examples/neubrutalism.css` | `L125–L137` | cards + bars | Card anatomy with mono bar strip — **Adapt** |
| 8 | `examples/neubrutalism.css` | `L139–L148` | `.nb-badge` | Chip with ink text on lilac/red — **Adapt** |
| 9 | `examples/neubrutalism.css` | `L151–L166` | fields + error | Flush inputs, dashed invalid, red chip with a word — **Reuse as-is** |
| 10 | `examples/neubrutalism.css` | `L172–L201` | marquee | Two tracks, wrapper gap, pause states, opt-out — **Reuse as-is** |
| 11 | `examples/neubrutalism.css` | `L204–L210` | `.nb-sticker` | Rotated decorative chip — **Adapt** |
| 12 | `examples/neubrutalism.css` | `L213–L231` | escapes | Reduced-motion (shadow stays), forced-colors (border carries), ≤480px shrink — **Reuse as-is** |
| 13 | `examples/NeubrutalismUI.tsx` | `L1–L20` | `NBFill` + `NBBox` | The one primitive as a component — **Adapt** |
| 14 | `examples/NeubrutalismUI.tsx` | `L22–L45` | `NBButton` | Press law + disabled via aria-disabled — **Reuse as-is** |
| 15 | `examples/NeubrutalismUI.tsx` | `L47–L60` | `NBCard` | Bar-strip card, fill carries ink text — **Reuse as-is** |
| 16 | `examples/NeubrutalismUI.tsx` | `L63–L71` | `NBBadge` | Chip component — **Adapt** |
| 17 | `examples/NeubrutalismUI.tsx` | `L73–L99` | `NBField` | Label + aria-invalid + aria-describedby error chip — **Reuse as-is** |
| 18 | `examples/NeubrutalismUI.tsx` | `L101–L137` | `NBMarquee` | Two-track loop, dup aria-hidden + inert — **Reuse as-is** |
| 19 | `examples/NeubrutalismUI.tsx` | `L139–L147` | usage doc | Composition example — **Reference** |
| 20 | `examples/neubrutalism.js` | `L1–L10` | header | API surface + content/decoration contract — **Reference** |
| 21 | `examples/neubrutalism.js` | `L12–L56` | `createNBMarquee` | The engine: re-home originals, build inert dup, duration, pause/play/destroy — **Reuse as-is** |
| 22 | `examples/neubrutalism.js` | `L58–L66` | `initNeubrutalism` | `[data-nb-marquee]` auto-init with dataset options — **Reuse as-is** |
| 23 | `examples/neubrutalism.js` | `L68–L82` | WC + exports | `<nb-marquee>` + `window.Neubrutalism` — **Reuse as-is** |
| 24 | `examples/index.html` | `L7–L115` | inline stylesheet | Condensed full system, self-contained — **Reference** |
| 25 | `examples/index.html` | `L117–L169` | header + hero + cards + ticker markup | Press physics in markup, per-fill law demonstrated — **Reference** |
| 26 | `examples/index.html` | `L172–L277` | form + dark ground + table + driver | Error chip demo, dark-ground section, measured-fills table, inline engine — **Reference** |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The pattern to reuse as-is (`examples/neubrutalism.css` L98–L113, compressed):

```css
.nb-btn:hover {
  transform: translate(var(--nb-off-half), var(--nb-off-half));
  box-shadow: var(--nb-off-half) var(--nb-off-half) 0 0 var(--nb-ink);
}
.nb-btn:active {
  transform: translate(var(--nb-off), var(--nb-off));
  box-shadow: 0 0 0 0 var(--nb-ink);   /* pressed flush — footprint unchanged */
}
.nb-btn[aria-disabled="true"], .nb-btn:disabled {
  border-style: dashed;                 /* state survives without color alone */
  box-shadow: none;
  cursor: not-allowed;
  transform: none;
}
```

Corpus sources on disk (`research/`): `marquee.tsx` (73L — **Adapt**: two tracks, `aria-hidden` + `inert` on the duplicate, wrapper gap = item gap, `animationDuration: speed s`, `pauseOnHover` group pattern), `animated-badge.tsx` (236L — fetched companion; entrance-animation badge, not reused here).

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `bash` | Execute | Fetch corpus research via raw.githubusercontent.com; run contrast lab (python3); `node --check` syntax gates |
| `web_search` / `fetch_page` | Network | Verify recipe/history/a11y canon before canonizing |
| `write_file` / `edit_file` | Workspace write | Write `examples/` + `SKILL.md` inside the skill directory only |
| `present_file` | UI | Open the finished SKILL.md for the user |

**Never:** modify files outside the skill's own directory; install toolchains to verify (use `node --check` and balance checks that are already available); fetch a URL you are not prepared to cite.

## Guardrails & Constraints

- Blur and spread are ALWAYS 0 in shadows — `[X] [Y] 0 0 [ink]`; any blur breaks the style
- Text on acid fills is ink, never white (measured 1.28–3.31:1 for white); text on paper that is accent-colored uses the dark accent `#1f3bd8`, never the acid fill color
- Focus ring is ink (light ground) / paper (dark ground), 3px with offset 3px — never an accent-colored ring
- Press states translate the element; the shadow follows — state never lives in the shadow alone (forced colors delete it)
- Links are underlined by default; disabled controls are dashed + `aria-disabled`; errors are chips with words + `aria-describedby`
- Targets ≥ 24×24px real pixels (borders and shadows don't count)
- Reduced motion removes the shove, keeps the shadow; the ticker stops and keeps a pause toggle

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "A soft blur looks more polished" | Blur is the one thing that breaks the style — the hard rectangle IS the signature; polish lives in the spacing and the press physics |
| "White text pops more on the red button" | Measured 3.31:1 — fails AA for body; ink on red is 5.92:1 and is the whole point of the per-fill law |
| "The yellow headline on the white card reads as bold" | Yellow as TEXT on paper is 1.13:1 — invisible; accent-colored text must use the dark accent ink (6.95:1) |
| "The accent focus ring ties the palette together" | Measured blue-on-red 2.37:1 — fails non-text contrast on fills; ink is the ring that passes on every ground |
| "The shadow can signal hover/active by growing" | Forced-colors deletes shadows entirely — the transform carries the state; the shadow only follows it |
| "Raw = skip the a11y pass" | The canon's anti-pattern is literally 'low contrast text dressed as raw' — neubrutalism's high contrast is an asset only if measured |

## Red Flags

Stop and reconsider if you see:

- Any non-zero blur or spread in a box-shadow, or a gradient anywhere
- White text on an acid fill, or acid-colored text on the paper ground
- A focus style shorter than 3px, without offset, or colored like a fill
- Clickable-looking stamps whose real hit area is smaller than 24×24px
- A marquee whose duplicate track is not both `aria-hidden` and `inert`
- The style applied to a trust surface (banking/health/legal) without a conversion conversation first

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] `node --check` passes on the JS module and on the demo's extracted inline driver
- [ ] Brace/paren balance verified on all four example files
- [ ] Per-fill re-measured after any palette edit: ink ≥ 4.5:1 on every fill; accent-as-text ≥ 4.5:1 on paper; focus ring ≥ 3:1 on every ground
- [ ] Press footprint audit: element bounding box identical at rest, hover, and active
- [ ] Forced-colors pass: with shadows deleted, structure still readable (borders), state still visible (dashed/transform/underline)
- [ ] Reduced-motion pass: hover transform off, resting shadow intact, ticker stopped
- [ ] Reference check: every URL verified, every code ref exists at the stated lines
- [ ] Could not run: a live forced-colors session (screenshot via real user agent) — the shadow-deletion behavior is spec/canon-sourced, not screenshot-verified here

## See Also

- `skeuomorphism` — the other "real press" school: physical states on textured chrome; shares the pressed-state doctrine
- `maximalism-ui` — the loud sibling: more color, more motion, same 2.3.3 pause discipline
- `flat-design` — the anti-gradient kin with the measured-palette and glyph+word alert canon
- `bento-grid` — when the layout needs cards without the swagger: same borders-as-structure instinct, quiet execution
