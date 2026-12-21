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
from .common import ColorButton, LabeledEntry, mm_to_px_str
from .guides import abstands_hinweise, nachbar_kanten, referenz_abstaende, schnapp_achse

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
STATIC_CROSS_FIELD_LABEL = "— statisch —"
LEGACY_LIST_FIELDS = ("flex_items", "kuerzel", "kuerzel_klartext")


class LayoutConfigurator(tk.Toplevel):
    """Fenster zur grafischen Layout-Bearbeitung."""

    def __init__(self, master, profile, settings, on_saved=None):
        super().__init__(master)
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
        self._drag_start = None
        self._drag_pushed = False
        self._drag_hinweise: list = []   # Canva-Abstandshilfen während des Ziehens
        self._photo_ref = None      # Referenz gegen Garbage-Collection
        self._sample_photo = None
        # Undo/Redo (Snapshot-basiert) und Raster/Einrasten
        self._undo_stack: list[dict] = []
        self._redo_stack: list[dict] = []
        self._snap_time = 0.0
        self.snap_var = tk.BooleanVar(master=self, value=True)

        self.title(f"Layout-Konfigurator – {profile.name}")
        from .dpi import fit_window

        fit_window(self, 1240, 760)   # passt auch auf 1366×768 vollständig
        self.minsize(940, 540)

        self._build_ui()
        self._load_sample_photo()
        self._refresh_element_list()
        self._redraw()
        self.protocol("WM_DELETE_WINDOW", self.close)

        # Farbschema der Oberfläche übernehmen
        try:
            from .theme import apply_theme

            apply_theme(self, settings=settings)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        top = ttk.Frame(self)
        top.pack(fill="x", padx=6, pady=4)

        ttk.Label(top, text="Layout:").pack(side="left")
        self.name_var = tk.StringVar(value=self.layout.name)
        ttk.Entry(top, textvariable=self.name_var, width=22).pack(side="left", padx=4)
        ttk.Button(top, text="Neues Layout", command=self._new_layout).pack(side="left", padx=2)
        ttk.Button(top, text="Duplizieren", command=self._dup_layout).pack(side="left", padx=2)
        ttk.Button(top, text="Löschen", command=self._del_layout).pack(side="left", padx=2)
        ttk.Button(top, text="Layout importieren …", command=self._import_layout).pack(side="left", padx=2)
        ttk.Button(top, text="Layout exportieren …", command=self._export_layout).pack(side="left", padx=2)

        ttk.Label(top, text="   Seite:").pack(side="left")
        self.side_var = tk.StringVar(value="front")
        ttk.Radiobutton(top, text="Vorderseite", variable=self.side_var, value="front",
                        command=self._on_side).pack(side="left")
        ttk.Radiobutton(top, text="Rückseite", variable=self.side_var, value="back",
                        command=self._on_side).pack(side="left")
        ttk.Label(top, text="  Rückseiten-Art:").pack(side="left")
        self.back_format_var = tk.StringVar(value=self.layout.back_format)
        cb = ttk.Combobox(top, textvariable=self.back_format_var, width=12,
                          values=("auto", "flex", "laenderbahn"), state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._apply_back_format())

        ttk.Button(top, text="Speichern", command=self.save).pack(side="right", padx=3)
        ttk.Button(top, text="Schließen", command=self.close).pack(side="right", padx=3)

        # --- Kartengröße / Foto-Fenster ---------------------------------
        opts = ttk.Frame(self)
        opts.pack(fill="x", padx=6, pady=2)
        ttk.Label(opts, text="Kartengröße:").pack(side="left")
        self.preset_var = tk.StringVar(value="CR80 (85,6 x 53,98 mm)")
        preset = ttk.Combobox(opts, textvariable=self.preset_var, width=24,
                              values=list(CARD_PRESETS), state="readonly")
        preset.pack(side="left", padx=4)
        preset.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())

        self.card_w = LabeledEntry(opts, "Breite:", unit="mm")
        self.card_w.pack(side="left", padx=2)
        self.card_h = LabeledEntry(opts, "Höhe:", unit="mm")
        self.card_h.pack(side="left", padx=2)
        self.card_w.set(self.layout.card.get("width_mm", 85.6))
        self.card_h.set(self.layout.card.get("height_mm", 53.98))
        for entry in (self.card_w, self.card_h):
            entry.entry.bind("<Return>", lambda e: self._apply_card_size())
            entry.entry.bind("<FocusOut>", lambda e: self._apply_card_size())

        ttk.Label(opts, text=" Kartenfläche:").pack(side="left")
        self.card_bg_btn = ColorButton(opts, self.layout.card.get("background", "#ffffff"),
                                       command=self._apply_card_look)
        self.card_bg_btn.pack(side="left", padx=2)
        ttk.Label(opts, text="Rundung:").pack(side="left")
        self.card_radius_var = tk.StringVar(
            value=f"{float(self.layout.card.get('corner_radius_mm', 0.0)):.1f}")
        ttk.Entry(opts, textvariable=self.card_radius_var, width=5).pack(side="left")
        ttk.Label(opts, text="mm").pack(side="left")
        self.card_radius_var.trace_add("write", lambda *_a: self._apply_card_look())

        ttk.Label(opts, text="  Augenhöhe:").pack(side="left")
        self.eye_var = tk.StringVar(value=f"{float(self.layout.photo_window.get('eye_height_ratio', 0.42)) * 100:.0f}")
        ttk.Entry(opts, textvariable=self.eye_var, width=4).pack(side="left")
        ttk.Label(opts, text="%").pack(side="left")
        ttk.Label(opts, text=" Kopfabstand:").pack(side="left")
        self.head_var = tk.StringVar(value=f"{float(self.layout.photo_window.get('head_margin_mm', 3.0)):.1f}")
        ttk.Entry(opts, textvariable=self.head_var, width=5).pack(side="left")
        ttk.Label(opts, text="mm").pack(side="left")
        ttk.Label(opts, text=" Gesichtshöhe:").pack(side="left")
        self.fill_var = tk.StringVar(value=f"{float(self.layout.photo_window.get('face_fill_ratio', 0.7)) * 100:.0f}")
        ttk.Entry(opts, textvariable=self.fill_var, width=4).pack(side="left")
        ttk.Label(opts, text="% der Foto-Höhe").pack(side="left")
        for var, handler in ((self.eye_var, self._apply_photo_window),
                             (self.head_var, self._apply_photo_window),
                             (self.fill_var, self._apply_photo_window)):
            var.trace_add("write", lambda *_a, h=handler: h())

        # --- Hauptspalten ----------------------------------------------
        main = ttk.Panedwindow(self, orient="horizontal")
        main.pack(fill="both", expand=True, padx=6, pady=4)

        # Elementliste
        left = ttk.Frame(main)
        main.add(left, weight=1)
        ttk.Label(left, text="Elemente").pack(anchor="w")
        self.listbox = tk.Listbox(left, height=18, exportselection=False)
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._on_select())

        add_row = ttk.Frame(left)
        add_row.pack(fill="x", pady=2)
        self.new_type_var = tk.StringVar(value="text")
        ttk.Combobox(add_row, textvariable=self.new_type_var, width=14, state="readonly",
                     values=list(ELEMENT_LABELS)).pack(side="left")
        ttk.Button(add_row, text="Hinzufügen", command=self._add_element).pack(side="left", padx=2)

        btn_row = ttk.Frame(left)
        btn_row.pack(fill="x", pady=2)
        ttk.Button(btn_row, text="Duplizieren", command=self._dup_element).pack(side="left", padx=1)
        ttk.Button(btn_row, text="Entfernen", command=self._del_element).pack(side="left", padx=1)
        ttk.Button(btn_row, text="↑", width=2, command=lambda: self._move_element(-1)).pack(side="left")
        ttk.Button(btn_row, text="↓", width=2, command=lambda: self._move_element(1)).pack(side="left")

        # Vorschau
        center = ttk.Frame(main)
        main.add(center, weight=4)
        werkzeug = ttk.Frame(center)
        werkzeug.pack(fill="x", pady=(0, 2))
        self.undo_btn = ttk.Button(werkzeug, text="⟲ Rückgängig", width=14,
                                   command=self.undo)
        self.undo_btn.pack(side="left")
        self.redo_btn = ttk.Button(werkzeug, text="⟳ Wiederholen", width=14,
                                   command=self.redo)
        self.redo_btn.pack(side="left", padx=(4, 12))
        ttk.Checkbutton(werkzeug, text="Raster & Einrasten (1 mm)",
                        variable=self.snap_var,
                        command=self._redraw).pack(side="left")
        ttk.Label(werkzeug, text="  Strg+Z / Strg+Y").pack(side="left")
        self.canvas = tk.Canvas(center, background="#e8e8e8", highlightthickness=1,
                                highlightbackground="#aaaaaa")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-Shift-Z>", lambda e: self.redo())
        self._update_undo_buttons()

        # Eigenschaften
        right = ttk.Frame(main)
        main.add(right, weight=2)
        self._build_properties(right)

    def _build_properties(self, parent) -> None:
        self.props = {}
        self.prop_rows: dict[str, ttk.Frame] = {}
        self.prop_labels: dict[str, ttk.Label] = {}
        self._cross_field_choice_map: dict[str, str] = {}
        ttk.Label(parent, text="Eigenschaften").pack(anchor="w")

        body = ttk.Frame(parent)
        body.pack(fill="both", expand=True)
        try:
            from .theme import resolve_ui

            canvas_bg = resolve_ui(self.settings)["background"]
        except Exception:
            canvas_bg = "#F3F6FB"
        self.property_canvas = tk.Canvas(
            body, background=canvas_bg, borderwidth=0, highlightthickness=0)
        self.property_scrollbar = ttk.Scrollbar(
            body, orient="vertical", command=self.property_canvas.yview)
        self.property_canvas.configure(yscrollcommand=self.property_scrollbar.set)
        self.property_scrollbar.pack(side="right", fill="y")
        self.property_canvas.pack(side="left", fill="both", expand=True)
        frame = ttk.Frame(self.property_canvas)
        self._property_window = self.property_canvas.create_window(
            (0, 0), window=frame, anchor="nw")
        frame.bind(
            "<Configure>",
            lambda _event: self.property_canvas.configure(
                scrollregion=self.property_canvas.bbox("all")),
        )
        self.property_canvas.bind(
            "<Configure>",
            lambda event: self.property_canvas.itemconfigure(
                self._property_window, width=event.width),
        )

        def row(label: str, widget_factory, key: str = "") -> tk.Widget:
            r = ttk.Frame(frame)
            r.pack(fill="x", pady=1)
            label_widget = ttk.Label(r, text=label, width=15, anchor="w")
            label_widget.pack(side="left")
            if key:
                self.prop_rows[key] = r
                self.prop_labels[key] = label_widget
            widget = widget_factory(r)
            if isinstance(widget, (ttk.Entry, tk.Entry, ttk.Combobox)):
                widget.pack(side="left", fill="x", expand=True)
            else:
                widget.pack(side="left")
            return widget

        self.props["type_label"] = row("Typ:", lambda r: ttk.Label(r, text="-"))

        self.props["x"] = row("X (mm):", lambda r: ttk.Entry(r, width=8))
        self.props["y"] = row("Y (mm):", lambda r: ttk.Entry(r, width=8))
        self.props["w"] = row("Breite (mm):", lambda r: ttk.Entry(r, width=8))
        self.props["h"] = row("Höhe (mm):", lambda r: ttk.Entry(r, width=8))
        self.px_label = row("Pixel @300dpi:", lambda r: ttk.Label(r, text="-"))

        self.props["text"] = row("Text:", lambda r: ttk.Entry(r), key="text")
        self.props["field"] = row("Feld:", lambda r: ttk.Combobox(
            r, values=self._field_values()), key="field")
        self.props["src"] = row("Bilddatei:", lambda r: ttk.Entry(r))

        self.props["font_family"] = row("Schriftart:", lambda r: ttk.Combobox(
            r, values=available_font_families()))
        self.props["font_size_pt"] = row("Schriftgröße:", lambda r: ttk.Entry(r, width=8))
        self.props["bold_var"] = tk.BooleanVar(value=False)
        self.props["italic_var"] = tk.BooleanVar(value=False)
        row("Schriftschnitt:", lambda r: ttk.Checkbutton(
            r, text="fett", variable=self.props["bold_var"]))
        row("", lambda r: ttk.Checkbutton(
            r, text="kursiv", variable=self.props["italic_var"]))

        self.props["color_btn"] = row("Textfarbe:", lambda r: ColorButton(r, "#000000"))
        self.props["align"] = row("Ausrichtung:", lambda r: ttk.Combobox(
            r, values=ALIGN_VALUES, width=8, state="readonly"))
        self.props["valign"] = row("Vertikal:", lambda r: ttk.Combobox(
            r, values=VALIGN_VALUES, width=8, state="readonly"))

        self.props["wrap_var"] = tk.BooleanVar(value=True)
        row("Zeilenumbruch:", lambda r: ttk.Checkbutton(
            r, text="aktiv", variable=self.props["wrap_var"]))
        self.props["line_spacing"] = row("Zeilenabstand:", lambda r: ttk.Entry(r, width=8))
        self.props["padding_mm"] = row("Innenabstand:", lambda r: ttk.Entry(r, width=8))

        self.props["fill_btn"] = row("Füllfarbe:", lambda r: ColorButton(r, "", allow_empty=True))
        self.props["border_btn"] = row("Rahmenfarbe:", lambda r: ColorButton(r, "", allow_empty=True))
        self.props["border_width_mm"] = row("Rahmenstärke:", lambda r: ttk.Entry(r, width=8))
        self.props["corner_radius_mm"] = row("Rundung:", lambda r: ttk.Entry(r, width=8))
        self.props["marke"] = row("Marke:", lambda r: ttk.Combobox(
            r, values=("kreuz", "haken", "punkt")), key="marke")
        self.props["checked_var"] = tk.BooleanVar(value=False)
        self.props["checked_box"] = row("Standard:", lambda r: ttk.Checkbutton(
            r, text="gesetzt", variable=self.props["checked_var"]), key="checked")

        self.props["visible_var"] = tk.BooleanVar(value=True)
        row("Sichtbar:", lambda r: ttk.Checkbutton(
            r, text="sichtbar", variable=self.props["visible_var"]), key="visible")

        clear_row = ttk.Frame(frame)
        clear_row.pack(fill="x", pady=4)
        ttk.Button(clear_row, text="Füllfarbe entfernen",
                   command=lambda: self.props["fill_btn"].set("")).pack(side="left", padx=1)
        ttk.Button(clear_row, text="Rahmen entfernen",
                   command=lambda: self.props["border_btn"].set("")).pack(side="left", padx=1)
        ttk.Button(frame, text="Werte übernehmen", command=self._apply_props).pack(fill="x", pady=6)

        self._property_scroll_tag = f"PropertyScroll{id(self)}"
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_class(self._property_scroll_tag, sequence, self._on_property_mousewheel)
        self._bind_property_scroll_widgets(body)
        self.bind("<Destroy>", self._cleanup_property_scroll_bindings, add="+")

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

    def _bind_property_scroll_widgets(self, widget: tk.Misc) -> None:
        """Binde Mausradereignisse ausschließlich an den Eigenschaftenbereich."""
        tags = widget.bindtags()
        if self._property_scroll_tag not in tags:
            widget.bindtags((self._property_scroll_tag, *tags))
        for child in widget.winfo_children():
            self._bind_property_scroll_widgets(child)

    def _on_property_mousewheel(self, event) -> str:
        delta = getattr(event, "delta", 0)
        if delta:
            units = -int(delta / 120) if abs(delta) >= 120 else (-1 if delta > 0 else 1)
        elif getattr(event, "num", None) == 4:
            units = -1
        elif getattr(event, "num", None) == 5:
            units = 1
        else:
            return "break"
        self.property_canvas.yview_scroll(units, "units")
        return "break"

    def _cleanup_property_scroll_bindings(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.unbind_class(self._property_scroll_tag, sequence)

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

    def _set_property_row_visible(self, key: str, visible: bool, *, before: str = "") -> None:
        row = self.prop_rows[key]
        if visible and not row.winfo_manager():
            if before:
                row.pack(fill="x", pady=1, before=self.prop_rows[before])
            else:
                row.pack(fill="x", pady=1)
        elif not visible and row.winfo_manager():
            row.pack_forget()

    def _configure_element_field(self, element: LayoutElement) -> None:
        field_widget = self.props["field"]
        if element.type == "kreuz":
            options, selected, self._cross_field_choice_map = self._kreuz_field_choices(element)
            field_widget.configure(values=options, state="readonly")
            field_widget.set(selected)
            self.prop_labels["field"].configure(text="Berechtigung:")
            self._set_property_row_visible("text", False)
            self._set_property_row_visible(
                "checked", selected == STATIC_CROSS_FIELD_LABEL, before="visible")
        else:
            self._cross_field_choice_map = {}
            field_widget.configure(values=self._field_values(), state="normal")
            field_widget.set(element.field)
            self.prop_labels["field"].configure(text="Feld:")
            self._set_property_row_visible("text", True, before="field")
            self._set_property_row_visible("checked", False)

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
        return person

    # ------------------------------------------------------------------
    # Vorschau
    # ------------------------------------------------------------------
    def _redraw(self) -> None:
        self.canvas.delete("all")
        layout = self.layout
        try:
            img = render_side(layout, self.side, self._sample_person(),
                              self._sample_photo, dpi=PREVIEW_DPI, scale=1.0,
                              logo=self._profil_logo)
        except Exception:
            return

        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        scale = min(cw / img.width, ch / img.height, 2.5)
        self._scale = scale
        scaled = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
        from PIL import ImageTk

        self._photo_ref = ImageTk.PhotoImage(scaled)
        ox = (cw - scaled.width) // 2
        oy = (ch - scaled.height) // 2
        self._origin = (ox, oy)
        self.canvas.create_image(ox, oy, image=self._photo_ref, anchor="nw")

        # Raster (5-mm-Schritt) über der Karte, wenn aktiviert
        if self.snap_var.get():
            px_per_mm = PREVIEW_DPI / 25.4 * scale
            card_w = float(self.layout.card.get("width_mm", 85.6))
            card_h = float(self.layout.card.get("height_mm", 53.98))
            mm = 5
            while mm < card_w:
                x = ox + mm * px_per_mm
                self.canvas.create_line(x, oy, x, oy + card_h * px_per_mm,
                                        fill="#94a3b8", dash=(1, 3))
                mm += 5
            mm = 5
            while mm < card_h:
                y = oy + mm * px_per_mm
                self.canvas.create_line(ox, y, ox + card_w * px_per_mm, y,
                                        fill="#94a3b8", dash=(1, 3))
                mm += 5

        if self.selected is not None and self.selected.visible:
            e = self.selected
            x0 = ox + e.x_mm / 25.4 * PREVIEW_DPI * scale
            y0 = oy + e.y_mm / 25.4 * PREVIEW_DPI * scale
            x1 = x0 + e.w_mm / 25.4 * PREVIEW_DPI * scale
            y1 = y0 + e.h_mm / 25.4 * PREVIEW_DPI * scale
            self.canvas.create_rectangle(x0, y0, x1, y1, outline="#cc0000", width=2,
                                         dash=(4, 2))

        # Canva-Abstandshilfen: Linien mit Wert zwischen den Elementen
        for h in self._drag_hinweise:
            px_pro_mm = PREVIEW_DPI / 25.4 * scale
            gx0 = ox + h.x0 * px_pro_mm
            gy0 = oy + h.y0 * px_pro_mm
            gx1 = ox + h.x1 * px_pro_mm
            gy1 = oy + h.y1 * px_pro_mm
            self.canvas.create_line(gx0, gy0, gx1, gy1,
                                    fill="#ec4899", width=2)
            mx, my = (gx0 + gx1) / 2, (gy0 + gy1) / 2
            self.canvas.create_rectangle(mx - 24, my - 10, mx + 24, my + 10,
                                         fill="#ffffff", outline="#ec4899")
            self.canvas.create_text(mx, my, text=f"{h.abstand:g} mm",
                                    fill="#be185d",
                                    font=("Segoe UI", 9))

    # ------------------------------------------------------------------
    # Elementliste
    # ------------------------------------------------------------------
    def _elements(self) -> list[LayoutElement]:
        return self.layout.elements(self.side)

    def _refresh_element_list(self) -> None:
        self.listbox.delete(0, "end")
        for e in self._elements():
            label = ELEMENT_LABELS.get(e.type, e.type)
            if e.type == "kreuz":
                field = str(e.field or "")
                if field.startswith("berechtigungen."):
                    detail = field.split(".", 1)[1]
                elif field in LEGACY_LIST_FIELDS:
                    detail = str(e.extra.get("schluessel", "") or e.text or field)
                elif field.startswith("extras."):
                    detail = f"Excel: {field.split('.', 1)[1]}"
                else:
                    detail = field or e.text or "statisch"
            else:
                detail = e.text or e.field or e.src or ""
            if len(detail) > 18:
                detail = detail[:17] + "…"
            mark = "" if e.visible else " (verborgen)"
            self.listbox.insert("end", f"{label}: {detail}{mark}")
        if self.selected in self._elements():
            index = self._elements().index(self.selected)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(index)

    def _on_select(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        index = selection[0]
        elements = self._elements()
        if index < len(elements):
            self.selected = elements[index]
            self._load_props()
            self._redraw()

    # ------------------------------------------------------------------
    # Eigenschaften laden/schreiben
    # ------------------------------------------------------------------
    def _load_props(self) -> None:
        e = self.selected
        if e is None:
            return
        self._loading_props = True
        try:
            self.props["type_label"].configure(text=ELEMENT_LABELS.get(e.type, e.type))
            self.props["x"].delete(0, "end")
            self.props["x"].insert(0, f"{e.x_mm:.1f}")
            self.props["y"].delete(0, "end")
            self.props["y"].insert(0, f"{e.y_mm:.1f}")
            self.props["w"].delete(0, "end")
            self.props["w"].insert(0, f"{e.w_mm:.1f}")
            self.props["h"].delete(0, "end")
            self.props["h"].insert(0, f"{e.h_mm:.1f}")
            self.px_label.configure(
                text=f"{mm_to_px_str(e.w_mm, 300)} x {mm_to_px_str(e.h_mm, 300)} px")
            self.props["text"].delete(0, "end")
            self.props["text"].insert(0, e.text)
            self._configure_element_field(e)
            self.props["src"].delete(0, "end")
            self.props["src"].insert(0, e.src)
            self.props["font_family"].set(e.font_family)
            self.props["font_size_pt"].delete(0, "end")
            self.props["font_size_pt"].insert(0, f"{e.font_size_pt:.1f}")
            self.props["bold_var"].set(e.bold)
            self.props["italic_var"].set(e.italic)
            self.props["color_btn"].set(e.color)
            self.props["align"].set(e.align)
            self.props["valign"].set(e.valign)
            self.props["wrap_var"].set(e.wrap)
            self.props["line_spacing"].delete(0, "end")
            self.props["line_spacing"].insert(0, f"{e.line_spacing:.2f}")
            self.props["padding_mm"].delete(0, "end")
            self.props["padding_mm"].insert(0, f"{e.padding_mm:.1f}")
            self.props["fill_btn"].set(e.fill)
            self.props["border_btn"].set(e.border_color)
            self.props["border_width_mm"].delete(0, "end")
            self.props["border_width_mm"].insert(0, f"{e.border_width_mm:.2f}")
            self.props["corner_radius_mm"].delete(0, "end")
            self.props["corner_radius_mm"].insert(0, f"{e.corner_radius_mm:.1f}")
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
    def _add_element(self) -> None:
        self._push_undo()
        type_name = self.new_type_var.get()
        element = LayoutElement(type=type_name, x_mm=5, y_mm=5, w_mm=30, h_mm=10)
        if type_name == "text":
            element.text = "Neuer Text"
        elif type_name == "field":
            element.field = "name"
        elif type_name == "photo":
            element.w_mm, element.h_mm = 27.0, 36.0
        elif type_name == "kreuz":
            element.field = ""
            element.w_mm, element.h_mm = 3.0, 3.0
            element.border_color = "#333333"
            element.border_width_mm = 0.3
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
    # Canvas-Maus (Drag & Drop)
    # ------------------------------------------------------------------
    def _hit_test(self, cx: float, cy: float) -> LayoutElement | None:
        ox, oy = getattr(self, "_origin", (0, 0))
        scale = getattr(self, "_scale", 1.0)
        mm_x = (cx - ox) / (PREVIEW_DPI / 25.4 * scale)
        mm_y = (cy - oy) / (PREVIEW_DPI / 25.4 * scale)
        for e in reversed(self._elements()):
            if e.visible and e.x_mm <= mm_x <= e.x_mm + e.w_mm and e.y_mm <= mm_y <= e.y_mm + e.h_mm:
                return e
        return None

    def _on_canvas_press(self, event) -> None:
        element = self._hit_test(event.x, event.y)
        self.selected = element
        self._drag_start = (event.x, event.y)
        self._drag_pushed = False
        if element is not None:
            self._load_props()
            self._refresh_element_list()
        self._redraw()

    def _on_canvas_drag(self, event) -> None:
        if self.selected is None or self._drag_start is None:
            return
        if not self._drag_pushed:
            self._push_undo()          # genau ein Rückgängig-Schritt je Ziehen
            self._drag_pushed = True
        scale = getattr(self, "_scale", 1.0)
        dx_mm = (event.x - self._drag_start[0]) / (PREVIEW_DPI / 25.4 * scale)
        dy_mm = (event.y - self._drag_start[1]) / (PREVIEW_DPI / 25.4 * scale)
        self.selected.x_mm = round(self.selected.x_mm + dx_mm, 2)
        self.selected.y_mm = round(self.selected.y_mm + dy_mm, 2)
        # Canva-Prinzip: zuerst auf vorhandene Abstände einrasten,
        # sonst (wenn aktiviert) auf das 1-mm-Raster.
        rect = (self.selected.x_mm, self.selected.y_mm,
                self.selected.w_mm, self.selected.h_mm)
        andere = [(e.x_mm, e.y_mm, e.w_mm, e.h_mm)
                  for e in self._elements() if e is not self.selected]
        x_kanten, y_kanten = nachbar_kanten(*rect, andere)
        x_ref, y_ref = referenz_abstaende([rect] + andere)
        x_s = schnapp_achse(self.selected.x_mm, x_kanten, x_ref, self.selected.w_mm)
        y_s = schnapp_achse(self.selected.y_mm, y_kanten, y_ref, self.selected.h_mm)
        if x_s is not None:
            self.selected.x_mm = x_s
        elif self.snap_var.get():
            self.selected.x_mm = round(self.selected.x_mm)
        if y_s is not None:
            self.selected.y_mm = y_s
        elif self.snap_var.get():
            self.selected.y_mm = round(self.selected.y_mm)
        self._drag_hinweise = abstands_hinweise(
            self.selected.x_mm, self.selected.y_mm,
            self.selected.w_mm, self.selected.h_mm, andere)
        self._drag_start = (event.x, event.y)
        self._load_props()
        self._redraw()

    def _on_canvas_release(self, _event) -> None:
        self._drag_start = None
        self._drag_pushed = False
        self._drag_hinweise = []
        self._redraw()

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
        self._push_undo(coalesce=True)
        self.layout.card["width_mm"] = self.card_w.get_float(85.6)
        self.layout.card["height_mm"] = self.card_h.get_float(53.98)
        self._redraw()

    def _apply_card_look(self) -> None:
        """Kartenfarbe und Eck-Rundung übernehmen."""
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
        self.name_var.set(self.layout.name)
        self.card_w.set(self.layout.card.get("width_mm", 85.6))
        self.card_h.set(self.layout.card.get("height_mm", 53.98))
        self.card_bg_btn.set(self.layout.card.get("background", "#ffffff"))
        self.card_radius_var.set(f"{float(self.layout.card.get('corner_radius_mm', 0.0)):.1f}")
        pw = self.layout.photo_window or {}
        self.eye_var.set(f"{float(pw.get('eye_height_ratio', 0.42)) * 100:.0f}")
        self.head_var.set(f"{float(pw.get('head_margin_mm', 3.0)):.1f}")
        self.fill_var.set(f"{float(pw.get('face_fill_ratio', 0.7)) * 100:.0f}")
        self.back_format_var.set(self.layout.back_format)

    def _apply_preset(self) -> None:
        size = CARD_PRESETS.get(self.preset_var.get())
        if size:
            self.card_w.set(size[0])
            self.card_h.set(size[1])
            self._apply_card_size()

    def _apply_photo_window(self) -> None:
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
        self._push_undo(coalesce=True)
        self.layout.back_format = self.back_format_var.get()

    def _on_side(self) -> None:
        self.side = self.side_var.get()
        self.selected = None
        self._refresh_element_list()
        self._redraw()

    def _new_layout(self) -> None:
        from ..profiles_io import create_default_layout

        layout = create_default_layout()
        layout.name = f"Layout {len(self.profile.layouts) + 1}"
        self.profile.layouts.append(layout)
        self.profile.active_layout_id = layout.id
        self.layout = layout
        self._sync_card_widgets()
        self.selected = None
        self._refresh_element_list()
        self._redraw()

    def _dup_layout(self) -> None:
        data = self.layout.to_dict()
        copy = CardLayout.from_dict(data)
        copy.id = ""
        copy.name = f"{self.layout.name} (Kopie)"
        self.profile.layouts.append(copy)
        self.profile.active_layout_id = copy.id
        self.layout = copy
        self._sync_card_widgets()
        self._redraw()

    def _del_layout(self) -> None:
        if len(self.profile.layouts) <= 1:
            messagebox.showinfo("Layout-Konfigurator",
                                "Das letzte Layout kann nicht gelöscht werden.")
            return
        if messagebox.askyesno("Layout-Konfigurator",
                               f"Layout '{self.layout.name}' löschen?"):
            self.profile.layouts.remove(self.layout)
            self.layout = self.profile.active_layout()
            self.profile.active_layout_id = self.layout.id
            self._sync_card_widgets()
            self._redraw()

    def _import_layout(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title="Layout importieren",
            filetypes=[("Layout (JSON)", "*.json"), ("Alle Dateien", "*.*")])
        if not path:
            return
        try:
            layout = import_layout(Path(path))
        except Exception as exc:
            messagebox.showerror("Layout-Konfigurator", f"Import fehlgeschlagen:\n{exc}")
            return
        layout.name = f"{layout.name} (importiert)"
        self.profile.layouts.append(layout)
        self.profile.active_layout_id = layout.id
        self.layout = layout
        self._sync_card_widgets()
        self._redraw()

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
        self.save()
        self.destroy()
