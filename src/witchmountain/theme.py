"""Fonts, colours and the aged-paper look."""
from __future__ import annotations

import os

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPainter, QPainterPath, QPalette, QPen, QPixmap

from . import settings
from .bundle import package_data_dir

BODY = "IM FELL English"
BODY_SC = "IM FELL English SC"
BLACKLETTER = "UnifrakturMaguntia"
NUMERAL = "Old Standard TT"
UI = "DejaVu Sans"

_loaded = False
_paper: QPixmap | None = None
_paper_cache: dict = {}


def load_fonts() -> list:
    """Register the bundled fonts. Returns the family names that loaded."""
    global _loaded
    fams = []
    d = os.path.join(package_data_dir(), "fonts")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".ttf"):
                fid = QFontDatabase.addApplicationFont(os.path.join(d, f))
                if fid >= 0:
                    fams += QFontDatabase.applicationFontFamilies(fid)
    _loaded = True
    return fams


def font(family: str, pt: float, bold: bool = False, italic: bool = False) -> QFont:
    f = QFont(family)
    f.setPointSizeF(pt)
    f.setBold(bold)
    f.setItalic(italic)
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


def heading_family(adv: dict | None) -> str:
    if adv and adv.get("theme", {}).get("heading_font") == "serif":
        return BODY_SC
    return BLACKLETTER


def colors(adv: dict | None) -> dict:
    th = (adv or {}).get("theme") or {}
    ink = QColor(th.get("ink", "#231709"))
    paper = QColor(th.get("paper", "#ead9b0"))
    accent = QColor(th.get("accent", "#7b1e1e"))
    faded = QColor(ink)
    faded.setAlpha(110)
    return {"ink": ink, "paper": paper, "accent": accent, "faded": faded,
            "dark_paper": paper.darker(118), "hover": QColor(accent.red(), accent.green(), accent.blue(), 34)}


def paper_pixmap() -> QPixmap | None:
    global _paper
    if _paper is None:
        p = os.path.join(package_data_dir(), "paper.jpg")
        _paper = QPixmap(p) if os.path.exists(p) else QPixmap()
    return _paper if not _paper.isNull() else None


def paint_paper(p: QPainter, rect, adv: dict | None, texture: bool | None = None) -> None:
    """Fill rect with aged paper (texture tinted to the adventure's paper colour)."""
    c = colors(adv)
    if texture is None:
        texture = settings.effective("paper_texture") and bool((adv or {}).get("theme", {}).get("texture", True))
    p.fillRect(rect, c["paper"])
    pm = paper_pixmap() if texture else None
    if pm is not None:
        key = (rect.width(), rect.height(), c["paper"].name())
        cached = _paper_cache.get(key)
        if cached is None:
            if len(_paper_cache) > 12:
                _paper_cache.clear()
            cached = QPixmap(int(rect.width()), int(rect.height()))
            cached.fill(c["paper"])
            q = QPainter(cached)
            q.setOpacity(0.85)
            q.setCompositionMode(QPainter.CompositionMode_Multiply)
            q.drawPixmap(cached.rect(), pm, pm.rect())
            q.end()
            _paper_cache[key] = cached
        p.drawPixmap(int(rect.x()), int(rect.y()), cached)


def ink_frame(p: QPainter, r: QRectF, ink: QColor, ornate: bool = True, width: float = 2.2) -> None:
    """The double-ruled black-ink border with corner ornaments used throughout."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(ink, width))
    p.drawRect(r)
    gap = 5 if ornate else 4
    p.setPen(QPen(ink, max(0.8, width * 0.45)))
    p.drawRect(r.adjusted(gap, gap, -gap, -gap))
    if ornate:
        s = 11.0
        p.setPen(QPen(ink, 1.3))
        for cx, cy, sx, sy in ((r.left(), r.top(), 1, 1), (r.right(), r.top(), -1, 1),
                               (r.left(), r.bottom(), 1, -1), (r.right(), r.bottom(), -1, -1)):
            p.setBrush(ink)
            path = QPainterPath()
            path.moveTo(cx, cy)
            path.lineTo(cx + sx * s, cy)
            path.lineTo(cx, cy + sy * s)
            path.closeSubpath()
            p.drawPath(path)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(cx + sx * (s + 1) - 2.5, cy + sy * (s + 1) - 2.5, 5, 5))
    p.restore()


def rule_ornament(p: QPainter, cx: float, y: float, w: float, ink: QColor) -> None:
    """A centred printer's flourish:  ———— ◆ ————"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(QPen(ink, 1.2))
    p.drawLine(int(cx - w / 2), int(y), int(cx - 9), int(y))
    p.drawLine(int(cx + 9), int(y), int(cx + w / 2), int(y))
    p.setBrush(ink)
    path = QPainterPath()
    path.moveTo(cx, y - 5)
    path.lineTo(cx + 6, y)
    path.lineTo(cx, y + 5)
    path.lineTo(cx - 6, y)
    path.closeSubpath()
    p.drawPath(path)
    p.drawEllipse(QRectF(cx - w / 2 - 3, y - 2, 4, 4))
    p.drawEllipse(QRectF(cx + w / 2 - 1, y - 2, 4, 4))
    p.restore()


def editor_palette() -> QPalette:
    """A warm, readable palette for the editor (forms stay in a plain UI font)."""
    pal = QPalette()
    base = QColor("#f6eedb")
    win = QColor("#e8dcc0")
    text = QColor("#24180c")
    pal.setColor(QPalette.Window, win)
    pal.setColor(QPalette.WindowText, text)
    pal.setColor(QPalette.Base, base)
    pal.setColor(QPalette.AlternateBase, QColor("#efe4ca"))
    pal.setColor(QPalette.Text, text)
    pal.setColor(QPalette.Button, QColor("#e2d3b0"))
    pal.setColor(QPalette.ButtonText, text)
    pal.setColor(QPalette.Highlight, QColor("#7b1e1e"))
    pal.setColor(QPalette.HighlightedText, QColor("#fff8e6"))
    pal.setColor(QPalette.ToolTipBase, QColor("#fff8e6"))
    pal.setColor(QPalette.ToolTipText, text)
    pal.setColor(QPalette.PlaceholderText, QColor("#8a7a5c"))
    pal.setColor(QPalette.Link, QColor("#7b1e1e"))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor("#9a8b6c"))
    return pal


APP_QSS = """
QToolTip { border: 1px solid #3a2a14; padding: 4px; }
QGroupBox { border: 1px solid #b19a6c; border-radius: 3px; margin-top: 1.3em; padding: 6px 6px 4px 6px;
            background: rgba(255,250,235,90); }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; color: #5a1414; font-weight: bold; }
QTabWidget::pane { border: 1px solid #b19a6c; top: -1px; background: #f2e8d0; }
QTabBar::tab { background: #dccba3; border: 1px solid #b19a6c; padding: 6px 14px; margin-right: 2px;
               border-top-left-radius: 3px; border-top-right-radius: 3px; }
QTabBar::tab:selected { background: #f2e8d0; border-bottom-color: #f2e8d0; font-weight: bold; }
QPushButton { padding: 4px 10px; border: 1px solid #8f7a52; border-radius: 3px; background: #e6d7b4; }
QPushButton:hover { background: #efe2c2; }
QPushButton:pressed { background: #d4c296; }
QPushButton:disabled { color: #9a8b6c; border-color: #c4b28a; }
QPushButton#primary { background: #7b1e1e; color: #fff4dc; border-color: #4e1010; font-weight: bold; }
QPushButton#primary:hover { background: #8f2727; }
QListWidget, QTreeWidget, QPlainTextEdit, QTextEdit, QLineEdit, QSpinBox, QComboBox {
    border: 1px solid #a99266; border-radius: 2px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #7b1e1e; color: #fff8e6; }
QToolBar { border-bottom: 1px solid #b19a6c; spacing: 4px; }
QStatusBar { border-top: 1px solid #b19a6c; }
"""
