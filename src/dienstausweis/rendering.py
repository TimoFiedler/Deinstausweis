"""Rendering: Layout + Person + Foto -> Kartenbild (PIL) in Druckauflösung.

Alle Layout-Angaben sind in mm; umgerechnet wird über die Ziel-DPI.
Schriftarten werden aus den gebündelten Ressourcen bzw. dem System gelöst.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import paths
from .models import CardLayout, LayoutElement, Person

_FONT_EXTS = (".ttf", ".otf", ".ttc")

# Kandidaten-Dateinamen für Schriftfamilien (Windows nutzt z. B. "arialbd.ttf")
_BOLD_SUFFIXES = ("-Bold", "Bold", "Bd", "bd", "-Semibold")
_ITALIC_SUFFIXES = ("-Italic", "Italic", "It", "it", "Oblique")
_BOLD_ITALIC_SUFFIXES = ("-BoldItalic", "BoldItalic", "BI", "bi")


# ---------------------------------------------------------------------------
# Schriftverwaltung
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _font_index() -> dict[str, Path]:
    """Index aller verfügbaren Schriftdateien (normalisierter Stamm -> Pfad)."""
    index: dict[str, Path] = {}
    dirs = [paths.fonts_dir()]
    if _is_windows():
        import os
        win = os.environ.get("WINDIR", r"C:\Windows")
        dirs.append(Path(win) / "Fonts")
    else:
        dirs += [Path("/usr/share/fonts"), Path.home() / ".fonts"]

    for base in dirs:
        if not base.is_dir():
            continue
        try:
            for path in base.rglob("*"):
                if path.suffix.lower() in _FONT_EXTS:
                    index.setdefault(_norm_stem(path.stem), path)
        except OSError:
            continue
    return index


def _is_windows() -> bool:
    import sys
    return sys.platform.startswith("win")


def _norm_stem(stem: str) -> str:
    return "".join(ch for ch in stem.lower() if ch.isalnum())


def available_font_families() -> list[str]:
    """Familien-Namen für Auswahllisten (GUI)."""
    families: set[str] = set()
    for known in ("Arial", "Calibri", "Times New Roman", "Verdana", "Tahoma",
                  "Courier New", "DejaVu Sans", "DejaVu Serif", "Georgia"):
        if resolve_font_file(known) is not None:
            families.add(known)
    return sorted(families)


def resolve_font_file(family: str, bold: bool = False, italic: bool = False) -> Path | None:
    """Sucht eine Schriftdatei zur Familie (Fallback: DejaVuSans)."""
    index = _font_index()
    base = _norm_stem(family or "DejaVu Sans")

    suffixes = [""]
    if bold and italic:
        suffixes = list(_BOLD_ITALIC_SUFFIXES) + list(_BOLD_SUFFIXES) + list(_ITALIC_SUFFIXES)
    elif bold:
        suffixes = list(_BOLD_SUFFIXES)
    elif italic:
        suffixes = list(_ITALIC_SUFFIXES)

    for suffix in suffixes:
        for key in (base + _norm_stem(suffix), base):
            if key in index:
                return index[key]

    # Fallbacks
    fallback = "dejavusansbold" if bold else "dejavusans"
    return index.get(fallback) or index.get("dejavusans") or next(iter(index.values()), None)


@lru_cache(maxsize=256)
def get_font(family: str, size_pt: float, bold: bool, italic: bool, dpi: int) -> ImageFont.FreeTypeFont:
    px = max(1, int(round(size_pt / 72.0 * dpi)))
    path = resolve_font_file(family, bold, italic)
    if path is not None:
        try:
            return ImageFont.truetype(str(path), px)
        except OSError:
            pass
    return ImageFont.load_default(px)  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def mm_to_px(mm: float, dpi: int) -> int:
    return int(round(mm / 25.4 * dpi))


def px_to_mm(px: float, dpi: int) -> float:
    return px * 25.4 / dpi


def _hex_to_rgb(color: str, default=(0, 0, 0)) -> tuple[int, int, int]:
    c = (color or "").strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except (ValueError, IndexError):
        return default


def wrap_text(text: str, font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
              max_width: int, wrap: bool) -> list[str]:
    """Zeilenumbruch nach Worten (max_width in Pixeln)."""
    if not text:
        return []
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not wrap or font.getlength(paragraph) <= max_width:
            lines.append(paragraph)
            continue
        current = ""
        for word in paragraph.split(" "):
            candidate = f"{current} {word}".strip()
            if font.getlength(candidate) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


# ---------------------------------------------------------------------------
# Element-Rendering
# ---------------------------------------------------------------------------

def _resolve_text(element: LayoutElement, person: Person | None) -> str:
    if element.type == "field":
        if person is None:
            return ""
        return person.field_value(element.field)
    return element.text


def _draw_shape(draw: ImageDraw.ImageDraw, element: LayoutElement, dpi: int) -> None:
    x0 = mm_to_px(element.x_mm, dpi)
    y0 = mm_to_px(element.y_mm, dpi)
    x1 = x0 + mm_to_px(element.w_mm, dpi)
    y1 = y0 + mm_to_px(element.h_mm, dpi)
    fill = _hex_to_rgb(element.fill) if element.fill else None
    outline = _hex_to_rgb(element.border_color) if element.border_color else None
    width = max(1, mm_to_px(element.border_width_mm, dpi)) if outline else 0

    if element.type == "line":
        color = _hex_to_rgb(element.fill or element.border_color or "#000000")
        thickness = max(1, mm_to_px(element.border_width_mm or 0.3, dpi))
        if abs(y1 - y0) <= thickness and abs(x1 - x0) > abs(y1 - y0):
            y_mid = (y0 + y1) // 2
            draw.line([(x0, y_mid), (x1, y_mid)], fill=color, width=thickness)
        else:
            draw.line([(x0, y0), (x1, y1)], fill=color, width=thickness)
        return

    if element.type == "ellipse":
        draw.ellipse([x0, y0, x1, y1], fill=fill, outline=outline, width=width)
        return

    # rect (ggf. abgerundet)
    radius = mm_to_px(element.corner_radius_mm, dpi) if element.corner_radius_mm else 0
    if radius > 0 and x1 - x0 > 2 * radius and y1 - y0 > 2 * radius:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline, width=width)
    else:
        draw.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=width)


def _is_wahrwert(value: str) -> bool:
    """Werte, die als 'gesetzt' gelten (1, wahr, x, ja …)."""
    return value.strip().casefold() in {"1", "wahr", "true", "x", "ja", "yes", "✓", "☑"}


LISTEN_FELDER = ("flex_items", "kuerzel", "kuerzel_klartext")


def _kreuz_gesetzt(element: LayoutElement, person: Person | None) -> bool:
    """Ist das Kreuz/Kästchen gesetzt?

    Binding über ``element.field``:
    - leer: statisch – gesetzt, wenn ``extra['checked']`` wahr ist
    - Listenfeld (flex_items/kuerzel/kuerzel_klartext): gesetzt, wenn
      ``extra['schluessel']`` (Ersatz: ``text``) in der Liste steht –
      Ersatz: gleichnamige Extras-Spalte (z. B. 0/1-Spalte)
    - sonst (z. B. ``extras.<Spaltenname>``): gesetzt, wenn der Wert
      wahrhaftig ist (1/wahr/x/ja …)
    """
    feld = (element.field or "").strip()
    if not feld:
        return _is_wahrwert(str(element.extra.get("checked", "")))
    if person is None:
        return False
    schluessel = str(element.extra.get("schluessel", "")).strip() or element.text.strip()
    if feld in LISTEN_FELDER:
        items = getattr(person, feld, []) or []
        if schluessel and any(
            str(s).strip().casefold() == schluessel.casefold() for s in items
        ):
            return True
        return bool(schluessel) and _is_wahrwert(str(person.extras.get(schluessel, "")))
    return _is_wahrwert(person.field_value(feld))


def _fit_text(
    element: LayoutElement, text: str, box_w: int, box_h: int, dpi: int
) -> tuple:
    """(font, lines, line_h) – Schrift verkleinern, bis der Text in die Box passt.

    Verhindert, dass umgebrochene Zeilen über das Element hinauslaufen und
    Nachbarelemente (z. B. die nächste Zeile) überlappen. Fällt nichts an
    (Text passt), bleibt die konfigurierte Schriftgröße unverändert.
    """
    size_pt = max(2.0, float(element.font_size_pt or 9.0))
    min_pt = max(2.0, size_pt * 0.5)
    font = get_font(element.font_family, size_pt, element.bold, element.italic, dpi)
    lines = wrap_text(text, font, box_w, element.wrap)
    line_h = int(round((font.size if hasattr(font, "size") else 12) * element.line_spacing))
    while lines:
        total_h = line_h * len(lines)
        zu_breit = max((font.getlength(ln) for ln in lines), default=0.0) > box_w + 1
        if (total_h <= box_h and not zu_breit) or size_pt <= min_pt:
            return font, lines, line_h
        size_pt = max(min_pt, size_pt - 0.75)
        font = get_font(element.font_family, size_pt, element.bold, element.italic, dpi)
        lines = wrap_text(text, font, box_w, element.wrap)
        line_h = int(round((font.size if hasattr(font, "size") else 12) * element.line_spacing))
    return font, lines, line_h


def _draw_text_element(
    canvas: Image.Image, element: LayoutElement, person: Person | None, dpi: int
) -> None:
    text = _resolve_text(element, person)
    if not text:
        return

    pad = mm_to_px(element.padding_mm, dpi)
    x0 = mm_to_px(element.x_mm, dpi) + pad
    y0 = mm_to_px(element.y_mm, dpi) + pad
    box_w = max(1, mm_to_px(element.w_mm, dpi) - 2 * pad)
    box_h = max(1, mm_to_px(element.h_mm, dpi) - 2 * pad)

    font, lines, line_h = _fit_text(element, text, box_w, box_h, dpi)
    if not lines:
        return
    total_h = line_h * len(lines)

    # Vertikale Ausrichtung
    if element.valign == "middle":
        y_off = max(0, (box_h - total_h) // 2)
    elif element.valign == "bottom":
        y_off = max(0, box_h - total_h)
    else:
        y_off = 0

    # Auf separater Ebene zeichnen und auf die Box beschneiden – so kann
    # umgebrochener Text nie in Nachbarelemente laufen.
    ebene = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ebene)
    color = _hex_to_rgb(element.color)
    y = y_off
    for line in lines:
        line_w = font.getlength(line)
        if element.align == "center":
            x = max(0, (box_w - line_w) / 2)
        elif element.align == "right":
            x = max(0, box_w - line_w)
        else:
            x = 0
        draw.text((x, y), line, font=font, fill=color)
        y += line_h
    canvas.paste(ebene, (x0, y0), ebene)


def _draw_kreuz_element(
    canvas: Image.Image, element: LayoutElement, person: Person | None, dpi: int
) -> None:
    """Kästchen/Berechtigungskreuz: Rahmen plus Marke, wenn gesetzt."""
    x0 = mm_to_px(element.x_mm, dpi)
    y0 = mm_to_px(element.y_mm, dpi)
    x1 = x0 + mm_to_px(element.w_mm, dpi)
    y1 = y0 + mm_to_px(element.h_mm, dpi)
    draw = ImageDraw.Draw(canvas)
    farbe = _hex_to_rgb(element.border_color or element.color or "#000000")
    staerke = max(1, mm_to_px(element.border_width_mm or 0.3, dpi))
    fill = _hex_to_rgb(element.fill) if element.fill else None
    radius = mm_to_px(element.corner_radius_mm, dpi) if element.corner_radius_mm else 0
    if radius > 0 and x1 - x0 > 2 * radius and y1 - y0 > 2 * radius:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=radius,
                               fill=fill, outline=farbe, width=staerke)
    else:
        draw.rectangle([x0, y0, x1, y1], fill=fill, outline=farbe, width=staerke)

    if not _kreuz_gesetzt(element, person):
        return
    marke = str(element.extra.get("marke", "kreuz")).strip().casefold()
    marke_farbe = _hex_to_rgb(element.color) if element.color else farbe
    ein = max(2, int(min(x1 - x0, y1 - y0) * 0.22))
    dicke = max(staerke + 1, 2)
    if marke == "punkt":
        r = max(1, (min(x1 - x0, y1 - y0) - 2 * ein) // 2)
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=marke_farbe)
    elif marke == "haken":
        draw.line(
            [(x0 + ein, y0 + (y1 - y0) // 2),
             (x0 + (x1 - x0) // 3, y1 - ein),
             (x1 - ein, y0 + ein)],
            fill=marke_farbe, width=dicke, joint="curve")
    else:  # 'kreuz' (Standard)
        draw.line([(x0 + ein, y0 + ein), (x1 - ein, y1 - ein)],
                  fill=marke_farbe, width=dicke)
        draw.line([(x0 + ein, y1 - ein), (x1 - ein, y0 + ein)],
                  fill=marke_farbe, width=dicke)


def _draw_photo_element(
    canvas: Image.Image, element: LayoutElement, photo: Image.Image | None, dpi: int
) -> None:
    x0 = mm_to_px(element.x_mm, dpi)
    y0 = mm_to_px(element.y_mm, dpi)
    w = max(1, mm_to_px(element.w_mm, dpi))
    h = max(1, mm_to_px(element.h_mm, dpi))

    if photo is not None:
        img = photo.resize((w, h), Image.Resampling.LANCZOS)
        canvas.paste(img, (x0, y0))
    else:
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([x0, y0, x0 + w, y0 + h], fill=(235, 235, 235))

    if element.border_color:
        draw = ImageDraw.Draw(canvas)
        width = max(1, mm_to_px(element.border_width_mm, dpi))
        color = _hex_to_rgb(element.border_color)
        radius = mm_to_px(element.corner_radius_mm, dpi) if element.corner_radius_mm else 0
        if radius > 0:
            draw.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=radius, outline=color, width=width)
        else:
            draw.rectangle([x0, y0, x0 + w, y0 + h], outline=color, width=width)


def _paste_contained(canvas: Image.Image, img: Image.Image,
                     element: LayoutElement, dpi: int) -> None:
    """Passt ein Bild in das Element ein (Seitenverhältnis erhalten, mittig)."""
    w = max(1, mm_to_px(element.w_mm, dpi))
    h = max(1, mm_to_px(element.h_mm, dpi))
    scale = min(w / img.width, h / img.height)
    new_size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
    img = img.resize(new_size, Image.Resampling.LANCZOS)
    x = mm_to_px(element.x_mm, dpi) + (w - new_size[0]) // 2
    y = mm_to_px(element.y_mm, dpi) + (h - new_size[1]) // 2
    canvas.paste(img, (x, y), img)


def _draw_image_element(canvas: Image.Image, element: LayoutElement, dpi: int) -> None:
    if not element.src:
        return
    try:
        img = Image.open(element.src).convert("RGBA")
    except Exception:
        return
    _paste_contained(canvas, img, element, dpi)


def _draw_logo_element(canvas: Image.Image, element: LayoutElement,
                       logo: Image.Image | None, dpi: int) -> None:
    """Zeichnet das PROFIL-Logo (pro Profil eigenes Bild) in das Element."""
    if logo is None:
        return
    _paste_contained(canvas, logo.convert("RGBA"), element, dpi)


# ---------------------------------------------------------------------------
# Karten-Rendering
# ---------------------------------------------------------------------------

def render_side(
    layout: CardLayout,
    side: str,
    person: Person | None = None,
    photo: Image.Image | None = None,
    dpi: int = 300,
    scale: float = 1.0,
    logo: Image.Image | None = None,
) -> Image.Image:
    """Rendert Vorder- ('front') oder Rückseite ('back') als PIL-Bild.

    logo: optionales Profil-Logo – wird von Elementen des Typs 'logo' sowie
    von Bild-Elementen mit der Quelle 'profil-logo' verwendet. So zeigt
    dasselbe Layout je Profil das passende Logo (VLEXX, LÄNDERBAHN …).
    """
    w_px = max(1, int(round(mm_to_px(layout.card.get("width_mm", 85.6), dpi) * scale)))
    h_px = max(1, int(round(mm_to_px(layout.card.get("height_mm", 53.98), dpi) * scale)))
    bg = _hex_to_rgb(layout.card.get("background", "#ffffff"), (255, 255, 255))
    canvas = Image.new("RGB", (w_px, h_px), bg)

    eff_dpi = int(round(dpi * scale))
    for element in layout.elements(side):
        if not element.visible:
            continue
        if element.type == "photo":
            _draw_photo_element(canvas, element, photo, eff_dpi)
        elif element.type in ("text", "field"):
            _draw_text_element(canvas, element, person, eff_dpi)
        elif element.type == "kreuz":
            _draw_kreuz_element(canvas, element, person, eff_dpi)
        elif element.type == "logo":
            _draw_logo_element(canvas, element, logo, eff_dpi)
        elif element.type == "image":
            if element.src == "profil-logo":
                _draw_logo_element(canvas, element, logo, eff_dpi)
            else:
                _draw_image_element(canvas, element, eff_dpi)
        else:
            _draw_shape(ImageDraw.Draw(canvas), element, eff_dpi)
    return canvas


def card_size_mm(layout: CardLayout) -> tuple[float, float]:
    return (
        float(layout.card.get("width_mm", 85.6)),
        float(layout.card.get("height_mm", 53.98)),
    )


def photo_window_of(layout: CardLayout) -> tuple[float, float]:
    """Berechnet Größe (mm) des ersten sichtbaren Foto-Elements."""
    for element in layout.elements("front"):
        if element.type == "photo" and element.visible:
            return float(element.w_mm), float(element.h_mm)
    for element in layout.elements("front"):
        if element.type == "photo":
            return float(element.w_mm), float(element.h_mm)
    return 30.0, 40.0
