"""Tests für das Kreuz-Element (Berechtigungs-Kästchen) und den Zeilenumbruch."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from dienstausweis.models import CardLayout, LayoutElement, Person, migrate_dict
from dienstausweis.rendering import render_side

REPO = Path(__file__).resolve().parents[1]


def _dunkel(px) -> bool:
    return sum(px) < 450


def _innen_dunkel(img: Image.Image, e: LayoutElement, dpi: int = 72,
                  rand: int = 3) -> int:
    """Dunkle Pixel innerhalb des Elements (ohne Rahmen)."""
    f = dpi / 25.4
    x0, y0 = int(e.x_mm * f), int(e.y_mm * f)
    x1, y1 = int((e.x_mm + e.w_mm) * f), int((e.y_mm + e.h_mm) * f)
    px = img.load()
    n = 0
    for yy in range(min(y0 + rand, y1), max(y1 - rand, y0 + rand)):
        for xx in range(min(x0 + rand, x1), max(x1 - rand, x0 + rand)):
            if _dunkel(px[xx, yy]):
                n += 1
    return n


class TestKreuzZustand:
    def _element(self, **kw) -> LayoutElement:
        daten: dict = {"type": "kreuz", "x_mm": 10, "y_mm": 10,
                       "w_mm": 3, "h_mm": 3, "field": ""}
        daten.update(kw)
        return LayoutElement(**daten)

    def test_statisch(self):
        aus = self._element()
        an = self._element()
        an.extra["checked"] = True
        assert an.extra.get("checked") is True
        assert not aus.extra.get("checked")

    def test_extras_binding(self):
        e = self._element(field="extras.EVU")
        p = Person(nachname="A", vorname="B")
        assert not _kreuz(e, p)            # Spalte fehlt -> leer
        p.extras["EVU"] = "0"
        assert not _kreuz(e, p)
        p.extras["EVU"] = "1"
        assert _kreuz(e, p)
        p.extras["EVU"] = "WAHR"
        assert _kreuz(e, p)

    def test_settings_berechtigung_ist_eindeutiges_kreuzfeld(self):
        e = self._element(field="berechtigungen.Presse")
        p = Person(nachname="A", vorname="B", berechtigungen={"Presse": True})
        assert _kreuz(e, p)
        p.berechtigungen["Presse"] = False
        p.flex_items.append("Presse")  # explizites Nein hat Vorrang vor dem Legacy-Spiegel
        assert not _kreuz(e, p)
        p.berechtigungen.clear()
        assert _kreuz(e, p)  # alte Profile können weiter über flex_items auflösen

    def test_flex_items_mitgliedschaft(self):
        e = self._element(field="flex_items", text="Presse")
        e.extra["schluessel"] = "Presse"
        p = Person(nachname="A", vorname="B")
        assert not _kreuz(e, p)
        p.flex_items = ["Eisenbahnbediensteter gem. § 64a EBO"]
        assert not _kreuz(e, p)
        p.flex_items.append("presse")     # Groß/Kleinschreibung egal
        assert _kreuz(e, p)

    def test_schluessel_fallback_text_und_extras(self):
        p = Person(nachname="A", vorname="B")
        e = self._element(field="flex_items", text="Service")
        # ohne expliziten Schlüssel gilt der Text
        p.flex_items = ["Service"]
        assert _kreuz(e, p)
        # Ersatz: gleichnamige Extras-Spalte (z. B. 0/1-Spalte)
        e2 = self._element(field="flex_items", text="EVU-Notdienst")
        p2 = Person(nachname="C", vorname="D")
        p2.extras["EVU-Notdienst"] = "1"
        assert _kreuz(e2, p2)

    def test_ohne_feld_statisch_und_ohne_person(self):
        e = self._element(field="extras.X")
        assert not _kreuz(e, None)         # dynamisch ohne Daten: leer
        s = self._element()
        s.extra["checked"] = "1"
        assert _kreuz(s, None)             # statisch auch ohne Person gesetzt


def _kreuz(e: LayoutElement, p: Person | None) -> bool:
    from dienstausweis.rendering import _kreuz_gesetzt
    return _kreuz_gesetzt(e, p)


class TestKreuzRendering:
    def _layout(self, **kw) -> tuple[CardLayout, LayoutElement]:
        lay = CardLayout(name="K")
        e = LayoutElement(type="kreuz", x_mm=10, y_mm=10, w_mm=3, h_mm=3,
                          field="", border_color="#333333", border_width_mm=0.3)
        for k, v in kw.items():
            setattr(e, k, v)
        lay.back_elements.append(e)
        return lay, e

    def test_marke_sichtbar_nur_wenn_gesetzt(self):
        lay, e = self._layout(field="")
        leer = render_side(lay, "back", None, None, dpi=300)
        e.extra["checked"] = True
        voll = render_side(lay, "back", None, None, dpi=300)
        assert _innen_dunkel(leer, e, dpi=300, rand=6) == 0
        assert _innen_dunkel(voll, e, dpi=300, rand=6) > 10

    def test_marke_haken_und_punkt(self):
        lay, e = self._layout(field="")
        e.extra["checked"] = True
        for marke in ("haken", "punkt"):
            e.extra["marke"] = marke
            img = render_side(lay, "back", None, None, dpi=300)
            assert _innen_dunkel(img, e, dpi=300, rand=6) > 5, marke

    def test_farbe_konfigurierbar(self):
        lay, e = self._layout(field="", color="#CC0000", border_color="#0000CC")
        e.extra["checked"] = True
        img = render_side(lay, "back", None, None, dpi=300)
        px = img.load()
        rot = blau = 0
        f = 300 / 25.4
        for yy in range(int(10 * f), int(13 * f)):
            for xx in range(int(10 * f), int(13 * f)):
                r, g, b = px[xx, yy][:3]
                if r > 150 and g < 100 and b < 100:
                    rot += 1
                if b > 150 and r < 100:
                    blau += 1
        assert rot > 0 and blau > 0

    def test_schema_rundlauf(self):
        lay, e = self._layout()
        e.field = "berechtigungen.Presse"
        e.extra.update({"marke": "haken"})
        wieder = LayoutElement.from_dict(e.to_dict())
        assert wieder.type == "kreuz"
        assert wieder.field == "berechtigungen.Presse"
        assert wieder.extra["marke"] == "haken"
        # Migration akzeptiert den Typ
        daten, hinweise = migrate_dict(lay.to_dict(), "layout")
        assert not hinweise
        assert any(el["type"] == "kreuz" for el in daten["back"]["elements"])


class TestZeilenumbruch:
    """Bei Umbruch rückt der Inhalt nach unten – die Schrift wird nie kleiner."""

    def _layout(self, wert: str) -> tuple[CardLayout, Person]:
        lay = CardLayout(name="U")
        lay.front_elements.append(LayoutElement(
            type="field", x_mm=5, y_mm=5, w_mm=40, h_mm=5,
            field="extras.Tätigkeit"))
        lay.front_elements.append(LayoutElement(
            type="text", x_mm=5, y_mm=11, w_mm=40, h_mm=5,
            text="FIXTEXT DARUNTER", color="#CC0000"))
        p = Person(nachname="Lang", vorname="Erika")
        p.extras["Tätigkeit"] = wert
        return lay, p

    def _rot_oben(self, img: Image.Image, dpi: int = 72) -> int:
        """Oberste Pixelreihe des roten Nachbarelements."""
        px = img.load()
        for yy in range(img.height):
            for xx in range(img.width):
                r, g, b = px[xx, yy]
                if r > 150 and g < 100 and b < 100:
                    return yy
        return -1

    def _schriftzeilen_hoehe(self, img: Image.Image, x_mm: float, b_mm: float,
                             y_mm: float, s_mm: float, dpi: int = 72):
        """Höhen der dunklen Zeilen-Läufe im Bereich (eine Lauf = eine Zeile)."""
        f = dpi / 25.4
        px = img.load()
        laeufe, lauf = [], 0
        for yy in range(int(y_mm * f), int(s_mm * f)):
            dunkel = any(
                _dunkel(px[xx, yy])
                for xx in range(int(x_mm * f), int(b_mm * f)))
            if dunkel:
                lauf += 1
            elif lauf:
                laeufe.append(lauf)
                lauf = 0
        if lauf:
            laeufe.append(lauf)
        return laeufe

    def test_inhalt_rueckt_nach_unten(self):
        """Langer Wert: Nachbarelement rückt nach unten statt kleiner zu werden."""
        lay_k, p_k = self._layout("Kurz")
        lay_l, p_l = self._layout("Sachbaerbeiterin Erlösmanagement")
        img_k = render_side(lay_k, "front", p_k, None, dpi=72)
        img_l = render_side(lay_l, "front", p_l, None, dpi=72)
        oben_k = self._rot_oben(img_k)
        oben_l = self._rot_oben(img_l)
        assert oben_k > 0 and oben_l > 0
        assert oben_l > oben_k + 3, "Nachbar wurde nicht nach unten geschoben"

    def test_keine_verkleinerung(self):
        """Der umgebrochene Text behält seine Schriftgröße."""
        def renderen(wert: str, breite: float) -> Image.Image:
            lay = CardLayout(name="S")
            lay.front_elements.append(LayoutElement(
                type="field", x_mm=5, y_mm=5, w_mm=breite, h_mm=25,
                field="extras.Tätigkeit"))
            p = Person(nachname="A", vorname="B")
            p.extras["Tätigkeit"] = wert
            return render_side(lay, "front", p, None, dpi=72)

        einzel = self._schriftzeilen_hoehe(
            renderen("MMMM", 40.0), 5, 45, 5, 30)
        umbrochen = self._schriftzeilen_hoehe(
            renderen("MMM MMMM", 15.0), 5, 20, 5, 30)
        assert len(einzel) == 1 and len(umbrochen) == 2
        assert umbrochen[0] == einzel[0] and umbrochen[1] == einzel[0], \
            "Schrift wurde beim Umbruch verkleinert"

    def test_reihe_gemeinsamer_versatz(self):
        """Laufen in einer Zeile mehrere Elemente über, zählt der größte
        Bedarf einmal (max) – nicht die Summe."""
        def renderen(label: str, wert: str) -> Image.Image:
            lay = CardLayout(name="R")
            lay.front_elements.append(LayoutElement(
                type="text", x_mm=5, y_mm=5, w_mm=15, h_mm=5, text=label))
            lay.front_elements.append(LayoutElement(
                type="field", x_mm=25, y_mm=5, w_mm=15, h_mm=5,
                field="extras.Tätigkeit"))
            lay.front_elements.append(LayoutElement(
                type="text", x_mm=5, y_mm=12, w_mm=30, h_mm=5,
                text="DARUNTER", color="#CC0000"))
            p = Person(nachname="A", vorname="B")
            p.extras["Tätigkeit"] = wert
            return render_side(lay, "front", p, None, dpi=72)

        lang = "WWWW WWWW WWWW"
        basis = self._rot_oben(renderen("X", "Y"))
        mit_label = self._rot_oben(renderen(lang, "Y"))
        mit_wert = self._rot_oben(renderen("X", lang))
        mit_beidem = self._rot_oben(renderen(lang, lang))
        s_label = mit_label - basis
        s_wert = mit_wert - basis
        s_beide = mit_beidem - basis
        assert s_label > 2 and s_wert > 2
        assert abs(s_beide - max(s_label, s_wert)) <= 1, \
            f"Versatz {s_beide} statt max({s_label}, {s_wert})"


class TestVlexxE2E:
    def _layout(self) -> CardLayout:
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        return CardLayout.from_dict(daten)

    def _person(self, flex_items: list[str], taetigkeit: str = "") -> Person:
        p = Person(nachname="Test", vorname="Erika", sheet="FLEX", row=2)
        p.flex_items = list(flex_items)
        if taetigkeit:
            p.extras["Tätigkeit"] = taetigkeit
        return p

    def test_kreuze_folgen_den_berechtigungen(self):
        lay = self._layout()
        a = self._person(["Eisenbahnbediensteter gem. § 64a EBO", "Presse"])
        b = self._person(["EVU-Notdienst gem. Ril 423/BUVO-NE"])
        img_a = render_side(lay, "back", a, None, dpi=150)
        img_b = render_side(lay, "back", b, None, dpi=150)
        kreuze = [e for e in lay.back_elements if e.type == "kreuz"]
        assert len(kreuze) == 6
        zustaende = {
            e.text: (_innen_dunkel(img_a, e, dpi=150, rand=4),
                     _innen_dunkel(img_b, e, dpi=150, rand=4))
            for e in kreuze
        }
        # Person A: nur 'Eisenbahnbediensteter' und 'Presse' gesetzt
        assert zustaende["Eisenbahnbediensteter gem. § 64a EBO"][0] > 10
        assert zustaende["Presse"][0] > 10
        assert zustaende["Berechtigung zum Aufenthalt im Führraum"][0] < 5
        # Person B: nur 'EVU-Notdienst' gesetzt
        assert zustaende["EVU-Notdienst gem. Ril 423/BUVO-NE"][1] > 10
        assert zustaende["Eisenbahnbediensteter gem. § 64a EBO"][1] < 5

    def test_front_langer_wert_schiebt_personalnummer_nach_unten(self):
        """Der umgebrochene Tätigkeits-Wert schiebt die Personal-Nr.
        nach unten – beide bleiben lesbar, keine Überlappung."""
        lay = self._layout()
        for e in lay.front_elements:
            if e.type == "field" and e.field == "personalnummer":
                e.color = "#CC0000"   # '844169' wird so auffindbar
        p = self._person([], taetigkeit="Sachbaerbeiterin Erlösmanagement")
        p.personalnummer = "844169"
        img = render_side(lay, "front", p, None, dpi=150)
        f = 150 / 25.4
        px = img.load()
        schwarz_unten = -1
        rot_oben = -1
        for yy in range(int(37 * f), min(int(53 * f), img.height)):
            for xx in range(int(56 * f), min(int(96 * f), img.width)):  # Label aussparen
                r, g, b = px[xx, yy]
                if r > 150 and g < 140 and b < 140 and r > g + 50:
                    rot_oben = yy if rot_oben < 0 else rot_oben
                elif _dunkel((r, g, b)):
                    schwarz_unten = yy
        assert rot_oben > 0, "Personal-Nr. nicht sichtbar"
        assert schwarz_unten > 0, "Tätigkeits-Wert nicht sichtbar"
        assert rot_oben > schwarz_unten, \
            "Personal-Nr. wurde vom umgebrochenen Wert überlappt"
