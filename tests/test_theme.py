"""Tests für Farbschema-Auflösung (inkl. automatischem System-Modus)."""

from __future__ import annotations

from dienstausweis.gui import theme


class TestSystemModus:
    def test_system_is_dark_unter_linux(self):
        assert theme.system_is_dark() is False

    def test_system_folgt_windows(self, data_dir, monkeypatch):
        from dienstausweis.settings import AppSettings

        s = AppSettings(data_dir / "s.json")
        s.data["ui"]["preset"] = "system"

        monkeypatch.setattr(theme, "system_is_dark", lambda: True)
        ui = theme.resolve_ui(s)
        assert ui["background"] == theme.PRESETS["dunkel"]["background"]
        assert ui["preset"] == "system"

        monkeypatch.setattr(theme, "system_is_dark", lambda: False)
        ui = theme.resolve_ui(s)
        assert ui["background"] == theme.PRESETS["hell"]["background"]

    def test_system_behaelt_schrift(self, data_dir, monkeypatch):
        from dienstausweis.settings import AppSettings

        s = AppSettings(data_dir / "s.json")
        s.data["ui"]["preset"] = "system"
        s.data["ui"]["font_size"] = 14
        monkeypatch.setattr(theme, "system_is_dark", lambda: True)
        ui = theme.resolve_ui(s)
        assert ui["font_size"] == 14


class TestPresets:
    def test_paletten_vollstaendig(self):
        for name in ("hell", "dunkel"):
            palette = theme.PRESETS[name]
            for key in ("background", "surface", "border", "primary", "accent",
                        "text", "muted", "entry_background", "console_bg",
                        "console_fg", "success", "danger", "on_primary"):
                assert key in palette, f"{name}: {key} fehlt"

    def test_resolve_ohne_settings(self):
        ui = theme.resolve_ui(None)
        assert ui["preset"] == "hell"
        assert ui["background"] == theme.PRESETS["hell"]["background"]

    def test_individuelle_farben(self, data_dir):
        from dienstausweis.settings import AppSettings

        s = AppSettings(data_dir / "s.json")
        s.data["ui"]["preset"] = "individuell"
        s.data["ui"]["accent"] = "#123456"
        ui = theme.resolve_ui(s)
        assert ui["accent"] == "#123456"

    def test_color_helper(self):
        ui = {"accent": "#111111"}
        assert theme.color(ui, "accent") == "#111111"          # Schlüssel
        assert theme.color(ui, "#abcdef") == "#abcdef"          # Farbliteral
        assert theme.color(ui, "unbekannt") == "unbekannt"      # Literal-Durchlauf
        assert theme.color(ui, "", "#999999") == "#999999"      # Fallback bei leer

    def test_shade(self):
        assert theme._shade("#808080", 1.0) == "#808080"
        assert theme._shade("#808080", 0.5) == "#404040"
        assert theme._shade("kaputt", 1.0) == "#808080"
