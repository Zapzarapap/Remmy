"""Durchlauf durch die echte Oberfläche (offscreen)."""
import json
import os
from datetime import timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from remmy.core.cardformat import load_file, parse_text
from remmy.core.storage import Storage
from remmy.ui import dialogs
from remmy.ui.mainwindow import ASSETS, MainWindow
from remmy.ui.theme import apply_theme, theme

EXAMPLE = os.path.join(ASSETS, "beispiel.json")


@pytest.fixture(scope="session")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    st = Storage(str(tmp_path / "data"))
    st.settings["theme"] = "light"
    apply_theme(app, "light")
    w = MainWindow(st)
    w.confirm = lambda *a, **k: True
    w.resize(1200, 820)
    w.show()
    w.activateWindow()
    QTest.qWaitForWindowActive(w, 2000)
    yield w
    w.editor.dirty = False
    w.exam.exam = None
    w.close()
    w.deleteLater()
    app.processEvents()


def load_example(win):
    cs, warns = load_file(EXAMPLE)
    assert not warns
    return win.import_cardset(cs, warns), cs


def key(win, k, mod=Qt.NoModifier):
    if QApplication.activeWindow() is not win:   # Offscreen-Plattform verliert gelegentlich die Aktivierung
        win.activateWindow()
        QTest.qWaitForWindowActive(win, 2000)
    assert QApplication.activeWindow() is win
    target = win.focusWidget() or win
    QTest.keyClick(target, k, mod)
    QApplication.processEvents()


def test_example_file_is_valid():
    cs, warns = load_file(EXAMPLE)
    assert len(cs.cards) == 12 and cs.mc_count == 10 and not warns


def test_import_and_conflict(win, monkeypatch):
    assert win.stack.currentWidget() is win.library
    sid, cs = load_example(win)
    assert win.stack.currentWidget() is win.setpage and win.setpage.set_id == sid
    assert win.storage.settings["last_set"] == sid

    class Fake:
        def __init__(self, *a):
            self.choice = Fake.pick
        def exec(self):
            return 1
    monkeypatch.setattr("remmy.ui.mainwindow.ImportConflictDialog", Fake)
    extra, _ = parse_text(json.dumps({"title": cs.title, "cards": [
        {"question": "Neu?", "answer": "Ja"},
        {"question": cs.cards[0].question, "answer": "Geändert"}]}))
    Fake.pick = "merge"
    assert win.import_cardset(extra, []) == sid
    merged = win.storage.load_set(sid)
    assert len(merged.cards) == 13 and merged.cards[0].answer == "Geändert"
    Fake.pick = "new"
    sid2 = win.import_cardset(extra, [])
    assert sid2 != sid and len(win.storage.list_sets()) == 2
    Fake.pick = "replace"
    win.import_cardset(cs, [])
    assert len(win.storage.list_sets()) == 2
    win.go_library()
    assert len(win.library.rows) == 2


def test_broken_file_shows_error(win, tmp_path):
    p = tmp_path / "kaputt.json"
    p.write_text('{"title": "x", "cards": [{"question": "q"}]}', encoding="utf-8")
    win.import_file(str(p))
    assert win.storage.list_sets() == []


def test_flashcard_session_keyboard_undo_resume(win, app):
    sid, cs = load_example(win)
    tab = win.setpage.study_tab
    tab.mode.setValue("flash")
    tab.shuffle.setChecked(False)
    assert tab.start_btn.isEnabled() and "12 Karten" in tab.preview.text()
    key(win, Qt.Key_Return)                       # Sitzung starten
    assert win.stack.currentWidget() is win.study
    s = win.study
    assert s.kind == "flash" and s.state == "question" and not s.answer_box.isVisible()
    key(win, Qt.Key_1)                            # vor dem Aufdecken wirkungslos
    assert s.session.pos == 0
    key(win, Qt.Key_Space)
    assert s.state == "answer" and s.answer_box.isVisible() and s.explain.isVisible()
    key(win, Qt.Key_3)
    assert s.session.pos == 1
    first = cs.cards[0].id
    assert win.storage.load_progress(sid).cards[first].box == 2
    key(win, Qt.Key_Z, Qt.ControlModifier)        # rückgängig
    assert s.session.pos == 0 and first not in win.storage.load_progress(sid).cards
    key(win, Qt.Key_Space); key(win, Qt.Key_1)    # nicht gewusst -> Box 1 + Wiedervorlage
    assert win.storage.load_progress(sid).cards[first].box == 1
    assert len(s.session.items) == 13
    key(win, Qt.Key_Space); key(win, Qt.Key_2)
    key(win, Qt.Key_Escape)                       # pausieren
    assert win.stack.currentWidget() is win.setpage
    saved = win.storage.load_progress(sid).session
    assert saved and saved["pos"] == 2

    # „Neustart“: neues Fenster auf denselben Daten setzt fort
    win2 = MainWindow(Storage(win.storage.root))
    win2.show()
    assert win2.library.rows and win2.storage.settings["last_set"] == sid
    win2.quick_study(sid)
    assert win2.stack.currentWidget() is win2.study and win2.study.session.pos == 2
    s2 = win2.study
    guard = 0
    while not s2.session.done and guard < 100:
        guard += 1
        s2.reveal(); s2.rate(3)
    assert s2.session.done and s2.stack.currentIndex() == 1
    prog = win2.storage.load_progress(sid)
    assert prog.session is None and len(prog.cards) == 12
    assert prog.cards[first].box == 1             # Wiedervorlage ändert Leitner nicht
    assert sum(prog.days.values()) == 13
    win2.close()
    win2.deleteLater()
    app.processEvents()


def test_mc_session_single_and_multi(win):
    sid, cs = load_example(win)
    single, multi, plain = cs.cards[0], cs.cards[3], cs.cards[2]
    win.start_study(sid, [single, multi, plain], "mc", "all")
    s = win.study
    assert s.kind == "mc" and len(s.correct) == 1 and not s.check_btn.isVisible()
    wrong = next(i for i in range(len(s.options)) if i not in s.correct)
    key(win, getattr(Qt, f"Key_{wrong + 1}"))     # Einfachauswahl prüft sofort
    assert s.state == "checked" and s.feedback.isVisible() and s.next_btn.isVisible()
    assert win.storage.load_progress(sid).cards[single.id].box == 1
    key(win, Qt.Key_Return)
    assert s.cur.id == multi.id and len(s.correct) == 2 and s.check_btn.isVisible()
    assert not s.check_btn.isEnabled()
    key(win, Qt.Key_Return)                       # ohne Auswahl passiert nichts
    assert s.state == "question"
    one = sorted(s.correct)[0]
    s.toggle(one)
    key(win, Qt.Key_Return)
    assert s.state == "checked"
    assert win.storage.load_progress(sid).cards[multi.id].r2 == 1   # teilweise
    key(win, Qt.Key_Space)
    assert s.cur.id == plain.id and s.kind == "flash"   # ohne MC -> Karteikarte
    s.reveal(); s.rate(3)
    # single wurde erneut eingereiht
    assert not s.session.done and s.cur.id == single.id
    for i in s.correct:
        s.toggle(i)
    s.next_card()
    assert s.session.done
    assert win.storage.load_progress(sid).cards[single.id].box == 1


def test_practice_does_not_touch_leitner(win):
    sid, cs = load_example(win)
    win.practice_ids(sid, [cs.cards[0].id, cs.cards[2].id], "flash")
    s = win.study
    assert not s.session.graded
    s.reveal(); s.rate(3); s.reveal(); s.rate(3)
    prog = win.storage.load_progress(sid)
    assert s.session.done and prog.cards == {} and prog.session is None


def test_filters_and_scopes(win):
    sid, cs = load_example(win)
    tab = win.setpage.study_tab
    tab.filters.chapters._set_all(False)
    assert not tab.start_btn.isEnabled()
    tab.filters.chapters.checks[0][1].setChecked(True)
    assert "3 Karten" in tab.preview.text()
    assert "1 von 4 Kapiteln" in tab.filters.summary.text()
    assert tab.preview.text() == "3 Karten in dieser Sitzung: 3 neu. Mehr gibt dein Filter nicht her."
    tab.scope.setCurrentIndex(tab.scope.findData("weak"))
    assert not tab.start_btn.isEnabled()
    tab.scope.setCurrentIndex(tab.scope.findData("due"))
    tab.start()
    assert len(win.study.session.items) == 3


def test_exam_flow_and_timeout(win):
    sid, cs = load_example(win)
    win.open_set(sid, "exam")
    tab = win.setpage.exam_tab
    tab.kind.setValue("mc"); tab._changed()
    assert tab.count.maximum() == 10
    tab.count.setValue(4)
    tab.start()
    e = win.exam
    assert win.stack.currentWidget() is e and e.exam.total == 4
    before = win.storage.load_progress(sid).cards
    for n in range(4):
        q = e.q
        assert q.kind == "mc" and not e.submit_btn.isEnabled()
        if n == 0:
            e.skip()
        else:
            for i in q.correct:
                key(win, getattr(Qt, f"Key_{i + 1}"))
            key(win, Qt.Key_Return)
    assert e.stack.currentIndex() == 1 and e.exam.points == 3
    prog = win.storage.load_progress(sid)
    assert len(prog.exams) == 1 and prog.exams[0]["percent"] == 75.0 and prog.exams[0]["grade"] == 2.3
    assert prog.cards == before                    # Prüfung ändert Leitner nicht
    e.only_wrong.setChecked(True)
    key(win, Qt.Key_Return)
    assert win.stack.currentWidget() is win.setpage

    # gemischt mit Karteikarte + Zeitablauf
    win.start_exam(sid, 12, "flash", None, None, 1)
    assert e.q.kind == "flash"
    key(win, Qt.Key_Space); key(win, Qt.Key_3)
    assert e.exam.pos == 1
    e.exam.started -= timedelta(seconds=120)
    e._tick()
    assert e.stack.currentIndex() == 1 and e.exam.timed_out
    rec = win.storage.load_progress(sid).exams[-1]
    assert rec["answered"] == 1 and rec["timed_out"] and rec["grade"] == 5.0
    # laufende Prüfung blockiert das Verlassen, wenn man nicht bestätigt
    win.start_exam(sid, 3, "mixed", None, None, 0)
    win.confirm = lambda *a, **k: False
    win.go_library()
    assert win.stack.currentWidget() is e
    win.confirm = lambda *a, **k: True
    key(win, Qt.Key_Escape)
    assert win.stack.currentWidget() is win.setpage


def test_editor_create_edit_keep_progress(win):
    win.open_editor(None)
    ed = win.editor
    assert not ed.save()                           # ohne Titel
    ed.title.setText("Mein Set")
    assert not ed.save()                           # ohne Karte
    ed.question.setPlainText("Was ist 2+2?")
    ed.answer.setPlainText("4")
    ed.wrong.setPlainText("3\n5\n4")               # 4 kollidiert mit der Antwort
    assert "sowohl" in ed.mc_status.text()
    assert not ed.save()
    ed.wrong.setPlainText("3\n5")
    assert "aktiv" in ed.mc_status.text()
    ed.chapter.setEditText("Mathe")
    ed.tags.setText("leicht, #rechnen")
    ed.add_card()
    assert ed.cur == 1 and ed.chapter.currentText() == "Mathe"
    ed.question.setPlainText("Hauptstadt von Frankreich?")
    ed.answer.setPlainText("Paris")
    ed.add_card()                                  # leere Karte wird beim Speichern ignoriert
    assert ed.save()
    sid = win.setpage.set_id
    cs = win.storage.load_set(sid)
    assert [c.question for c in cs.cards] == ["Was ist 2+2?", "Hauptstadt von Frankreich?"]
    assert cs.cards[0].tags == ["leicht", "rechnen"] and cs.cards[0].has_mc and not cs.cards[1].has_mc

    # lernen, dann Antwort ändern -> Fortschritt bleibt; Karte löschen -> Fortschritt weg
    win.start_study(sid, cs.cards, "flash", "all")
    win.study.reveal(); win.study.rate(3); win.study.reveal(); win.study.rate(3)
    win.open_editor(sid, cs.cards[1].id)
    assert ed.cur == 1
    ed.answer.setPlainText("Paris (an der Seine)")
    ed.list.setCurrentRow(0)
    ed.delete_card()
    assert ed.save()
    cs2 = win.storage.load_set(sid)
    prog = win.storage.load_progress(sid)
    assert len(cs2.cards) == 1 and cs2.cards[0].answer.startswith("Paris (")
    assert list(prog.cards) == [cs.cards[1].id] and prog.cards[cs.cards[1].id].box == 2
    # ungespeicherte Änderungen blockieren das Verlassen (Dialog = Abbrechen)
    win.open_editor(sid)
    ed.title.setText("Anders")
    win.go_library()
    assert win.stack.currentWidget() is ed
    key(win, Qt.Key_S, Qt.ControlModifier)
    assert win.stack.currentWidget() is win.setpage and win.storage.load_set(sid).title == "Anders"


def test_export_roundtrip_reset_delete(win, tmp_path, monkeypatch):
    sid, cs = load_example(win)
    out = tmp_path / "export.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    win.export_set(sid)
    again, warns = load_file(str(out))
    assert not warns and [c.id for c in again.cards] == [c.id for c in cs.cards]
    assert again.to_dict() == win.storage.load_set(sid).to_dict()
    win.start_study(sid, cs.cards[:2], "flash", "all")
    win.study.reveal(); win.study.rate(3)
    win.study.leave()
    win.reset_progress(sid)
    prog = win.storage.load_progress(sid)
    assert prog.cards == {} and prog.session is None
    win.delete_set(sid)
    assert win.storage.list_sets() == [] and win.stack.currentWidget() is win.library
    assert win.storage.settings["last_set"] == ""


def test_dialogs_theme_and_shortcuts(win, app):
    d = dialogs.PromptDialog(win, win.storage)
    d.copy()                                       # ohne Thema: kein Kopieren
    assert d.topic.property("error") is True
    d.topic.setText("Produktionslogistik")
    d.count.setValue(40)
    d.copy()
    clip = QGuiApplication.clipboard().text()
    assert "Produktionslogistik" in clip and "40 Lernkarten" in clip and '"remmy": 1' in clip

    QGuiApplication.clipboard().setText("Klar, hier:\n```json\n" + open(EXAMPLE, encoding="utf-8").read() + "\n```")
    p = dialogs.PasteDialog(win)
    assert "cards" in p.edit.toPlainText()         # Zwischenablage erkannt
    p.try_import()
    assert p.result and len(p.result[0].cards) == 12
    p2 = dialogs.PasteDialog(win)
    p2.edit.setPlainText("kein json")
    p2.try_import()
    assert p2.result is None and p2.error.isVisible() or p2.error.text()

    s = dialogs.SettingsDialog(win, win.storage)
    s.requeue.setChecked(False); s.save()
    assert win.storage.settings["requeue_wrong"] is False
    sid, cs = load_example(win)
    win.quick_study(sid)
    assert len(win.study.session.items) == 12 and not win.study.session.requeue
    win.study.leave()
    dialogs.ShortcutsDialog(win)

    assert not theme.dark
    key(win, Qt.Key_D, Qt.ControlModifier)
    assert theme.dark and win.storage.settings["theme"] == "dark"
    key(win, Qt.Key_3, Qt.ControlModifier)
    assert win.setpage.stack.currentWidget() is win.setpage.stats_tab
    key(win, Qt.Key_Escape)
    assert win.stack.currentWidget() is win.library
    win.toggle_theme()
    assert not theme.dark


def test_session_size_and_skip(win):
    sid, cs = load_example(win)                  # 12 Karten
    tab = win.setpage.study_tab
    assert tab.size.value() == "20"
    assert "12 Karten in dieser Sitzung: 12 neu. Mehr hat dieses Set nicht." in tab.preview.text()
    tab.size.buttons["10"].click()
    assert win.storage.settings["session_size"] == 10
    assert tab.preview.text().startswith("10 Karten in dieser Sitzung: 10 neu")
    win.go_library()
    win.quick_study(sid)                         # Bibliothek nutzt dieselbe Zahl
    s = win.study
    assert len(s.session.items) == 10
    first = s.cur.id
    key(win, Qt.Key_S)                           # vor dem Aufdecken überspringen
    assert s.session.skipped == [first] and len(s.session.items) == 9 and s.cur.id != first
    assert first not in win.storage.load_progress(sid).cards
    key(win, Qt.Key_Z, Qt.ControlModifier)
    assert s.cur.id == first and s.session.skipped == []
    key(win, Qt.Key_Space)
    assert s.skip_row.isVisible()
    key(win, Qt.Key_S)                           # auch nach dem Aufdecken
    assert s.session.skipped == [first]
    saved = win.storage.load_progress(sid).session
    assert saved["skipped"] == [first]
    key(win, Qt.Key_Escape)
    win.resume_study(sid)                        # Fortsetzen = gleiche Sitzung, Karte bleibt draußen
    assert all(it["id"] != first for it in win.study.session.items)
    s = win.study
    while not s.session.done:
        if s.kind == "flash":
            s.reveal(); s.rate(3)
        else:
            s.toggle(next(iter(s.correct)))
            if s.state == "question":
                s.check()
            assert not s.skip_row.isVisible()    # nach dem Prüfen kein „Später“
            s.next_card()
    assert s.stack.currentIndex() == 1
    prog = win.storage.load_progress(sid)
    assert len(prog.cards) == 9 and first not in prog.cards and prog.session is None
    # nächste Sitzung: die übersprungene Karte ist wieder dabei (fällige zuerst, dann neue)
    win.open_set(sid)
    sel = win.setpage.study_tab._selection()
    assert first in {c.id for c in sel} and len(sel) == 10


def test_mc_skip_before_check(win):
    sid, cs = load_example(win)
    win.start_study(sid, [cs.cards[3], cs.cards[0]], "mc", "all")
    s = win.study
    s.toggle(next(iter(s.correct)))              # Mehrfachauswahl, noch nicht geprüft
    assert s.state == "question" and s.skip_row.isVisible()
    s.skip()
    assert s.cur.id == cs.cards[0].id and s.session.skipped == [cs.cards[3].id]
