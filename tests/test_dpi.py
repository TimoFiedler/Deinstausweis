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
