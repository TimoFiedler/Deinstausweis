"""Tests für profilbezogene Logos (jedes Profil sein eigenes Logo)."""

from __future__ import annotations

import json

from PIL import Image, ImageDraw

from dienstausweis.models import CardLayout, LayoutElement, Profile
from dienstausweis.pipeline import run_generation
from dienstausweis.profiles_io import (
    clear_profile_logo,
    create_default_profile,
    load_profile_logo,
    logo_path,
    set_profile_logo,
)
from dienstausweis.rendering import render_side


def _logo_bild(farbe: tuple[int, int, int], pfad) -> None:
    img = Image.new("RGB", (300, 100), farbe)
    ImageDraw.Draw(img).rectangle([10, 10, 290, 90], outline=(255, 255, 255), width=6)
    img.save(pfad)


class TestLogoSpeicherung:
    def test_setzen_und_loeschen(self, data_dir, tmp_path):
        prof = create_default_profile("LogoTest")
        quelle = tmp_path / "logo.jpg"
        _logo_bild((200, 30, 30), quelle)

        ziel = set_profile_logo(prof, quelle)
        assert ziel.is_file()
        assert logo_path(prof) == ziel
        assert load_profile_logo(prof) is not None

        clear_profile_logo(prof)
        assert prof.logo == ""
        assert logo_path(prof) is None
        assert load_profile_logo(prof) is None

    def test_json_rundlauf(self, data_dir, tmp_path):
        prof = create_default_profile("Rundlauf")
        _logo_bild((30, 30, 200), tmp_path / "l.png")
        set_profile_logo(prof, tmp_path / "l.png")
        daten = json.loads(json.dumps(prof.to_dict()))
        assert daten["logo"].startswith("logos/")
        wieder = Profile.from_dict(daten)
        assert wieder.logo == prof.logo
        assert load_profile_logo(wieder) is not None

    def test_alte_profile_ohne_logo(self):
        prof = Profile.from_dict({"id": "p", "name": "Alt", "layouts": []})
        assert prof.logo == ""
        assert load_profile_logo(prof) is None


class TestLogoRendering:
    def _layout_mit_logo(self, typ: str, src: str = "") -> CardLayout:
        lay = CardLayout(name="L")
        lay.front_elements.append(LayoutElement(
            type=typ, x_mm=5, y_mm=5, w_mm=30, h_mm=10, src=src))
        return lay

    def test_logo_element_wird_gezeichnet(self):
        lay = self._layout_mit_logo("logo")
        assert lay.front_elements[0].type == "logo"   # Typ bleibt erhalten
        logo = Image.new("RGBA", (300, 100), (220, 30, 30, 255))
        img = render_side(lay, "front", None, None, dpi=72, logo=logo)
        p = img.getpixel((60, 30))
        assert p[0] > 150 and p[1] < 100 and p[2] < 100   # Logo-Rot sichtbar
        assert img.getpixel((200, 120)) == (255, 255, 255)   # außerhalb weiß

    def test_profil_logo_quelle_bei_bildelement(self):
        lay = self._layout_mit_logo("image", src="profil-logo")
        logo = Image.new("RGBA", (300, 100), (20, 40, 210, 255))
        img = render_side(lay, "front", None, None, dpi=72, logo=logo)
        p = img.getpixel((60, 40))
        assert p[2] > 150 and p[0] < 100 and p[1] < 100   # Logo-Blau sichtbar

    def test_ohne_logo_kein_crash(self):
        lay = self._layout_mit_logo("logo")
        img = render_side(lay, "front", None, None, dpi=72, logo=None)
        assert img.getpixel((60, 40)) == (255, 255, 255)


class TestPipelineMitLogo:
    def _lauf(self, settings, data_dir, tmp_path, write_xlsx, logo_farbe, name):
        from dienstausweis import paths as _paths

        input_dir = tmp_path / "input"
        input_dir.mkdir(parents=True, exist_ok=True)
        quelle = _paths.faces_dir() / "face_a.jpg"
        Image.open(quelle).save(input_dir / "BEISPIEL EINS.jpg")

        excel = write_xlsx(tmp_path / "m.xlsx", {"Mitarbeiter": [
            ["Nachname", "Vorname", "Zugehörigkeit"],
            ["Beispiel", "Eins", "Musterwerk"],
        ]})
        prof = create_default_profile(name)
        lay = prof.active_layout()
        lay.front_elements.append(LayoutElement(
            type="logo", x_mm=55, y_mm=3, w_mm=25, h_mm=8))
        _logo_bild(logo_farbe, tmp_path / "logo.png")
        set_profile_logo(prof, tmp_path / "logo.png")
        settings.output["dpi"] = 72
        ergebnis = run_generation(settings, prof, lay, input_dir, excel,
                                  tmp_path / "out")
        assert ergebnis.output_files
        return tmp_path / "out" / "Front.pdf"

    def test_zwei_profile_zwei_logos(self, settings, data_dir, tmp_path, write_xlsx):
        """VLEXX und LÄNDERBAHN: dasselbe Layout, verschiedene Logos."""
        pdf_a = self._lauf(settings, data_dir, tmp_path / "a", write_xlsx,
                           (220, 30, 30), "Vlexx-Test")
        pdf_b = self._lauf(settings, data_dir, tmp_path / "b", write_xlsx,
                           (30, 60, 200), "Laenderbahn-Test")
        # Die erzeugten PDFs unterscheiden sich (verschiedene Logo-Farben)
        assert pdf_a.read_bytes() != pdf_b.read_bytes()
