"""Integrationstest: kompletter Generator-Lauf von der xlsx bis zum PDF."""

from __future__ import annotations

from pathlib import Path

from dienstausweis.pdfout import save_pdf  # noqa: F401  (Sicherheit: Import muss bleiben)
from dienstausweis.pipeline import run_generation
from dienstausweis.profiles_io import create_default_profile
from dienstausweis.selftest import create_test_data


def _pdf_pages(path: Path) -> int:
    data = Path(path).read_bytes()
    return data.count(b"/Type /Page") - data.count(b"/Type /Pages")


def test_kompletter_lauf(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Integration")
    settings.output["dpi"] = 120          # schnell im Test
    out_dir = tmp_path / "out"

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], out_dir,
    )

    assert not result.errors
    assert len(result.records) == 8          # 8 Personen aus der xlsx
    assert result.orphans                    # Fremdfoto ohne Eintrag
    assert result.ok_count + result.pruefen_count >= 5

    front = out_dir / "Front.pdf"
    back = out_dir / "Back.pdf"
    assert front.is_file() and back.is_file()
    assert _pdf_pages(front) == _pdf_pages(back)  # identische Seitenzahl (Duplex)

    status_csv = out_dir / "Status.csv"
    assert status_csv.is_file()
    lines = status_csv.read_text(encoding="utf-8-sig").splitlines()
    assert len(lines) == 1 + 8 + len(result.orphans)


def test_reihenfolge_nach_name(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Sortierung")
    settings.output["dpi"] = 72
    settings.output["auto_status_csv"] = False

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    namen = [r.person.display_name for r in result.records]
    assert namen == sorted(namen, key=lambda s: (s.split()[0].lower(), s.split()[-1].lower()))


def test_reihenfolge_excel(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Excel-Reihenfolge")
    settings.output["dpi"] = 72
    settings["sort_order"] = "excel"

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    zeilen = [r.person.row for r in result.records]
    assert zeilen == sorted(zeilen)


def test_einzeldateien_png(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Einzel")
    settings.output["dpi"] = 72
    settings.output["single_files"] = True
    settings.output["single_format"] = "png"

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    pngs = list((tmp_path / "out").glob("*_Front.png"))
    assert len(pngs) == len(result.records)


def test_kombiniert(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Kombi")
    settings.output["dpi"] = 72
    settings.output["combined_pdf"] = True

    run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    kombi = tmp_path / "out" / "Kombiniert.pdf"
    assert kombi.is_file()
    assert _pdf_pages(kombi) == _pdf_pages(tmp_path / "out" / "Front.pdf") * 2


def test_fehlende_excel_liefert_fehler(settings, tmp_path):
    profile = create_default_profile("Fehler")
    result = run_generation(
        settings, profile, profile.active_layout(),
        tmp_path, tmp_path / "fehlt.xlsx", tmp_path / "out",
    )
    assert result.errors
    assert "Mitarbeiter-Datei" in result.errors[0]


def test_kaputtes_excel_liefert_fehler(settings, tmp_path):
    bad = tmp_path / "kaputt.xlsx"
    bad.write_bytes(b"kein xlsx")
    profile = create_default_profile("Fehler2")
    result = run_generation(
        settings, profile, profile.active_layout(),
        tmp_path, bad, tmp_path / "out",
    )
    assert result.errors


def test_laenderbahn_lauf(settings, data_dir, tmp_path):
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("LB")
    profile.active_layout().back_format = "laenderbahn"
    settings.output["dpi"] = 72

    result = run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    assert not result.errors
    kuerzel = result.records[0].person.kuerzel
    assert kuerzel  # Abkürzungen gelesen


def test_keine_persoenlichen_daten_im_log(settings, data_dir, tmp_path, capture_log):
    """Harte Vorgabe: Logs enthalten keine Namen und keine Fotodateinamen."""
    testdaten = create_test_data(tmp_path)
    profile = create_default_profile("Datenschutz")
    settings.output["dpi"] = 72

    run_generation(
        settings, profile, profile.active_layout(),
        testdaten["input_dir"], testdaten["excel_path"], tmp_path / "out",
    )
    content = capture_log.read_text(encoding="utf-8")
    assert content.strip()  # Log wurde überhaupt geschrieben
    verboten = (
        "Müller", "Anna", "Schmidt", "Tobias", "Weber", "Lisa", "Khan", "Murat",
        "Özil", "Emre", "Weiß", "Lars", "Grün", "Sara", "Meyer", "Julia",
        "Unbekannt_Testperson", "MÜLLER", "face_a", "face_b", "noface",
    )
    for name in verboten:
        assert name not in content, f"Personenbezug im Log gefunden: {name}"
