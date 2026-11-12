"""Prüfungsmodus und Auswertung."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QProgressBar, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from ..core.session import Exam, format_grade
from ..core.stats import format_duration
from .study import OptionButton
from .widgets import button, card, clear_layout, divider, hint_row, label, scroll, set_prop


class ExamPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("Page")
        self.setFocusPolicy(Qt.StrongFocus)
        self.set_id = ""
        self.cs = None
        self.exam: Exam | None = None
        self.selected: set[int] = set()
        self.opt_buttons: list[OptionButton] = []
        self.revealed = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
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
        self.timer_lbl = label("", "accent")
        self.timer_lbl.setMinimumWidth(56)
        self.timer_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tl.addWidget(self.timer_lbl)
        self.abort_btn = button("Abbrechen", "ghost", tip="Prüfung abbrechen (Esc)")
        self.abort_btn.setFocusPolicy(Qt.NoFocus)
        self.abort_btn.clicked.connect(self.abort)
        tl.addWidget(self.abort_btn)
        self.top = top
        outer.addWidget(top)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)

        # Frage
        qp = QWidget()
        ql = QHBoxLayout(qp)
        ql.setContentsMargins(36, 18, 36, 24)
        ql.addStretch(1)
        self.card, cl = card((34, 28, 34, 28), 14)
        self.card.setMaximumWidth(800)
        self.card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        ql.addWidget(self.card, 100, Qt.AlignTop)
        ql.addStretch(1)
        self.meta = QHBoxLayout()
        cl.addLayout(self.meta)
        self.question = label("", "question", wrap=True)
        cl.addWidget(self.question)
        self.hint = label("", "small")
        cl.addWidget(self.hint)
        self.opt_box = QVBoxLayout()
        self.opt_box.setSpacing(8)
        cl.addLayout(self.opt_box)
        self.reveal_btn = button("Antwort zeigen", "primary", size="lg")
        self.reveal_btn.setFocusPolicy(Qt.NoFocus)
        self.reveal_btn.clicked.connect(self.reveal)
        cl.addWidget(self.reveal_btn)
        self.answer_box = QWidget()
        al = QVBoxLayout(self.answer_box)
        al.setContentsMargins(0, 6, 0, 0)
        al.setSpacing(10)
        al.addWidget(divider())
        al.addWidget(label("ANTWORT", "caps"))
        self.answer = label("", "answer", wrap=True)
        al.addWidget(self.answer)
        al.addWidget(label("Wie gut wusstest du es? Sei ehrlich zu dir – es zählt nur für diese Prüfung.",
                           "small", wrap=True))
        rr = QHBoxLayout()
        rr.setSpacing(10)
        for r, (t, k) in enumerate((("1  Nicht gewusst", "rate1"), ("2  Teilweise", "rate2"),
                                    ("3  Gewusst", "rate3")), 1):
            b = button(t, k)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, r=r: self.rate(r))
            rr.addWidget(b, 1)
        al.addLayout(rr)
        cl.addWidget(self.answer_box)
        act = QHBoxLayout()
        act.setSpacing(8)
        self.skip_btn = button("Überspringen", "ghost")
        self.skip_btn.setFocusPolicy(Qt.NoFocus)
        self.skip_btn.clicked.connect(self.skip)
        self.submit_btn = button("Antwort abgeben", "primary", size="lg")
        self.submit_btn.setFocusPolicy(Qt.NoFocus)
        self.submit_btn.clicked.connect(self.submit)
        act.addWidget(self.skip_btn)
        act.addStretch(1)
        act.addWidget(self.submit_btn)
        self.act_w = QWidget()
        self.act_w.setLayout(act)
        cl.addWidget(self.act_w)
        qpage = QWidget()
        qpl = QVBoxLayout(qpage)
        qpl.setContentsMargins(0, 0, 0, 0)
        qpl.addWidget(scroll(qp), 1)
        self.hints = QVBoxLayout()
        self.hints.setContentsMargins(0, 0, 0, 16)
        qpl.addLayout(self.hints)
        self.stack.addWidget(qpage)

        # Ergebnis
        rp = QWidget()
        rl = QHBoxLayout(rp)
        rl.setContentsMargins(36, 26, 36, 30)
        rl.addStretch(1)
        res = QWidget()
        res.setMaximumWidth(840)
        res.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.res_lay = QVBoxLayout(res)
        self.res_lay.setContentsMargins(0, 0, 0, 0)
        self.res_lay.setSpacing(14)
        rl.addWidget(res, 100, Qt.AlignTop)
        rl.addStretch(1)
        self.stack.addWidget(scroll(rp))

        self.tick = QTimer(self)
        self.tick.setInterval(500)
        self.tick.timeout.connect(self._tick)

        def sc(keys, fn):
            for k in keys:
                s = QShortcut(QKeySequence(k), self)
                s.setContext(Qt.WidgetWithChildrenShortcut)
                s.activated.connect(fn)
        sc(["Return", "Enter", "Space"], self.primary_action)
        for n in range(1, 9):
            sc([str(n)], lambda n=n: self.number(n))

    # ------------------------------------------------------------------
    def begin(self, set_id: str, exam: Exam):
        self.set_id = set_id
        self.cs = self.win.storage.load_set(set_id)
        self.exam = exam
        self.title.setText(f"Prüfung  ·  {self.cs.title}")
        self.top.show()
        self.stack.setCurrentIndex(0)
        self.timer_lbl.setVisible(bool(exam.time_limit))
        if exam.time_limit:
            self.tick.start()
            self._tick()
        self.show_question()

    @property
    def running(self) -> bool:
        return self.exam is not None and not self.exam.done

    def _tick(self):
        if not self.running:
            self.tick.stop()
            return
        rem = self.exam.remaining()
        if rem is None:
            return
        self.timer_lbl.setText(format_duration(rem))
        set_prop(self.timer_lbl, "role", "bad" if rem <= 60 else "accent")
        if rem <= 0:
            self.exam.finish(timed_out=True)
            self.finish()

    def show_question(self):
        ex = self.exam
        if ex.done:
            self.finish()
            return
        q = ex.current
        c = self.cs.card(q.card_id)
        self.cur, self.q = c, q
        self.progress.setRange(0, ex.total)
        self.progress.setValue(ex.pos)
        self.counter.setText(f"Frage {ex.pos + 1} / {ex.total}")
        clear_layout(self.meta)
        if c.chapter:
            self.meta.addWidget(label(c.chapter, "chip"))
        self.meta.addStretch(1)
        self.question.setText(c.question)
        clear_layout(self.opt_box)
        self.opt_buttons = []
        self.selected = set()
        self.revealed = False
        self.answer_box.hide()
        if q.kind == "mc":
            self.reveal_btn.hide()
            self.hint.setText(f"Mehrere Antworten richtig ({len(q.correct)})." if len(q.correct) > 1
                              else "Eine Antwort ist richtig.")
            self.hint.show()
            for i, opt in enumerate(q.options):
                b = OptionButton(i + 1, opt)
                b.clicked.connect(lambda _=False, i=i: self.toggle(i))
                self.opt_box.addWidget(b)
                self.opt_buttons.append(b)
            self.act_w.show()
            self.submit_btn.setEnabled(False)
        else:
            self.hint.hide()
            self.reveal_btn.show()
            self.act_w.hide()
        self._hints()
        self.setFocus()

    def _hints(self):
        clear_layout(self.hints)
        if self.q.kind == "mc":
            pairs = [(f"1–{len(self.q.options)}", "auswählen"), ("Enter", "abgeben")]
        elif not self.revealed:
            pairs = [("Leertaste", "Antwort zeigen")]
        else:
            pairs = [("1", "nicht gewusst"), ("2", "teilweise"), ("3", "gewusst")]
        pairs.append(("Esc", "abbrechen"))
        self.hints.addWidget(hint_row(pairs))

    def toggle(self, i: int):
        if self.q.kind != "mc" or i >= len(self.q.options):
            return
        if len(self.q.correct) == 1:
            self.selected = {i}
        elif i in self.selected:
            self.selected.discard(i)
        else:
            self.selected.add(i)
        for j, b in enumerate(self.opt_buttons):
            b.set_state("selected" if j in self.selected else "")
        self.submit_btn.setEnabled(bool(self.selected))

    def submit(self):
        if self.q.kind == "mc" and self.selected:
            self.exam.answer(selected=self.selected)
            self.show_question()

    def skip(self):
        if self.q.kind == "mc":
            self.exam.answer(selected=set())
            self.show_question()

    def reveal(self):
        if self.q.kind == "flash" and not self.revealed:
            self.revealed = True
            self.reveal_btn.hide()
            self.answer.setText(self.cur.flash_answer)
            self.answer_box.show()
            self._hints()

    def rate(self, r: int):
        if self.q.kind == "flash" and self.revealed:
            self.exam.answer(rating=r)
            self.show_question()

    def primary_action(self):
        if self.stack.currentIndex() == 1:
            self.win.open_set(self.set_id, "exam")
        elif self.q.kind == "mc":
            self.submit()
        else:
            self.reveal()

    def number(self, n: int):
        if self.stack.currentIndex() != 0:
            return
        if self.q.kind == "mc":
            self.toggle(n - 1)
        elif self.revealed and n in (1, 2, 3):
            self.rate(n)

    def abort(self):
        if self.running:
            if not self.win.confirm("Prüfung abbrechen?", "Die bisherigen Antworten werden nicht gewertet.",
                                    "Abbrechen", danger=True, cancel_text="Weiter prüfen"):
                return
            self.tick.stop()
            self.exam = None
        self.win.open_set(self.set_id, "exam")

    def handle_escape(self) -> bool:
        if self.stack.currentIndex() == 1:
            self.win.open_set(self.set_id, "exam")
        else:
            self.abort()
        return True

    def can_leave(self) -> bool:
        if self.running:
            if not self.win.confirm("Prüfung abbrechen?", "Die bisherigen Antworten werden nicht gewertet.",
                                    "Abbrechen", danger=True, cancel_text="Weiter prüfen"):
                return False
            self.tick.stop()
            self.exam = None
        return True

    # ------------------------------------------------------------ Ergebnis
    def finish(self):
        self.tick.stop()
        ex = self.exam
        ex.finish(ex.timed_out)
        st = self.win.storage
        prog = st.load_progress(self.set_id)
        prog.exams.append(ex.record())
        self.tokens = self.win.reward_exam(sum(1 for q in ex.questions if q.answered), ex.percent >= 50)
        prog.exams = prog.exams[-100:]
        st.save_progress(self.set_id, prog)
        self.top.hide()
        clear_layout(self.hints)
        self._build_result()
        self.stack.setCurrentIndex(1)
        self.setFocus()

    def _build_result(self):
        ex = self.exam
        L = self.res_lay
        clear_layout(L)
        head, hl = card((32, 28, 32, 28), 6)
        top = QHBoxLayout()
        top.setSpacing(24)
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(label("ERGEBNIS", "caps"))
        left.addWidget(label(f"{ex.percent:.0f} %", "big"))
        passed = ex.percent >= 50
        left.addWidget(label("Bestanden" if passed else "Nicht bestanden", "ok" if passed else "bad"))
        top.addLayout(left)
        top.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(4)
        right.addWidget(label("NOTE", "caps"), 0, Qt.AlignRight)
        right.addWidget(label(format_grade(ex.grade), "big"), 0, Qt.AlignRight)
        right.addWidget(label(f"{str(ex.points).replace('.', ',').removesuffix(',0')} von {ex.total} Punkten",
                              "muted"), 0, Qt.AlignRight)
        top.addLayout(right)
        hl.addLayout(top)
        info = f"Dauer {format_duration(ex.duration)}"
        if ex.timed_out:
            unanswered = sum(1 for q in ex.questions if not q.answered)
            info += f" · Zeit abgelaufen – {unanswered} Fragen unbeantwortet"
        hl.addWidget(label(info, "small"))
        if self.win.pet_mode_on and getattr(self, "tokens", 0):
            from .pet_page import coin_label
            hl.addSpacing(6)
            hl.addWidget(coin_label(f"+{self.tokens} Tokens für {self.win.pet.name}", "accent", 2))
        L.addWidget(head)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.only_wrong = QCheckBox("Nur Fehler anzeigen")
        self.only_wrong.setCursor(Qt.PointingHandCursor)
        self.only_wrong.toggled.connect(self._fill_review)
        btns.addWidget(self.only_wrong)
        btns.addStretch(1)
        wrong = ex.wrong_ids()
        if wrong:
            pb = button(f"Fehler üben ({len(wrong)})")
            pb.clicked.connect(lambda: self.win.practice_ids(self.set_id, wrong))
            btns.addWidget(pb)
        again = button("Neue Prüfung")
        again.clicked.connect(lambda: self.win.open_set(self.set_id, "exam"))
        btns.addWidget(again)
        back = button("Zurück zum Set", "primary")
        back.clicked.connect(lambda: self.win.open_set(self.set_id))
        btns.addWidget(back)
        L.addLayout(btns)

        self.review, self.review_lay = card((26, 20, 26, 20), 0)
        L.addWidget(self.review)
        self._fill_review()

    def _fill_review(self, *_):
        ex = self.exam
        clear_layout(self.review_lay)
        only = self.only_wrong.isChecked()
        shown = 0
        for i, q in enumerate(ex.questions, 1):
            if only and q.rating == 3:
                continue
            c = self.cs.card(q.card_id)
            if c is None:
                continue
            if shown:
                self.review_lay.addSpacing(14)
                self.review_lay.addWidget(divider())
                self.review_lay.addSpacing(14)
            shown += 1
            head = QHBoxLayout()
            head.setSpacing(10)
            status = {3: ("Richtig", "ok"), 2: ("Teilweise", "mid"), 1: ("Falsch", "bad"),
                      None: ("Nicht beantwortet", "bad")}[q.rating]
            if q.kind == "mc" and q.answered and not q.selected:
                status = ("Übersprungen", "bad")
            head.addWidget(label(f"Frage {i}", "caps"))
            head.addStretch(1)
            head.addWidget(label(status[0], status[1]))
            self.review_lay.addLayout(head)
            self.review_lay.addSpacing(4)
            self.review_lay.addWidget(label(c.question, "h3", wrap=True))
            self.review_lay.addSpacing(6)
            if q.kind == "mc":
                for j, opt in enumerate(q.options):
                    mark = "✓" if j in q.correct else ("✕" if j in q.selected else "·")
                    role = "ok" if j in q.correct else ("bad" if j in q.selected else "muted")
                    suffix = "  (deine Wahl)" if j in q.selected else ""
                    lb = label(f"{mark}  {opt}{suffix}", role if (j in q.correct or j in q.selected) else "muted",
                               wrap=True)
                    self.review_lay.addWidget(lb)
                if c.answer and c.answer not in c.mc_correct:
                    self.review_lay.addSpacing(4)
                    self.review_lay.addWidget(label(c.answer, "muted", wrap=True))
            else:
                self.review_lay.addWidget(label(c.flash_answer, None, wrap=True))
            if c.explanation:
                self.review_lay.addSpacing(4)
                self.review_lay.addWidget(label(c.explanation, "small", wrap=True))
        if not shown:
            self.review_lay.addWidget(label("Keine Fehler – alles richtig!", "ok"))
