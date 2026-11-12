"""Katalog: Tiere, Lebensräume, Rückzugsorte, Spielzeug, Snacks und Deko."""

from __future__ import annotations

from dataclasses import dataclass

from . import art
from .sprites import BALL, BONE, CAT_TREE, FISH, KENNEL, PLANT

ALL = ("dog", "cat", "bird", "turtle", "otter")
LAND = ("dog", "cat", "bird")
WATER = ("otter", "turtle")

ANIMAL_NAMES = {"dog": "Hund", "cat": "Katze", "bird": "Vogel", "turtle": "Schildkröte", "otter": "Otter"}

# Start-Lebensraum (kostenlos)
START_HABITAT = {"dog": "meadow", "cat": "meadow", "bird": "forest", "turtle": "pond", "otter": "pond"}


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    kind: str            # habitat | home | toy | snack | deco
    price: int
    animals: tuple       # für welche Tiere
    sprite: object = None   # Funktion oder Sprite-Dict
    slot: str = ""       # ground | water | wall | hang | floor
    note: str = ""

    def art(self) -> dict:
        return self.sprite() if callable(self.sprite) else self.sprite


H = "habitat"
ITEMS: list[Item] = [
    # --------------------------------------------------------- Lebensräume
    Item("meadow", "Sonnige Wiese", H, 200, LAND, note="Start für Hund und Katze"),
    Item("forest", "Wald", H, 300, LAND, note="Start für den Vogel"),
    Item("garden", "Garten", H, 250, LAND),
    Item("room", "Gemütliches Zimmer", H, 350, LAND),
    Item("pond", "Teich", H, 300, ALL, note="Start für Otter und Schildkröte"),
    Item("creek", "Bach mit Wasserfall", H, 350, ALL),
    Item("beach", "Strand", H, 450, ALL),

    # --------------------------------------------------- Rückzugsorte
    Item("kennel", "Hundehütte", "home", 180, ("dog",), KENNEL),
    Item("dog_basket", "Hundekorb", "home", 120, ("dog",), art.dog_basket),
    Item("dog_tipi", "Tipi-Zelt", "home", 240, ("dog",), art.dog_tipi),
    Item("cat_tree", "Katzenbaum", "home", 220, ("cat",), CAT_TREE),
    Item("cat_cave", "Kuschelhöhle", "home", 150, ("cat",), art.cat_cave),
    Item("cat_box", "Pappkarton", "home", 40, ("cat",), art.cat_box, note="Das Lieblingsding jeder Katze"),
    Item("bird_house", "Vogelhaus", "home", 160, ("bird",), art.bird_house),
    Item("bird_cage", "Offener Käfig", "home", 200, ("bird",), art.bird_cage),
    Item("bird_nest", "Nest im Baumstumpf", "home", 120, ("bird",), art.bird_nest),
    Item("turtle_cave", "Steinhöhle", "home", 160, ("turtle",), art.turtle_stone_cave),
    Item("turtle_log", "Hohler Baumstamm", "home", 130, ("turtle",), art.turtle_log),
    Item("turtle_sun", "Sonnenplatz mit Wärmelampe", "home", 200, ("turtle",), art.turtle_sunspot),
    Item("otter_den", "Uferbau", "home", 180, ("otter",), art.otter_den),
    Item("otter_raft", "Treibholz-Floß", "home", 140, ("otter",), art.otter_raft, slot="water"),
    Item("otter_rocks", "Steinhaufen", "home", 110, ("otter",), art.otter_rocks),

    # -------------------------------------------------------- Spielzeug
    Item("ball", "Ball", "toy", 40, ("dog", "cat", "otter"), BALL),
    Item("frisbee", "Frisbee", "toy", 60, ("dog",), art.toy_frisbee),
    Item("rope", "Tau-Spielzeug", "toy", 50, ("dog",), art.toy_rope),
    Item("duck", "Quietscheente", "toy", 70, ("dog", "otter"), art.toy_duck),
    Item("yarn", "Wollknäuel", "toy", 40, ("cat",), art.toy_yarn),
    Item("feather", "Federangel", "toy", 70, ("cat",), art.toy_feather),
    Item("toy_mouse", "Spielmaus", "toy", 50, ("cat",), art.toy_mouse),
    Item("swing", "Schaukel", "toy", 60, ("bird",), art.toy_swing, slot="hang"),
    Item("bell", "Glöckchen", "toy", 50, ("bird",), art.toy_bell, slot="hang"),
    Item("mirror", "Spiegel", "toy", 70, ("bird",), art.toy_mirror),
    Item("ramp", "Holzrampe", "toy", 70, ("turtle",), art.toy_ramp),
    Item("lilypad_toy", "Seerosenblatt", "toy", 50, ("turtle", "otter"), art.deco_lilies, slot="water"),
    Item("pebbles", "Kieselsteine", "toy", 50, ("otter", "turtle"), art.toy_pebbles, note="Otter jonglieren gern"),
    Item("shell", "Muschel", "toy", 60, ("otter", "turtle"), art.toy_shell),
    Item("slide", "Wasserrutsche", "toy", 160, ("otter",), art.toy_slide),

    # ----------------------------------------------------------- Snacks
    Item("bone", "Knochen", "snack", 10, ("dog",), BONE),
    Item("treat", "Leckerli", "snack", 6, ("dog", "cat"), art.snack_treat),
    Item("fish", "Fischsnack", "snack", 10, ("cat", "otter"), FISH),
    Item("milk", "Schälchen Milch", "snack", 8, ("cat",), art.snack_milk),
    Item("seeds", "Körner", "snack", 6, ("bird",), art.snack_seeds),
    Item("berries", "Beeren", "snack", 10, ("bird", "turtle"), art.snack_berries),
    Item("salad", "Salatblatt", "snack", 6, ("turtle",), art.snack_salad),
    Item("strawberry", "Erdbeere", "snack", 10, ("turtle", "bird"), art.snack_strawberry),
    Item("crab", "Krebs", "snack", 12, ("otter",), art.snack_crab),

    # ------------------------------------------------------------- Deko
    Item("plant", "Topfpflanze", "deco", 30, ALL, PLANT),
    Item("flowers", "Blumenbeet", "deco", 40, ALL, art.deco_flowers),
    Item("mushrooms", "Pilze", "deco", 30, ALL, art.deco_mushrooms),
    Item("stones", "Steine", "deco", 25, ALL, art.deco_stones),
    Item("gnome", "Gartenzwerg", "deco", 80, ALL, art.deco_gnome),
    Item("lantern", "Laterne", "deco", 70, ALL, art.deco_lantern, note="Leuchtet nachts"),
    Item("fence", "Zaun", "deco", 40, ALL, art.deco_fence),
    Item("lights", "Lichterkette", "deco", 90, ALL, art.deco_lights, slot="hang", note="Leuchtet nachts"),
    Item("picture", "Bild", "deco", 60, ALL, art.deco_picture, slot="wall", note="Nur im Zimmer"),
    Item("rug", "Teppich", "deco", 60, ALL, art.deco_rug, slot="floor", note="Nur im Zimmer"),
    Item("reeds", "Schilf", "deco", 35, ALL, art.deco_reeds, note="Nur am Wasser"),
    Item("lilies", "Seerosen", "deco", 40, ALL, art.deco_lilies, slot="water", note="Nur am Wasser"),
]

BY_ID = {i.id: i for i in ITEMS}
KIND_NAMES = {"habitat": "Lebensräume", "home": "Rückzugsorte", "toy": "Spielzeug",
              "snack": "Snacks", "deco": "Deko"}
