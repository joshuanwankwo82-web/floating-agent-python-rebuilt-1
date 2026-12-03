"""Run the Chat panel on its own:  python -m friday_chat  [--demo]

--demo uses the local sample responder and doesn't touch your saved
history; without it, replies come from your Settings models, exactly as
inside Friday.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    from PySide6.QtWidgets import QApplication
    import qt_panel_bridge
    import friday_chat

    app = QApplication.instance() or QApplication(sys.argv[:1])
    qt_panel_bridge.get_dispatcher("Chat")
    demo = "--demo" in argv
    if not demo:
        from friday_chat.live import ensure_runtime
        ensure_runtime()          # replies through Friday's own AIWorker
    backend = friday_chat.make_backend(live=not demo)
    _engine, _backend, window = friday_chat.create_window(backend)
    window.finished.connect(app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
