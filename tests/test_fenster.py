"""Fenster-Verhalten. Die Tk-Tests laufen nur, wenn eine Anzeige vorhanden ist."""

from __future__ import annotations

import pytest

from dienstausweis.gui.dpi import centered_position


def test_dialog_mittig_zum_elternfenster():
    assert centered_position((100, 100, 1000, 800), 600, 400, 1920, 1080) == (300, 300)


def test_dialog_bleibt_auf_dem_bildschirm():
    assert centered_position((1500, 700, 400, 300), 880, 640, 1920, 1080) == (1040, 380)


def test_nebenmonitor_bleibt_erhalten():
    assert centered_position((-1800, 100, 1000, 800), 600, 400, 1920, 1080) == (-1600, 300)


@pytest.fixture
def root(data_dir):
    tk = pytest.importorskip("tkinter")
    try:
        fenster = tk.Tk()
    except tk.TclError:
        pytest.skip("keine Anzeige vorhanden")
    yield fenster
    fenster.destroy()


@pytest.fixture
def settings(data_dir):
    from dienstausweis.settings import AppSettings

    return AppSettings(data_dir / "settings.json")


@pytest.fixture
def configurator(root, settings):
    from dienstausweis.gui.configurator import LayoutConfigurator
    from dienstausweis.profiles_io import create_default_profile

    fenster = LayoutConfigurator(root, create_default_profile("Test"), settings)
    root.update()
    return fenster


def test_einstellungen_nur_einmal_und_modal(root, settings):
    from dienstausweis.gui.dialogs import SettingsDialog
    from dienstausweis.gui.windows import open_once

    erstes = open_once(root, "settings", lambda: SettingsDialog(root, settings))
    root.update()
    zweites = open_once(root, "settings", lambda: SettingsDialog(root, settings))
    assert erstes is zweites
    assert root.grab_current() is erstes


def test_zuruecksetzen_bleibt_zurueckgesetzt(root, settings, monkeypatch):
    from tkinter import messagebox

    from dienstausweis.gui.dialogs import SettingsDialog

    settings.data["sort_order"] = "excel"
    dialog = SettingsDialog(root, settings)
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    dialog._reset()
    assert settings.get("sort_order") == "name"


def test_dupliziertes_layout_ist_aktiv(configurator):
    configurator._dup_layout()
    assert configurator.layout.id
    assert configurator.profile.active_layout() is configurator.layout


def test_layoutwechsel_behaelt_fotowerte(configurator):
    erstes = configurator.layout
    configurator._new_layout()
    zweites = configurator.layout
    zweites.photo_window["head_margin_mm"] = 7.0
    configurator._switch_layout(erstes)
    configurator._switch_layout(zweites)
    assert zweites.photo_window["head_margin_mm"] == 7.0


def test_undo_stellt_fotowerte_wieder_her(configurator):
    vorher = configurator.layout.photo_window["head_margin_mm"]
    configurator.head_var.set("9.0")
    configurator.undo()
    assert configurator.layout.photo_window["head_margin_mm"] == vorher
    configurator.redo()
    assert configurator.layout.photo_window["head_margin_mm"] == 9.0


def test_dupliziertes_element_behaelt_versatz(configurator):
    configurator.selected = configurator._elements()[1]
    configurator._load_props()
    configurator._dup_element()
    x = configurator.selected.x_mm
    configurator._apply_props()
    assert configurator.selected.x_mm == pytest.approx(x, abs=0.05)


def test_konfigurator_passt_in_das_fenster(configurator, root):
    """Vorher: 1931 px Platzbedarf bei 1240 px Fenster, Speichern/Schließen unsichtbar."""
    root.update()
    assert configurator.winfo_reqwidth() <= configurator.winfo_width()


def test_einstellungen_untere_leiste_sichtbar(root, settings):
    from dienstausweis.gui.dialogs import SettingsDialog

    dialog = SettingsDialog(root, settings)
    dialog._zeige_seite("Berechtigungen")
    root.update()
    leiste = [w for w in dialog.winfo_children() if w.winfo_manager() == "pack"
              and w.pack_info().get("side") == "bottom"]
    assert leiste and leiste[0].winfo_viewable()
    assert leiste[0].winfo_y() + leiste[0].winfo_height() <= dialog.winfo_height()


def test_kreuz_zeigt_nur_passende_eigenschaften(configurator, root):
    from dienstausweis.models import LayoutElement

    kreuz = LayoutElement(type="kreuz", field="berechtigungen.Presse")
    configurator._elements().append(kreuz)
    configurator.selected = kreuz
    configurator._load_props()
    root.update()
    assert configurator.prop_rows["marke"].winfo_manager()
    assert not configurator.prop_rows["font_family"].winfo_manager()


def test_vorschau_spalte_per_klick_zuordnen(root, settings, write_xlsx, data_dir):
    """Klick auf eine Spalte der Vorschau ordnet sie der gewählten Berechtigung zu –
    auch bei mehreren gleichnamigen „ja“-Spalten."""
    from dienstausweis.gui.dialogs import SettingsDialog

    pfad = write_xlsx(data_dir / "p.xlsx", {"FLEX": [
        ["Name", "Vorname", "Berechtigung", "ja", "Berechtigung", "ja"],
        ["A", "B", "EBO", 1, "Zug", 0],
        ["C", "D", "EBO", 0, "Zug", 1],
    ]})
    settings.data["last_excel_path"] = str(pfad)
    settings.data["berechtigungen"] = [
        {"name": "Zug", "spalte": "ja", "gesetzt": "", "nicht_gesetzt": ""}]
    dialog = SettingsDialog(root, settings)
    dialog._zeige_seite("Berechtigungen")
    for _ in range(100):
        root.update()
        if dialog._vorschau_blaetter:
            break
    tree = dialog._vorschau_tree
    item = dialog.berecht_tree.get_children()[0]
    dialog.berecht_tree.selection_set(item)
    root.update()

    # Spalte „ja (2)“ ist die 6. Datenspalte -> Tree-Spalte #7 (#1 = ✓)
    x = sum(tree.column(c, "width") for c in tree["columns"][:6]) + 10
    tree.event_generate("<Button-1>", x=x, y=5)
    root.update()
    assert settings.berechtigungen[0]["spalte"] == "ja (2)"
    assert dialog._b_var_spalte.get() == "ja (2)"
    assert tree.heading("c5")["text"].startswith("▶")
    assert "1 von 2" in dialog._ergebnis_label.cget("text")
    dialog.destroy()
