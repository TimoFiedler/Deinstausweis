"""PDF-Ausgabe: Seitenraster, Schnittmarken, Duplex-Optionen, Einzeldateien.

- Front.pdf / Back.pdf mit identischer Person-Reihenfolge und Seitenzahl.
- Rückseite optional gespiegelt (Kante lang) oder gedreht (Kante kurz).
- Optional: Einzeldateien pro Person (PDF/PNG) und kombiniertes PDF.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image

PAGE_FORMATS_MM: dict[str, tuple[float, float]] = {
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
    "A6": (105.0, 148.0),
}


def page_size_mm(output_cfg: dict, card_w_mm: float, card_h_mm: float) -> tuple[float, float]:
    fmt = str(output_cfg.get("page_format", "A4")).lower()
    if fmt == "card":
        return card_w_mm, card_h_mm
    if fmt == "custom":
        w, h = output_cfg.get("page_custom_mm", [210.0, 297.0])
        return float(w), float(h)
    return PAGE_FORMATS_MM.get(fmt.upper(), PAGE_FORMATS_MM["A4"])


def grid_for(output_cfg: dict, page_mm: tuple[float, float], card_mm: tuple[float, float]) -> tuple[int, int]:
    """(Spalten, Zeilen) – 0 in der Konfiguration bedeutet automatisch einpassen."""
    margin = float(output_cfg.get("margin_mm", 10.0))
    gap = float(output_cfg.get("gap_mm", 5.0))
    page_w, page_h = page_mm
    card_w, card_h = card_mm

    def fit(p: float, c: float) -> int:
        avail = p - 2 * margin + gap
        return max(1, int(avail // (c + gap)))

    cols = int(output_cfg.get("cards_per_row", 0) or 0) or fit(page_w, card_w)
    rows = int(output_cfg.get("cards_per_col", 0) or 0) or fit(page_h, card_h)
    return cols, rows


def _crop_marks(draw, x0, y0, x1, y1, length_px: int, width_px: int, color=(128, 128, 128)):
    """Schnittmarken an den vier Ecken einer Karte (außerhalb des Formats)."""
    segments = [
        [(x0 - length_px, y0), (x0 - max(1, width_px), y0)],
        [(x0, y0 - length_px), (x0, y0 - max(1, width_px))],
        [(x1 + max(1, width_px), y0), (x1 + length_px, y0)],
        [(x1, y0 - length_px), (x1, y0 - max(1, width_px))],
        [(x0 - length_px, y1), (x0 - max(1, width_px), y1)],
        [(x0, y1 + max(1, width_px)), (x0, y1 + length_px)],
        [(x1 + max(1, width_px), y1), (x1 + length_px, y1)],
        [(x1, y1 + max(1, width_px)), (x1, y1 + length_px)],
    ]
    for seg in segments:
        draw.line(seg, fill=color, width=max(1, width_px))


def build_pages(
    card_images: list[Image.Image],
    output_cfg: dict,
    card_w_mm: float,
    card_h_mm: float,
) -> list[Image.Image]:
    """Legt die Karten auf Seiten (Reihenfolge: links->rechts, oben->unten)."""
    from PIL import ImageDraw

    from .rendering import mm_to_px

    dpi = int(output_cfg.get("dpi", 300))
    page_mm = page_size_mm(output_cfg, card_w_mm, card_h_mm)
    cols, rows = grid_for(output_cfg, page_mm, (card_w_mm, card_h_mm))
    margin = float(output_cfg.get("margin_mm", 10.0))
    gap = float(output_cfg.get("gap_mm", 5.0))

    page_w_px = mm_to_px(page_mm[0], dpi)
    page_h_px = mm_to_px(page_mm[1], dpi)
    card_w_px = mm_to_px(card_w_mm, dpi)
    card_h_px = mm_to_px(card_h_mm, dpi)
    margin_px = mm_to_px(margin, dpi)
    gap_px = mm_to_px(gap, dpi)

    per_page = cols * rows
    pages: list[Image.Image] = []
    for start in range(0, max(len(card_images), 1), per_page):
        page = Image.new("RGB", (page_w_px, page_h_px), (255, 255, 255))
        draw = ImageDraw.Draw(page)
        for slot, img in enumerate(card_images[start:start + per_page]):
            col, row = slot % cols, slot // cols
            x = margin_px + col * (card_w_px + gap_px)
            y = margin_px + row * (card_h_px + gap_px)
            if img.size != (card_w_px, card_h_px):
                img = img.resize((card_w_px, card_h_px), Image.Resampling.LANCZOS)
            page.paste(img, (x, y))
            if output_cfg.get("crop_marks", True):
                length = mm_to_px(float(output_cfg.get("crop_marks_len_mm", 3.0)), dpi)
                _crop_marks(draw, x, y, x + card_w_px, y + card_h_px, length, 1)
        pages.append(page)
    return pages


def apply_duplex(pages: list[Image.Image], mode: str) -> list[Image.Image]:
    """Passt Rückseiten für den Duplexdruck an (Kante lang = spiegeln)."""
    mode = (mode or "none").lower()
    if mode == "none" or not pages:
        return pages
    out = []
    for page in pages:
        if mode == "long_edge":
            out.append(page.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        elif mode == "short_edge":
            out.append(page.transpose(Image.Transpose.ROTATE_180))
        else:
            out.append(page)
    return out


def save_pdf(pages: list[Image.Image], path: str | Path, dpi: int) -> str:
    """Speichert Seiten als eine PDF-Datei (Rasterseiten in Druckauflösung)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not pages:
        pages = [Image.new("RGB", (100, 100), (255, 255, 255))]
    first, rest = pages[0], pages[1:]
    first.save(str(path), "PDF", save_all=True, append_images=rest, resolution=dpi)
    return str(path)


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip()
    return name or "Datei"


def single_file_name(person, side: str, fmt: str) -> str:
    base = sanitize_filename(f"{person.nachname}_{person.vorname}".strip("_"))
    return f"{base}_{'Front' if side == 'front' else 'Back'}.{fmt}"
