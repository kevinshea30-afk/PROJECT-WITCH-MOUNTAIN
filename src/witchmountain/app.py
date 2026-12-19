"""Main window: title screen, builder (editor) and play mode, plus menus and dialogs."""
from __future__ import annotations

import html

import logging
import os
import shutil
import time

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtGui import QDesktopServices, QIcon, QKeySequence
from PyQt5.QtWidgets import (QAction, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                             QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QSlider, QSpinBox, QStackedWidget,
                             QTextBrowser, QVBoxLayout, QDoubleSpinBox)

from . import APP_ID, APP_NAME, __version__, art, audio, bundle, engine, model, settings, theme
from .editor import Editor
from .play import PlayView
from .title import TitleScreen
from .widgets import clear_pixmap_cache

log = logging.getLogger("witch-mountain")


def app_icon() -> QIcon:
    icon = QIcon.fromTheme(APP_ID)
    if icon.isNull():
        p = os.path.join(bundle.package_data_dir(), "icon.png")
        if os.path.exists(p):
            icon = QIcon(p)
    return icon


def library_dir() -> str:
    return settings.get("library_dir") or bundle.default_library_dir()


def seed_samples(force: bool = False) -> list:
    """Copy the bundled sample adventure(s) into the library the first time (or when asked)."""
    lib = library_dir()
    os.makedirs(lib, exist_ok=True)
    seeded = settings.get("seeded")
    copied = []
    for src in bundle.builtin_adventures():
        s = bundle.read_summary(src)
        key = s["id"] or os.path.basename(src)
        dst = os.path.join(lib, os.path.basename(src))
        if (force or key not in seeded) and not os.path.exists(dst):
            shutil.copyfile(src, dst)
            copied.append(dst)
        if key not in seeded:
            seeded.append(key)
    settings.put("seeded", seeded)
    return copied


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        v = QVBoxLayout(self)
        disp = QGroupBox("Display and motion")
        f = QFormLayout(disp)
        self.anim = QCheckBox("Animations (dice tumble, page fade, meter flashes, popups, endings)")
        self.cross = QCheckBox("Cross-fade meter icons when their level changes")
        self.dice = QSpinBox()
        self.dice.setRange(0, 4000)
        self.dice.setSingleStep(100)
        self.dice.setSuffix(" ms")
        self.tex = QCheckBox("Aged-paper texture (off = flat colour, faster)")
        self.smooth = QCheckBox("Smooth picture scaling (off = faster)")
        self.text = QSpinBox()
        self.text.setRange(10, 28)
        self.text.setSuffix(" pt")
        self.sheet = QComboBox()
        for k, lab in (("auto", "Automatic (compact on small screens)"), ("full", "Always full"), ("compact", "Always compact")):
            self.sheet.addItem(lab, k)
        f.addRow(self.anim)
        f.addRow(self.cross)
        f.addRow("Dice roll time", self.dice)
        f.addRow(self.tex)
        f.addRow(self.smooth)
        f.addRow("Passage text size", self.text)
        f.addRow("Adventure Sheet", self.sheet)
        v.addWidget(disp)
        snd = QGroupBox("Sound")
        sf = QFormLayout(snd)
        self.sound = QCheckBox("Sound effects")
        self.mute = QCheckBox("Muted (press M while playing)")
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        sf.addRow(self.sound)
        sf.addRow(self.mute)
        sf.addRow("Master volume", self.vol)
        s = audio.sounds()
        if not s.available:
            sf.addRow(QLabel("<i>Sound playback isn't available: %s</i>" % html.escape(s.reason)))
        v.addWidget(snd)
        perf = QGroupBox("Pictures and performance")
        pf = QFormLayout(perf)
        self.maxpx = QSpinBox()
        self.maxpx.setRange(256, 8192)
        self.maxpx.setSingleStep(128)
        self.maxpx.setSuffix(" px")
        self.q = QSpinBox()
        self.q.setRange(40, 100)
        self.render = QComboBox()
        for k, lab in (("auto", "Automatic"), ("software", "Software only (old or broken graphics drivers)"),
                       ("gl", "Desktop OpenGL")):
            self.render.addItem(lab, k)
        self.scale = QDoubleSpinBox()
        self.scale.setRange(0.5, 3.0)
        self.scale.setSingleStep(0.1)
        self.rec = QSpinBox()
        self.rec.setRange(0, 60)
        self.rec.setSuffix(" min")
        self.rec.setSpecialValueText("off")
        pf.addRow("Shrink imported pictures to", self.maxpx)
        pf.addRow("JPG quality for imported pictures", self.q)
        pf.addRow("Rendering (restart needed)", self.render)
        pf.addRow("Window zoom (restart needed)", self.scale)
        pf.addRow("Safety copy of unsaved edits every", self.rec)
        v.addWidget(perf)
        lib = QGroupBox("Library")
        lf = QHBoxLayout(lib)
        self.lib = QLineEdit()
        self.lib.setPlaceholderText(bundle.default_library_dir())
        br = QPushButton("Choose\u2026")
        br.clicked.connect(self._pick_lib)
        lf.addWidget(self.lib, 1)
        lf.addWidget(br)
        v.addWidget(lib)
        hb = QHBoxLayout()
        low = QPushButton("Low-spec preset")
        low.setToolTip("For Raspberry-Pi-class computers: no animations or sounds, flat paper, fast scaling, "
                       "smaller pictures, software rendering, compact sheet")
        low.clicked.connect(self._low)
        dflt = QPushButton("Restore defaults")
        dflt.clicked.connect(self._defaults)
        hb.addWidget(low)
        hb.addWidget(dflt)
        hb.addStretch(1)
        v.addLayout(hb)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self._load({k: settings.get(k) for k in settings.DEFAULTS})

    def _load(self, d):
        self.anim.setChecked(d["animations"])
        self.cross.setChecked(d["crossfade"])
        self.dice.setValue(d["dice_ms"])
        self.tex.setChecked(d["paper_texture"])
        self.smooth.setChecked(d["smooth_images"])
        self.text.setValue(d["text_pt"])
        self.sheet.setCurrentIndex(max(0, self.sheet.findData(d["sheet_mode"])))
        self.sound.setChecked(d["sound_on"])
        self.mute.setChecked(d["mute"])
        self.vol.setValue(d["volume"])
        self.maxpx.setValue(d["max_image_px"])
        self.q.setValue(d["jpeg_quality"])
        self.render.setCurrentIndex(max(0, self.render.findData(d["render"])))
        self.scale.setValue(d["ui_scale"])
        self.rec.setValue(d["recovery_minutes"])
        self.lib.setText(d["library_dir"])

    def _low(self):
        d = {k: settings.get(k) for k in settings.DEFAULTS}
        d.update(settings.LOW_SPEC)
        self._load(d)

    def _defaults(self):
        d = dict(settings.DEFAULTS)
        self._load(d)

    def _pick_lib(self):
        d = QFileDialog.getExistingDirectory(self, "Library folder", self.lib.text() or bundle.default_library_dir())
        if d:
            self.lib.setText(d)

    def _save(self):
        put = settings.put
        put("animations", self.anim.isChecked())
        put("crossfade", self.cross.isChecked())
        put("dice_ms", self.dice.value())
        put("paper_texture", self.tex.isChecked())
        put("smooth_images", self.smooth.isChecked())
        put("text_pt", self.text.value())
        put("sheet_mode", self.sheet.currentData())
        put("sound_on", self.sound.isChecked())
        put("mute", self.mute.isChecked())
        put("volume", self.vol.value())
        put("max_image_px", self.maxpx.value())
        put("jpeg_quality", self.q.value())
        put("render", self.render.currentData())
        put("ui_scale", round(self.scale.value(), 2))
        put("recovery_minutes", self.rec.value())
        put("library_dir", self.lib.text().strip())
        self.accept()


class SavesDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Load a saved game")
        self.chosen = None
        v = QVBoxLayout(self)
        self.list = QListWidget()
        v.addWidget(self.list, 1)
        hb = QHBoxLayout()
        load = QPushButton("Load")
        load.setObjectName("primary")
        dele = QPushButton("Delete")
        cancel = QPushButton("Cancel")
        hb.addWidget(dele)
        hb.addStretch(1)
        hb.addWidget(cancel)
        hb.addWidget(load)
        v.addLayout(hb)
        load.clicked.connect(self._load)
        dele.clicked.connect(self._delete)
        cancel.clicked.connect(self.reject)
        self.list.itemDoubleClicked.connect(lambda _it: self._load())
        self.resize(620, 380)
        self.fill()

    def fill(self):
        self.list.clear()
        for s in bundle.list_saves():
            state = "" if s.get("status") == "playing" else "  (finished)"
            it = QListWidgetItem("%s \u2014 section %s%s \u2014 %s%s" % (
                s.get("adventure_title", "?"), s.get("page_number", "?"), state,
                time.strftime("%d %b %Y %H:%M", time.localtime(s.get("saved_at", 0))), "  [autosave]" if s["_auto"] else ""))
            it.setData(Qt.UserRole, s)
            self.list.addItem(it)
        if not self.list.count():
            self.list.addItem("(no saved games yet)")

    def _load(self):
        it = self.list.currentItem()
        if it and it.data(Qt.UserRole):
            self.chosen = it.data(Qt.UserRole)
            self.accept()

    def _delete(self):
        it = self.list.currentItem()
        if it and it.data(Qt.UserRole):
            try:
                os.remove(it.data(Qt.UserRole)["_file"])
            except OSError:
                pass
            self.fill()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.edit_adv: bundle.Adventure | None = None      # the adventure open in the editor
        self.play_adv: bundle.Adventure | None = None      # a separately loaded adventure being played
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.title = TitleScreen()
        self.editor = Editor()
        self.play = PlayView()
        for w in (self.title, self.editor, self.play):
            self.stack.addWidget(w)
        self.title.set_library_dirs([library_dir()])
        t = self.title
        t.new_adventure.connect(self.new_adventure)
        t.open_file.connect(self.open_dialog)
        t.continue_game.connect(self.continue_latest)
        t.continue_save.connect(self.resume_save)
        t.load_game.connect(self.load_game_dialog)
        t.play.connect(self.play_file)
        t.edit.connect(self.edit_file)
        t.settings_.connect(self.settings_dialog)
        t.help_.connect(self.help_dialog)
        t.recover.connect(self.recover)
        t.open_folder.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(library_dir())))
        self.editor.changed.connect(self._update_title)
        self.editor.play_requested.connect(lambda pid: self.test_play(pid or None))
        self.editor.status.connect(lambda s: self.statusBar().showMessage(s, 6000))
        self.play.request_editor.connect(self.back_to_editor)
        self.play.request_title.connect(self.show_title)
        self.play.request_load.connect(self.load_game_dialog)
        self.play.status.connect(lambda s: self.statusBar().showMessage(s, 5000))
        self._build_menus()
        self.recovery_timer = QTimer(self)
        self.recovery_timer.timeout.connect(self._write_recovery)
        self._restart_recovery_timer()
        self.resize(1440, 900)
        self.show_title()

    # ------------------------------------------------------------------ menus
    def _act(self, menu, text, fn, shortcut=None, tip=""):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if tip:
            a.setStatusTip(tip)
        a.triggered.connect(fn)
        menu.addAction(a)
        return a

    def _build_menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        self._act(f, "&New Adventure", self.new_adventure, "Ctrl+N")
        self._act(f, "&Open\u2026", self.open_dialog, "Ctrl+O")
        self.recent_menu = f.addMenu("Open &Recent")
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        f.addSeparator()
        self.a_save = self._act(f, "&Save", self.save, "Ctrl+S")
        self.a_save_as = self._act(f, "Save &As\u2026", self.save_as, "Ctrl+Shift+S")
        self.a_export = self._act(f, "Export as Folder\u2026", self.export_folder)
        f.addSeparator()
        self._act(f, "Title Screen / Library", self.show_title, "Ctrl+L")
        self._act(f, "Restore the Sample Adventure", self._restore_samples)
        f.addSeparator()
        self._act(f, "&Quit", self.close, "Ctrl+Q")
        e = mb.addMenu("&Edit")
        self.a_undo = self._act(e, "&Undo", lambda: self.editor.undo(), "Ctrl+Z")
        self.a_redo = self._act(e, "&Redo", lambda: self.editor.redo(), "Ctrl+Shift+Z")
        e.addSeparator()
        self.a_addp = self._act(e, "Add Page", lambda: self.editor.add_page(), "Ctrl+Shift+N")
        self.a_dupp = self._act(e, "Duplicate Page", lambda: self.editor.duplicate_page(), "Ctrl+D")
        self.a_insp = self._act(e, "Insert Page After This One", lambda: self.editor.insert_page(), "Ctrl+I")
        self.a_delp = self._act(e, "Delete Page", lambda: self.editor.delete_page())
        self.a_renum = self._act(e, "Renumber Sections…", lambda: self.editor.renumber_dialog())
        self.a_check = self._act(e, "Check Adventure", self._show_check, "Ctrl+K")
        p = mb.addMenu("&Play")
        self.a_play = self._act(p, "Play from the Start", lambda: self.test_play(None), "F5")
        self.a_play_here = self._act(p, "Play from This Page", lambda: self.test_play(self.editor.cur_pid), "Shift+F5")
        p.addSeparator()
        self._act(p, "Save Game", lambda: self.play.save_game(), "Ctrl+G")
        self._act(p, "Load Game\u2026", self.load_game_dialog)
        v = mb.addMenu("&View")
        self.a_anim = self._act(v, "Animations", self._toggle_anim)
        self.a_anim.setCheckable(True)
        self.a_anim.setChecked(settings.get("animations"))
        self._act(v, "Settings\u2026", self.settings_dialog, "Ctrl+,")
        h = mb.addMenu("&Help")
        self._act(h, "How It Works", self.help_dialog, "F1")
        self._act(h, "About Witch Mountain", self.about)
        self._update_actions()

    def _fill_recent(self):
        self.recent_menu.clear()
        files = settings.recent_files()
        for p in files:
            self.recent_menu.addAction(os.path.basename(p), lambda p=p: self.edit_file(p)).setToolTip(p)
        if not files:
            a = self.recent_menu.addAction("(nothing yet)")
            a.setEnabled(False)

    def _update_actions(self):
        editing = self.stack.currentWidget() is self.editor and self.edit_adv is not None
        for a in (self.a_save, self.a_save_as, self.a_export, self.a_undo, self.a_redo, self.a_addp, self.a_dupp,
                  self.a_delp, self.a_insp, self.a_renum, self.a_check, self.a_play, self.a_play_here):
            a.setEnabled(editing)

    def _update_title(self):
        if self.stack.currentWidget() is self.editor and self.edit_adv:
            name = os.path.basename(self.edit_adv.path) if self.edit_adv.path else "not saved yet"
            self.setWindowTitle("%s%s \u2014 %s \u2014 %s" % ("*" if self.edit_adv.dirty else "",
                                                              self.edit_adv.data["meta"]["title"], name, APP_NAME))
        elif self.stack.currentWidget() is self.play and self.play.adv:
            self.setWindowTitle("%s \u2014 %s" % (self.play.adv["meta"]["title"], APP_NAME))
        else:
            self.setWindowTitle(APP_NAME)

    def _show(self, w):
        self.stack.setCurrentWidget(w)
        self._update_actions()
        self._update_title()

    # ------------------------------------------------------------------ title / library
    def show_title(self):
        self.play.overlay.clear()
        self.play.ending.stop()
        if self.play_adv is not None and self.play_adv is not self.edit_adv:
            self.play_adv.close()
        self.play_adv = None
        self.title.set_library_dirs([library_dir()])
        self.title.refresh()
        self._show(self.title)

    def _restore_samples(self):
        copied = seed_samples(force=True)
        QMessageBox.information(self, "Sample adventure", "Copied the sample into your library." if copied else
                                "The sample adventure is already in your library.")
        if self.stack.currentWidget() is self.title:
            self.title.refresh()

    # ------------------------------------------------------------------ open / new / save
    def _confirm_close_edit(self) -> bool:
        if not self.edit_adv or not self.edit_adv.dirty:
            return True
        r = QMessageBox.question(self, "Unsaved changes", "Save the changes to '%s' first?" % self.edit_adv.data["meta"]["title"],
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Cancel:
            return False
        if r == QMessageBox.Save:
            return self.save()
        bundle.remove_recovery(self.edit_adv.data["meta"]["id"])
        return True

    def _set_edit(self, adv: bundle.Adventure):
        if self.edit_adv is not None and self.edit_adv is not adv:
            if self.play_adv is self.edit_adv:
                self.play_adv = None
            self.edit_adv.close()
        self.edit_adv = adv
        self.editor.set_adventure(adv)
        self._show(self.editor)

    def new_adventure(self):
        if not self._confirm_close_edit():
            return
        title, ok = QInputDialog.getText(self, "New adventure", "Title of your adventure:", text="Untitled Adventure")
        if not ok:
            return
        adv = bundle.Adventure.new(title.strip() or "Untitled Adventure")
        art.ensure_placeholders(adv)
        adv.dirty = True
        self._set_edit(adv)
        self.statusBar().showMessage("New adventure. Every picture is a placeholder you can replace.", 8000)

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open an adventure", library_dir(),
                                              "Witch Mountain adventures (*.wmadv adventure.json);;All files (*)")
        if path:
            self.edit_file(path)

    def _load(self, path) -> bundle.Adventure | None:
        try:
            return bundle.Adventure.load(path)
        except Exception as e:  # noqa: BLE001
            log.exception("open failed")
            QMessageBox.warning(self, "Can't open", "Couldn't open %s:\n\n%s" % (os.path.basename(path), e))
            return None

    def edit_file(self, path: str):
        if not self._confirm_close_edit():
            return
        adv = self._load(path)
        if adv is None:
            return
        made = art.ensure_placeholders(adv, level_icons=False)
        if made:
            adv.dirty = True
        settings.add_recent(path)
        self._set_edit(adv)

    def save(self) -> bool:
        if not self.edit_adv:
            return False
        if not self.edit_adv.path or self.edit_adv.path in bundle.builtin_adventures():
            return self.save_as()
        return self._save_to(self.edit_adv.path)

    def save_as(self) -> bool:
        if not self.edit_adv:
            return False
        lib = library_dir()
        os.makedirs(lib, exist_ok=True)
        start = os.path.join(lib, model.slug(self.edit_adv.data["meta"]["title"]) + bundle.EXT)
        path, _ = QFileDialog.getSaveFileName(self, "Save adventure as", start, "Witch Mountain adventure (*.wmadv)")
        if not path:
            return False
        if not path.lower().endswith(bundle.EXT):
            path += bundle.EXT
        return self._save_to(path, as_folder=False)

    def _save_to(self, path, as_folder=None) -> bool:
        self.editor.flush()
        try:
            p = self.edit_adv.save(path, as_folder)
        except Exception as e:  # noqa: BLE001
            log.exception("save failed")
            QMessageBox.warning(self, "Save failed", "Couldn't save:\n\n%s" % e)
            return False
        settings.add_recent(p)
        bundle.remove_recovery(self.edit_adv.data["meta"]["id"])
        self.statusBar().showMessage("Saved %s" % p, 6000)
        self._update_title()
        return True

    def export_folder(self):
        if not self.edit_adv:
            return
        d = QFileDialog.getExistingDirectory(self, "Export into which (empty) folder?", os.path.expanduser("~"))
        if not d:
            return
        target = os.path.join(d, model.slug(self.edit_adv.data["meta"]["title"]))
        try:
            keep, was = self.edit_adv.path, self.edit_adv.dirty
            self.edit_adv.save(target, as_folder=True)
            self.edit_adv.path, self.edit_adv.dirty = keep, was
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Export failed", str(e))
            return
        self.statusBar().showMessage("Exported to %s" % target, 8000)

    def recover(self, r: dict):
        if not self._confirm_close_edit():
            return
        adv = self._load(r["file"])
        if adv is None:
            return
        adv.path = r.get("original") or ""
        adv.dirty = True
        self._set_edit(adv)
        self.statusBar().showMessage("Recovered unsaved work. Save it to keep it.", 8000)

    def _restart_recovery_timer(self):
        mins = settings.get("recovery_minutes")
        if mins > 0:
            self.recovery_timer.start(mins * 60 * 1000)
        else:
            self.recovery_timer.stop()

    def _write_recovery(self):
        if self.edit_adv and self.edit_adv.dirty:
            try:
                bundle.write_recovery(self.edit_adv)
            except Exception as e:  # noqa: BLE001
                log.warning("safety copy failed: %s", e)

    # ------------------------------------------------------------------ play
    def test_play(self, start_pid):
        if not self.edit_adv:
            return
        self.editor.flush()
        probs = model.check(self.edit_adv.data, self.edit_adv.file_exists)
        errs = [p for p in probs if p.level == "error"]
        if errs:
            r = QMessageBox.question(self, "Problems found", "The Check tab lists %d error(s), e.g.:\n\n%s\n\nPlay anyway?"
                                     % (len(errs), errs[0].message))
            if r != QMessageBox.Yes:
                return
        try:
            self.play.start(self.edit_adv, None, True, start_pid)
        except ValueError as e:
            QMessageBox.warning(self, "Can't play", str(e))
            return
        self._show(self.play)

    def back_to_editor(self):
        self.play.overlay.clear()
        self.play.ending.stop()
        if self.edit_adv:
            self._show(self.editor)
        else:
            self.show_title()

    def _play_adv_from(self, path) -> bundle.Adventure | None:
        if self.edit_adv is not None and self.edit_adv.path and os.path.abspath(self.edit_adv.path) == os.path.abspath(path) \
                and not self.edit_adv.dirty:
            return self.edit_adv
        adv = self._load(path)
        if adv is not None:
            art.ensure_placeholders(adv, level_icons=False)
        return adv

    def play_file(self, path: str, save: dict | None = None):
        adv = self._play_adv_from(path)
        if adv is None:
            return
        state = None
        if save is not None:
            try:
                state = engine.GameState.from_save(adv.data, save)
            except ValueError as e:
                QMessageBox.warning(self, "Can't continue", str(e))
                if adv is not self.edit_adv:
                    adv.close()
                return
        if self.play_adv is not None and self.play_adv is not adv and self.play_adv is not self.edit_adv:
            self.play_adv.close()
        self.play_adv = adv
        try:
            self.play.start(adv, state, False)
        except ValueError as e:
            QMessageBox.warning(self, "Can't play", str(e))
            return
        self._show(self.play)

    def resume_save(self, save: dict):
        path = bundle.find_adventure_for_save(save, [library_dir()])
        if not path:
            QMessageBox.warning(self, "Can't continue", "Couldn't find the adventure '%s' this game belongs to. "
                                "Put its .wmadv file back in the library folder." % save.get("adventure_title", "?"))
            return
        self.play_file(path, save)

    def continue_latest(self):
        live = [s for s in bundle.list_saves() if s.get("status") == "playing"]
        if live:
            self.resume_save(live[0])

    def load_game_dialog(self):
        dlg = SavesDialog(self)
        if dlg.exec_() and dlg.chosen:
            self.resume_save(dlg.chosen)

    # ------------------------------------------------------------------ misc
    def _show_check(self):
        for i in range(self.editor.tabs.count()):
            if self.editor.tabs.tabText(i).startswith("Check"):
                self.editor.tabs.setCurrentIndex(i)
        self.editor.run_check()

    def _toggle_anim(self):
        settings.put("animations", self.a_anim.isChecked())

    def settings_dialog(self):
        dlg = SettingsDialog(self)
        if dlg.exec_():
            clear_pixmap_cache()
            theme._paper_cache.clear()
            self.a_anim.setChecked(settings.get("animations"))
            self._restart_recovery_timer()
            self.play._update_mute()
            self.title.set_library_dirs([library_dir()])
            if self.stack.currentWidget() is self.title:
                self.title.refresh()
            self.update()

    def help_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("How Witch Mountain works")
        v = QVBoxLayout(dlg)
        tb = QTextBrowser()
        tb.setOpenExternalLinks(True)
        p = os.path.join(bundle.package_data_dir(), "guide.md")
        try:
            with open(p, encoding="utf-8") as fh:
                tb.setMarkdown(fh.read())
        except OSError:
            tb.setPlainText("The guide is missing. See README.md.")
        v.addWidget(tb)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(860, 720)
        dlg.exec_()

    def about(self):
        QMessageBox.about(self, "About Witch Mountain",
                          "<h2>Witch Mountain %s</h2><p>Write and play choose-your-own-adventure gamebooks in the "
                          "style of the 1980s classics.</p><p>\u00a9 2026 Kevin Shea \u2014 MIT licence.<br>Fonts: IM FELL "
                          "(Igino Marini), UnifrakturMaguntia, Old Standard TT \u2014 SIL Open Font License.</p>" % __version__)

    def closeEvent(self, ev):
        if not self._confirm_close_edit():
            ev.ignore()
            return
        audio.sounds().stop_all()
        if self.edit_adv:
            self.edit_adv.close()
        if self.play_adv and self.play_adv is not self.edit_adv:
            self.play_adv.close()
        ev.accept()


def make_app(argv) -> QApplication:
    from PyQt5.QtCore import QCoreApplication
    render = "software" if os.environ.get("WITCH_MOUNTAIN_SOFTWARE") else settings.effective("render")
    if render == "software":
        os.environ.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
        os.environ.setdefault("QT_XCB_GL_INTEGRATION", "none")
        QCoreApplication.setAttribute(Qt.AA_UseSoftwareOpenGL, True)
    elif render == "gl":
        QCoreApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)
    scale = settings.get("ui_scale")
    if scale and abs(scale - 1.0) > 0.01 and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = str(scale)
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication.instance() or QApplication(list(argv))
    app.setApplicationName("witch-mountain")
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    theme.load_fonts()
    app.setPalette(theme.editor_palette())
    app.setStyleSheet(theme.APP_QSS)
    app.setWindowIcon(app_icon())
    return app
