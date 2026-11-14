"""Dialoge: KI-Prompt, Einfügen, Einstellungen, Tastenkürzel, Import-Konflikt."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLineEdit,
                               QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget)

from .. import __version__
from ..core.cardformat import FormatError, parse_text
from ..core.prompt import DIFFICULTIES, LANGUAGES, build_prompt
from .widgets import Segmented, ToggleSwitch, button, card, divider, hbox, label, set_prop


class BaseDialog(QDialog):
    def __init__(self, parent, title: str, width: int = 640):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(width)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(26, 22, 26, 22)
        self.lay.setSpacing(12)
        t = label(title, "h2")
        self.lay.addWidget(t)


# ------------------------------------------------------------------ Prompt

class PromptDialog(BaseDialog):
    MC = {"all": "Alle Karten", "most": "Die meisten", "none": "Keine (nur Karteikarten)"}

    def __init__(self, parent, storage):
        super().__init__(parent, "KI-Prompt erstellen", 760)
        self.storage = storage
        self.lay.addWidget(label(
            "Remmy schreibt dir einen Prompt, mit dem ChatGPT, Claude, Gemini & Co. ein passendes "
            "Lernset erzeugen. Prompt kopieren, in die KI einfügen, Antwort kopieren und in Remmy "
            "auf „Einfügen“ klicken.", "muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("z. B. Beschaffungslogistik: Bestellverfahren, ABC-/XYZ-Analyse, Bestellmenge")
        self.count = QSpinBox()
        self.count.setRange(5, 300)
        self.count.setValue(30)
        self.count.setSuffix(" Karten")
        self.diff = QComboBox()
        for k, v in DIFFICULTIES.items():
            self.diff.addItem(v.split(" – ")[0], k)
        self.diff.setCurrentIndex(1)
        self.mc = QComboBox()
        for k, v in self.MC.items():
            self.mc.addItem(v, k)
        self.lang = QComboBox()
        for k, v in LANGUAGES.items():
            self.lang.addItem(v, k)
        self.extra = QLineEdit()
        self.extra.setPlaceholderText("optional, z. B. „mit Rechenbeispielen“ oder „Fokus auf Kapitel 3“")
        self.material = QCheckBox("Ich hänge mein Skript / meine Notizen an – nur daraus Fragen erstellen")
        self.material.setCursor(Qt.PointingHandCursor)

        grid.addWidget(label("THEMA", "caps"), 0, 0, 1, 4)
        grid.addWidget(self.topic, 1, 0, 1, 4)
        for col, (t, w) in enumerate((("ANZAHL", self.count), ("SCHWIERIGKEIT", self.diff),
                                       ("MULTIPLE CHOICE", self.mc), ("SPRACHE", self.lang))):
            grid.addWidget(label(t, "caps"), 2, col)
            grid.addWidget(w, 3, col)
        grid.addWidget(label("ZUSATZWÜNSCHE", "caps"), 4, 0, 1, 4)
        grid.addWidget(self.extra, 5, 0, 1, 4)
        for r in (2, 4):
            grid.setRowMinimumHeight(r, 26)
        self.lay.addLayout(grid)
        self.lay.addWidget(self.material)

        self.lay.addWidget(label("VORSCHAU", "caps"))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPixelSize(12)
        self.preview.setFont(f)
        self.preview.setMinimumHeight(220)
        self.lay.addWidget(self.preview, 1)

        self.lay.addWidget(label("Tipp: Bei mehr als ~60 Karten brechen manche KIs ab. Dann einfach "
                                 "„Mach weiter mit neuen Karten“ schreiben und die Antwort ebenfalls "
                                 "einfügen – Remmy ergänzt das bestehende Set.", "small", wrap=True))
        close = button("Schließen", "ghost")
        close.clicked.connect(self.reject)
        self.copy_btn = button("Prompt kopieren", "primary", "copy", "on_accent")
        self.copy_btn.clicked.connect(self.copy)
        self.lay.addLayout(hbox(None, close, self.copy_btn))

        for w in (self.topic, self.extra):
            w.textChanged.connect(self.update_preview)
        self.count.valueChanged.connect(self.update_preview)
        for w in (self.diff, self.mc, self.lang):
            w.currentIndexChanged.connect(self.update_preview)
        self.material.toggled.connect(self.update_preview)
        self.update_preview()
        self.topic.setFocus()
        self.resize(780, 760)

    def text(self) -> str:
        return build_prompt(self.topic.text(), self.count.value(), self.diff.currentData(),
                            self.mc.currentData(), self.lang.currentData(), self.extra.text(),
                            self.material.isChecked())

    def update_preview(self, *_):
        sb = self.preview.verticalScrollBar().value()
        self.preview.setPlainText(self.text())
        self.preview.verticalScrollBar().setValue(sb)

    def copy(self):
        if not self.topic.text().strip() and not self.material.isChecked():
            set_prop(self.topic, "error", True)
            self.topic.setFocus()
            self.topic.setPlaceholderText("Bitte ein Thema eintragen (oder Material anhängen)")
            return
        QGuiApplication.clipboard().setText(self.text())
        self.parent().toast("Prompt kopiert – jetzt in die KI einfügen")
        self.accept()


# ------------------------------------------------------------------ Einfügen

class PasteDialog(BaseDialog):
    def __init__(self, parent):
        super().__init__(parent, "KI-Antwort einfügen", 720)
        self.result = None
        self.lay.addWidget(label(
            "Füge die komplette Antwort der KI ein – Text drumherum und Codeblöcke werden "
            "automatisch entfernt.", "muted", wrap=True))
        self.edit = QPlainTextEdit()
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPixelSize(12)
        self.edit.setFont(f)
        self.edit.setPlaceholderText('{\n  "remmy": 1,\n  "title": "…",\n  "cards": [ … ]\n}')
        self.edit.setMinimumHeight(300)
        self.edit.textChanged.connect(self._clear_error)
        self.lay.addWidget(self.edit, 1)
        self.error = label("", "bad", wrap=True, selectable=True)
        self.error.hide()
        self.lay.addWidget(self.error)
        clip = button("Aus Zwischenablage", None, "clipboard")
        clip.clicked.connect(self.from_clipboard)
        cancel = button("Abbrechen", "ghost")
        cancel.clicked.connect(self.reject)
        self.ok = button("Importieren", "primary")
        self.ok.clicked.connect(self.try_import)
        self.lay.addLayout(hbox(clip, None, cancel, self.ok))
        text = QGuiApplication.clipboard().text()
        if text and ("{" in text and "question" in text or "\"cards\"" in text or "\"frage\"" in text.lower()):
            self.edit.setPlainText(text)
        self.resize(760, 620)
        self.edit.setFocus()

    def from_clipboard(self):
        self.edit.setPlainText(QGuiApplication.clipboard().text())

    def _clear_error(self):
        self.error.hide()

    def try_import(self):
        try:
            self.result = parse_text(self.edit.toPlainText(), fallback_title="Eingefügtes Set")
        except FormatError as e:
            self.error.setText("\n".join(e.errors))
            self.error.show()
            return
        self.accept()


# ------------------------------------------------------------ Einstellungen

class SettingsDialog(BaseDialog):
    THEMES = {"system": "Wie Windows", "light": "Hell", "dark": "Dunkel"}

    def __init__(self, parent, storage):
        super().__init__(parent, "Einstellungen", 560)
        self.storage = storage
        s = storage.settings
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        self.theme = QComboBox()
        for k, v in self.THEMES.items():
            self.theme.addItem(v, k)
        self.theme.setCurrentIndex(max(0, self.theme.findData(s.get("theme", "system"))))
        self.requeue = QCheckBox("„Nicht gewusst“-Karten in derselben Sitzung wiederholen")
        self.requeue.setChecked(bool(s.get("requeue_wrong", True)))
        grid.addWidget(label("Design"), 0, 0)
        grid.addWidget(self.theme, 0, 1)
        grid.setColumnStretch(1, 1)
        self.lay.addLayout(grid)
        self.lay.addSpacing(4)
        self.lay.addWidget(self.requeue)
        self.lay.addWidget(label("Die Karte kommt nach ein paar anderen Karten noch einmal (max. 2×). "
                                 "Für das Leitner-System zählt nur die erste Bewertung.", "small", wrap=True))
        self.lay.addSpacing(6)
        self.lay.addWidget(divider())
        self.lay.addSpacing(4)
        pet_row = QHBoxLayout()
        pet_txt = QVBoxLayout()
        pet_txt.setSpacing(2)
        pet_txt.addWidget(label("Pet Mode", "h3"))
        pet_txt.addWidget(label("Ein kleines Pixel-Haustier lebt unten am Fensterrand. Mit Tokens aus deinen Lerndurchläufen "
                                "kaufst du Snacks, Spielzeug, Rückzugsorte und Lebensräume. Tokens sammelst du "
                                "auch, während der Modus aus ist.", "small", wrap=True))
        pet_row.addLayout(pet_txt, 1)
        self.pet_mode = ToggleSwitch(bool(s.get("pet_mode", False)))
        pet_row.addWidget(self.pet_mode, 0, Qt.AlignTop)
        self.lay.addLayout(pet_row)
        self.pet_opts = QWidget()
        po = QGridLayout(self.pet_opts)
        po.setContentsMargins(0, 4, 0, 0)
        po.setHorizontalSpacing(16)
        po.setVerticalSpacing(8)
        po.addWidget(label("Platz im Fenster"), 0, 0)
        self.pet_side = Segmented({"left": "Links", "right": "Rechts"}, s.get("pet_side", "right"))
        po.addWidget(self.pet_side, 0, 1, Qt.AlignRight)
        calm_txt = QVBoxLayout()
        calm_txt.setSpacing(2)
        calm_txt.addWidget(label("Ruhiger Modus"))
        calm_txt.addWidget(label("In Bibliothek und Set-Ansicht döst dein Tier meist und läuft nur selten ein "
                                 "paar Schritte. Die große Haustier-Seite bleibt lebendig.", "small", wrap=True))
        po.addLayout(calm_txt, 1, 0)
        self.pet_calm = ToggleSwitch(bool(s.get("pet_calm", True)))
        po.addWidget(self.pet_calm, 1, 1, Qt.AlignRight | Qt.AlignTop)
        po.setColumnStretch(0, 1)
        self.lay.addWidget(self.pet_opts)
        self.pet_opts.setVisible(self.pet_mode.isChecked())
        self.pet_mode.toggled.connect(self._pet_toggled)
        self.lay.addSpacing(6)
        self.lay.addWidget(divider())
        self.lay.addSpacing(4)
        self.lay.addWidget(label("Daten sichern", "h3"))
        self.lay.addWidget(label("Eine Sicherung enthält alles: Lernsets, Fortschritt, Prüfungen, Haustier, "
                                 "Tokens, Gekauftes und Einstellungen. Damit nimmst du deinen Stand auf einen "
                                 "neuen Rechner mit. Für Updates brauchst du sie nicht – dabei bleiben deine "
                                 "Daten ohnehin erhalten.", "small", wrap=True))
        exp = button("Sicherung exportieren …", None, "export")
        imp = button("Sicherung importieren …", None, "import")
        exp.clicked.connect(self._export_backup)
        imp.clicked.connect(self._import_backup)
        self.lay.addLayout(hbox(exp, imp, None))
        open_btn = button("Datenordner öffnen", "link", tip=storage.root)
        open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(storage.root)))
        self.lay.addLayout(hbox(open_btn, None))
        self.lay.addSpacing(6)
        self.lay.addWidget(divider())
        self.lay.addWidget(label(f"Remmy {__version__} · Schrift: Inter (SIL Open Font License)", "small"))
        cancel = button("Abbrechen", "ghost")
        cancel.clicked.connect(self.reject)
        ok = button("Speichern", "primary")
        ok.clicked.connect(self.save)
        self.lay.addLayout(hbox(None, cancel, ok))

    def _export_backup(self):
        win = self.parent()
        if win is not None and hasattr(win, "export_backup"):
            win.export_backup()

    def _import_backup(self):
        win = self.parent()
        if win is not None and hasattr(win, "import_backup") and win.import_backup():
            # Einstellungen kamen aus der Sicherung – den Dialog nicht mehr speichern
            self.reject()

    def _pet_toggled(self, on: bool):
        self.pet_opts.setVisible(on)
        QTimer.singleShot(0, self._fit)

    def _fit(self):
        lay = self.layout()
        lay.activate()
        w = max(self.width(), self.minimumWidth())
        h = lay.heightForWidth(w) if lay.hasHeightForWidth() else lay.sizeHint().height()
        self.setMinimumHeight(h)
        self.resize(w, h)

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()

    def save(self):
        s = self.storage.settings
        s["theme"] = self.theme.currentData()
        s["requeue_wrong"] = self.requeue.isChecked()
        s["pet_mode"] = self.pet_mode.isChecked()
        s["pet_side"] = self.pet_side.value()
        s["pet_calm"] = self.pet_calm.isChecked()
        self.storage.save_settings()
        self.accept()


# ------------------------------------------------------------ Tastenkürzel

SHORTCUTS = [
    ("Überall", [("Strg+O", "Lerndatei importieren"), ("Strg+Umschalt+V", "KI-Antwort einfügen"),
                 ("Strg+P", "KI-Prompt erstellen"), ("Strg+N", "Neues Set (im Editor: neue Karte)"),
                 ("Strg+D", "Hell/Dunkel umschalten"), ("Strg+,", "Einstellungen"),
                 ("Strg+T", "Haustier (Pet Mode)"),
                 ("F1", "Diese Übersicht"), ("Esc", "Zurück")]),
    ("Set-Seite", [("Enter", "Sitzung bzw. Prüfung starten"), ("Strg+1 … 4", "Lernen · Prüfung · Statistik · Karten")]),
    ("Lernen", [("Leertaste / Enter", "Antwort zeigen · prüfen · weiter"),
                ("1 · 2 · 3", "Nicht gewusst · teilweise · gewusst"),
                ("1 – 8", "Multiple-Choice-Option wählen"), ("S", "Karte auf später verschieben"),
                ("Strg+Z", "Letzte Aktion rückgängig"),
                ("Esc", "Pausieren (Fortschritt bleibt)")]),
    ("Editor", [("Strg+S", "Speichern"), ("Strg+N", "Neue Karte"), ("Entf", "Karte löschen (in der Liste)")]),
]


class ShortcutsDialog(BaseDialog):
    def __init__(self, parent):
        super().__init__(parent, "Tastenkürzel", 560)
        for section, items in SHORTCUTS:
            self.lay.addSpacing(4)
            self.lay.addWidget(label(section.upper(), "caps"))
            grid = QGridLayout()
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(6)
            for r, (k, v) in enumerate(items):
                kl = label(k, "kbd")
                kl.setAlignment(Qt.AlignCenter)
                grid.addWidget(kl, r, 0, Qt.AlignLeft)
                grid.addWidget(label(v), r, 1)
            grid.setColumnMinimumWidth(0, 150)
            grid.setColumnStretch(1, 1)
            self.lay.addLayout(grid)
        ok = button("Schließen", "primary")
        ok.clicked.connect(self.accept)
        self.lay.addSpacing(6)
        self.lay.addLayout(hbox(None, ok))


# ------------------------------------------------------------ Import-Konflikt

class ImportConflictDialog(BaseDialog):
    """Rückgabe über .choice: 'merge' | 'replace' | 'new' | None"""

    def __init__(self, parent, title: str, existing_n: int, incoming_n: int):
        super().__init__(parent, "Set existiert bereits", 560)
        self.choice = None
        self.lay.addWidget(label(f"In deiner Bibliothek gibt es schon „{title}“ ({existing_n} Karten). "
                                 f"Die neue Datei enthält {incoming_n} Karten. Was möchtest du tun?",
                                 None, wrap=True))
        for key, head, sub, kind in (
            ("merge", "Ergänzen", "Neue Karten anhängen, gleiche Karten aktualisieren. Fortschritt bleibt.", "primary"),
            ("replace", "Ersetzen", "Inhalt komplett austauschen. Fortschritt gleicher Karten bleibt.", None),
            ("new", "Als neues Set", "Beide Sets getrennt behalten.", None),
        ):
            f, l = card((16, 12, 16, 12), 2, obj="Soft", layout="h")
            txt = QVBoxLayout()
            txt.setSpacing(2)
            txt.addWidget(label(head, "h3"))
            txt.addWidget(label(sub, "small", wrap=True))
            l.addLayout(txt, 1)
            b = button(head, kind)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            l.addWidget(b, 0, Qt.AlignVCenter)
            self.lay.addWidget(f)
        cancel = button("Abbrechen", "ghost")
        cancel.clicked.connect(self.reject)
        self.lay.addLayout(hbox(None, cancel))

    def _pick(self, k):
        self.choice = k
        self.accept()
