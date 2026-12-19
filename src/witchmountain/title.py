"""The title screen: a gamebook-style front page with a shelf of adventure covers."""
from __future__ import annotations

import html
import os
import time

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from . import bundle, theme
from .widgets import PaperWidget

INK = "#231709"
ACCENT = "#7b1e1e"


def _button_css(primary: bool, pt: float = 13) -> str:
    if primary:
        return ("QPushButton { font-family:'%s'; font-size:%.1fpt; color:#fff4dc; background:%s; border:2px solid %s;"
                " border-radius:3px; padding:5px 14px; } QPushButton:hover { background:#922b2b; }"
                " QPushButton:disabled { background:#a08a70; color:#e8dcc0; }" % (theme.BODY_SC, pt, ACCENT, INK))
    return ("QPushButton { font-family:'%s'; font-size:%.1fpt; color:%s; background:rgba(255,248,228,150);"
            " border:2px solid %s; border-radius:3px; padding:5px 14px; } QPushButton:hover { background:rgba(255,248,228,240); }"
            " QPushButton:disabled { color:#9a8b6c; border-color:#b6a37c; }" % (theme.BODY_SC, pt, INK, INK))


class Cover(QWidget):
    """A book cover (2:3) with a shadow; clickable."""
    clicked = pyqtSignal()

    def __init__(self, data: bytes, size: QSize, title: str = ""):
        super().__init__()
        self.setFixedSize(size)
        self.title = title
        self.hover = False
        self.pm = QPixmap()
        if data:
            self.pm.loadFromData(data)
            if not self.pm.isNull():
                self.pm = self.pm.scaled(size.width() - 12, size.height() - 12, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(title)

    def enterEvent(self, ev):
        self.hover = True
        self.update()

    def leaveEvent(self, ev):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        lift = 3 if self.hover else 0
        if not self.pm.isNull():
            w, h = self.pm.width(), self.pm.height()
        else:
            w, h = self.width() - 12, self.height() - 12
        x = (self.width() - w) / 2
        y = (self.height() - h) / 2 - lift
        p.fillRect(QRectF(x + 5, y + 6 + lift, w, h), QColor(30, 18, 6, 90))       # shadow
        r = QRectF(x, y, w, h)
        if not self.pm.isNull():
            p.drawPixmap(int(x), int(y), self.pm)
        else:
            p.fillRect(r, QColor("#c9b07a"))
            p.setPen(QColor(INK))
            p.setFont(theme.font(theme.BLACKLETTER, 14))
            p.drawText(r.adjusted(8, 8, -8, -8), Qt.AlignCenter | Qt.TextWordWrap, self.title or "No cover")
        p.setPen(QColor(INK))
        p.drawRect(r)
        p.fillRect(QRectF(x, y, 5, h), QColor(0, 0, 0, 50))                           # spine shading
        if self.hover:
            p.setPen(QColor(ACCENT))
            p.drawRect(r.adjusted(-2, -2, 2, 2))
        p.end()


class ShelfBook(QWidget):
    open_ = pyqtSignal(dict)

    def __init__(self, s: dict):
        super().__init__()
        self.s = s
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        cov = Cover(s["cover"], QSize(162, 243), s["title"])
        cov.clicked.connect(lambda: self.open_.emit(self.s))
        v.addWidget(cov, 0, Qt.AlignHCenter)
        t = QLabel(html.escape(s["title"]) if not s["error"] else "<i>%s</i>" % html.escape(os.path.basename(s["path"])))
        t.setWordWrap(True)
        t.setAlignment(Qt.AlignHCenter)
        t.setFixedWidth(170)
        t.setStyleSheet("font-family:'%s'; font-size:12pt; color:%s; background:transparent;" % (theme.BODY_SC, INK))
        v.addWidget(t, 0, Qt.AlignHCenter)
        if s["error"]:
            e = QLabel("<i>can't be read</i>")
            e.setStyleSheet("color:%s; background:transparent;" % ACCENT)
            v.addWidget(e, 0, Qt.AlignHCenter)


class BookPage(QWidget):
    """The title page of one adventure: big cover, title, author, blurb, and Play / Continue / Edit."""
    play = pyqtSignal(str)
    continue_ = pyqtSignal(dict)
    edit = pyqtSignal(str)
    back = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.s = None
        self.save = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        h.setSpacing(28)
        self.cover_host = QVBoxLayout()
        h.addLayout(self.cover_host)
        v = QVBoxLayout()
        self.title = QLabel()
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-family:'%s'; font-size:30pt; color:%s; background:transparent;" % (theme.BLACKLETTER, INK))
        self.author = QLabel()
        self.author.setStyleSheet("font-family:'%s'; font-size:14pt; color:%s; background:transparent;" % (theme.BODY_SC, INK))
        self.blurb = QLabel()
        self.blurb.setWordWrap(True)
        self.blurb.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.blurb.setStyleSheet("font-family:'%s'; font-size:13.5pt; color:%s; background:transparent;" % (theme.BODY, INK))
        self.meta = QLabel()
        self.meta.setStyleSheet("font-family:'%s'; font-size:10pt; color:#6b5330; background:transparent;" % theme.BODY)
        self.save_info = QLabel()
        self.save_info.setWordWrap(True)
        self.save_info.setStyleSheet("font-family:'%s'; font-size:11pt; font-style:italic; color:%s; background:transparent;"
                                     % (theme.BODY, INK))
        v.addWidget(self.title)
        v.addWidget(self.author)
        orn = QLabel("\u2767")
        orn.setStyleSheet("font-size:16pt; color:%s; background:transparent;" % INK)
        v.addWidget(orn)
        v.addWidget(self.blurb, 1)
        v.addWidget(self.save_info)
        hb = QHBoxLayout()
        self.b_play = QPushButton("\u25b6 Play")
        self.b_cont = QPushButton("Continue")
        self.b_edit = QPushButton("\u270e Edit")
        self.b_back = QPushButton("\u25c0 Back to the shelf")
        for b, prim in ((self.b_play, True), (self.b_cont, True), (self.b_edit, False), (self.b_back, False)):
            b.setStyleSheet(_button_css(prim, 13))
            b.setCursor(Qt.PointingHandCursor)
            hb.addWidget(b)
        hb.addStretch(1)
        v.addLayout(hb)
        v.addWidget(self.meta)
        h.addLayout(v, 1)
        self.b_play.clicked.connect(lambda: self.play.emit(self.s["path"]))
        self.b_cont.clicked.connect(lambda: self.continue_.emit(self.save) if self.save else None)
        self.b_edit.clicked.connect(lambda: self.edit.emit(self.s["path"]))
        self.b_back.clicked.connect(self.back.emit)

    def set_book(self, s: dict) -> None:
        self.s = s
        while self.cover_host.count():
            w = self.cover_host.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.cover_host.addWidget(Cover(s["cover"], QSize(330, 495), s["title"]))
        self.cover_host.addStretch(1)
        self.title.setText(html.escape(s["title"]))
        self.author.setText("by " + html.escape(s["author"]) if s["author"] else "")
        self.blurb.setText(html.escape(s["description"] or "No description yet.") if not s["error"]
                           else "<i>This adventure can't be opened: %s</i>" % html.escape(s["error"]))
        self.meta.setText("%d sections \u00b7 %s" % (s["pages"], os.path.basename(s["path"])))
        saves = [x for x in bundle.list_saves() if x.get("adventure_id") == s["id"] and x.get("status") == "playing"]
        self.save = saves[0] if saves else None
        self.b_cont.setEnabled(self.save is not None)
        self.b_play.setEnabled(not s["error"])
        self.b_edit.setEnabled(not s["error"])
        self.save_info.setText("Saved game: section %s, %s" % (
            self.save.get("page_number", "?"), time.strftime("%d %b %H:%M", time.localtime(self.save.get("saved_at", 0))))
            if self.save else "")
        self.b_play.setFocus()


class TitleScreen(PaperWidget):
    new_adventure = pyqtSignal()
    open_file = pyqtSignal()
    continue_game = pyqtSignal()
    continue_save = pyqtSignal(dict)
    load_game = pyqtSignal()
    play = pyqtSignal(str)
    edit = pyqtSignal(str)
    settings_ = pyqtSignal()
    help_ = pyqtSignal()
    recover = pyqtSignal(dict)
    open_folder = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, border=True, margin=12)
        self.library_dirs: list = []
        self.books: list = []
        root = QVBoxLayout(self)
        root.setContentsMargins(46, 26, 46, 26)
        title = QLabel("Witch Mountain")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-family:'%s'; font-size:52pt; color:%s; background:transparent;" % (theme.BLACKLETTER, INK))
        root.addWidget(title)
        sub = QLabel("Adventure Gamebooks \u2014 in which YOU are the hero")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("font-family:'%s'; font-size:15pt; color:%s; background:transparent;" % (theme.BODY_SC, INK))
        root.addWidget(sub)
        orn = QLabel("\u2767 \u2766 \u2767")
        orn.setAlignment(Qt.AlignCenter)
        orn.setStyleSheet("font-size:16pt; color:%s; background:transparent;" % INK)
        root.addWidget(orn)
        body = QHBoxLayout()
        body.setSpacing(30)
        root.addLayout(body, 1)
        menu = QVBoxLayout()
        menu.setSpacing(9)
        self.b_continue = QPushButton("Continue")
        self.b_continue.setStyleSheet(_button_css(True, 14))
        self.b_continue.setCursor(Qt.PointingHandCursor)
        self.cont_info = QLabel()
        self.cont_info.setWordWrap(True)
        self.cont_info.setStyleSheet("font-family:'%s'; font-size:10.5pt; font-style:italic; color:%s; background:transparent;"
                                     % (theme.BODY, INK))
        menu.addWidget(self.b_continue)
        menu.addWidget(self.cont_info)
        menu.addSpacing(6)
        for text, sig in (("New adventure", self.new_adventure), ("Open from file\u2026", self.open_file),
                          ("Load saved game\u2026", self.load_game), ("Settings", self.settings_),
                          ("How it works", self.help_)):
            b = QPushButton(text)
            b.setStyleSheet(_button_css(False, 13))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(sig.emit)
            menu.addWidget(b)
        self.b_continue.clicked.connect(self.continue_game.emit)
        self.recover_box = QVBoxLayout()
        menu.addLayout(self.recover_box)
        menu.addStretch(1)
        hint = QLabel("Click a cover to open its title page. In the editor, press F5 to play-test.")
        hint.setWordWrap(True)
        hint.setStyleSheet("font-family:'%s'; font-size:10pt; font-style:italic; color:#6b5330; background:transparent;" % theme.BODY)
        menu.addWidget(hint)
        mw = QWidget()
        mw.setStyleSheet("background:transparent;")
        mw.setLayout(menu)
        mw.setFixedWidth(250)
        body.addWidget(mw)
        # right: shelf <-> book page
        self.right = QStackedWidget()
        self.right.setStyleSheet("background:transparent;")
        body.addWidget(self.right, 1)
        shelf = QWidget()
        sv = QVBoxLayout(shelf)
        sv.setContentsMargins(0, 0, 0, 0)
        lh = QHBoxLayout()
        lt = QLabel("The Library")
        lt.setStyleSheet("font-family:'%s'; font-size:24pt; color:%s; background:transparent;" % (theme.BLACKLETTER, INK))
        lh.addWidget(lt)
        lh.addStretch(1)
        self.lib_info = QLabel()
        self.lib_info.setStyleSheet("font-family:'%s'; font-size:10pt; color:#6b5330; background:transparent;" % theme.BODY)
        lh.addWidget(self.lib_info)
        for text, fn in (("Open folder", self.open_folder.emit), ("Refresh", self.refresh)):
            b = QPushButton(text)
            b.setStyleSheet(_button_css(False, 10))
            b.clicked.connect(fn)
            lh.addWidget(b)
        sv.addLayout(lh)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background:transparent;")
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(18)
        self.scroll.setWidget(self.grid_host)
        sv.addWidget(self.scroll, 1)
        self.right.addWidget(shelf)
        self.book = BookPage()
        self.book.play.connect(self.play.emit)
        self.book.edit.connect(self.edit.emit)
        self.book.continue_.connect(self.continue_save.emit)
        self.book.back.connect(lambda: self.right.setCurrentIndex(0))
        self.right.addWidget(self.book)
        self._cols = 0

    def set_library_dirs(self, dirs: list) -> None:
        self.library_dirs = dirs

    def open_book(self, s: dict) -> None:
        self.book.set_book(s)
        self.right.setCurrentIndex(1)

    def open_book_path(self, path: str) -> bool:
        for s in self.books:
            if os.path.abspath(s["path"]) == os.path.abspath(path):
                self.open_book(s)
                return True
        return False

    def _columns(self) -> int:
        return max(1, int((self.right.width() - 10) // 196)) if self.right.width() > 100 else 4

    def refresh(self) -> None:
        self.right.setCurrentIndex(0)
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        found = []
        for d in self.library_dirs:
            found += bundle.scan_library(d)
        self.books = found
        cols = self._columns()
        self._cols = cols
        for i, s in enumerate(found):
            b = ShelfBook(s)
            b.open_.connect(self.open_book)
            self.grid.addWidget(b, i // cols, i % cols, Qt.AlignTop | Qt.AlignHCenter)
        if not found:
            e = QLabel("<i>No adventures here yet. Press <b>New adventure</b> to write one, or copy .wmadv files "
                       "into the library folder.</i>")
            e.setWordWrap(True)
            e.setStyleSheet("font-family:'%s'; font-size:12pt; color:%s; background:transparent;" % (theme.BODY, INK))
            self.grid.addWidget(e, 0, 0)
        self.grid.setRowStretch(self.grid.rowCount(), 1)
        self.grid.setColumnStretch(cols, 1)
        self.lib_info.setText("%d adventure%s" % (len(found), "" if len(found) == 1 else "s"))
        self.lib_info.setToolTip("\n".join(self.library_dirs))
        saves = bundle.list_saves()
        live = [s for s in saves if s.get("status") == "playing"]
        if live:
            s = live[0]
            self.b_continue.setEnabled(True)
            self.cont_info.setText("%s \u2014 section %s, %s" % (s.get("adventure_title", "?"), s.get("page_number", "?"),
                                                                time.strftime("%d %b %H:%M", time.localtime(s.get("saved_at", 0)))))
        else:
            self.b_continue.setEnabled(False)
            self.cont_info.setText("No game in progress.")
        while self.recover_box.count():
            w = self.recover_box.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for r in bundle.list_recoveries()[:3]:
            b = QPushButton("Recover unsaved: %s" % r.get("title", "?"))
            b.setToolTip("A safety copy of unsaved changes from %s." %
                         time.strftime("%d %b %H:%M", time.localtime(r.get("time", 0))))
            b.setStyleSheet(_button_css(False, 10.5))
            b.clicked.connect(lambda _=False, r=r: self.recover.emit(r))
            self.recover_box.addWidget(b)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.library_dirs and self._cols and self._columns() != self._cols and self.right.currentIndex() == 0:
            self.refresh()
