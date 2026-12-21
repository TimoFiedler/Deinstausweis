"""Tests für Datenmodelle (Serialisierung, Kompatibilität, Defaults)."""

from __future__ import annotations

from dienstausweis.models import (
    CardLayout,
    GenerationResult,
    LayoutElement,
    Person,
    PersonRecord,
    PhotoResult,
    Profile,
)


class TestLayoutElement:
    def test_roundtrip(self):
        el = LayoutElement(type="text", text="Hallo", x_mm=1.5, bold=True, extra={"a": 1})
        el2 = LayoutElement.from_dict(el.to_dict())
        assert el2.to_dict() == el.to_dict()

    def test_unbekannte_typen_werden_zu_text(self):
        el = LayoutElement(type="was-auch-immer")
        assert el.type == "text"

    def test_default_id_wird_vergeben(self):
        assert LayoutElement().id.startswith("el-")

    def test_copy_ist_unabhaengig(self):
        el = LayoutElement(text="x")
        copy = el.copy()
        assert copy.id != el.id
        copy.text = "y"
        assert el.text == "x"

    def test_fehlende_schluessel_bekommen_defaults(self):
        el = LayoutElement.from_dict({"type": "rect", "x_mm": 3.0})
        assert el.x_mm == 3.0 and el.font_size_pt == 9.0


class TestCardLayout:
    def test_roundtrip(self):
        lay = CardLayout(name="Test")
        lay.front_elements.append(LayoutElement(type="rect"))
        lay.back_elements.append(LayoutElement(field="name"))
        lay2 = CardLayout.from_dict(lay.to_dict())
        assert lay2.name == "Test"
        assert len(lay2.front_elements) == 1
        assert lay2.back_elements[0].field == "name"

    def test_card_defaults_beim_laden(self):
        lay = CardLayout.from_dict({"name": "X", "card": {"width_mm": 100.0}})
        assert lay.card["width_mm"] == 100.0
        assert lay.card["height_mm"] == 53.98  # Default bleibt

    def test_elements_zugriff(self):
        lay = CardLayout()
        assert lay.elements("front") is lay.front_elements
        assert lay.elements("back") is lay.back_elements


class TestProfile:
    def test_active_layout_fallback(self):
        prof = Profile(name="P", active_layout_id="gibtsnicht")
        lay = prof.active_layout()
        assert lay.id == prof.active_layout_id

    def test_leeres_profil_bekommt_layout(self):
        prof = Profile.from_dict({"name": "P"})
        assert len(prof.layouts) == 1

    def test_roundtrip(self):
        prof = Profile(name="P", layouts=[CardLayout(name="L")])
        prof.active_layout_id = prof.layouts[0].id
        prof2 = Profile.from_dict(prof.to_dict())
        assert prof2.name == "P" and prof2.layouts[0].name == "L"


class TestPerson:
    def test_field_value(self):
        p = Person(nachname="Müller", vorname="Anna", zugehoerigkeit="Bereich",
                   personalnummer="P1", flex_items=["A", "B"], kuerzel=["KF"],
                   berechtigungen={"Presse": True, "Notdienst": False})
        assert p.display_name == "Müller Anna"
        assert p.field_value("name") == "Müller Anna"
        assert p.field_value("flex_items") == "A\nB"
        assert p.field_value("kuerzel") == "KF"
        assert p.field_value("berechtigungen.Presse") == "1"
        assert p.field_value("berechtigungen.notdienst") == "0"
        assert p.field_value("unbekannt") == ""


class TestResultModelle:
    def test_photo_result_default(self):
        r = PhotoResult()
        assert r.status == "missing" and r.image is None

    def test_zaehler(self):
        res = GenerationResult()
        res.records = [
            PersonRecord(person=Person(), photo=PhotoResult(status="ok")),
            PersonRecord(person=Person(), photo=PhotoResult(status="pruefen")),
            PersonRecord(person=Person(), photo=None),
        ]
        assert res.ok_count == 1
        assert res.pruefen_count == 1
        assert res.missing_count == 1
        assert res.records[2].photo_status == "missing"
