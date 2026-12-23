"""Dialoge: Einstellungen (Seitenmenü) und Self-Test mit Bericht."""

from __future__ import annotations

import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..logging_setup import get_logger
from .common import ColorButton, ScrollFrame, Tooltip, run_in_background, wrap_label
from .dpi import scale_factor
from .theme import PRESETS, SPACE, mix, resolve_ui, system_high_contrast_ui
from .windows import show_window

# Einträge des Seitenmenüs in den Einstellungen (Reihenfolge = Anzeige).
SETTINGS_TABS = ("Allgemein", "Logo", "Spaltenzuordnung", "Berechtigungen",
                 "Ausgabe", "Log")


def _lesefehler(fehler: Exception) -> str:
    if isinstance(fehler, FileNotFoundError):
        return "Die Datei wurde nicht gefunden. Bitte über „Datei wählen“ neu auswählen."
    if isinstance(fehler, PermissionError):
        return "Kein Lesezugriff. Datei in Excel schließen oder Rechte prüfen, dann „Aktualisieren“."
    return f"Die Datei konnte nicht gelesen werden: {fehler}"


class SettingsDialog(tk.Toplevel):
    """Alle Anwendungseinstellungen als Seitenmenü – wird beim Schließen gespeichert."""

    def __init__(self, master, settings, on_theme_change=None, profiles=None):
        super().__init__(master)
        self.withdraw()
        self.settings = settings
        self._theme_cb = on_theme_change
        self._profiles = list(profiles or [])
        self._logo_ref = None
        self._logo_cb = None
        self.title("Einstellungen")
        self.protocol("WM_DELETE_WINDOW", self.close)

        # Untere Leiste zuerst: sie bleibt auch bei viel Inhalt sichtbar.
        buttons = ttk.Frame(self)
        buttons.pack(side="bottom", fill="x", padx=SPACE["l"], pady=SPACE["m"])
        ttk.Button(buttons, text="Auf Standard zurücksetzen",
                   command=self._reset).pack(side="left")
        ttk.Button(buttons, text="Schließen", style="Accent.TButton",
                   command=self.close).pack(side="right")
        self._hinweis_label = ttk.Label(
            buttons, style="Muted.TLabel",
            text="Änderungen werden beim Schließen gespeichert.")
        self._hinweis_label.pack(side="right", padx=SPACE["l"])

        # Seitenmenü links, Inhaltsbereich rechts
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=SPACE["m"], pady=(SPACE["m"], 0))
        self._menu = tk.Frame(body, width=int(170 * scale_factor(self)))
        self._menu.pack(side="left", fill="y")
        self._menu.pack_propagate(False)
        self._trennlinie = tk.Frame(body, width=1)
        self._trennlinie.ui_key = "border"
        self._trennlinie.pack(side="left", fill="y")
        self._inhalt = ttk.Frame(body)
        self._inhalt.pack(side="left", fill="both", expand=True, padx=(SPACE["l"], 0))

        self._seiten: dict[str, ttk.Frame] = {}
        self._menuepunkte: dict[str, tk.Label] = {}
        self._aktive_seite = ""
        self._vorschau_angefordert = False
        self._vorschau_laedt = False
        self._vorschau_auftrag = 0

        self._build_general()
        self._build_logo()
        self._build_columns()
        self._build_berechtigungen()
        self._build_output()
        self._build_log()

        self._zeige_seite(SETTINGS_TABS[0])
        show_window(self, master, 880, 640, 640, 420)
        self._menu_farben()

    # --- Seitenmenü -----------------------------------------------------
    def _neue_seite(self, name: str, titel: str, beschreibung: str = "") -> ttk.Frame:
        """Scrollbare Seite anlegen und den Menüeintrag links erzeugen."""
        seite = ScrollFrame(self._inhalt)
        self._seiten[name] = seite
        eintrag = tk.Label(self._menu, text=name, anchor="w", padx=SPACE["l"],
                           pady=SPACE["m"], cursor="hand2")
        eintrag.pack(fill="x")
        eintrag.bind("<Button-1>", lambda _e, n=name: self._zeige_seite(n))
        eintrag.bind("<Enter>", lambda _e, w=eintrag: self._menu_hover(w))
        eintrag.bind("<Leave>", lambda _e: self._menu_farben())
        self._menuepunkte[name] = eintrag

        frame = ttk.Frame(seite.inner)
        frame.pack(fill="both", expand=True, padx=(0, SPACE["m"]))
        ttk.Label(frame, text=titel, style="Title.TLabel").pack(anchor="w", pady=(SPACE["xs"], 0))
        if beschreibung:
            wrap_label(ttk.Label(frame, text=beschreibung, style="Muted.TLabel")).pack(
                fill="x", pady=(SPACE["xs"], SPACE["s"]))
        return frame

    def _abschnitt(self, frame: ttk.Frame, titel: str, beschreibung: str = "") -> None:
        """Zwischenüberschrift innerhalb einer Seite (mit Trennlinie)."""
        ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=(SPACE["l"], SPACE["s"]))
        ttk.Label(frame, text=titel, style="Section.TLabel").pack(anchor="w")
        if beschreibung:
            wrap_label(ttk.Label(frame, text=beschreibung, style="Muted.TLabel")).pack(
                fill="x", pady=(SPACE["xs"], SPACE["s"]))

    @staticmethod
    def _formular(parent) -> ttk.Frame:
        """Zweispaltiges Formular: Beschriftung links, Eingabe rechts."""
        grid = ttk.Frame(parent)
        grid.pack(fill="x", pady=SPACE["s"])
        grid.columnconfigure(1, weight=1)
        grid._zeile = 0
        return grid

    @staticmethod
    def _zeile(grid: ttk.Frame, text: str, *widgets, expand: bool = False) -> None:
        ttk.Label(grid, text=text).grid(row=grid._zeile, column=0, sticky="w",
                                        padx=(0, SPACE["l"]), pady=SPACE["xs"])
        reihe = ttk.Frame(grid)
        reihe.grid(row=grid._zeile, column=1, sticky="ew", pady=SPACE["xs"])
        reihe.lower()   # unter die Eingaben, sonst verdeckt der Container sie
        for i, w in enumerate(widgets):
            w.pack(in_=reihe, side="left", fill="x" if expand else "none",
                   expand=expand, padx=(0 if i == 0 else SPACE["s"], 0))
        grid._zeile += 1

    def _zeige_seite(self, name: str) -> None:
        # Excel erst lesen, wenn die Seite wirklich gebraucht wird.
        if name == "Berechtigungen" and not self._vorschau_angefordert:
            self._vorschau_laden()
        for seite in self._seiten.values():
            seite.pack_forget()
        if name in self._seiten:
            self._seiten[name].pack(fill="both", expand=True)
            self._seiten[name].refresh()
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
        if hasattr(self, "_vorschau_tree"):
            self._vorschau_tree.tag_configure(
                "gesetzt", background=mix(ui["surface"], ui["success"], 0.18))

    # --- Allgemein (inkl. Oberfläche) -----------------------------------
    def _build_general(self) -> None:
        frame = self._neue_seite(
            "Allgemein", "Allgemein",
            "Reihenfolge, Fotozuordnung und das Farbschema der Oberfläche. "
            "Farbänderungen wirken sofort.")

        grid = self._formular(frame)
        self.sort_var = tk.StringVar(value=self.settings.get("sort_order", "name"))
        self._zeile(grid, "Reihenfolge der Personen", ttk.Combobox(
            grid, textvariable=self.sort_var, state="readonly", width=14,
            values=("name", "excel", "dateiname")))
        self.threshold_var = tk.StringVar(value=str(self.settings.get("matching_threshold", 0.62)))
        self._zeile(grid, "Zuordnungsschwelle (0 bis 1)",
                    ttk.Entry(grid, textvariable=self.threshold_var, width=8))
        self.recursive_var = tk.BooleanVar(value=bool(self.settings.get("scan_recursive", True)))
        self._zeile(grid, "Foto-Ordner", ttk.Checkbutton(
            grid, text="Unterordner mit durchsuchen", variable=self.recursive_var))

        self._abschnitt(frame, "Oberfläche",
                        "Farbänderungen wirken sofort. „system“ folgt der Windows-Einstellung.")
        ui = resolve_ui(self.settings)
        grid = self._formular(frame)
        self.ui_preset_var = tk.StringVar(value=ui.get("preset", "hell"))
        preset = ttk.Combobox(grid, textvariable=self.ui_preset_var, state="readonly", width=14,
                              values=("hell", "dunkel", "system", "individuell"))
        preset.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())
        self._zeile(grid, "Voreinstellung", preset)
        self.ui_font_var = tk.StringVar(value=str(ui.get("font_size", 10)))
        entry = ttk.Entry(grid, textvariable=self.ui_font_var, width=6)
        entry.bind("<FocusOut>", lambda e: self._ui_preview())
        entry.bind("<Return>", lambda e: self._ui_preview())
        self._zeile(grid, "Schriftgröße (pt)", entry)

        farben = ttk.Frame(frame)
        farben.pack(fill="x", pady=SPACE["s"])
        farben.columnconfigure((1, 3), weight=1)
        self.ui_color_btns: dict[str, ColorButton] = {}
        for i, (key, label) in enumerate((
                ("background", "Hintergrund"), ("surface", "Karten"),
                ("primary", "Aktionsleiste"), ("title", "Titel"),
                ("accent", "Akzent"), ("accent_text", "Akzent (Text)"),
                ("text", "Text"), ("muted", "Text gedämpft"),
                ("entry_background", "Eingabefelder"), ("border", "Rahmen"),
                ("console_bg", "Protokoll"))):
            zeile, spalte = divmod(i, 2)
            ttk.Label(farben, text=label).grid(
                row=zeile, column=2 * spalte, sticky="w", padx=(0, SPACE["m"]), pady=SPACE["xs"])
            btn = ColorButton(farben, ui.get(key, "#000000"))
            btn.grid(row=zeile, column=2 * spalte + 1, sticky="w",
                     padx=(0, SPACE["l"]), pady=SPACE["xs"])
            btn.configure(command=self._ui_preview)
            self.ui_color_btns[key] = btn

        ttk.Button(frame, text="Auf Schema „hell“ zurücksetzen",
                   command=self._reset_appearance).pack(anchor="w", pady=SPACE["m"])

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
                                      height=6, selectmode="browse")
        self.logo_tree.heading("#0", text="Profil")
        self.logo_tree.heading("status", text="Logo")
        self.logo_tree.column("#0", width=150)
        self.logo_tree.column("status", width=70, anchor="center")
        self.logo_tree.pack(fill="both", expand=True)
        self.logo_tree.bind("<<TreeviewSelect>>", lambda e: self._logo_anzeigen())

        rechts = ttk.Frame(body)
        rechts.pack(side="left", fill="both", expand=True, padx=(SPACE["l"], 0))
        self.logo_preview = ttk.Label(rechts, anchor="center",
                                      text="(Profil auswählen)", relief="solid")
        self.logo_preview.pack(fill="both", expand=True, pady=(0, SPACE["s"]))
        btns = ttk.Frame(rechts)
        btns.pack(fill="x")
        ttk.Button(btns, text="Logo wählen …",
                   command=self._logo_waehlen).pack(side="left")
        ttk.Button(btns, text="Logo entfernen",
                   command=self._logo_entfernen).pack(side="left", padx=SPACE["s"])
        self.logo_info = wrap_label(ttk.Label(rechts, text="", style="Muted.TLabel"))
        self.logo_info.pack(fill="x", pady=(SPACE["s"], 0))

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
                                "Bitte zuerst ein Profil in der Liste auswählen.", parent=self)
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
                "Bitte eine gültige Bilddatei auswählen.", parent=self)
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
        grid = self._formular(frame)
        for key, label in (("nachname", "Nachname"), ("vorname", "Vorname"),
                           ("zugehoerigkeit", "Zugehörigkeit"),
                           ("personalnummer", "Personalnummer")):
            var = tk.StringVar(value=", ".join(self.settings.column_synonyms.get(key, [])))
            self.col_vars[key] = var
            self._zeile(grid, label, ttk.Entry(grid, textvariable=var), expand=True)

    # --- Berechtigungen (mit Excel-Live-Vorschau) -----------------------
    def _build_berechtigungen(self) -> None:
        """Zuordnungstabelle mit Excel-Live-Vorschau (Spalten/Werte auswählen)."""
        frame = self._neue_seite(
            "Berechtigungen", "Berechtigungen zuordnen",
            "Legen Sie fest, aus welcher Excel-Spalte jede Berechtigung gelesen "
            "wird und welche Zellwerte „gesetzt“ bzw. „nicht gesetzt“ bedeuten. "
            "Die Live-Vorschau zeigt die echten Daten – per Klick auf eine Spalte "
            "bzw. auf Werte wählen Sie aus und sehen sofort, wer welche "
            "Berechtigung hat.")
        def tabelle(parent, spalten, hoehe: int):
            wrap = ttk.Frame(parent)
            wrap.pack(fill="x")
            tv = ttk.Treeview(wrap, columns=[k for k, _t, _w in spalten],
                              show="headings", height=hoehe)
            for key, text, breite in spalten:
                tv.heading(key, text=text)
                tv.column(key, width=breite, minwidth=40, anchor="w")
            bar = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=bar.set)
            bar.pack(side="right", fill="y")
            tv.pack(side="left", fill="x", expand=True)
            return tv

        # 1) Zuordnungen ----------------------------------------------------
        self._abschnitt(frame, "Zuordnungen")
        tree = tabelle(frame, (("a", "Berechtigung", 180), ("b", "Spalte", 110),
                               ("c", "gesetzt", 90), ("d", "nicht gesetzt", 90),
                               ("e", "Text auf Karte", 160)), 4)

        self._b_var_name = tk.StringVar()
        self._b_var_spalte = tk.StringVar()
        self._b_var_gesetzt = tk.StringVar()
        self._b_var_nicht = tk.StringVar()
        self._b_var_anzeige = tk.StringVar()
        edit = ttk.Frame(frame)
        edit.pack(fill="x", pady=(SPACE["m"], 0))
        edit.columnconfigure((1, 3), weight=1, uniform="edit")
        self._berecht_spalten_box = ttk.Combobox(edit, textvariable=self._b_var_spalte, width=12)
        for i, (text, widget) in enumerate((
                ("Berechtigung", ttk.Entry(edit, textvariable=self._b_var_name, width=12)),
                ("Excel-Spalte", self._berecht_spalten_box),
                ("gesetzt-Werte", ttk.Entry(edit, textvariable=self._b_var_gesetzt, width=12)),
                ("nicht gesetzt", ttk.Entry(edit, textvariable=self._b_var_nicht, width=12)))):
            zeile, spalte = divmod(i, 2)
            ttk.Label(edit, text=text).grid(row=zeile, column=2 * spalte, sticky="w",
                                            padx=(0, SPACE["s"]), pady=SPACE["xs"])
            widget.grid(row=zeile, column=2 * spalte + 1, sticky="ew",
                        padx=(0, SPACE["l"] if spalte == 0 else 0), pady=SPACE["xs"])
        ttk.Label(edit, text="Text auf Karte").grid(row=2, column=0, sticky="w",
                                                    padx=(0, SPACE["s"]), pady=SPACE["xs"])
        anzeige = ttk.Entry(edit, textvariable=self._b_var_anzeige)
        anzeige.grid(row=2, column=1, columnspan=3, sticky="ew", pady=SPACE["xs"])
        Tooltip(anzeige, "Optional. Für das Feld „berechtigungen_liste“: Dieser Text steht auf "
                         "der Karte, wenn die Berechtigung zutrifft (leer = Name).")
        btns = ttk.Frame(frame)
        btns.pack(fill="x", pady=SPACE["s"])
        ttk.Button(btns, text="Hinzufügen / Ändern",
                   command=self._berecht_speichern).pack(side="left")
        ttk.Button(btns, text="Entfernen",
                   command=self._berecht_entfernen).pack(side="left", padx=SPACE["s"])

        # 2) Werte der gewählten Spalte -------------------------------------
        self._abschnitt(frame, "Werte der gewählten Spalte")
        self._werte_label = wrap_label(ttk.Label(frame, style="Muted.TLabel"))
        self._werte_label.pack(fill="x")
        self._werte_tree = tabelle(frame, (("w", "Wert", 160), ("n", "Anzahl", 70),
                                           ("b", "Bedeutung", 180)), 4)
        wbtns = ttk.Frame(frame)
        wbtns.pack(fill="x", pady=SPACE["s"])
        for text, modus in (("Als gesetzt", "gesetzt"), ("Als nicht gesetzt", "nicht"),
                            ("Standard", "standard")):
            ttk.Button(wbtns, text=text,
                       command=lambda m=modus: self._werte_markieren(m)).pack(
                side="left", padx=(0, SPACE["s"]))
        wrap_label(ttk.Label(
            frame, style="Muted.TLabel",
            text="Mehrfachauswahl möglich. „Standard“ = nicht gelistet: dann gelten "
                 "1/wahr/x/ja … als gesetzt.")).pack(fill="x")

        # 3) Excel-Live-Vorschau --------------------------------------------
        self._abschnitt(frame, "Excel-Live-Vorschau")
        toolbar = ttk.Frame(frame)
        toolbar.pack(fill="x", pady=(0, SPACE["s"]))
        ttk.Button(toolbar, text="Datei wählen …", command=self._vorschau_datei).pack(side="left")
        ttk.Button(toolbar, text="Aktualisieren",
                   command=self._vorschau_laden).pack(side="left", padx=SPACE["s"])
        ttk.Label(toolbar, text="Blatt").pack(side="left", padx=(SPACE["m"], SPACE["xs"]))
        self._blatt_var = tk.StringVar()
        self._blatt_box = ttk.Combobox(toolbar, textvariable=self._blatt_var,
                                       state="readonly", width=14)
        self._blatt_box.pack(side="left")
        self._blatt_box.bind("<<ComboboxSelected>>", lambda e: self._vorschau_aktualisieren())
        self._vorschau_info = ttk.Label(frame, style="Muted.TLabel")
        self._vorschau_info.pack(anchor="w")
        wrap_label(ttk.Label(
            frame, style="Muted.TLabel",
            text="Tipp: Eine Spalte in der Vorschau anklicken, um sie der gewählten "
                 "Berechtigung zuzuordnen. Gleichnamige Spalten werden "
                 "durchnummeriert (ja, ja (2), ja (3) …).")).pack(fill="x")

        v_frame = ttk.Frame(frame)
        v_frame.pack(fill="x")
        self._vorschau_tree = ttk.Treeview(v_frame, show="headings", height=6)
        vscroll_y = ttk.Scrollbar(v_frame, orient="vertical", command=self._vorschau_tree.yview)
        self._vorschau_tree.configure(yscrollcommand=vscroll_y.set)
        vscroll_y.pack(side="right", fill="y")
        self._vorschau_tree.pack(side="left", fill="x", expand=True)
        vscroll_x = ttk.Scrollbar(frame, orient="horizontal", command=self._vorschau_tree.xview)
        self._vorschau_tree.configure(xscrollcommand=vscroll_x.set)
        vscroll_x.pack(fill="x")
        self._vorschau_tree.bind("<Button-1>", self._vorschau_klick)
        self._vorschau_tree.bind("<Motion>", self._vorschau_cursor)
        self._ergebnis_label = wrap_label(ttk.Label(
            frame, text="Oben eine Berechtigung auswählen – die Spalte „✓“ zeigt, wer sie hat."))
        self._ergebnis_label.pack(fill="x", pady=(SPACE["s"], 0))
        wrap_label(ttk.Label(
            frame, style="Muted.TLabel",
            text="Welches Kästchen zu welcher Berechtigung gehört, legen Sie im "
                 "Layout-Konfigurator fest: Kreuz-Element anklicken und „Berechtigung“ wählen. "
                 "Alternativ zeigt das Element „Berechtigungsliste“ nur die zutreffenden "
                 "Berechtigungen lückenlos untereinander (Text: „Text auf Karte“).")
        ).pack(fill="x", pady=(SPACE["s"], 0))
        self._menu_farben()

        # ---- Logik ----
        source = self.settings.berechtigungen

        def refresh() -> None:
            tree.delete(*tree.get_children())
            for eintrag in source:
                tree.insert("", "end", values=(
                    eintrag.get("name", ""), eintrag.get("spalte", ""),
                    eintrag.get("gesetzt", ""), eintrag.get("nicht_gesetzt", ""),
                    eintrag.get("anzeige", "")))

        def on_select(_event=None) -> None:
            eintrag = self._berecht_auswahl()
            if eintrag is not None:
                self._b_var_name.set(eintrag.get("name", ""))
                self._b_var_spalte.set(eintrag.get("spalte", ""))
                self._b_var_gesetzt.set(eintrag.get("gesetzt", ""))
                self._b_var_nicht.set(eintrag.get("nicht_gesetzt", ""))
                self._b_var_anzeige.set(eintrag.get("anzeige", ""))
            self._vorschau_aktualisieren()

        tree.bind("<<TreeviewSelect>>", on_select)
        self.berecht_tree = tree
        self._berecht_refresh = refresh
        self._vorschau_blaetter = []
        self._vorschau_pfad = ""
        refresh()

    # --- Berechtigungen: Datenzugriff ----------------------------------
    def _berecht_auswahl(self):
        """Der Datensatz (dict) der in der Liste ausgewählten Berechtigung."""
        sel = self.berecht_tree.selection()
        if not sel:
            return None
        name = str(self.berecht_tree.item(sel[0], "values")[0])
        for eintrag in self.settings.berechtigungen:
            if str(eintrag.get("name", "")).strip() == name:
                return eintrag
        return None

    def _berecht_speichern(self) -> None:
        name = self._b_var_name.get().strip()
        spalte = self._b_var_spalte.get().strip()
        if not name or not spalte:
            messagebox.showwarning(
                "Berechtigungen",
                "Bitte sowohl den Namen der Berechtigung als auch ihre Excel-Spalte angeben.",
                parent=self,
            )
            return
        source = self.settings.berechtigungen
        eintrag = {
            "name": name,
            "spalte": spalte,
            "gesetzt": self._b_var_gesetzt.get().strip(),
            "nicht_gesetzt": self._b_var_nicht.get().strip(),
            "anzeige": self._b_var_anzeige.get().strip(),
        }
        for i, alt in enumerate(source):
            if str(alt.get("name", "")).strip().casefold() == name.casefold():
                source[i] = eintrag
                break
        else:
            source.append(eintrag)
        self.settings.save()
        self._berecht_refresh()
        self._berecht_waehlen(name)
        self._vorschau_aktualisieren()

    def _berecht_waehlen(self, name: str) -> None:
        """Wählt die Zuordnung mit diesem Namen in der Liste aus (nach dem Neuaufbau)."""
        for item in self.berecht_tree.get_children():
            if str(self.berecht_tree.item(item, "values")[0]).strip().casefold() \
                    == name.strip().casefold():
                self.berecht_tree.selection_set(item)
                self.berecht_tree.focus(item)
                break

    def _berecht_entfernen(self) -> None:
        source = self.settings.berechtigungen
        for item in self.berecht_tree.selection():
            name = str(self.berecht_tree.item(item, "values")[0])
            source[:] = [b for b in source
                         if str(b.get("name", "")).strip().casefold() != name.casefold()]
        self.settings.save()
        self._berecht_refresh()
        self._vorschau_aktualisieren()

    # --- Berechtigungen: Excel-Vorschau --------------------------------
    def _vorschau_spalte_bei(self, event) -> str | None:
        """Name der Excel-Spalte unter dem Mauszeiger (None: ✓-Spalte/Lücke)."""
        tree = self._vorschau_tree
        if tree.identify_region(event.x, event.y) not in ("heading", "cell"):
            return None
        try:
            nr = int(tree.identify_column(event.x).lstrip("#")) - 1   # 0 = ✓-Spalte
        except ValueError:
            return None
        kopf, _zeilen = self._vorschau_daten()
        if nr < 1 or nr - 1 >= len(kopf):
            return None
        return str(kopf[nr - 1]).strip() or None

    def _vorschau_cursor(self, event) -> None:
        klickbar = self._vorschau_spalte_bei(event) is not None
        self._vorschau_tree.configure(cursor="hand2" if klickbar else "")

    def _vorschau_klick(self, event):
        """Klick auf eine Spalte der Vorschau ordnet sie der Berechtigung zu."""
        spalte = self._vorschau_spalte_bei(event)
        if spalte is None:
            return None
        if not self._b_var_name.get().strip():
            self._ergebnis_label.configure(
                text="Zuerst oben eine Berechtigung auswählen oder einen Namen eingeben, "
                     "dann die Spalte anklicken.")
            return "break"
        self._b_var_spalte.set(spalte)
        self._berecht_speichern()
        return "break"

    def _vorschau_datei(self) -> None:
        pfad = filedialog.askopenfilename(
            parent=self, title="Mitarbeiter.xlsx wählen",
            filetypes=[("Excel-Dateien", "*.xlsx *.xlsm"), ("Alle Dateien", "*.*")])
        if pfad:
            self.settings.data["last_excel_path"] = pfad
            self._vorschau_laden()

    def _vorschau_laden(self, pfad: str = "") -> None:
        """Liest die Excel-Datei im Hintergrund (Netzlaufwerk, große Blätter)."""
        from ..excel_parser import lese_vorschau

        pfad = pfad or str(self.settings.get("last_excel_path", "") or "")
        self._vorschau_angefordert = True
        self._vorschau_auftrag += 1
        auftrag = self._vorschau_auftrag
        self._vorschau_blaetter = []
        self._vorschau_pfad = ""
        self._blatt_box.configure(values=[])
        self._blatt_var.set("")
        self._vorschau_aktualisieren()
        if not pfad:
            return
        self._vorschau_laedt = True
        self._vorschau_info.configure(text="Excel-Datei wird geladen …")

        def lesen():
            return lese_vorschau(pfad)

        def fertig(blaetter, fehler) -> None:
            if auftrag != self._vorschau_auftrag:
                return   # inzwischen wurde eine andere Datei gewählt
            self._vorschau_laedt = False
            if fehler is None:
                self._vorschau_blaetter, self._vorschau_pfad = blaetter, pfad
                namen = [b[0] for b in blaetter]
                self._blatt_box.configure(values=namen)
                self._blatt_var.set(namen[0] if namen else "")
            self._vorschau_aktualisieren()
            if fehler is not None:
                self._vorschau_info.configure(text="Excel-Datei nicht lesbar")
                self._ergebnis_label.configure(text=_lesefehler(fehler))

        run_in_background(self, lesen, fertig)

    def _vorschau_daten(self) -> tuple[list[str], list[list[str]]]:
        for name, kopf, zeilen in self._vorschau_blaetter:
            if name == self._blatt_var.get():
                return kopf, zeilen
        if self._vorschau_blaetter:
            return self._vorschau_blaetter[0][1], self._vorschau_blaetter[0][2]
        return [], []

    def _vorschau_aktualisieren(self) -> None:
        """Vorschau neu zeichnen: alle Spalten + Ergebnis der Auswahl."""
        from ..excel_parser import spalte_index, wert_ist_gesetzt

        tree = self._vorschau_tree
        tree.delete(*tree.get_children())
        kopf, zeilen = self._vorschau_daten()
        eintrag = self._berecht_auswahl()
        name = str(eintrag.get("name", "")) if eintrag else ""
        spalte = str(eintrag.get("spalte", "") or "").strip() if eintrag else ""

        tree.configure(columns=("res",) + tuple(f"c{i}" for i in range(len(kopf))))
        kurz = (name[:18] + "…") if len(name) > 18 else name
        tree.heading("res", text=("✓ " + kurz) if kurz else "✓")
        tree.column("res", width=70, anchor="center", stretch=False)
        idx = spalte_index(kopf, spalte) if spalte else None
        for i, k in enumerate(kopf):
            tree.heading(f"c{i}", text=("▶ " if i == idx else "") + (k or f"Spalte{i + 1}"))
            tree.column(f"c{i}", width=100, minwidth=60, stretch=False)

        if self._vorschau_pfad:
            info = Path(self._vorschau_pfad).name
            if eintrag is not None and spalte and idx is None:
                info += f"  –  Spalte „{spalte}“ nicht gefunden!"
            self._vorschau_info.configure(text=info)
        else:
            self._vorschau_info.configure(text="keine Excel-Datei geladen")

        treffer = 0
        for reihe in zeilen:
            wert_zelle = reihe[idx] if (idx is not None and idx < len(reihe)) else ""
            gesetzt = bool(eintrag) and idx is not None and wert_ist_gesetzt(wert_zelle, eintrag)
            if gesetzt:
                treffer += 1
            tree.insert("", "end",
                        values=("✓" if gesetzt else "",) + tuple(reihe),
                        tags=("gesetzt",) if gesetzt else ())
        if eintrag is not None:
            self._ergebnis_label.configure(
                text=f"„{name}“ ist bei {treffer} von {len(zeilen)} angezeigten "
                     f"Personen gesetzt.")
        else:
            self._ergebnis_label.configure(
                text="Oben eine Berechtigung auswählen – die Spalte „✓“ zeigt, wer sie hat.")

        # Spaltenauswahl an die Vorschau anpassen
        angebot = sorted({str(k) for _n, spalten, _z in self._vorschau_blaetter for k in spalten if k})
        self._berecht_spalten_box.configure(values=angebot)
        self._werte_fuellen()

    # --- Berechtigungen: Werte zuordnen ---------------------------------
    def _werte_fuellen(self) -> None:
        """Werte der gewählten Spalte mit ihrer Bedeutung auflisten."""
        from ..excel_parser import spalte_index, spaltenwerte, wert_ist_gesetzt

        tree = self._werte_tree
        tree.delete(*tree.get_children())
        eintrag = self._berecht_auswahl()
        if eintrag is None:
            self._werte_label.configure(text="Zuerst oben eine Zuordnung auswählen.")
            return
        spalte = str(eintrag.get("spalte", "") or "").strip()
        kopf, zeilen = self._vorschau_daten()
        idx = spalte_index(kopf, spalte) if spalte else None
        self._werte_label.configure(text=f"Spalte „{spalte or '–'}“")
        if idx is None:
            return
        gesetzt_liste = {w.strip().casefold()
                         for w in str(eintrag.get("gesetzt", "") or "").split(",") if w.strip()}
        nicht_liste = {w.strip().casefold()
                       for w in str(eintrag.get("nicht_gesetzt", "") or "").split(",") if w.strip()}
        for wert, anzahl in spaltenwerte(zeilen, idx):
            key = wert.casefold()
            explizit = key in gesetzt_liste or key in nicht_liste
            if wert_ist_gesetzt(wert, eintrag):
                bedeutung = "gesetzt" if explizit else "gesetzt (Standard)"
            else:
                bedeutung = "nicht gesetzt" if explizit else "nicht gesetzt (Standard)"
            tree.insert("", "end",
                        values=(wert if wert else "(leer)", anzahl, bedeutung))

    def _werte_markieren(self, modus: str) -> None:
        """Markierte Werte „gesetzt“/„nicht gesetzt“/„Standard“ zuordnen."""
        eintrag = self._berecht_auswahl()
        if eintrag is None:
            return
        anzeige = [str(self._werte_tree.item(i, "values")[0])
                   for i in self._werte_tree.selection()]
        if not anzeige:
            return
        gesetzt = [w.strip() for w in str(eintrag.get("gesetzt", "") or "").split(",") if w.strip()]
        nicht = [w.strip() for w in str(eintrag.get("nicht_gesetzt", "") or "").split(",") if w.strip()]
        for zelle in anzeige:
            wert = "" if zelle == "(leer)" else zelle
            key = wert.casefold()
            gesetzt = [w for w in gesetzt if w.casefold() != key]
            nicht = [w for w in nicht if w.casefold() != key]
            if not wert:
                continue
            if modus == "gesetzt":
                gesetzt.append(wert)
            elif modus == "nicht":
                nicht.append(wert)
        eintrag["gesetzt"] = ", ".join(gesetzt)
        eintrag["nicht_gesetzt"] = ", ".join(nicht)
        self.settings.save()
        self._b_var_gesetzt.set(eintrag["gesetzt"])
        self._b_var_nicht.set(eintrag["nicht_gesetzt"])
        self._berecht_refresh()
        self._vorschau_aktualisieren()

    # --- Ausgabe --------------------------------------------------------
    def _build_output(self) -> None:
        frame = self._neue_seite(
            "Ausgabe", "Ausgabe",
            "Dateinamen, Seitenraster, Schnittmarken und Druckoptionen "
            "der PDF-/CSV-Ausgabe.")
        out = self.settings.output
        self.out_vars: dict[str, tk.StringVar] = {}
        self.out_checks: dict[str, tk.BooleanVar] = {}
        self._abschnitt(frame, "Dateien")
        grid = self._formular(frame)

        def entry_row(label: str, key: str, width: int = 8) -> None:
            var = tk.StringVar(value=str(out.get(key, "")))
            self.out_vars[key] = var
            self._zeile(grid, label, ttk.Entry(grid, textvariable=var, width=width))

        def check_row(label: str, key: str) -> None:
            var = tk.BooleanVar(value=bool(out.get(key, False)))
            self.out_checks[key] = var
            self._zeile(grid, label, ttk.Checkbutton(grid, text="aktiv", variable=var))

        entry_row("Vorderseite", "front_filename", 24)
        entry_row("Rückseite", "back_filename", 24)
        entry_row("Kombiniertes PDF", "combined_filename", 24)
        entry_row("Status-CSV", "status_filename", 24)
        check_row("Kombiniertes PDF erzeugen", "combined_pdf")
        check_row("Status-CSV schreiben", "auto_status_csv")
        check_row("Einzeldateien pro Person", "single_files")
        self.single_format_var = tk.StringVar(value=str(out.get("single_format", "pdf")))
        self._zeile(grid, "Format Einzeldateien", ttk.Combobox(
            grid, textvariable=self.single_format_var, state="readonly", width=8,
            values=("pdf", "png")))
        self.target_dir_var = tk.StringVar(value=str(out.get("target_dir", "")))
        self._zeile(grid, "Zielordner (leer = Hauptfenster)",
                    ttk.Entry(grid, textvariable=self.target_dir_var, width=12),
                    ttk.Button(grid, text="Wählen …", command=self._browse_target), expand=True)

        self._abschnitt(frame, "Seite und Druck")
        grid = self._formular(frame)
        self.page_format_var = tk.StringVar(value=str(out.get("page_format", "A4")))
        self._zeile(grid, "Seitenformat", ttk.Combobox(
            grid, textvariable=self.page_format_var, state="readonly", width=8,
            values=("A4", "A5", "A6", "card", "custom")))
        custom = out.get("page_custom_mm", [210.0, 297.0])
        self.page_w_var = tk.StringVar(value=str(custom[0]))
        self.page_h_var = tk.StringVar(value=str(custom[1]))
        self._zeile(grid, "Eigenes Format B × H (mm)",
                    ttk.Entry(grid, textvariable=self.page_w_var, width=7),
                    ttk.Entry(grid, textvariable=self.page_h_var, width=7))
        entry_row("Karten pro Reihe (0 = auto)", "cards_per_row", 6)
        entry_row("Karten pro Spalte (0 = auto)", "cards_per_col", 6)
        entry_row("Rand (mm)", "margin_mm", 6)
        entry_row("Abstand (mm)", "gap_mm", 6)
        entry_row("Auflösung (dpi)", "dpi", 6)
        check_row("Schnittmarken", "crop_marks")
        entry_row("Länge Schnittmarken (mm)", "crop_marks_len_mm", 6)
        self.mirror_var = tk.StringVar(value=str(out.get("mirror_back", "none")))
        self._zeile(grid, "Rückseite für Duplexdruck", ttk.Combobox(
            grid, textvariable=self.mirror_var, state="readonly", width=12,
            values=("none", "long_edge", "short_edge")))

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
        grid = self._formular(frame)
        self.log_level_var = tk.StringVar(value=str(self.settings.get("log_level", "INFO")))
        self._zeile(grid, "Logstufe", ttk.Combobox(
            grid, textvariable=self.log_level_var, state="readonly", width=12,
            values=("DEBUG", "INFO", "WARNING", "ERROR")))

    # --- Übernehmen / Zurücksetzen --------------------------------------
    def _apply(self) -> None:
        s = self.settings
        s.data["berechtigungen"] = [dict(eintrag) for eintrag in s.berechtigungen]
        if not system_high_contrast_ui():   # Systemfarben nicht dauerhaft übernehmen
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
            self.destroy()   # NICHT close(): das schriebe die alten Werte zurück

    def close(self) -> None:
        try:
            self._apply()
            if not self.settings.save():
                raise OSError("Die Datei settings.json ist nicht beschreibbar.")
        except Exception as exc:
            get_logger().error("Einstellungen nicht gespeichert: %s\n%s",
                               exc, traceback.format_exc())
            messagebox.showerror(
                "Einstellungen", f"Die Einstellungen konnten nicht gespeichert werden:\n{exc}",
                parent=self)
        self.destroy()
        if self._theme_cb:
            self._theme_cb()


class SelfTestDialog(tk.Toplevel):
    """Startet den Self-Test und zeigt den Ergebnisbericht an."""

    def __init__(self, master, autorun: bool = True):
        super().__init__(master)
        self.withdraw()
        self.title("Self-Test")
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
        show_window(self, master, 720, 520, 520, 320)
        if autorun:
            self.run()

    def run(self) -> None:
        self.start_btn.configure(state="disabled")
        self.status_label.configure(text="Self-Test läuft …")
        self.text.delete("1.0", "end")
        self.text.insert("end", "Self-Test läuft, bitte warten …\n")

        def work() -> str:
            from ..selftest import run_selftest

            return run_selftest().to_text()

        def fertig(text, fehler) -> None:
            if fehler is not None:
                text = "Self-Test abgebrochen:\n" + "".join(traceback.format_exception(fehler))
            self._done(text)

        run_in_background(self, work, fertig)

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
