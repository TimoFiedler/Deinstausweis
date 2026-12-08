"""Tests für Logging: Rotation, Stufen, Queue-Handler."""

from __future__ import annotations

import logging
from contextlib import contextmanager

from dienstausweis import logging_setup


@contextmanager
def _fresh_logger(monkeypatch):
    """Temporär leeres Logging (ohne Einfluss auf andere Tests)."""
    monkeypatch.setattr(logging_setup, "_configured", False)
    log = logging_setup.get_logger()
    saved = log.handlers[:]
    log.handlers.clear()
    try:
        yield log
    finally:
        log.handlers.clear()
        log.handlers.extend(saved)


class TestSetup:
    def test_datei_und_konsole(self, data_dir, monkeypatch):
        with _fresh_logger(monkeypatch) as log:
            logging_setup.setup_logging("INFO", log_dir=data_dir / "logs")
            log.info("Hallo Test")
            for h in log.handlers:
                h.flush()
            content = (data_dir / "logs" / "dienstausweis.log").read_text(encoding="utf-8")
            assert "Hallo Test" in content
            assert "[" in content  # Stufen-Angabe

    def test_set_level(self, data_dir, monkeypatch):
        with _fresh_logger(monkeypatch):
            logging_setup.setup_logging("INFO", log_dir=data_dir / "logs")
            logging_setup.set_level("ERROR")
            konsole = [h for h in logging_setup.get_logger().handlers
                       if isinstance(h, logging.StreamHandler)
                       and not isinstance(h, logging.handlers.RotatingFileHandler)]
            assert konsole and konsole[0].level == logging.ERROR

    def test_idempotent(self, data_dir, monkeypatch):
        with _fresh_logger(monkeypatch) as log:
            logging_setup.setup_logging("INFO", log_dir=data_dir / "logs")
            n = len(log.handlers)
            logging_setup.setup_logging("INFO", log_dir=data_dir / "logs")
            assert len(log.handlers) == n


class TestQueueHandler:
    def test_emit(self):
        import queue

        q: queue.Queue[str] = queue.Queue()
        handler = logging_setup.QueueLogHandler(q)
        handler.setFormatter(logging.Formatter("%(levelname)s:%(message)s"))
        record = logging.LogRecord("t", logging.INFO, __file__, 1, "Meldung", None, None)
        handler.emit(record)
        assert q.get_nowait() == "INFO:Meldung"
