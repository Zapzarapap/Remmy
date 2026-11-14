"""Lokale Speicherung: Bibliothek, Fortschritt, Einstellungen, Aktivität.

Alles liegt unter %APPDATA%\\Remmy (Windows) bzw. ~/.local/share/Remmy.
Mit der Umgebungsvariable REMMY_DATA_DIR lässt sich der Ort überschreiben.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .cardformat import CardSet, FormatError, parse_data
from .leitner import CardProgress

DEFAULT_SETTINGS = {
    "theme": "system",          # system | light | dark
    "session_size": 20,         # Karten pro Durchlauf (10/20/30/50/100)
    "requeue_wrong": True,      # „nicht gewusst“ in der Sitzung erneut zeigen
    "shuffle": True,
    "last_set": "",
    "geometry": "",
    "study_mode": "flash",
    "study_scope": "due",
    "exam_count": 20,
    "exam_kind": "mixed",
    "exam_minutes": 0,
    "seen_welcome": False,
    "pet_mode": False,
    "pet_side": "right",        # right | left
    "pet_calm": True,           # ruhiger Modus im Hauptmenü
}


def default_data_dir() -> str:
    env = os.environ.get("REMMY_DATA_DIR")
    if env:
        return env
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~\\AppData\\Roaming")
        return os.path.join(base, "Remmy")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Remmy")
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "Remmy")


def _atomic_write(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _slug(text: str) -> str:
    repl = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}
    t = "".join(repl.get(ch, ch) for ch in text.lower())
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:40] or "set"


@dataclass
class SetProgress:
    cards: dict[str, CardProgress] = field(default_factory=dict)
    exams: list[dict] = field(default_factory=list)
    session: dict | None = None          # unterbrochene Lernsitzung
    days: dict[str, int] = field(default_factory=dict)  # Bewertungen pro Tag

    def get(self, card_id: str) -> CardProgress:
        p = self.cards.get(card_id)
        if p is None:
            p = CardProgress()
            self.cards[card_id] = p
        return p

    def peek(self, card_id: str) -> CardProgress:
        return self.cards.get(card_id) or CardProgress()

    def to_dict(self) -> dict:
        return {
            "cards": {k: v.to_dict() for k, v in self.cards.items()},
            "exams": self.exams,
            "session": self.session,
            "days": self.days,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SetProgress":
        sp = cls()
        cards = d.get("cards") or {}
        if isinstance(cards, dict):
            for k, v in cards.items():
                if isinstance(v, dict):
                    sp.cards[str(k)] = CardProgress.from_dict(v)
        exams = d.get("exams")
        sp.exams = [e for e in exams if isinstance(e, dict)] if isinstance(exams, list) else []
        sess = d.get("session")
        sp.session = sess if isinstance(sess, dict) else None
        days = d.get("days")
        if isinstance(days, dict):
            sp.days = {str(k): int(v) for k, v in days.items() if isinstance(v, (int, float))}
        return sp


@dataclass
class SetInfo:
    id: str
    title: str
    description: str
    card_count: int
    mc_count: int
    modified: float


class Storage:
    def __init__(self, root: str | None = None):
        self.root = root or default_data_dir()
        self.sets_dir = os.path.join(self.root, "sets")
        self.progress_dir = os.path.join(self.root, "progress")
        os.makedirs(self.sets_dir, exist_ok=True)
        os.makedirs(self.progress_dir, exist_ok=True)
        self.problems: list[str] = []   # Hinweise für die Oberfläche (z. B. defekte Dateien)
        self.settings = self._load_settings()
        self._set_cache: dict[str, tuple[float, CardSet]] = {}

    # ---------------------------------------------------------------- utils
    def _quarantine(self, path: str, what: str) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = f"{path}.defekt-{stamp}"
        try:
            shutil.move(path, dest)
        except OSError:
            dest = path
        self.problems.append(f"{what} war beschädigt und wurde zurückgesetzt (Sicherung: {os.path.basename(dest)}).")

    def _read_json(self, path: str, what: str):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._quarantine(path, what)
            return None
        except OSError:
            return None

    # -------------------------------------------------------------- settings
    def _load_settings(self) -> dict:
        data = self._read_json(os.path.join(self.root, "settings.json"), "Die Einstellungsdatei")
        s = dict(DEFAULT_SETTINGS)
        if isinstance(data, dict):
            for k, v in data.items():
                if k in s and type(v) is type(s[k]):
                    s[k] = v
        return s

    def reload(self) -> None:
        """Alles neu von der Platte lesen (nach Import einer Sicherung)."""
        self.settings = self._load_settings()
        self._set_cache.clear()

    def save_settings(self) -> None:
        _atomic_write(os.path.join(self.root, "settings.json"), self.settings)

    # ------------------------------------------------------------------ sets
    def _set_path(self, set_id: str) -> str:
        return os.path.join(self.sets_dir, f"{set_id}.json")

    def _progress_path(self, set_id: str) -> str:
        return os.path.join(self.progress_dir, f"{set_id}.json")

    def list_sets(self) -> list[SetInfo]:
        infos: list[SetInfo] = []
        for name in os.listdir(self.sets_dir):
            if not name.endswith(".json") or name.startswith("."):
                continue
            set_id = name[:-5]
            cs = self.load_set(set_id)
            if cs is None:
                continue
            infos.append(SetInfo(
                id=set_id, title=cs.title, description=cs.description,
                card_count=len(cs.cards), mc_count=cs.mc_count,
                modified=os.path.getmtime(self._set_path(set_id)),
            ))
        infos.sort(key=lambda i: i.title.casefold())
        return infos

    def load_set(self, set_id: str) -> CardSet | None:
        path = self._set_path(set_id)
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            return None
        cached = self._set_cache.get(set_id)
        if cached and cached[0] == mtime:
            return cached[1]
        data = self._read_json(path, f"Das Set „{set_id}“")
        if data is None:
            return None
        try:
            cs, _ = parse_data(data, fallback_title=set_id)
        except FormatError:
            self._quarantine(path, f"Das Set „{set_id}“")
            return None
        self._set_cache[set_id] = (mtime, cs)
        return cs

    def save_set(self, set_id: str, cs: CardSet) -> None:
        _atomic_write(self._set_path(set_id), cs.to_dict())
        self._set_cache.pop(set_id, None)

    def new_set_id(self, title: str) -> str:
        return f"{_slug(title)}-{uuid.uuid4().hex[:6]}"

    def add_set(self, cs: CardSet) -> str:
        set_id = self.new_set_id(cs.title)
        self.save_set(set_id, cs)
        return set_id

    def find_by_title(self, title: str) -> str | None:
        t = title.strip().casefold()
        for info in self.list_sets():
            if info.title.strip().casefold() == t:
                return info.id
        return None

    def delete_set(self, set_id: str) -> None:
        for p in (self._set_path(set_id), self._progress_path(set_id)):
            try:
                os.remove(p)
            except FileNotFoundError:
                pass
        self._set_cache.pop(set_id, None)
        if self.settings.get("last_set") == set_id:
            self.settings["last_set"] = ""
            self.save_settings()

    def replace_set(self, set_id: str, cs: CardSet) -> None:
        """Ersetzt den Inhalt; Fortschritt passender Karten (gleiche ID) bleibt."""
        self.save_set(set_id, cs)
        prog = self.load_progress(set_id)
        ids = {c.id for c in cs.cards}
        prog.cards = {k: v for k, v in prog.cards.items() if k in ids}
        prog.session = None
        self.save_progress(set_id, prog)

    def merge_into(self, set_id: str, incoming: CardSet) -> tuple[int, int]:
        """Fügt neue Karten an. Gibt (hinzugefügt, aktualisiert) zurück."""
        cs = self.load_set(set_id)
        if cs is None:
            raise FileNotFoundError(set_id)
        by_id = {c.id: i for i, c in enumerate(cs.cards)}
        added = updated = 0
        for card in incoming.cards:
            if card.id in by_id:
                cs.cards[by_id[card.id]] = card
                updated += 1
            else:
                cs.cards.append(card)
                by_id[card.id] = len(cs.cards) - 1
                added += 1
        if incoming.description and not cs.description:
            cs.description = incoming.description
        self.save_set(set_id, cs)
        return added, updated

    # -------------------------------------------------------------- progress
    def load_progress(self, set_id: str) -> SetProgress:
        data = self._read_json(self._progress_path(set_id), "Der Lernfortschritt")
        if isinstance(data, dict):
            return SetProgress.from_dict(data)
        return SetProgress()

    def save_progress(self, set_id: str, prog: SetProgress) -> None:
        _atomic_write(self._progress_path(set_id), prog.to_dict())

    def reset_progress(self, set_id: str) -> None:
        prog = self.load_progress(set_id)
        prog.cards = {}
        prog.session = None
        self.save_progress(set_id, prog)

    # -------------------------------------------------------------- activity
    def activity(self) -> dict[str, int]:
        """Bewertungen pro Tag über alle Sets."""
        total: dict[str, int] = {}
        for name in os.listdir(self.progress_dir):
            if not name.endswith(".json") or name.startswith("."):
                continue
            if not os.path.exists(os.path.join(self.sets_dir, name)):
                continue
            prog = self.load_progress(name[:-5])
            for d, n in prog.days.items():
                total[d] = total.get(d, 0) + n
        return total


def streak(days: dict[str, int], on: date | None = None) -> int:
    """Aufeinanderfolgende Lerntage bis heute (heute darf noch fehlen)."""
    on = on or date.today()
    d = on if days.get(on.isoformat()) else on - timedelta(days=1)
    n = 0
    while days.get(d.isoformat()):
        n += 1
        d -= timedelta(days=1)
    return n
