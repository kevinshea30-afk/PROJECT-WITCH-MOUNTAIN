"""Play mode: the book page on the left, the Adventure Sheet always visible on the right."""
from __future__ import annotations

import html
import logging

from PyQt5.QtCore import QPropertyAnimation, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                             QScrollArea, QShortcut, QSplitter, QStackedWidget, QVBoxLayout, QWidget)

from . import audio, bundle, engine, model, settings, theme
from .endings import EndingScreen
from .widgets import (AdventureSheet, ChoiceButton, DiceDialog, FramedImage, PaperWidget, PopupOverlay,
                      load_pixmap)

log = logging.getLogger("witch-mountain.play")


def passage_html(text: str, ink: str, pt: float, dropcap: bool = True) -> str:
    paras = [p.strip() for p in text.replace("\r", "").split("\n\n") if p.strip()]
    out = []
    for i, para in enumerate(paras):
        t = html.escape(para).replace("\n", "<br>")
        if i == 0 and dropcap and len(t) > 1 and t[0].isalpha():
            t = "<span style='font-family:\"%s\"; font-size:%.0fpt;'>%s</span>%s" % (theme.BLACKLETTER, pt * 2.0, t[0], t[1:])
        out.append("<p style='margin:0 0 %.0fpx 0;'>%s%s</p>" % (pt * 0.7, "" if i == 0 else "&nbsp;&nbsp;&nbsp;&nbsp;", t))
    return "<div style='color:%s; font-family:\"%s\"; font-size:%.1fpt; line-height:135%%'>%s</div>" % (
        ink, theme.BODY, pt, "".join(out) or "<p><i>(This section has no text yet.)</i></p>")


def _dest(adv: dict, ru: dict, target: str) -> str:
    if model.is_ending_link(target):
        e = model.ending_by_id(adv, target)
        return "<b>%s</b>" % html.escape(e["name"] if e else "the end")
    p = model.page_by_id(adv, target)
    return "%s <b>%s</b>" % (html.escape(ru["turn_phrase"]), p["number"] if p else "?")


def choice_html(adv: dict, c: dict, resolve=None) -> str:
    ru = adv["rules"]
    text = html.escape(c["text"].strip().rstrip(" ,.;:"))
    prefix = ""
    if c.get("use_item"):
        it = model.item_by_id(adv, c["use_item"])
        if it and it["icon"] and resolve:
            path = resolve(it["icon"])
            if path:
                prefix = "<img src='%s' width='26' height='26' style='vertical-align:middle'> " % QUrl.fromLocalFile(path).toString()
        if it:
            prefix += "<span style='font-variant:small-caps'>[%s%s]</span> " % (
                html.escape(it["name"]), ", used up" if c.get("consume") else "")
    if c["kind"] == "test":
        t = c["test"]
        label = html.escape(ru["test_label"].replace("{stat}", model.attr_name(adv, t["attr"])))
        lead = (text + ", <i>%s</i>." % label) if text else "<i>%s</i>." % label
        return "%s%s &#9856; If you succeed, %s; if you fail, %s." % (
            prefix, lead, _dest(adv, ru, t["success"]), _dest(adv, ru, t["failure"]))
    if model.is_ending_link(c["target"]):
        e = model.ending_by_id(adv, c["target"])
        return "%s%s \u2014 <b>%s</b>." % (prefix, text or "Go on", html.escape(e["name"] if e else "The End"))
    if not text:
        return "%s%s." % (prefix, _dest(adv, ru, c["target"]).capitalize())
    return "%s%s, %s." % (prefix, text, _dest(adv, ru, c["target"]))


class ItemDialog(QDialog):
    """Clicking an item on the sheet: its picture, description and any use on this page."""

    def __init__(self, adv, advobj, state, iid, parent=None):
        super().__init__(parent)
        it = model.item_by_id(adv, iid)
        self.choice_index = -1
        self.setWindowTitle(it["name"] if it else "Item")
        c = theme.colors(adv)
        paper = PaperWidget(self, True, 6)
        paper.set_adventure(adv)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(paper)
        v = QVBoxLayout(paper)
        v.setContentsMargins(30, 26, 30, 24)
        row = QHBoxLayout()
        pic = QLabel()
        pm = load_pixmap(advobj.abs_file(it["icon"]) if it else "", 128, 128)
        if pm is not None:
            pic.setPixmap(pm)
        row.addWidget(pic)
        txt = QVBoxLayout()
        cnt = state.item_count(iid)
        name = QLabel("%s%s" % (html.escape(it["name"]), " \u00d7%d" % cnt if cnt > 1 else ""))
        name.setStyleSheet("font-family:'%s'; font-size:20pt; color:%s; background:transparent;" % (theme.BODY_SC, c["ink"].name()))
        desc = QLabel(html.escape(it["description"] or "No description."))
        desc.setWordWrap(True)
        desc.setStyleSheet("font-family:'%s'; font-size:13pt; color:%s; background:transparent;" % (theme.BODY, c["ink"].name()))
        txt.addWidget(name)
        txt.addWidget(desc, 1)
        row.addLayout(txt, 1)
        v.addLayout(row)
        uses = state.use_choices(iid)
        if uses:
            lab = QLabel("Use it here:")
            lab.setStyleSheet("font-family:'%s'; font-size:12pt; background:transparent;" % theme.BODY_SC)
            v.addWidget(lab)
            for i, ch in uses:
                b = ChoiceButton(i, choice_html(adv, ch, advobj.abs_file), True, "", c["accent"], c["ink"],
                                 float(settings.get("text_pt")) * 0.9)
                b.activated.connect(self._use)
                v.addWidget(b)
        else:
            note = QLabel("<i>There is no way to use it on this page.</i>")
            note.setStyleSheet("font-family:'%s'; font-size:11pt; background:transparent;" % theme.BODY)
            v.addWidget(note)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(close)
        v.addLayout(hb)
        self.resize(520, 320)

    def _use(self, index):
        self.choice_index = index
        self.accept()


class PlayView(QWidget):
    request_editor = pyqtSignal()
    request_title = pyqtSignal()
    request_load = pyqtSignal()
    status = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advobj: bundle.Adventure | None = None
        self.adv: dict | None = None
        self.state: engine.GameState | None = None
        self.from_editor = False
        self.autosave = True
        self._buttons: list = []
        self._ending_shown = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.bar = QFrame()
        self.bar.setObjectName("playbar")
        hb = QHBoxLayout(self.bar)
        hb.setContentsMargins(8, 4, 8, 4)
        self.btn_editor = QPushButton("\u25c0 Back to editor")
        self.btn_title = QPushButton("\u2302 Library")
        self.btn_save = QPushButton("Save game")
        self.btn_load = QPushButton("Load game")
        self.btn_restart = QPushButton("Restart")
        self.btn_sheet = QPushButton("Sheet: full")
        self.btn_mute = QPushButton()
        self.lbl_title = QLabel()
        hb.addWidget(self.btn_editor)
        hb.addWidget(self.btn_title)
        hb.addSpacing(10)
        hb.addWidget(self.lbl_title, 1)
        for b in (self.btn_save, self.btn_load, self.btn_restart, self.btn_sheet, self.btn_mute):
            hb.addWidget(b)
        self.btn_editor.clicked.connect(self.request_editor.emit)
        self.btn_title.clicked.connect(self.request_title.emit)
        self.btn_save.clicked.connect(self.save_game)
        self.btn_load.clicked.connect(self.request_load.emit)
        self.btn_restart.clicked.connect(self.restart)
        self.btn_sheet.clicked.connect(self._cycle_sheet)
        self.btn_mute.clicked.connect(self.toggle_mute)
        root.addWidget(self.bar)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.stack.addWidget(self.split)
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.NoFrame)
        self.page = PaperWidget(border=True, margin=10)
        self.page_scroll.setWidget(self.page)
        self.split.addWidget(self.page_scroll)
        self.col = QVBoxLayout(self.page)
        self.col.setContentsMargins(56, 30, 56, 36)
        self.col.setSpacing(10)
        self.sheet_scroll = QScrollArea()
        self.sheet_scroll.setWidgetResizable(True)
        self.sheet_scroll.setFrameShape(QFrame.NoFrame)
        self.sheet_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sheet = AdventureSheet()
        self.sheet.item_clicked.connect(self.item_clicked)
        self.sheet_scroll.setWidget(self.sheet)
        self.sheet_scroll.setMinimumWidth(250)
        self.split.addWidget(self.sheet_scroll)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 1)
        self.ending = EndingScreen()
        self.ending.play_again.connect(self._play_again)
        self.ending.back.connect(lambda: self.request_editor.emit() if self.from_editor else self.request_title.emit())
        self.stack.addWidget(self.ending)

        for i in range(4):
            sc = QShortcut(QKeySequence(str(i + 1)), self)
            sc.activated.connect(lambda i=i: self._number_key(i))
        QShortcut(QKeySequence("M"), self, activated=self.toggle_mute)
        self.overlay = PopupOverlay(self)
        self.overlay.shown.connect(lambda item: audio.sounds().play(item.get("sound", "")))
        self._update_mute()

    # ------------------------------------------------------------------ start / resume
    def start(self, advobj: bundle.Adventure, state: engine.GameState | None = None, from_editor: bool = False,
              start_page: str | None = None, autosave: bool = True) -> None:
        self.advobj = advobj
        self.adv = advobj.data
        self.from_editor = from_editor
        self.autosave = autosave
        self.btn_editor.setVisible(from_editor)
        self.btn_title.setVisible(not from_editor)
        self.page.set_adventure(self.adv)
        self.sheet.set_adventure(self.adv, self.advobj.abs_file)
        self.overlay.clear()
        self.ending.stop()
        self._ending_shown = False
        fresh = state is None
        if fresh:
            state = engine.GameState(self.adv)
            state.start(start_page)
        self.state = state
        self.sheet.set_state(state, animate=False)
        self.lbl_title.setText("<b>%s</b>%s" % (html.escape(self.adv["meta"]["title"]),
                                                "  <i>(test play)</i>" if from_editor else ""))
        self.stack.setCurrentIndex(0)
        self._apply_sheet_mode()
        self.render(fade=False)
        if fresh:
            self._after_step(state.last_changes)

    def _play_again(self):
        self.start(self.advobj, None, self.from_editor, None, self.autosave)

    def restart(self):
        if not self.advobj:
            return
        if self.state and self.state.status == "playing" and len(self.state.history) > 1:
            if QMessageBox.question(self, "Restart", "Start this adventure again from the beginning?") != QMessageBox.Yes:
                return
        self._play_again()

    # ------------------------------------------------------------------ rendering
    def _clear(self):
        self._buttons = []
        while self.col.count():
            it = self.col.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
            elif it.layout() is not None:
                QWidget().setLayout(it.layout())

    def _css_button(self, c) -> str:
        return ("QPushButton { font-family:'%s'; font-size:14pt; padding:7px 22px; color:#fff4dc; background:%s;"
                " border:2px solid %s; border-radius:3px; } QPushButton:hover { background:%s; }"
                % (theme.BODY_SC, c["accent"].name(), c["ink"].name(), c["accent"].lighter(115).name()))

    def render(self, fade: bool = True) -> None:
        self._clear()
        adv, st = self.adv, self.state
        c = theme.colors(adv)
        ink = c["ink"].name()
        pt = float(settings.get("text_pt"))
        p = st.current_page()
        ended = st.status == "ended"
        if ended and not (p and p["ending"] == st.ending and not self._ending_shown and st.history and st.history[-1] == p["id"]
                          and not st.end_reason):
            self.show_ending_screen()
            return
        self.stack.setCurrentIndex(0)
        num = QLabel(str(p["number"]))
        num.setAlignment(Qt.AlignHCenter)
        num.setStyleSheet("font-family:'%s'; font-weight:bold; font-size:%dpt; color:%s; background:transparent;"
                          % (theme.NUMERAL, int(pt * 3.4), ink))
        self.col.addWidget(num)
        orn = QLabel("\u2766")
        orn.setAlignment(Qt.AlignCenter)
        orn.setStyleSheet("font-size:%dpt; color:%s; background:transparent;" % (int(pt * 1.1), ink))
        self.col.addWidget(orn)
        if p["image"]:
            img = FramedImage(aspect=0.625, max_h=440)
            img.set_image(self.advobj.abs_file(p["image"]), c["ink"])
            self.col.addWidget(img)
        txt = QLabel(passage_html(p["text"], ink, pt))
        txt.setWordWrap(True)
        txt.setTextFormat(Qt.RichText)
        txt.setStyleSheet("background:transparent;")
        txt.setAlignment(Qt.AlignJustify | Qt.AlignTop)
        txt.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.col.addWidget(txt)
        notes = [ch["text"] for ch in st.last_changes]
        if notes:
            nl = QLabel("\u2014  " + "   \u00b7   ".join(html.escape(n) for n in notes) + "  \u2014")
            nl.setWordWrap(True)
            nl.setAlignment(Qt.AlignCenter)
            nl.setStyleSheet("font-family:'%s'; font-style:italic; font-size:%.0fpt; color:%s; background:transparent;"
                             % (theme.BODY, pt * 0.85, c["accent"].darker(115).name()))
            self.col.addWidget(nl)
        if ended:
            e = model.ending_by_id(adv, st.ending)
            b = QPushButton("\u2691  %s  \u25b6" % (e["name"] if e else "The End"))
            b.setStyleSheet(self._css_button(c))
            b.clicked.connect(self.show_ending_screen)
            hb = QHBoxLayout()
            hb.addStretch(1)
            hb.addWidget(b)
            hb.addStretch(1)
            self.col.addSpacing(8)
            self.col.addLayout(hb)
            QTimer.singleShot(0, b.setFocus)
        else:
            vis = st.visible_choices()
            if vis:
                self.col.addSpacing(6)
            for i, ch, ok, why in vis:
                b = ChoiceButton(i, choice_html(adv, ch, self.advobj.abs_file), ok, why, c["accent"], c["ink"], pt)
                b.activated.connect(self.choose)
                self.col.addWidget(b)
                self._buttons.append(b)
            if not any(ok for _, _, ok, _ in vis):
                stuck = QLabel("<i>No way forward is open to you. Your adventure ends here.</i>")
                stuck.setAlignment(Qt.AlignCenter)
                stuck.setStyleSheet("font-family:'%s'; font-size:%.0fpt; color:%s; background:transparent;"
                                    % (theme.BODY, pt, ink))
                self.col.addWidget(stuck)
                again = QPushButton("Play again")
                again.setStyleSheet(self._css_button(c))
                again.clicked.connect(self._play_again)
                self.col.addWidget(again, 0, Qt.AlignHCenter)
        self.col.addStretch(1)
        self.page_scroll.verticalScrollBar().setValue(0)
        ok_buttons = [b for b in self._buttons if b.ok]
        if ok_buttons:
            QTimer.singleShot(0, ok_buttons[0].setFocus)
        if fade and settings.effective("animations"):
            eff = QGraphicsOpacityEffect(self.page)
            self.page.setGraphicsEffect(eff)
            an = QPropertyAnimation(eff, b"opacity", self)
            an.setDuration(260)
            an.setStartValue(0.15)
            an.setEndValue(1.0)
            an.finished.connect(lambda: self.page.setGraphicsEffect(None))
            an.start(QPropertyAnimation.DeleteWhenStopped)

    def show_ending_screen(self):
        st = self.state
        e = model.ending_by_id(self.adv, st.ending)
        self._ending_shown = True
        self.overlay.clear()
        self.ending.show_ending(self.adv, st, self.advobj.abs_file(e["image"]) if e else "", self.from_editor)
        self.stack.setCurrentIndex(1)
        if e and e["sound"]:
            audio.sounds().play(self.advobj.abs_file(e["sound"]))
        self.status.emit("Ending: %s" % (e["name"] if e else st.ending))

    # ------------------------------------------------------------------ actions
    def _number_key(self, n: int):
        if self.overlay.isVisible():
            self.overlay.dismiss()
            return
        if self.stack.currentIndex() != 0:
            return
        if n < len(self._buttons) and self._buttons[n].ok:
            self.choose(self._buttons[n].index)

    def choose(self, index: int):
        st = self.state
        if st.status != "playing":
            return
        p = st.current_page()
        c = p["choices"][index]
        try:
            out = st.choose(index)
        except (PermissionError, LookupError, ValueError) as e:
            QMessageBox.warning(self, "Can't go that way", str(e))
            return
        if out["test"] is not None:
            def lab(t):
                if model.is_ending_link(t):
                    e = model.ending_by_id(self.adv, t)
                    return e["name"] if e else "the end"
                q = model.page_by_id(self.adv, t)
                return str(q["number"]) if q else "?"
            dlg = DiceDialog(self.adv, out["test"], lab(c["test"]["success"]), lab(c["test"]["failure"]), self)
            dlg.exec_()
        self.sheet.set_state(st, animate=True)
        self.render()
        self._after_step(out["changes"])
        self._autosave()
        cp = st.current_page()
        self.status.emit("Section %s" % (cp["number"] if cp else "-"))

    def _after_step(self, changes):
        """Sounds, popups and pickup effects for what just happened."""
        snd = audio.sounds()
        played = 0
        for f in engine.meter_sounds(self.adv, changes) + engine.pickup_sounds(self.adv, changes):
            if played < 3:
                snd.play(self.advobj.abs_file(f))
                played += 1
        c = theme.colors(self.adv)
        queued = set()

        def pop_item(m, ev, pop, sound=""):
            return {"image": self.advobj.abs_file(pop["image"]), "caption": pop["caption"], "anim": pop["anim"],
                    "duration_ms": pop["duration_ms"], "sound": self.advobj.abs_file(sound or pop["sound"]),
                    "ink": c["ink"], "meter": m["id"], "event": ev}
        for fr in getattr(self.state, "fired_rules", []):
            a, r, ev = fr["attr"], fr["rule"], fr["event"]
            if r["sound"]:
                snd.play(self.advobj.abs_file(r["sound"]))
            if r["show_popup"] and "popups" in a and (a["id"], ev) not in queued:
                queued.add((a["id"], ev))
                self.overlay.enqueue(pop_item(a, ev, a["popups"][ev]))
        for m, ev, pop in engine.meter_popups(self.adv, changes):
            if (m["id"], ev) not in queued:
                queued.add((m["id"], ev))
                self.overlay.enqueue(pop_item(m, ev, pop))

    def item_clicked(self, iid: str):
        if not self.state:
            return
        dlg = ItemDialog(self.adv, self.advobj, self.state, iid, self)
        if dlg.exec_() and dlg.choice_index >= 0 and self.state.status == "playing":
            self.choose(dlg.choice_index)

    def _autosave(self):
        if not self.autosave or not self.advobj or not self.advobj.path or self.from_editor:
            return
        try:
            bundle.write_save(self.state.to_save(self.advobj.path, "Autosave"), auto=True)
        except OSError as e:
            log.warning("autosave failed: %s", e)

    def save_game(self):
        if not self.state:
            return
        if not self.advobj.path:
            QMessageBox.information(self, "Save game", "Save the adventure itself first (File \u2192 Save), "
                                    "so the saved game knows which adventure it belongs to.")
            return
        cp = self.state.current_page()
        try:
            p = bundle.write_save(self.state.to_save(self.advobj.path, "Section %d" % (cp["number"] if cp else 0)))
        except OSError as e:
            QMessageBox.warning(self, "Save game", "Couldn't save the game:\n%s" % e)
            return
        self.status.emit("Game saved (%s)" % p.rsplit("/", 1)[-1])

    def toggle_mute(self):
        settings.put("mute", not settings.get("mute"))
        if settings.get("mute"):
            audio.sounds().stop_all()
        self._update_mute()

    def _update_mute(self):
        if not settings.effective("sound_on"):
            self.btn_mute.setText("\u266a Sound off")
        else:
            self.btn_mute.setText("\u266a Muted" if settings.get("mute") else "\u266a Sound on")
        self.btn_mute.setToolTip("Mute or unmute sound effects (M)")

    # ------------------------------------------------------------------ sheet sizing
    def _cycle_sheet(self):
        order = ["auto", "full", "compact"]
        cur = settings.get("sheet_mode")
        settings.put("sheet_mode", order[(order.index(cur) + 1) % 3] if cur in order else "auto")
        self._apply_sheet_mode()

    def _apply_sheet_mode(self):
        mode = settings.effective("sheet_mode")
        compact = mode == "compact" or (mode == "auto" and (self.width() < 1150 or self.height() < 760))
        self.sheet.set_compact(compact)
        self.btn_sheet.setText("Sheet: %s" % (mode if mode != "auto" else "auto (%s)" % ("compact" if compact else "full")))
        target = 300 if compact else 400
        target = min(target, max(250, int(self.width() * 0.4)))
        self.sheet_scroll.setMaximumWidth(target + 60)
        total = max(1, self.split.width())
        self.split.setSizes([max(300, total - target), target])

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.overlay.setGeometry(self.rect())
        if self.adv:
            self._apply_sheet_mode()
