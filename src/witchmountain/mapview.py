"""The page map: every section as a card, arrows for every choice. Drag cards; double-click to edit."""
from __future__ import annotations

import math
from collections import deque

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from . import model, theme

W, H = 170, 64


class PageNode(QGraphicsItem):
    def __init__(self, view, page: dict, start: bool, orphan: bool, bad: bool, ending_node: bool = False):
        super().__init__()
        self.view, self.page, self.start, self.orphan, self.bad = view, page, start, orphan, bad
        self.ending_node = ending_node
        self.edges: list = []
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.OpenHandCursor)
        if ending_node:
            self.setToolTip("Ending: %s\n(edit it on the Endings tab)" % page["name"])
        else:
            self.setToolTip("Section %d%s\nDouble-click to edit. Drag to move." % (
                page["number"], (": " + page["title"]) if page["title"] else ""))

    def boundingRect(self):
        return QRectF(-W / 2 - 4, -H / 2 - 4, W + 8, H + 8)

    def paint(self, p: QPainter, opt, widget=None):
        r = QRectF(-W / 2, -H / 2, W, H)
        ending = self.page["id"] if self.ending_node else self.page["ending"]
        fill = {"victory": QColor("#d9ead0"), "death": QColor("#efd2cc"), "defeat": QColor("#e2dccd"),
                "secret": QColor("#e3d6ee")}.get(ending, QColor("#f7eed6"))
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(QColor("#b8860b") if self.start else QColor("#2a1a0a"), 3.2 if self.start else 1.6)
        if self.orphan:
            pen.setStyle(Qt.DashLine)
        if self.isSelected():
            pen = QPen(QColor("#7b1e1e"), 3.4)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRoundedRect(r, 18 if self.ending_node else 6, 18 if self.ending_node else 6)
        p.setPen(QColor("#2a1a0a"))
        if self.ending_node:
            p.setFont(theme.font(theme.BODY_SC, 9))
            p.drawText(QRectF(r.left(), r.top() + 6, W, 16), Qt.AlignCenter, "\u2691 ENDING")
            p.setFont(theme.font(theme.BLACKLETTER, 15))
            p.drawText(QRectF(r.left() + 6, r.top() + 22, W - 12, 36), Qt.AlignCenter,
                       p.fontMetrics().elidedText(self.page["name"], Qt.ElideRight, W - 12))
            return
        p.setFont(theme.font(theme.NUMERAL, 17, bold=True))
        p.drawText(QRectF(r.left() + 8, r.top() + 4, 60, 28), Qt.AlignLeft | Qt.AlignVCenter, str(self.page["number"]))
        tag = ("\u2192 " + ending.upper()) if ending != "none" else ("START" if self.start else "")
        if tag:
            p.setFont(theme.font(theme.BODY_SC, 9))
            p.drawText(QRectF(r.right() - 80, r.top() + 6, 72, 16), Qt.AlignRight, tag)
        p.setFont(theme.font(theme.BODY, 10.5))
        fm = p.fontMetrics()
        p.drawText(QRectF(r.left() + 8, r.top() + 34, W - 16, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.page["title"] or "(untitled)", Qt.ElideRight, W - 16))
        if self.bad:
            p.setBrush(QColor("#b71c1c"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(r.right() - 4, r.top() + 4), 7, 7)
            p.setPen(QColor("white"))
            p.setFont(theme.font(theme.UI, 8, bold=True))
            p.drawText(QRectF(r.right() - 11, r.top() - 3, 14, 14), Qt.AlignCenter, "!")

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for e in self.edges:
                e.adjust()
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        self.view.node_moved(self)

    def mouseDoubleClickEvent(self, ev):
        if not self.ending_node:
            self.view.open_page.emit(self.page["id"])


class Edge(QGraphicsPathItem):
    def __init__(self, a: PageNode, b: PageNode, kind: str, offset: int):
        super().__init__()
        self.a, self.b, self.kind, self.offset = a, b, kind, offset
        col = {"success": QColor("#2e6b2e"), "failure": QColor("#9c2a2a"), "ending": QColor("#6a4a8a")}.get(kind, QColor("#3a2a14"))
        pen = QPen(col, 1.6)
        if kind in ("success", "failure"):
            pen.setStyle(Qt.DashLine)
        elif kind == "ending":
            pen.setStyle(Qt.DotLine)
        self.setPen(pen)
        self.col = col
        self.setZValue(-1)
        a.edges.append(self)
        b.edges.append(self)
        self.adjust()

    def adjust(self):
        pa, pb = self.a.pos(), self.b.pos()
        path = QPainterPath()
        if self.a is self.b:
            path.moveTo(pa + QPointF(W / 2 - 20, -H / 2))
            path.cubicTo(pa + QPointF(W / 2, -H - 30), pa + QPointF(W / 2 + 40, -10), pa + QPointF(W / 2, 0))
            self.setPath(path)
            return
        d = pb - pa
        ln = math.hypot(d.x(), d.y()) or 1
        ux, uy = d.x() / ln, d.y() / ln
        # leave/enter at the card's edge
        def edge_pt(c, sx, sy):
            tx = (W / 2) / abs(sx) if sx else 1e9
            ty = (H / 2) / abs(sy) if sy else 1e9
            t = min(tx, ty)
            return c + QPointF(sx * t, sy * t)
        s = edge_pt(pa, ux, uy)
        e = edge_pt(pb, -ux, -uy)
        bend = 26 * self.offset
        mid = (s + e) / 2 + QPointF(-uy * bend, ux * bend)
        path.moveTo(s)
        path.quadTo(mid, e)
        # arrow head
        ang = math.atan2(e.y() - mid.y(), e.x() - mid.x())
        for da in (2.6, -2.6):
            path.moveTo(e)
            path.lineTo(e + QPointF(math.cos(ang + da) * 11, math.sin(ang + da) * 11))
        self.setPath(path)


class MapView(QWidget):
    open_page = pyqtSignal(str)
    moved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.adv = None
        self.problem_pages: set = set()
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.info = QLabel()
        bar.addWidget(self.info, 1)
        for text, fn in (("Auto-arrange", self.auto_arrange), ("Zoom in", lambda: self.view.scale(1.2, 1.2)),
                         ("Zoom out", lambda: self.view.scale(1 / 1.2, 1 / 1.2)), ("Fit", self.fit)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            bar.addWidget(b)
        v.addLayout(bar)
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.Antialiasing, True)
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.view.setBackgroundBrush(QColor("#e9dcbc"))
        v.addWidget(self.view, 1)
        legend = QLabel("Gold border = start page \u00b7 rounded cards = the four endings \u00b7 dashed border = orphan "
                        "(nothing leads to it) \u00b7 dashed arrows = dice test (green success, red failure) \u00b7 dotted = "
                        "page that ends the adventure \u00b7 red ! = problem. Double-click a card to edit it.")
        legend.setWordWrap(True)
        legend.setStyleSheet("color:#5a4424;")
        v.addWidget(legend)
        self.nodes: dict = {}

    def set_adventure(self, adv: dict, problem_pages: set | None = None) -> None:
        self.adv = adv
        self.problem_pages = problem_pages or set()
        self.rebuild()

    def rebuild(self):
        self.scene.clear()
        self.nodes = {}
        adv = self.adv
        if not adv:
            return
        if any(p.get("map") is None for p in adv["pages"]):
            self._layout_missing()
        reach = model.reachable(adv)
        for p in adv["pages"]:
            n = PageNode(self, p, p["id"] == adv["start_page"], p["id"] not in reach, p["id"] in self.problem_pages)
            n.setPos(QPointF(*p["map"]))
            self.scene.addItem(n)
            self.nodes[p["id"]] = n
        used = model.endings_used(adv)
        ys = [n.pos().y() for n in self.nodes.values()] or [0]
        xs = [n.pos().x() for n in self.nodes.values()] or [0]
        k = 0
        for e in adv["endings"]:
            if e["id"] not in used:
                continue
            if e.get("map") is None:
                e["map"] = [max(xs) + W + 90, min(ys) + k * (H + 50)]
            k += 1
            n = PageNode(self, e, False, False, False, ending_node=True)
            n.setPos(QPointF(*e["map"]))
            self.scene.addItem(n)
            self.nodes[model.END_PREFIX + e["id"]] = n
        for p in adv["pages"]:
            if p["ending"] != "none":
                t = model.END_PREFIX + p["ending"]
                if t in self.nodes and p["id"] in self.nodes:
                    self.scene.addItem(Edge(self.nodes[p["id"]], self.nodes[t], "ending", 0))
                continue
            pairs = {}
            for c in p["choices"]:
                links = [(c["test"]["success"], "success"), (c["test"]["failure"], "failure")] if c["kind"] == "test" \
                    else [(c["target"], "goto")]
                for t, kind in links:
                    if t in self.nodes:
                        k = (p["id"], t)
                        pairs[k] = pairs.get(k, -1) + 1
                        self.scene.addItem(Edge(self.nodes[p["id"]], self.nodes[t], kind, pairs[k]))
        self.info.setText("%d pages, %d links" % (len(adv["pages"]), sum(len(n.edges) for n in self.nodes.values()) // 2))
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-120, -120, 120, 120))

    def _layout_missing(self, force: bool = False):
        adv = self.adv
        depth = {}
        dq = deque([(adv["start_page"], 0)])
        while dq:
            pid, d = dq.popleft()
            if pid in depth or not model.page_by_id(adv, pid):
                continue
            depth[pid] = d
            p = model.page_by_id(adv, pid)
            if p["ending"] != "none":
                continue
            for c in p["choices"]:
                for t in model.choice_targets(c):
                    if t and t not in depth:
                        dq.append((t, d + 1))
        maxd = max(depth.values()) if depth else 0
        cols: dict = {}
        for p in sorted(adv["pages"], key=lambda q: q["number"]):
            d = depth.get(p["id"], maxd + 1)
            cols.setdefault(d, []).append(p)
        rows = 14                      # tall columns wrap into several, so big adventures stay readable
        x = 0.0
        for d in sorted(cols):
            ps = cols[d]
            ncols = (len(ps) + rows - 1) // rows
            for i, p in enumerate(ps):
                sub, row = divmod(i, rows)
                height = min(rows, len(ps) - sub * rows)
                if force or p.get("map") is None:
                    p["map"] = [x + sub * (W + 40), (row - (height - 1) / 2) * (H + 40)]
            x += ncols * (W + 40) + 50

    def auto_arrange(self):
        if not self.adv:
            return
        self._layout_missing(force=True)
        self.rebuild()
        self.fit()
        self.moved.emit()

    def fit(self):
        r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        if r.isValid():
            self.view.fitInView(r, Qt.KeepAspectRatio)
            t = self.view.transform()
            if t.m11() > 1.3 or t.m11() < 0.25:
                # never so close that cards are huge, never so far that they're unreadable specks:
                # big maps open at a readable zoom on the start page (scroll or zoom out to see the rest)
                s = 1.3 if t.m11() > 1.3 else 0.25
                self.view.resetTransform()
                self.view.scale(s, s)
                start = self.nodes.get(self.adv["start_page"]) if self.adv else None
                self.view.centerOn(start.sceneBoundingRect().center() if (s < 1 and start) else r.center())

    def node_moved(self, node: PageNode):
        pos = [round(node.pos().x(), 1), round(node.pos().y(), 1)]
        if node.page.get("map") != pos:
            node.page["map"] = pos
            self.moved.emit()

    def select_page(self, pid: str):
        n = self.nodes.get(pid)
        if n:
            self.scene.clearSelection()
            n.setSelected(True)
            self.view.centerOn(n)
