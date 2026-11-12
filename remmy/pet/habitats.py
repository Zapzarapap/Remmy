"""Lebensräume: kleine Pixel-Landschaften (104 x 58) mit Tag- und Nachtfarben."""

from __future__ import annotations

import random

from .draw import Canvas

W, H = 104, 58
FLOOR = 51          # Grundlinie, auf der Tiere und Gegenstände stehen

DAY = {
    "1": "#cfe5fb", "2": "#dbecfc", "3": "#e7f2fd", "z": "#cfe5fb", "u": "#ffe58a", "c": "#ffffff",
    "H": "#bfe3a8", "g": "#a9da90", "G": "#93cc78", "K": "#78b766", "k": "#5f9e55",
    "N": "#8a5d3b", "n": "#a8754d", "p": "#f2a0b0", "y": "#f7d36a", "h": "#ffffff", "r": "#e86a60",
    "b": "#86c9ee", "B": "#65b2e2", "i": "#dff3ff", "d": "#f1dca6", "D": "#e1c68a",
    "s": "#c4cad1", "S": "#9aa3ad", "F": "#f6eedf", "f": "#dccfb7",
    "P": "#f4e6d6", "Q": "#ecd8c4", "w": "#d9a872", "W": "#c08f5a", "X": "#9a6a3e",
    "L": "#6cbf5e", "a": "#e8a24a", "l": "#fff2b0",
}
NIGHT_SPECIAL = {
    "1": "#18203d", "2": "#1e2747", "3": "#253052", "z": "#fff4c2", "u": "#f3efd2", "c": "#323d63",
    "l": "#ffd36e",
}


def _mix(a: str, b: str, t: float) -> str:
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


NIGHT = {k: NIGHT_SPECIAL.get(k, _mix(v, "#151b36", 0.58)) for k, v in DAY.items()}


FRAME = 0   # wird von render() gesetzt (0..FRAMES-1)
FRAMES = 4


def _sky(c: Canvas, bottom: int, stars: bool = True, seed: int = 1):
    for y in range(bottom + 1):
        band = "1" if y < bottom * .4 else ("2" if y < bottom * .75 else "3")
        c.rect(0, y, W - 1, y, band)
    if stars:
        rnd = random.Random(seed)
        for i in range(18):
            x, y = rnd.randrange(W), rnd.randrange(int(bottom * .6))
            if (i + FRAME) % 5:          # funkeln: jeder fünfte Stern ist kurz aus
                c.put(x, y, "z")


def _cloud(c: Canvas, x: int, y: int, s: float = 1.0):
    c.ellipse(x, y, 6 * s, 2.4 * s, "c")
    c.ellipse(x - 3 * s, y + .5, 3.5 * s, 2 * s, "c")
    c.ellipse(x + 2 * s, y - 1.6 * s, 3.4 * s, 2.4 * s, "c")


def _sun(c: Canvas, x: int, y: int):
    c.ellipse(x, y, 4, 4, "u")


def _grass(c: Canvas, top: int, x0: int = 0, x1: int = W - 1, seed: int = 2):
    c.rect(x0, top, x1, H - 1, "g")
    rnd = random.Random(seed)
    for _ in range((x1 - x0) // 2):
        x, y = rnd.randint(x0, x1), rnd.randint(top + 1, H - 1)
        c.put(x, y, "G")
        c.put(x, y - 1, "G")
    for x in range(x0, x1 + 1, 3):
        c.put(x, top, "G")


def _flowers(c: Canvas, top: int, n: int, x0: int = 0, x1: int = W - 1, seed: int = 3):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y = rnd.randint(x0, x1), rnd.randint(top + 2, H - 2)
        c.put(x, y, rnd.choice("pyh"))


def _water(c: Canvas, shore, top: int, seed: int = 4):
    """Wasser rechts einer Uferlinie shore(y) -> x."""
    rnd = random.Random(seed)
    for y in range(top, H):
        xs = int(shore(y))
        c.rect(xs - 2, y, xs - 1, y, "d")
        c.rect(xs, y, W - 1, y, "b")
    for _ in range(40):
        y = rnd.randint(top + 1, H - 1)
        x = rnd.randint(int(shore(y)) + 2, W - 4)
        x += (FRAME % 2) * 2 - (FRAME // 2)       # Glitzern verschiebt sich
        c.rect(x, y, x + rnd.randint(1, 3), y, rnd.choice("BBi"))


# --------------------------------------------------------------------- Szenen

def meadow() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 40)
    _sun(c, 88, 9)
    c.ellipse(20, 44, 30, 9, "H")
    c.ellipse(78, 46, 36, 10, "H")
    _grass(c, 40)
    _flowers(c, 40, 22)
    return c.rows(None)


def garden() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 40, seed=7)
    _sun(c, 14, 8)
    for x in (10, 36, 64, 92):
        c.ellipse(x, 33, 10, 7, "K")
        c.ellipse(x + 3, 31, 5, 4, "k")
    for x in range(0, W, 5):
        c.rect(x + 1, 28, x + 3, 40, "F")
        c.put(x + 2, 27, "F")
    c.rect(0, 31, W - 1, 32, "f")
    c.rect(0, 36, W - 1, 37, "f")
    c.rect(0, 40, W - 1, H - 1, "g")
    for x in range(0, W, 16):
        c.rect(x, 40, x + 7, H - 1, "G")
    for x in range(4, 30, 4):
        c.put(x, 38, "pyrh"[x % 4])
        c.put(x, 39, "K")
    return c.rows(None)


def room() -> list[str]:
    c = Canvas(W, H)
    c.rect(0, 0, W - 1, 40, "P")
    for x in range(0, W, 7):
        c.rect(x, 0, x + 1, 40, "Q")
    # Fenster
    c.rect(64, 5, 94, 29, "X")
    c.rect(66, 7, 92, 27, "2")
    c.rect(66, 7, 92, 13, "1")
    c.put(70, 9, "z"); c.put(84, 10, "z"); c.put(76, 16, "z"); c.put(89, 20, "z")
    c.ellipse(86, 12, 2.5, 2.5, "u")
    c.ellipse(74, 24, 9, 4, "K")
    c.rect(79, 7, 80, 27, "X")
    c.rect(66, 17, 92, 17, "X")
    c.rect(62, 28, 96, 29, "w")
    # Lampe
    c.rect(18, 0, 18, 8, "S")
    c.poly([(13, 14), (23, 14), (21, 8), (15, 8)], "a")
    c.rect(16, 14, 20, 15, "l")
    # Boden
    c.rect(0, 41, W - 1, 42, "W")
    c.rect(0, 43, W - 1, H - 1, "w")
    for y in range(46, H, 4):
        c.rect(0, y, W - 1, y, "W")
        off = 0 if (y // 4) % 2 else 9
        for x in range(off, W, 18):
            c.rect(x, y - 3, x, y - 1, "W")
    return c.rows(None)


def forest() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 40, seed=11)
    for x, y in ((16, 24), (40, 20), (66, 25), (90, 21)):
        c.rect(x - 1, y, x + 1, 42, "N")
        c.ellipse(x, y, 10, 11, "k")
        c.ellipse(x - 3, y - 3, 5, 5, "K")
    for x, y in ((4, 18), (101, 16)):
        c.rect(x - 2, y, x + 2, 44, "n")
        c.ellipse(x, y, 11, 13, "K")
        c.ellipse(x + 2, y - 4, 5, 5, "G")
    _grass(c, 40, seed=12)
    c.replace("g", "K", (0, 40, W - 1, 40))
    rnd = random.Random(13)
    for _ in range(14):
        x, y = rnd.randint(0, W - 1), rnd.randint(43, H - 1)
        c.put(x, y, "a")
    for x in (28, 31, 78):
        c.put(x, 45, "h"); c.rect(x - 1, 44, x + 1, 44, "r"); c.put(x, 43, "r")
    return c.rows(None)


def pond() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 38, seed=21)
    _sun(c, 90, 8)
    c.ellipse(52, 40, 60, 6, "H")
    for x in (8, 22):
        c.ellipse(x, 30, 7, 9, "K")
        c.rect(x - 1, 34, x, 38, "N")
    _grass(c, 38, seed=22)
    _water(c, lambda y: 46 - (y - 38) * .35 + (3 if y < 41 else 0), 38)
    for x in (52, 60):
        c.rect(x, 30, x, 39, "k")
        c.rect(x, 28, x, 31, "N")
    for x, y in ((70, 46), (90, 52), (82, 42)):
        c.ellipse(x, y, 3.5, 1.4, "L")
    c.put(90, 51, "p")
    return c.rows(None)


def creek() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 38, seed=31)
    # Felsen mit Wasserfall
    c.ellipse(86, 38, 26, 20, "S")
    c.ellipse(80, 30, 14, 10, "s")
    c.ellipse(97, 24, 8, 8, "s")
    c.ellipse(76, 22, 6, 3, "K")
    c.rect(82, 20, 87, 40, "i")
    for y in range(20, 41):
        if (y + FRAME * 2) % 6 < 3:
            c.put(83, y, "h")
        if (y + FRAME * 2 + 3) % 6 < 2:
            c.put(86, y, "h")
    c.ellipse(84.5, 41, 5 + FRAME % 2, 1.5, "h")
    _grass(c, 38, 0, 70, seed=32)
    _water(c, lambda y: 52 - (y - 38) * .5, 38, seed=33)
    for x, y in ((66, 48), (80, 54), (94, 46)):
        c.ellipse(x, y, 3, 2, "s")
        c.put(x - 1, y - 1, "h")
    c.ellipse(76, 40, 10, 2, "i")
    return c.rows(None)


def beach() -> list[str]:
    c = Canvas(W, H)
    _sky(c, 30, seed=41)
    _sun(c, 70, 9)
    c.rect(0, 28, W - 1, 33, "B")
    c.rect(0, 28, W - 1, 28, "i")
    c.rect(0, 34, W - 1, H - 1, "d")
    rnd = random.Random(42)
    for _ in range(30):
        c.put(rnd.randrange(W), rnd.randint(35, H - 1), "D")
    wave = (0, 1, 2, 1)[FRAME]
    for y in range(34, H):
        xs = int(60 - (y - 34) * .35) - wave
        c.rect(xs, y, W - 1, y, "b")
        c.rect(xs - 1, y, xs, y, "h")
    for _ in range(25):
        y = rnd.randint(36, H - 1)
        x = rnd.randint(int(62 - (y - 34) * .35), W - 4)
        c.rect(x, y, x + 2, y, rnd.choice("Bi"))
    # Palme
    for i in range(24):
        x = 12 + int((i / 24) ** 2 * 5)
        c.rect(x, 46 - i, x + 1, 46 - i, "n" if i % 3 else "N")
    for dx, dy in ((-12, 5), (12, 4), (-9, -3), (10, -4), (-2, -6), (4, 7)):
        for t in range(3):
            c.line(17, 22 + t // 2, 17 + dx, 22 + dy + t - 1, "k" if t else "K")
    c.ellipse(17, 23, 2, 1.6, "N")
    c.put(20, 38, "p"); c.put(30, 50, "p"); c.put(8, 54, "h")
    return c.rows(None)


HABITATS = {
    #  id         Name                       Bild     Wasser-Bereich (x von–bis) oder None
    "meadow": ("Sonnige Wiese", meadow, None),
    "garden": ("Garten", garden, None),
    "room": ("Gemütliches Zimmer", room, None),
    "forest": ("Wald", forest, None),
    "pond": ("Teich", pond, (50, 100)),
    "creek": ("Bach mit Wasserfall", creek, (54, 100)),
    "beach": ("Strand", beach, (64, 100)),
}


# Wolken: (y, Größe) je Lebensraum – werden animiert über den Himmel gezogen
CLOUDS = {
    "meadow": [(9, 1.0), (15, .8)], "garden": [(10, 1.0)], "room": [],
    "forest": [(7, .9)], "pond": [(10, 1.0)], "creek": [(8, 1.0)], "beach": [(8, 1.0), (16, .7)],
}
# Wo es nachts Glühwürmchen gibt / tagsüber Schmetterlinge
FIREFLIES = {"forest", "pond", "creek", "garden", "meadow"}
BUTTERFLIES = {"meadow", "garden", "forest"}


def habitat_sprite(hid: str, night: bool = False, frame: int = 0) -> dict:
    global FRAME
    FRAME = frame % FRAMES
    try:
        rows = HABITATS[hid][1]()
    finally:
        FRAME = 0
    return {"palette": NIGHT if night else DAY, "rows": rows}


def cloud_sprite(size: float, night: bool = False) -> dict:
    w = int(18 * size) + 4
    h = int(7 * size) + 3
    c = Canvas(w, h)
    cx, cy = w / 2, h / 2 + .5
    c.ellipse(cx, cy, 6 * size, 2.4 * size, "c")
    c.ellipse(cx - 3 * size, cy + .5, 3.5 * size, 2 * size, "c")
    c.ellipse(cx + 2 * size, cy - 1.6 * size, 3.4 * size, 2.4 * size, "c")
    return {"palette": NIGHT if night else DAY, "rows": c.rows(None)}
