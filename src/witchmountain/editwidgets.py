"""Small editor widgets: picture pickers, effects, requirements, choices, level icons, sounds."""
from __future__ import annotations

import os
import shutil

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (QAction, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                             QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QSizePolicy, QSpinBox, QToolButton,
                             QVBoxLayout, QWidget)

from . import art, audio, model, settings
from .widgets import load_pixmap

PICTURE_FILTER = "Pictures (*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG);;All files (*)"
SOUND_FILTER = "Sounds (*.ogg *.oga *.wav *.mp3 *.flac *.OGG *.WAV *.MP3);;All files (*)"
MAX_SOUND_BYTES = 15 * 1024 * 1024


def _last_dir(kind: str) -> str:
    from PyQt5.QtCore import QSettings
    v = QSettings("witch-mountain", "witch-mountain").value("last_dir_" + kind, "")
    return v if v and os.path.isdir(v) else os.path.expanduser("~/Pictures" if kind == "pic" else "~")


def _set_last_dir(kind: str, path: str) -> None:
    from PyQt5.QtCore import QSettings
    QSettings("witch-mountain", "witch-mountain").setValue("last_dir_" + kind, os.path.dirname(path))


def import_picture(parent, advobj, hint: str, path: str | None = None) -> str | None:
    """Ask for a JPG/PNG, shrink it to the size limit and copy it into the adventure. Returns its name."""
    if path is None:
        path, _ = QFileDialog.getOpenFileName(parent, "Choose a picture (JPG or PNG)", _last_dir("pic"), PICTURE_FILTER)
        if not path:
            return None
        _set_last_dir("pic", path)
    try:
        data, ext = art.scale_image_file(path, settings.effective("max_image_px"), settings.get("jpeg_quality"))
    except ValueError as e:
        QMessageBox.warning(parent, "Picture", str(e))
        return None
    rel = advobj.new_image_name(hint, ext)
    advobj.write_image_bytes(rel, data)
    return rel


def import_sound(parent, advobj, hint: str, path: str | None = None) -> str | None:
    if path is None:
        start = _last_dir("snd")
        if start == os.path.expanduser("~"):
            start = audio.builtin_sounds_dir()
        path, _ = QFileDialog.getOpenFileName(parent, "Choose a sound (OGG, WAV or MP3)", start, SOUND_FILTER)
        if not path:
            return None
        _set_last_dir("snd", path)
    ext = os.path.splitext(path)[1].lower()
    if ext not in model.SOUND_EXTS:
        QMessageBox.warning(parent, "Sound", "Please pick an OGG, WAV, MP3 or FLAC file.")
        return None
    if os.path.getsize(path) > MAX_SOUND_BYTES:
        QMessageBox.warning(parent, "Sound", "That sound file is over 15 MB. Please use a short effect.")
        return None
    rel = advobj.new_image_name(hint + "-" + os.path.splitext(os.path.basename(path))[0], ext, folder="sounds")
    shutil.copyfile(path, os.path.join(advobj.workdir, rel))
    return rel


class ImagePicker(QWidget):
    """Thumbnail + 'Choose picture...' + 'Placeholder' buttons."""
    changed = pyqtSignal(str)

    def __init__(self, thumb: QSize, hint: str, placeholder_fn=None, vertical: bool = True, parent=None):
        super().__init__(parent)
        self.advobj = None
        self.rel = ""
        self.hint = hint
        self.placeholder_fn = placeholder_fn
        self.thumb = QLabel()
        self.thumb.setFixedSize(thumb)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setFrameShape(QFrame.Box)
        self.thumb.setStyleSheet("background:#d8c7a0;")
        self.choose = QPushButton("Choose picture\u2026")
        self.choose.setToolTip("Pick your own JPG or PNG. Big pictures are shrunk to the size limit in Settings.")
        self.ph = QPushButton("Placeholder")
        self.ph.setToolTip("Go back to a generated placeholder picture (JPG)")
        self.choose.clicked.connect(self._choose)
        self.ph.clicked.connect(self._placeholder)
        lay = QVBoxLayout(self) if vertical else QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.thumb, 0, Qt.AlignHCenter if vertical else Qt.AlignVCenter)
        btns = QHBoxLayout() if vertical else QVBoxLayout()
        btns.addWidget(self.choose)
        btns.addWidget(self.ph)
        lay.addLayout(btns)
        if not vertical:
            lay.addStretch(1)

    def set_value(self, advobj, rel: str) -> None:
        self.advobj = advobj
        self.rel = rel or ""
        pm = load_pixmap(advobj.abs_file(rel) if advobj else "", self.thumb.width() - 4, self.thumb.height() - 4)
        if pm is None:
            self.thumb.setPixmap(QPixmap())
            self.thumb.setText("(none)")
        else:
            self.thumb.setPixmap(pm)
        self.thumb.setToolTip(rel or "")

    def _choose(self):
        if not self.advobj:
            return
        rel = import_picture(self, self.advobj, self.hint)
        if rel:
            self.set_value(self.advobj, rel)
            self.changed.emit(rel)

    def _placeholder(self):
        if self.advobj and self.placeholder_fn:
            rel = self.placeholder_fn()
            if rel:
                self.set_value(self.advobj, rel)
                self.changed.emit(rel)


class ItemPickButton(QToolButton):
    """A drop-down of checkable items (for 'gain' / 'lose' lists)."""
    changed = pyqtSignal()

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.label = label
        self.adv = None
        self.selected: list = []
        self.setPopupMode(QToolButton.InstantPopup)
        self.menu_ = QMenu(self)
        self.setMenu(self.menu_)
        self.menu_.aboutToShow.connect(self._fill)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_value(self, adv: dict, selected: list) -> None:
        self.adv = adv
        self.selected = list(selected)
        names = ["%s%s" % (model.item_name(adv, i), " \u00d7%d" % self.selected.count(i) if self.selected.count(i) > 1 else "")
                 for i in dict.fromkeys(self.selected)]
        self.setText("%s: %s" % (self.label, ", ".join(names) if names else "none"))
        self.setToolTip(self.text())

    def _fill(self):
        self.menu_.clear()
        if not self.adv or not self.adv["items"]:
            a = self.menu_.addAction("(no items yet - add them on the Items tab)")
            a.setEnabled(False)
            return
        for it in self.adv["items"]:
            if it["stackable"]:
                n = self.selected.count(it["id"])
                sub = self.menu_.addMenu("%s (\u00d7%d)" % (it["name"], n))
                sub.addAction("+ one more", lambda iid=it["id"]: self._add(iid, 1))
                rm = sub.addAction("\u2212 one fewer", lambda iid=it["id"]: self._add(iid, -1))
                rm.setEnabled(n > 0)
                continue
            a = QAction(it["name"], self.menu_)
            a.setCheckable(True)
            a.setChecked(it["id"] in self.selected)
            a.toggled.connect(lambda on, iid=it["id"]: self._toggle(iid, on))
            self.menu_.addAction(a)

    def _add(self, iid: str, d: int):
        if d > 0:
            self.selected.append(iid)
        elif iid in self.selected:
            self.selected.remove(iid)
        self.set_value(self.adv, self.selected)
        self.changed.emit()

    def _toggle(self, iid: str, on: bool):
        if on and iid not in self.selected:
            self.selected.append(iid)
        elif not on and iid in self.selected:
            self.selected.remove(iid)
        self.set_value(self.adv, self.selected)
        self.changed.emit()


class EffectsEditor(QWidget):
    """Edits an effects block: +/- for each stat and meter, gold, items gained and lost."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.adv = None
        self.eff = None
        self._loading = False
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(3)
        self.m_spins, self.m_labels, self.s_spins, self.s_labels = [], [], [], []
        for i in range(3):
            for lst, labels, row in ((self.m_spins, self.m_labels, 0), (self.s_spins, self.s_labels, 1)):
                lab = QLabel()
                sp = QSpinBox()
                sp.setRange(-99, 99)
                sp.setPrefix("")
                sp.setSpecialValueText("0")
                sp.valueChanged.connect(self._edit)
                lab.setBuddy(sp)
                g.addWidget(lab, row, i * 2, Qt.AlignRight)
                g.addWidget(sp, row, i * 2 + 1)
                lst.append(sp)
                labels.append(lab)
        self.gold_lab = QLabel("Gold")
        self.gold = QSpinBox()
        self.gold.setRange(-9999, 9999)
        self.gold.valueChanged.connect(self._edit)
        g.addWidget(self.gold_lab, 2, 0, Qt.AlignRight)
        g.addWidget(self.gold, 2, 1)
        self.gain = ItemPickButton("Gain")
        self.lose = ItemPickButton("Lose")
        self.gain.changed.connect(self._edit)
        self.lose.changed.connect(self._edit)
        g.addWidget(self.gain, 2, 2, 1, 2)
        g.addWidget(self.lose, 2, 4, 1, 2)

    def set_value(self, adv: dict, eff: dict) -> None:
        self._loading = True
        self.adv, self.eff = adv, eff
        ch = adv["character"]
        for i, m in enumerate(ch["meters"]):
            self.m_labels[i].setText(m["name"])
            self.m_spins[i].setValue(eff["meters"].get(m["id"], 0))
        for i, s in enumerate(ch["stats"]):
            self.s_labels[i].setText(s["name"])
            self.s_spins[i].setValue(eff["stats"].get(s["id"], 0))
        self.gold_lab.setText(adv["rules"]["gold_name"])
        self.gold.setValue(eff["gold"])
        self.gold.setEnabled(adv["rules"]["gold_enabled"])
        self.gain.set_value(adv, eff["gain"])
        self.lose.set_value(adv, eff["lose"])
        self._loading = False

    def _edit(self, *_):
        if self._loading or self.eff is None:
            return
        ch = self.adv["character"]
        self.eff["meters"] = {m["id"]: self.m_spins[i].value() for i, m in enumerate(ch["meters"]) if self.m_spins[i].value()}
        self.eff["stats"] = {s["id"]: self.s_spins[i].value() for i, s in enumerate(ch["stats"]) if self.s_spins[i].value()}
        self.eff["gold"] = self.gold.value()
        self.eff["gain"] = list(self.gain.selected)
        self.eff["lose"] = list(self.lose.selected)
        self.changed.emit()


class RequirementRow(QWidget):
    changed = pyqtSignal()
    removed = pyqtSignal(object)

    KIND_LABELS = [("stat", "Stat"), ("meter", "Meter"), ("gold", "Gold"), ("item", "Has item"), ("no_item", "Lacks item")]

    def __init__(self, adv: dict, req: dict, parent=None):
        super().__init__(parent)
        self.adv, self.req = adv, req
        self._loading = True
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.kind = QComboBox()
        for k, lab in self.KIND_LABELS:
            self.kind.addItem(lab, k)
        self.key = QComboBox()
        self.key.setMinimumContentsLength(10)
        self.op = QComboBox()
        for o, lab in ((">=", "at least"), ("<=", "at most"), ("=", "exactly")):
            self.op.addItem(lab, o)
        self.val = QSpinBox()
        self.val.setRange(-9999, 9999)
        rm = QToolButton()
        rm.setText("\u2715")
        rm.setToolTip("Remove this requirement")
        rm.clicked.connect(lambda: self.removed.emit(self))
        for w in (QLabel("Needs"), self.kind, self.key, self.op, self.val, rm):
            h.addWidget(w)
        self.kind.setCurrentIndex(max(0, self.kind.findData(req["kind"])))
        self._fill_keys()
        self.op.setCurrentIndex(max(0, self.op.findData(req["op"])))
        self.val.setValue(req["value"])
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self.key.currentIndexChanged.connect(self._edit)
        self.op.currentIndexChanged.connect(self._edit)
        self.val.valueChanged.connect(self._edit)
        self._loading = False

    def _fill_keys(self):
        k = self.kind.currentData()
        self.key.blockSignals(True)
        self.key.clear()
        ch = self.adv["character"]
        if k == "stat":
            for s in ch["stats"]:
                self.key.addItem(s["name"], s["id"])
        elif k == "meter":
            for m in ch["meters"]:
                self.key.addItem(m["name"], m["id"])
        elif k in ("item", "no_item"):
            for it in self.adv["items"]:
                self.key.addItem(it["name"], it["id"])
            if not self.adv["items"]:
                self.key.addItem("(add items first)", "")
        else:
            self.key.addItem(self.adv["rules"]["gold_name"], "gold")
        i = self.key.findData(self.req["key"])
        self.key.setCurrentIndex(max(0, i))
        self.key.blockSignals(False)
        numeric = k in ("stat", "meter", "gold")
        self.op.setVisible(numeric)
        self.val.setVisible(numeric)

    def _kind_changed(self):
        self._fill_keys()
        self._edit()

    def _edit(self, *_):
        if self._loading:
            return
        self.req["kind"] = self.kind.currentData()
        self.req["key"] = self.key.currentData() or ""
        self.req["op"] = self.op.currentData()
        self.req["value"] = self.val.value()
        self.changed.emit()


class PageCombo(QComboBox):
    """Pick a page (shows 'section number - title'); can offer '+ New page...'."""
    NEW = "__new__"

    def __init__(self, allow_none: bool = True, allow_new: bool = True, none_label: str = "(choose a page)", parent=None,
                 endings: bool = True):
        super().__init__(parent)
        self.allow_none, self.allow_new, self.none_label, self.endings = allow_none, allow_new, none_label, endings
        self.setMinimumContentsLength(18)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)

    def fill(self, adv: dict, current: str) -> None:
        self.blockSignals(True)
        self.clear()
        if self.allow_none:
            self.addItem(self.none_label, "")
        for p in sorted(adv["pages"], key=lambda q: q["number"]):
            self.addItem(model.page_label(p), p["id"])
        if self.endings:
            self.insertSeparator(self.count())
            for en in adv.get("endings", []):
                self.addItem("\u2691 Ending: %s" % en["name"], model.END_PREFIX + en["id"])
        if self.allow_new:
            self.addItem("\uff0b New page\u2026", self.NEW)
        i = self.findData(current)
        if i < 0 and current:
            self.insertItem(0 if not self.allow_none else 1, "(missing page!)", current)
            i = self.findData(current)
        self.setCurrentIndex(max(0, i))
        self.blockSignals(False)


class ChoiceEditor(QGroupBox):
    """One choice: its text, where it leads (or a dice test), effects and requirements."""
    changed = pyqtSignal()
    remove = pyqtSignal(int)
    move = pyqtSignal(int, int)
    new_page_for = pyqtSignal(object, str)       # (callback, label)
    goto_page = pyqtSignal(str)

    def __init__(self, index: int, parent=None):
        super().__init__(parent)
        self.index = index
        self.adv = None
        self.c = None
        self._loading = False
        v = QVBoxLayout(self)
        v.setSpacing(4)
        top = QHBoxLayout()
        self.text = QLineEdit()
        self.text.setPlaceholderText("If you wish to open the iron door")
        self.text.setToolTip("Write it the gamebook way: 'If you wish to ...'. Play mode adds ', turn to 123.'")
        top.addWidget(self.text, 1)
        self.up = QToolButton()
        self.up.setText("\u25b2")
        self.up.setToolTip("Move this choice up")
        self.down = QToolButton()
        self.down.setText("\u25bc")
        self.down.setToolTip("Move this choice down")
        self.rm = QToolButton()
        self.rm.setText("\u2715")
        self.rm.setToolTip("Delete this choice")
        for b in (self.up, self.down, self.rm):
            top.addWidget(b)
        v.addLayout(top)
        row = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItem("Turn to", "goto")
        self.kind.addItem("Dice test", "test")
        row.addWidget(self.kind)
        self.target = PageCombo()
        row.addWidget(self.target, 1)
        self.go = QToolButton()
        self.go.setText("\u2192")
        self.go.setToolTip("Open the page this choice leads to")
        row.addWidget(self.go)
        v.addLayout(row)
        # dice test row
        self.test_box = QWidget()
        tg = QGridLayout(self.test_box)
        tg.setContentsMargins(0, 0, 0, 0)
        self.attr = QComboBox()
        self.mod = QSpinBox()
        self.mod.setRange(-99, 99)
        self.mod.setToolTip("Added to the stat before comparing (e.g. -2 makes it harder)")
        self.diff = QSpinBox()
        self.diff.setRange(0, 999)
        self.diff.setToolTip("Only used when the dice rule is 'roll + stat must reach a target'")
        self.succ = PageCombo(none_label="(success page)")
        self.fail = PageCombo(none_label="(failure page)")
        tg.addWidget(QLabel("Test"), 0, 0)
        tg.addWidget(self.attr, 0, 1)
        tg.addWidget(QLabel("modifier"), 0, 2)
        tg.addWidget(self.mod, 0, 3)
        self.diff_lab = QLabel("target")
        tg.addWidget(self.diff_lab, 0, 4)
        tg.addWidget(self.diff, 0, 5)
        tg.addWidget(QLabel("\u2714 Success \u2192"), 1, 0)
        tg.addWidget(self.succ, 1, 1, 1, 2)
        tg.addWidget(QLabel("\u2718 Failure \u2192"), 1, 3)
        tg.addWidget(self.fail, 1, 4, 1, 2)
        v.addWidget(self.test_box)
        # effects + requirements
        self.eff_lab = QLabel("<b>Effects</b> when chosen:")
        v.addWidget(self.eff_lab)
        self.effects = EffectsEditor()
        v.addWidget(self.effects)
        rh = QHBoxLayout()
        rh.addWidget(QLabel("<b>Requirements</b> (locked choices show greyed out with the reason):"))
        rh.addStretch(1)
        self.add_req = QPushButton("+ Requirement")
        rh.addWidget(self.add_req)
        v.addLayout(rh)
        self.req_box = QVBoxLayout()
        v.addLayout(self.req_box)
        self.hide = QCheckBox("Hide this choice completely when it's locked")
        v.addWidget(self.hide)
        ur = QHBoxLayout()
        ur.addWidget(QLabel("<b>Item use</b>:"))
        self.use = QComboBox()
        self.use.setToolTip("Make this an item-use option: it only appears while the player holds the item")
        ur.addWidget(self.use, 1)
        self.consume = QCheckBox("Uses it up")
        self.consume.setToolTip("Ticked: the item is consumed. Unticked: the player keeps it.")
        ur.addWidget(self.consume)
        v.addLayout(ur)
        self.use.currentIndexChanged.connect(self._edit)
        self.consume.toggled.connect(self._edit)

        self.text.textEdited.connect(self._edit)
        self.kind.currentIndexChanged.connect(self._edit)
        self.target.currentIndexChanged.connect(lambda: self._page_pick(self.target, "target"))
        self.succ.currentIndexChanged.connect(lambda: self._page_pick(self.succ, "success"))
        self.fail.currentIndexChanged.connect(lambda: self._page_pick(self.fail, "failure"))
        self.attr.currentIndexChanged.connect(self._edit)
        self.mod.valueChanged.connect(self._edit)
        self.diff.valueChanged.connect(self._edit)
        self.effects.changed.connect(self.changed.emit)
        self.hide.toggled.connect(self._edit)
        self.add_req.clicked.connect(self._add_req)
        self.rm.clicked.connect(lambda: self.remove.emit(self.index))
        self.up.clicked.connect(lambda: self.move.emit(self.index, -1))
        self.down.clicked.connect(lambda: self.move.emit(self.index, 1))
        self.go.clicked.connect(self._go)

    def set_value(self, adv: dict, c: dict, index: int, count: int) -> None:
        self._loading = True
        self.adv, self.c, self.index = adv, c, index
        self.setTitle("Choice %d" % (index + 1))
        self.text.setText(c["text"])
        self.kind.setCurrentIndex(1 if c["kind"] == "test" else 0)
        self.target.fill(adv, c["target"])
        self.attr.clear()
        for a in adv["character"]["stats"] + adv["character"]["meters"]:
            self.attr.addItem(a["name"], a["id"])
        self.attr.setCurrentIndex(max(0, self.attr.findData(c["test"]["attr"])))
        self.mod.setValue(c["test"]["modifier"])
        self.diff.setValue(c["test"]["difficulty"])
        self.succ.fill(adv, c["test"]["success"])
        self.fail.fill(adv, c["test"]["failure"])
        self.effects.set_value(adv, c["effects"])
        self.hide.setChecked(c["hide_when_locked"])
        self.use.clear()
        self.use.addItem("(not an item use)", "")
        for it in adv["items"]:
            self.use.addItem("Only while holding: " + it["name"], it["id"])
        self.use.setCurrentIndex(max(0, self.use.findData(c["use_item"])))
        self.consume.setChecked(c["consume"])
        self.consume.setEnabled(bool(c["use_item"]))
        self.up.setEnabled(index > 0)
        self.down.setEnabled(index < count - 1)
        self._rebuild_reqs()
        self._update_visibility()
        self._loading = False

    def _update_visibility(self):
        test = self.kind.currentData() == "test"
        self.test_box.setVisible(test)
        self.target.setVisible(not test)
        self.go.setVisible(not test)
        over = self.adv and self.adv["rules"]["test_mode"] == "roll_over"
        self.diff.setVisible(bool(over))
        self.diff_lab.setVisible(bool(over))
        self.eff_lab.setText("<b>Effects</b> when chosen%s:" % (" (applied after the roll)" if test else ""))

    def _rebuild_reqs(self):
        while self.req_box.count():
            w = self.req_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        for r in self.c["requires"]:
            row = RequirementRow(self.adv, r)
            row.changed.connect(self.changed.emit)
            row.removed.connect(self._remove_req)
            self.req_box.addWidget(row)
        self.add_req.setEnabled(len(self.c["requires"]) < 4)

    def _add_req(self):
        self.c["requires"].append(model.new_requirement("stat", self.adv["character"]["stats"][0]["id"], ">=", 5))
        self._rebuild_reqs()
        self.changed.emit()

    def _remove_req(self, row):
        if row.req in self.c["requires"]:
            self.c["requires"].remove(row.req)
        self._rebuild_reqs()
        self.changed.emit()

    def _page_pick(self, combo: PageCombo, which: str):
        if self._loading:
            return
        pid = combo.currentData()
        if pid == PageCombo.NEW:
            def done(new_pid, combo=combo, which=which):
                self._set_link(which, new_pid)
                combo.fill(self.adv, new_pid)
                self.changed.emit()
            self.new_page_for.emit(done, self.text.text())
            return
        self._set_link(which, pid or "")
        self.changed.emit()

    def _set_link(self, which, pid):
        if which == "target":
            self.c["target"] = pid
        else:
            self.c["test"][which] = pid

    def _go(self):
        if self.c and self.c["target"] and not model.is_ending_link(self.c["target"]):
            self.goto_page.emit(self.c["target"])

    def _edit(self, *_):
        if self._loading:
            return
        self.c["text"] = self.text.text()
        self.c["kind"] = self.kind.currentData()
        self.c["test"]["attr"] = self.attr.currentData() or "stat1"
        self.c["test"]["modifier"] = self.mod.value()
        self.c["test"]["difficulty"] = self.diff.value()
        self.c["hide_when_locked"] = self.hide.isChecked()
        self.c["use_item"] = self.use.currentData() or ""
        self.c["consume"] = self.consume.isChecked()
        self.consume.setEnabled(bool(self.c["use_item"]))
        self._update_visibility()
        self.changed.emit()


class LevelIconStrip(QWidget):
    """One thumbnail per meter level (min..max). Click to pick a picture; right-click to clear.
    Unassigned levels show (faded) the picture they fall back to."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advobj = None
        self.m = None
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(0, 0, 0, 0)
        self.h.setSpacing(3)
        self.cells: list = []

    def set_value(self, advobj, meter: dict) -> None:
        self.advobj, self.m = advobj, meter
        while self.h.count():
            w = self.h.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.cells = []
        lo, hi = meter["min"], meter["max"]
        levels = list(range(lo, hi + 1))
        if len(levels) > 21:
            levels = levels[:21]
        for lvl in levels:
            b = QToolButton()
            b.setFixedSize(QSize(50, 66))
            b.setIconSize(QSize(44, 44))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            own = meter["level_icons"].get(str(lvl), "")
            shown = model.level_icon(meter, lvl)
            pm = load_pixmap(advobj.abs_file(shown), 44, 44)
            if pm is not None and not own:
                faded = QPixmap(pm.size())
                faded.fill(Qt.transparent)
                p = QPainter(faded)
                p.setOpacity(0.35)
                p.drawPixmap(0, 0, pm)
                p.end()
                pm = faded
            if pm is not None:
                from PyQt5.QtGui import QIcon
                b.setIcon(QIcon(pm))
            b.setText(("%d" if own else "(%d)") % lvl)
            b.setToolTip("Level %d: %s\nClick to choose a picture, right-click to clear." % (
                lvl, own if own else "uses %s" % (("level %s's picture" % self._from_level(lvl)) if self._from_level(lvl) is not None else "the base icon")))
            b.clicked.connect(lambda _=False, lvl=lvl: self._pick(lvl))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _pos, lvl=lvl: self._clear(lvl))
            self.h.addWidget(b)
            self.cells.append(b)
        self.h.addStretch(1)

    def _from_level(self, lvl):
        best = None
        for k in self.m["level_icons"]:
            if int(k) <= lvl and (best is None or int(k) > best):
                best = int(k)
        return best

    def _pick(self, lvl):
        rel = import_picture(self, self.advobj, "%s-level-%d" % (self.m["name"], lvl))
        if rel:
            self.m["level_icons"][str(lvl)] = rel
            self.m["level_icons"] = dict(sorted(self.m["level_icons"].items(), key=lambda kv: int(kv[0])))
            self.set_value(self.advobj, self.m)
            self.changed.emit()

    def _clear(self, lvl):
        if str(lvl) in self.m["level_icons"]:
            del self.m["level_icons"][str(lvl)]
            self.set_value(self.advobj, self.m)
            self.changed.emit()


class SoundTable(QWidget):
    """A meter's sound triggers: event, value (for thresholds), file, test-play, remove."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advobj = None
        self.m = None
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.rows = QVBoxLayout()
        self.v.addLayout(self.rows)
        hb = QHBoxLayout()
        self.add = QPushButton("+ Sound trigger")
        self.add.clicked.connect(self._add)
        hb.addWidget(self.add)
        self.note = QLabel()
        self.note.setStyleSheet("color:#7a5a2a;")
        self.note.setWordWrap(True)
        hb.addWidget(self.note, 1)
        self.v.addLayout(hb)

    def set_value(self, advobj, meter: dict) -> None:
        self.advobj, self.m = advobj, meter
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w:
                w.deleteLater()
        for s in meter["sounds"]:
            self.rows.addWidget(self._row(s))
        self.add.setEnabled(len(meter["sounds"]) < 12)
        snd = audio.sounds()
        self.note.setText("" if snd.available else "Sound playback isn't available on this computer (%s)." % snd.reason)

    def _row(self, s: dict) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel("When it"))
        ev = QComboBox()
        for k in model.SOUND_EVENTS:
            ev.addItem(model.SOUND_EVENT_LABELS[k], k)
        ev.setCurrentIndex(max(0, ev.findData(s["event"])))
        val = QSpinBox()
        val.setRange(-99, 99)
        val.setValue(s["value"])
        val.setVisible(s["event"] in ("rise_to", "fall_to"))
        f = QToolButton()
        f.setPopupMode(QToolButton.MenuButtonPopup)
        f.setText(os.path.basename(s["file"]) if s["file"] else "Choose sound\u2026")
        f.setMinimumWidth(170)
        menu = QMenu(f)
        bdir = audio.builtin_sounds_dir()
        if os.path.isdir(bdir):
            for name in sorted(os.listdir(bdir)):
                menu.addAction("Built-in: " + name, lambda name=name: self._set_file(s, os.path.join(bdir, name)))
        f.setMenu(menu)
        f.clicked.connect(lambda: self._set_file(s, None))
        play = QToolButton()
        play.setText("\u25b6")
        play.setToolTip("Play this sound")
        play.clicked.connect(lambda: audio.sounds().play(self.advobj.abs_file(s["file"])))
        rm = QToolButton()
        rm.setText("\u2715")
        rm.setToolTip("Remove this sound trigger")

        def edit():
            s["event"] = ev.currentData()
            s["value"] = val.value()
            val.setVisible(s["event"] in ("rise_to", "fall_to"))
            self.changed.emit()
        ev.currentIndexChanged.connect(edit)
        val.valueChanged.connect(edit)
        rm.clicked.connect(lambda: self._remove(s))
        for x in (ev, val, QLabel("play"), f, play, rm):
            h.addWidget(x)
        h.addStretch(1)
        return w

    def _set_file(self, s, path):
        rel = import_sound(self, self.advobj, model.slug(self.m["name"]), path)
        if rel:
            s["file"] = rel
            self.set_value(self.advobj, self.m)
            self.changed.emit()

    def _add(self):
        self.m["sounds"].append({"event": "max", "value": self.m["max"], "file": ""})
        self.set_value(self.advobj, self.m)
        self.changed.emit()

    def _remove(self, s):
        if s in self.m["sounds"]:
            self.m["sounds"].remove(s)
        self.set_value(self.advobj, self.m)
        self.changed.emit()


class ColorButton(QPushButton):
    changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = "#000000"
        self.clicked.connect(self._pick)
        self.setFixedWidth(110)

    def set_value(self, v: str):
        self.value = v
        c = QColor(v)
        fg = "#000" if c.lightness() > 140 else "#fff"
        self.setText(v)
        self.setStyleSheet("background:%s; color:%s;" % (v, fg))

    def _pick(self):
        from PyQt5.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(self.value), self, "Choose a colour")
        if c.isValid():
            self.set_value(c.name())
            self.changed.emit(c.name())


class PopupEditor(QWidget):
    """Settings for one meter popup (when the meter reaches its max, or its min)."""
    changed = pyqtSignal()

    def __init__(self, event: str, placeholder_fn, parent=None):
        super().__init__(parent)
        self.event = event
        self.advobj = None
        self.pop = None
        self.m = None
        self._loading = False
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.on = QCheckBox("Popup when it reaches its %s" % ("maximum" if event == "max" else "minimum"))
        self.img = ImagePicker(QSize(80, 60), "popup-" + event, placeholder_fn, vertical=False)
        self.snd = QToolButton()
        self.snd.setPopupMode(QToolButton.MenuButtonPopup)
        self.snd.setMinimumWidth(150)
        self.snd_menu = QMenu(self.snd)
        self.snd.setMenu(self.snd_menu)
        self.snd.clicked.connect(lambda: self._pick_sound(None))
        self.play = QToolButton()
        self.play.setText("\u25b6")
        self.play.setToolTip("Play this sound")
        self.play.clicked.connect(lambda: audio.sounds().play(self.advobj.abs_file(self.pop["sound"])) if self.pop else None)
        self.anim = QComboBox()
        for k, lab in (("wobble", "Wobble"), ("shake", "Shake"), ("pulse", "Pulse"), ("spin", "Spin in")):
            self.anim.addItem(lab, k)
        self.dur = QSpinBox()
        self.dur.setRange(500, 15000)
        self.dur.setSingleStep(250)
        self.dur.setSuffix(" ms")
        self.cap = QLineEdit()
        self.cap.setPlaceholderText("Caption (optional)")
        for x in (self.on, self.img, QLabel("Sound"), self.snd, self.play, QLabel("Animation"), self.anim, self.dur, self.cap):
            h.addWidget(x)
        self.on.toggled.connect(self._edit)
        self.anim.currentIndexChanged.connect(self._edit)
        self.dur.valueChanged.connect(self._edit)
        self.cap.textEdited.connect(self._edit)
        self.img.changed.connect(lambda rel: self._set("image", rel))

    def set_value(self, advobj, meter: dict) -> None:
        self._loading = True
        self.advobj, self.m = advobj, meter
        self.pop = meter["popups"][self.event]
        self.on.setChecked(self.pop["enabled"])
        self.img.set_value(advobj, self.pop["image"])
        self.snd.setText(os.path.basename(self.pop["sound"]) if self.pop["sound"] else "(no sound)")
        self.snd_menu.clear()
        self.snd_menu.addAction("No sound", lambda: self._set("sound", ""))
        bdir = audio.builtin_sounds_dir()
        if os.path.isdir(bdir):
            for name in sorted(os.listdir(bdir)):
                self.snd_menu.addAction("Built-in: " + name, lambda name=name: self._pick_sound(os.path.join(bdir, name)))
        self.anim.setCurrentIndex(max(0, self.anim.findData(self.pop["anim"])))
        self.dur.setValue(self.pop["duration_ms"])
        self.cap.setText(self.pop["caption"])
        self._loading = False

    def _pick_sound(self, path):
        rel = import_sound(self, self.advobj, model.slug(self.m["name"]) + "-" + self.event, path)
        if rel:
            self._set("sound", rel)

    def _set(self, key, value):
        if self.pop is None:
            return
        self.pop[key] = value
        if key == "sound":
            self.snd.setText(os.path.basename(value) if value else "(no sound)")
        self.changed.emit()

    def _edit(self, *_):
        if self._loading or self.pop is None:
            return
        self.pop["enabled"] = self.on.isChecked()
        self.pop["anim"] = self.anim.currentData()
        self.pop["duration_ms"] = self.dur.value()
        self.pop["caption"] = self.cap.text()
        self.changed.emit()


class RulesEditor(QWidget):
    """Threshold rules for a stat or meter: 'When Stamina drops to 0 -> Ending: Death'.
    Checked after each step's effects; the first matching rule wins."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advobj = None
        self.a = None
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.rows = QVBoxLayout()
        self.v.addLayout(self.rows)
        hb = QHBoxLayout()
        self.add = QPushButton("+ Rule")
        self.add.clicked.connect(self._add)
        hb.addWidget(self.add)
        hb.addStretch(1)
        self.v.addLayout(hb)

    def set_value(self, advobj, attr: dict) -> None:
        self.advobj, self.a = advobj, attr
        while self.rows.count():
            w = self.rows.takeAt(0).widget()
            if w:
                w.deleteLater()
        for k, r in enumerate(attr["rules"]):
            self.rows.addWidget(self._row(k, r))
        self.add.setEnabled(len(attr["rules"]) < 12)

    def _row(self, k: int, r: dict) -> QWidget:
        adv = self.advobj.data
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel("%d. When it" % (k + 1)))
        d = QComboBox()
        for key in model.RULE_DIRS:
            d.addItem(model.RULE_DIR_LABELS[key], key)
        d.setCurrentIndex(max(0, d.findData(r["dir"])))
        val = QSpinBox()
        val.setRange(-model.RANGE_LIMIT, model.RANGE_LIMIT)
        val.setValue(r["value"])
        act = PageCombo(allow_none=True, allow_new=False, none_label="(choose an ending or page)")
        act.fill(adv, r["action"])
        pop = QCheckBox("show popup")
        pop.setToolTip("Show this meter's max/min popup first (set up below). Stats have no popups.")
        pop.setChecked(r["show_popup"])
        pop.setVisible("popups" in self.a)
        snd = QToolButton()
        snd.setPopupMode(QToolButton.MenuButtonPopup)
        snd.setText(os.path.basename(r["sound"]) if r["sound"] else "(no sound)")
        menu = QMenu(snd)
        menu.addAction("No sound", lambda: self._set_sound(r, ""))
        bdir = audio.builtin_sounds_dir()
        if os.path.isdir(bdir):
            for name in sorted(os.listdir(bdir)):
                menu.addAction("Built-in: " + name, lambda name=name: self._set_sound(r, None, os.path.join(bdir, name)))
        snd.setMenu(menu)
        snd.clicked.connect(lambda: self._set_sound(r, None))
        up = QToolButton()
        up.setText("\u25b2")
        up.setToolTip("Move up (earlier rules win)")
        up.setEnabled(k > 0)
        rm = QToolButton()
        rm.setText("\u2715")
        rm.setToolTip("Delete this rule")

        def edit():
            r["dir"] = d.currentData()
            r["value"] = val.value()
            r["action"] = act.currentData() or ""
            r["show_popup"] = pop.isChecked()
            self.changed.emit()
        d.currentIndexChanged.connect(edit)
        val.valueChanged.connect(edit)
        act.currentIndexChanged.connect(edit)
        pop.toggled.connect(edit)
        up.clicked.connect(lambda: self._move(k))
        rm.clicked.connect(lambda: self._remove(r))
        for x in (d, val, QLabel("\u2192"), act, pop, snd, up, rm):
            h.addWidget(x)
        h.setStretch(h.indexOf(act), 1)
        return w

    def _set_sound(self, r, rel, path=None):
        if rel is None:
            rel = import_sound(self, self.advobj, "rule-" + model.slug(self.a["name"]), path)
            if not rel:
                return
        r["sound"] = rel
        self.set_value(self.advobj, self.a)
        self.changed.emit()

    def _add(self):
        self.a["rules"].append(model.new_rule(self.a["min"], "down", model.END_PREFIX + "death"))
        self.set_value(self.advobj, self.a)
        self.changed.emit()

    def _remove(self, r):
        if r in self.a["rules"]:
            self.a["rules"].remove(r)
        self.set_value(self.advobj, self.a)
        self.changed.emit()

    def _move(self, k):
        rl = self.a["rules"]
        if 0 < k < len(rl):
            rl[k - 1], rl[k] = rl[k], rl[k - 1]
            self.set_value(self.advobj, self.a)
            self.changed.emit()
