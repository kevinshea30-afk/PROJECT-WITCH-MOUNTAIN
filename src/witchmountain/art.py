"""Placeholder artwork, drawn in the style of 1980s gamebook line art.

Every placeholder is a JPG: aged sepia paper, a black-ink double frame with corner
ornaments, a cross-hatched pen sketch and a label cartouche ("PAGE ILLUSTRATION").
Authors replace them with their own pictures from the editor.
"""
from __future__ import annotations

import math
import random

from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PyQt5.QtGui import (QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF,
                         QRadialGradient)

from . import theme

SIZES = {"page": (960, 600), "portrait": (600, 800), "cover": (600, 900), "icon": (160, 160)}
INK = QColor("#24170a")
SEPIA = QColor("#e2cb98")


def to_jpg(img: QImage, quality: int = 88) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    if not img.convertToFormat(QImage.Format_RGB32).save(buf, "JPG", quality):
        raise RuntimeError("this Qt has no JPG support (install libqt5gui5)")
    buf.close()
    return bytes(ba)


def _wobble_path(pts, rnd, amt=1.2) -> QPainterPath:
    path = QPainterPath()
    if not pts:
        return path
    path.moveTo(QPointF(*pts[0]))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx = (x0 + x1) / 2 + rnd.uniform(-amt, amt)
        my = (y0 + y1) / 2 + rnd.uniform(-amt, amt)
        path.quadTo(QPointF(mx, my), QPointF(x1 + rnd.uniform(-amt / 2, amt / 2), y1 + rnd.uniform(-amt / 2, amt / 2)))
    return path


def _hatch(p: QPainter, clip: QPainterPath, rect: QRectF, rnd, spacing=7.0, angle=45.0, width=0.9, alpha=200):
    p.save()
    p.setClipPath(clip, Qt.IntersectClip)
    c = QColor(INK)
    c.setAlpha(alpha)
    p.setPen(QPen(c, width))
    diag = math.hypot(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    t = -diag / 2
    while t < diag / 2:
        ox, oy = cx + nx * t, cy + ny * t
        p.drawLine(QPointF(ox - dx * diag / 2 + rnd.uniform(-2, 2), oy - dy * diag / 2),
                   QPointF(ox + dx * diag / 2, oy + dy * diag / 2 + rnd.uniform(-2, 2)))
        t += spacing * rnd.uniform(0.8, 1.2)
    p.restore()


def _paper(p: QPainter, w: int, h: int, rnd) -> None:
    theme.paint_paper(p, QRectF(0, 0, w, h), {"theme": {"paper": SEPIA.name(), "texture": True}}, texture=True)
    g = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.75)
    g.setColorAt(0.55, QColor(0, 0, 0, 0))
    g.setColorAt(1.0, QColor(70, 40, 10, 95))
    p.fillRect(0, 0, w, h, g)
    # a few foxing spots
    for _ in range(max(3, (w * h) // 60000)):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2, 9)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 80, 30, rnd.randint(18, 40)))
        p.drawEllipse(QPointF(x, y), r, r * rnd.uniform(0.7, 1.2))


def _cartouche(p: QPainter, cx: float, y: float, label: str, sub: str, scale: float) -> None:
    f1 = theme.font(theme.BODY_SC, 15 * scale)
    f2 = theme.font(theme.BODY, 10.5 * scale, italic=True)
    m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
    tw = max(m1.horizontalAdvance(label), m2.horizontalAdvance(sub) if sub else 0) + 34 * scale
    th = m1.height() + (m2.height() if sub else 0) + 12 * scale
    r = QRectF(cx - tw / 2, y - th, tw, th)
    p.setPen(QPen(INK, 1.6 * scale))
    p.setBrush(QColor(246, 236, 212, 235))
    p.drawRect(r)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 0.8 * scale))
    p.drawRect(r.adjusted(3 * scale, 3 * scale, -3 * scale, -3 * scale))
    p.setPen(INK)
    p.setFont(f1)
    p.drawText(QRectF(r.left(), r.top() + 5 * scale, r.width(), m1.height()), Qt.AlignCenter, label)
    if sub:
        p.setFont(f2)
        p.drawText(QRectF(r.left(), r.top() + 5 * scale + m1.height(), r.width(), m2.height()), Qt.AlignCenter, sub)


def _mountains(p: QPainter, box: QRectF, rnd, moon=True) -> None:
    x0, y0, w, h = box.x(), box.y(), box.width(), box.height()
    base = y0 + h * 0.84
    # distant range (light hatching)
    far = [(x0, base - h * 0.30)]
    x = x0
    while x < x0 + w:
        x += rnd.uniform(w * 0.06, w * 0.12)
        far.append((min(x, x0 + w), base - h * rnd.uniform(0.25, 0.45)))
    far += [(x0 + w, base), (x0, base)]
    fp = QPolygonF([QPointF(a, b) for a, b in far])
    fpath = QPainterPath()
    fpath.addPolygon(fp)
    _hatch(p, fpath, box, rnd, spacing=6.5, angle=-35, width=0.7, alpha=120)
    p.setPen(QPen(INK, 1.0))
    p.drawPath(_wobble_path(far[:-2], rnd, 1.0))
    # the great peak (the witch's mountain), shaded on its right flank
    px = x0 + w * rnd.uniform(0.42, 0.55)
    top = y0 + h * 0.10
    left = [(x0 + w * 0.08, base), (px - w * 0.18, base - h * 0.32), (px - w * 0.07, base - h * 0.55), (px, top)]
    right = [(px, top), (px + w * 0.06, base - h * 0.50), (px + w * 0.15, base - h * 0.36), (x0 + w * 0.88, base)]
    mpath = QPainterPath()
    mpath.addPolygon(QPolygonF([QPointF(a, b) for a, b in left + right[1:]]))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(242, 230, 200, 220))
    p.drawPath(mpath)
    shade = QPainterPath()
    shade.addPolygon(QPolygonF([QPointF(a, b) for a, b in [(px, top)] + right[1:] + [(px + w * 0.02, base)]]))
    _hatch(p, shade, box, rnd, spacing=4.2, angle=60, width=0.9, alpha=210)
    _hatch(p, shade, box, rnd, spacing=7.5, angle=-20, width=0.7, alpha=150)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 2.0))
    p.drawPath(_wobble_path(left + right[1:], rnd, 1.5))
    # snow line / crags
    p.setPen(QPen(INK, 1.0))
    for _ in range(7):
        sx = px + rnd.uniform(-w * 0.12, w * 0.12)
        sy = top + rnd.uniform(h * 0.12, h * 0.4)
        p.drawLine(QPointF(sx, sy), QPointF(sx + rnd.uniform(-10, 10), sy + rnd.uniform(8, 22)))
    # ground and pines
    p.setPen(QPen(INK, 1.6))
    p.drawPath(_wobble_path([(x0, base), (x0 + w * 0.5, base + 3), (x0 + w, base)], rnd, 2))
    for i in range(rnd.randint(6, 10)):
        tx = x0 + rnd.uniform(0.02, 0.98) * w
        th_ = h * rnd.uniform(0.10, 0.2)
        tb = base + rnd.uniform(-2, h * 0.1)
        tri = QPainterPath()
        tri.moveTo(tx, tb - th_)
        for k in range(3):
            yy = tb - th_ + th_ * (k + 1) / 3
            ww = th_ * 0.18 * (k + 1)
            tri.lineTo(tx + ww, yy)
            tri.lineTo(tx + ww * 0.4, yy)
        tri.lineTo(tx - th_ * 0.22, tb)
        for k in range(3, 0, -1):
            yy = tb - th_ + th_ * k / 3
            ww = th_ * 0.18 * k
            tri.lineTo(tx - ww * 0.4, yy)
            tri.lineTo(tx - ww, yy)
        tri.closeSubpath()
        p.setBrush(INK)
        p.setPen(QPen(INK, 1))
        p.drawPath(tri)
    p.setBrush(Qt.NoBrush)
    if moon:
        mx, my, mr = x0 + w * 0.82, y0 + h * 0.2, h * 0.075
        cres = QPainterPath()
        cres.addEllipse(QPointF(mx, my), mr, mr)
        cut = QPainterPath()
        cut.addEllipse(QPointF(mx + mr * 0.45, my - mr * 0.2), mr * 0.9, mr * 0.9)
        p.setPen(QPen(INK, 1.4))
        p.setBrush(QColor(250, 244, 226))
        p.drawPath(cres.subtracted(cut))
        p.setBrush(Qt.NoBrush)
        # three birds
        for i in range(3):
            bx, by = x0 + w * rnd.uniform(0.15, 0.35), y0 + h * rnd.uniform(0.12, 0.3)
            s = rnd.uniform(5, 9)
            bp = QPainterPath()
            bp.moveTo(bx - s, by)
            bp.quadTo(bx - s / 2, by - s / 2, bx, by)
            bp.quadTo(bx + s / 2, by - s / 2, bx + s, by)
            p.setPen(QPen(INK, 1.2))
            p.drawPath(bp)
    # sky hatching near the top
    sky = QPainterPath()
    sky.addRect(QRectF(x0, y0, w, h * 0.18))
    sky = sky.subtracted(mpath)
    _hatch(p, sky, box, rnd, spacing=9, angle=0, width=0.6, alpha=90)


def _bust(p: QPainter, box: QRectF, rnd) -> None:
    cx = box.center().x()
    w, h = box.width(), box.height()
    head_r = w * 0.17
    hy = box.top() + h * 0.40
    body = QPainterPath()
    body.moveTo(box.left() + w * 0.12, box.bottom())
    body.cubicTo(box.left() + w * 0.14, hy + h * 0.25, cx - w * 0.25, hy + h * 0.16, cx - w * 0.08, hy + head_r * 0.9)
    body.lineTo(cx + w * 0.08, hy + head_r * 0.9)
    body.cubicTo(cx + w * 0.25, hy + h * 0.16, box.right() - w * 0.14, hy + h * 0.25, box.right() - w * 0.12, box.bottom())
    body.closeSubpath()
    head = QPainterPath()
    head.addEllipse(QPointF(cx, hy), head_r, head_r * 1.22)
    hood = QPainterPath()
    hood.moveTo(cx - head_r * 1.5, hy + head_r * 1.3)
    hood.cubicTo(cx - head_r * 1.6, hy - head_r * 1.2, cx - head_r * 0.6, hy - head_r * 2.1, cx + head_r * 0.2, hy - head_r * 1.9)
    hood.cubicTo(cx + head_r * 1.4, hy - head_r * 1.7, cx + head_r * 1.7, hy - head_r * 0.2, cx + head_r * 1.5, hy + head_r * 1.3)
    hood.closeSubpath()
    _hatch(p, body, box, rnd, spacing=5, angle=70, width=0.9, alpha=200)
    _hatch(p, hood.subtracted(head), box, rnd, spacing=4, angle=-55, width=0.9, alpha=210)
    shadow = QPainterPath()
    shadow.addRect(QRectF(cx, hy - head_r * 1.3, head_r * 1.4, head_r * 2.6))
    _hatch(p, head.intersected(shadow), box, rnd, spacing=5, angle=30, width=0.7, alpha=150)
    p.setPen(QPen(INK, 2))
    p.setBrush(Qt.NoBrush)
    p.drawPath(body)
    p.drawPath(hood)
    p.drawPath(head)
    # a question mark where a face will go
    p.setFont(theme.font(theme.NUMERAL, head_r * 0.9, bold=True))
    p.setPen(QColor(36, 23, 10, 170))
    p.drawText(QRectF(cx - head_r, hy - head_r, head_r * 2, head_r * 2), Qt.AlignCenter, "?")


def placeholder(kind: str, label: str = "", sub: str = "", seed: int | str = 1, size=None, author: str = "") -> QImage:
    w, h = size or SIZES.get(kind, SIZES["page"])
    rnd = random.Random(str(seed) + kind)
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    _paper(p, w, h, rnd)
    scale = min(w, h) / 600.0
    if kind == "icon":
        _icon(p, w, h, label, rnd)
        p.end()
        return img
    m = 18 * scale
    frame = QRectF(m, m, w - 2 * m, h - 2 * m)
    inner = frame.adjusted(14 * scale, 14 * scale, -14 * scale, -14 * scale)
    p.save()
    clip = QPainterPath()
    clip.addRect(inner)
    p.setClipPath(clip)
    if kind == "portrait":
        oval = QPainterPath()
        ob = inner.adjusted(inner.width() * 0.06, inner.height() * 0.05, -inner.width() * 0.06, -inner.height() * 0.16)
        oval.addEllipse(ob)
        outside = QPainterPath()
        outside.addRect(inner)
        _hatch(p, outside.subtracted(oval), inner, rnd, spacing=5.5, angle=45, width=0.8, alpha=170)
        p.save()
        p.setClipPath(oval, Qt.IntersectClip)
        _bust(p, ob, rnd)
        p.restore()
        p.setPen(QPen(INK, 3 * scale))
        p.drawEllipse(ob)
        p.setPen(QPen(INK, 1 * scale))
        p.drawEllipse(ob.adjusted(-6 * scale, -6 * scale, 6 * scale, 6 * scale))
    elif kind == "cover":
        # 1980s gamebook cover: title block at the top, a framed art window, author band at the foot
        title = label or "Untitled Adventure"
        p.setPen(INK)
        p.setFont(theme.font(theme.BODY_SC, 12 * scale))
        p.drawText(QRectF(inner.left(), inner.top() + 2 * scale, inner.width(), 22 * scale), Qt.AlignCenter,
                   "An Adventure Gamebook")
        f = theme.font(theme.BLACKLETTER, 44 * scale)
        tr = QRectF(inner.left() + 16 * scale, inner.top() + 26 * scale, inner.width() - 32 * scale, inner.height() * 0.2)
        fm = QFontMetricsF(f)
        while f.pointSizeF() > 14 and fm.boundingRect(tr, Qt.TextWordWrap | Qt.AlignCenter, title).height() > tr.height():
            f.setPointSizeF(f.pointSizeF() - 1)
            fm = QFontMetricsF(f)
        p.setFont(f)
        p.drawText(tr, Qt.AlignCenter | Qt.TextWordWrap, title)
        art_r = QRectF(inner.left() + 10 * scale, inner.top() + inner.height() * 0.25, inner.width() - 20 * scale,
                       inner.height() * 0.58)
        p.save()
        cp = QPainterPath()
        cp.addRect(art_r)
        p.setClipPath(cp, Qt.IntersectClip)
        _mountains(p, art_r, rnd)
        p.restore()
        theme.ink_frame(p, art_r, INK, True, 2.4 * scale)
        _cartouche(p, art_r.center().x(), art_r.top() + 58 * scale, "COVER ART", sub or "Placeholder \u2013 replace in the editor", scale)
        ar = QRectF(inner.left(), art_r.bottom() + 10 * scale, inner.width(), inner.bottom() - art_r.bottom() - 14 * scale)
        p.setPen(QPen(INK, 1.4 * scale))
        p.drawLine(QPointF(ar.left() + 30 * scale, ar.top() + 4 * scale), QPointF(ar.right() - 30 * scale, ar.top() + 4 * scale))
        p.setFont(theme.font(theme.BODY_SC, 17 * scale))
        p.drawText(ar, Qt.AlignCenter, author or "Author's Name")
    else:
        _mountains(p, inner.adjusted(0, inner.height() * 0.02, 0, 0), rnd)
    p.restore()
    theme.ink_frame(p, frame, INK, True, 3.0 * scale)
    if kind == "cover":
        pass
    elif kind == "portrait":
        _cartouche(p, w / 2, h - m - 18 * scale, label or "PORTRAIT", sub or "Placeholder - replace in the editor", scale)
    else:
        _cartouche(p, w / 2, h - m - 16 * scale, label or "PAGE ILLUSTRATION", sub, scale * 1.1)
    p.end()
    return img


def _icon(p: QPainter, w: int, h: int, label: str, rnd) -> None:
    r = QRectF(6, 6, w - 12, h - 12)
    ring = QPainterPath()
    ring.addEllipse(r)
    p.setPen(QPen(INK, 3))
    p.setBrush(QColor(244, 233, 206))
    p.drawEllipse(r)
    inner = r.adjusted(11, 11, -11, -11)
    band = QPainterPath()
    band.addEllipse(r)
    hole = QPainterPath()
    hole.addEllipse(inner)
    _hatch(p, band.subtracted(hole), r, rnd, spacing=4, angle=45, width=1.0, alpha=220)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 1.4))
    p.drawEllipse(inner)
    # tick marks around the ring like an old dial
    for i in range(12):
        a = i * math.pi / 6
        c = r.center()
        p.drawLine(QPointF(c.x() + math.cos(a) * inner.width() / 2, c.y() + math.sin(a) * inner.height() / 2),
                   QPointF(c.x() + math.cos(a) * (inner.width() / 2 - 6), c.y() + math.sin(a) * (inner.height() / 2 - 6)))
    letters = "".join(ch for ch in (label or "?") if ch.isalnum())[:2].upper() or "?"
    if len(letters) == 2:
        letters = letters[0] + letters[1].lower()
    f = theme.font(theme.NUMERAL, (inner.height() * 0.42) * 0.75, bold=True)
    p.setFont(f)
    p.setPen(INK)
    p.drawText(inner, Qt.AlignCenter, letters)


VESSELS = ("bottle", "heart", "star", "shield")
VESSEL_COLOURS = {"bottle": "#2f5fa8", "heart": "#a62626", "star": "#2f7a3a", "shield": "#8a6a1e"}


def _vessel_path(shape: str, r: QRectF) -> QPainterPath:
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    cx = x + w / 2
    path = QPainterPath()
    if shape == "heart":
        path.moveTo(cx, y + h * 0.95)
        path.cubicTo(x - w * 0.05, y + h * 0.55, x + w * 0.02, y + h * 0.05, cx - w * 0.22, y + h * 0.08)
        path.cubicTo(cx - w * 0.08, y + h * 0.10, cx, y + h * 0.2, cx, y + h * 0.28)
        path.cubicTo(cx, y + h * 0.2, cx + w * 0.08, y + h * 0.10, cx + w * 0.22, y + h * 0.08)
        path.cubicTo(x + w * 0.98, y + h * 0.05, x + w * 1.05, y + h * 0.55, cx, y + h * 0.95)
    elif shape == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rad = (w / 2) * (1.0 if i % 2 == 0 else 0.45)
            pts.append(QPointF(cx + math.cos(a) * rad, y + h * 0.53 + math.sin(a) * rad))
        path.addPolygon(QPolygonF(pts))
        path.closeSubpath()
    elif shape == "shield":
        path.moveTo(x + w * 0.1, y + h * 0.08)
        path.lineTo(x + w * 0.9, y + h * 0.08)
        path.cubicTo(x + w * 0.92, y + h * 0.6, x + w * 0.7, y + h * 0.82, cx, y + h * 0.97)
        path.cubicTo(x + w * 0.3, y + h * 0.82, x + w * 0.08, y + h * 0.6, x + w * 0.1, y + h * 0.08)
    else:  # potion bottle: round body, narrow neck, cork
        body = QPainterPath()
        body.addEllipse(QRectF(x + w * 0.08, y + h * 0.36, w * 0.84, h * 0.62))
        neck = QPainterPath()
        neck.addRect(QRectF(cx - w * 0.13, y + h * 0.12, w * 0.26, h * 0.32))
        path = body.united(neck)
    return path


def level_vessel(shape: str, level: int, lo: int = 0, hi: int = 10, colour: str = "", label: str = "",
                 size: int = 160) -> QImage:
    """A meter icon showing how full the meter is: an ink-sketched vessel filled to level."""
    frac = 0.0 if hi <= lo else max(0.0, min(1.0, (level - lo) / float(hi - lo)))
    rnd = random.Random("%s%d" % (shape, level))
    img = QImage(size, size, QImage.Format_RGB32)
    img.fill(SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    _paper(p, size, size, rnd)
    s = size / 160.0
    box = QRectF(30 * s, 10 * s, 100 * s, 112 * s)
    path = _vessel_path(shape, box)
    col = QColor(colour or VESSEL_COLOURS.get(shape, "#2f5fa8"))
    # liquid: watercolour wash below the fill line, plus pen hatching
    top, bottom = path.boundingRect().top(), path.boundingRect().bottom()
    fill_y = bottom - (bottom - top) * frac
    liquid = QPainterPath()
    liquid.addRect(QRectF(0, fill_y, size, size))
    liquid = liquid.intersected(path)
    wash = QColor(col)
    wash.setAlpha(190)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(250, 244, 228))
    p.drawPath(path)
    p.setBrush(wash)
    p.drawPath(liquid)
    _hatch(p, liquid, box, rnd, spacing=4.5 * s, angle=60, width=0.8 * s, alpha=150)
    if 0 < frac < 1:
        p.setPen(QPen(INK, 1.2 * s))
        p.save()
        p.setClipPath(path)
        p.drawPath(_wobble_path([(0, fill_y), (size / 2, fill_y + 1.5 * s), (size, fill_y)], rnd, 1.2))
        p.restore()
    # glint
    p.setPen(QPen(QColor(255, 255, 255, 200), 3 * s, Qt.SolidLine, Qt.RoundCap))
    br = path.boundingRect()
    p.drawLine(QPointF(br.left() + br.width() * 0.28, br.top() + br.height() * 0.45),
               QPointF(br.left() + br.width() * 0.22, br.top() + br.height() * 0.62))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 2.6 * s))
    p.drawPath(path)
    if shape == "bottle":
        p.setBrush(QColor(140, 100, 60))
        p.setPen(QPen(INK, 1.6 * s))
        p.drawRect(QRectF(box.center().x() - 16 * s, box.top() + 2 * s, 32 * s, 14 * s))
    # label: name + level
    p.setPen(INK)
    p.setFont(theme.font(theme.BODY_SC, 11.5 * s))
    txt = ("%s %d" % (label, level)).strip() if label else str(level)
    p.drawText(QRectF(0, 124 * s, size, 30 * s), Qt.AlignCenter, txt)
    theme.ink_frame(p, QRectF(3 * s, 3 * s, size - 6 * s, size - 6 * s), INK, False, 1.6 * s)
    p.end()
    return img


def placeholder_jpg(kind: str, label: str = "", sub: str = "", seed=1, quality: int = 86, author: str = "") -> bytes:
    return to_jpg(placeholder(kind, label, sub, seed, author=author), quality)


def scale_image_file(src: str, max_px: int, quality: int) -> tuple:
    """Load a picture the author picked; shrink it to max_px; return (bytes, ext)."""
    img = QImage(src)
    if img.isNull():
        raise ValueError("that file isn't a picture Witch Mountain can read (use JPG or PNG)")
    if max(img.width(), img.height()) > max_px > 0:
        img = img.scaled(max_px, max_px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if img.hasAlphaChannel():
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        buf.close()
        return bytes(ba), ".png"
    return to_jpg(img, quality), ".jpg"


# ----------------------------------------------------------------------------- placeholders for an adventure

DEFAULT_SHAPES = {"meter1": "heart", "meter2": "bottle", "meter3": "star"}


def _write(advobj, hint: str, img: QImage, quality: int = 86) -> str:
    rel = advobj.new_image_name(hint, ".jpg")
    advobj.write_image_bytes(rel, to_jpg(img, quality))
    return rel


SHARED_PAGE_PLACEHOLDER = "images/page-placeholder.jpg"


def page_placeholder(advobj, page: dict, own: bool = False) -> str:
    """The placeholder picture for a page. By default every new page shares one generic placeholder file, so an
    adventure with hundreds of sections stays small and fast; own=True draws one labelled with the section."""
    if not own:
        if not advobj.file_exists(SHARED_PAGE_PLACEHOLDER):
            advobj.write_image_bytes(SHARED_PAGE_PLACEHOLDER, to_jpg(
                placeholder("page", "PAGE ILLUSTRATION", "Placeholder \u2013 choose a picture in the editor", seed="page"), 86))
        return SHARED_PAGE_PLACEHOLDER
    sub = "Section %d%s" % (page["number"], (" \u2013 " + page["title"]) if page["title"] else "")
    return _write(advobj, "page-%d" % page["number"], placeholder("page", "PAGE ILLUSTRATION", sub, seed=page["id"]))


def portrait_placeholder(advobj) -> str:
    name = advobj.data["character"]["name"]
    return _write(advobj, "portrait", placeholder("portrait", "PORTRAIT", name or "", seed="portrait"))


def cover_placeholder(advobj) -> str:
    m = advobj.data["meta"]
    return _write(advobj, "cover", placeholder("cover", m["title"], "", seed="cover", author=m["author"]))


ENDING_LABELS = {"victory": "VICTORY", "defeat": "DEFEAT", "death": "DEATH", "secret": "SECRET ENDING"}


def ending_image(eid: str, title: str = "", w: int = 1280, h: int = 800) -> QImage:
    """Full-screen ink-sketch ending placeholder: a landscape with an emblem for the ending."""
    rnd = random.Random("ending-" + eid)
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    _paper(p, w, h, rnd)
    inner = QRectF(40, 40, w - 80, h - 80)
    p.save()
    cp = QPainterPath()
    cp.addRect(inner)
    p.setClipPath(cp)
    _mountains(p, QRectF(inner.left(), inner.top() + inner.height() * 0.25, inner.width(), inner.height() * 0.75), rnd,
               moon=eid in ("death", "secret"))
    cx, cy = w / 2, h * 0.33
    if eid == "victory":       # rising sun with rays and a planted banner
        for i in range(48):
            a_ = math.pi + i * math.pi / 47
            p.setPen(QPen(INK, 1.6 if i % 2 else 2.6))
            p.drawLine(QPointF(cx + math.cos(a_) * 120, cy + 60 + math.sin(a_) * 120),
                       QPointF(cx + math.cos(a_) * 300, cy + 60 + math.sin(a_) * 300))
        sun = QPainterPath()
        sun.addEllipse(QPointF(cx, cy + 60), 110, 110)
        p.setPen(QPen(INK, 3))
        p.setBrush(QColor(250, 232, 180))
        p.drawPath(sun)
        p.drawLine(QPointF(cx + 160, cy + 200), QPointF(cx + 160, cy - 40))
        flag = QPainterPath()
        flag.moveTo(cx + 160, cy - 40)
        flag.cubicTo(cx + 210, cy - 60, cx + 230, cy - 10, cx + 280, cy - 30)
        flag.lineTo(cx + 280, cy + 20)
        flag.cubicTo(cx + 230, cy + 40, cx + 210, cy - 10, cx + 160, cy + 10)
        flag.closeSubpath()
        p.setBrush(QColor(140, 30, 30))
        p.drawPath(flag)
    elif eid == "defeat":      # a broken sword stuck in the ground under rain
        p.setPen(QPen(QColor(36, 23, 10, 120), 1))
        for i in range(160):
            x = rnd.uniform(inner.left(), inner.right())
            y = rnd.uniform(inner.top(), inner.bottom())
            p.drawLine(QPointF(x, y), QPointF(x - 6, y + 18))
        p.setPen(QPen(INK, 3))
        p.setBrush(QColor(246, 236, 212))
        blade = QPainterPath()
        blade.moveTo(cx - 14, cy + 230)
        blade.lineTo(cx - 14, cy + 40)
        blade.lineTo(cx + 2, cy + 20)
        blade.lineTo(cx + 14, cy + 50)
        blade.lineTo(cx + 14, cy + 230)
        blade.closeSubpath()
        p.drawPath(blade)
        p.setBrush(INK)
        p.drawRect(QRectF(cx - 60, cy + 230, 120, 16))
        p.drawRect(QRectF(cx - 9, cy + 246, 18, 70))
        p.drawEllipse(QPointF(cx, cy + 324), 14, 14)
        tip = QPainterPath()
        tip.moveTo(cx + 120, cy + 300)
        tip.lineTo(cx + 190, cy + 280)
        tip.lineTo(cx + 196, cy + 296)
        tip.closeSubpath()
        p.setBrush(QColor(246, 236, 212))
        p.drawPath(tip)
    elif eid == "death":       # skull and crossed bones
        p.setPen(QPen(INK, 3))
        p.setBrush(QColor(246, 236, 212))
        for sgn in (-1, 1):
            p.save()
            p.translate(cx, cy + 110)
            p.rotate(35 * sgn)
            p.drawRoundedRect(QRectF(-170, -12, 340, 24), 12, 12)
            for x in (-176, 176):
                p.drawEllipse(QPointF(x, -10), 16, 16)
                p.drawEllipse(QPointF(x, 10), 16, 16)
            p.restore()
        skull = QPainterPath()
        skull.addEllipse(QRectF(cx - 95, cy - 40, 190, 170))
        jaw = QPainterPath()
        jaw.addRoundedRect(QRectF(cx - 55, cy + 100, 110, 70), 18, 18)
        p.drawPath(skull.united(jaw))
        p.setBrush(INK)
        p.drawEllipse(QRectF(cx - 62, cy + 20, 46, 52))
        p.drawEllipse(QRectF(cx + 16, cy + 20, 46, 52))
        nose = QPainterPath()
        nose.moveTo(cx, cy + 84)
        nose.lineTo(cx - 12, cy + 108)
        nose.lineTo(cx + 12, cy + 108)
        nose.closeSubpath()
        p.drawPath(nose)
        p.setPen(QPen(INK, 2))
        for i in range(5):
            x = cx - 40 + i * 20
            p.drawLine(QPointF(x, cy + 128), QPointF(x, cy + 166))
    else:                      # secret: a glowing keyhole in a star burst
        for i in range(60):
            a_ = i * 2 * math.pi / 60
            r1 = 260 if i % 3 == 0 else 190
            p.setPen(QPen(INK, 1.2 if i % 3 else 2.2))
            p.drawLine(QPointF(cx + math.cos(a_) * 120, cy + 70 + math.sin(a_) * 120),
                       QPointF(cx + math.cos(a_) * r1, cy + 70 + math.sin(a_) * r1))
        p.setPen(QPen(INK, 3))
        p.setBrush(QColor(250, 240, 210))
        p.drawEllipse(QPointF(cx, cy + 70), 110, 110)
        kh = QPainterPath()
        kh.addEllipse(QPointF(cx, cy + 40), 30, 30)
        body = QPainterPath()
        body.moveTo(cx - 18, cy + 55)
        body.lineTo(cx - 32, cy + 140)
        body.lineTo(cx + 32, cy + 140)
        body.lineTo(cx + 18, cy + 55)
        body.closeSubpath()
        p.setBrush(INK)
        p.drawPath(kh.united(body))
        for _ in range(14):
            sx, sy = rnd.uniform(inner.left() + 40, inner.right() - 40), rnd.uniform(inner.top() + 20, inner.top() + 220)
            p.setPen(QPen(INK, 1.6))
            p.drawLine(QPointF(sx - 7, sy), QPointF(sx + 7, sy))
            p.drawLine(QPointF(sx, sy - 7), QPointF(sx, sy + 7))
    p.restore()
    theme.ink_frame(p, inner.adjusted(-14, -14, 14, 14), INK, True, 4)
    _cartouche(p, w / 2, h - 70, "ENDING: " + ENDING_LABELS.get(eid, eid.upper()),
               (title + " \u2013 placeholder") if title else "Placeholder \u2013 replace in the editor", 1.5)
    p.end()
    return img


def ending_placeholder(advobj, ending: dict) -> str:
    return _write(advobj, "ending-" + ending["id"], ending_image(ending["id"], ending["title"]), 85)


def stat_icon_placeholder(advobj, attr: dict) -> str:
    return _write(advobj, "icon-" + attr["name"], placeholder("icon", attr["name"], "", seed=attr["id"]), 90)


def meter_base_placeholder(advobj, meter: dict) -> str:
    shape = DEFAULT_SHAPES.get(meter["id"], "bottle")
    return _write(advobj, "icon-" + meter["name"],
                  level_vessel(shape, meter["max"], meter["min"], meter["max"], label=meter["name"]), 90)


def meter_level_placeholders(advobj, meter: dict, shape: str | None = None, colour: str = "", step: int = 2) -> dict:
    """Generate a set of level icons (every 'step' levels from min to max) and return the table."""
    shape = shape or DEFAULT_SHAPES.get(meter["id"], "bottle")
    table = {}
    lvl = meter["min"]
    while lvl <= meter["max"]:
        img = level_vessel(shape, lvl, meter["min"], meter["max"], colour, meter["name"])
        table[str(lvl)] = _write(advobj, "%s-level-%d" % (meter["name"], lvl), img, 90)
        lvl += max(1, step)
    if str(meter["max"]) not in table:
        img = level_vessel(shape, meter["max"], meter["min"], meter["max"], colour, meter["name"])
        table[str(meter["max"])] = _write(advobj, "%s-level-%d" % (meter["name"], meter["max"]), img, 90)
    return table


def ensure_placeholders(advobj, level_icons: bool = True) -> int:
    """Give every empty picture slot a generated placeholder JPG. Returns how many were made."""
    d = advobj.data
    n = 0
    if not d["meta"]["cover"]:
        d["meta"]["cover"] = cover_placeholder(advobj)
        n += 1
    ch = d["character"]
    if not ch["portrait"]:
        ch["portrait"] = portrait_placeholder(advobj)
        n += 1
    for s in ch["stats"]:
        if not s["icon"]:
            s["icon"] = stat_icon_placeholder(advobj, s)
            n += 1
    for m in ch["meters"]:
        if not m["icon"]:
            m["icon"] = meter_base_placeholder(advobj, m)
            n += 1
        if level_icons and not m["level_icons"]:
            m["level_icons"] = meter_level_placeholders(advobj, m)
            n += len(m["level_icons"])
    for p in d["pages"]:
        if not p["image"]:
            p["image"] = page_placeholder(advobj, p)
            n += 1
    for it in d["items"]:
        if not it["icon"]:
            it["icon"] = item_placeholder(advobj, it)
            n += 1
    for e in d["endings"]:
        if not e["image"]:
            e["image"] = ending_placeholder(advobj, e)
            n += 1
    return n


def popup_placeholder(advobj, meter: dict, event: str, shape: str | None = None, colour: str = "") -> str:
    """An ink-sketch 'MAGIC FULL!' / 'STAMINA LOST' card with a radiant vessel."""
    shape = shape or DEFAULT_SHAPES.get(meter["id"], "bottle")
    full = event == "max"
    w, h = 640, 480
    rnd = random.Random("%s-%s" % (meter["id"], event))
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    _paper(p, w, h, rnd)
    cx, cy = w / 2, h * 0.43
    # radiant burst (full) or falling cracks (empty)
    p.setPen(QPen(INK, 2.2))
    rays = 36
    for i in range(rays):
        a = i * 2 * math.pi / rays + rnd.uniform(-0.03, 0.03)
        r0 = 118 if i % 2 == 0 else 128
        r1 = (215 if i % 2 == 0 else 175) * rnd.uniform(0.92, 1.05)
        if not full:
            r1 *= 0.75
            p.setPen(QPen(QColor(36, 23, 10, 150), 1.4, Qt.DashLine))
        p.drawLine(QPointF(cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                   QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1))
    halo = QPainterPath()
    halo.addEllipse(QPointF(cx, cy), 112, 112)
    p.setPen(QPen(INK, 2.4))
    p.setBrush(QColor(250, 242, 222))
    p.drawPath(halo)
    _hatch(p, halo, QRectF(cx - 112, cy - 112, 224, 224), rnd, spacing=9, angle=45, width=0.6, alpha=70)
    vessel = level_vessel(shape, meter["max"] if full else meter["min"], meter["min"], meter["max"], colour, "", 220)
    p.save()
    clip = QPainterPath()
    clip.addEllipse(QPointF(cx, cy), 104, 104)
    p.setClipPath(clip)
    p.drawImage(QRectF(cx - 110, cy - 120, 220, 220), vessel, QRectF(0, 0, 220, 180))
    p.restore()
    if not full:  # a jagged crack across the empty vessel
        p.setPen(QPen(INK, 3))
        pts = [(cx - 40, cy - 70), (cx - 10, cy - 30), (cx - 30, cy), (cx + 5, cy + 30), (cx - 8, cy + 60)]
        p.drawPath(_wobble_path(pts, rnd, 0.5))
    # banner
    caption = ("%s FULL!" if full else "%s LOST") % meter["name"].upper()
    band = QRectF(50, h - 118, w - 100, 74)
    path = QPainterPath()
    path.moveTo(band.left() - 26, band.top() + 10)
    path.lineTo(band.left(), band.top())
    path.lineTo(band.right(), band.top())
    path.lineTo(band.right() + 26, band.top() + 10)
    path.lineTo(band.right() + 6, band.center().y() + 5)
    path.lineTo(band.right() + 26, band.bottom())
    path.lineTo(band.left() - 26, band.bottom())
    path.lineTo(band.left() - 6, band.center().y() + 5)
    path.closeSubpath()
    p.setBrush(QColor(246, 236, 212))
    p.setPen(QPen(INK, 2.6))
    p.drawPath(path)
    p.setPen(QPen(INK, 1))
    p.drawRect(band.adjusted(6, 6, -6, -6))
    p.setPen(QColor("#5a0f0f") if not full else INK)
    f = theme.font(theme.BLACKLETTER, 30)
    fm = QFontMetricsF(f)
    while fm.horizontalAdvance(caption) > band.width() - 30 and f.pointSizeF() > 12:
        f.setPointSizeF(f.pointSizeF() - 1)
        fm = QFontMetricsF(f)
    p.setFont(f)
    p.drawText(band, Qt.AlignCenter, caption)
    theme.ink_frame(p, QRectF(10, 10, w - 20, h - 20), INK, True, 2.6)
    p.end()
    return _write(advobj, "popup-%s-%s" % (meter["name"], event), img, 88)


ITEM_KINDS = ("scroll", "key", "potion", "sword", "pouch", "lantern", "rope", "generic")


def guess_item_kind(name: str) -> str:
    n = name.lower()
    for words, kind in ((("scroll", "map", "letter", "page", "book", "spell"), "scroll"),
                        (("key",), "key"),
                        (("potion", "draught", "elixir", "flask", "vial", "tonic"), "potion"),
                        (("sword", "dagger", "blade", "knife", "axe", "spear"), "sword"),
                        (("gold", "coin", "pouch", "purse", "bag", "silver"), "pouch"),
                        (("lantern", "lamp", "torch", "candle"), "lantern"),
                        (("rope", "cord", "chain"), "rope")):
        if any(w in n for w in words):
            return kind
    return "generic"


def item_icon(kind: str, label: str = "", size: int = 128) -> QImage:
    """A small ink-sketch item icon (JPG-ready) on aged paper inside a square ink slot."""
    rnd = random.Random(kind + label)
    img = QImage(size, size, QImage.Format_RGB32)
    img.fill(SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    _paper(p, size, size, rnd)
    s = size / 128.0
    p.scale(s, s)
    pen = QPen(INK, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    light = QColor(248, 240, 220)
    p.setPen(pen)
    box = QRectF(14, 10, 100, 92)
    if kind == "scroll":
        body = QPainterPath()
        body.addRect(QRectF(30, 26, 66, 62))
        p.setBrush(light)
        p.drawPath(body)
        for x in (24, 92):
            p.drawRoundedRect(QRectF(x, 20, 12, 74), 6, 6)
        p.setPen(QPen(INK, 1.2))
        for i in range(6):
            y = 36 + i * 8
            p.drawLine(QPointF(40, y), QPointF(86 - rnd.uniform(0, 14), y))
        p.setBrush(QColor("#8e1b1b"))
        p.setPen(QPen(INK, 1.4))
        p.drawEllipse(QPointF(64, 86), 7, 7)
    elif kind == "key":
        p.setBrush(light)
        p.drawEllipse(QPointF(36, 56), 18, 18)
        p.drawEllipse(QPointF(36, 56), 7, 7)
        p.drawRect(QRectF(52, 52, 52, 8))
        p.drawRect(QRectF(84, 60, 7, 14))
        p.drawRect(QRectF(96, 60, 7, 10))
        hp = QPainterPath()
        hp.addEllipse(QPointF(36, 56), 18, 18)
        _hatch(p, hp, QRectF(18, 38, 36, 36), rnd, 5, 45, 0.8, 140)
    elif kind == "potion":
        path = _vessel_path("bottle", QRectF(34, 12, 60, 84))
        p.setBrush(light)
        p.drawPath(path)
        liquid = QPainterPath()
        liquid.addRect(QRectF(0, 60, 128, 60))
        liquid = liquid.intersected(path)
        p.setBrush(QColor(128, 32, 32, 200))
        p.setPen(Qt.NoPen)
        p.drawPath(liquid)
        _hatch(p, liquid, box, rnd, 4, 60, 0.8, 150)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(QColor(140, 100, 60))
        p.drawRect(QRectF(55, 8, 18, 10))
    elif kind == "sword":
        p.save()
        p.translate(64, 56)
        p.rotate(-45)
        blade = QPainterPath()
        blade.moveTo(-6, -8)
        blade.lineTo(-6, -58)
        blade.lineTo(0, -68)
        blade.lineTo(6, -58)
        blade.lineTo(6, -8)
        blade.closeSubpath()
        p.setBrush(light)
        p.drawPath(blade)
        p.drawLine(QPointF(0, -10), QPointF(0, -60))
        p.setBrush(INK)
        p.drawRect(QRectF(-20, -10, 40, 7))
        p.setBrush(QColor(110, 70, 35))
        p.drawRect(QRectF(-4, -3, 8, 26))
        p.setBrush(INK)
        p.drawEllipse(QPointF(0, 27), 6, 6)
        p.restore()
    elif kind == "pouch":
        bag = QPainterPath()
        bag.moveTo(48, 36)
        bag.cubicTo(18, 54, 20, 100, 64, 100)
        bag.cubicTo(108, 100, 110, 54, 80, 36)
        bag.closeSubpath()
        p.setBrush(QColor(196, 160, 110))
        p.drawPath(bag)
        _hatch(p, bag, box, rnd, 5, 70, 0.8, 140)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(bag)
        top = QPainterPath()
        top.moveTo(48, 36)
        top.cubicTo(40, 18, 88, 18, 80, 36)
        p.setBrush(QColor(196, 160, 110))
        p.drawPath(top)
        p.drawLine(QPointF(46, 38), QPointF(82, 38))
        p.setBrush(QColor(222, 184, 70))
        p.setPen(QPen(INK, 1.6))
        for cx_, cy_ in ((88, 96), (100, 90), (94, 84)):
            p.drawEllipse(QPointF(cx_, cy_), 8, 4)
    elif kind == "lantern":
        p.setBrush(light)
        p.drawRect(QRectF(44, 34, 40, 54))
        p.setBrush(QColor(240, 196, 90, 200))
        p.drawEllipse(QPointF(64, 62), 9, 14)
        p.setBrush(INK)
        p.drawRect(QRectF(40, 28, 48, 8))
        p.drawRect(QRectF(40, 86, 48, 8))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(50, 10, 28, 26), 0, 180 * 16)
        for x in (52, 76):
            p.drawLine(QPointF(x, 36), QPointF(x, 86))
    elif kind == "rope":
        p.setBrush(Qt.NoBrush)
        for i, r_ in enumerate((40, 32, 24)):
            p.drawEllipse(QPointF(64, 58), r_, r_ * 0.8)
        p.setPen(QPen(INK, 1))
        for i in range(24):
            a_ = i * math.pi / 12
            p.drawLine(QPointF(64 + math.cos(a_) * 24, 58 + math.sin(a_) * 19),
                       QPointF(64 + math.cos(a_ + 0.15) * 40, 58 + math.sin(a_ + 0.15) * 32))
        p.setPen(pen)
        p.drawLine(QPointF(98, 74), QPointF(110, 100))
    else:  # generic: a small iron-bound chest
        p.setBrush(QColor(170, 120, 70))
        p.drawRect(QRectF(24, 46, 80, 50))
        lid = QPainterPath()
        lid.moveTo(24, 46)
        lid.cubicTo(24, 20, 104, 20, 104, 46)
        lid.closeSubpath()
        p.drawPath(lid)
        _hatch(p, lid, box, rnd, 5, 20, 0.8, 140)
        p.setBrush(INK)
        for x in (36, 88):
            p.drawRect(QRectF(x - 3, 30, 6, 66))
        p.setBrush(QColor(222, 184, 70))
        p.drawRect(QRectF(58, 50, 12, 14))
    p.resetTransform()
    if label:
        p.setPen(INK)
        p.setFont(theme.font(theme.BODY_SC, 9.5 * s))
        fm = QFontMetricsF(p.font())
        p.drawText(QRectF(2, size - 20 * s, size - 4, 18 * s), Qt.AlignCenter,
                   fm.elidedText(label, Qt.ElideRight, int(size - 10)))
    theme.ink_frame(p, QRectF(2 * s, 2 * s, size - 4 * s, size - 4 * s), INK, False, 1.6 * s)
    p.end()
    return img


def item_placeholder(advobj, item: dict, kind: str | None = None) -> str:
    kind = kind or guess_item_kind(item["name"])
    return _write(advobj, "item-" + item["name"], item_icon(kind, item["name"]), 90)
