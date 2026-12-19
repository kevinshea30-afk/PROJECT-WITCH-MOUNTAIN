"""Adventure data model: the JSON structure, defaults, normalising and checking.

Pure Python (no Qt) so it can be tested and used from the command line.
Every adventure-specific value lives in the adventure data; nothing here is
specific to any one story.
"""
from __future__ import annotations

import copy
import random
import re
import uuid
from collections import deque

FORMAT = "witch-mountain-adventure"
FORMAT_VERSION = 1
MAX_CHOICES = 4
MIN_CHOICES = 2
ENDING_IDS = ("victory", "defeat", "death", "secret")
ENDINGS = ("none",) + ENDING_IDS
ENDING_ANIMS = ("rise", "shake_red", "dim", "shimmer", "none")
END_PREFIX = "end:"


def default_endings() -> list:
    return [
        {"id": "victory", "name": "Victory", "title": "Victory!", "image": "", "sound": "", "anim": "rise",
         "text": "You have triumphed. Your adventure is complete.", "map": None},
        {"id": "defeat", "name": "Defeat", "title": "Defeated", "image": "", "sound": "", "anim": "dim",
         "text": "You live, but your quest has failed.", "map": None},
        {"id": "death", "name": "Death", "title": "Your Adventure Ends Here", "image": "", "sound": "",
         "anim": "shake_red", "text": "You have died.", "map": None},
        {"id": "secret", "name": "Secret Ending", "title": "A Secret Revealed", "image": "", "sound": "",
         "anim": "shimmer", "text": "You found the hidden ending.", "map": None},
    ]


def ending_by_id(adv: dict, eid: str) -> dict | None:
    if eid.startswith(END_PREFIX):
        eid = eid[len(END_PREFIX):]
    for e in adv.get("endings", []):
        if e["id"] == eid:
            return e
    return None


def rule_text(adv: dict, a: dict, r: dict) -> str:
    return "When %s %s %d \u2192 %s" % (a["name"], RULE_DIR_LABELS[r["dir"]], r["value"],
                                        link_label(adv, r["action"]) if r["action"] else "(nothing chosen)")


def is_ending_link(target: str) -> bool:
    return isinstance(target, str) and target.startswith(END_PREFIX) and target[len(END_PREFIX):] in ENDING_IDS


def link_exists(adv: dict, target: str) -> bool:
    return is_ending_link(target) or page_by_id(adv, target) is not None
REQ_KINDS = ("stat", "meter", "gold", "item", "no_item")
REQ_OPS = (">=", "<=", "=")
TEST_MODES = ("roll_under", "roll_over")
RANGE_LIMIT = 99            # hard limit for any stat/meter range (default range is 0-10)
SOUND_EVENTS = ("max", "min", "rise_to", "fall_to", "increase", "decrease")
SOUND_EVENT_LABELS = {"max": "reaches its maximum", "min": "reaches its minimum (0)",
                      "rise_to": "rises to or past a value", "fall_to": "falls to or below a value",
                      "increase": "goes up (any amount)", "decrease": "goes down (any amount)"}
SOUND_EXTS = (".ogg", ".oga", ".wav", ".mp3", ".flac")
POPUP_ANIMS = ("wobble", "shake", "pulse", "spin")
POPUP_EVENTS = ("max", "min")


def default_popup() -> dict:
    return {"enabled": False, "image": "", "sound": "", "anim": "wobble", "duration_ms": 2200, "caption": ""}


def new_id(prefix: str = "p") -> str:
    return prefix + uuid.uuid4().hex[:8]


def empty_effects() -> dict:
    return {"stats": {}, "meters": {}, "gold": 0, "gain": [], "lose": []}


def default_theme() -> dict:
    return {"accent": "#7b1e1e", "ink": "#231709", "paper": "#ead9b0",
            "heading_font": "blackletter", "texture": True}


def default_rules() -> dict:
    return {
        "dice_count": 2, "dice_sides": 6, "test_mode": "roll_under",
        "test_label": "Test your {stat}",
        "success_word": "Success!", "failure_word": "Failure!",
        "turn_phrase": "turn to",
        "gold_enabled": True, "gold_name": "Gold", "gold_start": 0,
        "items_label": "Equipment",
        "pickup_sound": "",
    }


RULE_DIRS = ("down", "up", "either")
RULE_DIR_LABELS = {"down": "drops to", "up": "rises to", "either": "reaches (either way)"}


def new_rule(value: int = 0, direction: str = "down", action: str = "end:death", show_popup: bool = False,
             sound: str = "") -> dict:
    return {"value": int(value), "dir": direction, "action": action, "show_popup": bool(show_popup), "sound": sound}


def default_character() -> dict:
    return {
        "name": "Your Hero", "bio": "", "portrait": "",
        "stats": [
            {"id": "stat1", "name": "Skill", "value": 7, "min": 0, "max": 10, "icon": "", "rules": []},
            {"id": "stat2", "name": "Intelligence", "value": 6, "min": 0, "max": 10, "icon": "", "rules": []},
            {"id": "stat3", "name": "Charisma", "value": 5, "min": 0, "max": 10, "icon": "", "rules": []},
        ],
        "meters": [
            {"id": "meter1", "name": "Stamina", "start": 10, "min": 0, "max": 10, "rules": [new_rule(0, "down", END_PREFIX + "death")],
             "icon": "", "level_icons": {}, "sounds": [],
             "popups": {"max": default_popup(), "min": default_popup()}},
            {"id": "meter2", "name": "Magic", "start": 5, "min": 0, "max": 10, "rules": [],
             "icon": "", "level_icons": {}, "sounds": [],
             "popups": {"max": default_popup(), "min": default_popup()}},
            {"id": "meter3", "name": "Luck", "start": 7, "min": 0, "max": 10, "rules": [],
             "icon": "", "level_icons": {}, "sounds": [],
             "popups": {"max": default_popup(), "min": default_popup()}},
        ],
        "starting_items": [],
    }


def new_page(number: int, title: str = "", text: str = "", ending: str = "none") -> dict:
    return {"id": new_id("p"), "number": int(number), "title": title, "text": text, "image": "",
            "ending": ending, "effects": empty_effects(), "choices": [], "map": None}


def new_choice(text: str = "If you wish to go on", target: str = "") -> dict:
    return {"id": new_id("c"), "text": text, "kind": "goto", "target": target,
            "effects": empty_effects(), "requires": [], "hide_when_locked": False,
            "use_item": "", "consume": False,
            "test": {"attr": "stat1", "modifier": 0, "difficulty": 12, "success": "", "failure": ""}}


def new_item(name: str = "New item", description: str = "", icon: str = "", stackable: bool = False,
             sound: str = "", iid: str = "") -> dict:
    return {"id": iid or new_id("i"), "name": name, "description": description, "icon": icon,
            "stackable": bool(stackable), "sound": sound}


def new_requirement(kind: str = "stat", key: str = "stat1", op: str = ">=", value: int = 1) -> dict:
    return {"kind": kind, "key": key, "op": op, "value": int(value)}


def default_adventure(title: str = "Untitled Adventure") -> dict:
    p1 = new_page(1, "The Beginning", "Your adventure begins here. Write the opening passage, then add choices.")
    p2 = new_page(2, "Onwards", "Write what happens next.")
    p3 = new_page(3, "Victory", "You have won! Your adventure is complete.", "victory")
    p1["choices"] = [new_choice("If you wish to take the left path", p2["id"]),
                     new_choice("If you would rather take the right path", p3["id"])]
    p2["choices"] = [new_choice("If you wish to press on", p3["id"]),
                     new_choice("If you would rather turn back", END_PREFIX + "defeat")]
    adv = {
        "format": FORMAT, "format_version": FORMAT_VERSION,
        "meta": {"id": str(uuid.uuid4()), "title": title, "author": "", "description": "",
                 "cover": "", "version": "1.0"},
        "theme": default_theme(), "rules": default_rules(), "character": default_character(),
        "items": [], "start_page": p1["id"],
        "endings": default_endings(),
        "pages": [p1, p2, p3],
    }
    return adv


# ----------------------------------------------------------------------------- normalising

def _int(v, default=0, lo=None, hi=None) -> int:
    try:
        v = int(round(float(v)))
    except (TypeError, ValueError):
        v = default
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def _str(v, default="") -> str:
    return v if isinstance(v, str) else default


def _norm_effects(e) -> dict:
    out = empty_effects()
    if not isinstance(e, dict):
        return out
    for k in ("stats", "meters"):
        d = e.get(k)
        if isinstance(d, dict):
            out[k] = {str(a): _int(b) for a, b in d.items() if _int(b) != 0}
    out["gold"] = _int(e.get("gold"), 0, -9999, 9999)
    for k in ("gain", "lose"):
        lst = e.get(k)
        if isinstance(lst, list):
            out[k] = [x for x in lst if isinstance(x, str) and x][:50]
    return out


def _norm_levels(d, lo, hi) -> dict:
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            try:
                lvl = int(k)
            except (TypeError, ValueError):
                continue
            if lo <= lvl <= hi and isinstance(v, str) and v:
                out[str(lvl)] = v
    return dict(sorted(out.items(), key=lambda kv: int(kv[0])))


def _norm_sounds(lst) -> list:
    out = []
    if isinstance(lst, list):
        for x in lst:
            if isinstance(x, dict) and x.get("event") in SOUND_EVENTS:
                out.append({"event": x["event"], "value": _int(x.get("value"), 0, -RANGE_LIMIT, RANGE_LIMIT),
                            "file": _str(x.get("file"))})
    return out[:12]


def _norm_rules(lst) -> list:
    out = []
    if isinstance(lst, list):
        for r in lst[:12]:
            if not isinstance(r, dict):
                continue
            act = _str(r.get("action"))
            if act.startswith(END_PREFIX) and act[len(END_PREFIX):] not in ENDING_IDS:
                act = END_PREFIX + "death"
            out.append(new_rule(_int(r.get("value"), 0, -RANGE_LIMIT, RANGE_LIMIT),
                                r.get("dir") if r.get("dir") in RULE_DIRS else "down", act,
                                bool(r.get("show_popup", False)), _str(r.get("sound"))))
    return out


def _legacy_rules(m: dict, d: dict) -> list:
    """Older files had 'game_over' (+ an optional page); turn that into a rule."""
    if not m.get("game_over"):
        return []
    target = _str(m.get("game_over_page")) or _str(d.get("game_over_page")) or END_PREFIX + "death"
    return [new_rule(_int(m.get("min"), 0), "down", target)]


def _norm_popups(d) -> dict:
    out = {}
    d = d if isinstance(d, dict) else {}
    for ev in POPUP_EVENTS:
        src = d.get(ev) if isinstance(d.get(ev), dict) else {}
        p = default_popup()
        p["enabled"] = bool(src.get("enabled", False))
        p["image"] = _str(src.get("image"))
        p["sound"] = _str(src.get("sound"))
        p["anim"] = src.get("anim") if src.get("anim") in POPUP_ANIMS else "wobble"
        p["duration_ms"] = _int(src.get("duration_ms"), 2200, 500, 15000)
        p["caption"] = _str(src.get("caption"))
        out[ev] = p
    return out


def level_icon(meter: dict, value: int) -> str:
    """The icon for a meter at a level: the nearest assigned level at or below value, else the base icon."""
    best = None
    for k, v in meter.get("level_icons", {}).items():
        lvl = int(k)
        if lvl <= value and (best is None or lvl > best[0]):
            best = (lvl, v)
    return best[1] if best else meter.get("icon", "")


def _norm_req(r) -> dict | None:
    if not isinstance(r, dict):
        return None
    kind = r.get("kind") if r.get("kind") in REQ_KINDS else "stat"
    op = r.get("op") if r.get("op") in REQ_OPS else ">="
    return {"kind": kind, "key": _str(r.get("key")), "op": op, "value": _int(r.get("value"), 0, -9999, 9999)}


def _norm_choice(c) -> dict:
    base = new_choice("", "")
    if not isinstance(c, dict):
        return base
    base["id"] = _str(c.get("id")) or base["id"]
    base["text"] = _str(c.get("text"))
    base["kind"] = "test" if c.get("kind") == "test" else "goto"
    base["target"] = _str(c.get("target"))
    base["effects"] = _norm_effects(c.get("effects"))
    base["requires"] = [x for x in (_norm_req(r) for r in (c.get("requires") or [])) if x]
    base["hide_when_locked"] = bool(c.get("hide_when_locked", False))
    base["use_item"] = _str(c.get("use_item"))
    base["consume"] = bool(c.get("consume", False))
    t = c.get("test") if isinstance(c.get("test"), dict) else {}
    base["test"] = {"attr": _str(t.get("attr"), "stat1") or "stat1", "modifier": _int(t.get("modifier"), 0, -99, 99),
                    "difficulty": _int(t.get("difficulty"), 12, 0, 999),
                    "success": _str(t.get("success")), "failure": _str(t.get("failure"))}
    return base


def normalise(data: dict) -> dict:
    """Return a cleaned, complete copy of an adventure (fills in anything missing)."""
    if not isinstance(data, dict):
        raise ValueError("adventure.json does not contain an adventure object")
    if data.get("format") not in (None, FORMAT):
        raise ValueError("this file is not a Witch Mountain adventure (format=%r)" % data.get("format"))
    if _int(data.get("format_version"), 1) > FORMAT_VERSION:
        raise ValueError("this adventure was made by a newer version of Witch Mountain")
    d = copy.deepcopy(data)
    out = default_adventure()
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
    out["meta"] = {"id": _str(meta.get("id")) or str(uuid.uuid4()),
                   "title": _str(meta.get("title"), "Untitled Adventure") or "Untitled Adventure",
                   "author": _str(meta.get("author")), "description": _str(meta.get("description")),
                   "cover": _str(meta.get("cover")), "version": _str(meta.get("version"), "1.0")}
    th = default_theme()
    if isinstance(d.get("theme"), dict):
        for k in th:
            if k in d["theme"]:
                th[k] = d["theme"][k]
    for k in ("accent", "ink", "paper"):
        if not (isinstance(th[k], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", th[k])):
            th[k] = default_theme()[k]
    th["heading_font"] = th["heading_font"] if th["heading_font"] in ("blackletter", "serif") else "blackletter"
    th["texture"] = bool(th["texture"])
    out["theme"] = th
    ru = default_rules()
    if isinstance(d.get("rules"), dict):
        for k in ru:
            if k in d["rules"]:
                ru[k] = d["rules"][k]
    ru["dice_count"] = _int(ru["dice_count"], 2, 1, 6)
    ru["dice_sides"] = _int(ru["dice_sides"], 6, 2, 20)
    ru["test_mode"] = ru["test_mode"] if ru["test_mode"] in TEST_MODES else "roll_under"
    for k in ("test_label", "success_word", "failure_word", "turn_phrase", "gold_name", "items_label"):
        ru[k] = _str(ru[k], default_rules()[k]) or default_rules()[k]
    ru["pickup_sound"] = _str(ru["pickup_sound"])
    ru["gold_enabled"] = bool(ru["gold_enabled"])
    ru["gold_start"] = _int(ru["gold_start"], 0, 0, 99999)
    out["rules"] = ru

    ch = d.get("character") if isinstance(d.get("character"), dict) else {}
    dc = default_character()
    oc = {"name": _str(ch.get("name"), dc["name"]), "bio": _str(ch.get("bio")),
          "portrait": _str(ch.get("portrait")), "stats": [], "meters": [], "starting_items": []}
    src_stats = ch.get("stats") if isinstance(ch.get("stats"), list) else []
    for i in range(3):
        s = src_stats[i] if i < len(src_stats) and isinstance(src_stats[i], dict) else {}
        df = dc["stats"][i]
        lo = _int(s.get("min"), df["min"], -RANGE_LIMIT, RANGE_LIMIT)
        hi = _int(s.get("max"), df["max"], -RANGE_LIMIT, RANGE_LIMIT)
        if hi <= lo:
            hi = lo + 1
        oc["stats"].append({"id": df["id"], "name": _str(s.get("name"), df["name"]) or df["name"],
                            "value": _int(s.get("value"), df["value"], lo, hi), "min": lo, "max": hi,
                            "icon": _str(s.get("icon")), "rules": _norm_rules(s.get("rules"))})
    src_m = ch.get("meters") if isinstance(ch.get("meters"), list) else []
    for i in range(3):
        m = src_m[i] if i < len(src_m) and isinstance(src_m[i], dict) else {}
        df = dc["meters"][i]
        lo = _int(m.get("min"), df["min"], -RANGE_LIMIT, RANGE_LIMIT)
        hi = _int(m.get("max"), df["max"], -RANGE_LIMIT, RANGE_LIMIT)
        if hi <= lo:
            hi = lo + 1
        oc["meters"].append({"id": df["id"], "name": _str(m.get("name"), df["name"]) or df["name"],
                             "start": _int(m.get("start"), df["start"], lo, hi), "min": lo, "max": hi,
                             "rules": _norm_rules(m.get("rules")) if "rules" in m or not m
                             else _legacy_rules(m, d), "icon": _str(m.get("icon")),
                             "level_icons": _norm_levels(m.get("level_icons"), lo, hi),
                             "sounds": _norm_sounds(m.get("sounds")),
                             "popups": _norm_popups(m.get("popups"))})
        if not m:
            oc["meters"][-1]["rules"] = copy.deepcopy(df["rules"])
    out["character"] = oc

    items = []
    seen = set()
    for it in d.get("items") or []:
        if isinstance(it, dict) and _str(it.get("id")) and it["id"] not in seen:
            seen.add(it["id"])
            items.append(new_item(_str(it.get("name"), it["id"]) or it["id"], _str(it.get("description")),
                                  _str(it.get("icon")), bool(it.get("stackable", False)), _str(it.get("sound")),
                                  it["id"]))
    out["items"] = items
    start = []
    for x in (ch.get("starting_items") or []):
        if isinstance(x, str) and x in seen:
            it = next(i for i in items if i["id"] == x)
            if it["stackable"] or x not in start:
                start.append(x)
    oc["starting_items"] = start

    pages = []
    pids = set()
    for p in d.get("pages") or []:
        if not isinstance(p, dict):
            continue
        q = new_page(_int(p.get("number"), len(pages) + 1, 0, 99999))
        q["id"] = _str(p.get("id")) or q["id"]
        if q["id"] in pids:
            q["id"] = new_id("p")
        pids.add(q["id"])
        q["title"] = _str(p.get("title"))
        q["text"] = _str(p.get("text"))
        q["image"] = _str(p.get("image"))
        q["ending"] = p.get("ending") if p.get("ending") in ENDINGS else "none"
        q["effects"] = _norm_effects(p.get("effects"))
        q["choices"] = [_norm_choice(c) for c in (p.get("choices") or [])][:MAX_CHOICES]
        mp = p.get("map")
        if isinstance(mp, (list, tuple)) and len(mp) == 2:
            q["map"] = [float(mp[0]), float(mp[1])]
        pages.append(q)
    out["pages"] = pages
    out["start_page"] = _str(d.get("start_page"))
    if out["start_page"] not in pids:
        out["start_page"] = pages[0]["id"] if pages else ""
    for a in oc["stats"] + oc["meters"]:
        for r in a["rules"]:
            if r["action"] and not r["action"].startswith(END_PREFIX) and r["action"] not in pids:
                r["action"] = ""
    ends = default_endings()
    src = {e.get("id"): e for e in (d.get("endings") or []) if isinstance(e, dict)}
    for e in ends:
        x = src.get(e["id"], {})
        for k in ("name", "title", "image", "sound", "text"):
            if isinstance(x.get(k), str):
                e[k] = x[k]
        e["name"] = e["name"] or e["id"].capitalize()
        if x.get("anim") in ENDING_ANIMS:
            e["anim"] = x["anim"]
        mp = x.get("map")
        if isinstance(mp, (list, tuple)) and len(mp) == 2:
            e["map"] = [float(mp[0]), float(mp[1])]
    out["endings"] = ends
    return out


# ----------------------------------------------------------------------------- lookups

def page_by_id(adv: dict, pid: str) -> dict | None:
    for p in adv["pages"]:
        if p["id"] == pid:
            return p
    return None


def page_by_number(adv: dict, number: int) -> dict | None:
    for p in adv["pages"]:
        if p["number"] == number:
            return p
    return None


def next_free_number(adv: dict) -> int:
    used = {p["number"] for p in adv["pages"]}
    n = max(used) + 1 if used else 1
    return n


def item_by_id(adv: dict, iid: str) -> dict | None:
    for it in adv["items"]:
        if it["id"] == iid:
            return it
    return None


def item_name(adv: dict, iid: str) -> str:
    it = item_by_id(adv, iid)
    return it["name"] if it else "(missing item)"


def attr_by_id(adv: dict, aid: str) -> dict | None:
    for s in adv["character"]["stats"] + adv["character"]["meters"]:
        if s["id"] == aid:
            return s
    return None


def attr_name(adv: dict, aid: str) -> str:
    a = attr_by_id(adv, aid)
    return a["name"] if a else "(missing)"


def link_label(adv: dict, target: str) -> str:
    if is_ending_link(target):
        e = ending_by_id(adv, target)
        return "\u2691 Ending: %s" % (e["name"] if e else target)
    return page_label(page_by_id(adv, target))


def choice_targets(c: dict) -> list:
    if c["kind"] == "test":
        return [c["test"]["success"], c["test"]["failure"]]
    return [c["target"]]


def links_to(adv: dict, pid: str) -> list:
    """Pages (and their choice index) that link to page pid."""
    out = []
    for p in adv["pages"]:
        for i, c in enumerate(p["choices"]):
            if pid in choice_targets(c):
                out.append((p, i))
    return out


def page_label(p: dict | None) -> str:
    if p is None:
        return "(no page)"
    return "%d  %s" % (p["number"], p["title"]) if p["title"] else str(p["number"])


def effects_summary(adv: dict, e: dict) -> str:
    parts = []
    for k in ("stats", "meters"):
        for aid, dv in e.get(k, {}).items():
            if dv:
                parts.append("%+d %s" % (dv, attr_name(adv, aid)))
    if e.get("gold"):
        parts.append("%+d %s" % (e["gold"], adv["rules"]["gold_name"]))
    for k, word in (("gain", "gain"), ("lose", "lose")):
        lst = e.get(k, [])
        for iid in dict.fromkeys(lst):
            n = lst.count(iid)
            parts.append("%s %s%s" % (word, item_name(adv, iid), " x%d" % n if n > 1 else ""))
    return ", ".join(parts)


def requirement_text(adv: dict, r: dict) -> str:
    k = r["kind"]
    if k == "item":
        return "the %s" % item_name(adv, r["key"])
    if k == "no_item":
        return "not carrying the %s" % item_name(adv, r["key"])
    name = adv["rules"]["gold_name"] if k == "gold" else attr_name(adv, r["key"])
    if r["op"] == ">=":
        return "%s %d or more" % (name, r["value"])
    if r["op"] == "<=":
        return "%s %d or less" % (name, r["value"])
    return "%s of exactly %d" % (name, r["value"])


# ----------------------------------------------------------------------------- checking

class Problem:
    __slots__ = ("level", "page_id", "message")

    def __init__(self, level: str, page_id: str | None, message: str):
        self.level, self.page_id, self.message = level, page_id, message

    def __repr__(self):
        return "%s: %s" % (self.level.upper(), self.message)


def reachable(adv: dict) -> set:
    roots = [adv["start_page"]] + [r["action"] for a in adv["character"]["stats"] + adv["character"]["meters"]
                                   for r in a["rules"]]
    seen = set()
    dq = deque(r for r in roots if r and page_by_id(adv, r))
    while dq:
        pid = dq.popleft()
        if pid in seen:
            continue
        seen.add(pid)
        p = page_by_id(adv, pid)
        if not p or p["ending"] != "none":
            continue
        for c in p["choices"]:
            for t in choice_targets(c):
                if t and t not in seen and page_by_id(adv, t):
                    dq.append(t)
    return seen


def endings_used(adv: dict) -> set:
    used = set()
    for p in adv["pages"]:
        if p["ending"] != "none":
            used.add(p["ending"])
        for c in p["choices"]:
            for t in choice_targets(c):
                if is_ending_link(t):
                    used.add(t[len(END_PREFIX):])
    for a in adv["character"]["stats"] + adv["character"]["meters"]:
        for r in a["rules"]:
            if is_ending_link(r["action"]):
                used.add(r["action"][len(END_PREFIX):])
    return used


def check(adv: dict, image_exists=None) -> list:
    """Find mistakes. Levels: 'error' (play will break), 'warning' (probably a mistake), 'info'."""
    probs: list = []
    P = lambda lvl, pid, msg: probs.append(Problem(lvl, pid, msg))  # noqa: E731
    pages = adv["pages"]
    if not pages:
        P("error", None, "The adventure has no pages.")
        return probs
    ids = {p["id"] for p in pages}
    item_ids = {i["id"] for i in adv["items"]}
    attr_ids = {a["id"] for a in adv["character"]["stats"] + adv["character"]["meters"]}
    if adv["start_page"] not in ids:
        P("error", None, "No start page is set.")
    nums = {}
    for p in pages:
        nums.setdefault(p["number"], []).append(p)
    for n, ps in nums.items():
        if len(ps) > 1:
            for p in ps:
                P("error", p["id"], "Section %d: the number %d is used by %d pages." % (n, n, len(ps)))
        if n < 1:
            for p in ps:
                P("warning", p["id"], "Section %d: section numbers should be 1 or more." % n)
    if "victory" not in endings_used(adv):
        P("warning", None, "Nothing leads to the Victory ending, so nobody can win.")
    if image_exists is not None:
        for e in adv["endings"]:
            for k in ("image", "sound"):
                if e[k] and not image_exists(e[k]):
                    P("warning", None, "The %s ending's %s file is missing." % (e["name"], "picture" if k == "image" else "sound"))
    if image_exists is not None:
        if adv["meta"]["cover"] and not image_exists(adv["meta"]["cover"]):
            P("warning", None, "The cover picture file is missing.")
        if adv["character"]["portrait"] and not image_exists(adv["character"]["portrait"]):
            P("warning", None, "The portrait picture file is missing.")
        for a in adv["character"]["stats"] + adv["character"]["meters"]:
            if a["icon"] and not image_exists(a["icon"]):
                P("warning", None, "The icon picture for %s is missing." % a["name"])
        for m in adv["character"]["meters"]:
            for lvl, rel in m["level_icons"].items():
                if not image_exists(rel):
                    P("warning", None, "%s: the level-%s icon picture is missing." % (m["name"], lvl))
            for snd in m["sounds"]:
                if not snd["file"]:
                    P("info", None, "%s: a sound trigger has no sound file picked." % m["name"])
                elif not image_exists(snd["file"]):
                    P("warning", None, "%s: the sound file %s is missing." % (m["name"], snd["file"].split("/")[-1]))
        for it in adv["items"]:
            if it["icon"] and not image_exists(it["icon"]):
                P("warning", None, "The icon picture for the item '%s' is missing." % it["name"])
            if it["sound"] and not image_exists(it["sound"]):
                P("warning", None, "The pickup sound for the item '%s' is missing." % it["name"])
        for m in adv["character"]["meters"]:
            for ev, pop in m["popups"].items():
                what = "%s %s popup" % (m["name"], "maximum" if ev == "max" else "minimum")
                if pop["enabled"] and not pop["image"] and not pop["caption"]:
                    P("info", None, "%s has no picture or caption, so it shows a plain card." % what)
                for k in ("image", "sound"):
                    if pop[k] and not image_exists(pop[k]):
                        P("warning", None, "The %s for the %s is missing." % ("picture" if k == "image" else "sound", what))
    names = [a["name"].strip().lower() for a in adv["character"]["stats"] + adv["character"]["meters"]]
    if len(set(names)) < len(names):
        P("warning", None, "Two stats or meters have the same name, which will confuse players.")
    for a in adv["character"]["stats"] + adv["character"]["meters"]:
        seen_rules = []
        for k, r in enumerate(a["rules"]):
            where = "%s, rule %d" % (a["name"], k + 1)
            if not r["action"]:
                P("error", None, "%s has no action (choose an ending or a page)." % where)
            elif not link_exists(adv, r["action"]):
                P("error", None, "%s jumps to a page that no longer exists." % where)
            if not (a["min"] <= r["value"] <= a["max"]):
                P("warning", None, "%s: %d is outside %s's range (%d to %d), so it can never trigger." % (
                    where, r["value"], a["name"], a["min"], a["max"]))
            elif (r["dir"] == "up" and r["value"] <= a["min"]) or (r["dir"] == "down" and r["value"] >= a["max"]):
                P("warning", None, "%s can never trigger: %s can't %s %d." % (
                    where, a["name"], "rise to" if r["dir"] == "up" else "drop to", r["value"]))
            for j, q in seen_rules:
                if q["value"] == r["value"] and (q["dir"] == r["dir"] or "either" in (q["dir"], r["dir"])):
                    if q["action"] != r["action"]:
                        P("warning", None, "%s conflicts with rule %d (same value and direction); rule %d wins "
                                           "because the first matching rule is used." % (where, j + 1, j + 1))
                    else:
                        P("info", None, "%s repeats rule %d." % (where, j + 1))
            seen_rules.append((k, r))

    def check_effects(e, pid, where):
        for k in ("stats", "meters"):
            for aid in e[k]:
                if aid not in attr_ids:
                    P("error", pid, "%s changes an unknown stat/meter." % where)
        for iid in e["gain"] + e["lose"]:
            if iid not in item_ids:
                P("error", pid, "%s uses an item that no longer exists." % where)

    reach = reachable(adv)
    for p in pages:
        sec = "Section %d" % p["number"]
        pid = p["id"]
        check_effects(p["effects"], pid, sec + " (on arrival)")
        if not p["text"].strip():
            P("info", pid, "%s has no passage text yet." % sec)
        if image_exists is not None and p["image"] and not image_exists(p["image"]):
            P("warning", pid, "%s: its picture file is missing." % sec)
        if pid not in reach:
            P("warning", pid, "%s is an orphan: no path from the start page leads to it." % sec)
        if p["ending"] != "none":
            if p["choices"]:
                P("info", pid, "%s leads to an ending, so its choices are never shown." % sec)
            continue
        n = len(p["choices"])
        if n == 0:
            P("error", pid, "%s is a dead end: it has no choices and isn't marked as an ending." % sec)
        elif n < MIN_CHOICES:
            P("info", pid, "%s has only one choice (2 to 4 is usual)." % sec)
        if n > MAX_CHOICES:
            P("error", pid, "%s has more than %d choices." % (sec, MAX_CHOICES))
        for i, c in enumerate(p["choices"]):
            where = "%s, choice %d" % (sec, i + 1)
            if not c["text"].strip():
                P("warning", pid, "%s has no text." % where)
            if c["kind"] == "goto":
                if not c["target"]:
                    P("error", pid, "%s doesn't lead anywhere (broken link)." % where)
                elif c["target"] not in ids and not is_ending_link(c["target"]):
                    P("error", pid, "%s leads to a page that no longer exists (broken link)." % where)
            else:
                t = c["test"]
                if t["attr"] not in attr_ids:
                    P("error", pid, "%s tests an unknown stat/meter." % where)
                for key, label in (("success", "success"), ("failure", "failure")):
                    if not t[key]:
                        P("error", pid, "%s: the dice test has no %s page (broken link)." % (where, label))
                    elif t[key] not in ids and not is_ending_link(t[key]):
                        P("error", pid, "%s: the dice test's %s page no longer exists (broken link)." % (where, label))
            check_effects(c["effects"], pid, where)
            if c["use_item"] and c["use_item"] not in item_ids:
                P("error", pid, "%s is an item-use choice for an item that no longer exists." % where)
            for r in c["requires"]:
                if r["kind"] in ("item", "no_item") and r["key"] not in item_ids:
                    P("error", pid, "%s requires an item that no longer exists." % where)
                if r["kind"] in ("stat", "meter") and r["key"] not in attr_ids:
                    P("error", pid, "%s requires an unknown stat/meter." % where)
        if p["choices"] and all(c["requires"] or c["use_item"] for c in p["choices"]):
            P("warning", pid, "%s: every choice has a requirement, so a player could get stuck." % sec)
    return probs


def summary_counts(probs: list) -> dict:
    out = {"error": 0, "warning": 0, "info": 0}
    for p in probs:
        out[p.level] += 1
    return out


# ----------------------------------------------------------------------------- editing helpers

def duplicate_page(adv: dict, pid: str) -> dict | None:
    p = page_by_id(adv, pid)
    if not p:
        return None
    q = copy.deepcopy(p)
    q["id"] = new_id("p")
    q["number"] = next_free_number(adv)
    q["title"] = (p["title"] + " (copy)").strip()
    q["map"] = [p["map"][0] + 40, p["map"][1] + 40] if p.get("map") else None
    for c in q["choices"]:
        c["id"] = new_id("c")
    adv["pages"].insert(adv["pages"].index(p) + 1, q)
    return q


def delete_page(adv: dict, pid: str) -> None:
    """Remove a page. Links to it are left empty, so 'Check' reports them as broken."""
    adv["pages"] = [p for p in adv["pages"] if p["id"] != pid]
    for p in adv["pages"]:
        for c in p["choices"]:
            if c["target"] == pid:
                c["target"] = ""
            if c["test"]["success"] == pid:
                c["test"]["success"] = ""
            if c["test"]["failure"] == pid:
                c["test"]["failure"] = ""
    if adv["start_page"] == pid:
        adv["start_page"] = adv["pages"][0]["id"] if adv["pages"] else ""
    for a in adv["character"]["stats"] + adv["character"]["meters"]:
        for r in a["rules"]:
            if r["action"] == pid:
                r["action"] = ""


def delete_item(adv: dict, iid: str) -> None:
    adv["items"] = [i for i in adv["items"] if i["id"] != iid]
    adv["character"]["starting_items"] = [i for i in adv["character"]["starting_items"] if i != iid]

    def fx(e):
        e["gain"] = [i for i in e["gain"] if i != iid]
        e["lose"] = [i for i in e["lose"] if i != iid]
    for p in adv["pages"]:
        fx(p["effects"])
        for c in p["choices"]:
            fx(c["effects"])
            c["requires"] = [r for r in c["requires"] if not (r["kind"] in ("item", "no_item") and r["key"] == iid)]
            if c["use_item"] == iid:
                c["use_item"] = ""


def image_refs(adv: dict) -> list:
    refs = [adv["meta"]["cover"], adv["character"]["portrait"]]
    refs += [a["icon"] for a in adv["character"]["stats"] + adv["character"]["meters"]]
    for m in adv["character"]["meters"]:
        refs += list(m["level_icons"].values())
        refs += [p["image"] for p in m["popups"].values()]
    refs += [p["image"] for p in adv["pages"]]
    refs += [i["icon"] for i in adv["items"]]
    refs += [e["image"] for e in adv["endings"]]
    return [r for r in refs if r]


def sound_refs(adv: dict) -> list:
    out = [s["file"] for m in adv["character"]["meters"] for s in m["sounds"] if s["file"]]
    out += [r["sound"] for a in adv["character"]["stats"] + adv["character"]["meters"] for r in a["rules"] if r["sound"]]
    out += [p["sound"] for m in adv["character"]["meters"] for p in m["popups"].values() if p["sound"]]
    out += [i["sound"] for i in adv["items"] if i["sound"]]
    if adv["rules"]["pickup_sound"]:
        out.append(adv["rules"]["pickup_sound"])
    out += [e["sound"] for e in adv["endings"] if e["sound"]]
    return out


def media_refs(adv: dict) -> list:
    return image_refs(adv) + sound_refs(adv)


def slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return s[:60] or "adventure"


# ---------------------------------------------------------------------- renumbering
# Choices link to pages by their internal id, never by number, so changing section numbers can't break a link.
# Authors sometimes also write numbers into the prose ("turn to 213"); those references are updated too.
NUMBER_REF = re.compile(r"(?i)\b(turn(?:s|ing)? to|go to|section|paragraph|\u00a7)(\s+)(\d{1,5})\b")


def remap_numbers(adv: dict, mapping: dict, update_text: bool = True) -> int:
    """Give pages new numbers. mapping: {page id: new number}. Returns how many text references were updated.
    All replacements happen in one pass per text, so 12->34 and 34->12 can't interfere with each other."""
    by_num = {p["number"]: p["id"] for p in adv["pages"]}
    new_num = {pid: int(n) for pid, n in mapping.items()}
    final = {p["id"]: new_num.get(p["id"], p["number"]) for p in adv["pages"]}
    if len(set(final.values())) != len(final):
        raise ValueError("two sections would get the same number")
    changed = 0

    def fix(text: str) -> str:
        def sub(m):
            nonlocal changed
            old = int(m.group(3))
            pid = by_num.get(old)
            if pid is None or final[pid] == old:
                return m.group(0)
            changed += 1
            return "%s%s%d" % (m.group(1), m.group(2), final[pid])
        return NUMBER_REF.sub(sub, text)

    if update_text:
        for p in adv["pages"]:
            p["text"] = fix(p["text"])
            for c in p["choices"]:
                c["text"] = fix(c["text"])
    for p in adv["pages"]:
        p["number"] = final[p["id"]]
    return changed


def story_order(adv: dict) -> list:
    """Page ids in reading order: start page first, then breadth-first along the links, then the rest by number."""
    seen, order = set(), []
    queue = deque([adv["start_page"]] if page_by_id(adv, adv["start_page"]) else [])
    while queue:
        pid = queue.popleft()
        if pid in seen or not page_by_id(adv, pid):
            continue
        seen.add(pid)
        order.append(pid)
        for c in page_by_id(adv, pid)["choices"]:
            for t in choice_targets(c):
                if t not in seen and not is_ending_link(t):
                    queue.append(t)
    for p in sorted(adv["pages"], key=lambda q: q["number"]):
        if p["id"] not in seen:
            order.append(p["id"])
    return order


def renumber(adv: dict, mode: str = "compact", update_text: bool = True, seed=None, first: int = 1) -> int:
    """Renumber every section from 'first' upwards.
    compact: keep the current order and close the gaps.  story: number in reading order from the start page.
    shuffle: the Fighting Fantasy way - the start page stays first, Victory pages go last, everything else is
    scattered at random so readers can't guess where a choice leads."""
    if mode == "compact":
        order = [p["id"] for p in sorted(adv["pages"], key=lambda q: q["number"])]
    elif mode == "story":
        order = story_order(adv)
    elif mode == "shuffle":
        rnd = random.Random(seed)
        start = [adv["start_page"]] if page_by_id(adv, adv["start_page"]) else []
        last = [p["id"] for p in sorted(adv["pages"], key=lambda q: q["number"])
                if p["ending"] == "victory" and p["id"] not in start]
        mid = [p["id"] for p in adv["pages"] if p["id"] not in start and p["id"] not in last]
        rnd.shuffle(mid)
        order = start + mid + last
    else:
        raise ValueError("unknown renumber mode: %s" % mode)
    mapping = {pid: first + i for i, pid in enumerate(order)}
    return remap_numbers(adv, mapping, update_text)


def insert_page_after(adv: dict, pid: str, page: dict, update_text: bool = True) -> dict:
    """Insert 'page' straight after section pid's number, shifting later section numbers up by one if needed."""
    cur = page_by_id(adv, pid)
    if cur is None:
        page["number"] = next_free_number(adv)
        adv["pages"].append(page)
        return page
    n = cur["number"] + 1
    if page_by_number(adv, n):
        mapping = {p["id"]: p["number"] + 1 for p in adv["pages"] if p["number"] >= n}
        remap_numbers(adv, mapping, update_text)
    page["number"] = n
    adv["pages"].insert(adv["pages"].index(cur) + 1, page)
    return page
