"""Haustier-Seite: Tier wählen, Gehege groß, Snacks füttern, Shop."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QTabBar,
                               QVBoxLayout, QWidget)

from ..pet.catalog import ANIMAL_NAMES, BY_ID, ITEMS, KIND_NAMES, START_HABITAT
from ..pet.habitats import habitat_sprite
from ..pet.sprites import ANIMALS, COIN
from ..pet.state import DEFAULT_NAMES, NAME_MAX, WELCOME_GIFT, PetError, fits_habitat
from .pet_scene import PetScene, item_image, qimage
from .theme import theme
from .widgets import (ClickableFrame, button, card, clear_layout, divider, label, scroll, set_prop)

KINDS = ["habitat", "home", "toy", "snack", "deco"]


def pixmap(img, scale: int) -> QPixmap:
    pm = QPixmap.fromImage(img.scaled(img.width() * scale, img.height() * scale))
    return pm


def fit_scale(img, max_w: int, max_h: int, cap: int = 6) -> int:
    return max(1, min(cap, max_w // max(1, img.width()), max_h // max(1, img.height())))


def coin_label(text: str = "", role: str | None = None, scale: int = 2) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    ic = QLabel()
    ic.setPixmap(pixmap(qimage(COIN, ("coin",)), scale))
    lay.addWidget(ic)
    t = label(text, role)
    lay.addWidget(t)
    w.text_label = t
    return w


class AnimalChoice(ClickableFrame):
    def __init__(self, animal: str, selected: bool):
        super().__init__()
        self.animal = animal
        self.setObjectName("Card")
        self.setProperty("hover", True)
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(8)
        pic = QLabel()
        pic.setPixmap(pixmap(qimage(ANIMALS[animal][1], ("an", animal, "n", 1)), 4))
        pic.setAlignment(Qt.AlignCenter)
        lay.addWidget(pic)
        t = label(ANIMAL_NAMES[animal], "h3")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        sub = label(f"lebt zuerst: {BY_ID[START_HABITAT[animal]].name}", "small")
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)
        self.set_selected(selected)

    def set_selected(self, on: bool):
        set_prop(self, "selected", on)


class ItemCard(QWidget):
    def __init__(self, page: "PetPage", item):
        super().__init__()
        self.page, self.item = page, item
        pet = page.win.pet
        f, lay = card((14, 14, 14, 14), 8, obj="Soft")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(f)
        pic = QLabel()
        pic.setAlignment(Qt.AlignCenter | Qt.AlignBottom)
        if item.kind == "habitat":
            img = qimage(habitat_sprite(item.id, theme.dark), ("hab", item.id, theme.dark, 0))
            pic.setPixmap(pixmap(img, 2))
            pic.setFixedHeight(120)
        else:
            img = item_image(item.id)
            pic.setPixmap(pixmap(img, fit_scale(img, 170, 84, 5)))
            pic.setFixedHeight(92)
        lay.addWidget(pic)
        lay.addWidget(label(item.name, "h3", wrap=True))
        s = pet.setup
        owned = item.id in pet.owned
        placed = pet.is_placed(item.id)
        reason = fits_habitat(item, s.habitat) if item.kind not in ("habitat", "snack") else None
        status = item.note
        if item.kind == "snack":
            n = pet.snacks.get(item.id, 0)
            status = f"Im Vorrat: {n}" if n else "Macht glücklich"
        elif placed and item.kind == "habitat":
            status = f"Hier wohnt {pet.name}"
        elif placed:
            status = "Aufgestellt"
        elif owned and reason:
            status = reason
        elif owned:
            status = "Gekauft"
        elif reason:
            status = reason
        lay.addWidget(label(status or " ", "small", wrap=True))
        lay.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(6)
        if item.kind == "snack":
            buy = self._buy_button()
            row.addWidget(buy, 1)
            if pet.snacks.get(item.id, 0):
                feed = button("Füttern", "primary", size="sm")
                feed.clicked.connect(lambda: page.feed(item.id))
                row.addWidget(feed, 1)
        elif not owned:
            row.addWidget(self._buy_button(), 1)
        elif placed:
            if item.kind == "habitat":
                b = button("Aktueller Lebensraum", size="sm")
                b.setEnabled(False)
            else:
                b = button("Wegräumen", size="sm")
                b.clicked.connect(lambda: page.remove(item.id))
            row.addWidget(b, 1)
        else:
            b = button("Umziehen" if item.kind == "habitat" else "Aufstellen", "primary", size="sm")
            b.setEnabled(reason is None)
            if reason:
                b.setToolTip(reason)
            b.clicked.connect(lambda: page.place(item.id))
            row.addWidget(b, 1)
        lay.addLayout(row)

    def _buy_button(self):
        pet = self.page.win.pet
        price = self.item.price
        b = button(f"Kaufen · {price}", "primary" if self.item.kind != "snack" else None, size="sm")
        b.setIcon(QPixmap(pixmap(qimage(COIN, ("coin",)), 1)))
        if pet.tokens < price:
            b.setEnabled(False)
            b.setToolTip(f"Dir fehlen {price - pet.tokens} Tokens")
        b.clicked.connect(lambda: self.page.buy(self.item.id))
        return b


class PetPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("Page")
        self.choosing = False
        self.kind = "home"
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(36, 26, 36, 36)
        bl.addStretch(1)
        self.content = QWidget()
        self.content.setMaximumWidth(1000)
        self.content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bl.addWidget(self.content, 100, Qt.AlignTop)
        bl.addStretch(1)
        self.area = scroll(body)
        outer.addWidget(self.area)
        self.lay = QVBoxLayout(self.content)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(18)
        self.scene = None

    # -------------------------------------------------------------- Aufbau
    def refresh(self):
        if self.scene is not None:
            self.scene.timer.stop()
        self.scene = None
        clear_layout(self.lay)
        if not self.win.pet.has_pet or self.choosing:
            self._build_chooser()
        else:
            self._build_main()

    def _build_chooser(self):
        pet = self.win.pet
        L = self.lay
        L.addWidget(label("Wähle dein Haustier" if not pet.has_pet else "Tier wechseln", "h1"))
        if not pet.has_pet:
            gift = "" if pet.gift_received else f" Zum Start bekommst du {WELCOME_GIFT} Tokens geschenkt."
            L.addWidget(label("Dein Tier lebt unten am Fensterrand von Remmy und freut sich über jeden Lerndurchlauf. "
                              "Für jede Karte gibt es Tokens, davon kaufst du Snacks, Spielzeug, Rückzugsorte "
                              f"und neue Lebensräume.{gift}", "muted", wrap=True))
        else:
            L.addWidget(label("Gekauftes bleibt erhalten. Wechselst du zurück, ist alles wieder so eingerichtet "
                              "wie vorher.", "muted", wrap=True))
        grid = QHBoxLayout()
        grid.setSpacing(12)
        self.pick = pet.animal or "dog"
        self.choices = []
        for a in ANIMAL_NAMES:
            c = AnimalChoice(a, a == self.pick)
            c.clicked.connect(lambda a=a: self._select(a))
            self.choices.append(c)
            grid.addWidget(c, 1)
        L.addLayout(grid)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(label("NAME", "caps"))
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(NAME_MAX)
        self.name_edit.setFixedWidth(260)
        row.addWidget(self.name_edit)
        row.addStretch(1)
        if pet.has_pet:
            cancel = button("Abbrechen", "ghost")
            cancel.clicked.connect(self._cancel_choose)
            row.addWidget(cancel)
        go = button("Los geht's" if not pet.has_pet else "Wechseln", "primary", size="lg")
        go.clicked.connect(self._confirm)
        row.addWidget(go)
        L.addLayout(row)
        self._select(self.pick)
        L.addStretch(1)

    def _select(self, a: str):
        self.pick = a
        for c in self.choices:
            c.set_selected(c.animal == a)
        pet = self.win.pet
        self.name_edit.setPlaceholderText(DEFAULT_NAMES[a])
        self.name_edit.setText(pet.names.get(a, ""))

    def _cancel_choose(self):
        self.choosing = False
        self.refresh()

    def _confirm(self):
        pet = self.win.pet
        gift = pet.choose_animal(self.pick)
        pet.set_name(self.name_edit.text())
        self.choosing = False
        self.win.pet_changed()
        self.refresh()
        if gift:
            self.win.toast(f"Willkommen, {pet.name}! Du hast {WELCOME_GIFT} Tokens bekommen")
        if self.scene:
            self.scene.celebrate()

    def _build_main(self):
        pet = self.win.pet
        L = self.lay
        head = QHBoxLayout()
        head.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        self.name_label = label(pet.name, "h1")
        name_row.addWidget(self.name_label)
        self.name_edit = QLineEdit(pet.name)
        self.name_edit.setMaxLength(NAME_MAX)
        self.name_edit.setFixedWidth(240)
        self.name_edit.hide()
        self.name_edit.editingFinished.connect(self._save_name)
        name_row.addWidget(self.name_edit)
        edit = button("", "icon", "edit", tip="Namen ändern")
        edit.clicked.connect(self._edit_name)
        name_row.addWidget(edit)
        name_row.addStretch(1)
        titles.addLayout(name_row)
        titles.addWidget(label(f"{ANIMAL_NAMES[pet.animal]} · {BY_ID[pet.setup.habitat].name}", "muted", wrap=True))
        head.addLayout(titles, 1)
        self.balance = coin_label(f"{pet.tokens} Tokens", "h2", 3)
        head.addWidget(self.balance, 0, Qt.AlignVCenter)
        switch = button("Tier wechseln", "ghost")
        switch.clicked.connect(self._start_choose)
        head.addWidget(switch, 0, Qt.AlignVCenter)
        L.addLayout(head)

        sc_card, sl = card((14, 14, 14, 12), 10)
        self.scene = PetScene(pet, "page", 6)
        self.scene.radius = 10
        self.scene_holder = QHBoxLayout()
        self.scene_holder.addStretch(1)
        self.scene_holder.addWidget(self.scene)
        self.scene_holder.addStretch(1)
        sl.addLayout(self.scene_holder)
        snack_row = QHBoxLayout()
        snack_row.setSpacing(8)
        snack_row.addWidget(label("SNACKS", "caps"))
        snacks = pet.snacks_for_pet()
        if not snacks:
            snack_row.addWidget(label("Noch keine Snacks – im Shop unter „Snacks“ kaufen.", "small", wrap=True), 3)
        for it, n in snacks:
            b = button(f"{it.name} · {n}", size="sm", tip=f"{pet.name} {it.name} geben")
            b.setIcon(QPixmap(pixmap(item_image(it.id), 2)))
            b.setIconSize(pixmap(item_image(it.id), 2).size())
            b.clicked.connect(lambda _=False, i=it.id: self.feed(i))
            snack_row.addWidget(b)
        snack_row.addStretch(1)
        tip = label(f"Tipp: Klick auf {pet.name} zum Streicheln", "small", wrap=True)
        tip.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        snack_row.addWidget(tip, 2)
        sl.addLayout(snack_row)
        L.addWidget(sc_card)

        shop, shl = card((20, 16, 20, 20), 12)
        top = QHBoxLayout()
        top.addWidget(label("Shop", "h2"))
        top.addStretch(1)
        info = label("1 Token pro Karte · +5 pro Durchlauf · Bonus für Lernserien und Prüfungen", "small", wrap=True)
        info.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(info, 1)
        shl.addLayout(top)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setCursor(Qt.PointingHandCursor)
        for k in KINDS:
            self.tabs.addTab(KIND_NAMES[k])
        self.tabs.setCurrentIndex(KINDS.index(self.kind))
        self.tabs.currentChanged.connect(self._tab)
        shl.addWidget(self.tabs, 0, Qt.AlignLeft)
        shl.addWidget(divider())
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(12)
        shl.addLayout(self.grid)
        L.addWidget(shop)
        self._fill_grid()
        self._fit_scene()

    def _avail_width(self) -> int:
        # Breite der Seite selbst (nicht des Inhalts) – sonst wächst die Seite nie zurück.
        # 72 = Seitenränder, 14 = Platz für die Scrollleiste
        return max(280, min(1000, self.width() - 72 - 14))

    def _cols(self, card_min: int = 0) -> int:
        w = self._avail_width() - 40
        if not card_min:
            card_min = 250 if self.kind == "habitat" else 190
        most = 3 if self.kind == "habitat" else 4
        return max(1, min(most, (w + 12) // (card_min + 12)))

    def _fill_grid(self):
        clear_layout(self.grid)
        pet = self.win.pet
        items = [i for i in ITEMS if i.kind == self.kind and pet.available(i)]
        cards = [ItemCard(self, it) for it in items]
        card_min = max([c.minimumSizeHint().width() for c in cards] + [0])
        self._card_min = card_min
        cols = self._cols(card_min)
        self._grid_cols = cols
        for i, c in enumerate(cards):
            self.grid.addWidget(c, i // cols, i % cols)
        for c in range(4):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)

    def _tab(self, i: int):
        self.kind = KINDS[i]
        self._fill_grid()

    def _fit_scene(self):
        if self.scene is None:
            return
        avail = max(300, self._avail_width() - 30)
        s = max(2, min(8, avail // 104))
        if s != self.scene.scale:
            self.scene.set_scale(s)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()
        QTimer.singleShot(0, self._relayout)

    def _relayout(self):
        if self.scene is None:
            return
        self._fit_scene()
        if getattr(self, "_grid_cols", 0) and self._cols(getattr(self, "_card_min", 0)) != self._grid_cols:
            self._fill_grid()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit_scene()

    # -------------------------------------------------------------- Aktionen
    def _edit_name(self):
        self.name_label.hide()
        self.name_edit.show()
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    def _save_name(self):
        if not self.name_edit.isVisible():
            return
        self.win.pet.set_name(self.name_edit.text())
        self.name_label.setText(self.win.pet.name)
        self.name_edit.hide()
        self.name_label.show()
        self.win.pet_changed(reload_scene=False)

    def _start_choose(self):
        self.choosing = True
        self.refresh()

    def _after_change(self, happy: bool = True):
        self.win.pet_changed(reload_scene=False)
        y = self.area.verticalScrollBar().value()
        self.balance.text_label.setText(f"{self.win.pet.tokens} Tokens")
        if self.scene:
            self.scene.reload()
            if happy:
                self.scene.pet_animal()
        self._fill_grid()
        self.area.verticalScrollBar().setValue(y)

    def buy(self, item_id: str):
        try:
            it = self.win.pet.buy(item_id)
        except PetError as e:
            self.win.toast(str(e))
            return
        if it.kind == "snack":
            self.win.toast(f"{it.name} gekauft – unter dem Gehege füttern")
            self.refresh_keep_scroll()
            return
        placed = self.win.pet.is_placed(item_id)
        self.win.toast(f"{it.name} gekauft" + ("" if placed else " – liegt im Inventar"))
        self._after_change()
        if it.kind == "habitat":
            self.refresh_keep_scroll()

    def place(self, item_id: str):
        try:
            self.win.pet.place(item_id)
        except PetError as e:
            self.win.toast(str(e))
            return
        self._after_change()
        if BY_ID[item_id].kind == "habitat":
            self.refresh_keep_scroll()

    def remove(self, item_id: str):
        self.win.pet.remove(item_id)
        self._after_change(happy=False)

    def feed(self, snack_id: str):
        try:
            self.win.pet.feed(snack_id)
        except PetError as e:
            self.win.toast(str(e))
            return
        self.refresh_keep_scroll(keep_scene=True)
        if self.scene:
            self.scene.feed(snack_id)

    def refresh_keep_scroll(self, keep_scene: bool = False):
        y = self.area.verticalScrollBar().value()
        if keep_scene and self.scene is not None:
            # nur Snackleiste/Shop neu, Szene (mit laufender Animation) behalten
            scene = self.scene
            scene.setParent(None)
            self.refresh()
            old = self.scene
            idx = self.scene_holder.indexOf(old)
            self.scene_holder.insertWidget(idx, scene)
            old.timer.stop()
            old.setParent(None)
            old.deleteLater()
            self.scene = scene
            scene.show()
            self._fit_scene()
        else:
            self.refresh()
        self.win.pet_changed(reload_scene=False)
        self.area.verticalScrollBar().setValue(y)

    def handle_shortcut(self, name: str) -> bool:
        return False
