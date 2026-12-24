#!/usr/bin/env python3
"""
make_teddy_bear.py: builds a blocky teddy bear sitting down, with a cream tummy,
paw pads, stitched seams and a red bow tie. The bear faces +z.

It writes the same three files Blockbench's "Export OBJ Model" writes
(teddy_bear.obj, .mtl, .png) into samples/teddy_bear/, so it can be
published with:   ./publish-model samples/teddy_bear --name "Teddy Bear"
Standard library only.
"""

from pathlib import Path

from make_sample import write_png  # reuse the tiny PNG writer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples" / "teddy_bear"
NAME = "teddy_bear"

# ---- 64x64 texture atlas: a 4x4 grid of 16x16 tiles ---------------------------------
TILES = {"fur": (0, 0), "seam": (16, 0), "cream": (32, 0), "muzzle": (48, 0),
         "eye": (0, 16), "nose": (16, 16), "bow": (32, 16), "knot": (48, 16),
         "pad": (0, 32), "dark_fur": (16, 32)}
ATLAS = 64


def tile_pixel(tile: str, x: int, y: int):
    noise = (x * 7 + y * 13 + x * y) % 5
    if tile == "fur":  # warm brown with light and dark tufts
        return [(196, 134, 76, 255), (160, 102, 54, 255), (176, 116, 62, 255),
                (176, 116, 62, 255), (168, 109, 58, 255)][noise]
    if tile == "dark_fur":
        return (128, 80, 42, 255) if noise else (112, 68, 36, 255)
    if tile == "seam":  # fur with a stitched line down the middle
        if x in (7, 8) and y % 4 < 2:
            return (104, 62, 34, 255)
        return tile_pixel("fur", x, y)
    if tile == "cream":
        return (238, 212, 168, 255) if noise else (224, 194, 148, 255)
    if tile == "muzzle":  # cream with a stitched smile under the nose
        smile = {(7, 6), (8, 6), (7, 7), (8, 7), (7, 8), (8, 8), (7, 9), (8, 9),
                 (5, 10), (6, 10), (9, 10), (10, 10), (3, 9), (4, 9), (11, 9), (12, 9),
                 (4, 10), (11, 10)}
        return (84, 48, 32, 255) if (x, y) in smile else tile_pixel("cream", x, y)
    if tile == "eye":  # shiny black button
        return (255, 255, 255, 255) if 3 <= x <= 7 and 3 <= y <= 7 else (28, 22, 24, 255)
    if tile == "nose":
        return (112, 78, 72, 255) if 3 <= x <= 8 and 2 <= y <= 5 else (52, 32, 32, 255)
    if tile == "bow":  # red with small white dots
        if (x % 8, y % 8) in ((2, 2), (3, 2), (2, 3), (3, 3), (6, 6), (7, 6), (6, 7), (7, 7)):
            return (250, 232, 226, 255)
        return (210, 40, 52, 255)
    if tile == "knot":
        return (150, 22, 38, 255) if x in (0, 15) or y in (0, 15) else (184, 30, 44, 255)
    if tile == "pad":  # one big pad and three toes
        if (x - 7.5) ** 2 + (y - 10) ** 2 < 14:
            return (226, 150, 136, 255)
        if any((x - cx) ** 2 + (y - cy) ** 2 < 3 for cx, cy in ((3, 4.5), (7.5, 3), (12, 4.5))):
            return (226, 150, 136, 255)
        return tile_pixel("cream", x, y)
    raise ValueError(tile)


def make_texture():
    pixels = [[(0, 0, 0, 0)] * ATLAS for _ in range(ATLAS)]
    for name, (ox, oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy + y][ox + x] = tile_pixel(name, x, y)
    return pixels


# ---- Cubes, in Blockbench units (16 units = one block) ------------------------------
# (from xyz, to xyz, {side: tile}); missing sides use "all".
FUR = {"all": "fur"}
CUBES = [
    # body with a cream tummy and a seam down the back
    ((-5, 0.3, -7), (5, 10, 1), {"all": "fur", "-z": "seam"}),
    ((-3.2, 1.8, 1), (3.2, 8.3, 1.5), {"all": "cream"}),
    # round tail
    ((-1.4, 1.2, -8.6), (1.4, 4, -7), FUR),
    # head: a big box with slimmer boxes around it, so the corners look rounded
    ((-5.5, 10, -7), (5.5, 19, 1.5), {"all": "fur", "+y": "seam", "-z": "seam"}),
    ((-6.2, 11, -6), (6.2, 17.6, 0.6), FUR),
    # muzzle with a smile, and the nose
    ((-2.6, 11.1, 1.5), (2.6, 14.7, 3.5), {"all": "cream", "+z": "muzzle"}),
    ((-1.2, 13.5, 3.5), (1.2, 14.9, 4.1), {"all": "nose"}),
    # bow tie knot
    ((-1, 8.7, 1.5), (1, 10.8, 3), {"all": "knot"}),
]


def add_mirrored(a, b, tiles):
    """Add a box on the +x side and its mirror image on the -x side."""
    flip = {"+x": "-x", "-x": "+x"}
    CUBES.append((a, b, tiles))
    CUBES.append(((-b[0], a[1], a[2]), (-a[0], b[1], b[2]),
                  {flip.get(side, side): tile for side, tile in tiles.items()}))


# ears with a cream inside
add_mirrored((3, 17.8, -3.8), (7, 21.8, -1.6), FUR)
add_mirrored((3.9, 19.1, -1.6), (6.1, 21, -1.3), {"all": "cream"})
# button eyes
add_mirrored((2.5, 14.5, 1.5), (4.1, 16.1, 1.9), {"all": "nose", "+z": "eye"})
# bow tie loops
add_mirrored((1, 8.3, 1.5), (4, 10.9, 2.5), {"all": "bow"})
# arms reaching forward for a hug, with paw pads
add_mirrored((5, 4.6, -4.5), (8, 9.4, -0.5), FUR)
add_mirrored((4.8, 4.4, -0.5), (7.8, 7.8, 4), FUR)
add_mirrored((5.1, 4.7, 4), (7.5, 7.5, 4.3), {"all": "cream"})
# legs stretched out in front, with big feet
add_mirrored((1.3, 0, -1), (5.7, 4.2, 6.5), FUR)
add_mirrored((1, 0, 6.5), (6, 5.6, 8.8), FUR)
add_mirrored((1.5, 0.5, 8.8), (5.5, 5.1, 9.1), {"all": "cream", "+z": "pad"})


def write_obj():
    lines = ["# Made by tools/make_teddy_bear.py (same layout as a Blockbench OBJ export)",
             f"mtllib {NAME}.mtl", f"o {NAME}"]
    normals = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0),
               "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
    vn_lines = [f"vn {n[0]} {n[1]} {n[2]}" for n in normals.values()]
    vn_index = {k: i + 1 for i, k in enumerate(normals)}
    v_lines, vt_lines, f_lines = [], [], []
    s = 1 / 16  # Blockbench exports in blocks (1 block = 16 pixels)
    for (x0, y0, z0), (x1, y1, z1), tiles in CUBES:
        x0, y0, z0, x1, y1, z1 = (c * s for c in (x0, y0, z0, x1, y1, z1))
        faces = {  # counter-clockwise corners seen from outside
            "+z": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "-z": [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
            "+x": [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
            "-x": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
            "+y": [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
            "-y": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        }
        for side, corners in faces.items():
            ox, oy = TILES[tiles.get(side, tiles.get("all"))]
            u0, u1 = ox / ATLAS, (ox + 16) / ATLAS
            v1, v0 = 1 - oy / ATLAS, 1 - (oy + 16) / ATLAS  # OBJ v counts up from the bottom
            face = []
            for (u, v), c in zip(((u0, v0), (u1, v0), (u1, v1), (u0, v1)), corners):
                v_lines.append(f"v {c[0]:.6f} {c[1]:.6f} {c[2]:.6f}")
                vt_lines.append(f"vt {u:.6f} {v:.6f}")
                n = len(v_lines)
                face.append(f"{n}/{n}/{vn_index[side]}")
            f_lines.append("f " + " ".join(face))
    lines += v_lines + vt_lines + vn_lines + [f"usemtl {NAME}_texture"] + f_lines
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines) + "\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png", ATLAS, ATLAS, make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")
