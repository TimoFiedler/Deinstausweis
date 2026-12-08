"""Golden-Tests für das Karten-Rendering (Bildvergleich mit Toleranz).

Gold-Bilder liegen unter tests/golden/. Neu erzeugen mit:
    DAG_UPDATE_GOLDEN=1 python -m pytest tests/test_rendering.py
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from PIL import Image

from dienstausweis.models import CardLayout, LayoutElement, Person
from dienstausweis.rendering import (
    get_font,
    mm_to_px,
    photo_window_of,
    render_side,
    wrap_text,
)

GOLDEN_DIR = Path(__file__).parent / "golden"


def _compare(actual: Image.Image, name: str, max_mean_diff: float = 8.0) -> None:
    golden_path = GOLDEN_DIR / name
    if os.environ.get("DAG_UPDATE_GOLDEN") or not golden_path.exists():
        GOLDEN_DIR.mkdir(exist_ok=True)
        actual.save(golden_path)
    golden = Image.open(golden_path).convert("RGB")
    assert actual.size == golden.size, f"Größe abweichend: {actual.size} != {golden.size}"
    diff = np.abs(
        np.asarray(actual, dtype=np.int16) - np.asarray(golden, dtype=np.int16)
    )
    mean = float(diff.mean())
    assert mean <= max_mean_diff, f"Golden-Abweichung zu groß: {mean:.2f}"


def _layout() -> CardLayout:
    lay = CardLayout(name="Golden", card={
        "width_mm": 60.0, "height_mm": 40.0,
        "background": "#ffffff", "corner_radius_mm": 2.0,
    })
    lay.front["elements"] = [
        LayoutElement(type="rect", x_mm=0, y_mm=0, w_mm=60, h_mm=40,
                      fill="#f4f4f4", border_color="#1f4e79", border_width_mm=0.4),
        LayoutElement(type="text", text="Golden-Test", x_mm=4, y_mm=3, w_mm=40, h_mm=6,
                      font_family="DejaVu Sans", font_size_pt=10, bold=True, color="#1f4e79"),
        LayoutElement(type="line", x_mm=4, y_mm=9, w_mm=52, h_mm=0,
                      fill="#1f4e79", border_width_mm=0.3),
        LayoutElement(type="photo", x_mm=4, y_mm=12, w_mm=18, h_mm=24,
                      border_color="#808080", border_width_mm=0.3),
        LayoutElement(type="field", field="name", x_mm=25, y_mm=14, w_mm=31, h_mm=8,
                      font_family="DejaVu Sans", font_size_pt=9, bold=True, color="#000000"),
        LayoutElement(type="field", field="zugehoerigkeit", x_mm=25, y_mm=22, w_mm=31, h_mm=6,
                      font_family="DejaVu Sans", font_size_pt=7, color="#404040"),
        LayoutElement(type="ellipse", x_mm=45, y_mm=31, w_mm=8, h_mm=6, fill="#3366cc"),
    ]
    lay.back["elements"] = [
        LayoutElement(type="rect", x_mm=0, y_mm=0, w_mm=60, h_mm=40, fill="#ffffff"),
        LayoutElement(type="field", field="flex_items", x_mm=4, y_mm=4, w_mm=52, h_mm=30,
                      font_family="DejaVu Sans", font_size_pt=8),
    ]
    return lay


def _person() -> Person:
    return Person(nachname="Mustermann", vorname="Erika",
                  zugehoerigkeit="Testbereich", flex_items=["Kraftfahrer", "Service"])


def _photo() -> Image.Image:
    img = Image.new("RGB", (90, 120), (200, 120, 90))
    for y in range(0, 120, 10):
        for x in range(0, 90, 10):
            if (x // 10 + y // 10) % 2 == 0:
                img.paste((220, 170, 140), (x, y, min(x + 10, 90), min(y + 10, 120)))
    return img


class TestRenderSide:
    def test_vorderseite_golden(self):
        img = render_side(_layout(), "front", _person(), _photo(), dpi=150)
        _compare(img, "front_golden.png")

    def test_rueckseite_golden(self):
        img = render_side(_layout(), "back", _person(), _photo(), dpi=150)
        _compare(img, "back_golden.png")

    def test_ohne_person(self):
        img = render_side(_layout(), "front", None, None, dpi=72)
        assert img.size == (mm_to_px(60, 72), mm_to_px(40, 72))

    def test_unsichtbare_elemente_fehlen(self):
        lay = _layout()
        lay.front_elements[1].visible = False  # Text aus
        img1 = render_side(lay, "front", _person(), _photo(), dpi=72)
        lay.front_elements[1].visible = True
        img2 = render_side(lay, "front", _person(), _photo(), dpi=72)
        assert img1.tobytes() != img2.tobytes()

    def test_scale_faktor(self):
        img = render_side(_layout(), "front", _person(), _photo(), dpi=150, scale=0.5)
        assert img.size == (mm_to_px(60, 75), mm_to_px(40, 75))

    def test_photo_window_of(self):
        assert photo_window_of(_layout()) == (18.0, 24.0)

    def test_photo_window_fallback(self):
        lay = CardLayout()
        assert photo_window_of(lay) == (30.0, 40.0)


class TestTextHelfer:
    def test_wrap_text(self):
        font = get_font("DejaVu Sans", 10, False, False, 96)
        lines = wrap_text("eins zwei drei vier fünf", font, 60, True)
        assert len(lines) >= 2
        assert " ".join(lines) == "eins zwei drei vier fünf"

    def test_wrap_ohne_umbruch(self):
        font = get_font("DejaVu Sans", 10, False, False, 96)
        assert wrap_text("einzeilig", font, 10, False) == ["einzeilig"]

    def test_wrap_mit_absaetzen(self):
        font = get_font("DejaVu Sans", 10, False, False, 96)
        lines = wrap_text("a\nb", font, 100, True)
        assert lines == ["a", "b"]

    def test_mm_to_px(self):
        assert mm_to_px(25.4, 300) == 300

    def test_font_fallback(self):
        font = get_font("Unbekannte Familie", 12, False, False, 96)
        assert font is not None
