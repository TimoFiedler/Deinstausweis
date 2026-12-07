"""Pfadauflösung für portable Ausführung.

Logik:
- Als PyInstaller-EXE gefroren ("--onefile"): Daten liegen neben der EXE
  (portabel). Ist das Verzeichnis nicht beschreibbar (z. B. "Programme"),
  wird auf %LOCALAPPDATA% ausgewichen.
- Im Entwicklermodus: Projektwurzel (Verzeichnis oberhalb von "src").
- Ressourcen (Schriften, Cascades, Testgesichter) sind IM Programm gebündelt
  und liegen unter sys._MEIPASS/assets bzw. <projekt>/assets.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """True, wenn als PyInstaller-Bündel (EXE) ausgeführt."""
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """Verzeichnis, in dem die EXE (bzw. das Projekt) liegt."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    # src/dienstausweis/paths.py -> Projekt = parents[2]
    return Path(__file__).resolve().parents[2]


def resource_dir() -> Path:
    """Gebündelte Ressourcen (mit ins Bündel gepackt)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", app_dir())) / "assets"
    return app_dir() / "assets"


def cascades_dir() -> Path:
    return resource_dir() / "cascades"


def fonts_dir() -> Path:
    return resource_dir() / "fonts"


def faces_dir() -> Path:
    """Integrierte Beispiel-Gesichter für den Self-Test."""
    return resource_dir() / "faces"


def _writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def data_dir() -> Path:
    """Datenverzeichnis für Einstellungen/Profile/Logs (neben der EXE)."""
    candidate = app_dir() / "data"
    if _writable_dir(candidate):
        return candidate
    # Fallback: benutzerspezifisches Verzeichnis
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home())
    fallback = Path(base) / "Dienstausweis-Generator"
    _writable_dir(fallback)
    return fallback


def profiles_dir() -> Path:
    p = data_dir() / "profiles"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_file() -> Path:
    return data_dir() / "settings.json"


def default_output_dir() -> Path:
    p = data_dir() / "output"
    p.mkdir(parents=True, exist_ok=True)
    return p
