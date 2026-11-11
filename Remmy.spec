# PyInstaller-Bauanleitung:  pyinstaller --noconfirm Remmy.spec
import os

ROOT = os.path.abspath(SPECPATH)

a = Analysis(
    [os.path.join(ROOT, "run_remmy.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "remmy", "assets"), os.path.join("remmy", "assets"))],
    hiddenimports=[],
    excludes=["tkinter", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.QtPdf", "PySide6.QtOpenGL", "PySide6.QtSvg", "PIL", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Remmy",
    icon=os.path.join(ROOT, "remmy", "assets", "remmy.ico"),
    console=False,
    upx=False,
    debug=False,
)
