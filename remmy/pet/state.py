"""Spielstand des Pet Mode: Tokens, Tier, Besitz und Einrichtung.

Gespeichert in ``pet.json`` im Datenordner. Tokens werden auch gesammelt, wenn der
Pet Mode ausgeschaltet ist.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date, timedelta

from .catalog import ALL, BY_ID, START_HABITAT, WATER, Item

WELCOME_GIFT = 150
CARD_TOKENS = 1
SESSION_BONUS = 5
SESSION_MIN_CARDS = 5
STREAK_STEP = 2
STREAK_MAX = 14
MAX_GROUND_DECO = 3
NAME_MAX = 16

DEFAULT_NAMES = {"dog": "Bello", "cat": "Mimi", "bird": "Piep", "turtle": "Kurt", "otter": "Otto"}


class PetError(Exception):
    """Aktion nicht möglich – Text ist für die Oberfläche gedacht."""


@dataclass
class Setup:
    habitat: str
    home: str = ""
    toy: str = ""
    deco: list[str] = field(default_factory=list)

    def to_dict(self):
        return {"habitat": self.habitat, "home": self.home, "toy": self.toy, "deco": list(self.deco)}


def deco_kind(item: Item) -> str:
    """ground | water | hang | wall | floor"""
    return item.slot or "ground"


def habitat_has_water(hid: str) -> bool:
    return hid in ("pond", "creek", "beach")


def fits_habitat(item: Item, hid: str) -> str | None:
    """None = passt, sonst Grund."""
    kind = deco_kind(item) if item.kind == "deco" else item.slot
    if kind in ("wall", "floor") and hid != "room":
        return "Nur im Zimmer"
    if kind == "water" and not habitat_has_water(hid):
        return "Nur am Wasser"
    if item.id == "reeds" and not habitat_has_water(hid):
        return "Nur am Wasser"
    return None


class PetState:
    def __init__(self, root: str):
        self.path = os.path.join(root, "pet.json")
        self.reload()

    def reload(self):
        """Zustand zurücksetzen und neu aus pet.json lesen (z. B. nach Import einer Sicherung)."""
        self.tokens = 0
        self.earned_total = 0
        self.animal = ""
        self.names: dict[str, str] = {}
        self.owned: set[str] = set()
        self.snacks: dict[str, int] = {}
        self.setups: dict[str, Setup] = {}
        self.gift_received = False
        self.last_streak_bonus = ""
        self.fed_total = 0
        self.load()

    # --------------------------------------------------------------- Speichern
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(d, dict):
            return

        def num(k):
            v = d.get(k, 0)
            return max(0, int(v)) if isinstance(v, (int, float)) else 0
        self.tokens = num("tokens")
        self.earned_total = num("earned_total")
        self.fed_total = num("fed_total")
        a = d.get("animal")
        self.animal = a if a in ALL else ""
        self.names = {k: str(v)[:NAME_MAX] for k, v in (d.get("names") or {}).items() if k in ALL}
        self.owned = {i for i in (d.get("owned") or []) if i in BY_ID}
        self.snacks = {k: int(v) for k, v in (d.get("snacks") or {}).items()
                       if k in BY_ID and isinstance(v, int) and v > 0}
        self.gift_received = bool(d.get("gift_received"))
        self.last_streak_bonus = str(d.get("last_streak_bonus") or "")
        for animal, s in (d.get("setups") or {}).items():
            if animal not in ALL or not isinstance(s, dict):
                continue
            setup = Setup(habitat=s.get("habitat") if s.get("habitat") in BY_ID else START_HABITAT[animal],
                          home=s.get("home") if s.get("home") in BY_ID else "",
                          toy=s.get("toy") if s.get("toy") in BY_ID else "",
                          deco=[x for x in (s.get("deco") or []) if x in BY_ID])
            self.setups[animal] = setup
        for a in self.setups:
            self._sanitize(a)

    def save(self):
        d = {
            "tokens": self.tokens, "earned_total": self.earned_total, "animal": self.animal,
            "names": self.names, "owned": sorted(self.owned), "snacks": self.snacks,
            "setups": {k: v.to_dict() for k, v in self.setups.items()},
            "gift_received": self.gift_received, "last_streak_bonus": self.last_streak_bonus,
            "fed_total": self.fed_total,
        }
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ---------------------------------------------------------------- Tokens
    def earn(self, n: int) -> int:
        """Gutschrift (oder Rückbuchung bei negativem n, nie unter 0)."""
        if n == 0:
            return 0
        before = self.tokens
        self.tokens = max(0, self.tokens + n)
        delta = self.tokens - before
        if delta > 0:
            self.earned_total += delta
        self.save()
        return delta

    def session_reward(self, rated: int, streak_days: int, on: date | None = None) -> dict:
        """Bonus am Ende einer Lernsitzung. Gibt die Einzelposten zurück."""
        on = on or date.today()
        out = {"session": 0, "streak": 0}
        if rated >= SESSION_MIN_CARDS:
            out["session"] = SESSION_BONUS
            if self.last_streak_bonus != on.isoformat() and streak_days >= 1:
                out["streak"] = min(STREAK_MAX, STREAK_STEP * streak_days)
                self.last_streak_bonus = on.isoformat()
        total = out["session"] + out["streak"]
        if total:
            self.earn(total)
        return out

    def exam_reward(self, answered: int, passed: bool) -> int:
        n = answered // 2 + (5 if passed and answered >= SESSION_MIN_CARDS else 0)
        if n:
            self.earn(n)
        return n

    # ------------------------------------------------------------------ Tier
    @property
    def has_pet(self) -> bool:
        return bool(self.animal)

    @property
    def name(self) -> str:
        return self.names.get(self.animal) or DEFAULT_NAMES.get(self.animal, "")

    def set_name(self, name: str):
        name = " ".join(name.split())[:NAME_MAX]
        if self.animal:
            if name:
                self.names[self.animal] = name
            else:
                self.names.pop(self.animal, None)
            self.save()

    def choose_animal(self, animal: str) -> bool:
        """Wählt/wechselt das Tier. True = Willkommensgeschenk gutgeschrieben."""
        if animal not in ALL:
            raise PetError("Unbekanntes Tier")
        self.animal = animal
        if animal not in self.setups:
            self.setups[animal] = Setup(habitat=START_HABITAT[animal])
        self.owned.add(START_HABITAT[animal])
        gift = False
        if not self.gift_received:
            self.gift_received = True
            self.tokens += WELCOME_GIFT
            gift = True
        self._sanitize(animal)
        self.save()
        return gift

    @property
    def setup(self) -> Setup | None:
        return self.setups.get(self.animal) if self.animal else None

    # ----------------------------------------------------------------- Shop
    def available(self, item: Item) -> bool:
        """Für das aktuelle Tier sinnvoll?"""
        return bool(self.animal) and self.animal in item.animals

    def can_afford(self, item: Item) -> bool:
        return self.tokens >= item.price

    def buy(self, item_id: str) -> Item:
        item = BY_ID.get(item_id)
        if item is None:
            raise PetError("Unbekannter Gegenstand")
        if not self.available(item):
            raise PetError("Passt nicht zu deinem Tier")
        if item.kind != "snack" and item.id in self.owned:
            raise PetError("Hast du schon")
        if self.tokens < item.price:
            raise PetError(f"Dir fehlen {item.price - self.tokens} Tokens")
        self.tokens -= item.price
        if item.kind == "snack":
            self.snacks[item.id] = self.snacks.get(item.id, 0) + 1
        else:
            self.owned.add(item.id)
            try:
                self.place(item.id, save=False)
            except PetError:
                pass
        self.save()
        return item

    def is_placed(self, item_id: str) -> bool:
        s = self.setup
        return bool(s) and item_id in (s.habitat, s.home, s.toy, *s.deco)

    def place(self, item_id: str, save: bool = True):
        item = BY_ID[item_id]
        s = self.setup
        if s is None:
            raise PetError("Wähle zuerst ein Tier")
        if item.id not in self.owned:
            raise PetError("Noch nicht gekauft")
        if not self.available(item):
            raise PetError("Passt nicht zu deinem Tier")
        if item.kind == "habitat":
            s.habitat = item.id
            self._sanitize(self.animal)
        elif item.kind == "home":
            reason = fits_habitat(item, s.habitat)
            if reason:
                raise PetError(reason)
            s.home = item.id
        elif item.kind == "toy":
            reason = fits_habitat(item, s.habitat)
            if reason:
                raise PetError(reason)
            s.toy = item.id
        elif item.kind == "deco":
            reason = fits_habitat(item, s.habitat)
            if reason:
                raise PetError(reason)
            if item.id in s.deco:
                return
            kind = deco_kind(item)
            if kind in ("hang", "wall", "floor"):
                s.deco = [d for d in s.deco if deco_kind(BY_ID[d]) != kind]
            else:
                ground = [d for d in s.deco if deco_kind(BY_ID[d]) in ("ground", "water")]
                if len(ground) >= MAX_GROUND_DECO:
                    raise PetError(f"Höchstens {MAX_GROUND_DECO} Deko-Teile am Boden – nimm erst eins weg")
            s.deco.append(item.id)
        if save:
            self.save()

    def remove(self, item_id: str):
        s = self.setup
        if s is None:
            return
        if s.home == item_id:
            s.home = ""
        if s.toy == item_id:
            s.toy = ""
        s.deco = [d for d in s.deco if d != item_id]
        self.save()

    def _sanitize(self, animal: str):
        """Entfernt, was nicht (mehr) in den Lebensraum passt."""
        s = self.setups.get(animal)
        if s is None:
            return
        hab = BY_ID.get(s.habitat)
        if hab is None or animal not in hab.animals:
            s.habitat = START_HABITAT[animal]
        for attr in ("home", "toy"):
            iid = getattr(s, attr)
            if iid:
                it = BY_ID[iid]
                if animal not in it.animals or fits_habitat(it, s.habitat):
                    setattr(s, attr, "")
        keep, ground = [], 0
        for d in s.deco:
            it = BY_ID[d]
            if fits_habitat(it, s.habitat):
                continue
            if deco_kind(it) in ("ground", "water"):
                if ground >= MAX_GROUND_DECO:
                    continue
                ground += 1
            keep.append(d)
        s.deco = keep

    # --------------------------------------------------------------- Snacks
    def feed(self, snack_id: str) -> Item:
        item = BY_ID.get(snack_id)
        if item is None or item.kind != "snack":
            raise PetError("Kein Snack")
        if self.snacks.get(snack_id, 0) <= 0:
            raise PetError("Nicht mehr im Vorrat")
        if not self.available(item):
            raise PetError("Mag dein Tier nicht")
        self.snacks[snack_id] -= 1
        if self.snacks[snack_id] <= 0:
            del self.snacks[snack_id]
        self.fed_total += 1
        self.save()
        return item

    def snacks_for_pet(self) -> list[tuple[Item, int]]:
        return [(BY_ID[k], n) for k, n in sorted(self.snacks.items())
                if self.animal in BY_ID[k].animals]


def streak_days(days: dict[str, int], on: date | None = None) -> int:
    on = on or date.today()
    d = on if days.get(on.isoformat()) else on - timedelta(days=1)
    n = 0
    while days.get(d.isoformat()):
        n += 1
        d -= timedelta(days=1)
    return n


def is_swimmer(animal: str) -> bool:
    return animal in WATER
