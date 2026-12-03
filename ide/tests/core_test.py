"""Core editor, languages and runner (QML IDE)."""
import os
import time

from _qt import T, V

t = T("idecore")
app, W = t.app, t.W


def spans():
    hl = app.highlighter
    return sum(len(v) for v in (hl._spans or {}).values()) if hl else 0


def body(t):
    # ---- files ----
    app.open_file(f"{W}/src/main.py"); t.pump()
    t.chk("open + highlight py", spans() > 0, spans())
    app.open_file(f"{W}/unicode.py"); t.pump()
    t.chk("unicode", "日本語" in t.text())
    app.open_file(f"{W}/blob.bin"); t.pump()
    t.chk("binary guard", "binary" in t.text().lower() and app.current_buffer().get("readonly"))
    t0 = time.time(); app.open_file(f"{W}/big.py"); t.pump(0.05)
    dt = time.time() - t0
    t.chk("8000-line file fast", dt < 2.0 and t.text().count("\n") >= 7999, f"{dt:.2f}s")
    n = len(app.buffers)
    t.answers()              # error notices are swallowed (non-blocking)
    app.open_file(f"{W}/missing_zz.py"); t.pump()
    t.chk("missing file safe", len(app.buffers) == n and app._alive)

    # ---- edit/save ----
    app.open_file(f"{W}/notes.txt"); t.pump()
    app.insert_text(at="start", text="EDITED "); t.pump(0.3)
    t.chk("dirty flag", app.current_buffer().get("modified") is True)
    app.save_file()
    with open(f"{W}/notes.txt") as fh:
        t.chk("save to disk", fh.read().startswith("EDITED"))

    # ---- tabs ----
    n = len(app.buffers); app.new_file(); t.pump()
    t.chk("new tab", len(app.buffers) == n + 1 and app.tabs.rowCount() == n + 1)
    app.close_current_tab(); t.pump()
    t.chk("close tab", len(app.buffers) == n)

    # ---- find/replace ----
    with open(f"{W}/rep.txt", "w") as fh:
        fh.write("alpha beta alpha\n")
    app.open_file(f"{W}/rep.txt"); t.pump()
    app.show_find(True)
    cnt = app.find_update("alpha")
    t.chk("find", cnt == 2 and app._st["findCount"] == 2, cnt)
    app.replace_all_in_editor("Z"); t.pump()
    t.chk("replace all", t.text().startswith("Z beta Z"), repr(t.text()[:20]))
    app.hide_find()

    # ---- workspace search ----
    app.show_sidebar_mode("search")
    app.search_workspace("searchable_token")
    t.chk("workspace search",
          t.wait_for(lambda: len({r["path"] for r in app.searchModel.rows if r.get("path")}) >= 2),
          len(app.searchModel.rows))

    # ---- goto/index/autocomplete ----
    app.open_file(f"{W}/big.py"); t.pump()
    app.goto_line(50); t.pump()
    t.chk("goto line", app.cursor_line_col()[0] == 50, app.cursor_line_col())
    files = app._index_workspace()
    t.chk("index workspace", any(f.endswith("main.py") for f in files), len(files))
    app.new_file(); t.pump()
    app.insert_text(at="start", text="def my_function_x():\n    pass\nmy_fu"); t.pump()
    app.set_cursor("end"); t.pump()
    app.autocomplete(True); t.pump()
    words = [r["word"] for r in app.completionModel.rows]
    t.chk("autocomplete", "my_function_x" in words, words[:5])
    app.completion_accept(words.index("my_function_x") if "my_function_x" in words else 0)
    t.pump()
    t.chk("autocomplete inserts the word", t.text().endswith("my_function_x"))
    app.current_buffer()["modified"] = False
    app.close_current_tab()

    # ---- view ----
    app.zoom(1); app.zoom(1)
    app.reset_zoom()
    t.chk("zoom reset 75%", app._st["zoom"] == 0.75)
    app.open_file(f"{W}/notes.txt"); t.pump()
    app.insert_text(at="start", text="KEEP ")
    ok = True
    for name in V.THEMES:
        app.set_theme(name); t.pump(0.08)
        ok &= app._st["theme"] == name and t.text().startswith("KEEP ")
    t.chk("themes", ok, f"{len(V.THEMES)} themes, unsaved edit kept")
    app.set_theme(V.DEFAULT_THEME)
    m = app._st["minimapVisible"]; app.toggle_minimap()
    t.chk("minimap", app._st["minimapVisible"] is (not m))
    app.toggle_minimap()
    s = app._st["sidebarVisible"]; app.toggle_sidebar(); t.pump()
    ok = app._st["sidebarVisible"] is (not s)
    app.toggle_sidebar(); t.pump()
    t.chk("sidebar toggle", ok and app._st["sidebarVisible"] is s)
    app.save_file()

    # ---- external changes ----
    app.open_file(f"{W}/README.md"); t.pump()
    time.sleep(0.05)
    with open(f"{W}/README.md", "w") as fh:
        fh.write("changed outside\n")
    os.utime(f"{W}/README.md", (time.time() + 5, time.time() + 5))
    app._check_external_changes(); t.pump()
    t.chk("external reload", t.text().startswith("changed outside"))
    app.insert_text(at="start", text="MINE "); t.pump(0.2)
    with open(f"{W}/README.md", "w") as fh:
        fh.write("changed again\n")
    os.utime(f"{W}/README.md", (time.time() + 10, time.time() + 10))
    app._check_external_changes(); t.pump()
    t.chk("conflict guard keeps edits", t.text().startswith("MINE ")
          and app.current_buffer().get("conflict") is True)

    dirty = sorted(b["name"] for b in app.buffers if b.get("modified"))
    t.chk("only really-edited buffers are dirty", dirty == ["README.md", "rep.txt"], dirty)
    # window close with unsaved edits asks first (Alt+F4 / title-bar X)
    t.answers("cancel")
    app._win.close(); t.pump(0.2)
    t.chk("WM_DELETE bound (close asks, cancel keeps the window)",
          app._alive and t.asked and t.asked[-1][0] == "unsaved", t.asked[-1:])
    app.current_buffer()["modified"] = False

    # ---- languages ----
    samples = {"x.js": "function f(){return 1}\n", "x.ts": "let a: number = 1;\n",
               "x.c": "int main(){return 0;}\n", "x.cpp": "int main(){return 0;}\n",
               "x.java": "class A{}\n", "x.go": "func main(){}\n",
               "x.rs": "fn main(){}\n", "x.rb": "def f; end\n",
               "x.php": "<?php function f(){} ?>\n", "x.sql": "select * from t;\n",
               "x.css": "a{color:red}\n", "x.html": "<div id='a'>x</div>\n",
               "x.json": '{"a":1}\n', "x.yml": "a: 1\n", "x.md": "# T\n",
               "x.sh": "if true; then echo x; fi\n", "x.kt": "fun m(){}\n",
               "x.swift": "func f(){}\n", "x.cs": "class A{}\n", "x.lua": "local a=1\n"}
    ok = 0
    for fn, src in samples.items():
        with open(f"{W}/{fn}", "w") as fh:
            fh.write(src)
        app.open_file(f"{W}/{fn}"); t.pump(0.03)
        if spans() > 0:
            ok += 1
        else:
            print("     no tokens:", fn)
    t.chk("18 languages highlight", ok >= 18, f"{ok}/{len(samples)}")

    # ---- run ----
    app.open_file(f"{W}/src/main.py"); t.pump()
    app.run_file()
    t.chk("F5 run", t.wait_for(lambda: "|v| = 5.0" in t.term(), 12), t.term()[-120:])
    t.chk("tasks detected", len(app.all_tasks()) > 0)


t.run(body)
