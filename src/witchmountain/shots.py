"""Screenshot mode, used by the test suite and to make the README pictures (hidden options)."""
from __future__ import annotations

import os
import random

from PyQt5.QtCore import QEventLoop, QTimer

from . import art, bundle, engine, model


def _wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(max(1, ms), loop.quit)
    loop.exec_()


def _sample_path(win) -> str:
    from .app import library_dir
    for s in bundle.scan_library(library_dir()):
        if not s["error"] and "witch" in s["title"].lower():
            return s["path"]
    b = bundle.builtin_adventures()
    return b[0] if b else ""


def _tab(win, name: str) -> None:
    t = win.editor.tabs
    for i in range(t.count()):
        if t.tabText(i).lower().startswith(name):
            t.setCurrentIndex(i)
            return


def take(qapp, win, a) -> int:
    w, h = (int(x) for x in a.size.lower().split("x"))
    win.resize(w, h)
    win.show()
    _wait(150)
    view = a.view
    path = a.file or _sample_path(win)
    grab_widget = win
    if view in ("title", "titlepage"):
        win.show_title()
        _wait(200)
        if view == "titlepage" and path:
            win.title.open_book_path(path)
    elif view in ("editor", "character", "meters", "items", "endings", "map", "check", "adventure"):
        win.edit_file(path)
        tab = {"editor": "pages"}.get(view, view)
        _tab(win, tab)
        if view == "editor" and a.section:
            p = model.page_by_number(win.edit_adv.data, a.section)
            if p:
                win.editor.open_page(p["id"])
        if view == "map":
            _wait(100)
            win.editor.map.fit() if hasattr(win.editor.map, "fit") else None
        if view == "check":
            win.editor.run_check()
    else:  # play-based views
        adv = bundle.Adventure.load(path)
        art.ensure_placeholders(adv, level_icons=False)
        win.play_adv = adv
        st = engine.GameState(adv.data, random.Random(a.seed))
        start = None
        if a.section:
            p = model.page_by_number(adv.data, a.section)
            start = p["id"] if p else None
        st.start(start)
        last = None
        for tok in [t for t in a.choices.split(",") if t.strip()]:
            if st.status != "playing":
                break
            last = st.choose(int(tok) - 1)
        win.play.start(adv, st, False, autosave=False)
        win._show(win.play)
        _wait(120)
        if view == "dice":
            from .widgets import DiceDialog
            p = st.current_page()
            c = next((c for c in p["choices"] if c["kind"] == "test"), None)
            if c is not None:
                probe = engine.GameState(adv.data, random.Random(a.seed))
                probe.start(p["id"])
                probe.stats, probe.meters, probe.items, probe.gold = dict(st.stats), dict(st.meters), list(st.items), st.gold
                out = probe.choose(p["choices"].index(c))
                def lab(tg):
                    if model.is_ending_link(tg):
                        return (model.ending_by_id(adv.data, tg) or {}).get("name", "?")
                    return str((model.page_by_id(adv.data, tg) or {}).get("number", "?"))
                dlg = DiceDialog(adv.data, out["test"], lab(c["test"]["success"]), lab(c["test"]["failure"]), win)
                dlg.show()
                _wait(a.wait + 1600)
                grab_widget = None
                pm = win.grab()
                from PyQt5.QtGui import QPainter
                pnt = QPainter(pm)
                g = dlg.geometry()
                pos = win.mapFromGlobal(dlg.mapToGlobal(dlg.rect().topLeft())) if dlg.isWindow() else g.topLeft()
                if dlg.isWindow():
                    pos = type(pos)((w - dlg.width()) // 2, (h - dlg.height()) // 2)
                pnt.drawPixmap(pos, dlg.grab())
                pnt.end()
                return _save(pm, a.screenshot)
        elif view == "popup" and last is not None:
            win.play._after_step(last["changes"])
        elif view == "popup":
            m = adv.data["character"]["meters"][1]
            pop = m["popups"]["max"]
            win.play.overlay.enqueue({"image": adv.abs_image(pop["image"]), "caption": pop["caption"],
                                      "anim": pop["anim"], "duration_ms": 8000, "sound": ""})
    _wait(a.wait)
    pm = (grab_widget or win).grab()
    return _save(pm, a.screenshot)


def _save(pm, out: str) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    ok = pm.save(out, "JPG" if out.lower().endswith((".jpg", ".jpeg")) else "PNG", 90)
    print("saved %s (%dx%d)" % (out, pm.width(), pm.height()) if ok else "could not save %s" % out)
    return 0 if ok else 1
