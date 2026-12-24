#!/usr/bin/env python3
"""
make_car.py: builds a blocky red sports car with white racing stripes, chunky
wheels, glowing headlights and a little spoiler. The front of the car faces +z.

It writes the same three files Blockbench's "Export OBJ Model" writes
(car.obj, .mtl, .png) into samples/car/, so it can be
published with:   ./publish-model samples/car --name "Car"
Standard library only.
"""

from pathlib import Path

from make_sample import write_png  # reuse the tiny PNG writer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples" / "car"
NAME = "car"

# ---- 64x64 texture atlas: a 4x4 grid of 16x16 tiles ---------------------------------
TILES = {"red": (0, 0), "red_top": (16, 0), "white": (32, 0), "glass": (48, 0),
         "tire": (0, 16), "hub": (16, 16), "dark": (32, 16), "chrome": (48, 16),
         "headlight": (0, 32), "taillight": (16, 32), "grille": (32, 32), "plate": (48, 32),
         "door": (0, 48)}
ATLAS = 64

# Tiny 3x5 pixel letters for the number plate
PLATE_LETTERS = ["### ##. ##.",
                 "#.# #.# #.#",
                 "#.# ##. ##.",
                 "#.# #.# #.#",
                 "### #.# ##."]


def tile_pixel(tile: str, x: int, y: int):
    noise = (x * 7 + y * 13 + x * y) % 5
    if tile == "red":  # side paint: bright line at the top, shadow at the bottom
        if y <= 1:
            return (242, 92, 76, 255)
        if y >= 13:
            return (150, 24, 30, 255)
        return (208, 40, 40, 255) if noise else (196, 34, 36, 255)
    if tile == "red_top":  # paint seen from above
        return (222, 52, 48, 255) if noise else (210, 44, 42, 255)
    if tile == "white":
        return (244, 244, 238, 255) if noise else (226, 228, 226, 255)
    if tile == "glass":  # blue glass with diagonal shine
        if (x + y) in (10, 11, 12, 15):
            return (176, 226, 244, 255)
        return (78, 140, 178, 255) if y < 8 else (58, 112, 150, 255)
    if tile == "tire":
        return (38, 38, 44, 255) if noise else (54, 54, 62, 255)
    if tile == "hub":  # silver wheel with a dark cross of gaps
        r = max(abs(x - 7.5), abs(y - 7.5))
        if r < 2:
            return (240, 244, 248, 255)
        if r < 6 and (abs(x - 7.5) < 1 or abs(y - 7.5) < 1):
            return (70, 74, 84, 255)
        return (196, 202, 212, 255) if r < 7 else (140, 146, 158, 255)
    if tile == "dark":
        return (44, 46, 54, 255) if noise else (36, 38, 45, 255)
    if tile == "chrome":
        if y <= 3:
            return (228, 234, 240, 255)
        return (172, 180, 192, 255) if y < 11 else (120, 128, 142, 255)
    if tile == "headlight":
        if x in (0, 15) or y in (0, 15):
            return (150, 156, 168, 255)
        return (255, 255, 236, 255) if 4 <= x <= 11 and 4 <= y <= 11 else (255, 236, 150, 255)
    if tile == "taillight":
        if x in (0, 15) or y in (0, 15):
            return (92, 10, 18, 255)
        return (255, 120, 90, 255) if 5 <= x <= 10 and 5 <= y <= 10 else (232, 26, 36, 255)
    if tile == "grille":
        return (92, 98, 110, 255) if y % 4 == 0 else (24, 25, 30, 255)
    if tile == "plate":
        row, col = (y - 3) // 2, x - 2  # letters are 1 pixel wide, 2 pixels tall
        if 0 <= row < 5 and 0 <= col < 11 and PLATE_LETTERS[row][col] == "#":
            return (30, 40, 90, 255)
        return (250, 214, 84, 255)
    if tile == "door":  # side paint plus the door gap
        if x in (0, 15):
            return (120, 18, 26, 255)
        return tile_pixel("red", x, y)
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
PAINT = {"all": "red", "+y": "red_top", "-y": "dark"}
CUBES = [
    # dark underside; it also fills the inside of the wheel arches
    ((-4.4, 1.8, -14.5), (4.4, 6.6, 14.5), {"all": "dark"}),
    # main body slab above the wheels, then a slightly raised hood and boot
    ((-7, 6.6, -15), (7, 9, 15), PAINT),
    ((-6, 9, 5), (6, 9.6, 14), PAINT),
    ((-6, 9, -14), (6, 9.6, -9), PAINT),
    # cabin: glass box with a red roof on top
    ((-5.6, 9, -8.5), (5.6, 13, 4), {"all": "glass"}),
    ((-6, 13, -8), (6, 14.2, 2.5), PAINT),
    # white racing stripes: hood, roof, boot
    ((-2.6, 9.6, 5), (-0.8, 9.85, 14), {"all": "white"}),
    ((0.8, 9.6, 5), (2.6, 9.85, 14), {"all": "white"}),
    ((-2.6, 14.2, -8), (-0.8, 14.45, 2.5), {"all": "white"}),
    ((0.8, 14.2, -8), (2.6, 14.45, 2.5), {"all": "white"}),
    ((-2.6, 9.6, -14), (-0.8, 9.85, -9), {"all": "white"}),
    ((0.8, 9.6, -14), (2.6, 9.85, -9), {"all": "white"}),
    # front: grille, bumper, number plate
    ((-3.2, 6.9, 15), (3.2, 8.6, 15.3), {"all": "grille"}),
    ((-7.2, 2.6, 14.8), (7.2, 5, 16), {"all": "chrome"}),
    ((-2, 2.9, 16), (2, 4.7, 16.25), {"all": "chrome", "+z": "plate"}),
    # back: bumper, number plate, exhaust pipes
    ((-7.2, 2.6, -16), (7.2, 5, -14.8), {"all": "chrome"}),
    ((-2, 6.8, -15.25), (2, 8.6, -15), {"all": "chrome", "-z": "plate"}),
    ((-5, 1.4, -16.4), (-3.6, 2.6, -13), {"all": "chrome", "-z": "dark"}),
    ((3.6, 1.4, -16.4), (5, 2.6, -13), {"all": "chrome", "-z": "dark"}),
    # spoiler: a wing on two posts
    ((-6.6, 11.6, -15.6), (6.6, 12.3, -12.6), PAINT),
    ((-5, 9.6, -14), (-4.2, 11.6, -13), {"all": "dark"}),
    ((4.2, 9.6, -14), (5, 11.6, -13), {"all": "dark"}),
]


def add_mirrored(a, b, tiles):
    """Add a box on the car's right side (+x) and its mirror image on the left."""
    flip = {"+x": "-x", "-x": "+x"}
    CUBES.append((a, b, tiles))
    CUBES.append(((-b[0], a[1], a[2]), (-a[0], b[1], b[2]),
                  {flip.get(side, side): tile for side, tile in tiles.items()}))


# side panels between the wheels; the gaps they leave are the wheel arches
add_mirrored((4.4, 2, 12.8), (7, 6.6, 15), {"all": "red"})
add_mirrored((4.4, 2, -5.2), (7, 6.6, 5.2), {"all": "red", "+x": "door", "-y": "dark"})
add_mirrored((4.4, 2, -15), (7, 6.6, -12.8), {"all": "red"})
# window pillars
for z0, z1 in ((2.6, 4.1), (-2.8, -1.8), (-8.6, -7)):
    add_mirrored((5.2, 9, z0), (5.9, 13, z1), {"all": "red_top"})
# door handles, side mirrors, headlights and tail lights
add_mirrored((7, 7.5, -4.2), (7.25, 8.1, -2.2), {"all": "chrome"})
add_mirrored((5.9, 9.4, 2.4), (7.8, 10.8, 3.4), {"all": "red", "-z": "glass"})
add_mirrored((3.8, 6.9, 15), (6.6, 8.7, 15.4), {"all": "headlight"})
add_mirrored((3.4, 6.9, -15.4), (6.6, 8.6, -15), {"all": "taillight"})
# wheels: five upright slices side by side make a rounded, blocky tyre
for zc in (-9, 9):
    for z0, z1, half in ((-3.2, -2.3, 1.4), (-2.3, -1.4, 2.3), (-1.4, 1.4, 3.2),
                         (1.4, 2.3, 2.3), (2.3, 3.2, 1.4)):
        add_mirrored((4.6, 3.2 - half, zc + z0), (7.4, 3.2 + half, zc + z1), {"all": "tire"})
    add_mirrored((7.4, 1.6, zc - 1.6), (7.7, 4.8, zc + 1.6), {"all": "hub"})


def write_obj():
    lines = ["# Made by tools/make_car.py (same layout as a Blockbench OBJ export)",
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
