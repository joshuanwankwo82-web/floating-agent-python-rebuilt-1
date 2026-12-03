"""Windows: QML panels failed with "Cannot load library ...\\
qtquickcontrols2basicstyleplugin.dll: The specified module could not be
found" when the process' DLL search path no longer included PATH (where
PySide6 puts its folder). qt_panel_bridge.prepare_qt_libraries() now adds
the PySide6 folder to the DLL directories and loads the Qt DLLs the QML
plugins need by full path, before any panel loads.

The Windows parts are simulated here (fake ctypes.WinDLL /
os.add_dll_directory); on other systems the function must do nothing.
"""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import qt_panel_bridge as bridge  # noqa: E402


class PrepareQtLibrariesTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="pyside6_")
        self.fake_pyside = types.ModuleType("PySide6")
        self.fake_pyside.__file__ = os.path.join(self.dir, "__init__.py")
        self.loaded, self.added = [], []
        bridge._qt_libs_ready = False
        bridge._dll_dir_handles.clear()

    def tearDown(self):
        bridge._qt_libs_ready = False
        bridge._dll_dir_handles.clear()

    def make(self, names):
        for name in names:
            open(os.path.join(self.dir, name + ".dll"), "wb").close()

    def run_windows(self, fail=()):
        def win_dll(path):
            if os.path.basename(path)[:-4] in fail:
                raise OSError("[WinError 126] The specified module could not be found")
            self.loaded.append(os.path.basename(path))
        env = {"PATH": r"C:\Windows\system32"}
        with mock.patch.object(bridge.sys, "platform", "win32"), \
                mock.patch.dict(sys.modules, {"PySide6": self.fake_pyside}), \
                mock.patch("ctypes.WinDLL", win_dll, create=True), \
                mock.patch.object(bridge.os, "add_dll_directory",
                                  lambda d: self.added.append(d) or object(), create=True), \
                mock.patch.dict(bridge.os.environ, env, clear=True), \
                mock.patch("builtins.print") as printed:
            problems = bridge.prepare_qt_libraries()
            path = bridge.os.environ["PATH"]
        return problems, path, printed

    def test_loads_the_controls_dlls_by_full_path_and_adds_the_folder(self):
        names = [n for n, _ in bridge._QT_PANEL_LIBS]
        self.make(names)
        problems, path, printed = self.run_windows()
        self.assertEqual(problems, [])
        printed.assert_not_called()
        self.assertEqual(self.added, [self.dir])
        self.assertEqual(len(bridge._dll_dir_handles), 1)       # kept open
        self.assertTrue(path.lower().startswith(self.dir.lower()))
        self.assertIn("Qt6QuickControls2Basic.dll", self.loaded)
        self.assertIn("Qt6QuickTemplates2.dll", self.loaded)
        self.assertEqual(len(self.loaded), len(names))

    def test_runs_once(self):
        self.make([n for n, _ in bridge._QT_PANEL_LIBS])
        self.run_windows()
        first = len(self.loaded)
        self.run_windows()
        self.assertEqual(len(self.loaded), first)

    def test_reports_a_missing_required_dll_and_ignores_optional_ones(self):
        self.make([n for n, required in bridge._QT_PANEL_LIBS
                   if n != "Qt6QuickControls2Basic" and required])
        problems, _, printed = self.run_windows()
        self.assertEqual(problems, ["Qt6QuickControls2Basic.dll is missing"])
        message = printed.call_args[0][0]
        self.assertIn("check_qt_install.py", message)
        self.assertIn("tools\\check_qt_install.py", message)     # one backslash

    def test_reports_a_dll_that_will_not_load(self):
        self.make([n for n, _ in bridge._QT_PANEL_LIBS])
        problems, _, _ = self.run_windows(fail={"Qt6QuickTemplates2", "Qt6Svg"})
        self.assertEqual(len(problems), 1)                       # Qt6Svg is optional
        self.assertIn("Qt6QuickTemplates2.dll won't load", problems[0])

    def test_does_nothing_on_other_systems(self):
        with mock.patch.object(bridge.sys, "platform", "linux"), \
                mock.patch("ctypes.CDLL", side_effect=AssertionError("must not load")):
            self.assertEqual(bridge.prepare_qt_libraries(), [])

    def test_every_panel_style_setup_runs_it(self):
        for rel in ("qt_panel_bridge.py",):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                text = fh.read()
            style = text[text.index("def ensure_style" if "bridge" in rel else "def _ensure_style"):]
            style = style[:style.index("QQuickStyle.setStyle")]
            self.assertIn("prepare_qt_libraries()", style, rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
