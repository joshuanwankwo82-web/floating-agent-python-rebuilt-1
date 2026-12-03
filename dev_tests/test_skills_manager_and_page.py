"""End-to-end tests for Friday's Agent Skills Installer & Manager (`skill_manager.py`,
`Settings -> Skills` QML page, `agent_tools`, `ide_build_notes`, and `app_panels`)."""
from __future__ import annotations

import io
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest import mock
import zipfile

import agent_tools
import ide_build_notes
import memory
import skill_manager


def _build_taste_skill_zip(extra_rule: str = "Use 8px baseline grid and semantic tokens.") -> bytes:
    """Build an in-memory GitHub zipball matching `Leonxlnx/taste-skill` layout."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "taste-skill-main/README.md",
            "# Taste Skill\nnpx skills add https://github.com/Leonxlnx/taste-skill --skill \"design-taste-frontend\"\n",
        )
        zf.writestr(
            "taste-skill-main/skills/taste-skill/SKILL.md",
            "---\n"
            "name: design-taste-frontend\n"
            "description: >-\n"
            "  Senior UI/UX engineering skill for high-craft frontend interfaces,\n"
            "  palettes, typography, and layout composition.\n"
            "---\n\n"
            "# Design Taste Frontend\n\n"
            f"{extra_rule}\n"
            "Read `references/sections.md` and `library/palettes.json` before styling.\n",
        )
        zf.writestr(
            "taste-skill-main/skills/taste-skill/references/sections.md",
            "## Hero & Bento Rhythm\nKeep hero headlines concise with clear CTA hierarchy.\n",
        )
        zf.writestr(
            "taste-skill-main/skills/taste-skill/scripts/start.mjs",
            "export const version = '2.5.1';\n",
        )
        zf.writestr(
            "taste-skill-main/skills/taste-skill/assets/starter.html",
            "<!doctype html><html><body>Starter</body></html>\n",
        )
        zf.writestr(
            "taste-skill-main/skills/taste-skill/library/palettes.json",
            '{"editorial": ["#111111", "#f6f4ef"]}\n',
        )
        # Zip-slip attempt that `_safe_extract_zip` must ignore safely
        zf.writestr("../../escaped_outside.txt", "blocked")
    return buf.getvalue()


class SkillManagerCoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="friday_skills_test_")
        self._mem_patch = mock.patch.object(memory, "get_memory_dir", return_value=self._tmp)
        self._mem_patch.start()

    def tearDown(self):
        self._mem_patch.stop()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_parse_install_spec_variants(self):
        p1 = skill_manager.parse_install_spec(
            'npx skills add https://github.com/Leonxlnx/taste-skill --skill "design-taste-frontend"'
        )
        self.assertEqual(p1["kind"], "github")
        self.assertEqual(p1["owner"], "Leonxlnx")
        self.assertEqual(p1["repo"], "taste-skill")
        self.assertEqual(p1["skill_filter"], "design-taste-frontend")

        p2 = skill_manager.parse_install_spec("/plugin marketplace add Leonxlnx/taste-skill")
        self.assertEqual(p2["kind"], "github")
        self.assertEqual(p2["owner"], "Leonxlnx")
        self.assertEqual(p2["repo"], "taste-skill")

        p3 = skill_manager.parse_install_spec(
            "https://github.com/Leonxlnx/taste-skill/tree/main/skills/taste-skill"
        )
        self.assertEqual(p3["kind"], "github")
        self.assertEqual(p3["ref"], "main")
        self.assertEqual(p3["subpath"], "skills/taste-skill")

        p4 = skill_manager.parse_install_spec("Leonxlnx/taste-skill-classics@high-end-visual-design")
        self.assertEqual(p4["kind"], "github")
        self.assertEqual(p4["repo"], "taste-skill-classics")
        self.assertEqual(p4["skill_filter"], "high-end-visual-design")

    def test_npx_github_install_update_toggle_and_build_bridge(self):
        zip_v1 = _build_taste_skill_zip("RULE_V1: Always pair display serifs with tabular numerals.")

        def _fake_http(url: str, timeout: float = 45.0) -> bytes:
            if "api.github.com/repos/" in url:
                return b'{"default_branch": "main"}'
            return zip_v1

        with mock.patch.object(skill_manager, "_http_get_bytes", side_effect=_fake_http):
            res = skill_manager.install_skill(
                'npx skills add https://github.com/Leonxlnx/taste-skill --skill "design-taste-frontend"'
            )
        self.assertTrue(res["ok"], res)
        self.assertEqual(len(res["installed"]), 1)
        rec = res["installed"][0]
        self.assertEqual(rec["id"], "design-taste-frontend")
        self.assertEqual(rec["category"], "frontend")
        self.assertTrue(rec["has_references"])
        self.assertTrue(rec["has_scripts"])
        self.assertTrue(rec["has_assets"])
        self.assertTrue(rec["has_library"])
        # Ensure zip-slip payload never escaped
        self.assertFalse(os.path.exists(os.path.join(self._tmp, "escaped_outside.txt")))

        # Companion files are readable through Friday's virtual `skills/installed/...` bridge
        sec_md = agent_tools._read_shipped_skill_file(
            "skills/installed/design-taste-frontend/references/sections.md"
        )
        self.assertIn("Hero & Bento Rhythm", sec_md)
        pal_json = agent_tools._read_shipped_skill_file(
            "skills/installed/design-taste-frontend/library/palettes.json"
        )
        self.assertIn("editorial", pal_json)

        # `ide_get_dev_skill("frontend")` automatically merges enabled installed skills
        with mock.patch.object(agent_tools, "is_agent_mode_on", return_value=True), \
             mock.patch.object(agent_tools, "_ide_app", mock.MagicMock(fs=mock.MagicMock(
                 list_dir=mock.MagicMock(return_value=[])
             ))):
            fe_prompt = agent_tools.ide_get_dev_skill("frontend")
        self.assertIn("USER-INSTALLED AGENT SKILLS", fe_prompt)
        self.assertIn("design-taste-frontend", fe_prompt)
        self.assertIn("RULE_V1", fe_prompt)
        self.assertIn("references/", fe_prompt)

        # Step 4 design selection includes enabled skill in `installed_skills` & `summary_block`
        step4_on = ide_build_notes.select_skills_and_randomized_design(
            "Build a modern SaaS landing page", {"vibe": "clean editorial"}, "frontend"
        )
        self.assertIn(
            "skills/installed/design-taste-frontend/SKILL.md",
            step4_on["installed_skills"],
        )
        self.assertIn("ENABLED USER-INSTALLED SKILLS", step4_on["summary_block"])

        # Disabling the skill immediately excludes it from Step 4 and `ide_get_dev_skill`
        skill_manager.set_skill_enabled("design-taste-frontend", False)
        step4_off = ide_build_notes.select_skills_and_randomized_design(
            "Build a modern SaaS landing page", {"vibe": "clean editorial"}, "frontend"
        )
        self.assertEqual(step4_off["installed_skills"], [])
        self.assertNotIn("ENABLED USER-INSTALLED SKILLS", step4_off["summary_block"])

        # Re-enable, customize category, and verify `update_skill` preserves user settings
        skill_manager.set_skill_enabled("design-taste-frontend", True)
        skill_manager.set_skill_category("design-taste-frontend", "ui-design")
        zip_v2 = _build_taste_skill_zip("RULE_V2: Updated upstream layout rhythm.")
        with mock.patch.object(skill_manager, "_http_get_bytes", return_value=zip_v2):
            upd = skill_manager.update_skill("design-taste-frontend")
        self.assertTrue(upd["ok"], upd)
        updated_md = agent_tools._read_shipped_skill_file(
            "skills/installed/design-taste-frontend/SKILL.md"
        )
        self.assertIn("RULE_V2", updated_md)
        listed = skill_manager.list_installed_skills()
        self.assertEqual(listed[0]["category"], "ui-design")
        self.assertTrue(listed[0]["enabled"])

    def test_backend_skill_activates_empty_structure_bucket(self):
        md_file = Path(self._tmp) / "fastapi-clean-arch.md"
        md_file.write_text(
            "---\n"
            "name: fastapi-clean-arch\n"
            "description: FastAPI endpoint, JWT authentication, and service-layer architecture.\n"
            "---\n\n"
            "Always validate request bodies with Pydantic v2 models and return typed responses.\n",
            encoding="utf-8",
        )
        res = skill_manager.install_skill(str(md_file), category="auto")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["installed"][0]["category"], "backend")

        with mock.patch.object(agent_tools, "is_agent_mode_on", return_value=True), \
             mock.patch.object(agent_tools, "_ide_app", mock.MagicMock(fs=mock.MagicMock(
                 list_dir=mock.MagicMock(return_value=[])
             ))):
            be_prompt = agent_tools.ide_get_dev_skill("backend")
        self.assertIn("fastapi-clean-arch", be_prompt)
        self.assertIn("Pydantic v2", be_prompt)

    def test_progress_phases_and_cancel_event(self):
        import threading
        zip_v1 = _build_taste_skill_zip()
        phases: list[str] = []
        with mock.patch.object(skill_manager, "_http_get_bytes", return_value=zip_v1):
            res = skill_manager.install_skill(
                "Leonxlnx/taste-skill",
                on_progress=lambda ev: phases.append(ev["phase"]),
            )
        self.assertTrue(res["ok"], res)
        for expected_phase in ("downloading", "scanning", "extracting", "saving", "done"):
            self.assertIn(expected_phase, phases)

        # Pre-set cancel_event cleanly aborts without corrupting existing installed skill
        cancel_ev = threading.Event()
        cancel_ev.set()
        with mock.patch.object(skill_manager, "_http_get_bytes", return_value=zip_v1):
            cancelled = skill_manager.install_skill(
                "Leonxlnx/taste-skill",
                cancel_event=cancel_ev,
            )
        self.assertFalse(cancelled["ok"])
        self.assertTrue(cancelled.get("cancelled"))
        # Previously installed skill remains intact
        self.assertEqual(len(skill_manager.list_installed_skills()), 1)


class SkillsPageQmlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="friday_skills_qml_")
        self._mem_patch = mock.patch.object(memory, "get_memory_dir", return_value=self._tmp)
        self._mem_patch.start()

    def tearDown(self):
        self._mem_patch.stop()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _pump(self, seconds: float = 0.25, until=None):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.processEvents()
            if until is not None and until():
                return
            time.sleep(0.01)
        self.app.processEvents()

    def _find(self, obj, name: str):
        if obj.objectName() == name:
            return obj
        for ch in obj.childItems() if hasattr(obj, "childItems") else []:
            hit = self._find(ch, name)
            if hit is not None:
                return hit
        for ch in obj.children():
            hit = self._find(ch, name)
            if hit is not None:
                return hit
        return None

    def test_skills_page_loads_without_qml_warnings_and_manages_skills(self):
        from PySide6.QtCore import QPointF, Qt, qInstallMessageHandler
        from PySide6.QtTest import QTest
        import settings_panel

        # Prepare a local multi-file Agent Skill folder to install through the UI
        src_skill_dir = Path(self._tmp) / "sample_repo" / "skills" / "taste-skill"
        (src_skill_dir / "references").mkdir(parents=True)
        (src_skill_dir / "SKILL.md").write_text(
            "---\n"
            "name: design-taste-frontend\n"
            "description: High-craft frontend design system and layout rules.\n"
            "---\n\n"
            "# Design Taste\nFollow modular rhythm.\n",
            encoding="utf-8",
        )
        (src_skill_dir / "references" / "layout.md").write_text("Grid rules", encoding="utf-8")

        warnings: list[str] = []
        prev_handler = qInstallMessageHandler(lambda _t, _c, msg: warnings.append(msg))
        try:
            engine, backend, win = settings_panel.create_window("profile")
            try:
                win.resize(920, 720)
                self._pump(0.35)
                self.assertEqual(win.property("page"), "profile")

                # Click the 4th segment ("Skills") in the top page switcher
                skills_tab = self._find(win, "pageTab_skills")
                self.assertIsNotNone(skills_tab)
                c = skills_tab.mapToScene(QPointF(skills_tab.width() / 2, skills_tab.height() / 2))
                QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, c.toPoint())
                self._pump(0.45)
                self.assertEqual(win.property("page"), "skills")
                skills_page = self._find(win, "skillsPage")
                self.assertIsNotNone(skills_page)
                self.assertTrue(skills_page.isVisible())

                # Built-in skills appear initially
                self.assertGreaterEqual(backend.property("skillsBuiltinCount"), 2)
                self.assertEqual(backend.property("skillsInstalledCount"), 0)

                # Enter the local repo root into `skillSourceInput` and trigger install
                src_input = self._find(win, "skillSourceInput")
                self.assertIsNotNone(src_input)
                src_input.setProperty("text", str(Path(self._tmp) / "sample_repo"))
                self._pump(0.05)
                install_btn = self._find(win, "installSkillBtn")
                self.assertIsNotNone(install_btn)
                self.assertTrue(install_btn.property("enabled"))
                skills_page.triggerInstall()

                self._pump(2.0, until=lambda: backend.property("skillsInstalledCount") == 1 and not backend.property("installingSkill"))
                self.assertEqual(backend.property("skillsInstalledCount"), 1)
                self.assertEqual(backend.property("skillsEnabledCount"), 1)
                self.assertFalse(backend.property("skillStatusIsError"))

                card = self._find(win, "skillCard_design-taste-frontend")
                self.assertIsNotNone(card)

                # Real mouse click on the FSwitch toggles it off and persists to manifest.json
                sw = self._find(win, "skillSwitch_design-taste-frontend")
                self.assertIsNotNone(sw)
                sw_pos = sw.mapToScene(QPointF(sw.width() / 2, sw.height() / 2)).toPoint()
                QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, sw_pos)
                self._pump(0.25)
                self.assertEqual(backend.property("skillsEnabledCount"), 0)
                self.assertFalse(sw.property("checked"))
                self.assertFalse(skill_manager.list_installed_skills()[0]["enabled"])

                # Real mouse click toggles back on, and switch category to UI Design
                sw_pos = sw.mapToScene(QPointF(sw.width() / 2, sw.height() / 2)).toPoint()
                QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, sw_pos)
                self._pump(0.25)
                self.assertEqual(backend.property("skillsEnabledCount"), 1)
                self.assertTrue(sw.property("checked"))
                backend.setSkillCategory("design-taste-frontend", "UI Design")
                self._pump(0.2)
                self.assertEqual(skill_manager.list_installed_skills()[0]["category"], "ui-design")

                # Filter to Backend -> installed UI Design skill should hide -> empty state visible
                backend.setSkillFilter("backend")
                self._pump(0.2)
                self.assertEqual(backend.property("skillsVisibleCount"), 0)
                empty_state = self._find(win, "skillsEmptyState")
                self.assertTrue(empty_state.isVisible())

                # Filter back to Installed -> 1 row visible -> remove it cleanly
                backend.setSkillFilter("installed")
                self._pump(0.2)
                self.assertEqual(backend.property("skillsVisibleCount"), 1)
                backend.removeSkill("design-taste-frontend")
                self._pump(0.2)
                self.assertEqual(backend.property("skillsInstalledCount"), 0)
            finally:
                backend.shutdown()
                win.close()
                self._pump(0.1)
                del engine
        finally:
            qInstallMessageHandler(prev_handler)

        qml_warnings = [w for w in warnings if "QML" in w or ".qml" in w]
        self.assertEqual(qml_warnings, [], f"Unexpected QML warnings: {qml_warnings}")

    def test_live_install_animations_spinner_stages_and_cancel_in_qml(self):
        from PySide6.QtCore import qInstallMessageHandler
        import settings_panel

        def _slow_stream(url, timeout=60.0, on_progress=None, cancel_event=None, label=""):
            skill_manager._emit_progress(
                on_progress,
                phase="downloading",
                message=f"Downloading {label}\u2026",
                progress=-1.0,
                detail="4.2 MB \u00b7 8.4 MB/s",
            )
            deadline = time.monotonic() + 4.0
            while time.monotonic() < deadline:
                if cancel_event is not None and cancel_event.is_set():
                    raise skill_manager.InstallCancelledError("Installation cancelled.")
                time.sleep(0.02)
            return _build_taste_skill_zip()

        warnings: list[str] = []
        prev_handler = qInstallMessageHandler(lambda _t, _c, msg: warnings.append(msg))
        try:
            with mock.patch.object(skill_manager, "_http_stream_bytes", side_effect=_slow_stream):
                engine, backend, win = settings_panel.create_window("skills")
                try:
                    win.resize(920, 720)
                    self._pump(0.3)

                    src_input = self._find(win, "skillSourceInput")
                    src_input.setProperty("text", "Leonxlnx/taste-skill")
                    self._pump(0.05)

                    skills_page = self._find(win, "skillsPage")
                    skills_page.triggerInstall()
                    self._pump(0.35, until=lambda: backend.property("skillPhase") == "downloading")

                    # Verify every live animation / indicator element is active mid-download
                    self.assertTrue(backend.property("skillBusy"))
                    self.assertTrue(self._find(win, "installSkillBtn").property("spinning"))
                    self.assertTrue(self._find(win, "pageTabSpinner_skills").isVisible())
                    self.assertTrue(self._find(win, "skillInstallSpinner").isVisible())
                    self.assertTrue(self._find(win, "skillProgressBarTrack").isVisible())
                    self.assertTrue(self._find(win, "skillIndeterminateBar").isVisible())
                    self.assertTrue(self._find(win, "skillStageRow").isVisible())
                    self.assertTrue(self._find(win, "cancelInstallBtn").isVisible())
                    self.assertIn("4.2 MB", self._find(win, "skillTelemetryPill").property("teleText"))

                    # Click Cancel and verify instant clean abort + dismiss button
                    backend.cancelSkillInstall()
                    self._pump(1.0, until=lambda: not backend.property("skillBusy"))
                    self.assertEqual(backend.property("skillPhase"), "cancelled")
                    self.assertEqual(backend.property("skillsInstalledCount"), 0)
                    self.assertFalse(self._find(win, "skillInstallSpinner").isVisible())
                    self.assertTrue(self._find(win, "dismissSkillStatusBtn").isVisible())

                    backend.clearSkillStatus()
                    self._pump(0.15)
                    self.assertFalse(self._find(win, "skillStatusBanner").isVisible())
                finally:
                    backend.shutdown()
                    win.close()
                    self._pump(0.1)
                    del engine
        finally:
            qInstallMessageHandler(prev_handler)

        qml_warnings = [w for w in warnings if "QML" in w or ".qml" in w]
        self.assertEqual(qml_warnings, [], f"Unexpected QML warnings: {qml_warnings}")

    def test_app_panels_routes_skills_aliases_to_settings_skills_page(self):
        import app_panels
        src = Path(app_panels.__file__).read_text(encoding="utf-8")
        self.assertIn('"settings skills"', src)
        self.assertIn('show_page("skills")', src)


if __name__ == "__main__":
    unittest.main()
