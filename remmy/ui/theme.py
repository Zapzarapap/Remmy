"""Farben, Stylesheet und kleine gezeichnete Icons (hell/dunkel)."""

from __future__ import annotations

import math
import os
import sys
import tempfile

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap

LIGHT = {
    "bg": "#F5F6F8", "surface": "#FFFFFF", "surface2": "#EFF1F4", "border": "#E2E5EA",
    "border_strong": "#CDD2D9", "text": "#1A1D23", "muted": "#687080", "faint": "#9AA1AD",
    "accent": "#5654D4", "accent_hover": "#4846C0", "accent_soft": "#ECECFB", "on_accent": "#FFFFFF",
    "success": "#178A45", "success_soft": "#E6F5EC", "warn": "#B76A06", "warn_soft": "#FCF1E1",
    "danger": "#CC3333", "danger_soft": "#FBEAEA", "shadow": "#000000",
    "box": ["#C3C8D0", "#E45B5B", "#EE9A3A", "#E7C541", "#7CC36E", "#3FA36B"],
}
DARK = {
    "bg": "#121419", "surface": "#1A1D24", "surface2": "#232731", "border": "#2B303B",
    "border_strong": "#3A404D", "text": "#E7E9EE", "muted": "#9AA1AE", "faint": "#6B7280",
    "accent": "#8A89F5", "accent_hover": "#9D9CF8", "accent_soft": "#272848", "on_accent": "#14152A",
    "success": "#52D088", "success_soft": "#16301F", "warn": "#F2B84B", "warn_soft": "#36290F",
    "danger": "#F27B7B", "danger_soft": "#3A1C1E", "shadow": "#000000",
    "box": ["#4A505C", "#E06161", "#E89A45", "#D9BC4A", "#76BE69", "#45A872"],
}


class _Theme:
    def __init__(self):
        self.mode = "light"
        self.c = dict(LIGHT)

    def color(self, key: str) -> QColor:
        return QColor(self.c[key])

    @property
    def dark(self) -> bool:
        return self.mode == "dark"


theme = _Theme()


def system_is_dark() -> bool:
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        return False


# ------------------------------------------------------------------ Icons

def _pen(color: QColor, w: float) -> QPen:
    p = QPen(color, w)
    p.setCapStyle(Qt.RoundCap)
    p.setJoinStyle(Qt.RoundJoin)
    return p


def _draw_icon(p: QPainter, name: str, s: float, color: QColor) -> None:
    p.setRenderHint(QPainter.Antialiasing)
    w = s * 0.09
    p.setPen(_pen(color, w))
    p.setBrush(Qt.NoBrush)
    m = s / 2
    if name == "back":
        p.drawPolyline([QPointF(s * .62, s * .22), QPointF(s * .34, s * .5), QPointF(s * .62, s * .78)])
    elif name == "chevron-down":
        p.drawPolyline([QPointF(s * .25, s * .38), QPointF(s * .5, s * .63), QPointF(s * .75, s * .38)])
    elif name == "chevron-up":
        p.drawPolyline([QPointF(s * .25, s * .62), QPointF(s * .5, s * .37), QPointF(s * .75, s * .62)])
    elif name == "check":
        p.setPen(_pen(color, s * .14))
        p.drawPolyline([QPointF(s * .22, s * .52), QPointF(s * .42, s * .72), QPointF(s * .78, s * .3)])
    elif name == "plus":
        p.drawLine(QPointF(m, s * .2), QPointF(m, s * .8))
        p.drawLine(QPointF(s * .2, m), QPointF(s * .8, m))
    elif name == "more":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for x in (.25, .5, .75):
            p.drawEllipse(QPointF(s * x, m), s * .07, s * .07)
    elif name == "moon":
        path = QPainterPath()
        path.addEllipse(QPointF(m, m), s * .32, s * .32)
        cut = QPainterPath()
        cut.addEllipse(QPointF(s * .68, s * .36), s * .28, s * .28)
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawPath(path.subtracted(cut))
    elif name == "sun":
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(m, m), s * .17, s * .17)
        p.setPen(_pen(color, w))
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(m + math.cos(a) * s * .29, m + math.sin(a) * s * .29),
                       QPointF(m + math.cos(a) * s * .4, m + math.sin(a) * s * .4))
    elif name == "gear":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        gear = QPainterPath()
        gear.addEllipse(QPointF(m, m), s * .27, s * .27)
        for i in range(8):
            a = i * math.pi / 4
            tooth = QPainterPath()
            r = QRectF(-s * .07, -s * .4, s * .14, s * .16)
            tooth.addRoundedRect(r, s * .03, s * .03)
            from PySide6.QtGui import QTransform
            t = QTransform()
            t.translate(m, m)
            t.rotateRadians(a)
            gear = gear.united(t.map(tooth))
        hole = QPainterPath()
        hole.addEllipse(QPointF(m, m), s * .11, s * .11)
        p.drawPath(gear.subtracted(hole))
    elif name == "import":
        p.drawLine(QPointF(m, s * .18), QPointF(m, s * .6))
        p.drawPolyline([QPointF(s * .33, s * .45), QPointF(m, s * .62), QPointF(s * .67, s * .45)])
        p.drawPolyline([QPointF(s * .2, s * .62), QPointF(s * .2, s * .8), QPointF(s * .8, s * .8),
                        QPointF(s * .8, s * .62)])
    elif name == "export":
        p.drawLine(QPointF(m, s * .2), QPointF(m, s * .62))
        p.drawPolyline([QPointF(s * .33, s * .37), QPointF(m, s * .2), QPointF(s * .67, s * .37)])
        p.drawPolyline([QPointF(s * .2, s * .62), QPointF(s * .2, s * .8), QPointF(s * .8, s * .8),
                        QPointF(s * .8, s * .62)])
    elif name == "clipboard":
        p.drawRoundedRect(QRectF(s * .24, s * .2, s * .52, s * .62), s * .06, s * .06)
        p.drawLine(QPointF(s * .38, s * .2), QPointF(s * .62, s * .2))
        p.drawLine(QPointF(s * .36, s * .45), QPointF(s * .64, s * .45))
        p.drawLine(QPointF(s * .36, s * .6), QPointF(s * .56, s * .6))
    elif name == "spark":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        def star(cx, cy, r):
            path = QPainterPath()
            path.moveTo(cx, cy - r)
            path.quadTo(cx, cy, cx + r, cy)
            path.quadTo(cx, cy, cx, cy + r)
            path.quadTo(cx, cy, cx - r, cy)
            path.quadTo(cx, cy, cx, cy - r)
            p.drawPath(path)
        star(s * .42, s * .55, s * .3)
        star(s * .74, s * .26, s * .14)
    elif name == "edit":
        path = QPainterPath()
        path.moveTo(s * .22, s * .78)
        path.lineTo(s * .26, s * .6)
        path.lineTo(s * .64, s * .22)
        path.lineTo(s * .78, s * .36)
        path.lineTo(s * .4, s * .74)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "trash":
        p.drawLine(QPointF(s * .2, s * .28), QPointF(s * .8, s * .28))
        p.drawLine(QPointF(s * .42, s * .2), QPointF(s * .58, s * .2))
        p.drawPolyline([QPointF(s * .28, s * .3), QPointF(s * .32, s * .8), QPointF(s * .68, s * .8),
                        QPointF(s * .72, s * .3)])
    elif name == "copy":
        p.drawRoundedRect(QRectF(s * .34, s * .32, s * .44, s * .48), s * .06, s * .06)
        p.drawPolyline([QPointF(s * .24, s * .62), QPointF(s * .24, s * .2), QPointF(s * .58, s * .2)])
    elif name == "undo":
        path = QPainterPath()
        path.moveTo(s * .3, s * .42)
        path.cubicTo(s * .45, s * .26, s * .8, s * .3, s * .78, s * .56)
        path.cubicTo(s * .76, s * .74, s * .55, s * .78, s * .45, s * .76)
        p.drawPath(path)
        p.drawPolyline([QPointF(s * .3, s * .22), QPointF(s * .3, s * .42), QPointF(s * .5, s * .42)])
    elif name == "keyboard":
        p.drawRoundedRect(QRectF(s * .14, s * .28, s * .72, s * .44), s * .07, s * .07)
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for row, y in enumerate((.4, .52)):
            for x in (.28, .4, .52, .64, .76) if row == 0 else (.28, .76):
                p.drawEllipse(QPointF(s * x - (s * .02 if x == .76 else 0), s * y), s * .03, s * .03)
        p.drawRoundedRect(QRectF(s * .36, s * .58, s * .28, s * .06), s * .02, s * .02)
    elif name == "logo":
        p.setPen(Qt.NoPen)
        back = QColor(color)
        back.setAlpha(110)
        p.setBrush(back)
        p.drawRoundedRect(QRectF(s * .26, s * .1, s * .62, s * .62), s * .14, s * .14)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(s * .12, s * .28, s * .62, s * .62), s * .14, s * .14)


def make_pixmap(name: str, size: int, color: QColor | str, dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    _draw_icon(p, name, size * dpr, QColor(color))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name: str, color_key: str = "text", size: int = 18) -> QIcon:
    ic = QIcon()
    for dpr in (1.0, 2.0):
        ic.addPixmap(make_pixmap(name, size, theme.color(color_key), dpr))
    return ic


def _write_qss_images(c: dict) -> dict:
    d = os.path.join(tempfile.gettempdir(), f"remmy-ui-{os.getpid()}")
    os.makedirs(d, exist_ok=True)
    paths = {}
    for key, name, col in (("chev", "chevron-down", c["muted"]), ("chev_up", "chevron-up", c["muted"]),
                           ("check", "check", c["on_accent"])):
        base = os.path.join(d, f"{key}-{'dark' if theme.dark else 'light'}")
        make_pixmap(name, 12, col, 1.0).save(base + ".png")
        make_pixmap(name, 12, col, 2.0).save(base + "@2x.png")
        paths[key] = (base + ".png").replace("\\", "/")
    return paths


# ---------------------------------------------------------------- Stylesheet

def build_qss(c: dict) -> str:
    img = _write_qss_images(c)
    return f"""
* {{ font-family: "Inter", "Segoe UI", sans-serif; outline: none; }}
QWidget {{ color: {c['text']}; font-size: 14px; }}
QMainWindow, QDialog, #Root, #Page, QStackedWidget {{ background: {c['bg']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']};
           padding: 6px 8px; border-radius: 6px; }}

#TopBar {{ background: {c['bg']}; border-bottom: 1px solid {c['border']}; }}
QLabel#Brand {{ font-size: 17px; font-weight: 600; }}

QFrame#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
QFrame#Card[hover="true"]:hover {{ border-color: {c['border_strong']}; }}
QFrame#Card[selected="true"] {{ border: 2px solid {c['accent']}; background: {c['accent_soft']}; }}
QFrame#Soft {{ background: {c['surface2']}; border: none; border-radius: 12px; }}
QFrame#Explain {{ background: {c['accent_soft']}; border: none; border-radius: 12px; }}
QFrame#Banner {{ background: {c['accent_soft']}; border: none; border-radius: 14px; }}
QFrame#Feedback[state="ok"] {{ background: {c['success_soft']}; border-radius: 12px; }}
QFrame#Feedback[state="mid"] {{ background: {c['warn_soft']}; border-radius: 12px; }}
QFrame#Feedback[state="bad"] {{ background: {c['danger_soft']}; border-radius: 12px; }}
QFrame#Divider {{ background: {c['border']}; border: none; max-height: 1px; min-height: 1px; }}

QLabel[role="h1"] {{ font-size: 26px; font-weight: 600; }}
QLabel[role="h2"] {{ font-size: 19px; font-weight: 600; }}
QLabel[role="h3"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {c['muted']}; }}
QLabel[role="small"] {{ color: {c['muted']}; font-size: 12px; }}
QLabel[role="caps"] {{ color: {c['muted']}; font-size: 11px; font-weight: 600; letter-spacing: 0.6px; }}
QLabel[role="question"] {{ font-size: 22px; font-weight: 500; }}
QLabel[role="answer"] {{ font-size: 17px; }}
QLabel[role="big"] {{ font-size: 44px; font-weight: 600; }}
QLabel[role="kpi"] {{ font-size: 24px; font-weight: 600; }}
QLabel[role="ok"] {{ color: {c['success']}; font-weight: 600; }}
QLabel[role="mid"] {{ color: {c['warn']}; font-weight: 600; }}
QLabel[role="bad"] {{ color: {c['danger']}; font-weight: 600; }}
QLabel[role="accent"] {{ color: {c['accent']}; font-weight: 600; }}
QLabel[role="chip"] {{ background: {c['surface2']}; color: {c['muted']}; border-radius: 10px;
                      padding: 3px 9px; font-size: 12px; }}
QLabel[role="chip-accent"] {{ background: {c['accent_soft']}; color: {c['accent']}; border-radius: 10px;
                             padding: 3px 9px; font-size: 12px; font-weight: 600; }}
QLabel[role="kbd"] {{ background: {c['surface2']}; color: {c['muted']}; border: 1px solid {c['border']};
                     border-radius: 5px; padding: 1px 6px; font-size: 11px; font-weight: 600; }}
QLabel#Toast {{ background: {c['text']}; color: {c['bg']}; border-radius: 10px; padding: 10px 16px;
               font-weight: 500; }}

QPushButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 9px;
              padding: 8px 14px; font-weight: 500; }}
QPushButton:hover {{ background: {c['surface2']}; }}
QPushButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled {{ color: {c['faint']}; background: {c['surface2']}; border-color: {c['surface2']}; }}
QPushButton:focus {{ border-color: {c['accent']}; }}
QPushButton[kind="primary"] {{ background: {c['accent']}; color: {c['on_accent']}; border: 1px solid {c['accent']};
                              font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {c['accent_hover']}; border-color: {c['accent_hover']}; }}
QPushButton[kind="primary"]:disabled {{ background: {c['surface2']}; color: {c['faint']}; border-color: {c['surface2']}; }}
QPushButton[kind="primary"]:focus {{ border-color: {c['accent_hover']}; }}
QPushButton[kind="ghost"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[kind="ghost"]:hover {{ background: {c['surface2']}; }}
QPushButton[kind="ghost"]:focus {{ border-color: {c['border_strong']}; }}
QPushButton[kind="danger"] {{ color: {c['danger']}; }}
QPushButton[kind="link"] {{ background: transparent; border: none; color: {c['accent']}; padding: 2px 4px;
                           font-size: 13px; font-weight: 500; }}
QPushButton[kind="link"]:hover {{ color: {c['accent_hover']}; text-decoration: underline; }}
QPushButton[kind="danger-solid"] {{ background: {c['danger']}; color: #FFFFFF; border-color: {c['danger']}; font-weight: 600; }}
QPushButton[kind="big"] {{ padding: 12px 22px; font-size: 15px; }}
QPushButton[size="lg"] {{ padding: 11px 20px; font-size: 15px; }}
QPushButton[size="sm"] {{ padding: 5px 10px; font-size: 13px; }}
QPushButton[kind="icon"] {{ background: transparent; border: 1px solid transparent; padding: 6px; border-radius: 8px; }}
QPushButton[kind="icon"]:hover {{ background: {c['surface2']}; }}
QPushButton[kind="icon"]::menu-indicator {{ image: none; width: 0; }}
QPushButton::menu-indicator {{ image: none; width: 0; }}

QPushButton[kind="rate1"], QPushButton[kind="rate2"], QPushButton[kind="rate3"] {{
    padding: 13px 18px; font-size: 15px; font-weight: 600; border-radius: 12px; }}
QPushButton[kind="rate1"] {{ background: {c['danger_soft']}; color: {c['danger']}; border: 1px solid {c['danger_soft']}; }}
QPushButton[kind="rate2"] {{ background: {c['warn_soft']}; color: {c['warn']}; border: 1px solid {c['warn_soft']}; }}
QPushButton[kind="rate3"] {{ background: {c['success_soft']}; color: {c['success']}; border: 1px solid {c['success_soft']}; }}
QPushButton[kind="rate1"]:hover {{ border-color: {c['danger']}; }}
QPushButton[kind="rate2"]:hover {{ border-color: {c['warn']}; }}
QPushButton[kind="rate3"]:hover {{ border-color: {c['success']}; }}

QPushButton[kind="option"] {{ text-align: left; padding: 13px 16px; border-radius: 12px; font-size: 15px;
                             font-weight: 400; background: {c['surface']}; border: 1.5px solid {c['border']}; }}
QPushButton[kind="option"]:hover {{ border-color: {c['border_strong']}; background: {c['surface']}; }}
QPushButton[kind="option"][state="selected"] {{ border-color: {c['accent']}; background: {c['accent_soft']}; }}
QPushButton[kind="option"][state="correct"] {{ border-color: {c['success']}; background: {c['success_soft']}; }}
QPushButton[kind="option"][state="wrong"] {{ border-color: {c['danger']}; background: {c['danger_soft']}; }}
QPushButton[kind="option"][state="missed"] {{ border: 1.5px dashed {c['success']}; background: {c['surface']}; }}
QPushButton[kind="option"][state="dim"] {{ color: {c['faint']}; }}
QPushButton[kind="option"]:disabled {{ color: {c['text']}; }}
QPushButton[kind="option"][state="dim"]:disabled {{ color: {c['faint']}; }}

QLabel[opt="true"] {{ font-size: 15px; background: transparent; }}
QLabel[opt="true"][optstate="dim"] {{ color: {c['faint']}; }}
QLabel[opt="true"][optstate="correct"] {{ color: {c['text']}; }}

#Segmented {{ background: {c['surface2']}; border-radius: 10px; }}
QPushButton[seg="true"] {{ background: transparent; border: 1px solid transparent; border-radius: 8px;
                          padding: 7px 14px; color: {c['muted']}; }}
QPushButton[seg="true"]:hover {{ color: {c['text']}; }}
QPushButton[seg="true"]:checked {{ background: {c['surface']}; color: {c['text']}; border-color: {c['border']};
                                  font-weight: 600; }}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
    padding: 7px 10px; selection-background-color: {c['accent']}; selection-color: {c['on_accent']}; }}
QPlainTextEdit, QTextEdit {{ padding: 6px 8px; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-color: {c['accent']}; }}
QLineEdit[error="true"], QPlainTextEdit[error="true"] {{ border-color: {c['danger']}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {c['faint']}; background: {c['surface2']}; }}
QComboBox {{ padding-right: 28px; }}
QComboBox::drop-down {{ border: none; width: 26px; subcontrol-origin: padding; subcontrol-position: right center; }}
QComboBox::down-arrow {{ image: url("{img['chev']}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
    padding: 4px; selection-background-color: {c['surface2']}; selection-color: {c['text']}; outline: none; }}
QSpinBox {{ padding-right: 24px; padding-left: 12px; }}
QSpinBox::up-button, QSpinBox::down-button {{ border: none; width: 22px; background: transparent;
    subcontrol-origin: border; }}
QSpinBox::up-button {{ subcontrol-position: top right; margin-top: 3px; margin-right: 3px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; margin-bottom: 3px; margin-right: 3px; }}
QSpinBox::up-arrow {{ image: url("{img['chev_up']}"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("{img['chev']}"); width: 10px; height: 10px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {c['surface2']}; border-radius: 4px; }}

QCheckBox {{ spacing: 9px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1.5px solid {c['border_strong']};
                       background: {c['surface']}; }}
QCheckBox::indicator:hover {{ border-color: {c['accent']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: url("{img['check']}"); }}
QCheckBox:disabled {{ color: {c['faint']}; }}

QListWidget, QTableWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px;
    padding: 4px; alternate-background-color: {c['surface']}; gridline-color: transparent; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 7px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {c['surface2']}; }}
QListWidget::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QListWidget::indicator, QTableWidget::indicator {{ width: 16px; height: 16px; border-radius: 4px;
    border: 1.5px solid {c['border_strong']}; background: {c['surface']}; }}
QListWidget::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: url("{img['check']}"); }}
QTableWidget::item {{ padding: 6px 8px; border: none; }}
QTableWidget::item:hover {{ background: {c['surface2']}; }}
QTableWidget::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{ background: {c['surface']}; color: {c['muted']}; border: none;
    border-bottom: 1px solid {c['border']}; padding: 8px; font-size: 12px; font-weight: 600; }}
QTableCornerButton::section {{ background: {c['surface']}; border: none; }}

QTabWidget::pane {{ border: none; top: -1px; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 10px 4px; margin-right: 22px;
               border: none; border-bottom: 2px solid transparent; font-weight: 500; }}
QTabBar::tab:hover {{ color: {c['text']}; }}
QTabBar::tab:selected {{ color: {c['text']}; border-bottom-color: {c['accent']}; }}

QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 3px; max-height: 6px;
               min-height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
QProgressBar[tone="ok"]::chunk {{ background: {c['success']}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border_strong']}; border-radius: 3px; min-height: 30px; margin: 0 2px; }}
QScrollBar::handle:vertical:hover {{ background: {c['faint']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border_strong']}; border-radius: 3px; min-width: 30px; margin: 2px 0; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 5px; }}
QMenu::item {{ padding: 7px 26px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['surface2']}; }}
QMenu::item:disabled {{ color: {c['faint']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 6px; }}
QMenu::icon {{ padding-left: 8px; }}

QMessageBox QLabel {{ font-size: 14px; }}
QSplitter::handle {{ background: transparent; }}
"""


def apply_theme(app, mode: str) -> None:
    # Fensterrahmen/Titelleiste dem gewählten Design anpassen (Qt >= 6.8)
    try:
        hints = QGuiApplication.styleHints()
        if mode == "dark":
            hints.setColorScheme(Qt.ColorScheme.Dark)
        elif mode == "light":
            hints.setColorScheme(Qt.ColorScheme.Light)
        else:
            hints.unsetColorScheme()
    except Exception:
        pass
    dark = mode == "dark" or (mode == "system" and system_is_dark())
    theme.mode = "dark" if dark else "light"
    theme.c = dict(DARK if dark else LIGHT)
    from PySide6.QtGui import QPalette
    pal = QPalette()
    c = theme.c
    pal.setColor(QPalette.Window, QColor(c["bg"]))
    pal.setColor(QPalette.WindowText, QColor(c["text"]))
    pal.setColor(QPalette.Base, QColor(c["surface"]))
    pal.setColor(QPalette.AlternateBase, QColor(c["surface2"]))
    pal.setColor(QPalette.Text, QColor(c["text"]))
    pal.setColor(QPalette.Button, QColor(c["surface"]))
    pal.setColor(QPalette.ButtonText, QColor(c["text"]))
    pal.setColor(QPalette.Highlight, QColor(c["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor(c["on_accent"]))
    pal.setColor(QPalette.PlaceholderText, QColor(c["faint"]))
    pal.setColor(QPalette.ToolTipBase, QColor(c["surface"]))
    pal.setColor(QPalette.ToolTipText, QColor(c["text"]))
    pal.setColor(QPalette.Link, QColor(c["accent"]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(c["faint"]))
    app.setPalette(pal)
    app.setStyleSheet(build_qss(c))
