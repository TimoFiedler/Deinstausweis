"""Stabiles Logging mit Zeitstempel, Stufen und automatischer Rotation.

- Datei-Handler: rotierend (logs/dienstausweis.log, mehrere Sicherungen).
- Konsolen-Handler: für CLI/Self-Test.
- GUI-Handler: kann per add_gui_handler angebunden werden (Queue).
"""

from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from . import paths

LOGGER_NAME = "dienstausweis"

_configured = False


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


def setup_logging(level: str = "INFO", log_dir: Path | None = None) -> logging.Logger:
    """Konfiguriert das Root-Logging der Anwendung (idempotent)."""
    global _configured
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)

    if not _configured:
        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%d.%m.%Y %H:%M:%S",
        )

        log_dir = log_dir or paths.logs_dir()
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        log_file = Path(log_dir) / "dienstausweis.log"
        try:
            fh = logging.handlers.RotatingFileHandler(
                log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
            )
            fh.setFormatter(fmt)
            fh.setLevel(logging.DEBUG)
            logger.addHandler(fh)
        except OSError:  # pragma: no cover - Notfall: ohne Dateilog weiterlaufen
            pass

        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        ch.setLevel(logging.INFO)
        logger.addHandler(ch)

        _configured = True

    set_level(level)
    return logger


def set_level(level: str) -> None:
    """Setzt die Anzeigestufe für Konsolen-Handler (Datei bleibt DEBUG)."""
    lvl = getattr(logging, str(level).upper(), logging.INFO)
    for handler in logging.getLogger(LOGGER_NAME).handlers:
        if isinstance(handler, logging.StreamHandler) and not isinstance(
            handler, logging.handlers.RotatingFileHandler
        ):
            handler.setLevel(lvl)


class QueueLogHandler(logging.Handler):
    """Leitet Log-Datensätze in eine Queue (für die GUI-Anzeige)."""

    def __init__(self, queue):
        super().__init__(level=logging.INFO)
        self.queue = queue

    def emit(self, record: logging.LogRecord) -> None:  # noqa: D102
        try:
            self.queue.put(self.format(record))
        except Exception:  # pragma: no cover
            pass


def add_gui_handler(handler: logging.Handler) -> None:
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    )
    logging.getLogger(LOGGER_NAME).addHandler(handler)
