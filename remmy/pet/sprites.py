"""Pixel-Art für den Pet Mode (selbst gezeichnet).

Jedes Bild ist ein Raster aus Zeichen. ``.`` ist transparent, alle anderen Zeichen
stehen für eine Farbe aus der Palette. Symmetrische Motive werden als linke Hälfte
notiert und gespiegelt (``mirror``); Abweichungen (Schwanz, Glanzlicht) kommen
als Überschreibungen dazu.
"""

from __future__ import annotations

OUTLINE = "#3b2b2a"


def mirror(half: list[str], odd: bool = False) -> list[str]:
    """Spiegelt linke Hälften. ``odd`` = mittlere Spalte nicht doppeln."""
    out = []
    for row in half:
        right = row[::-1][1:] if odd else row[::-1]
        out.append(row + right)
    return out


def patch(rows: list[str], changes: list[tuple[int, int, str]]) -> list[str]:
    grid = [list(r) for r in rows]
    for x, y, ch in changes:
        if 0 <= y < len(grid) and 0 <= x < len(grid[y]):
            grid[y][x] = ch
    return ["".join(r) for r in grid]


def overlay(rows: list[str], x0: int, y0: int, art: list[str]) -> list[str]:
    grid = [list(r) for r in rows]
    for dy, line in enumerate(art):
        for dx, ch in enumerate(line):
            if ch != " " and 0 <= y0 + dy < len(grid) and 0 <= x0 + dx < len(grid[0]):
                grid[y0 + dy][x0 + dx] = ch
    return ["".join(r) for r in grid]


# ======================================================================== Tiere
# Alle Tiere: 24 x 24, frontal sitzend.

DOG = {
    "palette": {"o": OUTLINE, "b": "#e2a86a", "d": "#9c6338", "w": "#fff4e4", "k": "#2a1f1d",
                "h": "#ffffff", "n": "#2a1f1d", "p": "#f2899b", "s": "#c88a52"},
    "rows": overlay(patch(mirror([
        "............",
        "............",
        "............",
        "......oooooo",
        "....oobbbbbb",
        "...obbbbbbbb",
        ".oodobbbbbbb",
        "oddddobbbbbb",
        "oddddobhkbbb",
        "oddddobkkbbb",
        "odddobbbbbww",
        ".oddobbbbwww",
        ".oddobbbwwnn",
        "..ooobbbwwnn",
        "....obbbwwwo",
        ".....obbbbww",
        "....osbbbwww",
        "....obbbwwww",
        "...obbbbwwww",
        "...obbbbbwww",
        "...osbbbbbww",
        "...obwwobbbw",
        "...owwwoowww",
        "....oooo.ooo",
    ]), [(11, 15, "p"), (12, 15, "p")]), 20, 13, [
        "  oo",
        " obo",
        "obbo",
        "obo ",
        "bo  ",
        "o   ",
    ]),
}

CAT = {
    "palette": {"o": OUTLINE, "b": "#f0a24e", "d": "#c8732a", "w": "#fff4e4", "k": "#2a1f1d",
                "h": "#ffffff", "p": "#f2899b", "q": "#f7b9c4", "g": "#7cc36e"},
    "rows": overlay(mirror([
        "............",
        "............",
        "..o.........",
        "..oo........",
        "..oqo.......",
        "..oqqo.ooooo",
        "..obbbobbbbb",
        ".obbbbbbbdbb",
        ".obbbbbbbbbb",
        ".obbbbbbbbbb",
        ".obbbbhkbbbb",
        ".odbbbkkbbbb",
        ".obbbbbbbwww",
        ".obbbbbbwwwp",
        "..obbbbbwwow",
        "...oobbbbbww",
        ".....obdbwww",
        "....obbbbwww",
        "....odbbbwww",
        "...obbbbbbww",
        "...obbdbbbbw",
        "...obbbobbbw",
        "...owwwoowww",
        "....oooo.ooo",
    ]), 19, 13, [
        "   oo",
        "  obo",
        "  obo",
        "  obo",
        " obo ",
        " obo ",
        "obo  ",
        "bbo  ",
        "oo   ",
    ]),
}

BIRD = {
    "palette": {"o": OUTLINE, "b": "#5aa7e6", "d": "#3c7fc0", "w": "#e8f4ff", "k": "#2a1f1d",
                "h": "#ffffff", "y": "#f5a623", "c": "#f7c64a", "f": "#e0904a"},
    "rows": mirror([
        "............",
        "............",
        "............",
        "..........oo",
        ".........obo",
        "........obbo",
        "......oooobb",
        "....oobbbbbb",
        "...obbbbbbbb",
        "..obbbbbbbbb",
        "..obbbhkbbbb",
        ".obbbbkkbbbb",
        ".obbbbbbbbyy",
        ".odbbbbbbbyc",
        ".oddbbbbbwww",
        ".odddbbbwwww",
        ".odddbbwwwww",
        ".oddddbwwwww",
        "..odddbwwwww",
        "...oddbbwwww",
        "....oobbbbww",
        "......oooooo",
        "........f..f",
        ".......ff.ff",
    ]),
}

def outlined(grid: list[list[str]]) -> list[str]:
    """Setzt eine Umrisslinie um alle gefüllten Pixel."""
    h, w = len(grid), len(grid[0])
    out = [row[:] for row in grid]
    for y in range(h):
        for x in range(w):
            if grid[y][x] != ".":
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and grid[ny][nx] not in ".o":
                    out[y][x] = "o"
                    break
    return ["".join(r) for r in out]


def _turtle() -> list[str]:
    W = H = 24
    g = [["."] * W for _ in range(H)]

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            g[y][x] = c
    # Beine und Schwanz (hinter dem Panzer)
    for x0 in (4, 12):
        for y in range(18, 22):
            for x in range(x0, x0 + 3):
                put(x, y, "g")
        put(x0, 21, "G"); put(x0 + 2, 21, "G")
    put(2, 17, "g"); put(1, 18, "g"); put(2, 18, "g")
    # Hals und Kopf
    for y in range(15, 19):
        for x in range(16, 19):
            put(x, y, "g")
    cx, cy, r = 19.5, 14.5, 3.3
    for y in range(H):
        for x in range(W):
            if (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= r * r:
                put(x, y, "g")
    put(20, 13, "k"); put(21, 13, "k"); put(20, 14, "k"); put(21, 14, "k"); put(20, 13, "h")
    put(22, 15, "p")
    put(19, 16, "G"); put(20, 16, "G")
    # Panzer (Halbellipse)
    pcx, pcy, rx, ry = 10.0, 17.0, 8.6, 8.2
    for y in range(H):
        for x in range(W):
            if y + .5 <= pcy and ((x + .5 - pcx) / rx) ** 2 + ((y + .5 - pcy) / ry) ** 2 <= 1:
                put(x, y, "s")
    # Platten
    for y in range(10, 17):
        for x in range(3, 18):
            if g[y][x] == "s" and y >= 11:
                put(x, y, "l")
    for y in range(9, 17):
        for x in (6, 10, 14):
            if g[y][x] in "ls":
                put(x, y, "S")
    for x in range(2, 19):
        if g[13][x] in "ls":
            put(x, 13, "S")
    for x in range(1, 20):
        if g[16][x] in "lsS":
            put(x, 16, "s")
        if g[17][x] in ".lsS" and 2 <= x <= 18:
            put(x, 17, "S")
    return outlined(g)


TURTLE = {
    "palette": {"o": OUTLINE, "s": "#a8763e", "S": "#7b532b", "l": "#d6a865", "g": "#8fcf78",
                "G": "#5fa552", "k": "#2a1f1d", "h": "#ffffff", "p": "#f2899b"},
    "rows": _turtle(),
}

OTTER = {
    "palette": {"o": OUTLINE, "b": "#8b5e3c", "d": "#6a4429", "w": "#efd6b4", "k": "#2a1f1d",
                "h": "#ffffff", "n": "#2a1f1d", "m": "#b98a63"},
    "rows": overlay(mirror([
        "............",
        "............",
        "............",
        "............",
        ".....ooooooo",
        "...oobbbbbbb",
        ".oodbbbbbbbb",
        "odddbbbbbbbb",
        ".oobbbhkbbbb",
        "..obbbkkbbbb",
        "..obbwwwwwww",
        "..obwwwmwwnn",
        "...owwwwwwnn",
        "....owwwwwwo",
        ".....oowwwww",
        "....obbbwwww",
        "...obbbbwwww",
        "...obbbbbddd",
        "...obbbdddbb",
        "...obbbbbwww",
        "...obbbbwwww",
        "....obbbbwww",
        "....oddoodbb",
        ".....ooo.ooo",
    ]), 0, 17, [
        " oo",
        "obo",
        "obo",
        "obbo",
        "obbo",
        " obo",
        "  oo",
    ]),
}

ANIMALS = {
    "dog": ("Hund", DOG),
    "cat": ("Katze", CAT),
    "bird": ("Vogel", BIRD),
    "turtle": ("Schildkröte", TURTLE),
    "otter": ("Otter", OTTER),
}


# ===================================================================== Gegenstände

KENNEL = {  # Hundehütte 32 x 28
    "palette": {"o": OUTLINE, "r": "#d9534f", "R": "#a83a37", "w": "#c98a52", "W": "#a8693a",
                "k": "#3a2a26", "y": "#f7c64a"},
    "rows": mirror([
        "...............o",
        "..............or",
        ".............orr",
        "............orrr",
        "...........orrrr",
        "..........orrrrr",
        ".........orrrrrr",
        "........orrRrrrr",
        ".......orrRrrrrr",
        "......orrRrrrrrr",
        ".....orrRrrrrrrr",
        "....orrRrrrrrrrr",
        "...orrRrrrrrrrrr",
        "..oooooooooooooo",
        "....owwwwwwwwwww",
        "....owwwwwwwoooo",
        "....oWWWWWWokkkk",
        "....owwwwwwokkkk",
        "....owwwwwokkkkk",
        "....oWWWWWokkkkk",
        "....owwwwwokkkkk",
        "....owwwwwokkkkk",
        "....oWWWWWokkkkk",
        "....owwwwwokkkkk",
        "....owwwwwokkkkk",
        "....oooooooooooo",
    ]),
}

BALL = {
    "palette": {"o": OUTLINE, "r": "#e85d5d", "w": "#ffffff", "b": "#4a90d9"},
    "rows": [
        "..oooo..",
        ".orrwbo.",
        "orrwwbbo",
        "orwwwwbo",
        "obwwwwro",
        "obbwwrro",
        ".obbrro.",
        "..oooo..",
    ],
}

BONE = {  # Snack für den Hund
    "palette": {"o": OUTLINE, "w": "#fff4e4", "s": "#e8d3b6"},
    "rows": [
        ".oo......oo.",
        "owwo....owwo",
        "owwwooooowso",
        ".owwwwwwwwo.",
        "owswwwwwwwwo",
        "owso....owwo",
        ".oo......oo.",
    ],
}

FISH = {  # Snack für die Katze
    "palette": {"o": OUTLINE, "b": "#7fb3d5", "B": "#5a8fb5", "k": "#2a1f1d", "w": "#ffffff"},
    "rows": [
        "...oooo...o.",
        "..obbbbo.obo",
        ".obwkbBBoobo",
        "obbbbbBBBbbo",
        ".obbbbBBoobo",
        "..obbbbo.obo",
        "...oooo...o.",
    ],
}

CAT_TREE = {  # Katzenbaum 26 x 34
    "palette": {"o": OUTLINE, "p": "#b78ad6", "P": "#9165b3", "t": "#e9d8b4", "T": "#c9b48a",
                "r": "#d9534f", "y": "#f7c64a"},
    "rows": [
        "....oooooooooo............",
        "...oppppppppppo...........",
        "...oPPPPPPPPPPo...........",
        "....oooottoooo............",
        ".......oTto...............",
        ".......otTo..oooooooooo...",
        ".......oTto.oppppppppppo..",
        ".......otTo.oPPPPPPPPPPo..",
        ".......oTto..oooottoooo...",
        ".......otTo.....oTto......",
        ".......oTtoo....otTo......",
        ".......otTyo....oTto......",
        ".......oTto.....otTo......",
        ".......otTo.....oTto......",
        ".......oTto.....otTo......",
        "...oooooooooooooooooooo...",
        "..opppppppppppppppppppppo.",
        "..oPPPPPPPPPPPPPPPPPPPPo..",
        "...oooottooooooooottoooo..",
        "......oTto.......oTto.....",
        "......otTo.......otTo.....",
        "......oTto.......oTto.....",
        "......otTo.......otTo.....",
        "......oTto.......oTto.....",
        ".oooooooooooooooooooooooo.",
        "oppppppppppppppppppppppppo",
        "oPPPPPPPPPPPPPPPPPPPPPPPPo",
        ".oooooooooooooooooooooooo.",
    ],
}

PLANT = {
    "palette": {"o": OUTLINE, "g": "#6cbf5e", "G": "#4a9440", "t": "#d9825b", "T": "#b5643f"},
    "rows": [
        ".....oo.....",
        "..oo.ogo.oo.",
        ".ogGoogoogGo",
        ".oggGogoGggo",
        "..ogggGgggo.",
        "...oogGgoo..",
        ".....oGo....",
        "..oooooooo..",
        "..otttttto..",
        "...oTTTTo...",
        "...otttto...",
        "....oooo....",
    ],
}

ITEMS = {
    "kennel": ("Hundehütte", KENNEL),
    "cat_tree": ("Katzenbaum", CAT_TREE),
    "ball": ("Ball", BALL),
    "bone": ("Knochen", BONE),
    "fish": ("Fischsnack", FISH),
    "plant": ("Pflanze", PLANT),
}


def validate(sprite: dict) -> None:
    rows = sprite["rows"]
    w = len(rows[0])
    for i, r in enumerate(rows):
        assert len(r) == w, f"Zeile {i}: Breite {len(r)} statt {w}"
        for ch in r:
            assert ch == "." or ch in sprite["palette"], f"Zeile {i}: unbekannte Farbe {ch!r}"


COIN = {  # Token-Symbol 10 x 10
    "palette": {"o": "#8a5a12", "y": "#f7c64a", "Y": "#e0a52a", "w": "#fff3c4"},
    "rows": [
        "...oooo...",
        ".ooyyyyoo.",
        ".oywwyyYo.",
        "oyywyyyyYo",
        "oywyyoyyYo",
        "oyyyyoyyYo",
        "oyyyyyyyYo",
        ".oyyyyyYo.",
        ".ooYYYYoo.",
        "...oooo...",
    ],
}
