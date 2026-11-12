"""Das Gehege unten rechts und das Mini-Tier während Lernsitzung und Prüfung."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QVBoxLayout, QWidget

from .pet_page import coin_label
from .pet_scene import PetScene
from .theme import theme
from .widgets import ClickableFrame, label


class PetCorner(QFrame):
    open_page = Signal()

    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 4)
        lay.setSpacing(2)
        self.scene = PetScene(win.pet, "corner", 2)
        self.scene.radius = 9
        self.scene.clicked.connect(self.open_page.emit)
        lay.addWidget(self.scene)
        foot = ClickableFrame()
        foot.setCursor(Qt.PointingHandCursor)
        foot.clicked.connect(self.open_page.emit)
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(4, 2, 4, 2)
        fl.setSpacing(6)
        self.coins = coin_label("0", None, 2)
        fl.addWidget(self.coins)
        fl.addStretch(1)
        self.name = label("", "small")
        fl.addWidget(self.name)
        lay.addWidget(foot)
        self.setToolTip("Dein Haustier – Klick öffnet Gehege und Shop (Strg+T)")
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(24)
        sh.setOffset(0, 4)
        self.shadow = sh
        self.setGraphicsEffect(sh)
        self.refresh()

    def refresh(self, reload_scene: bool = True):
        p = self.win.pet
        self.coins.text_label.setText(f"{p.tokens} Tokens")
        self.name.setText(p.name)
        c = theme.c
        from PySide6.QtGui import QColor
        col = QColor("#000000")
        col.setAlpha(110 if theme.dark else 40)
        self.shadow.setColor(col)
        if reload_scene:
            self.scene.reload()
        self.adjustSize()


class MiniPet(QWidget):
    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.scene = PetScene(win.pet, "mini", 2)
        self.scene.setToolTip("")
        lay.addWidget(self.scene)
        self.adjustSize()

    def refresh(self, reload_scene: bool = True):
        if reload_scene:
            self.scene.reload()
