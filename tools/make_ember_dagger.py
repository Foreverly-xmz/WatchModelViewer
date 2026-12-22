#!/usr/bin/env python3
"""Ember Dagger. A thin blade with a rose-copper binding and oxblood grip."""
from pathlib import Path
from math import cos, sin, radians, sqrt
from make_sample import write_png

ROOT = Path(__file__).resolve().parent.parent
NAME = "ember_dagger"
OUT = ROOT / "samples" / NAME
ATLAS = 64

# Keep the broad faces quiet so the few bright pixels show on a watch.
PALETTE = {
    "left": "34313f 484553 615d70 9892a5 c2bccd",
    "right": "302d39 403d4c 535064 777389 a59eb1",
    "point": "373441 514d60 686477 9a94a7 ccc7d7",
    "rim": "423f4f 655f74 878195 a69fb5 cac2d2",
    "channel": "161620 21212e 2b2a38 343342 434051",
    "guard": "23212d 35323f 494554 625e70 898297",
    "grip": "311a23 50202c 742b39 923d47 b3565c",
    "cap": "3e1723 682032 862f40 b94350 e4777a",
    "copper": "804335 b56b4e dc9271 f3b38c ffdbad",
    "under": "73392e 9e5845 c98162 eaa27c fbc69f",
    "end": "311a24 55202c 7c2b38 a93946 ce555b",
}
TILES = {name: (i%4*16, i//4*16) for i,name in enumerate(PALETTE)}
RGB = {k: [tuple(bytes.fromhex(c)) + (255,) for c in row.split()]
       for k,row in PALETTE.items()}


def tile_pixel(key, x, y):
    # In the steel, a few square changes in shade suggest hammered metal.
    shade = 2
    if key in ("left", "right"):
        if key == "right":
            x = 15-x
        shade = 4 if x < 4 else 0 if x >= 13 else 2
        if y in (2, 9, 10) and 4 <= x < 10:
            shade = 3
        if y in (5, 13) and x >= 4:
            shade = max(0, shade-1)
    elif key == "point":
        # The top and right sides become the cutting edges after rotation.
        shade = 2 if x+y < 16 else 1
        if x >= 14 or y < 2:
            shade = 4 if y < 2 else 3
        elif x < 3 or y >= 13:
            shade = 1
    elif key == "channel":
        shade = 1 if x < 8 else 2
        if x < 2 or x >= 14:
            shade = 0
    elif key in ("end", "cap"):
        shade = 2 if x < 8 else 1
        if min(x,y) < 2:
            shade = 4
        if max(x,y) > 13:
            shade = 0
        if key == "end" and 5 <= x <= 10 and 5 <= y <= 10:
            shade = 0 if y < 8 else 1
    elif key == "grip":
        shade = 2 if x < 7 else 1
        if x < 3:
            shade = 3
        if x > 12 or y in (4,10):
            shade = 0
    elif key in ("copper","under"):
        shade = 3 if x < 4 or 9 <= x < 12 else 2
        if y < 3:
            shade = 4
        if y >= 13:
            shade = 1
    else:
        shade = 3 if y < 3 or x < 2 else 1 if y >= 12 else 2
        if x > 12:
            shade = 0
    return RGB[key][shade]


def make_texture():
    pixels = [[(40,35,46,255)]*ATLAS for _ in range(ATLAS)]
    for key, (ox,oy) in TILES.items():
        for y in range(16):
            for x in range(16):
                pixels[oy+y][ox+x] = tile_pixel(key,x,y)
    return pixels


# Every piece is a box. Rotate some boxes in the picture plane to make clean
# diagonals without adding extra layers of blocks around the tip.
CUBES = []


def box(x,y,w,h,depth,tile,angle=0,z=0):
    CUBES.append(((x-w/2,y-h/2,z-depth/2), (x+w/2,y+h/2,z+depth/2),tile,angle))


# A diamond pommel sitting on y=0, two slim metal collars and a short grip.
box(0,2.25,4.5/sqrt(2),4.5/sqrt(2),.98,"end",45)
box(0,7,2.24,7.5,.82,"grip")
for height in (5.45,6.95):
    box(0,height,2.4,.87,.96,"copper")

# Dark guard with swept ends. The two straps cross in front and behind.
box(0,10.38,5.25,1.7,.86,"guard")
for sign in (-1,1):
    box(sign*2.44,10.63,2.34,1.62,.84,"guard",sign*45)
    box(0,10.38,5.32,.86,.105,"under",41,sign*.495)
    box(0,10.38,5.32,.86,.11,"copper",-41,sign*.605)

# A narrow recessed channel separates the two long steel rails.
box(0,19.5,2.4,17,.44,"channel")
box(-1.85,19.5,1.3,17,.72,"left")
box(1.85,19.5,1.3,17,.72,"right")
box(0,28,5/sqrt(2),5/sqrt(2),.68,"point",45)
box(0,27,2.39/sqrt(2),2.39/sqrt(2),.70,"channel",45)
box(0,26.24,2.39,1.53,.69,"channel")

# The grip continues a little way into the blade on both sides.
box(0,12.36,2.2,5.02,.88,"grip")
box(0,14.87,2.2/sqrt(2),2.2/sqrt(2),.86,"cap",45)


def turn(point,angle):
    x,y,z = point
    a = radians(angle)
    return (x*cos(a)-y*sin(a), x*sin(a)+y*cos(a), z)


def write_obj():
    normals = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0),
               "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
    directions = list(normals.values())
    v, vt, f = [], [], []
    for (x0, y0, z0), (x1, y1, z1), sides, angle in CUBES:
        cx, cy = (x0+x1)/2, (y0+y1)/2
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
            tile = sides
            if side not in ("+z","-z") and sides in ("left","right","point"):
                tile = "rim"
            ox, oy = TILES[tile]
            w = h = 16
            # A rotated side needs a matching lighting direction.
            normal = tuple(round(a,7) for a in turn(normals[side],angle))
            if normal not in directions:
                directions.append(normal)
            normal_id = directions.index(normal)+1
            # Keep the texture sampler just inside each tile.
            u0, u1 = (ox+.04)/ATLAS, (ox+w-.04)/ATLAS
            v1, v0 = 1-(oy+.04)/ATLAS, 1-(oy+h-.04)/ATLAS
            if side == "-z":
                u0,u1 = u1,u0
            face = []
            for (tu, tv), c in zip(((u0, v0), (u1, v0), (u1, v1), (u0, v1)), corners):
                dx,dy,z = turn((c[0]-cx,c[1]-cy,c[2]),angle)
                c = (dx+cx,dy+cy,z)
                v.append("v " + " ".join(f"{a / 16:.6f}" for a in c))  # 16 units = 1 block
                vt.append(f"vt {tu:.6f} {tv:.6f}")
                face.append(f"{len(v)}/{len(v)}/{normal_id}")
            f.append("f " + " ".join(face))
    lines = ["# Made by tools/make_ember_dagger.py", f"mtllib {NAME}.mtl", f"o {NAME}", *v, *vt,
             *(f"vn {a} {b} {c}" for a, b, c in directions), f"usemtl {NAME}_texture", *f]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines) + "\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png", ATLAS, ATLAS, make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")


