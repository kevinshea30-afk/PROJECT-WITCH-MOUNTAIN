"""Command-line entry point: witch-mountain [FILE] [options]."""
from __future__ import annotations

import argparse
import logging
import os
import random
import sys
import tempfile

from . import APP_NAME, __version__


def _setup_logging(verbose: bool) -> str:
    from . import bundle
    d = bundle.cache_home()
    path = os.path.join(d, "witch-mountain.log")
    handlers = [logging.StreamHandler(sys.stderr)]
    try:
        os.makedirs(d, exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
            os.replace(path, path + ".1")
        handlers.append(logging.FileHandler(path, encoding="utf-8"))
    except OSError:
        path = ""
    handlers[0].setLevel(logging.DEBUG if verbose else logging.WARNING)
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return path


def validate(path: str) -> int:
    """Check an adventure file without opening a window. Exit code 0 = no errors."""
    from . import bundle, model
    try:
        adv = bundle.Adventure.load(path)
    except Exception as e:  # noqa: BLE001
        print("ERROR: can't open %s: %s" % (path, e))
        return 2
    try:
        probs = model.check(adv.data, adv.file_exists)
        n = model.summary_counts(probs)
        print("%s: '%s' by %s, %d sections" % (os.path.basename(path), adv.data["meta"]["title"],
                                                adv.data["meta"]["author"] or "?", len(adv.data["pages"])))
        for p in probs:
            print("  %-7s %s" % (p.level.upper(), p.message))
        print("%d error(s), %d warning(s), %d note(s)" % (n["error"], n["warning"], n["info"]))
        return 1 if n["error"] else 0
    finally:
        adv.close()


def self_test() -> int:
    """A quick health check: model, engine, saving and the bundled sample. No window needed."""
    from . import bundle, engine, model
    ok = True

    def say(good, msg):
        nonlocal ok
        ok = ok and good
        print("[%s] %s" % ("ok" if good else "FAIL", msg))

    say(sys.version_info >= (3, 10), "Python %d.%d" % sys.version_info[:2])
    try:
        from PyQt5.QtCore import QT_VERSION_STR
        say(True, "PyQt5 / Qt %s" % QT_VERSION_STR)
    except Exception as e:  # noqa: BLE001
        say(False, "PyQt5 missing: %s (sudo apt install python3-pyqt5)" % e)
    try:
        from PyQt5 import QtMultimedia
        del QtMultimedia
        print("[ok] Qt Multimedia (sound) available")
    except Exception as e:  # noqa: BLE001
        print("[--] Qt Multimedia not available, the game will be silent: %s" % e)
    samples = bundle.builtin_adventures()
    say(bool(samples), "bundled sample adventure found")
    fonts = os.path.join(bundle.package_data_dir(), "fonts")
    say(os.path.isdir(fonts) and len([f for f in os.listdir(fonts) if f.endswith(".ttf")]) >= 5, "bundled fonts")
    for s in samples:
        adv = bundle.Adventure.load(s)
        try:
            probs = model.check(adv.data, adv.file_exists)
            errs = [p for p in probs if p.level == "error"]
            say(not errs, "sample '%s' checks clean%s" % (adv.data["meta"]["title"], "" if not errs else ": " + errs[0].message))
            # random walks: every path must end in an ending or keep going without errors
            endings = set()
            for seed in range(60):
                st = engine.GameState(adv.data, random.Random(seed))
                st.start()
                rng = random.Random(seed * 7 + 1)
                for _ in range(200):
                    if st.status != "playing":
                        endings.add(st.ending)
                        break
                    p = st.current_page()
                    if p["ending"] != "none" or not p["choices"]:
                        endings.add(p["ending"])
                        break
                    opts = [i for i, _c, okc, _w in st.visible_choices() if okc]
                    if not opts:
                        break
                    st.choose(rng.choice(opts))
            say(len(endings) >= 3, "random play-throughs reach endings: %s" % ", ".join(sorted(e for e in endings if e)))
            with tempfile.TemporaryDirectory() as td:
                out = adv.save(os.path.join(td, "copy" + bundle.EXT))
                again = bundle.Adventure.load(out)
                say(again.data == adv.data, "save and re-open round trip")
                again.close()
            st = engine.GameState(adv.data, random.Random(1))
            st.start()
            st2 = engine.GameState.from_save(adv.data, st.to_save())
            say(st2.page == st.page and st2.meters == st.meters, "saved game round trip")
        finally:
            adv.close()
    print("Self-test %s." % ("passed" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="witch-mountain", description="%s %s: write and play gamebook adventures."
                                 % (APP_NAME, __version__))
    ap.add_argument("file", nargs="?", help="an adventure (.wmadv, folder or adventure.json) to show on its title page, "
                                            "or a saved game (.wmsave) to continue")
    ap.add_argument("--play", action="store_true", help="start playing FILE straight away")
    ap.add_argument("--edit", action="store_true", help="open FILE in the builder")
    ap.add_argument("--version", action="version", version="%s %s" % (APP_NAME, __version__))
    ap.add_argument("--self-test", action="store_true", help="check the installation and exit")
    ap.add_argument("--validate", metavar="FILE", help="check an adventure file and exit (0 = no errors)")
    ap.add_argument("--low-spec", action="store_true", help="this run only: no animations or sound, plain paper")
    ap.add_argument("--software", action="store_true", help="this run only: software rendering")
    ap.add_argument("--verbose", action="store_true", help="log debugging detail")
    ap.add_argument("--screenshot", metavar="IMAGE", help=argparse.SUPPRESS)
    ap.add_argument("--view", default="title", help=argparse.SUPPRESS)
    ap.add_argument("--section", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--choices", default="", help=argparse.SUPPRESS)
    ap.add_argument("--seed", type=int, default=3, help=argparse.SUPPRESS)
    ap.add_argument("--size", default="1440x900", help=argparse.SUPPRESS)
    ap.add_argument("--wait", type=int, default=900, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.low_spec:
        os.environ["WITCH_MOUNTAIN_LOW_SPEC"] = "1"
    if a.software:
        os.environ["WITCH_MOUNTAIN_SOFTWARE"] = "1"
    logpath = _setup_logging(a.verbose)
    if a.self_test:
        return self_test()
    if a.validate:
        return validate(a.validate)
    from . import app as appmod
    from . import bundle
    from PyQt5.QtWidgets import QMessageBox
    bundle.clean_stale_workdirs()
    qapp = appmod.make_app([sys.argv[0]])
    log = logging.getLogger("witch-mountain")
    log.info("%s %s starting (log: %s)", APP_NAME, __version__, logpath)
    try:
        appmod.seed_samples()
    except OSError as e:
        log.warning("couldn't copy the sample adventure into the library: %s", e)
    win = appmod.MainWindow()
    if a.screenshot:
        from .shots import take
        return take(qapp, win, a)
    win.show()
    if a.file:
        path = os.path.abspath(a.file)
        if path.endswith(bundle.SAVE_EXT):
            import json
            try:
                with open(path, encoding="utf-8") as fh:
                    win.resume_save(json.load(fh))
            except (OSError, ValueError) as e:
                QMessageBox.warning(win, "Can't continue", str(e))
        elif a.play:
            win.play_file(path)
        elif a.edit:
            win.edit_file(path)
        else:
            if os.path.basename(path) == "adventure.json":
                path = os.path.dirname(path)
            s = bundle.read_summary(path)      # its title page: Play / Continue / Edit
            if s["error"]:
                QMessageBox.warning(win, "Can't open", "Couldn't open %s:\n\n%s" % (os.path.basename(path), s["error"]))
            else:
                win.title.open_book(s)
    return qapp.exec_()
