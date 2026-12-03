---
name: minimalism-ui
description: Implements Minimalism — whitespace-as-structure, typography-driven hierarchy, capped palettes and removal-with-a-floor, on measured grey ladders and 8pt/4pt grids. Use when asked for "minimalist", "clean design", "less is more", "whitespace", "Apple-style restraint", or "swiss style". Triggers on: "minimalism", "minimal design", "negative space", "type-driven layout". Do not use for brand experiences that need expressive density, children's products, or contexts where hierarchy must be carried by imagery rather than type.
license: MIT
compatibility: Pure CSS (spacing/type tokens, one transition, alternating background planes) — Baseline everywhere; zero dependencies, the cheapest skill in the series to render. Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, minimalism, typography, whitespace, wcag-contrast, forms]
  updated: "2026-12-01"
---

# Minimalism UI

## Overview

Minimalism is the discipline this whole series has been orbiting — and the pendulum's other end from the previous skill: Venturi's 1966 "less is a bore" was written *against* this, and Mies van der Rohe's "less is more" (Farnsworth House, 1951) is what it answers to. The verified lineage runs Loos's *Ornament and Crime* (~1910) → De Stijl (1917) → Bauhaus → Mies → **Dieter Rams**, whose late-1970s Ten Principles (prompted by "an impenetrable confusion of forms, colours and noises") close with the correction that governs this skill: **"Good design is as little design as possible — less, but better."** From Rams it flows through Jony Ive's Apple (whose design trainees study Picasso's eleven bull lithographs — the same drawing stripped down eleven times) into the flat-design era and today's defaults. On the web the doctrine becomes three systems: whitespace as *structure* (grouping and hierarchy built from an 8pt spacing scale and a 1.25 type scale, never from scattered margins), typography as *the* personality (60–75ch measure, weight contrast, one family), and layering without lines (alternating planes, no shadows). But minimalism carries a documented accessibility cost, and this skill prices it: WebAIM finds **80%+ of homepages fail on low-contrast text**, and the arch-example is minimalist grey — `#999999` on white measures **2.85:1**, failing even the 3:1 large-text floor; the default placeholder grey `#a9a9a9` measures 2.35:1. Codefronts catalogs the four canonical failures — low-contrast secondary text (1.4.3), nameless icon buttons (4.1.2), placeholder-as-label (3.3.2), and 32px targets "because 44px looked heavy" (2.5.8) — as *"aesthetic decisions with an accessibility cost nobody priced… minimalism is the design language most likely to produce them."* And the W3C's own reading of 3.3.2 adds the sharpest nuance: an `aria-label` can pass 4.1.2 Name/Role/Value and **still fail 3.3.2**, because labels must be *persistently available to all users*. Rams' correction is therefore the acceptance test: remove the unnecessary — never the necessary. Success looks like: a page where every element that remains is measured (type on scale, greys from the passing rungs, labels visible, borders on controls) and nothing that left was load-bearing.

## When to Use

Use this skill when:

- A user asks for "minimalist", "clean", "less is more", "swiss style", "whitespace-heavy", or references Apple/Stripe/Notion-class restraint.
- The product is **content-first or task-first** — reading experiences, SaaS marketing, portfolios, documentation, checkout — where clarity is the brand.
- The user explicitly wants performance/sustainability wins: minimalism is the lightest pattern in this series (no filters, no 3D, near-zero paint cost).

Do NOT use this skill when:

- The brand's value is **expressive density** — fashion-editorial, festival, youth culture (see the sibling `maximalism-ui` skill; the pendulum swings both ways).
- Hierarchy must be carried by **imagery, not typography** (photography-led destinations) — whitespace discipline fights the content.
- The audience includes young children or low-literacy contexts that benefit from overt visual signaling.
- "Minimal" would mean *incomplete* — if content is missing rather than reduced, that's an unfinished page, not minimalism (the documented "emptiness as a substitute for content" pitfall).

## Verify With What the Project Has

- [ ] Read `package.json` — a variable font with a wide weight range (Inter-class) gives hierarchy from ONE family; if the project has none, system-ui ships this skill's fallback.
- [ ] Check existing design tokens — spacing scale and type scale probably exist; align to 8pt/4pt before adding any new value (never hand-tune a one-off 13px margin).
- [ ] Check the form stack — does the project's field component render a visible label? If it renders placeholder-only, that component is the first thing to fix.
- [ ] Check the grey usage: grep the stylesheets for `#999|#a9a9a9|#aaa|#bbb` — every hit is a failing rung of the ladder and needs re-plating from the measured tokens.
- [ ] Check dark-mode reality: the muted grey must be re-measured on the dark stage, not inherited from light.
- [ ] Check navigation: if the current design hides primary nav behind a hamburger on desktop, decide consciously (discoverability cost) — fewer items is minimal; hidden items is not.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Content inventory | Yes | What remains after removal — the *necessary* set | headline, one paragraph, one CTA |
| Spacing scale | Yes | 8pt base tokens | `8 / 16 / 24 / 32 / 64 / 96` |
| Type scale | Yes | One ratio + measure | 1.25 ratio, 62ch, 16px body floor |
| Measured grey ladder | Yes | Named rungs with ratios | muted `#595959` 7.0:1 · faint `#767676` 4.54:1 |
| Motion budget | No | The one allowed transition | 150ms background fade |

**Prerequisites:**

- [ ] A contrast script (per grey, per theme) — the ladder ships measured; re-run after any brand change.
- [ ] The removal pass done honestly: what was cut, and proof nothing cut was necessary.
- [ ] A form to audit — labels, hints, placeholders, target sizes.

## Outputs

| Output | Format | Location |
|---|---|---|
| Tokens (spacing/type/grey ladder) + typography system + controls + escapes | CSS | `minimalism-skill/examples/minimal.css` |
| Label-required field + name-required icon button (optional) | React TSX (`TextField`, `IconButton`, `Section`) | `minimalism-skill/examples/MinimalUI.tsx` |
| Standalone visual demo (nav, hero, form, named icon buttons, dark/light) | HTML (self-contained) | `minimalism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`minimal-ui.js`) | `minimalism-skill/examples/minimal-ui.js` |
| Usage decisions + measured grey ladder + removal-floor rules | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — The removal pass (before styling):** list every element and mark necessary/unnecessary. Cut without mercy from the unnecessary; cut *nothing* from the necessary — labels, affordances, and contrast floor are all necessary.
2. **Step 2 — Lock the three scales:** 8pt spacing tokens, 1.25 type ratio with a 16px body floor, and the grey ladder measured on *your* backgrounds (this reference: `#595959` muted 7.00:1, `#767676` faint/borders 4.54:1, dark `#a3a3a3` 7.85:1 / `#6e6e6e` borders 3.88:1).
3. **Step 3 — Build typography-first:** one family, weight contrast (600 vs 400, not decoration), 62ch measure, `.stack` utility for rhythm, alternating background planes for sections — no borders, no shadows.
4. **Step 4 — Build controls that survive minimalism:** 44px targets, visible borders above the 3:1 UI floor, underlined links (1.4.1's non-color cue), icon buttons with accessible names + tooltips.
5. **Step 5 — Build the form pattern:** visible persistent label + measured hint + placeholder that *repeats* the hint at a measured grey with `opacity: 1` (Firefox dims placeholders by default).
6. **Step 6 — Verify:** re-run the ladder both themes, audit every input for a visible label, every icon for a name, every target for 44px, tab through, 320px.

## Architecture / Design Principles

### Principle 1 — Whitespace is structure; typography carries the design

**Rhythm from one utility, scales not one-offs:**

```css
:root {
  --mn-2: 1rem; --mn-3: 1.5rem; --mn-6: 4rem;      /* 8pt grid   */
  --mn-text-xl: 1.563rem;                           /* 1.25 ratio */
  --mn-measure: 62ch;                               /* 60–75ch    */
}
.stack > * + * { margin-block-start: var(--mn-3); } /* rhythm everywhere */
.section--alt { background: var(--mn-bg-alt); }    /* layering w/o lines */
```

Rationale (implementation pillar, verified): whitespace *groups* related and *separates* unrelated items — it is the layout, not leftover space ("space is a feature"); with few elements, each carries more weight, so hierarchy is built with size/weight/color/position and the eye must know within a second what to read first; typography is the personality when ornament is gone (one or two faces, comfortable measure, clear scale); and consistency is what separates intentional minimalism from accidental emptiness — the 8pt grid with 4pt type increments (Material's own system: ≥16pt container padding on mobile, ≥24pt desktop, ≥8pt between elements) is the machine that keeps it consistent. Layering comes from alternating background planes (`#fafafa` on `#ffffff`) — structure without a single drawn line.

### Principle 2 — Removal with a floor: the grey ladder is law

```css
--mn-muted: #595959;   /* 7.00:1 AAA — secondary text           */
--mn-faint: #767676;   /* 4.54:1 AA — hints & placeholders      */
--mn-line:  #767676;   /* 4.54:1 — input borders (>= 3:1 UI)    */
--mn-hairline: #e5e5e5;/* 1.48:1 — DECORATION-only rules, never
                          the sole carrier of meaning           */
```

Rationale (a11y pillar, measured): every grey on the page sits on a measured rung — `#999999` (2.85:1) fails AA *and* the 3:1 large-text floor, the browser-default placeholder grey `#a9a9a9` measures 2.35:1, and the WebAIM stat (80%+ of homepages fail on contrast) is mostly this ladder's failing rungs. The fix pattern is from the research: darken the text, not the background — `#767676` keeps the hue and passes at 4.54:1; `#595959` passes AAA at 7.00:1. Distinct tokens for *faint* (still ≥4.5:1) versus *hairline* (decoration, exempt) keep the calm look while making the exemption explicit and auditable: if a rule separates content, it must be `--mn-line`; if it merely decorates, `--mn-hairline` and nothing depends on it.

### Principle 3 — Labels persist; placeholders only hint (SC 3.3.2, the fetched nuance)

```html
<label for="email">Email</label>
<span class="hint" id="email-hint">Format: name@example.com</span>
<input id="email" type="email" placeholder="name@example.com"
       aria-describedby="email-hint" />
```

```css
.field input::placeholder { color: #767676; opacity: 1; } /* Firefox dims */
```

Rationale (W3C, fetched): 3.3.2 requires labels or instructions *when content requires user input* — and its intent explicitly says the goal "is not to clutter the page": minimalism and 3.3.2 want the same thing, enough information to act without noise. The criterion's structure is the trap map: an `aria-label` may satisfy 4.1.2 Name/Role/Value while **failing 3.3.2** (the label is "not presented to all users"), and correct markup association is 1.3.1's job; placeholders fail because they *disappear on input* — the user who most needs the label loses it exactly when typing — and screen-reader treatment of placeholder-as-name is inconsistent. So: the visible label is the design; the hint persists below it; the placeholder *repeats* the hint at a measured grey (4.5:1 — placeholder is visible text, not exempt) with `opacity: 1` because Firefox renders default placeholders at reduced opacity. The W3C's own minimal example proves the pattern scales down: a search field whose visible label *is* the loupe icon.

### Principle 4 — Affordances survive: borders, underlines, names, 44px

```css
.btn--secondary { border: 1px solid var(--mn-line); }   /* 4.54:1, kept */
a { text-decoration: underline; }                        /* 1.4.1 cue    */
.icon-btn { width: 44px; height: 44px; }                 /* SC 2.5.8     */
```

Rationale: minimalism's signature move is *removing* — and four removals are the documented failures: removing contrast (grey text), removing borders (buttons "float"), removing labels (placeholder-only), removing pixels (32px targets). The floor: control borders stay (they are the affordance, and must clear the 3:1 UI floor — `#d4d4d4` at 1.48:1 does not, `#767676` at 4.54:1 does); links stay underlined because underline is the non-color cue 1.4.1 requires (in minimal monochrome there *is* no other cue); icon-only controls keep an accessible name (`aria-label`/sr-only) — 4.1.2 — with a tooltip on hover **and** focus as the visible bonus; targets stay ≥ 44px because the 32px button "looks elegant" is precisely the unpriced aesthetic decision. Navigation: fewer items is minimalism; *hidden* items (hamburger-everything) is removal that costs discoverability — on content sites keep primary nav visible.

## State Management / Data Handling

Minimalist state is nearly zero — this skill's components ship exactly one piece of behavior: correctness of names and labels.

```tsx
// TextField — the label is required; the placeholder can't exist without it
export interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'placeholder'> {
  label: string;          // REQUIRED by design (SC 3.3.2) — TS enforces it
  hint?: string;          // persistent format hint
  placeholder?: string;   // repeats the hint, measured grey, never the label
}
```

**Rules:**

- Make the failure **unexpressable at the type level**: `label` required on fields, `label` required on icon buttons (feeding both `aria-label` and the tooltip) — the four priced decisions become compiler errors.
- IDs derive from `useId()` and wire `htmlFor`/`id`/`aria-describedby` automatically — association is 1.3.1's job and must never rely on hand-typed ids.
- Section layering is a boolean prop (`alt`) that flips the background token — no per-page custom planes.
- No global state, no context: minimalism's state model is *fewer moving parts*, enforced.

## Quality Standards

### The removal floor (the minimalism gate)

Every removed thing is checked against a floor: contrast removed? → measured ladder, both themes. Labels removed? → visible persistent label per 3.3.2. Borders removed? → 3:1 UI floor on any meaningful control boundary. Targets shrunk? → 44px. Navigation hidden? → conscious discoverability decision, not a default. Any "cleanup" that fails its floor is a regression, not a refinement.

### Contrast — the measured grey ladder (SC 1.4.3, both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| `#999999` on white (the screenshot grey) | **2.85:1** | **fails AA *and* the 3:1 large floor — banned** |
| `#a9a9a9` on white (default placeholder grey) | **2.35:1** | **banned** |
| `#8a8a8a` on white | **3.45:1** | large text / 3:1 UI only |
| `#767676` on white — hints, placeholders, borders | **4.54:1** | AA ✓ (the limit rung) |
| `#595959` on white — muted text | **7.00:1** | AAA ✓ |
| ink `#111111` on white / white on ink CTA | **18.88:1** | AAA ✓ |
| ink `#1a1a1a` on off-white `#fafafa` | **16.67:1** | AAA ✓ |
| dark: `#ededed` on `#0a0a0a` / `#a3a3a3` muted | **16.91 / 7.85:1** | AAA ✓ |
| dark: placeholder `#a0a0a0` on input `#141414` | **7.04:1** | AA ✓ |
| dark border `#6e6e6e` on stage / panel | **3.88 / 3.61:1** | ≥ 3:1 UI ✓ (`#5c5c5c` = 2.96 fails) |
| ring `#0066cc` on white / `#7ab8ff` on dark | **5.57 / 9.55:1** | ✓ |
| `#d4d4d4` hairline on white (decoration-only) | **1.48:1** | exempt — but never meaningful |

### System integrity (the "intentional, not empty" gate)

One family, weights from the scale; spacing from tokens only (grep for px-literals outside tokens); measure 60–75ch; body ≥ 16px; hierarchy reads in one second; sections layered by plane alternation; calm is *composed*, not vacant.

## Responsive / Compatibility / Portability

- Everything is Baseline and dependency-free — this is the cheapest skill in the series to render and the easiest to theme.
- The whitespace budget scales down: section padding via `clamp(4rem, 10vh, 6rem)`, display type via `clamp()`, stack gaps shrink one step at ≤ 640px. Content never hides — no responsive removals of labels/nav.
- Dark theme is a token swap with *re-measured* rungs (`#a3a3a3` muted, `#a0a0a0` placeholder, `#6e6e6e` borders, `#7ab8ff` ring) — muted grey is not inherited from light.
- Escape hatches: `prefers-reduced-motion` (kills the single 150ms transition), `prefers-contrast: more` (borders to currentColor, plane alternation off), `forced-colors` (system colors, Highlight ring).
- Test at **320 px, 768 px, 1024 px, 1440 px** + dark + emulated preferences. Portability: the tokens map 1:1 to Tailwind theme variables; `TextField`/`IconButton` adapt to Vue/Svelte as plain prop contracts (required-label props are expressable in every typed framework).

## Loading, Errors & Edge Cases

```css
/* The fallback IS the design: system-ui, one transition, planes. */
body { font-family: system-ui, -apple-system, "Segoe UI", Inter, Roboto, sans-serif; }
```

**Rules:** if the brand font fails, system-ui carries the design — never block render on a font (and a 100-class thin weight is a legibility regression anyway); form errors follow the same restraint-with-a-floor: error text ≥ 4.5:1 **plus** an icon or text cue — never color alone (1.4.1); empty states are content, written properly — not bigger whitespace; disabled controls may be exempt from 4.5:1 but stay distinguishable, and never park information users need in a disabled element.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Vitsœ — The power of good design (Rams' Ten Principles) | https://www.vitsoe.com/us/about/good-design | **The canon**: all ten principles verbatim, the "impenetrable confusion" origin (late 1970s), principle #10 "as little design as possible — less, but better" | 2026-12-01 | Official (primary source) |
| 2 | W3C — Understanding SC 3.3.2 Labels or Instructions | https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html | **The fetched nuance**: persistent labels; aria-label passes 4.1.2 but fails 3.3.2; "not to clutter" intent; search-icon-as-label example; 1.3.1/4.1.2/2.5.3 split | 2026-12-01 | Official |
| 3 | Codefronts — Why Minimal Interfaces Fail Accessibility | https://codefronts.com/design-styles/css-minimalist-ui/why-minimal-interfaces-fail-accessibility/ | The four priced decisions (2.9:1 grey → 7.0:1 fix; unnamed icon; placeholder-label; 32px-vs-44px) with per-failure criteria and fixes | 2026-12-01 | Reputable |
| 4 | Web Toolkit — Color Contrast and WCAG: A Developer's Guide | https://www.webtoolkit.tech/guides/color-contrast-and-wcag-accessibility | The grey ladder numbers (#999 = 2.85, #767676 = 4.54, #595959 = 7.0), placeholder contrast, icon #BBBBBB 3:1 fail, "darken text not background" fix | 2026-12-01 | Community |
| 5 | DesignerDiscussion — Minimalist Web Design: Doing More With Less | https://designerdiscussion.com/blog/minimalist-web-design/ | Whitespace-as-structure doctrine, 8px spacing + 1.25 type tokens, `.stack` utility, "remove the unnecessary, never the necessary", Apple one-thing-per-screen | 2026-12-01 | Community |
| 6 | UX Engineer — Principles of Design: Negative Space | https://uxengineer.com/principles-of-design/negative-space | The 8pt/4pt grid machinery: Material container-padding minimums (16pt/24pt), 8pt element margins, 4pt type grid, down-right margin method | 2026-12-01 | Reputable |
| 7 | InkBot Design — Minimalist Web Design: Why Less Is More | https://inkbotdesign.com/minimalist-web-design/ | Functional minimalism (measurable purpose per element), negative-space-to-CTA, variable fonts for hierarchy, Stripe example, whitespace ≠ white | 2026-12-01 | Reputable (studio) |
| 8 | Mironsoft — Label vs. Placeholder | https://www.mironsoft.de/en/blog/barrierefreiheit-label-vs-placeholder-why-placeholders-are-not-a-substitute | Placeholder disappears-on-input analysis, inconsistent SR naming, 1.3.1/3.3.2 violations, Tailwind `placeholder-gray-300` anti-pattern, sr-only escape | 2026-12-01 | Community |
| 9 | LoremGenius — Accessibility Laws and Placeholder Text | https://www.loremgenius.com/blog/accessibility-wcag-placeholder-text | The `#a9a9a9` default failing example, `opacity: 1` Firefox gotcha, placeholder = visible text (1.4.3 applies), do/don't list | 2026-12-01 | Community |
| 10 | Zudo CSS Wisdom — Color Contrast and Accessibility | https://zudo-css-wisdom.takazudomodular.com/docs/accessibility/color-contrast-accessibility/ | WebAIM 80%+ homepage contrast-failure stat, AI-agent mistakes list (grey-on-white, placeholder-as-label), oklch pass/fail examples | 2026-12-01 | Community |
| 11 | Emotive Brand — Minimalism: Not a Passing Trend | https://emotivebrand.com/minimalism/ | Apple University bull-lithograph training story; Rams "less but better" as brand strategy; minimalist brands outperforming | 2026-12-01 | Community (agency) |
| 12 | Pamono — The History of Minimalist Furniture Design | https://www.pamono.eu/stories/minimalist-furniture-design-history-essence | "Less is more" attribution nuance (Mies vs mentor Peter Behrens), Rams Ten Principles quotes, 606 shelving lineage | 2026-12-01 | Community |
| 13 | Aaditya Interior — History of Minimalism | https://www.aadityainterior.com/blog/history-of-minimalism-in-interior-design | Full lineage table (Loos ~1910 → De Stijl → Bauhaus → Mies/Farnsworth 1951), Japanese/Shaker roots, Ando/Pawson, warm-minimalism/Japandi arc | 2026-12-01 | Community |
| 14 | Entkunstung — Clear Aesthetics: The Myth of Minimalism | https://entkunstung.com/archive/clear-aesthetics-the-myth-of-minimalism | Minimalism as countermovement/barometer framing, Malevich's Black Square, the Rams-attribution nuance on "less is more" | 2026-12-01 | Community (art journal) |
| 15 | InspoAI — 35 Minimalist Website Designs | https://www.inspoai.io/blogs/minimalist-website-design-examples | Exemplar canon (Apple/Stripe/Google/Notion), one-accent rule, 16px body floor, 24px-class padding guidance | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #1–#2 fetched this session; the rest search-verified with content quoted above.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/minimal.css` | `L27–L70` | `:root` + dark scheme | Token block — grey ladder with measured ratios, 8pt spacing, 1.25 type scale, hairline-vs-line distinction annotated |
| 2 | `examples/minimal.css` | `L74–L98` | base type + `.stack` + sections | **Reuse as-is** — typography-first system: 16px floor, 62ch measure, rhythm utility, plane layering |
| 3 | `examples/minimal.css` | `L118–L131` | `.site-head` | **Adapt** — visible persistent navigation (fewer items, never hidden ones) |
| 4 | `examples/minimal.css` | `L137–L158` | `.btn` + variants | **Reuse as-is** — 44px floor, ink-fill primary (18.88:1), compliant-border secondary |
| 5 | `examples/minimal.css` | `L164–L179` | `.field` pattern | **Reuse as-is** — visible label + measured hint + placeholder-as-hint with Firefox `opacity: 1` |
| 6 | `examples/minimal.css` | `L185–L214` | `.icon-btn` + tooltip + `.sr-only` | **Reuse as-is** — named icon button, hover/focus tooltip, visually-hidden text |
| 7 | `examples/minimal.css` | `L219–L223` | `:focus-visible` ring | **Reuse as-is** — measured ring both themes |
| 8 | `examples/minimal.css` | `L226–L242` | escape hatches | **Reuse as-is** — reduced-motion, prefers-contrast, forced-colors |
| 9 | `examples/minimal.css` | `L245–L248` | responsive | **Adapt** — whitespace budget at ≤ 640px |
| 10 | `examples/MinimalUI.tsx` | `L31–L66` | `TextFieldProps` + `TextField` | **Adapt** — the label-required field: useId wiring, persistent hint, placeholder-as-repeat |
| 11 | `examples/MinimalUI.tsx` | `L72–L94` | `IconButtonProps` + `IconButton` | **Adapt** — the name-required icon button: `label` feeds aria-label + tooltip |
| 12 | `examples/MinimalUI.tsx` | `L100–L132` | `Section` + usage doc | **Adapt** — plane-alternating section + the rules comment |
| 13 | `examples/index.html` | `L149–L157` | header + nav markup | **Adapt** — visible labeled nav |
| 14 | `examples/index.html` | `L162–L208` | hero + form markup | **Adapt** — the field pattern live: label/hint/placeholder triads |
| 15 | `examples/index.html` | `L212–L232` | icon-button markup | **Adapt** — three named icon buttons with `data-tip` + `aria-label` |

| 16 | `examples/minimal-ui.js` | `L14–L135` | createTextField + createIconButton + createSection / Mn* elements | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (minimal.css L164–L183) — Reuse as-is */
.field { display: grid; gap: var(--mn-1); }
.field label { font-weight: 600; }                    /* visible, persistent */
.field .hint { font-size: var(--mn-text-sm); color: var(--mn-muted); }
.field input {
  border: 1px solid var(--mn-line);                   /* 4.54:1 — affordance */
  min-height: 44px;
}
.field input::placeholder {
  color: var(--mn-faint);                             /* 4.54:1, not #a9a9a9 */
  opacity: 1;                                         /* Firefox dims by default */
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Token audit, banned-grey grep (`#999|#a9a9a9|#aaa|#bbb`), label audit |
| `write_file` | Write | Create/extend `minimal.css`, components, demo |
| `bash` (python) | Execute | Grey-ladder contrast scripts (both themes); grep audits; **must never** delete files, install packages, or touch anything outside the skill folder |
| Keyboard (manual tab test) | External | Focus order, icon-button tooltips on focus, target operability |
| Contrast checker (script/WebAIM) | External | Re-measure after any brand change |
| `fetch_page` / `web_search` | Network (agent) | Re-verify Rams principles, 3.3.2 nuances, and ladder numbers before citing |

**Never:** ship a grey without a measured ratio; use a placeholder as a field's only label; ship an icon-only control without an accessible name; drop a control border below the 3:1 UI floor; shrink a target below 44px for elegance; hide primary navigation to "declutter" on desktop.

## Guardrails & Constraints

- **Hard rule 1 — Rams' correction is the gate:** remove the unnecessary, never the necessary — labels, affordances, contrast floor, and target size are all necessary.
- **Hard rule 2 — The grey ladder is law:** every grey comes from measured rungs (AA floor 4.5:1; the `#999`-class is banned in every context including large text); hairlines are decoration-only and nothing depends on them.
- **Hard rule 3 — Every input has a visible, persistent label** (SC 3.3.2); the placeholder only repeats the hint, at a measured grey, `opacity: 1`.
- **Hard rule 4 — Icon-only controls carry names** (aria-label/sr-only per 4.1.2) plus tooltips on hover *and* focus.
- **Hard rule 5 — Targets ≥ 44px; control borders ≥ 3:1 UI; links underlined** (1.4.1's non-color cue).
- **Hard rule 6 — Scales only:** 8pt spacing, 4pt type grid, one type ratio, one family — no one-off values.
- **Hard rule 7 — Hierarchy by size/weight/position**, never by hiding (nav) or vanishing (placeholder-only, border-less controls).
- **Hard rule 8 — Escape hatches:** reduced-motion kills the single transition; prefers-contrast restores borders and planes; forced-colors maps to system colors.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "`#999` grey is subtle and calm" | It measures 2.85:1 — below AA (4.5:1) *and* below the 3:1 large-text floor; it's the arch-example of the failure WebAIM finds on 80%+ of homepages. Calm comes from the measured rungs: `#595959` is quiet *and* passes AAA at 7.0:1. |
| "The placeholder explains the field" | It disappears the moment the user types — the person who most needs the label loses it exactly when they need it; screen-reader treatment is inconsistent; it fails 3.3.2 (and markup-wise 1.3.1). Visible label + persistent hint; placeholder repeats the hint at best. |
| "I added `aria-label` — it's accessible now" | It may pass 4.1.2 Name/Role/Value and still fail 3.3.2, because the label isn't *presented to all users* (W3C's own split). If the design can't show a label, use sr-only — hidden from the eye, not from the tree. |
| "Hiding the nav makes the page cleaner" | Out of sight is out of mind: hamburger-only primary navigation costs discoverability and engagement. Fewer *visible* items is minimalism; hidden items is removal of the necessary. |
| "32px buttons look more elegant" | That is the exact "aesthetic decision with an accessibility cost nobody priced" (2.5.8 territory). The 44px floor is not a style opinion; elegance is found in spacing and type, not in shrunken targets. |
| "Lots of whitespace = minimalism" | A huge hero with two words and air is an incomplete page, not a minimal one (the documented pitfall). Minimalism removes the unnecessary; it never skips the necessary — and equal spacing everywhere flattens the hierarchy it was meant to serve. |
| "Minimal means less to audit" | The research says the opposite: minimalism is *the design language most likely to produce* these four failures, precisely because each failure makes the screenshot better. Fewer elements, same rigor per element. |

## Red Flags

Stop and reconsider if you see:

- **`#999`/`#a9a9a9`/`#aaa`/`#bbb` anywhere in the stylesheets** — failing rungs; re-plate from the measured ladder.
- **A form field whose only label is its placeholder** — the canonical 3.3.2 failure.
- **An icon-only button with no `aria-label`/sr-only text** — invisible to screen readers, untargetable by voice control (4.1.2).
- **Border-less controls "for cleanliness"** — the affordance is gone; restore the compliant border.
- **Sub-44px interactive targets** — elegance tax on motor control.
- **Hamburger-only primary navigation on desktop** — hidden, not minimal.
- **A hairline doing structural work** (separating or grouping content) at 1.48:1 — it must be a measured line or nothing.
- **Uniform spacing everywhere** — flattened hierarchy; vary the gaps so grouping is obvious.
- **Body text below 16px or lighter than 400 weight** — legibility regression sold as refinement.
- **Empty-page minimalism** — content missing rather than reduced; write the content first.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] Grey-ladder re-run: every text pair in both themes ≥ 4.5:1 (or ≥ 3:1 large/UI where intended); banned greys absent (grep).
- [ ] Label audit: every input has a visible, persistent label; hints persist; placeholders repeat hints only.
- [ ] Name audit: every icon-only control has an accessible name; tooltips appear on hover *and* keyboard focus.
- [ ] Floor audit: all targets ≥ 44px; control borders ≥ 3:1 UI; links underlined.
- [ ] Scale audit: spacing/type values all resolve to tokens (no one-off px).
- [ ] Tab test through nav, buttons, fields, icon buttons — one measured ring on every stop.
- [ ] Dark theme: muted/placeholder/borders re-measured (not inherited).
- [ ] Responsive: 320px keeps nav visible, labels intact; whitespace budget scales; nothing hides.
- [ ] `prefers-reduced-motion`, `prefers-contrast: more`, `forced-colors` each produce a correct state.
- [ ] No console errors / no failing tests / no lint errors (as applicable).

*(Not runnable in this session: screen-reader passes over placeholder naming behavior and OS-level contrast toggles — the W3C-documented behavior split, the sr-only pattern, and the measured ladder are the substitutes.)*

## See Also

- Related skill: `maximalism-ui` — the pendulum's other end (Venturi's "less is a bore" vs Mies's "less is more"); both share one discipline: a capped, measured token system under the style.
- Related skill: `skeuomorphism-ui` — the historical hinge: iOS 7's 2013 flattening (documented there) is what institutionalized web minimalism; its Nielsens critiques pair with this skill's contrast floor.
- Related skill: `bento-grid-ui` — bento is minimalism's structural cousin (grids, caps, "closed composition"); bento tiles most often sit on minimalist stages.
- Related skill: `spatial-ui` — Apple's other half: Rams-lineage restraint in *material*, spatial-computing depth in *arrangement*; Apple's flat-surface minimalism and its depth paradigm meet in visionOS.
- Reference doc: `examples/minimal.css` (tokens + field pattern + escapes), `examples/MinimalUI.tsx` (label/name-required components), `examples/index.html` (full demo: nav, hero, form, named icon buttons, dark/light).
