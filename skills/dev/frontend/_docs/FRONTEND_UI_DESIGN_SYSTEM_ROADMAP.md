# Complete Front-End UI & Design System Roadmap (Layers 1–6 · Steps 1–13)

This master playbook connects all **13 front-end UI and design engineering skill packages** in `/home/user/` into a single, ordered build-and-verification pipeline across **6 architectural layers**. Use it as the central routing map whenever planning, building, refactoring, auditing, or handing off web interfaces.

---

## 1. Six-Layer Architecture & Execution Flow

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ LAYER 6 · DESIGN SYSTEMS & HANDOFF (Cross-Cutting Foundation & Release Spine)          │
│   Step 0 (Bootstrap) & Step 13 (Ship): design-systems-handoff/SKILL.md                 │
│   W3C DTCG 2025.10 JSON -> scripts/compile-tokens.mjs -> CSS Vars + Code Connect + CI  │
└───────────────┬────────────────────────────────────────────────────────┬───────────────┘
                │ Feeds portable tokens (--color-*, --space-*, --radius-*)│ Gates release
                ▼                                                        │
┌────────────────────────────────────────────────────────────────────────┴───────────────┐
│ LAYER 1 · LAYOUT, HIERARCHY & WAYFINDING                                               │
│   Step 1: grid-spacing-system       -> Macro shells, subgrid, gap, fluid --space-*     │
│   Step 2: visual-hierarchy-system   -> Heading/DOM scan order, focal weight, squint QA │
│   Step 3: navigation-flows-system   -> Skip links, <nav>, breadcrumbs, tabs, URLs      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ LAYER 2 · VISUAL IDENTITY & BRAND                                                      │
│   Step 4: color-token-system        -> Light/Dark/forced-colors, OKLCH, AA contrast    │
│   Step 5: typography-system         -> Zero-CLS font swap, fluid clamp(), 65ch, nums   │
│   Step 6: surface-elevation-system  -> Tonal Z-planes, concentric radii, shadows/blur  │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ LAYER 3 · COMPONENTS, LIFECYCLE STATES & SYSTEM FEEDBACK                               │
│   Step 7: core-ui-primitives        -> Semantic <button>, forms, cards, tables, dialog │
│   Step 8: interactive-data-states   -> Hover, dual-ring focus, busy, skeleton, empty   │
│   Step 9: ui-feedback-system        -> <=100ms inline ack, optimistic rollback, toasts │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ LAYER 4 · INTERACTION PHYSICS & CHOREOGRAPHY                                           │
│   Step 10: transitions-micro-interactions -> transform/opacity, anchor tooltips,       │
│            @starting-style + allow-discrete top-layer drawers, prefers-reduced-motion  │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ LAYER 5 · UNIVERSAL RESPONSIVENESS & ACCESSIBILITY                                     │
│   Step 11: responsive-behavior-system -> 320px reflow, @container slots, 44px targets  │
│   Step 12: accessibility-a11y-system  -> Keyboard/Tab order, ARIA forms, WCAG 2.2 AA   │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Master 13-Step Skill, Code & Workbench Directory

Every cell links directly to verified workspace files. Follow Steps `1 → 13` in order for greenfield builds, or jump via the Scenario Playbooks in Section 4.

| Step | Layer | Skill Guide (`SKILL.md`) | Code & Line Map | URLs | Key Token / Script Artifact | Offline Lab |
| ---: | --- | --- | --- | --- | --- | --- |
| **1** | **L1 · Layout** | [`grid-spacing-system/SKILL.md`](grid-spacing-system/SKILL.md) | [`code-refs.md`](grid-spacing-system/references/code-refs.md) | [`urls.md`](grid-spacing-system/references/urls.md) | [`tokens.css`](grid-spacing-system/src/styles/tokens.css), [`layout.css`](grid-spacing-system/src/styles/layout.css) | [`demo`](grid-spacing-system/demo/index.html) |
| **2** | **L1 · Layout** | [`visual-hierarchy-system/SKILL.md`](visual-hierarchy-system/SKILL.md) | [`code-refs.md`](visual-hierarchy-system/references/code-refs.md) | [`urls.md`](visual-hierarchy-system/references/urls.md) | [`typography.css`](visual-hierarchy-system/src/styles/tokens/typography.css), [`hero.css`](visual-hierarchy-system/src/styles/components/hero.css) | [`demo`](visual-hierarchy-system/demo/index.html) |
| **3** | **L1 · Layout** | [`navigation-flows-system/SKILL.md`](navigation-flows-system/SKILL.md) | [`code-refs.md`](navigation-flows-system/references/code-refs.md) | [`urls.md`](navigation-flows-system/references/urls.md) | [`roving-tabs.js`](navigation-flows-system/src/scripts/roving-tabs.js), [`route-transitions.js`](navigation-flows-system/src/scripts/route-transitions.js) | [`demo`](navigation-flows-system/demo/index.html) |
| **4** | **L2 · Visual** | [`color-token-system/SKILL.md`](color-token-system/SKILL.md) | [`code-refs.md`](color-token-system/references/code-refs.md) | [`urls.md`](color-token-system/references/urls.md) | [`semantic.css`](color-token-system/src/styles/tokens/semantic.css), [`contrast-audit.js`](color-token-system/src/scripts/contrast-audit.js) | [`demo`](color-token-system/demo/index.html) |
| **5** | **L2 · Visual** | [`typography-system/SKILL.md`](typography-system/SKILL.md) | [`code-refs.md`](typography-system/references/code-refs.md) | [`urls.md`](typography-system/references/urls.md) | [`typography-scale.css`](typography-system/src/styles/tokens/typography-scale.css), [`fluid-and-fallback-calc.js`](typography-system/src/scripts/fluid-and-fallback-calc.js) | [`demo`](typography-system/demo/index.html) |
| **6** | **L2 · Visual** | [`surface-elevation-system/SKILL.md`](surface-elevation-system/SKILL.md) | [`code-refs.md`](surface-elevation-system/references/code-refs.md) | [`urls.md`](surface-elevation-system/references/urls.md) | [`surface-elevation-tokens.css`](surface-elevation-system/src/styles/tokens/surface-elevation-tokens.css), [`elevation-geometry-calc.js`](surface-elevation-system/src/scripts/elevation-geometry-calc.js) | [`demo`](surface-elevation-system/demo/index.html) |
| **7** | **L3 · Components** | [`core-ui-primitives/SKILL.md`](core-ui-primitives/SKILL.md) | [`code-refs.md`](core-ui-primitives/references/code-refs.md) | [`urls.md`](core-ui-primitives/references/urls.md) | [`primitive-tokens.css`](core-ui-primitives/src/styles/tokens/primitive-tokens.css), [`primitives-enhancements.js`](core-ui-primitives/src/scripts/primitives-enhancements.js) | [`demo`](core-ui-primitives/demo/index.html) |
| **8** | **L3 · Components** | [`interactive-data-states/SKILL.md`](interactive-data-states/SKILL.md) | [`code-refs.md`](interactive-data-states/references/code-refs.md) | [`urls.md`](interactive-data-states/references/urls.md) | [`state-tokens.css`](interactive-data-states/src/styles/tokens/state-tokens.css), [`state-machines.js`](interactive-data-states/src/scripts/state-machines.js) | [`demo`](interactive-data-states/demo/index.html) |
| **9** | **L3 · Components** | [`ui-feedback-system/SKILL.md`](ui-feedback-system/SKILL.md) | [`code-refs.md`](ui-feedback-system/references/code-refs.md) | [`urls.md`](ui-feedback-system/references/urls.md) | [`feedback-tokens.css`](ui-feedback-system/src/styles/tokens/feedback-tokens.css), [`feedback-announcer.js`](ui-feedback-system/src/scripts/feedback-announcer.js) | [`demo`](ui-feedback-system/demo/index.html) |
| **10** | **L4 · Motion** | [`transitions-micro-interactions/SKILL.md`](transitions-micro-interactions/SKILL.md) | [`code-refs.md`](transitions-micro-interactions/references/code-refs.md) | [`urls.md`](transitions-micro-interactions/references/urls.md) | [`motion-tokens.css`](transitions-micro-interactions/src/styles/tokens/motion-tokens.css), [`motion-controllers.js`](transitions-micro-interactions/src/scripts/motion-controllers.js) | [`demo`](transitions-micro-interactions/demo/index.html) |
| **11** | **L5 · Adaptive** | [`responsive-behavior-system/SKILL.md`](responsive-behavior-system/SKILL.md) | [`code-refs.md`](responsive-behavior-system/references/code-refs.md) | [`urls.md`](responsive-behavior-system/references/urls.md) | [`responsive-tokens.css`](responsive-behavior-system/src/styles/tokens/responsive-tokens.css), [`responsive-inspector.js`](responsive-behavior-system/src/scripts/responsive-inspector.js) | [`demo`](responsive-behavior-system/demo/index.html) |
| **12** | **L5 · Inclusive** | [`accessibility-a11y-system/SKILL.md`](accessibility-a11y-system/SKILL.md) | [`code-refs.md`](accessibility-a11y-system/references/code-refs.md) | [`urls.md`](accessibility-a11y-system/references/urls.md) | [`a11y-tokens.css`](accessibility-a11y-system/src/styles/tokens/a11y-tokens.css), [`a11y-controllers.js`](accessibility-a11y-system/src/scripts/a11y-controllers.js) | [`demo`](accessibility-a11y-system/demo/index.html) |
| **13** | **L6 · System** | [`design-systems-handoff/SKILL.md`](design-systems-handoff/SKILL.md) | [`code-refs.md`](design-systems-handoff/references/code-refs.md) | [`urls.md`](design-systems-handoff/references/urls.md) | [`compile-tokens.mjs`](design-systems-handoff/scripts/compile-tokens.mjs), [`tokens.css`](design-systems-handoff/src/generated/tokens.css), [`ds-button.figma.ts`](design-systems-handoff/src/components/ds-button.figma.ts) | [`demo`](design-systems-handoff/demo/index.html) |

---

## 3. End-to-End Front-End Build Sequence (Step-by-Step Handoff Chain)

### Phase A — Token Foundation & Structural Skeleton (Steps 0 → 3)
1. **Bootstrap Portable Tokens ([`design-systems-handoff`](design-systems-handoff/SKILL.md)):** Define Tier 1 primitives (`primitives.tokens.json`) and Tier 2 Light/Dark semantic aliases (`semantic.light.tokens.json`, `semantic.dark.tokens.json`), then compile [`tokens.css`](design-systems-handoff/src/generated/tokens.css) via `node design-systems-handoff/scripts/compile-tokens.mjs`.
2. **Construct Macro & Micro Grids ([`grid-spacing-system`](grid-spacing-system/SKILL.md)):** Build logical outer containers (`margin-inline: auto`), `gap`-only gutters, `repeat(auto-fit, minmax(min(100%, X), 1fr))` intrinsic tracks, and `subgrid` card alignment with zero raw pixel spacing.
3. **Lock Scan Order & Focal Weight ([`visual-hierarchy-system`](visual-hierarchy-system/SKILL.md)):** Order DOM headings sequentially (`<h1>` → `<h2>` → `<h3>`) matching visual scale, isolate a single primary CTA per view, and pass the blurred squint test.
4. **Wire Landmarks & Wayfinding ([`navigation-flows-system`](navigation-flows-system/SKILL.md)):** Add the `.skip-link` bypass block, uniquely labeled `<nav>` landmarks, `<ol>` breadcrumbs (`aria-current="page"`), roving-tabindex tabs, and deterministic URL/history state.

### Phase B — Visual Identity, Typography & Depth (Steps 4 → 6)
5. **Apply Semantic Color & Theme Parity ([`color-token-system`](color-token-system/SKILL.md)):** Bind surfaces, text (`>= 4.5:1`), interactive control borders (`>= 3:1`), and status trios across Light, Dark, and `@media (forced-colors: active)` with non-color icons/shapes (`WCAG 1.4.1`).
6. **Set Fluid Type & Zero-CLS Font Loading ([`typography-system`](typography-system/SKILL.md)):** Keep `html { font-size: 100% }`, pair `.woff2` variable fonts with metric-matched `@font-face` fallbacks (`size-adjust`, `ascent-override`), apply zoom-safe `clamp(rem, rem + vw, rem)` display scales, cap prose at `65ch`, and enforce `tabular-nums` on dynamic metrics.
7. **Layer Tonal Elevation & Concentric Geometry ([`surface-elevation-system`](surface-elevation-system/SKILL.md)):** Step dark-mode planes upward in lightness, compute nested radii via `max(0px, calc(outer - padding))`, use `filter: drop-shadow()` on transparent cutouts, and guard `backdrop-filter` with `@supports` + `prefers-reduced-transparency`.

### Phase C — Interactive Primitives, Lifecycles, Feedback & Motion (Steps 7 → 10)
8. **Assemble Native Semantic Primitives ([`core-ui-primitives`](core-ui-primitives/SKILL.md)):** Build action/toggle `<button>`s, explicit `<label>` + `1rem` form fields, stretched-link cards with raised secondary actions, keyboard-scrollable `<table>`s, `[popover="auto"]` menus, and `<dialog>` modals.
9. **Specify All 8 Control & Async Data States ([`interactive-data-states`](interactive-data-states/SKILL.md)):** Gate `:hover` behind `@media (hover: hover) and (pointer: fine)`, render two-color `:focus-visible` rings, block double-submits via `[aria-busy="true"]`, keep `aria-disabled="true"` controls discoverable when needed, and wire finite `loading -> empty | error | populated` data regions.
10. **Deliver Immediate Action Feedback ([`ui-feedback-system`](ui-feedback-system/SKILL.md)):** Acknowledge user input in `<= 100ms` (`INP <= 200ms`), lock button widths on inline `"Saved ✓"` swaps, pair optimistic mutations with explicit rollback alerts, prefer persistent Undo banners over expiring destructive toasts, and announce updates via pre-mounted `aria-live` regions.
11. **Choreograph Compositor-Only Motion ([`transitions-micro-interactions`](transitions-micro-interactions/SKILL.md)):** Restrict transitions to `transform` and `opacity` (`90ms–300ms`), anchor WCAG `1.4.13` tooltips with `position-anchor` + `flip-block`, animate top-layer `<dialog>`/`[popover]` entry/exit with `@starting-style` + `transition-behavior: allow-discrete`, and collapse motion cleanly under `@media (prefers-reduced-motion: reduce)`.

### Phase D — Universal Adaptation, Accessibility Audit & System Handoff (Steps 11 → 13)
12. **Verify Multi-Slot & Viewport Responsiveness ([`responsive-behavior-system`](responsive-behavior-system/SKILL.md)):** Sweep `320px -> 1920px` with `0px` horizontal overflow, wrap reusable widgets in `@container` query hosts so main-column and sidebar slots adapt simultaneously, reserve media `aspect-ratio` (`0` CLS), and audit `>= 44x44px` comfortable touch targets.
13. **Run Shift-Left WCAG 2.2 AA Verification ([`accessibility-a11y-system`](accessibility-a11y-system/SKILL.md)):** Unplug the mouse to test `Tab` / `Shift+Tab` / `Escape`, verify `scroll-margin-block` clears sticky headers (`WCAG 2.4.11`), chain `aria-invalid` + `aria-describedby` form errors without blocking paste/autofill (`WCAG 3.3.8`), and run [`a11y-controllers.js`](accessibility-a11y-system/src/scripts/a11y-controllers.js).
14. **Package, Connect Figma & Ship SemVer Release ([`design-systems-handoff`](design-systems-handoff/SKILL.md)):** Re-run [`compile-tokens.mjs`](design-systems-handoff/scripts/compile-tokens.mjs), bind Figma Variables + Code Connect ([`ds-button.figma.ts`](design-systems-handoff/src/components/ds-button.figma.ts)) + Storybook `autodocs` for engineers and Figma MCP agents, pass the 5-Point Handoff Gate, and publish under SemVer `2.0.0`.

---

## 4. Task-to-Skill Routing Playbooks

- **Starting a brand-new product or design system:** `Step 13 (Token Bootstrap)` → `Step 4` → `Step 5` → `Step 1` → `Step 7` → `Step 12` → `Step 13 (Code Connect & CI)`.
- **Building a new dashboard, SaaS workspace, or marketing page:** `Step 1` → `Step 2` → `Step 3` → `Step 7` → `Step 8` → `Step 11` → `Step 12`.
- **Upgrading an interface that looks flat, inconsistent, or amateur:** `Step 2 (Hierarchy)` → `Step 4 (Semantic Color)` → `Step 5 (Typography & Measure)` → `Step 6 (Elevation & Concentric Radii)` → `Step 10 (Micro-interactions)`.
- **Fixing async jank, silent clicks, or broken forms:** `Step 7 (Form Primitives)` → `Step 8 (Busy/Empty/Error States)` → `Step 9 (Optimistic & Live Feedback)` → `Step 12 (Error Chaining & Focus)`.
- **Synchronizing Figma libraries with production React/Web code & AI agents:** `Step 13` ([`design-systems-handoff/SKILL.md`](design-systems-handoff/SKILL.md)) + `Step 4` + `Step 7` + `Step 8`.
