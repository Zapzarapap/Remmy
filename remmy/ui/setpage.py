"""Detailseite eines Sets: Lernen, Prüfung, Statistik, Karten."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QStackedWidget, QTabBar,
                               QHeaderView, QLineEdit, QMenu, QSizePolicy, QSpinBox, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QProgressBar)

from ..core.leitner import BOX_LABELS
from ..core.session import (DEFAULT_SESSION_SIZE, EXAM_KINDS, MODES, SCOPES, SESSION_SIZES,
                            eligible_exam_cards, filter_cards, select_cards, selection_breakdown, format_grade, grade_for)
from ..core.stats import (chapter_mastery, day_series, format_date, format_duration, hardest,
                          overview)
from .theme import icon
from .widgets import (ActivityChart, BottomSpace, BoxChart, CheckList, FilterPanel, Segmented, button, card, clear_layout,
                      hbox, label, scroll, set_prop)


def _page_wrap(inner: QWidget, max_w: int = 1060) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(36, 22, 36, 36)
    lay.addStretch(1)
    inner.setMaximumWidth(max_w)
    inner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    lay.addWidget(inner, 100)
    lay.addStretch(1)
    outer = QWidget()
    ol = QVBoxLayout(outer)
    ol.setContentsMargins(0, 0, 0, 0)
    ol.addWidget(w)
    ol.addStretch(1)
    ol.addWidget(BottomSpace())
    return scroll(outer)


class SetPage(QWidget):
    TABS = ["study", "exam", "stats", "cards"]

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.set_id = ""
        self.cs = None
        self.prog = None
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Kopf
        head_w = QWidget()
        head = QVBoxLayout(head_w)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.title = label("", "h1")
        self.title.setWordWrap(True)
        row.addWidget(self.title, 1)
        self.btn_edit = button("Bearbeiten", None, "edit")
        self.btn_export = button("Exportieren", None, "export")
        self.btn_more = button("", "icon", "more", tip="Weitere Aktionen")
        self.btn_edit.clicked.connect(lambda: self.win.open_editor(self.set_id))
        self.btn_export.clicked.connect(lambda: self.win.export_set(self.set_id))

        for b in (self.btn_edit, self.btn_export, self.btn_more):
            row.addWidget(b, 0, Qt.AlignTop)
        head.addLayout(row)
        self.desc = label("", "muted", wrap=True)
        head.addWidget(self.desc)
        self.meta = label("", "small")
        head.addWidget(self.meta)

        self.tabbar = QTabBar()
        self.tabbar.setDrawBase(False)
        self.tabbar.setExpanding(False)
        self.tabbar.setUsesScrollButtons(False)
        self.tabbar.setElideMode(Qt.ElideNone)
        self.tabbar.setCursor(Qt.PointingHandCursor)
        self.stack = QStackedWidget()
        self.study_tab = StudyTab(self)
        self.exam_tab = ExamTab(self)
        self.stats_tab = StatsTab(self)
        self.cards_tab = CardsTab(self)
        for w, t in ((self.study_tab, "Lernen"), (self.exam_tab, "Prüfung"),
                     (self.stats_tab, "Statistik"), (self.cards_tab, "Karten")):
            self.tabbar.addTab(t)
            self.stack.addWidget(w)
        self.tabbar.currentChanged.connect(self.stack.setCurrentIndex)
        self.tabbar.currentChanged.connect(lambda _: self.win.update_pet_overlays())

        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(36, 24, 36, 0)
        tl.addStretch(1)
        inner = QWidget()
        inner.setMaximumWidth(1060)
        inner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(14)
        il.addWidget(head_w)
        il.addWidget(self.tabbar, 0, Qt.AlignLeft)
        tl.addWidget(inner, 100)
        tl.addStretch(1)
        outer.addWidget(top)
        for key in ("Return", "Enter"):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(self.handle_enter)
        line = QFrame()
        line.setObjectName("Divider")
        outer.addWidget(line)
        outer.addWidget(self.stack, 1)

    def load(self, set_id: str, tab: str | None = None):
        self.set_id = set_id
        self.refresh()
        if tab in self.TABS:
            self.tabbar.setCurrentIndex(self.TABS.index(tab))
        elif tab is None:
            self.tabbar.setCurrentIndex(0)

    def _build_menu(self):
        menu = QMenu(self.btn_more)
        menu.addAction(icon("spark", "text", 16), "Prüfung starten", lambda: self.tabbar.setCurrentIndex(1))
        menu.addSeparator()
        menu.addAction(icon("undo", "text", 16), "Fortschritt zurücksetzen …",
                       lambda: self.win.reset_progress(self.set_id))
        menu.addAction(icon("trash", "danger", 16), "Set löschen …",
                       lambda: self.win.delete_set(self.set_id))
        old = self.btn_more.menu()
        self.btn_more.setMenu(menu)
        if old is not None:
            old.deleteLater()

    def refresh(self):
        st = self.win.storage
        self._build_menu()
        self.cs = st.load_set(self.set_id)
        if self.cs is None:
            self.win.go_library()
            return
        self.prog = st.load_progress(self.set_id)
        self.title.setText(self.cs.title)
        self.desc.setText(self.cs.description)
        self.desc.setVisible(bool(self.cs.description))
        bits = [f"{len(self.cs.cards)} Karten", f"{self.cs.mc_count} mit Multiple Choice"]
        if self.cs.chapters:
            bits.append(f"{len(self.cs.chapters)} Kapitel")
        self.meta.setText("  ·  ".join(bits))
        for t in (self.study_tab, self.exam_tab, self.stats_tab, self.cards_tab):
            t.refresh()

    def focus_default(self):
        if self.stack.currentWidget() is self.study_tab:
            self.study_tab.start_btn.setFocus()
        elif self.stack.currentWidget() is self.exam_tab:
            self.exam_tab.start_btn.setFocus()

    def handle_enter(self) -> bool:
        w = self.stack.currentWidget()
        if w is self.study_tab and self.study_tab.start_btn.isEnabled():
            self.study_tab.start()
            return True
        if w is self.exam_tab and self.exam_tab.start_btn.isEnabled():
            self.exam_tab.start()
            return True
        return False


# ======================================================================= Lernen

class StudyTab(QWidget):
    def __init__(self, page: SetPage):
        super().__init__()
        self.page = page
        self.win = page.win
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_page_wrap(inner))

        self.session_slot = QVBoxLayout()
        self.lay.addLayout(self.session_slot)

        cols = QHBoxLayout()
        cols.setSpacing(16)
        self.lay.addLayout(cols)

        # Konfiguration
        cfg, cl = card((24, 22, 24, 22), 10)
        cols.addWidget(cfg, 3, Qt.AlignTop)
        cl.addWidget(label("Neue Lernsitzung", "h2"))
        cl.addSpacing(4)
        cl.addWidget(label("MODUS", "caps"))
        self.mode = Segmented(MODES)
        self.mode.changed.connect(self._changed)
        cl.addWidget(self.mode)
        self.mode_hint = label("", "small", wrap=True)
        cl.addWidget(self.mode_hint)
        cl.addSpacing(6)
        cl.addWidget(label("KARTEN PRO DURCHLAUF", "caps"))
        self.size = Segmented({str(n): str(n) for n in SESSION_SIZES})
        self.size.changed.connect(self._size_changed)
        cl.addWidget(self.size)
        cl.addSpacing(6)
        cl.addWidget(label("AUSWAHL", "caps"))
        self.scope = QComboBox()
        for k, v in SCOPES.items():
            self.scope.addItem(v, k)
        self.scope.currentIndexChanged.connect(self._changed)
        self.scope.setCursor(Qt.PointingHandCursor)
        cl.addWidget(self.scope)
        self.filters = FilterPanel()
        self.filters.changed.connect(self._changed)
        cl.addSpacing(4)
        cl.addWidget(self.filters)
        cl.addSpacing(6)
        opts = QHBoxLayout()
        opts.setSpacing(10)
        self.shuffle = QCheckBox("Reihenfolge mischen")
        self.shuffle.setCursor(Qt.PointingHandCursor)
        self.shuffle.toggled.connect(self._changed)
        opts.addWidget(self.shuffle)
        opts.addStretch(1)
        cl.addLayout(opts)
        cl.addSpacing(10)
        self.preview = label("", "muted", wrap=True)
        cl.addWidget(self.preview)
        self.start_btn = button("Sitzung starten", "primary", size="lg")
        self.start_btn.clicked.connect(self.start)
        self.start_btn.setToolTip("Enter")
        cl.addWidget(self.start_btn)

        # Überblick
        ov, ol = card((22, 20, 22, 20), 8)
        cols.addWidget(ov, 2, Qt.AlignTop)
        ol.addWidget(label("Leitner-Boxen", "h3"))
        self.box_chart = BoxChart()
        ol.addWidget(self.box_chart)
        self.box_info = label("", "small", wrap=True)
        ol.addWidget(self.box_info)
        ol.addSpacing(4)
        ol.addWidget(label(
            "Gewusste Karten wandern eine Box weiter und kommen seltener dran "
            "(Box 1: sofort · 2: nach 1 Tag · 3: 3 Tage · 4: 7 Tage · 5: 21 Tage). "
            "Nicht gewusste Karten fallen zurück in Box 1.", "small", wrap=True))
        self._loading = False

    def refresh(self):
        cs, prog = self.page.cs, self.page.prog
        st = self.win.storage
        self._loading = True
        # gespeicherte Sitzung
        clear_layout(self.session_slot)
        if prog.session:
            done = len(prog.session.get("first", {}))
            total = len({i.get("id") for i in prog.session.get("items", []) if isinstance(i, dict)})
            f, l = card((20, 14, 16, 14), 10, obj="Banner", layout="h")
            txt = QVBoxLayout()
            txt.setSpacing(2)
            txt.addWidget(label("Unterbrochene Sitzung", "h3"))
            mode = MODES.get(prog.session.get("mode", ""), "")
            txt.addWidget(label(f"{mode} · {done} von {total} Karten bearbeitet · Fortschritt ist gespeichert", "muted"))
            l.addLayout(txt, 1)
            discard = button("Verwerfen", "ghost")
            discard.clicked.connect(self._discard_session)
            go = button("Fortsetzen", "primary")
            go.clicked.connect(lambda: self.win.resume_study(self.page.set_id))
            l.addWidget(discard, 0, Qt.AlignVCenter)
            l.addWidget(go, 0, Qt.AlignVCenter)
            self.session_slot.addWidget(f)

        has_mc = cs.mc_count > 0
        tip = "" if has_mc else "Dieses Set hat keine Multiple-Choice-Optionen."
        self.mode.setEnabledKey("mc", has_mc, tip)
        self.mode.setEnabledKey("mixed", has_mc, tip)
        mode = st.settings.get("study_mode", "flash")
        self.mode.setValue(mode if (has_mc or mode == "flash") else "flash")
        if not has_mc:
            self.mode.setValue("flash")
        scope = st.settings.get("study_scope", "due")
        idx = self.scope.findData(scope)
        self.scope.setCurrentIndex(max(0, idx))
        self.shuffle.setChecked(bool(st.settings.get("shuffle", True)))
        size = int(st.settings.get("session_size", DEFAULT_SESSION_SIZE))
        self.size.setValue(str(size if size in SESSION_SIZES else DEFAULT_SESSION_SIZE))

        self.filters.set_data(cs)

        o = overview(cs, prog)
        self.box_chart.set_counts(o.boxes)
        bits = [f"{o.due} fällig", f"{o.new} neu", f"{o.secure} sicher (Box 4–5)"]
        if not o.due and o.next_due:
            bits.append(f"nächste Wiederholung {format_date(o.next_due)}")
        self.box_info.setText(" · ".join(bits))
        self._loading = False
        self._changed()

    def _discard_session(self):
        if self.win.confirm("Sitzung verwerfen?",
                            "Die bereits bewerteten Karten bleiben im Leitner-System gespeichert. "
                            "Nur die restliche Warteschlange wird verworfen.", "Verwerfen"):
            prog = self.win.storage.load_progress(self.page.set_id)
            prog.session = None
            self.win.storage.save_progress(self.page.set_id, prog)
            self.page.refresh()

    def _selection(self):
        cs, prog = self.page.cs, self.page.prog
        return select_cards(
            cs, prog, self.scope.currentData(),
            chapters=self.filters.chapter_filter(),
            tags=self.filters.tag_filter(),
            count=int(self.size.value()), shuffle=self.shuffle.isChecked())

    def _size_changed(self, value: str):
        st = self.win.storage
        st.settings["session_size"] = int(value)
        st.save_settings()
        self._changed()

    def _changed(self, *_):
        if self._loading or self.page.cs is None:
            return
        mode = self.mode.value()
        hints = {
            "flash": "Antwort aufdecken und selbst bewerten: 1 nicht gewusst · 2 teilweise · 3 gewusst.",
            "mc": "Antwort auswählen, Remmy bewertet automatisch.",
            "mixed": "Zufällig Karteikarte oder Multiple Choice – gut gegen Auswendiglernen der Optionen.",
        }
        text = hints[mode]
        if mode != "flash":
            n_without = len(self.page.cs.cards) - self.page.cs.mc_count
            if n_without:
                text += f" {n_without} Karten ohne MC-Optionen kommen als Karteikarte."
        self.mode_hint.setText(text)
        cards = self._selection()
        n = len(cards)
        want = int(self.size.value())
        scope = self.scope.currentData()
        word = "Karte" if n == 1 else "Karten"
        if not n:
            empty = {"weak": "Keine schwachen Karten (Box 1–2) – stark!",
                     "new": "Keine neuen Karten mehr in diesem Set."}
            self.preview.setText(empty.get(scope, "Keine Karten passen zu dieser Auswahl."))
        else:
            text = f"{n} {word} in dieser Sitzung"
            if scope == "due":
                b = selection_breakdown(cards, self.page.prog)
                parts = []
                if b["due"]:
                    parts.append(f"{b['due']} fällig")
                if b["new"]:
                    parts.append(f"{b['new']} neu")
                if b["early"]:
                    parts.append(f"{b['early']} vorgezogen")
                text += ": " + " · ".join(parts)
            text += "."
            if n < want:
                filtered = self.filters.chapter_filter() is not None or self.filters.tag_filter() is not None
                more = {"weak": "Mehr schwache Karten gibt es nicht.",
                        "new": "Mehr neue Karten gibt es nicht."}
                text += " " + more.get(scope, "Mehr gibt dein Filter nicht her." if filtered
                                       else "Mehr hat dieses Set nicht.")
            self.preview.setText(text)
        self.start_btn.setEnabled(n > 0)

    def start(self):
        cards = self._selection()
        if not cards:
            return
        st = self.win.storage
        st.settings["study_mode"] = self.mode.value()
        st.settings["study_scope"] = self.scope.currentData()
        st.settings["shuffle"] = self.shuffle.isChecked()
        st.save_settings()
        if self.page.prog.session and not self.win.confirm(
                "Neue Sitzung starten?",
                "Die unterbrochene Sitzung wird dabei verworfen (bewertete Karten bleiben gespeichert).",
                "Neu starten"):
            return
        self.win.start_study(self.page.set_id, cards, self.mode.value(), self.scope.currentData())


# ===================================================================== Prüfung

class ExamTab(QWidget):
    def __init__(self, page: SetPage):
        super().__init__()
        self.page = page
        self.win = page.win
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_page_wrap(inner))

        cols = QHBoxLayout()
        cols.setSpacing(16)
        self.lay.addLayout(cols)
        cfg, cl = card((24, 22, 24, 22), 10)
        cols.addWidget(cfg, 3, Qt.AlignTop)
        cl.addWidget(label("Prüfung simulieren", "h2"))
        cl.addWidget(label("Zufällige Fragen ohne Rückmeldung zwischendurch – am Ende gibt es "
                           "Punkte, eine Note und die Auflösung aller Fragen.", "muted", wrap=True))
        cl.addSpacing(4)
        cl.addWidget(label("FRAGENTYP", "caps"))
        self.kind = Segmented(EXAM_KINDS)
        self.kind.changed.connect(self._changed)
        cl.addWidget(self.kind)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        grid.addWidget(label("ANZAHL FRAGEN", "caps"), 0, 0)
        grid.addWidget(label("ZEITLIMIT", "caps"), 0, 1)
        self.count = QSpinBox()
        self.count.setRange(1, 999)
        self.count.setSuffix(" Fragen")
        self.minutes = QSpinBox()
        self.minutes.setRange(0, 600)
        self.minutes.setSuffix(" min")
        self.minutes.setSpecialValueText("ohne")
        grid.addWidget(self.count, 1, 0)
        grid.addWidget(self.minutes, 1, 1)
        cl.addSpacing(6)
        cl.addLayout(grid)
        self.filters = FilterPanel()
        self.filters.changed.connect(self._changed)
        cl.addSpacing(4)
        cl.addWidget(self.filters)
        cl.addSpacing(6)
        self.preview = label("", "muted", wrap=True)
        cl.addWidget(self.preview)
        self.start_btn = button("Prüfung starten", "primary", size="lg")
        self.start_btn.clicked.connect(self.start)
        cl.addWidget(self.start_btn)

        info, il = card((22, 20, 22, 20), 8)
        cols.addWidget(info, 2, Qt.AlignTop)
        il.addWidget(label("Bewertung", "h3"))
        il.addWidget(label("Richtig = 1 Punkt, teilweise richtig = ½ Punkt. Bei Karteikarten "
                           "bewertest du dich selbst. Bestanden ab 50 %, Note nach dem üblichen "
                           "Hochschulschlüssel (1,0 ab 95 %).", "small", wrap=True))
        il.addWidget(label("Der Leitner-Fortschritt bleibt unverändert – falsche Antworten "
                           "kannst du danach gezielt üben.", "small", wrap=True))

        hist, self.hist_lay = card((22, 20, 22, 20), 10)
        self.lay.addWidget(hist)
        self.hist_title = label("Bisherige Prüfungen", "h3")
        self.hist_lay.addWidget(self.hist_title)
        self.hist_body = QVBoxLayout()
        self.hist_body.setSpacing(0)
        self.hist_lay.addLayout(self.hist_body)
        self._loading = False

    def refresh(self):
        cs = self.page.cs
        st = self.win.storage
        self._loading = True
        has_mc = cs.mc_count > 0
        self.kind.setEnabledKey("mc", has_mc, "" if has_mc else "Dieses Set hat keine Multiple-Choice-Optionen.")
        k = st.settings.get("exam_kind", "mixed")
        self.kind.setValue(k if (has_mc or k != "mc") else "mixed")
        self.minutes.setValue(int(st.settings.get("exam_minutes", 0)))
        self.filters.set_data(cs)
        self._loading = False
        self.count.setValue(int(st.settings.get("exam_count", 20)))
        self._changed()
        self._history()

    def _pool(self):
        return eligible_exam_cards(
            self.page.cs, self.kind.value(),
            self.filters.chapter_filter(),
            self.filters.tag_filter())

    def _changed(self, *_):
        if self._loading:
            return
        n = len(self._pool())
        self.count.setMaximum(max(1, n))
        if n:
            q = self.count.value()
            self.preview.setText(f"{q} von {n} möglichen Fragen.")
        else:
            self.preview.setText("Keine Fragen passen zu dieser Auswahl.")
        self.start_btn.setEnabled(n > 0)

    def _history(self):
        clear_layout(self.hist_body)
        exams = list(reversed(self.page.prog.exams))
        if not exams:
            self.hist_body.addWidget(label("Noch keine Prüfung abgelegt.", "muted"))
            return
        pcts = [e.get("percent", 0) for e in exams]
        self.hist_title.setText(f"Bisherige Prüfungen  ·  Bestes Ergebnis {max(pcts):.0f} %  ·  "
                                f"Schnitt {sum(pcts) / len(pcts):.0f} %")
        for i, e in enumerate(exams[:10]):
            row = QHBoxLayout()
            row.setContentsMargins(0, 8, 0, 8)
            try:
                when = datetime.fromisoformat(e.get("date", "")).strftime("%d.%m.%Y, %H:%M")
            except ValueError:
                when = "–"
            row.addWidget(label(when, "muted"), 2)
            row.addWidget(label(f"{e.get('answered', e.get('total', 0))}/{e.get('total', 0)} Fragen", "muted"), 2)
            row.addWidget(label(format_duration(e.get("duration", 0)), "muted"), 1)
            pct = float(e.get("percent", 0))
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(round(pct)))
            bar.setTextVisible(False)
            if pct >= 50:
                bar.setProperty("tone", "ok")
            row.addWidget(bar, 3)
            row.addWidget(label(f"{pct:.0f} %", None), 1, Qt.AlignRight)
            g = float(e.get("grade", grade_for(pct)))
            gl = label(f"Note {format_grade(g)}", "ok" if g <= 4.0 else "bad")
            gl.setMinimumWidth(80)
            gl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(gl)
            w = QWidget()
            w.setLayout(row)
            if i:
                from .widgets import divider
                self.hist_body.addWidget(divider())
            self.hist_body.addWidget(w)

    def start(self):
        pool = self._pool()
        if not pool:
            return
        st = self.win.storage
        st.settings["exam_kind"] = self.kind.value()
        st.settings["exam_count"] = self.count.value()
        st.settings["exam_minutes"] = self.minutes.value()
        st.save_settings()
        self.win.start_exam(self.page.set_id, self.count.value(), self.kind.value(),
                            self.filters.chapter_filter(),
                            self.filters.tag_filter(),
                            self.minutes.value())


# =================================================================== Statistik

class StatsTab(QWidget):
    def __init__(self, page: SetPage):
        super().__init__()
        self.page = page
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_page_wrap(inner))

        self.kpis = QHBoxLayout()
        self.kpis.setSpacing(12)
        self.kpi_labels = {}
        for key, title in (("total", "Karten"), ("secure", "Sicher (Box 4–5)"),
                           ("reviews", "Wiederholungen"), ("acc", "Trefferquote")):
            f, l = card((18, 14, 18, 14), 2)
            l.addWidget(label(title.upper(), "caps"))
            v = label("–", "kpi")
            l.addWidget(v)
            sub = label("", "small")
            l.addWidget(sub)
            self.kpi_labels[key] = (v, sub)
            self.kpis.addWidget(f, 1)
        self.lay.addLayout(self.kpis)

        row = QHBoxLayout()
        row.setSpacing(16)
        f, l = card((22, 20, 22, 20), 10)
        l.addWidget(label("Leitner-Boxen", "h3"))
        self.boxes = BoxChart()
        self.boxes.setMinimumHeight(180)
        l.addWidget(self.boxes)
        row.addWidget(f, 1)
        f, l = card((22, 20, 22, 20), 10)
        self.act_title = label("Aktivität · letzte 30 Tage", "h3")
        l.addWidget(self.act_title)
        self.activity = ActivityChart()
        self.activity.setMinimumHeight(180)
        l.addWidget(self.activity)
        row.addWidget(f, 1)
        self.lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(16)
        f, self.ch_lay = card((22, 20, 22, 20), 10)
        row2.addWidget(f, 1, Qt.AlignTop)
        f, self.hard_lay = card((22, 20, 22, 20), 10)
        row2.addWidget(f, 1, Qt.AlignTop)
        self.lay.addLayout(row2)

    def refresh(self):
        cs, prog = self.page.cs, self.page.prog
        o = overview(cs, prog)
        self.kpi_labels["total"][0].setText(str(o.total))
        self.kpi_labels["total"][1].setText(f"{o.new} neu · {o.due} fällig")
        self.kpi_labels["secure"][0].setText(str(o.secure))
        self.kpi_labels["secure"][1].setText(f"{round(o.mastery * 100)} % gelernt")
        self.kpi_labels["reviews"][0].setText(str(o.reviews))
        today_n = prog.days.get(date.today().isoformat(), 0)
        self.kpi_labels["reviews"][1].setText(f"heute {today_n}")
        acc = o.accuracy
        self.kpi_labels["acc"][0].setText("–" if acc is None else f"{acc * 100:.0f} %")
        self.kpi_labels["acc"][1].setText(f"{o.r3} gewusst · {o.r2} teilw. · {o.r1} nicht")
        self.boxes.set_counts(o.boxes)
        series = day_series(prog.days, 30)
        self.activity.set_values(series)
        total30 = sum(v for _, v in series)
        active = sum(1 for _, v in series if v)
        self.act_title.setText(f"Aktivität · 30 Tage · {total30} Wiederholungen an {active} Tagen")

        clear_layout(self.ch_lay)
        self.ch_lay.addWidget(label("Kapitel", "h3"))
        for name, n, m in chapter_mastery(cs, prog):
            r = QHBoxLayout()
            r.setContentsMargins(0, 2, 0, 2)
            r.setSpacing(10)
            nl = label(name)
            nl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            r.addWidget(nl, 3)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(round(m * 100))
            bar.setTextVisible(False)
            r.addWidget(bar, 3)
            pl = label(f"{round(m * 100)} %", "small")
            pl.setMinimumWidth(40)
            pl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            r.addWidget(pl)
            w = QWidget()
            w.setLayout(r)
            w.setToolTip(f"{name}: {n} Karten")
            self.ch_lay.addWidget(w)

        clear_layout(self.hard_lay)
        self.hard_lay.addWidget(label("Schwierigste Karten", "h3"))
        hard = hardest(cs, prog)
        if not hard:
            self.hard_lay.addWidget(label("Noch keine Problemkarten – weiter so.", "muted"))
        for c, p in hard:
            box = QVBoxLayout()
            box.setContentsMargins(0, 4, 0, 4)
            box.setSpacing(2)
            q = label(c.question, wrap=True)
            box.addWidget(q)
            box.addWidget(label(f"{p.r1}× nicht gewusst · {p.r2}× teilweise · {p.r3}× gewusst · "
                                f"{BOX_LABELS[p.box]}", "small"))
            w = QWidget()
            w.setLayout(box)
            self.hard_lay.addWidget(w)
        if hard:
            b = button("Diese Karten üben", size="sm")
            ids = [c.id for c, _ in hard]
            b.clicked.connect(lambda: self.page.win.practice_ids(self.page.set_id, ids))
            self.hard_lay.addWidget(b, 0, Qt.AlignLeft)


# ====================================================================== Karten

class CardsTab(QWidget):
    FILTERS = {"all": "Alle Karten", "due": "Fällig", "new": "Neu", "1": "Box 1", "2": "Box 2",
               "3": "Box 3", "4": "Box 4", "5": "Box 5", "nomc": "Ohne Multiple Choice"}

    def __init__(self, page: SetPage):
        super().__init__()
        self.page = page
        outer = QHBoxLayout(self)
        outer.setContentsMargins(36, 22, 36, 30)
        outer.addStretch(1)
        inner = QWidget()
        inner.setMaximumWidth(1060)
        inner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(inner, 100)
        outer.addStretch(1)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Fragen und Antworten durchsuchen …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        bar.addWidget(self.search, 1)
        self.filter = QComboBox()
        for k, v in self.FILTERS.items():
            self.filter.addItem(v, k)
        self.filter.currentIndexChanged.connect(self._fill)
        bar.addWidget(self.filter)
        self.count = label("", "muted")
        bar.addWidget(self.count)
        lay.addLayout(bar)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Frage", "Kapitel", "Typ", "Box", "Fällig"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setFocusPolicy(Qt.StrongFocus)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, 5):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.cellDoubleClicked.connect(self._open)
        lay.addWidget(self.table, 1)
        lay.addWidget(label("Doppelklick öffnet die Karte im Editor.", "small"))

    def refresh(self):
        self._fill()

    def _fill(self, *_):
        cs, prog = self.page.cs, self.page.prog
        if cs is None:
            return
        t = self.search.text().strip().casefold()
        f = self.filter.currentData()
        today = date.today()
        rows = []
        for c in cs.cards:
            p = prog.peek(c.id)
            if t and t not in (c.question + " " + c.answer + " " + c.chapter + " " + " ".join(c.tags)).casefold():
                continue
            if f == "due" and not p.is_due(today):
                continue
            if f == "new" and not p.is_new:
                continue
            if f in "12345" and len(f) == 1 and p.box != int(f):
                continue
            if f == "nomc" and c.has_mc:
                continue
            rows.append((c, p))
        self.table.setRowCount(len(rows))
        for r, (c, p) in enumerate(rows):
            kind = "Karte + MC" if c.has_mc else "Karte"
            if c.is_multi:
                kind += " (mehrfach)"
            due = "–" if p.is_new else ("jetzt" if p.is_due(today) else format_date(p.due))
            vals = [c.question.replace("\n", " "), c.chapter or "–", kind, BOX_LABELS[p.box], due]
            for col, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, c.id)
                if col == 0:
                    it.setToolTip(f"{c.question}\n\n→ {c.flash_answer}")
                self.table.setItem(r, col, it)
        self.count.setText(f"{len(rows)} von {len(cs.cards)}")

    def _open(self, row, _col):
        it = self.table.item(row, 0)
        if it:
            self.page.win.open_editor(self.page.set_id, it.data(Qt.UserRole))
