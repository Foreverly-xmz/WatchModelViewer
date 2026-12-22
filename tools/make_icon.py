#!/usr/bin/env python3
"""
make_icon.py: draws the app icon, a glowing gold eye whose pupil is a small cube.

Needs Pillow (the other tools don't):
    python3 -m venv /tmp/iconvenv && /tmp/iconvenv/bin/pip install pillow
    /tmp/iconvenv/bin/python tools/make_icon.py <output.png>
"""
import math
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "AppIcon.png"
S = 2048            # draw at double size, then shrink for smooth edges
C = S / 2
GOLD, PALE = (255, 190, 50), (255, 232, 160)


def layer():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def eye_outline(half_w, half_h):
    """Almond shape: a sine curve over the top, mirrored underneath."""
    n = 1200
    top = [(C - half_w + 2 * half_w * i / n,
            C - half_h * math.sin(math.pi * i / n) ** 1.15) for i in range(n + 1)]
    return top + [(x, 2 * C - y) for x, y in reversed(top)]


# Iris: a gold disc that darkens toward the rim, with fine spokes.
iris, d = layer()
R = 420
for r in range(R, 0, -4):
    t = r / R
    d.ellipse([C - r, C - r, C + r, C + r],
              fill=tuple(int(a * (1 - t) + b * t) for a, b in zip(GOLD, (96, 50, 6))) + (255,))
for i in range(48):
    a = math.radians(i * 7.5)
    r1 = 395 if i % 2 else 350
    d.line([C + 285 * math.cos(a), C + 285 * math.sin(a), C + r1 * math.cos(a), C + r1 * math.sin(a)],
           fill=PALE + (170,), width=9)
d.ellipse([C - R, C - R, C + R, C + R], outline=PALE + (255,), width=20)
d.ellipse([C - 262, C - 262, C + 262, C + 262], fill=(14, 9, 4, 255), outline=GOLD + (255,), width=12)

# The eyelids hide the parts of the iris outside the almond.
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).polygon(eye_outline(850, 480), fill=255)
iris.putalpha(ImageChops.multiply(iris.getchannel("A"), mask))

# Pupil: a solid cube seen from a corner, three shades of gold.
art, d = layer()
art.alpha_composite(iris)
k = 200
hexa = [(C + k * math.cos(math.radians(60 * i - 90)), C + k * math.sin(math.radians(60 * i - 90))) for i in range(6)]
mid = (C, C)
d.polygon([hexa[5], hexa[0], hexa[1], mid], fill=(255, 240, 185, 255))
d.polygon([hexa[1], hexa[2], hexa[3], mid], fill=(205, 130, 24, 255))
d.polygon([hexa[3], hexa[4], hexa[5], mid], fill=(250, 184, 48, 255))

# Eyelid line: overlapping dots along the outline give a perfectly smooth stroke.
for x, y in eye_outline(850, 480):
    d.ellipse([x - 25, y - 25, x + 25, y + 25], fill=GOLD + (255,))

# Near-black background, soft glow (blurred small, which is quick), then the art.
img = Image.new("RGBA", (S, S), (9, 8, 10, 255))
q = S // 8
glow = art.resize((q, q), Image.BILINEAR).filter(ImageFilter.GaussianBlur(11)).resize((S, S), Image.BICUBIC)
glow.putalpha(glow.getchannel("A").point(lambda v: int(v * 0.6)))
img.alpha_composite(glow)
img.alpha_composite(art)
img.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(OUT)
print(f"Wrote {OUT}")
