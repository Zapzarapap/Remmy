# PyInstaller-Bauanleitung:  pyinstaller --noconfirm Remmy.spec
#
# Gebaut wird bewusst als Ordner (onedir) statt als einzelne selbstentpackende .exe:
# Einzeldatei-Builds lösen bei Virenscannern (v. a. Windows Defender) häufig
# Fehlalarme aus. Der Ordner wird anschließend mit Inno Setup zu einem
# Installationsprogramm verpackt (installer/remmy.iss).
import os
import re
import sys

ROOT = os.path.abspath(SPECPATH)

with open(os.path.join(ROOT, "remmy", "__init__.py"), encoding="utf-8") as f:
    VERSION = re.search(r'__version__ = "([^"]+)"', f.read()).group(1)
nums = [int(x) for x in re.findall(r"\d+", VERSION)][:4]
nums += [0] * (4 - len(nums))

# Datei-Eigenschaften der .exe (Rechtsklick → Eigenschaften → Details) – nur unter Windows
version_info = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                     StringTable, VarFileInfo, VarStruct,
                                                     VSVersionInfo)

    version_info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=tuple(nums), prodvers=tuple(nums)),
        kids=[
            StringFileInfo([StringTable("040704B0", [
                StringStruct("CompanyName", "Zapzarapap"),
                StringStruct("FileDescription", "Remmy – Karteikarten & Multiple Choice"),
                StringStruct("FileVersion", VERSION),
                StringStruct("InternalName", "Remmy"),
                StringStruct("LegalCopyright", "© 2026 Zapzarapap · MIT-Lizenz"),
                StringStruct("OriginalFilename", "Remmy.exe"),
                StringStruct("ProductName", "Remmy"),
                StringStruct("ProductVersion", VERSION),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0407, 1200])]),
        ],
    )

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
    [],
    exclude_binaries=True,
    name="Remmy",
    icon=os.path.join(ROOT, "remmy", "assets", "remmy.ico"),
    version=version_info,
    console=False,
    upx=False,
    debug=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="Remmy",
)
