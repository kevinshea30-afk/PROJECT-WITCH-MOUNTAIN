"""Sound effects. Uses Qt Multimedia when it is available; otherwise stays silent.

A missing or broken audio backend never stops the app: the problem is logged once
(~/.cache/witch-mountain/witch-mountain.log) and sounds are skipped.
"""
from __future__ import annotations

import logging
import os

from PyQt5.QtCore import QUrl

from . import settings

log = logging.getLogger("witch-mountain.audio")

try:
    from PyQt5.QtMultimedia import QMediaContent, QMediaPlayer, QSoundEffect
    _HAVE_QTMM = True
    _IMPORT_ERROR = ""
except Exception as e:  # noqa: BLE001  (python3-pyqt5.qtmultimedia not installed, or broken)
    _HAVE_QTMM = False
    _IMPORT_ERROR = str(e)


class Sounds:
    def __init__(self):
        self.available = _HAVE_QTMM
        self.reason = "" if _HAVE_QTMM else "Qt Multimedia is not installed (%s)" % _IMPORT_ERROR
        self._effects: dict = {}
        self._players: list = []
        self._next = 0
        self._warned = False
        if not self.available:
            log.warning("sound disabled: %s", self.reason)

    def enabled(self) -> bool:
        return self.available and settings.effective("sound_on") and not settings.get("mute")

    def volume(self) -> float:
        return max(0.0, min(1.0, settings.get("volume") / 100.0))

    def play(self, path: str) -> bool:
        """Play a sound file. Returns False (silently) if it can't be played."""
        if not path or not os.path.isfile(path) or not self.enabled():
            return False
        try:
            if path.lower().endswith(".wav"):
                eff = self._effects.get(path)
                if eff is None:
                    if len(self._effects) > 24:
                        self._effects.clear()
                    eff = QSoundEffect()
                    eff.setSource(QUrl.fromLocalFile(path))
                    self._effects[path] = eff
                eff.setVolume(self.volume())
                eff.play()
                return True
            if not self._players:
                for _ in range(3):
                    pl = QMediaPlayer()
                    pl.error.connect(lambda *_a, pl=pl: self._player_error(pl))
                    self._players.append(pl)
            pl = self._players[self._next % len(self._players)]
            self._next += 1
            pl.stop()
            pl.setMedia(QMediaContent(QUrl.fromLocalFile(path)))
            pl.setVolume(int(self.volume() * 100))
            pl.play()
            return True
        except Exception as e:  # noqa: BLE001
            if not self._warned:
                log.warning("couldn't play %s: %s", os.path.basename(path), e)
                self._warned = True
            return False

    def _player_error(self, pl) -> None:
        try:
            msg = pl.errorString()
        except Exception:  # noqa: BLE001
            msg = "unknown error"
        if not self._warned:
            log.warning("audio backend error: %s (install gstreamer1.0-plugins-good for OGG/MP3)", msg)
            self._warned = True

    def stop_all(self) -> None:
        try:
            for e in self._effects.values():
                e.stop()
            for p in self._players:
                p.stop()
        except Exception:  # noqa: BLE001
            pass


_sounds: Sounds | None = None


def sounds() -> Sounds:
    global _sounds
    if _sounds is None:
        try:
            _sounds = Sounds()
        except Exception as e:  # noqa: BLE001
            log.warning("sound disabled: %s", e)
            _sounds = Sounds.__new__(Sounds)
            _sounds.available = False
            _sounds.reason = str(e)
            _sounds._effects, _sounds._players, _sounds._next, _sounds._warned = {}, [], 0, True
    return _sounds


def builtin_sounds_dir() -> str:
    from .bundle import package_data_dir
    return os.path.join(package_data_dir(), "sounds")
