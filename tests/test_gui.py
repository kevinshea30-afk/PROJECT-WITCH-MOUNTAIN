import time

from PyQt5.QtTest import QTest

from witchmountain import bundle, engine, model


def _pump(ms=50):
    QTest.qWait(ms)


def test_main_window_flows(qapp, tmp_path):
    from witchmountain import app as appmod
    appmod.seed_samples()
    win = appmod.MainWindow()
    win.resize(1280, 800)
    win.show()
    _pump()
    assert win.title.books, "the sample should be on the shelf"
    win.title.open_book(win.title.books[0])
    assert win.title.right.currentIndex() == 1
    win.edit_file(win.title.books[0]["path"])
    assert win.stack.currentWidget() is win.editor
    for i in range(win.editor.tabs.count()):
        win.editor.tabs.setCurrentIndex(i)
        _pump(10)
    n = len(win.edit_adv.data["pages"])
    win.editor.open_page(win.edit_adv.data["start_page"])
    win.editor.add_page()
    win.editor.insert_page()
    win.editor.duplicate_page()
    assert len(win.edit_adv.data["pages"]) == n + 3
    newest = model.page_by_id(win.edit_adv.data, win.editor.cur_pid)
    assert newest["image"] and win.edit_adv.file_exists(newest["image"])
    win.editor.undo()
    win.editor.flush()
    out = win._save_to(str(tmp_path / "edited.wmadv"))
    assert out
    win.test_play(None)
    assert win.stack.currentWidget() is win.play
    pv = win.play
    pv.choose([b.index for b in pv._buttons if b.ok][0])
    _pump()
    pv.state.apply_effects({"stats": {}, "meters": {"meter1": -99}, "gold": 0, "gain": [], "lose": []})
    pv.state._check_rules([{"kind": "meter", "id": "meter1", "old": 1, "new": 0, "delta": -1}])
    pv.render()
    _pump()
    assert pv.stack.currentIndex() == 1, "ending screen should show"
    pv.overlay.clear()
    win.edit_adv.dirty = False
    win.close()


def test_popup_overlay_never_blocks(qapp):
    from witchmountain.widgets import PopupOverlay
    from PyQt5.QtWidgets import QWidget
    host = QWidget()
    host.resize(800, 600)
    host.show()
    ov = PopupOverlay(host)
    for i in range(10):
        ov.enqueue({"image": "", "caption": "x%d" % i, "anim": "wobble", "duration_ms": 500, "sound": ""})
    assert len(ov.queue) <= 6
    t0 = time.time()
    while ov.isVisible() and time.time() - t0 < 8:
        _pump(50)
    assert not ov.isVisible()


def test_big_adventure_editor_is_responsive(qapp):
    from bigadv import make_big
    from witchmountain.editor import Editor
    adv = bundle.Adventure.new("Big")
    adv.data = make_big(450)
    ed = Editor()
    ed.resize(1400, 900)
    ed.show()
    t0 = time.perf_counter()
    ed.set_adventure(adv)
    _pump()
    t_open = time.perf_counter() - t0
    ids = [p["id"] for p in adv.data["pages"]]
    t0 = time.perf_counter()
    for pid in ids[::45]:
        ed.open_page(pid)
    t_switch = (time.perf_counter() - t0) / len(ids[::45])
    t0 = time.perf_counter()
    for i in range(ed.tabs.count()):
        if ed.tabs.tabText(i) == "Map":
            ed.tabs.setCurrentIndex(i)
    ed.map.set_adventure(adv.data) if hasattr(ed.map, "set_adventure") else None
    _pump()
    t_map = time.perf_counter() - t0
    assert len(ed.map.nodes) >= 450, "the map should show every section"
    t0 = time.perf_counter()
    ed.run_check()
    t_check = time.perf_counter() - t0
    t0 = time.perf_counter()
    model.renumber(adv.data, "shuffle", seed=1)
    ed.refresh_all()
    t_renum = time.perf_counter() - t0
    print("\nBIG editor 450 sections: open %.2fs, page switch %.0f ms, map %.2fs, check %.2fs, shuffle+refresh %.2fs"
          % (t_open, t_switch * 1000, t_map, t_check, t_renum))
    assert t_open < 8 and t_switch < 1.0 and t_map < 8 and t_check < 3
    ed.close()
    adv.close()


def test_game_state_from_play_view_saves(qapp, sample):
    st = engine.GameState(sample.data)
    st.start()
    assert bundle.write_save(st.to_save(), auto=True)
