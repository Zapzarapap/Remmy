"""Gemeinsame Test-Einrichtung: Schrift wie in der echten App laden."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def pytest_configure(config):
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    from remmy.app import _load_fonts
    fam = _load_fonts()
    f = QFont(fam or "Segoe UI")
    f.setPixelSize(14)
    app.setFont(f)
