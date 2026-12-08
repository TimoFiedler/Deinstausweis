"""Tests für den sauberen Abbruch laufender Generierungen."""

from __future__ import annotations

import threading

from dienstausweis.pipeline import run_generation
from dienstausweis.profiles_io import create_default_profile
from dienstausweis.selftest import create_test_data


def test_abbruch_vor_start(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Abbruch")
    settings.output["dpi"] = 72
    event = threading.Event()
    event.set()

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
        cancel_event=event,
    )
    assert result.cancelled is True
    assert result.records == []
    assert result.output_files == []
    assert not (tmp_path / "out" / "Front.pdf").exists()


def test_abbruch_mitten_drin(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Abbruch2")
    settings.output["dpi"] = 72
    event = threading.Event()
    aufrufe = {"n": 0}

    def progress(done, total, message):
        aufrufe["n"] += 1
        if aufrufe["n"] >= 2:      # nach der zweiten Person abbrechen
            event.set()

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
        progress_cb=progress, cancel_event=event,
    )
    assert result.cancelled is True
    assert 0 < len(result.records) < 8     # nur ein Teil verarbeitet
    assert result.output_files == []       # keine halben PDFs geschrieben
    assert not (tmp_path / "out" / "Front.pdf").exists()


def test_ohne_event_vollstaendig(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Weiter")
    settings.output["dpi"] = 72

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    assert result.cancelled is False
    assert len(result.records) == 8
