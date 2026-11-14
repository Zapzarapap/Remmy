"""Hauptfenster: Navigation, Import/Export und globale Aktionen."""

from __future__ import annotations

import os
import random

from PySide6.QtCore import QByteArray, QStandardPaths, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NAME
from ..core.cardformat import CardSet, FormatError, load_file
from ..core.session import Exam, StudySession, select_cards
from ..core.storage import Storage
from ..pet.state import PetState, streak_days
from .dialogs import (ImportConflictDialog, PasteDialog, PromptDialog, SettingsDialog,
                      ShortcutsDialog)
from .editor import EditorPage
from .exam import ExamPage
from .library import LibraryPage
from .pet_corner import MiniPet, PetStrip
from .pet_page import PetPage, coin_label
from .setpage import SetPage
from .study import StudyPage
from .theme import apply_theme, make_pixmap, theme
from .widgets import ClickableFrame, Toast, WheelGuard, button, label, refresh_icons

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage):
        super().__init__()
        self.storage = storage
        self.pet = PetState(storage.root)
        self._wheel_guard = WheelGuard(self)
        QApplication.instance().installEventFilter(self._wheel_guard)
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(900, 640)
        self.setAcceptDrops(True)

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Kopfleiste
        top = QWidget()
        top.setObjectName("TopBar")
        top.setAttribute(Qt.WA_StyledBackground, True)
        tl = QHBoxLayout(top)
        tl.setContentsMargins(20, 10, 20, 10)
        tl.setSpacing(6)
        self.back_btn = button("Zurück", "ghost", "back", tip="Zurück (Esc)")
        self.back_btn.clicked.connect(self.go_back)
        tl.addWidget(self.back_btn)
        brand = ClickableFrame()
        brand.setCursor(Qt.PointingHandCursor)
        brand.setToolTip("Zur Bibliothek")
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(4, 0, 4, 0)
        bl.setSpacing(8)
        self.logo = QLabel()
        bl.addWidget(self.logo)
        name = label(APP_NAME)
        name.setObjectName("Brand")
        bl.addWidget(name)
        brand.clicked.connect(self.go_library)
        tl.addWidget(brand)
        tl.addStretch(1)
        self.token_chip = ClickableFrame()
        self.token_chip.setCursor(Qt.PointingHandCursor)
        self.token_chip.setToolTip("Deine Tokens – Klick öffnet dein Haustier (Strg+T)")
        tcl = QHBoxLayout(self.token_chip)
        tcl.setContentsMargins(8, 2, 10, 2)
        self.token_label = coin_label("0", None, 2)
        tcl.addWidget(self.token_label)
        self.token_chip.clicked.connect(self.go_pet)
        tl.addWidget(self.token_chip)
        tl.addSpacing(6)
        self.keys_btn = button("", "icon", "keyboard", tip="Tastenkürzel (F1)")
        self.keys_btn.clicked.connect(self.show_shortcuts)
        self.theme_btn = button("", "icon", "moon", tip="Hell/Dunkel umschalten (Strg+D)")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.settings_btn = button("", "icon", "gear", tip="Einstellungen (Strg+,)")
        self.settings_btn.clicked.connect(self.show_settings)
        for b in (self.keys_btn, self.theme_btn, self.settings_btn):
            b.setFocusPolicy(Qt.NoFocus)
            tl.addWidget(b)
        lay.addWidget(top)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.pet_strip = PetStrip(self)
        self.pet_strip.open_page.connect(self.go_pet)
        self.pet_strip.hide()
        lay.addWidget(self.pet_strip)
        self.library = LibraryPage(self)
        self.setpage = SetPage(self)
        self.study = StudyPage(self)
        self.exam = ExamPage(self)
        self.editor = EditorPage(self)
        self.petpage = PetPage(self)
        for p in (self.library, self.setpage, self.study, self.exam, self.editor, self.petpage):
            self.stack.addWidget(p)

        self.mini = MiniPet(self, root)
        self.mini.hide()
        self._toast = Toast(root)
        self._shortcuts()
        self._update_chrome()
        self.go_library(force=True)

        geo = storage.settings.get("geometry", "")
        if geo:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
            except Exception:
                pass
        else:
            self.resize(1180, 820)

        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(self._system_scheme_changed)
        except Exception:
            pass

    # ---------------------------------------------------------- Allgemeines
    def _shortcuts(self):
        def sc(key, name):
            s = QShortcut(QKeySequence(key), self)
            s.setContext(Qt.WindowShortcut)
            s.activated.connect(lambda n=name: self.on_shortcut(n))
        for key, name in (("Ctrl+O", "import"), ("Ctrl+Shift+V", "paste"), ("Ctrl+P", "prompt"),
                          ("Ctrl+N", "new"), ("Ctrl+D", "theme"), ("Ctrl+,", "settings"),
                          ("F1", "help"), ("Esc", "back"), ("Ctrl+S", "save"),
                          ("Ctrl+T", "pet"), ("Ctrl+1", "tab1"), ("Ctrl+2", "tab2"), ("Ctrl+3", "tab3"), ("Ctrl+4", "tab4")):
            sc(key, name)

    def on_shortcut(self, name: str):
        page = self.stack.currentWidget()
        handler = getattr(page, "handle_shortcut", None)
        if handler and handler(name):
            return
        busy = page in (self.study, self.exam) and name in ("import", "paste", "prompt", "new")
        if busy and page is self.exam and self.exam.running:
            return
        if name == "import":
            self.import_file()
        elif name == "paste":
            self.show_paste_dialog()
        elif name == "prompt":
            self.show_prompt_dialog()
        elif name == "new":
            self.open_editor(None)
        elif name == "theme":
            self.toggle_theme()
        elif name == "pet":
            if self.pet_mode_on and not (page is self.exam and self.exam.running) and page is not self.study:
                self.go_pet()
        elif name == "settings":
            self.show_settings()
        elif name == "help":
            self.show_shortcuts()
        elif name == "back":
            self.go_back()
        elif name.startswith("tab") and page is self.setpage:
            self.setpage.tabbar.setCurrentIndex(int(name[3]) - 1)

    def toast(self, text: str):
        self._toast.show_message(text)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._position_overlays()
        if self._toast.isVisible():
            par = self._toast.parentWidget()
            self._toast.move((par.width() - self._toast.width()) // 2,
                             par.height() - self._toast.height() - 28)

    def confirm(self, title: str, text: str, ok_text: str = "OK", danger: bool = False,
                cancel_text: str = "Abbrechen") -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(f"<b>{title}</b>")
        box.setInformativeText(text)
        ok = box.addButton(ok_text, QMessageBox.AcceptRole)
        cancel = box.addButton(cancel_text, QMessageBox.RejectRole)
        if danger:
            ok.setProperty("kind", "danger-solid")
        else:
            ok.setProperty("kind", "primary")
        box.setDefaultButton(cancel if danger else ok)
        box.setEscapeButton(cancel)
        box.exec()
        return box.clickedButton() is ok

    def notice(self, title: str, text: str):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(title)
        box.setText(f"<b>{title}</b>")
        box.setInformativeText(text)
        box.addButton("OK", QMessageBox.AcceptRole)
        box.exec()

    def _update_chrome(self):
        page = self.stack.currentWidget()
        self.back_btn.setVisible(page is not self.library)
        self.logo.setPixmap(make_pixmap("logo", 22, theme.color("accent")))
        self.theme_btn.setProperty("icon_name", "sun" if theme.dark else "moon")
        refresh_icons(self)
        self.update_pet_overlays()

    def _show(self, page) -> bool:
        cur = self.stack.currentWidget()
        if cur is not page:
            guard = getattr(cur, "can_leave", None)
            if guard and not guard():
                return False
        self.stack.setCurrentWidget(page)
        self._update_chrome()
        return True

    # ------------------------------------------------------------- Haustier
    @property
    def pet_mode_on(self) -> bool:
        return bool(self.storage.settings.get("pet_mode", False))

    def go_pet(self):
        if not self.pet_mode_on:
            return
        if not self._show(self.petpage):
            return
        self.petpage.refresh()

    def pet_changed(self, reload_scene: bool = True):
        """Nach Kauf, Fütterung, Tier-/Namenswechsel: Anzeigen aktualisieren."""
        self.token_label.text_label.setText(str(self.pet.tokens))
        self.pet_strip.refresh(reload_scene)
        self.mini.refresh(reload_scene)
        self.update_pet_overlays()

    def update_pet_overlays(self):
        if not hasattr(self, "pet_strip"):
            return
        on = self.pet_mode_on
        has = on and self.pet.has_pet
        page = self.stack.currentWidget()
        self.token_chip.setVisible(on)
        self.token_label.text_label.setText(str(self.pet.tokens))
        show_strip = has and page in (self.library, self.setpage)
        show_mini = has and page in (self.study, self.exam)
        if show_strip and not self.pet_strip.isVisible():
            self.pet_strip.refresh()
        if show_mini and not self.mini.isVisible():
            self.mini.refresh()
        self.pet_strip.setVisible(show_strip)
        self.mini.setVisible(show_mini)
        self._position_overlays()

    def _position_overlays(self):
        if not hasattr(self, "mini"):
            return
        root = self.centralWidget()
        self.mini.adjustSize()
        left = self.storage.settings.get("pet_side", "right") == "left"
        x = 14 if left else root.width() - self.mini.width() - 14
        self.mini.move(x, root.height() - self.mini.height() - 8)
        self.mini.raise_()
        self._toast.raise_()

    def earn_for_cards(self, delta: int):
        """Tokens für bewertete Karten (negativ bei Rückgängig)."""
        got = self.pet.earn(delta)
        self.token_label.text_label.setText(str(self.pet.tokens))
        if got > 0 and self.pet_mode_on and self.mini.isVisible():
            self.mini.scene.card_done(got)
        return got

    def reward_session(self, rated: int) -> dict:
        r = self.pet.session_reward(rated, streak_days(self.storage.activity()))
        self.token_label.text_label.setText(str(self.pet.tokens))
        total = r["session"] + r["streak"]
        if self.pet_mode_on and self.mini.isVisible():
            self.mini.scene.celebrate(total + rated)
        return r

    def reward_exam(self, answered: int, passed: bool) -> int:
        n = self.pet.exam_reward(answered, passed)
        self.token_label.text_label.setText(str(self.pet.tokens))
        if self.pet_mode_on and self.mini.isVisible():
            self.mini.scene.celebrate(n)
        return n

    # ------------------------------------------------------------ Navigation
    def go_library(self, force: bool = False):
        if not self._show(self.library) and not force:
            return
        self.library.refresh()
        self.library.setFocus()

    def go_back(self):
        page = self.stack.currentWidget()
        handler = getattr(page, "handle_escape", None)
        if handler and handler():
            return
        if page is not self.library:
            self.go_library()

    def open_set(self, set_id: str, tab: str | None = None, keep_tab: bool = False):
        if self.storage.load_set(set_id) is None:
            self.toast("Set nicht gefunden")
            self.go_library(force=True)
            return
        if not self._show(self.setpage):
            return
        same = self.setpage.set_id == set_id
        self.storage.settings["last_set"] = set_id
        self.storage.save_settings()
        self.setpage.load(set_id, tab if tab else (False if (keep_tab and same) else None))
        self.setpage.focus_default()

    def open_editor(self, set_id: str | None, card_id: str | None = None):
        if not self._show(self.editor):
            return
        self.editor.load(set_id, card_id)

    # --------------------------------------------------------------- Lernen
    def start_study(self, set_id: str, cards, mode: str, scope: str, graded: bool = True):
        s = StudySession.create(cards, mode, scope, bool(self.storage.settings.get("requeue_wrong", True)),
                                graded=graded)
        if not self._show(self.study):
            return
        self.storage.settings["last_set"] = set_id
        self.storage.save_settings()
        self.study.begin(set_id, s)

    def resume_study(self, set_id: str):
        cs = self.storage.load_set(set_id)
        prog = self.storage.load_progress(set_id)
        s = StudySession.from_dict(prog.session or {}, cs) if cs else None
        if s is None:
            prog.session = None
            self.storage.save_progress(set_id, prog)
            self.toast("Die Sitzung konnte nicht fortgesetzt werden")
            self.open_set(set_id)
            return
        if not self._show(self.study):
            return
        self.study.begin(set_id, s)

    def quick_study(self, set_id: str):
        cs = self.storage.load_set(set_id)
        prog = self.storage.load_progress(set_id)
        if cs is None:
            return
        if prog.session:
            self.resume_study(set_id)
            return
        st = self.storage.settings
        mode = st.get("study_mode", "flash")
        if cs.mc_count == 0:
            mode = "flash"
        cards = select_cards(cs, prog, "due", count=int(st.get("session_size", 20)),
                             shuffle=bool(st.get("shuffle", True)))
        if not cards:
            return
        self.start_study(set_id, cards, mode, "due")

    def practice_ids(self, set_id: str, ids: list[str], mode: str | None = None):
        cs = self.storage.load_set(set_id)
        if cs is None:
            return
        cards = [c for c in (cs.card(i) for i in ids) if c is not None]
        if not cards:
            return
        random.shuffle(cards)
        mode = mode or self.storage.settings.get("study_mode", "flash")
        if cs.mc_count == 0:
            mode = "flash"
        self.start_study(set_id, cards, mode, "list", graded=False)

    def start_exam(self, set_id, count, kind, chapters, tags, minutes):
        cs = self.storage.load_set(set_id)
        ex = Exam.create(cs, count, kind, chapters, tags, minutes)
        if not ex.questions:
            self.toast("Keine passenden Fragen gefunden")
            return
        if not self._show(self.exam):
            return
        self.exam.begin(set_id, ex)

    # --------------------------------------------------------------- Import
    def _documents_dir(self) -> str:
        return QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser("~")

    def import_file(self, path: str | None = None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, "Lerndatei importieren", self._documents_dir(),
                "Remmy-Lernsets (*.json *.txt);;Alle Dateien (*)")
            if not path:
                return
        try:
            cs, warns = load_file(path)
        except FormatError as e:
            self._show_errors(os.path.basename(path), e.errors)
            return
        self.import_cardset(cs, warns)

    def show_paste_dialog(self):
        dlg = PasteDialog(self)
        if dlg.exec() and dlg.result:
            cs, warns = dlg.result
            self.import_cardset(cs, warns)

    def _show_errors(self, source: str, errors: list[str]):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Import nicht möglich")
        box.setText(f"<b>„{source}“ ist kein gültiges Remmy-Set.</b>")
        box.setInformativeText("\n\n".join(errors[:8]) + "\n\nTipp: Lass die KI ihre Antwort mit "
                               "dem Remmy-Prompt neu erzeugen oder korrigiere die genannte Stelle.")
        box.exec()

    def import_cardset(self, cs: CardSet, warnings: list[str]) -> str | None:
        st = self.storage
        existing = st.find_by_title(cs.title)
        if existing:
            old = st.load_set(existing)
            dlg = ImportConflictDialog(self, cs.title, len(old.cards), len(cs.cards))
            if not dlg.exec() or not dlg.choice:
                return None
            if dlg.choice == "merge":
                added, updated = st.merge_into(existing, cs)
                set_id = existing
                msg = f"{added} neue Karten hinzugefügt" + (f", {updated} aktualisiert" if updated else "")
            elif dlg.choice == "replace":
                st.replace_set(existing, cs)
                set_id = existing
                msg = f"„{cs.title}“ ersetzt ({len(cs.cards)} Karten)"
            else:
                set_id = st.add_set(cs)
                msg = f"„{cs.title}“ als neues Set importiert"
        else:
            set_id = st.add_set(cs)
            msg = f"„{cs.title}“ importiert · {len(cs.cards)} Karten"
        if not self._show(self.setpage):
            self.toast(msg)
            return set_id
        self.open_set(set_id)
        self.toast(msg)
        if warnings:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Information)
            box.setWindowTitle("Hinweise zum Import")
            box.setText(f"<b>Import erfolgreich – mit {len(warnings)} Hinweis{'en' if len(warnings) != 1 else ''}:</b>")
            box.setInformativeText("\n".join(warnings[:12]) + ("\n…" if len(warnings) > 12 else ""))
            box.exec()
        return set_id

    def load_example(self):
        self.import_file(os.path.join(ASSETS, "beispiel.json"))

    def export_set(self, set_id: str):
        cs = self.storage.load_set(set_id)
        if cs is None:
            return
        safe = "".join(ch for ch in cs.title if ch not in '\\/:*?"<>|').strip() or "Lernset"
        path, _ = QFileDialog.getSaveFileName(self, "Set exportieren",
                                              os.path.join(self._documents_dir(), f"{safe}.json"),
                                              "Remmy-Lernset (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(cs.to_json())
        except OSError as e:
            self.notice("Export fehlgeschlagen", str(e))
            return
        self.toast(f"Exportiert: {os.path.basename(path)}")

    # ------------------------------------------------------------ Sicherung
    def export_backup(self, path: str | None = None) -> bool:
        from ..core.backup import EXTENSION, BackupError, default_name, export_backup
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Sicherung exportieren",
                                                  os.path.join(self._documents_dir(), default_name()),
                                                  f"Remmy-Sicherung (*{EXTENSION})")
            if not path:
                return False
        if not path.lower().endswith(EXTENSION):
            path += EXTENSION
        try:
            info = export_backup(self.storage.root, path)
        except BackupError as e:
            self.notice("Export fehlgeschlagen", str(e))
            return False
        self.toast(f"Gesichert: {info.sets} Sets · {os.path.basename(path)}")
        return True

    def import_backup(self, path: str | None = None, confirm: bool = True) -> bool:
        from ..core.backup import EXTENSION, BackupError, import_backup, read_backup
        from ..pet.catalog import ANIMAL_NAMES
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Sicherung importieren", self._documents_dir(),
                                                  f"Remmy-Sicherung (*{EXTENSION});;Alle Dateien (*)")
            if not path:
                return False
        try:
            info = read_backup(path)
        except BackupError as e:
            self.notice("Import nicht möglich", str(e))
            return False
        if self.stack.currentWidget() is self.exam and self.exam.running:
            self.toast("Bitte erst die Prüfung beenden")
            return False
        lines = [f"Erstellt: {info.created_text()}" + (f" (Remmy {info.app_version})" if info.app_version else ""),
                 f"{info.sets} {'Lernset' if info.sets == 1 else 'Lernsets'} mit {info.cards} Karten"]
        if info.animal:
            name = f" „{info.pet_name}“" if info.pet_name else ""
            lines.append(f"Haustier: {ANIMAL_NAMES.get(info.animal, info.animal)}{name} · {info.tokens} Tokens")
        elif info.tokens:
            lines.append(f"{info.tokens} Tokens")
        text = ("\n".join(lines) + "\n\nDein aktueller Stand wird dabei vollständig ersetzt. "
                "Vorher legt Remmy automatisch eine Sicherung davon an (Ordner „Sicherungen“).")
        if confirm and not self.confirm("Sicherung importieren?", text, "Importieren"):
            return False
        # laufende Sitzung speichern/verlassen, bevor die Daten ausgetauscht werden
        if self.stack.currentWidget() is self.editor:
            self.editor.dirty = False
        self.stack.setCurrentWidget(self.library)
        try:
            import_backup(self.storage.root, path)
        except (BackupError, OSError) as e:
            self.notice("Import fehlgeschlagen", f"{e}\n\nDein bisheriger Stand ist unverändert bzw. liegt "
                                                 "im Ordner „Sicherungen“.")
            self.reload_all_data()
            return False
        self.reload_all_data()
        self.toast(f"Sicherung importiert · {info.sets} Sets" + (f" · {self.pet.name} ist da" if self.pet.has_pet else ""))
        return True

    def reload_all_data(self):
        self.storage.reload()
        self.pet.reload()
        self.setpage.set_id = ""
        apply_theme(QApplication.instance(), self.storage.settings.get("theme", "system"))
        self.pet_strip.refresh()
        self.go_library(force=True)
        self.pet_changed()
        refresh_icons(self)

    # ------------------------------------------------------------- Verwalten
    def reset_progress(self, set_id: str):
        cs = self.storage.load_set(set_id)
        if cs and self.confirm("Fortschritt zurücksetzen?",
                               f"Alle Karten von „{cs.title}“ kommen zurück auf „neu“. "
                               "Prüfungsergebnisse und Statistik der Tage bleiben erhalten.",
                               "Zurücksetzen", danger=True):
            self.storage.reset_progress(set_id)
            self._refresh_current()
            self.toast("Fortschritt zurückgesetzt")

    def delete_set(self, set_id: str):
        cs = self.storage.load_set(set_id)
        if cs and self.confirm("Set löschen?",
                               f"„{cs.title}“ und der gesamte Lernfortschritt werden gelöscht. "
                               "Das lässt sich nicht rückgängig machen – exportiere das Set vorher, "
                               "wenn du es behalten willst.", "Löschen", danger=True):
            self.storage.delete_set(set_id)
            self.go_library(force=True)
            self.toast(f"„{cs.title}“ gelöscht")

    def _refresh_current(self):
        page = self.stack.currentWidget()
        if page is self.library:
            self.library.refresh()
        elif page is self.setpage:
            self.setpage.refresh()

    # -------------------------------------------------------------- Dialoge
    def show_prompt_dialog(self):
        PromptDialog(self, self.storage).exec()

    def show_settings(self):
        old = self.storage.settings.get("theme")
        old_pet = self.pet_mode_on
        if SettingsDialog(self, self.storage).exec():
            if self.storage.settings.get("theme") != old:
                self.apply_theme()
            self._refresh_current()
            self.pet_strip.refresh(reload_scene=False)
            self.update_pet_overlays()
            if self.pet_mode_on and not old_pet:
                if not self.pet.has_pet:
                    self.go_pet()
                else:
                    self.toast(f"Pet Mode an – {self.pet.name} ist wieder da")
            elif old_pet and not self.pet_mode_on and self.stack.currentWidget() is self.petpage:
                self.go_library()

    def show_shortcuts(self):
        ShortcutsDialog(self).exec()

    def toggle_theme(self):
        self.storage.settings["theme"] = "light" if theme.dark else "dark"
        self.storage.save_settings()
        self.apply_theme()

    def apply_theme(self):
        apply_theme(QApplication.instance(), self.storage.settings.get("theme", "system"))
        self._update_chrome()
        refresh_icons(self)
        self._refresh_current()
        self.pet_changed()
        if self.stack.currentWidget() is self.petpage:
            self.petpage.refresh()
        for w in self.findChildren(QWidget):
            w.update()

    def _system_scheme_changed(self, *_):
        if self.storage.settings.get("theme") == "system":
            self.apply_theme()

    # --------------------------------------------------------- Drag & Drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith((".json", ".txt"))
                                          for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()
                 if u.toLocalFile().lower().endswith((".json", ".txt"))]
        if self.stack.currentWidget() is self.exam and self.exam.running:
            self.toast("Bitte erst die Prüfung beenden")
            return
        for p in paths:
            self.import_file(p)

    # ------------------------------------------------------------ Schließen
    def closeEvent(self, e):
        page = self.stack.currentWidget()
        guard = getattr(page, "can_leave", None)
        if guard and not guard():
            e.ignore()
            return
        self.storage.settings["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        try:
            self.storage.save_settings()
        except OSError:
            pass
        super().closeEvent(e)
