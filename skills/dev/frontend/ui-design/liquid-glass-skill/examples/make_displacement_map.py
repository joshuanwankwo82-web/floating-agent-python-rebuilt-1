"""Generate the Liquid Glass displacement map (rounded-rect SDF gradient).

Physics: the backdrop is sampled toward the interior at the rim (the 'lip'),
the center stays neutral grey (128 = no displacement). R = x-offset,
G = y-offset channels for feDisplacementMap. Chromium-only technique:
Safari/Firefox drop url() in backdrop-filter -> frost fallback is mandatory.
"""
import struct, zlib, base64, math, os

W = H = 360
RADIUS = 95      # corner radius px
RIM = 38         # refraction band width px
MAXDISP = 34     # max sampling offset (px) at the very edge


def sdf(px, py):
    """Signed distance to rounded rect (negative inside).
    Standard rounded-box SDF: radius is subtracted from the half-extent,
    so the box edge sits exactly at the canvas edge."""
    cx, cy = (W - 1) / 2.0, (H - 1) / 2.0
    hx, hy = W / 2.0 - RADIUS, H / 2.0 - RADIUS
    qx, qy = abs(px - cx) - hx, abs(py - cy) - hy
    ax, ay = max(qx, 0.0), max(qy, 0.0)
    return math.hypot(ax, ay) + min(max(qx, qy), 0.0) - RADIUS


def clamp(v):
    return max(0, min(255, int(round(v))))


pixels = bytearray()
e = 1.0
for y in range(H):
    for x in range(W):
        d = sdf(x, y)
        nx = (sdf(x + e, y) - sdf(x - e, y)) / (2 * e)
        ny = (sdf(x, y + e) - sdf(x, y - e)) / (2 * e)
        m = math.hypot(nx, ny) or 1.0
        nx, ny = nx / m, ny / m
        if d < -RIM:
            wgt = 0.0
        elif d <= 0:
            wgt = 1 - abs(d) / RIM
            wgt = wgt * wgt * (3 - 2 * wgt)          # smoothstep
        else:
            wgt = max(0.0, 1 - d / 14.0) * 0.7        # quick fade outside
        ox = -nx * wgt * MAXDISP
        oy = -ny * wgt * MAXDISP
        R = clamp(128 + ox * 255 / 64)
        G = clamp(128 + oy * 255 / 64)
        pixels += bytes((R, G, 128, 255))


def png_chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


raw = b"".join(b"\x00" + bytes(pixels[y * W * 4:(y + 1) * W * 4]) for y in range(H))
png = (b"\x89PNG\r\n\x1a\n"
       + png_chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0))
       + png_chunk(b"IDAT", zlib.compress(raw, 9))
       + png_chunk(b"IEND", b""))

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "displacement-map.png"), "wb") as f:
    f.write(png)
uri = "data:image/png;base64," + base64.b64encode(png).decode()
with open(os.path.join(here, "displacement-map.b64"), "w") as f:
    f.write(uri)
print("map: %dx%d, png %d bytes, base64 %d chars" % (W, H, len(png), len(uri)))
