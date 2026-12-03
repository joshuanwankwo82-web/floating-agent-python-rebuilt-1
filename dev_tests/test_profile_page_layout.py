"""Settings -> Profile layout (QML panel, settings_panel/qml/ProfilePage.qml).

Pins the Profile redesign:
  * Profile is the FIRST switcher segment and the page Settings opens on
    (create_window(), SettingsPanel() and `python -m settings_panel`);
  * the photo header (avatar + live name/handles + completeness) sits at
    the very top of the page, above every section card;
  * the cards come in order: About you, Links, Emails, Connect apps,
    GitHub authors, Web passwords;
  * the Save bar is pinned OUTSIDE the scroll area, so it is visible
    without scrolling;
  * Remove photo clears it, and Save still round-trips every field
    through user_profile's encrypted store.

Run: python dev_tests/test_profile_page_layout.py
"""
from pathlib import Path
import os
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FRIDAY_MEMORY_PATH", tempfile.mkdtemp(prefix="friday-profile-"))
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEventLoop, QMetaObject, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
APP.setQuitOnLastWindowClosed(False)
QML_MESSAGES = []
PLATFORM_NOISE = ("This plugin does not support",)
qInstallMessageHandler(lambda _mode, _ctx, msg: None if msg.startswith(PLATFORM_NOISE)
                       else QML_MESSAGES.append(msg))

import settings_panel  # noqa: E402
import user_profile  # noqa: E402

PROFILE = {
    "name": "Ada Lovelace", "dev_names": "alovelace, ada-dev",
    "bio": "Engineer building voice agents.", "interests": "AI agents",
    "goals": "Ship Friday 1.0", "photo": "",
    "links": {"github": "https://github.com/ada"},
    "connected_apps": ["VS Code", "GitHub"],
    "emails": [{"address": "ada@example.com", "password": "hunter2"}],
    "github_authors": [{"username": "ada", "email": "ada@example.com", "token": "ghp_x"}],
    "credentials": [{"site": "example.com", "email": "", "username": "ada", "password": "pw"}],
}


def pump(ms=50, until=None, timeout=3000):
    loop = QEventLoop()
    waited = 0
    while waited < timeout:
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        waited += ms
        if until is None or until():
            return
    raise AssertionError("timed out waiting")


def find(root, name):
    for child in root.childItems():
        if child.objectName() == name:
            return child
        hit = find(child, name)
        if hit is not None:
            return hit
    return None


def scene_y(item):
    return item.mapToScene(item.boundingRect().topLeft()).y()


def is_inside(item, ancestor):
    p = item.parentItem()
    while p is not None:
        if p is ancestor:
            return True
        p = p.parentItem()
    return False


class ProfileLayoutTests(unittest.TestCase):
    def setUp(self):
        user_profile.save(dict(PROFILE))
        QML_MESSAGES.clear()

    def open(self, page=None):
        args = () if page is None else (page,)
        self.engine, self.backend, win = settings_panel.create_window(*args)
        self.closed = []
        win.finished.connect(lambda: self.closed.append(True))
        win.setWidth(900)
        win.setHeight(720)
        pump(500)
        self.root = win.contentItem()
        return win

    def close(self, win):
        QMetaObject.invokeMethod(win, "animatedClose")
        pump(until=lambda: self.closed)
        self.backend.shutdown()

    def test_opens_on_profile_by_default(self):
        win = self.open()
        self.assertEqual(win.property("page"), "profile")
        self.assertEqual(find(self.root, "pageSlider").x(), 3)    # first segment
        self.assertTrue(find(self.root, "profilePage").isVisible())
        self.close(win)
        self.assertEqual(QML_MESSAGES, [])

    def test_adapter_and_cli_default_to_profile(self):
        import inspect
        sig = inspect.signature(settings_panel.create_window)
        self.assertEqual(sig.parameters["initial_page"].default, "profile")
        src = inspect.getsource(settings_panel.SettingsPanel.__init__)
        self.assertIn('else "profile"', src)
        main_src = (ROOT / "settings_panel" / "__main__.py").read_text(encoding="utf-8")
        self.assertIn('if a in ("permissions", "keys", "skills")), "profile")', main_src)

    def test_switcher_lists_profile_first(self):
        qml = (ROOT / "settings_panel" / "qml" / "Main.qml").read_text(encoding="utf-8")
        self.assertIn('[["profile", "Profile"], ["permissions", "Permissions"], ["keys", "Keys & Connect"], ["skills", "Skills"]]', qml)

    def test_keys_page_still_reachable(self):
        win = self.open("keys")
        self.assertEqual(win.property("page"), "keys")
        self.assertGreater(find(self.root, "pageSlider").x(), 3)
        win.setProperty("page", "profile")
        pump(400)
        self.assertTrue(find(self.root, "profilePage").isVisible())
        self.close(win)
        self.assertEqual(QML_MESSAGES, [])

    def test_photo_header_is_on_top_then_cards_in_order(self):
        win = self.open()
        header = find(self.root, "profileHeader")
        self.assertIsNotNone(find(header, "profileAvatar"))
        self.assertIsNotNone(find(header, "profilePhoto"))
        self.assertIsNotNone(find(header, "uploadPhoto"))
        order = ["profileHeader", "cardAbout", "cardLinks", "cardEmails",
                 "cardApps", "cardAuthors", "cardPasswords"]
        ys = [scene_y(find(self.root, name)) for name in order]
        self.assertEqual(ys, sorted(ys), dict(zip(order, ys)))
        self.close(win)

    def test_live_header_and_completeness(self):
        win = self.open()
        self.assertEqual(find(self.root, "profileHeaderName").property("text"), "Ada Lovelace")
        self.assertEqual(find(self.root, "profileHeaderHandles").property("text"),
                         "@alovelace  \u00b7  @ada-dev")
        # 6 of 7: everything but the photo
        self.assertEqual(find(self.root, "profileCompletionLabel").property("text"),
                         "Profile 86% complete")
        self.close(win)

    def test_save_bar_is_pinned_outside_the_scroll_area(self):
        win = self.open()
        bar = find(self.root, "profileSaveBar")
        flick = find(self.root, "profileFlick")
        save = find(self.root, "saveProfile")
        self.assertFalse(is_inside(bar, flick))
        self.assertTrue(is_inside(save, bar))
        self.assertTrue(bar.isVisible())
        # bottom-anchored and the scroll area ends where it begins
        self.assertAlmostEqual(scene_y(bar) + bar.height(), win.height(), delta=2)
        self.assertAlmostEqual(scene_y(flick) + flick.height(), scene_y(bar), delta=2)
        self.close(win)

    def test_remove_photo_and_save_round_trip(self):
        user_profile.save(dict(PROFILE, photo="C:/nowhere/me.png"))
        win = self.open()
        page = find(self.root, "profilePage")
        remove = find(self.root, "removePhoto")
        self.assertTrue(remove.property("enabled"))
        QMetaObject.invokeMethod(page, "clearPhoto")
        pump(100)
        self.assertFalse(remove.property("enabled"))
        QMetaObject.invokeMethod(page, "save")
        pump(200)
        saved = user_profile.load()
        self.assertEqual(saved["photo"], "")
        for key in ("name", "dev_names", "bio", "interests", "goals"):
            self.assertEqual(saved[key], PROFILE[key])
        self.assertEqual(saved["links"]["github"], "https://github.com/ada")
        self.assertEqual(saved["connected_apps"], ["VS Code", "GitHub"])
        self.assertEqual(saved["emails"][0]["password"], "hunter2")
        self.assertEqual(saved["github_authors"][0]["token"], "ghp_x")
        self.assertEqual(saved["credentials"][0]["password"], "pw")
        status = find(self.root, "profileSaveStatus").property("text")
        self.assertNotIn("FAILED", status)
        self.close(win)
        self.assertEqual(QML_MESSAGES, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
