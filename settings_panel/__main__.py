"""Standalone launch: python -m settings_panel [permissions|keys|skills]   (opens on Profile by default)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    from PySide6.QtWidgets import QApplication
    from settings_panel import create_window

    app = QApplication.instance() or QApplication(sys.argv)
    page = next((a for a in sys.argv[1:] if a in ("permissions", "keys", "skills")), "profile")
    engine, backend, window = create_window(page)
    window.finished.connect(app.quit)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
