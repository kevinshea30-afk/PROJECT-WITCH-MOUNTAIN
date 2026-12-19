"""The full-screen ending screens (Victory, Defeat, Death, Secret Ending)."""
from __future__ import annotations

import html
import math
import time

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QRadialGradient
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from . import model, settings, theme
from .widgets import load_pixmap

ANIM_SECONDS = 6.0


class EndingScreen(QWidget):
    play_again = pyqtSignal()
    back = pyqtSignal()           # to the library (or to the editor when test-playing)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = ""
        self.anim = "none"
        self.t0 = 0.0
        self.adv = None
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 30, 40, 26)
        outer.addStretch(1)
        self.panel = QFrame()
        self.panel.setObjectName("endpanel")
        self.panel.setMaximumWidth(860)
        self.panel.setStyleSheet("#endpanel { background: rgba(240,228,198,232); border: 3px double #231709;"
                                 " border-radius: 4px; } QLabel { background: transparent; color: #231709; }")
        pv = QVBoxLayout(self.panel)
        pv.setContentsMargins(26, 14, 26, 16)
        self.name = QLabel()
        self.name.setAlignment(Qt.AlignCenter)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setAlignment(Qt.AlignCenter)
        self.reason = QLabel()
        self.reason.setAlignment(Qt.AlignCenter)
        for wdg in (self.name, self.title, self.text, self.reason):
            pv.addWidget(wdg)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.RichText)
        sc = self.sum_scroll = QScrollArea()
        sc.setWidget(self.summary)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setMaximumHeight(300)
        sc.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        pv.addWidget(sc)
        hb = QHBoxLayout()
        hb.addStretch(1)
        self.b_again = QPushButton("Play Again")
        self.b_back = QPushButton("Back to Library")
        for b in (self.b_again, self.b_back):
            hb.addWidget(b)
        hb.addStretch(1)
        pv.addLayout(hb)
        self.b_again.clicked.connect(self.play_again.emit)
        self.b_back.clicked.connect(self.back.emit)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.panel, 8)
        row.addStretch(1)
        outer.addLayout(row)

    def show_ending(self, adv: dict, state, image_path: str, from_editor: bool) -> None:
        self.adv = adv
        e = model.ending_by_id(adv, state.ending) or model.default_endings()[2]
        c = theme.colors(adv)
        self.image = image_path
        self.anim = e["anim"]
        accent = c["accent"].name()
        ink = c["ink"].name()
        self.name.setText(html.escape(e["name"].upper()))
        self.name.setStyleSheet("font-family:'%s'; font-size:13pt; letter-spacing:3px; color:%s;" % (theme.BODY_SC, accent))
        self.title.setText(html.escape(e["title"]))
        self.title.setStyleSheet("font-family:'%s'; font-size:34pt; color:%s;" % (theme.heading_family(adv), ink))
        self.text.setText(html.escape(e["text"]).replace("\n", "<br>"))
        self.text.setStyleSheet("font-family:'%s'; font-size:14pt; color:%s;" % (theme.BODY, ink))
        self.reason.setText("<i>%s</i>" % html.escape(state.end_reason) if state.end_reason else "")
        self.reason.setVisible(bool(state.end_reason))
        self.reason.setStyleSheet("font-family:'%s'; font-size:12pt; color:%s;" % (theme.BODY, accent))
        self.summary.setText(self._summary_html(adv, state))
        self.sum_scroll.setMinimumHeight(min(300, self.summary.heightForWidth(760) + 6))
        css = ("QPushButton { font-family:'%s'; font-size:13pt; padding:6px 20px; color:#fff4dc; background:%s;"
               " border:2px solid %s; border-radius:3px; } QPushButton:hover { background:%s; }"
               % (theme.BODY_SC, accent, ink, c["accent"].lighter(118).name()))
        self.b_again.setStyleSheet(css)
        self.b_back.setStyleSheet(css)
        self.b_back.setText("Back to Editor" if from_editor else "Back to Library")
        self.t0 = time.time()
        if settings.effective("animations") and self.anim != "none":
            self._timer.start()
        else:
            self._timer.stop()
        self.update()
        self.b_again.setFocus()

    def _summary_html(self, adv: dict, st) -> str:
        ch = adv["character"]
        f = "font-family:'%s'; font-size:11.5pt;" % theme.BODY
        cells = []
        for s in ch["stats"]:
            cells.append("<b>%s</b> %d" % (html.escape(s["name"]), st.stats.get(s["id"], s["value"])))
        for m in ch["meters"]:
            cells.append("<b>%s</b> %d/%d" % (html.escape(m["name"]), st.meters.get(m["id"], m["start"]), m["max"]))
        if adv["rules"]["gold_enabled"]:
            cells.append("<b>%s</b> %d" % (html.escape(adv["rules"]["gold_name"]), st.gold))
        names = []
        for iid in dict.fromkeys(st.items):
            n = st.items.count(iid)
            names.append(html.escape(model.item_name(adv, iid)) + (" \u00d7%d" % n if n > 1 else ""))
        visited = list(dict.fromkeys(st.history))
        nums = sorted(p["number"] for p in (model.page_by_id(adv, x) for x in visited) if p)
        return ("<div style=\"%s\" align='center'><span style=\"font-family:'%s'; font-size:12pt\">Final Adventure Sheet</span><br>"
                "%s<br><b>%s:</b> %s<br><b>Sections visited:</b> %d of %d &nbsp;(%s)</div>" % (
                    f, theme.BODY_SC, " &nbsp;\u00b7&nbsp; ".join(cells), html.escape(adv["rules"]["items_label"]),
                    ", ".join(names) or "nothing", len(nums), len(adv["pages"]), ", ".join(map(str, nums))))

    def _tick(self):
        if time.time() - self.t0 > ANIM_SECONDS:
            self._timer.stop()
        self.update()

    def stop(self):
        self._timer.stop()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor("#120b04"))
        animate = settings.effective("animations") and self.anim != "none"
        t = (time.time() - self.t0) if animate else 99.0
        w, h = self.width(), self.height()
        pm = load_pixmap(self.image, w, h, fit=False)
        dx = dy = 0.0
        scale, rot = 1.0, 0.0
        if self.anim == "rise":
            dy = 60 * (1 - min(1.0, t / 1.6)) ** 2
        elif self.anim == "shake_red":
            dx = 16 * math.sin(t * 38) * max(0.0, 1 - t / 0.9)
        elif self.anim == "shimmer":
            e = 1 - (1 - min(1.0, t / 1.1)) ** 3
            scale = 0.35 + 0.65 * e
            rot = -70 * (1 - e)
        if pm is not None:
            p.save()
            p.translate(w / 2 + dx, h / 2 + dy)
            p.rotate(rot)
            p.scale(scale, scale)
            p.drawPixmap(QRectF(-pm.width() / 2, -pm.height() / 2, pm.width(), pm.height()).toRect(), pm)
            p.restore()
        # overlays
        if self.anim == "rise":
            pulse = 0.5 + 0.5 * math.sin(t * 3.2) if animate else 0.6
            g = QRadialGradient(QPointF(w / 2, h * 0.3), max(w, h) * 0.6)
            g.setColorAt(0, QColor(255, 214, 120, int(70 + 60 * pulse)))
            g.setColorAt(1, QColor(255, 214, 120, 0))
            p.fillRect(self.rect(), g)
        elif self.anim == "shake_red":
            k = min(1.0, t / 2.8)
            p.fillRect(self.rect(), QColor(120, 0, 0, int(120 * k)))
            g = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.7)
            g.setColorAt(0.3, QColor(0, 0, 0, 0))
            g.setColorAt(1, QColor(0, 0, 0, int(220 * k)))
            p.fillRect(self.rect(), g)
        elif self.anim == "dim":
            k = min(1.0, t / 3.5)
            p.fillRect(self.rect(), QColor(0, 0, 0, int(150 * k)))
        elif self.anim == "shimmer" and animate and t < ANIM_SECONDS:
            pos = ((t * 0.45) % 1.4) - 0.2
            g = QLinearGradient(QPointF(w * pos - 200, 0), QPointF(w * pos + 200, h))
            g.setColorAt(0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 250, 220, 90))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(self.rect(), g)
        p.end()
