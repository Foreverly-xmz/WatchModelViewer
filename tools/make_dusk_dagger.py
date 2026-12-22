#!/usr/bin/env python3
"""Dusk Dagger, a slim, double-edged knife for Orbit."""
from pathlib import Path
from make_sample import write_png

ROOT = Path(__file__).resolve().parent.parent
NAME = "dusk_dagger"
OUT = ROOT / "samples" / NAME
ATLAS = 48

# Cool steel over a charcoal hilt. Keep the light seams visible on black.
PALETTES = {
    "blade": "363441 524e61 716e81 9897a7 bfc5d0 e3eaef",
    "edge": "8b8b9b bcc3cb d4dce1 f1f3f4",
    "iron": "27232c 403944 5f5561 897b82",
    "grip": "201e24 362f37 51474c 706369",
    "rim": "36313a 544955 827380 b5a6a8",
    "stamp": "211f29 4a414e 786673 d0b0a0",
}
TILES = {name: (i % 3 * 16, i // 3 * 16) for i, name in enumerate(PALETTES)}
COLOURS = {k: [tuple(bytes.fromhex(c)) + (255,) for c in v.split()]
           for k, v in PALETTES.items()}

# Each row of the blade knows where its cutting edges are.
STEPS = [(1, 2), (2, 2), (3, 2), (4, 3), (5, 5), (4, 2)]
WIDTHS = [width for width, height in STEPS for _ in range(height)]


def tile_pixel(key, x, y):
    colours = COLOURS[key]
    if key == "blade":
        width = WIDTHS[y]
        step = min(x, 15-x) - (16-width)//2
        # An asymmetric highlight makes the central ridge catch light.
        shade = 3 if x < 8 else 1
        if (y+x) % 8 in (0, 1):
            shade += 1
        if step <= 0:
            shade = 5 if x < 8 or y in (2, 6, 9, 10) else 4
        if y >= 12 and x in (7, 8):
            shade = 0 if x == 8 else 2
        return colours[shade]
    if key == "grip":
        # The wrap is drawn directly on a single thin slab.
        fold = (y + x//6) % 4
        shade = [0, 2, 2, 1][fold]
        if x < 3:
            shade += 1
        if x >= 13:
            shade = max(0, shade-1)
        return colours[shade]
    if key == "stamp":
        # A small angular metal inlay on each face of the guard.
        r = abs(x-7.5) + abs(y-7.5)
        return colours[3 if r < 3 else 0 if r < 6 else 2 if r < 8 else 1]
    shade = 2 if (x//4 + y//5) % 3 else 1
    if x < 2 or y < 3:
        shade = 3
    if x > 13 or y > 12:
        shade = 0
    return colours[shade]


def make_texture():
    pixels = [[(39, 35, 44, 255)] * ATLAS for _ in range(ATLAS)]
    for key, (ox, oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy+y][ox+x] = tile_pixel(key, x, y)
    return pixels


CUBES = []


def box(x, y, width, height, depth, tile, top=None, z=0):
    CUBES.append(((x-width/2, y, z-depth/2),
                  (x+width/2, y+height, z+depth/2), tile, top or tile))


# Keep the whole hilt close to one pixel thick.
box(0, 0, 2, .55, .95, "rim")
box(0, .55, 3, 1.2, 1.1, "iron", "rim")
box(0, 1.75, 2.2, .55, 1, "rim")
box(0, 2.3, 1.9, 5.9, .84, "grip")
box(0, 8.2, 2.25, .55, 1, "rim")
box(0, 8.75, 7, 1.25, 1, "iron", "rim")
box(0, 10, 4, 1, .9, "iron", "rim")
for sign in (-1, 1):
    box(sign*4, 9.35, 1, 1.4, .86, "iron", "rim")
    box(sign*5, 10.15, 1, 1.25, .7, "rim")
    box(0, 8.9, 2, 2, .18, "stamp", "rim", sign*.59)

# The blade is thinner than the grip and narrows to a one-pixel tip.
y = 27
for width, height in STEPS:
    y -= height
    box(0, y, width, height, .24 + width*.09, "blade", "edge")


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
            if sides == "stamp" and side not in ("+z", "-z"):
                tile = "iron"
            ox, oy = TILES[tile]
            if tile == "blade":
                ox += (16 - wide) // 2
                oy += 27 - y1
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
    lines = ["# Made by tools/make_dusk_dagger.py", f"mtllib {NAME}.mtl", f"o {NAME}", *v, *vt,
             *(f"vn {a} {b} {c}" for a, b, c in normals.values()), f"usemtl {NAME}_texture", *f]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines) + "\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png", ATLAS, ATLAS, make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")

