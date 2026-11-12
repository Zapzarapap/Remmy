"""Animations-Einzelbilder aus Sprites ableiten (Blinzeln, Atmen, Spiegeln) und Partikel."""

from __future__ import annotations


def flip(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def eye_blocks(rows: list[str]) -> list[tuple[int, int, int]]:
    """Findet 2x2-Augen (Glanzlicht 'h' neben Pupille 'k'): (x_links, y_oben, Breite)."""
    out = []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "h":
                continue
            for dx in (1, -1):
                nx = x + dx
                if 0 <= nx < len(row) and row[nx] == "k":
                    out.append((min(x, nx), y, 2))
                    break
    return out


def blink(rows: list[str]) -> list[str]:
    """Augen zu: obere Augenreihe in Fellfarbe, untere als Lidstrich."""
    grid = [list(r) for r in rows]
    for x0, y, w in eye_blocks(rows):
        above = rows[y - 1][x0] if y > 0 else "."
        fur = above if above not in ".ohk" else (rows[y][x0 - 1] if x0 > 0 else "o")
        for x in range(x0, x0 + w):
            grid[y][x] = fur
            if y + 1 < len(grid) and grid[y + 1][x] in "kh":
                grid[y + 1][x] = "o"
    return ["".join(r) for r in grid]


def breathe(rows: list[str], keep_bottom: int = 6) -> list[str]:
    """Oberkörper um 1 Pixel nach unten (wirkt wie Einatmen/Ducken)."""
    split = len(rows) - keep_bottom
    if split < 2 or rows[0].strip("."):
        return rows                      # oben kein Platz zum Verschieben
    moved = ["." * len(rows[0])] + rows[:split - 1]
    moved[-1] = _merge(rows[split - 1], rows[split - 2])
    return moved + rows[split:]


def _merge(a: str, b: str) -> str:
    return "".join(x if x != "." else y for x, y in zip(a, b))


def squash(rows: list[str]) -> list[str]:
    """Stärker gedrückt (z. B. beim Kauen/Absprung)."""
    return breathe(breathe(rows))


# ------------------------------------------------------------------ Partikel

PARTICLE_PAL = {"r": "#ef5a72", "R": "#c43d55", "h": "#ffffff", "y": "#f7c64a", "Y": "#d9a22a",
                "s": "#8fa3c8", "b": "#9fd6f5", "p": "#f2899b", "v": "#b78ad6", "o": "#3b2b2a",
                "a": "#f0a24e", "g": "#ffe57a"}

HEART = {"palette": PARTICLE_PAL, "rows": [
    ".rr.rr.",
    "rrhrrrr",
    "rrrrrrr",
    ".rrrrr.",
    "..rrr..",
    "...r...",
]}
ZZZ = {"palette": PARTICLE_PAL, "rows": [
    "ssss",
    "..s.",
    ".s..",
    "ssss",
]}
SPARKLE = {"palette": PARTICLE_PAL, "rows": [
    "..y..",
    "..y..",
    "yyhyy",
    "..y..",
    "..y..",
]}
DROP = {"palette": PARTICLE_PAL, "rows": [".b.", "bbb", ".b."]}
NOTE = {"palette": PARTICLE_PAL, "rows": [
    "..vv",
    "..v.",
    "..v.",
    "vvv.",
    "vv..",
]}
BUTTERFLY = [
    {"palette": PARTICLE_PAL, "rows": ["p.p", "pop", "p.p"]},
    {"palette": PARTICLE_PAL, "rows": ["...", "pop", "..."]},
]
FIREFLY = {"palette": PARTICLE_PAL, "rows": ["g"]}
