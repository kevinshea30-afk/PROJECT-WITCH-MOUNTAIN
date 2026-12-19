import copy
import json

from witchmountain import model


def test_default_adventure_is_valid():
    adv = model.default_adventure("T")
    probs = model.check(adv, lambda r: False)
    assert not [p for p in probs if p.level == "error"]
    assert adv["character"]["meters"][0]["rules"][0]["action"] == "end:death"


def test_normalise_is_idempotent_and_json_safe(sample):
    a = model.normalise(copy.deepcopy(sample.data))
    b = model.normalise(json.loads(json.dumps(a)))
    assert a == b


def test_normalise_repairs_garbage():
    adv = model.normalise({"pages": [{"number": "x", "choices": [{"target": 5}] * 9}], "character": {"stats": 3}})
    assert len(adv["character"]["stats"]) == 3 and len(adv["character"]["meters"]) == 3
    assert len(adv["pages"][0]["choices"]) <= model.MAX_CHOICES


def test_legacy_game_over_becomes_rule():
    adv = model.default_adventure()
    m = adv["character"]["meters"][1]
    del m["rules"]          # files from before threshold rules had a game_over flag instead
    m["game_over"] = True
    out = model.normalise(adv)
    assert out["character"]["meters"][1]["rules"][0]["action"] == "end:death"


def test_check_finds_broken_links_and_orphans():
    adv = model.default_adventure()
    adv["pages"][0]["choices"][0]["target"] = "nope"
    orphan = model.new_page(77, "Lonely", "x")
    adv["pages"].append(orphan)
    msgs = " ".join(p.message for p in model.check(adv, lambda r: True))
    assert "77" in msgs
    assert any(p.level in ("error", "warning") and "link" in p.message.lower() for p in model.check(adv, lambda r: True))


def test_rule_conflict_warning():
    adv = model.default_adventure()
    m = adv["character"]["meters"][0]
    m["rules"] = [model.new_rule(0, "down", "end:death"), model.new_rule(0, "down", "end:defeat")]
    assert any("rule" in p.message.lower() for p in model.check(adv, lambda r: True))


def test_level_icon_fallback():
    m = {"icon": "base.jpg", "level_icons": {"0": "zero.jpg", "5": "five.jpg"}, "min": 0, "max": 10}
    assert model.level_icon(m, 0) == "zero.jpg"
    assert model.level_icon(m, 4) == "zero.jpg"
    assert model.level_icon(m, 9) == "five.jpg"
    m["level_icons"] = {"5": "five.jpg"}
    assert model.level_icon(m, 3) == "base.jpg"


def test_delete_page_clears_links_and_rules():
    adv = model.default_adventure()
    p2 = adv["pages"][1]
    adv["character"]["meters"][1]["rules"] = [model.new_rule(10, "up", p2["id"])]
    model.delete_page(adv, p2["id"])
    assert all(p2["id"] not in model.choice_targets(c) for p in adv["pages"] for c in p["choices"])
    assert adv["character"]["meters"][1]["rules"][0]["action"] == ""


def _links(adv):
    return sorted((p["id"], c["id"], tuple(model.choice_targets(c))) for p in adv["pages"] for c in p["choices"])


def test_renumber_keeps_links_and_updates_text(sample):
    adv = copy.deepcopy(sample.data)
    adv["pages"][0]["text"] += "\n\nOld hands know to turn to 7 here."
    hermit = model.page_by_number(adv, 7)["id"]
    before = _links(adv)
    model.remap_numbers(adv, {hermit: 99})
    assert "turn to 99" in adv["pages"][0]["text"]
    assert _links(adv) == before
    model.renumber(adv, "compact")
    assert sorted(p["number"] for p in adv["pages"]) == list(range(1, len(adv["pages"]) + 1))
    assert "turn to %d" % model.page_by_id(adv, hermit)["number"] in adv["pages"][0]["text"]
    assert _links(adv) == before


def test_renumber_swap_does_not_chain():
    adv = model.default_adventure()
    a, b = adv["pages"][0], adv["pages"][1]
    a["text"] = "turn to %d or section %d" % (a["number"], b["number"])
    na, nb = a["number"], b["number"]
    model.remap_numbers(adv, {a["id"]: nb, b["id"]: na})
    assert a["text"] == "turn to %d or section %d" % (nb, na)


def test_shuffle_keeps_start_first_and_victory_last():
    from bigadv import make_big
    adv = make_big(120)
    before = _links(adv)
    model.renumber(adv, "shuffle", seed=4)
    start = model.page_by_id(adv, adv["start_page"])
    assert start["number"] == 1
    vic = [p for p in adv["pages"] if p["ending"] == "victory"]
    assert all(p["number"] == len(adv["pages"]) for p in vic)
    assert len({p["number"] for p in adv["pages"]}) == len(adv["pages"])
    assert _links(adv) == before
    model.renumber(adv, "story")
    assert model.page_by_id(adv, adv["start_page"])["number"] == 1


def test_insert_page_after_shifts_numbers():
    adv = model.default_adventure()
    first = sorted(adv["pages"], key=lambda p: p["number"])[0]
    nums = {p["id"]: p["number"] for p in adv["pages"]}
    p = model.insert_page_after(adv, first["id"], model.new_page(0))
    assert p["number"] == first["number"] + 1
    for pid, n in nums.items():
        q = model.page_by_id(adv, pid)
        assert q["number"] == (n + 1 if n > first["number"] else n)
    assert len({q["number"] for q in adv["pages"]}) == len(adv["pages"])
