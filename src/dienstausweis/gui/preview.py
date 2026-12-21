"""Vorschau-Fenster: Quellfoto, Zuschnitt und Karte – mit Nachkorrektur.

Klick auf eine Statuszeile öffnet die Vorschau der zugehörigen Person.
Für Zeilen mit zugeordnetem Foto kann der Zuschnitt manuell nachkorrigiert
werden (Verschieben X/Y, Zoom); die Korrektur wird gespeichert und beim
nächsten Lauf automatisch angewendet.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

from ..models import PersonRecord
from ..photo import load_image, process_photo
from ..rendering import photo_window_of, render_side
from .windows import show_window

VORSCHAU_DPI = 96


def fit_image(img: Image.Image, max_w: int, max_h: int) -> Image.Image:
    """Skaliert ein Bild in ein Vorschaufenster (Seitenverhältnis bleibt)."""
    factor = min(max_w / max(1, img.width), max_h / max(1, img.height))
    size = (max(1, int(img.width * factor)), max(1, int(img.height * factor)))
    return img.resize(size, Image.Resampling.LANCZOS)


class PreviewDialog(tk.Toplevel):
    """Zeigt Foto, Zuschnitt und Karte; erlaubt manuelle Zuschnittkorrektur."""

    def __init__(self, master, record: PersonRecord, layout, settings,
                 on_saved=None, logo=None):
        super().__init__(master)
        self.withdraw()
        self.record = record
        self.layout = layout
        self.settings = settings
        self._on_saved = on_saved
        self._logo = logo
        self.title(f"Vorschau – {record.person.display_name}")
        self.protocol("WM_DELETE_WINDOW", self.close)

        self._refs: dict = {}   # PhotoImage je Label (gegen GC)

        oben = ttk.Frame(self)
        oben.pack(fill="both", expand=True, padx=10, pady=(10, 4))

        # --- Quellfoto ---------------------------------------------------
        links = ttk.Labelframe(oben, text="  Quellfoto  ")
        links.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.source_label = ttk.Label(links, anchor="center")
        self.source_label.pack(fill="both", expand=True, padx=6, pady=6)

        # --- Zuschnitt ---------------------------------------------------
        mitte = ttk.Labelframe(oben, text="  Zuschnitt (Ausweisfoto)  ")
        mitte.pack(side="left", fill="both", expand=True, padx=6)
        self.crop_label = ttk.Label(mitte, anchor="center")
        self.crop_label.pack(fill="both", expand=True, padx=6, pady=6)

        # --- Karten-Vorschau ---------------------------------------------
        rechts = ttk.Labelframe(oben, text="  Ausweis-Vorderseite  ")
        rechts.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self.card_label = ttk.Label(rechts, anchor="center")
        self.card_label.pack(fill="both", expand=True, padx=6, pady=6)

        # --- Korrektur ---------------------------------------------------
        self.korrektur = ttk.Labelframe(self, text="  Manuelle Korrektur  ")
        self.korrektur.pack(fill="x", padx=10, pady=4)
        reihe = ttk.Frame(self.korrektur)
        reihe.pack(fill="x", padx=8, pady=6)

        ttk.Label(reihe, text="Verschieben X (%):").pack(side="left")
        self.off_x = tk.StringVar(value="0")
        ttk.Spinbox(reihe, from_=-50, to=50, increment=1, width=6,
                    textvariable=self.off_x).pack(side="left", padx=(2, 12))
        ttk.Label(reihe, text="Verschieben Y (%):").pack(side="left")
        self.off_y = tk.StringVar(value="0")
        ttk.Spinbox(reihe, from_=-50, to=50, increment=1, width=6,
                    textvariable=self.off_y).pack(side="left", padx=(2, 12))
        ttk.Label(reihe, text="Zoom (%):").pack(side="left")
        self.zoom = tk.StringVar(value="100")
        ttk.Spinbox(reihe, from_=50, to=250, increment=5, width=6,
                    textvariable=self.zoom).pack(side="left", padx=(2, 12))

        tasten = ttk.Frame(self.korrektur)
        tasten.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Button(tasten, text="Neu berechnen", command=self._neu_berechnen).pack(side="left")
        ttk.Button(tasten, text="Zurücksetzen", command=self._zuruecksetzen).pack(side="left", padx=4)
        ttk.Button(tasten, text="Korrektur speichern", style="Accent.TButton",
                   command=self._speichern).pack(side="left")
        ttk.Button(tasten, text="Schließen", command=self.close).pack(side="right")

        self.status = ttk.Label(self, text="", anchor="w")
        self.status.pack(fill="x", padx=12, pady=(0, 8))

        self._load()
        self._anwenden()
        show_window(self, master, 960, 600, 640, 440)

    # ------------------------------------------------------------------
    def _load(self) -> None:
        """Lädt gespeicherte Korrektur und zeigt Quellfoto."""
        if self.record.photo_path:
            overrides = self.settings.get("crop_overrides") or {}
            gespeichert = overrides.get(Path(self.record.photo_path).name) or {}
            self.off_x.set(str(int(round(float(gespeichert.get("offset_x", 0.0)) * 100))))
            self.off_y.set(str(int(round(float(gespeichert.get("offset_y", 0.0)) * 100))))
            self.zoom.set(str(int(round(float(gespeichert.get("zoom", 1.0)) * 100))))
            try:
                source = load_image(self.record.photo_path)
                self._zeige(self.source_label, fit_image(source, 300, 380))
                self.status.configure(text=f"Quelle: {Path(self.record.photo_path).name}")
            except Exception as exc:
                self.status.configure(text=f"Quellfoto konnte nicht geladen werden: {exc}")
        else:
            self.status.configure(text="Diese Person hat kein zugeordnetes Foto.")
            for widget in self.korrektur.winfo_children():
                for kind in widget.winfo_children():
                    if isinstance(kind, (ttk.Spinbox, ttk.Button)):
                        kind.configure(state="disabled")

    def _werte(self) -> tuple[tuple[float, float], float]:
        def zahl(wert: str, standard: float) -> float:
            try:
                return float(wert.replace(",", ".")) / 100.0
            except ValueError:
                return standard

        off_x = zahl(self.off_x.get(), 0.0)
        off_y = zahl(self.off_y.get(), 0.0)
        zoom = max(0.2, zahl(self.zoom.get(), 1.0))
        return (off_x, off_y), zoom

    def _anwenden(self) -> None:
        """Berechnet Zuschnitt und Karte neu und zeigt sie an."""
        if not self.record.photo_path:
            # Karte ohne Foto trotzdem zeigen
            karte = render_side(self.layout, "front", self.record.person, None,
                                dpi=VORSCHAU_DPI, scale=0.5, logo=self._logo)
            self._zeige(self.card_label, fit_image(karte, 300, 220))
            return
        (off_x, off_y), zoom = self._werte()
        win_w, win_h = photo_window_of(self.layout)
        pw = self.layout.photo_window or {}
        ergebnis = process_photo(
            self.record.photo_path,
            window_w_mm=win_w, window_h_mm=win_h,
            eye_height_ratio=float(pw.get("eye_height_ratio", 0.42)),
            head_margin_mm=float(pw.get("head_margin_mm", 3.0)),
            face_fill_ratio=float(pw.get("face_fill_ratio", 0.70)),
            dpi=VORSCHAU_DPI,
            crop_offset=(off_x, off_y), crop_zoom=zoom,
        )
        if ergebnis.image is not None:
            self._zeige(self.crop_label, fit_image(ergebnis.image, 260, 380))
            karte = render_side(self.layout, "front", self.record.person,
                                ergebnis.image, dpi=VORSCHAU_DPI, scale=0.5,
                                logo=self._logo)
            self._zeige(self.card_label, fit_image(karte, 300, 220))
            self.status.configure(
                text=f"{ergebnis.status}: {ergebnis.message}")
        else:
            self.status.configure(text=ergebnis.message)

    def _zeige(self, label: ttk.Label, img: Image.Image) -> None:
        ref = ImageTk.PhotoImage(img)
        self._refs[label] = ref
        label.configure(image=ref)

    # ------------------------------------------------------------------
    def _neu_berechnen(self) -> None:
        self._anwenden()

    def _zuruecksetzen(self) -> None:
        self.off_x.set("0")
        self.off_y.set("0")
        self.zoom.set("100")
        self._anwenden()

    def _speichern(self) -> None:
        """Korrektur dauerhaft speichern (wird im nächsten Lauf verwendet)."""
        if not self.record.photo_path:
            return
        (off_x, off_y), zoom = self._werte()
        overrides = dict(self.settings.get("crop_overrides") or {})
        key = Path(self.record.photo_path).name
        if off_x == 0.0 and off_y == 0.0 and zoom == 1.0:
            overrides.pop(key, None)
        else:
            overrides[key] = {"offset_x": off_x, "offset_y": off_y, "zoom": zoom}
        self.settings.data["crop_overrides"] = overrides
        self.settings.save()
        self.status.configure(
            text="Korrektur gespeichert – sie wird beim nächsten Generieren verwendet.")
        if self._on_saved:
            self._on_saved()

    def close(self) -> None:
        self.destroy()
