#!/usr/bin/env python3
"""
make_icon.py: draws the Orbit app icon, a gold cube with a ring and a moon around it.

Every shape is a distance formula rather than a drawn line, so edges come out
perfectly smooth. It is drawn at double size and shrunk to 1024.
Needs numpy and Pillow (the other tools don't):
    python3 -m venv /tmp/iconvenv && /tmp/iconvenv/bin/pip install numpy pillow
    /tmp/iconvenv/bin/python tools/make_icon.py <output.png>
"""
import sys

import numpy as np
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else "AppIcon.png"
N = 2048
px = 1024 / N
Y, X = np.mgrid[0:N, 0:N].astype(np.float32)
X, Y = (X + 0.5) * px - 512, (Y + 0.5) * px - 512  # centre is 0,0; units are icon pixels


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def ramp(t, *stops):
    """Smooth gradient: stops are (position, hex colour)."""
    pos = [p for p, _ in stops]
    cols = np.array([rgb(c) for _, c in stops])
    return np.stack([np.interp(t, pos, cols[:, i]) for i in range(3)], -1).astype(np.float32)


def cover(sd):
    """Distance to shape edge -> smooth 0..1 coverage."""
    return np.clip(0.5 - sd / px, 0, 1)


def soft(sd, blur):
    """Same, but with a wide feathered edge (shadows and glows)."""
    t = np.clip(0.5 - sd / (2 * blur), 0, 1)
    return t * t * (3 - 2 * t)


def paint(img, colour, alpha):
    img += (colour - img) * alpha[..., None]


def hexagon(x, y, apothem, r):
    """Cube outline (pointy-top hexagon) with corners rounded by r."""
    h = apothem - r
    p, q = np.abs(y), np.abs(x)
    m = 2 * np.minimum(-0.8660254 * p + 0.5 * q, 0)
    p, q = p + m * 0.8660254, q - m * 0.5
    p, q = p - np.clip(p, -0.57735 * h, 0.57735 * h), q - h
    return np.hypot(p, q) * np.sign(q) - r


# Background: near-black, slightly lighter at the top, with a warm glow in the middle.
img = ramp((Y + 512) / 1024, (0, "322a20"), (0.55, "16110c"), (1, "080605"))
paint(img, rgb("d07a10"), 0.38 * np.exp(-(X ** 2 + Y ** 2) / 300 ** 2))

# Orbit ring: a circle seen at an angle, so an ellipse, tilted up to the right.
# U runs along the ring's long axis and V across it (V > 0 is the side nearest you).
TILT = np.radians(-24)
U = X * np.cos(TILT) + Y * np.sin(TILT)
V = -X * np.sin(TILT) + Y * np.cos(TILT)
RA, RB = 432, 152
f = np.hypot(U / RA, V / RB)
g = np.hypot(U / RA ** 2, V / RB ** 2) + 1e-9
ring = np.abs(f * (f - 1) / g) - (20 + 10 * np.clip(V / RB, -1, 1))  # thicker up close
ring_colour = ramp((U / RA + 1) / 2, (0, "e08a12"), (0.5, "ffc94a"), (1, "ffe39a"))
# Fades smoothly from bright (near) to a deep bronze (far), so there is no visible seam.
fade = np.clip((V / RB + 0.75) / 1.1, 0, 1)
fade = (fade * fade * (3 - 2 * fade))[..., None]
ring_colour = rgb("7a4408") * (1 - fade) + ring_colour * fade
near = V > 0

# 1. The far half of the ring, dimmer, passes behind the cube.
paint(img, ring_colour, cover(ring) * ~near)

# 2. The cube. Three faces, each with its own gentle gradient.
A = 184                       # distance from centre to a flat side
CY = Y + 26                  # raised a little, so the ring hides its bottom corner
cube = hexagon(X, CY, A, 24)
side = A * 2 / 3 ** 0.5       # edge length of the cube
top = CY < -np.abs(X) * 0.57735
left = ~top & (X < 0)
t = (CY + side) / (2 * side)
faces = np.where(top[..., None], ramp(t, (0, "ffffff"), (0.5, "ffe9a3")),
                 np.where(left[..., None], ramp(t, (0.25, "ffd05a"), (1, "f39c12")),
                          ramp(t, (0.25, "dc890f"), (1, "9c5204"))))
paint(img, rgb("000000"), 0.5 * soft(hexagon(X, CY - 22, A, 24), 40))
paint(img, faces, cover(cube))

# 3. The near half of the ring crosses in front, with a soft shadow on the cube.
shadow_v = V - 16
fs = np.hypot(U / RA, shadow_v / RB)
gs = np.hypot(U / RA ** 2, shadow_v / RB ** 2) + 1e-9
paint(img, rgb("3a1c00"), 0.55 * soft(np.abs(fs * (fs - 1) / gs) - 24, 18) * near * cover(cube))
paint(img, ring_colour, cover(ring) * near)

# 4. The moon, riding the near side of the ring.
a = np.radians(38)
mu, mv = RA * np.cos(a), RB * np.sin(a)
mx, my = mu * np.cos(TILT) - mv * np.sin(TILT), mu * np.sin(TILT) + mv * np.cos(TILT)
moon = np.hypot(X - mx, Y - my) - 66
paint(img, rgb("ffb52e"), 0.45 * soft(moon - 10, 60))
paint(img, rgb("2a1300"), 0.7 * soft(np.hypot(X - mx, Y - my - 10) - 74, 20) * cover(ring) * near)  # shadow on the ring
shade = np.hypot(X - mx + 20, Y - my + 24) / 100
paint(img, ramp(shade, (0, "ffffff"), (0.45, "ffeaa8"), (1, "f5a91f")), cover(moon))

out = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
out.resize((1024, 1024), Image.LANCZOS).save(OUT)
print(f"Wrote {OUT}")
