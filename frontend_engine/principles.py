"""Hard-coded Front-End Engineering Principles (`v3.0.0` — 7 Layers, 14 Skills,
16-Step Execution `0A`, `0B`, `1`..`14`, Routing & Zone 2 Production Templates)
embedded directly inside Friday's Core Engine.

Replaces external markdown doctrine with deterministic Python structures derived
from `frontend-ui-design-system-3` (`v3.0.0`), while keeping `skills/dev/frontend/`
on disk containing ONLY `_docs`, `motion`, and `ui-design`.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from .taste import (
    ARCHETYPE_LIBRARY,
    DirectionDeal,
    deal_direction,
    infer_sector_and_surface,
    render_design_md,
)
from .tokens import (
    BASELINE_PRIMITIVE_TOKENS,
    BASELINE_SEMANTIC_DARK,
    BASELINE_SEMANTIC_LIGHT,
    CANONICAL_CSS_LAYER,
    DESIGN_SYSTEM_RESOLVER,
    compile_tokens_to_css,
    compile_tokens_to_dts,
    compile_tokens_to_mjs,
    compile_tokens_to_tailwind_v4,
)


@dataclass(frozen=True)
class FrontendPillar:
    id: str
    order: str
    layer: str
    title: str
    objective: str
    rules: tuple[str, ...]
    anti_patterns: tuple[str, ...]
    css_contract: str = ""

    @property
    def slug(self) -> str:
        return self.id


@dataclass(frozen=True)
class RoadmapStep:
    step: str
    skill_id: str
    layer: str
    summary: str


@dataclass(frozen=True)
class RoutingPlan:
    archetype_id: str
    deal: DirectionDeal
    primary_pillars: tuple[FrontendPillar, ...]


# ---------------------------------------------------------------------------
# All 14 Skills across 7 Cooperating Layers (`frontend-ui-design-system-3` v3.0.0)
# ---------------------------------------------------------------------------
PILLARS: tuple[FrontendPillar, ...] = (
    FrontendPillar(
        id="design-taste-anti-slop",
        order="0A & 14",
        layer="Layer 0 — Creative Direction, Taste & Anti-Slop Gate",
        title="Design Taste, Archetype Calibration & 15-Rule Anti-AI-Slop Gate",
        objective=(
            "Separate marketing vs app surface registers, deal a calibrated visual archetype "
            "and 3 Quantitative Taste Dials (DESIGN_VARIANCE, MOTION_INTENSITY, VISUAL_DENSITY), "
            "honor incumbent DESIGN.md systems, and block all 15 statistical LLM slop tells."
        ),
        rules=(
            "Step 0A Brief Read: declare surface register (`marketing` vs `app`), sector archetype (`precision-swiss`, `industrial-mono`, `warm-editorial`, `institutional-cockpit`, `organic-commerce`), and 1-line Design Read before coding.",
            "Set root `<html data-archetype=\"...\" data-density=\"spacious|comfortable|compact\">` and respect quiet-constraint overrides (`DESIGN_VARIANCE <= 3`, `MOTION_INTENSITY <= 2`) for clinical/regulated contexts.",
            "Marketing register (`DESIGN_VARIANCE 6-9`): asymmetric split heroes (`7fr 5fr`), varied bento spans with >= 2 interactive cells, max 1 primary CTA above the fold.",
            "App/Workspace register (`VISUAL_DENSITY 7-9`, `DESIGN_VARIANCE 2-4`): border-separated cockpit panes, hairline dividers (`border-block-start`), and `font-variant-numeric: tabular-nums`.",
            "Step 14 Pre-Ship Gate: pass all 15 static rules (`SLOP-001`..`SLOP-015` — zero `P0` tells, `< 3 HIGH` tells) and Visual-Only Diff Guard (`HANDLER`, `NETWORK`, `ROUTING`, `FORM_NAME` preservation).",
        ),
        anti_patterns=(
            "SLOP-001..006 (P0): emojis in UI chrome (`🚀✨🔥⚡`), indigo/purple-to-pink gradients, clickable `<div onClick>`, `focus:outline-none` without `:focus-visible`, `transition-all`, or `/placeholder.svg` / `Lorem ipsum` / `Acme Corp`.",
            "SLOP-007..013 (HIGH): AI buzzwords (`Supercharge / Unleash / Elevate`), `>= 6` em-dashes, `SECTION 01 / WHY CHOOSE US` eyebrows, fabricated `Trusted by 10,000+ teams`, `bg-[#hex]` / `#000000` canvas, `blur-3xl` neon blobs, or scroll `setState` jank.",
            "Deleting `onClick`, `onSubmit`, `fetch()`, `router.push()`, or `name=\"...\"` attributes during visual redesign passes.",
        ),
        css_contract=(
            "@layer tokens {\n"
            "  :root[data-density='compact'] { --density-pad-card: var(--space-4); --density-gap-grid: var(--space-3); }\n"
            "  :root[data-density='spacious'] { --density-pad-card: var(--space-8); --density-gap-grid: var(--space-8); }\n"
            "}\n"
            "@layer patterns {\n"
            "  .hero-asymmetric { display: grid; gap: var(--space-8); align-items: center; }\n"
            "  @media (min-width: 56rem) { .hero-asymmetric { grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); } }\n"
            "}"
        ),
    ),
    FrontendPillar(
        id="grid-spacing-system",
        order="1",
        layer="Layer 1 — Structural Spatial & Information Architecture",
        title="Grid, Subgrid & 4px/8px Spatial Rhythm System",
        objective=(
            "Eliminate arbitrary pixel spacing and rigid multi-column overflow via `rem` spatial "
            "scales, logical properties, `minmax(min(100%, ...), 1fr)`, and `grid-template-rows: subgrid`."
        ),
        rules=(
            "Base every gap, padding, and margin on the `4px`/`8px` (`0.25rem`/`0.5rem`) spatial token scale (`--space-1`..`--space-12`).",
            "Enforce internal padding <= external gap between sibling cards (Law of Proximity).",
            "Write responsive auto-grids as `grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr))` and add `min-inline-size: 0` on flex/grid children.",
            "Use CSS logical properties (`margin-inline`, `padding-block`, `inset-inline-start`) for automatic LTR/RTL parity.",
        ),
        anti_patterns=(
            "Unwrapped `minmax(300px, 1fr)` causing horizontal scrollbars on `320px` viewports.",
            "Spacing sibling stacks with ad-hoc child `margin-bottom` instead of parent `gap`.",
        ),
        css_contract=(
            "@layer layout {\n"
            "  .l-container { width: min(100% - 2 * var(--space-gutter), var(--space-container-max)); margin-inline: auto; }\n"
            "  .l-auto-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr)); gap: var(--space-6); }\n"
            "}"
        ),
    ),
    FrontendPillar(
        id="visual-hierarchy-system",
        order="2",
        layer="Layer 1 — Structural Spatial & Information Architecture",
        title="Visual Hierarchy, Focal Weight & Scannability",
        objective=(
            "Establish an unmistakable 3-tier squint-test hierarchy (Primary anchor -> Secondary structure "
            "-> Tertiary metadata) with a single primary CTA per viewport."
        ),
        rules=(
            "Limit each screen or modal to ONE solid `--color-brand-primary` button; demote secondary actions to outline/tonal and tertiary to ghost.",
            "Combine at least two orthogonal cues (size + weight, or weight + tonal contrast) between adjacent hierarchy tiers.",
            "Cap body prose at `45ch–75ch` (`--measure-prose: 65ch`) and headings at `20ch–35ch` with `text-wrap: balance`.",
            "Right-align numeric columns with `font-variant-numeric: tabular-nums`.",
        ),
        anti_patterns=(
            "Multiple competing solid primary buttons in the same header, hero, or dialog footer.",
            "Center-aligning multi-line body paragraphs or stretching prose across `1200px+` lines.",
        ),
    ),
    FrontendPillar(
        id="navigation-flows-system",
        order="3",
        layer="Layer 1 — Structural Spatial & Information Architecture",
        title="Navigation Architecture, Landmarks & User Flows",
        objective=(
            "Provide instant orientation (`aria-current`), predictable keyboard roving `tabindex` tabs, "
            "URL-synced multi-step flows, and first-Tab skip links."
        ),
        rules=(
            "Render a `.skip-link` targeting `<main id=\"main-content\" tabindex=\"-1\">` as the first focusable DOM node.",
            "Mark active destinations via `aria-current=\"page\"` (nav) or `aria-current=\"step\"` (stepper) paired with a structural indicator bar/pill + weight shift.",
            "Implement WAI-ARIA `tablist` / `tab` / `tabpanel` with roving `tabindex` (`0` active, `-1` inactive) and Arrow/Home/End keys; never use tabs for route transitions.",
            "Preserve scroll position and back-button history across filtered views, drawers, and wizard steps.",
        ),
        anti_patterns=(
            "Signaling active navigation state by color shift alone (violates WCAG 1.4.1).",
            "Wiping user-entered form state when navigating backward in a multi-step flow.",
        ),
    ),
    FrontendPillar(
        id="color-token-system",
        order="4",
        layer="Layer 2 — Visual Language & Perceptual Tokens",
        title="Perceptual OKLCH Color System, Contrast & Dark/High-Contrast Parity",
        objective=(
            "Guarantee mathematically verified WCAG 2.2 AA contrast across Light, Dark, and "
            "`forced-colors: active` modes via perceptual OKLCH semantic tokens and `color-mix()`."
        ),
        rules=(
            "Enforce >= `4.5:1` contrast for normal text (`< 24px` or `< 18.66px` bold), >= `3.0:1` for large text, and >= `3.0:1` for UI control boundaries and focus rings.",
            "Follow the `60-30-10` surface ratio: 90% neutral OKLCH surfaces/ink, <= 10% brand/status chromatic accents.",
            "Pair every semantic status (`danger`, `warning`, `success`, `info`) with a text label or distinct icon — never color alone.",
            "Support `color-scheme: light dark`, `[data-theme]` overrides, and `@media (forced-colors: active)` system color mappings.",
        ),
        anti_patterns=(
            "Using `opacity` to create muted text or borders, or `filter: invert(1)` dark-mode hacks.",
            "Pure `#000000` dark canvases or inverted drop shadows on dark backgrounds.",
        ),
    ),
    FrontendPillar(
        id="typography-system",
        order="5",
        layer="Layer 2 — Visual Language & Perceptual Tokens",
        title="Fluid Typography, Optical Trim & Reading Ergonomics",
        objective=(
            "Deliver zoom-safe fluid `clamp(rem, rem + vw, rem)` type scales, zero-CLS metric "
            "font fallbacks, and progressive optical cap-height trim."
        ),
        rules=(
            "Always include a `rem` base inside fluid `clamp(min, base_rem + factor_vw, max)` so `200%` browser zoom scales text (WCAG 1.4.4).",
            "Pair display headlines with tight leading (`1.12`) and `-0.02em` tracking; keep body prose at `line-height >= 1.5` (`1.6` default).",
            "Keep `<input>`, `<select>`, and `<textarea>` font-size `>= 1rem` (`16px`) to prevent iOS Safari focus auto-zoom.",
            "Apply `@supports (text-box-trim: trim-both) and (text-box-edge: cap alphabetic)` progressively on badges, buttons, and display headings.",
        ),
        anti_patterns=(
            "Pure viewport typography (`font-size: 4vw` or `clamp(1.5rem, 5vw, 3.5rem)`) that freezes under browser zoom.",
            "Justification (`text-align: justify`) creating uneven rivers of whitespace.",
        ),
    ),
    FrontendPillar(
        id="surface-elevation-system",
        order="6",
        layer="Layer 2 — Visual Language & Perceptual Tokens",
        title="Tonal Surface Elevation, Concentric Radii & Z-Index Scale",
        objective=(
            "Communicate spatial z-depth (`sunken -> canvas -> raised -> floating`) via OKLCH tonal "
            "lightness steps, `1px` crisp borders, concentric corner radii, and finite z-index tokens."
        ),
        rules=(
            "Step dark-mode elevation upward in OKLCH lightness (`0.145` canvas -> `0.210` raised -> `0.285` floating) with subtle top-edge inner highlights.",
            "Compute concentric radii (`R_inner = max(0, R_outer - padding)`) so nested controls share a common curvature center.",
            "Use tokenized z-index layers (`--z-base: 0` .. `--z-toast: 500`); prefer Top Layer `<dialog>` and `[popover]` over z-index wars.",
            "Guard `backdrop-filter` behind `@supports` with a >= `92%` opaque fallback and disable under `prefers-reduced-transparency: reduce`.",
        ),
        anti_patterns=(
            "Arbitrary `z-index: 99999` escalations or un-tinted heavy black shadows.",
            "Nested bordered `.card` inside `.card` ('box-in-box' bloat); use `.cockpit-strip` hairlines instead.",
        ),
    ),
    FrontendPillar(
        id="core-ui-primitives",
        order="7",
        layer="Layer 3 — Component Primitives, Async States & System Feedback",
        title="RSC-Safe Accessible Core UI Primitives & 8 Interactive States",
        objective=(
            "Build native-first buttons (`.ds-btn` 0-CLS spinner swap), `useId()`-wired `Field` "
            "inputs, and minimal `'use client'` `<dialog>`/`[popover]` leaf islands across all 8 states."
        ),
        rules=(
            "Every interactive primitive must define all 8 states: `default`, `hover`, `focus-visible`, `active`, `disabled`, `loading`/`aria-busy`, `invalid`/`aria-invalid`, and `selected`/`aria-pressed`.",
            "Keep `Button`, `Field`, `Badge`, and layout shells Server-Component-safe (zero client hooks); isolate `<dialog>` modal lifecycle in minimal `'use client'` leaf islands.",
            "Maintain `0 CLS` during button loading via single-cell CSS Grid label/spinner stacking (`visibility: hidden` on `.ds-btn__content`).",
            "Associate every `<input>`, `<select>`, and `<textarea>` with a visible `<label htmlFor>`, plus `aria-describedby` pointing to hint and error IDs.",
        ),
        anti_patterns=(
            "Placeholder-only inputs without a persistent visible `<label>`, or nesting `<button>` inside `<a href>`.",
            "Swapping button text width on submit or removing focus rings without `:focus-visible`.",
        ),
        css_contract=(
            "@layer primitives {\n"
            "  .ds-btn { display: inline-grid; grid-template-areas: 'stack'; align-items: center; justify-items: center; min-block-size: var(--target-comfortable); }\n"
            "  .ds-btn[data-loading='true'] .ds-btn__content { visibility: hidden; }\n"
            "  :where(button, a[href], input, select, textarea, summary, [tabindex]:not([tabindex='-1'])):focus-visible {\n"
            "    outline: 2px solid var(--color-border-focus); outline-offset: 2px;\n"
            "  }\n"
            "}"
        ),
    ),
    FrontendPillar(
        id="interactive-data-states",
        order="8",
        layer="Layer 3 — Component Primitives, Async States & System Feedback",
        title="Finite 4-State Async Regions, Skeletons, Empty/Error Recovery & Dense Tables",
        objective=(
            "Model every data region as an explicit discriminated state machine "
            "(`loading | empty | error | populated`) with layout-matched skeletons and recovery CTAs."
        ),
        rules=(
            "Represent async views as mutually exclusive states (`status: 'loading' | 'empty' | 'error' | 'populated'`), never overlapping boolean flags.",
            "Match skeleton placeholders 1:1 to populated geometry (`CLS < 0.05`) and differentiate zero-data onboarding vs zero-filter-results empty states.",
            "Render inline error banners with plain-language cause, preserved user input, and a concrete `Retry` button — never raw stack traces.",
            "Keep table `<thead>` sticky, `scope=\"col\"` on `<th>`, `tabular-nums` on numbers, and `aria-sort` on sortable column `<button>` headers.",
        ),
        anti_patterns=(
            "Full-page blocking spinners for localized refreshes or blank white screens on empty arrays.",
            "Silently swallowing network errors or clearing form inputs on failed submission.",
        ),
    ),
    FrontendPillar(
        id="ui-feedback-system",
        order="9",
        layer="Layer 3 — Component Primitives, Async States & System Feedback",
        title="System Feedback, Sub-200ms INP, Live Regions & Confirmation Severity",
        objective=(
            "Acknowledge every user action within `< 100ms` (INP `< 200ms`) and match interruption "
            "weight to consequence (`inline -> polite toast -> alertdialog`)."
        ),
        rules=(
            "Reserve fixed inline space for auto-save indicators (`Saving…` -> `Saved`) so status text never shifts surrounding toolbar controls.",
            "Mount persistent `role=\"status\" aria-live=\"polite\"` and `role=\"alert\"` containers at boot and inject text dynamically.",
            "Keep non-blocking toasts (`<= 3` visible) free of critical error recovery; pause auto-dismiss on `:hover` and `:focus-within`.",
            "Reserve blocking `<dialog role=\"alertdialog\">` strictly for irreversible destructive actions with explicit verb labels (`Delete project`, not `OK`).",
        ),
        anti_patterns=(
            "Validating untouched fields with red errors on initial keystroke before blur or submit.",
            "Auto-dismissing error notifications before users can read or copy diagnostic details.",
        ),
    ),
    FrontendPillar(
        id="transitions-micro-interactions",
        order="10",
        layer="Layer 4 — Choreographed Motion & Spatial Continuity",
        title="60fps Compositor Motion, `@starting-style` Top-Layer & Reduced-Motion Parity",
        objective=(
            "Communicate cause-and-effect and spatial origin strictly on compositor-friendly "
            "`transform`/`opacity` channels (`90ms` press, `190ms` exit, `240ms` enter)."
        ),
        rules=(
            "Animate ONLY `transform` and `opacity` (plus subtle color/outline swaps); never animate `width`, `height`, `top`, `left`, `margin`, or `all`.",
            "Keep exits faster (`190ms` `cubic-bezier(0.4, 0, 1, 1)`) than entrances (`240ms` `cubic-bezier(0.22, 1, 0.36, 1)`).",
            "Choreograph `<dialog>` and `[popover]` entry/exit with `@starting-style` + `transition-behavior: allow-discrete` + `overlay`.",
            "Wrap hover lift transforms inside `@media (hover: hover) and (pointer: fine)` and collapse spatial travel under `@media (prefers-reduced-motion: reduce)`.",
        ),
        anti_patterns=(
            "`transition: all 0.3s ease` causing layout thrash on resize and theme toggles.",
            "Unthrottled JS `scroll` listeners mutating React state on the main thread.",
        ),
    ),
    FrontendPillar(
        id="responsive-behavior-system",
        order="11",
        layer="Layer 5 — Adaptive Viewports & WCAG 2.2 AA Accessibility",
        title="Intrinsic Responsive Reflow (`320px+`), Container Queries & Touch Ergonomics",
        objective=(
            "Ensure zero horizontal overflow from `320px` through `2560px+` and `200%` zoom using "
            "`@container` queries, dynamic `100dvh`, safe-area insets, and `44px` touch targets."
        ),
        rules=(
            "Size full-height shells with `min-block-size: 100dvh` (`100vh` fallback) and pad edge-pinned bars with `env(safe-area-inset-*)`.",
            "Use `@media` strictly for page-level shells and `container-type: inline-size` + `@container` (`cqi`) for reusable widgets.",
            "Guarantee >= `24x24px` (`1.5rem`) AA hit targets (`44x44px` / `2.75rem` comfortable primary touch targets) with >= `8px` (`0.5rem`) clearance.",
            "Declare explicit `width`/`height` or `aspect-ratio` on every `<img>`/`<video>`/`<svg>` to hold `CLS < 0.1`.",
        ),
        anti_patterns=(
            "`maximum-scale=1` or `user-scalable=no` in `<meta name=\"viewport\">` (blocks pinch-zoom).",
            "Hover-only action buttons that become unreachable on touch devices (`pointer: coarse`).",
        ),
    ),
    FrontendPillar(
        id="accessibility-a11y-system",
        order="12",
        layer="Layer 5 — Adaptive Viewports & WCAG 2.2 AA Accessibility",
        title="WCAG 2.2 Level AA Semantic, Keyboard & Cognitive Accessibility",
        objective=(
            "Enforce WCAG 2.2 AA (`2.4.11` Focus Not Obscured, `2.5.7` Dragging Alternatives, "
            "`2.5.8` Target Size, `3.2.6` Consistent Help, `3.3.8` Accessible Authentication) natively."
        ),
        rules=(
            "Maintain one `<h1>` per view, sequential heading ranks (`h1 -> h2 -> h3`), and semantic landmarks (`<header>`, `<nav>`, `<main>`, `<footer>`).",
            "Apply `scroll-margin-block-start` (`calc(header + 1rem)`) on focusable elements so sticky chrome never obscures keyboard focus (WCAG 2.4.11).",
            "Provide single-pointer button/menu alternatives for every drag-and-drop or slider gesture (WCAG 2.5.7).",
            "Never block paste (`onPaste preventDefault`) or password-manager `autocomplete` on authentication fields (WCAG 3.3.8).",
        ),
        anti_patterns=(
            "`<div onClick>` / `<span onClick>` pseudo-buttons or positive `tabindex` (`tabindex=\"1\"`).",
            "Icon-only `<button>` or `<a>` controls without `aria-label` or visually-hidden text, `aria-label` contradicting visible text (WCAG 2.5.3), or `<img>` missing `alt`.",
        ),
    ),
    FrontendPillar(
        id="design-systems-handoff",
        order="0B & 13",
        layer="Layer 6 — Token Governance, Tailwind v4 Bridge & Handoff",
        title="W3C DTCG 2025.10 Perceptual OKLCH Token Spine & Multi-Target Compiler",
        objective=(
            "Maintain a single W3C DTCG 2025.10 OKLCH JSON source of truth compiling deterministically "
            "to `@layer tokens` CSS, Tailwind v4 `@theme inline` (`--color-*: initial;`), `.d.ts`, and `.mjs`."
        ),
        rules=(
            f"Declare canonical cascade order at stylesheet top: `{CANONICAL_CSS_LAYER}`.",
            "Author Tier-1 primitives (`primitives.tokens.json`) in perceptual `oklch(...)` and Tier-2 semantics (`semantic.light.tokens.json`, `semantic.dark.tokens.json`) using pure `{group.token}` aliases.",
            "Lock Tailwind v4 `@theme inline` with `--color-*: initial;` so arbitrary Tailwind palette slop (`bg-indigo-500`) cannot bypass semantic tokens.",
            "Version component prop APIs and semantic tokens under SemVer 2.0.0 and map Figma nodes 1:1 via Code Connect.",
        ),
        anti_patterns=(
            "Circular `{a} -> {b} -> {a}` or dangling token aliases.",
            "Redefining the same `--*` CSS custom property across multiple `:root` stylesheet files.",
        ),
        css_contract=CANONICAL_CSS_LAYER,
    ),
)

FRONTEND_PILLARS = PILLARS
PILLAR_BY_ID: dict[str, FrontendPillar] = {p.id: p for p in PILLARS}
PILLAR_BY_SLUG = PILLAR_BY_ID
CORE_PILLAR_VIRTUAL_PATHS: tuple[str, ...] = tuple(
    f"skills/dev/frontend/{p.id}/SKILL.md" for p in PILLARS
)

ROADMAP_STEPS: tuple[RoadmapStep, ...] = (
    RoadmapStep("0A", "design-taste-anti-slop", "Layer 0", "Brief Read (`marketing` vs `app`), incumbent `DESIGN.md` check, sector archetype deal, and 3 Taste Dials."),
    RoadmapStep("0B", "design-systems-handoff", "Layer 6", "Compile/load W3C DTCG 2025.10 OKLCH tokens into `@layer tokens` CSS, Tailwind v4 `@theme inline`, `.d.ts`, and `.mjs`."),
    RoadmapStep("1", "grid-spacing-system", "Layer 1", "Establish 4px/8px `rem` spatial grid, fluid gutters, subgrid tracks, and logical properties."),
    RoadmapStep("2", "visual-hierarchy-system", "Layer 1", "Lock 3-tier squint-test hierarchy, single primary CTA, and `65ch` prose / `tabular-nums` alignment."),
    RoadmapStep("3", "navigation-flows-system", "Layer 1", "Wire `<header>`/`<nav>`/`<main>`/`<footer>`, skip-link, `aria-current`, roving `tabindex` tabs, and URL-synced flows."),
    RoadmapStep("4", "color-token-system", "Layer 2", "Bind 60-30-10 neutral/accent OKLCH surfaces, verified Light/Dark AA contrast, and `forced-colors` fallbacks."),
    RoadmapStep("5", "typography-system", "Layer 2", "Apply zoom-safe fluid `clamp(rem, rem + vw, rem)`, metric font fallbacks, `>= 1rem` inputs, and progressive `text-box-trim`."),
    RoadmapStep("6", "surface-elevation-system", "Layer 2", "Separate z-depth via OKLCH tonal lift (`0.145 -> 0.210 -> 0.285`), concentric radii, and finite z-index tokens."),
    RoadmapStep("7", "core-ui-primitives", "Layer 3", "Build RSC-safe `.ds-btn` (0-CLS grid stack), `useId()` `Field`, and `'use client'` `<dialog>`/`[popover]` islands across all 8 states."),
    RoadmapStep("8", "interactive-data-states", "Layer 3", "Wrap async data in finite 4-state `AsyncRegion` (`loading | empty | error | populated`) and `.cockpit-strip` hairline ledgers."),
    RoadmapStep("9", "ui-feedback-system", "Layer 3", "Deliver sub-200ms INP acknowledgement, width-locked `Saved` status, polite `role=\"status\"` vs `alertdialog`."),
    RoadmapStep("10", "transitions-micro-interactions", "Layer 4", "Choreograph compositor `transform`/`opacity` (`90ms`/`190ms`/`240ms`), `@starting-style`, and `prefers-reduced-motion`."),
    RoadmapStep("11", "responsive-behavior-system", "Layer 5", "Verify `320px` zero-overflow reflow, `100dvh`, `env(safe-area-inset-*)`, `@container` queries, and `44px` touch targets."),
    RoadmapStep("12", "accessibility-a11y-system", "Layer 5", "Audit WCAG 2.2 AA (`2.4.11` `scroll-margin-block`, `2.5.7` Dragging, `2.5.8` Targets, `3.3.8` Accessible Auth — no paste lock)."),
    RoadmapStep("13", "design-systems-handoff", "Layer 6", "Validate token schema/aliases, `:root` collision freedom, SemVer 2.0.0 contracts, and Figma Code Connect parity."),
    RoadmapStep("14", "design-taste-anti-slop", "Layer 0", "Run 15-rule `detect-ai-slop` gate (`0 P0`, `< 3 HIGH`), Visual-Only Diff Guard, and multi-viewport craft audit."),
)


# ---------------------------------------------------------------------------
# Task & Build-Archetype Router + Layer 0 Direction Deal
# ---------------------------------------------------------------------------
def route_pillars_for_task(
    task: str,
    build_kind: str = "frontend",
    visual_vibe: str = "",
) -> RoutingPlan:
    """Route a user build prompt to its structural archetype, Layer-0
    `DirectionDeal` (`sector`, `surface`, 3 Taste Dials), and prioritized
    engineering pillars."""
    text = f"{task or ''} {visual_vibe or ''}".lower()
    sector, surface, quiet = infer_sector_and_surface(task, build_kind=build_kind, visual_vibe=visual_vibe)
    deal = deal_direction(sector=sector, surface=surface, quiet_constraints=quiet)

    if re.search(r"\b(dtcg|design\s+system|token\s+library|component\s+library|ui\s+kit|storybook|figma)\b", text):
        archetype_id = "design_system_library"
        ids = (
            "design-taste-anti-slop", "design-systems-handoff", "color-token-system",
            "core-ui-primitives", "typography-system", "accessibility-a11y-system",
        )
    elif re.search(r"\b(signup|sign-up|login|log-in|auth|onboarding|checkout\s+wizard|multi-step\s+form|wizard)\b", text):
        archetype_id = "forms_onboarding_auth"
        ids = (
            "design-taste-anti-slop", "core-ui-primitives", "navigation-flows-system",
            "ui-feedback-system", "accessibility-a11y-system", "interactive-data-states",
        )
    elif re.search(r"\b(shop|store|ecommerce|e-commerce|sneaker|cart|checkout|catalog|merch|product\s+card)\b", text):
        archetype_id = "ecommerce_catalog"
        ids = (
            "design-taste-anti-slop", "visual-hierarchy-system", "grid-spacing-system",
            "interactive-data-states", "ui-feedback-system", "responsive-behavior-system",
        )
    elif re.search(r"\b(editorial|magazine|blog|docs|documentation|journal|article|essay|reader)\b", text):
        archetype_id = "editorial_docs"
        ids = (
            "design-taste-anti-slop", "typography-system", "visual-hierarchy-system",
            "navigation-flows-system", "color-token-system", "accessibility-a11y-system",
        )
    elif surface == "app" or re.search(r"\b(dashboard|admin|saas|analytics|crm|workspace|cockpit|table|console)\b", text):
        archetype_id = "saas_dashboard"
        ids = (
            "design-taste-anti-slop", "grid-spacing-system", "interactive-data-states",
            "core-ui-primitives", "navigation-flows-system", "surface-elevation-system",
        )
    else:
        archetype_id = "marketing_landing"
        ids = (
            "design-taste-anti-slop", "visual-hierarchy-system", "typography-system",
            "color-token-system", "transitions-micro-interactions", "responsive-behavior-system",
        )

    return RoutingPlan(
        archetype_id=archetype_id,
        deal=deal,
        primary_pillars=tuple(PILLAR_BY_ID[i] for i in ids if i in PILLAR_BY_ID),
    )


# ---------------------------------------------------------------------------
# Zone 2 Production Reference Templates (`production-system` + Layer 0 CSS)
# ---------------------------------------------------------------------------
TASTE_ARCHETYPES_CSS = """\
/* Layer 0 — Archetype & Density Calibration Presets (v3.0.0) */
@layer tokens {
  :root,
  [data-density="comfortable"] {
    --density-pad-card: var(--space-6);
    --density-pad-cell-block: 0.75rem;
    --density-pad-cell-inline: 1rem;
    --density-gap-grid: var(--space-6);
    --density-control-height: var(--target-comfortable);
  }
  [data-density="spacious"] {
    --density-pad-card: var(--space-8);
    --density-pad-cell-block: 1rem;
    --density-pad-cell-inline: 1.25rem;
    --density-gap-grid: var(--space-8);
    --density-control-height: 3rem;
  }
  [data-density="compact"] {
    --density-pad-card: var(--space-4);
    --density-pad-cell-block: 0.5rem;
    --density-pad-cell-inline: 0.75rem;
    --density-gap-grid: var(--space-3);
    --density-control-height: 2.25rem;
  }
  [data-archetype="industrial-mono"] {
    --radius-sm: 0.25rem;
    --radius-md: 0.375rem;
    --radius-lg: 0.5rem;
  }
  [data-archetype="warm-editorial"] {
    --color-surface-canvas: oklch(0.982 0.008 80);
    --color-surface-raised: oklch(0.995 0.004 80);
    --color-brand-primary: oklch(0.465 0.135 42);
  }
  [data-archetype="institutional-cockpit"] {
    --color-brand-primary: oklch(0.440 0.145 165);
    --radius-md: 0.5rem;
  }
}
"""

ANTI_SLOP_PATTERNS_CSS = """\
/* Layer 0 — Anti-Slop Structural Composition Primitives (v3.0.0) */
@layer patterns {
  .hero-asymmetric {
    display: grid;
    gap: var(--space-8);
    align-items: center;
    padding-block: var(--space-section);
  }
  @media (min-width: 56rem) {
    .hero-asymmetric {
      grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
      gap: var(--space-12);
    }
  }
  .cockpit-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr));
    border-block: 1px solid var(--color-border-subtle);
    background-color: var(--color-surface-raised);
  }
  .cockpit-strip__cell {
    padding-block: var(--space-4);
    padding-inline: var(--space-6);
    display: grid;
    gap: var(--space-1);
    min-inline-size: 0;
  }
  .cockpit-strip__value {
    font-size: var(--text-xl);
    font-weight: var(--weight-semibold);
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    color: var(--color-text-primary);
  }
}
"""

PRODUCTION_BUTTON_TSX = """\
import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  leadingIcon?: ReactNode;
  trailingIcon?: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  isLoading = false,
  disabled = false,
  type = "button",
  leadingIcon,
  trailingIcon,
  className,
  children,
  onClick,
  ...rest
}: ButtonProps) {
  const classes = ["ds-btn", `ds-btn--${variant}`, size !== "md" ? `ds-btn--${size}` : "", className ?? ""]
    .filter(Boolean)
    .join(" ");
  return (
    <button
      {...rest}
      type={type}
      className={classes}
      disabled={disabled}
      aria-busy={isLoading || undefined}
      data-loading={isLoading ? "true" : undefined}
      onClick={(e) => {
        if (isLoading || disabled) {
          e.preventDefault();
          return;
        }
        onClick?.(e);
      }}
    >
      <span className="ds-btn__content">
        {leadingIcon ? <span aria-hidden="true">{leadingIcon}</span> : null}
        <span>{children}</span>
        {trailingIcon ? <span aria-hidden="true">{trailingIcon}</span> : null}
      </span>
      {isLoading ? <span className="ds-btn__spinner" aria-hidden="true" /> : null}
    </button>
  );
}
"""

PRODUCTION_ASYNC_REGION_TSX = """\
import type { ReactNode } from "react";
import { Button } from "../primitives/Button";

export type AsyncRegionState<T> =
  | { status: "loading"; label?: string }
  | { status: "empty"; title: string; description: string; action?: ReactNode }
  | { status: "error"; title: string; message: string; onRetry?: () => void }
  | { status: "populated"; data: T };

export interface AsyncRegionProps<T> {
  state: AsyncRegionState<T>;
  skeleton?: ReactNode;
  children: (data: T) => ReactNode;
}

export function AsyncRegion<T>({ state, skeleton, children }: AsyncRegionProps<T>) {
  switch (state.status) {
    case "loading":
      return (
        <div role="status" aria-busy="true" aria-live="polite" className="ds-state-card">
          <span className="sr-only">{state.label ?? "Loading content"}</span>
          {skeleton}
        </div>
      );
    case "empty":
      return (
        <section className="ds-state-card" aria-label={state.title}>
          <h3>{state.title}</h3>
          <p>{state.description}</p>
          {state.action ? <div>{state.action}</div> : null}
        </section>
      );
    case "error":
      return (
        <div role="alert" className="ds-alert ds-alert--danger">
          <div>
            <strong>{state.title}</strong>
            <p>{state.message}</p>
          </div>
          {state.onRetry ? <Button variant="secondary" size="sm" onClick={state.onRetry}>Retry</Button> : null}
        </div>
      );
    case "populated":
      return <>{children(state.data)}</>;
  }
}
"""


# ---------------------------------------------------------------------------
# Engine Prompt Directive & Virtual Skill Renderers
# ---------------------------------------------------------------------------
def render_engine_prompt_directive(
    build_kind: str = "frontend",
    task: str = "",
    visual_vibe: str = "",
) -> str:
    """Render the hard-coded v3.0.0 Front-End Engineering Principle block injected
    into Friday's planner, executor, and IDE build prompts, including an automatic
    Layer-0 `DirectionDeal` (`marketing` vs `app` register + 3 Taste Dials)."""
    rplan = route_pillars_for_task(task, build_kind=build_kind, visual_vibe=visual_vibe)
    deal = rplan.deal
    bans_inline = "; ".join(deal.bans)
    routed_ids = ", ".join(p.id for p in rplan.primary_pillars)
    return (
        "## HARD-CODED FRONT-END ENGINEERING ENGINE v3.0.0 (7 Layers · 14 Skills · Steps 0A–14)\n"
        "These functional laws are enforced deterministically by `frontend_engine` on every build:\n"
        f"0. **Layer 0 Direction Deal (Step 0A — `{rplan.archetype_id}`):** {deal.design_read}\n"
        f"   - **Root HTML Attributes:** `<html lang=\"en\" data-archetype=\"{deal.html_attributes['data-archetype']}\" data-density=\"{deal.html_attributes['data-density']}\">`\n"
        f"   - **Taste Dials:** `DESIGN_VARIANCE={deal.dials['DESIGN_VARIANCE']}`, `MOTION_INTENSITY={deal.dials['MOTION_INTENSITY']}`, `VISUAL_DENSITY={deal.dials['VISUAL_DENSITY']}` (Reference bar: {deal.reference_bar}).\n"
        f"   - **Prioritized Engine Skills:** {routed_ids}\n"
        f"   - **Composition Thesis:** {deal.composition}\n"
        f"   - **Sector Bans:** {bans_inline}.\n"
        f"1. **DTCG OKLCH Token Spine & Cascade Order (Step 0B):** Declare `{CANONICAL_CSS_LAYER}` when authoring layered CSS; bind colors to semantic `--color-*` OKLCH tokens (60-30-10 balance; dark tonal lift `0.145 -> 0.210 -> 0.285`; never `#000000` canvas, `filter: invert(1)`, or `bg-[#hex]`).\n"
        "2. **Spatial & Responsive Integrity (Steps 1–3, 11):** `*, *::before, *::after { box-sizing: border-box; }`, `4px`/`8px` `rem` spacing, `repeat(auto-fit, minmax(min(100%, 18rem), 1fr))`, `min-inline-size: 0`, `100dvh`, `>= 1rem` form inputs, and `0px` horizontal overflow at `320px`.\n"
        "3. **Typography & Focal Hierarchy (Steps 2, 5):** Zoom-safe `clamp(min_rem, base_rem + vw, max_rem)`, `45ch–75ch` prose (`65ch` default), `tabular-nums` on metrics/currency, and ONE solid primary CTA per view.\n"
        "4. **Primitives, Finite Async States & Feedback (Steps 7–9):** Native `<button type=\"...\">`/`<a>`/`<label>`/`<dialog>`, all 8 control states, `0 CLS` `.ds-btn` loading stack, finite 4-state async views (`loading | empty | error | populated`), and `role=\"status\"` vs `role=\"alert\"`.\n"
        "5. **Compositor Motion (Step 10):** Animate ONLY `transform`/`opacity` (`90ms` press, `190ms` exit, `240ms` enter), `@starting-style` + `allow-discrete` overlays, `@media (hover: hover)` hover guards, and `@media (prefers-reduced-motion: reduce)` parity.\n"
        "6. **WCAG 2.2 AA & 15-Rule Anti-AI-Slop Gate (Steps 12, 14):** Semantic landmarks (`<header>`, `<nav>`, `<main>`, `<footer>`), skip-link, `>= 4.5:1` text & `>= 3:1` UI/focus contrast, `24px` AA / `44px` comfortable targets, never block paste on auth inputs (WCAG 3.3.8), and ZERO P0 AI-slop tells (no chrome emojis `🚀✨🔥`, no purple-to-pink gradients, no `<div onClick>`, no `focus:outline-none` without `:focus-visible`, no `transition-all`, no `/placeholder.svg` or `Lorem ipsum`).\n"
    )


def render_virtual_roadmap_md() -> str:
    """Synthesize `[skills/dev/frontend/00-frontend-dev-skill.md]` from Friday's
    hard-coded v3.0.0 7-Layer, 14-Skill (`0A`..`14`) engine."""
    sections = [
        "# FRONTEND ENGINEERING ENGINE v3.0.0 — DESIGN-SYSTEM SKILL LIBRARY (HARD-CODED CORE)",
        "",
        "Friday's core front-end engineering engine (`frontend_engine` v3.0.0) embeds all **7 cooperating layers**",
        "and **14 skills** (`0A`, `0B`, `1`..`14`) directly in Python for deterministic generation and validation.",
        "Only `_docs`, `motion`, and `ui-design` remain as optional on-disk aesthetic packs under `skills/dev/frontend/`.",
        "",
        "## Canonical CSS `@layer` Contract",
        f"`{CANONICAL_CSS_LAYER}`",
        "",
        "## Mandatory Execution Sequence (`0A` -> `14`)",
    ]
    for rs in ROADMAP_STEPS:
        sections.append(f"- **Step {rs.step} (`{rs.skill_id}` — {rs.layer}):** {rs.summary}")
    sections.append("")

    for p in PILLARS:
        sections.append(f"## {p.title} (`{p.id}` — Step {p.order})")
        sections.append(f"**Layer:** {p.layer}")
        sections.append(f"**Objective:** {p.objective}")
        sections.append("### Non-Negotiable Engine Rules")
        for r in p.rules:
            sections.append(f"- {r}")
        sections.append("### Blocked Anti-Patterns")
        for ap in p.anti_patterns:
            sections.append(f"- {ap}")
        if p.css_contract:
            sections.append("```css")
            sections.append(p.css_contract)
            sections.append("```")
        sections.append("")

    sections.append("## Researched Sector -> Archetype Direction Library")
    for sec, meta in ARCHETYPE_LIBRARY.items():
        sections.append(
            f"- **`{sec}` -> `{meta['archetype']}`** ({meta['label']} — ref: {meta['reference_bar']})"
        )
    sections.append("")
    sections.append("## Compiled Baseline W3C DTCG 2025.10 Token Sheet (`tokens.css`)")
    sections.append("```css")
    sections.append(compile_tokens_to_css().strip())
    sections.append("```")
    return "\n".join(sections)


render_master_doctrine_markdown = render_virtual_roadmap_md


def render_virtual_motion_library_md(motion_dir: str = "") -> str:
    """Synthesize `[skills/dev/frontend/10-motion-library.md]` pairing on-disk
    `skills/dev/frontend/motion/` components with Layer 4 compositor motion laws."""
    available: list[str] = []
    if motion_dir and os.path.isdir(motion_dir):
        for entry in sorted(os.listdir(motion_dir)):
            if entry.startswith(("_", ".")):
                continue
            full = os.path.join(motion_dir, entry)
            if os.path.isdir(full):
                available.append(f"skills/dev/frontend/motion/{entry}/")
            elif entry.endswith((".tsx", ".ts", ".jsx", ".js")):
                available.append(f"skills/dev/frontend/motion/{entry}")

    lines = [
        "# MOTION COMPONENT LIBRARY & LAYER 4 COMPOSITOR CHOREOGRAPHY (`v3.0.0`)",
        "",
        "- Animate ONLY compositor properties (`transform`, `opacity`); NEVER `transition: all` or `transition-all` (`SLOP-005`).",
        "- Duration tokens: `--duration-press: 90ms`, `--duration-hover: 140ms`, `--duration-exit: 190ms`, `--duration-enter: 240ms`.",
        "- Wrap pointer hover lifts inside `@media (hover: hover) and (pointer: fine)` (`SLOP-014`).",
        "- Honor `@media (prefers-reduced-motion: reduce)` on every animated component.",
        "- Use `@starting-style` + `transition-behavior: allow-discrete` + `overlay` for `<dialog>` and `[popover]` transitions.",
    ]
    if available:
        lines.extend([
            "",
            f"## Available On-Disk Motion Components ({len(available)} entries)",
            *[f"- `{p}`" for p in available[:40]],
        ])
    return "\n".join(lines)


def render_core_skill_index_lines() -> list[str]:
    """Return index lines for `ide_get_dev_skill('frontend')` covering all 14
    hard-coded v3.0.0 skills plus compiled token and Zone 2 virtual artifacts."""
    lines = [
        f"[skills/dev/frontend/{p.id}/SKILL.md] — (Core Engine v3.0.0 · {p.layer}) {p.title}"
        for p in PILLARS
    ]
    lines.extend([
        "[skills/dev/frontend/design-systems-handoff/src/generated/tokens.css] — Compiled W3C DTCG 2025.10 OKLCH `@layer tokens` sheet",
        "[skills/dev/frontend/design-systems-handoff/src/generated/tailwind-v4-theme.css] — Tailwind v4.3 `@theme inline` semantic bridge (`--color-*: initial`)",
        "[skills/dev/frontend/production-system/DESIGN.md] — Living Design System Contract template",
    ])
    return lines


def render_pillar_markdown(slug: str) -> str | None:
    """Render an individual hard-coded skill's `SKILL.md` with YAML frontmatter."""
    p = PILLAR_BY_ID.get(slug)
    if p is None:
        return None
    lines = [
        "---",
        f"name: {p.id}",
        f"description: {p.objective}",
        "---",
        "",
        f"# {p.title} (`{p.id}`)",
        "",
        f"**Execution Step:** {p.order}  ",
        f"**Architecture Layer:** {p.layer}",
        "",
        f"## Core Objective\n{p.objective}",
        "",
        "## Hard-Coded Engine Rules",
        *[f"- {r}" for r in p.rules],
        "",
        "## Blocked Anti-Patterns",
        *[f"- {ap}" for ap in p.anti_patterns],
    ]
    if p.css_contract:
        lines.extend(["", "## Reference CSS Contract", "```css", p.css_contract, "```"])
    return "\n".join(lines)


def resolve_virtual_skill_file(
    rel_path: str,
    motion_dir: str = "",
    shipped_skill_root: str = "",
) -> str | None:
    """Serve hard-coded v3.0.0 frontend engine artifacts (all 14 skills, compiled
    DTCG OKLCH CSS / Tailwind v4 `@theme inline` / `.d.ts` / `.mjs`, `DESIGN.md`,
    and Zone 2 `production-system` primitives) for virtual skill paths."""
    if not motion_dir and shipped_skill_root:
        motion_dir = os.path.join(shipped_skill_root, "frontend", "motion")
    norm = re.sub(r"\\+", "/", (rel_path or "").strip()).lstrip("/")
    if norm.startswith("skills/dev/frontend/"):
        sub = norm[len("skills/dev/frontend/"):]
    elif norm in ("frontend", "00-frontend-dev-skill.md"):
        sub = "00-frontend-dev-skill.md"
    elif norm == "10-motion-library.md":
        sub = "10-motion-library.md"
    else:
        return None

    if sub in ("", "00-frontend-dev-skill.md", "FRONTEND_MASTER.md", "AGENTS.md", "FRONTEND_UI_DESIGN_SYSTEM_ROADMAP.md"):
        return render_virtual_roadmap_md()
    if sub == "10-motion-library.md":
        return render_virtual_motion_library_md(motion_dir)

    if sub.endswith("tokens.css"):
        return compile_tokens_to_css()
    if sub.endswith("tailwind-v4-theme.css"):
        return compile_tokens_to_tailwind_v4()
    if sub.endswith("tokens.d.ts"):
        return compile_tokens_to_dts()
    if sub.endswith("tokens.mjs"):
        return compile_tokens_to_mjs()
    if sub.endswith("primitives.tokens.json"):
        return json.dumps(BASELINE_PRIMITIVE_TOKENS, indent=2)
    if sub.endswith("semantic.light.tokens.json"):
        return json.dumps(BASELINE_SEMANTIC_LIGHT, indent=2)
    if sub.endswith("semantic.dark.tokens.json"):
        return json.dumps(BASELINE_SEMANTIC_DARK, indent=2)
    if sub.endswith("design-system.resolver.json"):
        return json.dumps(DESIGN_SYSTEM_RESOLVER, indent=2)

    if sub.endswith("DESIGN.md"):
        return render_design_md(deal_direction(sector="saas", surface="app"))
    if sub.endswith("taste-archetypes.css"):
        return TASTE_ARCHETYPES_CSS
    if sub.endswith("anti-slop-patterns.css"):
        return ANTI_SLOP_PATTERNS_CSS
    if sub.endswith("Button.tsx"):
        return PRODUCTION_BUTTON_TSX
    if sub.endswith("AsyncRegion.tsx"):
        return PRODUCTION_ASYNC_REGION_TSX

    head = sub.split("/", 1)[0]
    if head in PILLAR_BY_ID:
        return render_pillar_markdown(head)
    return None
