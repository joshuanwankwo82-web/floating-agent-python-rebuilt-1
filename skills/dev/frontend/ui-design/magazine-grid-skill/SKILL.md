---
name: magazine-grid
description: Build magazine/editorial-grid UI — 12-column front pages with named areas, subgrid-aligned card bands, drop caps, straddling pull quotes, sticky rails, and print-bred typography with measured contrast and a DOM-order reading guard. Use when [publication front pages, editorial features, long-form reading layouts, news/blog homepages]. Triggers on: "magazine layout", "editorial grid", "newspaper front page", "magazine grid", "pull quote", "drop cap", "broadsheet". Do not use for [dashboards, app chrome, product cards without prose — use bento-grid; single centered essay without grid interplay].
license: MIT
compatibility: Any modern browser (CSS Grid + template areas; subgrid progressively enhanced); React 18+ for the TSX port; zero-dependency vanilla JS + Web Components port; Node (for `node --check`)
metadata:
  version: "1.0.0"
  author: "Arena Agent Series"
  tags: [magazine-grid, editorial, typography, css-grid, subgrid, pull-quote, accessibility]
  updated: "2026-12-01"
---

# Magazine / Editorial Grid

## Overview

This skill rebuilds the printed magazine front page on the web: a 12-column grid with named template areas (asymmetric lead + rail + straddling quote + subgrid-aligned band), print-bred typography (66ch measure, drop caps, kickers, decks, hairlines), and the two laws that make it honest: **DOM order is reading order** (grid placement moves pixels, never meaning) and **the measure law** (body copy caps at 66ch; WCAG 1.4.8's AAA ceiling is 80). Success: a front page that reads front-page-first with CSS disabled, aligns card rows to the pixel via subgrid, passes contrast including captions over artwork (the caption-plate law), and serializes back to a single column when printed.

## When to Use

Use this skill when:

- "Publication front page / magazine homepage" — lead story, secondaries, rail of picks, band of shorts
- "Editorial feature layout" — pull quotes at grid intersections, drop caps, asymmetric spreads
- "News/blog homepage with real hierarchy" — kickers, decks, bylines, hairline separators
- "Make it feel like print" — the warm-paper, one-accent, serif-display vocabulary

Do NOT use this skill when:

- The page is a dashboard or dense data view — use `bento-grid` (its DOM-order doctrine is the same; its cells are cards, not stories)
- The content is one centered essay with no grid interplay — a single measured column beats a grid pretending
- The user wants app chrome / SaaS marketing shells — editorial grammar (kickers, folios, rules) reads wrong on tool UIs

## Verify With What the Project Has

- [ ] Read existing type tokens: does the project carry a serif display face or a Georgia-class stack? Reuse it before adding one
- [ ] Check for an existing 12-column utility (Tailwind `grid-cols-12`, CSS `--grid-cols`) — extend its template areas rather than forking a second grid
- [ ] Check `prefers-color-scheme` handling: this recipe ships paper + soot modes; don't fork the project's scheme system
- [ ] Check the heading hierarchy the page already uses — stories must slot under the page's real h1/h2 without skipping levels

## Inputs & Prerequisites

| Input | Required? | Format | Example |
|---|---|---|---|
| Stories | Yes | list of {kicker, headline, deck, byline, body?} | lead + 2 secondaries + 4 shorts |
| Rail items | No | list of {title, href} | 3–6 numbered picks |
| Pull quote | No | real text from an article + attribution | `"Density and height…"` |
| Grid map | No | named-area string | `lead/picks/quote/s1/s2/band` |
| Scheme | No | enum | `paper` (default), `soot` |

**Prerequisites:**

- [ ] Modern browser targets (template areas universal; subgrid gated behind `@supports`)
- [ ] Contrast-measurement step available (WCAG relative luminance math — a 20-line script)
- [ ] No dependency required for the vanilla port; React 18+ for `MagazineGrid.tsx`

## Outputs

| Output | Format | Location |
|---|---|---|
| Token + layout + typographic stylesheet | CSS | `examples/magazine-grid.css` |
| React components | TSX | `examples/MagazineGrid.tsx` |
| Universal JS port (+ reading-order guard) | JS (vanilla + Web Components) | `examples/magazine-grid.js` |
| Master visual demo | HTML (self-contained) | `examples/index.html` |
| Corpus research copy | TSX | `research/infinite-masonry.tsx` |
| Skill document | Markdown | `SKILL.md` |

## Execution Protocol

1. **Step 1 — Fix the vocabulary before the grid:** choose display serif + utility sans, the 1.2–1.333 editorial type scale, and the measure tokens (66ch body / 44ch multi-column). Measure the palette: ink, muted, caption, one accent on paper; repeat for the dark scheme. This skill's measurements: paper `#fbfaf7` → ink 16.97:1, muted 7.31:1, caption 9.83:1, accent red `#b42318` 6.30:1 (white-on 6.57:1); soot `#161310` → ink 15.05:1, accent `#f87171` 6.69:1, focus amber `#e0b45c` 9.56:1.
2. **Step 2 — Draw the front grid as a string:** write `grid-template-areas` first — lead 8 cols × 2 rows, rail 4 cols × 3 rows, quote straddling cols 1–4 of band two, s1/s2 filling, full-width band for the subgrid four-up. Collapse to a single 6-column stack at 60rem. The design is visible in the code (NYT practice).
3. **Step 3 — Fill stories in READING order:** lead → quote → secondaries → band → rail in the DOM; assign `data-mag-area` for visual placement only. Run the reading-order guard (`checkReadingOrder`) — it warns when grid placement would scramble the screen-reader order.
4. **Step 4 — Verify:** run the Verification checklist (syntax, worst-spot contrast incl. captions on art, measure audit, refs).

## Architecture / Design Principles

### 1. DOM order is reading order (the placement law)

`grid-template-areas` re-maps the VISUAL page; the DOM stays the reading order. Render lead → quote → secondaries → band → rail, and let CSS place them — screen readers, copy-paste, and no-CSS rendering all follow the DOM:

```css
/* Good: markup order = reading order; the grid only places */
.mag-lead  { grid-area: lead; }    /* DOM position 1 */
.mag-quote { grid-area: quote; }   /* DOM position 2 */
```

Avoid absolute positioning or `order:` to achieve the spread — both mutate the a11y tree or fight the source. The JS port ships a guard (`checkReadingOrder`) that warns when areas invert the reading bands.

### 2. The measure law (66ch; 40–50 CPL in columns)

Body copy never runs full-bleed: single column caps at **66ch** (the classical ideal; WCAG 1.4.8 AAA hard-caps at 80 characters), multi-column bands at **44ch** per column. Line height scales with measure (≈ +0.1 per +10 CPL above 65):

```css
.mag-body-text { max-width: 66ch; }                    /* single column  */
.mag-columns   { column-count: 3; column-gap: 2rem; }  /* each ≈ 44 CPL  */
```

### 3. The caption-plate law (paper 0.90 over art — measured)

Captions over artwork sit on a **paper plate at 0.90 alpha**, riding up over the image: measured ink 14.37–14.56:1 over the vivid stops. The obvious alternative FAILS: an ink scrim over art leaves dark text at 1.05–1.09:1 — invisible. Light plate, dark text; never dark scrim + dark text.

### 4. Subgrid aligns the band (the 1962 compound-grid trick, one line)

Four cards in a band join the band's row grid so art/headline/deck/meta baselines align across the row — the thing floats could never do:

```css
.mag-band { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.mag-card { display: grid; grid-template-rows: auto auto 1fr auto; }
@supports (grid-template-rows: subgrid) {
  .mag-band { grid-template-rows: repeat(4, auto); }
  .mag-card { grid-row: span 4; grid-template-rows: subgrid; }  /* aligned */
}
```

### 5. White space is structure; asymmetry is the grammar

No 3-equal-columns. The lead owns 8 columns and 2 rows; the rail owns 4 and spans 3; a pull quote straddles the next band's first four columns. Pull quotes quote REAL article text, run 1.5–2× body, sit at grid intersections, and appear one per ~800–1000 words — fabricated teaser copy and giant decorative quotation marks are the tells of template filler.

### 6. Print is a first-class escape, not an afterthought

`@media print` serializes the grid back to a broadsheet: `display: block`, rail/nav hidden, pure black on white. The grid was born on paper — the reverse path should be trivial.

## State Management / Data Handling

```tsx
// Stories are data; the grid map is CSS. The component never positions.
export function Story({ magArea, kicker, headline, deck, byline, children, ...rest }: StoryProps) {
  return (
    <article className={`mag-story mag-${magArea}`} {...rest}>
      <p className="mag-kicker">{kicker}</p>
      <h3 className="mag-headline">{headline}</h3>
      {deck ? <p className="mag-deck">{deck}</p> : null}
      {byline ? <p className="mag-byline">By <b>{byline}</b></p> : null}
      {children}
    </article>
  );
}
```

**Rules:**

- The grid map lives in CSS (`grid-template-areas`); components receive `magArea` and emit a class — layout changes are CSS edits, not component rewrites
- The reading-order guard is a pure function over the DOM (`data-mag-area` sequence) — run it in dev, in CI, or on init; it never mutates markup
- Pull quotes are `figure > blockquote > figcaption` — quote and attribution are one accessible unit
- No client state exists: the front page is CSS-only until the guard runs (CodeFronts' whole-front-page-with-no-JS pattern)

## Quality Standards

### Measured contrast

| Token | Light (paper `#fbfaf7`) | Dark (soot `#161310`) | Note |
|---|---|---|---|
| Ink | `#1a1815` — 16.97:1 | `#ece7e0` — 15.05:1 | body, headlines |
| Muted | `#57534e` — 7.31:1 | `#a8a29e` — 7.34:1 | decks, meta |
| Caption | `#45403a` — 9.83:1 | `#b3aca2` | captions pass too |
| Accent | `#b42318` — 6.30:1 (white-on 6.57:1) | `#f87171` — 6.69:1 | kickers, links, focus ring |
| Focus | accent (6.30 ≥ 3:1) | `#e0b45c` — 9.56:1 | 3px ring |
| Caption plate | paper 0.90 over art → 14.37–14.56:1 | soot 0.90 | the plate law |

### Typographic quality gates

- Body 16px+ in rem; line-height ≥ 1.5 (WCAG 1.4.12 text-spacing override must survive — no fixed heights on text)
- Headlines 1.05–1.15 leading, −0.02em tracking; decks 1.22rem muted
- Drop cap: float fallback first, `initial-letter: 3 3` behind `@supports (initial-letter: 3)` — never a hero `<span>` hack
- Subheads every 3–5 paragraphs in long pieces; captions describe image content with credits

Verification method: run the luminance script on every pair including the caption plate over the VIVIDEST art stop; audit `max-width` on every prose block (no block may exceed 80ch); resize to 320px — reflow must hold (WCAG 1.4.10).

## Responsive / Compatibility / Portability

- Test at: 320px, 768px, 1024px, 1440px; paper AND soot schemes; Safari/Firefox/Chrome (subgrid: gate it — without it the band still renders, just without cross-card row alignment)
- ≤ 60rem: the front collapses to a 6-column single stack (lead → quote → s1 → s2 → band → picks); the rail becomes a scroll-snap strip (`grid-auto-flow: column`, `scroll-snap-type: x mandatory`)
- ≤ 40rem: band drops to one column; masthead wraps; measure reduces naturally with the viewport — never force a minimum or horizontal scroll
- Print: single column, black on white, rail/nav hidden
- Portability: the JS port is light-DOM (no shadow root) so the page stylesheet styles the components; `window.MagazineGrid` exposes the guard and builders

## Loading, Errors & Edge Cases

```js
// No JS: the whole front page renders — the layout is CSS-only. The guard is a dev tool.
var problems = window.MagazineGrid.checkReadingOrder(frontEl);
// [] → PASS; strings → console.warn('[magazine-grid] …') with the fix to make
```

- Missing subgrid: cards fall back to their own internal `grid-template-rows`; baselines unalign but nothing breaks
- Missing stories (empty band/rail): areas stay empty — grid gaps collapse cleanly; never ship placeholder lorem as a story
- Very long headlines: `line-height 1.08` + `letter-spacing −0.02em` holds to 3 lines; beyond that, edit the copy (editors, not CSS, fix heads)
- Forced colors: heavy rules and plates map to `CanvasText`/`Canvas`; art panels get a visible border
- Text-spacing overrides (WCAG 1.4.12): no fixed heights anywhere — the grid uses `auto` rows for text zones

## URL References

| # | Title | URL | Purpose | Accessed | Reliability |
|---|---|---|---|---|---|
| 1 | Editorial Grid / Magazine (DESIGN.md) | https://designmd.app/library/editorial-grid-magazine/ | History + recipe canon: Brodovitch/Brody, floats era, CSS Grid 2017-18, Bloomberg/NYT proof; "no 3-equal-columns"; 72ch body, 1280px shell | 2026-12-01 | Community |
| 2 | CSS Grid for Designers (NYT Open) | https://open.nytimes.com/css-grid-for-designers-f74a883b98f5 | The design-is-visible-in-code practice: grid-template-areas across breakpoints, real NYT CMS usage | 2026-12-01 | Reputable |
| 3 | Bloomberg Businessweek's design misfits (AIGA Eye on Design) | https://eyeondesign.aiga.org/how-a-band-of-design-misfits-brought-anti-aesthetics-to-bloomberg-businessweek/ | The Swiss-grid business magazine lineage; "What Is Code?" web features | 2026-12-01 | Reputable |
| 4 | Swiss Grid Web Design 2026 (Digital Heroes) | https://digitalheroes.co.in/styles/swiss-grid/ | Müller-Brockmann method → 12-col/8pt web; NYT as canonical specimen (Cheltenham + Franklin); when grid discipline backfires | 2026-12-01 | Community |
| 5 | Inspired Design Decisions: Pressing Matters (Smashing) | https://www.smashingmagazine.com/2019/07/inspired-design-decisions-pressing-matters/ | Compound grids (2+3 columns), Gerstner's Capital 1962 mobile grid, facing images that slow reading | 2026-12-01 | Reputable |
| 6 | Editorial Magazine Homepage (CodeFronts) | https://codefronts.com/layouts/css-blog-layouts/editorial-magazine-homepage/ | THE no-JS front-page recipe: lead + subgrid four-up + sticky/snap picks rail + container query | 2026-12-01 | Community |
| 7 | Grid Magazine Layout (CodePen, thecodingaviator) | https://codepen.io/thecodingaviator/pen/BbMLQM | Full spread as one named-area string — the template-areas-as-design artifact | 2026-12-01 | Community |
| 8 | Travel Magazine Grid (Kition) | https://kition.ai/showcase/html/travel-magazine-grid | 12-col lead-spanning-2-rows + sidebar areas; masthead bar + kickers anatomy | 2026-12-01 | Community |
| 9 | An early look at CSS Grid in production (Servorien) | https://servorien.com/blog/css-grid-early-look/ | The 2017 magazine-homepage use case that sold Grid: feature spanning 2×2, areas over float math | 2026-12-01 | Community |
| 10 | Editorial Typography (TypographyMaster) | https://www.typographymaster.com/guide/editorial-typography | Pull-quote canon (real text, 1.5–2×, one per 800–1000 words, no giant quote marks); drop caps; editorial checklist | 2026-12-01 | Community |
| 11 | Typography Handbook | https://typographyhandbook.com/ | Measure 45–75 CPL (66 ideal), multi-column 40–50, leading +0.1 per +10 CPL, baseline grid discipline | 2026-12-01 | Reputable |
| 12 | Legibility and Readability in Typographic Design (Vanseo) | https://vanseodesign.com/web-design/legible-readable-typography/ | Legibility vs readability; leading ≥ 25–30% over size (50% online); paragraph conventions | 2026-12-01 | Reputable |
| 13 | Web Typography Best Practices (FF2 Designs) | https://www.ff2d.com/web-typography-best-practices-10-rules-for-readable-and-accessible-text-on-screens/ | WCAG numbers: 1.4.8 AAA 80-char cap, 1.4.12 text spacing, 1.4.10 reflow @320px, scale 1.2–1.333 editorial | 2026-12-01 | Community |
| 14 | Baseline grid generator — column and modular (Grid Maker Pro) | https://gridmakerpro.com/for/typographers/ | The four-grid family (baseline/column/modular/8pt) and measure-to-page method | 2026-12-01 | Community |
| 15 | InfiniteMasonry (starc007/ui-components, raw) | https://raw.githubusercontent.com/starc007/ui-components/main/components/motion/infinite-masonry.tsx | Corpus feed pattern: virtualized lanes, prefetch-at-3-from-end, aria-busy + polite live announcements, reduced-motion-gated reveal | 2026-12-01 | Community |

**URL rules:**

- Only cite URLs you have actually verified (fetched or searched) this session.
- Never invent, guess, or "complete" a URL from memory.
- Prefer official docs > reputable community > blogs. Mark reliability honestly.
- If a URL fails or is paywalled, say so — do not silently substitute another source.

## Code References

| # | File | Lines | Symbol / Function | Purpose |
|---|---|---|---|---|
| 1 | `examples/magazine-grid.css` | `L20–L38` | `:root` tokens | Measured paper palette + measure tokens (66ch/44ch) + 8pt metric — **Adapt** |
| 2 | `examples/magazine-grid.css` | `L40–L50` | soot scheme | Dark-mode token swap: ink 15.05, accent 6.69, focus amber — **Reuse as-is** |
| 3 | `examples/magazine-grid.css` | `L53–L101` | page + masthead + nav | Heavy masthead bar, issue line, section nav — **Adapt** |
| 4 | `examples/magazine-grid.css` | `L106–L136` | `.mag-front` | THE named-area front grid + 6-column collapse — **Reuse as-is** |
| 5 | `examples/magazine-grid.css` | `L140–L174` | story anatomy | Kicker/headline/deck/byline hierarchy with hairline — **Reuse as-is** |
| 6 | `examples/magazine-grid.css` | `L177–L189` | measure law | 66ch body + 3-column 44 CPL band with column rules — **Reuse as-is** |
| 7 | `examples/magazine-grid.css` | `L192–L205` | drop cap | Float fallback → `initial-letter: 3 3` behind @supports — **Reuse as-is** |
| 8 | `examples/magazine-grid.css` | `L207–L228` | pull quote | Straddling figure/blockquote/figcaption unit — **Reuse as-is** |
| 9 | `examples/magazine-grid.css` | `L230–L252` | figure + plate | Art panel + THE caption-plate law (paper 0.90, rides up −28px) — **Reuse as-is** |
| 10 | `examples/magazine-grid.css` | `L254–L292` | rail | Sticky picks desktop + scroll-snap strip phone — **Reuse as-is** |
| 11 | `examples/magazine-grid.css` | `L294–L314` | subgrid band | Four-up pixel-aligned via `grid-row: span 4` + subgrid — **Reuse as-is** |
| 12 | `examples/magazine-grid.css` | `L317–L333` | focus + colophon | Accent focus ring + heavy-rule footer — **Adapt** |
| 13 | `examples/magazine-grid.css` | `L335–L352` | escapes + print | Forced-colors mapping, reduced-motion kill, print serialization — **Reuse as-is** |
| 14 | `examples/MagazineGrid.tsx` | `L1–L22` | `MagazineFront` | Grid container; placement law documented in header — **Adapt** |
| 15 | `examples/MagazineGrid.tsx` | `L24–L52` | `Story` | Story anatomy component: kicker→headline→deck→byline — **Reuse as-is** |
| 16 | `examples/MagazineGrid.tsx` | `L54–L61` | `FeatureStory` | Lead variant + drop-cap usage note — **Adapt** |
| 17 | `examples/MagazineGrid.tsx` | `L63–L82` | `PullQuote` | figure > blockquote > figcaption accessible unit — **Reuse as-is** |
| 18 | `examples/MagazineGrid.tsx` | `L84–L97` | `MagazineFigure` | Art + caption-plate law in component form — **Reuse as-is** |
| 19 | `examples/MagazineGrid.tsx` | `L99–L123` | `PicksRail` | nav > ol > li semantics; CSS owns sticky/snap — **Reuse as-is** |
| 20 | `examples/MagazineGrid.tsx` | `L125–L135` | usage doc | Composition order = reading order example — **Reference** |
| 21 | `examples/magazine-grid.js` | `L1–L11` | header | API surface + "content never moves into decoration" contract — **Reference** |
| 22 | `examples/magazine-grid.js` | `L13–L46` | `checkReadingOrder` | THE reading-order guard: warns on inverted/unknown areas — **Reuse as-is** |
| 23 | `examples/magazine-grid.js` | `L53–L64` | `createMagazineFront` + `initMagazine` | Class-only enhancement + `[data-magazine-front]` auto-init — **Reuse as-is** |
| 24 | `examples/magazine-grid.js` | `L66–L110` | Web Components + exports | `<magazine-front>/<mag-story>/<mag-pullquote>/<mag-picks>` + `window.MagazineGrid` — **Reuse as-is** |
| 25 | `examples/index.html` | `L7–L135` | inline stylesheet | Condensed full recipe, self-contained — **Reference** |
| 26 | `examples/index.html` | `L137–L268` | markup + driver | The Ledger front page in reading order + guard console check — **Reference** |

**Code rules:**

- Always give a repo-relative path + line range + symbol name.
- Include a minimal snippet (≤ 30 lines) showing the exact pattern to follow.
- Mark each snippet as **Reuse as-is**, **Adapt**, or **Do not copy — pattern only**.

The pattern to reuse as-is (`examples/magazine-grid.js` L22–L46, compressed):

```js
export function checkReadingOrder(frontEl) {
  const stories = frontEl.querySelectorAll('[data-mag-area]');
  const order = Array.from(stories).map((el) => el.dataset.magArea);
  const problems = [];
  if (order[0] !== 'lead') {
    problems.push('Screen readers follow the DOM, not the grid — reorder the markup.');
  }
  let lastIdx = -1;
  for (const area of order) {
    const idx = AREA_ORDER.indexOf(area);
    if (idx === -1) problems.push('Unknown area "' + area + '".');
    else if (idx < lastIdx) problems.push('"' + area + '" inverts the reading band order.');
    else lastIdx = idx;
  }
  for (const p of problems) console.warn('[magazine-grid] ' + p);
  return problems;
}
```

Corpus source on disk (`research/infinite-masonry.tsx`, 400L — **Do not copy, pattern only**: virtualized feed with lanes, `prefetch` at 3-from-end, `aria-busy` + polite live "loading more" region, error card with retry, reveal animation gated on `useReducedMotion`). Adopt its feed discipline for editorial feeds of hundreds of cards; the front page itself needs none of it.

## Tools & Permissions

| Tool / API | Permission needed | Purpose |
|---|---|---|
| `bash` | Execute | Fetch corpus research via raw.githubusercontent.com; run contrast lab (python3); `node --check` syntax gates |
| `web_search` / `fetch_page` | Network | Verify recipe/history/typography canon before canonizing |
| `write_file` / `edit_file` | Workspace write | Write `examples/` + `SKILL.md` inside the skill directory only |
| `present_file` | UI | Open the finished SKILL.md for the user |

**Never:** modify files outside the skill's own directory; install toolchains to verify (use `node --check` and balance checks that are already available); fetch a URL you are not prepared to cite.

## Guardrails & Constraints

- DOM order is reading order — grid-area placement never scrambles the document sequence a screen reader follows; run the guard
- Body copy caps at 66ch (multi-column 44ch); no prose block may exceed the 80-character WCAG AAA ceiling
- Captions over art sit on paper plates at 0.90 — never ink scrims over artwork (measured 1.05–1.09:1, invisible)
- Pull quotes quote real article text, one per ~800–1000 words, no giant decorative quotation marks
- Subgrid is `@supports`-gated; the band degrades to independent rows, never to broken layout
- Stories are real `article` elements with a complete heading hierarchy under the masthead h1 — no headline images, no skipped levels
- No fixed heights on text containers (WCAG 1.4.12 text-spacing overrides must survive)

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I'll position the lead absolutely for pixel control" | Absolute positioning breaks reflow, text-spacing overrides, and reading order — named areas do the same job without the casualties |
| "Full-width text looks tidy in the mock" | 100ch+ lines lose the return sweep; 66ch is the measured canon and 80ch the AAA ceiling — cap the measure first |
| "A dark scrim + dark caption over the photo reads as classy" | Measured 1.05–1.09:1 — invisible; the paper plate at 0.90 reads 14.37–14.56:1 and still looks editorial |
| "The rail can be a JS carousel" | Sticky + scroll-snap is CSS-only, keyboard-native, and survives no-JS; a carousel needs JS, focus management, and excuse-making |
| "Grid placement can fix a weak story order" | The reader's first scroll should match the DOM; reorder the stories, not the coordinates |
| "Drop caps need a floated span wrapper" | `::first-letter` with `initial-letter` behind `@supports` does it on the real text node — no fake markup, screen readers untouched |

## Red Flags

Stop and reconsider if you see:

- Prose wider than 80ch, or `column-count` columns narrower than ~35ch
- Stories whose DOM order differs from the visual front-page order without a guard check
- Decorative oversized quotation marks on pull quotes; fabricated teaser text quoted as article copy
- Fixed pixel heights on headline/deck/caption blocks (breaks text-spacing overrides)
- Three equal columns of story cards (the exact thing the canon forbids — band the four-up with subgrid instead)
- Grid used for app-like cards with no typographic hierarchy — that is `bento-grid` territory

## Verification

After completing the task, check what you can with the project's own tooling.
Do not add dependencies or install toolchains only to verify — state which
checks you could not run.

- [ ] `node --check` passes on the JS module and on the demo's extracted inline driver
- [ ] Brace/paren balance verified on all four example files
- [ ] Measure audit: every prose block capped in ch (66/44), no block > 80ch
- [ ] Contrast re-measured after any palette edit — including the caption plate over the most vivid art stop
- [ ] Reading-order guard returns PASS on the demo's `[data-mag-area]` sequence
- [ ] 60rem/40rem collapses render single-column; print preview serializes to a broadsheet
- [ ] Reference check: every URL verified, every code ref exists at the stated lines
- [ ] Could not run: real screen-reader pass over the subgrid band — the DOM-order law is sourced from the placement doctrine, not measured with a live AT here

## See Also

- `bento-grid` — the card-grid sibling: same DOM-order doctrine, cells instead of stories, dashboards instead of prose
- `minimalism` — when the grid should nearly disappear: white space as the only structure
- `flat-design` — the typographic-hierarchy kin without print texture; shared WCAG caption discipline
