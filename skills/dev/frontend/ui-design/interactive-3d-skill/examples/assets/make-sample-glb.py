#!/usr/bin/env python3
"""make-sample-glb.py — generates examples/assets/sample-cube.glb

A minimal, spec-valid binary glTF 2.0 asset (Khronos GLB container: 12-byte
header + JSON chunk + BIN chunk, 4-byte padding). 24 vertices with per-face
normals, 36 indices, one PBR material in the skill's accent cyan. Used by
model-viewer.html to exercise the glb loading path with zero downloads.

Run:  python3 make-sample-glb.py   →  writes sample-cube.glb + validates chunks
"""
import json
import struct
from pathlib import Path

FLOATS = struct.pack  # alias

# 24 vertices: 4 per face, each with its face normal (CCW from outside).
FACES = [
    ((1, 0, 0),  [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]),
    ((-1, 0, 0), [(-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)]),
    ((0, 1, 0),  [(1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)]),
    ((0, -1, 0), [(1, -1, 1), (-1, -1, 1), (-1, -1, -1), (1, -1, -1)]),
    ((0, 0, 1),  [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
    ((0, 0, -1), [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1)]),
]

positions, normals, indices = [], [], []
for normal, corners in FACES:
    base = len(positions)
    for corner in corners:
        positions.extend(corner)
        normals.extend(normal)
    indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

pos_bin = struct.pack(f'<{len(positions)}f', *positions)
nrm_bin = struct.pack(f'<{len(normals)}f', *normals)
idx_bin = struct.pack(f'<{len(indices)}I', *indices)

def pad4(b, fill):
    return b + bytes([fill]) * ((4 - len(b) % 4) % 4)

bin_chunk = pad4(pos_bin + nrm_bin + idx_bin, 0x00)
views = [
    {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bin), "target": 34962},
    {"buffer": 0, "byteOffset": len(pos_bin), "byteLength": len(nrm_bin), "target": 34962},
    {"buffer": 0, "byteOffset": len(pos_bin) + len(nrm_bin),
     "byteLength": len(idx_bin), "target": 34963},
]
xs, ys, zs = positions[0::3], positions[1::3], positions[2::3]
pos_min = [min(xs), min(ys), min(zs)]
pos_max = [max(xs), max(ys), max(zs)]

gltf = {
    "asset": {"version": "2.0", "generator": "make-sample-glb.py (skill #21)"},
    "scene": 0,
    "scenes": [{"nodes": [0]}],
    "nodes": [{"mesh": 0, "name": "SampleCube"}],
    "meshes": [{"name": "Cube", "primitives": [{
        "attributes": {"POSITION": 0, "NORMAL": 1},
        "indices": 2, "material": 0}]}],
    "materials": [{
        "name": "Cyan",
        "pbrMetallicRoughness": {
            "baseColorFactor": [0.490, 0.827, 0.988, 1.0],
            "metallicFactor": 0.1, "roughnessFactor": 0.55},
        "doubleSided": True}],
    "accessors": [
        {"bufferView": 0, "componentType": 5126, "count": len(positions) // 3,
         "type": "VEC3", "min": pos_min, "max": pos_max},
        {"bufferView": 1, "componentType": 5126, "count": len(normals) // 3,
         "type": "VEC3"},
        {"bufferView": 2, "componentType": 5125, "count": len(indices),
         "type": "SCALAR"}],
    "bufferViews": views,
    "buffers": [{"byteLength": len(bin_chunk)}],
}

json_bin = pad4(json.dumps(gltf, separators=(',', ':')).encode(), 0x20)
total = 12 + 8 + len(json_bin) + 8 + len(bin_chunk)
glb = (
    struct.pack('<III', 0x46546C67, 2, total)          # magic 'glTF', v2, len
    + struct.pack('<II', len(json_bin), 0x4E4F534A)    # JSON chunk
    + json_bin
    + struct.pack('<II', len(bin_chunk), 0x004E4942)   # BIN chunk
    + bin_chunk
)

out = Path(__file__).with_name('sample-cube.glb')
out.write_bytes(glb)

# ---- validate: parse the container back per Khronos 4.4.2/4.4.3 ----
assert glb[:4] == b'glTF', 'bad magic'
magic, version, length = struct.unpack('<III', glb[:12])
jlen, jtype = struct.unpack('<II', glb[12:20])
json_data = glb[20:20 + jlen]
blen, btype = struct.unpack('<II', glb[20 + jlen:28 + jlen])
bin_data = glb[28 + jlen:28 + jlen + blen]
assert version == 2 and length == total and len(glb) == total, 'header mismatch'
assert jtype == 0x4E4F534A and btype == 0x004E4942, 'chunk types'
assert blen >= gltf['buffers'][0]['byteLength'], 'BIN chunk too small'
doc = json.loads(json_data)
assert doc['accessors'][2]['count'] == 36 and doc['accessors'][0]['count'] == 24

print(f'OK {out.name}: {len(glb)} bytes, 24 verts / 36 indices, '
      f'json chunk {jlen}B, bin chunk {blen}B, total {total}B')
