"""Gemeinsame Test-Fixtures: isoliertes Datenverzeichnis, Test-Helfer."""

from __future__ import annotations

from pathlib import Path

import pytest

from dienstausweis import paths


@pytest.fixture()
def data_dir(tmp_path: Path, monkeypatch) -> Path:
    """Isoliertes Datenverzeichnis – Settings/Profile/Logs landen in tmp."""
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setattr(paths, "data_dir", lambda: d)
    return d


@pytest.fixture()
def settings(data_dir: Path):
    from dienstausweis.settings import AppSettings

    return AppSettings(data_dir / "settings.json")


@pytest.fixture()
def faces_dir() -> Path:
    """Ordner mit den mitgelieferten Beispiel-Gesichtern (erfunden)."""
    return paths.faces_dir()


@pytest.fixture()
def write_xlsx():
    """Fabrik: schreibt ein dict {Blattname: [Zeilen]} als xlsx."""

    def _write(path: Path, sheets: dict[str, list[list]]) -> Path:
        from openpyxl import Workbook

        wb = Workbook()
        wb.remove(wb.active)
        for title, rows in sheets.items():
            ws = wb.create_sheet(title)
            for row in rows:
                ws.append(row)
        wb.save(str(path))
        return path

    return _write


@pytest.fixture()
def capture_log(data_dir: Path, monkeypatch):
    """Frisches Logging in tmp – liefert den Pfad der Logdatei."""
    from dienstausweis import logging_setup

    monkeypatch.setattr(logging_setup, "_configured", False)
    log = logging_setup.get_logger()
    saved = log.handlers[:]
    log.handlers.clear()
    log_file = data_dir / "logs" / "dienstausweis.log"
    logging_setup.setup_logging("DEBUG", log_dir=data_dir / "logs")
    yield log_file
    log.handlers.clear()
    log.handlers.extend(saved)


@pytest.fixture()
def person_factory():
    """Fabrik für models.Person-Instanzen."""

    def _make(nachname="Müller", vorname="Anna", **kwargs):
        from dienstausweis.models import Person

        return Person(nachname=nachname, vorname=vorname, **kwargs)

    return _make
