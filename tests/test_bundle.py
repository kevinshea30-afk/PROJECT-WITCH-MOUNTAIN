import os
import time
import zipfile

import pytest

from witchmountain import bundle, model


def test_save_and_reload_zip_and_folder(sample, tmp_path):
    z = sample.save(str(tmp_path / "a.wmadv"))
    again = bundle.Adventure.load(z)
    assert again.data == sample.data
    assert all(again.file_exists(r) for r in model.media_refs(again.data))
    again.close()
    f = sample.save(str(tmp_path / "folder"), as_folder=True)
    again = bundle.Adventure.load(f)
    assert again.data == sample.data
    again.close()


def test_rejects_unsafe_zip(tmp_path):
    p = tmp_path / "evil.wmadv"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("adventure.json", "{}")
        zf.writestr("../../etc/x", "boom")
        zf.writestr("images/../../y.jpg", "boom")
        zf.writestr("run.sh", "boom")
    a = bundle.Adventure.load(str(p))      # unsafe entries are skipped, never written
    try:
        for root, _dirs, files in os.walk(a.workdir):
            for f in files:
                assert f not in ("x", "y.jpg", "run.sh")
        assert not os.path.exists(os.path.join(os.path.dirname(a.workdir), "y.jpg"))
    finally:
        a.close()


def test_damaged_file_is_a_clean_error(tmp_path):
    p = tmp_path / "bad.wmadv"
    p.write_bytes(b"not a zip")
    with pytest.raises(ValueError):
        bundle.Adventure.load(str(p))


def test_library_scan_and_summary(sample, tmp_path):
    sample.save(str(tmp_path / "one.wmadv"))
    found = bundle.scan_library(str(tmp_path))
    assert len(found) == 1 and found[0]["title"] == "Beneath Witch Mountain" and found[0]["cover"]


def test_big_adventure_save_load_speed(qapp, tmp_path):
    from bigadv import make_big
    from witchmountain import art
    adv = bundle.Adventure.new("Big")
    adv.data = make_big(450)
    t0 = time.perf_counter()
    art.ensure_placeholders(adv, level_icons=False)
    t_ph = time.perf_counter() - t0
    t0 = time.perf_counter()
    p = adv.save(str(tmp_path / "big.wmadv"))
    t_save = time.perf_counter() - t0
    t0 = time.perf_counter()
    again = bundle.Adventure.load(p)
    t_load = time.perf_counter() - t0
    t0 = time.perf_counter()
    probs = model.check(again.data, again.file_exists)
    t_check = time.perf_counter() - t0
    print("\nBIG 450 sections: placeholders %.1fs, save %.2fs, load %.2fs, check %.2fs, file %.1f MB, %d notes"
          % (t_ph, t_save, t_load, t_check, os.path.getsize(p) / 1e6, len(probs)))
    assert len(again.data["pages"]) == 450
    assert t_save < 15 and t_load < 15 and t_check < 3
    again.close()
    adv.close()
