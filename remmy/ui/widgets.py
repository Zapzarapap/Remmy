"""Wiederverwendbare Bausteine der Oberfläche."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal, QRectF, QPropertyAnimation, QEasingCurve, QSize
from PySide6.QtGui import QPainter, QColor, QFont, QFontMetrics
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QListWidget,
    QListWidgetItem, QSizePolicy, QGraphicsOpacityEffect, QScrollArea, QButtonGroup,
)

from .theme import theme, icon


def set_prop(w: QWidget, name: str, value) -> None:
    """Setzt eine Style-Eigenschaft und aktualisiert das Aussehen."""
    if w.property(name) == value:
        return
    w.setProperty(name, value)
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def label(text: str = "", role: str | None = None, wrap: bool = False, selectable: bool = False) -> QLabel:
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    if wrap:
        lb.setWordWrap(True)
    if selectable:
        lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    lb.setTextFormat(Qt.PlainText)
    return lb


def button(text: str = "", kind: str | None = None, icon_name: str | None = None,
           icon_color: str | None = None, tip: str = "", size: str | None = None) -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if size:
        b.setProperty("size", size)
    if icon_name:
        b.setProperty("icon_name", icon_name)
        b.setProperty("icon_color", icon_color or ("on_accent" if kind == "primary" else "text"))
        b.setIcon(icon(icon_name, b.property("icon_color")))
        b.setIconSize(QSize(16, 16))
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def refresh_icons(root: QWidget) -> None:
    """Zeichnet alle Button-Icons nach einem Theme-Wechsel neu."""
    for b in root.findChildren(QPushButton):
        name = b.property("icon_name")
        if name:
            b.setIcon(icon(name, b.property("icon_color") or "text"))


def card(margins=(20, 18, 20, 18), spacing=12, obj="Card", layout="v") -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName(obj)
    lay = QVBoxLayout(f) if layout == "v" else QHBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def divider() -> QFrame:
    f = QFrame()
    f.setObjectName("Divider")
    return f


def hbox(*widgets, spacing=8, margins=(0, 0, 0, 0)) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


def kbd(text: str) -> QLabel:
    lb = label(text, "kbd")
    lb.setAlignment(Qt.AlignCenter)
    return lb


def hint_row(pairs: list[tuple[str, str]]) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addStretch(1)
    for i, (key, text) in enumerate(pairs):
        if i:
            lay.addSpacing(12)
        lay.addWidget(kbd(key))
        lay.addWidget(label(text, "small"))
    lay.addStretch(1)
    return w


def scroll(widget: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(widget)
    return sa


class Segmented(QFrame):
    changed = Signal(str)

    def __init__(self, options: dict[str, str], value: str | None = None):
        super().__init__()
        self.setObjectName("Segmented")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options.items():
            b = QPushButton(text)
            b.setProperty("seg", True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            lay.addWidget(b)
            self.buttons[key] = b
        self.setValue(value or next(iter(options)))
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    def value(self) -> str:
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return next(iter(self.buttons))

    def setValue(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def setEnabledKey(self, key: str, enabled: bool, tip: str = "") -> None:
        b = self.buttons.get(key)
        if b:
            b.setEnabled(enabled)
            b.setToolTip(tip)


class CheckList(QWidget):
    """Kompakte Liste mit Häkchen (z. B. Kapitel-/Tag-Filter)."""
    changed = Signal()

    def __init__(self, title: str):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(4)
        self.title = label(title, "caps")
        head.addWidget(self.title)
        head.addStretch(1)
        self.all_btn = button("Alle", "link")
        self.none_btn = button("Keine", "link")
        self.all_btn.clicked.connect(lambda: self._set_all(True))
        self.none_btn.clicked.connect(lambda: self._set_all(False))
        head.addWidget(self.all_btn)
        head.addWidget(self.none_btn)
        lay.addLayout(head)
        self.frame = QFrame()
        self.frame.setObjectName("Soft")
        inner = QWidget()
        self.inner = inner
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(12, 10, 12, 10)
        self.box.setSpacing(8)
        self.area = scroll(inner)
        fl = QVBoxLayout(self.frame)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(self.area)
        lay.addWidget(self.frame)
        self.checks: list[tuple[str, "QCheckBox"]] = []

    def set_items(self, items: list[str], counts: dict[str, int] | None = None) -> None:
        from PySide6.QtWidgets import QCheckBox
        clear_layout(self.box)
        self.checks = []
        for it in items:
            text = it if counts is None else f"{it}  ({counts.get(it, 0)})"
            cb = QCheckBox(text)
            cb.setChecked(True)
            cb.setCursor(Qt.PointingHandCursor)
            cb.toggled.connect(lambda _=False: self.changed.emit())
            self.box.addWidget(cb)
            self.checks.append((it, cb))
        self.box.addStretch(1)
        # Höhe aus Zeilenzahl berechnen (Layouts ignorieren noch nicht angezeigte Widgets)
        m = self.box.contentsMargins()
        rows = min(max(len(items), 1), 6)
        row_h = self.checks[0][1].sizeHint().height() if self.checks else 22
        self.area.setFixedHeight(m.top() + m.bottom() + rows * row_h + (rows - 1) * self.box.spacing())

    def _set_all(self, on: bool) -> None:
        for _, cb in self.checks:
            cb.blockSignals(True)
            cb.setChecked(on)
            cb.blockSignals(False)
        self.changed.emit()

    def selected(self) -> list[str] | None:
        """None = alle ausgewählt (kein Filter)."""
        sel = [k for k, cb in self.checks if cb.isChecked()]
        if len(sel) == len(self.checks):
            return None
        return sel


class BoxChart(QWidget):
    """Balken für die Leitner-Boxen (Neu, 1–5)."""

    def __init__(self):
        super().__init__()
        self.counts = [0] * 6
        self.setMinimumHeight(150)

    def set_counts(self, counts: list[int]) -> None:
        self.counts = list(counts)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = theme.c
        w, h = self.width(), self.height()
        n = len(self.counts)
        gap = 12
        bw = (w - gap * (n - 1)) / n
        top_pad, label_h = 22, 22
        maxv = max(max(self.counts), 1)
        f = QFont(self.font())
        f.setPixelSize(12)
        p.setFont(f)
        labels = ["Neu", "1", "2", "3", "4", "5"]
        for i, v in enumerate(self.counts):
            x = i * (bw + gap)
            avail = h - top_pad - label_h
            bh = max(4, avail * v / maxv) if v else 4
            r = QRectF(x, top_pad + avail - bh, bw, bh)
            col = QColor(c["box"][i]) if v else QColor(c["surface2"])
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor(c["text"]))
            p.drawText(QRectF(x, r.top() - 20, bw, 18), Qt.AlignCenter, str(v))
            p.setPen(QColor(c["muted"]))
            p.drawText(QRectF(x, h - label_h + 4, bw, 18), Qt.AlignCenter, labels[i])
        p.end()


class ActivityChart(QWidget):
    """Wiederholungen pro Tag (letzte N Tage)."""

    def __init__(self, days: int = 30):
        super().__init__()
        self.values: list[tuple[str, int]] = []
        self.setMinimumHeight(120)
        self.setMouseTracking(True)
        self._hover = -1

    def set_values(self, values: list[tuple[str, int]]) -> None:
        self.values = values
        self.update()

    def mouseMoveEvent(self, e):
        n = len(self.values)
        if n:
            i = int(e.position().x() / max(1, self.width()) * n)
            i = max(0, min(n - 1, i))
            if i != self._hover:
                self._hover = i
                day, v = self.values[i]
                y, m, d = day.split("-")
                self.setToolTip(f"{d}.{m}.: {v} Wiederholungen")
                self.update()

    def leaveEvent(self, _):
        self._hover = -1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = theme.c
        n = len(self.values)
        if not n:
            p.end()
            return
        w, h = self.width(), self.height()
        gap = 3
        bw = (w - gap * (n - 1)) / n
        maxv = max(max(v for _, v in self.values), 1)
        label_h = 18
        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        for i, (_, v) in enumerate(self.values):
            x = i * (bw + gap)
            avail = h - label_h
            bh = max(3, (avail - 4) * v / maxv) if v else 3
            col = QColor(c["accent"]) if v else QColor(c["surface2"])
            if i == self._hover:
                col = QColor(c["accent_hover"]) if v else QColor(c["border"])
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, avail - bh, bw, bh), 3, 3)
        p.setPen(QColor(c["muted"]))
        first, last = self.values[0][0], self.values[-1][0]
        fmt = lambda d: f"{d[8:10]}.{d[5:7]}."
        p.drawText(QRectF(0, h - 16, 80, 16), Qt.AlignLeft | Qt.AlignVCenter, fmt(first))
        p.drawText(QRectF(w - 80, h - 16, 80, 16), Qt.AlignRight | Qt.AlignVCenter, "Heute")
        p.end()


class MiniBar(QWidget):
    """Schmaler Fortschrittsbalken aus Box-Anteilen (gestapelt)."""

    def __init__(self, height: int = 6):
        super().__init__()
        self.counts = [0] * 6
        self.setFixedHeight(height)

    def set_counts(self, counts: list[int]) -> None:
        self.counts = counts
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = theme.c
        w, h = self.width(), self.height()
        total = sum(self.counts)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["surface2"]))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        if total:
            p.setClipRect(QRectF(0, 0, w, h))
            from PySide6.QtGui import QPainterPath
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
            p.setClipPath(clip)
            x = 0.0
            for i in range(1, 6):  # neue Karten bleiben grau
                seg = w * self.counts[i] / total
                if seg > 0:
                    p.setBrush(QColor(c["box"][i]))
                    p.drawRect(QRectF(x, 0, seg + 0.5, h))
                    x += seg
        p.end()


class Toast(QLabel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAlignment(Qt.AlignCenter)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade)
        self._fx = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fx)
        self._anim = QPropertyAnimation(self._fx, b"opacity", self)
        self._anim.setDuration(250)
        self._anim.finished.connect(self._done)

    def show_message(self, text: str, ms: int = 2600) -> None:
        self.setText(text)
        self.adjustSize()
        par = self.parentWidget()
        self.move((par.width() - self.width()) // 2, par.height() - self.height() - 28)
        self._anim.stop()
        self._fx.setOpacity(1.0)
        self.show()
        self.raise_()
        self._timer.start(ms)

    def _fade(self):
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _done(self):
        if self._fx.opacity() < 0.05:
            self.hide()


class ClickableFrame(QFrame):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


def clear_layout(lay) -> None:
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def elide(text: str, widget: QWidget, width: int) -> str:
    return QFontMetrics(widget.font()).elidedText(text, Qt.ElideRight, width)


class FilterPanel(QWidget):
    """Aufklappbarer Kapitel-/Tag-Filter."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.toggle = button("Nach Kapiteln && Tags filtern", "link", "chevron-down", "accent")
        self.toggle.clicked.connect(self._toggle)
        head.addWidget(self.toggle)
        head.addStretch(1)
        self.summary = label("", "small")
        head.addWidget(self.summary)
        lay.addLayout(head)
        self.body = QWidget()
        bl = QHBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(14)
        self.chapters = CheckList("KAPITEL")
        self.tags = CheckList("TAGS")
        self.chapters.changed.connect(self._changed)
        self.tags.changed.connect(self._changed)
        bl.addWidget(self.chapters, 1, Qt.AlignTop)
        bl.addWidget(self.tags, 1, Qt.AlignTop)
        lay.addWidget(self.body)
        self.body.hide()
        self._n_ch = self._n_tg = 0

    def _toggle(self):
        open_ = not self.body.isVisible()
        self.body.setVisible(open_)
        self.toggle.setProperty("icon_name", "chevron-up" if open_ else "chevron-down")
        self.toggle.setIcon(icon(self.toggle.property("icon_name"), "accent"))

    def set_data(self, cs):
        ch_counts, tg_counts = {}, {}
        for c in cs.cards:
            if c.chapter:
                ch_counts[c.chapter] = ch_counts.get(c.chapter, 0) + 1
            for t in c.tags:
                tg_counts[t] = tg_counts.get(t, 0) + 1
        self._n_ch, self._n_tg = len(cs.chapters), len(cs.tags)
        self.chapters.set_items(cs.chapters, ch_counts)
        self.tags.set_items(cs.tags, tg_counts)
        self.chapters.setVisible(self._n_ch >= 2)
        self.tags.setVisible(self._n_tg >= 2)
        self.setVisible(self._n_ch >= 2 or self._n_tg >= 2)
        self._summary()

    def chapter_filter(self):
        return self.chapters.selected() if self._n_ch >= 2 else None

    def tag_filter(self):
        return self.tags.selected() if self._n_tg >= 2 else None

    def _summary(self):
        bits = []
        ch, tg = self.chapter_filter(), self.tag_filter()
        if ch is not None:
            bits.append(f"{len(ch)} von {self._n_ch} Kapiteln")
        if tg is not None:
            bits.append(f"{len(tg)} von {self._n_tg} Tags")
        self.summary.setText("Filter aktiv: " + " · ".join(bits) if bits else "Alle Karten")
        set_prop(self.summary, "role", "accent" if bits else "small")

    def _changed(self):
        self._summary()
        self.changed.emit()


class ToggleSwitch(QPushButton):
    """Schiebeschalter (an/aus)."""

    def __init__(self, checked: bool = False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 24)
        self.setProperty("kind", "switch")
        self._pos = 1.0 if checked else 0.0
        self.toggled.connect(lambda _: self._animate())
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step)

    def _animate(self):
        self._timer.start()

    def _step(self):
        target = 1.0 if self.isChecked() else 0.0
        self._pos += (target - self._pos) * .35
        if abs(target - self._pos) < .02:
            self._pos = target
            self._timer.stop()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = theme.c
        off, on = QColor(c["border_strong"]), QColor(c["accent"])
        t = self._pos
        track = QColor(int(off.red() + (on.red() - off.red()) * t), int(off.green() + (on.green() - off.green()) * t),
                       int(off.blue() + (on.blue() - off.blue()) * t))
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)
        p.setBrush(QColor("#ffffff"))
        x = 3 + t * (self.width() - 24)
        p.drawEllipse(QRectF(x, 3, 18, 18))
        p.end()


class WheelGuard(QObject):
    """Mausrad verstellt keine Reiter/Auswahlfelder beim Scrollen der Seite."""

    def eventFilter(self, obj, e):
        if e.type() != QEvent.Wheel or not isinstance(obj, QWidget):
            return False
        from PySide6.QtWidgets import QAbstractScrollArea, QAbstractSpinBox, QComboBox, QTabBar
        target = obj
        if not isinstance(target, (QTabBar, QComboBox, QAbstractSpinBox)):
            par = target.parentWidget()
            if isinstance(par, QAbstractSpinBox):
                target = par
            else:
                return False
        if isinstance(target, (QComboBox, QAbstractSpinBox)) and target.hasFocus():
            return False
        w = target.parentWidget()
        while w is not None and not isinstance(w, QAbstractScrollArea):
            w = w.parentWidget()
        if w is not None:
            QApplication.sendEvent(w.verticalScrollBar(), e)
        return True
