"""Komplette Sicherung aller Daten in eine Datei (.remmy) und Wiederherstellung.

Eine Sicherung ist ein ZIP-Archiv:

    manifest.json        Formatkennung, Version, Zusammenfassung
    settings.json        Einstellungen
    pet.json             Haustier, Tokens, Gekauftes
    sets/<id>.json       Lernsets
    progress/<id>.json   Lernfortschritt je Set

Neuere Remmy-Versionen können ältere Sicherungen lesen (Feld ``version``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime

from .. import __version__

FORMAT = "remmy-backup"
VERSION = 1
EXTENSION = ".remmy"
SAFETY_DIR = "Sicherungen"           # Unterordner im Datenordner
_NAME = re.compile(r"^(sets|progress)/[A-Za-z0-9._-]{1,120}\.json$")
_TOP = {"settings.json", "pet.json"}
MAX_FILE = 20 * 1024 * 1024           # Schutz vor kaputten/riesigen Archiven


class BackupError(Exception):
    """Sicherung kann nicht gelesen werden – Text ist für die Oberfläche gedacht."""


@dataclass
class BackupInfo:
    created: str
    app_version: str
    sets: int
    cards: int
    tokens: int
    animal: str
    pet_name: str

    def created_text(self) -> str:
        try:
            return datetime.fromisoformat(self.created).strftime("%d.%m.%Y, %H:%M Uhr")
        except ValueError:
            return self.created or "unbekannt"


def _summary(root: str) -> dict:
    sets = cards = 0
    sets_dir = os.path.join(root, "sets")
    if os.path.isdir(sets_dir):
        for name in os.listdir(sets_dir):
            if name.endswith(".json") and not name.startswith("."):
                try:
                    with open(os.path.join(sets_dir, name), encoding="utf-8") as f:
                        d = json.load(f)
                    cards += len(d.get("cards", [])) if isinstance(d, dict) else 0
                    sets += 1
                except (OSError, ValueError):
                    pass
    tokens, animal, name = 0, "", ""
    try:
        with open(os.path.join(root, "pet.json"), encoding="utf-8") as f:
            p = json.load(f)
        if isinstance(p, dict):
            tokens = int(p.get("tokens", 0)) if isinstance(p.get("tokens"), (int, float)) else 0
            animal = str(p.get("animal") or "")
            name = str((p.get("names") or {}).get(animal, "")) if isinstance(p.get("names"), dict) else ""
    except (OSError, ValueError):
        pass
    return {"sets": sets, "cards": cards, "tokens": tokens, "animal": animal, "pet_name": name}


def _files(root: str) -> list[str]:
    """Relative Pfade aller zu sichernden Dateien."""
    out = [n for n in sorted(_TOP) if os.path.isfile(os.path.join(root, n))]
    for sub in ("sets", "progress"):
        d = os.path.join(root, sub)
        if os.path.isdir(d):
            for name in sorted(os.listdir(d)):
                rel = f"{sub}/{name}"
                if _NAME.match(rel) and not name.startswith("."):
                    out.append(rel)
    return out


def export_backup(root: str, dest: str) -> BackupInfo:
    """Schreibt eine Sicherung des Datenordners ``root`` nach ``dest``."""
    summary = _summary(root)
    manifest = {"format": FORMAT, "version": VERSION, "app_version": __version__,
                "created": datetime.now().isoformat(timespec="seconds"), **summary}
    os.makedirs(os.path.dirname(os.path.abspath(dest)) or ".", exist_ok=True)
    tmp = dest + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            for rel in _files(root):
                z.write(os.path.join(root, *rel.split("/")), rel)
        os.replace(tmp, dest)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise BackupError(f"Sicherung konnte nicht gespeichert werden: {e.strerror or e}")
    return _info(manifest)


def _info(m: dict) -> BackupInfo:
    def num(k):
        v = m.get(k, 0)
        return int(v) if isinstance(v, (int, float)) else 0
    return BackupInfo(created=str(m.get("created", "")), app_version=str(m.get("app_version", "")),
                      sets=num("sets"), cards=num("cards"), tokens=num("tokens"),
                      animal=str(m.get("animal") or ""), pet_name=str(m.get("pet_name") or ""))


def read_backup(path: str) -> BackupInfo:
    """Prüft eine Sicherungsdatei und liefert ihre Zusammenfassung."""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "manifest.json" not in names:
                raise BackupError("Das ist keine Remmy-Sicherung (manifest.json fehlt).")
            m = json.loads(z.read("manifest.json").decode("utf-8"))
            if not isinstance(m, dict) or m.get("format") != FORMAT:
                raise BackupError("Das ist keine Remmy-Sicherung.")
            if not isinstance(m.get("version"), int) or m["version"] > VERSION:
                raise BackupError("Diese Sicherung stammt aus einer neueren Remmy-Version. "
                                  "Bitte zuerst Remmy aktualisieren.")
            for info in z.infolist():
                if info.filename == "manifest.json" or info.is_dir():
                    continue
                if info.filename not in _TOP and not _NAME.match(info.filename):
                    raise BackupError(f"Unerwartete Datei in der Sicherung: {info.filename}")
                if info.file_size > MAX_FILE:
                    raise BackupError(f"Datei in der Sicherung ist zu groß: {info.filename}")
            bad = z.testzip()
            if bad:
                raise BackupError(f"Die Sicherung ist beschädigt ({bad}).")
    except zipfile.BadZipFile:
        raise BackupError("Die Datei ist keine gültige Sicherung oder beschädigt.")
    except (OSError, UnicodeDecodeError, ValueError) as e:
        if isinstance(e, BackupError):
            raise
        raise BackupError(f"Sicherung konnte nicht gelesen werden: {e}")
    return _info(m)


def safety_backup(root: str) -> str:
    """Sichert den aktuellen Stand vor einem Import in den Datenordner."""
    d = os.path.join(root, SAFETY_DIR)
    os.makedirs(d, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = os.path.join(d, f"vor-Import_{stamp}{EXTENSION}")
    export_backup(root, dest)
    # nur die letzten 10 automatischen Sicherungen behalten
    olds = sorted(f for f in os.listdir(d) if f.startswith("vor-Import_") and f.endswith(EXTENSION))
    for f in olds[:-10]:
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass
    return dest


def import_backup(root: str, path: str, keep_settings: tuple[str, ...] = ("geometry",)) -> str:
    """Ersetzt den aktuellen Stand durch die Sicherung. Gibt den Pfad der Vorab-Sicherung zurück.

    Erst wird alles in einen Zwischenordner entpackt und geprüft; erst danach wird
    der Datenordner verändert.
    """
    read_backup(path)
    before = safety_backup(root)
    stage = tempfile.mkdtemp(prefix="remmy-import-", dir=root)
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                n = info.filename
                if n == "manifest.json" or info.is_dir():
                    continue
                data = z.read(n)
                try:
                    json.loads(data.decode("utf-8-sig"))
                except (UnicodeDecodeError, ValueError):
                    raise BackupError(f"Datei in der Sicherung ist beschädigt: {n}")
                target = os.path.join(stage, *n.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as f:
                    f.write(data)
        # Einstellungen: bestimmte Werte (Fenstergröße) vom aktuellen Rechner behalten
        cur = {}
        try:
            with open(os.path.join(root, "settings.json"), encoding="utf-8") as f:
                cur = json.load(f)
        except (OSError, ValueError):
            pass
        new_settings = os.path.join(stage, "settings.json")
        if os.path.exists(new_settings) and isinstance(cur, dict):
            with open(new_settings, encoding="utf-8") as f:
                ns = json.load(f)
            if isinstance(ns, dict):
                for k in keep_settings:
                    if k in cur:
                        ns[k] = cur[k]
                with open(new_settings, "w", encoding="utf-8") as f:
                    json.dump(ns, f, ensure_ascii=False, indent=2)
        # Datenordner ersetzen
        for sub in ("sets", "progress"):
            d = os.path.join(root, sub)
            if os.path.isdir(d):
                for name in os.listdir(d):
                    if name.endswith(".json"):
                        os.remove(os.path.join(d, name))
            os.makedirs(d, exist_ok=True)
            sd = os.path.join(stage, sub)
            if os.path.isdir(sd):
                for name in os.listdir(sd):
                    shutil.copy2(os.path.join(sd, name), os.path.join(d, name))
        for name in _TOP:
            src = os.path.join(stage, name)
            dst = os.path.join(root, name)
            if os.path.exists(src):
                shutil.copy2(src, dst)
            elif os.path.exists(dst):
                os.remove(dst)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return before


def default_name() -> str:
    return f"Remmy-Sicherung_{datetime.now().strftime('%Y-%m-%d')}{EXTENSION}"
