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
        e.extra.update({"schluessel": "Presse", "marke": "haken", "checked": True})
        wieder = LayoutElement.from_dict(e.to_dict())
        assert wieder.type == "kreuz"
        assert wieder.extra["schluessel"] == "Presse"
        assert wieder.extra["marke"] == "haken"
        assert wieder.extra["checked"] is True
        # Migration akzeptiert den Typ
        daten, hinweise = migrate_dict(lay.to_dict(), "layout")
        assert not hinweise
        assert any(el["type"] == "kreuz" for el in daten["back"]["elements"])


class TestZeilenumbruch:
    def test_ueberlauf_ueberlappt_nicht(self):
        """Umgrochener Text bleibt in seinem Element und überlappt nichts."""
        lay = CardLayout(name="U")
        oben = LayoutElement(type="field", x_mm=5, y_mm=5, w_mm=40, h_mm=5,
                             field="extras.Tätigkeit")
        lay.front_elements.append(oben)
        p = Person(nachname="Lang", vorname="Erika")
        p.extras["Tätigkeit"] = "Sachbaerbeiterin Erlösmanagement"
        img = render_side(lay, "front", p, None, dpi=72)
        # Unterhalb der Box (y > 5mm) darf nichts gezeichnet sein
        f = 72 / 25.4
        px = img.load()
        y_start = int(10.0 * f) + 1
        for yy in range(y_start, min(y_start + 20, img.height)):
            for xx in range(int(5 * f), int(45 * f)):
                assert not _dunkel(px[xx, yy]), f"Überlauf bei y={yy}"

    def test_nachbarelement_unberuehrt(self):
        """Ein langer Wert übermalt das Element darunter nicht."""
        def layout_mit(langer_wert: bool) -> Image.Image:
            lay = CardLayout(name="N")
            lay.front_elements.append(LayoutElement(
                type="field", x_mm=5, y_mm=5, w_mm=40, h_mm=5,
                field="extras.Tätigkeit"))
            lay.front_elements.append(LayoutElement(
                type="text", x_mm=5, y_mm=11, w_mm=40, h_mm=5,
                text="FIXTEXT DARUNTER"))
            p = Person(nachname="A", vorname="B")
            if langer_wert:
                p.extras["Tätigkeit"] = "Sehr langer Tätigkeits-" * 4
            return render_side(lay, "front", p, None, dpi=72)

        mit = layout_mit(True)
        ohne = layout_mit(False)
        f = 72 / 25.4
        y0, y1 = int(11 * f), int(16 * f)
        bereich_mit = mit.crop((int(5 * f), y0, int(45 * f), y1))
        bereich_ohne = ohne.crop((int(5 * f), y0, int(45 * f), y1))
        assert bereich_mit.convert("RGB").tobytes() == \
            bereich_ohne.convert("RGB").tobytes()

    def test_autofit_verkleinert_bei_ueberlauf(self):
        lay = CardLayout(name="A")
        lay.front_elements.append(LayoutElement(
            type="text", x_mm=5, y_mm=5, w_mm=20, h_mm=5,
            text="Ein ungewöhnlich langer Text der sicher nicht in eine "
                 "kleine Zeile passt", wrap=True))
        img = render_side(lay, "front", None, None, dpi=72)
        f = 72 / 25.4
        px = img.load()
        y_start = int(10.0 * f) + 1
        for yy in range(y_start, min(y_start + 15, img.height)):
            for xx in range(int(5 * f), int(25 * f)):
                assert not _dunkel(px[xx, yy]), f"Überlauf bei y={yy}"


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

    def test_front_langer_wert_ueberlappt_personalnummer_nicht(self):
        lay = self._layout()

        def renderen(taetigkeit: str) -> Image.Image:
            p = self._person([], taetigkeit=taetigkeit)
            p.personalnummer = "844169"
            return render_side(lay, "front", p, None, dpi=150)

        lang = renderen("Sachbaerbeiterin Erlösmanagement")
        kurz = renderen("Kurz")
        f = 150 / 25.4
        # Zeile der Personal-Nr. (ab y=42mm): bei langem Wert (Umbruch)
        # darf sie nicht verändert werden – der Wert bleibt oberhalb.
        bereich_lang = lang.crop((int(53 * f), int(42 * f), int(75 * f), int(47 * f)))
        bereich_kurz = kurz.crop((int(53 * f), int(42 * f), int(75 * f), int(47 * f)))
        assert bereich_lang.convert("RGB").tobytes() == \
            bereich_kurz.convert("RGB").tobytes()
        # '844169' erscheint (dunkle Pixel in der Zeile)
        px = bereich_kurz.convert("L")
        assert px.getextrema()[0] < 128
