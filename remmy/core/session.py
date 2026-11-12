"""Lernsitzungen (Leitner) und Prüfungen."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime

from .cardformat import Card, CardSet
from .leitner import CardProgress, apply_rating
from .storage import SetProgress

MODES = {"flash": "Karteikarten", "mc": "Multiple Choice", "mixed": "Gemischt"}
SCOPES = {
    "due": "Fällige zuerst, dann auffüllen",
    "weak": "Nur schwache Karten (Box 1–2)",
    "new": "Nur neue Karten",
    "all": "Zufällig aus allen Karten",
}
SESSION_SIZES = [10, 20, 30, 50, 100]
DEFAULT_SESSION_SIZE = 20
REQUEUE_GAP = 4      # „nicht gewusst“ kommt nach so vielen Karten erneut
MAX_REQUEUES = 2     # höchstens so oft pro Karte und Sitzung


# ---------------------------------------------------------------- Auswahl

def filter_cards(cs: CardSet, chapters: list[str] | None, tags: list[str] | None) -> list[Card]:
    out = []
    ch = set(chapters) if chapters is not None else None
    tg = set(tags) if tags is not None else None
    for c in cs.cards:
        if ch is not None and c.chapter not in ch:
            continue
        if tg is not None and not (set(c.tags) & tg):
            continue
        out.append(c)
    return out


def _due_key(p: CardProgress):
    return (p.box, p.due or "")


def select_cards(cs: CardSet, prog: SetProgress, scope: str, *,
                 chapters=None, tags=None, count: int = 0,
                 shuffle: bool = True, on: date | None = None,
                 rng: random.Random | None = None) -> list[Card]:
    """Wählt die Karten einer Sitzung aus. ``count`` = Anzahl verschiedener Karten (0 = alle).

    „due“ nimmt zuerst die fälligen Karten (schwächste zuerst), füllt dann mit neuen
    Karten auf und danach mit gelernten, noch nicht fälligen Karten (die am ehesten
    fälligen zuerst) – so gibt es genau ``count`` Karten, solange das Set genug hat.
    """
    rng = rng or random.Random()
    on = on or date.today()
    pool = filter_cards(cs, chapters, tags)
    if scope == "due":
        due = sorted((c for c in pool if prog.peek(c.id).is_due(on)),
                     key=lambda c: _due_key(prog.peek(c.id)))
        new = [c for c in pool if prog.peek(c.id).is_new]
        rest = sorted((c for c in pool if not prog.peek(c.id).is_new and not prog.peek(c.id).is_due(on)),
                      key=lambda c: (prog.peek(c.id).due or "", prog.peek(c.id).box))
        chosen = due + new + rest
    elif scope == "weak":
        chosen = sorted((c for c in pool if prog.peek(c.id).box in (1, 2)),
                        key=lambda c: _due_key(prog.peek(c.id)))
    elif scope == "new":
        chosen = [c for c in pool if prog.peek(c.id).is_new]
    else:
        chosen = list(pool)
        rng.shuffle(chosen)
    if count > 0:
        chosen = chosen[:count]
    if shuffle:
        rng.shuffle(chosen)
    return chosen


def selection_breakdown(cards: list[Card], prog: SetProgress, on: date | None = None) -> dict[str, int]:
    """Zusammensetzung einer Auswahl: fällig / neu / vorgezogen."""
    on = on or date.today()
    out = {"due": 0, "new": 0, "early": 0}
    for c in cards:
        p = prog.peek(c.id)
        if p.is_new:
            out["new"] += 1
        elif p.is_due(on):
            out["due"] += 1
        else:
            out["early"] += 1
    return out


def kind_for(card: Card, mode: str, rng: random.Random) -> str:
    if mode == "flash" or not card.has_mc:
        return "flash"
    if mode == "mc":
        return "mc"
    return rng.choice(("flash", "mc"))


def build_options(card: Card, rng: random.Random | None = None) -> tuple[list[str], set[int]]:
    rng = rng or random.Random()
    correct = card.mc_correct
    opts = [(t, True) for t in correct] + [(t, False) for t in card.wrong]
    rng.shuffle(opts)
    return [t for t, _ in opts], {i for i, (_, ok) in enumerate(opts) if ok}


def mc_rating(correct: set[int], selected: set[int]) -> int:
    """3 = komplett richtig, 2 = teilweise, 1 = falsch."""
    if selected == correct:
        return 3
    if len(correct) == 1:
        return 1
    hits = len(selected & correct)
    false = len(selected - correct)
    return 2 if hits > false else 1


# ---------------------------------------------------------------- Sitzung

@dataclass
class StudySession:
    items: list[dict]                       # [{"id": .., "kind": "flash"|"mc"}]
    mode: str = "flash"
    scope: str = "due"
    requeue: bool = True
    graded: bool = True                     # False = freies Üben ohne Leitner-Änderung
    pos: int = 0
    first: dict[str, int] = field(default_factory=dict)   # erste Bewertung je Karte
    requeues: dict[str, int] = field(default_factory=dict)
    moved_up: int = 0
    moved_down: int = 0
    learned: int = 0                        # neue Karten erstmals gelernt
    skipped: list[str] = field(default_factory=list)       # auf „später“ verschoben
    started: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    _undo: dict | None = field(default=None, repr=False)
    _applied: set = field(default_factory=set, repr=False)

    @classmethod
    def create(cls, cards: list[Card], mode: str, scope: str, requeue: bool,
               rng: random.Random | None = None, graded: bool = True) -> "StudySession":
        rng = rng or random.Random()
        items = [{"id": c.id, "kind": kind_for(c, mode, rng)} for c in cards]
        return cls(items=items, mode=mode, scope=scope, requeue=requeue, graded=graded)

    # ---- Zustand
    @property
    def done(self) -> bool:
        return self.pos >= len(self.items)

    @property
    def current(self) -> dict | None:
        return None if self.done else self.items[self.pos]

    @property
    def unique_total(self) -> int:
        return len({it["id"] for it in self.items})

    @property
    def unique_done(self) -> int:
        return len(self.first)

    def counts(self) -> dict[int, int]:
        c = {1: 0, 2: 0, 3: 0}
        for r in self.first.values():
            c[r] += 1
        return c

    def mistakes(self) -> list[str]:
        return [cid for cid, r in self.first.items() if r == 1]

    # ---- Aktionen
    def rate(self, rating: int, prog: SetProgress, on: date | None = None) -> tuple[int, int]:
        """Bewertet die aktuelle Karte. Gibt (alte Box, neue Box) zurück."""
        item = self.current
        if item is None:
            raise RuntimeError("Sitzung ist beendet")
        cid = item["id"]
        on = on or date.today()
        day = on.isoformat()
        old = prog.peek(cid)
        self._undo = self._snapshot()
        self._undo.update({"kind": "rate", "cid": cid, "had": cid in prog.cards,
                           "prog": old.to_dict(), "day": day})
        old_box, new_box = old.box, old.box
        if cid not in self.first:
            self.first[cid] = rating
        if cid not in self._applied and self.graded:
            self._applied.add(cid)
            new = apply_rating(old, rating, on)
            prog.cards[cid] = new
            new_box = new.box
            if old_box == 0:
                self.learned += 1
            elif new_box > old_box:
                self.moved_up += 1
            elif new_box < old_box:
                self.moved_down += 1
        prog.days[day] = prog.days.get(day, 0) + 1
        if rating == 1 and self.requeue and self.requeues.get(cid, 0) < MAX_REQUEUES:
            self.requeues[cid] = self.requeues.get(cid, 0) + 1
            at = min(len(self.items), self.pos + 1 + REQUEUE_GAP)
            self.items.insert(at, {"id": cid, "kind": item["kind"]})
        self.pos += 1
        return old_box, new_box

    def skip(self) -> str | None:
        """Verschiebt die aktuelle Karte auf später: raus aus dieser Sitzung, ohne Bewertung.

        Leitner-Fortschritt und Statistik bleiben unverändert – in der nächsten
        Sitzung ist die Karte wieder dabei.
        """
        item = self.current
        if item is None:
            return None
        cid = item["id"]
        self._undo = self._snapshot()
        self._undo["kind"] = "skip"
        # aktuelle und alle späteren Vorkommen (Wiedervorlagen) entfernen
        self.items = self.items[:self.pos] + [it for it in self.items[self.pos:] if it["id"] != cid]
        if cid not in self.skipped:
            self.skipped.append(cid)
        return cid

    def _snapshot(self) -> dict:
        return {
            "pos": self.pos, "items": [dict(i) for i in self.items],
            "first": dict(self.first), "requeues": dict(self.requeues),
            "applied": set(self._applied), "skipped": list(self.skipped),
            "moved_up": self.moved_up, "moved_down": self.moved_down, "learned": self.learned,
        }

    @property
    def can_undo(self) -> bool:
        return self._undo is not None

    def undo(self, prog: SetProgress) -> bool:
        u = self._undo
        if not u:
            return False
        self.pos = u["pos"]
        self.items = u["items"]
        self.first = u["first"]
        self.requeues = u["requeues"]
        self._applied = u["applied"]
        self.moved_up = u["moved_up"]
        self.moved_down = u["moved_down"]
        self.learned = u["learned"]
        self.skipped = u["skipped"]
        if u.get("kind") == "rate":
            if u["had"]:
                prog.cards[u["cid"]] = CardProgress.from_dict(u["prog"])
            else:
                prog.cards.pop(u["cid"], None)
            n = prog.days.get(u["day"], 0) - 1
            if n > 0:
                prog.days[u["day"]] = n
            else:
                prog.days.pop(u["day"], None)
        self._undo = None
        return True

    # ---- Speichern / Fortsetzen
    def to_dict(self) -> dict:
        return {
            "items": self.items, "mode": self.mode, "scope": self.scope,
            "requeue": self.requeue, "graded": self.graded, "pos": self.pos, "first": self.first,
            "requeues": self.requeues, "moved_up": self.moved_up,
            "moved_down": self.moved_down, "learned": self.learned, "skipped": self.skipped,
            "started": self.started,
        }

    @classmethod
    def from_dict(cls, d: dict, cs: CardSet) -> "StudySession | None":
        try:
            ids = {c.id for c in cs.cards}
            items = [{"id": str(i["id"]), "kind": i.get("kind", "flash")}
                     for i in d.get("items", []) if isinstance(i, dict) and i.get("id") in ids]
            pos = int(d.get("pos", 0))
            # Position anpassen, falls Karten inzwischen gelöscht wurden
            removed_before = sum(1 for i in d.get("items", [])[:pos]
                                 if not (isinstance(i, dict) and i.get("id") in ids))
            pos = max(0, min(len(items), pos - removed_before))
            for it in items:
                card = cs.card(it["id"])
                if it["kind"] == "mc" and not (card and card.has_mc):
                    it["kind"] = "flash"
            s = cls(
                items=items, mode=str(d.get("mode", "flash")), scope=str(d.get("scope", "due")),
                requeue=bool(d.get("requeue", True)), graded=bool(d.get("graded", True)), pos=pos,
                first={str(k): int(v) for k, v in (d.get("first") or {}).items()
                       if k in ids and int(v) in (1, 2, 3)},
                requeues={str(k): int(v) for k, v in (d.get("requeues") or {}).items()},
                moved_up=int(d.get("moved_up", 0)), moved_down=int(d.get("moved_down", 0)),
                learned=int(d.get("learned", 0)),
                skipped=[str(x) for x in (d.get("skipped") or []) if str(x) in ids],
                started=str(d.get("started", "")),
            )
        except (TypeError, ValueError, AttributeError):
            return None
        if s.done:
            return None
        s._applied = set(s.first) if s.graded else set()
        return s


# ---------------------------------------------------------------- Prüfung

GRADE_STEPS = [(95, 1.0), (90, 1.3), (85, 1.7), (80, 2.0), (75, 2.3), (70, 2.7),
               (65, 3.0), (60, 3.3), (55, 3.7), (50, 4.0)]
POINTS = {1: 0.0, 2: 0.5, 3: 1.0}
EXAM_KINDS = {"mc": "Nur Multiple Choice", "mixed": "Gemischt", "flash": "Nur Karteikarten"}


def grade_for(percent: float) -> float:
    for limit, grade in GRADE_STEPS:
        if percent >= limit - 1e-9:
            return grade
    return 5.0


def format_grade(g: float) -> str:
    return f"{g:.1f}".replace(".", ",")


@dataclass
class ExamQuestion:
    card_id: str
    kind: str
    options: list[str] = field(default_factory=list)
    correct: set[int] = field(default_factory=set)
    selected: set[int] = field(default_factory=set)
    rating: int | None = None

    @property
    def answered(self) -> bool:
        return self.rating is not None

    @property
    def points(self) -> float:
        return POINTS.get(self.rating or 1, 0.0)


@dataclass
class Exam:
    questions: list[ExamQuestion]
    kind: str = "mixed"
    time_limit: int = 0           # Sekunden, 0 = ohne
    pos: int = 0
    started: datetime = field(default_factory=datetime.now)
    finished: datetime | None = None
    timed_out: bool = False

    @classmethod
    def create(cls, cs: CardSet, count: int, kind: str, chapters=None, tags=None,
               minutes: int = 0, rng: random.Random | None = None) -> "Exam":
        rng = rng or random.Random()
        pool = eligible_exam_cards(cs, kind, chapters, tags)
        picked = rng.sample(pool, min(max(1, count), len(pool))) if pool else []
        qs = []
        for c in picked:
            qkind = "flash" if kind == "flash" or not c.has_mc else "mc"
            q = ExamQuestion(card_id=c.id, kind=qkind)
            if qkind == "mc":
                q.options, q.correct = build_options(c, rng)
            qs.append(q)
        return cls(questions=qs, kind=kind, time_limit=max(0, minutes) * 60)

    @property
    def current(self) -> ExamQuestion | None:
        return self.questions[self.pos] if self.pos < len(self.questions) else None

    @property
    def done(self) -> bool:
        return self.finished is not None or self.pos >= len(self.questions)

    def answer(self, rating: int | None = None, selected: set[int] | None = None) -> None:
        q = self.current
        if q is None:
            return
        if q.kind == "mc":
            q.selected = set(selected or set())
            q.rating = mc_rating(q.correct, q.selected)
        else:
            q.rating = rating if rating in (1, 2, 3) else 1
        self.pos += 1
        if self.pos >= len(self.questions):
            self.finish()

    def finish(self, timed_out: bool = False) -> None:
        if self.finished is None:
            self.finished = datetime.now()
            self.timed_out = timed_out

    def remaining(self, now: datetime | None = None) -> int | None:
        if not self.time_limit:
            return None
        elapsed = ((now or datetime.now()) - self.started).total_seconds()
        return max(0, int(self.time_limit - elapsed))

    @property
    def total(self) -> int:
        return len(self.questions)

    @property
    def points(self) -> float:
        return sum(q.points for q in self.questions if q.answered)

    @property
    def percent(self) -> float:
        return 100.0 * self.points / self.total if self.total else 0.0

    @property
    def grade(self) -> float:
        return grade_for(self.percent)

    @property
    def duration(self) -> int:
        end = self.finished or datetime.now()
        return int((end - self.started).total_seconds())

    def wrong_ids(self) -> list[str]:
        return [q.card_id for q in self.questions if (q.rating or 1) < 3]

    def record(self) -> dict:
        return {
            "date": self.started.isoformat(timespec="seconds"),
            "total": self.total,
            "answered": sum(1 for q in self.questions if q.answered),
            "points": self.points,
            "percent": round(self.percent, 1),
            "grade": self.grade,
            "duration": self.duration,
            "kind": self.kind,
            "timed_out": self.timed_out,
        }


def eligible_exam_cards(cs: CardSet, kind: str, chapters=None, tags=None) -> list[Card]:
    pool = filter_cards(cs, chapters, tags)
    if kind == "mc":
        pool = [c for c in pool if c.has_mc]
    return pool
