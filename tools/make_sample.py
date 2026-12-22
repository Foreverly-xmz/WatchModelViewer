#!/usr/bin/env python3
"""
make_sample.py: builds the small "Bolt the robot" sample model used in Phase 1.

It writes the same three files Blockbench's "Export OBJ Model" writes
(robot.obj, robot.mtl, robot.png) into samples/robot/, so the publish script can
be tested without Blockbench. It also draws the app icon. Standard library only.

    python3 tools/make_sample.py
"""

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples" / "robot"


def write_png(path: Path, width: int, height: int, pixels) -> None:
    """pixels: list of rows, each a list of (r, g, b, a) tuples."""
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


# ---- 32x32 texture atlas made of four 16x16 tiles ---------------------------------
#   (0,0) metal   (16,0) face   (0,16) dark joint   (16,16) red light
METAL = [(150, 160, 175, 255), (130, 140, 155, 255), (170, 180, 195, 255)]
DARK = [(60, 64, 74, 255), (50, 54, 62, 255)]
RED = [(220, 60, 50, 255), (250, 110, 90, 255)]


def tile_pixel(tile: str, x: int, y: int):
    noise = (x * 7 + y * 13 + x * y) % 5
    if tile == "metal":
        if x in (0, 15) or y in (0, 15):
            return METAL[1]
        if (x, y) in ((2, 2), (13, 2), (2, 13), (13, 13)):  # rivets
            return DARK[0]
        return METAL[2] if noise == 0 else METAL[0]
    if tile == "face":
        if 3 <= x <= 5 and 4 <= y <= 6 or 10 <= x <= 12 and 4 <= y <= 6:
            return (90, 220, 255, 255)  # eyes
        if 4 <= x <= 11 and y == 11 and x % 2 == 0:
            return DARK[0]  # mouth grille
        return tile_pixel("metal", x, y)
    if tile == "dark":
        return DARK[noise % 2]
    if tile == "red":
        return RED[1] if 5 <= x <= 10 and 5 <= y <= 10 else RED[0]
    raise ValueError(tile)


TILES = {"metal": (0, 0), "face": (16, 0), "dark": (0, 16), "red": (16, 16)}


def make_texture():
    pixels = [[(0, 0, 0, 0)] * 32 for _ in range(32)]
    for name, (ox, oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy + y][ox + x] = tile_pixel(name, x, y)
    return pixels


# ---- Cubes, in Blockbench units (16 units = one block) ------------------------------
# (from xyz, to xyz, tile for all faces, tile for the front face)
CUBES = [
    ((-4, 4, -3), (4, 13, 3), "metal", "metal"),   # body
    ((-3, 13, -3), (3, 19, 3), "metal", "face"),    # head
    ((-0.5, 19, -0.5), (0.5, 22, 0.5), "dark", "dark"),  # antenna stick
    ((-1, 22, -1), (1, 24, 1), "red", "red"),       # antenna light
    ((-3.5, 0, -1.5), (-0.5, 4, 1.5), "dark", "dark"),  # left leg
    ((0.5, 0, -1.5), (3.5, 4, 1.5), "dark", "dark"),    # right leg
    ((-6.5, 6, -1.5), (-4, 12, 1.5), "metal", "metal"),  # left arm
    ((4, 6, -1.5), (6.5, 12, 1.5), "metal", "metal"),    # right arm
]


def write_obj():
    lines = ["# Sample made by tools/make_sample.py (same layout as a Blockbench OBJ export)",
             "mtllib robot.mtl", "o robot"]
    mtl_lines = ["newmtl robot_texture", "Kd 1 1 1", "map_Kd robot.png"]
    v_count = 0
    vt_lines, f_lines, vn_lines = [], [], []
    normals = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
    vn_index = {}
    for key, n in normals.items():
        vn_lines.append(f"vn {n[0]} {n[1]} {n[2]}")
        vn_index[key] = len(vn_lines)
    vt_count = 0
    for (x0, y0, z0), (x1, y1, z1), tile, front in CUBES:
        s = 1 / 16  # Blockbench exports in blocks (1 block = 16 pixels)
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
            ox, oy = TILES[front if side == "+z" else tile]
            # OBJ texture coords: u right, v UP from the bottom of the 32x32 image.
            u0, u1 = ox / 32, (ox + 16) / 32
            v1, v0 = 1 - oy / 32, 1 - (oy + 16) / 32
            for (u, v) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                vt_lines.append(f"vt {u:.6f} {v:.6f}")
            face = []
            for i, c in enumerate(corners):
                lines.append(f"v {c[0]:.6f} {c[1]:.6f} {c[2]:.6f}")
                face.append(f"{v_count + i + 1}/{vt_count + i + 1}/{vn_index[side]}")
            v_count += 4
            vt_count += 4
            f_lines.append("f " + " ".join(face))
    lines += vt_lines + vn_lines + ["usemtl robot_texture"] + f_lines
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "robot.obj").write_text("\n".join(lines) + "\n")
    (OUT / "robot.mtl").write_text("\n".join(mtl_lines) + "\n")
    write_png(OUT / "robot.png", 32, 32, make_texture())


def make_icon():
    """1024x1024 icon: the robot's face tile, scaled up with hard pixel edges."""
    size, cells = 1024, 16
    scale = size // cells
    rows = []
    for y in range(size):
        rows.append([tile_pixel("face", x // scale, y // scale)[:3] + (255,) for x in range(size)])
    icon_dir = ROOT / "WatchModelViewer" / "Assets.xcassets" / "AppIcon.appiconset"
    icon_dir.mkdir(parents=True, exist_ok=True)
    write_png(icon_dir / "AppIcon.png", size, size, rows)


if __name__ == "__main__":
    write_obj()
    # The app icon now comes from tools/make_icon.py (gold HUD design), so the old
    # robot icon is no longer written here. make_icon() is kept only for reference.
    print(f"Wrote sample to {OUT}.")
