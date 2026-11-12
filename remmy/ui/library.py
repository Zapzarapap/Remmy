"""Startseite: Bibliothek aller Lernsets."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QVBoxLayout, QWidget,
                               QSizePolicy)

from ..core.stats import overview, format_date
from ..core.storage import streak
from .theme import icon, make_pixmap, theme
from .widgets import (BottomSpace, ClickableFrame, MiniBar, button, card, clear_layout, hbox, label, scroll,
                      set_prop)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class SetRow(ClickableFrame):
    def __init__(self, page: "LibraryPage", info, ov, has_session: bool):
        super().__init__()
        self.page = page
        self.set_id = info.id
        self.search_text = f"{info.title} {info.description}".casefold()
        self.setObjectName("Card")
        self.setProperty("hover", True)
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 16, 16, 16)
        lay.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(6)
        title = label(info.title, "h3")
        left.addWidget(title)
        if info.description:
            d = label(info.description, "muted")
            d.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            left.addWidget(d)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        chips.addWidget(label(_plural(info.card_count, "Karte", "Karten"), "chip"))
        if info.mc_count:
            chips.addWidget(label(f"{info.mc_count} mit MC", "chip"))
        if has_session:
            chips.addWidget(label("Sitzung offen", "chip-accent"))
        if ov.due:
            chips.addWidget(label(f"{ov.due} fällig", "chip-accent"))
        if ov.new:
            chips.addWidget(label(f"{ov.new} neu", "chip"))
        if not ov.due and not ov.new and ov.next_due:
            chips.addWidget(label(f"Nächste Wiederholung {format_date(ov.next_due)}", "chip"))
        chips.addStretch(1)
        left.addLayout(chips)
        bar_row = QHBoxLayout()
        bar_row.setSpacing(10)
        bar = MiniBar()
        bar.set_counts(ov.boxes)
        bar.setToolTip("Verteilung auf die Leitner-Boxen 1–5 (grau = neu)")
        bar_row.addWidget(bar, 1)
        bar_row.addWidget(label(f"{round(ov.mastery * 100)} % gelernt", "small"))
        left.addLayout(bar_row)
        lay.addLayout(left, 1)

        right = QHBoxLayout()
        right.setSpacing(6)
        todo = ov.due + ov.new
        if has_session:
            go = button("Fortsetzen", "primary")
        elif todo:
            go = button("Lernen", "primary")
        else:
            go = button("Üben")
        go.setToolTip("Lernsitzung mit den fälligen Karten starten" if todo else
                      "Alles erledigt – trotzdem alle Karten üben")
        go.clicked.connect(lambda: page.win.quick_study(self.set_id))
        right.addWidget(go)
        more = button("", "icon", "more", tip="Weitere Aktionen")
        menu = QMenu(more)
        menu.addAction(icon("edit", "text", 16), "Bearbeiten", lambda: page.win.open_editor(self.set_id))
        menu.addAction(icon("export", "text", 16), "Exportieren …", lambda: page.win.export_set(self.set_id))
        menu.addAction(icon("spark", "text", 16), "Prüfung starten", lambda: page.win.open_set(self.set_id, "exam"))
        menu.addSeparator()
        menu.addAction(icon("undo", "text", 16), "Fortschritt zurücksetzen …",
                       lambda: page.win.reset_progress(self.set_id))
        menu.addAction(icon("trash", "danger", 16), "Löschen …", lambda: page.win.delete_set(self.set_id))
        more.setMenu(menu)
        right.addWidget(more)
        lay.addLayout(right)

        self.clicked.connect(lambda: page.win.open_set(self.set_id))


class LibraryPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 0, 0, 0)
        center = QHBoxLayout()
        center.addStretch(1)
        self.content = QWidget()
        self.content.setMaximumWidth(980)
        self.content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        center.addWidget(self.content, 100)
        center.addStretch(1)
        center.setContentsMargins(36, 28, 36, 36)
        self.body.addLayout(center)
        self.body.addStretch(1)
        self.body.addWidget(BottomSpace())
        outer.addWidget(scroll(body))

        self.lay = QVBoxLayout(self.content)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(18)

        # Kopfzeile
        head = QHBoxLayout()
        head.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Bibliothek", "h1"))
        self.summary = label("", "muted")
        titles.addWidget(self.summary)
        head.addLayout(titles, 1)
        self.btn_prompt = button("KI-Prompt", None, "spark", "accent",
                                 tip="Prompt erstellen, mit dem eine KI dir ein Lernset schreibt (Strg+P)")
        self.btn_paste = button("Einfügen", None, "clipboard",
                                tip="KI-Antwort aus der Zwischenablage importieren (Strg+Umschalt+V)")
        self.btn_import = button("Importieren", None, "import", tip="Lerndatei (.json) öffnen (Strg+O)")
        self.btn_new = button("Neues Set", "primary", "plus", tip="Set selbst erstellen (Strg+N)")
        self.btn_prompt.clicked.connect(win.show_prompt_dialog)
        self.btn_paste.clicked.connect(win.show_paste_dialog)
        self.btn_import.clicked.connect(lambda: win.import_file())
        self.btn_new.clicked.connect(lambda: win.open_editor(None))
        for b in (self.btn_prompt, self.btn_paste, self.btn_import, self.btn_new):
            head.addWidget(b, 0, Qt.AlignBottom)
        self.lay.addLayout(head)

        self.banner_slot = QVBoxLayout()
        self.lay.addLayout(self.banner_slot)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Sets durchsuchen …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.lay.addWidget(self.search)

        self.list_lay = QVBoxLayout()
        self.list_lay.setSpacing(10)
        self.lay.addLayout(self.list_lay)
        self.tip = label("Tipp: Lerndateien kannst du auch einfach ins Fenster ziehen.", "small")
        self.tip.setAlignment(Qt.AlignCenter)
        self.lay.addWidget(self.tip)
        self.rows: list[SetRow] = []

    # --------------------------------------------------------------- Aufbau
    def refresh(self):
        st = self.win.storage
        infos = st.list_sets()
        clear_layout(self.banner_slot)
        clear_layout(self.list_lay)
        self.rows = []

        total_due = 0
        data = []
        for info in infos:
            cs = st.load_set(info.id)
            prog = st.load_progress(info.id)
            ov = overview(cs, prog)
            total_due += ov.due
            data.append((info, ov, prog.session is not None))

        days = st.activity()
        today_n = days.get(date.today().isoformat(), 0)
        parts = [_plural(len(infos), "Set", "Sets")]
        if infos:
            parts.append(f"{total_due} {'Karte' if total_due == 1 else 'Karten'} fällig")
            parts.append(f"heute {today_n}× wiederholt")
            s = streak(days)
            if s >= 2:
                parts.append(f"Lernserie: {s} Tage")
        self.summary.setText("  ·  ".join(parts))

        self.search.setVisible(len(infos) >= 5)
        self.tip.setVisible(bool(infos))

        if not infos:
            self.list_lay.addWidget(self._empty_state())
            return

        self._build_banner(data)
        for info, ov, has_sess in data:
            row = SetRow(self, info, ov, has_sess)
            self.rows.append(row)
            self.list_lay.addWidget(row)
        self._filter(self.search.text())

    def _build_banner(self, data):
        last = self.win.storage.settings.get("last_set", "")
        entry = next((d for d in data if d[0].id == last), None)
        if entry is None:
            return
        info, ov, has_sess = entry
        if not (has_sess or ov.due or ov.new):
            return
        f, lay = card((22, 18, 18, 18), 4, obj="Banner", layout="h")
        txt = QVBoxLayout()
        txt.setSpacing(4)
        txt.addWidget(label("WEITERLERNEN", "caps"))
        txt.addWidget(label(info.title, "h2"))
        if has_sess:
            sess = self.win.storage.load_progress(info.id).session or {}
            done = len(sess.get("first", {}))
            total = len({i.get("id") for i in sess.get("items", []) if isinstance(i, dict)})
            detail = f"Unterbrochene Sitzung · {done} von {total} Karten bearbeitet"
        else:
            bits = []
            if ov.due:
                bits.append(f"{ov.due} fällig")
            if ov.new:
                bits.append(f"{ov.new} neu")
            detail = " · ".join(bits)
        txt.addWidget(label(detail, "muted"))
        lay.addLayout(txt, 1)
        go = button("Fortsetzen" if has_sess else "Weiterlernen", "primary", size="lg")
        go.clicked.connect(lambda: self.win.quick_study(info.id))
        lay.addWidget(go, 0, Qt.AlignVCenter)
        self.banner_slot.addWidget(f)

    def _empty_state(self) -> QWidget:
        f, lay = card((40, 36, 40, 36), 14)
        logo = QLabel()
        logo.setPixmap(make_pixmap("logo", 56, theme.color("accent")))
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)
        t = label("Noch keine Lernsets", "h2")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        sub = label("So kommst du in einer Minute zu deinem ersten Set:", "muted")
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)
        steps = QVBoxLayout()
        steps.setSpacing(10)
        for n, text in enumerate([
            "„KI-Prompt“ öffnen, Thema eintragen und den Prompt kopieren.",
            "Prompt in ChatGPT, Claude o. Ä. einfügen – gern mit deinem Skript im Anhang.",
            "Antwort kopieren und hier auf „Einfügen“ klicken. Fertig.",
        ], 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            num = label(str(n), "chip-accent")
            num.setFixedWidth(26)
            num.setAlignment(Qt.AlignCenter)
            row.addWidget(num, 0, Qt.AlignTop)
            row.addWidget(label(text, wrap=True), 1)
            steps.addLayout(row)
        wrap = QHBoxLayout()
        wrap.addStretch(1)
        sw = QWidget()
        sw.setLayout(steps)
        sw.setMaximumWidth(520)
        wrap.addWidget(sw, 10)
        wrap.addStretch(1)
        lay.addSpacing(6)
        lay.addLayout(wrap)
        lay.addSpacing(10)
        b1 = button("KI-Prompt erstellen", "primary", "spark", "on_accent")
        b2 = button("Beispielset laden")
        b3 = button("Datei importieren", None, "import")
        b1.clicked.connect(self.win.show_prompt_dialog)
        b2.clicked.connect(self.win.load_example)
        b3.clicked.connect(lambda: self.win.import_file())
        lay.addLayout(hbox(None, b1, b2, b3, None))
        return f

    def _filter(self, text: str):
        t = text.strip().casefold()
        for row in self.rows:
            row.setVisible(not t or t in row.search_text)

    def focus_default(self):
        pass
