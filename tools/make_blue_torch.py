#!/usr/bin/env python3
"""
make_blue_torch.py: builds a blocky glowing blue torch model.

It writes the same three files Blockbench's "Export OBJ Model" writes into
samples/blue_torch/, so it can be published with:
    ./publish-model samples/blue_torch --name "Blue torch"
Standard library only.
"""

from pathlib import Path

from make_sample import write_png  # reuse the tiny PNG writer

ROOT = Path(__file__).resolve().parent.parent
NAME = "blue_torch"
OUT = ROOT / "samples" / NAME
ATLAS = 32

# 32x32 texture made of four 16x16 tiles
TILES = {"wood": (0, 0), "glow": (16, 0), "hot": (0, 16), "spark": (16, 16)}

WOOD = [(122, 88, 50), (104, 74, 41), (86, 60, 33), (138, 101, 59)]
HOT = [(214, 246, 255), (160, 226, 255), (240, 253, 255), (188, 236, 255)]
SPARK = [(96, 190, 255), (150, 220, 255), (62, 150, 255), (190, 238, 255)]


def tile_pixel(tile, x, y):
    if tile == "wood":  # long vertical grain with a few darker knots
        return WOOD[(x * 5 + (y // 3) * (x + 1)) % 4] + (255,)
    if tile == "glow":  # brightest at the top, deep blue at the bottom
        rows = [(150, 224, 255), (58, 156, 255), (22, 92, 236)]
        r, g, b = rows[min(y, 2)]
        lift = 22 if (x + y) % 2 else 0
        return (min(r + lift, 255), min(g + lift, 255), b, 255)
    colours = {"hot": HOT, "spark": SPARK}[tile]
    return colours[(x * 7 + y * 11 + x * y) % 4] + (255,)


def make_texture():
    pixels = [[(0, 0, 0, 0)] * ATLAS for _ in range(ATLAS)]
    for name, (ox, oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy + y][ox + x] = tile_pixel(name, x, y)
    return pixels


# Cubes in Blockbench units: (from xyz, to xyz, tile for the sides, tile for the top)
CUBES = [
    ((-1, 0, -1), (1, 8, 1), "wood", "wood"),            # stick
    ((-1.5, 8, -1.5), (1.5, 11, 1.5), "glow", "hot"),    # glowing head
    ((-1, 11, -1), (1, 12, 1), "hot", "hot"),            # white-hot tip
    # sparks floating around the head
    ((2.3, 10.5, 0.4), (2.9, 11.1, 1.0), "spark", "hot"),
    ((-2.9, 9.2, -1.0), (-2.3, 9.8, -0.4), "spark", "hot"),
    ((-1.9, 12.2, 0.8), (-1.4, 12.7, 1.3), "spark", "hot"),
    ((0.9, 13.0, -0.9), (1.4, 13.5, -0.4), "spark", "hot"),
    ((0.2, 9.4, 2.4), (0.7, 9.9, 2.9), "spark", "hot"),
]


def write_obj():
    normals = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0),
               "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
    vn_index = {k: i + 1 for i, k in enumerate(normals)}
    v, vt, f = [], [], []
    for (x0, y0, z0), (x1, y1, z1), sides, top in CUBES:
        wide, tall, deep = x1 - x0, y1 - y0, z1 - z0
        faces = {  # counter-clockwise corners seen from outside, then the face size
            "+z": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], wide, tall),
            "-z": ([(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], wide, tall),
            "+x": ([(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], deep, tall),
            "-x": ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], deep, tall),
            "+y": ([(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], wide, deep),
            "-y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], wide, deep),
        }
        for n, (side, (corners, w, h)) in enumerate(faces.items()):
            ox, oy = TILES[top if side == "+y" else sides]
            ox += n * 2  # each side shows a different strip of the tile
            # One texture pixel per unit keeps it chunky.
            w, h = max(1, round(w)), max(1, round(h))
            u0, u1 = ox / ATLAS, (ox + w) / ATLAS
            v1, v0 = 1 - oy / ATLAS, 1 - (oy + h) / ATLAS  # OBJ v counts up from the bottom
            face = []
            for (tu, tv), c in zip(((u0, v0), (u1, v0), (u1, v1), (u0, v1)), corners):
                v.append("v " + " ".join(f"{a / 16:.6f}" for a in c))  # 16 units = 1 block
                vt.append(f"vt {tu:.6f} {tv:.6f}")
                face.append(f"{len(v)}/{len(v)}/{vn_index[side]}")
            f.append("f " + " ".join(face))
    lines = ["# Made by tools/make_blue_torch.py", f"mtllib {NAME}.mtl", f"o {NAME}", *v, *vt,
             *(f"vn {a} {b} {c}" for a, b, c in normals.values()), f"usemtl {NAME}_texture", *f]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines) + "\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png", ATLAS, ATLAS, make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")
