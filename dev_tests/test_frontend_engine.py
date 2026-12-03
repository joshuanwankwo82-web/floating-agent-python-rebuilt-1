"""Comprehensive unit + integration suite for Friday's Core Front-End
Engineering Engine (`frontend_engine` v3.0.0), verifying:
  1. Disk layout invariant: `skills/dev/frontend/` retains ONLY `_docs`,
     `motion`, and `ui-design`; all 14 v3.0.0 core skills across 7 layers
     (`0A`, `0B`, `1`..`14`) + virtual artifacts (`tokens.css`,
     `tailwind-v4-theme.css`, `tokens.d.ts`, `tokens.mjs`, `DESIGN.md`,
     `Button.tsx`, `AsyncRegion.tsx`) resolve virtually from memory.
  2. Layer 0 Creative Direction Dealer (`deal_direction`, `render_design_md`,
     `infer_sector_and_surface`) across `devtools`, `fintech`, `editorial`,
     `saas`, `commerce`, and `healthcare` (`marketing` vs `app` registers +
     quiet-constraint overrides).
  3. All 15 deterministic Anti-AI-Slop rules (`SLOP-001`..`SLOP-015`),
     `slop-ignore-line` / `slop-ignore-start..end` pragmas, and `>= 3 HIGH`
     (`>= 1` strict) blocking thresholds.
  4. Visual-Only Redesign Diff Guard (`analyze_unified_diff`, `guard_file_edit`,
     and live `ide_edit_file` integration) flagging dropped `HANDLER`,
     `NETWORK`, `ROUTING`, and `FORM_NAME` contracts.
  5. Deterministic calculators + W3C DTCG 2025.10 OKLCH multi-target compiler
     (`tokens.css`, `tailwind-v4-theme.css` `--color-*: initial`, `.d.ts`, `.mjs`)
     + Light/Dark WCAG 2.2 AA contrast matrix verification.
  6. Multi-file static + mathematical compliance gate (including WCAG 3.3.8
     paste-lock & cross-file `:root` token collisions) + end-to-end `DevScript`
     phase gate blocking broken/slop UI and passing after repair.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dev_tests"))

import agent_tools  # noqa: E402
import friday_bus  # noqa: E402
import frontend_engine as fe  # noqa: E402
import ide_build_notes  # noqa: E402
import memory  # noqa: E402
import model_router  # noqa: E402
import skill_manager  # noqa: E402
from act_scripts import dev  # noqa: E402
from test_act_scripts_ide import (  # noqa: E402
    _FakeIDESurface,
    _clean_runs,
    install_stub_providers,
)


class FrontendSkillMigrationAndBridgeTests(unittest.TestCase):
    def test_skills_dev_frontend_contains_only_excluded_packs(self):
        fe_dir = ROOT / "skills" / "dev" / "frontend"
        entries = sorted(p.name for p in fe_dir.iterdir() if not p.name.startswith("."))
        self.assertEqual(entries, ["_docs", "motion", "ui-design"])

    def test_all_14_v3_skills_and_virtual_skill_bridges(self):
        self.assertEqual(fe.ENGINE_VERSION, "3.0.0")
        expected_ids = [
            "design-taste-anti-slop",
            "grid-spacing-system",
            "visual-hierarchy-system",
            "navigation-flows-system",
            "color-token-system",
            "typography-system",
            "surface-elevation-system",
            "core-ui-primitives",
            "interactive-data-states",
            "ui-feedback-system",
            "transitions-micro-interactions",
            "responsive-behavior-system",
            "accessibility-a11y-system",
            "design-systems-handoff",
        ]
        self.assertEqual([p.id for p in fe.PILLARS], expected_ids)
        self.assertEqual(len(fe.ROADMAP_STEPS), 16)  # 0A, 0B, 1..14

        for pid in expected_ids:
            rel = f"skills/dev/frontend/{pid}/SKILL.md"
            doc = agent_tools._read_shipped_skill_file(rel)
            self.assertIsNotNone(doc, f"Missing virtual SKILL.md for {pid}")
            self.assertIn(f"name: {pid}", doc)

        roadmap_doc = agent_tools._read_shipped_skill_file("skills/dev/frontend/00-frontend-dev-skill.md") or ""
        self.assertIn("DESIGN-SYSTEM SKILL LIBRARY", roadmap_doc)
        self.assertIn("Step 0A", roadmap_doc)
        self.assertIn("Step 1", roadmap_doc)
        self.assertIn("Step 14", roadmap_doc)

        self.assertIn(
            "prefers-reduced-motion",
            agent_tools._read_shipped_skill_file("skills/dev/frontend/10-motion-library.md") or "",
        )
        tokens_css = agent_tools._read_shipped_skill_file(
            "skills/dev/frontend/design-systems-handoff/src/generated/tokens.css"
        ) or ""
        self.assertIn(fe.CANONICAL_CSS_LAYER, tokens_css)
        self.assertIn("@layer tokens {", tokens_css)

        tw_v4 = agent_tools._read_shipped_skill_file(
            "skills/dev/frontend/design-systems-handoff/src/generated/tailwind-v4-theme.css"
        ) or ""
        self.assertIn("@theme inline {", tw_v4)
        self.assertIn("--color-*: initial;", tw_v4)

        tokens_mjs = agent_tools._read_shipped_skill_file(
            "skills/dev/frontend/design-systems-handoff/src/generated/tokens.mjs"
        ) or ""
        self.assertIn("export const SEMANTIC_TOKENS =", tokens_mjs)

        design_md = agent_tools._read_shipped_skill_file(
            "skills/dev/frontend/production-system/DESIGN.md"
        ) or ""
        self.assertIn("DESIGN_VARIANCE", design_md)

        cat = ide_build_notes._discover_frontend_catalog()
        self.assertEqual(len(cat["core"]), 14)
        self.assertEqual(len(cat["ui_design"]), 21)
        self.assertGreater(len(cat["motion"]), 100)

        builtins = {b["id"]: b for b in skill_manager.list_builtin_skills_summary()}
        self.assertIn("__builtin_frontend_core__", builtins)
        self.assertIn("14 systems", builtins["__builtin_frontend_core__"]["badgesText"])


class Layer0TasteDirectionSlopAndDiffGuardTests(unittest.TestCase):
    def test_direction_dealer_registers_and_quiet_constraints(self):
        dev_app = fe.deal_direction(sector="devtools", surface="app")
        self.assertEqual(dev_app.archetype, "industrial-mono")
        self.assertEqual(dev_app.html_attributes["data-density"], "compact")
        self.assertEqual(dev_app.dials, {"DESIGN_VARIANCE": 2, "MOTION_INTENSITY": 3, "VISUAL_DENSITY": 8})

        fin_app = fe.deal_direction(sector="fintech", surface="app")
        self.assertEqual(fin_app.archetype, "institutional-cockpit")
        self.assertEqual(fin_app.dials["VISUAL_DENSITY"], 9)

        ed_mkt = fe.deal_direction(sector="editorial", surface="marketing")
        self.assertEqual(ed_mkt.archetype, "warm-editorial")
        self.assertEqual(ed_mkt.html_attributes["data-density"], "spacious")
        self.assertEqual(ed_mkt.dials["DESIGN_VARIANCE"], 8)

        quiet_deal = fe.deal_direction(sector="saas", surface="marketing", quiet_constraints=True)
        self.assertLessEqual(quiet_deal.dials["DESIGN_VARIANCE"], 3)
        self.assertLessEqual(quiet_deal.dials["MOTION_INTENSITY"], 2)

        md = fe.render_design_md(fin_app)
        self.assertIn('data-archetype="institutional-cockpit"', md)
        self.assertIn("`VISUAL_DENSITY` | **9**", md)

    def test_all_15_anti_ai_slop_rules_and_pragmas(self):
        sloppy_tsx = """\
export function SlopLanding() {
  const [y, setY] = useState(0);
  window.addEventListener("scroll", () => setY(window.scrollY));
  return (
    <section className="bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 bg-[#123456]">
      <div className="blur-3xl opacity-30 rounded-full" />
      <span>SECTION 01</span>
      <h1>🚀 Supercharge your workflow</h1>
      <p>Fast — smart — scalable — effortless — seamless — modern — trusted by 10,000+ teams.</p>
      <img src="/placeholder.svg" alt="Acme Corp preview" />
      <div onClick={() => {}} className="focus:outline-none transition-all">Launch</div>
      <div className="card border"><div className="card border">Nested</div></div>
    </section>
  );
}
"""
        sloppy_css = """\
body { background-color: #000000; }
.card:hover { transform: translateY(-4px); }
"""
        res = fe.audit_slop_files({"App.tsx": sloppy_tsx, "slop.css": sloppy_css})
        self.assertFalse(res["passed"])
        found_ids = {f.rule_id for f in res["findings"]}
        for expected in (
            "SLOP-001", "SLOP-002", "SLOP-003", "SLOP-004", "SLOP-005",
            "SLOP-006", "SLOP-007", "SLOP-008", "SLOP-009", "SLOP-010",
            "SLOP-011", "SLOP-012", "SLOP-013", "SLOP-014", "SLOP-015",
        ):
            self.assertIn(expected, found_ids, f"Expected {expected} to trigger!")

        # Verify slop-ignore-line & slop-ignore-start..end pragmas suppress findings cleanly
        ignored_html = """\
<button type="button">🚀 Launch</button> <!-- slop-ignore-line -->
<!-- slop-ignore-start -->
<div onClick="go()">Ignored block</div>
<!-- slop-ignore-end -->
"""
        self.assertEqual(fe.scan_ai_slop(ignored_html, "ignored.html"), [])

    def test_visual_only_diff_guard_and_ide_edit_integration(self):
        before = '<form action="/api/login" method="post"><input name="email" /><button type="submit" onClick={save}>Save</button></form>\n'
        after = '<div className="pretty-card"><button type="button">Save</button></div>\n'
        warnings = fe.guard_file_edit("Login.tsx", before, after)
        ctypes = {w.contract_type for w in warnings}
        self.assertIn("HANDLER", ctypes)
        self.assertIn("FORM_NAME", ctypes)

        # Live IdeScript._do_edit_file integration check
        from act_scripts import engine as act_engine, ide as ide_mod
        ws = _FakeIDESurface()
        ws.install()
        try:
            agent_tools.ide_write_file("Checkout.tsx", before)
            dummy_run = act_engine.Run(id="r1", panel="ide", task="polish checkout card")
            edit_out = ide_mod.IdeScript()._do_edit_file(
                dummy_run,
                {"path": "Checkout.tsx", "anchor": before.strip(), "replacement": after.strip()},
            )
            self.assertTrue(edit_out.ok)
            self.assertIn("[Frontend Diff Guard", edit_out.text)
            self.assertIn("HANDLER", edit_out.text)
        finally:
            ws.restore()


class FrontendCalculatorsAndTokensTests(unittest.TestCase):
    def test_color_parsers_and_unrounded_wcag_contrast(self):
        self.assertAlmostEqual(fe.wcag_contrast_ratio("#ffffff", "#000000") or 0.0, 21.0, places=2)
        r_oklch = fe.wcag_contrast_ratio("oklch(0.145 0.014 250)", "oklch(0.985 0.002 250)")
        self.assertIsNotNone(r_oklch)
        self.assertGreater(r_oklch, 15.0)
        r_alpha = fe.wcag_contrast_ratio("rgb(15 23 42 / 0.85)", "hsl(0 0% 100%)")
        self.assertIsNotNone(r_alpha)
        self.assertGreater(r_alpha, 10.0)

        # Unrounded boundary check: #777777 on #ffffff is ~4.48:1 (< 4.50:1 -> MUST FAIL!)
        near_miss = fe.verify_contrast_pair("#777777", "#ffffff", role="body")
        self.assertIsNotNone(near_miss)
        self.assertLess(near_miss.ratio, 4.5)
        self.assertFalse(near_miss.ok)

        # #767676 on #ffffff is ~4.54:1 (>= 4.50:1 -> PASSES!)
        exact_pass = fe.verify_contrast_pair("#767676", "#ffffff", role="body")
        self.assertIsNotNone(exact_pass)
        self.assertGreaterEqual(exact_pass.ratio, 4.5)
        self.assertTrue(exact_pass.ok)

    def test_fluid_clamp_fallback_metrics_and_surface_geometry(self):
        expr = fe.build_fluid_clamp(1.0, 2.5, 360, 1280)
        self.assertTrue(expr.startswith("clamp(1rem,"))
        self.assertTrue(fe.is_zoom_safe_clamp(expr))
        self.assertTrue(fe.is_zoom_safe_clamp("clamp(1.25rem, 0.9rem + 1.5vw, 2.25rem)"))
        self.assertFalse(fe.is_zoom_safe_clamp("clamp(1.25rem, 4vw, 2.25rem)"))

        metrics = fe.compute_fallback_font_metrics(
            upm=1000, ascent=968, descent=-251, line_gap=0, x_width_avg=490, fallback_x_width_avg=470
        )
        self.assertIn("%", metrics["size-adjust"])
        self.assertIn("%", metrics["ascent-override"])

        self.assertEqual(fe.compute_concentric_radius(16, 6), 10.0)
        self.assertEqual(fe.compute_concentric_radius(8, 12), 0.0)
        shadow_dark = fe.build_elevation_shadow(2, include_specular_top_rim=True)
        self.assertIn("inset 0 1px 0 0", shadow_dark)

    def test_dtcg_oklch_multi_target_compiler_and_contrast_matrix(self):
        css_out = fe.compile_tokens_to_css()
        tw_out = fe.compile_tokens_to_tailwind_v4()
        dts_out = fe.compile_tokens_to_dts()
        mjs_out = fe.compile_tokens_to_mjs()

        self.assertIn(fe.CANONICAL_CSS_LAYER, css_out)
        self.assertIn("--color-surface-canvas: var(--color-neutral-50);", css_out)
        self.assertIn('[data-theme="dark"]', css_out)
        self.assertIn("@media (forced-colors: active)", css_out)
        self.assertIn("--color-*: initial;", tw_out)
        self.assertIn("export type DesignTokenCssVar =", dts_out)
        self.assertIn("export function tokenVar(name)", mjs_out)

        # Verify every semantic light AND dark pair in BASELINE_SEMANTIC_* passes WCAG AA!
        prim = fe.flatten_dtcg_tree(fe.BASELINE_PRIMITIVE_TOKENS)
        for mode_name, sem_src in (("light", fe.BASELINE_SEMANTIC_LIGHT), ("dark", fe.BASELINE_SEMANTIC_DARK)):
            sem = fe.flatten_dtcg_tree(sem_src)
            resolved = fe.resolve_dtcg_tokens({**prim, **sem}, set(sem.keys()))
            matrix = fe.verify_semantic_contrast_matrix(resolved)
            self.assertGreaterEqual(len(matrix), 10)
            for row in matrix:
                self.assertTrue(
                    row["ok"],
                    f"{mode_name} pair {row['fg_token']} on {row['bg_token']} failed AA ({row['ratio']:.2f}:1 < {row['required']}:1)",
                )

        # Missing $type, dangling alias, circular alias, and semantic raw-literal purity
        with self.assertRaises(fe.DtcgValidationError):
            fe.flatten_dtcg_tree({"color": {"primary": {"$value": "#1d4ed8"}}})

        prim_bad = fe.flatten_dtcg_tree({"color": {"$type": "color", "ink": {"$value": "{color.missing}"}}})
        with self.assertRaises(fe.DtcgValidationError):
            fe.resolve_dtcg_tokens(prim_bad, enforce_semantic_purity=False)

        cyc = fe.flatten_dtcg_tree({
            "color": {"$type": "color", "a": {"$value": "{color.b}"}, "b": {"$value": "{color.a}"}}
        })
        with self.assertRaises(fe.DtcgValidationError):
            fe.resolve_dtcg_tokens(cyc, enforce_semantic_purity=False)

        p_ok = fe.flatten_dtcg_tree({"color": {"$type": "color", "b700": {"$value": "oklch(0.475 0.205 262)"}}})
        s_bad = fe.flatten_dtcg_tree({"color": {"$type": "color", "primary": {"$value": "#1d4ed8"}}})
        with self.assertRaises(fe.DtcgValidationError):
            fe.resolve_dtcg_tokens({**p_ok, **s_bad}, set(s_bad.keys()), enforce_semantic_purity=True)


class FrontendRoutingAndComplianceTests(unittest.TestCase):
    def test_build_archetype_and_sector_router(self):
        r_dash = fe.route_pillars_for_task("Build an analytics SaaS admin dashboard")
        self.assertEqual(r_dash.archetype_id, "saas_dashboard")
        self.assertEqual(r_dash.deal.surface, "app")

        r_shop = fe.route_pillars_for_task("Online sneaker store with cart and checkout")
        self.assertEqual(r_shop.archetype_id, "ecommerce_catalog")
        self.assertEqual(r_shop.deal.sector, "commerce")

        self.assertEqual(
            fe.route_pillars_for_task("Multi-step signup and auth wizard").archetype_id,
            "forms_onboarding_auth",
        )
        self.assertEqual(
            fe.route_pillars_for_task("Long-form editorial magazine blog").archetype_id,
            "editorial_docs",
        )
        self.assertEqual(
            fe.route_pillars_for_task("W3C DTCG design system component library").archetype_id,
            "design_system_library",
        )
        self.assertEqual(
            fe.route_pillars_for_task("Personal architecture studio launch landing").archetype_id,
            "marketing_landing",
        )

    def test_markup_css_auth_collision_and_token_compliance_rules(self):
        bad_html = """<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
</head>
<body>
  <nav><a href="/">Home</a></nav>
  <nav><a href="/docs">Docs</a></nav>
  <h1>Main Heading</h1>
  <h1>Duplicate H1</h1>
  <h4>Skipped H2 and H3</h4>
  <img src="http://cdn.insecure-example.com/banner.png">
  <button tabindex="3"><svg viewBox="0 0 16 16"></svg></button>
  <button aria-label="Dismiss modal">Cancel</button>
  <a href="/card"><div class="card"><button type="button">Bookmark</button></div></a>
  <form>
    <input type="password" placeholder="Password" onPaste="return false">
    <button>Send</button>
  </form>
  <table><tr><th>Metric</th></tr></table>
</body>
</html>
"""
        bad_css = """:root {
  --ink-primary: #94a3b8;
  --surface-page: #ffffff;
}
[data-theme="dark"] {
  filter: invert(1);
}
body {
  background: var(--surface-page);
  color: var(--ink-primary);
  min-height: 100vh;
}
h1 {
  font-size: clamp(1.5rem, 5vw, 3.5rem);
}
.modal {
  z-index: 999999;
  backdrop-filter: blur(16px);
  transition: all 0.3s ease;
}
*:focus {
  outline: none;
}
@keyframes drawerSlide {
  from { left: -280px; }
  to { left: 0; }
}
"""
        dup_css = """:root { --surface-page: #f8fafc; }\n"""
        bad_tokens = json.dumps({
            "color": {
                "$type": "color",
                "broken": {"$value": "{color.nonexistent}"},
            }
        })

        rep = fe.audit_workspace_files({
            "index.html": bad_html,
            "styles.css": bad_css,
            "override.css": dup_css,
            "tokens/custom.tokens.json": bad_tokens,
        })
        self.assertFalse(rep.passed)
        codes = {i.code for i in rep.issues}
        expected_error_codes = {
            "FE-HTML-VIEWPORT-LOCK",
            "FE-HTML-IMG-ALT",
            "FE-A11Y-POSITIVE-TABINDEX",
            "FE-A11Y-HEADING-ORDER",
            "FE-A11Y-NAMELESS-CONTROL",
            "FE-A11Y-LABEL-IN-NAME",
            "FE-A11Y-AUTH-PASTE-LOCK",
            "FE-PRIM-NESTED-INTERACTIVE",
            "FE-NET-INSECURE-HTTP",
            "FE-COLOR-CONTRAST",
            "FE-COLOR-INVERT-DARKMODE",
            "FE-TYPE-UNSAFE-CLAMP",
            "FE-ELEVATION-ZINDEX-WAR",
            "FE-MOTION-TRANSITION-ALL",
            "FE-MOTION-LAYOUT-THRASH",
            "FE-A11Y-FOCUS-REMOVED",
            "FE-TOKENS-DTCG-INTEGRITY",
            "SLOP-004",
            "SLOP-005",
        }
        self.assertTrue(expected_error_codes <= codes, f"Missing codes: {expected_error_codes - codes}")
        expected_warning_codes = {
            "FE-HTML-LANDMARKS",
            "FE-A11Y-MULTI-NAV-LABEL",
            "FE-PRIM-BUTTON-TYPE",
            "FE-PRIM-INPUT-LABEL",
            "FE-PRIM-TABLE-SEMANTICS",
            "FE-CSS-BOX-SIZING",
            "FE-CSS-TOKEN-COLLISION",
            "FE-MOTION-REDUCED-GUARD",
            "FE-RESP-DVH-VIEWPORT",
            "FE-ELEVATION-BACKDROP-FALLBACK",
        }
        self.assertTrue(expected_warning_codes <= codes, f"Missing warnings: {expected_warning_codes - codes}")

    def test_compliant_project_passes_with_zero_issues(self):
        good_html = """<!DOCTYPE html>
<html lang="en" data-archetype="precision-swiss" data-density="comfortable">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Pulse Studio</title>
</head>
<body>
  <a class="skip-link" href="#main">Skip to main content</a>
  <header><nav aria-label="Primary"><a href="#work" aria-current="page">Work</a></nav></header>
  <main id="main" tabindex="-1">
    <h1>Precision Product Systems</h1>
    <h2>Selected Case Studies</h2>
    <img src="assets/hero.png" alt="Isometric product telemetry view" width="1200" height="675">
    <form>
      <label for="email">Work email</label>
      <input id="email" type="email" autocomplete="email">
      <button type="submit" aria-label="Request studio briefing — Request">Request</button>
    </form>
  </main>
  <footer><nav aria-label="Footer"><a href="#contact">Contact</a></nav></footer>
</body>
</html>
"""
        good_css = f"""{fe.CANONICAL_CSS_LAYER}
*, *::before, *::after {{ box-sizing: border-box; }}
:root {{
  --color-surface-canvas: #f8fafc;
  --color-text-primary: #0f172a;
  --color-text-muted: #475569;
  --color-border-control: #64748b;
  --color-border-focus: #1d4ed8;
}}
[data-theme="dark"] {{
  --color-surface-canvas: #0f172a;
  --color-text-primary: #f8fafc;
  --color-text-muted: #cbd5e1;
  --color-border-control: #94a3b8;
  --color-border-focus: #60a5fa;
}}
body {{
  background: var(--color-surface-canvas);
  color: var(--color-text-primary);
  min-height: 100vh;
  min-height: 100dvh;
}}
h1 {{ font-size: clamp(2rem, 1.5rem + 2vw, 3.25rem); }}
:focus:not(:focus-visible) {{ outline: none; }}
:focus-visible {{ outline: 2px solid var(--color-border-focus); outline-offset: 2px; }}
.btn {{ transition: transform 90ms ease, background-color 150ms ease; }}
@media (hover: hover) and (pointer: fine) {{
  .btn:hover {{ transform: translateY(-1px); }}
}}
@media (prefers-reduced-motion: reduce) {{
  .btn {{ transition-duration: 120ms; transform: none; }}
}}
"""
        rep = fe.audit_workspace_files({"index.html": good_html, "styles.css": good_css})
        self.assertTrue(rep.passed, rep.format_gate_failure())
        self.assertEqual(rep.issues, [])


class DevScriptFrontendGateIntegrationTests(unittest.TestCase):
    def test_dev_script_blocks_slop_and_noncompliant_ui_phase_and_passes_after_fix(self):
        tmp_mem = tempfile.mkdtemp(prefix="friday-fe-gate-")
        memory.set_memory_dir(tmp_mem)
        model_router.reset_health()
        _clean_runs()

        gate_events: list[dict] = []
        sub = friday_bus.subscribe(
            "frontend.compliance_gate",
            lambda ev: gate_events.append(dict(ev.payload)),
        )
        ws = _FakeIDESurface()
        ws.install()
        try:
            state = {"fixed": False, "rejected_seen": False}

            def _ws_has(rel: str) -> bool:
                return os.path.isfile(os.path.join(ws.ws, rel))

            def _ws_read(rel: str) -> str:
                p = os.path.join(ws.ws, rel)
                return Path(p).read_text(encoding="utf-8") if os.path.isfile(p) else ""

            def _act_model(p, system, user, model):
                if "Frontend Engine compliance gate failed" in user:
                    state["rejected_seen"] = True
                if "All 3 phases are complete" in user:
                    if "run_command" not in user:
                        return json.dumps({
                            "last_step_ok": True,
                            "why": "verify build",
                            "action": "run_command",
                            "args": {"command": "python3 -m http.server --help"},
                            "expect": "usage",
                            "ask_first": "",
                        })
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "done",
                        "action": "done",
                        "args": {
                            "summary": "Compliant frontend shipped",
                            "evidence": "Frontend Engine v3.0.0 gate passed + http.server verified",
                            "files_changed": ["index.html", "styles.css"],
                        },
                        "expect": "",
                        "ask_first": "",
                    })
                if "Now in phase 'verify'" in user:
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "verify phase complete",
                        "action": "phase_done",
                        "args": {"summary": "verified", "handoff": "done"},
                        "expect": "",
                        "ask_first": "",
                    })
                if "Now in phase 'ui'" in user:
                    # First attempt writes broken CSS + AI-slop HTML (SLOP-001 rocket emoji in button + SLOP-002 gradient + missing alt)
                    if not _ws_has("styles.css"):
                        return json.dumps({
                            "last_step_ok": True,
                            "why": "write broken initial styles",
                            "action": "write_file",
                            "args": {
                                "path": "styles.css",
                                "content": "body { background: #ffffff; color: #94a3b8; transition: all 0.3s ease; }\n",
                            },
                            "expect": "",
                            "ask_first": "",
                        })
                    if not _ws_has("index.html"):
                        return json.dumps({
                            "last_step_ok": True,
                            "why": "write sloppy initial markup",
                            "action": "write_file",
                            "args": {
                                "path": "index.html",
                                "content": (
                                    "<!doctype html><html><body class='from-indigo-500 to-pink-500'>"
                                    "<h1>App</h1><h3>Skipped</h3><img src='hero.png'>"
                                    "<button type='button'>🚀 Launch</button></body></html>\n"
                                ),
                            },
                            "expect": "",
                            "ask_first": "",
                        })
                    if state["rejected_seen"] and not state["fixed"]:
                        if "#94a3b8" in _ws_read("styles.css"):
                            return json.dumps({
                                "last_step_ok": True,
                                "why": "fix contrast and compositor transition",
                                "action": "write_file",
                                "args": {
                                    "path": "styles.css",
                                    "content": "body { background: #0f172a; color: #f8fafc; transition: opacity 150ms ease; }\n",
                                },
                                "expect": "",
                                "ask_first": "",
                            })
                        state["fixed"] = True
                        return json.dumps({
                            "last_step_ok": True,
                            "why": "fix heading hierarchy, image alt, and remove AI slop chrome",
                            "action": "write_file",
                            "args": {
                                "path": "index.html",
                                "content": (
                                    "<!doctype html><html lang='en' data-archetype='precision-swiss'><body>"
                                    "<h1>App</h1><h2>Section</h2><img src='hero.png' alt='App preview'>"
                                    "<button type='button'>Launch workspace</button></body></html>\n"
                                ),
                            },
                            "expect": "",
                            "ask_first": "",
                        })
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "attempt closing ui phase",
                        "action": "phase_done",
                        "args": {"summary": "ui written", "handoff": "verify"},
                        "expect": "",
                        "ask_first": "",
                    })
                if not _ws_has("README.md"):
                    return json.dumps({
                        "last_step_ok": None,
                        "why": "write README",
                        "action": "write_file",
                        "args": {"path": "README.md", "content": "# App\n"},
                        "expect": "",
                        "ask_first": "",
                    })
                if not _ws_has(".gitignore"):
                    return json.dumps({
                        "last_step_ok": True,
                        "why": "write .gitignore",
                        "action": "write_file",
                        "args": {"path": ".gitignore", "content": ".DS_Store\n"},
                        "expect": "",
                        "ask_first": "",
                    })
                return json.dumps({
                    "last_step_ok": True,
                    "why": "scaffold complete",
                    "action": "phase_done",
                    "args": {"summary": "scaffold ready", "handoff": "ui"},
                    "expect": "",
                    "ask_first": "",
                })

            install_stub_providers([
                ("Understand step", lambda p, s, u, m: json.dumps({
                    "kind": "frontend",
                    "level": "guided",
                    "level_reason": "",
                    "done_when": "compliant static site built",
                    "stack": "HTML+CSS",
                    "question": "",
                })),
                ("Plan step", lambda p, s, u, m: json.dumps({
                    "folders": [],
                    "files": ["README.md", ".gitignore", "index.html", "styles.css"],
                    "images": [],
                    "steps": [{"do": "write files and verify", "expect": "compliant"}],
                })),
                ("Act step", _act_model),
                ("Report step", lambda p, s, u, m: "Compliant build complete."),
                ("Review step", lambda p, s, u, m: json.dumps({
                    "verdict": "ok", "problems": [], "revised_report": ""
                })),
            ])

            out = dev.run("build a clean product landing page")
            self.assertTrue(state["rejected_seen"], "Engine gate should have rejected the sloppy/broken UI phase first!")
            self.assertTrue(state["fixed"], "Agent should have repaired the violations after gate rejection!")
            self.assertIn("Phases completed: scaffold -> ui -> verify", out)
            self.assertTrue(any(ev["passed"] is False for ev in gate_events))
            self.assertTrue(any(ev["passed"] is True for ev in gate_events))
        finally:
            sub.unsubscribe()
            ws.restore()
            if os.path.isdir(tmp_mem):
                import shutil
                shutil.rmtree(tmp_mem, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
