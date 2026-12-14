"""Einstiegspunkt der Anwendung (CLI + GUI).

Aufrufe:
  Dienstausweis-Generator.exe                -> Oberfläche
  Dienstausweis-Generator.exe --selftest     -> Self-Test mit Ergebnisbericht
  Dienstausweis-Generator.exe --gui-smoke    -> GUI-Startkontrolle (für Build-CI)
  Dienstausweis-Generator.exe --generate ... -> ohne Oberfläche erzeugen
  Dienstausweis-Generator.exe --version
"""

from __future__ import annotations

import argparse
import sys
import traceback

from . import __version__, paths
from .logging_setup import setup_logging


def _hide_console_windows() -> None:
    """Versteckt das Konsolenfenster im GUI-Modus (Windows-Build mit Konsole)."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    except Exception:  # pragma: no cover
        pass


def _cmd_generate(args) -> int:
    from .models import CardLayout
    from .pipeline import run_generation
    from .profiles_io import list_profiles
    from .settings import AppSettings

    settings = AppSettings()
    profiles = list_profiles()
    if not profiles:
        print("Keine Profile vorhanden. Bitte zuerst die Oberfläche starten.")
        return 2
    profile = next((p for p in profiles if p.name == args.profile or p.id == args.profile), profiles[0])
    layout: CardLayout = profile.active_layout()
    if args.back_format:
        layout.back_format = args.back_format

    result = run_generation(
        settings, profile, layout, args.input, args.excel, args.out or paths.default_output_dir()
    )
    for err in result.errors:
        print(f"FEHLER: {err}")
    print(f"{len(result.records)} Karten erzeugt, Ausgabe: {args.out}")
    return 1 if result.errors else 0


def main(argv: list[str] | None = None) -> int:
    # Multiprocessing-Support (parallele Foto-Verarbeitung) – no-op ohne
    # gebündeltes Programm, in der EXE aber zwingend erforderlich.
    import multiprocessing

    multiprocessing.freeze_support()

    parser = argparse.ArgumentParser(
        prog="Dienstausweis-Generator",
        description="Dienstausweis-Generator – Fotos + Mitarbeiter.xlsx -> Dienstausweise (PDF)",
    )
    parser.add_argument("--selftest", action="store_true", help="Self-Test ausführen und beenden")
    parser.add_argument("--gui-smoke", action="store_true", help="Nur GUI-Startkontrolle (für die Build-CI)")
    parser.add_argument("--version", action="store_true", help="Version anzeigen")
    parser.add_argument("--data-dir", action="store_true", help="Datenverzeichnis anzeigen")
    parser.add_argument("--generate", action="store_true", help="Ohne Oberfläche erzeugen")
    parser.add_argument("--profile", default="", help="Profil (Name oder ID) für --generate")
    parser.add_argument("--input", default="", help="Input-Ordner mit Passbildern")
    parser.add_argument("--excel", default="", help="Pfad zur Mitarbeiter.xlsx")
    parser.add_argument("--out", default="", help="Ausgabe-Ordner")
    parser.add_argument("--back-format", default="",
                        choices=["", "auto", "flex", "laenderbahn"],
                        help="Rückseiten-Format erzwingen")
    parser.add_argument("--log-level", default="", help="INFO, WARNING, ERROR, DEBUG")
    args = parser.parse_args(argv)

    if args.version:
        print(f"Dienstausweis-Generator {__version__}")
        return 0
    if args.data_dir:
        print(paths.data_dir())
        return 0

    setup_logging(args.log_level or "INFO")

    if args.selftest:
        from .selftest import run_selftest

        report = run_selftest()
        print()
        text = report.to_text()
        try:
            print(text)
        except UnicodeEncodeError:      # Windows-Konsole ohne U+2192 & Co.
            print(text.encode("ascii", "backslashreplace").decode("ascii"))
        return 0 if report.ok else 1

    if args.gui_smoke:
        try:
            from .gui.app import gui_smoke

            return gui_smoke()
        except Exception:  # pragma: no cover - Diagnose für die Build-CI
            tb = traceback.format_exc()
            print(tb)
            for line in tb.strip().splitlines():
                print(f"::error title=GUI-Smoke::{line}")
            return 1

    if args.generate:
        if not args.input or not args.excel:
            print("--generate benötigt --input und --excel.")
            return 2
        return _cmd_generate(args)

    # Standard: Oberfläche
    _hide_console_windows()
    from .gui.app import run_app

    run_app()
    return 0


if __name__ == "__main__":
    sys.exit(main())
