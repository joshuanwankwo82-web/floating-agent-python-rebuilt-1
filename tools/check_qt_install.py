"""Checks the PySide6 / Qt install Friday's windows need, and says exactly
what is wrong if they won't open -- e.g.

    Cannot load library ...\\qtquickcontrols2basicstyleplugin.dll:
    The specified module could not be found.

Run it with the same Python you start Friday with:

    python tools\\check_qt_install.py

It checks that the PySide6 packages match each other, that every Qt file
the Chat / Settings windows use is really on disk, loads each Qt library
in dependency order (Windows) to find the first one that fails and why,
and finally loads a tiny QML window with the same imports Friday uses.
It changes nothing; it prints the command to fix what it finds.
"""
import os
import sys

# Qt libraries behind the QML modules Friday imports (QtQuick, Controls.Basic,
# Layouts, Effects, Dialogs, Shapes, QtCore), dependencies first -- worked out
# from the PySide6 6.12 Windows wheels. Paths are relative to the PySide6 folder.
LOAD_ORDER = [
    "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll",
    "msvcp140_2.dll",
    "Qt6Core.dll", "Qt6Network.dll", "Qt6Qml.dll", "Qt6QmlModels.dll",
    "Qt6QmlWorkerScript.dll", "Qt6QmlMeta.dll", "Qt6Gui.dll", "Qt6OpenGL.dll",
    "Qt6Quick.dll", "qml/QtQuick/qtquick2plugin.dll",
    "Qt6QuickTemplates2.dll", "Qt6QuickControls2.dll",
    "qml/QtQuick/Controls/qtquickcontrols2plugin.dll",
    "Qt6QuickControls2Basic.dll",
    "qml/QtQuick/Controls/Basic/qtquickcontrols2basicstyleplugin.dll",
    "Qt6QuickControls2Impl.dll", "Qt6QuickControls2BasicStyleImpl.dll",
    "qml/QtQuick/Controls/Basic/impl/qtquickcontrols2basicstyleimplplugin.dll",
    "qml/QtQuick/Controls/impl/qtquickcontrols2implplugin.dll",
    "qml/QtQuick/Templates/qtquicktemplates2plugin.dll",
    "Qt6QuickLayouts.dll", "qml/QtQuick/Layouts/qquicklayoutsplugin.dll",
    "Qt6QuickEffects.dll", "qml/QtQuick/Effects/effectsplugin.dll",
    "Qt6QuickDialogs2Utils.dll", "Qt6QuickDialogs2QuickImpl.dll", "Qt6QuickDialogs2.dll",
    "qml/QtQuick/Dialogs/qtquickdialogsplugin.dll",
    "Qt6QuickShapes.dll", "qml/QtQuick/Shapes/qmlshapesplugin.dll",
    "Qt6QmlCore.dll", "qml/QtCore/qtqmlcoreplugin.dll",
]
# Windows' own DLLs those Qt libraries use (icuuc.dll needs Windows 10 1703+)
WINDOWS_DLLS = [
    "advapi32.dll", "authz.dll", "d3d11.dll", "d3d12.dll", "dnsapi.dll", "dwrite.dll",
    "dxgi.dll", "gdi32.dll", "icuuc.dll", "iphlpapi.dll", "mpr.dll", "netapi32.dll",
    "ole32.dll", "oleaut32.dll", "secur32.dll", "shell32.dll", "user32.dll",
    "userenv.dll", "uxtheme.dll", "version.dll", "winhttp.dll", "winmm.dll", "ws2_32.dll",
]
QML_TEST = """
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Effects
import QtQuick.Dialogs
import QtQuick.Shapes
import QtCore
Item { Button { text: "ok" } }
"""
REINSTALL = [
    'python -m pip uninstall -y PySide6 PySide6_Essentials PySide6_Addons shiboken6',
    'python -m pip install --no-cache-dir --force-reinstall PySide6',
]
VC_REDIST = "https://aka.ms/vs/17/release/vc_redist.x64.exe"

problems = []


def say(text=""):
    print(text, flush=True)


def versions():
    from importlib.metadata import PackageNotFoundError, version
    found = {}
    for name in ("PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6"):
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    for name, ver in found.items():
        say(f"  {name:20s} {ver or '-- not installed'}")
    base = {name: ".".join(ver.split(".")[:3]) for name, ver in found.items() if ver}
    if len(set(base.values())) > 1:
        problems.append("The PySide6 packages are different versions ("
                        + ", ".join(f"{n} {v}" for n, v in base.items())
                        + ") -- they must all match.")
    for needed in ("PySide6_Essentials", "shiboken6"):
        if not found.get(needed):
            problems.append(f"{needed} isn't installed (it comes with PySide6).")


def redirecting_environment():
    for var in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH",
                "QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QUICK_CONTROLS_STYLE"):
        if os.environ.get(var):
            say(f"  {var} = {os.environ[var]}")
            problems.append(f"The environment variable {var} is set (to "
                            f"{os.environ[var]!r}). It can point Qt at another Qt "
                            "install -- remove it unless you know you need it.")
    if sys.platform == "win32":
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            if folder and os.path.isfile(os.path.join(folder, "Qt6Core.dll")):
                say(f"  another Qt6Core.dll on PATH: {folder}")
                problems.append(f"Another Qt is on your PATH ({folder}). Its DLLs can "
                                "be picked up instead of PySide6's -- remove that folder "
                                "from PATH (or uninstall that program's Qt).")


def find_package_dirs():
    import importlib.util
    dirs = {}
    for name in ("PySide6", "shiboken6"):
        spec = importlib.util.find_spec(name)
        if spec and spec.submodule_search_locations:
            dirs[name] = list(spec.submodule_search_locations)[0]
    return dirs


def locate(rel, dirs):
    for base in (dirs.get("PySide6"), dirs.get("shiboken6")):
        if base:
            path = os.path.join(base, *rel.split("/"))
            if os.path.isfile(path):
                return path
    return None


def missing_files(dirs):
    missing = [rel for rel in LOAD_ORDER if locate(rel, dirs) is None]
    for rel in missing:
        say(f"  MISSING  {rel}")
    if missing:
        problems.append(f"{len(missing)} Qt file(s) are missing from your PySide6 install "
                        "(an interrupted install, or antivirus removed them).")
    else:
        say(f"  all {len(LOAD_ORDER)} files present")
    return missing


def qt_style_load(dirs):
    """Windows: load the Basic style plugin exactly the way Qt does (a plain
    LoadLibrary), with only what Friday has loaded at that moment."""
    import ctypes
    from ctypes import wintypes
    plugin = locate("qml/QtQuick/Controls/Basic/qtquickcontrols2basicstyleplugin.dll", dirs)
    if plugin is None:
        return None
    try:
        import PySide6.QtQuickControls2  # noqa: F401  (Friday imports this first)
    except Exception as exc:  # noqa: BLE001
        say(f"  PySide6.QtQuickControls2 won't import: {exc}")
        problems.append(f"PySide6.QtQuickControls2 won't import: {exc}")
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LoadLibraryW.restype = wintypes.HMODULE
    kernel32.LoadLibraryW.argtypes = [wintypes.LPCWSTR]
    if kernel32.LoadLibraryW(plugin):
        say("  the Basic style plugin loads the way Qt loads it")
        return True
    error = ctypes.get_last_error()
    say(f"  FAILED the way Qt loads it (Windows error {error}: {ctypes.FormatError(error)})")
    problems.append("Windows can't find the Qt DLLs the Basic style plugin needs through its "
                    "DLL search path. Friday now loads them itself before opening a window "
                    "(qt_panel_bridge.prepare_qt_libraries) -- see the QML test below.")
    return False


def load_each(dirs):
    """Windows: load the libraries leaves-first; the first failure is the
    real culprit (everything it depends on in PySide6 loaded already)."""
    import ctypes
    for base in dirs.values():
        try:
            os.add_dll_directory(base)
        except (OSError, AttributeError):
            pass
    for rel in LOAD_ORDER:
        path = locate(rel, dirs)
        if path is None:
            continue
        try:
            ctypes.WinDLL(path)
        except OSError as exc:
            say(f"  FAILED   {rel}\n           {exc}")
            absent = []
            for name in WINDOWS_DLLS:
                try:
                    ctypes.WinDLL(name)
                except OSError:
                    absent.append(name)
            if absent:
                say(f"  Windows DLLs that won't load: {', '.join(absent)}")
                problems.append(f"{rel} needs {', '.join(absent)}, which Windows can't "
                                "load. Install Windows updates (Qt 6.12 needs Windows 10 "
                                "1809 or newer) and the Visual C++ runtime: " + VC_REDIST)
            else:
                problems.append(f"{rel} won't load: {exc}")
            return False
    say("  every library loaded")
    return True


def qml_test():
    try:
        from PySide6.QtCore import QByteArray, QUrl
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlComponent, QQmlEngine
    except Exception as exc:  # noqa: BLE001
        problems.append(f"PySide6 itself won't import: {exc}")
        say(f"  PySide6 won't import: {exc}")
        return
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    engine = QQmlEngine()
    component = QQmlComponent(engine)
    component.setData(QByteArray(QML_TEST.encode()), QUrl("check.qml"))
    obj = None if component.isError() else component.create()
    if obj is None:
        for error in component.errors():
            say(f"  {error.toString()}")
        problems.append("Friday's QML imports don't load, even with Friday's DLL preload "
                        "(see the lines above).")
    else:
        say("  QtQuick, Controls.Basic, Layouts, Effects, Dialogs, Shapes, QtCore: OK")
        if problems and all("DLL search path" in p for p in problems):
            say("  -> with Friday's DLL preload the windows load, so Friday will open them.")
            problems.clear()
    del obj, component, engine, app


def main():
    say(f"Python {sys.version.split()[0]} ({sys.executable})")
    say("\nPySide6 packages:")
    versions()
    say("\nEnvironment:")
    redirecting_environment()
    dirs = find_package_dirs()
    if "PySide6" not in dirs:
        problems.append("PySide6 isn't installed for this Python.")
    else:
        if sys.platform == "win32":    # the file names below are Windows'
            say(f"\nQt files in {dirs['PySide6']}:")
            missing_files(dirs)
            say("\nLoading the Controls style plugin the way Qt does:")
            qt_style_load(dirs)
            say("\nLoading each Qt library:")
            load_each(dirs)
            try:     # what Friday does before opening a window
                sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                import qt_panel_bridge
                qt_panel_bridge.prepare_qt_libraries()
            except Exception as exc:  # noqa: BLE001
                say(f"  (couldn't apply Friday's DLL preload: {exc})")
        say("\nLoading a QML window with Friday's imports:")
        qml_test()

    say("\n" + "=" * 70)
    if not problems:
        say("Qt looks healthy -- Friday's windows should open.")
        return 0
    say("Found:")
    for problem in problems:
        say(f"  * {problem}")
    say("\nFix (with Friday closed):")
    for step in REINSTALL:
        say(f"    {step}")
    say("If it still fails afterwards, install the Visual C++ runtime and restart:")
    say(f"    {VC_REDIST}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
