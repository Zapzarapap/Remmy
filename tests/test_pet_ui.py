"""Pet Mode in der echten Oberfläche (offscreen)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from remmy.core.cardformat import load_file
from remmy.core.storage import Storage
from remmy.pet.state import SESSION_BONUS, WELCOME_GIFT
from remmy.ui import dialogs
from remmy.ui.mainwindow import ASSETS, MainWindow
from remmy.ui.pet_page import ItemCard
from remmy.ui.theme import apply_theme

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
    QApplication.processEvents()
    yield w
    w.exam.exam = None
    w.close()
    w.deleteLater()
    app.processEvents()


def study_all(win, sid, rating=3):
    win.quick_study(sid)
    s = win.study
    while not s.session.done:
        if s.kind == "flash":
            s.reveal(); s.rate(rating)
        else:
            for i in s.correct:
                s.toggle(i)
            if s.state == "question":
                s.check()
            s.next_card()
    return s


def enable_pet(win, animal="otter", name="Flitzi"):
    d = dialogs.SettingsDialog(win, win.storage)
    d.pet_mode.setChecked(True)
    d.save()
    win.update_pet_overlays()
    win.go_pet()
    page = win.petpage
    assert page.choices and page.pick == "dog"
    page._select(animal)
    page.name_edit.setText(name)
    page._confirm()
    QApplication.processEvents()


def test_pet_mode_off_by_default_but_tokens_count(win):
    assert not win.storage.settings["pet_mode"]
    cs, _ = load_file(EXAMPLE)
    sid = win.import_cardset(cs, [])
    win.go_library()
    assert not win.token_chip.isVisible() and not win.pet_strip.isVisible()
    s = study_all(win, sid)
    assert win.pet.tokens == 12 + SESSION_BONUS + 2          # 12 Karten, Durchlauf, Serie Tag 1
    assert not win.mini.isVisible()
    win.go_pet()                                              # ohne Pet Mode keine Seite
    assert win.stack.currentWidget() is not win.petpage


def test_enable_choose_and_earn(win):
    cs, _ = load_file(EXAMPLE)
    sid = win.import_cardset(cs, [])
    enable_pet(win)
    p = win.pet
    assert p.animal == "otter" and p.name == "Flitzi" and p.tokens == WELCOME_GIFT
    assert win.stack.currentWidget() is win.petpage and win.petpage.scene is not None
    assert win.token_chip.isVisible()
    win.go_library()
    strip = win.pet_strip
    assert strip.isVisible() and strip.scene.animal == "otter" and strip.scene.calm
    # eigener Streifen unter dem Inhalt: nichts überlappt
    assert win.stack.geometry().bottom() < strip.geometry().top()
    win.open_set(sid, "cards")
    assert strip.isVisible()
    # Lernen: Mini-Tier, Tokens pro Karte, Rückgängig bucht zurück
    win.quick_study(sid)
    assert win.mini.isVisible() and not win.pet_strip.isVisible()
    s = win.study
    s.reveal() if s.kind == "flash" else None
    if s.kind == "flash":
        s.rate(3)
    else:
        s.toggle(next(iter(s.correct)))
        if s.state == "question":
            s.check()
    assert p.tokens == WELCOME_GIFT + 1
    assert any(q.text == "+1" for q in win.mini.scene.particles)
    s.undo()
    assert p.tokens == WELCOME_GIFT
    s.leave()
    s = study_all(win, sid)
    summary_text = " ".join(l.text() for l in s.summary.findChildren(type(win.token_label.text_label)))
    assert "Tokens" in summary_text
    assert p.tokens == WELCOME_GIFT + 12 + SESSION_BONUS + 2
    # Prüfung
    win.start_exam(sid, 4, "mc", None, None, 0)
    e = win.exam
    for _ in range(4):
        e.toggle(next(iter(e.q.correct)))
        e.submit()
    assert e.tokens == 4 // 2 and p.tokens == WELCOME_GIFT + 12 + SESSION_BONUS + 2 + 2


def test_shop_buy_place_feed(win):
    enable_pet(win, "dog", "")
    p = win.pet
    assert p.name == "Bello"
    page = win.petpage
    page.tabs.setCurrentIndex(1)                              # Rückzugsorte
    cards = [c for c in page.findChildren(ItemCard) if c.isVisible()]
    assert {c.item.id for c in cards} == {"kennel", "dog_basket", "dog_tipi"}
    page.buy("dog_basket")
    assert p.setup.home == "dog_basket" and p.tokens == WELCOME_GIFT - 120
    assert page.scene.home is not None and page.scene.home.id == "dog_basket"
    page.buy("kennel")                                        # zu teuer
    assert "kennel" not in p.owned
    page.tabs.setCurrentIndex(3)                              # Snacks
    page.buy("bone")
    assert p.snacks == {"bone": 1}
    scene = page.scene
    page.feed("bone")
    assert p.snacks == {} and page.scene is scene and scene.snack is not None
    for _ in range(200):
        scene.step(0.05)
    assert scene.snack is None
    page.remove("dog_basket")
    assert p.setup.home == "" and page.scene.home is None
    page.place("dog_basket")
    assert p.setup.home == "dog_basket"
    # Name ändern
    page._edit_name()
    page.name_edit.setText("Rex")
    page._save_name()
    assert p.name == "Rex" and "Rex" in win.pet_strip.scene.toolTip()
    # Tier wechseln behält Gekauftes
    page._start_choose()
    page._select("cat")
    page._confirm()
    assert p.animal == "cat" and p.tokens == WELCOME_GIFT - 120 - 10 and "dog_basket" in p.owned
    page._start_choose()
    page._select("dog")
    page._confirm()
    assert p.setup.home == "dog_basket" and p.name == "Rex"


def test_theme_and_disable(win):
    enable_pet(win, "turtle")
    win.toggle_theme()
    assert win.petpage.scene.night
    win.go_library()
    assert win.pet_strip.scene.night
    win.activateWindow()
    QTest.qWaitForWindowActive(win, 2000)
    QTest.keyClick(win, Qt.Key_T, Qt.ControlModifier)
    assert win.stack.currentWidget() is win.petpage
    d = dialogs.SettingsDialog(win, win.storage)
    d.pet_mode.setChecked(False)
    d.save()
    win.update_pet_overlays()
    assert not win.pet_strip.isVisible() and not win.token_chip.isVisible()
    win.toggle_theme()


def test_side_calm_and_wheel(win):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    enable_pet(win, "cat")
    win.go_library()
    strip = win.pet_strip
    assert strip.scene.geometry().left() > win.width() / 2              # rechts
    d = dialogs.SettingsDialog(win, win.storage)
    assert d.pet_opts.isVisible() or not d.isVisible()
    d.pet_side.setValue("left")
    d.pet_calm.setChecked(False)
    d.save()
    win.pet_strip.refresh(reload_scene=False)
    win.update_pet_overlays()
    QApplication.processEvents()
    assert strip.scene.geometry().right() < win.width() / 2              # links
    assert not strip.scene.calm
    # ruhiger Modus: bewegt sich deutlich weniger als normal (gleicher Zufall)
    def movement(calm):
        sc = strip.scene
        sc.calm = calm
        sc.reload()
        sc.rng.seed(7)
        sc.x = 50.0
        moved, last = 0.0, sc.x
        for _ in range(2400):                                             # 120 s
            sc.step(0.05)
            moved += abs(sc.x - last)
            last = sc.x
        return moved
    lively, calm = movement(False), movement(True)
    assert calm < lively / 2, (calm, lively)
    # Mausrad über den Shop-Reitern wechselt keinen Reiter
    win.go_pet()
    page = win.petpage
    page.tabs.setCurrentIndex(1)
    ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.NoButton,
                     Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(page.tabs, ev)
    assert page.tabs.currentIndex() == 1
    # schmales Fenster: Shop passt in die Breite
    win.resize(920, 700)
    for _ in range(6):
        QApplication.processEvents()
    from PySide6.QtWidgets import QWidget
    body = page.area.widget()
    info = sorted(((c.minimumSizeHint().width(), c.minimumWidth(), c.width(), type(c).__name__,
                    (c.text()[:30] if hasattr(c, "text") else c.objectName()))
                   for c in page.content.findChildren(QWidget)), reverse=True)[:10]
    diag = (f"page={page.width()} viewport={page.area.viewport().width()} body={body.width()} "
            f"bodymin={body.minimumSizeHint().width()} content={page.content.width()} "
            f"contentmin={page.content.minimumSizeHint().width()} scene={page.scene.width()} "
            f"scale={page.scene.scale} avail={page._avail_width()} top={info}")
    assert body.width() <= page.area.viewport().width(), diag
    assert page.content.width() <= page.area.viewport().width(), diag


def test_backup_export_import_roundtrip(win, tmp_path):
    cs, _ = load_file(EXAMPLE)
    sid = win.import_cardset(cs, [])
    enable_pet(win, "otter", "Flitzi")
    study_all(win, sid)
    win.storage.settings["session_size"] = 30
    win.storage.save_settings()
    tokens = win.pet.tokens
    prog_before = win.storage.load_progress(sid).to_dict()
    dest = str(tmp_path / "sicherung")                         # Endung wird ergänzt
    assert win.export_backup(dest)
    assert os.path.exists(dest + ".remmy")

    # alles verändern: Set löschen, Tier wechseln, Tokens ausgeben, Pet Mode aus
    win.delete_set(sid)
    win.pet.choose_animal("dog")
    win.pet.buy("dog_basket")
    win.storage.settings["pet_mode"] = False
    win.storage.save_settings()
    win.update_pet_overlays()
    assert win.storage.list_sets() == [] and win.pet.tokens != tokens

    # Settings-Dialog: Import schließt den Dialog, ohne alte Einstellungen zurückzuschreiben
    d = dialogs.SettingsDialog(win, win.storage)
    win.import_backup = (lambda orig: (lambda path=None, confirm=True:
                                       orig(dest + ".remmy", confirm=False)))(win.import_backup)
    d._import_backup()
    assert d.result() == 0
    assert [i.title for i in win.storage.list_sets()] == [cs.title]
    assert win.storage.load_progress(sid).to_dict() == prog_before
    assert win.storage.settings["pet_mode"] and win.storage.settings["session_size"] == 30
    assert win.pet.animal == "otter" and win.pet.name == "Flitzi" and win.pet.tokens == tokens
    assert win.stack.currentWidget() is win.library and win.pet_strip.isVisible()
    assert win.pet_strip.scene.animal == "otter" and win.token_label.text_label.text() == str(tokens)
    assert win.library.rows and win.library.rows[0].set_id == sid
    # Vorab-Sicherung des überschriebenen Stands existiert
    safety = os.path.join(win.storage.root, "Sicherungen")
    assert len(os.listdir(safety)) == 1


def test_backup_import_rejects_garbage(win, tmp_path):
    bad = tmp_path / "x.remmy"
    bad.write_text("kein zip", encoding="utf-8")
    assert not win.import_backup(str(bad), confirm=False)
    assert not os.path.exists(os.path.join(win.storage.root, "Sicherungen"))
