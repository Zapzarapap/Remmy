"""Das Remmy-Dateiformat: Einlesen, Prüfen und Schreiben von Lernsets.

Eine Lerndatei ist JSON:

    {
      "remmy": 1,
      "title": "Titel des Sets",
      "description": "optional",
      "cards": [
        {
          "question": "Frage",
          "answer": "Antwort (Rückseite der Karteikarte)",
          "correct": ["optional: richtige MC-Optionen, falls abweichend/mehrere"],
          "wrong": ["optional: falsche MC-Optionen"],
          "explanation": "optional: kurze Erklärung",
          "chapter": "optional: Kapitel",
          "tags": ["optional", "Schlagworte"]
        }
      ]
    }

Der Import ist bewusst tolerant gegenüber typischen KI-Ausgaben
(Code-Blöcke, Text vor/nach dem JSON, nachgestellte Kommas, deutsche
Feldnamen). Echte Fehler werden mit Kartennummer und Feld gemeldet.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field

FORMAT_VERSION = 1
MAX_OPTIONS = 8  # Multiple-Choice-Optionen insgesamt (Tasten 1–8)


class FormatError(Exception):
    """Datei ist kein gültiges Remmy-Set. ``errors`` enthält lesbare Meldungen."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass
class Card:
    id: str
    question: str
    answer: str
    correct: list[str] = field(default_factory=list)
    wrong: list[str] = field(default_factory=list)
    explanation: str = ""
    chapter: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def mc_correct(self) -> list[str]:
        """Richtige Optionen im Multiple-Choice-Modus."""
        return list(self.correct) if self.correct else [self.answer]

    @property
    def has_mc(self) -> bool:
        return bool(self.wrong) and bool(self.mc_correct)

    @property
    def is_multi(self) -> bool:
        return len(self.mc_correct) > 1

    @property
    def flash_answer(self) -> str:
        if self.answer:
            return self.answer
        return "\n".join(self.correct)

    def to_dict(self) -> dict:
        d: dict = {"id": self.id, "question": self.question, "answer": self.answer}
        if self.correct:
            d["correct"] = list(self.correct)
        if self.wrong:
            d["wrong"] = list(self.wrong)
        if self.explanation:
            d["explanation"] = self.explanation
        if self.chapter:
            d["chapter"] = self.chapter
        if self.tags:
            d["tags"] = list(self.tags)
        return d


@dataclass
class CardSet:
    title: str
    description: str = ""
    cards: list[Card] = field(default_factory=list)

    def to_dict(self) -> dict:
        d: dict = {"remmy": FORMAT_VERSION, "title": self.title}
        if self.description:
            d["description"] = self.description
        d["cards"] = [c.to_dict() for c in self.cards]
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def card(self, card_id: str) -> Card | None:
        for c in self.cards:
            if c.id == card_id:
                return c
        return None

    @property
    def chapters(self) -> list[str]:
        seen: list[str] = []
        for c in self.cards:
            if c.chapter and c.chapter not in seen:
                seen.append(c.chapter)
        return seen

    @property
    def tags(self) -> list[str]:
        seen: list[str] = []
        for c in self.cards:
            for t in c.tags:
                if t not in seen:
                    seen.append(t)
        return sorted(seen, key=str.casefold)

    @property
    def mc_count(self) -> int:
        return sum(1 for c in self.cards if c.has_mc)


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------

_ALIASES = {
    # Set-Ebene
    "titel": "title", "name": "title",
    "beschreibung": "description",
    "karten": "cards", "fragen": "cards", "questions": "cards", "items": "cards",
    # Karten-Ebene
    "frage": "question", "q": "question", "front": "question", "vorderseite": "question",
    "antwort": "answer", "a": "answer", "back": "answer", "rückseite": "answer", "rueckseite": "answer",
    "richtig": "correct", "richtige": "correct", "correct_answers": "correct", "right": "correct",
    "falsch": "wrong", "falsche": "wrong", "distractors": "wrong", "incorrect": "wrong",
    "wrong_answers": "wrong", "ablenker": "wrong",
    "erklärung": "explanation", "erklaerung": "explanation", "explain": "explanation",
    "begründung": "explanation", "begruendung": "explanation",
    "kapitel": "chapter", "section": "chapter", "abschnitt": "chapter", "thema": "chapter",
    "tag": "tags", "schlagworte": "tags", "stichworte": "tags",
}


def _norm_keys(obj: dict) -> dict:
    out: dict = {}
    for k, v in obj.items():
        key = str(k).strip().lower()
        key = _ALIASES.get(key, key)
        if key not in out:
            out[key] = v
    return out


def _clean_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        raise TypeError
    # Zeilenumbrüche vereinheitlichen, Ränder trimmen
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def _text_list(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        return [_clean_text(value)]
    if not isinstance(value, list):
        raise TypeError
    out: list[str] = []
    for item in value:
        t = _clean_text(item)
        if t and t not in out:
            out.append(t)
    return out


def _tag_list(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        value = [p for p in re.split(r"[,;]", value)]
    if not isinstance(value, list):
        raise TypeError
    out: list[str] = []
    for item in value:
        t = _clean_text(item).lstrip("#").strip()
        if t and t not in out:
            out.append(t)
    return out


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip()


def make_card_id(question: str) -> str:
    return "c" + hashlib.sha1(_fold(question).encode("utf-8")).hexdigest()[:10]


def _strip_trailing_commas(text: str) -> str:
    """Entfernt Kommas vor } oder ] – aber nur außerhalb von Strings."""
    out = []
    in_str = False
    esc = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
                out.append(ch)
            elif ch == ",":
                j = i + 1
                while j < n and text[j] in " \t\r\n":
                    j += 1
                if j < n and text[j] in "}]":
                    pass  # Komma verwerfen
                else:
                    out.append(ch)
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _extract_json(text: str) -> str:
    text = text.lstrip("﻿").strip()
    # Code-Block ```json ... ``` bevorzugen
    m = re.search(r"```(?:json|JSON)?\s*\n(.*?)```", text, re.S)
    if m and m.group(1).strip()[:1] in "{[":
        return m.group(1).strip()
    if text[:1] in "{[":
        return text
    # Sonst vom ersten { bis zur letzten }
    start = min([p for p in (text.find("{"), text.find("[")) if p != -1], default=-1)
    end = max(text.rfind("}"), text.rfind("]"))
    if start != -1 and end > start:
        return text[start:end + 1]
    return text


def _json_error_message(text: str, err: json.JSONDecodeError) -> str:
    lines = text.splitlines()
    line = lines[err.lineno - 1] if 0 < err.lineno <= len(lines) else ""
    snippet = line.strip()
    if len(snippet) > 90:
        col = max(0, err.colno - 45)
        snippet = "…" + line[col:col + 90].strip() + "…"
    hint = ""
    if "Expecting ',' delimiter" in err.msg or "Expecting ':' delimiter" in err.msg:
        hint = (" – häufige Ursache: gerade Anführungszeichen (\") im Text. "
                "Ersetze sie durch „…“ oder '…'.")
    elif "Unterminated string" in err.msg:
        hint = " – die Datei ist vermutlich abgeschnitten (KI-Antwort unvollständig)."
    elif "Expecting value" in err.msg:
        hint = " – an dieser Stelle fehlt ein Wert oder es steht Text außerhalb des JSON."
    return f"JSON-Fehler in Zeile {err.lineno}, Spalte {err.colno}: {err.msg}{hint}\n» {snippet}"


# --------------------------------------------------------------------------
# Parsen & Prüfen
# --------------------------------------------------------------------------

def parse_text(text: str, fallback_title: str = "") -> tuple[CardSet, list[str]]:
    """Liest Text (Dateiinhalt oder eingefügte KI-Antwort) als Lernset.

    Gibt (CardSet, Warnungen) zurück oder wirft FormatError.
    """
    if not text or not text.strip():
        raise FormatError(["Die Datei bzw. der eingefügte Text ist leer."])
    raw = _extract_json(text)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:
            data = json.loads(_strip_trailing_commas(raw))
        except json.JSONDecodeError as err:
            raise FormatError([_json_error_message(_strip_trailing_commas(raw), err)])
    return parse_data(data, fallback_title)


def parse_data(data, fallback_title: str = "") -> tuple[CardSet, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if isinstance(data, list):  # nur eine Kartenliste
        data = {"cards": data}
    if not isinstance(data, dict):
        raise FormatError(["Erwartet wird ein JSON-Objekt mit den Feldern \"title\" und \"cards\"."])
    data = _norm_keys(data)

    try:
        title = _clean_text(data.get("title"))
    except TypeError:
        errors.append("\"title\" muss ein Text sein.")
        title = ""
    if not title:
        title = fallback_title.strip() or "Unbenanntes Set"
        warnings.append(f"Kein Titel angegeben – verwende „{title}“.")
    try:
        description = _clean_text(data.get("description"))
    except TypeError:
        errors.append("\"description\" muss ein Text sein.")
        description = ""

    cards_raw = data.get("cards")
    if not isinstance(cards_raw, list):
        errors.append("Es fehlt die Kartenliste \"cards\" (eine Liste von Karten).")
        raise FormatError(errors)
    if not cards_raw:
        errors.append("Die Kartenliste \"cards\" ist leer.")
        raise FormatError(errors)

    cards: list[Card] = []
    used_ids: set[str] = set()
    seen_questions: dict[str, int] = {}

    for idx, raw in enumerate(cards_raw, start=1):
        where = f"Karte {idx}"
        if not isinstance(raw, dict):
            errors.append(f"{where}: muss ein Objekt {{…}} sein.")
            continue
        c = _norm_keys(raw)
        card_errors: list[str] = []

        def text_field(name: str, label: str) -> str:
            try:
                return _clean_text(c.get(name))
            except TypeError:
                card_errors.append(f"{where}: \"{label}\" muss ein Text sein.")
                return ""

        def list_field(name: str, fn) -> list[str]:
            try:
                return fn(c.get(name))
            except TypeError:
                card_errors.append(f"{where}: \"{name}\" muss eine Liste von Texten sein.")
                return []

        question = text_field("question", "question")
        answer = text_field("answer", "answer")
        explanation = text_field("explanation", "explanation")
        chapter = text_field("chapter", "chapter")
        correct = list_field("correct", _text_list)
        wrong = list_field("wrong", _text_list)
        tags = list_field("tags", _tag_list)

        # Optionale Variante: "options" + "correct" als Index/Indizes
        options = c.get("options")
        if isinstance(options, list) and options and not wrong:
            try:
                opts = _text_list(options)
                raw_corr = c.get("correct")
                idxs = raw_corr if isinstance(raw_corr, list) else [raw_corr]
                if all(isinstance(i, int) and not isinstance(i, bool) for i in idxs) and idxs:
                    correct = [opts[i] for i in idxs if 0 <= i < len(opts)]
                if not correct and answer:
                    correct = [answer] if answer in opts else []
                if correct:
                    wrong = [o for o in opts if o not in correct]
            except (TypeError, IndexError):
                card_errors.append(f"{where}: \"options\" konnte nicht gelesen werden.")

        if not question:
            card_errors.append(f"{where}: \"question\" fehlt oder ist leer.")
        if not answer and not correct:
            card_errors.append(f"{where}: \"answer\" fehlt oder ist leer.")

        folded_correct = {_fold(x) for x in (correct or ([answer] if answer else []))}
        clash = [w for w in wrong if _fold(w) in folded_correct]
        if clash:
            card_errors.append(
                f"{where}: „{clash[0]}“ steht gleichzeitig bei den richtigen und falschen Optionen.")

        total = len(correct or [answer]) + len(wrong)
        if wrong and total > MAX_OPTIONS:
            keep = MAX_OPTIONS - len(correct or [answer])
            if keep < 1:
                card_errors.append(f"{where}: zu viele richtige Optionen (max. {MAX_OPTIONS - 1}).")
            else:
                warnings.append(f"{where}: mehr als {MAX_OPTIONS} Optionen – überzählige falsche Optionen ignoriert.")
                wrong = wrong[:keep]

        if card_errors:
            errors.extend(card_errors)
            continue

        fq = _fold(question)
        if fq in seen_questions:
            warnings.append(f"{where}: gleiche Frage wie Karte {seen_questions[fq]}.")
        else:
            seen_questions[fq] = idx

        cid = c.get("id")
        cid = str(cid).strip() if isinstance(cid, (str, int)) and str(cid).strip() else make_card_id(question)
        base, n = cid, 2
        while cid in used_ids:
            cid = f"{base}-{n}"
            n += 1
        used_ids.add(cid)

        cards.append(Card(
            id=cid, question=question, answer=answer, correct=correct, wrong=wrong,
            explanation=explanation, chapter=chapter, tags=tags,
        ))

    if errors:
        if len(errors) > 12:
            errors = errors[:12] + [f"… und {len(errors) - 12} weitere Fehler."]
        raise FormatError(errors)
    return CardSet(title=title, description=description, cards=cards), warnings


def load_file(path: str) -> tuple[CardSet, list[str]]:
    import os
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="cp1252") as f:
            text = f.read()
    except OSError as e:
        raise FormatError([f"Datei konnte nicht gelesen werden: {e.strerror or e}"])
    stem = os.path.splitext(os.path.basename(path))[0]
    return parse_text(text, fallback_title=stem)
