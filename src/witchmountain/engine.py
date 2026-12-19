"""Play engine: the player's state and the rules (effects, requirements, dice tests, game over).

Pure Python, no Qt.
"""
from __future__ import annotations

import random
import time

from . import model

SAVE_FORMAT = "witch-mountain-save"
SAVE_VERSION = 1


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class GameState:
    def __init__(self, adv: dict, rng: random.Random | None = None):
        self.adv = adv
        self.rng = rng or random.Random()
        self.stats: dict = {}
        self.meters: dict = {}
        self.gold = 0
        self.items: list = []
        self.page: str = ""
        self.history: list = []
        self.status = "playing"          # playing | ended
        self.ending = ""                 # victory | defeat | death | secret (when ended)
        self.end_reason = ""
        self.last_changes: list = []     # changes made by the last step (for the UI)
        self.fired_rules: list = []      # threshold rules that fired in the last step
        self.last_outcome: dict | None = None

    # ------------------------------------------------------------------ setup
    def start(self, page_id: str | None = None) -> None:
        ch = self.adv["character"]
        self.stats = {s["id"]: s["value"] for s in ch["stats"]}
        self.meters = {m["id"]: m["start"] for m in ch["meters"]}
        self.gold = self.adv["rules"]["gold_start"] if self.adv["rules"]["gold_enabled"] else 0
        self.items = list(ch["starting_items"])
        self.history = []
        self.status = "playing"
        self.ending = ""
        self.end_reason = ""
        self.last_changes = []
        self.last_outcome = None
        self.fired_rules = []
        pid = page_id or self.adv["start_page"]
        if not model.page_by_id(self.adv, pid):
            raise ValueError("the start page does not exist")
        self.last_changes = self._arrive(pid)

    # ------------------------------------------------------------------ queries
    def current_page(self) -> dict | None:
        return model.page_by_id(self.adv, self.page)

    def attr_value(self, aid: str) -> int:
        if aid in self.stats:
            return self.stats[aid]
        return self.meters.get(aid, 0)

    def attr_def(self, aid: str) -> dict | None:
        return model.attr_by_id(self.adv, aid)

    def has_item(self, iid: str) -> bool:
        return iid in self.items

    def item_count(self, iid: str) -> int:
        return self.items.count(iid)

    def requirement_met(self, r: dict) -> bool:
        k = r["kind"]
        if k == "item":
            return self.has_item(r["key"])
        if k == "no_item":
            return not self.has_item(r["key"])
        v = self.gold if k == "gold" else self.attr_value(r["key"])
        if r["op"] == ">=":
            return v >= r["value"]
        if r["op"] == "<=":
            return v <= r["value"]
        return v == r["value"]

    def choice_status(self, c: dict) -> tuple:
        """(ok, reason). reason explains a locked choice, e.g. 'Requires Skill 8 or more (you have 6)'."""
        missing = []
        if c.get("use_item") and not self.has_item(c["use_item"]):
            missing.append("the %s" % model.item_name(self.adv, c["use_item"]))
        for r in c["requires"]:
            if not self.requirement_met(r):
                txt = model.requirement_text(self.adv, r)
                if r["kind"] in ("stat", "meter"):
                    txt += " (you have %d)" % self.attr_value(r["key"])
                elif r["kind"] == "gold":
                    txt += " (you have %d)" % self.gold
                missing.append(txt)
        # A choice that costs gold you don't have is locked too.
        if c["effects"]["gold"] < 0 and self.gold + c["effects"]["gold"] < 0:
            missing.append("%d %s" % (-c["effects"]["gold"], self.adv["rules"]["gold_name"]))
        if missing:
            return False, "Requires " + "; ".join(missing)
        return True, ""

    def visible_choices(self) -> list:
        """[(index, choice, ok, reason)] for the current page; hidden locked choices are left out."""
        p = self.current_page()
        if not p or p["ending"] != "none" or self.status != "playing":
            return []
        out = []
        for i, c in enumerate(p["choices"]):
            ok, why = self.choice_status(c)
            if c.get("use_item") and not self.has_item(c["use_item"]):
                continue          # item-use choices only appear while the item is held
            if not ok and c["hide_when_locked"]:
                continue
            out.append((i, c, ok, why))
        return out

    def target_number(self, c: dict) -> str:
        """The section number(s) a choice leads to, for 'turn to 213'."""
        def num(pid):
            if model.is_ending_link(pid):
                return model.link_label(self.adv, pid)
            p = model.page_by_id(self.adv, pid)
            return str(p["number"]) if p else "?"
        if c["kind"] == "test":
            return "%s / %s" % (num(c["test"]["success"]), num(c["test"]["failure"]))
        return num(c["target"])

    # ------------------------------------------------------------------ effects
    def apply_effects(self, e: dict) -> list:
        """Apply an effects block. Returns a list of change dicts for the UI."""
        changes = []
        ch = self.adv["character"]
        for s in ch["stats"]:
            dv = e["stats"].get(s["id"], 0)
            if dv:
                old = self.stats[s["id"]]
                self.stats[s["id"]] = _clamp(old + dv, s["min"], s["max"])
                if self.stats[s["id"]] != old:
                    changes.append({"kind": "stat", "id": s["id"], "delta": self.stats[s["id"]] - old,
                                    "old": old, "new": self.stats[s["id"]],
                                    "text": "%s %+d" % (s["name"], self.stats[s["id"]] - old)})
        for m in ch["meters"]:
            dv = e["meters"].get(m["id"], 0)
            if dv:
                old = self.meters[m["id"]]
                self.meters[m["id"]] = _clamp(old + dv, m["min"], m["max"])
                if self.meters[m["id"]] != old:
                    changes.append({"kind": "meter", "id": m["id"], "delta": self.meters[m["id"]] - old,
                                    "old": old, "new": self.meters[m["id"]],
                                    "text": "%s %+d" % (m["name"], self.meters[m["id"]] - old)})
        if e["gold"] and self.adv["rules"]["gold_enabled"]:
            old = self.gold
            self.gold = max(0, self.gold + e["gold"])
            if self.gold != old:
                changes.append({"kind": "gold", "id": "gold", "delta": self.gold - old,
                                "text": "%s %+d" % (self.adv["rules"]["gold_name"], self.gold - old)})
        for iid in e["lose"]:
            if iid in self.items:
                self.items.remove(iid)
                changes.append({"kind": "item", "id": iid, "delta": -1, "text": "Lost: " + model.item_name(self.adv, iid)})
        for iid in e["gain"]:
            it = model.item_by_id(self.adv, iid)
            if it and (it["stackable"] or iid not in self.items):
                self.items.append(iid)
                changes.append({"kind": "item", "id": iid, "delta": 1, "text": "Gained: " + it["name"]})
        return changes

    def use_choices(self, iid: str) -> list:
        """Item-use choices for item iid that are available on the current page: [(index, choice)]."""
        return [(i, c) for i, c, ok, _ in self.visible_choices() if ok and c.get("use_item") == iid]

    def _check_rules(self, changes: list, depth: int = 0) -> list:
        """Threshold rules. Run after a step's effects are applied: attributes are checked in the order
        meters 1-3 then stats 1-3, each attribute's rules top to bottom, and the FIRST matching rule wins."""
        if depth > 3 or self.status != "playing":
            return []
        changed = {c["id"]: c for c in changes if c.get("kind") in ("meter", "stat") and "old" in c}
        ch = self.adv["character"]
        for a in ch["meters"] + ch["stats"]:
            c = changed.get(a["id"])
            if not c:
                continue
            old, new = c["old"], c["new"]
            for r in a["rules"]:
                v = r["value"]
                down = old > v >= new
                up = old < v <= new
                hit = (r["dir"] == "down" and down) or (r["dir"] == "up" and up) or (r["dir"] == "either" and (up or down))
                if not hit or not r["action"] or not model.link_exists(self.adv, r["action"]):
                    continue
                self.fired_rules.append({"attr": a, "rule": r, "event": "max" if up else "min"})
                verb = "risen" if up else "fallen"
                reason = "Your %s has %s to %d." % (a["name"], verb, new)
                if model.is_ending_link(r["action"]):
                    self.status, self.ending = "ended", r["action"][len(model.END_PREFIX):]
                    self.end_reason = reason
                    return []
                more = self._arrive(r["action"], depth + 1)
                if self.status == "ended" and not self.end_reason:
                    self.end_reason = reason
                return more
        return []

    def _arrive(self, pid: str, depth: int = 0) -> list:
        self.page = pid
        self.history.append(pid)
        p = self.current_page()
        changes = self.apply_effects(p["effects"])
        if p["ending"] in model.ENDING_IDS:
            self.status, self.ending = "ended", p["ending"]
        changes += self._check_rules(changes, depth)
        return changes

    def _go(self, target: str) -> list:
        if model.is_ending_link(target):
            self.status, self.ending = "ended", target[len(model.END_PREFIX):]
            return []
        return self._arrive(target)

    # ------------------------------------------------------------------ actions
    def roll(self, n: int | None = None, sides: int | None = None) -> list:
        n = n or self.adv["rules"]["dice_count"]
        sides = sides or self.adv["rules"]["dice_sides"]
        return [self.rng.randint(1, sides) for _ in range(n)]

    def choose(self, index: int, dice: list | None = None) -> dict:
        """Take a choice on the current page. Returns an outcome dict:
        {kind, choice, changes, next, test: {...} or None, game_over: bool}."""
        p = self.current_page()
        if self.status != "playing" or not p:
            raise ValueError("the adventure is over")
        if not (0 <= index < len(p["choices"])):
            raise IndexError("no such choice")
        c = p["choices"][index]
        ok, why = self.choice_status(c)
        if not ok:
            raise PermissionError(why)
        out = {"kind": c["kind"], "choice": c, "changes": [], "next": "", "test": None, "game_over": False}
        if c["kind"] == "test":
            t = c["test"]
            dice = list(dice) if dice else self.roll()
            total = sum(dice)
            value = self.attr_value(t["attr"])
            target = value + t["modifier"]
            if self.adv["rules"]["test_mode"] == "roll_under":
                success = total <= target
            else:
                success = total + target >= t["difficulty"]
            out["test"] = {"attr": t["attr"], "attr_name": model.attr_name(self.adv, t["attr"]),
                           "value": value, "modifier": t["modifier"], "dice": dice, "total": total,
                           "difficulty": t["difficulty"], "mode": self.adv["rules"]["test_mode"],
                           "success": success}
            nxt = t["success"] if success else t["failure"]
        else:
            nxt = c["target"]
        self.fired_rules = []
        changes = self.apply_effects(c["effects"])
        if c.get("use_item") and c.get("consume") and c["use_item"] in self.items:
            self.items.remove(c["use_item"])
            changes.append({"kind": "item", "id": c["use_item"], "delta": -1,
                            "text": "Used up: " + model.item_name(self.adv, c["use_item"])})
        changes += self._check_rules(changes)
        if self.fired_rules:
            out["game_over"] = self.status == "ended"
        else:
            if not model.link_exists(self.adv, nxt):
                raise LookupError("this choice leads to a page that doesn't exist")
            changes += self._go(nxt)
            out["game_over"] = False
        out["next"] = self.page
        out["changes"] = changes
        self.last_changes = changes
        self.last_outcome = out
        return out

    # ------------------------------------------------------------------ save / load
    def to_save(self, adventure_path: str = "", name: str = "") -> dict:
        p = self.current_page()
        return {"format": SAVE_FORMAT, "format_version": SAVE_VERSION,
                "adventure_id": self.adv["meta"]["id"], "adventure_title": self.adv["meta"]["title"],
                "adventure_path": adventure_path or "", "name": name or "",
                "saved_at": time.time(), "page": self.page, "page_number": p["number"] if p else 0,
                "stats": dict(self.stats), "meters": dict(self.meters), "gold": self.gold,
                "items": list(self.items), "history": list(self.history[-500:]),
                "status": self.status, "ending": self.ending, "end_reason": self.end_reason}

    @classmethod
    def from_save(cls, adv: dict, data: dict, rng: random.Random | None = None) -> "GameState":
        if not isinstance(data, dict) or data.get("format") != SAVE_FORMAT:
            raise ValueError("not a Witch Mountain saved game")
        if data.get("adventure_id") != adv["meta"]["id"]:
            raise ValueError("this saved game belongs to a different adventure")
        g = cls(adv, rng)
        ch = adv["character"]
        g.stats = {s["id"]: _clamp(int(data.get("stats", {}).get(s["id"], s["value"])), s["min"], s["max"])
                   for s in ch["stats"]}
        g.meters = {m["id"]: _clamp(int(data.get("meters", {}).get(m["id"], m["start"])), m["min"], m["max"])
                    for m in ch["meters"]}
        g.gold = max(0, int(data.get("gold", 0)))
        g.items = [i for i in data.get("items", []) if isinstance(i, str) and model.item_by_id(adv, i)]
        g.history = [h for h in data.get("history", []) if isinstance(h, str)]
        pid = data.get("page", "")
        if not model.page_by_id(adv, pid):
            raise ValueError("the saved page no longer exists in this adventure")
        g.page = pid
        g.status = "ended" if data.get("status") == "ended" else "playing"
        g.ending = data.get("ending") if data.get("ending") in model.ENDING_IDS else ""
        if g.status == "ended" and not g.ending:
            g.ending = "death"
        g.end_reason = str(data.get("end_reason", ""))
        return g


def meter_sounds(adv: dict, changes: list) -> list:
    """Sound files to play for a list of changes (from apply_effects / choose)."""
    out = []
    for c in changes:
        if c.get("kind") != "meter" or "old" not in c:
            continue
        m = model.attr_by_id(adv, c["id"])
        if not m:
            continue
        old, new = c["old"], c["new"]
        for s in m["sounds"]:
            ev, v = s["event"], s["value"]
            hit = ((ev == "max" and new >= m["max"] and old < m["max"]) or
                   (ev == "min" and new <= m["min"] and old > m["min"]) or
                   (ev == "rise_to" and old < v <= new) or
                   (ev == "fall_to" and old > v >= new) or
                   (ev == "increase" and new > old) or
                   (ev == "decrease" and new < old))
            if hit and s["file"] and s["file"] not in out:
                out.append(s["file"])
    return out


def meter_popups(adv: dict, changes: list) -> list:
    """[(meter, 'max'|'min', popup)] for meters that just reached their max or min and have that popup on."""
    out = []
    seen = set()
    for c in changes:
        if c.get("kind") != "meter" or "old" not in c:
            continue
        m = model.attr_by_id(adv, c["id"])
        if not m:
            continue
        for ev, hit in (("max", c["new"] >= m["max"] > c["old"]), ("min", c["new"] <= m["min"] < c["old"])):
            pop = m["popups"][ev]
            if hit and pop["enabled"] and (m["id"], ev) not in seen:
                seen.add((m["id"], ev))
                out.append((m, ev, pop))
    return out


def pickup_sounds(adv: dict, changes: list) -> list:
    """Sounds for newly gained items: the item's own sound, else the adventure's pickup sound."""
    out = []
    for c in changes:
        if c.get("kind") == "item" and c.get("delta", 0) > 0:
            it = model.item_by_id(adv, c["id"])
            snd = (it or {}).get("sound") or adv["rules"].get("pickup_sound", "")
            if snd and snd not in out:
                out.append(snd)
    return out
