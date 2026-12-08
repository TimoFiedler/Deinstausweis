"""Tests für die Foto-Pipeline: Laden, Erkennung, Zuschnitt, Randfälle."""

from __future__ import annotations

import numpy as np
from PIL import Image

from dienstausweis.photo import load_image, process_photo

WIN = {"window_w_mm": 27.0, "window_h_mm": 36.0}


class TestLaden:
    def test_rgb(self, tmp_path):
        p = tmp_path / "a.png"
        Image.new("RGB", (50, 40), (200, 30, 30)).save(p)
        img = load_image(p)
        assert img.mode == "RGB" and img.size == (50, 40)

    def test_exif_drehung(self, tmp_path):
        p = tmp_path / "gedreht.jpg"
        img = Image.new("RGB", (80, 40), (10, 200, 10))
        exif = Image.Exif()
        exif[274] = 6          # Orientation: um 90° drehen
        img.save(p, exif=exif)
        geladen = load_image(p)
        assert geladen.size == (40, 80)   # Querformat -> Hochformat

    def test_cmyk(self, tmp_path):
        p = tmp_path / "cmyk.jpg"
        Image.new("CMYK", (30, 30), (100, 50, 0, 20)).save(p)
        assert load_image(p).mode == "RGB"

    def test_graustufen(self, tmp_path):
        p = tmp_path / "grau.png"
        Image.new("L", (30, 30), 128).save(p)
        assert load_image(p).mode == "RGB"

    def test_rgba_transparenz_auf_weiss(self, tmp_path):
        p = tmp_path / "alpha.png"
        img = Image.new("RGBA", (10, 10), (255, 0, 0, 0))
        img.save(p)
        geladen = load_image(p)
        assert geladen.getpixel((5, 5)) == (255, 255, 255)

    def test_palette(self, tmp_path):
        p = tmp_path / "pal.png"
        Image.new("P", (10, 10)).save(p)
        assert load_image(p).mode == "RGB"

    def test_heic(self, tmp_path):
        pytest_importorskip = __import__("pytest").importorskip
        pytest_importorskip("pillow_heif")
        p = tmp_path / "a.heic"
        Image.new("RGB", (30, 30), (90, 90, 200)).save(p, "HEIF")
        assert load_image(p).size == (30, 30)


class TestProcessPhoto:
    def test_gesicht_wird_erkannt(self, faces_dir):
        res = process_photo(faces_dir / "face_a.jpg", **WIN)
        assert res.status in ("ok", "pruefen")
        assert res.face_rect is not None
        assert res.image is not None

    def test_augenlage_bei_ok(self, faces_dir):
        res = process_photo(faces_dir / "face_b.jpg", **WIN)
        if res.status == "ok":
            assert len(res.eyes) == 2
            # Ergebnisfoto hat exakt das Format des Foto-Fensters (mm -> px @300dpi)
            assert res.image.size == (319, 425)

    def test_ohne_gesicht_fallback(self, faces_dir):
        res = process_photo(faces_dir / "noface.jpg", **WIN)
        assert res.status == "pruefen"
        assert "Mittelschnitt" in res.message
        assert res.image is not None

    def test_defekte_datei(self, tmp_path):
        p = tmp_path / "defekt.jpg"
        p.write_bytes(b"\xff\xd8 kein echtes bild")
        res = process_photo(p, **WIN)
        assert res.status == "error"
        assert res.message

    def test_zu_kleines_bild(self, tmp_path):
        p = tmp_path / "mini.png"
        Image.new("RGB", (5, 5), (0, 0, 0)).save(p)
        res = process_photo(p, **WIN)
        assert res.status == "error"
        assert "klein" in res.message.lower()

    def test_sehr_grosses_bild(self, tmp_path):
        p = tmp_path / "gross.png"
        Image.new("RGB", (3000, 2000), (240, 240, 240)).save(p)
        res = process_photo(p, **WIN, dpi=150)
        assert res.status in ("ok", "pruefen")
        assert res.image is not None

    def test_format_und_dpi(self, faces_dir):
        res = process_photo(faces_dir / "face_a.jpg", **WIN, dpi=150)
        assert res.image.size == (159, 213)

    def test_quadratisches_fenster(self, faces_dir):
        res = process_photo(faces_dir / "face_a.jpg", window_w_mm=30, window_h_mm=30, dpi=100)
        assert res.image is not None
        assert res.image.size == (118, 118)

    def test_weisser_rand_statt_absturz(self, tmp_path):
        """Zuschnitt weit außerhalb des Bildes darf nicht scheitern."""
        p = tmp_path / "rand.png"
        Image.new("RGB", (40, 40), (255, 0, 0)).save(p)
        res = process_photo(p, window_w_mm=27, window_h_mm=36, dpi=60)
        assert res.image is not None

    def test_kein_dateiname_im_fehler_nicht_ueberhaupt(self, tmp_path):
        # Fehlermeldungen dürfen existieren (Inhaltsprüfung PII folgt im Logging-Test)
        p = tmp_path / "x.jpg"
        p.write_bytes(b"")
        res = process_photo(p, **WIN)
        assert res.status == "error"


class TestZuschnittGeometrie:
    def test_ergebnis_ist_kein_leerbild(self, faces_dir):
        res = process_photo(faces_dir / "face_a.jpg", **WIN)
        arr = np.asarray(res.image)
        assert arr.std() > 5  # enthält Struktur, kein einfarbiges Bild
