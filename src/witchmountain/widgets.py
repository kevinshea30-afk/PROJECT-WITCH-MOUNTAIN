"""Shared widgets: paper backgrounds, ink-framed pictures, the Adventure Sheet, dice."""
from __future__ import annotations

import math
import os
import random
import time
from collections import OrderedDict

from PyQt5.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolTip, QVBoxLayout, QWidget

from . import model, settings, theme

# ----------------------------------------------------------------------------- picture cache

_pix_cache: "OrderedDict[tuple, QPixmap]" = OrderedDict()
_PIX_MAX = 80


def load_pixmap(path: str, w: int = 0, h: int = 0, fit: bool = True) -> QPixmap | None:
    """Load (and cache) a picture, scaled to fit w x h if given."""
    if not path or not os.path.isfile(path):
        return None
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    smooth = settings.effective("smooth_images")
    key = (path, mt, int(w), int(h), fit, smooth)
    pm = _pix_cache.get(key)
    if pm is not None:
        _pix_cache.move_to_end(key)
        return pm
    img = QImage(path)
    if img.isNull():
        return None
    if w > 0 and h > 0:
        mode = Qt.SmoothTransformation if smooth else Qt.FastTransformation
        img = img.scaled(int(w), int(h), Qt.KeepAspectRatio if fit else Qt.KeepAspectRatioByExpanding, mode)
    pm = QPixmap.fromImage(img)
    _pix_cache[key] = pm
    while len(_pix_cache) > _PIX_MAX:
        _pix_cache.popitem(last=False)
    return pm


def clear_pixmap_cache() -> None:
    _pix_cache.clear()


# ----------------------------------------------------------------------------- paper

class PaperWidget(QWidget):
    """A widget whose background is aged paper, optionally inside an ornate ink border."""

    def __init__(self, parent=None, border: bool = True, margin: int = 10):
        super().__init__(parent)
        self.adv: dict | None = None
        self.border = border
        self.margin = margin
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)

    def set_adventure(self, adv: dict | None) -> None:
        self.adv = adv
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        theme.paint_paper(p, QRectF(self.rect()), self.adv)
        if self.border:
            m = self.margin
            theme.ink_frame(p, QRectF(m, m, self.width() - 2 * m - 1, self.height() - 2 * m - 1),
                            theme.colors(self.adv)["ink"], True, 2.4)
        p.end()


class FramedImage(QWidget):
    """A picture drawn inside a black-ink frame, scaled to the widget's width (keeps aspect)."""
    clicked = pyqtSignal()

    def __init__(self, parent=None, aspect: float = 0.625, max_h: int = 460):
        super().__init__(parent)
        self.path = ""
        self.aspect = aspect          # used before a picture loads (height / width)
        self.max_h = max_h
        self.ink = QColor("#231709")
        sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def set_image(self, path: str, ink: QColor | None = None) -> None:
        self.path = path or ""
        if ink is not None:
            self.ink = ink
        img_size = QImage(self.path).size() if self.path else QSize()
        if img_size.isValid() and img_size.width() > 0:
            self.aspect = img_size.height() / img_size.width()
        self.updateGeometry()
        self.update()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return int(min(self.max_h, (w - 24) * self.aspect + 24))

    def sizeHint(self):
        return QSize(500, self.heightForWidth(500))

    def minimumSizeHint(self):
        return QSize(120, 80)

    def mousePressEvent(self, ev):
        self.clicked.emit()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        h = self.height()
        iw = min(self.width() - 24, (h - 24) / max(0.05, self.aspect))
        r = QRectF((self.width() - iw - 24) / 2 + 12, 12, iw, h - 24)
        pm = load_pixmap(self.path, int(r.width() * self.devicePixelRatioF()), int(r.height() * self.devicePixelRatioF()))
        if pm is not None:
            pm.setDevicePixelRatio(self.devicePixelRatioF())
            sz = QSize(int(pm.width() / pm.devicePixelRatio()), int(pm.height() / pm.devicePixelRatio()))
            tr = QRectF(r.center().x() - sz.width() / 2, r.center().y() - sz.height() / 2, sz.width(), sz.height())
            p.drawPixmap(tr.toRect(), pm)
            r = tr
        else:
            p.fillRect(r, QColor(0, 0, 0, 18))
            p.setPen(self.ink)
            p.setFont(theme.font(theme.BODY_SC, 12))
            p.drawText(r, Qt.AlignCenter, "(no picture)")
        theme.ink_frame(p, r.adjusted(-8, -8, 8, 8), self.ink, True, 2.2)
        p.end()


class ChoiceButton(QLabel):
    """A gamebook choice: 'If you wish to ..., turn to 213.' Click it (or press its number)."""
    activated = pyqtSignal(int)

    def __init__(self, index: int, html: str, ok: bool, reason: str, accent: QColor, ink: QColor, pt: float):
        super().__init__()
        self.index = index
        self.ok = ok
        self.setWordWrap(True)
        self.setTextFormat(Qt.RichText)
        self.setFocusPolicy(Qt.StrongFocus if ok else Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor if ok else Qt.ForbiddenCursor)
        self.setAccessibleName("Choice %d" % (index + 1))
        fam = theme.BODY
        body = html
        if not ok:
            body = "<span style='color:rgba(%d,%d,%d,0.45)'>%s</span><br><i style='font-size:%.0fpt;color:%s'>%s</i>" % (
                ink.red(), ink.green(), ink.blue(), html, pt * 0.78, accent.darker(110).name(),
                "&#128274; " + reason)
            self.setToolTip(reason)
        self.setText(body)
        self._accent = accent
        self._ink = ink
        self.setStyleSheet(self._css(False, fam, pt))
        self.setMinimumHeight(30)

    def _css(self, hover: bool, fam: str, pt: float) -> str:
        a = self._accent
        bg = "rgba(%d,%d,%d,%d)" % (a.red(), a.green(), a.blue(), 38 if hover else 0)
        border = "rgba(%d,%d,%d,%d)" % (a.red(), a.green(), a.blue(), 200 if hover else 0)
        col = self._ink.name()
        return ("QLabel { font-family: '%s'; font-size: %.1fpt; color: %s; background: %s; padding: 6px 10px 6px 14px;"
                " border-left: 3px solid %s; }" % (fam, pt, col, bg, border))

    def enterEvent(self, ev):
        if self.ok:
            self.setStyleSheet(self._css(True, theme.BODY, self._pt()))

    def leaveEvent(self, ev):
        if not self.hasFocus():
            self.setStyleSheet(self._css(False, theme.BODY, self._pt()))

    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        self.setStyleSheet(self._css(True, theme.BODY, self._pt()))

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self.setStyleSheet(self._css(False, theme.BODY, self._pt()))

    def _pt(self) -> float:
        return float(settings.get("text_pt"))

    def mouseReleaseEvent(self, ev):
        if self.ok and ev.button() == Qt.LeftButton and self.rect().contains(ev.pos()):
            self.activated.emit(self.index)

    def keyPressEvent(self, ev):
        if self.ok and ev.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.activated.emit(self.index)
        else:
            super().keyPressEvent(ev)


# ----------------------------------------------------------------------------- the Adventure Sheet

class AdventureSheet(QWidget):
    """The protagonist's sheet, drawn like the printed Adventure Sheet of an '80s gamebook.

    Shows the portrait, name, bio, the 3 stats (with icons), the 3 meters (with level icons,
    pips and numbers), gold and equipment. Values come from a GameState, or from the adventure's
    starting values when previewing in the editor.
    """
    portrait_clicked = pyqtSignal()
    item_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.adv: dict | None = None
        self.resolve = lambda rel: ""        # rel path -> absolute file
        self.state = None
        self.compact = False
        self._values: dict = {}
        self._flash: dict = {}               # id -> (t0, delta)
        self._fade: dict = {}                # meter id -> (t0, old_icon_path)
        self._float: list = []               # (t0, text, id, delta)
        self._new_items: dict = {}           # item id -> t0 (pulse when gained)
        self.setMouseTracking(True)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setMinimumWidth(230)

    # ------------------------------------------------------------------ data
    def set_adventure(self, adv: dict | None, resolve) -> None:
        self.adv = adv
        self.resolve = resolve
        self.state = None
        self._values = self._current()
        self._flash.clear()
        self._fade.clear()
        self._float.clear()
        self.updateGeometry()
        self.update()

    def set_state(self, state, animate: bool = True) -> None:
        old = self._values
        self.state = state
        new = self._current()
        self._values = new
        if animate and settings.effective("animations") and old:
            now = time.time()
            for k, v in new.items():
                if k in old and isinstance(v, int) and v != old[k]:
                    self._flash[k] = (now, v - old[k])
                    m = model.attr_by_id(self.adv, k) if self.adv else None
                    if m and "level_icons" in m:
                        oi = self.resolve(model.level_icon(m, old[k]))
                        ni = self.resolve(model.level_icon(m, v))
                        if oi != ni and settings.effective("crossfade"):
                            self._fade[k] = (now, oi)
                    name = m["name"] if m else (self.adv["rules"]["gold_name"] if k == "gold" else k)
                    self._float.append((now, "%+d %s" % (v - old[k], name), k, v - old[k]))
            oi, ni = old.get("_items", []), new.get("_items", [])
            for iid in set(ni):
                if ni.count(iid) > oi.count(iid):
                    self._new_items[iid] = now
            if self._flash or self._new_items:
                self._timer.start()
        self.updateGeometry()
        self.update()

    def _current(self) -> dict:
        if not self.adv:
            return {}
        ch = self.adv["character"]
        if self.state is not None:
            d = dict(self.state.stats)
            d.update(self.state.meters)
            d["gold"] = self.state.gold
            d["_items"] = list(self.state.items)
        else:
            d = {s["id"]: s["value"] for s in ch["stats"]}
            d.update({m["id"]: m["start"] for m in ch["meters"]})
            d["gold"] = self.adv["rules"]["gold_start"]
            d["_items"] = list(ch["starting_items"])
        return d

    def _tick(self):
        now = time.time()
        self._flash = {k: v for k, v in self._flash.items() if now - v[0] < 1.4}
        self._fade = {k: v for k, v in self._fade.items() if now - v[0] < 0.45}
        self._float = [f for f in self._float if now - f[0] < 1.6]
        self._new_items = {k: v for k, v in self._new_items.items() if now - v < 1.6}
        if not self._flash and not self._fade and not self._float and not self._new_items:
            self._timer.stop()
        self.update()

    # ------------------------------------------------------------------ layout
    def set_compact(self, compact: bool) -> None:
        if compact != self.compact:
            self.compact = compact
            self.updateGeometry()
            self.update()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return int(self._layout(w)["height"])

    def sizeHint(self):
        return QSize(380, self.heightForWidth(380))

    def _item_lines(self, w: float, f) -> list:
        names = [model.item_name(self.adv, i) for i in self._values.get("_items", [])]
        if not names:
            return ["(nothing yet)"]
        fm = QFontMetricsF(f)
        lines = []
        for n in names:
            t = "\u2022 " + n
            while fm.horizontalAdvance(t) > w and len(t) > 4:
                cut = len(t)
                while cut > 4 and fm.horizontalAdvance(t[:cut]) > w:
                    cut -= 1
                lines.append(t[:cut])
                t = "   " + t[cut:]
            lines.append(t)
        return lines

    def _bio_lines(self, w: float, f, max_lines: int) -> list:
        bio = (self.adv["character"]["bio"] or "").strip()
        if not bio:
            return []
        fm = QFontMetricsF(f)
        words = bio.split()
        lines, cur = [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if fm.horizontalAdvance(t) <= w:
                cur = t
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = fm.elidedText(lines[-1] + " \u2026", Qt.ElideRight, int(w))
        return lines

    def _fonts(self):
        s = 0.86 if self.compact else 1.0
        return {"title": theme.font(theme.heading_family(self.adv), 21 * s),
                "label": theme.font(theme.BODY_SC, 11 * s),
                "name": theme.font(theme.BODY_SC, 16 * s),
                "big": theme.font(theme.NUMERAL, 24 * s, bold=True),
                "num": theme.font(theme.NUMERAL, 13 * s, bold=True),
                "small": theme.font(theme.BODY, 10.5 * s, italic=True),
                "body": theme.font(theme.BODY, 11.5 * s)}

    def _layout(self, w: float) -> dict:
        L: dict = {}
        if not self.adv:
            L["height"] = 100
            return L
        f = self._fonts()
        pad = 14
        x0, inner = pad, w - 2 * pad
        y = pad + 6
        L["title"] = QRectF(x0, y, inner, 34 if not self.compact else 28)
        y += L["title"].height() + 6
        if self.compact:
            ph = 92
            L["portrait"] = QRectF(x0 + 6, y, ph * 0.75, ph)
            L["name"] = QRectF(x0 + ph * 0.75 + 18, y, inner - ph * 0.75 - 24, 26)
            bl = self._bio_lines(inner - ph * 0.75 - 24, f["small"], 3)
            L["bio"] = (QRectF(x0 + ph * 0.75 + 18, y + 28, inner - ph * 0.75 - 24, ph - 28), bl)
            y += ph + 10
        else:
            pw = min(inner - 40, 250)
            ph = pw * 4 / 3
            L["portrait"] = QRectF(x0 + (inner - pw) / 2, y, pw, ph)
            y += ph + 8
            L["name"] = QRectF(x0, y, inner, 26)
            y += 28
            bl = self._bio_lines(inner - 20, f["small"], 4)
            lh = QFontMetricsF(f["small"]).height()
            L["bio"] = (QRectF(x0 + 10, y, inner - 20, lh * len(bl)), bl)
            y += lh * len(bl) + (8 if bl else 0)
        # stats: three boxes in a row
        bw = (inner - 12) / 3
        bh = 92 if not self.compact else 74
        L["stats"] = [QRectF(x0 + i * (bw + 6), y, bw, bh) for i in range(3)]
        y += bh + 10
        # meters: one framed row each
        mh = 62 if not self.compact else 48
        L["meters"] = [QRectF(x0, y + i * (mh + 6), inner, mh) for i in range(3)]
        y += 3 * (mh + 6) + 4
        # gold + equipment grid
        if self.adv["rules"]["gold_enabled"]:
            L["gold"] = QRectF(x0, y, inner, 36 if not self.compact else 30)
            y += L["gold"].height() + 8
        held = list(dict.fromkeys(self._values.get("_items", [])))
        slot = 50 if not self.compact else 40
        gap = 6
        cols = max(3, int((inner - 20 + gap) // (slot + gap)))
        rows = max(2, -(-len(held) // cols))
        gw = cols * slot + (cols - 1) * gap
        gx = x0 + (inner - gw) / 2
        gy = y + 30
        slots = []
        for k in range(cols * rows):
            r = QRectF(gx + (k % cols) * (slot + gap), gy + (k // cols) * (slot + gap), slot, slot)
            slots.append((r, held[k] if k < len(held) else ""))
        eh = 30 + rows * (slot + gap) + 6
        L["items"] = (QRectF(x0, y, inner, eh), slots)
        y += eh + pad + 6
        L["height"] = y
        return L

    # ------------------------------------------------------------------ painting
    def _box(self, p: QPainter, r: QRectF, ink: QColor, fill: QColor | None = None) -> None:
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(r, 7, 7)
        p.fillPath(path, fill if fill is not None else QColor(255, 250, 236, 110))
        p.setPen(QPen(ink, 2.0))
        p.drawPath(path)
        inner = QPainterPath()
        inner.addRoundedRect(r.adjusted(3.5, 3.5, -3.5, -3.5), 5, 5)
        p.setPen(QPen(ink, 0.8))
        p.drawPath(inner)
        p.restore()

    def _flash_colour(self, key: str):
        fl = self._flash.get(key)
        if not fl:
            return None
        t = time.time() - fl[0]
        a = max(0.0, 1.0 - t / 1.4)
        a *= 0.6 + 0.4 * abs(math.sin(t * 9))
        c = QColor("#2e7d32") if fl[1] > 0 else QColor("#b71c1c")
        c.setAlpha(int(110 * a))
        return c

    def _icon(self, p: QPainter, rel_or_path: str, r: QRectF, opacity: float = 1.0) -> None:
        path = self.resolve(rel_or_path) if rel_or_path and not os.path.isabs(rel_or_path) else rel_or_path
        dpr = self.devicePixelRatioF()
        pm = load_pixmap(path, int(r.width() * dpr), int(r.height() * dpr))
        if pm is None:
            return
        pm.setDevicePixelRatio(dpr)
        w, h = pm.width() / dpr, pm.height() / dpr
        p.save()
        p.setOpacity(opacity)
        p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h).toRect(), pm)
        p.restore()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        theme.paint_paper(p, QRectF(self.rect()), self.adv)
        if not self.adv:
            p.end()
            return
        c = theme.colors(self.adv)
        ink, accent = c["ink"], c["accent"]
        f = self._fonts()
        L = self._layout(self.width())
        theme.ink_frame(p, QRectF(4, 4, self.width() - 9, self.height() - 9), ink, True, 2.2)
        p.setPen(ink)
        p.setFont(f["title"])
        p.drawText(L["title"], Qt.AlignCenter, "Adventure Sheet")
        theme.rule_ornament(p, self.width() / 2, L["title"].bottom() + 1, min(220, self.width() * 0.6), ink)
        ch = self.adv["character"]
        # portrait
        pr = L["portrait"]
        self._icon(p, ch["portrait"], pr.adjusted(4, 4, -4, -4))
        p.setPen(QPen(ink, 2.4))
        p.setBrush(Qt.NoBrush)
        p.drawRect(pr)
        p.setPen(QPen(ink, 0.8))
        p.drawRect(pr.adjusted(-4, -4, 4, 4))
        # name + bio
        p.setPen(ink)
        p.setFont(f["name"])
        p.drawText(L["name"], (Qt.AlignLeft if self.compact else Qt.AlignHCenter) | Qt.AlignVCenter,
                   QFontMetricsF(f["name"]).elidedText(ch["name"] or "Nameless", Qt.ElideRight, int(L["name"].width())))
        br, bl = L["bio"]
        if bl:
            p.setFont(f["small"])
            lh = QFontMetricsF(f["small"]).height()
            for i, line in enumerate(bl):
                p.drawText(QRectF(br.left(), br.top() + i * lh, br.width(), lh),
                           (Qt.AlignLeft if self.compact else Qt.AlignHCenter), line)
        # stats
        for s, r in zip(ch["stats"], L["stats"]):
            self._box(p, r, ink, self._flash_colour(s["id"]))
            isz = 30 if not self.compact else 22
            self._icon(p, s["icon"], QRectF(r.center().x() - isz / 2, r.top() + 7, isz, isz))
            p.setPen(ink)
            p.setFont(f["label"])
            lr = QRectF(r.left() + 4, r.top() + 8 + isz, r.width() - 8, 18)
            p.drawText(lr, Qt.AlignCenter, QFontMetricsF(f["label"]).elidedText(s["name"], Qt.ElideRight, int(lr.width())))
            p.setFont(f["big"])
            p.drawText(QRectF(r.left(), lr.bottom() - 2, r.width(), r.bottom() - lr.bottom()), Qt.AlignCenter,
                       str(self._values.get(s["id"], s["value"])))
        # meters
        for m, r in zip(ch["meters"], L["meters"]):
            v = self._values.get(m["id"], m["start"])
            self._box(p, r, ink, self._flash_colour(m["id"]))
            isz = r.height() - 10
            ir = QRectF(r.left() + 6, r.top() + 5, isz, isz)
            cur = model.level_icon(m, v)
            fade = self._fade.get(m["id"])
            if fade:
                t = min(1.0, (time.time() - fade[0]) / 0.45)
                self._icon(p, fade[1], ir, 1.0 - t)
                self._icon(p, cur, ir, t)
            else:
                self._icon(p, cur, ir)
            tx = ir.right() + 8
            p.setPen(ink)
            p.setFont(f["label"])
            p.drawText(QRectF(tx, r.top() + 5, r.right() - tx - 70, 18), Qt.AlignLeft | Qt.AlignVCenter,
                       QFontMetricsF(f["label"]).elidedText(m["name"] + ("  \u2620" if any(
                           r["action"] == model.END_PREFIX + "death" for r in m["rules"]) else ""),
                                                            Qt.ElideRight, int(r.right() - tx - 70)))
            p.setFont(f["num"])
            p.drawText(QRectF(r.right() - 72, r.top() + 4, 64, 20), Qt.AlignRight | Qt.AlignVCenter,
                       "%d / %d" % (v, m["max"]))
            # pips
            span = m["max"] - m["min"]
            pr_ = QRectF(tx, r.top() + 26, r.right() - tx - 10, r.height() - 33)
            if span > 0:
                n = min(span, 20)
                gap = 3
                pw = (pr_.width() - gap * (n - 1)) / n
                filled = round((v - m["min"]) * n / span)
                ph_ = min(pr_.height(), 16)
                for i in range(n):
                    rr = QRectF(pr_.left() + i * (pw + gap), pr_.top() + (pr_.height() - ph_) / 2, pw, ph_)
                    p.setPen(QPen(ink, 1.1))
                    p.setBrush(accent if i < filled else Qt.NoBrush)
                    p.drawRect(rr)
                p.setBrush(Qt.NoBrush)
        # gold
        if "gold" in L:
            r = L["gold"]
            self._box(p, r, ink, self._flash_colour("gold"))
            p.setPen(ink)
            p.setFont(f["label"])
            p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, self.adv["rules"]["gold_name"])
            p.setFont(f["num"])
            p.drawText(r.adjusted(0, 0, -14, 0), Qt.AlignRight | Qt.AlignVCenter, str(self._values.get("gold", 0)))
        # equipment: a grid of slots, each showing the item's icon (hover for name + description)
        r, slots = L["items"]
        self._box(p, r, ink)
        p.setPen(ink)
        p.setFont(f["label"])
        n_items = len(self._values.get("_items", []))
        p.drawText(QRectF(r.left() + 12, r.top() + 6, r.width() - 24, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   self.adv["rules"]["items_label"] + ("  (%d)" % n_items if n_items else ""))
        items_all = self._values.get("_items", [])
        now = time.time()
        for sr, iid in slots:
            p.setPen(QPen(ink, 1.0, Qt.DashLine if not iid else Qt.SolidLine))
            p.setBrush(QColor(255, 250, 236, 90) if not iid else QColor(255, 250, 236, 200))
            p.drawRect(sr)
            p.setBrush(Qt.NoBrush)
            if not iid:
                continue
            it = model.item_by_id(self.adv, iid)
            t_new = self._new_items.get(iid)
            rr = sr.adjusted(3, 3, -3, -3)
            if t_new is not None:
                t = now - t_new
                grow = 1 + 0.25 * math.sin(min(1.0, t / 0.6) * math.pi)
                c = QColor(accent)
                c.setAlpha(int(140 * max(0.0, 1 - t / 1.6)))
                p.setPen(QPen(c, 4))
                p.drawRect(sr.adjusted(-2, -2, 2, 2))
                d = rr.width() * (grow - 1) / 2
                rr = rr.adjusted(-d, -d, d, d)
            if it and it["icon"]:
                self._icon(p, it["icon"], rr)
            else:
                p.setPen(ink)
                p.setFont(f["small"])
                p.drawText(rr, Qt.AlignCenter | Qt.TextWordWrap, it["name"] if it else "?")
            cnt = items_all.count(iid)
            if cnt > 1:
                br_ = QRectF(sr.right() - 18, sr.bottom() - 15, 18, 15)
                p.setPen(Qt.NoPen)
                p.setBrush(ink)
                p.drawRect(br_)
                p.setPen(QColor("#fff4dc"))
                p.setFont(theme.font(theme.NUMERAL, 8.5, bold=True))
                p.drawText(br_, Qt.AlignCenter, str(cnt))
                p.setBrush(Qt.NoBrush)
        # floating "+1 Magic" notes
        now = time.time()
        rows = {m["id"]: rr for m, rr in zip(ch["meters"], L["meters"])}
        rows.update({s["id"]: rr for s, rr in zip(ch["stats"], L["stats"])})
        if "gold" in L:
            rows["gold"] = L["gold"]
        p.setFont(theme.font(theme.NUMERAL, 12, bold=True))
        for t0, text, key, delta in self._float:
            rr = rows.get(key)
            if rr is None:
                continue
            t = now - t0
            col = QColor("#1b5e20") if delta > 0 else QColor("#8e0000")
            col.setAlpha(int(255 * max(0.0, 1 - t / 1.6)))
            p.setPen(col)
            p.drawText(QRectF(rr.left(), rr.top() - 4 - t * 14, rr.width() - 8, 18), Qt.AlignRight, text)
        p.end()

    def _slot_at(self, pos) -> str:
        L = self._layout(self.width())
        if "items" not in L:
            return ""
        for sr, iid in L["items"][1]:
            if iid and sr.contains(QPointF(pos)):
                return iid
        return ""

    def event(self, ev):
        if ev.type() == QEvent.ToolTip and self.adv:
            iid = self._slot_at(ev.pos())
            if iid:
                it = model.item_by_id(self.adv, iid)
                cnt = self._values.get("_items", []).count(iid)
                QToolTip.showText(ev.globalPos(), "<b>%s</b>%s<br>%s<br><i>Click for details</i>" % (
                    it["name"], " \u00d7%d" % cnt if cnt > 1 else "", it["description"] or ""), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(ev)

    def mouseMoveEvent(self, ev):
        self.setCursor(Qt.PointingHandCursor if self._slot_at(ev.pos()) else Qt.ArrowCursor)

    def mousePressEvent(self, ev):
        L = self._layout(self.width())
        if "portrait" in L and L["portrait"].contains(QPointF(ev.pos())):
            self.portrait_clicked.emit()
            return
        iid = self._slot_at(ev.pos())
        if iid:
            self.item_clicked.emit(iid)


# ----------------------------------------------------------------------------- dice

class DiceFace(QWidget):
    def __init__(self, sides: int, parent=None):
        super().__init__(parent)
        self.sides = sides
        self.value = 1
        self.angle = 0.0
        self.offset = QPointF(0, 0)
        self.setFixedSize(96, 96)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.translate(48 + self.offset.x(), 48 + self.offset.y())
        p.rotate(self.angle)
        r = QRectF(-34, -34, 68, 68)
        p.setPen(QPen(QColor("#1a1006"), 3))
        p.setBrush(QColor("#fbf5e6"))
        p.drawRoundedRect(r, 11, 11)
        p.setPen(QPen(QColor("#1a1006"), 1))
        p.drawRoundedRect(r.adjusted(4, 4, -4, -4), 8, 8)
        p.setBrush(QColor("#1a1006"))
        p.setPen(Qt.NoPen)
        if self.sides == 6:
            pos = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
                   4: [(-1, -1), (1, -1), (-1, 1), (1, 1)], 5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
                   6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}[self.value]
            for x, y in pos:
                p.drawEllipse(QPointF(x * 16, y * 16), 6, 6)
        else:
            p.setPen(QColor("#1a1006"))
            p.setFont(theme.font(theme.NUMERAL, 24, bold=True))
            p.drawText(r, Qt.AlignCenter, str(self.value))
        p.end()


class DiceDialog(QDialog):
    """Rolls dice on screen (a short tumble), then shows the result of a test."""

    def __init__(self, adv: dict, test: dict, success_section: str, failure_section: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(adv["rules"]["test_label"].replace("{stat}", test["attr_name"]))
        self.setModal(True)
        self.adv = adv
        self.test = test
        c = theme.colors(adv)
        self.paper = PaperWidget(self, True, 6)
        self.paper.set_adventure(adv)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.paper)
        v = QVBoxLayout(self.paper)
        v.setContentsMargins(34, 28, 34, 26)
        title = QLabel(adv["rules"]["test_label"].replace("{stat}", test["attr_name"]))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-family:'%s'; font-size:24pt; color:%s; background:transparent;"
                            % (theme.heading_family(adv), c["ink"].name()))
        v.addWidget(title)
        rule = self._rule_text()
        sub = QLabel(rule)
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("font-family:'%s'; font-size:12pt; font-style:italic; color:%s; background:transparent;"
                          % (theme.BODY, c["ink"].name()))
        v.addWidget(sub)
        row = QHBoxLayout()
        row.addStretch(1)
        self.dice = [DiceFace(adv["rules"]["dice_sides"]) for _ in test["dice"]]
        for d in self.dice:
            row.addWidget(d)
        row.addStretch(1)
        v.addLayout(row)
        self.result = QLabel(" ")
        self.result.setAlignment(Qt.AlignCenter)
        self.result.setWordWrap(True)
        self.result.setTextFormat(Qt.RichText)
        self.result.setStyleSheet("font-family:'%s'; font-size:14pt; color:%s; background:transparent;"
                                  % (theme.BODY, c["ink"].name()))
        v.addWidget(self.result)
        self.btn = QPushButton("Turn to %s" % (success_section if test["success"] else failure_section))
        self.btn.setStyleSheet("QPushButton { font-family:'%s'; font-size:13pt; padding:6px 22px; color:#fff4dc;"
                               " background:%s; border:2px solid %s; border-radius:3px; }"
                               % (theme.BODY_SC, c["accent"].name(), c["ink"].name()))
        self.btn.clicked.connect(self.accept)
        self.btn.setEnabled(False)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(self.btn)
        hb.addStretch(1)
        v.addLayout(hb)
        self.resize(520, 380)
        self._rnd = random.Random()
        self._t0 = 0.0
        self._dur = max(0, settings.get("dice_ms")) / 1000.0 if settings.effective("animations") else 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tumble)

    def _rule_text(self) -> str:
        t = self.test
        n = len(t["dice"])
        sides = self.adv["rules"]["dice_sides"]
        mod = (" %+d" % t["modifier"]) if t["modifier"] else ""
        if t["mode"] == "roll_under":
            return "Roll %d dice (d%d). If the total is equal to or less than your %s (%d%s), you succeed." % (
                n, sides, t["attr_name"], t["value"], mod)
        return "Roll %d dice (d%d) and add your %s (%d%s). Reach %d or more to succeed." % (
            n, sides, t["attr_name"], t["value"], mod, t["difficulty"])

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._dur > 0:
            self._t0 = time.time()
            self._timer.start()
        else:
            QTimer.singleShot(0, self._finish)

    def _tumble(self):
        t = time.time() - self._t0
        if t >= self._dur:
            self._timer.stop()
            self._finish()
            return
        k = 1 - t / self._dur
        for d in self.dice:
            d.value = self._rnd.randint(1, d.sides)
            d.angle = self._rnd.uniform(-40, 40) * k
            d.offset = QPointF(self._rnd.uniform(-8, 8) * k, self._rnd.uniform(-8, 8) * k)
            d.update()

    def _finish(self):
        t = self.test
        for d, val in zip(self.dice, t["dice"]):
            d.value, d.angle, d.offset = val, 0.0, QPointF(0, 0)
            d.update()
        word = self.adv["rules"]["success_word"] if t["success"] else self.adv["rules"]["failure_word"]
        col = "#1b5e20" if t["success"] else "#8e0000"
        if t["mode"] == "roll_under":
            calc = "You rolled %s = <b>%d</b> against %s %d%s." % (
                " + ".join(map(str, t["dice"])), t["total"], t["attr_name"], t["value"] + t["modifier"],
                " (with %+d)" % t["modifier"] if t["modifier"] else "")
        else:
            calc = "You rolled %s = %d, plus %s %d%s = <b>%d</b> (needed %d)." % (
                " + ".join(map(str, t["dice"])), t["total"], t["attr_name"], t["value"],
                " %+d" % t["modifier"] if t["modifier"] else "", t["total"] + t["value"] + t["modifier"],
                t["difficulty"])
        self.result.setText("%s<br><span style='font-family:\"%s\"; font-size:22pt; color:%s'>%s</span>" % (
            calc, theme.BODY_SC, col, word))
        self.btn.setEnabled(True)
        self.btn.setFocus()


# ----------------------------------------------------------------------------- meter popups

class PopupOverlay(QWidget):
    """Big 'MAGIC FULL!' style popups over the page. Queued, auto-dismissing, click (or key) to dismiss.

    With animations off (low-spec) the popup is shown still, then disappears after its duration.
    """
    shown = pyqtSignal(dict)

    def __init__(self, parent):
        super().__init__(parent)
        self.queue: list = []
        self.cur: dict | None = None
        self.t0 = 0.0
        self.setVisible(False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click to dismiss")
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._end = QTimer(self)
        self._end.setSingleShot(True)
        self._end.timeout.connect(self.dismiss)

    def enqueue(self, item: dict) -> None:
        """item: {image: abs path, caption, anim, duration_ms, sound: abs path, ink, accent}"""
        if len(self.queue) >= 6:      # never let a pile-up grow without bound
            return
        self.queue.append(item)
        if self.cur is None:
            self._next()

    def clear(self) -> None:
        self.queue.clear()
        self._timer.stop()
        self._end.stop()
        self.cur = None
        self.hide()

    def _next(self) -> None:
        if not self.queue:
            self.cur = None
            self._timer.stop()
            self.hide()
            return
        self.cur = self.queue.pop(0)
        self.t0 = time.time()
        if self.parentWidget() is not None:
            self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.shown.emit(self.cur)
        self._end.start(int(self.cur.get("duration_ms", 2200)))
        if settings.effective("animations"):
            self._timer.start()
        self.update()

    def dismiss(self) -> None:
        self._end.stop()
        self._timer.stop()
        self.cur = None
        self._next()

    def mousePressEvent(self, ev):
        self.dismiss()

    def keyPressEvent(self, ev):
        self.dismiss()

    def _tick(self):
        self.update()

    def paintEvent(self, ev):
        if not self.cur:
            return
        animate = settings.effective("animations")
        t = time.time() - self.t0
        dur = self.cur.get("duration_ms", 2200) / 1000.0
        alpha = 1.0
        if animate:
            alpha = min(1.0, t / 0.18) * min(1.0, max(0.0, (dur - t) / 0.4))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor(20, 12, 4, int(120 * alpha)))
        cx, cy = self.width() / 2, self.height() / 2 - 20
        box_w, box_h = self.width() * 0.62, self.height() * 0.62
        scale, rot, dx = 1.0, 0.0, 0.0
        if animate:
            anim = self.cur.get("anim", "wobble")
            ease = 1 - (1 - min(1.0, t / 0.35)) ** 3
            if anim == "wobble":
                scale = 0.6 + 0.4 * ease
                rot = 9 * math.sin(t * 13) * math.exp(-t * 1.6)
            elif anim == "shake":
                scale = 0.85 + 0.15 * ease
                dx = 18 * math.sin(t * 42) * math.exp(-t * 2.5)
            elif anim == "pulse":
                scale = (0.7 + 0.3 * ease) * (1 + 0.07 * math.sin(t * 9))
            elif anim == "spin":
                e2 = 1 - (1 - min(1.0, t / 0.7)) ** 3
                scale = 0.15 + 0.85 * e2
                rot = -360 * (1 - e2)
        p.setOpacity(alpha)
        p.translate(cx + dx, cy)
        p.rotate(rot)
        p.scale(scale, scale)
        pm = load_pixmap(self.cur.get("image", ""), int(box_w), int(box_h))
        ink = self.cur.get("ink") or QColor("#231709")
        if pm is not None:
            r = QRectF(-pm.width() / 2, -pm.height() / 2, pm.width(), pm.height())
            p.drawPixmap(r.toRect(), pm)
            p.setPen(QPen(QColor(0, 0, 0, 160), 3))
            p.drawRect(r)
            bottom = r.bottom()
        else:
            r = QRectF(-box_w / 2, -box_h / 4, box_w, box_h / 2)
            theme.paint_paper(p, r, None)
            theme.ink_frame(p, r, ink, True, 3)
            bottom = r.bottom()
        cap = self.cur.get("caption", "")
        if cap:
            f = theme.font(theme.BLACKLETTER, max(18, min(44, self.width() / 26)))
            p.setFont(f)
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(cap) + 50
            band = QRectF(-tw / 2, bottom + 12, tw, fm.height() + 16)
            p.setPen(QPen(ink, 2.4))
            p.setBrush(QColor(246, 236, 212, 245))
            p.drawRoundedRect(band, 6, 6)
            p.setPen(ink)
            p.drawText(band, Qt.AlignCenter, cap)
        p.end()
