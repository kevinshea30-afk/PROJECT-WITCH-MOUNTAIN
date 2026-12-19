import random

from witchmountain import engine, model


def _state(adv, seed=1):
    st = engine.GameState(adv, random.Random(seed))
    st.start()
    return st


def test_effects_clamp(sample):
    st = _state(sample.data)
    st.apply_effects({"stats": {"stat1": 50}, "meters": {"meter3": -50}, "gold": -999, "gain": [], "lose": []})
    assert st.stats["stat1"] == 10 and st.meters["meter3"] == 0 and st.gold == 0


def test_stamina_zero_goes_to_death(sample):
    st = _state(sample.data)
    changes = st.apply_effects({"stats": {}, "meters": {"meter1": -20}, "gold": 0, "gain": [], "lose": []})
    st._check_rules(changes)
    assert st.status == "ended" and st.ending == "death"


def test_magic_ten_goes_to_secret(sample):
    st = _state(sample.data)
    changes = st.apply_effects({"stats": {}, "meters": {"meter2": 20}, "gold": 0, "gain": [], "lose": []})
    fired = st._check_rules(changes)
    assert st.ending == "secret"
    assert fired is not None
    pops = engine.meter_popups(sample.data, changes)
    assert any(ev == "max" for _m, ev, _p in pops)


def test_first_matching_rule_wins():
    adv = model.default_adventure()
    m = adv["character"]["meters"][0]
    m["rules"] = [model.new_rule(0, "down", "end:defeat"), model.new_rule(0, "down", "end:death")]
    st = _state(adv)
    st._check_rules(st.apply_effects({"stats": {}, "meters": {"meter1": -99}, "gold": 0, "gain": [], "lose": []}))
    assert st.ending == "defeat"


def test_rule_can_jump_to_page():
    adv = model.default_adventure()
    target = adv["pages"][1]["id"]
    adv["character"]["meters"][2]["rules"] = [model.new_rule(0, "down", target)]
    st = _state(adv)
    st._check_rules(st.apply_effects({"stats": {}, "meters": {"meter3": -99}, "gold": 0, "gain": [], "lose": []}))
    assert st.status == "playing" and st.page == target


def test_locked_choice_reason(sample):
    st = _state(sample.data)
    st.page = "s2"
    vis = st.visible_choices()
    rope = [v for v in vis if "Rope" in v[1]["text"]][0]
    assert rope[2] is False and "Rope" in rope[3]


def test_item_use_hidden_until_held_and_consumed(sample):
    st = _state(sample.data)
    st.page = "s8"
    assert not any(c.get("use_item") == "scroll" for _i, c, _o, _w in st.visible_choices())
    st.items.append("scroll")
    idx = [i for i, c, ok, _w in st.visible_choices() if c.get("use_item") == "scroll"][0]
    st.choose(idx)
    assert "scroll" not in st.items and st.page == "s10"


def test_stackable_items(sample):
    st = _state(sample.data)
    assert st.item_count("draught") == 1
    st.page = "s4"
    st._arrive("s4")
    assert st.item_count("draught") == 2


def test_dice_test_uses_given_dice(sample):
    st = _state(sample.data)
    st.page = "s2"
    out = st.choose(0, dice=[1, 1])
    assert out["test"]["success"] is True and st.page == "s4"
    st2 = _state(sample.data)
    st2.page = "s2"
    out = st2.choose(0, dice=[6, 6])
    assert out["test"]["success"] is False and st2.page == "s5"


def test_ending_link_choice(sample):
    st = _state(sample.data)
    idx = [i for i, c, ok, _ in st.visible_choices() if c["target"] == "end:defeat"][0]
    st.choose(idx)
    assert st.status == "ended" and st.ending == "defeat"


def test_save_round_trip_mid_game(sample):
    st = _state(sample.data, 3)
    st.choose(1)
    data = st.to_save()
    st2 = engine.GameState.from_save(sample.data, data)
    assert (st2.page, st2.items, st2.gold, st2.meters) == (st.page, st.items, st.gold, st.meters)


def test_all_endings_reachable_by_random_play(sample):
    found = set()
    for seed in range(200):
        st = _state(sample.data, seed)
        rnd = random.Random(seed)
        for _ in range(100):
            if st.status != "playing":
                found.add(st.ending)
                break
            p = st.current_page()
            if p["ending"] != "none":
                found.add(p["ending"])
                break
            opts = [i for i, _c, ok, _w in st.visible_choices() if ok]
            st.choose(rnd.choice(opts))
    assert found >= {"victory", "defeat", "death", "secret"}
