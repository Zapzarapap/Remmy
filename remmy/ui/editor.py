"""Editor zum Erstellen und Bearbeiten von Sets direkt in der App."""

from __future__ import annotations

import copy
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QSizePolicy, QVBoxLayout, QWidget)

from ..core.cardformat import Card, CardSet, FormatError, MAX_OPTIONS, parse_data
from .widgets import button, card, divider, hbox, label, scroll, set_prop


def _lines(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        t = line.strip()
        if t and t not in out:
            out.append(t)
    return out


class TextField(QPlainTextEdit):
    def __init__(self, placeholder: str, lines: int = 3):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setTabChangesFocus(True)
        fm = self.fontMetrics()
        self.setFixedHeight(int(fm.lineSpacing() * lines + 20))


class EditorPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("Page")
        self.set_id: str | None = None
        self.cards: list[Card] = []
        self.cur = -1
        self.dirty = False
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 22, 36, 24)
        outer.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.heading = label("Set bearbeiten", "h1")
        head.addWidget(self.heading, 1)
        self.cancel_btn = button("Abbrechen", "ghost")
        self.cancel_btn.clicked.connect(self.cancel)
        self.save_btn = button("Speichern", "primary", tip="Strg+S")
        self.save_btn.clicked.connect(lambda: self.save())
        head.addWidget(self.cancel_btn)
        head.addWidget(self.save_btn)
        outer.addLayout(head)

        meta = QHBoxLayout()
        meta.setSpacing(12)
        tcol = QVBoxLayout()
        tcol.setSpacing(6)
        tcol.addWidget(label("TITEL", "caps"))
        self.title = QLineEdit()
        self.title.setPlaceholderText("z. B. Lagerlogistik – Grundlagen")
        self.title.textChanged.connect(self._meta_changed)
        tcol.addWidget(self.title)
        dcol = QVBoxLayout()
        dcol.setSpacing(6)
        dcol.addWidget(label("BESCHREIBUNG (OPTIONAL)", "caps"))
        self.desc = QLineEdit()
        self.desc.setPlaceholderText("Worum geht es in diesem Set?")
        self.desc.textChanged.connect(self._meta_changed)
        dcol.addWidget(self.desc)
        meta.addLayout(tcol, 2)
        meta.addLayout(dcol, 3)
        outer.addLayout(meta)

        body = QHBoxLayout()
        body.setSpacing(16)
        outer.addLayout(body, 1)

        # Kartenliste
        left, ll = card((14, 14, 14, 14), 10)
        left.setFixedWidth(330)
        lh = QHBoxLayout()
        self.count_lbl = label("Karten", "h3")
        lh.addWidget(self.count_lbl, 1)
        self.add_btn = button("Karte", "primary", "plus", size="sm", tip="Neue Karte (Strg+N)")
        self.add_btn.clicked.connect(self.add_card)
        lh.addWidget(self.add_btn)
        ll.addLayout(lh)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Suchen …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_search)
        ll.addWidget(self.search)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setTextElideMode(Qt.ElideNone)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(self._select)
        ll.addWidget(self.list, 1)
        tools = QHBoxLayout()
        tools.setSpacing(4)
        self.dup_btn = button("", "icon", "copy", tip="Karte duplizieren")
        self.del_btn = button("", "icon", "trash", "danger", tip="Karte löschen (Entf im Listenfeld)")
        self.up_btn = button("", "icon", "chevron-up", tip="Nach oben")
        self.down_btn = button("", "icon", "chevron-down", tip="Nach unten")
        self.dup_btn.clicked.connect(self.duplicate)
        self.del_btn.clicked.connect(self.delete_card)
        self.up_btn.clicked.connect(lambda: self.move(-1))
        self.down_btn.clicked.connect(lambda: self.move(1))
        for b in (self.dup_btn, self.del_btn):
            tools.addWidget(b)
        tools.addStretch(1)
        for b in (self.up_btn, self.down_btn):
            tools.addWidget(b)
        ll.addLayout(tools)
        body.addWidget(left)

        # Formular
        form_w = QWidget()
        fl = QVBoxLayout(form_w)
        fl.setContentsMargins(0, 0, 6, 0)
        fl.setSpacing(16)
        self.form_card, f = card((24, 20, 24, 22), 8)
        fl.addWidget(self.form_card)
        fl.addStretch(1)

        row = QHBoxLayout()
        row.setSpacing(12)
        c1 = QVBoxLayout()
        c1.setSpacing(6)
        c1.addWidget(label("KAPITEL", "caps"))
        self.chapter = QComboBox()
        self.chapter.setEditable(True)
        self.chapter.setInsertPolicy(QComboBox.NoInsert)
        self.chapter.lineEdit().setPlaceholderText("optional")
        self.chapter.editTextChanged.connect(self._changed)
        c1.addWidget(self.chapter)
        c2 = QVBoxLayout()
        c2.setSpacing(6)
        c2.addWidget(label("TAGS", "caps"))
        self.tags = QLineEdit()
        self.tags.setPlaceholderText("optional, durch Komma getrennt")
        self.tags.textChanged.connect(self._changed)
        c2.addWidget(self.tags)
        row.addLayout(c1, 1)
        row.addLayout(c2, 1)
        f.addLayout(row)
        f.addSpacing(6)
        f.addWidget(label("FRAGE", "caps"))
        self.question = TextField("Die Frage auf der Vorderseite", 3)
        self.question.textChanged.connect(self._changed)
        f.addWidget(self.question)
        f.addSpacing(6)
        f.addWidget(label("ANTWORT", "caps"))
        self.answer = TextField("Die Antwort auf der Rückseite", 3)
        self.answer.textChanged.connect(self._changed)
        f.addWidget(self.answer)
        f.addSpacing(6)
        f.addWidget(label("ERKLÄRUNG (OPTIONAL)", "caps"))
        self.explanation = TextField("Warum stimmt die Antwort? Wird nach dem Antworten angezeigt.", 2)
        self.explanation.textChanged.connect(self._changed)
        f.addWidget(self.explanation)
        f.addSpacing(10)
        f.addWidget(divider())
        f.addSpacing(8)
        f.addWidget(label("Multiple Choice", "h3"))
        f.addWidget(label("Trage falsche Optionen ein, damit die Karte auch als Multiple Choice "
                          "abgefragt werden kann. Eine Option pro Zeile.", "small", wrap=True))
        mc = QHBoxLayout()
        mc.setSpacing(12)
        m1 = QVBoxLayout()
        m1.setSpacing(6)
        m1.addWidget(label("RICHTIGE OPTIONEN", "caps"))
        self.correct = TextField("Leer lassen = die Antwort oben ist die richtige Option.\n"
                                 "Mehrere Zeilen = mehrere richtige Optionen.", 4)
        self.correct.textChanged.connect(self._changed)
        m1.addWidget(self.correct)
        m2 = QVBoxLayout()
        m2.setSpacing(6)
        m2.addWidget(label("FALSCHE OPTIONEN", "caps"))
        self.wrong = TextField("Eine falsche Option pro Zeile", 4)
        self.wrong.textChanged.connect(self._changed)
        m2.addWidget(self.wrong)
        mc.addLayout(m1, 1)
        mc.addLayout(m2, 1)
        f.addLayout(mc)
        self.mc_status = label("", "small", wrap=True)
        f.addWidget(self.mc_status)

        self.form_scroll = scroll(form_w)
        body.addWidget(self.form_scroll, 1)

        self.empty_hint = label("Füge links mit „+ Karte“ deine erste Karte hinzu.", "muted")
        self.empty_hint.setAlignment(Qt.AlignCenter)
        body.addWidget(self.empty_hint, 1)

        self.list.installEventFilter(self)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.list and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Delete:
            self.delete_card()
            return True
        return super().eventFilter(obj, e)

    # ------------------------------------------------------------- Laden
    def load(self, set_id: str | None, card_id: str | None = None):
        self._loading = True
        self.set_id = set_id
        if set_id:
            cs = self.win.storage.load_set(set_id)
            self.heading.setText("Set bearbeiten")
            self.title.setText(cs.title)
            self.desc.setText(cs.description)
            self.desc.setCursorPosition(0)
            self.cards = [copy.deepcopy(c) for c in cs.cards]
        else:
            self.heading.setText("Neues Set")
            self.title.clear()
            self.desc.clear()
            self.cards = [Card(id="", question="", answer="")]
        self.search.clear()
        self.cur = -1
        self._rebuild_list()
        self._refresh_chapters()
        idx = 0
        if card_id:
            idx = next((i for i, c in enumerate(self.cards) if c.id == card_id), 0)
        self._loading = False
        self.dirty = False
        set_prop(self.title, "error", False)
        self.list.setCurrentRow(idx)
        self._select(idx)
        if set_id:
            (self.question if card_id else self.list).setFocus()
        else:
            self.title.setFocus()

    def _item_text(self, c: Card) -> str:
        q = c.question.strip().replace("\n", " ") or "(neue Karte)"
        if len(q) > 90:
            q = q[:88] + "…"
        bits = []
        if c.chapter:
            bits.append(c.chapter)
        bits.append("MC" if c.wrong else "Karte")
        return f"{q}\n{' · '.join(bits)}"

    def _rebuild_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        for c in self.cards:
            QListWidgetItem(self._item_text(c), self.list)
        self.list.blockSignals(False)
        self._update_count()
        self._apply_search()

    def _update_count(self):
        n = len(self.cards)
        self.count_lbl.setText(f"{n} {'Karte' if n == 1 else 'Karten'}")
        has = n > 0
        self.form_scroll.setVisible(has)
        self.empty_hint.setVisible(not has)
        for b in (self.dup_btn, self.del_btn, self.up_btn, self.down_btn):
            b.setEnabled(has)

    def _refresh_chapters(self):
        cur = self.chapter.currentText()
        self.chapter.blockSignals(True)
        self.chapter.clear()
        seen = []
        for c in self.cards:
            if c.chapter and c.chapter not in seen:
                seen.append(c.chapter)
        self.chapter.addItems(seen)
        self.chapter.setEditText(cur)
        self.chapter.blockSignals(False)

    def _apply_search(self, *_):
        t = self.search.text().strip().casefold()
        for i, c in enumerate(self.cards):
            hay = " ".join([c.question, c.answer, c.chapter, " ".join(c.tags)]).casefold()
            self.list.item(i).setHidden(bool(t) and t not in hay)

    # ----------------------------------------------------------- Auswahl
    def _select(self, row: int):
        if self._loading:
            return
        if row < 0 or row >= len(self.cards):
            self.cur = -1
            return
        self.cur = row
        c = self.cards[row]
        self._loading = True
        self.chapter.setEditText(c.chapter)
        self.tags.setText(", ".join(c.tags))
        self.question.setPlainText(c.question)
        self.answer.setPlainText(c.answer)
        self.explanation.setPlainText(c.explanation)
        self.correct.setPlainText("\n".join(c.correct))
        self.wrong.setPlainText("\n".join(c.wrong))
        self._loading = False
        self._mc_status()
        self.form_scroll.verticalScrollBar().setValue(0)

    def _changed(self, *_):
        if self._loading or self.cur < 0:
            return
        c = self.cards[self.cur]
        c.chapter = self.chapter.currentText().strip()
        c.tags = [t.strip().lstrip("#") for t in re.split(r"[,;]", self.tags.text()) if t.strip()]
        c.question = self.question.toPlainText().strip()
        c.answer = self.answer.toPlainText().strip()
        c.explanation = self.explanation.toPlainText().strip()
        c.correct = _lines(self.correct.toPlainText())
        c.wrong = _lines(self.wrong.toPlainText())
        item = self.list.item(self.cur)
        if item:
            item.setText(self._item_text(c))
        self.dirty = True
        self._mc_status()

    def _meta_changed(self, *_):
        if not self._loading:
            self.dirty = True
            set_prop(self.title, "error", False)

    def _mc_status(self):
        if self.cur < 0:
            return
        c = self.cards[self.cur]
        corr = c.correct or ([c.answer] if c.answer else [])
        total = len(corr) + len(c.wrong)
        clash = {x.casefold() for x in corr} & {w.casefold() for w in c.wrong}
        if clash:
            text, role = "Eine Option steht sowohl bei richtig als auch bei falsch.", "bad"
        elif not c.wrong:
            text, role = "Ohne falsche Optionen wird diese Karte nur als Karteikarte abgefragt.", "small"
        elif not corr:
            text, role = "Es fehlt die richtige Option (Antwort oder richtige Optionen).", "bad"
        elif total > MAX_OPTIONS:
            text, role = f"Zu viele Optionen ({total}) – höchstens {MAX_OPTIONS} insgesamt.", "bad"
        else:
            if c.correct:
                src = f"{len(corr)} richtige"
            else:
                src = "Antwort als richtige Option"
            text, role = f"✓ Multiple Choice aktiv: {src}, {len(c.wrong)} falsche · {total} Optionen.", "ok"
        self.mc_status.setText(text)
        set_prop(self.mc_status, "role", role)

    # --------------------------------------------------------- Aktionen
    def add_card(self):
        base = self.cards[self.cur] if 0 <= self.cur < len(self.cards) else None
        c = Card(id="", question="", answer="", chapter=base.chapter if base else "",
                 tags=list(base.tags) if base else [])
        at = self.cur + 1 if self.cur >= 0 else len(self.cards)
        self.cards.insert(at, c)
        self.search.clear()
        self._rebuild_list()
        self.list.setCurrentRow(at)
        self.dirty = True
        self.question.setFocus()

    def duplicate(self):
        if self.cur < 0:
            return
        c = copy.deepcopy(self.cards[self.cur])
        c.id = ""
        self.cards.insert(self.cur + 1, c)
        self._rebuild_list()
        self.list.setCurrentRow(self.cur + 1)
        self.dirty = True

    def delete_card(self):
        if self.cur < 0:
            return
        c = self.cards[self.cur]
        if (c.question or c.answer) and not self.win.confirm(
                "Karte löschen?", c.question[:160] or "Diese Karte", "Löschen", danger=True):
            return
        row = self.cur
        del self.cards[row]
        self._rebuild_list()
        self.dirty = True
        if self.cards:
            self.list.setCurrentRow(min(row, len(self.cards) - 1))
        else:
            self.cur = -1

    def move(self, d: int):
        i = self.cur
        j = i + d
        if i < 0 or not (0 <= j < len(self.cards)):
            return
        self.cards[i], self.cards[j] = self.cards[j], self.cards[i]
        self._rebuild_list()
        self.list.setCurrentRow(j)
        self.dirty = True

    def handle_shortcut(self, name: str) -> bool:
        if name == "new":
            self.add_card()
            return True
        if name == "save":
            self.save()
            return True
        return False

    # ---------------------------------------------------------- Speichern
    def _build(self) -> CardSet:
        cards = [c for c in self.cards
                 if any([c.question, c.answer, c.correct, c.wrong, c.explanation])]
        return CardSet(title=self.title.text().strip(), description=self.desc.text().strip(),
                       cards=cards)

    def save(self, navigate: bool = True) -> bool:
        cs = self._build()
        if not cs.title:
            set_prop(self.title, "error", True)
            self.title.setFocus()
            self.win.toast("Bitte gib dem Set einen Titel.")
            return False
        if not cs.cards:
            self.win.toast("Das Set braucht mindestens eine Karte.")
            return False
        try:
            parsed, _ = parse_data(cs.to_dict())
        except FormatError as e:
            first = e.errors[0]
            m = re.match(r"Karte (\d+)", first)
            if m:
                # Index in self.cards finden (leere Karten wurden übersprungen)
                target = cs.cards[int(m.group(1)) - 1]
                idx = next(i for i, c in enumerate(self.cards) if c is target)
                self.search.clear()
                self.list.setCurrentRow(idx)
            msg = "\n".join(e.errors[:6]).replace("\"question\"", "Frage").replace("\"answer\"", "Antwort")
            QMessageBox.warning(self, "Noch nicht ganz fertig", msg)
            return False
        st = self.win.storage
        if self.set_id:
            st.replace_set(self.set_id, parsed)
            set_id = self.set_id
        else:
            other = st.find_by_title(parsed.title)
            if other and not self.win.confirm(
                    "Titel existiert bereits",
                    f"Es gibt schon ein Set „{parsed.title}“. Trotzdem als weiteres Set speichern?",
                    "Speichern"):
                return False
            set_id = st.add_set(parsed)
        self.dirty = False
        self.set_id = set_id
        self.win.toast("Gespeichert")
        if navigate:
            self.win.open_set(set_id, keep_tab=True)
        return True

    def cancel(self):
        if self.set_id:
            self.win.open_set(self.set_id, keep_tab=True)
        else:
            self.win.go_library()

    def can_leave(self) -> bool:
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Ungespeicherte Änderungen")
        box.setText("Möchtest du deine Änderungen speichern?")
        save = box.addButton("Speichern", QMessageBox.AcceptRole)
        discard = box.addButton("Verwerfen", QMessageBox.DestructiveRole)
        box.addButton("Abbrechen", QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save(navigate=False)
        if clicked is discard:
            self.dirty = False
            return True
        return False

    def handle_escape(self) -> bool:
        self.cancel()
        return True
