"""Layout-Konfigurator: grafische Bearbeitung von Vorder- und Rückseite.

- Live-Vorschau (Vorder-/Rückseite), Elemente per Maus verschiebbar
  (Drag & Drop) und exakt per Eingabefeld (mm/px) einstellbar.
- Elementtypen: Text, Feld aus der Mitarbeiter.xlsx, Bild, Foto-Fenster,
  Rechteck, Ellipse, Linie – hinzufügen, entfernen, duplizieren, sortieren.
- Pro Element: Position, Größe, Abstände, Ausrichtung, Schriftart/-größe/
  -farbe, Zeilenumbruch, Rundung, Rahmen, Sichtbarkeit.
- Kartengröße frei wählbar (Vorlage CR80), Foto-Fenster mit Augenhöhe und
  Kopfabstand für den automatischen Zuschnitt.
- Änderungen werden automatisch im Profil gespeichert.
"""

from __future__ import annotations

import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..excel_parser import norm_key
from ..models import DYNAMIC_FIELDS, CardLayout, LayoutElement, Person
from ..profiles_io import export_layout, import_layout, save_profile
from ..rendering import _is_wahrwert as _ist_wahr
from ..rendering import available_font_families, render_side
from . import theme as theme_mod
from .common import ColorButton, ScrollFrame, Tooltip, mm_to_px_str, wrap_label
from .dpi import scale_factor
from .guides import abstands_hinweise, nachbar_kanten, referenz_abstaende, schnapp_achse
from .theme import SPACE, mix
from .windows import on_mousewheel, show_window

CARD_PRESETS = {
    "CR80 (85,6 x 53,98 mm)": (85.6, 53.98),
    "A4 (210 x 297 mm)": (210.0, 297.0),
    "A6 (105 x 148 mm)": (105.0, 148.0),
    "DIN lang (210 x 105 mm)": (210.0, 105.0),
}

ALIGN_VALUES = ("left", "center", "right")
VALIGN_VALUES = ("top", "middle", "bottom")
ELEMENT_LABELS = {
    "text": "Text", "field": "Feld (Excel)", "image": "Bild",
    "logo": "Logo (Profil)", "photo": "Foto-Fenster", "kreuz": "Kreuz (Berechtigung)",
    "rect": "Rechteck", "ellipse": "Ellipse", "line": "Linie",
}

PREVIEW_DPI = 96

# Symbole und Kurznamen für Elementpalette und Ebenenliste (Canva-Stil)
ICONS = {
    "text": "T", "field": "≡", "image": "▤", "logo": "◈", "photo": "▣",
    "kreuz": "☒", "rect": "▭", "ellipse": "◯", "line": "╱",
    "berechtigungsliste": "☰",
}
LISTE_FELD = "berechtigungen_liste"
PALETTE_LABELS = {
    "text": "Text", "field": "Feld", "image": "Bild", "logo": "Logo",
    "photo": "Foto", "kreuz": "Kreuz", "rect": "Rechteck", "ellipse": "Ellipse",
    "line": "Linie", "berechtigungsliste": "Berechtigungen",
}
HANDLE_CURSORS = {
    "nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw",
    "n": "sb_v_double_arrow", "s": "sb_v_double_arrow",
    "w": "sb_h_double_arrow", "e": "sb_h_double_arrow",
}
HANDLE_PX = 5          # halbe Kantenlänge der Anfasser
MIN_SIZE_MM = 0.5
CANVAS_MARGIN = 48     # Platz um die Karte für Anfasser und Mini-Leiste
STATIC_CROSS_FIELD_LABEL = "— statisch —"

# Eigenschaftszeilen je Elementtyp (entspricht dem, was rendering.py auswertet)
ROWS_ALL = ("h_pos", "pos", "size", "px", "align_card", "visible")
_TEXT_ROWS = ("h_content", "text", "field", "h_font", "font_family", "font_size", "style",
              "align", "valign", "wrap", "line_spacing", "padding", "h_look", "color")
_SHAPE_ROWS = ("h_look", "fill", "border", "border_width")
ROWS_BY_TYPE = {
    "text": _TEXT_ROWS,
    "field": _TEXT_ROWS,
    "image": ("h_content", "src"),
    "photo": ("h_look", "border", "border_width", "radius"),
    "kreuz": ("h_content", "field", "marke", "checked", "color", "radius", *_SHAPE_ROWS),
    "rect": (*_SHAPE_ROWS, "radius"),
    "ellipse": _SHAPE_ROWS,
    "line": _SHAPE_ROWS,
}


def _num(value: float) -> str:
    return f"{round(float(value), 2):g}"


class _Zahl:
    """Zahleneingabe mit den Methoden get_float/set."""

    def __init__(self, var: tk.StringVar):
        self.var = var

    def get_float(self, default: float = 0.0) -> float:
        try:
            return float(self.var.get().strip().replace(",", "."))
        except ValueError:
            return default

    def set(self, value) -> None:
        self.var.set(str(value))
LEGACY_LIST_FIELDS = ("flex_items", "kuerzel", "kuerzel_klartext")


class LayoutConfigurator(tk.Toplevel):
    """Fenster zur grafischen Layout-Bearbeitung."""

    def __init__(self, master, profile, settings, on_saved=None):
        super().__init__(master)
        self.withdraw()
        self._syncing = False
        self.profile = profile
        self.settings = settings
        self.on_saved = on_saved
        self.layout: CardLayout = profile.active_layout()
        self.side = "front"
        self.selected: LayoutElement | None = None
        self._loading_props = False
        self._profil_logo = None
        try:
            from ..profiles_io import load_profile_logo

            self._profil_logo = load_profile_logo(profile)
        except Exception:
            self._profil_logo = None
        self._drag_pushed = False
        self._drag_hinweise: list = []   # Canva-Abstandshilfen während des Ziehens
        self._drag_mode: str | None = None    # "move" oder Anfasser (nw, n, ne, …)
        self._press: tuple[float, float] | None = None
        self._press_rect: tuple[float, float, float, float] = (0, 0, 0, 0)
        self._hover: LayoutElement | None = None
        self._pxmm = PREVIEW_DPI / 25.4        # Pixel je mm in der Vorschau
        self._origin = (0, 0)
        self._render_key: tuple | None = None
        self._photo_ref = None      # Referenz gegen Garbage-Collection
        self._sample_photo = None
        # Undo/Redo (Snapshot-basiert) und Raster/Einrasten
        self._undo_stack: list[dict] = []
        self._redo_stack: list[dict] = []
        self._snap_time = 0.0
        self.snap_var = tk.BooleanVar(master=self, value=True)

        self.title(f"Layout-Konfigurator – {profile.name}")
        self._build_ui()
        self._load_sample_photo()
        self._refresh_element_list()
        self._redraw()
        self.protocol("WM_DELETE_WINDOW", self.close)

        # Nicht transient, damit der Editor maximierbar bleibt.
        show_window(self, master, 1240, 760, 900, 520, transient=False)

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        gap, side = SPACE["s"], SPACE["m"]
        px = scale_factor(self)

        # --- Kopfzeile: Layout, Seite, Rückgängig, Speichern ------------------
        top = ttk.Frame(self)
        top.pack(fill="x", padx=side, pady=side)
        ttk.Label(top, text="Layout").pack(side="left")
        self.name_var = tk.StringVar(value=self.layout.name)
        ttk.Entry(top, textvariable=self.name_var, width=20).pack(side="left", padx=gap)
        manage = ttk.Menubutton(top, text="Verwalten")
        menu = tk.Menu(manage, tearoff=0)
        for text, cmd in (("Neues Layout", self._new_layout), ("Duplizieren", self._dup_layout),
                          ("Importieren …", self._import_layout),
                          ("Exportieren …", self._export_layout), (None, None),
                          ("Löschen …", self._del_layout)):
            if text is None:
                menu.add_separator()
            else:
                menu.add_command(label=text, command=cmd)
        manage["menu"] = menu
        manage.pack(side="left")
        seite = ttk.Frame(top)
        seite.pack(side="left", padx=(side * 2, 0))
        self.side_var = tk.StringVar(value="front")
        for text, value in (("Vorderseite", "front"), ("Rückseite", "back")):
            ttk.Radiobutton(seite, text=text, variable=self.side_var, value=value,
                            style="Segment.Toolbutton",
                            command=self._on_side).pack(side="left")
        self.undo_btn = ttk.Button(top, text="↶", width=3, style="Tool.TButton",
                                   command=self.undo)
        self.undo_btn.pack(side="left", padx=(side * 2, 2))
        self.redo_btn = ttk.Button(top, text="↷", width=3, style="Tool.TButton",
                                   command=self.redo)
        self.redo_btn.pack(side="left")
        Tooltip(self.undo_btn, "Rückgängig (Strg+Z)")
        Tooltip(self.redo_btn, "Wiederholen (Strg+Y)")
        raster = ttk.Checkbutton(top, text="Raster", variable=self.snap_var,
                                 command=self._redraw)
        raster.pack(side="left", padx=side)
        Tooltip(raster, "Raster anzeigen und Elemente auf 1 mm einrasten")
        ttk.Button(top, text="Schließen", command=self.close).pack(side="right")
        ttk.Button(top, text="Speichern", style="Accent.TButton",
                   command=self.save).pack(side="right", padx=gap)

        # --- Drei Spalten: Palette + Ebenen | Arbeitsfläche | Eigenschaften -----
        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, padx=side, pady=(0, side))
        main.columnconfigure(0, minsize=int(210 * px))
        main.columnconfigure(1, weight=1)
        main.columnconfigure(2, minsize=int(310 * px))
        main.rowconfigure(0, weight=1)

        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew")
        ttk.Label(left, text="Hinzufügen", style="Section.TLabel").pack(anchor="w")
        self.new_type_var = tk.StringVar(value="text")
        palette = ttk.Frame(left)
        palette.pack(fill="x", pady=(gap, side))
        palette.columnconfigure((0, 1), weight=1, uniform="palette")
        for i, key in enumerate([*ELEMENT_LABELS, "berechtigungsliste"]):
            knopf = ttk.Button(palette, text=f"{ICONS[key]}  {PALETTE_LABELS[key]}", width=1,
                               style="Palette.TButton",
                               command=lambda k=key: self._add_type(k))
            if key == "berechtigungsliste":      # breiter Knopf in eigener Zeile
                knopf.configure(text=f"{ICONS[key]}  Berechtigungsliste")
                knopf.grid(row=i // 2 + i % 2, column=0, columnspan=2, sticky="ew",
                           padx=1, pady=1)
            else:
                knopf.grid(row=i // 2, column=i % 2, sticky="ew", padx=1, pady=1)
            Tooltip(knopf, "Berechtigungsliste: zeigt nur zutreffende Berechtigungen, "
                           "lückenlos untereinander ab oben"
                    if key == "berechtigungsliste" else f"{ELEMENT_LABELS[key]} hinzufügen")
        ttk.Label(left, text="Ebenen", style="Section.TLabel").pack(anchor="w")
        self.listbox = tk.Listbox(left, height=4, width=1, exportselection=False,
                                  highlightthickness=0, activestyle="none")
        self.listbox.pack(fill="both", expand=True, pady=(gap, 0))
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._on_select())
        wrap_label(ttk.Label(
            left, style="Muted.TLabel",
            text="Oben = vorne. Pfeiltasten verschieben, Entf löscht, Strg+D dupliziert."
        )).pack(fill="x", pady=(gap, 0))

        center = ttk.Frame(main)
        center.grid(row=0, column=1, sticky="nsew", padx=side)
        self.canvas = tk.Canvas(center, width=1, height=1, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Leave>", self._on_canvas_leave)
        self.canvas.bind("<Double-Button-1>", self._on_canvas_double)
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-Shift-Z>", lambda e: self.redo())
        self.bind("<Control-d>", self._key_duplicate)
        self.bind("<Delete>", self._key_delete)
        self.bind("<Escape>", self._key_escape)
        for taste, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            self.bind(f"<{taste}>", lambda e, a=dx, b=dy: self._key_nudge(e, a, b, 1.0))
            self.bind(f"<Shift-{taste}>", lambda e, a=dx, b=dy: self._key_nudge(e, a, b, 5.0))
        self._update_undo_buttons()

        # Schwebende Mini-Leiste am ausgewählten Element (wie in Canva)
        self._float = tk.Frame(self.canvas, bd=1, relief="solid")
        self._float.ui_key = "surface"
        for text, tip, cmd in (
                ("⧉", "Duplizieren (Strg+D)", self._dup_element),
                ("▲", "Eine Ebene nach vorn", lambda: self._move_element(1)),
                ("▼", "Eine Ebene nach hinten", lambda: self._move_element(-1)),
                ("✕", "Löschen (Entf)", self._del_element)):
            knopf = ttk.Button(self._float, text=text, width=3, style="Tool.TButton",
                               command=cmd)
            knopf.pack(side="left", padx=1, pady=1)
            Tooltip(knopf, tip)

        self._tabs = ttk.Notebook(main)
        self._tabs.grid(row=0, column=2, sticky="nsew")
        element_tab, card_tab = ScrollFrame(self._tabs), ScrollFrame(self._tabs)
        self._tabs.add(element_tab, text="Element")
        self._tabs.add(card_tab, text="Karte und Foto")
        self._build_card_settings(card_tab.inner)
        self._property_scroll = element_tab
        self.property_canvas = element_tab.canvas
        self._build_properties(element_tab.inner)

    def _build_card_settings(self, parent) -> None:
        """Karteneinstellungen (selten gebraucht, daher eigener Reiter)."""
        form = ttk.Frame(parent)
        form.pack(fill="x", padx=SPACE["m"], pady=SPACE["m"])
        form.columnconfigure(1, weight=1)
        zeile = [0]

        def row(text: str, widget: tk.Widget, unit: str = "") -> None:
            ttk.Label(form, text=text).grid(row=zeile[0], column=0, sticky="w",
                                            pady=SPACE["xs"], padx=(0, SPACE["m"]))
            widget.grid(row=zeile[0], column=1, sticky="ew", pady=SPACE["xs"])
            ttk.Label(form, text=unit).grid(row=zeile[0], column=2, sticky="w", padx=SPACE["s"])
            zeile[0] += 1

        def section(text: str) -> None:
            ttk.Label(form, text=text, style="Section.TLabel").grid(
                row=zeile[0], column=0, columnspan=3, sticky="w", pady=(SPACE["l"], SPACE["xs"]))
            zeile[0] += 1

        self.preset_var = tk.StringVar(value="CR80 (85,6 x 53,98 mm)")
        preset = ttk.Combobox(form, textvariable=self.preset_var, width=12,
                              values=list(CARD_PRESETS), state="readonly")
        preset.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())
        row("Format", preset)
        for attr, text, key, default in (("card_w", "Breite", "width_mm", 85.6),
                                         ("card_h", "Höhe", "height_mm", 53.98)):
            var = tk.StringVar(value=str(self.layout.card.get(key, default)))
            entry = ttk.Entry(form, textvariable=var, width=8)
            entry.bind("<Return>", lambda e: self._apply_card_size())
            entry.bind("<FocusOut>", lambda e: self._apply_card_size())
            setattr(self, attr, _Zahl(var))
            row(text, entry, "mm")
        self.card_bg_btn = ColorButton(form, self.layout.card.get("background", "#ffffff"),
                                       command=self._apply_card_look)
        row("Kartenfarbe", self.card_bg_btn)
        self.card_radius_var = tk.StringVar(
            value=f"{float(self.layout.card.get('corner_radius_mm', 0.0)):.1f}")
        row("Eckenrundung", ttk.Entry(form, textvariable=self.card_radius_var, width=8), "mm")
        self.card_radius_var.trace_add("write", lambda *_a: self._apply_card_look())
        self.back_format_var = tk.StringVar(value=self.layout.back_format)
        back = ttk.Combobox(form, textvariable=self.back_format_var, width=12,
                            values=("auto", "flex", "laenderbahn"), state="readonly")
        back.bind("<<ComboboxSelected>>", lambda e: self._apply_back_format())
        row("Rückseiten-Art", back)

        section("Foto-Zuschnitt")
        pw = self.layout.photo_window
        for attr, text, key, default, factor, unit in (
                ("eye_var", "Augenhöhe", "eye_height_ratio", 0.42, 100, "%"),
                ("head_var", "Kopfabstand", "head_margin_mm", 3.0, 1, "mm"),
                ("fill_var", "Gesichtshöhe", "face_fill_ratio", 0.7, 100, "%")):
            var = tk.StringVar(value=f"{float(pw.get(key, default)) * factor:g}")
            setattr(self, attr, var)
            row(text, ttk.Entry(form, textvariable=var, width=8), unit)
            var.trace_add("write", lambda *_a: self._apply_photo_window())

    def _build_properties(self, parent) -> None:
        self.props = {}
        self._cross_field_choice_map: dict[str, str] = {}
        self.prop_rows: dict[str, ttk.Frame] = {}
        self.prop_labels: dict[str, ttk.Label] = {}
        self._row_order: list[str] = []
        gap = SPACE["s"]

        frame = ttk.Frame(parent)
        frame.pack(fill="x", padx=SPACE["m"], pady=SPACE["s"])
        self.props["type_label"] = ttk.Label(frame, style="Title.TLabel")
        self.props["type_label"].pack(anchor="w")
        self._hint = wrap_label(ttk.Label(
            frame, style="Muted.TLabel",
            text="Ein Element in der Liste oder in der Vorschau anklicken."))

        def new_row(key: str) -> ttk.Frame:
            r = ttk.Frame(frame)
            self.prop_rows[key] = r
            self._row_order.append(key)
            return r

        def heading(key: str, text: str) -> None:
            ttk.Label(new_row(key), text=text, style="Section.TLabel").pack(
                anchor="w", pady=(SPACE["m"], 0))

        def row(key: str, label: str, widget_factory, extra=None) -> tk.Widget:
            r = new_row(key)
            label_widget = ttk.Label(r, text=label, width=14, anchor="w")
            label_widget.pack(side="left")
            self.prop_labels[key] = label_widget
            widget = widget_factory(r)
            if isinstance(widget, (ttk.Entry, ttk.Combobox)):
                widget.pack(side="left", fill="x", expand=True)
            else:
                widget.pack(side="left")
            if extra:
                extra(r).pack(side="left", padx=gap)
            return widget

        def pair(key: str, items) -> None:
            r = new_row(key)
            r.columnconfigure((1, 3), weight=1, uniform="pair")
            for col, (prop, text) in enumerate(items):
                ttk.Label(r, text=text).grid(row=0, column=2 * col, padx=(0, gap))
                self.props[prop] = ttk.Entry(r, width=5)
                self.props[prop].grid(row=0, column=2 * col + 1, sticky="ew",
                                      padx=(0, SPACE["m"]))

        heading("h_pos", "Position und Größe (mm)")
        pair("pos", (("x", "X"), ("y", "Y")))
        pair("size", (("w", "B"), ("h", "H")))
        self.px_label = ttk.Label(new_row("px"), style="Muted.TLabel")
        self.px_label.pack(anchor="w")

        ausrichten = new_row("align_card")
        ttk.Label(ausrichten, text="Auf Karte ausrichten", style="Muted.TLabel").pack(anchor="w")
        raster_frame = ttk.Frame(ausrichten)
        raster_frame.pack(fill="x", pady=(SPACE["xs"], 0))
        raster_frame.columnconfigure((0, 1, 2), weight=1, uniform="ausrichten")
        for i, (text, achse, wo) in enumerate((
                ("Links", "x", "start"), ("Mitte", "x", "mitte"), ("Rechts", "x", "ende"),
                ("Oben", "y", "start"), ("Mitte", "y", "mitte"), ("Unten", "y", "ende"))):
            ttk.Button(raster_frame, text=text, width=1, style="Tool.TButton",
                       command=lambda a=achse, w=wo: self._align_to_card(a, w)
                       ).grid(row=i // 3, column=i % 3, sticky="ew", padx=1, pady=1)

        heading("h_content", "Inhalt")
        self.props["text"] = row("text", "Text", lambda r: ttk.Entry(r, width=8))
        self.props["field"] = row("field", "Feld", lambda r: ttk.Combobox(
            r, width=8, values=self._field_values()))
        self.props["src"] = row("src", "Bilddatei", lambda r: ttk.Entry(r, width=8))
        self.props["marke"] = row("marke", "Marke", lambda r: ttk.Combobox(
            r, width=8, values=("kreuz", "haken", "punkt")))
        self.props["checked_var"] = tk.BooleanVar(value=False)
        self.props["checked_box"] = row("checked", "Standard", lambda r: ttk.Checkbutton(
            r, text="gesetzt", variable=self.props["checked_var"]))

        heading("h_font", "Schrift")
        self.props["font_family"] = row("font_family", "Schriftart", lambda r: ttk.Combobox(
            r, width=8, values=available_font_families()))
        self.props["font_size_pt"] = row("font_size", "Größe (pt)",
                                         lambda r: ttk.Entry(r, width=8))
        self.props["bold_var"] = tk.BooleanVar(value=False)
        self.props["italic_var"] = tk.BooleanVar(value=False)
        row("style", "Schnitt", lambda r: ttk.Checkbutton(
            r, text="fett", variable=self.props["bold_var"]),
            lambda r: ttk.Checkbutton(r, text="kursiv", variable=self.props["italic_var"]))
        self.props["align"] = row("align", "Ausrichtung", lambda r: ttk.Combobox(
            r, values=ALIGN_VALUES, width=8, state="readonly"))
        self.props["valign"] = row("valign", "Vertikal", lambda r: ttk.Combobox(
            r, values=VALIGN_VALUES, width=8, state="readonly"))
        self.props["wrap_var"] = tk.BooleanVar(value=True)
        row("wrap", "Umbruch", lambda r: ttk.Checkbutton(
            r, text="aktiv", variable=self.props["wrap_var"]))
        self.props["line_spacing"] = row("line_spacing", "Zeilenabstand",
                                         lambda r: ttk.Entry(r, width=8))
        self.props["padding_mm"] = row("padding", "Innenabstand", lambda r: ttk.Entry(r, width=8))

        heading("h_look", "Farbe und Rahmen")
        self.props["color_btn"] = row("color", "Textfarbe", lambda r: ColorButton(r, "#000000"))

        def empty(key: str):
            return lambda r: ttk.Button(
                r, text="Ohne", command=lambda: (self.props[key].set(""), self._apply_props()))

        self.props["fill_btn"] = row("fill", "Füllfarbe",
                                     lambda r: ColorButton(r, "", allow_empty=True),
                                     empty("fill_btn"))
        self.props["border_btn"] = row("border", "Rahmenfarbe",
                                       lambda r: ColorButton(r, "", allow_empty=True),
                                       empty("border_btn"))
        self.props["border_width_mm"] = row("border_width", "Rahmenstärke",
                                            lambda r: ttk.Entry(r, width=8))
        self.props["corner_radius_mm"] = row("radius", "Rundung", lambda r: ttk.Entry(r, width=8))

        self.props["visible_var"] = tk.BooleanVar(value=True)
        row("visible", "Sichtbar", lambda r: ttk.Checkbutton(
            r, text="sichtbar", variable=self.props["visible_var"]))

        for key in ("x", "y", "w", "h", "text", "src", "font_size_pt",
                    "line_spacing", "padding_mm", "border_width_mm", "corner_radius_mm"):
            widget = self.props[key]
            widget.bind("<Return>", lambda e: self._apply_props())
            widget.bind("<FocusOut>", lambda e: self._apply_props())
        for key in ("field", "font_family", "align", "valign", "marke"):
            self.props[key].bind("<<ComboboxSelected>>", lambda e: self._apply_props())
        for key in ("bold_var", "italic_var", "wrap_var", "visible_var", "checked_var"):
            self.props[key].trace_add("write", lambda *_a: self._apply_props())
        for key in ("color_btn", "fill_btn", "border_btn"):
            self.props[key].configure(command=self._apply_props)
        self._show_rows(None)

    def _show_rows(self, element: LayoutElement | None, static_cross: bool = False) -> None:
        """Zeigt nur die Eigenschaften, die beim Elementtyp eine Wirkung haben."""
        visible = set()
        if element is None:
            self.props["type_label"].configure(text="")
            self._hint.pack(fill="x")
        else:
            self._hint.pack_forget()
            visible = set(ROWS_ALL) | set(ROWS_BY_TYPE.get(element.type, ()))
            if element.type == "kreuz" and not static_cross:
                visible.discard("checked")
        for key in self._row_order:
            self.prop_rows[key].pack_forget()
        for key in self._row_order:
            if key in visible:
                self.prop_rows[key].pack(fill="x", pady=SPACE["xs"])
        self._property_scroll.refresh()

    def _on_property_mousewheel(self, event) -> None:
        event.widget = self.property_canvas
        on_mousewheel(event)

    def _field_values(self) -> tuple:
        values = list(DYNAMIC_FIELDS)
        try:
            from ..excel_parser import workbook_headers

            path = self.settings.get("last_excel_path", "")
            if path:
                values.extend(
                    f"extras.{header}"
                    for header in workbook_headers(path, self.settings.column_synonyms)
                )
        except Exception:
            pass
        return tuple(dict.fromkeys(values))

    def _configured_permissions(self) -> list[dict[str, str]]:
        """Nur vollständige Zuordnungen sind als Kreuz-Feld auswählbar."""
        permissions: list[dict[str, str]] = []
        seen: set[str] = set()
        for entry in self.settings.berechtigungen:
            name = str(entry.get("name", "") or "").strip()
            source = str(entry.get("spalte", "") or "").strip()
            key = name.casefold()
            if name and source and key not in seen:
                permissions.append({"name": name, "spalte": source})
                seen.add(key)
        return permissions

    def _kreuz_field_choices(self, element: LayoutElement) -> tuple[list[str], str, dict[str, str]]:
        """Erstellt die Auswahl für ein Kreuz und übernimmt alte Layout-Bindungen."""
        options = [STATIC_CROSS_FIELD_LABEL]
        choice_map = {STATIC_CROSS_FIELD_LABEL: ""}
        by_name: dict[str, str] = {}

        def add_option(label: str, field: str) -> str:
            display = label
            if display in choice_map and choice_map[display] != field:
                display = f"Berechtigung: {label}"
            while display in choice_map and choice_map[display] != field:
                display = f"{display} (alt)"
            if display not in choice_map:
                options.append(display)
                choice_map[display] = field
            return display

        for entry in self._configured_permissions():
            name = entry["name"]
            display = add_option(name, f"berechtigungen.{name}")
            by_name[name.casefold()] = display

        field = str(element.field or "").strip()
        selected = STATIC_CROSS_FIELD_LABEL
        if field.startswith("berechtigungen."):
            name = field.split(".", 1)[1].strip()
            selected = by_name.get(name.casefold()) or add_option(name, field)
        elif field in LEGACY_LIST_FIELDS:
            name = str(element.extra.get("schluessel", "") or element.text).strip()
            if name:
                selected = by_name.get(name.casefold()) or add_option(
                    name, f"berechtigungen.{name}")
            else:
                selected = add_option(f"Alte Zuordnung: {field}", field)
        elif field.startswith("extras."):
            source = field.split(".", 1)[1].strip()
            matches = [
                entry for entry in self._configured_permissions()
                if norm_key(entry["spalte"]) == norm_key(source)
            ]
            if len(matches) == 1:
                selected = by_name[matches[0]["name"].casefold()]
            else:
                selected = add_option(f"Excel-Spalte: {source}", field)
        elif field:
            selected = by_name.get(field.casefold()) or add_option(field, field)

        return options, selected, choice_map

    def _configure_element_field(self, element: LayoutElement) -> None:
        field_widget = self.props["field"]
        static_cross = False
        if element.type == "kreuz":
            options, selected, self._cross_field_choice_map = self._kreuz_field_choices(element)
            field_widget.configure(values=options, state="readonly")
            field_widget.set(selected)
            self.prop_labels["field"].configure(text="Berechtigung")
            self.prop_labels["color"].configure(text="Farbe der Marke")
            static_cross = selected == STATIC_CROSS_FIELD_LABEL
        else:
            self._cross_field_choice_map = {}
            field_widget.configure(values=self._field_values(), state="normal")
            field_widget.set(element.field)
            self.prop_labels["field"].configure(text="Feld")
            self.prop_labels["color"].configure(text="Textfarbe")
        self._show_rows(element, static_cross)

    # ------------------------------------------------------------------
    # Musterdaten für die Vorschau
    # ------------------------------------------------------------------
    def _load_sample_photo(self) -> None:
        try:
            from .. import paths as app_paths
            from ..photo import load_image

            faces = sorted(app_paths.faces_dir().glob("face_*.jpg"))
            if faces:
                self._sample_photo = load_image(faces[0])
        except Exception:
            self._sample_photo = None

    def _sample_person(self) -> Person:
        person = Person(nachname="Muster", vorname="Erika",
                        zugehoerigkeit="Musterbereich", personalnummer="P-12345")
        person.flex_items = ["Kraftfahrer", "Service",
                             "Eisenbahnbediensteter gem. § 64a EBO"]
        person.kuerzel = ["KF", "SE"]
        person.kuerzel_klartext = ["Kraftfahrer", "Servicekraft"]
        person.extras = {"Tätigkeit": "Sachbearbeiterin",
                         "Eisenbahnbediensteter gem. § 64a EBO": "1",
                         "Presse": "0"}
        person.berechtigungen = {
            entry["name"]: index % 2 == 0
            for index, entry in enumerate(self._configured_permissions())
        }
        anzeige = {str(e.get("name", "")).strip(): str(e.get("anzeige", "") or "").strip()
                   for e in self.settings.berechtigungen}
        person.berechtigungen_liste = [
            anzeige.get(name) or name for name, gesetzt in person.berechtigungen.items()
            if gesetzt]
        if not person.berechtigungen_liste:
            person.berechtigungen_liste = ["Berechtigung A", "Berechtigung B"]
        return person

    # ------------------------------------------------------------------
    # Vorschau
    # ------------------------------------------------------------------
    def _rect_px(self, e: LayoutElement) -> tuple[float, float, float, float]:
        """Rechteck eines Elements in Canvas-Pixeln."""
        ox, oy = self._origin
        k = self._pxmm
        return (ox + e.x_mm * k, oy + e.y_mm * k,
                ox + (e.x_mm + e.w_mm) * k, oy + (e.y_mm + e.h_mm) * k)

    def _redraw(self, render: bool = True) -> None:
        """Zeichnet Karte und Auswahl. ``render=False`` nutzt das zuletzt
        gerenderte Kartenbild (z. B. nur Auswahl oder Hover geändert)."""
        canvas = self.canvas
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        if cw < 80 or ch < 80:
            return
        card_w = float(self.layout.card.get("width_mm", 85.6) or 85.6)
        card_h = float(self.layout.card.get("height_mm", 53.98) or 53.98)

        key = (cw, ch, card_w, card_h)
        if render or self._render_key != key or self._photo_ref is None:
            # In der tatsächlichen Anzeigegröße rendern: scharf statt hochskaliert.
            scale = min((cw - 2 * CANVAS_MARGIN) / (card_w / 25.4 * PREVIEW_DPI),
                        (ch - 2 * CANVAS_MARGIN) / (card_h / 25.4 * PREVIEW_DPI), 4.0)
            dpi = max(24, min(int(round(PREVIEW_DPI * max(scale, 0.2))), 300))
            try:
                img = render_side(self.layout, self.side, self._sample_person(),
                                  self._sample_photo, dpi=dpi, scale=1.0,
                                  logo=self._profil_logo)
            except Exception:
                return
            from PIL import ImageTk

            self._photo_ref = ImageTk.PhotoImage(img)
            self._pxmm = img.width / card_w
            self._origin = ((cw - img.width) // 2, (ch - img.height) // 2)
            self._render_key = key

        canvas.delete("all")
        ox, oy = self._origin
        breite, hoehe = card_w * self._pxmm, card_h * self._pxmm
        ui = theme_mod.CURRENT_UI
        accent = ui.get("accent", "#2563EB")
        schatten = mix(str(canvas.cget("bg")), "#000000", 0.28)
        canvas.create_rectangle(ox + 3, oy + 5, ox + breite + 3, oy + hoehe + 5,
                                fill=schatten, outline="")
        canvas.create_image(ox, oy, image=self._photo_ref, anchor="nw")

        # Raster (5-mm-Schritt), dezent über der Karte
        if self.snap_var.get():
            k = self._pxmm
            for achse, ende in (("x", card_w), ("y", card_h)):
                mm = 5.0
                while mm < ende:
                    if achse == "x":
                        canvas.create_line(ox + mm * k, oy, ox + mm * k, oy + hoehe,
                                           fill="#cbd5e1", dash=(1, 4))
                    else:
                        canvas.create_line(ox, oy + mm * k, ox + breite, oy + mm * k,
                                           fill="#cbd5e1", dash=(1, 4))
                    mm += 5

        # Hover: dünner Rahmen um das Element unter der Maus
        hover = self._hover
        if (hover is not None and hover is not self.selected and hover.visible
                and self._drag_mode is None):
            canvas.create_rectangle(*self._rect_px(hover), outline=accent, width=1)

        # Auswahl: Rahmen, Anfasser, Mini-Leiste
        e = self.selected
        if e is not None and e.visible:
            x0, y0, x1, y1 = self._rect_px(e)
            canvas.create_rectangle(x0, y0, x1, y1, outline=accent, width=2)
            for hx, hy in self._handle_positions().values():
                canvas.create_rectangle(hx - HANDLE_PX, hy - HANDLE_PX,
                                        hx + HANDLE_PX, hy + HANDLE_PX,
                                        fill="#ffffff", outline=accent, width=2)
            if self._drag_mode is None:
                self._float.update_idletasks()
                fw, fh = self._float.winfo_reqwidth(), self._float.winfo_reqheight()
                fx = min(max((x0 + x1) / 2, fw / 2 + 4), max(cw - fw / 2 - 4, fw / 2 + 4))
                if y0 - fh - 16 >= 2:
                    canvas.create_window(fx, y0 - 14, window=self._float, anchor="s")
                else:
                    fy = min(y1 + 14, ch - fh - 2)
                    canvas.create_window(fx, fy, window=self._float, anchor="n")

        # Canva-Abstandshilfen: die nächstliegenden Abstände beim Ziehen
        for h in sorted(self._drag_hinweise, key=lambda t: t.abstand)[:4]:
            k = self._pxmm
            gx0, gy0, gx1, gy1 = ox + h.x0 * k, oy + h.y0 * k, ox + h.x1 * k, oy + h.y1 * k
            canvas.create_line(gx0, gy0, gx1, gy1, fill="#ec4899", width=2)
            mx, my = (gx0 + gx1) / 2, (gy0 + gy1) / 2
            text = f"{h.abstand:g}"
            halb = 4 * len(text) + 7
            canvas.create_rectangle(mx - halb, my - 8, mx + halb, my + 8,
                                    fill="#ec4899", outline="")
            canvas.create_text(mx, my, text=text, fill="#ffffff", font=("Segoe UI", 8, "bold"))

    def _handle_positions(self) -> dict[str, tuple[float, float]]:
        """Anfasser des ausgewählten Elements in Canvas-Pixeln."""
        e = self.selected
        if e is None or not e.visible:
            return {}
        x0, y0, x1, y1 = self._rect_px(e)
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        punkte = {"nw": (x0, y0), "ne": (x1, y0), "se": (x1, y1), "sw": (x0, y1)}
        if x1 - x0 >= 28:
            punkte.update({"n": (xm, y0), "s": (xm, y1)})
        if y1 - y0 >= 28:
            punkte.update({"w": (x0, ym), "e": (x1, ym)})
        return punkte

    def _handle_at(self, x: float, y: float) -> str | None:
        for name, (hx, hy) in self._handle_positions().items():
            if abs(x - hx) <= HANDLE_PX + 3 and abs(y - hy) <= HANDLE_PX + 3:
                return name
        return None

    # ------------------------------------------------------------------
    # Elementliste
    # ------------------------------------------------------------------
    def _elements(self) -> list[LayoutElement]:
        return self.layout.elements(self.side)

    def _element_label(self, e: LayoutElement) -> str:
        """Lesbarer Ebenenname mit Symbol (Canva-Stil)."""
        if e.type == "kreuz":
            field = str(e.field or "")
            if field.startswith("berechtigungen."):
                detail = field.split(".", 1)[1]
            elif field in LEGACY_LIST_FIELDS:
                detail = str(e.extra.get("schluessel", "") or e.text or field)
            elif field.startswith("extras."):
                detail = field.split(".", 1)[1]
            else:
                detail = field or e.text or "Kreuz (statisch)"
        elif e.type == "image":
            detail = Path(e.src).name if e.src else "Bild"
        elif e.type == "field" and e.field == LISTE_FELD:
            detail = "Berechtigungsliste"
        else:
            detail = (e.text or e.field or "").replace("\n", " ").strip() or \
                PALETTE_LABELS.get(e.type, e.type)
        if len(detail) > 26:
            detail = detail[:25] + "…"
        return f"{ICONS.get(e.type, '•')}  {detail}" + ("" if e.visible else "  (verborgen)")

    def _refresh_element_list(self) -> None:
        self.listbox.delete(0, "end")
        elemente = self._elements()
        # Wie in Canva: oberstes Element = vorderste Ebene
        for e in reversed(elemente):
            self.listbox.insert("end", self._element_label(e))
        if self.selected in elemente:
            index = len(elemente) - 1 - elemente.index(self.selected)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(index)
            self.listbox.see(index)

    def _on_select(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        elements = self._elements()
        index = len(elements) - 1 - selection[0]
        if 0 <= index < len(elements):
            self.selected = elements[index]
            self._load_props()
            self._redraw(render=False)

    # ------------------------------------------------------------------
    # Eigenschaften laden/schreiben
    # ------------------------------------------------------------------
    def _load_props(self) -> None:
        e = self.selected
        if e is None:
            self._show_rows(None)
            return
        self._loading_props = True
        try:
            self.props["type_label"].configure(
                text="Berechtigungsliste" if e.type == "field" and e.field == LISTE_FELD
                else ELEMENT_LABELS.get(e.type, e.type))
            self.props["x"].delete(0, "end")
            self.props["x"].insert(0, _num(e.x_mm))
            self.props["y"].delete(0, "end")
            self.props["y"].insert(0, _num(e.y_mm))
            self.props["w"].delete(0, "end")
            self.props["w"].insert(0, _num(e.w_mm))
            self.props["h"].delete(0, "end")
            self.props["h"].insert(0, _num(e.h_mm))
            self.px_label.configure(
                text=f"{mm_to_px_str(e.w_mm, 300)} x {mm_to_px_str(e.h_mm, 300)} px")
            self.props["text"].delete(0, "end")
            self.props["text"].insert(0, e.text)
            self._configure_element_field(e)
            self.props["src"].delete(0, "end")
            self.props["src"].insert(0, e.src)
            self.props["font_family"].set(e.font_family)
            self.props["font_size_pt"].delete(0, "end")
            self.props["font_size_pt"].insert(0, _num(e.font_size_pt))
            self.props["bold_var"].set(e.bold)
            self.props["italic_var"].set(e.italic)
            self.props["color_btn"].set(e.color)
            self.props["align"].set(e.align)
            self.props["valign"].set(e.valign)
            self.props["wrap_var"].set(e.wrap)
            self.props["line_spacing"].delete(0, "end")
            self.props["line_spacing"].insert(0, _num(e.line_spacing))
            self.props["padding_mm"].delete(0, "end")
            self.props["padding_mm"].insert(0, _num(e.padding_mm))
            self.props["fill_btn"].set(e.fill)
            self.props["border_btn"].set(e.border_color)
            self.props["border_width_mm"].delete(0, "end")
            self.props["border_width_mm"].insert(0, _num(e.border_width_mm))
            self.props["corner_radius_mm"].delete(0, "end")
            self.props["corner_radius_mm"].insert(0, _num(e.corner_radius_mm))
            self.props["marke"].set(str(e.extra.get("marke", "kreuz")))
            self.props["checked_var"].set(_ist_wahr(str(e.extra.get("checked", ""))))
            self.props["visible_var"].set(e.visible)
        finally:
            self._loading_props = False

    @staticmethod
    def _f(widget, default: float = 0.0) -> float:
        try:
            return float(widget.get().replace(",", "."))
        except (ValueError, tk.TclError):
            return default

    def _apply_props(self) -> None:
        if self._loading_props:
            return
        e = self.selected
        if e is None:
            return
        self._push_undo(coalesce=True)
        e.x_mm = self._f(self.props["x"], e.x_mm)
        e.y_mm = self._f(self.props["y"], e.y_mm)
        e.w_mm = self._f(self.props["w"], e.w_mm)
        e.h_mm = self._f(self.props["h"], e.h_mm)
        if e.type != "kreuz":
            e.text = self.props["text"].get()
            e.field = self.props["field"].get()
        else:
            display = self.props["field"].get()
            if display in self._cross_field_choice_map:
                e.field = self._cross_field_choice_map[display]
        e.src = self.props["src"].get()
        e.font_family = self.props["font_family"].get() or e.font_family
        e.font_size_pt = self._f(self.props["font_size_pt"], e.font_size_pt)
        e.bold = bool(self.props["bold_var"].get())
        e.italic = bool(self.props["italic_var"].get())
        e.color = self.props["color_btn"].get() or e.color
        e.align = self.props["align"].get() or e.align
        e.valign = self.props["valign"].get() or e.valign
        e.wrap = bool(self.props["wrap_var"].get())
        e.line_spacing = self._f(self.props["line_spacing"], e.line_spacing)
        e.padding_mm = self._f(self.props["padding_mm"], e.padding_mm)
        e.fill = self.props["fill_btn"].get()
        e.border_color = self.props["border_btn"].get()
        e.border_width_mm = self._f(self.props["border_width_mm"], e.border_width_mm)
        e.corner_radius_mm = self._f(self.props["corner_radius_mm"], e.corner_radius_mm)
        marke = (self.props["marke"].get() or "kreuz").strip().casefold()
        if marke in ("kreuz", "haken", "punkt"):
            e.extra["marke"] = marke
        if e.type == "kreuz":
            if e.field:
                e.extra.pop("checked", None)
                if e.field not in LEGACY_LIST_FIELDS:
                    e.extra.pop("schluessel", None)
            elif self.props["checked_var"].get():
                e.extra["checked"] = True
                e.extra.pop("schluessel", None)
            else:
                e.extra.pop("checked", None)
                e.extra.pop("schluessel", None)
            self._configure_element_field(e)
        e.visible = bool(self.props["visible_var"].get())
        self.px_label.configure(
            text=f"{mm_to_px_str(e.w_mm, 300)} x {mm_to_px_str(e.h_mm, 300)} px")
        self._refresh_element_list()
        self._redraw()

    # ------------------------------------------------------------------
    # Elementaktionen
    # ------------------------------------------------------------------
    def _add_type(self, type_name: str) -> None:
        self.new_type_var.set(type_name)
        self._add_element()

    def _align_to_card(self, achse: str, wo: str) -> None:
        """Element an einer Kartenkante bzw. mittig ausrichten."""
        e = self.selected
        if e is None:
            return
        card_w = float(self.layout.card.get("width_mm", 85.6))
        card_h = float(self.layout.card.get("height_mm", 53.98))
        gesamt, groesse = (card_w, e.w_mm) if achse == "x" else (card_h, e.h_mm)
        wert = {"start": 0.0, "mitte": (gesamt - groesse) / 2, "ende": gesamt - groesse}[wo]
        self._push_undo()
        if achse == "x":
            e.x_mm = round(wert, 2)
        else:
            e.y_mm = round(wert, 2)
        self._load_props()
        self._redraw()

    def _add_element(self) -> None:
        self._push_undo()
        type_name = self.new_type_var.get()
        element = LayoutElement(type=type_name, x_mm=5, y_mm=5, w_mm=30, h_mm=10)
        if type_name == "text":
            element.text = "Neuer Text"
        elif type_name == "field":
            element.field = "name"
        elif type_name == "berechtigungsliste":
            # Textblock mit Feld „berechtigungen_liste“: oben beginnend, zeilenweise
            card_w = float(self.layout.card.get("width_mm", 85.6))
            element.type, element.field = "field", LISTE_FELD
            element.x_mm, element.y_mm = 5.0, 5.0
            element.w_mm, element.h_mm = round(max(10.0, card_w - 10.0), 1), 30.0
            element.wrap, element.valign, element.align = True, "top", "left"
            element.font_size_pt = 8.0
        elif type_name == "photo":
            element.w_mm, element.h_mm = 27.0, 36.0
        elif type_name == "kreuz":
            element.field = ""
            element.w_mm, element.h_mm = 3.0, 3.0
            element.border_color = "#333333"
            element.border_width_mm = 0.3
        # Neues Element mittig auf die Karte setzen (wie in Canva); die
        # Berechtigungsliste beginnt dagegen oben links.
        if type_name != "berechtigungsliste":
            card_w = float(self.layout.card.get("width_mm", 85.6))
            card_h = float(self.layout.card.get("height_mm", 53.98))
            element.x_mm = round(max(0.0, (card_w - element.w_mm) / 2), 1)
            element.y_mm = round(max(0.0, (card_h - element.h_mm) / 2), 1)
        self._elements().append(element)
        self.selected = element
        self._refresh_element_list()
        self._load_props()
        self._redraw()

    def _dup_element(self) -> None:
        if self.selected is None:
            return
        self._push_undo()
        copy = self.selected.copy()
        copy.x_mm += 2.0
        copy.y_mm += 2.0
        self._elements().append(copy)
        self.selected = copy
        self._refresh_element_list()
        self._load_props()
        self._redraw()

    def _del_element(self) -> None:
        if self.selected is None:
            return
        self._push_undo()
        elements = self._elements()
        if self.selected in elements:
            elements.remove(self.selected)
        self.selected = None
        self._refresh_element_list()
        self._load_props()
        self._redraw()

    def _move_element(self, direction: int) -> None:
        if self.selected is None:
            return
        self._push_undo()
        elements = self._elements()
        if self.selected not in elements:
            return
        index = elements.index(self.selected)
        new_index = max(0, min(len(elements) - 1, index + direction))
        elements.insert(new_index, elements.pop(index))
        self._refresh_element_list()
        self._redraw()

    # ------------------------------------------------------------------
    # Canvas-Maus (Auswahl, Verschieben, Skalieren) und Tastatur
    # ------------------------------------------------------------------
    def _hit_test(self, cx: float, cy: float) -> LayoutElement | None:
        ox, oy = self._origin
        mm_x = (cx - ox) / self._pxmm
        mm_y = (cy - oy) / self._pxmm
        for e in reversed(self._elements()):
            if e.visible and e.x_mm <= mm_x <= e.x_mm + e.w_mm and e.y_mm <= mm_y <= e.y_mm + e.h_mm:
                return e
        return None

    def _on_canvas_press(self, event) -> None:
        self.canvas.focus_set()
        handle = self._handle_at(event.x, event.y)
        element = self.selected if handle else self._hit_test(event.x, event.y)
        self.selected = element
        self._drag_mode = handle or ("move" if element is not None else None)
        self._press = (event.x, event.y)
        self._drag_pushed = False
        if element is not None:
            self._press_rect = (element.x_mm, element.y_mm, element.w_mm, element.h_mm)
        self._load_props()
        self._refresh_element_list()
        self._redraw(render=False)

    def _snap_move(self, e: LayoutElement, x: float, y: float) -> tuple[float, float]:
        """Canva-Prinzip: zuerst auf vorhandene Abstände einrasten, sonst aufs Raster."""
        rect = (x, y, e.w_mm, e.h_mm)
        andere = [(o.x_mm, o.y_mm, o.w_mm, o.h_mm) for o in self._elements() if o is not e]
        x_kanten, y_kanten = nachbar_kanten(*rect, andere)
        x_ref, y_ref = referenz_abstaende([rect] + andere)
        x_s = schnapp_achse(x, x_kanten, x_ref, e.w_mm)
        y_s = schnapp_achse(y, y_kanten, y_ref, e.h_mm)
        if x_s is not None:
            x = x_s
        elif self.snap_var.get():
            x = round(x)
        if y_s is not None:
            y = y_s
        elif self.snap_var.get():
            y = round(y)
        return round(x, 2), round(y, 2)

    def _on_canvas_drag(self, event) -> None:
        e = self.selected
        if e is None or self._drag_mode is None or self._press is None:
            return
        if not self._drag_pushed:
            self._push_undo()          # genau ein Rückgängig-Schritt je Ziehen
            self._drag_pushed = True
        # Immer relativ zum Startzustand rechnen: kein Hängenbleiben am Raster.
        dx = (event.x - self._press[0]) / self._pxmm
        dy = (event.y - self._press[1]) / self._pxmm
        x0, y0, w0, h0 = self._press_rect
        mode = self._drag_mode
        if mode == "move":
            e.x_mm, e.y_mm = self._snap_move(e, x0 + dx, y0 + dy)
            andere = [(o.x_mm, o.y_mm, o.w_mm, o.h_mm)
                      for o in self._elements() if o is not e]
            self._drag_hinweise = abstands_hinweise(e.x_mm, e.y_mm, e.w_mm, e.h_mm, andere)
        else:
            links, oben, rechts, unten = x0, y0, x0 + w0, y0 + h0
            raster = (lambda v: round(v)) if self.snap_var.get() else (lambda v: v)
            if "w" in mode:
                links = raster(links + dx)
            if "e" in mode:
                rechts = raster(rechts + dx)
            if "n" in mode:
                oben = raster(oben + dy)
            if "s" in mode:
                unten = raster(unten + dy)
            if rechts - links < MIN_SIZE_MM:
                if "w" in mode:
                    links = rechts - MIN_SIZE_MM
                else:
                    rechts = links + MIN_SIZE_MM
            if unten - oben < MIN_SIZE_MM:
                if "n" in mode:
                    oben = unten - MIN_SIZE_MM
                else:
                    unten = oben + MIN_SIZE_MM
            e.x_mm, e.y_mm = round(links, 2), round(oben, 2)
            e.w_mm, e.h_mm = round(rechts - links, 2), round(unten - oben, 2)
            self._drag_hinweise = []
        self._load_props()
        self._redraw()

    def _on_canvas_release(self, _event) -> None:
        self._press = None
        self._drag_mode = None
        self._drag_pushed = False
        self._drag_hinweise = []
        self._refresh_element_list()
        self._redraw(render=False)

    def _on_canvas_motion(self, event) -> None:
        if self._drag_mode is not None:
            return
        handle = self._handle_at(event.x, event.y)
        hit = None if handle else self._hit_test(event.x, event.y)
        if handle:
            cursor = HANDLE_CURSORS[handle]
        elif hit is not None:
            cursor = "fleur" if hit is self.selected else "hand2"
        else:
            cursor = ""
        self.canvas.configure(cursor=cursor)
        if hit is not self._hover:
            self._hover = hit
            self._redraw(render=False)

    def _on_canvas_leave(self, _event) -> None:
        if self._hover is not None and self._drag_mode is None:
            self._hover = None
            self._redraw(render=False)

    def _on_canvas_double(self, _event) -> None:
        """Doppelklick: direkt zum Text bzw. Feld des Elements springen."""
        e = self.selected
        if e is None:
            return
        self._tabs.select(0)
        ziel = self.props["text"] if e.type == "text" else self.props["field"]
        if e.type in ("text", "field", "kreuz"):
            ziel.focus_set()
            if isinstance(ziel, ttk.Entry):
                ziel.select_range(0, "end")

    def _in_eingabe(self, arrows: bool = False) -> bool:
        """True, wenn der Fokus in einem Eingabefeld liegt (Tasten gehören dann dem Feld)."""
        try:
            widget = self.focus_get()
        except KeyError:
            return True
        if widget is None:
            return False
        klassen = {"Entry", "TEntry", "TCombobox", "Text", "Spinbox", "TSpinbox"}
        if arrows:
            klassen |= {"Listbox", "Treeview"}
        return widget.winfo_class() in klassen

    def _key_delete(self, _event=None) -> None:
        if not self._in_eingabe():
            self._del_element()

    def _key_duplicate(self, _event=None) -> str | None:
        if self._in_eingabe():
            return None
        self._dup_element()
        return "break"

    def _key_escape(self, _event=None) -> None:
        if self.selected is not None and not self._in_eingabe():
            self.selected = None
            self._load_props()
            self._refresh_element_list()
            self._redraw(render=False)

    def _key_nudge(self, _event, dx: int, dy: int, schritt: float) -> str | None:
        e = self.selected
        if e is None or self._in_eingabe(arrows=True):
            return None
        self._push_undo(coalesce=True)
        e.x_mm = round(e.x_mm + dx * schritt, 2)
        e.y_mm = round(e.y_mm + dy * schritt, 2)
        self._load_props()
        self._redraw()
        return "break"

    # ------------------------------------------------------------------
    # Undo/Redo
    # ------------------------------------------------------------------
    def _snapshot(self) -> dict:
        return self.layout.to_dict()

    def _push_undo(self, coalesce: bool = False) -> None:
        """Legt den Zustand VOR der Änderung auf den Undo-Stapel.

        coalesce=True fasst schnelle Folgeänderungen (z. B. Tippen in
        Zahlenfeldern) zu einem einzigen Rückgängig-Schritt zusammen.
        """
        jetzt = time.time()
        if coalesce and self._undo_stack and (jetzt - self._snap_time) < 1.0:
            self._snap_time = jetzt
            return
        self._undo_stack.append(self._snapshot())
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._snap_time = jetzt
        self._update_undo_buttons()

    def _restore(self, data: dict) -> None:
        neu = CardLayout.from_dict(data)
        self.layout.__dict__.update(neu.__dict__)   # im Profil-Objekt bleiben
        self.selected = None
        self._sync_card_widgets()
        self._refresh_element_list()
        self._load_props()
        self._redraw()

    def undo(self, _event=None) -> None:
        if not self._undo_stack:
            return
        self._redo_stack.append(self._snapshot())
        self._restore(self._undo_stack.pop())
        self._update_undo_buttons()

    def redo(self, _event=None) -> None:
        if not self._redo_stack:
            return
        self._undo_stack.append(self._snapshot())
        self._restore(self._redo_stack.pop())
        self._update_undo_buttons()

    def _update_undo_buttons(self) -> None:
        try:
            self.undo_btn.configure(state="normal" if self._undo_stack else "disabled")
            self.redo_btn.configure(state="normal" if self._redo_stack else "disabled")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Layout-Aktionen
    # ------------------------------------------------------------------
    def _apply_card_size(self) -> None:
        if self._syncing:
            return
        self._push_undo(coalesce=True)
        self.layout.card["width_mm"] = self.card_w.get_float(85.6)
        self.layout.card["height_mm"] = self.card_h.get_float(53.98)
        self._redraw()

    def _apply_card_look(self) -> None:
        """Kartenfarbe und Eck-Rundung übernehmen."""
        if self._syncing:
            return
        self._push_undo(coalesce=True)
        self.layout.card["background"] = self.card_bg_btn.get() or "#ffffff"
        try:
            self.layout.card["corner_radius_mm"] = float(
                self.card_radius_var.get().replace(",", "."))
        except ValueError:
            pass
        self._redraw()

    def _sync_card_widgets(self) -> None:
        """Bedienelemente an das aktuelle Layout angleichen (z. B. Layout-Wechsel)."""
        # Ohne Sperre schreiben die Eingabe-Callbacks halb aktualisierte
        # Felder ins neue Layout zurück.
        self._syncing = True
        try:
            self.name_var.set(self.layout.name)
            self.card_w.set(self.layout.card.get("width_mm", 85.6))
            self.card_h.set(self.layout.card.get("height_mm", 53.98))
            self.card_bg_btn.set(self.layout.card.get("background", "#ffffff"))
            self.card_radius_var.set(f"{float(self.layout.card.get('corner_radius_mm', 0.0)):.1f}")
            pw = dict(self.layout.photo_window or {})
            self.eye_var.set(f"{float(pw.get('eye_height_ratio', 0.42)) * 100:.0f}")
            self.head_var.set(f"{float(pw.get('head_margin_mm', 3.0)):.1f}")
            self.fill_var.set(f"{float(pw.get('face_fill_ratio', 0.7)) * 100:.0f}")
            self.back_format_var.set(self.layout.back_format)
        finally:
            self._syncing = False

    def _switch_layout(self, layout: CardLayout) -> None:
        """Wechselt das bearbeitete Layout und verwirft den Zustand des alten."""
        self.layout = layout
        self.profile.active_layout_id = layout.id
        self.selected = None
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._update_undo_buttons()
        self._sync_card_widgets()
        self._refresh_element_list()
        self._redraw()

    def _apply_preset(self) -> None:
        size = CARD_PRESETS.get(self.preset_var.get())
        if size:
            self.card_w.set(size[0])
            self.card_h.set(size[1])
            self._apply_card_size()

    def _apply_photo_window(self) -> None:
        if self._syncing:
            return
        self._push_undo(coalesce=True)
        try:
            self.layout.photo_window["eye_height_ratio"] = float(self.eye_var.get().replace(",", ".")) / 100.0
        except ValueError:
            pass
        try:
            self.layout.photo_window["head_margin_mm"] = float(self.head_var.get().replace(",", "."))
        except ValueError:
            pass
        try:
            self.layout.photo_window["face_fill_ratio"] = float(self.fill_var.get().replace(",", ".")) / 100.0
        except ValueError:
            pass

    def _apply_back_format(self) -> None:
        if self._syncing:
            return
        self._push_undo(coalesce=True)
        self.layout.back_format = self.back_format_var.get()

    def _on_side(self) -> None:
        self.side = self.side_var.get()
        self.selected = None
        self._refresh_element_list()
        self._load_props()
        self._redraw()

    def _new_layout(self) -> None:
        from ..profiles_io import create_default_layout

        layout = create_default_layout()
        layout.name = f"Layout {len(self.profile.layouts) + 1}"
        self.profile.layouts.append(layout)
        self._switch_layout(layout)

    def _dup_layout(self) -> None:
        data = self.layout.to_dict()
        data.pop("id", None)   # from_dict vergibt dann eine neue ID
        copy = CardLayout.from_dict(data)
        copy.name = f"{self.layout.name} (Kopie)"
        self.profile.layouts.append(copy)
        self._switch_layout(copy)

    def _del_layout(self) -> None:
        if len(self.profile.layouts) <= 1:
            messagebox.showinfo("Layout-Konfigurator",
                                "Das letzte Layout kann nicht gelöscht werden.", parent=self)
            return
        if messagebox.askyesno("Layout-Konfigurator",
                               f"Layout '{self.layout.name}' löschen?", parent=self):
            self.profile.layouts.remove(self.layout)
            self._switch_layout(self.profile.layouts[0])

    def _import_layout(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title="Layout importieren",
            filetypes=[("Layout (JSON)", "*.json"), ("Alle Dateien", "*.*")])
        if not path:
            return
        try:
            data = import_layout(Path(path)).to_dict()
            data.pop("id", None)   # keine doppelte ID im Profil
            layout = CardLayout.from_dict(data)
        except Exception as exc:
            messagebox.showerror("Layout-Konfigurator", f"Import fehlgeschlagen:\n{exc}",
                                 parent=self)
            return
        layout.name = f"{layout.name} (importiert)"
        self.profile.layouts.append(layout)
        self._switch_layout(layout)

    def _export_layout(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self, title="Layout exportieren",
            defaultextension=".json",
            initialfile=f"{self.layout.name}.json",
            filetypes=[("Layout (JSON)", "*.json")])
        if path:
            self.layout.name = self.name_var.get()
            export_layout(self.layout, Path(path))

    # ------------------------------------------------------------------
    # Speichern / Schließen
    # ------------------------------------------------------------------
    def save(self) -> None:
        # Übernehmen, was zuletzt in den Eigenschaften stand, auch wenn kein
        # FocusOut-/Combobox-Ereignis vor dem Speichern angekommen ist.
        self._apply_props()
        self.layout.name = self.name_var.get() or self.layout.name
        self._apply_card_size()
        self._apply_photo_window()
        self._apply_back_format()
        save_profile(self.profile)
        if self.on_saved:
            self.on_saved()

    def close(self) -> None:
        try:
            self.save()
        except Exception as exc:
            if not messagebox.askyesno(
                    "Layout-Konfigurator",
                    f"Speichern nicht möglich:\n{exc}\n\nOhne Speichern schließen?",
                    parent=self):
                return
        self.destroy()
