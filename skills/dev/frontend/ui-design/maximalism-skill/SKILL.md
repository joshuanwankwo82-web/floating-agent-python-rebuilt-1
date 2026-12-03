---
name: maximalism-ui
description: Implements Maximalism — "more is more" web design with curated clash palettes, layered pattern stages, oversized display typography, hard offset shadows, stickers, and marquees under WCAG 2.2.2 pause law. Use when asked for "maximalist", "more is more", "clashing colors", "memphis style", "bold chaotic design", or "anti-minimalist". Triggers on: "maximalism", "maximalist design", "pattern layering", "kinetic typography", "ticker/marquee". Do not use for task-completion flows, booking/support pages, forms, dashboards, or anything that must be scanned fast.
license: MIT
compatibility: Pure CSS (layered gradients, hard shadows, `animation-play-state` marquee, `mask-image` edges) — Baseline everywhere; the `-webkit-mask-image` prefix is still required for Safari. No frameworks, near-zero GPU cost (0-blur shadows). Vanilla engine + light-DOM Web Components ship in examples/ (universal framework ports).
metadata:
  version: "1.0.0"
  author: "Deep Research — Arena Agent"
  tags: [css, ui-design, maximalism, memphis, marquee, wcag-2-2-2, motion-accessibility]
  updated: "2026-12-01"
---

# Maximalism UI

## Overview

Maximalism is the deliberate counter-trend to everything else in this series: where glass, clay, and bento discipline the canvas, maximalism treats **abundance as a compositional strategy** — more pattern, more color, more type, arranged so the density itself is the effect. Its lineage is precise: ornament is ancient (Baroque, Rococo, Victorian), but maximalism as a self-aware position is the *reaction to modernism* — Robert Venturi's 1966 *Complexity and Contradiction in Architecture* answered Mies van der Rohe's "less is more" with **"less is a bore"**, the Milan-based Memphis Group (founded 1981 by Ettore Sottsass, named after the Bob Dylan song playing at their first meeting) gave the position actual objects, the cluttered late-90s web was its accidental ancestor, and the late-2010s revival — driven by Gen Z fatigue with curated grayscale feeds — is its current form (Gucci under Alessandro Michele since 2015; Adult Swim; The Outline; Spotify Wrapped). The doctrine that separates it from mess is **controlled chaos / "meaningful excess"**: one token system underneath (a *capped* clash palette — three accents plus two neutrals), clashing surfaces on top. And its accessibility law is unique in this series: not color (1.4.3) or camera motion (2.3.3) but **WCAG 2.2.2 Pause, Stop, Hide — Level A** — because maximalism's signature move, the marquee/ticker, is auto-moving content: it *requires* a real pause control (hover is explicitly not a mechanism — keyboard and touch users have none), an `aria-hidden` duplicate for the seam loop, and a reduced-motion *cut* (not a slowdown — a slower marquee is still a marquee). Text never sits naked on the noise: every string lives on a **measured plate** (this session: ink on yellow 10.38:1, white on pink 5.19:1, ink on blue 4.96:1; banned pairs white-on-yellow 1.66:1 and white-on-blue 3.48:1 for body). Success looks like: a page that is unmistakably loud *on purpose* — capped palette, rhythmic density, every word readable, every moving thing stoppable.

## When to Use

Use this skill when:

- A user asks for "maximalist", "more is more", "Memphis style", "clashing colors", "bold/chaotic design", "anti-minimalist", or shows a reference with layered patterns, mixed typefaces, and hard offset shadows.
- Building **fashion, music/event, culture/editorial covers, beauty, creative portfolios, festival sites, and brand campaigns** — contexts where personality *is* the product (the style guides converge here: fashion/art/lifestyle is maximalism's home turf).
- A brand explicitly wants to stand out "in crowded niches" with visually rich identity-driven pages (the Tuts+ framing).

Do NOT use this skill when:

- Visitors must **finish a task fast** — booking, support, checkout, forms (the style research is explicit: every extra pattern slows the eye; efficiency-focused tools are the declared anti-context).
- The page is a **dashboard, documentation, or data-heavy UI** — density of information plus density of decoration is double overload.
- The audience/context is **sensory-sensitive by default** (medical, crisis, government services) — maximalism is a loud room by design.
- Nobody can maintain the system — maximalism without a token cap decays into "a room nobody edited" within one design iteration.

## Verify With What the Project Has

- [ ] Read `package.json` — web fonts licensed for the display weights (900-class serif is the voice; system serif is the dependency-free fallback used in the examples).
- [ ] Check the brand palette — maximalism needs a *capped* clash: if the brand has > 3 accent hues, curate down or add neutrals; do not import the whole brand rainbow.
- [ ] Inventory existing motion — tickers, carousels, animated badges each owe a 2.2.2 control; check whether a site-level motion toggle already exists and extend it.
- [ ] Check content honesty: which strings are *decoration made of words* (ticker-legal) vs information users need (never in the marquee).
- [ ] Check the dark-scheme story — accent roles *swap* in dark (light accents darken, dark accents lighten); a light-only maximalist system will fail 1.4.3 on dark.
- [ ] Check performance budget: maximalist pages are paint-heavy (big type, layered backgrounds, many borders) — hard 0-blur shadows only, no animated blurs.

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Curated clash palette | Yes | 3 accents + 2 neutrals, with measured plate pairs | `#d4145a` / `#ffbe0b` / `#3a86ff` + paper `#fdf1e3` + ink `#251235` |
| Type pairing | Yes | Display face (900 weight, uppercase) + workhorse body | Georgia black caps + system sans |
| Motion inventory | Yes | Every auto-moving element + its pause plan | ticker → button; badges → interaction-only |
| Maximal moment map | Yes | Where the page is loud vs where it rests | hero + ticker loud; cards zone calm |
| Plate table | Yes | Measured text/background pairs per plate | see Quality Standards table |

**Prerequisites:**

- [ ] The word "no" applied once: which of the brand's colors did *not* make the cut (the cap is the design).
- [ ] A no-JS story: 2.2.2 has no CSS-only answer — no script, no motion (the `<noscript>` freeze guard).
- [ ] DevTools reduced-motion emulation for the cut test.

## Outputs

| Output | Format | Location |
|---|---|---|
| Clash tokens + pattern stage + plates + marquee machine + escapes | CSS | `maximalism-skill/examples/maximal.css` |
| Marquee + plate components with 2.2.2 control (optional) | React TSX (`MaximalMarquee`, `MaximalPlate`) | `maximalism-skill/examples/MaximalUI.tsx` |
| Standalone visual demo (hero, ticker with pause, plate cards, dark/light) | HTML (self-contained) | `maximalism-skill/examples/index.html` |
| Universal framework ports — vanilla engine + light-DOM Web Components | JS module (`maximal-ui.js`) | `maximalism-skill/examples/maximal-ui.js` |
| Usage decisions + measured plate table + 2.2.2 gate | This skill file | response / `SKILL.md` |

## Execution Protocol

1. **Step 1 — Curate the clash:** pick 3 accents + 2 neutrals. Measure the plate pairs *before* dressing anything (which accent carries white? which carries ink? which is banned as a text plate?). In this reference set: pink `#d4145a` carries white (5.19:1), yellow `#ffbe0b` carries ink (10.38:1, white banned at 1.66:1), blue `#3a86ff` takes ink text (4.96:1, white fails body at 3.48:1).
2. **Step 2 — Inventory motion:** every auto-moving element gets (a) a real, keyboard-operable pause control, (b) `:hover` + `:focus-within` pausing as conveniences, (c) a reduced-motion cut, (d) the no-JS freeze. Anything that can't carry that contract doesn't move.
3. **Step 3 — Build the stage:** layered CSS pattern field (dot grid + candy stripes at low alpha over the paper token). The stage is decoration only — no text sits directly on it except display headlines whose ink-on-paper pair is itself measured.
4. **Step 4 — Dress the type:** oversized 900-weight serif, uppercase, hard 0-blur clash shadows (`5px 5px 0 accent-a, 10px 10px 0 accent-b`); stickers rotated `±6°`-class with ink borders; everything else stays on plates.
5. **Step 5 — Wire the marquee:** two identical sets (gap-identical) on a `max-content` track, `translateX(-50%)` linear infinite; duplicate `aria-hidden`; pause via `animation-play-state` (never `animation: none` mid-session — it restarts the loop); button with `aria-pressed`.
6. **Step 6 — Verify:** run the 2.2.2 gate (button, focus-within, cut, no-JS), re-measure plates both themes, tab-test through the ticker (focus-within must stop it), confirm calm zones exist.

## Architecture / Design Principles

### Principle 1 — Abundance is composition: one system under the chaos

**The cap is the design; tokens make loudness repeatable:**

```css
:root {
  --max-pink: #d4145a;   /* DARK accent  — carries white 5.19:1 */
  --max-yellow: #ffbe0b; /* LIGHT accent — carries ink 10.38:1  */
  --max-blue: #3a86ff;   /* TRAP accent  — ink text 4.96:1 only */
  --max-paper: #fdf1e3;  /* neutral 1    */
  --max-ink: #251235;    /* neutral 2    */
}
```

Rationale: Venturi's argument was that *richness and ambiguity are legitimate design goals* — but every reference converges on the same caveat: done well it "reads as confident," done badly it's "a room nobody edited." The system that prevents the latter: capped palette, ONE border weight on every plate, ONE shadow grammar (hard 0-blur offsets, double: accent-a then accent-b), ONE press interaction (`+2/+2` hover, `+4/+4` active with shadow collapse). Memphis's own rule survives: "clash on purpose" — clashes between *surfaces*, never between a text and its own background.

### Principle 2 — Text lives on measured plates; the stage stays decoration

```css
.max-plate--pink   { background: var(--max-pink);   color: var(--max-paper); } /* 5.19:1 */
.max-plate--yellow { background: var(--max-yellow); color: var(--max-ink);  } /* 10.38:1 */
.max-plate--blue   { background: var(--max-blue);   color: var(--max-ink);  } /* 4.96:1 — NEVER white */
```

Rationale: maximalist color *combination* is the aesthetic, but 1.4.3 measures pairs, not vibes. The plate system lets decoration clash wildly while every string sits on a pair that was measured — light accents (yellow) carry ink text, dark accents (pink) carry white-class text, mid accents (this blue) are the trap: white passes large-text 3:1 (3.48:1) but fails body 4.5:1, so blue plates take ink. Banned pairs are written down and grepped for: white-on-yellow (1.66:1), white-on-blue body. Display headlines sit directly on the pattern field only because their *own* pair (ink `#251235` on paper `#fdf1e3`, 15.51:1) is measured — the clash shadows are decoration *behind* measured glyphs.

### Principle 3 — WCAG 2.2.2 (Level A): the pause button is the law, not a nicety

```css
/* hover + focus-within are conveniences; the BUTTON is the mechanism */
.max-marquee__viewport:hover .max-marquee__track,
.max-marquee__viewport:focus-within .max-marquee__track,
.max-marquee.is-paused .max-marquee__track { animation-play-state: paused; }

@media (prefers-reduced-motion: reduce) {          /* the CUT, not a slowdown */
  .max-marquee__track { animation: none; flex-wrap: wrap; width: 100%; }
  .max-marquee__set[aria-hidden="true"] { display: none; }
}
```

```html
<button type="button" class="max-btn" aria-pressed="false">Pause ticker</button>
```

Rationale: 2.2.2 requires a mechanism to pause/stop/hide any movement that starts automatically, runs > 5 s, and runs alongside other content — marquees, tickers, carousels are the canonical cases. The implementation contract (verified against a working reference): two identical sets on a `max-content` track translated exactly `-50%` so the loop seam is invisible; the duplicate set is `aria-hidden` (else screen readers read the list twice); pausing uses `animation-play-state` because `animation: none` restarts the loop from zero; `aria-pressed` makes the toggle announce as *a toggle in a known state* rather than two buttons; `:focus-within` pausing stops keyboard users from chasing moving targets; reduced motion is a **cut** (static wrapped row, duplicate hidden, edge masks removed) because the continuous drift is the harm, not the speed. And the doctrine that decides what *may* move: a marquee is **decoration made of words** — a logo strip, a house-words ticker — never a container for anything a visitor needs.

### Principle 4 — Focus and calm zones survive the noise

```css
/* ink ring + paper halo: measured on both ends of the palette
   (ink-vs-yellow 10.38:1, white-vs-ink 17.26:1) — one ring or the
   other clears 3:1 against ANY plate or pattern in the system. */
.max-stage :is(a, button):focus-visible {
  outline: 3px solid var(--max-ink);
  outline-offset: 2px;
  box-shadow: 0 0 0 6px var(--max-paper);
}
```

Rationale: on the loudest trend, focus indicators die silently against busy patterns (2.4.7) and low-contrast indicators (2.4.13 asks 3:1 for the focused state); the double ring — dark ring + paper halo — guarantees a measurable edge on any backdrop in the system. And loudness needs *rests*: the maximal-moment map (hero + ticker loud, card zone calm) is what makes the loud parts read as loud — density without rhythm is the "room nobody edited." Moving/auto-updating content also disproportionately pulls attention (ADHD, anxiety, post-concussion harm models in the 2.2.2 literature), which is why the calm-zone rule and the pause rule are the same rule at different scales.

## State Management / Data Handling

Maximalist state is one boolean per moving thing — `playing` — mirrored into CSS class, `aria-pressed`, and label.

```tsx
const [playing, setPlaying] = useState(!reducedMotion);
useEffect(() => { setPlaying(!reducedMotion); }, [reducedMotion]); // live mirror
// CSS does the actual pausing via .is-paused -> animation-play-state
```

**Rules:**

- The pause toggle drives **one** state that three things read: the class (pauses the track), `aria-pressed` (the announced state), and the visible label. Never derive them independently.
- `prefers-reduced-motion` is live state — flip the OS setting mid-session and the ticker must stop *and the button must say so* (pressed = true).
- The marquee's `items` are static, decorative strings — not live data; a ticker fed by polling is auto-updating content and needs the *full* 2.2.2 treatment including update-frequency control.
- No layout state, no position state: the seam loop is pure CSS; JS only owns the boolean.

## Quality Standards

### 2.2.2 gate (Level A — every moving thing, every time)

[ ] A visible, keyboard-operable pause control exists (hover/focus-within pausing present but *not counted*). [ ] Pausing uses `animation-play-state`, not `animation: none` mid-session. [ ] Duplicate set is `aria-hidden`. [ ] Reduced motion produces a static wrapped row with the duplicate hidden and masks off. [ ] No-JS freezes the motion (`<noscript>` guard). [ ] The control does not require hovering the moving element itself. [ ] Nothing users need lives inside the moving region.

### Plate contrast (SC 1.4.3 — measured, both themes)

This session's measured table (WCAG formula):

| Pair | Ratio | Verdict |
|---|---|---|
| ink `#251235` on paper `#fdf1e3` | **15.51:1** | AAA (stage headline pair) |
| white on ink plate | **17.26:1** | AAA |
| ink on yellow plate `#ffbe0b` | **10.38:1** | AAA |
| white on pink plate `#d4145a` | **5.19:1** | passes AA body |
| ink on blue plate `#3a86ff` | **4.96:1** | passes AA body |
| **white on yellow** | **1.66:1** | **banned pair** |
| **white on blue (body)** | **3.48:1** | **banned (large text only)** |
| dark: cream on stage `#1a0b2e` / panel `#241236` | **16.68 / 15.53:1** | AAA |
| dark: muted `#cbb9e0` on panel | **9.51:1** | AAA |
| dark: accents on panel (`#ff5c9d` / `#6f9dff` / `#ffbe0b`) | **5.98 / 6.54 / 10.39:1** | AA+ ✓ |
| dark: stage `#1a0b2e` on pink plate `#ff5c9d` | **6.43:1** | ✓ |
| dark: ink `#251235` on light-blue plate `#6f9dff` | **6.53:1** | ✓ (on-accent token) |
| **dark: cream on yellow** (the token-swap bug, caught pre-ship) | **1.49:1** | **banned — on-accent tokens exist for this** |
| **dark: cream on light-blue** (same bug class) | **2.38:1** | **banned** |

### System integrity (the "controlled chaos" gate)

Palette cap respected (3 accents + 2 neutrals); one border weight everywhere; one shadow grammar (0-blur, hard offsets); one press interaction; density has rhythm (maximal moment + calm zones); the seam loop has no twitch (sets gap-identical); patterns stay off text plates.

## Responsive / Compatibility / Portability

- Everything used is Baseline: layered `background` gradients, `text-shadow` with 0-blur offsets, `mask-image` (the one exception — `-webkit-mask-image` is still required for Safari and builders won't add it), `animation-play-state`, `aria-pressed`.
- Density budgets down: display type via `clamp()` (9 vw mid-point), shadows halve, plates stack single-column ≤ 760 px, ticker gap shrinks — the ticker itself can survive mobile *because* it's pauseable; if it can't carry the contract on a platform, freeze it there instead.
- Dark scheme is a **retune, not an inversion**: stage and panel swap to deep plum, and accent roles shift — pink lightens (`#ff5c9d`) with the *stage* color as its text (6.43:1), blue lightens (`#6f9dff`) but keeps dark ink text (6.53:1), yellow stays (10.39:1). The trap this skill guards against: `--max-ink` becomes cream in dark, and cream on yellow (1.49:1) or lightened blue (2.38:1) fails silently — yellow/blue surfaces therefore read dedicated `--max-on-yellow` / `--max-on-blue` tokens (`#251235`, valid in both themes) that never swap.
- Escape hatches: `prefers-reduced-motion` (the cut), `prefers-contrast: more` (patterns off, borders 4 px, shadows off), `forced-colors` (Canvas/CanvasText, shadows off, Highlight ring).
- Test at **320 px, 768 px, 1024 px, 1440 px** + reduced-motion emulation + no-JS load. Portability: tokens map to Tailwind arbitrary values; `MaximalMarquee`/`MaximalPlate` are prop→class mappers consistent with the series.

## Loading, Errors & Edge Cases

```html
<!-- 2.2.2 has no CSS-only answer: no JS = no pause control = no motion -->
<noscript>
  <style>
    .max-marquee__track { animation: none; flex-wrap: wrap; width: 100%; }
    .max-marquee__set[aria-hidden="true"] { display: none; }
  </style>
</noscript>
```

**Rules:** the static wrapped row is the fallback for *everything* — no JS, reduced motion, forced colors, and it's also the recommended *primary* presentation whenever the ticker items matter to users; a marquee whose items differ between copies will twitch once per cycle (the seam is only invisible when sets are identical down to the gap); missing/failed web fonts degrade to the system serif stack — never block on a display font; if a plate's measured pair can't be re-measured after a brand change, the plate doesn't ship.

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | CreaTech LAB-010 — An accessible marquee (pause + reduced motion) | https://www.crea-tech.uk/lab/accessible-marquee | **The 2.2.2 implementation anchor**: −50% seam trick, `width: max-content`, `aria-hidden` duplicate, `animation-play-state` vs `none`, `aria-pressed` toggle, reduced-motion cut, Safari mask prefix, "decoration made of words" doctrine | 2026-12-01 | Reputable (working reference, MIT) |
| 2 | Envato Tuts+ — The Maximalist Design Trend | https://webdesign.tutsplus.com/the-maximalist-design-trend-what-to-know-for-2024--cms-108482a | The trend definition: "meaningful excess", more-is-more, postmodern roots, Klimt/Kusama lineage, 90s-web reflection, real examples (excessocenus, consumer.haus, Full Rotation) | 2026-12-01 | Reputable |
| 3 | DisabilityWorld — WCAG 2.2.2 Pause, Stop, Hide | https://www.disabilityworld.org/toolkit/standards/wcag/2-2-2-pause-stop-hide/ | Requirements: >5s rule, pause button first focusable of the widget, common failures (carousels #1, tickers), ADHD/attention harm model | 2026-12-01 | Reputable |
| 4 | EqualWeb — SC 2.2.2 | https://www.equalweb.com/academy/standards/criterion-2-2-2.html | Detection table (manual scan, keyboard operable, accessible name), who it affects, fix list incl. hover/focus pause + reduced-motion | 2026-12-01 | Reputable (vendor) |
| 5 | Includia — Understanding SC 2.2.2 | https://includia.ai/guides/posts/sc-222/ | Normative deconstruction (movement clause vs auto-update clause), control must not "tie up the user", related-criteria table (2.2.1, 2.3.1 Three Flashes) | 2026-12-01 | Reputable |
| 6 | W3C — Understanding SC 2.2.2 Pause, Stop, Hide | https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html | The official criterion anchor (Level A; normative text verified through Refs 3–5 this session; page not fetched directly) | 2026-12-01 | Official |
| 7 | WebAIM WCAG 2 Checklist | https://webaim.org/resources/checklist/ | Checklist context for 2.2.2, 1.4.13 Content on Hover/Focus, 2.4.13 Focus Appearance (3:1 focused-state contrast) | 2026-12-01 | Official (WebAIM) |
| 8 | WBComDesigns — 30 Design Styles Explained | https://wbcomdesigns.com/design-styles/ | Venturi 1966 "less is a bore"; Gucci under Michele from 2015; Memphis 1981 origin; explicit when-not: task-fast pages (booking/support) | 2026-12-01 | Community |
| 9 | Vermeulen Design — The Revival of Maximalism | https://www.vermeulen-design.com/blog/revival-of-maximalism-in-graphic-design | Gen Z driver ("enough of curated feeds"), "controlled chaos" doctrine, Gucci/Adult Swim/The Outline examples, wild type-pairing survey | 2026-12-01 | Community (studio) |
| 10 | StyleKit — Maximalism UI Style, AI Prompts & Tokens | https://www.stylekit.top/en/styles/maximalism | Token dictionary this skill's trio derives from (`#d4145a`/`#ffbe0b`/`#3a86ff`), double-shadow grammar, press interaction (+2/+2 hover, +4/+4 active), type-scale mapping | 2026-12-01 | Community |
| 11 | Adorno — What Is Maximalism? | https://adorno.design/editorial/discover-maximalism-exploring-the-bold-and-diverse-art-movement/ | "Abundance as a compositional strategy"; maximalism postdates modernism as a *position*; Venturi foundation; Memphis as founding movement; the "room nobody edited" failure mode | 2026-12-01 | Reputable (gallery/editorial) |
| 12 | Maverick Frame — Postmodern Interior Design | https://maverickframe.com/blog/postmodern-interior-design/ | Memphis specifics: 1981, Sottsass, Bob Dylan song naming, 1987 breakup; "clash on purpose" rule; maximalist-vs-postmodern comparison table | 2026-12-01 | Community |
| 13 | Ecommerce Web Design — Maximalist Typography 2025 | https://ecommercewebdesign.agency/maximalist-typography-how-bold-fonts-are-shaping-2025-web-aesthetics/ | Oversized hero text (700+ weights), layered/3D type via text-shadow, mixing contrasting fonts, Spotify Wrapped as mass-market maximalism | 2026-12-01 | Community (agency) |
| 14 | Letterhanna (Medium) — Maximalism: More is More, Baby | https://medium.com/@letterhanna.design/maximalism-more-is-more-baby-f3e34ed63633 | Defining characteristics list (bold palettes, layering, mixed type, pattern-on-pattern, density), Baroque/Victorian/pop-art roots, Paula Scher, Y2K as maximalist | 2026-12-01 | Community (intro only; Medium) |
| 15 | Fantastic Web Designs — When Minimalism Meets Maximalism | https://fantasticwebdesigns.com/en/beautiful-web-design/when-minimalism-meets-maximalism-the-intriguing-dance-of-opposite-aesthetics-in-web-design.htm | Gucci/Versace brand case, the calm-structure/loud-content pairing argument (minimal shell lets maximal content shine), demographic tailoring caveats | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source. (Refs #1–#2 fetched this session; #6 is the official anchor whose requirements are verified through fetched/searched secondary sources — marked as such. #14 used intro-only content.)

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/maximal.css` | `L28–L60` | `:root` + dark scheme | Token block — the capped clash trio + neutrals + on-accent tokens (the dark-swap guard), shadow grammar, plate ratios annotated |
| 2 | `examples/maximal.css` | `L61–L98` | `.max-stage` + `.max-display` | **Reuse as-is** — layered pattern field (dots + stripes), oversized serif with clash shadows |
| 3 | `examples/maximal.css` | `L100–L131` | `.max-plate` + press + `.max-sticker` | **Reuse as-is** — measured plates (pink/yellow/blue), the +2/+2→+4/+4 press, rotated sticker |
| 4 | `examples/maximal.css` | `L136–L172` | marquee machine | **Reuse as-is** — viewport + mask edges, max-content track, identical sets, `-50%` keyframes, play-state pause rules |
| 5 | `examples/maximal.css` | `L174–L196` | `.max-btn` + focus double ring | **Reuse as-is** — 44px-class button, ink ring + paper halo focus |
| 6 | `examples/maximal.css` | `L198–L225` | escape hatches | **Reuse as-is** — reduced-motion CUT, prefers-contrast, forced-colors |
| 7 | `examples/maximal.css` | `L227–L231` | responsive | **Adapt** — density budget at ≤ 760px |
| 8 | `examples/MaximalUI.tsx` | `L23–L42` | `MaximalMarqueeProps` + `usePrefersReducedMotion` | **Adapt** — props contract (decorative items only) + live motion-preference hook |
| 9 | `examples/MaximalUI.tsx` | `L44–L85` | `MaximalMarquee` | **Adapt** — the seam renderer + `aria-pressed` pause button, reduced-motion mirror |
| 10 | `examples/MaximalUI.tsx` | `L87–L133` | `MaximalPlate` + usage doc | **Adapt** — variant map (pink/yellow/blue) + the banned-pairs usage comment |
| 11 | `examples/index.html` | `L21–L62` | display + sticker + marquee CSS | **Do not copy — pattern only** — values inlined for dependency-free demo |
| 12 | `examples/index.html` | `L64–L92` | buttons + plates | **Adapt** — hard-shadow press + the three measured plate variants |
| 13 | `examples/index.html` | `L120–L139` | escape hatches | **Adapt** — the cut, contrast, forced-colors blocks |
| 14 | `examples/index.html` | `L160–L202` | ticker + cards markup | **Adapt** — `aria-hidden` seam copy, pause button, plate cards |
| 15 | `examples/index.html` | `L203–L234` | noscript guard + 2.2.2 script | **Adapt** — no-JS freeze + `aria-pressed` toggle mirroring reduced motion |

| 16 | `examples/maximal-ui.js` | `L13–L131` | createMaxMarquee + createMaxPlate / MaxMarqueeElement + MaxPlateElement | **Adapt** — vanilla engine + light-DOM Web Components (universal framework ports) |
**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

```css
/* The exact pattern to follow (maximal.css L133–L172 + L202–L209) — Reuse as-is */
.max-marquee__track {
  display: flex;
  gap: 2.5rem;                        /* track gap MUST equal set gap */
  width: max-content;                 /* without it, -50% is not one copy */
  animation: max-marquee var(--max-marquee-speed) linear infinite;
}
@keyframes max-marquee { to { transform: translateX(-50%); } }
.max-marquee.is-paused .max-marquee__track { animation-play-state: paused; }

@media (prefers-reduced-motion: reduce) {  /* the CUT, not a slowdown */
  .max-marquee__track { animation: none; flex-wrap: wrap; width: 100%; }
  .max-marquee__set[aria-hidden="true"] { display: none; }
}
```

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `read_file` / `grep` | Read-only | Audit motion inventory, banned-pair grep, palette-cap check |
| `write_file` | Write | Create/extend `maximal.css`, components, demo |
| `bash` (python) | Execute | Plate-pair contrast scripts (both themes); seam audits; **must never** delete files, install packages, or touch anything outside the skill folder |
| Keyboard (manual tab test) | External | Tab into the ticker: `:focus-within` must stop it; operate the pause button |
| DevTools Rendering panel | External UI | Emulate `prefers-reduced-motion` (the cut test) |
| `fetch_page` / `web_search` | Network (agent) | Re-verify 2.2.2 requirements and trend sources before citing |

**Never:** ship auto-motion without a keyboard-operable pause control; use hover as the only pause mechanism; slow instead of cut under reduced motion; leave the duplicate set visible to screen readers; put white text on yellow or body white on blue; let text sit naked on the pattern field (display headlines excepted — their pair is measured); exceed the palette cap.

## Guardrails & Constraints

- **Hard rule 1 — 2.2.2 is Level A:** every auto-moving/blinking/scrolling element > 5 s carries a visible, keyboard-operable pause control; hover and focus-within are conveniences, never the mechanism.
- **Hard rule 2 — Reduced motion is a cut:** static wrapped row, duplicate hidden, masks off — never a slowed marquee.
- **Hard rule 3 — No JS, no motion:** the `<noscript>` freeze guard ships with every ticker (a control that can't exist means the motion can't either).
- **Hard rule 4 — Every string on a measured plate:** the plate table is measured per theme before shipping; display headlines may sit on the pattern field only because their own pair is measured.
- **Hard rule 5 — Banned pairs are written and grepped:** white-on-yellow (1.66:1), white-on-blue body (3.48:1) — plus whatever the project's own plate script adds.
- **Hard rule 6 — The palette is capped:** 3 accents + 2 neutrals; one border weight, one shadow grammar, one press interaction — chaos is curated.
- **Hard rule 7 — The seam must be silent:** identical sets down to the gap; duplicate `aria-hidden`; `animation-play-state` for pausing.
- **Hard rule 8 — Calm zones are part of the composition:** maximal moment + resting zones; the moving region contains only decoration made of words, never information a visitor needs.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "It pauses on hover — that's good enough" | 2.2.2 explicitly requires a *mechanism*; hover is not one — keyboard users have no pointer and touch has no hover. The pause button is the part almost every marquee on the web is missing, and it's the part that is actually required. |
| "For reduced motion I'll just slow the ticker down" | Wrong instinct, verified: a slower marquee is still a marquee — the continuous horizontal drift is the vestibular harm regardless of speed. Reduced motion is a cut to a static wrapped row, duplicate hidden. |
| "The duplicate copy is harmless" | Without `aria-hidden`, a screen reader reads the entire list twice with no explanation. One attribute fixes it; the `[aria-hidden]` selector even targets it for the static fallback. |
| "Clashing text colors ARE the aesthetic" | Clashing *surfaces* are the aesthetic; a text/ground pair is still measured by 1.4.3. White on yellow measures 1.66:1 — invisible, not bold. The plate system keeps the clash and loses the failures. |
| "Accessibility will kill the vibe" | The vibe lives in decoration (patterns, shadows, stickers, type drama) — none of which is touched by the plate rules. The 2.2.2 button is one yellow pill. Measured maximalism is still unmistakably maximalist. |
| "Wall-to-wall loudness everywhere = commitment" | Density without rhythm is the documented failure mode ("a room nobody edited"). Loud reads as loud only next to calm: maximal moment + resting zones is composition, and it doubles as the sensory-fatigue control. |
| "The ticker can carry our announcements" | Moving text is harder to read, harder to click, impossible to scan — a marquee is decoration made of words (logo strips, house words). Anything a visitor needs goes in a static row. |

## Red Flags

Stop and reconsider if you see:

- **A ticker/carousel with no pause button** — the single most common 2.2.2 audit failure; ship the control or freeze the motion.
- **Pausing implemented as `animation: none` on toggle** — the loop restarts from zero on resume; use `animation-play-state`.
- **White on yellow anywhere, or white body on blue** — banned pairs (1.66:1 / 3.48:1); re-plate the text.
- **Two marquee copies with different gaps/padding** — the seam twitches every cycle; make the sets identical.
- **More than 3 accent hues** — the cap is gone and the page is drifting toward the unedited room; curate.
- **Naked body text on the pattern field** — text belongs on plates; only measured display pairs touch the stage.
- **Everything loud, nowhere to rest** — no calm zone means no composition; add rests.
- **Information users need inside the moving region** — links, prices, deadlines in a ticker; move them to a static row.
- **Animated blurred shadows or glow everywhere** — 0-blur hard offsets only; animated blurs are paint killers and motion risks.
- **Dark theme reusing light-theme accent roles** — accents retune in dark (pink lightens, takes dark text); measure both themes.

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] 2.2.2 gate: pause button visible, keyboard-operable, correctly labeled with `aria-pressed`; hover AND `:focus-within` both pause; `animation-play-state` used; duplicate `aria-hidden`.
- [ ] Reduced-motion emulation: static wrapped row, duplicate hidden, masks off, button state mirrored.
- [ ] No-JS load: ticker frozen by the `<noscript>` guard; page fully readable.
- [ ] Plate audit: re-measure every text pair in both themes; banned-pair grep clean.
- [ ] Focus test: tab through ticker, cards, buttons on the loudest backdrop — ink ring + halo visible everywhere.
- [ ] Seam check: watch one full loop — no twitch at the wrap point.
- [ ] System audit: palette cap, one border weight, one shadow grammar, calm zones present.
- [ ] Responsive: 320 px plates stack, display type clamps, ticker still pauseable.
- [ ] Reference check: every URL verified, every code ref exists at the stated lines.

*(Not runnable in this session: screen-reader passes over the ticker and OS-level reduce-motion toggles — the aria-pressed contract, the `aria-hidden` duplicate, and DevTools emulation are the substitutes.)*

## See Also

- Related skill: `spatial-ui` — the motion-law sibling: spatial's parallax answers to **2.3.3** (AAA, disable interaction-triggered motion), maximalism's marquee answers to **2.2.2** (Level A, provide a pause control); the two criteria and their gates must not be confused.
- Related skill: `bento-grid-ui` — maximalism's opposite number on density: bento disciplines the canvas maximalism fills; both share the "closed composition" doctrine.
- Related skill: `glassmorphism-ui` — maximalist pages occasionally host glass plates; its measured text-over-translucency scrim rules apply unchanged to maximalist imagery.
- Related skill: `neumorphism-ui` — the other "reaction" trend in the series (soft-UI vs loud-UI); its contrast-failure case study is the cautionary version of this skill's plate table.
- Related skill: `skeuomorphism-ui` — shares maximalism's ornament-first instinct; its behavior-completeness doctrine (look implies behavior) extends naturally to maximalist controls.
- Reference doc: `examples/maximal.css` (clash tokens + marquee machine + escapes), `examples/MaximalUI.tsx` (2.2.2-compliant marquee + plates), `examples/index.html` (full demo with ticker, cards, dark/light).
