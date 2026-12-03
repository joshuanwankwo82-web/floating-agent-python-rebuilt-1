---
name: flat-design-ui
description: Implements Flat Design — solid-color surfaces, honest geometry, shadow-free hierarchy with NN/g-grade clickability signifiers. Use when asked for "flat design", "flat UI", "Metro style", "iOS 7 style", "Material-style solid buttons", or "design-system flat". Triggers on: "flat design", "flat ui", "solid buttons", "flat palette". Do not use for luxury/editorial brands that need material richness (see skeuomorphism/glassmorphism skills) or when depth cues carry meaning.
license: MIT
compatibility: Pure CSS (solid fills, border states, one background-color transition) — Baseline everywhere; the cheapest-to-render trend in the series alongside minimalism. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, flat-design, metro, material, affordance, wcag-contrast]
  updated: "2026-12-01"
---

# Flat Design UI

## Overview

Flat design is the trend that ended skeuomorphism — and the one whose usability cost was measured in the lab. Its declared lineage runs from Swiss/International Typographic Style (1950s grids, sans-serif, flush-left rigor) through **Microsoft Metro** (born on the 2006 Zune, formalized with Windows Phone 7 in 2010, scaled to Windows 8 in 2012 — typography, color blocks, angular "Live Tiles", London-Underground signage DNA) to **Apple's iOS 7** (2013, Jony Ive — the redesign that ended the leather-and-linen era) and **Google's Material Design** (2014, Matias Duarte — which quietly readmitted shadows as "elevation," the systematic version of what NN/g named **flat 2.0**). The style renders the interface as pure 2D: solid fills, geometric glyphs, hierarchy from color/size/type — nothing pretends to be lit. Its wound is equally documented: removing 3D cues removed **signifiers**, and NN/g's eyetracking work found the result is *click uncertainty* — weak-signifier UIs take more effort, long-term exposure conditions users to click-and-hover uncertainly (their analogy: random-interval food pellets), and controlled studies found older adults perform objectively worse on flat UIs while the button-border experiments proved borders matter for clickability and reaction time. Hence this skill's law set: **never style linked text like static text; buttons must "at least vaguely look like physical buttons"; avoid ghost buttons; fields look hollow, buttons look raised (A List Apart, 2013); color does double duty when shadows die — 4.5:1 for text AND 3:1 for control boundaries.** The measurement work here is the Designmodo Flat UI palette itself, the hexes everyone pasted in 2013: white on Emerald `#2ecc71` measures **2.10:1**, Turquoise `#1abc9c` 2.41:1, **Peter River `#3498db` 3.15:1**, Alizarin `#e74c3c` 3.82:1 — all fail body text, and Peter River on the classic Clouds canvas misses the 3:1 boundary too (2.75:1). The passing family assignments (and a deepened action blue, `#2471a3`, passing both tests at 5.30/4.61:1) are in the token table. Success looks like: a page that is unmistakably flat — and on which nothing clickable has to be discovered by hover.

## When to Use

Use this skill when:

- A user asks for "flat design", "flat UI", "Metro style", "Windows 8 tiles", "iOS 7 style", "solid buttons", or a design-system look (Material/Bootstrap-class flatness).
- Building **SaaS dashboards, marketing pages, admin tools, documentation, e-commerce flows** — flat's home industries per the style research (SaaS/e-commerce/corporate/startup are its declared common contexts).
- Performance or brand-system consistency matters: flat is near-zero paint cost and maps directly onto design tokens.

Do NOT use this skill when:

- The brand needs **material richness or emotional warmth** — luxury, editorial, heritage (see sibling skeuomorphism/glassmorphism/claymorphism skills).
- **Depth encodes meaning** (spatial hierarchy, z-stack dashboards) — flat forbids the elevation grammar that carries it (Material's elevation is the escape hatch; that's flat 2.0, declared as such).
- Every control would end up a ghost button on imagery — the weak-signifier failure is the trend's documented wound; if you can't afford signifiers, pick a richer style.

## Verify With What the Project Has

- [ ] Read `package.json` — a design system present (Material, Bootstrap, Primer, USWDS)? Flat is its native language; extend its tokens instead of adding a second palette.
- [ ] Grep for shadows/gradients in components you'll flatten — list what depth cues are currently carrying (hover? elevation? disabled state?) so nothing loses its only signal.
- [ ] Check link styling site-wide: if links are color-only, that's the #1 flat regression (1.4.1 + NN/g).
- [ ] Check the palette: any of the famous flats in use with white text? (Peter River/Emerald/Turquoise/Alizarin — measure before shipping).
- [ ] Check dark-theme coverage: every accent needs re-measured boundary + text pairs on dark surfaces.
- [ ] Check form components: placeholder-only labels and border-less inputs are flat-era debt; this skill repairs both.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Flat palette with roles | Yes | Named fills + measured text/boundary pairs | action `#2471a3` (white 5.30:1) |
| Interactive inventory | Yes | Every clickable element + its signifier | links→underline, tiles→3:1 fill |
| Button hierarchy | Yes | Primary/secondary/danger assignments | primary never ghost |
| Typography system | Yes | Sans stack, caps-label scale | Roboto/system, `0.14em` caps |
| Dark-theme pair table | No | Re-measured rungs per surface | Silver 6.17:1 on Midnight |

**Prerequisites:**

- [ ] A contrast script covering **both** checks per fill: text-on-fill AND fill-vs-background boundary (3:1).
- [ ] A hover/focus story per control (flat's states are color shifts — they need measured steps, not vibes).
- [ ] Agreement on what depth meant in the current UI before removing it.

## Outputs

| Output | Format | Location |
|---|---|---|
| Palette tokens + button system + hollow fields + alerts + tiles + escapes | CSS | `flat-design-skill/examples/flat.css` |
| Signifier-guaranteed components (optional) | React TSX (`FlatButton`, `FlatField`, `FlatAlert`) | `flat-design-skill/examples/FlatUI.tsx` |
| Standalone visual demo (nav, hero, tiles, alerts, form, dark/light) | HTML (self-contained) | `flat-design-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`flat-ui.js`) | `flat-design-skill/examples/flat-ui.js` |
| Usage decisions + measured palette table + signifier law | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Assign the palette by measurement:** take the flat family you want (Designmodo's is the canon) and assign roles from data, not habit: which fills carry white body text (≥4.5:1)? which take ink? which are large-text/badge only? which clear the 3:1 boundary on your canvas? This session's verdicts are in Quality Standards.
2. **Step 2 — Signifier pass:** for every interactive element, write down its cue (fill, border, underline, ring). Linked text styled like static text is banned; ghost buttons are banned as primary (see Principle 3).
3. **Step 3 — Build the button ladder:** solid primary with measured hover/active steps (`#2471a3 → #21618c → #1a5276`), strengthened-outline secondary, 44px minimum, radius 4px.
4. **Step 4 — Build hollow fields:** surface fill + 2px compliant border, visible persistent label, hint text, placeholder-as-repeat at a measured grey with `opacity: 1`.
5. **Step 5 — Build color-independent messaging:** alerts carry glyph + word + fill; errors never color-alone (1.4.1).
6. **Step 6 — Verify:** both contrast checks per fill (text + boundary), the signifier inventory complete, tab test (rings intact), dark theme re-measured, 320px.

## Architecture / Design Principles

### Principle 1 — Hierarchy from color, size, type — and from signifiers, always

```css
.label { text-transform: uppercase; letter-spacing: 0.14em; }  /* Metro voice */
.btn--primary { background: var(--flat-action); }              /* solid fill  */
a { text-decoration: underline; }                              /* the signifier */
```

Rationale: flat renders hierarchy in pure 2D — caps labels, weight, solid blocks — but NN/g's eyetracking finding is that 2D alone produced click uncertainty: weak signifiers took *more effort*, and years of exposure taught users to gamble on clicks. The synthesis is mechanical: every aesthetic decision (color block, caps, glyph) is allowed; every *interactive* element additionally carries a structural cue (underline, border, fill). Traditional layouts help too — expected position is itself a signifier.

### Principle 2 — Color does double duty: text ratio AND boundary ratio

```css
--flat-action: #2471a3;   /* white 5.30:1 AND 4.61:1 vs Clouds — both pass */
/* Peter River #3498db: white 3.15:1 (FAIL) and 2.75:1 boundary (FAIL) */
```

Rationale: with shadows gone, a fill must both carry its label (4.5:1) and *exist* against the canvas (3:1 — WCAG 1.4.11's non-text contrast, the flat-specific test). The famous palette fails quietly: the three most-pasted flat hexes fail one or both. The fix stays in-family — deepen for text-bearing fills (Belize Hole, Pomegranate, Wet Asphalt), lighten for dark themes, reserve the brights for decorative fills that carry ink text or sit behind ≥3:1 boundaries.

### Principle 3 — Ghost buttons are a named anti-pattern; secondaries are strengthened

```css
.btn--secondary {
  border: 2px solid var(--flat-line);   /* NOT 1px — the NN/g "thin rectangle" */
  background: var(--flat-surface);
}
.btn--secondary:hover { background: var(--flat-bg); border-color: var(--flat-ink); }
```

Rationale: NN/g's definition — "a ghost button (text with a thin border and no background color) is a weak signifier" — and their guidance is blunt: avoid them, never as primary. The lab work agrees (border presence measurably improves clickability and reaction time). When a product needs an outline-style secondary anyway, it ships *strengthened*: 2px border at ≥3:1, real fill underneath, hover fill shift, never the only CTA. The component API types `ghost` as its own variant and silently renders the strengthened form — the weak original is never emitted.

### Principle 4 — States without shadows: measured color ladders

```css
.btn--primary        { background: #2471a3; }
.btn--primary:hover  { background: #21618c; }   /* +contrast step  */
.btn--primary:active { background: #1a5276; }   /* +contrast again */
:is(a, button, input):focus-visible { outline: 3px solid var(--flat-ring); }
```

Rationale: flat's state vocabulary is fill-shift (the Material hover recipe), and each rung is a measured color, not an opacity trick — hover *increases* the label contrast (6.66:1), active more (8.36:1), so the press reads as press and never dips below AA. Focus rings are never deleted "for cleanliness" (the flat-era sin): 3px, offset, theme-measured (ink on light 9.57:1; Sun Flower on dark 6.61:1 — the yellow ring on *light* Clouds is the trap at 1.45:1). Reduced motion kills the one transition; nothing else moves.

## State Management / Data Handling

Flat state is component-local and tiny: variant props and one `live` flag.

```tsx
const variantClass: Record<FlatVariant, string> = {
  primary: 'btn btn--primary',
  secondary: 'btn btn--secondary',
  danger: 'btn btn--danger',
  ghost: 'btn btn--secondary', // the weak form is never emitted
};
```

**Rules:**

- Variant → class is a total map (no dynamic class assembly), so an unmeasured combination can't be constructed at runtime.
- `FlatAlert`'s `live` prop maps to `role="alert"` **only** for content inserted dynamically — static page alerts don't announce (avoiding redundant screen-reader chatter).
- Hover/focus/active are CSS concerns; no JS state tracks them. The only booleans in the system are semantic (`live`), never visual.
- Palette tokens are the single source of truth; components reference tokens, never hex literals (grep-enforceable).

## Quality Standards

### The signifier gate (the flat-design law)

Every interactive element answers: what announces it before hover? (fill/border/underline/position). Linked text = static text → fail. Ghost primary → fail. Icon-only without name → fail (4.1.2). Focus ring deleted → fail. Post-click feedback missing → fail (NN/g: uncertain users need immediate response). The gate is an inventory, checked page-wide, not per-component.

### Contrast — the measured flat palette (SC 1.4.3 + 1.4.11, both tests per fill)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| **white on Emerald `#2ecc71`** | **2.10:1** | **banned (body)** |
| **white on Turquoise `#1abc9c`** | **2.41:1** | **banned (body)** |
| **white on Peter River `#3498db`** | **3.15:1** | **fails body; large/badge only** |
| **white on Alizarin `#e74c3c`** | **3.82:1** | **fails body; large/badge only** |
| **Peter River fill vs Clouds bg** | **2.75:1** | **fails 3:1 boundary — the iconic combo fails both tests** |
| white on Belize Hole `#2980b9` | **4.30:1** | AA ✓ (info fill) |
| white on Amethyst `#9b59b6` / Wisteria `#8e44ad` | **4.67 / 5.87:1** | AA/AAA ✓ |
| white on Pomegranate `#c0392b` | **5.44:1** | AA ✓ (danger fill) |
| white on Wet Asphalt `#34495e` / Midnight `#2c3e50` | **9.29 / 10.98:1** | AAA ✓ |
| white on action `#2471a3` (+ hover/active rungs) | **5.30 / 6.66 / 8.36:1** | AA→AAA ladder ✓ |
| ink Midnight on Clouds / on Sun Flower | **9.57 / 6.61:1** | AAA ✓ (light flats carry ink) |
| **white on Sun Flower `#f1c40f`** | **1.66:1** | **banned** |
| Emerald/Sun Flower + ink on dark stage | **5.23 / 6.61:1** | ✓ |
| dark: Clouds on stage `#22303f` / panel Midnight | **11.71 / 9.57:1** | AAA ✓ |
| dark: Silver muted on panel / stage | **6.17 / 7.55:1** | AAA ✓ |
| dark: Asbestos border on Midnight | **3.16:1** | ≥ 3:1 UI ✓ |
| ring: ink on light / Sun Flower on dark | **9.57 / 6.61:1** | ✓ (**yellow-on-light = 1.45:1 trap**) |

### System integrity (the "flat but findable" gate)

No shadows/gradients/bevels shipped; every fill pair double-checked (text + boundary); signifier inventory complete; button ladder measured per rung; alerts carry glyph + word; radius uniform (4px); caps labels consistent.

## Responsive / Compatibility / Portability

- Everything is Baseline with zero effects — flat is the fastest trend in this series to render (solid fills, one color transition), and the easiest to theme.
- Flat survives small screens *better* than skeuomorphic styles ever did: solid tiles reflow to a single column, caps labels keep hierarchy at 320px, and the signifier inventory matters more on touch (no hover at all — the fill/border/underline cue is the only one touch users get).
- Dark theme re-measures everything (action blue lightens to `#5dade2` carrying ink; ring becomes Sun Flower) — accent roles swap, exactly as in the maximalism skill's retune doctrine.
- Escape hatches: `prefers-reduced-motion` (kills the fill transition), `prefers-contrast: more` (borders to ink, thicker alert rules), `forced-colors` (system colors; tiles/alerts degrade to Canvas + border).
- Test at **320 px, 768 px, 1024 px, 1440 px** + dark + emulated preferences + **touch pass** (hover-dependent cues are invisible on touch — verify every control's resting signifier). Portability: tokens map directly to Material/Bootstrap-class system variables.

## Loading, Errors & Edge Cases

```css
/* The flat fallback IS the design: system font stack, solid fills. */
body { font-family: Roboto, "Helvetica Neue", system-ui, -apple-system, Arial, sans-serif; }
```

**Rules:** no render-blocking fonts — the Roboto stack degrades to system sans with zero layout drama; disabled buttons stay distinguishable (exempt from 4.5:1 but not from existing — flat disabled states keep a fill at reduced weight *plus* `cursor: not-allowed`); error states pair the fill with glyph + word (1.4.1), never hue alone; if a hover ladder step would reduce contrast below the resting pair, the step is wrong — hover never *spends* contrast.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | NN/g — Flat Design Best Practices | https://www.nngroup.com/articles/flat-design-best-practices/ | The law: never linked-as-static text, buttons "vaguely look like physical buttons", avoid ghost buttons, contrast warning, signifier checklist | 2026-12-01 | Official (NN/g) |
| 2 | NN/g — Long-Term Exposure to Flat Design | https://www.nngroup.com/articles/flat-design-long-exposure/ | The measured harm: absent vs weak signifiers, operant-conditioning effect, post-click feedback reliance, ultraflat decline → flat 2.0 | 2026-12-01 | Official (NN/g) |
| 3 | NN/g — Flat Design: Its Origins, Its Problems, and Why Flat 2.0 Is Better for Users | https://www.nngroup.com/articles/flat-design/ | The anchor: Swiss roots, 2012-2014 timeline, signifier problems, flat 2.0 verdict (fetched; full content in companion articles) | 2026-12-01 | Official (NN/g) |
| 4 | flatisbad.com — Flat vs Rich Design: The Bibliography | https://www.flatisbad.com/ | The academic record: button-border reaction-time study, older-adults performance study (ICHSSR 2020), Lücken et al. 2015, Meyer citations | 2026-12-01 | Community (curated bibliography) |
| 5 | A List Apart — Flat UI and Forms | https://alistapart.com/article/flat-ui-and-forms/ | The form doctrine: three ways flat forms fail; "make fields look hollow, buttons look raised"; Klout affordance case | 2026-12-01 | Reputable (ALA) |
| 6 | uxdesign.cc — We've evolved past flat design | https://uxdesign.cc/weve-evolved-past-flat-design-where-are-we-headed-next-2a227e3416ef | Timeline detail: Metro from Zune 2006 → WP7 2010 → Win8 2012; iOS 7's translucency/parallax take; Material as flat+depth hybrid | 2026-12-01 | Community (intro only; Medium) |
| 7 | Flat UI color palette (Designmodo Flat UI canon) | https://flatui.com/flat-ui-color-palette/ | The named hex canon: Turquoise/Green Sea/Emerald/Peter River/Belize Hole/Wisteria/Wet Asphalt/Midnight/Sun Flower/Alizarin/Pomegranate/Clouds | 2026-12-01 | Community (canonical palette) |
| 8 | NameThatUI — Flat Design | https://namethatui.com/styles/flat-design | The double-duty rule (4.5:1 text + 3:1 boundaries), "never remove focus outlines", flat 2.0 as the modern compromise | 2026-12-01 | Community |
| 9 | RGBmatic — Flat Design Colors | https://rgbmatic.com/glossary/flat-design-colors | Flat color fundamentals + button/header/CTA fill recipes (the palette-in-practice patterns this skill measures) | 2026-12-01 | Community |
| 10 | UI Style Guide — Flat Design (palette + CSS) | https://www.uistyleguide.com/style/flat-design | Material-style bright + `-dark` surface variants, hover color-shift ladder, `box-shadow: none` card recipe, focus outline recipe | 2026-12-01 | Community |
| 11 | Medium (L. Waage) — The Definitive Guide to Buttons in UX | https://medium.com/@lwaage2019/the-definitive-guide-to-buttons-in-ux-part-1-3169b47fc8a1 | Ghost-button click-rate penalty, busy-background contrast failure, Airbnb reserved-accent pattern, text-button hover/focus requirements | 2026-12-01 | Community |
| 12 | Medium (Pinnick) — The Revolution caused by Flat Design | https://medium.com/@pinnickjoan2000/the-revolution-caused-by-flat-design-e07e8cd8b2fb | Swiss-style origins summary, Metro → iOS 7 → Material sequence with dates, Bauhaus lineage | 2026-12-01 | Community (intro only; Medium) |
| 13 | Dualmedia — Flat Design: key principles for a modern interface | https://www.dualmedia.fr/en/flat-design-interface-principles/ | The 2012/2013/2014/2021/2023+ stage table (Metro, iOS 7, Material, Material You, Fluent 2) + municipal flat-2.0 case study | 2026-12-01 | Community (agency) |
| 14 | Generic_Dev — Metro UI: The Most Underrated Interface | https://blog.spacehey.com/entry?id=1586258 | Metro's signage/Swiss DNA, "content was the interface", Live Tiles, Metro's measured legacy on iOS 7 + Material | 2026-12-01 | Community (blog) |
| 15 | HEX for UI — Flat UI Color Palette Generator | https://www.generatorcollection.com/en/generators/colors/flat-ui-color-palette/ | Palette provenance (Designmodo 2013), hover recipe (desaturated sibling), one-warm-color discipline tip | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Ref #3 fetched this session — title/anchor verified, body content carried by fetched companions #1–#2; #6/#12 used intro-only content.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/flat.css` | `L30–L66` | `:root` + dark scheme | Token block — Designmodo family role-assigned by measurement, action ladder, dark retune |
| 2 | `examples/flat.css` | `L68–L89` | base type + `.label` | **Reuse as-is** — Roboto stack, Metro caps label, section scaffolding |
| 3 | `examples/flat.css` | `L90–L122` | `.btn` system | **Reuse as-is** — primary ladder (measured per rung), strengthened secondary, danger |
| 4 | `examples/flat.css` | `L123–L126` | links | **Reuse as-is** — underline-default signifier |
| 5 | `examples/flat.css` | `L128–L146` | `.field` | **Reuse as-is** — hollow fields, 2px compliant border, measured placeholder |
| 6 | `examples/flat.css` | `L148–L160` | `.alert` | **Reuse as-is** — glyph + word + fill, never color alone |
| 7 | `examples/flat.css` | `L162–L175` | `.tiles` | **Reuse as-is** — 3:1-boundary fills, aria-hidden glyphs |
| 8 | `examples/flat.css` | `L177–L187` | `.icon-btn` | **Adapt** — named 44px control with visible boundary |
| 9 | `examples/flat.css` | `L189–L195` | `:focus-visible` | **Reuse as-is** — theme-specific measured ring |
| 10 | `examples/flat.css` | `L197–L217` | escapes + responsive | **Reuse as-is** — reduced-motion/contrast/forced-colors + tile stack |
| 11 | `examples/FlatUI.tsx` | `L28–L54` | `FlatVariant` + `FlatButton` | **Adapt** — the ghost-is-never-emitted-weak variant map |
| 12 | `examples/FlatUI.tsx` | `L57–L86` | `FlatField` | **Adapt** — label-required hollow field (3.3.2 pattern) |
| 13 | `examples/FlatUI.tsx` | `L92–L123` | `FlatAlert` | **Adapt** — tone glyph map + optional `role="alert"` |
| 14 | `examples/index.html` | `L26–L47` | header + button CSS | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 15 | `examples/index.html` | `L49–L78` | fields + alerts + tiles CSS | **Adapt** — the measured fills live |
| 16 | `examples/index.html` | `L91–L112` | dark scheme | **Adapt** — retuned action/ring tokens |
| 17 | `examples/index.html` | `L149–L163` | hero markup | **Adapt** — caps label + CTA row |
| 18 | `examples/index.html` | `L165–L223` | tiles + alerts + form | **Adapt** — signifier-rich sections |

| 19 | `examples/flat-ui.js` | `L14–L166` | createFlatButton + createFlatField + createFlatAlert / flat-* elements | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (flat.css L90–L122) — Reuse as-is */
.btn--primary {
  background: var(--flat-action);       /* #2471a3: white 5.30:1, boundary 4.61:1 */
  color: #ffffff;
}
.btn--primary:hover  { background: var(--flat-action-hover); }   /* 6.66:1 */
.btn--primary:active { background: var(--flat-action-active); }  /* 8.36:1 */
.btn--secondary {
  background: var(--flat-surface);
  border: 2px solid var(--flat-line);   /* strengthened ghost — NN/g approved shape */
}
.btn--secondary:hover { background: var(--flat-bg); border-color: var(--flat-ink); }
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Depth-cue inventory, shadow/gradient grep, palette audit |
| `write_file` | Write | Create/extend `flat.css`, components, demo |
| `bash` (python) | Execute | Double contrast checks (text + boundary per fill, both themes); grep audits; **must never** delete files, install packages, or touch anything outside the skill folder |
| Touch device (manual) | External | Verify resting signifiers (no hover on touch) |
| Keyboard (manual tab test) | External | Focus rings on every control |
| `fetch_page` / `web_search` | Network (agent) | Re-verify NN/g guidance and palette canon before citing |

**Never:** style linked text like static text; ship a ghost button as primary (or with a 1px sub-3:1 border); delete focus rings; put white body text on Emerald/Turquoise/Peter River/Alizarin; rely on hover as a signifier (touch has none); let a fill fail the 3:1 boundary test silently.

## Guardrails & Constraints

- **Hard rule 1 — The signifier gate:** every interactive element carries a pre-hover cue (fill, border, underline); linked-as-static text is banned; the inventory is checked page-wide.
- **Hard rule 2 — Double-duty contrast:** every fill passes text ratio (4.5:1) AND boundary ratio (3:1 vs its canvas); both themes; hover steps never reduce contrast.
- **Hard rule 3 — Ghost discipline:** ghosts avoided; when required they ship strengthened (2px ≥3:1 border + hover fill) and never as the sole/primary CTA.
- **Hard rule 4 — Fields hollow, buttons raised:** inputs have surface fill + compliant border; buttons have solid presence and size (44px).
- **Hard rule 5 — Color never alone (1.4.1):** alerts/errors carry glyph + word; links carry underline.
- **Hard rule 6 — Focus rings are sacred:** 3px, offset, measured per theme; never removed for cleanliness.
- **Hard rule 7 — No fake depth:** zero shadows/gradients/bevels; if depth is needed, declare flat 2.0 (Material elevation) explicitly and measure it.
- **Hard rule 8 — Escapes:** reduced-motion, prefers-contrast, forced-colors, dark retune — all four shipped.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "It's flat, the color alone shows it's a button" | Color without shape/border is exactly the weak-signifier case NN/g measured: more effort, click uncertainty, and on touch there is no hover to recover. Fill + shape + size, every time. |
| "Ghost buttons are elegant" | NN/g names them a weak signifier and says avoid; the lab work shows borders measurably improve clickability and reaction time. Elegance is fine at 2px, ≥3:1, with hover fill — the thin-no-fill version is the banned one. |
| "White on Peter River is the classic look" | It measures 3.15:1 — below AA body — and the fill itself misses the 3:1 boundary on Clouds (2.75:1). The classic combo fails both flat-specific tests; deepened siblings (`#2471a3`, Belize Hole) keep the look legally. |
| "Focus rings clutter a clean design" | Deleting focus indicators is the flat-era accessibility sin; a flat UI without rings is unusable by keyboard (2.4.7). The ring is measured and stays. |
| "Hover states can be subtle" | Subtle hover on weak signifiers is how users got trained into click-gambling. Hover steps here *increase* contrast (5.30 → 6.66 → 8.36) — the press reads as press, never below AA. |
| "Flat is simpler, so it needs less testing" | The bibliography exists because flat was *worse* for users on every measured task except raw speed: older adults performed worse across search, identification, and navigation. Flat concentrates the risk; test the signifier inventory. |
| "We'll add depth later with shadows" | That's flat 2.0/Material — a different declared style with its own elevation grammar. Declaring it is fine; silently drifting is how signifiers erode. |

## Red Flags

Stop and reconsider if you see:

- **Links distinguished only by color** — the #1 flat regression (1.4.1 + NN/g); restore underlines.
- **A full-width border-less color block as the only CTA** — indistinguishable from a banner; add shape, size, and hover ladder.
- **1px low-contrast outline "buttons"** — the named ghost anti-pattern; strengthen or fill.
- **`box-shadow: none` where a shadow used to mean "this is clickable"** — the depth cue was the signifier; replace it, don't just remove it.
- **White text on Emerald/Turquoise/Peter River/Alizarin** — measured failures; re-assign the fill.
- **Placeholder-only labels in a "modernized flat" form** — flat-form failure #1 since 2013.
- **Hover-only discoverability anywhere** — touch and keyboard users never hover.
- **Yellow focus ring on a light canvas** — 1.45:1; rings are theme-specific measurements.
- **Silent drift into shadows/gradients** — that's flat 2.0; declare and measure it or stay honest 2D.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Signifier inventory: every interactive element has a pre-hover cue; linked-vs-static audit clean.
- [ ] Double contrast check: every fill passes text AND boundary ratios, both themes (script re-run).
- [ ] Button ladder: hover/active rungs measured; never below the resting pair.
- [ ] Field audit: visible labels, hollow styling, measured placeholders.
- [ ] Alert audit: glyph + word + fill on every alert; no color-alone messaging.
- [ ] Focus rings present on every control, measured per theme.
- [ ] Touch pass: rest-state signifiers sufficient without hover.
- [ ] Dark theme re-measured (retuned action/ring), forced-colors state correct.
- [ ] Responsive: tiles stack, caps labels hold at 320px.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: eyetracking or user studies — NN/g's published measurements, the signifier inventory, and the double contrast checks are the substitutes.)*

## See Also

- Related skill: `skeuomorphism-ui` — the direct predecessor this trend killed (iOS 6 → iOS 7 is documented in both skills); its "behavior completeness" doctrine is the cure for flat's affordance loss.
- Related skill: `minimalism-ui` — flat's sibling under the same Swiss/Bauhaus ancestry; shares the measured-grey-ladder discipline and the placeholder rules.
- Related skill: `neumorphism-ui` — the semi-flat dead-end (soft shadows on same-color surfaces); its 1.4.11 boundary failures are the boundary-test doctrine's origin story.
- Related skill: `maximalism-ui` — the pendulum's other end; both prove the same law: a style survives its own excess only with a measured token system underneath.
- Reference doc: `examples/flat.css` (measured palette + button ladder + escapes), `examples/FlatUI.tsx` (signifier-guaranteed components), `examples/index.html` (full demo: nav, hero, tiles, alerts, form, dark/light).
