"""Tests für die WCAG-Kontrastprüfung und die Hochkontrast-Unterstützung."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class TestKontrastSkript:
    def test_skript_findet_keine_verstoesse(self):
        """Das CI-Skript muss mit Exit-Code 0 enden (alle Paare >= AA)."""
        proc = subprocess.run(
            [sys.executable, str(REPO / "build" / "check_contrast.py")],
            capture_output=True, text=True, cwd=REPO)
        assert proc.returncode == 0, f"Kontrastverstöße:\n{proc.stdout}\n{proc.stderr}"

    def test_alle_preset_farben_vorhanden(self):
        from dienstausweis.gui.theme import PRESETS

        pflicht = {"background", "surface", "border", "primary", "title",
                   "accent", "accent_text", "text", "muted", "entry_background",
                   "console_bg", "console_fg", "success", "danger", "on_primary"}
        for name, tokens in PRESETS.items():
            fehlend = pflicht - set(tokens)
            assert not fehlend, f"Preset {name} ohne Farben: {fehlend}"


class TestHochkontrast:
    def test_unter_linux_kein_hochkontrast(self):
        from dienstausweis.gui.theme import system_high_contrast, system_high_contrast_ui

        if not sys.platform.startswith("win"):
            assert system_high_contrast() is False
            assert system_high_contrast_ui() == {}

    def test_bgr_umrechnung(self):
        from dienstausweis.gui.theme import _bgr_to_hex

        assert _bgr_to_hex(0x00FFFFFF) == "#ffffff"   # weiß
        assert _bgr_to_hex(0x00FF0000) == "#0000ff"   # rot (BGR)
        assert _bgr_to_hex(0x00000000) == "#000000"

    def test_resolve_ui_bleibt_stabil(self):
        from dienstausweis.gui.theme import resolve_ui

        ui = resolve_ui()
        assert "title" in ui and "accent_text" in ui
        assert ui["preset"] in ("hell", "hochkontrast")
