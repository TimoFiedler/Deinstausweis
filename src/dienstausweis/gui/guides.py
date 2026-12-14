"""Abstandshilfen (Canva-Stil) für den Layout-Editor.

Reine Rechenlogik ohne tkinter: Die im Layout vorhandenen Abstände
zwischen benachbarten Elementen dienen als Referenz – beim Verschieben
rastet ein Element auf diese Abstände ein, und die Abstände werden als
Hilfslinien mit Wert angezeigt (z. B. „1 mm“).
"""

from __future__ import annotations

from dataclasses import dataclass

TOLERANZ_MM = 0.7       # Einrast-Toleranz um eine Referenzposition
MAX_ANZEIGE_MM = 25.0   # Abstände bis zu dieser Größe werden angezeigt
RUND = 0.1              # mm – Rundung der Abstands-Werte

Rechteck = tuple[float, float, float, float]   # x, y, w, h in mm


@dataclass
class AbstandsHinweis:
    """Hilfslinie zwischen zwei Elementen mit Abstandswert (mm)."""
    x0: float
    y0: float
    x1: float
    y1: float
    abstand: float
    achse: str      # "x" (horizontal) | "y" (vertikal)


def _ueberlappt(a0: float, a1: float, b0: float, b1: float) -> bool:
    return a0 < b1 and b0 < a1


def referenz_abstaende(rechtecke: list[Rechteck]) -> tuple[list[float], list[float]]:
    """Vorhandene Abstände zwischen benachbarten Elementen.

    Zwei Elemente gelten als Nachbarn, wenn sie sich auf der jeweils
    anderen Achse überlappen (gleiche Zeile bzw. Spalte). Geliefert werden
    die vertikalen (y) und horizontalen (x) Lücken in mm.
    """
    x_ab: set[float] = set()
    y_ab: set[float] = set()
    for i, (x, y, w, h) in enumerate(rechtecke):
        for (x2, y2, w2, h2) in rechtecke[i + 1:]:
            if _ueberlappt(y, y + h, y2, y2 + h2):
                if x2 >= x + w:
                    x_ab.add(round(x2 - (x + w), 1))
                elif x >= x2 + w2:
                    x_ab.add(round(x - (x2 + w2), 1))
            if _ueberlappt(x, x + w, x2, x2 + w2):
                if y2 >= y + h:
                    y_ab.add(round(y2 - (y + h), 1))
                elif y >= y2 + h2:
                    y_ab.add(round(y - (y2 + h2), 1))
    return sorted(x_ab), sorted(y_ab)


def nachbar_kanten(x: float, y: float, w: float, h: float,
                   andere: list[Rechteck]) -> tuple[list[float], list[float]]:
    """Kanten der Nachbarelemente (x-Kanten der Zeilen-, y-Kanten der
    Spaltennachbarn) – nur solche Elemente sind für Abstände relevant."""
    x_kanten: list[float] = []
    y_kanten: list[float] = []
    for (x2, y2, w2, h2) in andere:
        if _ueberlappt(y, y + h, y2, y2 + h2):
            x_kanten += [x2, x2 + w2]
        if _ueberlappt(x, x + w, x2, x2 + w2):
            y_kanten += [y2, y2 + h2]
    return x_kanten, y_kanten


def schnapp_achse(ziel: float, kanten: list[float], abstaende: list[float],
                  dicke: float, toleranz: float = TOLERANZ_MM) -> float | None:
    """Position, auf die die Kante `ziel` einrastet – oder None.

    Gesucht werden Positionen, an denen der Abstand zu einer Nachbarkante
    einem Referenzabstand entspricht (Element links oder rechts der Kante).
    Rastet nichts ein, liefert die Funktion None.
    """
    best_delta = None
    for kante in kanten:
        for a in abstaende:
            for kandidat in (kante + a, kante - a - dicke):
                d = kandidat - ziel
                if abs(d) <= toleranz and (best_delta is None or abs(d) < abs(best_delta)):
                    best_delta = d
    return None if best_delta is None else ziel + best_delta


def abstands_hinweise(x: float, y: float, w: float, h: float,
                      andere: list[Rechteck],
                      max_abstand: float = MAX_ANZEIGE_MM) -> list[AbstandsHinweis]:
    """Abstände zu nahen Nachbarelementen als Hilfslinien (mm)."""
    hinweise: list[AbstandsHinweis] = []
    for (x2, y2, w2, h2) in andere:
        if _ueberlappt(y, y + h, y2, y2 + h2):
            mitte_y = (max(y, y2) + min(y + h, y2 + h2)) / 2
            if x2 >= x + w:
                abstand = x2 - (x + w)
                if 0 <= abstand <= max_abstand:
                    hinweise.append(AbstandsHinweis(
                        x + w, mitte_y, x2, mitte_y, round(abstand, 1), "x"))
            elif x >= x2 + w2:
                abstand = x - (x2 + w2)
                if 0 <= abstand <= max_abstand:
                    hinweise.append(AbstandsHinweis(
                        x2 + w2, mitte_y, x, mitte_y, round(abstand, 1), "x"))
        if _ueberlappt(x, x + w, x2, x2 + w2):
            mitte_x = (max(x, x2) + min(x + w, x2 + w2)) / 2
            if y2 >= y + h:
                abstand = y2 - (y + h)
                if 0 <= abstand <= max_abstand:
                    hinweise.append(AbstandsHinweis(
                        mitte_x, y + h, mitte_x, y2, round(abstand, 1), "y"))
            elif y >= y2 + h2:
                abstand = y - (y2 + h2)
                if 0 <= abstand <= max_abstand:
                    hinweise.append(AbstandsHinweis(
                        mitte_x, y2 + h2, mitte_x, y, round(abstand, 1), "y"))
    return hinweise
