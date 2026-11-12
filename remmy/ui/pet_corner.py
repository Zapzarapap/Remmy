"""Das Haustier im Hauptmenü (Streifen am unteren Rand) und beim Lernen (Mini in der Ecke)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .pet_scene import PetScene


class PetStrip(QWidget):
    """Eigener schmaler Streifen unter dem Seiteninhalt – überlappt nichts."""
    open_page = Signal()

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(28, 0, 28, 6)
        self.lay.setSpacing(0)
        self.scene = PetScene(win.pet, "strip", 2)
        self.scene.clicked.connect(self.open_page.emit)
        self.lay.addStretch(1)
        self.lay.addWidget(self.scene)
        self.lay.addStretch(0)
        self.setFixedHeight(self.scene.height() + 6)
        self.refresh()

    def refresh(self, reload_scene: bool = True):
        st = self.win.storage.settings
        right = st.get("pet_side", "right") != "left"
        self.lay.setStretch(0, 1 if right else 0)
        self.lay.setStretch(2, 0 if right else 1)
        self.scene.calm = bool(st.get("pet_calm", True))
        self.scene.setToolTip(f"{self.win.pet.name} – Klick öffnet Gehege und Shop (Strg+T)")
        if reload_scene:
            self.scene.reload()


class MiniPet(QWidget):
    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.scene = PetScene(win.pet, "mini", 2)
        lay.addWidget(self.scene)
        self.adjustSize()

    def refresh(self, reload_scene: bool = True):
        if reload_scene:
            self.scene.reload()
