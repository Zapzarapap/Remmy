"""Rendert die Katalog- und Lebensraum-Vorschau für den Pet Mode (PIL)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from remmy.pet.catalog import ANIMAL_NAMES, ITEMS, BY_ID, KIND_NAMES  # noqa: E402
from remmy.pet.habitats import FLOOR, HABITATS, habitat_sprite  # noqa: E402
from remmy.pet.sprites import ANIMALS, COIN, validate  # noqa: E402

FONT = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
f_title = ImageFont.truetype(FONT.format("SemiBold"), 30)
f_h = ImageFont.truetype(FONT.format("SemiBold"), 19)
f_lbl = ImageFont.truetype(FONT.format("Medium"), 15)
f_small = ImageFont.truetype(FONT.format("Regular"), 13)
f_sec = ImageFont.truetype(FONT.format("SemiBold"), 14)


def img(sprite, scale=1):
    rows = sprite["rows"]
    h, w = len(rows), len(rows[0])
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch not in ". ":
                c = sprite["palette"][ch].lstrip("#")
                px[x, y] = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    return im.resize((w * scale, h * scale), Image.NEAREST) if scale != 1 else im


def scene(hid, animal, home=None, toy=None, deco=(), night=False, swim=False, scale=3):
    hs = habitat_sprite(hid, night)
    base = img(hs)
    water = HABITATS[hid][2]

    def place(item_id, x, y_bottom=FLOOR, in_water=False):
        it = img(BY_ID[item_id].art())
        base.alpha_composite(it, (x, y_bottom - it.height + (2 if in_water else 0)))
        return it.width

    for d in deco:
        did, x = d
        it = BY_ID[did]
        if it.slot == "hang":
            base.alpha_composite(img(it.art()), (x, 1))
        elif it.slot == "wall":
            base.alpha_composite(img(it.art()), (x, 18))
        elif it.slot == "water":
            place(did, x, FLOOR - 4, True)
        else:
            place(did, x, FLOOR - 6 if it.slot != "floor" else FLOOR + 3)
    if home:
        it = BY_ID[home]
        if it.slot == "water":
            place(home, water[0] + 6, FLOOR + 1, True)
        else:
            place(home, 4)
    if toy:
        it = BY_ID[toy]
        if it.slot == "hang":
            dd = ImageDraw.Draw(base)
            dd.rectangle((62, 0, 103, 1), fill=hs["palette"]["N"])
            dd.rectangle((96, 0, 103, 3), fill=hs["palette"]["k"])
            base.alpha_composite(img(it.art()), (70, 1))
        elif it.slot == "water":
            place(toy, 80, FLOOR - 2, True)
        else:
            place(toy, 74 if not water else 40)
    a = img(ANIMALS[animal][1])
    if swim and water:
        x = water[0] + 18
        crop = a.crop((0, 0, a.width, a.height - 7))
        base.alpha_composite(crop, (x, FLOOR - a.height + 7 + 2))
        d = ImageDraw.Draw(base)
        ripple = habitat_sprite(hid, night)["palette"]["i"]
        d.line((x + 2, FLOOR + 2, x + a.width - 3, FLOOR + 2), fill=ripple)
    else:
        base.alpha_composite(a, (44 if not water else 22, FLOOR - a.height + 1))
    out = base.resize((base.width * scale, base.height * scale), Image.NEAREST)
    mask = Image.new("L", out.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, out.width - 1, out.height - 1), radius=12, fill=255)
    res = Image.new("RGBA", out.size, (0, 0, 0, 0))
    res.paste(out, (0, 0), mask)
    return res


def page_habitats(path):
    S = 3
    W = 3 * (104 * S + 36) + 60
    sheet = Image.new("RGB", (W, 1500), "#ffffff")
    d = ImageDraw.Draw(sheet)
    d.text((48, 32), "Pet Mode · Lebensräume", fill="#1a1d23", font=f_title)
    d.text((48, 74), "Jedes Tier startet kostenlos in einem passenden Lebensraum. Otter und Schildkröte leben immer am Wasser. "
                     "Im Dunkelmodus ist es Nacht.", fill="#687080", font=f_lbl)
    scenes = [
        ("Sonnige Wiese · Start Hund & Katze", scene("meadow", "dog", "kennel", "ball", [("flowers", 74)])),
        ("Garten", scene("garden", "cat", "cat_tree", "yarn", [("gnome", 84), ("mushrooms", 58)])),
        ("Gemütliches Zimmer", scene("room", "cat", "cat_box", "toy_mouse", [("rug", 34), ("plant", 92), ("picture", 30)])),
        ("Wald · Start Vogel", scene("forest", "bird", "bird_nest", "swing", [("mushrooms", 84), ("lantern", 60)])),
        ("Teich · Start Otter & Schildkröte", scene("pond", "otter", "otter_den", None, [("reeds", 44), ("lilies", 84)], swim=True)),
        ("Bach mit Wasserfall", scene("creek", "turtle", "turtle_log", "pebbles", [("stones", 40)])),
        ("Strand", scene("beach", "otter", "otter_raft", "shell", [], swim=False)),
        ("Wald bei Nacht (Dunkelmodus)", scene("forest", "dog", "dog_tipi", "frisbee", [("lantern", 60), ("lights", 20)], night=True)),
        ("Teich bei Nacht", scene("pond", "turtle", "turtle_sun", None, [("lantern", 40), ("lilies", 70)], night=True, swim=True)),
    ]
    x0, y = 48, 120
    for i, (title, im) in enumerate(scenes):
        x = x0 + (i % 3) * (im.width + 36)
        if i and i % 3 == 0:
            y += im.height + 70
        d.text((x, y), title, fill="#1a1d23", font=f_h)
        sheet.paste(im, (x, y + 32), im)
    sheet = sheet.crop((0, 0, W, y + 32 + scenes[0][1].height + 50))
    sheet.save(path)


def page_items(path):
    W = 1560
    sheet = Image.new("RGB", (W, 3400), "#ffffff")
    d = ImageDraw.Draw(sheet)
    d.text((48, 32), "Pet Mode · Katalog", fill="#1a1d23", font=f_title)
    coin = img(COIN, 2)
    y = 96

    def cell(it, x, y, scale):
        im = img(it.art(), scale)
        box_h = 130
        sheet.paste(im, (x + (150 - im.width) // 2, y + box_h - im.height), im)
        d.text((x + 75, y + box_h + 10), it.name, fill="#1a1d23", font=f_lbl, anchor="mt")
        price = f"{it.price} Tokens" if it.price else "kostenlos"
        tw = d.textlength(price, font=f_small)
        cx = x + 75 - (tw + 22) / 2
        sheet.paste(coin, (int(cx), y + box_h + 33), coin)
        d.text((cx + 24, y + box_h + 31), price, fill="#687080", font=f_small)
        who = ", ".join(ANIMAL_NAMES[a] for a in it.animals) if len(it.animals) < 5 else "alle Tiere"
        d.text((x + 75, y + box_h + 52), who, fill="#9aa1ad", font=f_small, anchor="mt")

    # Rückzugsorte nach Tier
    d.text((48, y), "RÜCKZUGSORTE – DREI PRO TIER", fill="#687080", font=f_sec)
    y += 30
    for animal in ("dog", "cat", "bird", "turtle", "otter"):
        a = img(ANIMALS[animal][1], 4)
        sheet.paste(a, (48, y + 130 - a.height), a)
        d.text((48 + a.width // 2, y + 140), ANIMAL_NAMES[animal], fill="#1a1d23", font=f_h, anchor="mt")
        x = 220
        for it in [i for i in ITEMS if i.kind == "home" and animal in i.animals]:
            cell(it, x, y, 3 if it.art()["rows"].__len__() > 22 else 4)
            x += 190
        y += 215
    for kind, scale in (("toy", 5), ("snack", 6), ("deco", 4)):
        d.text((48, y), KIND_NAMES[kind].upper(), fill="#687080", font=f_sec)
        y += 30
        x = 48
        for it in [i for i in ITEMS if i.kind == kind]:
            s = scale
            rows = it.art()["rows"]
            while (len(rows[0]) * s > 150 or len(rows) * s > 130) and s > 1:
                s -= 1
            cell(it, x, y, s)
            x += 165
            if x > W - 180:
                x = 48
                y += 215
        if x != 48:
            y += 215
        y += 20
    sheet = sheet.crop((0, 0, W, y - 10))
    sheet.save(path)


if __name__ == "__main__":
    out = sys.argv[1]
    for it in ITEMS:
        if it.kind != "habitat":
            validate(it.art())
    page_habitats(os.path.join(out, "pet-lebensraeume.png"))
    page_items(os.path.join(out, "pet-katalog.png"))
    print("ok")
