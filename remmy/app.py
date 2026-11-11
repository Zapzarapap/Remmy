"""Einstiegspunkt der Anwendung."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QTimer, QTranslator
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__
from .core.storage import Storage
from .ui.mainwindow import ASSETS, MainWindow
from .ui.theme import apply_theme


def _load_fonts() -> str:
    family = ""
    fonts_dir = os.path.join(ASSETS, "fonts")
    if os.path.isdir(fonts_dir):
        for name in sorted(os.listdir(fonts_dir)):
            if name.lower().endswith((".otf", ".ttf")):
                fid = QFontDatabase.addApplicationFont(os.path.join(fonts_dir, name))
                fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
                if fams and not family:
                    family = fams[0]
    return family


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if sys.platform == "win32":
        try:  # eigenes Taskleisten-Icon statt Python-Icon
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"Remmy.App.{__version__}")
        except Exception:
            pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    # deutsche Texte für Standard-Elemente (Kontextmenüs, Dateidialoge)
    translator = QTranslator(app)
    if translator.load(QLocale(QLocale.German), "qtbase", "_",
                       QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    family = _load_fonts()
    font = QFont(family or "Segoe UI")
    font.setPixelSize(14)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    icon_path = os.path.join(ASSETS, "remmy.ico" if sys.platform == "win32" else "remmy.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    storage = Storage()
    apply_theme(app, storage.settings.get("theme", "system"))
    win = MainWindow(storage)
    win.show()

    files = [a for a in argv[1:] if os.path.isfile(a)]

    def after_start():
        if storage.problems:
            win.notice("Hinweis", "\n\n".join(storage.problems))
            storage.problems.clear()
        for f in files:
            win.import_file(f)
    QTimer.singleShot(0, after_start)

    smoke = os.environ.get("REMMY_SMOKE_TEST")
    if smoke:  # Selbsttest für den automatischen Build: starten, prüfen, beenden
        def report():
            import json
            ok = {
                "version": __version__,
                "font": family,
                "icon": os.path.exists(icon_path),
                "example": os.path.exists(os.path.join(ASSETS, "beispiel.json")),
                "visible": win.isVisible(),
                "platform": app.platformName(),
            }
            win.load_example()
            ok["sets"] = len(storage.list_sets())
            with open(smoke, "w", encoding="utf-8") as f:
                json.dump(ok, f)
            app.quit()
        QTimer.singleShot(1500, report)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
