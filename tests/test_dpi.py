"""Tests für DPI-Skalierung (reine Funktionen, ohne GUI)."""

from __future__ import annotations

from dienstausweis.gui.dpi import DEFAULT_DPI, scaled, screen_dpi


class _FakeRoot:
    """Minimaler Ersatz für ein Tk-Root-Fenster."""

    def __init__(self, dpi: float):
        self._dpi = dpi

    def winfo_fpixels(self, _unit: str) -> float:
        return self._dpi


def test_screen_dpi():
    assert screen_dpi(_FakeRoot(144.0)) == 144.0
    assert screen_dpi(_FakeRoot(DEFAULT_DPI)) == 96.0


def test_screen_dpi_ohne_gui():
    class Kaputt:
        def winfo_fpixels(self, _u):
            raise RuntimeError("kein Fenster")

    assert screen_dpi(Kaputt()) == DEFAULT_DPI


def test_scaled():
    assert scaled(30, 1.0) == 30
    assert scaled(30, 1.5) == 45
    assert scaled(30, 2.0) == 60
    assert scaled(12, 0.5) == 12   # nie kleiner als der Originalwert


def test_enable_dpi_awareness_kein_absturz():
    from dienstausweis.gui.dpi import enable_windows_dpi_awareness

    enable_windows_dpi_awareness()  # unter Linux No-Op, darf nicht werfen


class TestFenstergemerke:
    def test_format_und_parse(self):
        from dienstausweis.gui.dpi import format_geometry, parse_geometry

        assert format_geometry(1020, 900, 100, 50) == "1020x900+100+50"
        assert parse_geometry("1020x900+100+50") == (1020, 900, 100, 50)

    def test_negative_position(self):
        from dienstausweis.gui.dpi import format_geometry, parse_geometry

        wert = format_geometry(800, 600, -10, -30)
        # "+-10": absolute Position; "-10" wäre für Tk "vom rechten Rand"
        assert wert == "800x600+-10+-30"
        assert parse_geometry(wert) == (800, 600, -10, -30)
        assert parse_geometry("800x600-10-30") == (800, 600, -10, -30)  # Altbestand

    def test_ungueltige_werte(self):
        from dienstausweis.gui.dpi import parse_geometry

        assert parse_geometry("") is None
        assert parse_geometry("Müll") is None
        assert parse_geometry("10x10+0+0") is None      # zu klein
        assert parse_geometry("1020x900") is None        # ohne Position


class TestKleineBildschirme:
    def test_1366x768(self):
        from dienstausweis.gui.dpi import clamp_to_screen

        # Hauptfenster (1020×900) und Konfigurator (1240×760) müssen passen
        w, h = clamp_to_screen(1366, 768, 1020, 900)
        assert w <= 1366 - 40 and h <= 768 - 90
        w, h = clamp_to_screen(1366, 768, 1240, 760)
        assert w <= 1326 and h <= 678

    def test_grosse_bildschirme_unveraendert(self):
        from dienstausweis.gui.dpi import clamp_to_screen

        assert clamp_to_screen(1920, 1080, 1020, 900) == (1020, 900)

    def test_kleiner_bildschirm(self):
        from dienstausweis.gui.dpi import clamp_to_screen

        w, h = clamp_to_screen(1024, 600, 1240, 760)
        assert w <= 1024 - 40 and h <= 600 - 90
