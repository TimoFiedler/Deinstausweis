# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-Spec für den Dienstausweis-Generator (all-in-one Windows-EXE).

Enthalten: Python-Runtime, Bibliotheken, Erkennungsmodelle (Haar-Cascades),
Schriftarten, Testgesichter für den Self-Test, Standard-Layouts.

Aufruf:  pyinstaller --noconfirm build/dienstausweis.spec
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

BUILD_DIR = Path(SPECPATH)                      # Verzeichnis dieser Spec-Datei
PROJECT = BUILD_DIR.parent                      # Projektverzeichnis
SRC = PROJECT / "src"
ASSETS = PROJECT / "assets"

datas = [(str(ASSETS), "assets")]

# tkinterdnd2 bringt die tkdnd-Bibliothek als Daten mit – sicherheitshalber
# explizit einschließen (für Drag & Drop in der Oberfläche).
try:
    import tkinterdnd2

    tkdnd = Path(tkinterdnd2.__file__).parent / "tkdnd"
    if tkdnd.is_dir():
        datas.append((str(tkdnd), "tkinterdnd2/tkdnd"))
except Exception:
    pass

# Zusätzliche Datenpakete (z. B. Pillow-Plugins) sammeln
datas += collect_data_files("pillow_heif", includes=["**/*.pyd", "**/*.dll", "**/*.so"])

hiddenimports = [
    "PIL.ImageTk",
    "PIL._tkinter_finder",
    "pillow_heif._pillow_heif",
    "tkinterdnd2",
    "openpyxl",
]

a = Analysis(
    [str(BUILD_DIR / "entry.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "scipy", "pandas", "PyQt5", "PySide2"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Dienstausweis-Generator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,          # Konsolen-Output für --selftest; GUI versteckt sie
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ASSETS / "icon.ico"),
)
