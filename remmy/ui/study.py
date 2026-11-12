"""Lernsitzung: Karteikarten & Multiple Choice mit Leitner-Bewertung."""

from __future__ import annotations

import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QProgressBar, QPushButton, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..core.leitner import BOX_LABELS
from ..core.session import MODES, StudySession, build_options, mc_rating
from ..core.stats import format_date, overview
from .widgets import (button, card, clear_layout, hbox, hint_row, label, scroll, set_prop)


def _nofocus(*widgets):
    for w in widgets:
        w.setFocusPolicy(Qt.NoFocus)


class OptionButton(QPushButton):
    """Antwortoption mit Zeilenumbruch und Tastenkürzel-Nummer."""

    def __init__(self, number: int, text: str):
        super().__init__()
        self.setProperty("kind", "option")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 16, 12)
        lay.setSpacing(12)
        self.num = label(str(number), "kbd")
        self.num.setAlignment(Qt.AlignCenter)
        self.num.setFixedWidth(22)
        self.text_label = label(text, None, wrap=True)
        self.text_label.setProperty("opt", True)
        for w in (self.num, self.text_label):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(self.num, 0, Qt.AlignVCenter)
        lay.addWidget(self.text_label, 1)
        self.setFixedHeight(50)

    def set_state(self, state: str):
        set_prop(self, "state", state)
        set_prop(self.text_label, "optstate", state)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w = max(100, self.width() - 14 - 16 - 12 - 22)
        h = max(24, self.text_label.heightForWidth(w)) + 26
        if h != self.height():
            self.setFixedHeight(max(50, h))


class StudyPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("Page")
        self.setFocusPolicy(Qt.StrongFocus)
        self.set_id = ""
        self.cs = None
        self.prog = None
        self.session: StudySession | None = None
        self.state = "question"       # question | answer | checked
        self.options: list[str] = []
        self.correct: set[int] = set()
        self.selected: set[int] = set()
        self.opt_buttons: list[QPushButton] = []
        self.rng = random.Random()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Kopfzeile der Sitzung
        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(36, 16, 36, 8)
        tl.setSpacing(14)
        self.title = label("", "muted")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tl.addWidget(self.title, 2)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        tl.addWidget(self.progress, 3)
        self.counter = label("", "muted")
        tl.addWidget(self.counter)
        tl.addSpacing(6)
        self.c_bad = label("", "bad")
        self.c_mid = label("", "mid")
        self.c_ok = label("", "ok")
        for w, tip in ((self.c_bad, "Nicht gewusst"), (self.c_mid, "Teilweise"), (self.c_ok, "Gewusst")):
            w.setToolTip(tip)
            tl.addWidget(w)
        tl.addSpacing(6)
        self.undo_btn = button("", "icon", "undo", tip="Letzte Bewertung rückgängig (Strg+Z)")
        self.undo_btn.clicked.connect(self.undo)
        self.end_btn = button("Beenden", "ghost", tip="Sitzung pausieren – der Fortschritt bleibt gespeichert (Esc)")
        self.end_btn.clicked.connect(self.leave)
        _nofocus(self.undo_btn, self.end_btn)
        tl.addWidget(self.undo_btn)
        tl.addWidget(self.end_btn)
        outer.addWidget(top)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)

        # ---------- Karte
        cw = QWidget()
        cwl = QHBoxLayout(cw)
        cwl.setContentsMargins(36, 18, 36, 24)
        cwl.addStretch(1)
        self.card, cl = card((34, 28, 34, 28), 14)
        self.card.setMaximumWidth(800)
        self.card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        cwl.addWidget(self.card, 100, Qt.AlignTop)
        cwl.addStretch(1)

        self.meta = QHBoxLayout()
        self.meta.setSpacing(6)
        cl.addLayout(self.meta)
        self.question = label("", "question", wrap=True, selectable=True)
        self.question.setFocusPolicy(Qt.NoFocus)
        cl.addWidget(self.question)
        self.hint = label("", "small")
        cl.addWidget(self.hint)

        # Karteikarte
        self.reveal_btn = button("Antwort zeigen", "primary", size="lg")
        self.reveal_btn.clicked.connect(self.reveal)
        _nofocus(self.reveal_btn)
        cl.addWidget(self.reveal_btn)
        self.answer_box = QWidget()
        al = QVBoxLayout(self.answer_box)
        al.setContentsMargins(0, 6, 0, 0)
        al.setSpacing(10)
        from .widgets import divider
        al.addWidget(divider())
        al.addSpacing(4)
        al.addWidget(label("ANTWORT", "caps"))
        self.answer = label("", "answer", wrap=True, selectable=True)
        self.answer.setFocusPolicy(Qt.NoFocus)
        al.addWidget(self.answer)
        cl.addWidget(self.answer_box)

        # Multiple Choice
        self.opt_box = QVBoxLayout()
        self.opt_box.setSpacing(8)
        cl.addLayout(self.opt_box)

        # Rückmeldung (MC)
        self.feedback = QFrame()
        self.feedback.setObjectName("Feedback")
        fl = QVBoxLayout(self.feedback)
        fl.setContentsMargins(16, 12, 16, 12)
        fl.setSpacing(4)
        self.fb_title = label("", "ok")
        fl.addWidget(self.fb_title)
        self.fb_text = label("", None, wrap=True, selectable=True)
        self.fb_text.setFocusPolicy(Qt.NoFocus)
        fl.addWidget(self.fb_text)
        cl.addWidget(self.feedback)

        # Erklärung
        self.explain = QFrame()
        self.explain.setObjectName("Explain")
        el = QVBoxLayout(self.explain)
        el.setContentsMargins(16, 12, 16, 12)
        el.setSpacing(4)
        el.addWidget(label("ERKLÄRUNG", "caps"))
        self.explain_text = label("", None, wrap=True, selectable=True)
        self.explain_text.setFocusPolicy(Qt.NoFocus)
        el.addWidget(self.explain_text)
        cl.addWidget(self.explain)

        # Aktionen
        self.rate_row = QWidget()
        rl = QHBoxLayout(self.rate_row)
        rl.setContentsMargins(0, 6, 0, 0)
        rl.setSpacing(10)
        self.rate_btns = []
        for r, (text, kind) in enumerate((("1  Nicht gewusst", "rate1"), ("2  Teilweise", "rate2"),
                                          ("3  Gewusst", "rate3")), 1):
            b = button(text, kind)
            b.clicked.connect(lambda _=False, r=r: self.rate(r))
            _nofocus(b)
            rl.addWidget(b, 1)
            self.rate_btns.append(b)
        cl.addWidget(self.rate_row)
        self.check_btn = button("Prüfen", "primary", size="lg")
        self.check_btn.clicked.connect(self.check)
        self.next_btn = button("Weiter", "primary", size="lg")
        self.next_btn.clicked.connect(self.next_card)
        _nofocus(self.check_btn, self.next_btn)
        cl.addWidget(self.check_btn)
        cl.addWidget(self.next_btn)
        self.skip_row = QWidget()
        skl = QHBoxLayout(self.skip_row)
        skl.setContentsMargins(0, 0, 0, 0)
        skl.addStretch(1)
        self.skip_btn = button("Später zeigen", "link",
                               tip="Karte überspringen – sie kommt erst in der nächsten Sitzung wieder (S). "
                                   "Box und Statistik bleiben unverändert.")
        self.skip_btn.setFocusPolicy(Qt.NoFocus)
        self.skip_btn.clicked.connect(self.skip)
        skl.addWidget(self.skip_btn)
        cl.addWidget(self.skip_row)

        card_page = QWidget()
        cpl = QVBoxLayout(card_page)
        cpl.setContentsMargins(0, 0, 0, 0)
        cpl.addWidget(scroll(cw), 1)
        self.hints = QVBoxLayout()
        self.hints.setContentsMargins(0, 0, 0, 16)
        cpl.addLayout(self.hints)
        self.stack.addWidget(card_page)

        # ---------- Zusammenfassung
        self.summary = QWidget()
        sl = QHBoxLayout(self.summary)
        sl.setContentsMargins(36, 30, 36, 30)
        sl.addStretch(1)
        self.sum_card, self.sum_lay = card((36, 32, 36, 32), 14)
        self.sum_card.setMaximumWidth(640)
        self.sum_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        sl.addWidget(self.sum_card, 100, Qt.AlignTop)
        sl.addStretch(1)
        self.stack.addWidget(scroll(self.summary))

        # Tastatur
        def sc(keys, fn):
            for k in keys:
                s = QShortcut(QKeySequence(k), self)
                s.setContext(Qt.WidgetWithChildrenShortcut)
                s.activated.connect(fn)
        sc(["Space", "Return", "Enter"], self.primary_action)
        for n in range(1, 9):
            sc([str(n)], lambda n=n: self.number(n))
        sc(["Ctrl+Z"], self.undo)
        sc(["S"], self.skip)

    # ----------------------------------------------------------- Steuerung
    def begin(self, set_id: str, session: StudySession):
        self.set_id = set_id
        self.cs = self.win.storage.load_set(set_id)
        self.prog = self.win.storage.load_progress(set_id)
        self.session = session
        self.title.setText(f"{self.cs.title}  ·  {MODES.get(session.mode, '')}"
                           + ("" if session.graded else "  ·  freies Üben"))
        self._persist()
        self.stack.setCurrentIndex(0)
        self.show_card()

    def _persist(self):
        if self.session is None:
            return
        self.prog.session = None if (self.session.done or not self.session.graded) else self.session.to_dict()
        self.win.storage.save_progress(self.set_id, self.prog)

    def _update_header(self):
        s = self.session
        total = len(s.items)
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(min(s.pos, total))
        self.counter.setText(f"{min(s.pos + (0 if s.done else 1), total)} / {total}")
        c = s.counts()
        self.c_bad.setText(f"✕ {c[1]}")
        self.c_mid.setText(f"~ {c[2]}")
        self.c_ok.setText(f"✓ {c[3]}")
        self.undo_btn.setVisible(s.can_undo)

    def show_card(self):
        s = self.session
        if s.done:
            self.show_summary()
            return
        item = s.current
        c = self.cs.card(item["id"])
        if c is None:  # sollte nicht vorkommen – überspringen
            s.pos += 1
            return self.show_card()
        self.state = "question"
        self.kind = item["kind"] if c.has_mc else "flash"
        self.cur = c
        self._update_header()

        clear_layout(self.meta)
        p = self.prog.peek(c.id)
        if c.chapter:
            self.meta.addWidget(label(c.chapter, "chip"))
        for t in c.tags[:3]:
            self.meta.addWidget(label(f"#{t}", "chip"))
        self.meta.addStretch(1)
        self.meta.addWidget(label("Multiple Choice" if self.kind == "mc" else "Karteikarte", "chip"))
        self.meta.addWidget(label(BOX_LABELS[p.box], "chip-accent"))

        self.question.setText(c.question)
        self.answer_box.hide()
        self.feedback.hide()
        self.explain.hide()
        self.rate_row.hide()
        self.next_btn.hide()
        self.check_btn.hide()
        clear_layout(self.opt_box)
        self.opt_buttons = []
        self.skip_row.show()
        if self.kind == "flash":
            self.hint.hide()
            self.reveal_btn.show()
        else:
            self.reveal_btn.hide()
            self.options, self.correct = build_options(c, self.rng)
            self.selected = set()
            multi = len(self.correct) > 1
            self.hint.setText(f"Mehrere Antworten richtig ({len(self.correct)}) – wähle alle aus."
                              if multi else "Eine Antwort ist richtig.")
            self.hint.show()
            for i, opt in enumerate(self.options):
                b = OptionButton(i + 1, opt)
                b.clicked.connect(lambda _=False, i=i: self.toggle(i))
                self.opt_box.addWidget(b)
                self.opt_buttons.append(b)
            if multi:
                self.check_btn.show()
                self.check_btn.setEnabled(False)
        self._hints()
        self.setFocus()

    def _hints(self):
        clear_layout(self.hints)
        if self.kind == "flash":
            pairs = [("Leertaste", "Antwort zeigen")] if self.state == "question" else \
                [("1", "nicht gewusst"), ("2", "teilweise"), ("3", "gewusst")]
        elif self.state == "question":
            pairs = [("1–" + str(len(self.options)), "auswählen")]
            if len(self.correct) > 1:
                pairs.append(("Enter", "prüfen"))
        else:
            pairs = [("Enter", "weiter")]
        if self.state != "checked":
            pairs.append(("S", "später"))
        pairs += [("Strg+Z", "rückgängig"), ("Esc", "pausieren")]
        self.hints.addWidget(hint_row(pairs))

    def _show_explanation(self):
        if self.cur.explanation:
            self.explain_text.setText(self.cur.explanation)
            self.explain.show()

    # ---------------------------------------------------------- Karteikarte
    def reveal(self):
        if self.kind != "flash" or self.state != "question":
            return
        self.state = "answer"
        self.reveal_btn.hide()
        self.answer.setText(self.cur.flash_answer)
        self.answer_box.show()
        self._show_explanation()
        self.rate_row.show()
        self._hints()

    def rate(self, r: int):
        if self.kind != "flash" or self.state != "answer":
            return
        self._rate_session(r)
        self._persist()
        self.show_card()

    # ------------------------------------------------------- Multiple Choice
    def toggle(self, i: int):
        if self.kind != "mc" or self.state != "question" or i >= len(self.options):
            return
        if len(self.correct) == 1:
            self.selected = {i}
            self.check()
            return
        if i in self.selected:
            self.selected.discard(i)
        else:
            self.selected.add(i)
        for j, b in enumerate(self.opt_buttons):
            b.set_state("selected" if j in self.selected else "")
        self.check_btn.setEnabled(bool(self.selected))

    def check(self):
        if self.kind != "mc" or self.state != "question" or not self.selected:
            return
        self.state = "checked"
        r = mc_rating(self.correct, self.selected)
        for j, b in enumerate(self.opt_buttons):
            if j in self.correct and j in self.selected:
                st = "correct"
            elif j in self.selected:
                st = "wrong"
            elif j in self.correct:
                st = "missed"
            else:
                st = "dim"
            b.set_state(st)
            b.setEnabled(False)
            b.setCursor(Qt.ArrowCursor)
        self.check_btn.hide()
        self.skip_row.hide()
        titles = {3: ("Richtig!", "ok", "ok"), 2: ("Teilweise richtig", "mid", "mid"),
                  1: ("Leider falsch", "bad", "bad")}
        t, role, state = titles[r]
        set_prop(self.fb_title, "role", role)
        set_prop(self.feedback, "state", state)
        self.fb_title.setText(t)
        lines = []
        if r < 3:
            right = [self.options[i] for i in sorted(self.correct)]
            lines.append(("Richtig wäre: " if len(right) == 1 else "Richtig sind: ") + " · ".join(right))
        ans = self.cur.answer
        if ans and ans not in self.cur.mc_correct:
            lines.append(ans)
        self.fb_text.setText("\n".join(lines))
        self.fb_text.setVisible(bool(lines))
        self.feedback.show()
        self._show_explanation()
        self._rate_session(r)
        self._persist()
        self._update_header()
        self.counter.setText(f"{self.session.pos} / {len(self.session.items)}")
        self.next_btn.show()
        self._hints()

    def next_card(self):
        if self.state == "checked":
            self.show_card()

    # ------------------------------------------------------------ Tastatur
    def primary_action(self):
        if self.stack.currentIndex() == 1:
            self.win.open_set(self.set_id)
            return
        if self.kind == "flash" and self.state == "question":
            self.reveal()
        elif self.kind == "mc" and self.state == "question" and self.selected:
            self.check()
        elif self.state == "checked":
            self.next_card()

    def number(self, n: int):
        if self.stack.currentIndex() != 0:
            return
        if self.kind == "flash":
            if self.state == "answer" and n in (1, 2, 3):
                self.rate(n)
        elif self.state == "question":
            self.toggle(n - 1)

    def _rate_session(self, r: int):
        before = len(self.session.first)
        self.session.rate(r, self.prog)
        if self.session.graded:
            delta = len(self.session.first) - before
            if delta:
                self.win.earn_for_cards(delta)

    def skip(self):
        if (self.session is None or self.session.done or self.stack.currentIndex() != 0
                or self.state == "checked"):
            return
        self.session.skip()
        self._persist()
        self.show_card()
        self.win.toast("Kommt in der nächsten Sitzung wieder")

    def undo(self):
        before = len(self.session.first) if self.session else 0
        if self.session and self.session.can_undo and self.session.undo(self.prog):
            if self.session.graded and len(self.session.first) < before:
                self.win.earn_for_cards(len(self.session.first) - before)
            self._persist()
            self.stack.setCurrentIndex(0)
            self.show_card()
            self.win.toast("Rückgängig gemacht")

    def leave(self):
        self.win.open_set(self.set_id)

    def handle_escape(self) -> bool:
        self.leave()
        return True

    # ------------------------------------------------------ Zusammenfassung
    def show_summary(self):
        s = self.session
        self._persist()
        self._update_header()
        self.counter.setText(f"{len(s.items)} / {len(s.items)}")
        clear_layout(self.sum_lay)
        L = self.sum_lay
        t = label("Sitzung abgeschlossen", "h1")
        L.addWidget(t)
        c = s.counts()
        n = sum(c.values())
        sub = f"{n} {'Karte' if n == 1 else 'Karten'} bearbeitet"
        if not s.graded:
            sub += " · Leitner unverändert (freies Üben)"
            if s.skipped:
                sub += f" · {len(s.skipped)} auf später verschoben"
        L.addWidget(label(sub, "muted"))
        row = QHBoxLayout()
        row.setSpacing(10)
        for r, title, role in ((3, "Gewusst", "ok"), (2, "Teilweise", "mid"), (1, "Nicht gewusst", "bad")):
            f, fl = card((16, 12, 16, 12), 2, obj="Soft")
            v = label(str(c[r]), "kpi")
            set_prop(v, "role", "kpi")
            fl.addWidget(v)
            fl.addWidget(label(title, role))
            row.addWidget(f, 1)
        L.addSpacing(6)
        L.addLayout(row)
        if s.graded:
            bits = []
            if s.learned:
                bits.append(f"{s.learned} neue {'Karte' if s.learned == 1 else 'Karten'} gelernt")
            if s.moved_up:
                bits.append(f"{s.moved_up} eine Box weiter")
            if s.moved_down:
                bits.append(f"{s.moved_down} zurück in Box 1")
            if s.skipped:
                bits.append(f"{len(s.skipped)} auf später verschoben")
            o = overview(self.cs, self.prog)
            if o.due:
                bits.append(f"noch {o.due} heute fällig")
            elif o.next_due:
                bits.append(f"nächste Wiederholung {format_date(o.next_due)}")
            if bits:
                text = " · ".join(bits)
                L.addWidget(label(text[:1].upper() + text[1:] + ".", "muted", wrap=True))
        if s.graded and not getattr(s, "_rewarded", False):
            s._rewarded = True
            r = self.win.reward_session(len(s.first))
            s._tokens = len(s.first) + r["session"] + r["streak"]
            s._bonus = r
        if self.win.pet_mode_on and getattr(s, "_tokens", 0):
            from .pet_page import coin_label
            bits = [f"{len(s.first)} für Karten"]
            if s._bonus["session"]:
                bits.append(f"+{s._bonus['session']} Durchlauf")
            if s._bonus["streak"]:
                bits.append(f"+{s._bonus['streak']} Lernserie")
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(coin_label(f"+{s._tokens} Tokens", "accent", 2))
            row.addWidget(label("(" + " · ".join(bits) + ")", "small"))
            row.addStretch(1)
            L.addSpacing(4)
            L.addLayout(row)
        L.addSpacing(10)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        mistakes = s.mistakes()
        if mistakes:
            again = button(f"Fehler wiederholen ({len(mistakes)})")
            again.clicked.connect(lambda: self.win.practice_ids(self.set_id, mistakes, s.mode))
            btns.addWidget(again)
        btns.addStretch(1)
        back = button("Zurück zum Set", "primary", size="lg")
        back.clicked.connect(lambda: self.win.open_set(self.set_id))
        btns.addWidget(back)
        L.addLayout(btns)
        self.stack.setCurrentIndex(1)
        clear_layout(self.hints)
        self.setFocus()
