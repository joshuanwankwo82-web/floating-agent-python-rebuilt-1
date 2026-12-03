"""Run a dev test the way Friday really runs: the Qt event loop on the
main thread (the QML IDE windows live there) and the test body on a
worker thread, which drives the IDE through agent_tools' tools /
_run_on_main exactly like Friday's AI worker does.

    from _qt_harness import run_in_worker, run_unittest_in_worker
    run_in_worker(main)          # plain check() scripts
    run_unittest_in_worker()     # unittest modules
"""
import os
import sys
import tempfile
import threading

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "ide")):
    if p not in sys.path:
        sys.path.insert(0, p)


def _app():
    import friday_theme
    friday_theme.set_path(os.path.join(tempfile.mkdtemp(), "theme.json"))
    import qt_panel_bridge
    qt_panel_bridge.prepare_qt_libraries()
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    qt_panel_bridge.get_dispatcher("dev test")
    return app


def run_in_worker(body):
    """body() returns/raises like a script main(); exits the process."""
    app = _app()
    import qt_panel_bridge
    code = {"rc": 1}

    def go():
        try:
            rc = body()
            code["rc"] = int(rc or 0)
        except SystemExit as exc:
            code["rc"] = int(exc.code or 0)
        except BaseException:  # noqa: BLE001
            import traceback
            traceback.print_exc()
        finally:
            qt_panel_bridge.post(app.quit)

    threading.Thread(target=go, daemon=True, name="dev-test-worker").start()
    app.exec()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code["rc"])


def run_unittest_in_worker(module="__main__"):
    import unittest

    def body():
        prog = unittest.main(module=module, exit=False, argv=sys.argv[:1], verbosity=2)
        return 0 if prog.result.wasSuccessful() else 1
    run_in_worker(body)
