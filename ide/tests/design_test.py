"""Design system (QML IDE): palette integrity, readability, colour maths,
window chrome and that the UI stays usable through every switch."""
import os
import re

from _qt import T, V, IDE_DIR
from friday_ide import core

t = T("idedesign")
app, W = t.app, t.W
QML = os.path.join(IDE_DIR, "friday_ide", "qml")


def lum(hexcol):
    r, g, b = core._rgb(hexcol)

    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def sidebar():
    return next((it for it in t.items()
                 if it.metaObject().className().startswith("SideBar")), None)


def body(t):
    # ---------------- palette integrity ----------------
    keys = {name: set(pal) for name, pal in V.THEMES.items()}
    base = keys[V.DEFAULT_THEME]
    missing = {n: sorted(base ^ k) for n, k in keys.items() if base ^ k}
    t.chk("all themes define the same keys", not missing, missing)
    bad = [(n, k, v) for n, pal in V.THEMES.items() for k, v in pal.items()
           if not (isinstance(v, str) and re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", v))]
    t.chk("every colour is a valid hex", not bad, bad[:3])

    # ---------------- readability ----------------
    poor = []
    for name, pal in V.THEMES.items():
        for label, fg, bg in (("body text", pal["fg"], pal["editor"]),
                              ("dim text", pal["fg_dim"], pal["sidebar"]),
                              ("editor text", pal["text_fg"], pal["editor"]),
                              ("status text", pal["status_fg"], pal["statusbar"]),
                              ("active tab", pal["fg_bright"], pal["tab_active"])):
            r = contrast(fg, bg)
            if r < 4.5:
                poor.append(f"{name}/{label}={r:.1f}")
    t.chk("text meets 4.5:1 contrast everywhere", not poor, poor)
    faint = [f"{n}={contrast(p['fg_faint'], p['editor']):.1f}" for n, p in V.THEMES.items()
             if contrast(p["fg_faint"], p["editor"]) < 2.5]
    t.chk("faint text still visible (>=2.5:1)", not faint, faint)
    harsh = [f"{n}={contrast(p['border_soft'], p['sidebar']):.1f}" for n, p in V.THEMES.items()
             if contrast(p["border_soft"], p["sidebar"]) > 2.2]
    t.chk("separators are subtle (<=2.2:1)", not harsh, harsh)
    weak = [f"{n}={contrast(p['accent'], p['tabbar']):.1f}" for n, p in V.THEMES.items()
            if contrast(p["accent"], p["tabbar"]) < 2.5]
    t.chk("accent reads against the tab bar", not weak, weak)

    # ---------------- colour maths ----------------
    t.chk("mix endpoints exact", core.mix("#000000", "#ffffff", 0) == "#000000"
          and core.mix("#000000", "#ffffff", 1) == "#ffffff")
    t.chk("mix midpoint blends", core.mix("#000000", "#ffffff", 0.5) in ("#7f7f7f", "#808080"))
    t.chk("mix tolerates junk", core.mix("nonsense", "#123456", 0.5) == "#123456")

    # ---------------- QML uses the palette, not ad-hoc colours ----------------
    every = set()
    for fn in os.listdir(QML):
        if fn.endswith(".qml"):
            with open(os.path.join(QML, fn), encoding="utf-8") as fh:
                every |= set(re.findall(r"ide\.colors\.([a-z_]+)", fh.read()))
    unknown = sorted(k for k in every if k not in base)
    t.chk("every ide.colors.* the QML reads exists in the palette", not unknown,
          unknown or f"{len(every)} keys")
    t.chk("QML colours follow the active theme",
          all(app.colors[k] == core.C[k] for k in ("editor", "fg", "accent")))

    # ---------------- window chrome ----------------
    from PySide6.QtCore import Qt
    t.chk("IDE draws its own frameless chrome",
          bool(app._win.flags() & Qt.FramelessWindowHint))
    names = {it.metaObject().className().split("_QML")[0] for it in t.items()}
    for part, label in (("TitleBar", "title bar"), ("ActivityBar", "activity bar"),
                        ("SideBar", "sidebar"), ("EditorArea", "editor tab strip"),
                        ("BottomPanel", "terminal panel"), ("StatusBar", "status bar")):
        t.chk(f"{label} is a QML component", part in names)
    app._set(chatVisible=True); t.pump(0.3)
    chat = [it for it in t.items() if it.metaObject().className().startswith("ChatSidePanel")]
    t.chk("IDE chat is a QML component", bool(chat) and chat[0].isVisible())
    app._set(chatVisible=False); t.pump(0.2)

    # ---------------- sidebar collapses and returns ----------------
    sb = sidebar()
    w0 = sb.width() if sb else 0
    t.chk("sidebar starts visible", sb is not None and sb.isVisible() and w0 > 100, w0)
    app.toggle_sidebar(); t.pump(0.3)
    t.chk("sidebar hides", not sidebar().isVisible())
    app.toggle_sidebar(); t.pump(0.3)
    t.chk("sidebar returns to full width", sidebar().isVisible()
          and abs(sidebar().width() - w0) < 2, (w0, sidebar().width()))

    # ---------------- usable after every switch ----------------
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.05)
        t.chk(f"theme {name}: QML palette applied", app.colors["editor"] == V.THEMES[name]["editor"])
    app.set_theme(V.DEFAULT_THEME); t.pump(0.1)
    app.open_file(f"{W}/notes.txt"); t.pump()
    app.insert_text(at="start", text="ok "); t.pump(0.2)
    t.chk("editor usable after all switches", t.text().startswith("ok searchable_token"))
    app.current_buffer()["modified"] = False


t.run(body)
