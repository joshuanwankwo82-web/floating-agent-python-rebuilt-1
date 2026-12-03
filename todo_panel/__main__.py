"""Standalone launch: python -m todo_panel [--memory DIR]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    from PySide6.QtWidgets import QApplication

    if "--memory" in sys.argv:
        import memory
        memory.set_memory_dir(sys.argv[sys.argv.index("--memory") + 1])
    from todo_panel import create_window

    app = QApplication.instance() or QApplication(sys.argv)
    engine, backend, window = create_window()
    window.finished.connect(app.quit)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
