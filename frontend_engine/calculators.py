"""Deterministic mathematical, perceptual-color, typographic, geometric, and
motion-physics calculators for Friday's Core Front-End Engineering Engine.

Encodes the executable formulas from:
- `color-token-system` & `accessibility-a11y-system` (OKLCH/sRGB/HSL parsing,
  alpha compositing, IEC 61966-2-1 relative luminance, unrounded WCAG 2.2 AA/AAA)
- `typography-system` & `grid-spacing-system` (zoom-safe `rem + vw` fluid `clamp()`,
  `@font-face` CLS fallback metric overrides)
- `surface-elevation-system` (concentric radii `R_inner = max(0, R_outer - pad)`,
  unified overhead 2-layer contact + ambient shadows)
- `transitions-micro-interactions` (compositor-only property classification and
  interaction latency / duration budgets)
"""
from __future__ import annotations

import math
import re
from typing import NamedTuple

# ---------------------------------------------------------------------------
# Named CSS colors commonly used alongside tokens
# ---------------------------------------------------------------------------
_NAMED_COLORS: dict[str, tuple[float, float, float, float]] = {
    "white": (1.0, 1.0, 1.0, 1.0),
    "black": (0.0, 0.0, 0.0, 1.0),
    "transparent": (0.0, 0.0, 0.0, 0.0),
}

# WCAG 2.2 AA minimum contrast ratios (strictly unrounded!)
WCAG_AA_THRESHOLDS: dict[str, float] = {
    "body": 4.5,
    "small_text": 4.5,
    "muted_text": 4.5,
    "large_text": 3.0,
    "ui_boundary": 3.0,
    "focus_indicator": 3.0,
    "aaa_body": 7.0,
    "decorative": 1.0,
}

# Motion duration budgets in milliseconds (transitions-micro-interactions)
MOTION_TIMING_BUDGETS: dict[str, tuple[int, int]] = {
    "press": (70, 130),
    "hover": (100, 200),
    "toggle": (120, 200),
    "popover": (120, 220),
    "drawer": (180, 320),
    "modal": (180, 320),
    "page": (220, 450),
}
MAX_UI_TRANSITION_MS: int = 600
MAX_STAGGER_STEP_MS: int = 50
MAX_STAGGER_TOTAL_MS: int = 200
EXIT_DURATION_MULTIPLIER: float = 0.75

COMPOSITOR_SAFE_PROPERTIES: frozenset[str] = frozenset({
    "transform",
    "translate",
    "scale",
    "rotate",
    "opacity",
    "filter",
    "backdrop-filter",
    "clip-path",
    # Paint-only color shifts (safe for micro-states without layout reflow)
    "color",
    "background-color",
    "border-color",
    "outline-color",
    "box-shadow",
    "fill",
    "stroke",
    # Progressive disclosure exception (0fr -> 1fr)
    "grid-template-rows",
    "visibility",
})

LAYOUT_THRASHING_PROPERTIES: frozenset[str] = frozenset({
    "width",
    "height",
    "min-width",
    "max-width",
    "min-height",
    "max-height",
    "top",
    "right",
    "bottom",
    "left",
    "inset",
    "inset-block",
    "inset-inline",
    "margin",
    "margin-top",
    "margin-right",
    "margin-bottom",
    "margin-left",
    "margin-inline",
    "margin-block",
    "padding",
    "padding-top",
    "padding-right",
    "padding-bottom",
    "padding-left",
    "padding-inline",
    "padding-block",
    "border-width",
    "font-size",
    "line-height",
    "letter-spacing",
})


class ContrastResult(NamedTuple):
    ok: bool
    ratio: float
    required: float
    role: str
    fg: str
    bg: str


# ---------------------------------------------------------------------------
# Color parsing (Hex, RGB/RGBA, HSL/HSLA, OKLCH) & WCAG 2.2 Contrast
# ---------------------------------------------------------------------------
def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _parse_alpha(token: str) -> float | None:
    t = token.strip()
    if not t:
        return 1.0
    try:
        if t.endswith("%"):
            return _clamp01(float(t[:-1]) / 100.0)
        return _clamp01(float(t))
    except ValueError:
        return None


def _parse_rgb_channel(token: str) -> float | None:
    t = token.strip()
    try:
        if t.endswith("%"):
            return _clamp01(float(t[:-1]) / 100.0)
        return _clamp01(float(t) / 255.0)
    except ValueError:
        return None


def _parse_angle_deg(token: str) -> float | None:
    t = token.strip().lower()
    try:
        if t.endswith("deg"):
            return float(t[:-3])
        if t.endswith("rad"):
            return math.degrees(float(t[:-3]))
        if t.endswith("turn"):
            return float(t[:-4]) * 360.0
        if t.endswith("grad"):
            return float(t[:-4]) * 0.9
        return float(t)
    except ValueError:
        return None


def _linear_to_srgb(c: float) -> float:
    c = _clamp01(c)
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _oklch_to_srgb(lightness: float, chroma: float, hue_deg: float) -> tuple[float, float, float]:
    """Convert perceptual OKLCH `(L in 0..1, C >= 0, H in degrees)` to sRGB `0..1`."""
    rad = math.radians(hue_deg % 360.0)
    a = chroma * math.cos(rad)
    b = chroma * math.sin(rad)

    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b

    l_lin = l_ * l_ * l_
    m_lin = m_ * m_ * m_
    s_lin = s_ * s_ * s_

    r_lin = +4.0767416621 * l_lin - 3.3077115913 * m_lin + 0.2309699292 * s_lin
    g_lin = -1.2684380046 * l_lin + 2.6097574011 * m_lin - 0.3413193965 * s_lin
    b_lin = -0.0041960863 * l_lin - 0.7034186147 * m_lin + 1.7076147010 * s_lin

    return (_linear_to_srgb(r_lin), _linear_to_srgb(g_lin), _linear_to_srgb(b_lin))


def _hsl_to_srgb(h_deg: float, s: float, l: float) -> tuple[float, float, float]:
    h = (h_deg % 360.0) / 360.0
    s = _clamp01(s)
    l = _clamp01(l)
    if s == 0.0:
        return (l, l, l)

    def hue_to_rgb(p: float, q: float, t: float) -> float:
        if t < 0.0:
            t += 1.0
        if t > 1.0:
            t -= 1.0
        if t < 1.0 / 6.0:
            return p + (q - p) * 6.0 * t
        if t < 0.5:
            return q
        if t < 2.0 / 3.0:
            return p + (q - p) * (2.0 / 3.0 - t) * 6.0
        return p

    q = l * (1.0 + s) if l < 0.5 else l + s - l * s
    p = 2.0 * l - q
    return (
        hue_to_rgb(p, q, h + 1.0 / 3.0),
        hue_to_rgb(p, q, h),
        hue_to_rgb(p, q, h - 1.0 / 3.0),
    )


def parse_css_color(value: str) -> tuple[float, float, float, float] | None:
    """Parse a CSS color literal (`#hex`, `rgb/rgba`, `hsl/hsla`, `oklch`, or
    basic named keyword) into normalized `(r, g, b, a)` floats in `[0.0, 1.0]`.
    Returns `None` for unresolved `var(...)` or unsupported expressions.
    """
    if not value:
        return None
    raw = value.strip().rstrip(";").strip().lower()
    if raw in _NAMED_COLORS:
        return _NAMED_COLORS[raw]

    if raw.startswith("#"):
        hx = raw[1:]
        try:
            if len(hx) == 3:
                return (
                    int(hx[0] * 2, 16) / 255.0,
                    int(hx[1] * 2, 16) / 255.0,
                    int(hx[2] * 2, 16) / 255.0,
                    1.0,
                )
            if len(hx) == 4:
                return (
                    int(hx[0] * 2, 16) / 255.0,
                    int(hx[1] * 2, 16) / 255.0,
                    int(hx[2] * 2, 16) / 255.0,
                    int(hx[3] * 2, 16) / 255.0,
                )
            if len(hx) == 6:
                return (
                    int(hx[0:2], 16) / 255.0,
                    int(hx[2:4], 16) / 255.0,
                    int(hx[4:6], 16) / 255.0,
                    1.0,
                )
            if len(hx) == 8:
                return (
                    int(hx[0:2], 16) / 255.0,
                    int(hx[2:4], 16) / 255.0,
                    int(hx[4:6], 16) / 255.0,
                    int(hx[6:8], 16) / 255.0,
                )
        except ValueError:
            return None
        return None

    m = re.match(r"^(rgba?|hsla?|oklch)\((.+)\)$", raw)
    if not m:
        return None
    fn, inner = m.group(1), m.group(2).strip()

    alpha = 1.0
    if "/" in inner:
        color_part, alpha_part = inner.split("/", 1)
        parsed_a = _parse_alpha(alpha_part)
        if parsed_a is None:
            return None
        alpha = parsed_a
        tokens = [t for t in re.split(r"[\s,]+", color_part.strip()) if t]
    else:
        tokens = [t for t in re.split(r"[\s,]+", inner) if t]
        if len(tokens) == 4:
            parsed_a = _parse_alpha(tokens[3])
            if parsed_a is None:
                return None
            alpha = parsed_a
            tokens = tokens[:3]

    if len(tokens) != 3:
        return None

    if fn in ("rgb", "rgba"):
        r = _parse_rgb_channel(tokens[0])
        g = _parse_rgb_channel(tokens[1])
        b = _parse_rgb_channel(tokens[2])
        if r is None or g is None or b is None:
            return None
        return (r, g, b, alpha)

    if fn in ("hsl", "hsla"):
        h = _parse_angle_deg(tokens[0])
        if h is None or not tokens[1].endswith("%") or not tokens[2].endswith("%"):
            return None
        try:
            s = float(tokens[1][:-1]) / 100.0
            l = float(tokens[2][:-1]) / 100.0
        except ValueError:
            return None
        r, g, b = _hsl_to_srgb(h, s, l)
        return (r, g, b, alpha)

    if fn == "oklch":
        try:
            l_val = (
                float(tokens[0][:-1]) / 100.0
                if tokens[0].endswith("%")
                else float(tokens[0])
            )
            c_val = (
                (float(tokens[1][:-1]) / 100.0) * 0.4
                if tokens[1].endswith("%")
                else float(tokens[1])
            )
        except ValueError:
            return None
        h_val = 0.0 if tokens[2] == "none" else _parse_angle_deg(tokens[2])
        if h_val is None:
            return None
        r, g, b = _oklch_to_srgb(_clamp01(l_val), max(0.0, c_val), h_val)
        return (r, g, b, alpha)

    return None


def composite_over(
    fg: tuple[float, float, float, float],
    bg: tuple[float, float, float, float],
) -> tuple[float, float, float]:
    """Composite translucent `fg` over opaque `bg` in sRGB space."""
    fa = _clamp01(fg[3])
    if fa >= 0.9999:
        return (fg[0], fg[1], fg[2])
    inv = 1.0 - fa
    return (
        fg[0] * fa + bg[0] * inv,
        fg[1] * fa + bg[1] * inv,
        fg[2] * fa + bg[2] * inv,
    )


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    """Compute WCAG 2.x relative luminance per IEC 61966-2-1."""
    lin = []
    for ch in rgb[:3]:
        c = _clamp01(ch)
        lin.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def wcag_contrast_ratio(fg: str, bg: str) -> float | None:
    """Compute exact UNROUNDED WCAG 2.2 contrast ratio `(L1 + 0.05) / (L2 + 0.05)`.

    Never rounds `4.48:1` up to `4.5:1`. Composites semi-transparent foregrounds
    against `bg` before computing luminance.
    """
    fg_rgba = parse_css_color(fg)
    bg_rgba = parse_css_color(bg)
    if fg_rgba is None or bg_rgba is None:
        return None
    bg_rgb = (bg_rgba[0], bg_rgba[1], bg_rgba[2])
    fg_rgb = composite_over(fg_rgba, bg_rgba)
    l1 = relative_luminance(fg_rgb)
    l2 = relative_luminance(bg_rgb)
    bright, dark = (l1, l2) if l1 >= l2 else (l2, l1)
    return (bright + 0.05) / (dark + 0.05)


def verify_contrast_pair(fg: str, bg: str, role: str = "body") -> ContrastResult | None:
    """Evaluate `(fg, bg)` against exact WCAG 2.2 AA threshold for `role`."""
    ratio = wcag_contrast_ratio(fg, bg)
    if ratio is None:
        return None
    required = WCAG_AA_THRESHOLDS.get(role, 4.5)
    return ContrastResult(
        ok=(ratio >= required),
        ratio=ratio,
        required=required,
        role=role,
        fg=fg,
        bg=bg,
    )


# ---------------------------------------------------------------------------
# Typography & Spacing: Zoom-Safe Fluid `clamp()` + CLS Fallback Metrics
# ---------------------------------------------------------------------------
def build_fluid_clamp(
    min_rem: float,
    max_rem: float,
    min_vp_px: float = 360.0,
    max_vp_px: float = 1280.0,
    root_px: float = 16.0,
) -> str:
    """Generate a WCAG 1.4.4 zoom-safe CSS `clamp(minRem, interceptRem + slopeVw, maxRem)`."""
    if max_rem <= min_rem or max_vp_px <= min_vp_px or root_px <= 0:
        return f"{round(min_rem, 4):g}rem"
    min_vp_rem = min_vp_px / root_px
    max_vp_rem = max_vp_px / root_px
    slope = (max_rem - min_rem) / (max_vp_rem - min_vp_rem)
    intercept_rem = min_rem - slope * min_vp_rem
    slope_vw = round(slope * 100.0, 2)
    intercept_r = round(intercept_rem, 3)
    min_r = round(min_rem, 4)
    max_r = round(max_rem, 4)
    # Guarantee a non-zero rem component so 200% browser zoom always scales text
    if abs(intercept_r) < 0.01:
        intercept_r = 0.125
    sign = "+" if slope_vw >= 0 else "-"
    return f"clamp({min_r:g}rem, {intercept_r:g}rem {sign} {abs(slope_vw):g}vw, {max_r:g}rem)"


def is_zoom_safe_clamp(expr: str) -> bool:
    """Verify that a CSS `clamp(min, preferred, max)` expression scales under
    200% browser zoom (WCAG 1.4.4).

    A preferred argument containing viewport units (`vw`, `vi`, `vmin`, `vmax`)
    WITHOUT an additive `rem` or `em` term freezes text scaling on browser zoom.
    """
    m = re.search(r"clamp\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)", expr, re.I)
    if not m:
        return True
    preferred = m.group(2).strip().lower()
    has_viewport = bool(re.search(r"\d(?:\.\d+)?\s*(?:vw|vi|svw|lvw|dvw|vmin|vmax)\b", preferred))
    if not has_viewport:
        return True
    has_rem_or_em = bool(re.search(r"(?:[1-9]\d*(?:\.\d+)?|0\.\d+)\s*r?em\b", preferred))
    return has_rem_or_em


def compute_fallback_font_metrics(
    *,
    upm: int,
    ascent: int,
    descent: int,
    line_gap: int = 0,
    x_width_avg: int | None = None,
    fallback_x_width_avg: int | None = None,
) -> dict[str, str]:
    """Compute `@font-face` metric overrides (`ascent-override`, `descent-override`,
    `line-gap-override`, `size-adjust`) to eliminate CLS when web fonts swap.
    """
    if upm <= 0:
        raise ValueError("unitsPerEm (upm) must be > 0")
    scale = 1.0
    if x_width_avg and fallback_x_width_avg and fallback_x_width_avg > 0:
        scale = x_width_avg / fallback_x_width_avg
    denom = upm * scale
    return {
        "size-adjust": f"{round(scale * 100.0, 2):.2f}%",
        "ascent-override": f"{round((abs(ascent) / denom) * 100.0, 2):.2f}%",
        "descent-override": f"{round((abs(descent) / denom) * 100.0, 2):.2f}%",
        "line-gap-override": f"{round((max(0, line_gap) / denom) * 100.0, 2):.2f}%",
    }


# ---------------------------------------------------------------------------
# Surface Geometry & Overhead Elevation Shadows
# ---------------------------------------------------------------------------
def compute_concentric_radius(
    outer_radius_px: float,
    padding_px: float,
    min_radius_px: float = 0.0,
) -> float:
    """Compute concentric inner corner radius `max(min, R_outer - padding)`."""
    return max(min_radius_px, round(outer_radius_px - padding_px, 2))


def build_elevation_shadow(
    level: int = 1,
    shadow_rgb: str = "15 23 42",
    include_specular_top_rim: bool = False,
) -> str:
    """Build a 2-layer (tight contact + diffused ambient) CSS `box-shadow`
    lit from a single overhead light source.
    """
    if level <= 0:
        return "none"
    presets = {
        1: (1, 2, 0.06, 4, 12, 0, 0.08),
        2: (4, 8, 0.08, 16, 32, 0, 0.14),
        3: (8, 16, 0.10, 24, 48, -8, 0.20),
    }
    y1, b1, a1, y2, b2, s2, a2 = presets[min(3, max(1, int(level)))]
    spread = f" {s2}px" if s2 else ""
    layers: list[str] = []
    if include_specular_top_rim:
        layers.append("inset 0 1px 0 0 rgb(255 255 255 / 0.07)")
    layers.append(f"0 {y1}px {b1}px rgb({shadow_rgb} / {a1})")
    layers.append(f"0 {y2}px {b2}px{spread} rgb({shadow_rgb} / {a2})")
    return ", ".join(layers)


# ---------------------------------------------------------------------------
# Motion Property & Duration Classifiers
# ---------------------------------------------------------------------------
def classify_animated_property(prop: str) -> str:
    """Classify a CSS transition/animation property as `'compositor_safe'`,
    `'all_forbidden'`, `'layout_thrashing'`, or `'paint_other'`.
    """
    p = prop.strip().lower()
    if p == "all":
        return "all_forbidden"
    if p in COMPOSITOR_SAFE_PROPERTIES or p.startswith("--"):
        return "compositor_safe"
    if p in LAYOUT_THRASHING_PROPERTIES:
        return "layout_thrashing"
    return "paint_other"


def parse_css_duration_ms(token: str) -> float | None:
    """Parse a CSS duration literal (`150ms`, `0.2s`, `.18s`) into milliseconds."""
    t = token.strip().lower()
    m = re.match(r"^([0-9]*\.?[0-9]+)(ms|s)$", t)
    if not m:
        return None
    val = float(m.group(1))
    return val if m.group(2) == "ms" else val * 1000.0
