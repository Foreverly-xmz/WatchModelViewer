#!/usr/bin/env python3
"""Witchwood dagger. Run python3 tools/make_witchwood_dagger.py from the repo root."""
from pathlib import Path
from make_sample import write_png

ROOT = Path(__file__).resolve().parent.parent
NAME = "witchwood_dagger"
OUT = ROOT / "samples" / NAME
ATLAS = 64

# Each material gets a square tile. The blade uses one continuous drawing.
PALETTES = {
    "blade": "354255 52667a 778fa0 a9bec9 cfdee0 f4fff6",
    "edge": "879fae b9cdd4 e1f4f2 f8fff7",
    "oak": "371e19 572c1b 743e24 99572c",
    "wrap": "28191b 422427 58302b 693934",
    "brass": "83421a b66820 e6a339 ffda72",
    "gold": "b1671d e7a235 ffd76b fff0ae",
    "bronze": "442219 653319 915021 bb722a",
    "iron": "202430 333745 515866 79808a",
    "seal": "492516 894519 d98d2a ffe391",
}
TILES = {key: (i % 4 * 16, i // 4 * 16) for i, key in enumerate(PALETTES)}
COLOURS = {key: [tuple(bytes.fromhex(s)) + (255,) for s in row.split()]
           for key, row in PALETTES.items()}

# Read the blade from its tip down to the guard. Each pair gives width and height.
STEPS = [(2, 2), (4, 3), (6, 4), (8, 4), (6, 3)]
WIDTHS = [w for w, h in STEPS for _ in range(h)]


def tile_pixel(key, x, y):
    palette = COLOURS[key]
    if key == "blade":
        # A light cutting edge, two steel bevels and a dark central groove.
        distance = min(x, 15 - x)
        border = 8 - WIDTHS[y] // 2
        shade = 3 if x < 8 else 2
        if (x + y) % 11 in (0, 1):
            shade += 1
        if distance == 7 and y >= 5:
            shade = 1 if x == 7 else 0
        if distance <= border:
            shade = 5 if x < 8 or y in (2, 5, 9, 13) else 4
        if distance == 7 and y in (8, 11, 12, 13):
            return COLOURS["gold"][3 if x == 7 else 1]
        return palette[shade]
    if key == "seal":
        # A stamped brass four-point star with a dark recessed border.
        a, b = abs(x - 7.5), abs(y - 7.5)
        if max(a, b) > 5:
            return palette[3 if min(x, y) < 2 else 2]
        return palette[3 if a*b <= 2.4 else 0 if a+b < 7 else 1]
    if key == "oak":
        return palette[(x*7 + (y + x*3)//6) % 4]
    if key == "wrap":
        return palette[(x//3 + y) % 4]
    shade = 2 if (x*3 + y*7) % 9 else 1
    if y < 2 or x == 1:
        shade = 3
    if y >= 13 or x >= 14:
        shade = 0 if y == 15 else 1
    return palette[shade]


def make_texture():
    pixels = [[(48, 32, 28, 255)] * ATLAS for _ in range(ATLAS)]
    for key, (ox, oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy+y][ox+x] = tile_pixel(key, x, y)
    return pixels


CUBES = []


def box(x, bottom, width, height, depth, tile, top=None, z=0):
    # x and z mark the centre of the box. Heights start at the pommel.
    CUBES.append(((x-width/2, bottom, z-depth/2),
                  (x+width/2, bottom+height, z+depth/2), tile, top or tile))


# Stepped cap and a walnut grip bound like the broom handle.
box(0, 0, 2.6, .65, 2.6, "gold")
box(0, .65, 4, 1.5, 3.6, "bronze", "brass")
box(0, 2.15, 3.6, .8, 3.2, "gold")
box(0, 2.95, 2.65, 6.8, 2.55, "oak")
for y in (3.45, 5.35, 7.25):
    box(0, y, 2.92, .85, 2.82, "wrap", "iron")
box(0, 8.75, 3.15, 1, 3.05, "brass", "gold")
box(0, 9.75, 4, .75, 3.4, "iron", "bronze")

# Upswept quillons. Both faces have the same stamped maker's mark.
box(0, 10.5, 10, 1.05, 2.5, "bronze", "gold")
box(0, 11.55, 10, .7, 2.7, "brass", "gold")
for sign in (-1, 1):
    box(sign*5.75, 11, 1.5, 2.25, 2.4, "brass", "gold")
    box(sign*7, 12.25, 1, 2.15, 2, "gold")
    box(sign*7, 14.4, .8, .85, 1.6, "iron", "edge")
    box(0, 10.1, 3.6, 3.6, .55, "seal", "gold", sign*2)
box(0, 9.85, 4.2, 4.1, 3.45, "iron", "brass")
box(0, 12.25, 6.5, 1, 2.2, "brass", "gold")
box(0, 13.25, 6, .75, 1.9, "iron", "gold")

# A double-edged leaf blade tapering in both width and thickness.
y = 30
for width, height in STEPS:
    y -= height
    box(0, y, width, height, .54 + width*.13, "blade", "edge")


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
        for side, (corners, w, h) in faces.items():
            tile = top if side == "+y" else sides
            if sides == "blade" and side not in ("+z", "-z"):
                tile = "edge"
            if sides == "seal" and side not in ("+z", "-z"):
                tile = "brass"
            ox, oy = TILES[tile]
            if tile == "blade":
                ox += 8 - wide / 2
                oy += 30 - y1
            else:
                w = h = 16
            # Keep the texture sampler just inside each tile.
            u0, u1 = (ox+.04)/ATLAS, (ox+w-.04)/ATLAS
            v1, v0 = 1-(oy+.04)/ATLAS, 1-(oy+h-.04)/ATLAS
            face = []
            for (tu, tv), c in zip(((u0, v0), (u1, v0), (u1, v1), (u0, v1)), corners):
                v.append("v " + " ".join(f"{a / 16:.6f}" for a in c))  # 16 units = 1 block
                vt.append(f"vt {tu:.6f} {tv:.6f}")
                face.append(f"{len(v)}/{len(v)}/{vn_index[side]}")
            f.append("f " + " ".join(face))
    lines = ["# Made by tools/make_witchwood_dagger.py", f"mtllib {NAME}.mtl", f"o {NAME}", *v, *vt,
             *(f"vn {a} {b} {c}" for a, b, c in normals.values()), f"usemtl {NAME}_texture", *f]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines) + "\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png", ATLAS, ATLAS, make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")

