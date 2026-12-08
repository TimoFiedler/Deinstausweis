"""Startskript für PyInstaller (Einstiegspunkt der EXE).

Importiert das Paket 'dienstausweis' regulär, damit relative Imports
funktionieren (anders als bei __main__.py als Skript).
"""

import multiprocessing
import sys

# Muss VOR allen anderen Imports stehen: erlaubt Multiprocessing im
# gebündelten Programm (parallele Foto-Verarbeitung, Windows "spawn").
multiprocessing.freeze_support()

from dienstausweis.__main__ import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
