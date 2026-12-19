"""App settings (stored by Qt in ~/.config/witch-mountain/witch-mountain.conf)."""
from __future__ import annotations

import os

from PyQt5.QtCore import QSettings

DEFAULTS = {
    "animations": True,          # dice tumble, meter flashes, page fade
    "dice_ms": 1100,             # how long the dice tumble (ms)
    "paper_texture": True,       # aged-paper texture (off = flat colour, faster)
    "smooth_images": True,       # high-quality picture scaling (off = faster)
    "max_image_px": 1600,        # imported pictures are shrunk to fit this many pixels
    "jpeg_quality": 88,          # quality used when imported pictures are re-saved as JPG
    "render": "auto",            # auto | software | gl  (needs a restart)
    "ui_scale": 1.0,             # whole-window zoom (needs a restart)
    "text_pt": 15,               # passage text size in Play
    "sheet_mode": "auto",        # auto | full | compact   (Adventure Sheet side panel)
    "recovery_minutes": 2,       # safety copy of unsaved edits every N minutes (0 = off)
    "sound_on": True,            # sound effects (off = silent; part of the low-spec preset)
    "volume": 80,                # master volume 0-100
    "mute": False,               # quick mute (toggle with M in Play)
    "crossfade": True,           # meter icons fade when they change level
    "library_dir": "",           # "" = Documents/Witch Mountain/Adventures
    "recent": [],
    "seeded": [],                # sample adventures already copied to the library
}

LOW_SPEC = {"animations": False, "sound_on": False, "crossfade": False, "paper_texture": False, "smooth_images": False,
            "max_image_px": 1024, "jpeg_quality": 80, "render": "software", "sheet_mode": "compact"}


def _qs() -> QSettings:
    return QSettings("witch-mountain", "witch-mountain")


def get(key: str):
    d = DEFAULTS[key]
    v = _qs().value(key, d)
    if isinstance(d, bool):
        return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes")
    if isinstance(d, int):
        try:
            return int(v)
        except (TypeError, ValueError):
            return d
    if isinstance(d, float):
        try:
            return float(v)
        except (TypeError, ValueError):
            return d
    if isinstance(d, list):
        if v is None or v == "":
            return []
        return [str(x) for x in (v if isinstance(v, list) else [v])]
    return str(v) if v is not None else d


def put(key: str, value) -> None:
    _qs().setValue(key, value)


def low_spec_env() -> bool:
    return os.environ.get("WITCH_MOUNTAIN_LOW_SPEC", "") not in ("", "0")


def effective(key: str):
    """Setting value with the --low-spec switch applied on top."""
    if low_spec_env() and key in LOW_SPEC:
        return LOW_SPEC[key]
    return get(key)


def add_recent(path: str, limit: int = 10) -> None:
    path = os.path.abspath(path)
    lst = [p for p in get("recent") if p != path]
    put("recent", [path] + lst[: limit - 1])


def recent_files() -> list:
    return [p for p in get("recent") if os.path.exists(p)]
