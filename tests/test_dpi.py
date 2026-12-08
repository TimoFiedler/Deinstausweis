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
        assert wert == "800x600-10-30"
        assert parse_geometry(wert) == (800, 600, -10, -30)

    def test_ungueltige_werte(self):
        from dienstausweis.gui.dpi import parse_geometry

        assert parse_geometry("") is None
        assert parse_geometry("Müll") is None
        assert parse_geometry("10x10+0+0") is None      # zu klein
        assert parse_geometry("1020x900") is None        # ohne Position
