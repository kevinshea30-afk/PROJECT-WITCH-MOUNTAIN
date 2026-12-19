"""Builder mode: edit every part of an adventure."""
from __future__ import annotations

import json
import os

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QRadioButton, QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
                             QScrollArea, QSpinBox, QSplitter, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from . import art, bundle, model, theme
from .editwidgets import (ChoiceEditor, ColorButton, EffectsEditor, ImagePicker, LevelIconStrip, PopupEditor, RulesEditor, SoundTable, import_sound)
from . import audio
from .mapview import MapView
from .widgets import AdventureSheet

UNDO_LIMIT = 200


def _scroll(w: QWidget) -> QScrollArea:
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setWidget(w)
    return s


def _hint(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet("color:#6b5330; font-style:italic;")
    return lab


class Editor(QWidget):
    changed = pyqtSignal()
    play_requested = pyqtSignal(str)
    status = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advobj: bundle.Adventure | None = None
        self.adv: dict | None = None
        self.cur_pid = ""
        self._loading = False
        self._undo: list = []
        self._redo: list = []
        self.problems: list = []
        self._commit_timer = QTimer(self)
        self._commit_timer.setSingleShot(True)
        self._commit_timer.setInterval(500)
        self._commit_timer.timeout.connect(self._commit)
        self._check_timer = QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.setInterval(700)
        self._check_timer.timeout.connect(self.run_check)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self._build_adventure_tab()
        self._build_character_tab()
        self._build_meters_tab()
        self._build_items_tab()
        self._build_endings_tab()
        self._build_pages_tab()
        self.map = MapView()
        self.map.open_page.connect(self.open_page)
        self.map.moved.connect(self.touch_quiet)
        self.tabs.addTab(self.map, "Map")
        self._build_check_tab()
        self.tabs.currentChanged.connect(self._tab_changed)

    # ================================================================== adventure tab
    def _build_adventure_tab(self):
        w = QWidget()
        g = QGridLayout(w)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 2)
        meta = QGroupBox("Title page")
        f = QFormLayout(meta)
        self.a_title = QLineEdit()
        self.a_author = QLineEdit()
        self.a_desc = QPlainTextEdit()
        self.a_desc.setFixedHeight(90)
        self.a_desc.setPlaceholderText("A sentence or two shown in the adventure library.")
        f.addRow("Title", self.a_title)
        f.addRow("Author", self.a_author)
        f.addRow("Description", self.a_desc)
        self.a_title.textEdited.connect(lambda t: self._set(self.adv["meta"], "title", t))
        self.a_author.textEdited.connect(lambda t: self._set(self.adv["meta"], "author", t))
        self.a_desc.textChanged.connect(lambda: self._set(self.adv["meta"], "description", self.a_desc.toPlainText()))
        g.addWidget(meta, 0, 0)

        cov = QGroupBox("Cover picture")
        cv = QVBoxLayout(cov)
        self.a_cover = ImagePicker(QSize(170, 240), "cover", self._ph_cover)
        self.a_cover.changed.connect(lambda rel: self._set(self.adv["meta"], "cover", rel))
        cv.addWidget(self.a_cover)
        g.addWidget(cov, 0, 1, 2, 1)

        rules = QGroupBox("Rules")
        rf = QFormLayout(rules)
        self.r_dice = QSpinBox()
        self.r_dice.setRange(1, 6)
        self.r_sides = QSpinBox()
        self.r_sides.setRange(2, 20)
        dh = QHBoxLayout()
        dh.addWidget(self.r_dice)
        dh.addWidget(QLabel("dice with"))
        dh.addWidget(self.r_sides)
        dh.addWidget(QLabel("sides"))
        dh.addStretch(1)
        rf.addRow("Dice tests roll", dh)
        self.r_mode = QComboBox()
        self.r_mode.addItem("Roll equal to or under the stat (Fighting Fantasy style)", "roll_under")
        self.r_mode.addItem("Roll + stat must reach the choice's target number", "roll_over")
        rf.addRow("A test succeeds if", self.r_mode)
        self.r_label = QLineEdit()
        self.r_label.setToolTip("{stat} is replaced by the stat's name, e.g. 'Test your Luck'")
        rf.addRow("Test wording", self.r_label)
        sw = QHBoxLayout()
        self.r_succ = QLineEdit()
        self.r_fail = QLineEdit()
        sw.addWidget(self.r_succ)
        sw.addWidget(self.r_fail)
        rf.addRow("Success / failure words", sw)
        self.r_turn = QLineEdit()
        self.r_turn.setToolTip("Added to every choice: 'If you wish to ..., turn to 213.'")
        rf.addRow("Choices end with", self.r_turn)
        gh = QHBoxLayout()
        self.r_gold_on = QCheckBox("Use money")
        self.r_gold_name = QLineEdit()
        self.r_gold_start = QSpinBox()
        self.r_gold_start.setRange(0, 99999)
        gh.addWidget(self.r_gold_on)
        gh.addWidget(QLabel("called"))
        gh.addWidget(self.r_gold_name)
        gh.addWidget(QLabel("start with"))
        gh.addWidget(self.r_gold_start)
        rf.addRow("Money", gh)
        self.r_items = QLineEdit()
        rf.addRow("Inventory heading", self.r_items)
        g.addWidget(rules, 1, 0)

        look = QGroupBox("Look (theme accents)")
        lf = QFormLayout(look)
        self.t_accent = ColorButton()
        self.t_ink = ColorButton()
        self.t_paper = ColorButton()
        self.t_font = QComboBox()
        self.t_font.addItem("Blackletter (UnifrakturMaguntia)", "blackletter")
        self.t_font.addItem("Old-style capitals (IM FELL English SC)", "serif")
        self.t_tex = QCheckBox("Aged-paper texture")
        lf.addRow("Accent (choices, meters)", self.t_accent)
        lf.addRow("Ink", self.t_ink)
        lf.addRow("Paper", self.t_paper)
        lf.addRow("Heading font", self.t_font)
        lf.addRow("", self.t_tex)
        g.addWidget(look, 2, 0, 1, 2)
        g.setRowStretch(3, 1)

        self.r_dice.valueChanged.connect(lambda v: self._set(self.adv["rules"], "dice_count", v))
        self.r_sides.valueChanged.connect(lambda v: self._set(self.adv["rules"], "dice_sides", v))
        self.r_mode.currentIndexChanged.connect(lambda: self._set(self.adv["rules"], "test_mode", self.r_mode.currentData()))
        self.r_label.textEdited.connect(lambda t: self._set(self.adv["rules"], "test_label", t or "Test your {stat}"))
        self.r_succ.textEdited.connect(lambda t: self._set(self.adv["rules"], "success_word", t))
        self.r_fail.textEdited.connect(lambda t: self._set(self.adv["rules"], "failure_word", t))
        self.r_turn.textEdited.connect(lambda t: self._set(self.adv["rules"], "turn_phrase", t or "turn to"))
        self.r_gold_on.toggled.connect(lambda v: self._set(self.adv["rules"], "gold_enabled", v))
        self.r_gold_name.textEdited.connect(lambda t: self._set(self.adv["rules"], "gold_name", t or "Gold"))
        self.r_gold_start.valueChanged.connect(lambda v: self._set(self.adv["rules"], "gold_start", v))
        self.r_items.textEdited.connect(lambda t: self._set(self.adv["rules"], "items_label", t or "Equipment"))
        self.t_accent.changed.connect(lambda v: self._set(self.adv["theme"], "accent", v))
        self.t_ink.changed.connect(lambda v: self._set(self.adv["theme"], "ink", v))
        self.t_paper.changed.connect(lambda v: self._set(self.adv["theme"], "paper", v))
        self.t_font.currentIndexChanged.connect(lambda: self._set(self.adv["theme"], "heading_font", self.t_font.currentData()))
        self.t_tex.toggled.connect(lambda v: self._set(self.adv["theme"], "texture", v))
        self.tabs.addTab(_scroll(w), "Adventure")

    def _load_adventure_tab(self):
        a = self.adv
        self.a_title.setText(a["meta"]["title"])
        self.a_author.setText(a["meta"]["author"])
        self.a_desc.setPlainText(a["meta"]["description"])
        self.a_cover.set_value(self.advobj, a["meta"]["cover"])
        r = a["rules"]
        self.r_dice.setValue(r["dice_count"])
        self.r_sides.setValue(r["dice_sides"])
        self.r_mode.setCurrentIndex(max(0, self.r_mode.findData(r["test_mode"])))
        self.r_label.setText(r["test_label"])
        self.r_succ.setText(r["success_word"])
        self.r_fail.setText(r["failure_word"])
        self.r_turn.setText(r["turn_phrase"])
        self.r_gold_on.setChecked(r["gold_enabled"])
        self.r_gold_name.setText(r["gold_name"])
        self.r_gold_start.setValue(r["gold_start"])
        self.r_items.setText(r["items_label"])
        t = a["theme"]
        self.t_accent.set_value(t["accent"])
        self.t_ink.set_value(t["ink"])
        self.t_paper.set_value(t["paper"])
        self.t_font.setCurrentIndex(max(0, self.t_font.findData(t["heading_font"])))
        self.t_tex.setChecked(t["texture"])

    # ================================================================== character tab
    def _build_character_tab(self):
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        v = QVBoxLayout(left)
        top = QHBoxLayout()
        self.c_portrait = ImagePicker(QSize(180, 240), "portrait", self._ph_portrait)
        self.c_portrait.changed.connect(lambda rel: self._set(self.adv["character"], "portrait", rel))
        pg = QGroupBox("Portrait")
        QVBoxLayout(pg).addWidget(self.c_portrait)
        top.addWidget(pg)
        nf = QGroupBox("The hero")
        nfl = QFormLayout(nf)
        self.c_name = QLineEdit()
        self.c_bio = QPlainTextEdit()
        self.c_bio.setPlaceholderText("A short biography shown on the Adventure Sheet.")
        nfl.addRow("Name", self.c_name)
        nfl.addRow("Short bio", self.c_bio)
        self.c_name.textEdited.connect(lambda t: self._set(self.adv["character"], "name", t))
        self.c_bio.textChanged.connect(lambda: self._set(self.adv["character"], "bio", self.c_bio.toPlainText()))
        top.addWidget(nf, 1)
        v.addLayout(top)
        sg = QGroupBox("Stats (fixed scores; choices can still raise or lower them)")
        sgl = QGridLayout(sg)
        for col, h in enumerate(("Icon", "Name", "Value", "Lowest", "Highest")):
            sgl.addWidget(QLabel("<b>%s</b>" % h), 0, col)
        self.c_stats = []
        for i in range(3):
            icon = ImagePicker(QSize(54, 54), "stat-icon", lambda i=i: self._ph_stat(i), vertical=False)
            name = QLineEdit()
            val = QSpinBox()
            lo = QSpinBox()
            hi = QSpinBox()
            for sp in (val, lo, hi):
                sp.setRange(-model.RANGE_LIMIT, model.RANGE_LIMIT)
            sgl.addWidget(icon, i + 1, 0)
            sgl.addWidget(name, i + 1, 1)
            sgl.addWidget(val, i + 1, 2)
            sgl.addWidget(lo, i + 1, 3)
            sgl.addWidget(hi, i + 1, 4)
            icon.changed.connect(lambda rel, i=i: self._set(self.adv["character"]["stats"][i], "icon", rel))
            name.textEdited.connect(lambda t, i=i: self._set(self.adv["character"]["stats"][i], "name", t or "Stat %d" % (i + 1)))
            val.valueChanged.connect(lambda x, i=i: self._set_ranged("stats", i, "value", x))
            lo.valueChanged.connect(lambda x, i=i: self._set_ranged("stats", i, "min", x))
            hi.valueChanged.connect(lambda x, i=i: self._set_ranged("stats", i, "max", x))
            self.c_stats.append((icon, name, val, lo, hi))
        v.addWidget(sg)
        rg = QGroupBox("Stat threshold rules (optional)")
        rgl = QVBoxLayout(rg)
        rgl.addWidget(_hint("If choices raise or lower a stat, a rule can end the adventure or jump to a page when it "
                            "reaches a value, e.g. 'When Charisma rises to 10 → Ending: Secret Ending'."))
        self.c_rules = []
        for i in range(3):
            lab = QLabel()
            re_ = RulesEditor()
            re_.changed.connect(self._rules_changed)
            rgl.addWidget(lab)
            rgl.addWidget(re_)
            self.c_rules.append((lab, re_))
        v.addWidget(rg)
        v.addWidget(_hint("The starting inventory is set on the Items tab; meters (levels, icons, sounds, popups, rules) "
                          "are on the Meters tab."))
        v.addStretch(1)
        split.addWidget(_scroll(left))
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.addWidget(QLabel("<b>Preview</b> (as the player will see it):"))
        self.c_preview = AdventureSheet()
        rv.addWidget(_scroll(self.c_preview), 1)
        split.addWidget(right)
        split.setSizes([700, 420])
        self.tabs.addTab(split, "Character")

    def _load_character_tab(self):
        ch = self.adv["character"]
        self.c_portrait.set_value(self.advobj, ch["portrait"])
        self.c_name.setText(ch["name"])
        self.c_bio.setPlainText(ch["bio"])
        for (icon, name, val, lo, hi), s in zip(self.c_stats, ch["stats"]):
            icon.set_value(self.advobj, s["icon"])
            name.setText(s["name"])
            lo.setValue(s["min"])
            hi.setValue(s["max"])
            val.setValue(s["value"])
        for (lab, re_), s in zip(self.c_rules, ch["stats"]):
            lab.setText("<b>%s</b>" % s["name"])
            re_.set_value(self.advobj, s)
        self.c_preview.set_adventure(self.adv, self.advobj.abs_file)

    def _rules_changed(self):
        self.touch()

    def _start_item_toggled_unused(self, li):
        iid = li.data(Qt.UserRole)
        if self._loading or not iid:
            return
        lst = self.adv["character"]["starting_items"]
        if li.checkState() == Qt.Checked and iid not in lst:
            lst.append(iid)
        elif li.checkState() != Qt.Checked and iid in lst:
            lst.remove(iid)
        self.touch()

    def _set_ranged(self, group: str, i: int, key: str, v: int):
        if self._loading:
            return
        a = self.adv["character"][group][i]
        a[key] = v
        if a["max"] <= a["min"]:
            if key == "min":
                a["max"] = a["min"] + 1
            else:
                a["min"] = a["max"] - 1
        vk = "value" if group == "stats" else "start"
        a[vk] = max(a["min"], min(a["max"], a[vk]))
        if group == "meters":
            a["level_icons"] = {k: r for k, r in a["level_icons"].items() if a["min"] <= int(k) <= a["max"]}
        self.touch()
        if key in ("min", "max"):
            QTimer.singleShot(0, self._reload_current_tab)

    # ================================================================== meters tab
    def _build_meters_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(_hint("Meters go up and down during play (think hit points or magic). Each has a base icon, "
                          "an optional icon for every level (a level with no picture of its own uses the nearest lower "
                          "level's picture, then the base icon), threshold rules that end the adventure or jump to a page "
                          "(e.g. 0 → Death, 10 → Victory), sound effects, and big popups at its maximum and minimum."))
        self.m_rows = []
        for i in range(3):
            gb = QGroupBox("Meter %d" % (i + 1))
            gl = QVBoxLayout(gb)
            r1 = QHBoxLayout()
            icon = ImagePicker(QSize(56, 56), "meter-icon", lambda i=i: self._ph_meter(i), vertical=False)
            name = QLineEdit()
            name.setMaximumWidth(180)
            start = QSpinBox()
            lo = QSpinBox()
            hi = QSpinBox()
            for sp in (start, lo, hi):
                sp.setRange(-model.RANGE_LIMIT, model.RANGE_LIMIT)
            r1.addWidget(icon)
            for lab, wd in (("Name", name), ("Start", start), ("Lowest", lo), ("Highest", hi)):
                r1.addWidget(QLabel(lab))
                r1.addWidget(wd)
            r1.addStretch(1)
            gl.addLayout(r1)
            gl.addWidget(QLabel("<b>Threshold rules</b> (checked after each choice's effects; the first matching rule wins):"))
            rules = RulesEditor()
            rules.changed.connect(self._rules_changed)
            gl.addWidget(rules)
            lvl_lab = QLabel("<b>Icon for each level</b> (click a level to choose its picture, right-click to clear; "
                             "faded = borrowed from a lower level):")
            lvl_lab.setWordWrap(True)
            gl.addWidget(lvl_lab)
            r2 = QHBoxLayout()
            shape = QComboBox()
            for s in art.VESSELS:
                shape.addItem(s.capitalize(), s)
            col = ColorButton()
            gen = QPushButton("Generate placeholder set")
            gen.setToolTip("Draws a JPG for every second level showing the meter's fill (replaces the level pictures)")
            clr = QPushButton("Clear levels")
            for x in (QLabel("Shape"), shape, QLabel("Colour"), col, gen, clr):
                r2.addWidget(x)
            r2.addStretch(1)
            gl.addLayout(r2)
            strip = LevelIconStrip()
            gl.addWidget(strip)
            gl.addWidget(QLabel("<b>Sound effects</b>:"))
            snd = SoundTable()
            gl.addWidget(snd)
            gl.addWidget(QLabel("<b>Big popups</b> (flash over the page; players click to dismiss; queued if several happen):"))
            pops = {}
            for ev in ("max", "min"):
                pe = PopupEditor(ev, lambda i=i, ev=ev: self._ph_popup(i, ev))
                pe.changed.connect(self.touch)
                gl.addWidget(pe)
                pops[ev] = pe
            v.addWidget(gb)
            icon.changed.connect(lambda rel, i=i: self._set(self.adv["character"]["meters"][i], "icon", rel, reload=True))
            name.textEdited.connect(lambda t, i=i: self._set(self.adv["character"]["meters"][i], "name", t or "Meter %d" % (i + 1)))
            start.valueChanged.connect(lambda x, i=i: self._set_ranged("meters", i, "start", x))
            lo.valueChanged.connect(lambda x, i=i: self._set_ranged("meters", i, "min", x))
            hi.valueChanged.connect(lambda x, i=i: self._set_ranged("meters", i, "max", x))
            strip.changed.connect(self.touch)
            snd.changed.connect(self.touch)
            gen.clicked.connect(lambda _=False, i=i, shape=shape, col=col: self._gen_levels(i, shape.currentData(), col.value))
            clr.clicked.connect(lambda _=False, i=i: self._clear_levels(i))
            self.m_rows.append(dict(icon=icon, name=name, start=start, lo=lo, hi=hi, rules=rules, strip=strip,
                                    snd=snd, shape=shape, col=col, box=gb, pops=pops))
        v.addStretch(1)
        self.tabs.addTab(_scroll(w), "Meters")

    def _load_meters_tab(self):
        for i, (row, m) in enumerate(zip(self.m_rows, self.adv["character"]["meters"])):
            row["box"].setTitle("Meter %d: %s" % (i + 1, m["name"]))
            row["icon"].set_value(self.advobj, m["icon"])
            row["name"].setText(m["name"])
            row["lo"].setValue(m["min"])
            row["hi"].setValue(m["max"])
            row["start"].setValue(m["start"])
            row["rules"].set_value(self.advobj, m)
            row["strip"].set_value(self.advobj, m)
            row["snd"].set_value(self.advobj, m)
            for ev, pe in row["pops"].items():
                pe.set_value(self.advobj, m)
            shape = art.DEFAULT_SHAPES.get(m["id"], "bottle")
            row["shape"].setCurrentIndex(max(0, row["shape"].findData(shape)))
            if not row["col"].value or row["col"].value == "#000000":
                row["col"].set_value(art.VESSEL_COLOURS[shape])

    def _gen_levels(self, i, shape, colour):
        m = self.adv["character"]["meters"][i]
        m["level_icons"] = art.meter_level_placeholders(self.advobj, m, shape, colour)
        self.touch()
        self._reload_current_tab()

    def _clear_levels(self, i):
        self.adv["character"]["meters"][i]["level_icons"] = {}
        self.touch()
        self._reload_current_tab()

    # ================================================================== items tab
    def _build_items_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(_hint("The item catalogue. Pages and choices can give or take items, choices can require them or be "
                          "item-use options (shown only while the item is held, keeping or using it up), and held items "
                          "appear as icons in the Adventure Sheet's grid. Stackable items can be held several times."))
        top = QHBoxLayout()
        top.addWidget(QLabel("Default pickup sound:"))
        self.i_pick = QToolButton()
        self.i_pick.setPopupMode(QToolButton.MenuButtonPopup)
        self.i_pick_menu = QMenu(self.i_pick)
        self.i_pick.setMenu(self.i_pick_menu)
        self.i_pick.clicked.connect(lambda: self._pickup_sound(None))
        top.addWidget(self.i_pick)
        top.addStretch(1)
        add = QPushButton("+ Add item")
        add.clicked.connect(self._add_item)
        top.addWidget(add)
        v.addLayout(top)
        self.i_rows_host = QWidget()
        self.i_rows = QVBoxLayout(self.i_rows_host)
        self.i_rows.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.i_rows_host)
        v.addStretch(1)
        self.tabs.addTab(_scroll(w), "Items")

    def _pickup_sound(self, path, clear=False):
        if clear:
            self.adv["rules"]["pickup_sound"] = ""
        else:
            rel = import_sound(self, self.advobj, "pickup", path)
            if not rel:
                return
            self.adv["rules"]["pickup_sound"] = rel
        self.touch()
        self._load_items_tab()

    def _load_items_tab(self):
        ps = self.adv["rules"]["pickup_sound"]
        self.i_pick.setText(os.path.basename(ps) if ps else "(none)")
        self.i_pick_menu.clear()
        self.i_pick_menu.addAction("No sound", lambda: self._pickup_sound(None, clear=True))
        bdir = audio.builtin_sounds_dir()
        if os.path.isdir(bdir):
            for name in sorted(os.listdir(bdir)):
                self.i_pick_menu.addAction("Built-in: " + name, lambda name=name: self._pickup_sound(os.path.join(bdir, name)))
        while self.i_rows.count():
            wd = self.i_rows.takeAt(0).widget()
            if wd:
                wd.deleteLater()
        if not self.adv["items"]:
            self.i_rows.addWidget(_hint("No items yet. Press '+ Add item'."))
        for it in self.adv["items"]:
            self.i_rows.addWidget(self._item_row(it))

    def _item_row(self, it: dict) -> QWidget:
        box = QGroupBox()
        g = QGridLayout(box)
        icon = ImagePicker(QSize(64, 64), "item-" + it["name"], lambda it=it: self._ph_item(it), vertical=False)
        icon.set_value(self.advobj, it["icon"])
        icon.changed.connect(lambda rel, it=it: self._set(it, "icon", rel))
        kind = QComboBox()
        for k in art.ITEM_KINDS:
            kind.addItem("Placeholder: " + k, k)
        kind.setCurrentIndex(max(0, kind.findData(art.guess_item_kind(it["name"]))))
        kind.setToolTip("Which sketch the 'Placeholder' button draws")
        icon.kind_combo = kind
        name = QLineEdit(it["name"])
        desc = QLineEdit(it["description"])
        desc.setPlaceholderText("Description (shown in the item's tooltip and details)")
        stack = QCheckBox("Stackable")
        stack.setToolTip("Can be held more than once (e.g. 3 Healing Potions)")
        stack.setChecked(it["stackable"])
        start = QSpinBox()
        start.setRange(0, 99 if it["stackable"] else 1)
        start.setValue(self.adv["character"]["starting_items"].count(it["id"]))
        start.setToolTip("How many the hero starts with")
        snd = QToolButton()
        snd.setText(os.path.basename(it["sound"]) if it["sound"] else "Pickup sound…")
        snd.setPopupMode(QToolButton.MenuButtonPopup)
        m = QMenu(snd)
        m.addAction("Use the default pickup sound", lambda it=it: self._item_sound(it, ""))
        bdir = audio.builtin_sounds_dir()
        if os.path.isdir(bdir):
            for nm in sorted(os.listdir(bdir)):
                m.addAction("Built-in: " + nm, lambda nm=nm, it=it: self._item_sound(it, None, os.path.join(bdir, nm)))
        snd.setMenu(m)
        snd.clicked.connect(lambda _=False, it=it: self._item_sound(it, None))
        rm = QPushButton("Delete")
        g.addWidget(icon, 0, 0, 2, 1)
        g.addWidget(QLabel("Name"), 0, 1)
        g.addWidget(name, 0, 2)
        g.addWidget(stack, 0, 3)
        g.addWidget(QLabel("Start with"), 0, 4)
        g.addWidget(start, 0, 5)
        g.addWidget(rm, 0, 6)
        g.addWidget(QLabel("About"), 1, 1)
        g.addWidget(desc, 1, 2)
        g.addWidget(kind, 1, 3)
        g.addWidget(snd, 1, 4, 1, 3)
        g.setColumnStretch(2, 1)
        name.textEdited.connect(lambda t, it=it: self._set(it, "name", t.strip() or "Item"))
        desc.textEdited.connect(lambda t, it=it: self._set(it, "description", t))

        def stack_toggled(on, it=it, start=start):
            it["stackable"] = on
            start.setMaximum(99 if on else 1)
            if not on:
                self._set_start_count(it, min(1, start.value()))
            self.touch()
        stack.toggled.connect(stack_toggled)
        start.valueChanged.connect(lambda n, it=it: self._set_start_count(it, n))
        rm.clicked.connect(lambda _=False, it=it: self._del_item(it))
        return box

    def _set_start_count(self, it, n):
        lst = [x for x in self.adv["character"]["starting_items"] if x != it["id"]]
        self.adv["character"]["starting_items"] = lst + [it["id"]] * n
        self.touch()

    def _item_sound(self, it, rel, path=None):
        if rel is None:
            rel = import_sound(self, self.advobj, "item-" + model.slug(it["name"]), path)
            if not rel:
                return
        it["sound"] = rel
        self.touch()
        self._load_items_tab()

    def _ph_item(self, it):
        kind = None
        for i in range(self.i_rows.count()):
            box = self.i_rows.itemAt(i).widget()
            for pk in box.findChildren(ImagePicker) if box else []:
                if getattr(pk, "kind_combo", None) is not None and pk.hint == "item-" + it["name"]:
                    kind = pk.kind_combo.currentData()
        return art.item_placeholder(self.advobj, it, kind)

    def _add_item(self):
        it = model.new_item("New item %d" % (len(self.adv["items"]) + 1))
        it["icon"] = art.item_placeholder(self.advobj, it, "generic")
        self.adv["items"].append(it)
        self.touch()
        self._load_items_tab()

    def _del_item(self, it):
        if QMessageBox.question(self, "Delete item", "Delete '%s'? Pages and choices that use it will stop using it."
                                % it["name"]) != QMessageBox.Yes:
            return
        model.delete_item(self.adv, it["id"])
        self.touch()
        self._load_items_tab()

    # ================================================================== endings tab
    def _build_endings_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(_hint("Every adventure has four ending screens. Pages, choices and threshold rules can lead to any of "
                          "them. Each shows its full-screen picture with an animation, plays its sound, and gives a final "
                          "Adventure Sheet summary with Play Again and Back to Library."))
        self.e_rows = []
        for i in range(4):
            gb = QGroupBox()
            g = QGridLayout(gb)
            img = ImagePicker(QSize(192, 120), "ending", lambda i=i: self._ph_ending(i), vertical=True)
            name = QLineEdit()
            title = QLineEdit()
            anim = QComboBox()
            for k, lab in (("rise", "Rise with a golden glow (victory)"), ("shake_red", "Shake, fade to red and black (death)"),
                           ("dim", "Slowly dim (defeat)"), ("shimmer", "Spin in with a shimmer (secret)"), ("none", "No motion")):
                anim.addItem(lab, k)
            snd = QToolButton()
            snd.setPopupMode(QToolButton.MenuButtonPopup)
            snd.setMinimumWidth(170)
            menu = QMenu(snd)
            snd.setMenu(menu)
            play = QToolButton()
            play.setText("▶")
            text = QPlainTextEdit()
            text.setFixedHeight(80)
            text.setPlaceholderText("Your own words: how the player won, lost or died.")
            g.addWidget(img, 0, 0, 5, 1)
            g.addWidget(QLabel("Name"), 0, 1)
            g.addWidget(name, 0, 2, 1, 3)
            g.addWidget(QLabel("Title"), 1, 1)
            g.addWidget(title, 1, 2, 1, 3)
            g.addWidget(QLabel("Motion"), 2, 1)
            g.addWidget(anim, 2, 2)
            g.addWidget(QLabel("Sound"), 2, 3)
            hs = QHBoxLayout()
            hs.addWidget(snd)
            hs.addWidget(play)
            g.addLayout(hs, 2, 4)
            g.addWidget(QLabel("Text"), 3, 1)
            g.addWidget(text, 3, 2, 2, 3)
            g.setColumnStretch(2, 1)
            v.addWidget(gb)
            img.changed.connect(lambda rel, i=i: self._set(self.adv["endings"][i], "image", rel))
            name.textEdited.connect(lambda t, i=i: self._set(self.adv["endings"][i], "name", t or self.adv["endings"][i]["id"].capitalize()))
            title.textEdited.connect(lambda t, i=i: self._set(self.adv["endings"][i], "title", t))
            anim.currentIndexChanged.connect(lambda _x, i=i, anim=anim: self._set(self.adv["endings"][i], "anim", anim.currentData()))
            text.textChanged.connect(lambda i=i, text=text: self._set(self.adv["endings"][i], "text", text.toPlainText()))
            snd.clicked.connect(lambda _=False, i=i: self._ending_sound(i, None))
            play.clicked.connect(lambda _=False, i=i: audio.sounds().play(self.advobj.abs_file(self.adv["endings"][i]["sound"])))
            self.e_rows.append(dict(box=gb, img=img, name=name, title=title, anim=anim, snd=snd, menu=menu, text=text))
        v.addStretch(1)
        self.tabs.addTab(_scroll(w), "Endings")

    def _load_endings_tab(self):
        for i, (row, e) in enumerate(zip(self.e_rows, self.adv["endings"])):
            row["box"].setTitle("Ending %d: %s" % (i + 1, e["name"]))
            row["img"].set_value(self.advobj, e["image"])
            row["name"].setText(e["name"])
            row["title"].setText(e["title"])
            row["anim"].setCurrentIndex(max(0, row["anim"].findData(e["anim"])))
            if row["text"].toPlainText() != e["text"]:
                row["text"].setPlainText(e["text"])
            row["snd"].setText(os.path.basename(e["sound"]) if e["sound"] else "(no sound)")
            m = row["menu"]
            m.clear()
            m.addAction("No sound", lambda i=i: self._ending_sound(i, ""))
            bdir = audio.builtin_sounds_dir()
            if os.path.isdir(bdir):
                for nm in sorted(os.listdir(bdir)):
                    m.addAction("Built-in: " + nm, lambda nm=nm, i=i: self._ending_sound(i, None, os.path.join(bdir, nm)))

    def _ending_sound(self, i, rel, path=None):
        e = self.adv["endings"][i]
        if rel is None:
            rel = import_sound(self, self.advobj, "ending-" + e["id"], path)
            if not rel:
                return
        e["sound"] = rel
        self.touch()
        self._load_endings_tab()

    def _ph_ending(self, i):
        return art.ending_placeholder(self.advobj, self.adv["endings"][i])

    # ================================================================== pages tab
    def _build_pages_tab(self):
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        self.p_filter = QLineEdit()
        self.p_filter.setPlaceholderText("Find a page (number or words)\u2026")
        self.p_filter.textChanged.connect(self._fill_page_list)
        lv.addWidget(self.p_filter)
        self.p_list = QListWidget()
        self.p_list.currentItemChanged.connect(self._page_selected)
        lv.addWidget(self.p_list, 1)
        bg = QGridLayout()
        self.b_add = QPushButton("+ Add page")
        self.b_dup = QPushButton("Duplicate")
        self.b_del = QPushButton("Delete")
        self.b_start = QPushButton("\u2605 Set as start")
        self.b_add.clicked.connect(self.add_page)
        self.b_dup.clicked.connect(self.duplicate_page)
        self.b_del.clicked.connect(self.delete_page)
        self.b_start.clicked.connect(self.set_start)
        self.b_ins = QPushButton("+ Insert after")
        self.b_ins.setToolTip("Add a new section straight after this one; later section numbers move up by one "
                              "(links can't break, and 'turn to N' in your text is updated)")
        self.b_renum = QPushButton("Renumber…")
        self.b_renum.setToolTip("Renumber all sections in order, in reading order, or shuffled Fighting Fantasy style")
        self.b_ins.clicked.connect(self.insert_page)
        self.b_renum.clicked.connect(self.renumber_dialog)
        bg.addWidget(self.b_add, 0, 0)
        bg.addWidget(self.b_ins, 0, 1)
        bg.addWidget(self.b_dup, 1, 0)
        bg.addWidget(self.b_del, 1, 1)
        bg.addWidget(self.b_start, 2, 0)
        bg.addWidget(self.b_renum, 2, 1)
        lv.addLayout(bg)
        lv.addWidget(_hint("\u2605 start \u00b7 \u2691V/D/D/S leads to an ending \u00b7 \u26a0 has a problem"))
        split.addWidget(left)

        form = QWidget()
        fv = QVBoxLayout(form)
        head = QHBoxLayout()
        self.p_num = QSpinBox()
        self.p_num.setRange(0, 99999)
        self.p_num.setToolTip("The big section number players see, and use in 'turn to ...'")
        f = self.p_num.font()
        f.setPointSize(f.pointSize() + 4)
        f.setBold(True)
        self.p_num.setFont(f)
        self.p_title = QLineEdit()
        self.p_title.setPlaceholderText("Working title (for you; players only see the number)")
        self.p_end = QComboBox()
        self.p_end.addItem("Normal page", "none")
        for eid in model.ENDING_IDS:
            self.p_end.addItem("\u2691 Ends: " + eid.capitalize(), eid)
        self.p_playhere = QPushButton("\u25b6 Play from here")
        self.p_playhere.clicked.connect(lambda: self.play_requested.emit(self.cur_pid))
        head.addWidget(QLabel("Section"))
        head.addWidget(self.p_num)
        head.addWidget(self.p_title, 1)
        head.addWidget(self.p_end)
        head.addWidget(self.p_playhere)
        fv.addLayout(head)
        self.p_links = QLabel()
        self.p_links.setWordWrap(True)
        self.p_links.setTextFormat(Qt.RichText)
        self.p_links.linkActivated.connect(self.open_page)
        fv.addWidget(self.p_links)
        mid = QHBoxLayout()
        pg = QGroupBox("Page picture")
        pgl = QVBoxLayout(pg)
        self.p_image = ImagePicker(QSize(240, 150), "page", self._ph_page)
        self.p_image.changed.connect(lambda rel: self._set_page("image", rel))
        pgl.addWidget(self.p_image)
        mid.addWidget(pg)
        tg = QGroupBox("Passage")
        tgl = QVBoxLayout(tg)
        self.p_text = QPlainTextEdit()
        self.p_text.setPlaceholderText("Write what the reader sees. Leave a blank line between paragraphs.")
        self.p_text.setFont(theme.font(theme.BODY, 13))
        self.p_text.setMinimumHeight(170)
        self.p_text.textChanged.connect(lambda: self._set_page("text", self.p_text.toPlainText()))
        tgl.addWidget(self.p_text)
        mid.addWidget(tg, 1)
        fv.addLayout(mid)
        eg = QGroupBox("On arriving at this page")
        egl = QVBoxLayout(eg)
        self.p_effects = EffectsEditor()
        self.p_effects.changed.connect(self.touch)
        egl.addWidget(self.p_effects)
        fv.addWidget(eg)
        self.p_choices_box = QGroupBox("Choices (2 to 4)")
        cbl = QVBoxLayout(self.p_choices_box)
        self.p_choice_eds = []
        for i in range(model.MAX_CHOICES):
            ce = ChoiceEditor(i)
            ce.changed.connect(self._choice_changed)
            ce.remove.connect(self._remove_choice)
            ce.move.connect(self._move_choice)
            ce.new_page_for.connect(self._new_page_for_link)
            ce.goto_page.connect(self.open_page)
            cbl.addWidget(ce)
            self.p_choice_eds.append(ce)
        self.p_add_choice = QPushButton("+ Add choice")
        self.p_add_choice.clicked.connect(self._add_choice)
        cbl.addWidget(self.p_add_choice)
        self.p_end_note = _hint("This page leads to an ending: after reading it, players get a button that opens that "
                                "ending's full-screen ending screen (set them up on the Endings tab).")
        cbl.addWidget(self.p_end_note)
        fv.addWidget(self.p_choices_box)
        fv.addStretch(1)
        self.p_form_scroll = _scroll(form)
        split.addWidget(self.p_form_scroll)
        split.setSizes([260, 900])
        self.p_num.valueChanged.connect(self._num_changed)
        self.p_title.textEdited.connect(lambda t: self._set_page("title", t, relist=True))
        self.p_end.currentIndexChanged.connect(lambda: self._set_page("ending", self.p_end.currentData(), relist=True, reform=True))
        self.tabs.addTab(split, "Pages")

    def _page_icon(self, p) -> str:
        s = ""
        if p["id"] == self.adv["start_page"]:
            s += "\u2605"
        if p["ending"] != "none":
            s += "\u2691" + p["ending"][:1].upper()
        if any(pr.page_id == p["id"] and pr.level in ("error", "warning") for pr in self.problems):
            s += "\u26a0"
        return s

    def _fill_page_list(self):
        if not self.adv:
            return
        flt = self.p_filter.text().strip().lower()
        self.p_list.blockSignals(True)
        self.p_list.clear()
        sel = None
        for p in sorted(self.adv["pages"], key=lambda q: q["number"]):
            label = "%4d   %s  %s" % (p["number"], p["title"] or "(untitled)", self._page_icon(p))
            if flt and flt not in label.lower() and flt not in p["text"].lower():
                continue
            li = QListWidgetItem(label)
            li.setData(Qt.UserRole, p["id"])
            self.p_list.addItem(li)
            if p["id"] == self.cur_pid:
                sel = li
        if sel:
            self.p_list.setCurrentItem(sel)
        self.p_list.blockSignals(False)

    def _page_selected(self, cur, prev):
        if cur is not None:
            self.cur_pid = cur.data(Qt.UserRole)
            self._load_page_form()

    def _load_page_form(self):
        p = model.page_by_id(self.adv, self.cur_pid)
        self._loading = True
        enabled = p is not None
        for w in (self.p_num, self.p_title, self.p_end, self.p_image, self.p_text, self.p_effects,
                  self.p_choices_box, self.b_dup, self.b_del, self.b_start, self.p_playhere):
            w.setEnabled(enabled)
        if not p:
            self._loading = False
            return
        self.p_num.setValue(p["number"])
        self.p_title.setText(p["title"])
        self.p_end.setCurrentIndex(max(0, self.p_end.findData(p["ending"])))
        self.p_image.set_value(self.advobj, p["image"])
        if self.p_text.toPlainText() != p["text"]:
            self.p_text.setPlainText(p["text"])
        self.p_effects.set_value(self.adv, p["effects"])
        n = len(p["choices"])
        for i, ce in enumerate(self.p_choice_eds):
            ce.setVisible(i < n and p["ending"] == "none")
            if i < n:
                ce.set_value(self.adv, p["choices"][i], i, n)
        self.p_add_choice.setVisible(p["ending"] == "none")
        self.p_add_choice.setEnabled(n < model.MAX_CHOICES)
        self.p_end_note.setVisible(p["ending"] != "none")
        self.b_start.setEnabled(p["id"] != self.adv["start_page"])
        self._update_links_label()
        self._loading = False

    def _update_links_label(self):
        p = model.page_by_id(self.adv, self.cur_pid)
        if not p:
            return
        inc = model.links_to(self.adv, p["id"])
        parts = ["<a href='%s'>%d</a>" % (q["id"], q["number"]) for q, _ in inc]
        txt = "Reached from: " + (", ".join(parts) if parts else "<b style='color:#9c2a2a'>nowhere yet</b>")
        if p["id"] == self.adv["start_page"]:
            txt = "<b>\u2605 This is the start page.</b> " + txt
        self.p_links.setText(txt)

    def _set_page(self, key, value, relist=False, reform=False):
        if self._loading:
            return
        p = model.page_by_id(self.adv, self.cur_pid)
        if not p or p[key] == value:
            return
        p[key] = value
        self.touch()
        if relist:
            self._fill_page_list()
        if reform:
            self._load_page_form()

    def _num_changed(self, v):
        if self._loading:
            return
        other = model.page_by_number(self.adv, v)
        self._set_page("number", v, relist=True)
        if other is not None and other["id"] != self.cur_pid:
            self.status.emit("Section %d is already used by another page - pick a different number." % v)

    def _choice_changed(self):
        self.touch()

    def _add_choice(self):
        p = model.page_by_id(self.adv, self.cur_pid)
        if not p or len(p["choices"]) >= model.MAX_CHOICES:
            return
        p["choices"].append(model.new_choice("If you wish to ", ""))
        self.touch()
        self._load_page_form()
        ce = self.p_choice_eds[len(p["choices"]) - 1]
        ce.text.setFocus()
        ce.text.end(False)

    def _remove_choice(self, i):
        p = model.page_by_id(self.adv, self.cur_pid)
        if p and 0 <= i < len(p["choices"]):
            del p["choices"][i]
            self.touch()
            self._load_page_form()

    def _move_choice(self, i, d):
        p = model.page_by_id(self.adv, self.cur_pid)
        j = i + d
        if p and 0 <= j < len(p["choices"]):
            p["choices"][i], p["choices"][j] = p["choices"][j], p["choices"][i]
            self.touch()
            self._load_page_form()

    def _new_page_for_link(self, callback, label):
        p = self._create_page(title=(label or "").replace("If you wish to", "").strip().capitalize()[:40])
        callback(p["id"])
        self._fill_page_list()
        self.status.emit("Created section %d. Open it from the page list to write it." % p["number"])

    def _create_page(self, title: str = "") -> dict:
        p = model.new_page(model.next_free_number(self.adv), title, "")
        cur = model.page_by_id(self.adv, self.cur_pid)
        if cur and cur.get("map"):
            p["map"] = [cur["map"][0] + 240, cur["map"][1] + 30]
        p["image"] = art.page_placeholder(self.advobj, p)
        self.adv["pages"].append(p)
        self.touch()
        return p

    def add_page(self):
        p = self._create_page()
        p["choices"] = []
        self.cur_pid = p["id"]
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.p_form_scroll.parentWidget()))
        self._fill_page_list()
        self._load_page_form()
        self.p_text.setFocus()

    def insert_page(self):
        cur = model.page_by_id(self.adv, self.cur_pid)
        if not cur:
            return self.add_page()
        p = model.new_page(0, "", "")
        if cur.get("map"):
            p["map"] = [cur["map"][0] + 240, cur["map"][1] + 30]
        model.insert_page_after(self.adv, cur["id"], p)
        p["image"] = art.page_placeholder(self.advobj, p)
        self.cur_pid = p["id"]
        self.touch()
        self.tabs.setCurrentIndex(self._pages_tab_index())
        self._fill_page_list()
        self._load_page_form()
        self.p_text.setFocus()
        self.status.emit("Inserted section %d." % p["number"])

    def renumber_dialog(self):
        if not self.adv:
            return
        dlg = RenumberDialog(self)
        if not dlg.exec_():
            return
        self.flush()
        try:
            n = model.renumber(self.adv, dlg.mode(), dlg.update_text.isChecked(), None, dlg.first.value())
        except ValueError as ex:
            QMessageBox.warning(self, "Renumber", str(ex))
            return
        self.touch()
        self._fill_page_list()
        self._load_page_form()
        self.status.emit("Renumbered %d sections%s. Undo (Ctrl+Z) puts the old numbers back." % (
            len(self.adv["pages"]), (", updated %d 'turn to' references in the text" % n) if n else ""))

    def duplicate_page(self):
        q = model.duplicate_page(self.adv, self.cur_pid)
        if q:
            self.cur_pid = q["id"]
            self.touch()
            self._fill_page_list()
            self._load_page_form()

    def delete_page(self):
        p = model.page_by_id(self.adv, self.cur_pid)
        if not p:
            return
        if len(self.adv["pages"]) <= 1:
            QMessageBox.information(self, "Delete page", "An adventure needs at least one page.")
            return
        inc = model.links_to(self.adv, p["id"])
        msg = "Delete section %d%s?" % (p["number"], (" (%s)" % p["title"]) if p["title"] else "")
        if inc:
            msg += "\n\n%d choice(s) lead here; they will become broken links for you to fix (Check tab)." % len(inc)
        if QMessageBox.question(self, "Delete page", msg) != QMessageBox.Yes:
            return
        order = sorted(self.adv["pages"], key=lambda q: q["number"])
        idx = order.index(p)
        model.delete_page(self.adv, p["id"])
        rest = sorted(self.adv["pages"], key=lambda q: q["number"])
        self.cur_pid = rest[min(idx, len(rest) - 1)]["id"] if rest else ""
        self.touch()
        self._fill_page_list()
        self._load_page_form()

    def set_start(self):
        if model.page_by_id(self.adv, self.cur_pid):
            self.adv["start_page"] = self.cur_pid
            self.touch()
            self._fill_page_list()
            self._load_page_form()

    def open_page(self, pid: str):
        if not model.page_by_id(self.adv, pid):
            return
        self.cur_pid = pid
        self.p_filter.clear()
        self.tabs.setCurrentIndex(self._pages_tab_index())
        self._fill_page_list()
        self._load_page_form()

    def _pages_tab_index(self) -> int:
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == "Pages":
                return i
        return 0

    # ================================================================== check tab
    def _build_check_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        hb = QHBoxLayout()
        self.k_summary = QLabel()
        hb.addWidget(self.k_summary, 1)
        b = QPushButton("Check again")
        b.clicked.connect(self.run_check)
        hb.addWidget(b)
        v.addLayout(hb)
        self.k_list = QListWidget()
        self.k_list.itemDoubleClicked.connect(lambda it: self.open_page(it.data(Qt.UserRole)) if it.data(Qt.UserRole) else None)
        v.addWidget(self.k_list, 1)
        v.addWidget(_hint("Double-click a problem to open its page. Errors stop that part of the adventure from working; "
                          "warnings are probably mistakes (broken links, orphan pages nothing leads to, dead ends)."))
        self.tabs.addTab(w, "Check")

    def run_check(self):
        if not self.adv:
            return
        self.problems = model.check(self.adv, self.advobj.file_exists)
        cnt = model.summary_counts(self.problems)
        self.k_summary.setText("<b>%d error(s), %d warning(s), %d note(s)</b>%s" % (
            cnt["error"], cnt["warning"], cnt["info"],
            "  \u2014 all good, ready to play!" if not cnt["error"] and not cnt["warning"] else ""))
        self.k_list.clear()
        icons = {"error": "\u26d4", "warning": "\u26a0", "info": "\u2139"}
        for pr in sorted(self.problems, key=lambda x: ("error", "warning", "info").index(x.level)):
            it = QListWidgetItem("%s  %s" % (icons[pr.level], pr.message))
            it.setData(Qt.UserRole, pr.page_id or "")
            if pr.level == "error":
                it.setForeground(QColor("#9c1c1c"))
            elif pr.level == "info":
                it.setForeground(QColor("#5a4a2a"))
            self.k_list.addItem(it)
        i = self.tabs.indexOf(self.k_list.parentWidget())
        self.tabs.setTabText(i, "Check (%d)" % (cnt["error"] + cnt["warning"]) if cnt["error"] + cnt["warning"] else "Check \u2714")
        self._fill_page_list()

    def problem_counts(self) -> dict:
        return model.summary_counts(self.problems)

    # ================================================================== placeholders
    def _ph_cover(self):
        return art.cover_placeholder(self.advobj)

    def _ph_portrait(self):
        return art.portrait_placeholder(self.advobj)

    def _ph_stat(self, i):
        return art.stat_icon_placeholder(self.advobj, self.adv["character"]["stats"][i])

    def _ph_meter(self, i):
        return art.meter_base_placeholder(self.advobj, self.adv["character"]["meters"][i])

    def _ph_popup(self, i, ev):
        row = self.m_rows[i]
        return art.popup_placeholder(self.advobj, self.adv["character"]["meters"][i], ev,
                                     row["shape"].currentData(), row["col"].value)

    def _ph_page(self):
        p = model.page_by_id(self.adv, self.cur_pid)
        return art.page_placeholder(self.advobj, p, own=True) if p else ""

    # ================================================================== loading, edits, undo
    def set_adventure(self, advobj: bundle.Adventure) -> None:
        self.advobj = advobj
        self.adv = advobj.data
        self.cur_pid = self.adv["start_page"]
        self._undo = [self._snapshot()]
        self._redo = []
        self.tabs.setCurrentIndex(self._pages_tab_index())
        self.refresh_all()
        self.run_check()

    def refresh_all(self):
        self._loading = True
        try:
            self._load_adventure_tab()
            self._load_character_tab()
            self._load_meters_tab()
            self._load_items_tab()
            self._load_endings_tab()
            if not model.page_by_id(self.adv, self.cur_pid):
                self.cur_pid = self.adv["start_page"]
            self._fill_page_list()
        finally:
            self._loading = False
        self._load_page_form()
        if self.tabs.currentWidget() is self.map:
            self.map.set_adventure(self.adv, self._problem_pages())

    def _problem_pages(self) -> set:
        return {p.page_id for p in self.problems if p.page_id and p.level in ("error", "warning")}

    def _reload_current_tab(self):
        self._tab_changed(self.tabs.currentIndex())

    def _tab_changed(self, i):
        if not self.adv:
            return
        w = self.tabs.widget(i)
        self._loading = True
        try:
            name = self.tabs.tabText(i)
            if name == "Adventure":
                self._load_adventure_tab()
            elif name == "Character":
                self._load_character_tab()
            elif name == "Meters":
                self._load_meters_tab()
            elif name == "Items":
                self._load_items_tab()
            elif name == "Endings":
                self._load_endings_tab()
        finally:
            self._loading = False
        if w is self.map:
            self.map.set_adventure(self.adv, self._problem_pages())
            self.map.fit()
            self.map.select_page(self.cur_pid)
        elif self.tabs.tabText(i) == "Pages":
            self._fill_page_list()
            self._load_page_form()
        elif self.tabs.tabText(i).startswith("Check"):
            self.run_check()

    def _set(self, d: dict, key: str, value, reload: bool = False):
        if self._loading or d.get(key) == value:
            return
        d[key] = value
        self.touch()
        if reload:
            QTimer.singleShot(0, self._reload_current_tab)

    def touch(self):
        if self._loading or not self.advobj:
            return
        self.advobj.dirty = True
        self._commit_timer.start()
        self._check_timer.start()
        if self.tabs.tabText(self.tabs.currentIndex()) == "Character":
            self.c_preview.set_adventure(self.adv, self.advobj.abs_file)
        self.changed.emit()

    def touch_quiet(self):
        self.touch()

    def _snapshot(self) -> str:
        return json.dumps(self.adv, sort_keys=True)

    def _commit(self):
        snap = self._snapshot()
        if not self._undo or self._undo[-1] != snap:
            self._undo.append(snap)
            self._undo = self._undo[-UNDO_LIMIT:]
            self._redo = []

    def flush(self):
        if self._commit_timer.isActive():
            self._commit_timer.stop()
            self._commit()

    def can_undo(self) -> bool:
        return len(self._undo) > 1 or self._commit_timer.isActive()

    def undo(self):
        self.flush()
        if len(self._undo) <= 1:
            return
        self._redo.append(self._undo.pop())
        self._restore(self._undo[-1])
        self.status.emit("Undone")

    def redo(self):
        self.flush()
        if not self._redo:
            return
        snap = self._redo.pop()
        self._undo.append(snap)
        self._restore(snap)
        self.status.emit("Redone")

    def _restore(self, snap: str):
        data = json.loads(snap)
        self.adv.clear()
        self.adv.update(data)
        self.advobj.dirty = True
        self.refresh_all()
        self._reload_current_tab()
        self.run_check()
        self.changed.emit()


class RenumberDialog(QDialog):
    """Pick how to renumber the sections. Links are by page, so they always survive."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Renumber sections")
        v = QVBoxLayout(self)
        v.addWidget(_hint("Choices point at pages, not numbers, so renumbering never breaks a link. "
                          "You can undo it with Ctrl+Z."))
        self.r_compact = QRadioButton("Close the gaps (keep the current order)")
        self.r_story = QRadioButton("Reading order (start page first, then following the choices)")
        self.r_shuffle = QRadioButton("Shuffle, Fighting Fantasy style (start page first, Victory pages last, "
                                      "the rest scattered so readers can't guess where a choice leads)")
        self.r_compact.setChecked(True)
        for r in (self.r_compact, self.r_story, self.r_shuffle):
            v.addWidget(r)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("First section number"))
        self.first = QSpinBox()
        self.first.setRange(0, 9999)
        self.first.setValue(1)
        hb.addWidget(self.first)
        hb.addStretch(1)
        v.addLayout(hb)
        self.update_text = QCheckBox("Also update section numbers written in passages and choice text "
                                     "(“turn to 213”, “section 213”)")
        self.update_text.setChecked(True)
        v.addWidget(self.update_text)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Renumber")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def mode(self) -> str:
        return "story" if self.r_story.isChecked() else "shuffle" if self.r_shuffle.isChecked() else "compact"
