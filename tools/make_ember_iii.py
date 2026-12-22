#!/usr/bin/env python3
"""Ember Dagger III. Run python3 tools/make_ember_iii.py from the repo root."""
from pathlib import Path
from collections import Counter
from math import sqrt
from make_sample import write_png

ROOT = Path(__file__).resolve().parent.parent
NAME = "ember_iii"
OUT = ROOT / "samples" / NAME
ATLAS = 64

# Sixteen little material tiles. Use large areas of colour with sparse accents.
# The steel shades follow the Java netherite sword. The oak is slightly warmer.
PALETTE = {
    "lip": "4a2940 51444e",
    "steel": "706770 867b86",
    "shade": "5d565d 51444e",
    "cut": "4a2940 322727",
    "groove": "322727 231012",
    "guard": "4a2940 322727",
    "oak": "53381a 492f17",
    "grain": "3e2912 492f17",
    "sawn": "63411e 57371c",
    "strap": "deaa7a eab983",
    "fold": "bd7a50 c98b5d",
    "trim": "d9a16f e7b282",
    "dark": "322727 2f2122",
    "end": "53381a 301e0e",
    "inset": "3e2912 4f3218",
    "heel": "4f3c3e 51444e",
}
TILES = {key: (16*(i%4),16*(i//4)) for i,key in enumerate(PALETTE)}


def make_texture():
    pixels = [[None]*ATLAS for _ in range(ATLAS)]
    for name, (ox,oy) in TILES.items():
        shades = [tuple(bytes.fromhex(c)) + (255,) for c in PALETTE[name].split()]
        for y in range(16):
            for x in range(16):
                # Keep changes in tone broad enough for the small screen.
                alternate = False
                if name in ("oak","grain","sawn"):
                    alternate = (3 <= x < 6 and 3 <= y < 10) or (x >= 12 and y >= 9)
                elif name in ("lip","steel","shade","cut","groove"):
                    alternate = (y == 4 and x < 6) or (y == 7 and x > 10)
                    if name == "groove":
                        alternate = x < 7
                    if name == "lip":
                        alternate = False
                elif name in ("end","inset"):
                    alternate = abs(x-7.5)+abs(y-7.5) < 4.5
                pixels[oy+y][ox+x] = shades[int(alternate)]
    return pixels


# Join the box sections with one continuous outer skin. There are no interior
# faces at the joins. Each row is height, half width, half depth and profile.
# The blade is 1 unit deep. The 2.24-wide wooden handle is 1.86 deep.
SECTIONS = [
    (0,.04,.49,"end"), (2.25,2.25,.93,"end"), (3.38,1.12,.93,"wood"),
    (4.89,1.12,.93,"wood"), (5.00,1.20,1.01,"wood"),
    (5.80,1.20,1.01,"wood"), (5.91,1.12,.93,"wood"),
    (6.39,1.12,.93,"wood"), (6.50,1.20,1.01,"wood"),
    (7.30,1.20,1.01,"wood"), (7.41,1.12,.93,"wood"),
    (8.42,1.12,.93,"wood"), (10.63,3.84,.89,"guard"),
    (11.97,2.5,.65,"guard"), (13.2,2.5,.50,"blade"),
    (14.8,2.5,.50,"blade"), (15.95,2.5,.50,"blade"),
    (27.95,2.5,.50,"blade"), (30.45,.04,.18,"point"),
]
# The bevel just rounds off the corners of the grip. The steel has a thin
# cutting edge, a broad flat bevel and a shallow channel down the middle.
X = [-1,-.83,-.48,-.40,.40,.48,.83,1]
PROFILES = {
    "wood": [.72,1,1,1,1,1,1,.72],
    "end": [.75,1,1,1,1,1,1,.75],
    "guard": [.68,1,1,1,1,1,1,.68],
    "blade": [.25,.76,1,.73,.73,1,.76,.25],
    "point": [1,1,1,1,1,1,1,1],
}


def ring(section):
    y, width, depth, kind = section
    front = [(x*width,y,z*depth) for x,z in zip(X,PROFILES[kind])]
    # Carry a full-depth wooden spine through the thin metal guard.
    # The shoulder of the wood slopes back to the blade on either side.
    if 8.42 <= y <= 14.8:
        for sign, outside, inside in ((-1,2,3),(1,5,4)):
            front[outside] = (sign*1.10,y,front[outside][2])
            front[inside] = (sign*.92,y,.93 if y <= 11.97 else .89)
    return front + [(x,y,-z) for x,y,z in reversed(front)]


def colour(y, lane):
    if y < 3.38:
        return "end" if lane in (1,2,3,4,5) else "grain"
    if 4.89 < y < 5.91 or 6.39 < y < 7.41:
        return "trim" if 5 < y < 5.8 or 6.5 < y < 7.3 else "fold"
    if y < 8.42:
        return "grain" if lane in (0,6,7) else "oak"
    if y < 14.8 and lane in (2,4):
        return "grain"
    if y < 11.97:
        return "guard" if lane != 3 else "oak"
    if y < 14.8 and lane == 3:
        return "oak"
    return ["lip","steel","cut","groove","cut","shade","lip","dark"][lane]


# Cut the copper X into the actual front, back and side faces. The same two
# diagonal lines continue all the way around the edges, so nothing floats.
def split(poly, slope, offset):
    def distance(p):
        return p[1]-10.38-slope*p[0]-offset
    values = [distance(p) for p in poly]
    if min(values) >= -1e-8 or max(values) <= 1e-8:
        return [poly]
    low,high = [],[]
    for i,b in enumerate(poly):
        a = poly[i-1]
        da,db = values[i-1],values[i]
        if (da < -1e-8 and db > 1e-8) or (db < -1e-8 and da > 1e-8):
            p = tuple(u+(v-u)*da/(da-db) for u,v in zip(a,b))
            low.append(p)
            high.append(p)
        if db <= 1e-8:
            low.append(b)
        if db >= -1e-8:
            high.append(b)
    return [low,high]


def surface():
    rings = [ring(row) for row in SECTIONS]
    for lower,upper in zip(rings,rings[1:]):
        y0,y1 = lower[0][1],upper[0][1]
        for i in range(16):
            j = (i+1)%16
            lane = i if i < 8 else (14-i)%8
            tile = colour((y0+y1)/2,lane)
            # Always use the same diagonal for the connecting faces.
            a,b,c,d = lower[i],lower[j],upper[j],upper[i]
            # Inlays share edges with the surrounding surface. The two
            # little triangular ends keep the wood and groove pointed.
            if lane == 3 and y0 == 14.8:
                # The peaked end has a raised face, two dark cheeks and a
                # short sloped end where the wood meets the recessed steel.
                sign = 1 if a[2] > 0 else -1
                peak = (0,15.74,sign*.81)
                foot = (0,15.86,sign*.365)
                yield [a,b,peak],"oak",i
                yield [b,c,peak],"grain",i
                yield [c,foot,peak],"grain",i
                yield [c,d,foot],"groove",i
                yield [d,peak,foot],"grain",i
                yield [d,a,peak],"grain",i
                continue
            if lane == 3 and y0 == 27.95:
                point = tuple(.1*(a[k]+b[k])+.4*(c[k]+d[k]) for k in range(3))
                base = "groove"
                outer = "shade"
                yield [a,b,point],base,i
                yield [b,c,point],outer,i
                yield [c,d,point],outer,i
                yield [d,a,point],outer,i
                continue
            parts = [[a,b,c,d]]
            if y0 >= 7.41 and y1 <= 15.95 or y0 >= 27.95 or y1 <= 3.38:
                parts = [[a,b,c],[a,c,d]]
            if y0 >= 7.41 and y1 <= 13.2:
                for slope in (-.84,.84):
                    for offset in (-.58,.58):
                        parts = [piece for p in parts for piece in split(p,slope,offset)]
            for p in parts:
                x,y,z = (sum(q[k] for q in p)/len(p) for k in range(3))
                material = tile
                if abs(y-10.38+.84*x) < .58:
                    material = "strap"
                elif abs(y-10.38-.84*x) < .58:
                    material = "fold"
                yield p, material, i
    for i in range(7):
        for row,up in ((rings[0],False),(rings[-1],True)):
            cap = [row[i],row[i+1],row[14-i],row[15-i]]
            yield cap if up else cap[::-1], "lip" if up else "grain", 16


def normal(a,b,c):
    u = [v-w for v,w in zip(b,a)]
    v = [v-w for v,w in zip(c,a)]
    n = [u[i-2]*v[i-1]-u[i-1]*v[i-2] for i in range(3)]
    size = sqrt(sum(x*x for x in n))
    assert size > 1e-10
    return tuple(round(x/size,7) for x in n)


def uv(p,key,side):
    # Register colour changes to the whole blade or grip, never to a single
    # triangle. The half-pixel margin keeps neighbouring tiles out of view.
    x,y,z = p
    ox,oy = TILES[key]
    u = (z+1.1)/2.2 if side in (7,15) else (x+4)/8
    v = y/30.5
    if key in ("oak","grain","sawn"):
        u = (x+1.25)/2.5 if side not in (7,15) else u
        v = (y-3.3)/12
    if key == "end":
        u = (x+1.8)/3.6
        v = (y-.5)/3.5
    return ((ox+.5+15*max(0,min(1,u)))/64, 1-(oy+15.5-15*max(0,min(1,v)))/64)


def write_obj():
    vertices,texcoords,faces = [],[],[]
    normals = {}
    edges = Counter()
    for poly,key,side in surface():
        n = normal(*poly[:3])
        index = normals.setdefault(n,len(normals)+1)
        corners = [tuple(round(t/16,8) for t in p) for p in poly]
        face = []
        for i,(p,point) in enumerate(zip(poly,corners)):
            edges[(corners[i-1],point)] += 1
            vertices.append("v %.8f %.8f %.8f" % point)
            texcoords.append("vt %.8f %.8f" % uv(p,key,side))
            face.append(f"{len(vertices)}/{len(vertices)}/{index}")
        faces.append("f "+" ".join(face))
    # Every edge must have exactly one neighbour facing the opposite way.
    assert all(a!=b and count==1 and edges[b,a]==1 for (a,b),count in edges.items())
    lines = [f"mtllib {NAME}.mtl", f"o {NAME}", *vertices, *texcoords,
             *("vn %.7f %.7f %.7f" % n for n in normals), f"usemtl {NAME}_texture", *faces]
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT / f"{NAME}.obj").write_text("\n".join(lines)+"\n")
    (OUT / f"{NAME}.mtl").write_text(f"newmtl {NAME}_texture\nKd 1 1 1\nmap_Kd {NAME}.png\n")
    write_png(OUT / f"{NAME}.png",ATLAS,ATLAS,make_texture())


if __name__ == "__main__":
    write_obj()
    print(f"Wrote {OUT}")

