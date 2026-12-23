"""Tests für die Berechtigungs-Zuordnung (Excel → Kreuze) und das Lesen der Werte."""

from __future__ import annotations

import json
from pathlib import Path

from dienstausweis.excel_parser import parse_workbook, wende_berechtigungen_an
from dienstausweis.models import CardLayout, Person
from dienstausweis.rendering import render_side

REPO = Path(__file__).resolve().parents[1]


class TestWerteLesen:
    def test_standard_werte(self, settings, write_xlsx, tmp_path):
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a", "Presse"],
            ["A", "B", 1, 0],
            ["C", "D", "x", "wahr"],
            ["E", "F", 0, "falsch"],
        ]})
        sheet = parse_workbook(pfad, settings).sheets[0]
        # ohne Zuordnung: Standard-FLEX-Erkennung (1/wahr/x …) füllt flex_items
        assert sheet.persons[0].flex_items == ["EBO64a"]
        assert sheet.persons[1].flex_items == ["EBO64a", "Presse"]
        assert sheet.persons[2].flex_items == []
        assert "EBO64a" in sheet.persons[0].extras
        assert sheet.persons[0].extras["EBO64a"] == "1"

    def test_kreuze_folgen_0_1_ohne_zuordnung(self, settings, write_xlsx, tmp_path):
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a"],
            ["A", "B", 1],
            ["C", "D", 0],
        ]})
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        lay = CardLayout.from_dict(daten)
        for e in lay.back_elements:
            if e.type == "kreuz":
                e.field = "extras.EBO64a"
                e.extra.pop("schluessel", None)
        sheet = parse_workbook(pfad, settings).sheets[0]
        img_a = render_side(lay, "back", sheet.persons[0], None, dpi=150)
        img_b = render_side(lay, "back", sheet.persons[1], None, dpi=150)
        assert img_a.tobytes() != img_b.tobytes()


class TestZuordnungstabelle:
    def test_spalte_wird_zugeordnet(self, settings, write_xlsx, tmp_path):
        settings.berechtigungen.append({
            "name": "Eisenbahnbediensteter gem. § 64a EBO",
            "spalte": "EBO64a",
            "gesetzt": "1, x, ja",
            "nicht_gesetzt": "nein",
        })
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO64a", "Presse"],
            ["A", "B", "x", ""],
            ["C", "D", "nein", "1"],
            ["E", "F", 0, 0],
        ]})
        sheet = parse_workbook(pfad, settings).sheets[0]
        a, b, c = sheet.persons
        assert "Eisenbahnbediensteter gem. § 64a EBO" in a.flex_items
        assert "Eisenbahnbediensteter gem. § 64a EBO" not in b.flex_items
        assert "Eisenbahnbediensteter gem. § 64a EBO" not in c.flex_items
        assert a.berechtigungen["Eisenbahnbediensteter gem. § 64a EBO"] is True
        assert b.berechtigungen["Eisenbahnbediensteter gem. § 64a EBO"] is False
        assert c.berechtigungen["Eisenbahnbediensteter gem. § 64a EBO"] is False
        # Kompatibilitätsspiegel für ältere Layouts (extras.<Name> = 1/0)
        assert a.extras["Eisenbahnbediensteter gem. § 64a EBO"] == "1"
        assert b.extras["Eisenbahnbediensteter gem. § 64a EBO"] == "0"

    def test_nicht_gesetzt_hat_vorrang(self, settings):
        p = Person(nachname="A", vorname="B")
        p.extras["X"] = "1"
        wende_berechtigungen_an(p, [{
            "name": "Test", "spalte": "X",
            "gesetzt": "1", "nicht_gesetzt": "1",
        }])
        assert "Test" not in p.flex_items

    def test_spalte_gross_klein_egal(self, settings):
        p = Person(nachname="A", vorname="B")
        p.extras["EVU Notdienst"] = "JA"
        wende_berechtigungen_an(p, [{
            "name": "Notdienst", "spalte": "evu notdienst", "gesetzt": "", "nicht_gesetzt": "",
        }])
        assert "Notdienst" in p.flex_items   # 'ja' als Standard-Wahrheitswert

    def test_leere_spalte_nicht_gesetzt(self, settings):
        p = Person(nachname="A", vorname="B")
        wende_berechtigungen_an(p, [{
            "name": "Fehlt", "spalte": "GibtsNicht", "gesetzt": "", "nicht_gesetzt": "",
        }])
        assert "Fehlt" not in p.flex_items
        assert p.extras["Fehlt"] == "0"

    def test_kreuz_folgt_zuordnung(self, settings, write_xlsx, tmp_path):
        """End-to-End: Zuordnung → flex_items → Kreuz auf der Rückseite."""
        settings.berechtigungen.append({
            "name": "Eisenbahnbediensteter gem. § 64a EBO",
            "spalte": "EBO Spalte",
            "gesetzt": "1",
            "nicht_gesetzt": "",
        })
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Name", "Vorname", "EBO Spalte"],
            ["A", "B", 1],
            ["C", "D", 0],
        ]})
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        lay = CardLayout.from_dict(daten)
        sheet = parse_workbook(pfad, settings).sheets[0]
        permission_name = "Eisenbahnbediensteter gem. § 64a EBO"
        kreuz = next(
            e for e in lay.back_elements
            if e.type == "kreuz" and (
                e.field == f"berechtigungen.{permission_name}"
                or e.extra.get("schluessel") == permission_name
            )
        )
        from dienstausweis.rendering import _kreuz_gesetzt
        assert _kreuz_gesetzt(kreuz, sheet.persons[0]) is True
        assert _kreuz_gesetzt(kreuz, sheet.persons[1]) is False

    def test_einstellungen_rundlauf(self, settings, tmp_path):
        settings.berechtigungen.append({"name": "A", "spalte": "B",
                                        "gesetzt": "1", "nicht_gesetzt": "0"})
        settings.save()
        from dienstausweis.settings import AppSettings
        wieder = AppSettings(settings.path)
        assert wieder.berechtigungen[0]["name"] == "A"
        assert wieder.berechtigungen[0]["spalte"] == "B"

    def test_berechtigung_darf_aus_personenfeld_kommen(self, settings, write_xlsx, tmp_path):
        settings.berechtigungen.append({
            "name": "Interner Zugriff",
            "spalte": "Nachname",
            "gesetzt": "Müller",
            "nicht_gesetzt": "",
        })
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Nachname", "Vorname", "Dienst"],
            ["Müller", "Anna", 0],
            ["Schmidt", "Tobias", 1],
        ]})
        a, b = parse_workbook(pfad, settings).sheets[0].persons
        assert a.berechtigungen["Interner Zugriff"] is True
        assert b.berechtigungen["Interner Zugriff"] is False

    def test_nicht_gesetzt_entfernt_alten_listenwert(self):
        person = Person(nachname="A", vorname="B", flex_items=["Zugriff"])
        person.extras["X"] = "0"
        wende_berechtigungen_an(person, [{
            "name": "Zugriff", "spalte": "X", "gesetzt": "1", "nicht_gesetzt": "",
        }])
        assert person.berechtigungen["Zugriff"] is False
        assert "Zugriff" not in person.flex_items

    def test_gespeicherte_zuordnung_wird_beim_neuen_import_angewendet(
        self, settings, write_xlsx, tmp_path
    ):
        settings.berechtigungen.append({
            "name": "Rollenzugang",
            "spalte": "Zugang",
            "gesetzt": "aktiv",
            "nicht_gesetzt": "gesperrt",
        })
        settings.save()

        from dienstausweis.settings import AppSettings

        geladene_einstellungen = AppSettings(settings.path)
        pfad = write_xlsx(tmp_path / "personen.xlsx", {"FLEX": [
            ["Name", "Vorname", "Zugang"],
            ["Muster", "Erika", "aktiv"],
            ["Beispiel", "Max", "gesperrt"],
        ]})
        personen = parse_workbook(pfad, geladene_einstellungen).sheets[0].persons

        assert personen[0].berechtigungen["Rollenzugang"] is True
        assert personen[1].berechtigungen["Rollenzugang"] is False


class TestWertIstGesetzt:
    def test_nicht_liste_hat_vorrang(self):
        from dienstausweis.excel_parser import wert_ist_gesetzt
        eintrag = {"gesetzt": "ja, 1", "nicht_gesetzt": "nein, ja"}
        assert wert_ist_gesetzt("ja", eintrag) is False
        assert wert_ist_gesetzt("1", eintrag) is True

    def test_gesetzt_liste_und_standard(self):
        from dienstausweis.excel_parser import wert_ist_gesetzt
        assert wert_ist_gesetzt("x", {"gesetzt": "x", "nicht_gesetzt": ""}) is True
        assert wert_ist_gesetzt("1", {"gesetzt": "x", "nicht_gesetzt": ""}) is False
        # ohne Listen greift die Standard-Wertemenge
        assert wert_ist_gesetzt("1", {"gesetzt": "", "nicht_gesetzt": ""}) is True
        assert wert_ist_gesetzt("", {"gesetzt": "", "nicht_gesetzt": ""}) is False

    def test_gross_klein_egal(self):
        from dienstausweis.excel_parser import wert_ist_gesetzt
        assert wert_ist_gesetzt("JA", {"gesetzt": "ja", "nicht_gesetzt": ""}) is True
        assert wert_ist_gesetzt("Nein", {"gesetzt": "", "nicht_gesetzt": "NEIN"}) is False


class TestSpalteIndex:
    def test_tolerante_suche(self):
        from dienstausweis.excel_parser import spalte_index
        kopf = ["Nachname", "EBO 64a", "Presse"]
        assert spalte_index(kopf, "EBO 64a") == 1
        assert spalte_index(kopf, "ebo 64a") == 1
        assert spalte_index(kopf, "EBO64a") == 1     # normalisiert gleich
        assert spalte_index(kopf, "fehlt") is None
        assert spalte_index(kopf, "") is None


class TestVorschau:
    def test_lesen_und_werte(self, write_xlsx, tmp_path):
        from dienstausweis.excel_parser import lese_vorschau, spaltenwerte, wert_ist_gesetzt
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Nachname", "Vorname", "EBO64a", "Presse"],
            ["A", "B", 1, "ja"],
            ["C", "D", 0, "ja"],
            ["E", "F", "x", "nein"],
        ]})
        blaetter = lese_vorschau(pfad)
        assert len(blaetter) == 1
        name, kopf, zeilen = blaetter[0]
        assert name == "FLEX"
        assert kopf[:2] == ["Nachname", "Vorname"]
        assert len(zeilen) == 3
        werte = dict(spaltenwerte(zeilen, 3))
        assert werte["ja"] == 2 and werte["nein"] == 1
        eintrag = {"name": "Presse", "spalte": "Presse",
                   "gesetzt": "ja", "nicht_gesetzt": "nein"}
        assert wert_ist_gesetzt(zeilen[0][3], eintrag) is True
        assert wert_ist_gesetzt(zeilen[2][3], eintrag) is False

    def test_kreuz_schluessel_normalisiert(self, settings, write_xlsx, tmp_path):
        from dienstausweis.rendering import _kreuz_gesetzt
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            ["Nachname", "Vorname", "Berechtigung"],
            ["A", "B", 1],
        ]})
        sheet = parse_workbook(pfad, settings).sheets[0]
        person = sheet.persons[0]
        person.flex_items = ["Berechtigung zum Aufenthalt im Führraum"]
        from dienstausweis.models import LayoutElement
        kreuz = LayoutElement(
            type="kreuz", x_mm=5, y_mm=5, w_mm=3, h_mm=3,
            field="flex_items",
            extra={"schluessel": "Berechtigung zum Aufenthalt im Fuehrraum"})
        assert _kreuz_gesetzt(kreuz, person) is True


class TestSchluesselVorschlag:
    def _back(self):
        daten = json.loads(
            (REPO / "examples" / "layout_vlexx.json").read_text(encoding="utf-8"))
        return CardLayout.from_dict(daten).back_elements

    def test_naechster_label_text(self):
        from dienstausweis.excel_parser import norm_key
        from dienstausweis.rendering import schluessel_vorschlag
        back = self._back()
        kreuze = [e for e in back if e.type == "kreuz"]
        labels = [e for e in back if e.type == "text"]
        assert len(kreuze) == 6
        for k in kreuze:
            vorschlag = schluessel_vorschlag(back, k)
            soll = min((e for e in labels if e.x_mm > k.x_mm),
                       key=lambda e: abs(e.y_mm - k.y_mm))
            assert norm_key(vorschlag) == norm_key(soll.text), (k.y_mm, vorschlag)
        # Anker: erstes und letztes Kästchen
        erstes = min(kreuze, key=lambda e: e.y_mm)
        letztes = max(kreuze, key=lambda e: e.y_mm)
        assert norm_key(schluessel_vorschlag(back, erstes)) == \
            norm_key("Eisenbahnbediensteter gem. § 64a EBO")
        assert norm_key(schluessel_vorschlag(back, letztes)) == norm_key("Presse")

    def test_tabellenname_hat_vorrang(self):
        from dienstausweis.rendering import schluessel_vorschlag
        back = self._back()
        erstes = min((e for e in back if e.type == "kreuz"), key=lambda e: e.y_mm)
        namen = ["Eisenbahnbediensteter gem § 64a EBO"]  # abweichende Schreibweise
        assert schluessel_vorschlag(back, erstes, namen) == namen[0]

    def test_ohne_text_naechster_freier_name(self):
        from dienstausweis.models import LayoutElement
        from dienstausweis.rendering import schluessel_vorschlag
        back = self._back()
        frei = LayoutElement(type="kreuz", x_mm=80.0, y_mm=50.0, w_mm=3.0, h_mm=3.0)
        # "Presse" ist durch das letzte Kästchen belegt → der nächste freie Name
        assert schluessel_vorschlag(back + [frei], frei, ["Presse", "Notdienst"]) \
            == "Notdienst"
        assert schluessel_vorschlag([frei], frei, ["Presse"]) == "Presse"
        assert schluessel_vorschlag([frei], frei) == ""

    def test_komplette_kopplung_tabelle_zu_kreuz(self):
        from dienstausweis.excel_parser import wende_berechtigungen_an
        from dienstausweis.rendering import _kreuz_gesetzt, schluessel_vorschlag
        back = self._back()
        kreuze = sorted((e for e in back if e.type == "kreuz"), key=lambda e: e.y_mm)
        # So wie der Konfigurator es anlegt: Name aus der Tabelle = Schlüssel
        name = schluessel_vorschlag(back, kreuze[0],
                                    ["Eisenbahnbediensteter gem. § 64a EBO"])
        person = Person(nachname="A", vorname="B", sheet="FLEX", row=2)
        person.extras = {"EBO64a": "1"}
        wende_berechtigungen_an(
            person,
            [{"name": name, "spalte": "EBO64a", "gesetzt": "1", "nicht_gesetzt": ""}])
        assert name in person.flex_items
        assert _kreuz_gesetzt(kreuze[0], person) is True
        assert _kreuz_gesetzt(kreuze[-1], person) is False  # „Presse“ nicht gesetzt


class TestGleichnamigeSpalten:
    """Mehrere Spalten „ja“ nebeneinander: jede muss einzeln zuordenbar sein."""

    KOPF = ["Name", "Vorname", "Berechtigung", "ja", "Berechtigung", "ja", "Berechtigung", "ja"]

    def test_kopfzeile_wird_eindeutig(self):
        from dienstausweis.excel_parser import eindeutige_kopfzeile

        assert eindeutige_kopfzeile(self.KOPF) == [
            "Name", "Vorname", "Berechtigung", "ja", "Berechtigung (2)", "ja (2)",
            "Berechtigung (3)", "ja (3)"]
        # bereits vergebene Namen werden nicht doppelt belegt
        assert eindeutige_kopfzeile(["ja", "ja", "ja (2)"]) == ["ja", "ja (3)", "ja (2)"]

    def test_jede_ja_spalte_einzeln_zuordenbar(self, settings, write_xlsx, tmp_path):
        pfad = write_xlsx(tmp_path / "p.xlsx", {"FLEX": [
            self.KOPF,
            ["A", "B", "EBO", 1, "Zug", 0, "Notdienst", 1],
            ["C", "D", "EBO", 0, "Zug", 1, "Notdienst", 0],
        ]})
        settings.data["berechtigungen"] = [
            {"name": "EBO", "spalte": "ja", "gesetzt": "", "nicht_gesetzt": ""},
            {"name": "Zug", "spalte": "ja (2)", "gesetzt": "", "nicht_gesetzt": ""},
            {"name": "Notdienst", "spalte": "ja (3)", "gesetzt": "", "nicht_gesetzt": ""},
        ]
        sheet = parse_workbook(pfad, settings).sheets[0]
        assert sheet.persons[0].berechtigungen == {"EBO": True, "Zug": False, "Notdienst": True}
        assert sheet.persons[1].berechtigungen == {"EBO": False, "Zug": True, "Notdienst": False}
        assert not any("fehlt" in w for w in sheet.warnings)


class TestBerechtigungsliste:
    """Feld ``berechtigungen_liste``: nur Zutreffendes, lückenlos, von oben."""

    MAPPING = [
        {"name": "A", "spalte": "a", "anzeige": "AAA"},
        {"name": "B", "spalte": "b", "anzeige": "BBB"},
        {"name": "C", "spalte": "c"},                       # ohne Anzeigetext -> Name
    ]

    def _person(self, a, b, c) -> Person:
        person = Person(nachname="X", vorname="Y", extras={"a": a, "b": b, "c": c})
        wende_berechtigungen_an(person, self.MAPPING)
        return person

    def test_nur_zutreffende_in_tabellenreihenfolge(self):
        assert self._person("1", "0", "1").berechtigungen_liste == ["AAA", "C"]
        assert self._person("0", "0", "0").berechtigungen_liste == []
        assert self._person("1", "1", "1").field_value("berechtigungen_liste") == "AAA\nBBB\nC"

    def test_erneutes_anwenden_haengt_nicht_an(self):
        person = self._person("1", "1", "0")
        wende_berechtigungen_an(person, self.MAPPING)
        assert person.berechtigungen_liste == ["AAA", "BBB"]

    @staticmethod
    def _tinte(person):
        """Rendert ein Layout mit Berechtigungsliste und liefert die Tinten-Box (mm-unabhängig)."""
        from PIL import Image, ImageChops

        from dienstausweis.models import LayoutElement

        layout = CardLayout()
        layout.back_elements[:] = [LayoutElement(
            type="field", field="berechtigungen_liste", x_mm=5, y_mm=5, w_mm=60, h_mm=30,
            wrap=True, valign="top", font_size_pt=9.0, color="#000000")]
        bild = render_side(layout, "back", person, None, dpi=200).convert("RGB")
        leer = Image.new("RGB", bild.size, bild.getpixel((0, 0)))
        return ImageChops.difference(bild, leer).getbbox()

    def test_zutreffende_ruecken_nach_oben(self):
        nur_c = self._person("0", "0", "1")      # „C“ wäre als 3. Zeile ganz unten
        nur_a = self._person("1", "0", "0")
        box_c, box_a = self._tinte(nur_c), self._tinte(nur_a)
        assert box_c is not None and box_a is not None
        assert abs(box_c[1] - box_a[1]) <= 2      # beide beginnen oben, keine Lücke

    def test_zwei_zeilen_untereinander_und_leer_ausgeblendet(self):
        eine, zwei = self._tinte(self._person("1", "0", "0")), self._tinte(self._person("1", "1", "0"))
        assert zwei[3] > eine[3]                  # zweite Zeile erscheint darunter
        assert self._tinte(self._person("0", "0", "0")) is None   # nichts zutreffend: leer
