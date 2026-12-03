"""W3C DTCG 2025.10 Perceptual OKLCH Token Engine, Resolver & Multi-Target
Compiler (`v3.0.0`) hard-coded into Friday's Core Front-End Engineering Engine.

Encodes the upgraded v3.0.0 token spine from `frontend-ui-design-system-3`:
  - Canonical 9-layer cascade header (`CANONICAL_CSS_LAYER`)
  - Perceptual `oklch(...)` Tier-1 primitives (`BASELINE_PRIMITIVE_TOKENS`)
  - Pure `{alias}` Tier-2 Light & Dark semantic sets (`BASELINE_SEMANTIC_LIGHT`,
    `BASELINE_SEMANTIC_DARK`) + W3C DTCG Resolver (`DESIGN_SYSTEM_RESOLVER`)
  - 4 Deterministic Output Targets:
      1. `compile_tokens_to_css()` (`@layer tokens` with Light, OS Dark,
         `[data-theme="dark"]`, `forced-colors: active`, & `prefers-reduced-motion`)
      2. `compile_tokens_to_tailwind_v4()` (`@theme inline` with `--color-*: initial;`
         anti-slop palette lock)
      3. `compile_tokens_to_dts()` (TypeScript `DesignTokenCssVar` & `tokenVar`)
      4. `compile_tokens_to_mjs()` (ESM runtime `SEMANTIC_TOKENS` & `tokenVar`)
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from typing import Any

from .calculators import verify_contrast_pair

ALIAS_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")

CANONICAL_CSS_LAYER = (
    "@layer reset, tokens, base, layout, primitives, patterns, states, motion, utilities;"
)


@dataclass(frozen=True)
class TokenEntry:
    path: str
    css_var: str
    value: str
    token_type: str
    description: str = ""
    deprecated: bool = False


@dataclass(frozen=True)
class ResolvedToken:
    path: str
    css_var: str
    value: str
    css_value: str
    terminal_value: str
    token_type: str
    description: str = ""
    deprecated: bool = False


class DtcgValidationError(ValueError):
    """Raised when a DTCG token tree violates `$type`, alias, cycle, or purity laws."""


DESIGN_SYSTEM_RESOLVER: dict[str, Any] = {
    "name": "Core UI Design System Resolver",
    "version": "2025.10",
    "description": "Maps primitive foundation sets and light/dark semantic modifiers per DTCG Resolver Module 2025.10",
    "sets": {
        "primitives": {"sources": ["./primitives.tokens.json"]},
        "semanticLight": {"sources": ["./semantic.light.tokens.json"]},
        "semanticDark": {"sources": ["./semantic.dark.tokens.json"]},
    },
    "modifiers": {
        "theme": {
            "description": "Color scheme mode matching Figma Variable Modes and CSS [data-theme]",
            "default": "light",
            "contexts": {
                "light": ["primitives", "semanticLight"],
                "dark": ["primitives", "semanticDark"],
            },
        }
    },
    "resolutionOrder": [{"$ref": "#/modifiers/theme"}],
}

# ---------------------------------------------------------------------------
# Hard-coded Tier 1 Perceptual OKLCH Primitive Scale (DTCG 2025.10 v3.0.0)
# ---------------------------------------------------------------------------
BASELINE_PRIMITIVE_TOKENS: dict[str, Any] = {
    "$description": "Tier 1 Primitive Tokens — Perceptual OKLCH palette, spacing, fluid typography, elevation, z-index, motion, and hit-target scales (W3C DTCG 2025.10)",
    "color": {
        "$type": "color",
        "neutral": {
            "0": {"$value": "oklch(1 0 0)", "$description": "Pure white surface base"},
            "50": {"$value": "oklch(0.985 0.002 250)", "$description": "Subtle light canvas"},
            "100": {"$value": "oklch(0.965 0.004 250)", "$description": "Subtle light hover / sunken surface"},
            "200": {"$value": "oklch(0.925 0.006 250)", "$description": "Soft skeleton & subtle fill"},
            "300": {"$value": "oklch(0.865 0.008 250)", "$description": "Decorative structural divider (light)"},
            "400": {"$value": "oklch(0.630 0.012 250)", "$description": "3.49:1+ control border on white"},
            "500": {"$value": "oklch(0.540 0.014 250)", "$description": "High-visibility control border"},
            "600": {"$value": "oklch(0.510 0.014 250)", "$description": "5.50:1+ muted ink on light surfaces"},
            "700": {"$value": "oklch(0.395 0.015 250)", "$description": "Strong neutral foreground"},
            "800": {"$value": "oklch(0.285 0.016 250)", "$description": "Floating dark surface / dark divider"},
            "900": {"$value": "oklch(0.210 0.016 250)", "$description": "Raised dark surface"},
            "950": {"$value": "oklch(0.145 0.014 250)", "$description": "Primary ink (light) / deepest dark canvas"},
        },
        "brand": {
            "100": {"$value": "oklch(0.950 0.035 255)", "$description": "Soft brand highlight surface (light)"},
            "400": {"$value": "oklch(0.720 0.175 262)", "$description": "Dark-mode focus & accent highlight"},
            "500": {"$value": "oklch(0.660 0.185 262)", "$description": "Dark-mode primary hover fill"},
            "600": {"$value": "oklch(0.545 0.215 262)", "$description": "Primary interactive blue (>= 5.18:1 with white)"},
            "700": {"$value": "oklch(0.475 0.205 262)", "$description": "Light-mode primary hover & focus ring (>= 7.02:1 with white)"},
            "800": {"$value": "oklch(0.420 0.155 258)", "$description": "Deep brand info border/ink"},
            "950": {"$value": "oklch(0.240 0.075 260)", "$description": "Dark-mode subtle brand surface"},
        },
        "status": {
            "green100": {"$value": "oklch(0.955 0.045 150)", "$description": "Light success alert surface"},
            "green300": {"$value": "oklch(0.845 0.115 150)", "$description": "Dark success foreground/border"},
            "green700": {"$value": "oklch(0.480 0.140 150)", "$description": "Accessible success solid/border"},
            "green800": {"$value": "oklch(0.395 0.115 150)", "$description": "Light success foreground (>= 7.9:1 on green100)"},
            "green950": {"$value": "oklch(0.245 0.055 150)", "$description": "Dark success alert surface"},
            "amber100": {"$value": "oklch(0.955 0.055 85)", "$description": "Light warning alert surface"},
            "amber300": {"$value": "oklch(0.860 0.115 82)", "$description": "Dark warning foreground/border"},
            "amber800": {"$value": "oklch(0.420 0.110 75)", "$description": "Light warning border/foreground (>= 7.4:1 on amber100)"},
            "amber950": {"$value": "oklch(0.255 0.055 80)", "$description": "Dark warning alert surface"},
            "red100": {"$value": "oklch(0.950 0.045 25)", "$description": "Light danger/error surface"},
            "red300": {"$value": "oklch(0.840 0.115 22)", "$description": "Dark danger foreground/border"},
            "red700": {"$value": "oklch(0.505 0.195 25)", "$description": "Accessible danger solid/border (>= 5.38:1)"},
            "red950": {"$value": "oklch(0.245 0.065 25)", "$description": "Dark danger/error surface"},
        },
    },
    "space": {
        "$type": "dimension",
        "1": {"$value": "0.25rem", "$description": "4px micro gap"},
        "2": {"$value": "0.5rem", "$description": "8px tight inline/control gap"},
        "3": {"$value": "0.75rem", "$description": "12px compact inset"},
        "4": {"$value": "1rem", "$description": "16px base unit"},
        "6": {"$value": "1.5rem", "$description": "24px card inset / cluster gap"},
        "8": {"$value": "2rem", "$description": "32px group separation"},
        "12": {"$value": "3rem", "$description": "48px major section break"},
        "gutter": {"$value": "clamp(1rem, 0.75rem + 1.5vw, 2rem)", "$description": "Zoom-safe fluid viewport gutter"},
        "section": {"$value": "clamp(2rem, 1.5rem + 2.5vw, 4rem)", "$description": "Zoom-safe fluid vertical section rhythm"},
        "containerMax": {"$value": "80rem", "$description": "1280px default macro shell max inline size"},
    },
    "font": {
        "$type": "fontFamily",
        "sans": {
            "$value": '"Inter Variable", "Inter Fallback", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
            "$description": "Primary UI & editorial sans stack with zero-CLS metric fallback",
        },
        "mono": {
            "$value": 'ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace',
            "$description": "Code, token IDs, and fixed-width diagnostics",
        },
    },
    "text": {
        "$type": "dimension",
        "xs": {"$value": "clamp(0.75rem, 0.72rem + 0.15vw, 0.8125rem)", "$description": "12px -> 13px fine metadata"},
        "sm": {"$value": "clamp(0.875rem, 0.84rem + 0.18vw, 0.9375rem)", "$description": "14px -> 15px secondary text"},
        "base": {"$value": "clamp(1rem, 0.96rem + 0.22vw, 1.125rem)", "$description": "16px -> 18px fluid prose baseline"},
        "lg": {"$value": "clamp(1.125rem, 1.05rem + 0.4vw, 1.375rem)", "$description": "18px -> 22px lead / card heading"},
        "xl": {"$value": "clamp(1.375rem, 1.2rem + 0.9vw, 1.875rem)", "$description": "22px -> 30px section heading"},
        "2xl": {"$value": "clamp(1.625rem, 1.35rem + 1.4vw, 2.375rem)", "$description": "26px -> 38px page title"},
        "display": {"$value": "clamp(2rem, 1.5rem + 2.5vw, 3.5rem)", "$description": "32px -> 56px zoom-safe hero display"},
        "uiSm": {"$value": "0.875rem", "$description": "14px stable compact control label"},
        "uiMd": {"$value": "1rem", "$description": "16px stable input/button label (prevents iOS auto-zoom)"},
    },
    "leading": {
        "$type": "number",
        "tight": {"$value": "1.12", "$description": "Display headlines"},
        "snug": {"$value": "1.3", "$description": "Section headings & UI controls"},
        "normal": {"$value": "1.6", "$description": "Body prose (>= 1.5 WCAG 1.4.12)"},
    },
    "weight": {
        "$type": "fontWeight",
        "regular": {"$value": "400"},
        "medium": {"$value": "500"},
        "semibold": {"$value": "600"},
        "bold": {"$value": "700"},
    },
    "measure": {
        "$type": "dimension",
        "narrow": {"$value": "45ch"},
        "prose": {"$value": "65ch", "$description": "Optimal 55-75ch reading line length"},
        "wide": {"$value": "75ch"},
    },
    "radius": {
        "$type": "dimension",
        "xs": {"$value": "0.25rem", "$description": "4px badges & kbd"},
        "sm": {"$value": "0.375rem", "$description": "6px inputs, buttons, chips"},
        "md": {"$value": "0.75rem", "$description": "12px standard cards & popovers"},
        "lg": {"$value": "1rem", "$description": "16px modals, drawers, sheets"},
        "xl": {"$value": "1.5rem", "$description": "24px hero callout shells"},
        "full": {"$value": "9999px", "$description": "Pill badges & avatars"},
    },
    "z": {
        "$type": "number",
        "base": {"$value": "0"},
        "raised": {"$value": "10"},
        "sticky": {"$value": "100"},
        "popover": {"$value": "200"},
        "drawer": {"$value": "300"},
        "modal": {"$value": "400"},
        "toast": {"$value": "500"},
    },
    "duration": {
        "$type": "duration",
        "press": {"$value": "90ms", "$description": "Active press feedback"},
        "hover": {"$value": "140ms", "$description": "Pointer hover transition"},
        "micro": {"$value": "150ms", "$description": "Tooltip, icon & focus state swaps"},
        "exit": {"$value": "190ms", "$description": "Snappy overlay dismissal"},
        "enter": {"$value": "240ms", "$description": "Drawer/dialog entry settle"},
        "continuous": {"$value": "900ms", "$description": "Indeterminate spinner cycle"},
    },
    "ease": {
        "$type": "cubicBezier",
        "enter": {"$value": "cubic-bezier(0.22, 1, 0.36, 1)", "$description": "Decelerates smoothly into rest"},
        "exit": {"$value": "cubic-bezier(0.4, 0, 1, 1)", "$description": "Accelerates cleanly off-screen"},
        "linear": {"$value": "linear", "$description": "Continuous rotation/progress"},
    },
    "target": {
        "$type": "dimension",
        "minAa": {"$value": "1.5rem", "$description": "24px WCAG 2.5.8 Level AA floor"},
        "comfortable": {"$value": "2.75rem", "$description": "44px ergonomic touch standard"},
        "gapMin": {"$value": "0.5rem", "$description": "8px minimum clearance between adjacent targets"},
    },
}

# ---------------------------------------------------------------------------
# Hard-coded Tier 2 Semantic Token Sets (Light & Dark — v3.0.0 Pure Aliases)
# ---------------------------------------------------------------------------
BASELINE_SEMANTIC_LIGHT: dict[str, Any] = {
    "$description": "Tier 2 Semantic Tokens (Light Mode) — Intent aliases only; zero raw literals",
    "color": {
        "$type": "color",
        "brand": {
            "primary": {"$value": "{color.brand.600}", "$description": "Primary action and active accent (>= 5.18:1 with white)"},
            "primaryHover": {"$value": "{color.brand.700}", "$description": "Primary action hover fill (>= 7.02:1 with white)"},
            "subtle": {"$value": "{color.brand.100}", "$description": "Soft brand highlight surface"},
        },
        "surface": {
            "sunken": {"$value": "{color.neutral.100}", "$description": "Recessed well, code block, or table header fill"},
            "canvas": {"$value": "{color.neutral.50}", "$description": "App background canvas"},
            "raised": {"$value": "{color.neutral.0}", "$description": "Card and elevated container surface"},
            "floating": {"$value": "{color.neutral.0}", "$description": "Popover, menu, and dialog surface"},
            "subtle": {"$value": "{color.neutral.100}", "$description": "Secondary control & subtle hover surface"},
        },
        "text": {
            "primary": {"$value": "{color.neutral.950}", "$description": "Primary body and heading ink (>= 19:1 AAA)"},
            "muted": {"$value": "{color.neutral.600}", "$description": "Supporting metadata ink (>= 5.5:1 AA)"},
            "onBrand": {"$value": "{color.neutral.0}", "$description": "Foreground text over primary brand fill"},
        },
        "border": {
            "subtle": {"$value": "{color.neutral.300}", "$description": "Decorative structural divider only"},
            "control": {"$value": "{color.neutral.400}", "$description": "Interactive input/button boundary (>= 3:1 WCAG 1.4.11)"},
            "focus": {"$value": "{color.brand.700}", "$description": "Keyboard :focus-visible outer ring"},
        },
        "focus": {
            "halo": {"$value": "{color.neutral.0}", "$description": "Inner high-contrast focus halo ring"},
        },
        "status": {
            "danger": {"$value": "{color.status.red700}", "$description": "Destructive solid action & error border role"},
            "dangerBg": {"$value": "{color.status.red100}", "$description": "Tinted error alert surface"},
            "dangerFg": {"$value": "{color.status.red700}", "$description": "Error alert foreground text (>= 5.38:1)"},
            "success": {"$value": "{color.status.green700}", "$description": "Confirmed solid action & success border role"},
            "successBg": {"$value": "{color.status.green100}", "$description": "Tinted success alert surface"},
            "successFg": {"$value": "{color.status.green800}", "$description": "Success alert foreground text (>= 7.9:1)"},
            "warning": {"$value": "{color.status.amber800}", "$description": "Warning border & icon role"},
            "warningBg": {"$value": "{color.status.amber100}", "$description": "Tinted warning alert surface"},
            "warningFg": {"$value": "{color.status.amber800}", "$description": "Warning alert foreground text (>= 7.4:1)"},
            "info": {"$value": "{color.brand.800}", "$description": "Informational border & icon role"},
            "infoBg": {"$value": "{color.brand.100}", "$description": "Tinted informational alert surface"},
            "infoFg": {"$value": "{color.brand.800}", "$description": "Informational alert foreground text (>= 7.4:1)"},
        },
    },
}

BASELINE_SEMANTIC_DARK: dict[str, Any] = {
    "$description": "Tier 2 Semantic Tokens (Dark Mode) — Tonal elevation steps upward in lightness; component CSS stays untouched",
    "color": {
        "$type": "color",
        "brand": {
            "primary": {"$value": "{color.brand.600}"},
            "primaryHover": {"$value": "{color.brand.500}"},
            "subtle": {"$value": "{color.brand.950}"},
        },
        "surface": {
            "sunken": {"$value": "{color.neutral.950}"},
            "canvas": {"$value": "{color.neutral.950}"},
            "raised": {"$value": "{color.neutral.900}"},
            "floating": {"$value": "{color.neutral.800}"},
            "subtle": {"$value": "{color.neutral.800}"},
        },
        "text": {
            "primary": {"$value": "{color.neutral.50}"},
            "muted": {"$value": "{color.neutral.300}"},
            "onBrand": {"$value": "{color.neutral.0}"},
        },
        "border": {
            "subtle": {"$value": "{color.neutral.800}"},
            "control": {"$value": "{color.neutral.500}"},
            "focus": {"$value": "{color.brand.400}"},
        },
        "focus": {
            "halo": {"$value": "{color.neutral.950}"},
        },
        "status": {
            "danger": {"$value": "{color.status.red300}"},
            "dangerBg": {"$value": "{color.status.red950}"},
            "dangerFg": {"$value": "{color.status.red300}"},
            "success": {"$value": "{color.status.green300}"},
            "successBg": {"$value": "{color.status.green950}"},
            "successFg": {"$value": "{color.status.green300}"},
            "warning": {"$value": "{color.status.amber300}"},
            "warningBg": {"$value": "{color.status.amber950}"},
            "warningFg": {"$value": "{color.status.amber300}"},
            "info": {"$value": "{color.brand.400}"},
            "infoBg": {"$value": "{color.brand.950}"},
            "infoFg": {"$value": "{color.brand.400}"},
        },
    },
}


# ---------------------------------------------------------------------------
# DTCG Tree Flattener, Alias/Cycle/Purity Validator & Multi-Target Compiler
# ---------------------------------------------------------------------------
def _to_kebab(segment: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", segment).lower()


def dot_path_to_css_var(dot_path: str) -> str:
    return "--" + "-".join(_to_kebab(seg) for seg in dot_path.split("."))


def flatten_dtcg_tree(
    obj: dict[str, Any],
    prefix: tuple[str, ...] = (),
    inherited_type: str | None = None,
    out: dict[str, TokenEntry] | None = None,
) -> dict[str, TokenEntry]:
    """Flatten a nested W3C DTCG JSON object into `dot.path -> TokenEntry`."""
    if out is None:
        out = {}
    if not isinstance(obj, dict):
        raise DtcgValidationError("DTCG root must be a JSON object.")

    current_type = obj.get("$type", inherited_type)
    for key, val in obj.items():
        if str(key).startswith("$"):
            continue
        next_path = (*prefix, str(key))
        if isinstance(val, dict) and "$value" in val:
            dot_path = ".".join(next_path)
            token_type = val.get("$type") or current_type
            if not token_type:
                raise DtcgValidationError(
                    f'DTCG Validation Error: Token "{dot_path}" is missing an explicit or inherited "$type".'
                )
            out[dot_path] = TokenEntry(
                path=dot_path,
                css_var=dot_path_to_css_var(dot_path),
                value=str(val["$value"]),
                token_type=str(token_type),
                description=str(val.get("$description") or ""),
                deprecated=bool(val.get("$deprecated") or False),
            )
        elif isinstance(val, dict):
            flatten_dtcg_tree(val, next_path, current_type, out)
    return out


def resolve_dtcg_tokens(
    combined_map: dict[str, TokenEntry],
    semantic_keys: set[str] | frozenset[str] = frozenset(),
    *,
    enforce_semantic_purity: bool = True,
) -> dict[str, ResolvedToken]:
    """Validate `{group.token}` aliases (missing targets + cycles) and semantic
    tier purity, returning resolved CSS custom property expressions and terminal values.
    """
    resolved: dict[str, ResolvedToken] = {}

    def verify_no_cycle(dot_path: str, chain: tuple[str, ...] = ()) -> str:
        if dot_path in chain:
            cycle_str = " -> ".join((*chain, dot_path))
            raise DtcgValidationError(f"Circular token alias detected: {cycle_str}")
        entry = combined_map.get(dot_path)
        if entry is None:
            raise DtcgValidationError(
                f'Dangling token alias "{{{dot_path}}}" — target token does not exist.'
            )
        m = ALIAS_RE.match(entry.value.strip())
        if m:
            return verify_no_cycle(m.group(1), (*chain, dot_path))
        return entry.value

    for dot_path, entry in combined_map.items():
        m = ALIAS_RE.match(entry.value.strip())
        if enforce_semantic_purity and dot_path in semantic_keys and not m:
            raise DtcgValidationError(
                f'Semantic Purity Error: "{dot_path}" hardcodes "{entry.value}" instead of aliasing a primitive.'
            )
        terminal = verify_no_cycle(dot_path)
        css_value = f"var({dot_path_to_css_var(m.group(1))})" if m else entry.value
        resolved[dot_path] = ResolvedToken(
            path=entry.path,
            css_var=entry.css_var,
            value=entry.value,
            css_value=css_value,
            terminal_value=terminal,
            token_type=entry.token_type,
            description=entry.description,
            deprecated=entry.deprecated,
        )
    return resolved


def verify_semantic_contrast_matrix(resolved: dict[str, ResolvedToken]) -> list[dict[str, Any]]:
    """Mathematically audit standard semantic foreground/surface/border/status
    pairs against WCAG 2.2 AA (`4.5:1` text, `3.0:1` UI boundaries).
    """
    pairs = (
        ("color.text.primary", "color.surface.canvas", "body"),
        ("color.text.primary", "color.surface.raised", "body"),
        ("color.text.muted", "color.surface.canvas", "muted_text"),
        ("color.text.muted", "color.surface.raised", "muted_text"),
        ("color.text.onBrand", "color.brand.primary", "body"),
        ("color.border.control", "color.surface.canvas", "ui_boundary"),
        ("color.border.control", "color.surface.raised", "ui_boundary"),
        ("color.border.focus", "color.surface.canvas", "focus_indicator"),
        ("color.status.dangerFg", "color.status.dangerBg", "body"),
        ("color.status.successFg", "color.status.successBg", "body"),
        ("color.status.warningFg", "color.status.warningBg", "body"),
        ("color.status.infoFg", "color.status.infoBg", "body"),
    )
    results: list[dict[str, Any]] = []
    for fg_key, bg_key, role in pairs:
        fg_tok = resolved.get(fg_key)
        bg_tok = resolved.get(bg_key)
        if not fg_tok or not bg_tok:
            continue
        cr = verify_contrast_pair(fg_tok.terminal_value, bg_tok.terminal_value, role=role)
        if cr is not None:
            results.append({
                "fg_token": fg_key,
                "bg_token": bg_key,
                "fg_value": fg_tok.terminal_value,
                "bg_value": bg_tok.terminal_value,
                "role": role,
                "ratio": cr.ratio,
                "required": cr.required,
                "ok": cr.ok,
            })
    return results


def compile_tokens_to_css(
    primitives_json: dict[str, Any] | None = None,
    light_json: dict[str, Any] | None = None,
    dark_json: dict[str, Any] | None = None,
) -> str:
    """Compile primitive + light/dark semantic DTCG token dictionaries into
    canonical `@layer tokens` CSS (`:root`, OS dark, `[data-theme="dark"]`,
    `forced-colors: active`, and `prefers-reduced-motion: reduce`).
    """
    prim = flatten_dtcg_tree(copy.deepcopy(primitives_json or BASELINE_PRIMITIVE_TOKENS))
    light_sem = flatten_dtcg_tree(copy.deepcopy(light_json or BASELINE_SEMANTIC_LIGHT))
    dark_sem = flatten_dtcg_tree(copy.deepcopy(dark_json or BASELINE_SEMANTIC_DARK))

    light_resolved = resolve_dtcg_tokens({**prim, **light_sem}, set(light_sem.keys()))
    dark_resolved = resolve_dtcg_tokens({**prim, **dark_sem}, set(dark_sem.keys()))
    dark_overrides = [f"{dark_resolved[dp].css_var}: {dark_resolved[dp].css_value};" for dp in dark_sem]

    lines = [
        "/* AUTO-GENERATED BY FRIDAY CORE FRONTEND ENGINE v3.0.0 (W3C DTCG 2025.10) */",
        "",
        CANONICAL_CSS_LAYER,
        "",
        "@layer tokens {",
        "  :root,",
        '  [data-theme="light"] {',
        "    color-scheme: light;",
    ]
    for tok in light_resolved.values():
        comment = f" /* {tok.description} */" if tok.description else ""
        lines.append(f"    {tok.css_var}: {tok.css_value};{comment}")
    lines.extend(["  }", ""])

    lines.extend([
        "  @media (prefers-color-scheme: dark) {",
        '    :root:not([data-theme="light"]) {',
        "      color-scheme: dark;",
        *[f"      {ov}" for ov in dark_overrides],
        "    }",
        "  }",
        "",
        '  [data-theme="dark"] {',
        "    color-scheme: dark;",
        *[f"    {ov}" for ov in dark_overrides],
        "  }",
        "",
        "  @media (forced-colors: active) {",
        "    :root {",
        "      --color-surface-canvas: Canvas;",
        "      --color-surface-raised: Canvas;",
        "      --color-surface-floating: Canvas;",
        "      --color-text-primary: CanvasText;",
        "      --color-text-muted: CanvasText;",
        "      --color-border-subtle: CanvasText;",
        "      --color-border-control: ButtonBorder;",
        "      --color-border-focus: Highlight;",
        "    }",
        "  }",
        "",
        "  @media (prefers-reduced-motion: reduce) {",
        "    :root {",
        "      --duration-press: 0.01ms;",
        "      --duration-hover: 80ms;",
        "      --duration-micro: 80ms;",
        "      --duration-exit: 80ms;",
        "      --duration-enter: 100ms;",
        "    }",
        "  }",
        "}",
        "",
    ])
    return "\n".join(lines)


def compile_tokens_to_tailwind_v4(
    primitives_json: dict[str, Any] | None = None,
    light_json: dict[str, Any] | None = None,
) -> str:
    """Emit `tailwind-v4-theme.css` (`@theme inline` with `--color-*: initial;`
    wiping raw Tailwind palette slop so only verified semantic tokens exist)."""
    prim = flatten_dtcg_tree(copy.deepcopy(primitives_json or BASELINE_PRIMITIVE_TOKENS))
    light_sem = flatten_dtcg_tree(copy.deepcopy(light_json or BASELINE_SEMANTIC_LIGHT))
    resolved = resolve_dtcg_tokens({**prim, **light_sem}, set(light_sem.keys()))

    lines = [
        "/* AUTO-GENERATED BY FRIDAY CORE FRONTEND ENGINE — Tailwind CSS v4.3+ Semantic Bridge */",
        CANONICAL_CSS_LAYER,
        '@import "./tokens.css";',
        "",
        '@custom-variant dark (&:where([data-theme="dark"], [data-theme="dark"] *));',
        "",
        "@theme inline {",
        "  /* Wipe default Tailwind palette so product code can ONLY use verified semantic tokens */",
        "  --color-*: initial;",
        "",
    ]
    for dp in light_sem:
        t = resolved[dp]
        lines.append(f"  {t.css_var}: var({t.css_var});")
    for dp in prim:
        if dp.startswith(("font.", "radius.", "text.")):
            t = resolved[dp]
            lines.append(f"  {t.css_var}: var({t.css_var});")
    lines.extend(["}", ""])
    return "\n".join(lines)


def compile_tokens_to_dts(
    primitives_json: dict[str, Any] | None = None,
    light_json: dict[str, Any] | None = None,
) -> str:
    """Emit TypeScript `DesignTokenCssVar`, `CssVarReference`, `SEMANTIC_TOKENS`,
    and `tokenVar()` declarations."""
    prim = flatten_dtcg_tree(copy.deepcopy(primitives_json or BASELINE_PRIMITIVE_TOKENS))
    light_sem = flatten_dtcg_tree(copy.deepcopy(light_json or BASELINE_SEMANTIC_LIGHT))
    resolved = resolve_dtcg_tokens({**prim, **light_sem}, set(light_sem.keys()))
    css_vars = [tok.css_var for tok in resolved.values()]
    lines = [
        "// AUTO-GENERATED BY FRIDAY CORE FRONTEND ENGINE v3.0.0",
        "export type DesignTokenCssVar =",
    ]
    for idx, var_name in enumerate(css_vars):
        end = ";" if idx == len(css_vars) - 1 else ""
        lines.append(f'  | "{var_name}"{end}')
    lines.extend([
        "",
        "export type CssVarReference = `var(${DesignTokenCssVar})`;",
        "export declare const SEMANTIC_TOKENS: readonly DesignTokenCssVar[];",
        "export declare function tokenVar(name: DesignTokenCssVar): CssVarReference;",
        "",
    ])
    return "\n".join(lines)


def compile_tokens_to_mjs(
    primitives_json: dict[str, Any] | None = None,
    light_json: dict[str, Any] | None = None,
) -> str:
    """Emit zero-dependency ESM runtime token helper (`tokens.mjs`)."""
    prim = flatten_dtcg_tree(copy.deepcopy(primitives_json or BASELINE_PRIMITIVE_TOKENS))
    light_sem = flatten_dtcg_tree(copy.deepcopy(light_json or BASELINE_SEMANTIC_LIGHT))
    resolved = resolve_dtcg_tokens({**prim, **light_sem}, set(light_sem.keys()))
    sem_vars = [resolved[dp].css_var for dp in light_sem]
    return (
        "// AUTO-GENERATED BY FRIDAY CORE FRONTEND ENGINE v3.0.0 — Runtime Token Helper\n"
        f"export const SEMANTIC_TOKENS = Object.freeze({json.dumps(sem_vars, indent=2)});\n\n"
        "export function tokenVar(name) {\n"
        "  return `var(${name})`;\n"
        "}\n"
    )
