"""Pixel-Art für Rückzugsorte, Spielzeug, Snacks und Deko.

Alle Motive teilen sich eine Palette (``PAL``) und werden mit ``Canvas``
gezeichnet; die Umrisslinie entsteht automatisch.
"""

from __future__ import annotations

from .draw import Canvas
from .sprites import OUTLINE

PAL = {
    "o": OUTLINE, "k": "#3a2a26", "h": "#ffffff",
    "w": "#c98a52", "W": "#a8693a", "X": "#7d4a26",           # Holz
    "r": "#e05a55", "R": "#a83a37",                            # Rot
    "c": "#fff4e4", "C": "#e8d3b6",                            # Creme
    "s": "#b3bac2", "S": "#8a939c", "T": "#5f6770",            # Stein
    "g": "#6cbf5e", "G": "#4a9440", "L": "#a6dc8e",            # Grün
    "b": "#5aa7e6", "B": "#3c7fc0", "i": "#cfeaff",            # Blau
    "y": "#f7c64a", "Y": "#d9a22a",                            # Gelb
    "p": "#f2899b", "P": "#d9667c",                            # Rosa
    "v": "#b78ad6", "V": "#9165b3",                            # Lila
    "a": "#f0a24e", "A": "#c8732a",                            # Orange
    "n": "#8b5e3c", "N": "#6a4429",                            # Braun
    "m": "#d1a066", "M": "#a9773d",                            # Pappe
    "e": "#e9cf7a", "E": "#c9a84f",                            # Stroh
    "t": "#58c4b8", "Q": "#3a9a90",                            # Türkis
}


def _sp(c: Canvas) -> dict:
    return {"palette": PAL, "rows": c.rows()}


# ===================================================================== Hund

def dog_basket():
    c = Canvas(30, 15)
    c.ellipse(15, 7, 13, 7, "n", bottom=True)
    c.rect(2, 6, 27, 8, "n")
    for x in range(3, 28, 3):
        c.line(x, 8, x + 1, 13, "N")
    c.rect(2, 5, 27, 6, "w")
    c.ellipse(15, 5.5, 11, 3, "b")
    c.ellipse(15, 5, 9, 2, "i", top=True)
    return _sp(c)


def dog_tipi():
    c = Canvas(28, 30)
    c.poly([(14, 4), (25, 29), (3, 29)], "c")
    for y in range(8, 30, 6):
        for x in range(c.w):
            if c.get(x, y) == "c":
                c.put(x, y, "r")
                c.put(x, y + 1, "r")
    c.poly([(14, 17), (18.5, 29), (9.5, 29)], "k")
    c.line(14, 4, 9, 0, "X")
    c.line(14, 4, 19, 0, "X")
    c.line(14, 4, 14, 0, "X")
    c.put(14, 2, "y")
    return _sp(c)


# ==================================================================== Katze

def cat_cave():
    c = Canvas(26, 20)
    c.ellipse(13, 15, 12, 14, "v", top=True)
    c.rect(1, 15, 24, 18, "V")
    for x in (5, 13, 21):
        c.line(x, 4 if x == 13 else 7, x, 14, "V")
    c.ellipse(13, 15.5, 6, 7, "k", top=True)
    c.rect(7, 15, 18, 15, "k")
    c.rect(1, 17, 24, 18, "p")
    return _sp(c)


def cat_box():
    c = Canvas(24, 18)
    c.rect(2, 7, 21, 17, "m")
    c.rect(2, 7, 21, 8, "M")
    c.poly([(2, 7), (-0.5, 2), (6, 2), (8, 7)], "m")
    c.poly([(21, 7), (24, 3), (18, 3), (15, 7)], "M")
    c.rect(10, 11, 13, 11, "M")
    c.put(5, 14, "M"); c.put(6, 14, "M")
    c.rect(8, 7, 15, 7, "k")
    return _sp(c)


# ==================================================================== Vogel

def bird_house():
    c = Canvas(18, 36)
    c.rect(8, 17, 9, 35, "X")
    c.rect(4, 31, 13, 32, "X")
    c.rect(3, 6, 14, 17, "w")
    c.poly([(8.5, -0.5), (17.5, 7), (-0.5, 7)], "r")
    c.rect(0, 6, 17, 7, "R")
    c.ellipse(8.5, 11, 2.5, 2.5, "k")
    c.rect(7, 15, 10, 15, "X")
    c.rect(3, 16, 14, 17, "W")
    return _sp(c)


def bird_cage():
    c = Canvas(24, 32)
    c.ellipse(12, 12, 10, 10, "y", top=True)
    c.ellipse(12, 12, 8.5, 8.6, ".", top=True)
    for x in range(3, 22, 3):
        c.rect(x, 4 if 6 < x < 18 else 8, x, 27, "y")
    c.rect(2, 12, 21, 12, "Y")
    c.rect(1, 27, 22, 29, "Y")
    c.rect(3, 30, 20, 30, "W")
    c.rect(11, 0, 12, 2, "Y")
    # offene Tür
    for y in range(17, 27):
        c.put(12, y, ".")
        c.put(15, y, ".")
    c.rect(22, 17, 23, 26, "Y")
    c.rect(6, 20, 17, 20, "w")
    c.line(7, 13, 7, 20, "C")
    c.line(16, 13, 16, 20, "C")
    return _sp(c)


def bird_nest():
    c = Canvas(24, 22)
    c.rect(6, 10, 17, 21, "n")
    for y in range(11, 21, 3):
        c.line(8, y, 10, y + 1, "N")
        c.line(14, y + 1, 16, y, "N")
    c.ellipse(12, 10, 5.5, 1.6, "w")
    c.ellipse(12, 10, 4, 1, "W")
    c.ellipse(12, 8, 10, 4, "e", bottom=True)
    c.rect(2, 6, 21, 8, "e")
    for x in range(3, 21, 2):
        c.put(x, 9 + (x % 3 == 0), "E")
    c.ellipse(9, 6, 2, 2.4, "i")
    c.ellipse(13.5, 5.8, 2, 2.4, "c")
    c.put(8, 5, "h"); c.put(13, 5, "h")
    c.ellipse(4, 5, 3, 2, "g")
    c.ellipse(20, 4, 3, 2.2, "G")
    return _sp(c)


# ============================================================== Schildkröte

def turtle_stone_cave():
    c = Canvas(32, 18)
    c.ellipse(16, 17.5, 15, 16, "s", top=True)
    c.ellipse(9, 9, 5, 4, "S")
    c.ellipse(23, 7, 6, 4, "S")
    c.ellipse(20, 14, 5, 3, "S")
    c.ellipse(16, 17.5, 6, 8, "k", top=True)
    c.ellipse(26, 15, 3, 2, "G")
    c.ellipse(5, 15, 3, 2.2, "g")
    c.put(12, 4, "g"); c.put(13, 3, "g"); c.put(13, 4, "G")
    return _sp(c)


def turtle_log():
    c = Canvas(32, 16)
    c.rect(4, 3, 27, 14, "n")
    for x in range(6, 26, 4):
        c.line(x, 4, x + 2, 13, "N")
    c.ellipse(27, 8.5, 4, 6, "w")
    c.ellipse(27, 8.5, 2.5, 4, "W")
    c.ellipse(27, 8.5, 1, 1.5, "w")
    c.ellipse(4, 8.5, 4, 6, "k")
    c.ellipse(15, 3, 4, 1.5, "g")
    c.ellipse(20, 3.2, 2, 1.2, "L")
    return _sp(c)


def turtle_sunspot():
    c = Canvas(30, 26)
    c.ellipse(13, 23, 12, 4.5, "s", top=True)
    c.rect(1, 22, 25, 24, "S")
    c.ellipse(10, 20, 5, 1.2, "C")
    c.rect(26, 3, 27, 23, "T")
    c.rect(23, 23, 29, 24, "T")
    c.rect(14, 3, 27, 4, "T")
    c.poly([(9.5, 11), (19.5, 11), (17.5, 6), (11.5, 6)], "T")
    c.rect(12, 11, 17, 12, "y")
    for (x, y) in ((10, 15), (14, 16), (18, 15), (12, 18), (16, 18)):
        c.put(x, y, "y")
    return _sp(c)


# ==================================================================== Otter

def otter_den():
    c = Canvas(34, 20)
    c.ellipse(17, 19.5, 16, 16, "n", top=True)
    c.ellipse(17, 19.5, 16, 16, "N", top=True)
    c.ellipse(17, 19.5, 15, 15, "n", top=True)
    c.ellipse(17, 6, 14, 4, "g", top=True)
    c.rect(4, 5, 30, 6, "g")
    for x in range(5, 30, 3):
        c.put(x, 2 + (x % 2), "G")
        c.put(x, 3 + (x % 2), "G")
    c.ellipse(17, 19.5, 6, 8, "k", top=True)
    c.line(7, 9, 10, 15, "N")
    c.line(27, 8, 24, 14, "N")
    c.ellipse(4, 17, 3, 2.5, "s")
    c.ellipse(29, 17, 3.5, 2.5, "S")
    return _sp(c)


def otter_raft():
    c = Canvas(32, 10)
    for i, y in enumerate((1, 4, 7)):
        c.rect(2, y, 29, y + 2, "n" if i != 1 else "w")
        c.ellipse(29.5, y + 1.5, 1.5, 1.5, "W")
    c.line(8, 0, 8, 9, "N")
    c.line(23, 0, 23, 9, "N")
    c.ellipse(14, 1, 3, 1, "g")
    return _sp(c)


def otter_rocks():
    c = Canvas(30, 18)
    c.ellipse(9, 13, 8, 5, "s")
    c.ellipse(21, 12, 8, 6, "S")
    c.ellipse(15, 7, 6, 5, "s")
    c.ellipse(15, 6, 3, 1.5, "h")
    c.ellipse(21, 11, 4, 2, "s")
    c.ellipse(6, 16, 3, 1.5, "g")
    c.ellipse(26, 16, 3, 1.5, "G")
    return _sp(c)


# ================================================================ Spielzeug

def toy_frisbee():
    c = Canvas(14, 6)
    c.ellipse(7, 3, 6.5, 2.6, "b")
    c.ellipse(7, 2.6, 4, 1.2, "i")
    return _sp(c)


def toy_rope():
    c = Canvas(18, 7)
    for x in range(3, 15):
        c.put(x, 2, "r" if x % 2 else "c")
        c.put(x, 3, "c" if x % 2 else "r")
    c.ellipse(2.5, 2.5, 2.5, 2.5, "R")
    c.ellipse(15.5, 2.5, 2.5, 2.5, "R")
    c.put(0, 5, "r"); c.put(1, 5, "c"); c.put(17, 5, "c"); c.put(16, 5, "r")
    return _sp(c)


def toy_duck():
    c = Canvas(12, 10)
    c.ellipse(5, 7, 5, 3, "y")
    c.ellipse(7.5, 3.5, 3, 3, "y")
    c.rect(10, 4, 11, 4, "a")
    c.put(8, 3, "k")
    c.put(3, 6, "Y"); c.put(4, 7, "Y")
    return _sp(c)


def toy_yarn():
    c = Canvas(14, 10)
    c.ellipse(5, 5, 4.5, 4.5, "p")
    for i in range(-3, 4, 2):
        c.line(2, 5 + i, 8, 3 + i, "P")
    c.line(9, 7, 13, 9, "p")
    return _sp(c)


def toy_feather():
    c = Canvas(16, 18)
    c.line(0, 17, 6, 2, "X")
    c.line(6, 2, 11, 7, "C")
    c.ellipse(12, 11, 2.5, 4.5, "v")
    c.line(12, 7, 12, 15, "V")
    c.ellipse(14, 10, 1.4, 3, "b")
    return _sp(c)


def toy_mouse():
    c = Canvas(14, 8)
    c.ellipse(7, 5, 5, 3, "s")
    c.poly([(11, 3), (14, 5.5), (11, 7)], "s")
    c.ellipse(9, 2, 1.8, 1.8, "p")
    c.put(11, 4, "k")
    c.put(13, 5, "p")
    c.line(2, 6, 0, 3, "P")
    return _sp(c)


def toy_swing():
    c = Canvas(14, 22)
    c.rect(0, 0, 13, 1, "X")
    c.line(3, 2, 3, 18, "e")
    c.line(10, 2, 10, 18, "e")
    c.rect(1, 18, 12, 19, "w")
    c.put(5, 0, "y"); c.put(8, 0, "y")
    return _sp(c)


def toy_bell():
    c = Canvas(10, 14)
    c.line(5, 0, 5, 4, "e")
    c.ellipse(5, 9, 4, 5, "y", top=True)
    c.rect(1, 9, 9, 10, "y")
    c.rect(0, 10, 10, 10, "Y")
    c.put(5, 12, "Y")
    c.put(3, 6, "c")
    return _sp(c)


def toy_mirror():
    c = Canvas(12, 18)
    c.ellipse(6, 6, 5.5, 5.5, "v")
    c.ellipse(6, 6, 4, 4, "i")
    c.line(4, 4, 6, 2, "h")
    c.rect(5, 11, 6, 16, "V")
    c.rect(2, 16, 9, 17, "V")
    return _sp(c)


def toy_ramp():
    c = Canvas(22, 10)
    c.poly([(0, 9.5), (16, 1), (21.5, 1), (21.5, 9.5)], "w")
    for x in range(4, 20, 4):
        c.line(x, 9, x + 2, 4, "W")
    c.rect(16, 1, 21, 2, "W")
    return _sp(c)


def toy_pebbles():
    c = Canvas(14, 9)
    c.ellipse(4, 6, 3.5, 2.6, "s")
    c.ellipse(10, 6.5, 3, 2.3, "b")
    c.ellipse(7, 2.5, 2.6, 2, "a")
    c.put(3, 5, "h"); c.put(9, 6, "i"); c.put(6, 2, "c")
    return _sp(c)


def toy_shell():
    c = Canvas(12, 10)
    c.ellipse(6, 8, 5.5, 7, "p", top=True)
    for x in (2, 4, 6, 8, 10):
        c.line(6, 8, x, 2 if x in (4, 6, 8) else 4, "P")
    c.rect(4, 8, 7, 9, "P")
    return _sp(c)


def toy_slide():
    c = Canvas(26, 22)
    c.rect(2, 4, 3, 21, "W")
    c.rect(7, 4, 8, 21, "W")
    for y in range(7, 21, 4):
        c.rect(3, y, 6, y, "w")
    c.rect(1, 3, 9, 4, "w")
    pts = [(8, 3), (13, 4), (18, 10), (21, 17), (25.5, 20), (25.5, 22), (19, 21), (15, 13), (11, 8), (8, 6.5)]
    c.poly(pts, "b")
    c.line(9, 4, 14, 6, "i")
    c.line(15, 8, 19, 15, "i")
    return _sp(c)


# =================================================================== Snacks

def snack_treat():
    c = Canvas(9, 8)
    c.ellipse(4.5, 4, 4, 3.5, "a")
    for p in ((3, 3), (5, 5), (6, 2)):
        c.put(*p, "A")
    return _sp(c)


def snack_milk():
    c = Canvas(12, 7)
    c.ellipse(6, 2, 5.5, 1.6, "h")
    c.ellipse(6, 2, 5.5, 5, "b", bottom=True)
    c.ellipse(6, 2, 4, 1, "c")
    c.rect(1, 2, 11, 2, "B")
    return _sp(c)


def snack_seeds():
    c = Canvas(12, 7)
    c.ellipse(6, 3, 5.5, 4, "W", bottom=True)
    c.ellipse(6, 3, 4.5, 2.5, "e", top=True)
    for p in ((4, 2), (6, 1), (8, 2), (5, 3), (7, 3)):
        c.put(*p, "E")
    return _sp(c)


def snack_berries():
    c = Canvas(10, 10)
    c.ellipse(3, 6, 2.6, 2.6, "r")
    c.ellipse(7, 6.5, 2.4, 2.4, "V")
    c.ellipse(5, 3.5, 2.3, 2.3, "r")
    c.put(2, 5, "h"); c.put(4, 2, "h")
    c.line(5, 0, 7, 1, "g")
    return _sp(c)


def snack_salad():
    c = Canvas(12, 10)
    c.ellipse(6, 5, 5.5, 4.5, "L")
    c.line(6, 1, 6, 9, "g")
    for i in (3, 5, 7):
        c.line(6, i + 1, 3, i, "g")
        c.line(6, i + 1, 9, i, "g")
    return _sp(c)


def snack_strawberry():
    c = Canvas(9, 10)
    c.poly([(1, 3), (8, 3), (6, 8), (4.5, 9.5), (3, 8)], "r")
    for p in ((3, 4), (5, 5), (6, 4), (4, 7)):
        c.put(*p, "y")
    c.rect(2, 2, 6, 2, "g")
    c.put(4, 1, "G"); c.put(4, 0, "G")
    return _sp(c)


def snack_crab():
    c = Canvas(14, 9)
    c.ellipse(7, 5, 4.5, 3, "r")
    c.ellipse(2, 2, 1.8, 1.8, "r")
    c.ellipse(12, 2, 1.8, 1.8, "r")
    c.line(3, 3, 4, 4, "R")
    c.line(11, 3, 10, 4, "R")
    for x in (3, 5, 9, 11):
        c.put(x, 8, "R")
    c.put(5, 3, "k"); c.put(9, 3, "k")
    return _sp(c)


# ===================================================================== Deko

def deco_flowers():
    c = Canvas(20, 10)
    c.rect(0, 7, 19, 9, "n")
    for i, (x, col) in enumerate(((2, "p"), (6, "y"), (10, "v"), (14, "r"), (17, "y"))):
        h = 3 + (i % 2) * 2
        c.line(x, 7, x, 7 - h, "G")
        c.put(x - 1, 7 - h, col); c.put(x + 1, 7 - h, col)
        c.put(x, 6 - h, col); c.put(x, 8 - h, col)
        c.put(x, 7 - h, "y" if col != "y" else "a")
        c.put(x + 1, 5, "g")
    return _sp(c)


def deco_lantern():
    c = Canvas(10, 22)
    c.rect(4, 8, 5, 20, "T")
    c.rect(2, 20, 7, 21, "T")
    c.rect(2, 2, 7, 8, "y")
    c.rect(3, 3, 6, 7, "c")
    c.rect(1, 1, 8, 1, "T")
    c.rect(3, 0, 6, 0, "T")
    c.rect(1, 8, 8, 8, "T")
    return _sp(c)


def deco_mushrooms():
    c = Canvas(14, 10)
    c.rect(3, 5, 5, 9, "c")
    c.ellipse(4, 5, 4, 3.5, "r", top=True)
    c.put(2, 3, "h"); c.put(5, 2, "h")
    c.rect(10, 6, 11, 9, "c")
    c.ellipse(10.5, 6.5, 3, 2.6, "r", top=True)
    c.put(10, 5, "h")
    return _sp(c)


def deco_gnome():
    c = Canvas(12, 18)
    c.poly([(6, 0), (10, 7), (2, 7)], "r")
    c.ellipse(6, 8.5, 2.6, 2, "C")
    c.poly([(3, 9), (9, 9), (6, 14)], "h")
    c.rect(3, 11, 9, 15, "b")
    c.poly([(3, 9), (9, 9), (6, 13.5)], "h")
    c.rect(3, 16, 5, 17, "n")
    c.rect(7, 16, 9, 17, "n")
    c.put(6, 9, "p")
    return _sp(c)


def deco_lights():
    c = Canvas(64, 7)
    for x in range(64):
        y = int(1 + 2.2 * (1 - ((x % 32) - 16) ** 2 / 256))
        c.put(x, y, "T")
        if x % 6 == 3:
            col = "ryby"[(x // 6) % 4] if (x // 6) % 4 != 2 else "p"
            c.put(x, y + 1, col); c.put(x, y + 2, col)
    return {"palette": PAL, "rows": c.rows(outline=None)}


def deco_stones():
    c = Canvas(16, 8)
    c.ellipse(5, 5, 4.5, 3, "s")
    c.ellipse(11, 5.5, 4, 2.5, "S")
    c.ellipse(8, 3, 2.5, 2, "s")
    c.put(4, 3, "h")
    return _sp(c)


def deco_reeds():
    c = Canvas(14, 22)
    for x, top in ((2, 6), (5, 2), (8, 5), (11, 3)):
        c.line(x, 21, x, top + 4, "G")
        c.rect(x, top, x, top + 3, "n")
        c.put(x, top - 1, "G")
    c.line(3, 21, 0, 12, "g")
    c.line(10, 21, 13, 13, "g")
    return _sp(c)


def deco_lilies():
    c = Canvas(18, 6)
    c.ellipse(5, 3, 4.5, 2, "g")
    c.line(5, 3, 8, 2, "G")
    c.ellipse(13, 3.5, 4, 1.8, "G")
    c.put(12, 2, "p"); c.put(14, 2, "p"); c.put(13, 1, "p"); c.put(13, 2, "y")
    return _sp(c)


def deco_picture():
    c = Canvas(16, 13)
    c.rect(0, 0, 15, 12, "w")
    c.rect(2, 2, 13, 10, "i")
    c.ellipse(9, 11, 6, 4, "g", top=True)
    c.ellipse(4, 11, 5, 3, "G", top=True)
    c.ellipse(11, 4, 1.5, 1.5, "y")
    return _sp(c)


def deco_rug():
    c = Canvas(38, 7)
    c.ellipse(19, 3.5, 18.5, 3.5, "r")
    c.ellipse(19, 3.5, 14, 2.3, "y")
    c.ellipse(19, 3.5, 10, 1.5, "r")
    return _sp(c)


def deco_fence():
    c = Canvas(22, 12)
    for x in range(1, 22, 5):
        c.rect(x, 2, x + 2, 11, "c")
        c.put(x + 1, 1, "c")
    c.rect(0, 4, 21, 5, "C")
    c.rect(0, 8, 21, 9, "C")
    return _sp(c)
