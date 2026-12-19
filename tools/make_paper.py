#!/usr/bin/env python3
"""Generate data/paper.jpg: an aged-paper texture (build-time only; needs Pillow)."""
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "src", "witchmountain", "data", "paper.jpg")
W = H = 1400
random.seed(1983)


def noise(cells, blur):
    small = Image.effect_noise((cells, cells), 70)
    return small.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))


lum = Image.new("L", (W, H), 255)
# broad mottling + finer cloudiness
for cells, blur, lo in ((10, 60, 214), (36, 16, 226), (120, 4, 238)):
    n = noise(cells, blur)
    lum = ImageChops.multiply(lum, n.point(lambda v, lo=lo: lo + (255 - lo) * v // 255))
# paper grain
grain = Image.effect_noise((W, H), 30).filter(ImageFilter.GaussianBlur(0.7))
lum = ImageChops.multiply(lum, grain.point(lambda v: 236 + v // 14))
# faint fibres
fib = Image.new("L", (W, H), 255)
d = ImageDraw.Draw(fib)
for _ in range(900):
    x, y = random.randrange(W), random.randrange(H)
    a, ln = random.uniform(-1, 1), random.randint(6, 26)
    d.line((x, y, x + ln, y + a * ln * 0.4), fill=random.randint(232, 244), width=1)
lum = ImageChops.multiply(lum, fib.filter(ImageFilter.GaussianBlur(0.4)))
# soft irregular age blotches
blot = Image.new("L", (W, H), 255)
d = ImageDraw.Draw(blot)
for _ in range(26):
    x, y, r = random.randrange(W), random.randrange(H), random.randint(20, 120)
    for _ in range(5):
        ox, oy, rr = x + random.randint(-r, r) // 2, y + random.randint(-r, r) // 2, r * random.uniform(0.4, 0.8)
        d.ellipse((ox - rr, oy - rr * 0.8, ox + rr, oy + rr * 0.8), fill=random.randint(236, 248))
lum = ImageChops.multiply(lum, blot.filter(ImageFilter.GaussianBlur(26)))
# darker edges
mask = Image.radial_gradient("L").resize((W, H)).filter(ImageFilter.GaussianBlur(60))
lum = ImageChops.multiply(lum, mask.point(lambda v: 255 - max(0, v - 150) * 7 // 10))
r = lum
g = lum.point(lambda v: int(v * 0.955))
b = lum.point(lambda v: int(v * 0.86))
Image.merge("RGB", (r, g, b)).save(OUT, quality=80, optimize=True, progressive=True)
print(OUT, os.path.getsize(OUT))
