"""Rendert Screenshots aller Seiten (offscreen) zur Sichtprüfung."""
import os, sys, tempfile, json
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
OUT = sys.argv[1] if len(sys.argv) > 1 else "shots"
MODE = sys.argv[2] if len(sys.argv) > 2 else "light"
os.makedirs(OUT, exist_ok=True)
data = tempfile.mkdtemp()
os.environ["REMMY_DATA_DIR"] = data
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QDialog
from remmy.app import _load_fonts
from remmy.core.storage import Storage
from remmy.ui.mainwindow import MainWindow, ASSETS
from remmy.ui.theme import apply_theme
from remmy.ui import dialogs

app = QApplication([])
app.setStyle("Fusion")
fam = _load_fonts()
f = QFont(fam); f.setPixelSize(14); app.setFont(f)
st = Storage()
st.settings["theme"] = MODE
apply_theme(app, MODE)
win = MainWindow(st)
win.resize(1280, 860)
win.show()

def shot(name):
    for _ in range(5):
        app.processEvents()
    win.grab().save(os.path.join(OUT, f"{MODE}-{name}.png"))

shot("01-empty")
from remmy.core.cardformat import load_file
cs, w = load_file(os.path.join(ASSETS, "beispiel.json"))
sid = win.import_cardset(cs, w)
win._toast.hide()
shot("02-set-study")
win.setpage.study_tab.filters._toggle()
shot("02b-set-study-filter")
win.go_library()
shot("03-library")
win.open_set(sid, "exam"); shot("04-set-exam")
win.open_set(sid, "stats"); shot("05-set-stats")
win.open_set(sid, "cards"); shot("06-set-cards")
# Lernsitzung Karteikarte
from remmy.core.session import select_cards
cards = select_cards(cs, st.load_progress(sid), "all", shuffle=False)
win.start_study(sid, cards, "flash", "all")
shot("07-study-question")
win.study.reveal(); shot("08-study-answer")
win.study.leave(); win.open_set(sid); win.setpage.study_tab.size.buttons["10"].click(); shot("02c-set-study-size10")
win.start_study(sid, cards, "flash", "all")
win.study.rate(3); win.study.rate if False else None
# MC
win.start_study(sid, [cs.cards[3]] + cards[:3], "mc", "all")
shot("09-mc-question")
win.study.toggle(0); win.study.toggle(1); shot("10-mc-selected")
win.study.check(); shot("11-mc-checked")
win.study.next_card()
guard = 0
while win.study.stack.currentIndex() == 0 and guard < 50:
    guard += 1
    if win.study.kind == "mc":
        for j in win.study.correct: win.study.toggle(j)
        if win.study.state == "question": win.study.check()
        win.study.next_card()
    else:
        win.study.reveal(); win.study.rate(2)
shot("12-summary")
# Prüfung
win.start_exam(sid, 5, "mixed", None, None, 10)
shot("13-exam")
for i in range(5):
    q = win.exam.q
    if q.kind == "mc":
        win.exam.toggle(0); win.exam.submit()
    else:
        win.exam.reveal(); win.exam.rate(3)
shot("14-exam-result")
win.open_set(sid, "stats"); shot("15-stats-after")
win.go_library(); shot("16-library-after")
win.open_editor(sid); shot("17-editor")
win.editor.dirty = False
win.go_library()
# Dialoge
for name, cls in (("18-prompt", lambda: dialogs.PromptDialog(win, st)),
                  ("19-paste", lambda: dialogs.PasteDialog(win)),
                  ("20-settings", lambda: dialogs.SettingsDialog(win, st)),
                  ("21-keys", lambda: dialogs.ShortcutsDialog(win)),
                  ("22-conflict", lambda: dialogs.ImportConflictDialog(win, "Test", 12, 20))):
    d = cls(); d.show()
    for _ in range(5): app.processEvents()
    d.grab().save(os.path.join(OUT, f"{MODE}-{name}.png")); d.close()
print("done", OUT)
