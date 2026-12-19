#!/usr/bin/env python3
"""Render src/witchmountain/data/icon.svg to the PNG sizes the desktop needs (packaging/icons/) and data/icon.png."""
import os
import shutil
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PyQt5.QtSvg import QSvgRenderer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "src", "witchmountain", "data")
SVG = os.path.join(DATA, "icon.svg")
OUT = os.path.join(ROOT, "packaging", "icons")
NAME = "io.github.witchmountain"

app = QGuiApplication(sys.argv)
r = QSvgRenderer(SVG)
assert r.isValid(), "icon.svg is not valid"
os.makedirs(OUT, exist_ok=True)
shutil.copyfile(SVG, os.path.join(OUT, NAME + ".svg"))
for s in (16, 22, 24, 32, 48, 64, 128, 256, 512):
    img = QImage(s, s, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    r.render(p)
    p.end()
    d = os.path.join(OUT, "hicolor", "%dx%d" % (s, s), "apps")
    os.makedirs(d, exist_ok=True)
    img.save(os.path.join(d, NAME + ".png"))
    if s == 256:
        img.save(os.path.join(DATA, "icon.png"))
print("icons rendered")
