"""Tests für die Canva-Abstandshilfen im Layout-Editor (reine Logik)."""

from __future__ import annotations

from dienstausweis.gui.guides import (
    abstands_hinweise,
    nachbar_kanten,
    referenz_abstaende,
    schnapp_achse,
)


class TestReferenzAbstaende:
    def test_luecken_werden_gesammelt(self):
        # Zwei Elemente mit 1 mm Lücke (zeilengleich) und 3 mm Lücke (spaltengleich)
        rechtecke = [
            (0.0, 0.0, 10.0, 5.0),
            (11.0, 0.0, 10.0, 5.0),      # 1 mm rechts
            (0.0, 8.0, 10.0, 5.0),       # 3 mm darunter (Spalte)
        ]
        x_ab, y_ab = referenz_abstaende(rechtecke)
        assert 1.0 in x_ab
        assert 3.0 in y_ab

    def test_nicht_nachbarn_keine_abstaende(self):
        # Diagonal versetzt – keine gemeinsame Zeile/Spalte
        rechtecke = [
            (0.0, 0.0, 10.0, 5.0),
            (20.0, 20.0, 10.0, 5.0),
        ]
        x_ab, y_ab = referenz_abstaende(rechtecke)
        assert x_ab == [] and y_ab == []

    def test_ueberlappung_kein_abstand(self):
        rechtecke = [
            (0.0, 0.0, 10.0, 5.0),
            (5.0, 0.0, 10.0, 5.0),       # überlappt
        ]
        x_ab, _ = referenz_abstaende(rechtecke)
        assert x_ab == []


class TestSchnappen:
    def test_rastet_auf_referenz_ein(self):
        #1 mm ist im Layout als Abstand vorhanden (s. oben)
        assert schnapp_achse(10.6, [10.0], [1.0], 5.0) == 11.0
        # Element links der Kante mit 1 mm Abstand
        assert schnapp_achse(4.4, [10.0], [1.0], 5.0) == 4.0

    def test_kein_einrasten_ausserhalb_toleranz(self):
        assert schnapp_achse(12.0, [10.0], [1.0], 5.0) is None

    def test_naechster_kandidat_gewinnt(self):
        # Sowohl 1 mm als auch 3 mm sind Referenzen: Position 11.2 liegt
        # näher an 11.0 (1 mm) als an 13.0 (3 mm)
        assert schnapp_achse(11.2, [10.0], [1.0, 3.0], 5.0) == 11.0

    def test_leere_referenzen(self):
        assert schnapp_achse(10.6, [10.0], [], 5.0) is None

    def test_nachbar_kanten_nur_zeilenspaltengleich(self):
        andere = [(20.0, 0.0, 10.0, 5.0),      # gleiche Zeile (x-Nachbar)
                  (0.0, 30.0, 10.0, 5.0)]      # gleiche Spalte (y-Nachbar)
        x_k, y_k = nachbar_kanten(0.0, 0.0, 10.0, 5.0, andere)
        assert x_k == [20.0, 30.0]             # Kanten des Zeilennachbarn
        assert y_k == [30.0, 35.0]             # Kanten des Spaltennachbarn


class TestHinweise:
    def test_abstand_wird_gemeldet(self):
        andere = [(20.0, 0.0, 10.0, 5.0)]      # 10 mm rechts
        hinweise = abstands_hinweise(0.0, 0.0, 10.0, 5.0, andere)
        assert len(hinweise) == 1
        h = hinweise[0]
        assert h.achse == "x" and h.abstand == 10.0
        assert (h.x0, h.x1) == (10.0, 20.0)

    def test_untere_grenze_und_maximum(self):
        andere = [(10.0, 0.0, 5.0, 5.0)]       # 0 mm – nicht anzeigen? doch (0 erlaubt)
        assert abstands_hinweise(0.0, 0.0, 10.0, 5.0, andere)[0].abstand == 0.0
        fern = [(60.0, 0.0, 5.0, 5.0)]         # 50 mm – zu weit
        assert abstands_hinweise(0.0, 0.0, 10.0, 5.0, fern) == []

    def test_vertikaler_abstand(self):
        andere = [(0.0, 8.0, 10.0, 5.0)]       # 3 mm darunter
        hinweise = abstands_hinweise(0.0, 0.0, 10.0, 5.0, andere)
        assert len(hinweise) == 1
        h = hinweise[0]
        assert h.achse == "y" and h.abstand == 3.0
        assert (h.y0, h.y1) == (5.0, 8.0)
