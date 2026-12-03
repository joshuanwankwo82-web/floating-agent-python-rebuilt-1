---
name: soft-realism-ui
description: Build 3D soft-realism (visionOS "physicality") interfaces — soft matte materials under one shared key light, volumetric gradients, squish presses, and a CSS-only material orb, in CSS + React TSX + vanilla JS + Web Component with a self-contained master demo. Use when [the user asks for soft realism, physicality UI, soft 3D, squishy/clay-soft buttons, plush UI, visionOS-style physical UI, a soft animated orb, or matte 3D materials without WebGL]. Triggers on: "soft realism", "physicality", "soft 3D UI", "squishy button", "soft orb", "visionOS style", "plush UI", "matte 3D". Do not use for [glass/translucent UI (liquid-glass or glassmorphism), extruded gray-on-gray neumorphism, hard-edge retro 3D or neubrutalism].
license: MIT
compatibility: Any modern browser (CSS custom properties, color-mix, aspect-ratio, @media ESC/motion/forced-colors). React 18+ for the TSX port; none for the vanilla JS port.
metadata:
  version: "1.0.0"
  author: "Arena Agent — measured UI trend series"
  tags: [soft-realism, physicality, 3d, materials, squish, visionos, css, react, web-components, accessibility]
  updated: "2026-12-01"
---

# 3D Soft Realism UI

## Overview

Soft realism gives UI elements the behavior of real soft materials — clay, rubber, porcelain — sitting in a shared physical space under ONE key light. It is the design school Apple calls *physicality* (visionOS, WWDC25): elements "have dimension, respond dynamically to light, and cast shadows" and "behave like things we know from the real world" — without lacquer textures or WebGL. This skill ships a measured system: a light-sourced room, a three-token material recipe (base/light-stop/dark-stop) with six pigments, a 4-layer shadow stack, a squish press law, a CSS-only material orb ported from a WebGL shader canon, and the accessibility layer that keeps it from repeating neumorphism's WCAG failure. Success: every text/background pair ≥ 4.5:1 (measured on the gradient's dark stop), presses visibly squash toward the surface, the whole scene reads as lit from one direction, and the demo runs offline with zero dependencies.

## When to Use

Use this skill when:

- "Make my dashboard feel like soft clay / plush / visionOS physicality" — any soft-3D material request.
- "Build a voice/recording orb that breathes and squashes with activity" — the CSS orb tier.
- "Buttons that feel like real physical buttons but keep it accessible" — squish law + hybrid law.
- "Soft 3D but no WebGL / no Three.js / no textures" — the CSS-only constraint is the point.

Do NOT use this skill when:

- The user wants translucent glass (use `liquid-glass-skill` or `glassmorphism-skill` — soft realism is matte, not translucent).
- The user wants extruded monochrome softness on a single gray base (use `neumorphism-skill`; soft realism uses pigmented materials with real contrast).
- The user wants hard edges, chunky borders, or retro printed 3D (use `neubrutalism-skill` or `retro-futurism-skill`).
- The interface is dense data-entry tooling where materiality would fight legibility — apply the hybrid law (§ Law 5) and keep materials to hero controls only.

## Verify With What the Project Has

- [ ] Read the project's existing tokens: a soft-realism layer should adopt the project's radii/spacing scale and only add its own pigment tokens (`--*-base/-hi/-lo`) rather than hard-coded hexes everywhere.
- [ ] Check for an existing dark-mode mechanism (class or `prefers-color-scheme`); the dark room + dark material set must plug into it, not duplicate it.
- [ ] Check whether React, vanilla, or Web Components fit the codebase — all three ports here expose the same semantics (switch role, aria-disabled, custom-property activity) so you can port behavior, not just CSS.
- [ ] If a canvas/WebGL orb already exists, keep it (this skill's CSS orb is the no-WebGL fallback tier, matching the corpus's own styled-error fallback pattern).
- [ ] Reuse existing focus-visible utilities if present; the measured focus colors here are per-room (light `#1f5f56`, dark `#58b8a5`).

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Trend intent | Yes | natural language | "soft clay 3D UI, accessible" |
| Pigment choice | No | one of 6 names or custom 3-token set | `sage`, or `{base, hi, lo}` |
| Room mode | No | `light` (default) / `dark` / auto | auto via `prefers-color-scheme` |
| Orb activity source | No | number 0–1 (mic level, progress) | `orb.setActivity(level)` |
| Framework target | No | react / vanilla / web-component / all | "vanilla + WC" |

**Prerequisites:**

- [ ] Node ≥ 18 for the audit commands (`node --check`); none of the code needs a build step.
- [ ] No dependencies, fonts, or network assets — the master demo is fully self-contained.
- [ ] Browser targets: anything current (Chrome/Edge/Firefox/Safari 16.4+ for `color-mix`); `@supports (color: color-mix(in srgb, red, blue))` guard is in the CSS if older Safari matters.

## Outputs

| Output | Format | Location |
|---|---|---|
| Material stylesheet (tokens, room, materials, controls, orb, escapes) | CSS | `examples/soft-realism.css` |
| React port (components owning semantics + light model) | TSX | `examples/SoftRealism.tsx` |
| Universal JS port (orb engine, toggle factory, auto-init, Web Components) | JS (ESM) | `examples/soft-realism.js` |
| Master visual demo (self-contained, incl. condensed CSS + inline driver) | HTML | `examples/index.html` |
| Corpus research (WebGL soft-realism orb: component + shader renderer) | TSX/TS | `research/voice-orb.tsx`, `research/voice-orb-renderer.ts` |

## Execution Protocol

1. **Step 1 — Build the room:** one scene root (`.sr`) paints the shared environment: a radial gradient keyed to the top-left (light room `#f5f3ef → #edeae5 → #e2ded6`), which is also the darkest-surface backdrop every material is measured against. Set ink/muted/action/focus tokens per room; dark rooms swap in the dark material set.
2. **Step 2 — Mix the materials:** every soft surface is ONE gradient (135°, light stop → base → dark stop) + ONE 4-layer shadow stack (specular inset top, ambient-occlusion inset bottom, contact shadow below-center, far bloom). Pigments are three custom properties (`--m-base/--m-hi/--m-lo`) so pigment classes are one-liners.
3. **Step 3 — Enforce the five laws** (see Architecture): worst-spot-on-gradient ink text, one light direction everywhere, squish presses, matte grain ≤ 5%, and the hybrid accessibility layer (measured contrast + focus ring + non-color state on every interactive element).
4. **Step 4 — Wire the orb:** activity is a custom property (`--sr-activity`), written by one function call — never a per-frame rAF re-render. Reduced motion pins it to 0 and stops the idle breathe.
5. **Step 5 — Verify:** run the Verification checklist; every measured number below came from WCAG-relative-luminance computation — recompute, don't eyeball, whenever you change a pigment.

## Architecture / Design Principles

### Law 1 — Worst-spot-on-gradient

Text sits on a gradient, so average contrast is a lie. Measure against the **dark stop** (the 135° end); that is the worst case. Ink (near-black) passes on every light material; **white never ships on light materials** (white on every dark stop ≤ 3.54:1 — a hard fail, permanently measured out).

| Light material | base → dark stop | ink on dark stop |
|---|---|---|
| Clay | `#d98a72 → #bb7762` | 4.74:1 |
| Sage | `#9db48c → #879b78` | 5.59:1 |
| Butter | `#e8c46a → #c8a95b` | 7.42:1 |
| Periwinkle | `#9aa7e8 → #8490c8` | 5.44:1 |
| Porcelain | `#f4f2ee → #d2d0cd` | 10.90:1 |
| Teal | `#6fae9f → #5f9689` | 4.96:1 |

Dark room (`#17161a`, ink `#f2efe9` 15.69:1) ships its own set — ink-on-dark-stop: clay 6.45, sage 5.26, porcelain 13.03, teal 5.47, butter 4.73 (butter's first candidate `#a68a3e` measured 3.77 and was patched to `#94782c → #7f6726`). Muted text `#6b675f` = 4.69:1 on the room; captions `#7a766d` = 3.77:1 (large text only).

### Law 2 — Light-source

ONE key light, top-left, shared by everything: the room gradient brightens toward 18% 8%; material gradients run 135° (light TL → dark BR); specular insets sit at the top edge; core shadows at the bottom edge; contact shadows fall below-center. The corpus shader canonizes the direction — key light `normalize(vec3(-0.4, 0.65, 1.0))`, diffuse `0.64 + 0.46·d` — and the CSS ports the same geometry. Two light sources (or a bottom highlight) instantly read as fake.

### Law 3 — Squish

Pressing compresses the object toward the surface; it does not slide it.

```css
.sr-btn:active {
  transform: translateY(3px) scale(1, 0.96); /* toward the surface, footprint stable */
  box-shadow:
    inset 0 1px 0 var(--sr-spec),              /* specular survives */
    inset 0 6px 14px rgba(0,0,0,0.18),         /* inset deepens — the surface caves */
    0 4px 10px -6px rgba(60,50,40,0.55),       /* contact tightens + darkens */
    0 10px 20px -16px var(--sr-sh-ambient);    /* bloom shrinks */
}
```

150ms ease (snappy, per the corpus `0.15s` press canon). Disabled elements flatten (`saturate(0.35) contrast(0.92)`) instead of hue-shifting, and never squish. Because `forced-colors` deletes shadows, the press also flips the inset and the disabled state is carried by `aria-disabled` — the physics is never the only signal.

### Law 4 — Material

A material is **three tokens** (base, light stop, dark stop) + **one grain veil** ≤ 5% (`feTurbulence` tile at `mix-blend-mode: overlay`, stationary). Matte, not lacquer: no wood, leather, or photo textures; no WebGL required. Highlights are broad and soft (radial), speculars are thin (1px inset lines) — the corpus shader's `specular exp(...)² + gleam pow24` collapses into one `::after` gleam on the DOM tier.

### Law 5 — Hybrid

Soft realism is a **texture, not a layout strategy** ("treat neumorphism as a texture, not a layout strategy" — fitways; StyleKit's Soft-UI audit grades the un-hybridized style **D, 3.59:1 average**). Materials decorate; interactive elements carry real, measured channels:

- Real fill contrast for text (Law 1 tables) — never white-on-pastel.
- `:focus-visible` ring in measured focus colors (light `#1f5f56` 6.19:1, dark `#58b8a5` 7.56:1).
- State in three redundant places: `aria-checked` / `aria-disabled`, a fill change (track `--sr-action`), and the physics (knob slide, squish).
- Shadows are decoration: contact shadows measure 1.48–2.06:1 against the room — they must never be the only state cue; `prefers-contrast: more` flattens materials to fills + hairline borders and `forced-colors` strips shadows entirely.

## State Management / Data Handling

```tsx
// Activity is a custom property, not React state per frame — one style write
// per change, and CSS does the squish (scale via calc). Reduced motion pins 0.
<div
  role={label ? "img" : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : true}
  className="sr-orb sr--clay"
  style={{ "--sr-activity": reduced ? 0 : clamped } as React.CSSProperties}
/>
```

**Rules:**

- Orb activity: clamp to 0–1, write `--sr-activity`, done. The corpus (WebGL) drives ripple amplitude per frame via `requestDraw` scheduling; the DOM tier needs no rAF at all.
- Reduced motion is live state: subscribe to the media query (`usePrefersReducedMotion`) so a mid-session OS change freezes the orb — mirroring the corpus's `useReducedMotion` → `smooth.jump(0)`.
- Toggle state lives in `aria-checked` on a `role="switch"` (WCAG APG); CSS keys visuals off the attribute (`[aria-checked="true"]`), never off JS classes.
- Idle breathe is a scene flag (`.sr.is-idle .sr-orb`), not a per-orb state — the room says whether things breathe.

## Quality Standards

### Measured contrast (recompute on any pigment change)

[Rule: WCAG relative luminance against the material's dark stop and the room extremes; verified this session.] Light room extremes `#f5f3ef` 15.14 / `#e2ded6` 12.51 — ink never drops below 12.5 on bare room. Dark action `#2b7a6e` (white-on 5.11, boundary 3.53), light action `#1f5f56` (white-on 7.42). Verification: recompute luminance in any language; ship only pairs ≥ 4.5 (≥ 3.0 for ≥ 24px/19px-bold).

### One-light audit

[Rule: for every raised surface, confirm highlight TL + shadow BR + contact below-center; for every recessed surface, invert.] Verification: screenshot, desaturate — depth should still read; a surface lit from two directions fails. Grep check: every `box-shadow` offset-x must be ≥ 0 (never negative-left) in the raised layer.

### Semantics audit

[Rule: switch = `role="switch"` + `aria-checked`; disabled = `aria-disabled`; decorative orb = `aria-hidden`; meaningful orb = `role="img"` + `aria-label` (corpus pattern).] Verification: tab through the demo — every interactive element shows the focus ring and announces state; screen-reader pass with voiceover/nvda when available.

## Responsive / Compatibility / Portability

- Test at: 360px, 480px, 768px, 1024px, 1440px. At ≤ 480px: content padding tightens, buttons shrink to 12px/20px, orb 132px. Cards stack at ≤ 860px.
- `prefers-color-scheme: dark` swaps the whole token set (room + materials + shadows + specular) in one block — no JS.
- `prefers-reduced-motion: reduce`: breathe stops, transitions none, hover lift off.
- `prefers-contrast: more`: materials flatten to solid fills + 1px ink borders; grain removed; field gets inset ink ring.
- `forced-colors: active`: Canvas/CanvasText/Highlight; shadows and grain deleted; state still readable via fills + `aria-*` (this is why Law 3's press flips insets too).
- Portability: the CSS is framework-free; the TSX and JS ports render identical DOM class names, so any of the three can drive the same stylesheet.

## Loading, Errors & Edge Cases

```tsx
// Corpus fallback pattern: WebGL unavailable → styled static card, same role/label.
// DOM tier never needs it, but keep the discipline: the orb must never render
// as an invisible or unlabeled box.
if (!orbSupported) return <div role="img" aria-label="Voice level" className="sr-orb sr--clay" />;
```

- No-JS: the static page still reads (materials are pure CSS); toggles need JS — leave native checkboxes in if that matters.
- `color-mix` missing (Safari < 16.4): recessed track/field gradients degrade to the base room color — acceptable, but wrap new pigment math in `@supports` and keep measured pairs intact.
- Mic/audio activity: clamp before setting (`Math.max(0, Math.min(1, level))`) — a NaN or negative must not produce `scale(calc(1 + NaN))`.
- Many orbs: each is one element + one custom property; no shared animation loop to leak.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Physicality: the new age of UI | https://www.lux.camera/physicality-the-new-age-of-ui/ | THE canon: Alan Dye's visionOS physicality quote; new skeuomorphism = real materials not lacquer; "Shaded Age" history iPhoneOS 1–6 | 2026-12-01 | Reputable |
| 2 | Tangible interfaces: why UI design is entering a new era | https://medium.com/design-bootcamp/tangible-interfaces-why-ui-design-is-entering-a-new-era-9d828d57d6b7 | WWDC25: physicality extends across iPhone/iPad/Mac/Watch; explicit accessibility-risk warning (contrast/clarity vs materiality) | 2026-12-01 | Community |
| 3 | Claymorphism — Aesthetics Wiki | https://aesthetics.fandom.com/wiki/Claymorphism | Trend history: coined by Michał Malewicz 2021; inflated geometry; discrete surfaces FLOAT (vs neumorphism extrusion) | 2026-12-01 | Community |
| 4 | What is Claymorphism? | https://www.empire-ui.com/blog/what-is-claymorphism | Multi-layer shadow system: "inset highlights are the detail most designers forget" — white inset top + darker inset bottom + colored drop shadow; fit contexts | 2026-12-01 | Reputable |
| 5 | What is Neumorphism? | https://www.empire-ui.com/blog/what-is-neumorphism | Dual offset shadows; WCAG critique (3:1 non-text often fails); hybrid fix = decorative shadows + real fills + focus-visible | 2026-12-01 | Reputable |
| 6 | StyleKit Soft-UI audit | https://stylekit.top/en/styles/soft-ui | THE failure audit: grade D, avg ratio 3.59:1, score 29/100 — motivation for Law 5 | 2026-12-01 | Community |
| 7 | The New Realistic: a Deep Dive Into Neumorphism | https://www.fitways.net/the-new-realistic-a-deep-dive-into-neumorphism-soft-ui/ | "Treat neumorphism as a texture, not a layout strategy"; mushy-blob hierarchy failure; dual-light-source math | 2026-12-01 | Community |
| 8 | 10+ CSS 3D Buttons | https://freefrontend.com/css-3d-buttons/ | Inset box-shadow stacks (rim highlights + ambient occlusion); hover shadow collapse; press retraction patterns | 2026-12-01 | Community |
| 9 | 10 Modern CSS Buttons (2026) | https://superfiles.in/10-modern-css-buttons-2026.php | "Clean Tactile" recipe: layered inset+outward shadows = depth + pressed state | 2026-12-01 | Community |
| 10 | Creating a 3D Button with Realistic Press Effect | https://designyff.com/codes/3d-button/ | Press math: translateY(var(--button-height)) + shadow collapse + 0.15s snappy transition | 2026-12-01 | Community |
| 11 | CSS Box Shadow Examples | https://freefrontend.com/css-box-shadow-examples/ | Shadow-stack gallery; contact vs bloom layering vocabulary | 2026-12-01 | Community |
| 12 | Modern CSS Upgrades To Improve Accessibility | https://moderncss.dev/modern-css-upgrades-to-improve-accessibility/ | :focus-visible progressive-enhancement pattern (keep :focus rule for unsupported browsers) | 2026-12-01 | Reputable |
| 13 | The Rise of Neumorphism in UI Design | https://www.creatvise.com/blogs/the-rise-of-neumorphism-in-ui-design-creating-soft-neumorphic-interfaces | Consistent-light-source principle stated as the core realism rule | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.
- The WebGL corpus orb was mined from GitHub via API tree search and is preserved locally at `research/voice-orb.tsx` + `research/voice-orb-renderer.ts` (see Code References) — cite the local files, not a reconstructed remote URL.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/soft-realism.css` | `L34–L85` | `:root` + dark override | Token system: room, ink, action, focus, 6 pigments × 3 stops, shadow colors, specular; dark swaps everything in one block |
| 2 | `examples/soft-realism.css` | `L86–L93` | `.sr` | The room: radial key-light gradient at 18% 8% — every measurement is against this |
| 3 | `examples/soft-realism.css` | `L100–L130` | `.sr-m` | The material recipe: 135° gradient + 4-layer shadow stack + grain veil + stacking context (Reuse as-is) |
| 4 | `examples/soft-realism.css` | `L136–L162` | `.sr-btn` | Squish law states: idle / hover lift / active squash / disabled flatten |
| 5 | `examples/soft-realism.css` | `L170–L209` | `.sr-toggle` | Recessed track (inverse light) + raised porcelain knob; visuals keyed off `[aria-checked]` |
| 6 | `examples/soft-realism.css` | `L212–L227` | `.sr-field` | Recessed well: north-wall inset shadow + south-wall catch highlight |
| 7 | `examples/soft-realism.css` | `L233–L266` | `.sr-orb` + `sr-breathe` | CSS counterpart of the shader orb: radial key light, dark core, `::after` gleam, `calc()` squish from `--sr-activity`, 6s idle breathe |
| 8 | `examples/soft-realism.css` | `L268–L302` | escapes | focus ring (L268), reduced-motion (L276), contrast-more flatten (L281), forced-colors (L291), 480px (L297) |
| 9 | `examples/SoftRealism.tsx` | `L14–L24` | `usePrefersReducedMotion()` | Live MQ subscription — mirrors corpus `useReducedMotion` freeze |
| 10 | `examples/SoftRealism.tsx` | `L34–L47` | `SoftButton` | Squish button carrying `aria-disabled` (Adapt) |
| 11 | `examples/SoftRealism.tsx` | `L82–L96` | `SoftToggle` | `role="switch"` + `aria-checked`; three redundant state channels |
| 12 | `examples/SoftRealism.tsx` | `L132–L156` | `SoftOrb` | Custom-property activity, `role="img"`+label vs `aria-hidden`, reduced-motion pin (Reuse as-is) |
| 13 | `examples/soft-realism.js` | `L18–L61` | `createSoftOrb()` | Vanilla engine: one `setProperty` per change, live reduced-motion check, `is-idle` scene flag |
| 14 | `examples/soft-realism.js` | `L63–L96` | `createSoftToggle()` | Factory: builds track/knob DOM, Space/Enter discipline, `change` event |
| 15 | `examples/soft-realism.js` | `L99–L130` | `initSoftRealism` + WC classes | `[data-sr-orb]`/`[data-sr-toggle]` auto-init + `<soft-orb>`/`<soft-toggle>` light-DOM elements |
| 16 | `examples/index.html` | `L163–L242` | demo sections | Controls cluster, orb panel, law cards, measured-laws table — the real visual practice |
| 17 | `examples/index.html` | `L245–L308` | inline driver | Hold-to-speak: pointer/keyboard press → `setActivity` interval; mirrors soft-realism.js factories |
| 18 | `research/voice-orb.tsx` | `L1–L204` | corpus orb | MotionValue activity → translate3d/scale spring; reduced-motion `jump(0)`; `role="img"`/`aria-hidden`; WebGL-unavailable fallback; renderer dispose |
| 19 | `research/voice-orb-renderer.ts` | `L1–L296` | corpus renderer | Shader canon: key light `vec3(-0.4,0.65,1.0)`, diffuse `0.64+0.46·d`, fbm pigment + fold shadow, specular+gleam, rim light, ±0.032 stationary grain, breath `sin(t·1.4)·0.008`, activity ripple, low-power context, `requestDraw` scheduling |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The one snippet every implementation needs — the material recipe (**Reuse as-is**):

```css
.sr-m {                          /* one gradient + one shadow stack */
  color: var(--sr-ink);
  border-radius: var(--sr-radius, 26px);
  background: linear-gradient(135deg, var(--m-hi) 0%, var(--m-base) 52%, var(--m-lo) 100%);
  box-shadow:
    inset 0 1px 0 var(--sr-spec),            /* key-light specular rim */
    inset 0 -8px 16px var(--sr-sh-ambient),  /* ambient occlusion, bottom */
    0 10px 22px -10px var(--sr-sh-contact),  /* contact shadow, below-center */
    0 28px 56px -28px var(--sr-sh-ambient);  /* far bloom */
}
.sr--clay { --m-base: var(--sr-clay); --m-hi: var(--sr-clay-hi); --m-lo: var(--sr-clay-lo); }
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `web_search` / `fetch_page` | Read-only | Trend canon + recipe research (sources in URL References) |
| `bash` (curl → api.github.com / raw.githubusercontent.com) | Network read | Mine corpus shader code; never write outside the skill directory |
| `bash` (node --check, python) | Execute | Syntax + balance audits; WCAG contrast computation |
| `write_file` / `edit_file` | Write | Create the skill's own files only |

**Never:** install packages or modify files outside `/home/user/soft-realism-skill/` without explicit user approval; never ship an unaudited pigment — recompute contrast first.

## Guardrails & Constraints

- **Ink, never white**, on light materials (white fails ≤ 3.54:1 on every dark stop — measured).
- Grain ≤ 5% opacity; no photo textures, no SVG filters on text, no WebGL in the DOM tier.
- One light direction for the entire scene; zero negative-left box-shadow offsets in raised layers.
- Squish keeps the footprint stable (`translateY + scaleY`, never `scale(0.9)` both axes) and never animates `width/height`.
- Every interactive element: measured text contrast + `:focus-visible` ring + state in `aria-*` and a non-shadow visual. Shadows (1.48–2.06:1) are never the only state cue.
- Reduced-motion kills the breathe and the squish transitions; forced-colors must still leave a readable UI.
- The demo must stay self-contained: no CDN links, no external fonts, no network calls.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "White text looks cleaner on the pastel clay" | Measured 3.54:1 max on dark stops — hard fail. Ink passes 4.74–10.90:1. Use ink. |
| "I'll measure contrast on the gradient's average color" | The text renders on pixels of the dark stop. Measure there (Law 1) or the worst spot fails. |
| "Just add a texture image for realism" | Textures are the old skeuomorphism. Soft realism = material behavior (gradient + shadow + grain ≤ 5%), not surface photos. |
| "Each card can have its own flattering light" | Two light sources read as fake instantly (Law 2). Port the corpus's single key-light geometry. |
| "The pressed shadow difference is obvious enough as feedback" | Contact shadows are 1.48–2.06:1 — decoration. State needs aria + fill + inset changes (Law 5). |
| "Neumorphism failed, so soft 3D is unusable" | StyleKit graded *un-hybridized* Soft UI a D. The hybrid law (real fills, focus, non-color state) passes AA — that is the whole point. |
| "Drive orb activity with state updates per frame" | One custom-property write per change; React re-renders per frame are the anti-pattern the corpus solves with MotionValues and the port solves with `setProperty`. |

## Red Flags

Stop and reconsider if you see:

- Text sitting directly on a light pastel material in white or a mid-tone.
- Highlights from the bottom-right, or any negative-left shadow offset.
- A press that moves the element sideways or scales X (footprint drift), or a press whose only feedback is a shadow change.
- An orb animating via `transform` writes from a rAF loop instead of the custom property.
- Pigment hexes changed without a recomputed contrast table.
- A demo that loads fonts/scripts from a CDN (breaks the self-contained guarantee and the sandboxed preview).

## Verification

- [ ] `node --input-type=module --check < examples/soft-realism.js` passes (ES module syntax).
- [ ] TSX paren/brace balance verified (28/28, 41/41 this build); `index.html` tag deltas all zero.
- [ ] CSS brace balance 60/60; pigment classes exactly 6 × 3 tokens; no negative-left raised shadows (`grep -n '\-[0-9]+px' → only top/right inset lines).
- [ ] Every contrast pair in Law 1's tables recomputed ≥ 4.5:1 (≥ 3.0 for large text); butter patch (`#94782c → #7f6726`, 4.73) retained in dark set.
- [ ] Line counts: css 302, tsx 156, js 135, html 317 (910 total).
- [ ] Reference check: every URL verified this session (13 rows); every code ref exists at the stated lines (grep-audited before writing).
- [ ] Demo: open `examples/index.html` — room light reads top-left; buttons squish with stable footprint; toggle announces + slides; orb breathes (stops under reduced motion); hold-to-speak drives activity; no console errors (driver logs `[soft-realism] orb ready`).
- [ ] ESC layers verified in devtools emulation: dark, reduced-motion, contrast-more, forced-colors.

## See Also

- `neumorphism-skill` — the monochrome extrusion cousin; use when the user wants gray-on-gray softness, and for the deeper WCAG failure analysis.
- `claymorphism-skill` — the inflated floating-surface look; soft realism differs by adding a shared light model + measured material physics.
- `liquid-glass-skill` / `glassmorphism-skill` — translucent materials; use instead when the user says "glass".
- `spatial-ui-skill` — visionOS layout/depth system; pairs with this skill's material behavior.
- `aurora-ui-skill` — gradient atmosphere without physicality; use when light-play is wanted but not objecthood.
