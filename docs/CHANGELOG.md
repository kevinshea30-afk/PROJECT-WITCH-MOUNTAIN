# Changelog

## 1.0.0 — 2026-12-15

First release.

* **Library:** a shelf of 2:3 book covers; each opens a title page with Play, Continue and Edit. New, Open from
  file, Continue, Load saved game, Settings, How it works, recovery of unsaved work. Sample adventure seeded on
  first start (and restorable).
* **Builder:** Adventure, Character, Meters, Items, Endings, Pages, Map and Check tabs; undo/redo; recent files;
  Save / Save As / Export as Folder; safety copies; play-test from the start or from any page.
* **Sections:** unlimited; add, insert after, duplicate, delete, set start; 2–4 choices; picture per section
  (shared placeholder by default); any-length passages; renumber (close gaps, reading order, Fighting Fantasy
  shuffle) with links kept and "turn to N" text updated.
* **Character:** portrait, name, bio, 3 named stats and 3 named meters with icons, ranges and start values.
* **Mechanics:** clamped effects; stat/meter/gold/item requirements with greyed-out reasons; dice tests with
  animation; inventory with stackable items and item-use choices; per-stat and per-meter threshold rules
  (first match wins) leading to an ending or any section; four endings (Victory, Defeat, Death, Secret) with
  full-screen ending screen and final sheet; autosave, save and continue.
* **Meters:** per-level icons with fallback and cross-fade; sounds for max, zero, rise to, fall to, increase and
  decrease; max/zero pop-ups with wobble, shake, pulse or spin-in.
* **Look:** parchment, big section numbers, ink frames, bundled OFL fonts (IM FELL, Old Standard TT,
  UnifrakturMaguntia); sepia ink-sketch placeholder JPGs for every picture; generated placeholder sounds.
* **Ubuntu:** .deb package, one-command installer and uninstaller, app-menu launcher and icon, file types,
  man page, self-test, validate, low-spec mode, software rendering switch.
* Sound degrades silently (and is logged) if the audio backend is missing.
