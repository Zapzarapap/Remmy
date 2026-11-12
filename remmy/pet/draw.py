"""Kleines Zeichen-Werkzeug für Pixel-Art als Zeichenraster."""

from __future__ import annotations


class Canvas:
    def __init__(self, w: int, h: int, fill: str = "."):
        self.w, self.h = w, h
        self.g = [[fill] * w for _ in range(h)]

    def put(self, x: int, y: int, c: str) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = c

    def get(self, x: int, y: int) -> str:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.g[y][x]
        return "."

    def rect(self, x0: int, y0: int, x1: int, y1: int, c: str) -> None:
        for y in range(min(y0, y1), max(y0, y1) + 1):
            for x in range(min(x0, x1), max(x0, x1) + 1):
                self.put(x, y, c)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, c: str,
                top: bool = False, bottom: bool = False) -> None:
        for y in range(self.h):
            for x in range(self.w):
                dx, dy = (x + .5 - cx) / rx, (y + .5 - cy) / ry
                if dx * dx + dy * dy <= 1:
                    if top and y + .5 > cy:
                        continue
                    if bottom and y + .5 < cy:
                        continue
                    self.put(x, y, c)

    def line(self, x0: int, y0: int, x1: int, y1: int, c: str) -> None:
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.put(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def poly(self, pts: list[tuple[float, float]], c: str) -> None:
        """Gefülltes Polygon (Scanline, Pixelmitte)."""
        n = len(pts)
        for y in range(self.h):
            yc = y + .5
            xs = []
            for i in range(n):
                (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for x in range(self.w):
                    if a <= x + .5 <= b:
                        self.put(x, y, c)

    def replace(self, old: str, new: str, region=None) -> None:
        x0, y0, x1, y1 = region or (0, 0, self.w - 1, self.h - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if self.get(x, y) == old:
                    self.put(x, y, new)

    def blit(self, rows: list[str], x0: int, y0: int) -> None:
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch not in ". ":
                    self.put(x0 + dx, y0 + dy, ch)

    def rows(self, outline: str | None = "o") -> list[str]:
        g = self.g
        if outline:
            out = [r[:] for r in g]
            for y in range(self.h):
                for x in range(self.w):
                    if g[y][x] != ".":
                        continue
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < self.w and 0 <= ny < self.h and g[ny][nx] not in (".", outline):
                            out[y][x] = outline
                            break
            g = out
        return ["".join(r) for r in g]
