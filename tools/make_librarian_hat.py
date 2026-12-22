#!/usr/bin/env python3
"""
make_librarian_hat.py: builds a blocky "librarian hat" model (fantasy wizard-style
librarian hat with a gold band, a stack of books, a feather quill and a glowing gem).

It writes the same three files Blockbench's "Export OBJ Model" writes
(librarian_hat.obj, .mtl, .png) into samples/librarian_hat/, so it can be
published with:   ./publish-model samples/librarian_hat
Standard library only.
"""

from pathlib import Path

from make_sample import write_png  # reuse the tiny PNG writer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples" / "librarian_hat"
NAME = "librarian_hat"

# ---- 64x64 texture atlas: a 4x4 grid of 16x16 tiles ---------------------------------
TILES = {"cloth": (0, 0), "cloth_dark": (16, 0), "gold": (32, 0), "buckle": (48, 0),
         "red": (0, 16), "pages": (16, 16), "spine": (32, 16), "blue": (48, 16),
         "feather": (0, 32), "quill": (16, 32), "gem": (32, 32), "green": (48, 32)}
ATLAS = 64


def tile_pixel(tile: str, x: int, y: int):
    noise = (x * 7 + y * 13 + x * y) % 5
    if tile in ("cloth", "cloth_dark"):
        # deep purple fabric with little gold stars
        d = 0.75 if tile == "cloth_dark" else 1.0
        if (x, y) in ((3, 4), (11, 10), (7, 13)):
            return (240, 205, 90, 255)
        if (x, y) in ((2, 4), (4, 4), (3, 3), (3, 5), (10, 10), (12, 10), (11, 9), (11, 11)):
            return (170, 130, 70, 255)
        base = (88, 52, 140) if noise else (72, 40, 118)
        return tuple(int(c * d) for c in base) + (255,)
    if tile == "gold":
        if y in (0, 15):
            return (150, 110, 40, 255)
        return (236, 196, 80, 255) if noise else (210, 168, 60, 255)
    if tile == "buckle":
        if 3 <= x <= 12 and 3 <= y <= 12 and not (6 <= x <= 9 and 6 <= y <= 9):
            return (250, 225, 120, 255)
        return tile_pixel("gold", x, y) if not (6 <= x <= 9 and 6 <= y <= 9) else (60, 40, 90, 255)
    if tile in ("red", "blue", "green"):
        base = {"red": (176, 42, 38), "blue": (44, 78, 160), "green": (40, 120, 70)}[tile]
        if x in (0, 15) or y in (0, 15):
            return tuple(int(c * 0.6) for c in base) + (255,)
        if 6 <= x <= 9 and 6 <= y <= 9:
            return (226, 186, 70, 255)  # gold emblem on the cover
        return (tuple(int(c * 0.85) for c in base) if noise == 0 else base) + (255,)
    if tile == "pages":
        if x in (0, 15) or y in (0, 15):
            return (120, 30, 28, 255)
        return (200, 190, 165, 255) if y % 2 == 0 else (240, 232, 210, 255)
    if tile == "spine":
        if y in (3, 12):
            return (226, 186, 70, 255)
        return (130, 30, 28, 255) if noise else (110, 22, 22, 255)
    if tile == "feather":
        if x in (7, 8):
            return (230, 230, 220, 255)  # shaft
        return (245, 245, 240, 255) if (x + y) % 3 else (205, 215, 225, 255)
    if tile == "quill":
        return (40, 40, 48, 255)
    if tile == "gem":
        r = abs(x - 7.5) + abs(y - 7.5)
        if r < 3:
            return (200, 255, 255, 255)
        return (60, 210, 230, 255) if r < 6 else (30, 150, 190, 255)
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
BOOK = lambda cover: {"all": "pages", "+y": cover, "-y": cover, "-x": "spine"}
CUBES = [
    # wide, slightly thick brim
    ((-10, 0, -10), (10, 1.5, 10), {"all": "cloth", "-y": "cloth_dark"}),
    # tapering wizard-style crown, each tier smaller and nudged back so the tip bends
    ((-5.5, 1.5, -5.5), (5.5, 6, 5.5), {"all": "cloth"}),
    ((-4.5, 6, -4), (4.5, 10, 5), {"all": "cloth"}),
    ((-3.5, 10, -2.5), (3.5, 13.5, 4.5), {"all": "cloth"}),
    ((-2.5, 13.5, -0.5), (2.5, 16.5, 4.5), {"all": "cloth"}),
    ((-1.5, 16.5, 1.5), (1.5, 19, 4.5), {"all": "cloth"}),
    ((-1, 19, 3), (1, 21, 6), {"all": "cloth"}),
    # glowing gem on the tip
    ((-1.25, 20.5, 3.75), (1.25, 23, 6.25), {"all": "gem"}),
    # gold band with a buckle on the front
    ((-5.8, 1.5, -5.8), (5.8, 3.5, 5.8), {"all": "gold", "+y": "cloth", "-y": "cloth"}),
    ((-1.5, 1.25, 5.8), (1.5, 3.75, 6.4), {"all": "buckle"}),
    # stack of books resting on the brim (red on the bottom, like the librarian's)
    ((-9, 1.5, -8), (-3.5, 3.5, -4), BOOK("red")),
    ((-8.5, 3.5, -7.5), (-4, 5, -4.25), BOOK("blue")),
    ((-8, 5, -7), (-4.5, 6.25, -4.5), BOOK("green")),
    # feather quill tucked in the band on the right side
    ((5.6, 2.5, -1), (6.4, 12, 1.5), {"all": "feather"}),
    ((5.7, 12, -0.25), (6.3, 14.5, 0.75), {"all": "feather"}),
    ((5.75, 1, -0.2), (6.25, 2.5, 0.2), {"all": "quill"}),
]


def write_obj():
    lines = [f"# Made by tools/make_librarian_hat.py (same layout as a Blockbench OBJ export)",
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
