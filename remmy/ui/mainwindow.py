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
from .dialogs import (ImportConflictDialog, PasteDialog, PromptDialog, SettingsDialog,
                      ShortcutsDialog)
from .editor import EditorPage
from .exam import ExamPage
from .library import LibraryPage
from .setpage import SetPage
from .study import StudyPage
from .theme import apply_theme, make_pixmap, theme
from .widgets import ClickableFrame, Toast, button, label, refresh_icons

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage):
        super().__init__()
        self.storage = storage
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
        self.library = LibraryPage(self)
        self.setpage = SetPage(self)
        self.study = StudyPage(self)
        self.exam = ExamPage(self)
        self.editor = EditorPage(self)
        for p in (self.library, self.setpage, self.study, self.exam, self.editor):
            self.stack.addWidget(p)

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
                          ("Ctrl+1", "tab1"), ("Ctrl+2", "tab2"), ("Ctrl+3", "tab3"), ("Ctrl+4", "tab4")):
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

    def _show(self, page) -> bool:
        cur = self.stack.currentWidget()
        if cur is not page:
            guard = getattr(cur, "can_leave", None)
            if guard and not guard():
                return False
        self.stack.setCurrentWidget(page)
        self._update_chrome()
        return True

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
        cards = select_cards(cs, prog, "due", new_limit=int(st.get("new_per_session", 20)),
                             shuffle=bool(st.get("shuffle", True)))
        scope = "due"
        if not cards:
            cards = select_cards(cs, prog, "all", shuffle=True)
            scope = "all"
            self.toast("Heute ist nichts fällig – du übst alle Karten")
        self.start_study(set_id, cards, mode, scope)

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
        if SettingsDialog(self, self.storage).exec():
            if self.storage.settings.get("theme") != old:
                self.apply_theme()
            self._refresh_current()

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
