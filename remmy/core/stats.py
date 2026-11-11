"""Kennzahlen für Übersicht und Statistik."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .cardformat import CardSet
from .leitner import BOX_COUNT
from .storage import SetProgress


@dataclass
class Overview:
    total: int = 0
    new: int = 0
    due: int = 0
    boxes: list[int] = field(default_factory=lambda: [0] * 6)
    mastery: float = 0.0          # 0..1
    secure: int = 0               # Box 4–5
    reviews: int = 0
    r1: int = 0
    r2: int = 0
    r3: int = 0
    next_due: str = ""            # nächstes Fälligkeitsdatum, falls heute nichts fällig

    @property
    def accuracy(self) -> float | None:
        n = self.r1 + self.r2 + self.r3
        return None if not n else (self.r3 + 0.5 * self.r2) / n


def overview(cs: CardSet, prog: SetProgress, on: date | None = None, cards=None) -> Overview:
    on = on or date.today()
    o = Overview()
    upcoming: list[str] = []
    for c in (cards if cards is not None else cs.cards):
        p = prog.peek(c.id)
        o.total += 1
        o.boxes[p.box] += 1
        o.reviews += p.reviews
        o.r1 += p.r1
        o.r2 += p.r2
        o.r3 += p.r3
        if p.is_new:
            o.new += 1
        elif p.is_due(on):
            o.due += 1
        elif p.due:
            upcoming.append(p.due)
        if p.box >= 4:
            o.secure += 1
    if o.total:
        o.mastery = sum(i * n for i, n in enumerate(o.boxes)) / (BOX_COUNT * o.total)
    if upcoming:
        o.next_due = min(upcoming)
    return o


def chapter_mastery(cs: CardSet, prog: SetProgress) -> list[tuple[str, int, float]]:
    out = []
    groups: dict[str, list] = {}
    for c in cs.cards:
        groups.setdefault(c.chapter or "Ohne Kapitel", []).append(c)
    for name, cards in groups.items():
        m = sum(prog.peek(c.id).box for c in cards) / (BOX_COUNT * len(cards))
        out.append((name, len(cards), m))
    return out


def hardest(cs: CardSet, prog: SetProgress, n: int = 5):
    scored = []
    for c in cs.cards:
        p = prog.peek(c.id)
        if p.r1 or p.r2:
            score = p.r1 + 0.5 * p.r2 - 0.3 * p.r3
            scored.append((score, c, p))
    scored.sort(key=lambda t: -t[0])
    return [(c, p) for s, c, p in scored[:n] if s > 0]


def day_series(days: dict[str, int], n: int = 30, on: date | None = None) -> list[tuple[str, int]]:
    on = on or date.today()
    out = []
    for i in range(n - 1, -1, -1):
        d = (on - timedelta(days=i)).isoformat()
        out.append((d, days.get(d, 0)))
    return out


def format_date(iso: str) -> str:
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return iso
    today = date.today()
    if d == today:
        return "heute"
    if d == today + timedelta(days=1):
        return "morgen"
    if d == today - timedelta(days=1):
        return "gestern"
    return d.strftime("%d.%m.%Y")


def format_duration(seconds: int) -> str:
    m, s = divmod(max(0, int(seconds)), 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"
