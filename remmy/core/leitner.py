"""Leitner-System mit 5 Boxen.

Box 0 = neu (noch nie gelernt). Bewertung:
  1 = nicht gewusst  -> zurück in Box 1
  2 = teilweise      -> bleibt in ihrer Box (neue Karte -> Box 1)
  3 = gewusst        -> eine Box weiter (max. 5; neue Karte -> Box 2)
Jede Box hat ein Wiederholungsintervall in Tagen.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timedelta

BOX_COUNT = 5
INTERVALS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 21}  # Tage bis zur nächsten Wiederholung
BOX_LABELS = {0: "Neu", 1: "Box 1", 2: "Box 2", 3: "Box 3", 4: "Box 4", 5: "Box 5"}
RATING_LABELS = {1: "Nicht gewusst", 2: "Teilweise", 3: "Gewusst"}


def today() -> date:
    return date.today()


@dataclass
class CardProgress:
    box: int = 0
    due: str = ""          # ISO-Datum der nächsten Fälligkeit
    last: str = ""         # ISO-Zeitpunkt der letzten Bewertung
    reviews: int = 0
    r1: int = 0            # Anzahl „nicht gewusst“
    r2: int = 0            # Anzahl „teilweise“
    r3: int = 0            # Anzahl „gewusst“

    @property
    def is_new(self) -> bool:
        return self.box == 0

    def is_due(self, on: date | None = None) -> bool:
        if self.box == 0:
            return False
        if not self.due:
            return True
        try:
            return date.fromisoformat(self.due) <= (on or today())
        except ValueError:
            return True

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "CardProgress":
        p = cls()
        for k in ("box", "reviews", "r1", "r2", "r3"):
            try:
                setattr(p, k, max(0, int(d.get(k, 0))))
            except (TypeError, ValueError):
                pass
        p.box = min(p.box, BOX_COUNT)
        p.due = str(d.get("due") or "")
        p.last = str(d.get("last") or "")
        return p


def apply_rating(p: CardProgress, rating: int, on: date | None = None,
                 now: datetime | None = None) -> CardProgress:
    """Wendet eine Bewertung (1–3) an und gibt den neuen Zustand zurück."""
    if rating not in (1, 2, 3):
        raise ValueError("rating muss 1, 2 oder 3 sein")
    on = on or today()
    q = CardProgress(**p.to_dict())
    if rating == 1:
        q.box = 1
        q.r1 += 1
    elif rating == 2:
        q.box = max(1, q.box)
        q.r2 += 1
    else:
        q.box = min(BOX_COUNT, max(1, q.box) + 1)
        q.r3 += 1
    q.reviews += 1
    q.due = (on + timedelta(days=INTERVALS[q.box])).isoformat()
    q.last = (now or datetime.now()).isoformat(timespec="seconds")
    return q


def mastery(progress: list[CardProgress]) -> float:
    """0..1 – mittlerer Boxfortschritt aller Karten."""
    if not progress:
        return 0.0
    return sum(p.box for p in progress) / (BOX_COUNT * len(progress))
