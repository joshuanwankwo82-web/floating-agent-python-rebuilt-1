"""python -m friday_browser [url or search]  -- the Browser panel on its own."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    import friday_browser
    friday_browser.initialize_web_engine()
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    holder = [friday_browser.create_window(" ".join(sys.argv[1:]))]
    code = app.exec()
    del holder
    sys.exit(code)


if __name__ == "__main__":
    main()
