"""Generate a large adventure (hundreds of linked sections) for scale tests."""
import random

from witchmountain import model


def make_big(n: int = 420, seed: int = 7) -> dict:
    rnd = random.Random(seed)
    adv = model.default_adventure("The Endless Labyrinth")
    adv["pages"] = []
    for i in range(1, n + 1):
        p = model.new_page(i, "Room %d" % i, ("A long stone corridor. " * rnd.randint(5, 60)).strip()
                           + "\n\nIf you remember section %d, you may turn to %d." % (max(1, i - 1), max(1, i - 1)))
        adv["pages"].append(p)
    ids = [p["id"] for p in adv["pages"]]
    for i, p in enumerate(adv["pages"]):
        if i == n - 1:
            p["ending"] = "victory"
            continue
        k = rnd.randint(2, 4)
        targets = {ids[i + 1]} | {rnd.choice(ids) for _ in range(k - 1)}
        for t in list(targets)[:4]:
            c = model.new_choice("If you wish to take passage %s" % t[-3:], t)
            p["choices"].append(c)
        if len(p["choices"]) < 2:
            p["choices"].append(model.new_choice("If you wish to go back to the start", ids[0]))
        if i % 9 == 0:
            p["effects"]["meters"] = {"meter1": -1}
        if i % 13 == 0:
            c = model.new_choice("If you wish to give up", "end:defeat")
            if len(p["choices"]) < 4:
                p["choices"].append(c)
    adv["start_page"] = ids[0]
    return model.normalise(adv)
