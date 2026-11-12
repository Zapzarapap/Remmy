"""Screenshots des Pet Mode (offscreen) zur Sichtprüfung."""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
OUT = sys.argv[1]
MODE = sys.argv[2] if len(sys.argv) > 2 else "light"
os.makedirs(OUT, exist_ok=True)
os.environ["REMMY_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from remmy.app import _load_fonts  # noqa: E402
from remmy.core.cardformat import load_file  # noqa: E402
from remmy.core.storage import Storage  # noqa: E402
from remmy.ui import dialogs  # noqa: E402
from remmy.ui.mainwindow import ASSETS, MainWindow  # noqa: E402
from remmy.ui.theme import apply_theme  # noqa: E402

app = QApplication([])
app.setStyle("Fusion")
f = QFont(_load_fonts()); f.setPixelSize(14); app.setFont(f)
st = Storage()
st.settings["theme"] = MODE
apply_theme(app, MODE)
win = MainWindow(st)
win.resize(1280, 860)
win.show()


def pump(sec=0.0):
    for _ in range(4):
        app.processEvents()
    for sc in [w for w in (win.pet_strip.scene, win.mini.scene, win.petpage.scene) if w]:
        t = 0.0
        while t < sec:
            sc.step(0.05); t += 0.05
    for _ in range(3):
        app.processEvents()


def shot(name, sec=0.0):
    win._toast.hide()
    pump(sec)
    win.grab().save(os.path.join(OUT, f"{MODE}-pet-{name}.png"))


cs, w = load_file(os.path.join(ASSETS, "beispiel.json"))
sid = win.import_cardset(cs, w)
d = dialogs.SettingsDialog(win, st)
d.show(); d.pet_mode.setChecked(True)
for _ in range(30): pump()
d.grab().save(os.path.join(OUT, f"{MODE}-pet-00-settings.png")); d.save()
win.update_pet_overlays()
win.go_pet()
shot("01-chooser")
win.petpage._select("cat"); win.petpage.name_edit.setText("Mimi"); win.petpage._confirm()
win.pet.earn(2000)
for i in ("cat_tree", "yarn", "garden", "gnome", "flowers", "fish", "fish", "milk"):
    win.pet.buy(i)
win.pet_changed(); win.petpage.refresh()
shot("02-page", 2.0)
def scrolled(name, idx):
    win.petpage.tabs.setCurrentIndex(idx)
    pump()
    sb = win.petpage.area.verticalScrollBar(); sb.setValue(sb.maximum())
    shot(name)
    sb.setValue(0)


scrolled("03-shop-habitats", 0)
scrolled("03b-shop-homes", 1)
scrolled("03c-shop-toys", 2)
scrolled("04-shop-snacks", 3)
scrolled("04b-shop-deco", 4)
win.petpage.feed("fish"); shot("05-feeding", 1.2)
win.go_library(); shot("06-library-strip", 1.5)
win.open_set(sid); shot("07-set-strip", 1.0)
win.open_set(sid, "cards"); shot("07b-set-cards-strip", 1.0)
st.settings["pet_side"] = "left"; win.pet_strip.refresh(False); win.update_pet_overlays()
win.go_library(); shot("07c-library-left", 1.0)
st.settings["pet_side"] = "right"; win.pet_strip.refresh(False); win.update_pet_overlays()
win.resize(940, 700); win.go_pet(); win.petpage.tabs.setCurrentIndex(1); pump(); shot("07d-pet-narrow", .5)
win.resize(1280, 860)
win.quick_study(sid)
s = win.study
s.reveal(); s.rate(3)
shot("08-study-mini", 0.2)
win.study.leave()
win.go_pet()
win.petpage._start_choose(); win.petpage._select("otter"); win.petpage._confirm()
for i in ("otter_raft", "slide", "lilies", "reeds", "crab"):
    win.pet.buy(i)
win.pet_changed(); win.petpage.refresh()
shot("09-otter", 3.0)
print("ok")
