"""Which half of its screen Friday's circle is on.

Arrows that open something -- the right-click menu's submenu arrows and the
pills' restore chevron -- point toward the middle of the screen: when the
circle sits on the right half they're on the left and face left, on the
left half they're on the right and face right. Submenus and the two-IDE
peek open the same way.
"""


def is_right_side(center_x, screen_left, screen_width):
    """True when center_x is past the middle of the screen [left, left+width)."""
    return center_x > screen_left + screen_width / 2.0


def widget_on_right(widget):
    """True when `widget` (a QWidget, e.g. the circle) is on the right half
    of the screen it's on. Defaults to True (the circle starts top-right)."""
    try:
        from PySide6.QtGui import QGuiApplication
        g = widget.frameGeometry()
        center = g.center()
        screen = QGuiApplication.screenAt(center) or widget.screen() \
            or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        return is_right_side(center.x(), area.x(), area.width())
    except Exception:  # noqa: BLE001
        return True
