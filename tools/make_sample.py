#!/usr/bin/env python3
"""Build the bundled sample adventure 'Beneath Witch Mountain' and the generic placeholder cover.

Run from the project root:  QT_QPA_PLATFORM=offscreen python3 tools/make_sample.py
Writes src/witchmountain/data/adventures/beneath-witch-mountain.wmadv and data/cover-placeholder.jpg
"""
import os
import random
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt5.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from witchmountain import art, bundle, model, theme  # noqa: E402

DATA = os.path.join(ROOT, "src", "witchmountain", "data")
SAMPLE_ID = "beneath-witch-mountain-0001"


def sample_cover(title: str, author: str) -> QImage:
    """A dedicated 2:3 cover: the witch's tower on a moonlit peak, framed 1980s-style."""
    w, h = 600, 900
    rnd = random.Random("bwm-cover")
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(art.SEPIA)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    art._paper(p, w, h, rnd)
    ink = art.INK
    accent = QColor("#7b1e1e")
    frame = QRectF(18, 18, w - 36, h - 36)
    inner = frame.adjusted(14, 14, -14, -14)
    # title block
    p.setPen(ink)
    p.setFont(theme.font(theme.BODY_SC, 13))
    p.drawText(QRectF(inner.left(), inner.top() + 2, inner.width(), 22), Qt.AlignCenter, "An Adventure Gamebook")
    f = theme.font(theme.BLACKLETTER, 50)
    tr = QRectF(inner.left() + 12, inner.top() + 26, inner.width() - 24, 150)
    while QFontMetricsF(f).boundingRect(tr, Qt.TextWordWrap | Qt.AlignCenter, title).height() > tr.height():
        f.setPointSizeF(f.pointSizeF() - 1)
    p.setFont(f)
    p.setPen(accent)
    p.drawText(tr, Qt.AlignCenter | Qt.TextWordWrap, title)
    # art window
    ar = QRectF(inner.left() + 10, inner.top() + 190, inner.width() - 20, 560)
    p.save()
    clip = QPainterPath()
    clip.addRect(ar)
    p.setClipPath(clip)
    sky = QPainterPath()
    sky.addRect(ar)
    art._hatch(p, sky, ar, rnd, spacing=5.0, angle=-20, width=0.8, alpha=150)
    # moon
    mc = QPointF(ar.left() + ar.width() * 0.72, ar.top() + 120)
    moon = QPainterPath()
    moon.addEllipse(mc, 70, 70)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(246, 236, 208))
    p.drawPath(moon)
    p.setPen(QPen(ink, 2))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(mc, 70, 70)
    # the witch on her broom across the moon
    p.setPen(QPen(ink, 3.2, Qt.SolidLine, Qt.RoundCap))
    bx, by = mc.x() - 52, mc.y() + 18
    p.drawLine(QPointF(bx, by + 10), QPointF(bx + 104, by - 14))
    for k in range(7):
        p.drawLine(QPointF(bx + 4, by + 9), QPointF(bx - 18, by + 2 + k * 4))
    body = QPolygonF([QPointF(bx + 40, by - 2), QPointF(bx + 58, by - 40), QPointF(bx + 70, by - 8)])
    p.setBrush(ink)
    p.drawPolygon(body)
    hat = QPolygonF([QPointF(bx + 48, by - 44), QPointF(bx + 72, by - 46), QPointF(bx + 66, by - 78)])
    p.drawPolygon(hat)
    p.drawEllipse(QPointF(bx + 60, by - 44), 7, 7)
    # mountain
    base = ar.bottom()
    px = ar.left() + ar.width() * 0.40
    top = ar.top() + 170
    pts = [(ar.left() - 10, base), (ar.left() + 40, base - 160), (px - 110, base - 250), (px - 40, top + 70),
           (px - 18, top + 10), (px + 26, top + 8), (px + 60, top + 90), (px + 140, base - 260),
           (ar.right() - 30, base - 140), (ar.right() + 10, base)]
    mp = QPainterPath()
    mp.addPolygon(QPolygonF([QPointF(a, b) for a, b in pts]))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(236, 222, 188))
    p.drawPath(mp)
    art._hatch(p, mp, ar, rnd, spacing=4.5, angle=50, width=0.9, alpha=180)
    right = QPainterPath()
    right.addPolygon(QPolygonF([QPointF(px + 4, top + 8)] + [QPointF(a, b) for a, b in pts[6:]]))
    art._hatch(p, right, ar, rnd, spacing=4.0, angle=-40, width=0.9, alpha=200)
    p.setPen(QPen(ink, 2.2))
    p.setBrush(Qt.NoBrush)
    p.drawPath(art._wobble_path(pts, rnd, 1.6))
    # the tower on the summit
    tx, tw = px - 14, 36
    tower = QRectF(tx, top - 120, tw, 132)
    p.setBrush(QColor(60, 40, 22))
    p.setPen(QPen(ink, 2))
    p.drawRect(tower)
    roof = QPolygonF([QPointF(tx - 10, top - 120), QPointF(tx + tw + 10, top - 120), QPointF(tx + tw / 2, top - 190)])
    p.drawPolygon(roof)
    p.setBrush(QColor(240, 190, 70))
    p.setPen(Qt.NoPen)
    p.drawRect(QRectF(tx + 12, top - 96, 12, 18))
    glow = QColor(240, 190, 70, 60)
    p.setBrush(glow)
    p.drawEllipse(QPointF(tx + 18, top - 87), 26, 26)
    # winding path and a small hero at the foot
    p.setPen(QPen(ink, 1.6, Qt.DashLine))
    path = QPainterPath(QPointF(ar.left() + 120, base - 10))
    path.cubicTo(QPointF(ar.left() + 280, base - 60), QPointF(ar.left() + 80, base - 140), QPointF(px - 60, base - 200))
    path.cubicTo(QPointF(px + 60, base - 260), QPointF(px - 60, top + 120), QPointF(px, top + 14))
    p.drawPath(path)
    p.setPen(QPen(ink, 3, Qt.SolidLine, Qt.RoundCap))
    hx, hy = ar.left() + 112, base - 14
    p.drawLine(QPointF(hx, hy), QPointF(hx, hy - 30))
    p.drawLine(QPointF(hx, hy - 30), QPointF(hx - 8, hy))
    p.drawEllipse(QPointF(hx, hy - 36), 5, 5)
    p.drawLine(QPointF(hx + 2, hy - 24), QPointF(hx + 14, hy - 44))
    # bats
    for k in range(5):
        cx, cy = ar.left() + rnd.uniform(40, ar.width() * 0.5), ar.top() + rnd.uniform(40, 220)
        s = rnd.uniform(7, 12)
        p.setPen(QPen(ink, 1.8))
        bp = QPainterPath(QPointF(cx - s, cy))
        bp.quadTo(QPointF(cx - s / 2, cy - s / 2), QPointF(cx, cy))
        bp.quadTo(QPointF(cx + s / 2, cy - s / 2), QPointF(cx + s, cy))
        p.drawPath(bp)
    p.restore()
    theme.ink_frame(p, ar, ink, True, 2.6)
    # author band
    ab = QRectF(inner.left(), ar.bottom() + 12, inner.width(), inner.bottom() - ar.bottom() - 14)
    p.setPen(QPen(ink, 1.4))
    p.drawLine(QPointF(ab.left() + 30, ab.top() + 4), QPointF(ab.right() - 30, ab.top() + 4))
    p.setFont(theme.font(theme.BODY_SC, 20))
    p.setPen(ink)
    p.drawText(ab, Qt.AlignCenter, author)
    theme.ink_frame(p, frame, ink, True, 3.0)
    p.end()
    return img


def add_sound(adv, name: str) -> str:
    rel = "sounds/" + name
    shutil.copyfile(os.path.join(DATA, "sounds", name), os.path.join(adv.workdir, rel))
    return rel


def main():
    app = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
    theme.load_fonts()
    adv = bundle.Adventure.new("Beneath Witch Mountain")
    d = adv.data
    d["meta"].update({"id": SAMPLE_ID, "author": "Kevin Shea", "version": "1.0",
                      "description": "For three winters the lamps of Stonebridge have guttered and died, and every child "
                                     "knows why: the Witch of the Mountain is drinking the light. YOU have sworn to climb "
                                     "her mountain, find her tower and end her spell. A short sample adventure that shows "
                                     "off every feature: tests of Skill, items you can use, locked choices, meters with "
                                     "sounds and pop-ups, threshold rules and all four endings."})
    d["theme"].update({"accent": "#7b1e1e", "heading_font": "blackletter"})
    d["rules"].update({"gold_enabled": True, "gold_name": "Gold Pieces", "gold_start": 5, "items_label": "Equipment",
                       "test_label": "Test your {stat}"})
    ch = d["character"]
    ch["name"] = "Wren of Stonebridge"
    ch["bio"] = ("A lamplighter's apprentice with quick hands and a stubborn heart. Wren knows the old mine roads "
                 "and a few words of hedge-magic, and has never once turned back.")
    for s, (name, val) in zip(ch["stats"], (("Skill", 7), ("Wits", 6), ("Charisma", 5))):
        s["name"], s["value"] = name, val
    st_m, mg_m, lk_m = ch["meters"]
    st_m.update({"name": "Stamina", "start": 8})
    mg_m.update({"name": "Magic", "start": 3})
    lk_m.update({"name": "Luck", "start": 6})
    snd = {n: add_sound(adv, n + ".wav") for n in ("chime", "fanfare", "defeat-sting", "mystical-chime", "power-up",
                                                  "hurt-thud", "death-toll", "coins", "magic-drain")}
    d["rules"]["pickup_sound"] = snd["chime"]

    # items
    def item(iid, name, desc, stackable=False, sound=""):
        it = model.new_item(name, desc, "", stackable, sound, iid)
        d["items"].append(it)
        return iid
    LANTERN = item("lantern", "Lantern", "A brass lamplighter's lantern. Its flame never quite goes out.")
    DAGGER = item("dagger", "Silver Dagger", "Your grandmother's dagger. Witches are said to fear silver.")
    ROPE = item("rope", "Rope", "Thirty feet of good hemp rope, found in the old mine.")
    DRAUGHT = item("draught", "Healing Draught", "A stoppered phial of red cordial. Drinking one restores 4 Stamina.",
                   True)
    KEY = item("key", "Witch's Key", "A black iron key, cold as a grave. It hums when held near the tower.")
    ROOT = item("mandrake", "Mandrake Root", "A twisted root shaped like a little man. Hermits and witches prize it.")
    SCROLL = item("scroll", "Scroll of Warding", "A vellum scroll inked with a warding charm. Read aloud, it breaks "
                                                  "one witch's seal \u2014 and then crumbles to dust.", False, snd["mystical-chime"])
    ch["starting_items"] = [LANTERN, DAGGER, DRAUGHT]

    # pages
    d["pages"] = []

    def page(num, title, text, ending="none"):
        p = model.new_page(num, title, text, ending)
        p["id"] = "s%d" % num
        d["pages"].append(p)
        return p

    def go(p, text, target, **kw):
        c = model.new_choice(text, target)
        for k, v in kw.items():
            if k == "effects":
                c["effects"].update(v)
            else:
                c[k] = v
        p["choices"].append(c)
        return c

    def test(p, text, attr, success, failure, modifier=0):
        c = model.new_choice(text, "")
        c["kind"] = "test"
        c["test"].update({"attr": attr, "modifier": modifier, "success": success, "failure": failure})
        p["choices"].append(c)
        return c

    def req(kind, key, value=1, op=">="):
        return model.new_requirement(kind, key, op, value)

    p1 = page(1, "The Foot of the Mountain",
              "The last cart from Stonebridge leaves you where the road gives up. Above you Witch Mountain shoulders into "
              "the clouds, and at its summit a single window burns green.\n\n"
              "Two ways lead up. To your left, a goat path zig-zags across the cliff face. To your right, the timbered "
              "mouth of the old silver mine breathes cold air at you. Behind you, the road home.")
    p2 = page(2, "The Goat Path",
              "The path narrows to a ledge no wider than your boot. Pebbles skitter away beneath you and fall for a long, "
              "long time before you hear them land. Halfway across, the ledge has crumbled away completely; a gap of "
              "six feet yawns between you and the far side.")
    p3 = page(3, "The Old Mine",
              "Your lantern pushes back the dark. Rusted rails run into the mountain, and a rotten ladder climbs a shaft "
              "toward a grey smudge of daylight far above. In a miner's abandoned locker you find a coil of good rope and "
              "a handful of coins.")
    p3["effects"].update({"gain": [ROPE], "gold": 3})
    p4 = page(4, "The Ledge of Bones",
              "You haul yourself onto a broad shelf of rock littered with the bones of goats and worse. Tucked inside a "
              "cracked skull is a stoppered red phial \u2014 a healing draught, left by some luckier traveller.\n\n"
              "Smoke curls from a cave mouth to the north. Eastward, a rope bridge sways across a chasm toward the "
              "summit.")
    p4["effects"].update({"gain": [DRAUGHT]})
    p5 = page(5, "A Bad Fall",
              "Your foot finds nothing. You tumble, crash against a thorn bush and slide to a halt on scree, bruised and "
              "bleeding. You lose 3 Stamina.")
    p5["effects"]["meters"] = {"meter1": -3}
    p6 = page(6, "The Flooded Gallery",
              "The rails end in black water. The gallery ahead is flooded to the roof; you will have to swim beneath the "
              "rock and hope it opens out. The cold bites at once (you lose 1 Stamina). Floating in the shallows is a "
              "twisted root shaped like a little man \u2014 a mandrake. You tuck it into your pack.")
    p6["effects"].update({"meters": {"meter1": -1}, "gain": [ROOT]})
    p7 = page(7, "The Hermit's Cave",
              "A hunched hermit sits by a smoky fire, stirring a pot of something that smells of mushrooms. \u201cGoing "
              "up to see Her, are you?\u201d he cackles. \u201cYou'll need a Scroll of Warding for Her gate. I have one. "
              "Four gold pieces \u2014 or something better.\u201d His eyes flick hungrily to your pack.")
    p8 = page(8, "The Witch's Gate",
              "The rope bridge delivers you to a wall of black stone. The only door is an iron gate sealed with a glowing "
              "green sigil. Beyond it you can see a stair winding up toward the tower. The air crackles; something "
              "behind the gate is listening.")
    p9 = page(9, "The Hermit's Blessing",
              "The hermit presses the scroll into your hands and blows a puff of sweet smoke into your face. Your "
              "fingertips tingle with borrowed power. \u201cRead it at the gate, not before,\u201d he warns. You gain 2 "
              "Magic.")
    p9["effects"]["meters"] = {"meter2": 2}
    p10 = page(10, "The Hall of Wards",
               "Inside the gate is a round hall hung with drying herbs and bones. A black iron key lies on a lectern \u2014 "
               "you pocket it. In the centre of the hall a great cauldron bubbles with liquid starlight, and the power "
               "in the room makes your hair stand on end. You gain 1 Magic.")
    p10["effects"].update({"gain": [KEY], "meters": {"meter2": 1}})
    p11 = page(11, "The Witch's Tower",
               "At the top of the stair is a round chamber with a green fire. The Witch turns from her window, tall and "
               "thin as a winter tree, and smiles with too many teeth. \u201cA lamplighter,\u201d she says. \u201cHow "
               "fitting. Your little light will last me a week.\u201d")
    p12 = page(12, "The Witch's Wrath",
               "Green fire lashes out and hurls you against the wall. You lose 4 Stamina. Through the smoke you hear her "
               "laughing.")
    p12["effects"]["meters"] = {"meter1": -4}
    p13 = page(13, "The Cauldron's Glow",
               "You cup your hands and drink. Starlight floods through you, burning cold and bright. You gain 4 Magic. If "
               "you can hold this much power, the mountain itself might listen to you\u2026")
    p13["effects"]["meters"] = {"meter2": 4}
    p14 = page(14, "The Lamps of Stonebridge",
               "The silver blade finds its mark. The Witch shrieks, unravels into a whirl of ash and green sparks, and is "
               "gone. One by one, in the valley far below, the lamps of Stonebridge flare back to life.\n\n"
               "You walk home at dawn, and no one in Stonebridge ever lets you pay for a drink again.", "victory")

    go(p1, "If you wish to take the goat path up the cliff", "s2")
    go(p1, "If you would rather explore the old mine", "s3")
    go(p1, "If you decide the Witch is someone else's problem and go home", "end:defeat")
    test(p2, "If you wish to leap the gap", "stat1", "s4", "s5")
    go(p2, "If you have a Rope, you may lasso a rock spur and swing across", "s4", requires=[req("item", ROPE)])
    go(p2, "If you would rather climb back down and try the mine", "s3")
    go(p3, "If you wish to climb the shaft, using your rope as a safety line", "s4", requires=[req("item", ROPE)])
    go(p3, "If you would rather follow the rails deeper into the mountain", "s6")
    go(p3, "If you wish to go back outside", "s1")
    go(p4, "If you wish to visit the smoky cave", "s7")
    test(p4, "If you dare to cross the swaying rope bridge", "stat1", "s8", "s5", modifier=1)
    go(p5, "If you would rather drink a Healing Draught before going on", "s4", use_item=DRAUGHT, consume=True,
       effects={"meters": {"meter1": 4}})
    go(p5, "If you wish to limp on as you are", "s4")
    test(p6, "If you wish to swim through the flooded tunnel", "stat1", "s8", "s5")
    go(p6, "If you would rather turn back", "s3")
    go(p7, "If you wish to pay the hermit 4 Gold Pieces for the scroll", "s9", requires=[req("gold", "", 4)],
       effects={"gold": -4, "gain": [SCROLL]})
    go(p7, "If you would rather sweet-talk the hermit into giving it to you", "s9", requires=[req("stat", "stat3", 7)],
       effects={"gain": [SCROLL]})
    go(p7, "If you wish to trade him your Mandrake Root", "s9", use_item=ROOT, consume=True,
       effects={"gain": [SCROLL], "meters": {"meter2": 2}})
    go(p7, "If you would rather leave and cross the rope bridge", "s8")
    go(p8, "If you wish to read the Scroll of Warding aloud", "s10", use_item=SCROLL, consume=True,
       effects={"meters": {"meter2": 3}})
    test(p8, "If you wish to climb the wall beside the gate", "stat1", "s10", "s12", modifier=-1)
    go(p8, "If you would rather hammer on the gate and demand to be let in", "s12")
    go(p8, "If you lose your nerve and flee down the mountain", "end:defeat")
    go(p9, "If you wish to cross the rope bridge to the Witch's gate", "s8")
    go(p9, "If you would rather rest by his fire for an hour first", "s8", effects={"meters": {"meter1": 2}})
    go(p10, "If you dare to drink from the cauldron", "s13")
    go(p10, "If you wish to unlock the tower stair with the Witch's Key", "s11", requires=[req("item", KEY)])
    test(p11, "If you wish to strike with your Silver Dagger", "stat1", "s14", "s12", modifier=1).update(
        {"requires": [req("item", DAGGER)]})
    go(p11, "If you have a Mandrake Root, you may hurl it into her green fire", "s14", use_item=ROOT, consume=True)
    test(p11, "If you have no blade, you may wrestle her bare-handed", "stat1", "s14", "s12", modifier=-3)
    go(p11, "If you would rather talk your way out of this", "end:defeat", requires=[req("stat", "stat3", 6)])
    go(p12, "If you wish to drink a Healing Draught", "s11", use_item=DRAUGHT, consume=True,
       effects={"meters": {"meter1": 4}})
    go(p12, "If you wish to stagger to your feet and face her again", "s11")
    go(p13, "If the power fades, you climb on up the stair", "s11")
    go(p13, "If you would rather drink again, deeper this time", "s13", requires=[req("meter", "meter1", 3)],
       effects={"meters": {"meter1": -2}})
    d["start_page"] = "s1"
    for k, p in enumerate(d["pages"]):
        p["map"] = None

    # endings
    ends = {e["id"]: e for e in d["endings"]}
    ends["victory"].update({"name": "Victory", "title": "The Lamps Burn Again", "sound": snd["fanfare"], "anim": "rise",
                            "text": "The Witch of the Mountain is gone, and Stonebridge has its light back. Songs will be "
                                    "sung about Wren the Lamplighter for a hundred winters."})
    ends["defeat"].update({"name": "Defeat", "title": "The Long Road Home", "sound": snd["defeat-sting"], "anim": "dim",
                           "text": "You live \u2014 but the lamps of Stonebridge keep dying, one by one, and every night "
                                   "the green window on the mountain burns a little brighter."})
    ends["death"].update({"name": "Death", "title": "Your Adventure Ends Here", "sound": snd["death-toll"],
                          "anim": "shake_red",
                          "text": "Your strength gives out on the cold slopes of Witch Mountain. Somewhere above you, "
                                  "someone is laughing."})
    ends["secret"].update({"name": "Secret Ending", "title": "The Mountain Remembers", "sound": snd["mystical-chime"],
                           "anim": "shimmer",
                           "text": "Magic fills you to the brim, and the mountain itself wakes and listens. You do not "
                                   "defeat the Witch \u2014 you replace her. The green window turns gold, and the lamps "
                                   "of Stonebridge burn brighter than they ever have."})

    # meter rules, sounds, popups, icons
    st_m["rules"] = [model.new_rule(0, "down", "end:death", True, "")]
    mg_m["rules"] = [model.new_rule(10, "up", "end:secret", True, "")]
    lk_m["rules"] = []
    st_m["sounds"] = [{"event": "decrease", "value": 0, "file": snd["hurt-thud"]},
                      {"event": "increase", "value": 0, "file": snd["chime"]},
                      {"event": "fall_to", "value": 3, "file": snd["magic-drain"]}]
    mg_m["sounds"] = [{"event": "increase", "value": 0, "file": snd["mystical-chime"]},
                      {"event": "rise_to", "value": 8, "file": snd["coins"]},
                      {"event": "max", "value": 0, "file": snd["power-up"]}]
    shapes = {"meter1": ("heart", "#a62626"), "meter2": ("bottle", "#2f5fa8"), "meter3": ("star", "#b08a1e")}
    for m in ch["meters"]:
        shape, col = shapes[m["id"]]
        m["icon"] = art._write(adv, "icon-" + m["name"], art.level_vessel(shape, m["max"], m["min"], m["max"], col,
                                                                            m["name"]), 90)
        m["level_icons"] = art.meter_level_placeholders(adv, m, shape, col, step=1)
    st_m["popups"]["min"].update({"enabled": True, "caption": "Your strength is spent\u2026", "anim": "shake",
                                  "duration_ms": 2400, "sound": snd["hurt-thud"],
                                  "image": art.popup_placeholder(adv, st_m, "min", "heart", "#a62626")})
    st_m["popups"]["max"].update({"enabled": True, "caption": "Fully healed!", "anim": "pulse", "duration_ms": 1600,
                                  "sound": snd["chime"],
                                  "image": art.popup_placeholder(adv, st_m, "max", "heart", "#a62626")})
    mg_m["popups"]["max"].update({"enabled": True, "caption": "The mountain is listening\u2026", "anim": "spin",
                                  "duration_ms": 2600, "sound": snd["power-up"],
                                  "image": art.popup_placeholder(adv, mg_m, "max", "bottle", "#2f5fa8")})
    mg_m["popups"]["min"].update({"enabled": False, "anim": "wobble",
                                  "image": art.popup_placeholder(adv, mg_m, "min", "bottle", "#2f5fa8")})
    # cover + everything else
    d["meta"]["cover"] = art._write(adv, "cover", sample_cover(d["meta"]["title"], d["meta"]["author"]), 90)
    for p in d["pages"]:
        p["image"] = art.page_placeholder(adv, p, own=True)
    art.ensure_placeholders(adv, level_icons=False)
    d.update(model.normalise(d))
    probs = model.check(d, adv.file_exists)
    for p in probs:
        print("  ", p.level, p.message)
    errs = [p for p in probs if p.level == "error"]
    if errs:
        raise SystemExit("sample has errors")
    out_dir = os.path.join(DATA, "adventures")
    os.makedirs(out_dir, exist_ok=True)
    out = adv.save(os.path.join(out_dir, "beneath-witch-mountain.wmadv"))
    print("wrote", out, os.path.getsize(out), "bytes,", len(d["pages"]), "sections")
    # the generic placeholder cover, for documentation and as a template for authors
    with open(os.path.join(DATA, "cover-placeholder.jpg"), "wb") as f:
        f.write(art.to_jpg(art.placeholder("cover", "Your Title Here", "", seed="cover", author="Author's Name"), 90))
    adv.close()


if __name__ == "__main__":
    main()
