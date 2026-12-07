"""Startskript für PyInstaller (Einstiegspunkt der EXE).

Importiert das Paket 'dienstausweis' regulär, damit relative Imports
funktionieren (anders als bei __main__.py als Skript).
"""

import sys

from dienstausweis.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
