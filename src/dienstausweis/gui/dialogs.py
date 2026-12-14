"""Dialoge: Einstellungen (Seitenmenü) und Self-Test mit Bericht."""

from __future__ import annotations

import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .common import ColorButton
from .theme import PRESETS, resolve_ui

# Einträge des Seitenmenüs in den Einstellungen (Reihenfolge = Anzeige).
SETTINGS_TABS = ("Allgemein", "Logo", "Spaltenzuordnung", "Berechtigungen",
                 "Ausgabe", "Log")


class SettingsDialog(tk.Toplevel):
    """Alle Anwendungseinstellungen als Seitenmenü – wird beim Schließen gespeichert."""

    def __init__(self, master, settings, on_theme_change=None, profiles=None):
        super().__init__(master)
        self.settings = settings
        self._theme_cb = on_theme_change
        self._profiles = list(profiles or [])
        self._logo_ref = None
        self._logo_cb = None
        self.title("Einstellungen")
        from .dpi import fit_window

        fit_window(self, 880, 640)
        self.minsize(720, 500)
        self.protocol("WM_DELETE_WINDOW", self.close)

        # Seitenmenü links, Inhaltsbereich rechts
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self._menu = tk.Frame(body, width=190)
        self._menu.pack(side="left", fill="y")
        self._menu.pack_propagate(False)
        self._trennlinie = tk.Frame(body, width=1)
        self._trennlinie.pack(side="left", fill="y")
        self._inhalt = ttk.Frame(body)
        self._inhalt.pack(side="left", fill="both", expand=True, padx=(14, 0))

        self._seiten: dict[str, ttk.Frame] = {}
        self._menuepunkte: dict[str, tk.Label] = {}
        self._aktive_seite = ""

        self._build_general()
        self._build_logo()
        self._build_columns()
        self._build_berechtigungen()
        self._build_output()
        self._build_log()

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=8, pady=8)
        ttk.Button(buttons, text="Auf Standard zurücksetzen",
                   command=self._reset).pack(side="left")
        self._hinweis_label = ttk.Label(
            buttons, text="Änderungen werden beim Schließen automatisch gespeichert.")
        self._hinweis_label.pack(side="left", padx=12)
        ttk.Button(buttons, text="Schließen", command=self.close).pack(side="right")
        self._zeige_seite(SETTINGS_TABS[0])
        self._menu_farben()

    # --- Seitenmenü -----------------------------------------------------
    def _neue_seite(self, name: str, titel: str, beschreibung: str = "") -> ttk.Frame:
        """Inhaltsrahmen einer Seite anlegen und den Menüeintrag links erzeugen."""
        frame = ttk.Frame(self._inhalt)
        self._seiten[name] = frame
        eintrag = tk.Label(self._menu, text="   " + name, anchor="w",
                           padx=8, pady=9, cursor="hand2")
        eintrag.pack(fill="x")
        eintrag.bind("<Button-1>", lambda _e, n=name: self._zeige_seite(n))
        eintrag.bind("<Enter>", lambda _e, w=eintrag: self._menu_hover(w))
        eintrag.bind("<Leave>", lambda _e: self._menu_farben())
        self._menuepunkte[name] = eintrag

        ui = resolve_ui(self.settings)
        groesse = int(ui.get("font_size", 10))
        familie = str(ui.get("font_family", "Segoe UI"))
        kopf = ttk.Frame(frame)
        kopf.pack(fill="x", pady=(2, 12))
        ttk.Label(kopf, text=titel,
                  font=(familie, groesse + 4, "bold")).pack(anchor="w")
        if beschreibung:
            ttk.Label(kopf, text=beschreibung, wraplength=560,
                      foreground=ui.get("muted", "#666666")
                      ).pack(anchor="w", pady=(4, 0))
        return frame

    def _abschnitt(self, frame: ttk.Frame, titel: str,
                   beschreibung: str = "") -> None:
        """Zwischenüberschrift innerhalb einer Seite (mit Trennlinie)."""
        ui = resolve_ui(self.settings)
        groesse = int(ui.get("font_size", 10))
        familie = str(ui.get("font_family", "Segoe UI"))
        ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=(14, 8))
        ttk.Label(frame, text=titel,
                  font=(familie, groesse + 1, "bold")).pack(anchor="w")
        if beschreibung:
            ttk.Label(frame, text=beschreibung, wraplength=560,
                      foreground=ui.get("muted", "#666666")
                      ).pack(anchor="w", pady=(2, 6))

    def _zeige_seite(self, name: str) -> None:
        for seite in self._seiten.values():
            seite.pack_forget()
        if name in self._seiten:
            self._seiten[name].pack(fill="both", expand=True)
            self._aktive_seite = name
        self._menu_farben()

    def _menu_hover(self, widget: tk.Label) -> None:
        ui = resolve_ui(self.settings)
        for name, w in self._menuepunkte.items():
            if w is widget and name != self._aktive_seite:
                w.configure(background=ui.get("border", "#E2E8F0"))

    def _menu_farben(self) -> None:
        """Menü und gedämpfte Beschriftungen an das Farbschema anpassen."""
        ui = resolve_ui(self.settings)
        for name, w in self._menuepunkte.items():
            if name == self._aktive_seite:
                w.configure(background=ui.get("accent", "#2563EB"),
                            foreground=ui.get("on_primary", "#FFFFFF"))
            else:
                w.configure(background=ui.get("background", "#F3F6FB"),
                            foreground=ui.get("text", "#1E293B"))
        self._menu.configure(background=ui.get("background", "#F3F6FB"))
        self._trennlinie.configure(background=ui.get("border", "#E2E8F0"))
        if hasattr(self, "_hinweis_label"):
            self._hinweis_label.configure(foreground=ui.get("muted", "#5C6B80"))

    # --- Allgemein (inkl. Oberfläche) -----------------------------------
    def _build_general(self) -> None:
        frame = self._neue_seite(
            "Allgemein", "Allgemein",
            "Reihenfolge, Fotozuordnung und das Farbschema der Oberfläche. "
            "Farbänderungen wirken sofort.")

        self.sort_var = tk.StringVar(value=self.settings.get("sort_order", "name"))
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Reihenfolge der Personen:", width=28).pack(side="left")
        ttk.Combobox(row, textvariable=self.sort_var, state="readonly", width=16,
                     values=("name", "excel", "dateiname")).pack(side="left")

        self.threshold_var = tk.StringVar(value=str(self.settings.get("matching_threshold", 0.62)))
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Zuordnungsschwelle (0..1):", width=28).pack(side="left")
        ttk.Entry(row, textvariable=self.threshold_var, width=8).pack(side="left")

        self.recursive_var = tk.BooleanVar(value=bool(self.settings.get("scan_recursive", True)))
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Foto-Ordner:", width=28).pack(side="left")
        ttk.Checkbutton(row, text="Unterordner mit durchsuchen",
                        variable=self.recursive_var).pack(side="left")

        # Abschnitt Oberfläche (ehemals eigener Reiter)
        self._abschnitt(frame, "Oberfläche",
                        "Farbschema der Anwendung – alle Farben sind einzeln "
                        "änderbar und werden sofort angewendet.")
        ui = resolve_ui(self.settings)

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Voreinstellung:", width=22).pack(side="left")
        self.ui_preset_var = tk.StringVar(value=ui.get("preset", "hell"))
        preset = ttk.Combobox(row, textvariable=self.ui_preset_var, state="readonly",
                              width=14, values=("hell", "dunkel", "system", "individuell"))
        preset.pack(side="left")
        preset.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())
        ttk.Label(row, text="  'system' folgt automatisch der Windows-Einstellung"
                  ).pack(side="left")

        self.ui_color_btns: dict[str, ColorButton] = {}
        for key, label in (("background", "Hintergrund:"),
                           ("surface", "Karten/Flächen:"),
                           ("primary", "Marineblau (Panels):"),
                           ("title", "Titeltext:"),
                           ("accent", "Akzent (Aktionen):"),
                           ("accent_text", "Akzent (Text/Links):"),
                           ("text", "Text:"),
                           ("muted", "Text gedämpft:"),
                           ("entry_background", "Eingabefelder:"),
                           ("border", "Rahmen:"),
                           ("console_bg", "Konsole:")):
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=22).pack(side="left")
            btn = ColorButton(row, ui.get(key, "#000000"))
            btn.pack(side="left")
            btn.configure(command=self._ui_preview)
            self.ui_color_btns[key] = btn

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Schriftgröße:", width=22).pack(side="left")
        self.ui_font_var = tk.StringVar(value=str(ui.get("font_size", 10)))
        entry = ttk.Entry(row, textvariable=self.ui_font_var, width=6)
        entry.pack(side="left")
        ttk.Label(row, text="Punkt").pack(side="left", padx=4)
        entry.bind("<FocusOut>", lambda e: self._ui_preview())
        entry.bind("<Return>", lambda e: self._ui_preview())

        ttk.Button(frame, text="Auf Schema-Hell zurücksetzen",
                   command=self._reset_appearance).pack(anchor="w", pady=8)

    def _apply_preset(self) -> None:
        preset = self.ui_preset_var.get()
        if preset == "system":
            from .theme import system_is_dark

            preset = "dunkel" if system_is_dark() else "hell"
        if preset in PRESETS:
            for key, value in PRESETS[preset].items():
                if key in self.ui_color_btns:
                    self.ui_color_btns[key].set(value)
            self._ui_preview()

    def _reset_appearance(self) -> None:
        self.ui_preset_var.set("hell")
        self._apply_preset()

    def _collect_ui(self) -> dict:
        ui = resolve_ui(self.settings)
        ui["preset"] = self.ui_preset_var.get()
        for key, btn in self.ui_color_btns.items():
            ui[key] = btn.get()
        try:
            ui["font_size"] = max(7, min(24, int(float(self.ui_font_var.get().replace(",", ".")))))
        except ValueError:
            pass
        return ui

    def _ui_preview(self) -> None:
        """Wendet die UI-Farben sofort an (Vorschau) und speichert sie."""
        ui = self._collect_ui()
        self.settings.data["ui"] = ui
        self.settings.save()
        if self._theme_cb:
            self._theme_cb()
        self._menu_farben()

    # --- Logo (pro Profil) ---------------------------------------------
    def _build_logo(self) -> None:
        frame = self._neue_seite(
            "Logo", "Logo je Profil",
            "Jedes Profil kann ein eigenes Logo tragen (z. B. VLEXX, LÄNDERBAHN). "
            "Auf der Karte erscheint es über ein Element des Typs „Logo (Profil)“ "
            "im Layout-Konfigurator (Hinzufügen → Logo (Profil)). Die Bilddatei "
            "wird ins Datenverzeichnis kopiert und reist mit der Anwendung.")

        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)

        links = ttk.Frame(body)
        links.pack(side="left", fill="both", expand=True)
        self.logo_tree = ttk.Treeview(links, columns=("status",), show="tree headings",
                                      height=8, selectmode="browse")
        self.logo_tree.heading("#0", text="Profil")
        self.logo_tree.heading("status", text="Logo")
        self.logo_tree.column("#0", width=200)
        self.logo_tree.column("status", width=90, anchor="center")
        self.logo_tree.pack(fill="both", expand=True)
        self.logo_tree.bind("<<TreeviewSelect>>", lambda e: self._logo_anzeigen())

        rechts = ttk.Frame(body)
        rechts.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.logo_preview = ttk.Label(rechts, anchor="center",
                                      text="(Profil auswählen)", relief="solid")
        self.logo_preview.pack(fill="both", expand=True, pady=(0, 6))
        btns = ttk.Frame(rechts)
        btns.pack(fill="x")
        ttk.Button(btns, text="Logo wählen …",
                   command=self._logo_waehlen).pack(side="left")
        ttk.Button(btns, text="Logo entfernen",
                   command=self._logo_entfernen).pack(side="left", padx=6)
        self.logo_info = ttk.Label(rechts, text="", wraplength=320)
        self.logo_info.pack(fill="x", pady=(6, 0))

        self._logo_liste_fuellen()

    def _logo_profile(self):
        sel = self.logo_tree.selection()
        if not sel:
            return None
        index = self.logo_tree.index(sel[0])
        if index < len(self._profiles):
            return self._profiles[index]
        return None

    def _logo_liste_fuellen(self) -> None:
        self.logo_tree.delete(*self.logo_tree.get_children())
        for prof in self._profiles:
            from ..profiles_io import logo_path

            status = "gesetzt" if logo_path(prof) else "–"
            self.logo_tree.insert("", "end", text=prof.name, values=(status,))
        self._logo_anzeigen()

    def _logo_anzeigen(self) -> None:
        from PIL import ImageTk

        from ..profiles_io import load_profile_logo
        from .preview import fit_image

        self._logo_ref = None
        prof = self._logo_profile()
        if prof is None:
            self.logo_preview.configure(image="", text="(Profil auswählen)")
            self.logo_info.configure(text="")
            return
        bild = load_profile_logo(prof)
        if bild is None:
            self.logo_preview.configure(image="", text="(kein Logo gesetzt)")
            self.logo_info.configure(text="")
            return
        klein = fit_image(bild.convert("RGB"), 300, 120)
        self._logo_ref = ImageTk.PhotoImage(klein)
        self.logo_preview.configure(image=self._logo_ref, text="")
        self.logo_info.configure(text=f"Datei: {prof.logo}")

    def _logo_waehlen(self) -> None:
        from ..profiles_io import save_profile, set_profile_logo

        prof = self._logo_profile()
        if prof is None:
            messagebox.showinfo("Einstellungen",
                                "Bitte zuerst ein Profil in der Liste auswählen.")
            return
        pfad = filedialog.askopenfilename(
            parent=self, title="Logo wählen",
            filetypes=[("Bilddateien", "*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff"),
                       ("Alle Dateien", "*.*")])
        if not pfad:
            return
        try:
            set_profile_logo(prof, pfad)
            save_profile(prof)
        except Exception as exc:
            messagebox.showerror(
                "Einstellungen",
                f"Das Logo konnte nicht übernommen werden:\n{exc}\n\n"
                "Bitte eine gültige Bilddatei auswählen.")
            return
        self._logo_liste_fuellen()

    def _logo_entfernen(self) -> None:
        from ..profiles_io import clear_profile_logo, save_profile

        prof = self._logo_profile()
        if prof is None:
            return
        clear_profile_logo(prof)
        save_profile(prof)
        self._logo_liste_fuellen()

    # --- Spaltenzuordnung ----------------------------------------------
    def _build_columns(self) -> None:
        frame = self._neue_seite(
            "Spaltenzuordnung", "Spaltenzuordnung",
            "Erkannte Spaltennamen der Mitarbeiter.xlsx (kommagetrennt, "
            "tolerant bei Schreibweise).")
        self.col_vars: dict[str, tk.StringVar] = {}
        for key, label in (("nachname", "Nachname"), ("vorname", "Vorname"),
                           ("zugehoerigkeit", "Zugehörigkeit"),
                           ("personalnummer", "Personalnummer")):
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=f"{label}:", width=18).pack(side="left")
            var = tk.StringVar(value=", ".join(self.settings.column_synonyms.get(key, [])))
            self.col_vars[key] = var
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)

    # --- Berechtigungen -------------------------------------------------
    def _excel_spalten(self) -> tuple:
        """Spaltenköpfe der zuletzt gewählten Mitarbeiter.xlsx (für Auswahlfelder)."""
        try:
            from openpyxl import load_workbook

            path = self.settings.get("last_excel_path", "")
            if not path or not Path(path).is_file():
                return ()
            wb = load_workbook(str(path), read_only=True, data_only=True)
            ws = wb.worksheets[0]
            kopf = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
            wb.close()
            return tuple(str(c) for c in kopf if c)
        except Exception:
            return ()

    def _build_berechtigungen(self) -> None:
        """Tabelle: welche Berechtigung kommt aus welcher Spalte (gesetzt/nicht)."""
        frame = self._neue_seite(
            "Berechtigungen", "Berechtigungen zuordnen",
            "Hier legen Sie fest, aus welcher Excel-Spalte jede Berechtigung "
            "gelesen wird und welche Zellwerte sie als gesetzt bzw. nicht gesetzt "
            "markieren. Gesetzte Berechtigungen steuern die Kreuz-Elemente auf "
            "der Rückseite – pro Person passend zu ihren Daten.")

        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill="both", expand=True, pady=4)
        tree = ttk.Treeview(tree_frame, columns=("a", "b", "c", "d"),
                            show="headings", height=8)
        tree.heading("a", text="Berechtigung")
        tree.heading("b", text="Excel-Spalte")
        tree.heading("c", text="Gesetzt-Werte")
        tree.heading("d", text="Nicht gesetzt-Werte")
        tree.column("a", width=220)
        tree.column("b", width=150)
        tree.column("c", width=120)
        tree.column("d", width=130)
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="left", fill="y")

        edit = ttk.Frame(frame)
        edit.pack(fill="x", pady=2)
        var_name = tk.StringVar()
        var_spalte = tk.StringVar()
        var_gesetzt = tk.StringVar()
        var_nicht = tk.StringVar()
        ttk.Label(edit, text="Berechtigung:").pack(side="left")
        ttk.Entry(edit, textvariable=var_name, width=26).pack(side="left", padx=2)
        ttk.Label(edit, text="Excel-Spalte:").pack(side="left")
        self._berecht_spalten_box = ttk.Combobox(
            edit, textvariable=var_spalte, width=18, values=self._excel_spalten())
        self._berecht_spalten_box.pack(side="left", padx=2)
        edit2 = ttk.Frame(frame)
        edit2.pack(fill="x", pady=2)
        ttk.Label(edit2, text="gesetzt-Werte:").pack(side="left")
        ttk.Entry(edit2, textvariable=var_gesetzt, width=14).pack(side="left", padx=2)
        ttk.Label(edit2, text="nicht gesetzt-Werte:").pack(side="left")
        ttk.Entry(edit2, textvariable=var_nicht, width=14).pack(side="left", padx=2)

        source = self.settings.berechtigungen

        def refresh() -> None:
            tree.delete(*tree.get_children())
            for eintrag in source:
                tree.insert("", "end", values=(
                    eintrag.get("name", ""), eintrag.get("spalte", ""),
                    eintrag.get("gesetzt", ""), eintrag.get("nicht_gesetzt", "")))

        def add() -> None:
            name = var_name.get().strip()
            if not name:
                return
            eintrag = {
                "name": name,
                "spalte": var_spalte.get().strip(),
                "gesetzt": var_gesetzt.get().strip(),
                "nicht_gesetzt": var_nicht.get().strip(),
            }
            for i, alt in enumerate(source):
                if str(alt.get("name", "")).strip().casefold() == name.casefold():
                    source[i] = eintrag
                    break
            else:
                source.append(eintrag)
            refresh()

        def remove() -> None:
            for item in tree.selection():
                werte = tree.item(item, "values")
                name = str(werte[0])
                source[:] = [b for b in source
                             if str(b.get("name", "")).strip() != name]
            refresh()

        def on_select(_event=None) -> None:
            selection = tree.selection()
            if selection:
                werte = tree.item(selection[0], "values")
                var_name.set(werte[0])
                var_spalte.set(werte[1])
                var_gesetzt.set(werte[2])
                var_nicht.set(werte[3])

        tree.bind("<<TreeviewSelect>>", on_select)
        ttk.Button(edit2, text="Hinzufügen/Ändern", command=add).pack(side="left", padx=2)
        ttk.Button(edit2, text="Entfernen", command=remove).pack(side="left", padx=2)
        ttk.Button(edit2, text="Spalten aus Excel",
                   command=lambda: self._berecht_spalten_box.configure(
                       values=self._excel_spalten())).pack(side="left", padx=2)
        ttk.Label(frame, text="Werte kommagetrennt, z. B. „1, x, ja“. Leer = Standard "
                              "(1/wahr/x/ja …). Nicht-gesetzt-Werte haben Vorrang.",
                  wraplength=560).pack(anchor="w", pady=(6, 4))

        self.berecht_tree = tree
        self._berecht_refresh = refresh
        refresh()

    # --- Ausgabe --------------------------------------------------------
    def _build_output(self) -> None:
        frame = self._neue_seite(
            "Ausgabe", "Ausgabe",
            "Dateinamen, Seitenraster, Schnittmarken und Druckoptionen "
            "der PDF-/CSV-Ausgabe.")
        out = self.settings.output
        self.out_vars: dict[str, tk.StringVar] = {}
        self.out_checks: dict[str, tk.BooleanVar] = {}

        def entry_row(label: str, key: str, width: int = 12) -> None:
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=30).pack(side="left")
            var = tk.StringVar(value=str(out.get(key, "")))
            self.out_vars[key] = var
            ttk.Entry(row, textvariable=var, width=width).pack(side="left")

        def check_row(label: str, key: str) -> None:
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=30).pack(side="left")
            var = tk.BooleanVar(value=bool(out.get(key, False)))
            self.out_checks[key] = var
            ttk.Checkbutton(row, text="aktiv", variable=var).pack(side="left")

        entry_row("Dateiname Vorderseite:", "front_filename", 22)
        entry_row("Dateiname Rückseite:", "back_filename", 22)
        entry_row("Dateiname kombiniertes PDF:", "combined_filename", 22)
        entry_row("Dateiname Status-CSV:", "status_filename", 22)

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Seitenformat:", width=30).pack(side="left")
        self.page_format_var = tk.StringVar(value=str(out.get("page_format", "A4")))
        ttk.Combobox(row, textvariable=self.page_format_var, state="readonly", width=10,
                     values=("A4", "A5", "A6", "card", "custom")).pack(side="left")
        ttk.Label(row, text="  eigenes Format W x H (mm):").pack(side="left")
        custom = out.get("page_custom_mm", [210.0, 297.0])
        self.page_w_var = tk.StringVar(value=str(custom[0]))
        self.page_h_var = tk.StringVar(value=str(custom[1]))
        ttk.Entry(row, textvariable=self.page_w_var, width=7).pack(side="left", padx=2)
        ttk.Label(row, text="x").pack(side="left")
        ttk.Entry(row, textvariable=self.page_h_var, width=7).pack(side="left", padx=2)

        entry_row("Karten pro Reihe (0 = automatisch):", "cards_per_row", 6)
        entry_row("Karten pro Zeile (0 = automatisch):", "cards_per_col", 6)
        entry_row("Rand (mm):", "margin_mm", 6)
        entry_row("Abstand (mm):", "gap_mm", 6)
        entry_row("Auflösung (dpi):", "dpi", 6)
        check_row("Schnittmarken:", "crop_marks")
        entry_row("Länge Schnittmarken (mm):", "crop_marks_len_mm", 6)

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Rückseite für Duplexdruck:", width=30).pack(side="left")
        self.mirror_var = tk.StringVar(value=str(out.get("mirror_back", "none")))
        ttk.Combobox(row, textvariable=self.mirror_var, state="readonly", width=16,
                     values=("none", "long_edge", "short_edge")).pack(side="left")

        check_row("Einzeldateien pro Person:", "single_files")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Format Einzeldateien:", width=30).pack(side="left")
        self.single_format_var = tk.StringVar(value=str(out.get("single_format", "pdf")))
        ttk.Combobox(row, textvariable=self.single_format_var, state="readonly", width=8,
                     values=("pdf", "png")).pack(side="left")
        check_row("Kombiniertes PDF (vorne/hinten):", "combined_pdf")
        check_row("Status-CSV automatisch schreiben:", "auto_status_csv")

        row = ttk.Frame(frame)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Zielordner (leer = Hauptfenster):", width=30).pack(side="left")
        self.target_dir_var = tk.StringVar(value=str(out.get("target_dir", "")))
        ttk.Entry(row, textvariable=self.target_dir_var).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="…", width=3,
                   command=self._browse_target).pack(side="left", padx=2)

    def _browse_target(self) -> None:
        path = filedialog.askdirectory(parent=self, title="Zielordner wählen")
        if path:
            self.target_dir_var.set(path)

    # --- Log -------------------------------------------------------------
    def _build_log(self) -> None:
        frame = self._neue_seite(
            "Log", "Log",
            "Detailgrad der Protokolldatei. Sie liegt im Datenverzeichnis "
            "(data/logs) neben der Anwendung und rotiert automatisch.")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Logstufe:", width=18).pack(side="left")
        self.log_level_var = tk.StringVar(value=str(self.settings.get("log_level", "INFO")))
        ttk.Combobox(row, textvariable=self.log_level_var, state="readonly", width=12,
                     values=("DEBUG", "INFO", "WARNING", "ERROR")).pack(side="left")

    # --- Übernehmen / Zurücksetzen --------------------------------------
    def _apply(self) -> None:
        s = self.settings
        s.data["ui"] = self._collect_ui()
        s.data["sort_order"] = self.sort_var.get()
        try:
            s.data["matching_threshold"] = float(self.threshold_var.get().replace(",", "."))
        except ValueError:
            pass
        s.data["scan_recursive"] = bool(self.recursive_var.get())
        s.data["log_level"] = self.log_level_var.get()

        for key, var in self.col_vars.items():
            synonyms = [x.strip() for x in var.get().split(",") if x.strip()]
            if synonyms:
                s.column_synonyms[key] = synonyms

        out = s.output
        for key, var in self.out_vars.items():
            raw = var.get().strip()
            if key in ("cards_per_row", "cards_per_col", "dpi"):
                try:
                    out[key] = int(float(raw))
                except ValueError:
                    pass
            elif key in ("margin_mm", "gap_mm", "crop_marks_len_mm"):
                try:
                    out[key] = float(raw.replace(",", "."))
                except ValueError:
                    pass
            else:
                out[key] = raw
        for key, var in self.out_checks.items():
            out[key] = bool(var.get())
        out["page_format"] = self.page_format_var.get()
        try:
            out["page_custom_mm"] = [
                float(self.page_w_var.get().replace(",", ".")),
                float(self.page_h_var.get().replace(",", ".")),
            ]
        except ValueError:
            pass
        out["mirror_back"] = self.mirror_var.get()
        out["single_format"] = self.single_format_var.get()
        out["target_dir"] = self.target_dir_var.get().strip()

        from ..logging_setup import set_level

        set_level(str(s.get("log_level", "INFO")))
        s.save()

    def _reset(self) -> None:
        if messagebox.askyesno("Einstellungen",
                               "Wirklich alle Einstellungen auf Standard zurücksetzen?",
                               parent=self):
            self.settings.reset_to_defaults()
            if self._theme_cb:
                self._theme_cb()
            self.close()

    def close(self) -> None:
        try:
            self._apply()
        except Exception:
            pass
        self.destroy()


class SelfTestDialog(tk.Toplevel):
    """Startet den Self-Test und zeigt den Ergebnisbericht an."""

    def __init__(self, master, autorun: bool = True):
        super().__init__(master)
        self.title("Self-Test")
        from .dpi import fit_window

        fit_window(self, 720, 520)
        self.minsize(560, 360)
        self.protocol("WM_DELETE_WINDOW", self.close)

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        self.start_btn = ttk.Button(bar, text="Self-Test starten", command=self.run)
        self.start_btn.pack(side="left")
        ttk.Button(bar, text="Bericht speichern …", command=self.save_report).pack(side="left", padx=6)
        ttk.Button(bar, text="Schließen", command=self.close).pack(side="right")
        self.status_label = ttk.Label(bar, text="Bereit.")
        self.status_label.pack(side="left", padx=12)

        self.text = tk.Text(self, wrap="word", font=("Consolas", 10))
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        scroll.pack(side="right", fill="y", pady=(0, 8))

        self._report_text = ""
        if autorun:
            self.run()

    def run(self) -> None:
        self.start_btn.configure(state="disabled")
        self.status_label.configure(text="Self-Test läuft …")
        self.text.delete("1.0", "end")
        self.text.insert("end", "Self-Test läuft, bitte warten …\n")

        def work() -> None:
            try:
                from ..selftest import run_selftest

                report = run_selftest()
                text = report.to_text()
            except Exception:
                text = "Self-Test abgebrochen:\n" + traceback.format_exc()
            self.after(0, lambda: self._done(text))

        threading.Thread(target=work, daemon=True).start()

    def _done(self, text: str) -> None:
        self._report_text = text
        self.text.delete("1.0", "end")
        self.text.insert("end", text)
        self.start_btn.configure(state="normal")
        ok = "0 fehlgeschlagen" in text
        self.status_label.configure(text="Alle Tests bestanden." if ok else "Es sind Tests fehlgeschlagen!")

    def save_report(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self, title="Bericht speichern",
            defaultextension=".txt", initialfile="selftest_report.txt",
            filetypes=[("Text", "*.txt")])
        if path:
            Path(path).write_text(self._report_text or self.text.get("1.0", "end"),
                                  encoding="utf-8")

    def close(self) -> None:
        self.destroy()
