"""Layer 0 — Creative Direction Dealer, Quantitative Taste Dials, 15-Rule
Anti-AI-Slop Detector, and Visual-Only Redesign Diff Guard (`v3.0.0`).

Hard-codes the executable engines from `frontend-ui-design-system-3/design-taste-anti-slop`:
  1. `deal_direction()` & `render_design_md()` (from `scripts/deal-direction.mjs`):
     Separates `marketing` vs `app` surface registers across 6 researched sectors
     (`devtools`, `fintech`, `editorial`, `saas`, `commerce`, `healthcare`), deals
     calibrated archetypes (`industrial-mono`, `institutional-cockpit`,
     `warm-editorial`, `precision-swiss`, `organic-commerce`), sets the 3 Taste
     Dials (`DESIGN_VARIANCE`, `MOTION_INTENSITY`, `VISUAL_DENSITY`), applies
     quiet-constraint overrides, and emits `DESIGN.md`.
  2. `scan_ai_slop()` & `audit_slop_files()` (from `scripts/detect-ai-slop.mjs`):
     Deterministic 15-rule (`SLOP-001`..`SLOP-015`) static detector blocking any
     `P0` tell or `3+ HIGH` tells (or `>= 1 HIGH` in `--strict` mode).
  3. `analyze_unified_diff()` & `guard_file_edit()` (from `scripts/diff-guard.mjs`):
     Verifies UI redesign/polish edits never silently drop event handlers, API
     calls, route navigation contracts, or form `name`/`action` bindings.
"""
from __future__ import annotations

import difflib
import os
import re
from dataclasses import dataclass
from typing import Any, Mapping

CHROME_EMOJI_RE = re.compile(
    "[\U0001F680\u2728\U0001F525\u26A1\U0001F4A1\U0001F389"
    "\U0001F3AF\U0001F48E\U0001F916\U0001F9E0\U0001F449\U0001F6E1]"
)

# ---------------------------------------------------------------------------
# 1. Researched Sector & Archetype Direction Library (`deal-direction.mjs` v3.0.0)
# ---------------------------------------------------------------------------
ARCHETYPE_LIBRARY: dict[str, dict[str, Any]] = {
    "devtools": {
        "archetype": "industrial-mono",
        "label": "Industrial Technical & Precision Mono",
        "reference_bar": "Linear, Vercel, Raycast, Zed",
        "fonts": {
            "display": '"Geist", "Inter Fallback", system-ui, sans-serif',
            "body": '"Geist", "Inter Fallback", system-ui, sans-serif',
            "mono": '"Geist Mono", "JetBrains Mono", ui-monospace, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.320 0.020 255)",
            "dark_brand": "oklch(0.880 0.015 255)",
            "accent_signal": "oklch(0.580 0.190 250)",
            "radius_md": "0.375rem",
        },
        "dials": {
            "marketing": {"variance": 7, "motion": 5, "density": 4, "density_attr": "comfortable"},
            "app": {"variance": 2, "motion": 3, "density": 8, "density_attr": "compact"},
        },
        "composition": {
            "marketing": "Asymmetric 7/5 split hero with live interactive CLI/diff frame; hairline grid seams; zero decorative blobs.",
            "app": "Border-separated command workspace; keyboard shortcut kbd hints; zero card-in-card wrappers.",
        },
        "bans": (
            "No purple-to-pink glowing gradients or floating mesh orbs",
            "No serif display headings inside developer workspaces",
            "No stock photos of people pointing at laptops; render real code/diff/telemetry UI",
        ),
    },
    "fintech": {
        "archetype": "institutional-cockpit",
        "label": "High-Trust Institutional & Financial Ledger",
        "reference_bar": "Stripe, Mercury, Ramp, Wise",
        "fonts": {
            "display": '"Plus Jakarta Sans", "Inter Fallback", system-ui, sans-serif',
            "body": '"Inter Variable", "Inter Fallback", system-ui, sans-serif',
            "mono": '"IBM Plex Mono", ui-monospace, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.440 0.145 165)",
            "dark_brand": "oklch(0.740 0.145 165)",
            "accent_signal": "oklch(0.480 0.140 150)",
            "radius_md": "0.5rem",
        },
        "dials": {
            "marketing": {"variance": 5, "motion": 4, "density": 5, "density_attr": "comfortable"},
            "app": {"variance": 2, "motion": 2, "density": 9, "density_attr": "compact"},
        },
        "composition": {
            "marketing": "Left-anchored value thesis paired with live ledger/settlement preview; verified fee/rate breakdown table.",
            "app": "Tabular-nums ledger strip with top hairline rules; Y-axis zero-anchored charts; explicit settlement timestamps.",
        },
        "bans": (
            "Never omit font-variant-numeric: tabular-nums on currency, basis points, or deltas",
            "Never fabricate regulatory badges (SOC2, FDIC, PCI) unless explicitly supplied",
            "Never hide chart axes or require hover-only tooltips to read primary balances",
        ),
    },
    "editorial": {
        "archetype": "warm-editorial",
        "label": "Warm Tactile Craft & Editorial Publishing",
        "reference_bar": "Claude, Notion, Read.cv, Stripe Press",
        "fonts": {
            "display": '"Instrument Serif", Georgia, Cambria, serif',
            "body": '"Source Sans 3", system-ui, -apple-system, sans-serif',
            "mono": '"IBM Plex Mono", ui-monospace, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.465 0.135 42)",
            "dark_brand": "oklch(0.760 0.125 48)",
            "accent_signal": "oklch(0.520 0.145 38)",
            "radius_md": "0.625rem",
        },
        "dials": {
            "marketing": {"variance": 8, "motion": 4, "density": 3, "density_attr": "spacious"},
            "app": {"variance": 4, "motion": 3, "density": 5, "density_attr": "comfortable"},
        },
        "composition": {
            "marketing": "Warm paper canvas (hue 75-85 low chroma), editorial serif display paired with 65ch crisp sans body, generous negative space.",
            "app": "Calm document-first canvas with recessive chrome; serif reserved strictly for document titles, never dense table controls.",
        },
        "bans": (
            "No cold blue-slate defaults on warm editorial surfaces",
            "No heavy drop-shadows; separate planes via warm tonal shifts and 1px ink hairlines",
            "No serif fonts on small buttons, badges, or dense data table cells",
        ),
    },
    "saas": {
        "archetype": "precision-swiss",
        "label": "Swiss Utilitarian Product Architecture",
        "reference_bar": "Figma, Pitch, Cron, Attio",
        "fonts": {
            "display": '"Plus Jakarta Sans", "Inter Fallback", system-ui, sans-serif',
            "body": '"Inter Variable", "Inter Fallback", system-ui, sans-serif',
            "mono": '"SFMono-Regular", Menlo, Consolas, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.505 0.190 258)",
            "dark_brand": "oklch(0.680 0.175 258)",
            "accent_signal": "oklch(0.545 0.215 262)",
            "radius_md": "0.5rem",
        },
        "dials": {
            "marketing": {"variance": 7, "motion": 5, "density": 4, "density_attr": "comfortable"},
            "app": {"variance": 3, "motion": 3, "density": 7, "density_attr": "compact"},
        },
        "composition": {
            "marketing": "12-column Swiss grid with asymmetric 2:1 bento cells (at least 2 cells carry real UI interactive states), single primary CTA.",
            "app": "Split AppShell (16rem local rail + fluid workspace), @container-adaptive widgets, finite loading/empty/error slots.",
        },
        "bans": (
            "No centered sparkle-pill + 3 identical icon-in-circle feature cards",
            "No rainbow status badges competing on the same row",
            "No hollow marketing superlatives ('Supercharge / Unleash / Elevate')",
        ),
    },
    "commerce": {
        "archetype": "organic-commerce",
        "label": "Tactile Merchandising & High-Clarity Commerce",
        "reference_bar": "Aesop, Teenage Engineering, Apple Store, Tracksmith",
        "fonts": {
            "display": '"Outfit", system-ui, sans-serif',
            "body": '"Inter Variable", system-ui, sans-serif',
            "mono": '"Space Mono", ui-monospace, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.360 0.085 152)",
            "dark_brand": "oklch(0.760 0.110 152)",
            "accent_signal": "oklch(0.450 0.120 150)",
            "radius_md": "0.375rem",
        },
        "dials": {
            "marketing": {"variance": 8, "motion": 5, "density": 3, "density_attr": "spacious"},
            "app": {"variance": 4, "motion": 4, "density": 6, "density_attr": "comfortable"},
        },
        "composition": {
            "marketing": "Product photography leads at 4:5 or 16:10 aspect-ratio with zero CLS; price, stock, and primary Buy action visible without scroll.",
            "app": "Sticky order summary with tabular-nums totals, clear shipping/tax disclosure, and 44px +/- quantity steppers.",
        },
        "bans": (
            "No fake countdown urgency timers or fabricated live-viewer popups",
            "No obstructing newsletter modals on initial landing",
            "No truncated product titles hiding variant/size differentiators",
        ),
    },
    "healthcare": {
        "archetype": "precision-swiss",
        "label": "Calm Clinical & High-Contrast Accessible Care",
        "reference_bar": "One Medical, NHS Digital, Oscar",
        "fonts": {
            "display": '"Source Sans 3", system-ui, sans-serif',
            "body": '"Source Sans 3", system-ui, sans-serif',
            "mono": '"IBM Plex Mono", ui-monospace, monospace',
        },
        "tokens": {
            "light_brand": "oklch(0.450 0.125 215)",
            "dark_brand": "oklch(0.750 0.120 215)",
            "accent_signal": "oklch(0.450 0.125 215)",
            "radius_md": "0.5rem",
        },
        "dials": {
            "marketing": {"variance": 3, "motion": 2, "density": 4, "density_attr": "spacious"},
            "app": {"variance": 2, "motion": 2, "density": 5, "density_attr": "comfortable"},
        },
        "composition": {
            "marketing": "AAA-leaning contrast (>= 7:1 body ink), plain 8th-grade reading level copy, immediate appointment/triage primary action.",
            "app": "Explicit <label> forms with zero placeholder-only fields, non-color clinical status icons, generous 44px+ hit targets.",
        },
        "bans": (
            "Quiet constraint override: accessibility & cognitive calm override experimental layout variance",
            "Never convey abnormal lab/triage status by red/green color alone",
            "Never block paste or password managers in patient authentication (WCAG 3.3.8)",
        ),
    },
}


@dataclass(frozen=True)
class DirectionDeal:
    sector: str
    surface: str  # "marketing" | "app"
    archetype: str
    label: str
    design_read: str
    html_attributes: dict[str, str]
    dials: dict[str, int]
    reference_bar: str
    fonts: dict[str, str]
    tokens: dict[str, str]
    composition: str
    bans: tuple[str, ...]


def infer_sector_and_surface(
    task: str,
    build_kind: str = "frontend",
    visual_vibe: str = "",
) -> tuple[str, str, bool]:
    """Infer `(sector, surface, quiet_constraints)` from a user prompt and vibe."""
    text = f"{task or ''} {visual_vibe or ''}".lower()

    quiet = bool(
        re.search(r"\b(medical|clinical|hospital|patient|healthcare|gov|government|public[- ]sector|bank|regulated|accessibility[- ]critical)\b", text)
    )
    if re.search(r"\b(medical|clinical|hospital|patient|health|care|doctor|triage|pharmacy)\b", text):
        sector = "healthcare"
    elif re.search(r"\b(cli|ide|sdk|api|developer|devtools|git|terminal|compiler|observability|logs|deploy|cloud)\b", text):
        sector = "devtools"
    elif re.search(r"\b(fintech|bank|ledger|payment|invoice|payroll|trading|portfolio\s+tracker|crypto|treasury|billing|settlement)\b", text):
        sector = "fintech"
    elif re.search(r"\b(shop|store|ecommerce|e-commerce|sneaker|cart|checkout|merch|fashion|catalog|boutique|product\s+page)\b", text):
        sector = "commerce"
    elif re.search(r"\b(editorial|magazine|blog|journal|article|press|newspaper|essay|book|portfolio|studio|author|serif)\b", text):
        sector = "editorial"
    else:
        sector = "saas"

    is_app = bool(
        re.search(
            r"\b(dashboard|workspace|admin|crm|erp|kanban|ledger|settings|console|portal|queue|table|analytics|monitor|inbox|editor|calculator|tool)\b",
            text,
        )
        or (build_kind == "fullstack" and not re.search(r"\b(landing|marketing|launch\s+page|brochure)\b", text))
    )
    surface = "app" if is_app else "marketing"
    return sector, surface, quiet


def deal_direction(
    *,
    sector: str = "saas",
    surface: str = "app",
    quiet_constraints: bool = False,
) -> DirectionDeal:
    """Deterministically deal an aesthetic archetype, OKLCH token direction,
    and 3 Quantitative Taste Dials (`DESIGN_VARIANCE`, `MOTION_INTENSITY`,
    `VISUAL_DENSITY`)."""
    sec_key = sector if sector in ARCHETYPE_LIBRARY else "saas"
    surf_key = "marketing" if surface == "marketing" else "app"
    entry = ARCHETYPE_LIBRARY[sec_key]
    raw_dials = entry["dials"][surf_key]

    variance = min(3, raw_dials["variance"]) if quiet_constraints else raw_dials["variance"]
    motion = min(2, raw_dials["motion"]) if quiet_constraints else raw_dials["motion"]
    density = raw_dials["density"]
    density_attr = raw_dials["density_attr"]

    design_read = (
        f'Reading this as a {surf_key} interface for {sec_key}, using the '
        f'"{entry["label"]}" ({entry["archetype"]}) direction at {density_attr} density '
        f'(DESIGN_VARIANCE: {variance}, MOTION_INTENSITY: {motion}, VISUAL_DENSITY: {density}).'
    )
    return DirectionDeal(
        sector=sec_key,
        surface=surf_key,
        archetype=entry["archetype"],
        label=entry["label"],
        design_read=design_read,
        html_attributes={
            "data-archetype": entry["archetype"],
            "data-density": density_attr,
            "data-surface": surf_key,
        },
        dials={
            "DESIGN_VARIANCE": variance,
            "MOTION_INTENSITY": motion,
            "VISUAL_DENSITY": density,
        },
        reference_bar=entry["reference_bar"],
        fonts=dict(entry["fonts"]),
        tokens=dict(entry["tokens"]),
        composition=entry["composition"][surf_key],
        bans=tuple(entry["bans"]),
    )


def render_design_md(deal: DirectionDeal) -> str:
    """Render a living `DESIGN.md` contract from a `DirectionDeal`."""
    var_rule = (
        "Asymmetric split / varied bento spans; ban centered 3-equal-card rows"
        if deal.dials["DESIGN_VARIANCE"] >= 6
        else "Strict optical alignment & predictable grid tracks"
    )
    dens_rule = (
        "High-density cockpit: use hairline dividers & tabular-nums, ban box-in-box cards"
        if deal.dials["VISUAL_DENSITY"] >= 7
        else "Balanced breathing room & 65ch prose measure"
    )
    bans_md = "\n".join(f"- **Ban:** {b}" for b in deal.bans)
    return (
        "# DESIGN.md — Living Design System Contract\n\n"
        "> Generated by Friday's hard-coded `frontend_engine` (`design-taste-anti-slop`). Read before modifying UI components.\n\n"
        "## 1. Design Read & Register\n"
        f"- **Declaration:** {deal.design_read}\n"
        f"- **Reference Bar:** {deal.reference_bar}\n"
        f'- **Root HTML Attributes:** `data-archetype="{deal.html_attributes["data-archetype"]}" '
        f'data-density="{deal.html_attributes["data-density"]}"`\n\n'
        "## 2. Quantitative Taste Dials\n"
        "| Dial | Score (1–10) | Operational Rule |\n"
        "| --- | ---: | --- |\n"
        f"| `DESIGN_VARIANCE` | **{deal.dials['DESIGN_VARIANCE']}** | {var_rule} |\n"
        f"| `MOTION_INTENSITY` | **{deal.dials['MOTION_INTENSITY']}** | Compositor-only `transform`/`opacity`; collapse cleanly under `prefers-reduced-motion` |\n"
        f"| `VISUAL_DENSITY` | **{deal.dials['VISUAL_DENSITY']}** | {dens_rule} |\n\n"
        "## 3. Token & Typography Bindings\n"
        f"- **Display Font:** `{deal.fonts['display']}`\n"
        f"- **Body Font:** `{deal.fonts['body']}`\n"
        f"- **Monospace Font:** `{deal.fonts['mono']}`\n"
        f"- **Brand Primary (Light / Dark):** `{deal.tokens['light_brand']}` / `{deal.tokens['dark_brand']}`\n"
        f"- **Base Control Radius (`--radius-md`):** `{deal.tokens['radius_md']}`\n\n"
        "## 4. Composition & Anti-Slop Hard Bans\n"
        f"- **Layout Thesis:** {deal.composition}\n"
        f"{bans_md}\n"
    )


# ---------------------------------------------------------------------------
# 2. Deterministic 15-Rule Anti-AI-Slop Detector (`detect-ai-slop.mjs` v3.0.0)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SlopFinding:
    rule_id: str
    severity: str  # "P0" | "HIGH" | "MEDIUM"
    title: str
    why: str
    fix: str
    file: str
    line: int
    snippet: str


def _strip_comments_preserve_lines(src: str) -> str:
    out = re.sub(r"/\*[\s\S]*?\*/", lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), src)
    out = re.sub(r"<!--[\s\S]*?-->", lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), out)
    out = re.sub(r"(^|[^:])//.*$", r"\1", out, flags=re.M)
    return out


def _strip_embedded_style_and_script(html: str) -> str:
    out = re.sub(r"<style\b[\s\S]*?</style>", lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), html, flags=re.I)
    out = re.sub(r"<script\b[\s\S]*?</script>", lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), out, flags=re.I)
    return out


def scan_ai_slop(raw_content: str, file_path: str = "inline.html") -> list[SlopFinding]:
    """Scan a single frontend file against all 15 `SLOP-001`..`SLOP-015` rules."""
    if not raw_content:
        return []
    norm_path = str(file_path or "inline.html").replace("\\", "/")
    if norm_path.endswith(("detect-ai-slop.mjs", "taste-audit.js")):
        return []
    ext = os.path.splitext(norm_path)[1].lower() or ".html"
    is_css = ext in (".css", ".scss")
    is_markup = ext in (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte")
    is_script_or_jsx = ext in (".js", ".mjs", ".jsx", ".ts", ".tsx")

    raw_lines = raw_content.splitlines()
    masked_raw = re.sub(
        r"<!--\s*slop-ignore-start\s*-->[\s\S]*?<!--\s*slop-ignore-end\s*-->",
        lambda m: re.sub(r"[^\r\n]", " ", m.group(0)),
        raw_content,
    )
    clean = _strip_comments_preserve_lines(masked_raw)
    lines = clean.splitlines()
    findings: list[SlopFinding] = []

    def _ignored(line_no_1based: int) -> bool:
        idx = line_no_1based - 1
        return 0 <= idx < len(raw_lines) and "slop-ignore-line" in raw_lines[idx]

    def _add(rule_id: str, sev: str, title: str, why: str, fix: str, ln: int, snip: str) -> None:
        if not _ignored(ln):
            findings.append(SlopFinding(
                rule_id=rule_id,
                severity=sev,
                title=title,
                why=why,
                fix=fix,
                file=norm_path,
                line=ln,
                snippet=snip[:120],
            ))

    has_focus_visible = "focus-visible" in clean

    for idx, line in enumerate(lines):
        ln = idx + 1
        if _ignored(ln):
            continue
        stripped = line.strip()
        if not stripped:
            continue

        # SLOP-001 (P0): Emoji used as UI chrome / iconography
        if not is_css and CHROME_EMOJI_RE.search(line):
            if re.search(r"<(button|a|h[1-6]|nav|th|span|label|summary)\b", line, re.I) or re.search(
                r"""class(?:Name)?=["'][^"']*(?:btn|badge|pill|nav|chip|tab)""",
                line,
                re.I,
            ):
                _add(
                    "SLOP-001", "P0",
                    "Emoji used as UI chrome / iconography",
                    "Rocket/sparkle/fire emojis inside buttons, badges, headings, or nav links signal generic LLM chrome.",
                    'Remove emojis from UI chrome; use `currentColor` optical SVG primitives (`aria-hidden="true"`).',
                    ln, stripped,
                )

        # SLOP-002 (P0): Unmotivated indigo/purple-to-pink/violet gradient reflex
        if re.search(
            r"from-(?:indigo|purple|violet|fuchsia)-[456]00\s+(?:via-[a-z]+-\d+\s+)?to-(?:purple|pink|fuchsia|cyan|indigo)-[456]00",
            line,
            re.I,
        ) or (
            "linear-gradient(" in line.lower()
            and re.search(r"(#8b5cf6|#a855f7|#6366f1|blueviolet|magenta)", line, re.I)
            and re.search(r"(#ec4899|#06b6d4|#d946ef)", line, re.I)
        ):
            _add(
                "SLOP-002", "P0",
                "Unmotivated AI purple/indigo-to-pink/violet gradient reflex",
                "Indigo -> purple -> pink gradient cascades are the #1 statistical LLM cliché.",
                "Use neutral OKLCH tonal surfaces (`--color-surface-*`) with one deliberate `--color-brand-primary` accent.",
                ln, stripped,
            )

        # SLOP-003 (P0): Unsemantic clickable <div> or <span> control
        if not is_css and re.search(r"<(?:div|span)\b[^>]*\b(?:onClick|onclick|@click)\s*=", line, re.I):
            if not re.search(r"""\brole=["'](?:button|link|tab|menuitem|option|switch)["']""", line, re.I):
                _add(
                    "SLOP-003", "P0",
                    "Unsemantic clickable <div> or <span> control",
                    "Breaks keyboard Tab order, Enter/Space activation, and assistive role announcements.",
                    'Replace with native `<button type="button">` or `<a href="...">`.',
                    ln, stripped,
                )

        # SLOP-004 (P0): Focus indicator stripped without :focus-visible replacement
        if not is_css and re.search(r"\bfocus:outline-none\b", line) and not re.search(r"\bfocus-visible:(?:ring|outline)", line):
            _add(
                "SLOP-004", "P0",
                "Focus indicator stripped without :focus-visible replacement",
                "Removing focus outlines blinds keyboard and switch-device users (WCAG 2.2 SC 2.4.7).",
                "Pair `focus:outline-none` with `focus-visible:outline` or `focus-visible:ring-2`.",
                ln, stripped,
            )
        if is_css and re.search(r"outline\s*:\s*(?:none|0)\b", line, re.I) and not has_focus_visible:
            _add(
                "SLOP-004", "P0",
                "Focus indicator stripped without :focus-visible replacement",
                "Removing focus outlines without `:focus-visible` violates WCAG 2.2 SC 2.4.7.",
                "Provide a 3:1 `:focus-visible` outline + inner halo.",
                ln, stripped,
            )

        # SLOP-005 (P0): Layout-thrashing transition: all / transition-all
        if re.search(r"transition\s*:\s*all\b", line, re.I) or re.search(r"\btransition-all\b", line):
            _add(
                "SLOP-005", "P0",
                "Layout-thrashing transition: all / transition-all",
                "Animating `all` triggers layout/paint recalculations on resize and theme switches.",
                "Restrict transitions to explicit compositor properties (`transform`, `opacity`) or color tokens.",
                ln, stripped,
            )

        # SLOP-006 (P0): Hallucinated placeholder asset or startup-slop filler
        if not is_css and (
            re.search(r"(/placeholder\.(?:svg|jpg|png)|via\.placeholder\.com|lorem ipsum)", line, re.I)
            or re.search(r"\b(SmartFlow|CloudlyAI|NexusSync|SynergyAI|Acme\s+Corp)\b", line)
        ):
            _add(
                "SLOP-006", "P0",
                "Hallucinated placeholder asset or startup-slop brand filler",
                "Broken `/placeholder.svg`, `Lorem ipsum`, and `Acme Corp / SmartFlow / CloudlyAI` signal unfinished template output.",
                "Write domain-authentic copy and real SVG/aspect-ratio media frames.",
                ln, stripped,
            )

        # SLOP-007 (HIGH): Generic AI marketing buzzword cliché
        if not is_css and re.search(
            r"\b(supercharge your|unleash the power|elevate your workflow|unlock the full potential|seamlessly integrate|next-gen(?:eration)?\s+ai|revolutionize the way)\b",
            line,
            re.I,
        ):
            _add(
                "SLOP-007", "HIGH",
                "Generic AI marketing buzzword cliché",
                "Empty superlatives erode product credibility.",
                "State the concrete mechanism, latency, or user outcome in plain prose.",
                ln, stripped,
            )

        # SLOP-009 (HIGH): Textbook chapter-numbering or generic section eyebrow
        if not is_css and re.search(r">\s*(?:SECTION\s*0?\d|CHAPTER\s*0?\d|WHY\s+CHOOSE\s+US|OUR\s+FEATURES)\s*<", line, re.I):
            _add(
                "SLOP-009", "HIGH",
                "Textbook chapter-numbering or generic section eyebrow",
                "Labels like `SECTION 01` or `WHY CHOOSE US` add template noise above headings.",
                "Delete redundant eyebrows or replace with specific domain context.",
                ln, stripped,
            )

        # SLOP-010 (HIGH): Fabricated vanity social proof
        if not is_css and re.search(
            r"\b(trusted by (?:10,000|50,000|100,000|\d+k)\+?\s+(?:teams|companies|developers|users)|no credit card required\s*•\s*14-day free trial)\b",
            line,
            re.I,
        ):
            _add(
                "SLOP-010", "HIGH",
                "Suspicious unverified vanity social proof",
                "Fabricating `Trusted by 10,000+ teams` violates honest product copy.",
                "Omit unverified claims (`NO-PROOF`) or label sample telemetry `(Sample)`.",
                ln, stripped,
            )

        # SLOP-011 (HIGH): Arbitrary Tailwind hex utility or pure #000000 dark canvas
        if re.search(r"\b(?:bg|text|border|ring)-\[#[0-9a-fA-F]{3,8}\]", line) or (
            is_css and re.search(r"background(?:-color)?\s*:\s*#000(?:000)?\s*;", line, re.I)
        ):
            _add(
                "SLOP-011", "HIGH",
                "Arbitrary hex utility or raw #000000 canvas bypassing semantic tokens",
                "Hardcoded `bg-[#...]` utilities and pure `#000000` dark canvases break theme parity and cause halation.",
                "Bind surfaces and ink to semantic `--color-surface-*` and `--color-text-*` OKLCH tokens.",
                ln, stripped,
            )

        # SLOP-012 (HIGH): Decorative floating blur-blob cliché
        if re.search(r"\bblur-3xl\b", line) and re.search(r"\b(?:opacity-[234]0|rounded-full)\b", line):
            _add(
                "SLOP-012", "HIGH",
                "Decorative floating blur-blob / stacked glassmorphism cliché",
                "Blurred neon orbs (`blur-3xl opacity-30`) degrade GPU frame budgets and look templated.",
                "Use crisp tonal surface elevation (`--color-surface-raised`) and `@supports`-guarded sticky blurs.",
                ln, stripped,
            )

        # SLOP-013 (HIGH): Scroll listener mutating React/UI state on main thread
        if is_script_or_jsx and re.search(r"""addEventListener\(\s*["']scroll["']""", line) and re.search(
            r"set[A-Z][a-zA-Z0-9_]*\(", line
        ):
            _add(
                "SLOP-013", "HIGH",
                "React/DOM scroll listener mutating UI state on main thread",
                "Binding window scroll events to React state triggers 60Hz re-renders and breaks sub-200ms INP.",
                "Use CSS `position: sticky`, `IntersectionObserver`, or compositor scroll-driven animations.",
                ln, stripped,
            )

    # SLOP-008 (HIGH): Machine-cadence em-dash overuse (>= 6 in markup)
    if is_markup:
        markup_only = _strip_embedded_style_and_script(clean)
        em_count = 0
        first_ln = 1
        first_snip = ""
        for idx, m_line in enumerate(markup_only.splitlines()):
            hits = re.findall(r"—|&mdash;", m_line)
            if hits:
                if em_count == 0:
                    first_ln = idx + 1
                    first_snip = m_line.strip()[:90]
                em_count += len(hits)
        if em_count >= 6:
            _add(
                "SLOP-008", "HIGH",
                "Machine-cadence em-dash overuse in UI copy",
                f"Found {em_count} em-dashes in UI markup, a classic LLM prose tell.",
                "Split into crisp periods, colons, or concise clauses.",
                first_ln, f'{em_count} em-dashes (first: "{first_snip}")',
            )

    # SLOP-014 (MEDIUM): Unguarded :hover translateY lift
    if is_css and "@media (hover: hover)" not in clean:
        for idx, line in enumerate(lines):
            if ":hover" in line and "translateY(-" in " ".join(lines[idx : idx + 5]):
                _add(
                    "SLOP-014", "MEDIUM",
                    "Unguarded :hover transform lift (sticky touch tap bug)",
                    "Applying `:hover translateY` outside `@media (hover: hover)` sticks after tap on touch screens.",
                    "Wrap pointer hover transforms inside `@media (hover: hover) and (pointer: fine)`.",
                    idx + 1, line.strip(),
                )

    # SLOP-015 (MEDIUM): Nested card-in-card ('box-in-box') structural bloat
    if is_markup:
        m_lines = _strip_embedded_style_and_script(clean).splitlines()
        card_border_re = re.compile(r"""class(?:Name)?=["'][^"']*\b(?:card|rounded-2xl)\b[^"']*\bborder\b""", re.I)
        inline_nested_re = re.compile(
            r"""<(?:div|article|section)[^>]*class(?:Name)?=["'][^"']*\b(?:card|rounded-2xl)\b[^"']*\bborder\b[^>]*>\s*<(?:div|article|section)[^>]*class(?:Name)?=["'][^"']*\b(?:card|rounded-2xl)\b[^"']*\bborder\b""",
            re.I,
        )
        prev_match = -99
        for i, m_line in enumerate(m_lines):
            if card_border_re.search(m_line):
                prev_line_txt = m_lines[i - 1] if i > 0 else ""
                same_line_nested = bool(inline_nested_re.search(m_line))
                multi_line_nested = (
                    i - prev_match <= 4
                    and "</div>" not in prev_line_txt
                    and "</article>" not in prev_line_txt
                )
                if same_line_nested or multi_line_nested:
                    _add(
                        "SLOP-015", "MEDIUM",
                        "Nested card-in-card ('box-in-box') structural bloat",
                        "Nesting bordered rounded cards inside outer bordered cards wastes measure and muddies hierarchy.",
                        "Replace inner boxes with `.cockpit-strip` hairlines (`border-block-start`) or `--color-surface-sunken`.",
                        i + 1, m_line.strip(),
                    )
                    break
                prev_match = i

    return findings


def audit_slop_files(
    files: Mapping[str, str],
    *,
    strict: bool = False,
) -> dict[str, Any]:
    """Audit multiple files with `scan_ai_slop` and evaluate the v3.0.0 gate
    (`0 P0` and `< 3 HIGH`, or `0 HIGH` when `strict=True`)."""
    all_findings: list[SlopFinding] = []
    scanned = 0
    for path, content in sorted(files.items()):
        if not content:
            continue
        scanned += 1
        all_findings.extend(scan_ai_slop(content, path))

    counts = {"P0": 0, "HIGH": 0, "MEDIUM": 0}
    for f in all_findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    blocked = counts["P0"] >= 1 or counts["HIGH"] >= (1 if strict else 3)
    return {
        "scanned_files": scanned,
        "counts": counts,
        "passed": not blocked,
        "findings": all_findings,
    }


# ---------------------------------------------------------------------------
# 3. Visual-Only Redesign Diff Guard (`diff-guard.mjs` v3.0.0)
# ---------------------------------------------------------------------------
_DIFF_GUARD_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("HANDLER", "Event handler binding", re.compile(r"\b(onClick|onSubmit|onChange|onKeyDown|addEventListener)\b")),
    ("NETWORK", "API / network call", re.compile(r"\b(fetch\(|axios\.|useQuery|useMutation|ServerAction)\b")),
    ("ROUTING", "Route navigation contract", re.compile(r"\b(router\.(?:push|replace)|redirect\(|navigate\()")),
    ("FORM_NAME", "Form field name/action contract", re.compile(r"""\b(action=|method=["']post["']|name=["'][a-zA-Z0-9_.-]+["'])""", re.I)),
)


@dataclass(frozen=True)
class DiffGuardWarning:
    contract_type: str
    file: str
    label: str
    removed_line: str


def analyze_unified_diff(diff_text: str) -> list[DiffGuardWarning]:
    """Inspect a unified diff and report any removed event handlers, network
    calls, route transitions, or form `name`/`action` contracts that were not
    preserved in added lines of the same file."""
    removed_by_file: dict[str, list[tuple[str, str, str]]] = {}
    added_by_file: dict[str, list[str]] = {}
    current_file = ""

    for line in (diff_text or "").splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            continue
        if line.startswith(("---", "@@")):
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added_by_file.setdefault(current_file, []).append(line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            raw = line[1:].strip()
            for cid, label, rx in _DIFF_GUARD_PATTERNS:
                m = rx.search(raw)
                if m:
                    removed_by_file.setdefault(current_file, []).append((cid, label, m.group(0), raw[:120]))

    warnings: list[DiffGuardWarning] = []
    for fpath, rem_list in removed_by_file.items():
        added_blob = "\n".join(added_by_file.get(fpath, ()))
        for cid, label, matched_token, raw_snip in rem_list:
            if matched_token not in added_blob:
                warnings.append(DiffGuardWarning(
                    contract_type=cid,
                    file=fpath,
                    label=label,
                    removed_line=raw_snip,
                ))
    return warnings


def guard_file_edit(path: str, before_text: str, after_text: str) -> list[DiffGuardWarning]:
    """Run the Visual-Only Diff Guard across an in-memory before/after edit."""
    if not before_text or before_text == after_text:
        return []
    norm = str(path or "file").replace("\\", "/")
    diff_lines = difflib.unified_diff(
        before_text.splitlines(),
        after_text.splitlines(),
        fromfile=f"a/{norm}",
        tofile=f"b/{norm}",
        n=0,
        lineterm="",
    )
    return analyze_unified_diff("\n".join(diff_lines))
