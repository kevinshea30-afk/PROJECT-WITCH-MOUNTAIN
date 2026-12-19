"""Adventure files on disk.

An adventure is saved as ONE file, "<name>.wmadv": an ordinary ZIP archive holding
    adventure.json        the whole adventure (see README, "File format")
    images/...            every picture it uses (JPG or PNG)
An unpacked folder holding adventure.json + images/ can be opened and saved too.

While an adventure is open, its pictures live in a private working folder under
~/.cache/witch-mountain/work/, so nothing on disk changes until you press Save.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import uuid
import zipfile

from . import model

EXT = ".wmadv"
SAVE_EXT = ".wmsave"
IMAGE_EXTS = (".jpg", ".jpeg", ".png")
MAX_UNPACKED = 400 * 1024 * 1024        # refuse archives that unpack to more than 400 MB
MAX_MEMBERS = 5000


# ----------------------------------------------------------------------------- folders

def _xdg(var: str, *fallback: str) -> str:
    v = os.environ.get(var)
    return v if v and os.path.isabs(v) else os.path.join(os.path.expanduser("~"), *fallback)


def config_home() -> str:
    return os.path.join(_xdg("XDG_CONFIG_HOME", ".config"), "witch-mountain")


def data_home() -> str:
    return os.path.join(_xdg("XDG_DATA_HOME", ".local", "share"), "witch-mountain")


def cache_home() -> str:
    return os.path.join(_xdg("XDG_CACHE_HOME", ".cache"), "witch-mountain")


def saves_dir() -> str:
    return os.path.join(data_home(), "saves")


def recovery_dir() -> str:
    return os.path.join(data_home(), "recovery")


def documents_dir() -> str:
    """The user's Documents folder (honours ~/.config/user-dirs.dirs)."""
    home = os.path.expanduser("~")
    cfg = os.path.join(_xdg("XDG_CONFIG_HOME", ".config"), "user-dirs.dirs")
    try:
        with open(cfg, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("XDG_DOCUMENTS_DIR="):
                    v = line.split("=", 1)[1].strip().strip('"').replace("$HOME", home)
                    if v and os.path.abspath(v) != os.path.abspath(home):
                        return v
    except OSError:
        pass
    return os.path.join(home, "Documents")


def default_library_dir() -> str:
    return os.path.join(documents_dir(), "Witch Mountain", "Adventures")


def package_data_dir() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def builtin_adventures() -> list:
    d = os.path.join(package_data_dir(), "adventures")
    if not os.path.isdir(d):
        return []
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(EXT))


# ----------------------------------------------------------------------------- zip helpers

def _safe_member(name: str) -> bool:
    if name.startswith("/") or "\\" in name or ".." in name.split("/"):
        return False
    if name == "adventure.json":
        return True
    if name.startswith("images/") and name.count("/") == 1:
        return os.path.splitext(name)[1].lower() in IMAGE_EXTS
    if name.startswith("sounds/") and name.count("/") == 1:
        return os.path.splitext(name)[1].lower() in model.SOUND_EXTS
    return False


def _read_json_from_zip(zf: zipfile.ZipFile) -> dict:
    try:
        raw = zf.read("adventure.json")
    except KeyError:
        raise ValueError("this file has no adventure.json inside, so it isn't a Witch Mountain adventure")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("adventure.json is damaged: %s" % e)


def _check_zip(zf: zipfile.ZipFile) -> list:
    infos = zf.infolist()
    if len(infos) > MAX_MEMBERS:
        raise ValueError("this adventure file has too many entries")
    total = sum(i.file_size for i in infos)
    if total > MAX_UNPACKED:
        raise ValueError("this adventure file is too big to open (over 400 MB unpacked)")
    return [i for i in infos if not i.is_dir() and _safe_member(i.filename)]


def read_summary(path: str) -> dict:
    """Title, author, description and cover bytes of an adventure without fully opening it."""
    out = {"path": path, "title": os.path.basename(path), "author": "", "description": "", "id": "",
           "cover": b"", "pages": 0, "mtime": 0.0, "error": ""}
    try:
        out["mtime"] = os.path.getmtime(path)
        if os.path.isdir(path):
            with open(os.path.join(path, "adventure.json"), encoding="utf-8") as f:
                data = json.load(f)
            cov = data.get("meta", {}).get("cover", "")
            if cov and _safe_member(cov) and os.path.isfile(os.path.join(path, cov)):
                with open(os.path.join(path, cov), "rb") as f:
                    out["cover"] = f.read()
        else:
            with zipfile.ZipFile(path) as zf:
                _check_zip(zf)
                data = _read_json_from_zip(zf)
                cov = data.get("meta", {}).get("cover", "")
                if cov and _safe_member(cov):
                    try:
                        out["cover"] = zf.read(cov)
                    except KeyError:
                        pass
        meta = data.get("meta", {}) if isinstance(data, dict) else {}
        out.update(title=str(meta.get("title") or out["title"]), author=str(meta.get("author") or ""),
                   description=str(meta.get("description") or ""), id=str(meta.get("id") or ""),
                   pages=len(data.get("pages") or []))
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError, AttributeError) as e:
        out["error"] = str(e) or e.__class__.__name__
    return out


def scan_library(folder: str) -> list:
    """All adventures (.wmadv files and unpacked folders) directly inside folder."""
    out = []
    if not folder or not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder), key=str.lower):
        p = os.path.join(folder, name)
        if name.startswith("."):
            continue
        if (os.path.isfile(p) and name.lower().endswith(EXT)) or \
                (os.path.isdir(p) and os.path.isfile(os.path.join(p, "adventure.json"))):
            out.append(read_summary(p))
    return out


# ----------------------------------------------------------------------------- the open adventure

def _new_workdir() -> str:
    base = os.path.join(cache_home(), "work")
    os.makedirs(base, exist_ok=True)
    d = os.path.join(base, "%d-%s" % (os.getpid(), uuid.uuid4().hex[:8]))
    os.makedirs(os.path.join(d, "images"))
    os.makedirs(os.path.join(d, "sounds"))
    return d


def clean_stale_workdirs(max_age_hours: float = 12) -> None:
    base = os.path.join(cache_home(), "work")
    if not os.path.isdir(base):
        return
    now = time.time()
    for name in os.listdir(base):
        p = os.path.join(base, name)
        try:
            pid = int(name.split("-", 1)[0])
        except ValueError:
            continue
        if pid == os.getpid():
            continue
        alive = os.path.exists("/proc/%d" % pid)
        try:
            old = now - os.path.getmtime(p) > max_age_hours * 3600
        except OSError:
            continue
        if not alive or old:
            shutil.rmtree(p, ignore_errors=True)


class Adventure:
    """An adventure being edited or played: its data plus a private working folder for pictures."""

    def __init__(self, data: dict, workdir: str, path: str = ""):
        self.data = data
        self.workdir = workdir
        self.path = path                 # the .wmadv file or folder it came from ("" = never saved)
        self.dirty = False

    # ------------------------------------------------------------------ create / open
    @classmethod
    def new(cls, title: str = "Untitled Adventure") -> "Adventure":
        return cls(model.default_adventure(title), _new_workdir(), "")

    @classmethod
    def load(cls, path: str) -> "Adventure":
        path = os.path.abspath(path)
        if os.path.isfile(path) and os.path.basename(path) == "adventure.json":
            path = os.path.dirname(path)
        wd = _new_workdir()
        try:
            if os.path.isdir(path):
                jp = os.path.join(path, "adventure.json")
                if not os.path.isfile(jp):
                    raise ValueError("this folder has no adventure.json")
                with open(jp, encoding="utf-8") as f:
                    try:
                        raw = json.load(f)
                    except json.JSONDecodeError as e:
                        raise ValueError("adventure.json is damaged: %s" % e)
                for sub in ("images", "sounds"):
                    src_dir = os.path.join(path, sub)
                    if os.path.isdir(src_dir):
                        for name in os.listdir(src_dir):
                            sp = os.path.join(src_dir, name)
                            if os.path.isfile(sp) and _safe_member(sub + "/" + name):
                                shutil.copy2(sp, os.path.join(wd, sub, name))
            else:
                try:
                    zf = zipfile.ZipFile(path)
                except zipfile.BadZipFile:
                    raise ValueError("this file is damaged or isn't a Witch Mountain adventure")
                with zf:
                    members = _check_zip(zf)
                    raw = _read_json_from_zip(zf)
                    for info in members:
                        if info.filename != "adventure.json":
                            with zf.open(info) as src, open(os.path.join(wd, info.filename), "wb") as dst:
                                shutil.copyfileobj(src, dst)
            data = model.normalise(raw)
        except Exception:
            shutil.rmtree(wd, ignore_errors=True)
            raise
        adv = cls(data, wd, path)
        return adv

    # ------------------------------------------------------------------ pictures
    def abs_image(self, rel: str) -> str:
        if not rel or not _safe_member(rel):
            return ""
        p = os.path.join(self.workdir, rel)
        return p if os.path.isfile(p) else ""

    def image_exists(self, rel: str) -> bool:
        return bool(self.abs_image(rel))

    abs_file = abs_image          # works for sounds/ too
    file_exists = image_exists

    def new_image_name(self, hint: str, ext: str = ".jpg", folder: str = "images") -> str:
        base = model.slug(hint) or "picture"
        n = 0
        while True:
            name = "%s/%s%s%s" % (folder, base, "" if n == 0 else "-%d" % n, ext)
            if not os.path.exists(os.path.join(self.workdir, name)):
                return name
            n += 1

    def write_image_bytes(self, rel: str, data: bytes) -> str:
        if not _safe_member(rel):
            raise ValueError("bad picture name %r" % rel)
        with open(os.path.join(self.workdir, rel), "wb") as f:
            f.write(data)
        return rel

    # ------------------------------------------------------------------ save
    def to_json(self) -> str:
        return json.dumps(self.data, indent=2, ensure_ascii=False)

    def save(self, path: str | None = None, as_folder: bool | None = None) -> str:
        path = os.path.abspath(path or self.path)
        if not path:
            raise ValueError("no file name")
        if as_folder is None:
            as_folder = os.path.isdir(path)
        used = sorted(set(r for r in model.media_refs(self.data) if self.file_exists(r)))
        js = self.to_json().encode("utf-8")
        if as_folder:
            for sub in ("images", "sounds"):
                os.makedirs(os.path.join(path, sub), exist_ok=True)
            for rel in used:
                dst = os.path.join(path, rel)
                if os.path.abspath(dst) != os.path.abspath(self.abs_file(rel)):
                    shutil.copy2(self.abs_file(rel), dst)
            keep = set(used)
            for sub in ("images", "sounds"):
                for name in os.listdir(os.path.join(path, sub)):
                    rel = sub + "/" + name
                    if rel not in keep and _safe_member(rel):
                        try:
                            os.remove(os.path.join(path, sub, name))
                        except OSError:
                            pass
            _atomic_write(os.path.join(path, "adventure.json"), js)
        else:
            if not path.lower().endswith(EXT):
                path += EXT
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".wm-", suffix=".tmp", dir=os.path.dirname(path) or ".")
            os.close(fd)
            try:
                with zipfile.ZipFile(tmp, "w") as zf:
                    zf.writestr(zipfile.ZipInfo("adventure.json", time.localtime()[:6]), js,
                                compress_type=zipfile.ZIP_DEFLATED)
                    for rel in used:     # pictures are already compressed: store them; deflate WAVs
                        ct = zipfile.ZIP_DEFLATED if rel.lower().endswith((".wav", ".flac")) else zipfile.ZIP_STORED
                        zf.write(self.abs_file(rel), rel, compress_type=ct)
                with zipfile.ZipFile(tmp) as zf:      # verify before replacing the old file
                    if zf.testzip() is not None:
                        raise OSError("the saved file didn't verify")
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
        self.path = path
        self.dirty = False
        return path

    def close(self) -> None:
        if self.workdir and os.path.isdir(self.workdir):
            shutil.rmtree(self.workdir, ignore_errors=True)
        self.workdir = ""


def _atomic_write(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ----------------------------------------------------------------------------- play saves

def list_saves() -> list:
    d = saves_dir()
    out = []
    if not os.path.isdir(d):
        return out
    for name in os.listdir(d):
        if not name.endswith(SAVE_EXT):
            continue
        p = os.path.join(d, name)
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("format") != "witch-mountain-save":
                continue
            data["_file"] = p
            data["_auto"] = name.startswith("auto-")
            out.append(data)
        except (OSError, ValueError):
            continue
    out.sort(key=lambda s: s.get("saved_at", 0), reverse=True)
    return out


def write_save(data: dict, auto: bool = False) -> str:
    os.makedirs(saves_dir(), exist_ok=True)
    if auto:
        name = "auto-%s%s" % (model.slug(data["adventure_id"]), SAVE_EXT)
    else:
        name = "%s-%s%s" % (model.slug(data["adventure_title"]), time.strftime("%Y%m%d-%H%M%S"), SAVE_EXT)
    p = os.path.join(saves_dir(), name)
    _atomic_write(p, json.dumps(data, indent=1).encode("utf-8"))
    return p


def find_adventure_for_save(save: dict, library_dirs: list) -> str:
    """The adventure file a save belongs to: its recorded path, else search the library by id."""
    p = save.get("adventure_path") or ""
    if p and os.path.exists(p) and read_summary(p).get("id") == save.get("adventure_id"):
        return p
    for d in library_dirs:
        for s in scan_library(d):
            if s["id"] and s["id"] == save.get("adventure_id"):
                return s["path"]
    for b in builtin_adventures():
        if read_summary(b).get("id") == save.get("adventure_id"):
            return b
    return ""


# ----------------------------------------------------------------------------- recovery copies

def write_recovery(adv: Adventure) -> str:
    os.makedirs(recovery_dir(), exist_ok=True)
    key = model.slug(adv.data["meta"]["id"])
    dst = os.path.join(recovery_dir(), key + EXT)
    copy = Adventure(adv.data, adv.workdir, "")
    copy.save(dst, as_folder=False)
    _atomic_write(os.path.join(recovery_dir(), key + ".json"),
                  json.dumps({"original": adv.path, "title": adv.data["meta"]["title"], "time": time.time()}).encode())
    return dst


def remove_recovery(adv_id: str) -> None:
    key = model.slug(adv_id)
    for ext in (EXT, ".json"):
        try:
            os.remove(os.path.join(recovery_dir(), key + ext))
        except OSError:
            pass


def list_recoveries() -> list:
    d = recovery_dir()
    out = []
    if not os.path.isdir(d):
        return out
    for name in os.listdir(d):
        if name.endswith(".json"):
            try:
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    info = json.load(f)
                info["file"] = os.path.join(d, name[:-5] + EXT)
                info["id"] = name[:-5]
                if os.path.isfile(info["file"]):
                    out.append(info)
            except (OSError, ValueError):
                pass
    out.sort(key=lambda r: r.get("time", 0), reverse=True)
    return out
