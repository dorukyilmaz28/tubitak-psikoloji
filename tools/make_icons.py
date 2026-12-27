"""Uygulama ikonlarını (PNG) bağımlılık olmadan üretir.

    python tools/make_icons.py
"""

import math
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "icons")
BG = (36, 99, 86)        # #246356
LEAF = (247, 246, 239)   # #F7F6EF


def png(width, height, pixels):
    raw = b"".join(b"\x00" + bytes(row) for row in pixels)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def inside_rounded(x, y, size, radius):
    if radius <= 0:
        return True
    cx = min(max(x, radius), size - radius)
    cy = min(max(y, radius), size - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2


def inside_leaf(x, y, size, scale):
    # Merkezde, 45° döndürülmüş badem biçimli yaprak + ortasında damar
    c = size / 2
    u = (x - c) / (size * scale)
    v = (y - c) / (size * scale)
    a = math.radians(-45)
    ru = u * math.cos(a) - v * math.sin(a)
    rv = u * math.sin(a) + v * math.cos(a)
    # İki çemberin kesişimi (badem)
    r, d = 0.5, 0.24
    in_leaf = (ru ** 2 + (rv - d) ** 2 <= r ** 2) and (ru ** 2 + (rv + d) ** 2 <= r ** 2)
    vein = abs(rv) < 0.018 and -0.30 < ru < 0.22
    return in_leaf and not vein


def render(size, radius_ratio, leaf_scale, ss=4):
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            bg_hits = leaf_hits = 0
            for sy in range(ss):
                for sx in range(ss):
                    x = px + (sx + 0.5) / ss
                    y = py + (sy + 0.5) / ss
                    if inside_rounded(x, y, size, size * radius_ratio):
                        bg_hits += 1
                        if inside_leaf(x, y, size, leaf_scale):
                            leaf_hits += 1
            total = ss * ss
            alpha = bg_hits / total
            if bg_hits == 0:
                row += [0, 0, 0, 0]
                continue
            t = leaf_hits / bg_hits
            col = [round(BG[i] * (1 - t) + LEAF[i] * t) for i in range(3)]
            row += col + [round(255 * alpha)]
        rows.append(row)
    return png(size, size, rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    targets = [
        ("icon-192.png", 192, 0.22, 0.62),
        ("icon-512.png", 512, 0.22, 0.62),
        ("maskable-512.png", 512, 0.0, 0.44),   # tam kare, güvenli alanda yaprak
        ("apple-touch-icon.png", 180, 0.0, 0.56),
        ("favicon-32.png", 32, 0.22, 0.66),
    ]
    for name, size, radius, leaf in targets:
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(render(size, radius, leaf, ss=3 if size > 200 else 4))
        print("yazıldı:", name)


if __name__ == "__main__":
    main()
