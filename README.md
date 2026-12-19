# Witch Mountain

[![License: MIT](https://img.shields.io/github/license/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN)](LICENSE) [![Latest release](https://img.shields.io/github/v/release/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN)](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/releases/latest) ![Platform: Ubuntu](https://img.shields.io/badge/platform-Ubuntu-blue) [![CI](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/actions/workflows/ci.yml/badge.svg)](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/actions/workflows/ci.yml)

**PROJECT: WITCH MOUNTAIN** – write and play choose-your-own-adventure gamebooks in the style of the 1980s classics,
on Ubuntu 22.04 and 24.04.

Parchment pages, big section numbers, ink-ruled frames, "*If you wish to open the door, turn to 213*", an Adventure Sheet,
and two dice for *Test your Skill*.

Witch Mountain is two things in one window:

* a **library and player**: a shelf of book covers; click one for its title page, then **Play**, **Continue** or **Edit**;
* a **builder**: write sections, draw the links between them, set up the hero, meters, items, sounds, pop-ups,
  threshold rules and four kinds of ending, then press **F5** to play-test.

A complete sample adventure, **Beneath Witch Mountain** (14 sections, all four endings), is put on your shelf the
first time you start the app.

![The library](docs/previews/title.jpg)

---

## Screenshots

| Title page | Pop-up |
|---|---|
| ![The title page of the sample adventure](docs/previews/title-page.jpg) | ![A meter-full pop-up](docs/previews/popup.jpg) |
| ![The builder's Pages tab](docs/previews/editor-pages.jpg) | ![The builder's Meters tab](docs/previews/editor-meters.jpg) |
| ![The builder's Map tab](docs/previews/editor-map.jpg) | ![An ending screen](docs/previews/ending.jpg) |

---

## Contents

1. [Install](#install)
2. [Using Witch Mountain](#using-witch-mountain)
3. [Writing an adventure](#writing-an-adventure)
4. [Game rules in detail](#game-rules-in-detail)
5. [File format](#file-format)
6. [Settings](#settings)
7. [Optimisation (slow or old computers)](#optimisation-slow-or-old-computers)
8. [Troubleshooting](#troubleshooting)
9. [Files and folders](#files-and-folders)
10. [Licences](#licences)
11. [Development](#development)

---

## Install

Works on **Ubuntu 22.04 and 24.04** (and other recent Debian-family systems with Python 3.10 or newer).

Download `witch-mountain-1.0.0-install.zip` from the
[latest release](https://github.com/kevinshea30-afk/PROJECT-WITCH-MOUNTAIN/releases/latest) into your Downloads folder
(step-by-step guide: [INSTALL.md](INSTALL.md)). In a terminal:

```bash
cd ~/Downloads
unzip witch-mountain-1.0.0-install.zip -d witch-mountain
cd witch-mountain
bash install.sh
```

Run it as yourself (not with `sudo`); it asks for your password once. The installer:

* checks the download against `SHA256SUMS`,
* installs the `.deb` with `apt`, which also pulls in everything it needs:
  Python 3, PyQt5, **Qt Multimedia + GStreamer** (for sound effects) and the DejaVu fonts,
* adds **Witch Mountain** to your app menu with its icon, and registers `.wmadv` / `.wmsave` files,
* runs `witch-mountain --self-test` to check everything works.

Then start it from the app menu (press the Super key and type *Witch*) or run `witch-mountain`.

**Uninstall:** from the same folder, `bash uninstall.sh`. Your adventures and saved games are always kept; it asks
whether to delete settings and safety copies too (`--delete-settings` / `--keep-settings` / `--yes`).

---

## Using Witch Mountain

### The library (title screen)

* The shelf shows every adventure in your library folder (`Documents/Witch Mountain/Adventures` by default)
  as a book cover. **Click a cover** to open its title page: the full cover, title, author and blurb, with
  **Play**, **Continue** (if you have a game in progress for that adventure) and **Edit**.
* **Continue** (left) carries on your most recent game. **Load saved game…** lists all saves.
* **New adventure** starts a fresh one in the builder (every picture starts as a placeholder).
  **Open from file…** opens a `.wmadv` anywhere on disk.
* **Open folder** shows the library folder: copy `.wmadv` files in to add them to the shelf.
* If the app ever closes with unsaved work, a **Recover unsaved…** button appears here.
* *File > Restore the Sample Adventure* puts *Beneath Witch Mountain* back if you deleted it.

### Playing

![Playing a section](docs/previews/play.jpg)

* The left page shows the section number, its picture and the passage; long passages scroll inside the page.
* Click a choice, or press **1–4**. Locked choices are greyed out with the reason (🔒 *Requires Skill 7 or more
  (you have 5)*). Choices that use an item only appear while you carry it.
* *Test your Skill* choices open the dice: two dice tumble, then you see the total and **Success!** or **Failure!**.
* The **Adventure Sheet** is always on the right: portrait, name, bio, the 3 stats, the 3 meters (with their icons
  and pips), gold and the equipment grid. On small windows it switches to a compact layout (**Sheet:** button).
  Click an item for its description and any use it has on the current page.
* **Save game** / **Load game**; the game also autosaves after every step, so **Continue** always works.
* **M** mutes sound. An ending opens the full-screen ending screen with your final sheet, **Play Again** and
  **Back to Library**.

![Dice](docs/previews/dice.jpg)

---

## Writing an adventure

Open an adventure with **Edit** (or *File > New Adventure*). The builder has eight tabs. Everything is per
adventure; nothing is fixed in the program.

| Tab | What you set |
|---|---|
| **Adventure** | Title, author, blurb, **book cover**, dice rules (number of dice, sides, roll-under/roll-over, the "Test your {stat}" label, success/failure words, "turn to" phrase), gold (on/off, name, starting amount), equipment label, default pickup sound, theme (accent colour, ink, paper colour, blackletter or plain headings, paper texture). |
| **Character** | Portrait, name, short bio; the 3 stats (name, starting value, range, icon) and each stat's threshold rules; a live preview of the sheet. |
| **Meters** | For each of the 3 meters: name, start, min/max, base icon, **level icons**, **sounds**, **threshold rules** and the **max / zero pop-ups**. |
| **Items** | The item catalogue: icon, name, description, stackable, how many you start with, pickup sound. |
| **Endings** | The four endings: name, title, full-screen picture, sound, animation and your closing text. |
| **Pages** | The section list (with filter) and the page form. |
| **Map** | Every section as a card with arrows for its links; drag to arrange; double-click to edit. |
| **Check** | Problems: broken links, orphan pages, dead ends, missing pictures or sounds, impossible or conflicting rules. |

Every change can be undone (**Ctrl+Z** / **Ctrl+Shift+Z**). A safety copy of unsaved work is written every couple of
minutes. **F5** plays from the start, **Shift+F5** from the current page.

### Covers

Each adventure has a **2:3 book cover** (e.g. 600 × 900 px). Choose one on the Adventure tab with
**Choose picture…** (JPG or PNG; large pictures are shrunk). New adventures get a placeholder cover in the classic
style — a framed **COVER ART** panel with the title above and the author below — so the shelf never has a blank
book. The sample has its own illustrated cover.

### Pages (sections)

* **No limit on the number of sections.** Use **+ Add page** (next free number), **+ Insert after** (straight after
  the current section; later numbers shift up by one), **Duplicate**, **Delete** and **★ Set as start** at any time,
  including in a finished adventure.
* Each section has a number, a working title (only you see it), a picture, the passage (any length; leave a blank
  line between paragraphs), effects on arrival, and **2 to 4 choices**.
* New sections use the shared placeholder picture; **Placeholder** draws one labelled with the section number, and
  **Choose picture…** replaces it with your own JPG or PNG.
* A section can **lead to an ending** (*Ends: Victory/Defeat/Death/Secret*): the reader reads the passage, then
  presses the ending button.
* **Renumber…** renumbers every section: *close the gaps*, *reading order* (start page first, then following the
  choices), or **shuffle, Fighting Fantasy style** (start page first, Victory sections last, everything else
  scattered so readers can't guess where a choice leads). Choices point at pages, not numbers, so links can never
  break; "turn to 213" / "section 213" written in your text is updated too. Undo puts the old numbers back.

### Choices

Each choice has its text (write it like *If you wish to climb the tower* — the program adds *, turn to 213*), and:

* **Turn to** a section, or straight to an **ending**, or a **dice test** (*Test your Skill*, with a modifier; one
  section for success, one for failure);
* **effects** when chosen (stats, meters, gold, items gained/lost);
* **requirements**: a stat, meter or gold at least/at most/exactly a value, *has item*, *doesn't have item*.
  Unmet requirements show the choice greyed out with the reason, or hide it completely if you tick that;
* **item use**: the choice only appears while the reader carries that item; it can keep or **use up** the item.

### Items and inventory

The **Items** tab is the catalogue. Each item has a name, a description (shown as a tooltip and when clicked),
an icon (placeholders are drawn for scrolls, keys, potions, swords, pouches, lanterns, rope and a generic
item, picked from the name), whether it **stacks** (the grid shows a count badge) and an optional pickup sound.
Pages and choices give or take items. New items pop into the sheet with a short glow.

### Meters

Each meter (e.g. *Stamina, Magic, Luck*) is a number from its min to its max (default 0–10).

* **Level icons**: give any level (0–10) its own picture, e.g. a bottle that fills up. The sheet shows the icon for
  the nearest assigned level at or below the current value, else the base icon, and cross-fades when it changes.
  **Generate placeholder set** draws sketched vessels (heart, bottle, star or shield) in the colour you pick.
* **Sounds**: any number of triggers, each with its own file (OGG, WAV, MP3 or FLAC): *reaches its maximum*,
  *reaches 0 (minimum)*, *rises to N*, *falls to N*, *any increase*, *any decrease*.
* **Pop-ups**: one for reaching the maximum, one for reaching 0. Each has on/off, a big picture, a sound, an
  animation (**wobble**, shake, pulse, spin-in), how long it stays and an optional caption. Pop-ups queue up,
  close by themselves, and a click or key closes them sooner; they never block the game.

### Threshold rules (game over and other automatic events)

Every meter and every stat has a list of rules:

> **When** *Stamina* **drops to / rises to / reaches** *0* **→** *Death ending* (or any section)

* Optional: show that meter's max/zero pop-up and/or play a sound first.
* Default: *Stamina drops to 0 → Death*. Rules can be added, edited, reordered and deleted.
* **Order:** after a choice's effects (and any dice test) are applied, rules are checked meters 1–3 then stats 1–3,
  each list top to bottom; **the first matching rule wins**. A rule that jumps to a section can trigger further
  rules there (up to 3 in a row). The Check tab warns about rules that can never fire or that conflict.
* The sample: *Stamina drops to 0 → Death*, and *Magic rises to 10 → Secret Ending* with the **MAGIC FULL!** pop-up.

### Endings

Four endings per adventure: **Victory, Defeat, Death, Secret**. For each you set the name, title, full-screen
picture, sound, animation (*rise with glow*, *shake to red*, *slow dim*, *shimmer*, or none) and your text. Any
section, choice or threshold rule can lead to one. The ending screen shows your final sheet (stats, meters, gold,
items, sections visited) with **Play Again** and **Back to Library**. Placeholders: a victory sun and banner, a
broken sword in the rain, a skull, and a glowing keyhole; sounds: fanfare, defeat sting, death toll, mystical chime.

---

## Game rules in detail

* **Dice tests:** roll the dice (default 2d6). *Roll under*: success if the total ≤ stat + modifier.
  *Roll over*: success if total + stat + modifier ≥ the difficulty.
* All changes are **clamped** to each stat's/meter's range; gold never goes below 0.
* Arriving at a section applies its arrival effects once per visit.
* Item-use choices are hidden unless the item is held; requirement-locked choices are shown greyed out with the reason.
* If every choice on a section is locked, the Check tab warns you (a reader could get stuck).

---

## File format

An adventure is a **`.wmadv` file: an ordinary ZIP** containing

```
adventure.json        the whole adventure (UTF-8 JSON)
images/*.jpg|png      pictures (cover, portrait, icons, level icons, pages, items, pop-ups, endings)
sounds/*.ogg|wav|mp3|flac
```

An unpacked folder with the same layout also opens (*File > Export as Folder*), handy for version control.
Saving is atomic (written to a temporary file, verified, then swapped in); unused media are left out.

Outline of `adventure.json` (all fields optional; anything missing gets a default, unknown fields are ignored):

```json
{
  "format": "witch-mountain-adventure", "format_version": 1,
  "meta":  {"id": "…", "title": "…", "author": "…", "description": "…", "cover": "images/cover.jpg", "version": "1.0"},
  "theme": {"accent": "#7b1e1e", "ink": "#231709", "paper": "#ead9b0", "heading_font": "blackletter", "texture": true},
  "rules": {"dice_count": 2, "dice_sides": 6, "test_mode": "roll_under", "test_label": "Test your {stat}",
            "success_word": "Success!", "failure_word": "Failure!", "turn_phrase": "turn to",
            "gold_enabled": true, "gold_name": "Gold", "gold_start": 0, "items_label": "Equipment",
            "pickup_sound": "sounds/chime.wav"},
  "character": {
    "name": "…", "bio": "…", "portrait": "images/portrait.jpg",
    "stats":  [{"id": "stat1", "name": "Skill", "value": 7, "min": 0, "max": 10, "icon": "…", "rules": []}, …],
    "meters": [{"id": "meter1", "name": "Stamina", "start": 10, "min": 0, "max": 10, "icon": "…",
                "level_icons": {"0": "images/stamina-0.jpg", "5": "images/stamina-5.jpg"},
                "sounds": [{"event": "decrease", "value": 0, "file": "sounds/hurt-thud.wav"}],
                "popups": {"max": {"enabled": false, "image": "", "sound": "", "anim": "wobble",
                                   "duration_ms": 2200, "caption": ""},
                           "min": {…}},
                "rules": [{"value": 0, "dir": "down", "action": "end:death", "show_popup": true, "sound": ""}]}, …],
    "starting_items": ["lantern", "draught"]
  },
  "items": [{"id": "draught", "name": "Healing Draught", "description": "…", "icon": "images/…",
             "stackable": true, "sound": ""}],
  "endings": [{"id": "victory", "name": "Victory", "title": "…", "image": "…", "sound": "…",
               "anim": "rise", "text": "…"}, … "defeat", "death", "secret"],
  "start_page": "s1",
  "pages": [{"id": "s1", "number": 1, "title": "…", "text": "…", "image": "images/…", "ending": "none",
             "effects": {"stats": {}, "meters": {"meter1": -2}, "gold": 0, "gain": [], "lose": []},
             "choices": [{"id": "…", "text": "If you wish to…", "kind": "goto", "target": "s2",
                          "effects": {…}, "requires": [{"kind": "item", "key": "rope", "op": ">=", "value": 1}],
                          "hide_when_locked": false, "use_item": "", "consume": false,
                          "test": {"attr": "stat1", "modifier": 0, "difficulty": 12, "success": "s4", "failure": "s5"}}],
             "map": [x, y]}]
}
```

* Links (`target`, test `success`/`failure`, rule `action`) hold a **page id**, or `end:victory`,
  `end:defeat`, `end:death`, `end:secret`.
* `dir` is `down` (drops to), `up` (rises to) or `either`. Sound `event` is `max`, `min`, `rise_to`,
  `fall_to`, `increase` or `decrease` (`value` is used by rise_to/fall_to). Requirement `kind` is `stat`,
  `meter`, `gold`, `item` or `no_item`; `op` is `>=`, `<=` or `=`.
* `gain`/`lose` list item ids; repeat an id to give several of a stackable item.
* Older files with a `game_over` flag on a meter are converted to a threshold rule.

**Saved games** are small JSON files (`.wmsave`, format `witch-mountain-save`) holding the adventure id, current
section, stats, meters, gold, items, history and status. Double-clicking one continues it.

Check a file from the terminal: `witch-mountain --validate my-adventure.wmadv` (exit status 1 if there are errors).

---

## Settings

*View > Settings* (or **Settings** on the title screen):

| Setting | Default | Notes |
|---|---|---|
| Animations | on | dice tumble, page fade, meter flashes, pop-up and ending animations |
| Cross-fade meter icons | on | |
| Dice roll time | 1100 ms | 0 = instant |
| Aged-paper texture | on | off = flat colour |
| Smooth picture scaling | on | |
| Passage text size | 15 pt | |
| Adventure Sheet | automatic | full, or compact (automatic = compact when the window is under 1150 × 760) |
| Sound effects / Muted / Master volume | on / off / 80 % | **M** mutes while playing |
| Shrink imported pictures to | 1600 px | |
| JPG quality for imported pictures | 88 | |
| Rendering | automatic | software only, or desktop OpenGL (restart) |
| Window zoom | 1.0 | for high-DPI screens (restart) |
| Safety copy every | 2 min | 0 = off |
| Library folder | Documents/Witch Mountain/Adventures | |

**Low-spec preset** and **Restore defaults** buttons are at the bottom.

---

## Optimisation (slow or old computers)

Witch Mountain runs comfortably on an ordinary laptop. On a Raspberry-Pi-class machine, a very old PC or a remote
desktop:

1. **Settings > Low-spec preset** (permanent), or start once with `witch-mountain --low-spec`, or use the
   *Witch Mountain (low-spec mode)* entry in the launcher's right-click menu. It turns off animations, sounds and
   cross-fades, uses flat paper and fast picture scaling, shrinks imported pictures to 1024 px at quality 80, uses
   software rendering and the compact sheet. Pop-ups and endings still appear, just without movement.
   (`WITCH_MOUNTAIN_LOW_SPEC=1` in the environment does the same.)
2. Individual switches if you want to keep some effects: *Animations*, *Aged-paper texture*, *Smooth scaling*,
   *Dice roll time* = 0.
3. **Graphics problems** (black window, flicker, crash at start): `witch-mountain --software`, then set
   *Rendering: Software only* to make it stick.
4. **Big adventures** are fine: a generated 450-section adventure opens in the builder in about a tenth of a second,
   switching section takes ~12 ms and saving/loading takes well under a second. Keep pictures reasonable
   (the importer shrinks them for you) — pictures, not sections, are what make files big. New sections share one
   placeholder file, so they add almost nothing.
5. **Sound** uses little CPU, but if sound causes stutter, switch *Sound effects* off; WAV plays with the least delay.
6. On high-DPI screens use *Window zoom* rather than desktop scaling if text looks blurry.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Nothing happens / it crashes at start | Run `witch-mountain --verbose` in a terminal to see the error. Then try `witch-mountain --software`. The log is `~/.cache/witch-mountain/witch-mountain.log`. |
| `witch-mountain --self-test` reports a problem | Re-run `bash install.sh`; it reinstalls any missing helper package. |
| No sound | Check the **Sound on/Muted** button (M) and *Settings > Sound*. If Settings says sound playback isn't available, install the sound packages: `sudo apt install python3-pyqt5.qtmultimedia libqt5multimedia5-plugins gstreamer1.0-plugins-good gstreamer1.0-plugins-base`. MP3 may also need `gstreamer1.0-libav`. Without them the game simply runs silently. |
| A sound doesn't play | Use OGG or WAV; check the file in another player; the log names any file that failed. |
| Wrong fonts / boxes instead of symbols | `sudo apt install fonts-dejavu-core`. The gamebook fonts are bundled. |
| The sample adventure is missing | *File > Restore the Sample Adventure*. |
| "Can't open … damaged" | The file is not a complete ZIP. If you were editing it, look for **Recover unsaved…** on the title screen. |
| My adventure isn't on the shelf | It must be a `.wmadv` file (or a folder with `adventure.json`) directly inside the library folder; press **Refresh**. |
| A saved game won't continue | It belongs to an adventure that's no longer in the library; put that `.wmadv` back. |
| Text is too small / too big | *Settings > Passage text size* and *Window zoom*. |
| The window is cramped | The sheet goes compact automatically; the **Sheet:** button cycles auto / full / compact. |

---

## Files and folders

| What | Where |
|---|---|
| Your adventures (the shelf) | `~/Documents/Witch Mountain/Adventures` (follows your Documents folder; changeable) |
| Saved games and autosaves | `~/.local/share/witch-mountain/saves` |
| Safety copies of unsaved work | `~/.local/share/witch-mountain/recovery` |
| Settings | `~/.config/witch-mountain/witch-mountain.conf` |
| Log and temporary working folders | `~/.cache/witch-mountain` |
| The program | `/usr/lib/python3/dist-packages/witchmountain`, `/usr/bin/witch-mountain` |

---

## Licences

* Witch Mountain: **MIT licence**, © 2026 Kevin Shea (see `LICENSE`). The sample adventure, its pictures and the
  sound effects were generated for this project and are under the same licence.
* Bundled fonts, all under the **SIL Open Font License 1.1** (licence texts installed beside the fonts in
  `/usr/lib/python3/dist-packages/witchmountain/data/fonts/`): **IM FELL English** and **IM FELL English SC**
  (Igino Marini), **Old Standard TT** (Alexey Kryukov), **UnifrakturMaguntia** (j. 'mach' wust).
* Uses Python, PyQt5/Qt 5 (GPL/LGPL) and GStreamer from your Ubuntu system.

---

## Development

```
sudo apt install python3-pyqt5 python3-pyqt5.qtmultimedia libqt5multimedia5-plugins
PYTHONPATH=src python3 -m witchmountain   # run from the source tree
python3 -m pytest tests                  # unit and GUI tests (offscreen)
tools/build-deb.sh                       # build release/witch-mountain_<version>_all.deb
tools/make-release.sh                    # release/: install zip with .deb, scripts, docs and SHA256SUMS
```

The sample adventure is also in [`sample/beneath-witch-mountain.wmadv`](sample/beneath-witch-mountain.wmadv).

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute, and [CHANGELOG.md](CHANGELOG.md) for what changed.
