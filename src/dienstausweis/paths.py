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
import tempfile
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


def access_error_text(exc: OSError, path: str | Path | None = None) -> str:
    """Verständliche Meldung für fehlende Zugriffsrechte bzw. gesperrte Dateien."""
    ziel = path or exc.filename or "die Datei"
    if isinstance(exc, PermissionError):
        return (f"Kein Zugriff auf '{ziel}'. Ist die Datei noch in einem anderen Programm "
                "geöffnet (PDF-Anzeige, Excel) oder der Ordner schreibgeschützt?")
    return f"Dateizugriff auf '{ziel}' fehlgeschlagen: {exc.strerror or exc}"


def check_writable(folder: Path, filenames: list[str]) -> str:
    """Prüft vor einem Lauf, ob die Ausgaben geschrieben werden können ("" = ja)."""
    ziel = folder
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
        for name in filenames:
            ziel = folder / name
            if ziel.exists():   # 'ab' verändert nichts, scheitert aber bei Sperren
                with ziel.open("ab"):
                    pass
    except OSError as exc:
        return access_error_text(exc, ziel)
    return ""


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
