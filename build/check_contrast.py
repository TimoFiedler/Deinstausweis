#!/usr/bin/env python3
"""WCAG-AA-Kontrastprüfung aller Textfarb-Paare aus gui/theme.py.

Bewertet die Design-Tokens beider Voreinstellungen (hell, dunkel) paarweise
und bricht mit Exit-Code 1 ab, wenn ein Paar unter dem Grenzwert liegt
(Standard 4.5:1 für normalen Text nach WCAG 2.1 AA).

Aufruf (aus dem Repo-Wurzelverzeichnis, auch in der CI):
    python build/check_contrast.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dienstausweis.gui.theme import PRESETS  # noqa: E402

MIN_TEXT = 4.5      # WCAG AA normaler Text
MIN_LARGE = 3.0     # WCAG AA großer Text / nicht-textliche Bedienelemente

# (Vordergrund, Hintergrund, Grenzwert, Beschreibung)
PAIRS: list[tuple[str, str, float, str]] = [
    ("text", "background", MIN_TEXT, "Fließtext auf Seitenhintergrund"),
    ("text", "surface", MIN_TEXT, "Fließtext auf Karten"),
    ("text", "entry_background", MIN_TEXT, "Eingabetext in Feldern"),
    ("muted", "background", MIN_TEXT, "gedämpfter Text auf Seitenhintergrund"),
    ("muted", "surface", MIN_TEXT, "gedämpfter Text auf Karten"),
    ("muted", "entry_background", MIN_TEXT, "gedämpfter Text in Feldern"),
    ("on_primary", "primary", MIN_TEXT, "Text auf Marineblau-Panel"),
    ("on_primary", "accent", MIN_TEXT, "Text auf Akzent-Schaltfläche"),
    ("success", "surface", MIN_TEXT, "Status 'erfolgreich' auf Karten"),
    ("success", "background", MIN_TEXT, "Status 'erfolgreich' auf Hintergrund"),
    ("danger", "surface", MIN_TEXT, "Fehlertext auf Karten"),
    ("danger", "background", MIN_TEXT, "Fehlertext auf Hintergrund"),
    ("accent_text", "surface", MIN_TEXT, "Akzenttext/Links auf Karten"),
    ("accent_text", "background", MIN_TEXT, "Akzenttext/Links auf Hintergrund"),
    ("title", "surface", MIN_TEXT, "Kartentitel auf Karten"),
    ("title", "background", MIN_TEXT, "Titeltext auf Hintergrund"),
    ("title", "entry_background", MIN_TEXT, "Titeltext auf Eingabeflächen"),
    ("console_fg", "console_bg", MIN_TEXT, "Protokoll-Konsole"),
]


def _srgb(value: int) -> float:
    channel = value / 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb(r) + 0.7152 * _srgb(g) + 0.0722 * _srgb(b)


def contrast(fg: str, bg: str) -> float:
    lum1, lum2 = luminance(fg), luminance(bg)
    lighter, darker = max(lum1, lum2), min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def check_preset(name: str, tokens: dict) -> list[str]:
    problems: list[str] = []
    for fg_key, bg_key, minimum, description in PAIRS:
        fg, bg = tokens.get(fg_key, ""), tokens.get(bg_key, "")
        if not fg or not bg:
            problems.append(f"[{name}] {description}: Farbe fehlt ({fg_key}/{bg_key})")
            continue
        ratio = contrast(fg, bg)
        status = "OK " if ratio >= minimum else "ZU GERING"
        print(f"  [{name}] {description:45s} {fg} auf {bg}: {ratio:5.2f}:1 "
              f"(min {minimum}) {status}")
        if ratio < minimum:
            problems.append(
                f"[{name}] {description}: {ratio:.2f}:1 < {minimum} "
                f"({fg} auf {bg})")
    return problems


def main() -> int:
    print("WCAG-AA-Kontrastprüfung der Design-Tokens\n")
    problems: list[str] = []
    for preset_name in ("hell", "dunkel"):
        problems += check_preset(preset_name, PRESETS[preset_name])
        print()
    if problems:
        print("FEHLER – Paare unter dem Grenzwert:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("Alle Farbpaare erfüllen WCAG AA.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
