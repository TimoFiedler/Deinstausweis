"""Datenmodelle: Layout-Elemente, Karten-Layout, Profil, Person, Foto-Ergebnis.

Alle Modelle serialisieren sich nach/von JSON (portable Speicherung).
Unbekannte Schlüssel bleiben beim Laden erhalten (vorwärtskompatibel).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from dataclasses import field as dc_field
from typing import Any

# Aktuelle Version des JSON-Datenformats (Profile und Layouts).
# Dateien OHNE dieses Feld stammen aus älteren Versionen und werden als
# Version 1 gelesen – die Abwärtskompatibilität bleibt damit erhalten.
SCHEMA_VERSION = 1


def migrate_dict(d: dict, art: str) -> tuple[dict, list[str]]:
    """Führt einen alten Datenbestand auf SCHEMA_VERSION hoch.

    Liefert (Daten, Hinweise). Hinweise beschreiben u. a. Dateien, die aus
    einer NEUEREN App-Version stammen – sie werden tolerant gelesen.
    Bei Formatänderungen kommen hier Migrationsstufen dazu:
        while version < SCHEMA_VERSION: d = _migrate_vN(d); version += 1
    """
    hinweise: list[str] = []
    try:
        version = int(d.get("schema_version", 1) or 1)
    except (TypeError, ValueError):
        version = 1
    if version > SCHEMA_VERSION:
        hinweise.append(
            f"{art}: Datei hat Schema-Version {version}, diese App kennt "
            f"höchstens {SCHEMA_VERSION} – wird tolerant gelesen.")
        return d, hinweise
    d = dict(d)
    d.setdefault("schema_version", SCHEMA_VERSION)
    return d, hinweise

# ---------------------------------------------------------------------------
# Layout-Elemente
# ---------------------------------------------------------------------------

ELEMENT_TYPES = ("photo", "text", "field", "image", "logo", "kreuz", "rect", "ellipse", "line")

# Felder, die dynamisch aus der Mitarbeiter.xlsx befüllt werden können.
DYNAMIC_FIELDS = (
    "name",              # Nachname Vorname
    "nachname",
    "vorname",
    "zugehoerigkeit",
    "personalnummer",
    "flex_items",        # zutreffende Tätigkeiten (FLEX, 1) – mehrzeilig
    "kuerzel",           # Rohe Abkürzungen (Länderbahn) – mehrzeilig
    "kuerzel_klartext",  # aufgelöste Abkürzungen – mehrzeilig
    "berechtigungen_liste",  # nur zutreffende Berechtigungen, lückenlos untereinander
)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@dataclass
class LayoutElement:
    """Ein platzierbares Element auf einer Kartenseite (Koordinaten in mm)."""

    type: str = "text"
    id: str = ""
    x_mm: float = 0.0
    y_mm: float = 0.0
    w_mm: float = 30.0
    h_mm: float = 10.0
    visible: bool = True
    # Inhalt
    text: str = ""        # statischer Text (type=text)
    field: str = "name"   # dynamisches Feld (type=field)
    src: str = ""         # Bilddatei (type=image)
    # Typografie
    font_family: str = "DejaVu Sans"
    font_size_pt: float = 9.0
    bold: bool = False
    italic: bool = False
    color: str = "#000000"
    # Ausrichtung / Umbruch
    align: str = "left"       # left|center|right
    valign: str = "top"       # top|middle|bottom
    wrap: bool = True
    line_spacing: float = 1.15
    padding_mm: float = 0.5
    # Form / Rahmen
    fill: str = ""            # "" = transparent
    border_color: str = ""
    border_width_mm: float = 0.3
    corner_radius_mm: float = 0.0
    # Sonstiges
    extra: dict = dc_field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = _new_id("el")
        if self.type not in ELEMENT_TYPES:
            self.type = "text"

    def to_dict(self) -> dict:
        d = {
            "id": self.id,
            "type": self.type,
            "x_mm": self.x_mm, "y_mm": self.y_mm, "w_mm": self.w_mm, "h_mm": self.h_mm,
            "visible": self.visible,
            "text": self.text, "field": self.field, "src": self.src,
            "font_family": self.font_family,
            "font_size_pt": self.font_size_pt,
            "bold": self.bold, "italic": self.italic,
            "color": self.color,
            "align": self.align, "valign": self.valign,
            "wrap": self.wrap, "line_spacing": self.line_spacing,
            "padding_mm": self.padding_mm,
            "fill": self.fill,
            "border_color": self.border_color,
            "border_width_mm": self.border_width_mm,
            "corner_radius_mm": self.corner_radius_mm,
        }
        if self.extra:
            d["extra"] = dict(self.extra)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> LayoutElement:
        # Nur bekannte Schlüssel übernehmen; fehlende bekommen Default-Werte.
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        clean = {k: v for k, v in (d or {}).items() if k in known}
        return cls(**clean)

    def copy(self) -> LayoutElement:
        e = LayoutElement.from_dict(self.to_dict())
        e.id = _new_id("el")
        return e


@dataclass
class CardLayout:
    """Ein Layout besteht aus Vorder- und Rückseite plus Karten-/Foto-Fenster."""

    id: str = ""
    name: str = "Standard"
    card: dict = dc_field(default_factory=lambda: {
        "width_mm": 85.6, "height_mm": 53.98,
        "background": "#ffffff", "corner_radius_mm": 3.18,
    })
    photo_window: dict = dc_field(default_factory=lambda: {
        "eye_height_ratio": 0.42,   # Augenhöhe als Anteil der Foto-Höhe
        "head_margin_mm": 3.0,      # Abstand Oberkante Kopf bis Oberkante Foto
        "face_fill_ratio": 0.70,    # Anteil der Gesichtshöhe an der Foto-Höhe
    })
    front: dict = dc_field(default_factory=lambda: {"elements": []})
    back: dict = dc_field(default_factory=lambda: {"elements": []})
    back_format: str = "auto"  # auto|flex|laenderbahn
    extra: dict = dc_field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = _new_id("layout")

    # --- Komfortzugriff ---
    @property
    def front_elements(self) -> list[LayoutElement]:
        return self.front.setdefault("elements", [])

    @property
    def back_elements(self) -> list[LayoutElement]:
        return self.back.setdefault("elements", [])

    def elements(self, side: str) -> list[LayoutElement]:
        return self.front_elements if side == "front" else self.back_elements

    def to_dict(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "id": self.id,
            "name": self.name,
            "card": dict(self.card),
            "photo_window": dict(self.photo_window),
            "front": {"elements": [e.to_dict() for e in self.front_elements]},
            "back": {"elements": [e.to_dict() for e in self.back_elements]},
            "back_format": self.back_format,
            **({"extra": dict(self.extra)} if self.extra else {}),
        }

    @classmethod
    def from_dict(cls, d: dict) -> CardLayout:
        d, _hinweise = migrate_dict(d, "Layout")
        lay = cls(
            id=d.get("id", "") or _new_id("layout"),
            name=d.get("name", "Standard"),
            card={**cls().card, **(d.get("card") or {})},
            photo_window={**cls().photo_window, **(d.get("photo_window") or {})},
            front={"elements": [LayoutElement.from_dict(e) for e in (d.get("front") or {}).get("elements", [])]},
            back={"elements": [LayoutElement.from_dict(e) for e in (d.get("back") or {}).get("elements", [])]},
            back_format=d.get("back_format", "auto"),
        )
        if "extra" in d:
            lay.extra = dict(d["extra"])
        return lay


@dataclass
class Profile:
    """Profil: benanntes Bündel mehrerer Layouts (Vorder-/Rückseite)."""

    id: str = ""
    name: str = "Neues Profil"
    layouts: list[CardLayout] = dc_field(default_factory=list)
    active_layout_id: str = ""
    logo: str = ""      # relativer Pfad zum Profil-Logo im Datenordner (z. B. "logos/x.png")
    extra: dict = dc_field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = _new_id("profile")

    def active_layout(self) -> CardLayout:
        for lay in self.layouts:
            if lay.id == self.active_layout_id:
                return lay
        if self.layouts:
            self.active_layout_id = self.layouts[0].id
            return self.layouts[0]
        lay = CardLayout()
        self.layouts.append(lay)
        self.active_layout_id = lay.id
        return lay

    def to_dict(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "id": self.id,
            "name": self.name,
            "active_layout_id": self.active_layout_id,
            "layouts": [lay.to_dict() for lay in self.layouts],
            **({"logo": self.logo} if self.logo else {}),
            **({"extra": dict(self.extra)} if self.extra else {}),
        }

    @classmethod
    def from_dict(cls, d: dict) -> Profile:
        d, _hinweise = migrate_dict(d, "Profil")
        prof = cls(
            id=d.get("id", "") or _new_id("profile"),
            name=d.get("name", "Neues Profil"),
            layouts=[CardLayout.from_dict(x) for x in d.get("layouts", [])],
            active_layout_id=d.get("active_layout_id", ""),
            logo=str(d.get("logo", "") or ""),
        )
        if "extra" in d:
            prof.extra = dict(d["extra"])
        prof.active_layout()  # sicherstellen, dass ein Layout existiert
        return prof


# ---------------------------------------------------------------------------
# Laufzeit-Objekte
# ---------------------------------------------------------------------------

@dataclass
class Person:
    """Eine Zeile aus der Mitarbeiter.xlsx (plus zugeordnete Zusatzinfos)."""

    nachname: str = ""
    vorname: str = ""
    zugehoerigkeit: str = ""
    personalnummer: str = ""
    extras: dict = dc_field(default_factory=dict)   # übrige Spalten (Name -> Wert)
    flex_items: list[str] = dc_field(default_factory=list)       # 1 = trifft zu
    kuerzel: list[str] = dc_field(default_factory=list)          # Roh-Abkürzungen
    kuerzel_klartext: list[str] = dc_field(default_factory=list)  # aufgelöst
    sheet: str = ""
    row: int = 0
    berechtigungen: dict[str, bool] = dc_field(default_factory=dict)
    # Anzeigetexte der zutreffenden Berechtigungen in Reihenfolge der Zuordnungstabelle
    berechtigungen_liste: list[str] = dc_field(default_factory=list)

    @property
    def display_name(self) -> str:
        return f"{self.nachname} {self.vorname}".strip()

    def field_value(self, name: str) -> str:
        if name == "name":
            return self.display_name
        if name == "nachname":
            return self.nachname
        if name == "vorname":
            return self.vorname
        if name == "zugehoerigkeit":
            return self.zugehoerigkeit
        if name == "personalnummer":
            return self.personalnummer
        if name == "flex_items":
            return "\n".join(self.flex_items)
        if name == "kuerzel":
            return "\n".join(self.kuerzel)
        if name == "kuerzel_klartext":
            return "\n".join(self.kuerzel_klartext)
        if name == "berechtigungen_liste":
            return "\n".join(self.berechtigungen_liste)
        if name.startswith("berechtigungen."):
            permission_name = name.split(".", 1)[1].strip().casefold()
            for key, value in self.berechtigungen.items():
                if str(key).strip().casefold() == permission_name:
                    return "1" if value else "0"
            return ""
        if name.startswith("extras."):
            return str(self.extras.get(name.split(".", 1)[1], ""))
        return ""


@dataclass
class PhotoResult:
    """Ergebnis der Foto-Verarbeitung (Erkennung + Zuschnitt)."""

    source_path: str = ""
    status: str = "missing"   # ok | pruefen | missing | error
    message: str = ""
    angle_deg: float = 0.0
    face_rect: tuple | None = None
    eyes: list = dc_field(default_factory=list)
    image: Any = None         # PIL.Image nach Zuschnitt (kann None sein)


@dataclass
class PersonRecord:
    """Person + Ergebnisdaten eines Laufs (für Statusliste und Ausgabe)."""

    person: Person
    photo_path: str = ""
    photo: PhotoResult | None = None
    front_path: str = ""
    back_path: str = ""

    @property
    def photo_status(self) -> str:
        return self.photo.status if self.photo else "missing"


@dataclass
class GenerationResult:
    """Gesamtergebnis eines Generator-Laufs."""

    records: list[PersonRecord] = dc_field(default_factory=list)
    orphans: list[str] = dc_field(default_factory=list)  # Fotos ohne Excel-Eintrag
    output_files: list[str] = dc_field(default_factory=list)
    warnings: list[str] = dc_field(default_factory=list)
    errors: list[str] = dc_field(default_factory=list)
    started_at: float = dc_field(default_factory=time.time)
    cancelled: bool = False   # Lauf wurde abgebrochen (keine Ausgabedateien)

    @property
    def ok_count(self) -> int:
        return sum(1 for r in self.records if r.photo_status == "ok")

    @property
    def pruefen_count(self) -> int:
        return sum(1 for r in self.records if r.photo_status == "pruefen")

    @property
    def missing_count(self) -> int:
        return sum(1 for r in self.records if r.photo_status == "missing")
