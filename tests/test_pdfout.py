"""Tests für PDF-Ausgabe: Raster, Duplex, Dateinamen, Speichern."""

from __future__ import annotations

from PIL import Image

from dienstausweis import pdfout


def _cards(n: int, color=(200, 30, 30)) -> list[Image.Image]:
    return [Image.new("RGB", (120, 80), color) for _ in range(n)]


class TestRaster:
    def test_seitenformat(self):
        assert pdfout.page_size_mm({}, 85.6, 53.98) == (210.0, 297.0)
        assert pdfout.page_size_mm({"page_format": "A5"}, 85.6, 53.98) == (148.0, 210.0)
        assert pdfout.page_size_mm({"page_format": "card"}, 85.6, 53.98) == (85.6, 53.98)
        assert pdfout.page_size_mm({"page_format": "custom", "page_custom_mm": [100, 150]},
                                   85.6, 53.98) == (100.0, 150.0)

    def test_grid_automatisch(self):
        cols, rows = pdfout.grid_for({"margin_mm": 10, "gap_mm": 5}, (210, 297), (85.6, 53.98))
        assert cols == 2 and rows == 4

    def test_grid_manuell(self):
        cols, rows = pdfout.grid_for({"cards_per_row": 3, "cards_per_col": 2}, (210, 297),
                                     (85.6, 53.98))
        assert cols == 3 and rows == 2


class TestBuildPages:
    def test_seitenzahl(self):
        cfg = {"dpi": 72, "crop_marks": False, "cards_per_row": 2, "cards_per_col": 2}
        pages = pdfout.build_pages(_cards(5), cfg, 40, 30)
        assert len(pages) == 2
        pages = pdfout.build_pages(_cards(30), cfg, 40, 30)
        assert len(pages) == 8

    def test_reihenfolge_links_rechts(self):
        cards = [Image.new("RGB", (40, 30), (i * 20, 0, 0)) for i in range(2)]
        pages = pdfout.build_pages(cards, {"dpi": 72, "crop_marks": False, "cards_per_row": 2,
                                           "cards_per_col": 1, "margin_mm": 0, "gap_mm": 0},
                                   40, 30)
        page = pages[0]
        card_w_px = 40 * 72 // 25  # ~115 px
        assert page.getpixel((5, 5)) == (0, 0, 0)              # erste Karte links
        assert page.getpixel((card_w_px + 5, 5)) == (20, 0, 0)  # zweite Karte rechts

    def test_schnittmarken(self):
        pages = pdfout.build_pages(_cards(1), {"dpi": 72, "crop_marks": True}, 40, 30)
        assert pages[0].size[0] > 0

    def test_leere_liste(self):
        pages = pdfout.build_pages([], {"dpi": 72}, 40, 30)
        assert len(pages) == 1


class TestDuplex:
    def test_none(self):
        pages = _cards(1)
        assert pdfout.apply_duplex(pages, "none")[0].tobytes() == pages[0].tobytes()

    def test_long_edge_spiegelt(self):
        card = Image.new("RGB", (10, 10), (255, 255, 255))
        card.paste((0, 0, 0), (0, 0, 2, 10))
        out = pdfout.apply_duplex([card], "long_edge")[0]
        assert out.getpixel((8, 5)) == (0, 0, 0)

    def test_short_edge_dreht(self):
        card = Image.new("RGB", (10, 10), (255, 255, 255))
        card.paste((0, 0, 0), (0, 0, 10, 2))  # oben schwarz
        out = pdfout.apply_duplex([card], "short_edge")[0]
        assert out.getpixel((5, 8)) == (0, 0, 0)  # jetzt unten


class TestDateien:
    def test_sanitize(self):
        assert pdfout.sanitize_filename('a<b>:"/\\|?*c') == "a_b________c"
        assert pdfout.sanitize_filename("  ") == "Datei"

    def test_single_file_name(self):
        from dienstausweis.models import Person

        p = Person(nachname="Müller", vorname="Anna")
        assert pdfout.single_file_name(p, "front", "png") == "Müller_Anna_Front.png"
        assert pdfout.single_file_name(p, "back", "pdf") == "Müller_Anna_Back.pdf"

    def test_save_pdf(self, tmp_path):
        pdfout.save_pdf(_cards(2), tmp_path / "x.pdf", 72)
        data = (tmp_path / "x.pdf").read_bytes()
        assert data.startswith(b"%PDF")
        assert data.count(b"/Type /Page") - data.count(b"/Type /Pages") == 2

    def test_save_pdf_leer(self, tmp_path):
        pdfout.save_pdf([], tmp_path / "leer.pdf", 72)
        assert (tmp_path / "leer.pdf").read_bytes().startswith(b"%PDF")
