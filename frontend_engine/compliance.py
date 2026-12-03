"""Deterministic Front-End Functional, WCAG 2.2 AA & 15-Rule Anti-AI-Slop
Compliance Gate (`v3.0.0`) hard-coded into Friday's Core Engine.

Audits generated HTML, JSX/TSX, JS/TS, CSS, and W3C DTCG `.tokens.json` files
against:
  - Layer 0 (`design-taste-anti-slop`): All 15 deterministic AI-slop rules
    (`SLOP-001`..`SLOP-015`), blocking on any `P0` tell or `>= 3 HIGH` tells
    (`>= 1 HIGH` when `strict_slop=True`).
  - Layers 1–5: WCAG 2.2 AA unrounded contrast (including `:root` `var(--*)`
    resolution), viewport zoom freedom, heading order, accessible names, WCAG
    2.5.3 Label-in-Name, WCAG 3.3.8 no paste-blocking on auth inputs, nested
    interactive controls, zoom-safe `clamp()`, compositor-only motion, z-index
    bounds, `100dvh`, `@supports` backdrop fallbacks, and `prefers-reduced-motion`.
  - Layer 6 (`design-systems-handoff`): W3C DTCG 2025.10 `$type` / alias / cycle
    / purity integrity + cross-file `:root` custom property collision checks.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Mapping

from .calculators import (
    LAYOUT_THRASHING_PROPERTIES,
    is_zoom_safe_clamp,
    verify_contrast_pair,
)
from .taste import scan_ai_slop
from .tokens import (
    CANONICAL_CSS_LAYER,
    DtcgValidationError,
    flatten_dtcg_tree,
    resolve_dtcg_tokens,
    verify_semantic_contrast_matrix,
)

FRONTEND_EXTENSIONS = frozenset({
    ".html", ".htm", ".css", ".scss", ".jsx", ".tsx", ".js", ".mjs", ".ts", ".vue", ".svelte",
})


@dataclass(frozen=True)
class ComplianceIssue:
    code: str
    pillar: str
    severity: str  # "error" (Tier-1 build blocker) | "warning" (Tier-2 advisory)
    path: str
    message: str
    fix_hint: str
    line: int = 0

    @property
    def rule_id(self) -> str:
        return self.code

    @property
    def file(self) -> str:
        return self.path

    def format_short(self) -> str:
        loc = f"{self.path}:{self.line}" if self.line else self.path
        tag = "ERROR" if self.severity == "error" else "WARN"
        return f"[{tag} {self.code}] {loc} — {self.message} (Fix: {self.fix_hint})"


ComplianceViolation = ComplianceIssue


@dataclass
class ComplianceReport:
    issues: list[ComplianceIssue] = field(default_factory=list)
    files_audited: list[str] = field(default_factory=list)
    slop_counts: dict[str, int] = field(default_factory=lambda: {"P0": 0, "HIGH": 0, "MEDIUM": 0})

    @property
    def violations(self) -> list[ComplianceIssue]:
        return self.issues

    @property
    def checked_files(self) -> int:
        return len(self.files_audited)

    @property
    def errors(self) -> list[ComplianceIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ComplianceIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def passed(self) -> bool:
        return len(self.errors) == 0

    def summary_line(self) -> str:
        status = "PASSED" if self.passed else "FAILED"
        return (
            f"Frontend Engine v3.0.0 Compliance {status}: "
            f"{len(self.errors)} error(s), {len(self.warnings)} warning(s) "
            f"across {len(self.files_audited)} file(s) "
            f"[Slop P0={self.slop_counts.get('P0', 0)} HIGH={self.slop_counts.get('HIGH', 0)} MEDIUM={self.slop_counts.get('MEDIUM', 0)}]"
        )

    def format_gate_failure(self, max_items: int = 12) -> str:
        if self.passed:
            return ""
        ordered = self.errors + self.warnings
        lines = [
            f"Frontend Engine compliance gate failed ({len(self.errors)} blocking error(s), "
            f"{len(self.warnings)} warning(s)). Fix every blocking error before closing this phase:"
        ]
        for item in ordered[:max_items]:
            lines.append(f"  - {item.format_short()}")
        if len(ordered) > max_items:
            lines.append(f"  - ... and {len(ordered) - max_items} more finding(s).")
        return "\n".join(lines)

    format_feedback = format_gate_failure


# ---------------------------------------------------------------------------
# HTML / JSX Semantic, Landmark, Primitive, Auth & Contrast Auditor
# ---------------------------------------------------------------------------
_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
_INLINE_COLOR_RE = re.compile(r"(?:^|;|\{)\s*color\s*:\s*([^;{}]+)", re.I)
_INLINE_BG_RE = re.compile(r"(?:^|;|\{)\s*background(?:-color)?\s*:\s*([^;{}]+)", re.I)
_PASTE_BLOCK_RE = re.compile(
    r"""onPaste\s*=\s*(?:\{\s*\([^)]*\)\s*=>\s*[^}]*preventDefault\s*\(\s*\)|["'][^"']*return\s+false)""",
    re.I,
)


class _HtmlSemanticAuditor(HTMLParser):
    def __init__(self, filename: str, root_vars: Mapping[str, str] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.filename = filename
        self.root_vars = dict(root_vars or {})
        self.issues: list[ComplianceIssue] = []
        self.is_full_document = False
        self.has_main_landmark = False
        self.nav_elements: list[tuple[int, bool]] = []
        self.h1_lines: list[int] = []
        self.heading_levels: list[tuple[int, int]] = []
        self.label_for_ids: set[str] = set()
        self.inputs_needing_label: list[tuple[int, str]] = []
        self._label_depth = 0
        self._interactive_stack: list[tuple[str, int]] = []
        self._control_stack: list[dict[str, Any]] = []
        self._in_script_or_style = 0

    def _resolve_color(self, raw: str) -> str:
        val = raw.split("!important")[0].strip()
        m = re.match(r"^var\(\s*(--[a-zA-Z0-9_-]+)\s*(?:,\s*([^)]+))?\)$", val)
        if m:
            return self.root_vars.get(m.group(1), (m.group(2) or "").strip())
        return val

    def handle_decl(self, decl: str) -> None:
        if decl.lower().startswith("doctype"):
            self.is_full_document = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]

        if t in ("script", "style"):
            self._in_script_or_style += 1
            return
        if t == "html":
            self.is_full_document = True
        if t == "main" or attr_map.get("role", "").lower() == "main":
            self.has_main_landmark = True
        if t == "label":
            self._label_depth += 1
            if attr_map.get("for", "").strip():
                self.label_for_ids.add(attr_map["for"].strip())
        if t == "nav":
            has_lbl = bool(attr_map.get("aria-label", "").strip() or attr_map.get("aria-labelledby", "").strip())
            self.nav_elements.append((line, has_lbl))

        # 1. Viewport zoom lock check (WCAG 1.4.4)
        if t == "meta" and attr_map.get("name", "").lower() == "viewport":
            content = attr_map.get("content", "").lower()
            if "user-scalable=no" in content or "user-scalable=0" in content or re.search(
                r"maximum-scale\s*=\s*1(?:\.0)?(?:\b|,|$)", content
            ):
                self.issues.append(ComplianceIssue(
                    code="FE-HTML-VIEWPORT-LOCK",
                    pillar="responsive-behavior-system",
                    severity="error",
                    path=self.filename,
                    line=line,
                    message="Viewport meta disables user pinch-to-zoom (`user-scalable=no` or `maximum-scale=1`).",
                    fix_hint='Use `<meta name="viewport" content="width=device-width, initial-scale=1">`.',
                ))

        # 2. Insecure http:// subresource check
        for url_attr in ("src", "href"):
            uval = attr_map.get(url_attr, "").strip()
            if t in ("img", "script", "link", "iframe", "video", "audio", "source") and uval.startswith("http://"):
                if not uval.startswith(("http://localhost", "http://127.0.0.1")):
                    self.issues.append(ComplianceIssue(
                        code="FE-NET-INSECURE-HTTP",
                        pillar="core-ui-primitives",
                        severity="error",
                        path=self.filename,
                        line=line,
                        message=f"Insecure `http://` subresource URL `{uval[:60]}` causes mixed-content failures.",
                        fix_hint="Load external assets over `https://` or relative workspace paths.",
                    ))

        # 3. Positive tabindex check (WCAG 2.4.3)
        tabindex_raw = attr_map.get("tabindex", "").strip()
        if tabindex_raw.lstrip("+").isdigit() and int(tabindex_raw) > 0:
            self.issues.append(ComplianceIssue(
                code="FE-A11Y-POSITIVE-TABINDEX",
                pillar="accessibility-a11y-system",
                severity="error",
                path=self.filename,
                line=line,
                message=f'Positive `tabindex="{tabindex_raw}"` hijacks natural DOM focus order.',
                fix_hint='Use `tabindex="0"` or `tabindex="-1"`.',
            ))

        # 4. Image alt attribute check (WCAG 1.1.1)
        if t == "img":
            aria_hidden = attr_map.get("aria-hidden", "").lower() == "true"
            role = attr_map.get("role", "").lower()
            if "alt" not in attr_map and not aria_hidden and role not in ("presentation", "none"):
                self.issues.append(ComplianceIssue(
                    code="FE-HTML-IMG-ALT",
                    pillar="accessibility-a11y-system",
                    severity="error",
                    path=self.filename,
                    line=line,
                    message="`<img>` is missing an `alt` attribute.",
                    fix_hint='Provide descriptive `alt="..."` or `alt=""` for decorative images.',
                ))

        # 5. Nested interactive controls (`<a href><button>` or `<button><a href>`)
        is_interactive = (t == "button") or (t == "a" and "href" in attr_map)
        if is_interactive:
            if self._interactive_stack:
                outer_tag, _ = self._interactive_stack[-1]
                self.issues.append(ComplianceIssue(
                    code="FE-PRIM-NESTED-INTERACTIVE",
                    pillar="core-ui-primitives",
                    severity="error",
                    path=self.filename,
                    line=line,
                    message=f"Interactive `<{t}>` nested inside `<{outer_tag}>` violates HTML5 & ARIA focus semantics.",
                    fix_hint="Separate sibling actions or use CSS stretched-link positioning instead of nesting.",
                ))
            if t not in _VOID_TAGS:
                self._interactive_stack.append((t, line))

        # 6. Explicit `<button type="...">` advisory
        if t == "button" and not attr_map.get("type", "").strip():
            self.issues.append(ComplianceIssue(
                code="FE-PRIM-BUTTON-TYPE",
                pillar="core-ui-primitives",
                severity="warning",
                path=self.filename,
                line=line,
                message="`<button>` omits explicit `type` attribute (defaults to `submit` inside forms).",
                fix_hint='Specify `type="button"` or `type="submit"` explicitly.',
            ))

        # 7. Form input `<label>` association check
        if t in ("input", "select", "textarea"):
            itype = attr_map.get("type", "text").lower()
            if itype not in ("hidden", "submit", "reset", "button", "image"):
                has_aria_lbl = bool(
                    attr_map.get("aria-label", "").strip()
                    or attr_map.get("aria-labelledby", "").strip()
                )
                if not has_aria_lbl and self._label_depth == 0:
                    self.inputs_needing_label.append((line, attr_map.get("id", "").strip()))

        # 8. Data table `<th>` scope advisory
        if t == "th" and not attr_map.get("scope", "").strip():
            self.issues.append(ComplianceIssue(
                code="FE-PRIM-TABLE-SEMANTICS",
                pillar="interactive-data-states",
                severity="warning",
                path=self.filename,
                line=line,
                message="`<th>` omits `scope=\"col\"` or `scope=\"row\"` header association.",
                fix_hint='Add `scope="col"` on column headers and `scope="row"` on row headers.',
            ))

        # 9. Heading hierarchy & single `<h1>` tracking
        if len(t) == 2 and t[0] == "h" and t[1].isdigit():
            lvl = int(t[1])
            if lvl == 1:
                self.h1_lines.append(line)
            self.heading_levels.append((lvl, line))

        # 10. Inline contrast check
        style = attr_map.get("style", "")
        if style:
            fg_m = _INLINE_COLOR_RE.search(style)
            bg_m = _INLINE_BG_RE.search(style)
            if fg_m and bg_m:
                res = verify_contrast_pair(
                    self._resolve_color(fg_m.group(1)),
                    self._resolve_color(bg_m.group(1)),
                    role="body",
                )
                if res is not None and not res.ok:
                    self.issues.append(ComplianceIssue(
                        code="FE-COLOR-CONTRAST",
                        pillar="color-token-system",
                        severity="error",
                        path=self.filename,
                        line=line,
                        message=(
                            f"Inline color `{fg_m.group(1).strip()}` on `{bg_m.group(1).strip()}` "
                            f"yields {res.ratio:.2f}:1 contrast (< {res.required}:1 AA)."
                        ),
                        fix_hint="Use verified `--color-text-*` on `--color-surface-*` OKLCH tokens.",
                    ))

        # 11. Track `<button>` and `<a>` accessible name + WCAG 2.5.3 Label in Name
        if t in ("button", "a") and t not in _VOID_TAGS:
            aria_label = attr_map.get("aria-label", "").strip()
            has_label_attr = bool(
                aria_label
                or attr_map.get("aria-labelledby", "").strip()
                or attr_map.get("title", "").strip()
            )
            self._control_stack.append({
                "tag": t,
                "line": line,
                "has_name": has_label_attr,
                "aria_label": aria_label,
                "visible_text": [],
            })
        elif self._control_stack and t == "img" and attr_map.get("alt", "").strip():
            self._control_stack[-1]["has_name"] = True
        elif self._control_stack and t == "svg" and attr_map.get("aria-label", "").strip():
            self._control_stack[-1]["has_name"] = True

    def handle_data(self, data: str) -> None:
        if self._in_script_or_style:
            return
        if self._control_stack and data.strip():
            self._control_stack[-1]["has_name"] = True
            self._control_stack[-1]["visible_text"].append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style") and self._in_script_or_style > 0:
            self._in_script_or_style -= 1
            return
        if t == "label" and self._label_depth > 0:
            self._label_depth -= 1
        if self._interactive_stack and self._interactive_stack[-1][0] == t:
            self._interactive_stack.pop()
        if self._control_stack and self._control_stack[-1]["tag"] == t:
            ctrl = self._control_stack.pop()
            if not ctrl["has_name"]:
                self.issues.append(ComplianceIssue(
                    code="FE-A11Y-NAMELESS-CONTROL",
                    pillar="accessibility-a11y-system",
                    severity="error",
                    path=self.filename,
                    line=ctrl["line"],
                    message=f"`<{t}>` has no accessible text label (icon-only or empty control).",
                    fix_hint=f'Add visible text, `.sr-only` span, or `aria-label="..."` on `<{t}>`.',
                ))
            elif ctrl["aria_label"] and ctrl["visible_text"]:
                vis = re.sub(r"\s+", " ", " ".join(ctrl["visible_text"])).strip()
                alpha_chars = re.sub(r"[^a-zA-Z]", "", vis)
                if len(alpha_chars) >= 2 and vis.lower() not in ctrl["aria_label"].lower():
                    self.issues.append(ComplianceIssue(
                        code="FE-A11Y-LABEL-IN-NAME",
                        pillar="accessibility-a11y-system",
                        severity="error",
                        path=self.filename,
                        line=ctrl["line"],
                        message=(
                            f'`aria-label="{ctrl["aria_label"]}"` does not contain visible label '
                            f'"{vis}" (violates WCAG 2.2 SC 2.5.3 Label in Name for voice control).'
                        ),
                        fix_hint="Remove redundant `aria-label` or include the exact visible text inside `aria-label`.",
                    ))

    def finalize(self) -> list[ComplianceIssue]:
        if len(self.h1_lines) > 1:
            self.issues.append(ComplianceIssue(
                code="FE-A11Y-HEADING-ORDER",
                pillar="accessibility-a11y-system",
                severity="error",
                path=self.filename,
                line=self.h1_lines[1],
                message=f"Multiple `<h1>` elements ({len(self.h1_lines)}) dilute primary page topic.",
                fix_hint="Keep a single primary `<h1>` per view and use `<h2>`..`<h6>` for sections.",
            ))
        for idx in range(1, len(self.heading_levels)):
            prev_lvl, _ = self.heading_levels[idx - 1]
            curr_lvl, line = self.heading_levels[idx]
            if curr_lvl > prev_lvl + 1:
                self.issues.append(ComplianceIssue(
                    code="FE-A11Y-HEADING-ORDER",
                    pillar="accessibility-a11y-system",
                    severity="error",
                    path=self.filename,
                    line=line,
                    message=f"Heading rank skips from `<h{prev_lvl}>` directly to `<h{curr_lvl}>`.",
                    fix_hint="Maintain sequential heading ranks (`h1 -> h2 -> h3`).",
                ))
        for line, input_id in self.inputs_needing_label:
            if not input_id or input_id not in self.label_for_ids:
                self.issues.append(ComplianceIssue(
                    code="FE-PRIM-INPUT-LABEL",
                    pillar="core-ui-primitives",
                    severity="warning",
                    path=self.filename,
                    line=line,
                    message="Form control has no associated `<label for=\"...\">` or `aria-label`.",
                    fix_hint="Pair every `<input>`/`<select>`/`<textarea>` with a visible `<label>`.",
                ))
        if len(self.nav_elements) >= 2 and any(not has_lbl for _, has_lbl in self.nav_elements):
            first_unlabeled = next(ln for ln, has_lbl in self.nav_elements if not has_lbl)
            self.issues.append(ComplianceIssue(
                code="FE-A11Y-MULTI-NAV-LABEL",
                pillar="navigation-flows-system",
                severity="warning",
                path=self.filename,
                line=first_unlabeled,
                message="Multiple `<nav>` landmarks exist without distinct `aria-label` attributes.",
                fix_hint='Distinguish `<nav aria-label="Primary">` from `<nav aria-label="Footer">`.',
            ))
        if self.is_full_document and not self.has_main_landmark:
            self.issues.append(ComplianceIssue(
                code="FE-HTML-LANDMARKS",
                pillar="navigation-flows-system",
                severity="warning",
                path=self.filename,
                line=1,
                message="Full HTML document has no `<main>` landmark.",
                fix_hint='Wrap primary view content in `<main id="main-content" tabindex="-1">`.',
            ))
        return self.issues


# ---------------------------------------------------------------------------
# CSS Token, Motion, Contrast, Layout & Responsive Auditor
# ---------------------------------------------------------------------------
_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_RULE_BLOCK_RE = re.compile(r"([^{}@][^{}]*)\{([^{}]*)\}")
_MINMAX_PX_RE = re.compile(r"minmax\(\s*(\d+(?:\.\d+)?)px\s*,", re.I)
_CLAMP_FONT_RE = re.compile(r"font-size\s*:\s*(clamp\([^;{}]+\))", re.I)
_PURE_VW_FONT_RE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)vw\s*(?:;|!|$)", re.I)
_ZINDEX_RE = re.compile(r"z-index\s*:\s*(\d+)", re.I)
_ROOT_PROP_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;{}]+)")


def extract_root_css_vars(css_text: str) -> dict[str, str]:
    """Extract `--custom-prop: value` declarations from `:root` blocks."""
    out: dict[str, str] = {}
    clean = _COMMENT_RE.sub("", css_text or "")
    for m in re.finditer(r":root(?![a-zA-Z0-9_-])[^{]*\{([^}]*)\}", clean):
        for pm in _ROOT_PROP_RE.finditer(m.group(1)):
            out[pm.group(1).strip()] = pm.group(2).strip()
    return out


def verify_canonical_css_layers(css_text: str) -> bool:
    """Return True if `css_text` declares the canonical v3.0.0 9-layer `@layer` order."""
    return CANONICAL_CSS_LAYER in (css_text or "")


def audit_css_content(
    css_text: str,
    filename: str = "styles.css",
    shared_root_vars: Mapping[str, str] | None = None,
) -> list[ComplianceIssue]:
    """Audit CSS for contrast (including `:root` `var(--*)` resolution), dark-mode
    invert hacks, zoom-safe `clamp()`, compositor motion, z-index wars, `100dvh`,
    `box-sizing`, `@supports` backdrop fallbacks, and `prefers-reduced-motion`."""
    if not css_text or not css_text.strip():
        return []

    stripped = _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), css_text)
    local_vars = extract_root_css_vars(stripped)
    root_vars = {**dict(shared_root_vars or {}), **local_vars}
    issues: list[ComplianceIssue] = []

    def _line_of(offset: int) -> int:
        return stripped.count("\n", 0, offset) + 1

    def _resolve_val(raw: str) -> str:
        val = raw.split("!important")[0].strip()
        for _ in range(4):
            m = re.match(r"^var\(\s*(--[a-zA-Z0-9_-]+)\s*(?:,\s*([^)]+))?\)$", val)
            if not m:
                break
            val = root_vars.get(m.group(1), (m.group(2) or "").strip())
        return val

    # 1. `box-sizing: border-box` reset advisory on standalone stylesheets
    if filename.lower().endswith(".css") and len(stripped.strip()) > 120 and "box-sizing" not in stripped:
        issues.append(ComplianceIssue(
            code="FE-CSS-BOX-SIZING",
            pillar="grid-spacing-system",
            severity="warning",
            path=filename,
            line=1,
            message="Stylesheet omits `*, *::before, *::after { box-sizing: border-box; }` reset.",
            fix_hint="Add `box-sizing: border-box` in `@layer reset` so padding/borders never inflate widths.",
        ))

    # 2. `100vh` without `100dvh` dynamic viewport advisory
    if re.search(r"\b100vh\b", stripped) and not re.search(r"\b100[dsl]vh\b", stripped):
        m_vh = re.search(r"\b100vh\b", stripped)
        issues.append(ComplianceIssue(
            code="FE-RESP-DVH-VIEWPORT",
            pillar="responsive-behavior-system",
            severity="warning",
            path=filename,
            line=_line_of(m_vh.start()) if m_vh else 1,
            message="`100vh` clips beneath mobile dynamic browser toolbars without `100dvh` override.",
            fix_hint="Pair `min-height: 100vh;` with `min-height: 100dvh;`.",
        ))

    # 3. `filter: invert(1)` dark-mode hack
    m_inv = re.search(r"filter\s*:\s*invert\(", stripped, re.I)
    if m_inv:
        issues.append(ComplianceIssue(
            code="FE-COLOR-INVERT-DARKMODE",
            pillar="color-token-system",
            severity="error",
            path=filename,
            line=_line_of(m_inv.start()),
            message="`filter: invert(...)` dark-mode hack corrupts media, shadows, and brand hues.",
            fix_hint="Use semantic `[data-theme=\"dark\"]` OKLCH surface/ink token overrides.",
        ))

    # 4. Rigid pixel minmax() >= 280px without min(100%, ...)
    for m in _MINMAX_PX_RE.finditer(stripped):
        px = float(m.group(1))
        if px >= 280.0:
            issues.append(ComplianceIssue(
                code="FE-CSS-UNSAFE-MINMAX",
                pillar="grid-spacing-system",
                severity="warning",
                path=filename,
                line=_line_of(m.start()),
                message=f"`minmax({m.group(1)}px, ...)` overflows `320px` mobile viewports horizontally.",
                fix_hint=f"Wrap track minimum with `min(100%, {round(px / 16, 3):g}rem)` inside `minmax(...)`.",
            ))

    # 5. Pure viewport font-size or zoom-unsafe `clamp()`
    for m in _PURE_VW_FONT_RE.finditer(stripped):
        issues.append(ComplianceIssue(
            code="FE-TYPE-UNSAFE-CLAMP",
            pillar="typography-system",
            severity="error",
            path=filename,
            line=_line_of(m.start()),
            message=f"`font-size: {m.group(1)}vw` freezes under `200%` browser text zoom (WCAG 1.4.4).",
            fix_hint="Use `clamp(min_rem, base_rem + factor_vw, max_rem)` with a `rem` component.",
        ))

    for m in _CLAMP_FONT_RE.finditer(stripped):
        if not is_zoom_safe_clamp(m.group(1)):
            issues.append(ComplianceIssue(
                code="FE-TYPE-UNSAFE-CLAMP",
                pillar="typography-system",
                severity="error",
                path=filename,
                line=_line_of(m.start()),
                message=f"Fluid `{m.group(1)}` omits a `rem`/`em` base in its preferred term, breaking `200%` zoom.",
                fix_hint="Use `clamp(1.5rem, 1rem + 2vw, 3.5rem)` so `rem` scales with user zoom.",
            ))

    # 6. Arbitrary z-index war (> 9999)
    for m in _ZINDEX_RE.finditer(stripped):
        z_val = int(m.group(1))
        if z_val > 9999:
            issues.append(ComplianceIssue(
                code="FE-ELEVATION-ZINDEX-WAR",
                pillar="surface-elevation-system",
                severity="error",
                path=filename,
                line=_line_of(m.start()),
                message=f"Arbitrary `z-index: {z_val}` violates the finite elevation scale (`0..500`).",
                fix_hint="Use `--z-sticky` (100) .. `--z-toast` (500) or native Top Layer `<dialog>`/`[popover]`.",
            ))

    # 7. `backdrop-filter` without `@supports` fallback
    if "backdrop-filter" in stripped and "@supports" not in stripped:
        m_bf = re.search(r"backdrop-filter\s*:", stripped)
        issues.append(ComplianceIssue(
            code="FE-ELEVATION-BACKDROP-FALLBACK",
            pillar="surface-elevation-system",
            severity="warning",
            path=filename,
            line=_line_of(m_bf.start()) if m_bf else 1,
            message="`backdrop-filter` used without an `@supports (backdrop-filter: blur(1px))` fallback.",
            fix_hint="Provide a >= 92% opaque surface fallback and progressive `@supports` enhancement.",
        ))

    # 8. `transition: all` & layout-thrashing animated properties (`@keyframes` / `transition`)
    for m in re.finditer(r"transition(?:-property)?\s*:\s*([^;{}]+)", stripped, re.I):
        raw_t = m.group(1).strip()
        if re.search(r"(?:^|[,\s])all(?:\s|$)", raw_t, re.I):
            issues.append(ComplianceIssue(
                code="FE-MOTION-TRANSITION-ALL",
                pillar="transitions-micro-interactions",
                severity="error",
                path=filename,
                line=_line_of(m.start()),
                message="`transition: all` triggers layout/paint thrashing on resize and theme switches.",
                fix_hint="Restrict transitions to explicit compositor properties (`transform`, `opacity`) or color tokens.",
            ))
        for seg in raw_t.split(","):
            tokens = seg.strip().split()
            if tokens and tokens[0].lower() in LAYOUT_THRASHING_PROPERTIES:
                issues.append(ComplianceIssue(
                    code="FE-MOTION-LAYOUT-THRASH",
                    pillar="transitions-micro-interactions",
                    severity="error",
                    path=filename,
                    line=_line_of(m.start()),
                    message=f"Transitioning layout property `{tokens[0]}` causes 60fps main-thread reflow jank.",
                    fix_hint="Animate `transform: translate3d()/scale()` or `opacity` instead.",
                ))

    for km in re.finditer(r"@keyframes\s+[a-zA-Z0-9_-]+\s*\{([\s\S]*?\})\s*\}", stripped, re.I):
        kf_body = km.group(1)
        for prop_m in re.finditer(r"(?:^|[;{\s])([a-z-]+)\s*:", kf_body, re.I):
            p_name = prop_m.group(1).lower()
            if p_name in LAYOUT_THRASHING_PROPERTIES:
                issues.append(ComplianceIssue(
                    code="FE-MOTION-LAYOUT-THRASH",
                    pillar="transitions-micro-interactions",
                    severity="error",
                    path=filename,
                    line=_line_of(km.start()),
                    message=f"`@keyframes` animates layout-thrashing property `{p_name}`.",
                    fix_hint="Translate off-canvas elements with `transform: translateX(...)` instead of `left`/`top`/`width`.",
                ))
                break

    # 9. Focus outline removed without `:focus-visible`
    has_focus_visible = ":focus-visible" in stripped
    for m in re.finditer(r"([^{}]+)\{([^{}]*outline\s*:\s*(?:none|0)\b[^{}]*)\}", stripped, re.I):
        sel = m.group(1).strip()
        if ":not(:focus-visible)" not in sel and not has_focus_visible:
            issues.append(ComplianceIssue(
                code="FE-A11Y-FOCUS-REMOVED",
                pillar="accessibility-a11y-system",
                severity="error",
                path=filename,
                line=_line_of(m.start()),
                message=f"Selector `{sel[:40]}` removes focus outline without a `:focus-visible` indicator.",
                fix_hint="Use `:focus:not(:focus-visible) { outline: none; }` + `2px solid` `:focus-visible` ring.",
            ))

    # 10. Contrast verification across rule blocks (with `:root` `var(--*)` resolution)
    for m in _RULE_BLOCK_RE.finditer(stripped):
        selector = m.group(1).strip()
        body = m.group(2)
        fg_m = _INLINE_COLOR_RE.search(body)
        bg_m = _INLINE_BG_RE.search(body)
        if fg_m and bg_m:
            fg_resolved = _resolve_val(fg_m.group(1))
            bg_resolved = _resolve_val(bg_m.group(1))
            res = verify_contrast_pair(fg_resolved, bg_resolved, role="body")
            if res is not None and not res.ok:
                issues.append(ComplianceIssue(
                    code="FE-COLOR-CONTRAST",
                    pillar="color-token-system",
                    severity="error",
                    path=filename,
                    line=_line_of(m.start()),
                    message=(
                        f"Selector `{selector[:45]}` pairs `{fg_resolved}` on `{bg_resolved}` "
                        f"({res.ratio:.2f}:1 < {res.required}:1 WCAG AA)."
                    ),
                    fix_hint="Use verified `--color-text-*` / `--color-surface-*` OKLCH tokens.",
                ))

    # 11. `@media (prefers-reduced-motion: reduce)` guard
    has_motion = bool(re.search(r"\b(?:@keyframes|animation\s*:|transition\s*:(?!\s*none))", stripped, re.I))
    if has_motion and "prefers-reduced-motion" not in stripped:
        issues.append(ComplianceIssue(
            code="FE-MOTION-REDUCED-GUARD",
            pillar="transitions-micro-interactions",
            severity="warning",
            path=filename,
            line=1,
            message="Stylesheet defines motion/transitions without `@media (prefers-reduced-motion: reduce)`.",
            fix_hint="Add `@media (prefers-reduced-motion: reduce)` collapsing spatial transforms and durations.",
        ))

    return issues


def audit_html_content(
    html_text: str,
    filename: str = "index.html",
    shared_root_vars: Mapping[str, str] | None = None,
) -> list[ComplianceIssue]:
    """Audit HTML / JSX / TSX markup for WCAG 2.2 AA semantics, landmarks,
    accessible auth (SC 3.3.8), and inline `<style>` blocks."""
    if not html_text or not html_text.strip():
        return []
    issues: list[ComplianceIssue] = []
    ext = os.path.splitext(filename)[1].lower()

    for idx, line_txt in enumerate(html_text.splitlines(), start=1):
        if "<input" in line_txt and _PASTE_BLOCK_RE.search(line_txt):
            issues.append(ComplianceIssue(
                code="FE-A11Y-AUTH-PASTE-LOCK",
                pillar="accessibility-a11y-system",
                severity="error",
                path=filename,
                line=idx,
                message="Blocking paste (`onPaste preventDefault / return false`) on `<input>` violates WCAG 2.2 SC 3.3.8.",
                fix_hint="Allow password managers and clipboard paste on all authentication and form inputs.",
            ))

    if ext in (".html", ".htm"):
        inline_vars: dict[str, str] = dict(shared_root_vars or {})
        style_blocks: list[tuple[int, str]] = []
        for m in re.finditer(r"<style\b[^>]*>([\s\S]*?)</style>", html_text, re.I):
            start_line = html_text.count("\n", 0, m.start()) + 1
            css_chunk = m.group(1)
            inline_vars.update(extract_root_css_vars(css_chunk))
            style_blocks.append((start_line, css_chunk))

        auditor = _HtmlSemanticAuditor(filename, root_vars=inline_vars)
        try:
            auditor.feed(html_text)
            issues.extend(auditor.finalize())
        except Exception:
            pass

        for start_line, css_chunk in style_blocks:
            for ci in audit_css_content(css_chunk, filename, shared_root_vars=inline_vars):
                issues.append(ComplianceIssue(
                    code=ci.code,
                    pillar=ci.pillar,
                    severity=ci.severity,
                    path=filename,
                    line=(ci.line + start_line - 1) if ci.line else start_line,
                    message=ci.message,
                    fix_hint=ci.fix_hint,
                ))
    else:
        if re.search(r"user-scalable\s*=\s*(?:no|0)", html_text, re.I):
            issues.append(ComplianceIssue(
                code="FE-HTML-VIEWPORT-LOCK",
                pillar="responsive-behavior-system",
                severity="error",
                path=filename,
                line=1,
                message="Viewport disables pinch-to-zoom (`user-scalable=no`).",
                fix_hint="Allow unrestricted user zoom (`width=device-width, initial-scale=1`).",
            ))
    return issues


# ---------------------------------------------------------------------------
# DTCG `.tokens.json` Auditor
# ---------------------------------------------------------------------------
def audit_dtcg_json_content(json_text: str, filename: str = "tokens.json") -> list[ComplianceIssue]:
    """Validate W3C DTCG 2025.10 `.tokens.json` files for syntax, `$type`, aliases, and cycles."""
    issues: list[ComplianceIssue] = []
    try:
        parsed = json.loads(json_text)
    except Exception as exc:
        return [ComplianceIssue(
            code="FE-TOKENS-DTCG-INTEGRITY",
            pillar="design-systems-handoff",
            severity="error",
            path=filename,
            line=1,
            message=f"Invalid JSON in token file: {exc}",
            fix_hint="Fix JSON syntax errors.",
        )]
    try:
        flat = flatten_dtcg_tree(parsed)
        is_semantic_only = "semantic" in filename.lower()
        if not is_semantic_only:
            resolved = resolve_dtcg_tokens(flat, enforce_semantic_purity=False)
            for pair in verify_semantic_contrast_matrix(resolved):
                if not pair["ok"]:
                    issues.append(ComplianceIssue(
                        code="FE-COLOR-CONTRAST",
                        pillar="color-token-system",
                        severity="error",
                        path=filename,
                        line=1,
                        message=(
                            f"Token pair `{pair['fg_token']}` on `{pair['bg_token']}` "
                            f"fails AA contrast ({pair['ratio']:.2f}:1 < {pair['required']}:1)."
                        ),
                        fix_hint="Adjust primitive token lightness to meet WCAG 2.2 AA.",
                    ))
    except DtcgValidationError as exc:
        issues.append(ComplianceIssue(
            code="FE-TOKENS-DTCG-INTEGRITY",
            pillar="design-systems-handoff",
            severity="error",
            path=filename,
            line=1,
            message=str(exc),
            fix_hint="Ensure every DTCG token has `$value` + `$type` and valid non-circular `{group.token}` aliases.",
        ))
    return issues


# ---------------------------------------------------------------------------
# Unified Single-File & Multi-File Workspace Compliance Gate (v3.0.0)
# ---------------------------------------------------------------------------
def is_frontend_auditable_path(path: str) -> bool:
    norm = (path or "").lower()
    if norm.endswith(".tokens.json"):
        return True
    _, ext = os.path.splitext(norm)
    return ext in FRONTEND_EXTENSIONS


is_frontend_auditable = is_frontend_auditable_path


def _audit_single_file_issues(
    norm: str,
    content: str,
    shared_root_vars: Mapping[str, str] | None = None,
) -> tuple[list[ComplianceIssue], list[Any]]:
    lower = norm.lower()
    if lower.endswith(".tokens.json"):
        return audit_dtcg_json_content(content, norm), []

    _, ext = os.path.splitext(lower)
    issues: list[ComplianceIssue] = []
    if ext in (".css", ".scss"):
        issues.extend(audit_css_content(content, norm, shared_root_vars=shared_root_vars))
    elif ext in (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"):
        issues.extend(audit_html_content(content, norm, shared_root_vars=shared_root_vars))

    slop_hits = scan_ai_slop(content, norm)
    for sf in slop_hits:
        sev = "error" if sf.severity == "P0" else "warning"
        issues.append(ComplianceIssue(
            code=sf.rule_id,
            pillar="design-taste-anti-slop",
            severity=sev,
            path=norm,
            line=sf.line,
            message=f"[{sf.severity}] {sf.title} — {sf.why}",
            fix_hint=sf.fix,
        ))
    return issues, slop_hits


def audit_file(path: str, content: str) -> ComplianceReport:
    """Audit a single workspace file across WCAG 2.2 AA, CSS/DTCG functional
    rules, AND all 15 `SLOP-001`..`SLOP-015` anti-AI-slop rules."""
    norm = (path or "").replace("\\", "/")
    report = ComplianceReport()
    if not content or not is_frontend_auditable_path(norm):
        return report
    report.files_audited.append(norm)
    issues, slop_hits = _audit_single_file_issues(norm, content)
    report.issues.extend(issues)
    for sf in slop_hits:
        report.slop_counts[sf.severity] = report.slop_counts.get(sf.severity, 0) + 1
    if report.slop_counts.get("HIGH", 0) >= 3:
        report.issues.append(ComplianceIssue(
            code="SLOP-HIGH-THRESHOLD",
            pillar="design-taste-anti-slop",
            severity="error",
            path=norm,
            line=1,
            message=f"Accumulated {report.slop_counts['HIGH']} HIGH-severity AI-slop tells (threshold: 3).",
            fix_hint="Remove generic AI buzzwords, fabricated vanity proof, arbitrary hex utilities, or neon blur blobs.",
        ))
    return report


def _detect_cross_file_root_token_collisions(files: Mapping[str, str]) -> list[ComplianceIssue]:
    """Gate 3 (`verify-workspace.mjs`): flag duplicate `--*` custom properties
    declared inside `:root` across separate CSS files."""
    seen_in_file: dict[str, str] = {}
    collisions: list[ComplianceIssue] = []
    for path, content in sorted(files.items()):
        if not path.lower().endswith(".css") or not content:
            continue
        for prop in extract_root_css_vars(content):
            owner = seen_in_file.get(prop)
            if owner and owner != path:
                collisions.append(ComplianceIssue(
                    code="FE-CSS-TOKEN-COLLISION",
                    pillar="design-systems-handoff",
                    severity="warning",
                    path=path,
                    line=1,
                    message=f"Duplicate `:root` custom property `{prop}` collides with `{owner}`.",
                    fix_hint="Centralize `--*` definitions inside `tokens.css` (`@layer tokens`) so cascade ownership stays unique.",
                ))
                break
            seen_in_file[prop] = path
    return collisions


def audit_workspace_files(
    files: Mapping[str, str],
    *,
    strict_slop: bool = False,
) -> ComplianceReport:
    """Run Friday's full v3.0.0 Front-End Compliance & Anti-AI-Slop Gate across
    a `{rel_path: content}` map."""
    report = ComplianceReport()
    shared_vars: dict[str, str] = {}
    for rel_path, content in sorted(files.items()):
        if rel_path.lower().endswith((".css", ".scss")) and content:
            shared_vars.update(extract_root_css_vars(content))

    for rel_path, content in sorted(files.items()):
        if not content or not is_frontend_auditable_path(rel_path):
            continue
        norm = rel_path.replace("\\", "/")
        report.files_audited.append(norm)
        issues, slop_hits = _audit_single_file_issues(norm, content, shared_root_vars=shared_vars)
        report.issues.extend(issues)
        for sf in slop_hits:
            report.slop_counts[sf.severity] = report.slop_counts.get(sf.severity, 0) + 1

    report.issues.extend(_detect_cross_file_root_token_collisions(files))

    high_limit = 1 if strict_slop else 3
    if report.slop_counts.get("HIGH", 0) >= high_limit:
        report.issues.append(ComplianceIssue(
            code="SLOP-HIGH-THRESHOLD",
            pillar="design-taste-anti-slop",
            severity="error",
            path=report.files_audited[0] if report.files_audited else "workspace",
            line=1,
            message=(
                f"Accumulated {report.slop_counts['HIGH']} HIGH-severity AI-slop tells across workspace "
                f"(threshold: {high_limit})."
            ),
            fix_hint="Eliminate generic AI buzzwords, fabricated vanity proof, arbitrary hex utilities, or neon blur blobs.",
        ))
    return report
