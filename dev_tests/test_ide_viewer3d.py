"""The IDE's 3D viewer pane (Viewer3D.qml + the bundled three.js page):
Friday's IDE opens GLB / glTF / FBX / OBJ files in a real viewer instead
of a binary-file warning.

Proven here, all against a real IDEApp under Xvfb:
  * routing: .glb/.gltf/.fbx/.obj open as kind "3d" panes (state carries
    modelPath/modelUrl); .txt still opens as text; a missing model file
    is refused; tab switches restore the model; closing works.
  * rendering: the bundled viewer3d.html page actually LOADS and
    RENDERs a hand-built minimal GLB and a hand-built ASCII FBX inside
    the pane's WebEngineView -- the pane reports "3D · 1 part · GLB/FBX"
    through set_media_info, exactly like the image pane reports pixels.
  * the assets are complete (all loaders present), and the pane states
    its format in the status bar.

Run with:
    xvfb-run -a python3 dev_tests/test_ide_viewer3d.py
"""
import json
import os
import struct
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ide"))
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
                      "--enable-unsafe-swiftshader --ignore-gpu-blocklist")
os.environ.setdefault("FRIDAY_MEMORY_PATH",
                      tempfile.mkdtemp(prefix="friday-viewer3d-"))

import friday_ide.core as core  # noqa: E402

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


# ---------------------------------------------------------------------------
# fixtures: a minimal GLB (one triangle) and a minimal ASCII FBX
# ---------------------------------------------------------------------------
def make_glb(path):
    positions = struct.pack("<9f", -1.0, 0.0, 0.0, 1.0, 0.0, 0.0,
                            0.0, 2.0, 0.0)
    blob = positions + struct.pack("<3H", 0, 1, 2)
    js = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Triangle"}],
        "meshes": [{"name": "Tri", "primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1,
             "material": 0, "mode": 4}]}],
        "materials": [{"name": "mat", "pbrMetallicRoughness": {
            "baseColorFactor": [0.2, 0.6, 1.0, 1.0],
            "metallicFactor": 0.1, "roughnessFactor": 0.7}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3,
             "type": "VEC3", "min": [-1.0, 0.0, 0.0],
             "max": [1.0, 2.0, 0.0]},
            {"bufferView": 1, "componentType": 5123, "count": 3,
             "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 6}],
        "buffers": [{"byteLength": 42}],
    }
    j = json.dumps(js, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(blob)
    with open(path, "wb") as fh:
        fh.write(b"glTF" + struct.pack("<II", 2, total) +
                 struct.pack("<II", len(j), 0x4E4F534A) + j +
                 struct.pack("<II", len(blob), 0x004E4942) + blob)
    return total, len(j)


def make_metallic_cm_glb(path):
    """A 200-unit centimeter-scale 100%-metallic PBR quad with NO normals --
    previously rendered completely dark/invisible due to missing PMREM
    environment, missing normals, and unscaled object.scale."""
    positions = struct.pack(
        "<12f",
        -100.0, -100.0, 0.0,
        100.0, -100.0, 0.0,
        100.0, 100.0, 0.0,
        -100.0, 100.0, 0.0,
    )
    blob = positions + struct.pack("<6H", 0, 1, 2, 0, 2, 3)
    js = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "MetalQuad"}],
        "meshes": [{"name": "MetalQuad", "primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1,
             "material": 0, "mode": 4}]}],
        "materials": [{"name": "chrome", "pbrMetallicRoughness": {
            "baseColorFactor": [0.82, 0.86, 0.92, 1.0],
            "metallicFactor": 1.0, "roughnessFactor": 0.18}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 4,
             "type": "VEC3", "min": [-100.0, -100.0, 0.0],
             "max": [100.0, 100.0, 0.0]},
            {"bufferView": 1, "componentType": 5123, "count": 6,
             "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 48},
                        {"buffer": 0, "byteOffset": 48, "byteLength": 12}],
        "buffers": [{"byteLength": 60}],
    }
    j = json.dumps(js, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(blob)
    with open(path, "wb") as fh:
        fh.write(b"glTF" + struct.pack("<II", 2, total) +
                 struct.pack("<II", len(j), 0x4E4F534A) + j +
                 struct.pack("<II", len(blob), 0x004E4942) + blob)
    return total, len(j)


FBX_ASCII = """; FBX 7.3.0 project file
FBXHeaderExtension:  {
\tFBXHeaderVersion: 1003
\tFBXVersion: 7300
\tCreator: "friday-test"
}
Definitions:  {
\tVersion: 100
\tCount: 2
\tObjectType: "Model" {
\t\tCount: 1
\t}
\tObjectType: "Geometry" {
\t\tCount: 1
\t}
}
Objects:  {
\tGeometry: 1234, "Geometry::tri", "Mesh" {
\t\tVertices: *9 {
\t\t\ta: -1,0,0,1,0,0,0,2,0
\t\t}
\t\tPolygonVertexIndex: *3 {
\t\t\ta: 0,1,-3
\t\t}
\t\tGeometryVersion: 124
\t}
\tModel: 5678, "Model::tri", "Mesh" {
\t\tVersion: 232
\t\tProperties70:  {
\t\t}
\t\tShading: T
\t\tCulling: "CullingOff"
\t}
}
Connections:  {
\tC: "OO",1234,5678
}
"""


def part_a():
    """Routing metadata and the bundled assets -- no GUI needed."""
    check("the 3D extension set is glb/gltf/fbx/obj",
          core.VIEWER_3D_EXT == {"glb", "gltf", "fbx", "obj"})
    check("routing: every 3D extension categorizes as 3d",
          all(core.category(e) == "3d"
              for e in ("glb", "gltf", "fbx", "obj")))
    check("the tab/explorer shows the blue 3D monogram",
          core.file_icon("model.glb") == ("#3d8bfd", "3D")
          and core.file_icon("scene.FBX") == ("#3d8bfd", "3D"))
    assets = ROOT / "ide" / "friday_ide" / "assets" / "viewer3d"
    html = (assets / "viewer3d.html")
    check("the viewer page and its libraries are bundled",
          all((assets / n).is_file() for n in
              ("viewer3d.html", "three.min.js", "GLTFLoader.js",
               "FBXLoader.js", "OBJLoader.js", "OrbitControls.js",
               "fflate.min.js")))
    body = html.read_text(encoding="utf-8") if html.is_file() else ""
    check("the page wires every loader + orbit controls",
          all(s in body for s in ("three.min.js", "GLTFLoader.js",
                                  "FBXLoader.js", "OBJLoader.js",
                                  "OrbitControls.js", "fflate.min.js",
                                  "GLTFLoader().load", "FBXLoader().load",
                                  "OrbitControls")))
    tmp = tempfile.mkdtemp(prefix="friday-glb-")
    glb = os.path.join(tmp, "tri.glb")
    total, jlen = make_glb(glb)
    raw = open(glb, "rb").read()
    check("the fixture GLB is a structurally valid GLB",
          raw[:4] == b"glTF"
          and struct.unpack("<I", raw[4:8])[0] == 2
          and struct.unpack("<I", raw[8:12])[0] == total == len(raw)
          and struct.unpack("<I", raw[12:16])[0] == jlen
          and struct.unpack("<I", raw[16:20])[0] == 0x4E4F534A
          and struct.unpack("<I", raw[24 + jlen:28 + jlen])[0]
          == 0x004E4942)


def part_b():
    """The real IDE opens 3D models as viewer panes and renders them."""
    import ide as ide_mod  # noqa: E402  -- the same shim the other tests use

    ws = tempfile.mkdtemp(prefix="friday-3d-ws-")
    glb = os.path.join(ws, "tri.glb")
    make_glb(glb)
    fbx = os.path.join(ws, "tri.fbx")
    with open(fbx, "w", encoding="utf-8") as fh:
        fh.write(FBX_ASCII)
    txt = os.path.join(ws, "notes.txt")
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("plain text\n")

    app = ide_mod.IDEApp(ws, agent_controlled=True, show_chat=False)

    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.process_events()
            time.sleep(0.01)

    def wait_media_info(fragment, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            app.process_events()
            buf = app.current_buffer()
            info = (buf or {}).get("media_info") or ""
            if fragment in info:
                return info
            time.sleep(0.05)
        return (app.current_buffer() or {}).get("media_info") or ""

    try:
        pump(0.5)
        check("the IDE booted with WebEngine ready for the 3D pane",
              ide_mod.ensure_webengine() is True)
        check("the local-file access for the viewer page is on",
              ide_mod.enable_webengine_file_access() is True)

        # -- GLB: routes to a 3d pane and actually renders -----------------
        app.open_file(glb)
        app.process_events()
        buf = app.current_buffer()
        check("a .glb opens as a 3D pane",
              buf.get("kind") == "3d"
              and app._st.get("currentKind") == "3d")
        check("the pane points at the real model file",
              app._st.get("modelPath") == glb
              and app._st.get("modelUrl").startswith("file://"))
        info = wait_media_info("GLB")
        check("the GLB RENDERS: the pane reports its parts and format",
              "3D ·" in info and "GLB" in info and "part" in info,
              )
        app.update_status()
        check("the status bar states the 3D format",
              "GLB" in (app._st.get("statusLang") or ""))

        # -- FBX: same pane, own buffer, actually renders -------------------
        app.open_file(fbx)
        app.process_events()
        buf = app.current_buffer()
        check("an .fbx opens as a 3D pane too",
              buf.get("kind") == "3d"
              and app._st.get("currentKind") == "3d"
              and app._st.get("modelPath") == fbx)
        info = wait_media_info("FBX")
        if not ("3D ·" in info and "FBX" in info):
            print(f"    [diagnostic] FBX media_info after wait: {info!r}; "
                  f"currentKind={app._st.get('currentKind')!r}, "
                  f"modelPath={app._st.get('modelPath')!r}")
        check("the FBX RENDERS: parts reported with the FBX format",
              "3D ·" in info and "FBX" in info)

        # -- a text file still opens as text and clears the model ----------
        app.open_file(txt)
        app.process_events()
        check("a .txt still opens as text",
              app.current_buffer().get("kind") == "file"
              and app._st.get("currentKind") == "file"
              and app._st.get("modelPath") == "")
        # -- back to the GLB tab: model + info restored ----------------------
        app.switch_tab(0)
        app.process_events()
        check("switching back restores the model pane",
              app._st.get("currentKind") == "3d"
              and app._st.get("modelPath") == glb
              and "GLB" in ((app.current_buffer() or {}).get("media_info")
                            or ""))

        # -- a missing model file is refused, not opened ---------------------
        n_before = len(app.buffers)
        app.open_file(os.path.join(ws, "ghost.glb"))
        app.process_events()
        check("a missing .glb is refused (no pane, no buffer)",
              len(app.buffers) == n_before
              and app.current_buffer().get("kind") == "3d")

        # -- closing a 3D tab works ------------------------------------------
        app.close_tab(1, prompt=False)
        app.process_events()
        check("closing the FBX pane leaves the others intact",
              len(app.buffers) == n_before - 1
              and all(b.get("kind") != "3d" or b["path"] == glb
                      for b in app.buffers))

        # -- Studio lighting, auto-scale & WebGL pixel visibility ------------
        metal_glb = os.path.join(ws, "chrome_cm.glb")
        make_metallic_cm_glb(metal_glb)
        app.open_file(metal_glb)
        info_metal = wait_media_info("GLB")
        from PySide6.QtCore import QObject
        pane = app._win.findChild(QObject, "viewer3dPane")
        lt = {}
        if pane is not None:
            deadline = time.time() + 5.0
            while time.time() < deadline:
                app.process_events()
                raw_lt = str(pane.property("lightingJson") or "{}")
                try:
                    cand = json.loads(raw_lt)
                except Exception:
                    cand = {}
                if cand.get("scaledMaxDim"):
                    lt = cand
                    break
                time.sleep(0.05)
        print(f"    [3D lighting telemetry] {lt}")
        check("studio lighting rig + PMREM environment map are active",
              "GLB" in info_metal
              and lt.get("hasEnvironment") is True
              and int(lt.get("lightCount") or 0) >= 7)
        check("200-unit centimeter model is scaled cleanly into the 2.6-unit view box",
              2.4 <= float(lt.get("scaledMaxDim") or 0.0) <= 2.8)
        check("rendered 3D model pixels are visibly bright (not dark/invisible)",
              int(lt.get("maxCenterLuma") or 0) >= 90
              and int(lt.get("litCenterPixels") or 0) >= 40)
    finally:
        app._stop_background()
        try:
            app.close_window(animate=False)
        except Exception:  # noqa: BLE001
            pass
        pump(0.3)


def main():
    part_a()
    part_b()
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
