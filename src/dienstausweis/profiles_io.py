"""Profil- und Layout-Verwaltung: JSON-Speicherung, Import/Export, Standardlayout.

Profile liegen als einzelne JSON-Dateien in data/profiles (portabel).
Layouts können einzeln exportiert/importiert werden (Profile tragen ihre
Layouts in sich; jedes Profil kann eigene Layouts haben).
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path

from . import paths
from .models import CardLayout, LayoutElement, Profile, migrate_dict

# ---------------------------------------------------------------------------
# Standard-Layout (CR80) – Grundlage für neue Profile
# ---------------------------------------------------------------------------

def create_default_layout() -> CardLayout:
    """Erzeugt das mitgelieferte Standard-Layout (CR80, vorne/hinten)."""
    lay = CardLayout(id=f"layout-{uuid.uuid4().hex[:6]}", name="Standard CR80")

    # --- Vorderseite ---
    lay.front["elements"] = [
        LayoutElement(
            type="rect", x_mm=0, y_mm=0, w_mm=85.6, h_mm=53.98,
            fill="#ffffff", border_color="#1f4e79", border_width_mm=0.5,
            corner_radius_mm=3.18,
        ),
        LayoutElement(
            type="text", x_mm=6, y_mm=4, w_mm=45, h_mm=6,
            text="Dienstausweis", font_family="DejaVu Sans", font_size_pt=12,
            bold=True, color="#1f4e79",
        ),
        LayoutElement(
            type="line", x_mm=6, y_mm=11, w_mm=73.6, h_mm=0,
            fill="#1f4e79", border_width_mm=0.4,
        ),
        LayoutElement(
            type="photo", x_mm=6, y_mm=14, w_mm=27, h_mm=36,
            border_color="#808080", border_width_mm=0.3,
        ),
        LayoutElement(
            type="field", field="name", x_mm=36, y_mm=16, w_mm=43, h_mm=8,
            font_size_pt=13, bold=True, color="#000000", wrap=True,
        ),
        LayoutElement(
            type="field", field="zugehoerigkeit", x_mm=36, y_mm=25, w_mm=43, h_mm=7,
            font_size_pt=10, color="#404040", wrap=True,
        ),
        LayoutElement(
            type="field", field="personalnummer", x_mm=36, y_mm=33, w_mm=43, h_mm=5,
            font_size_pt=8, color="#808080",
        ),
    ]

    # --- Rückseite (für beide Varianten brauchbar: dynamische Liste) ---
    lay.back["elements"] = [
        LayoutElement(
            type="rect", x_mm=0, y_mm=0, w_mm=85.6, h_mm=53.98,
            fill="#ffffff", border_color="#1f4e79", border_width_mm=0.5,
            corner_radius_mm=3.18,
        ),
        LayoutElement(
            type="text", x_mm=6, y_mm=4, w_mm=73.6, h_mm=6,
            text="Berechtigungen / Tätigkeiten", font_family="DejaVu Sans",
            font_size_pt=10, bold=True, color="#1f4e79", wrap=False,
        ),
        LayoutElement(
            type="line", x_mm=6, y_mm=11, w_mm=73.6, h_mm=0,
            fill="#1f4e79", border_width_mm=0.4,
        ),
        LayoutElement(
            type="field", field="flex_items", x_mm=6, y_mm=13, w_mm=73.6, h_mm=28,
            font_size_pt=9, color="#000000", wrap=True,
        ),
        LayoutElement(
            type="line", x_mm=6, y_mm=43, w_mm=73.6, h_mm=0,
            fill="#c0c0c0", border_width_mm=0.3,
        ),
        LayoutElement(
            type="field", field="name", x_mm=6, y_mm=45, w_mm=50, h_mm=5,
            font_size_pt=8, color="#606060",
        ),
        LayoutElement(
            type="field", field="personalnummer", x_mm=56, y_mm=45, w_mm=23.6, h_mm=5,
            font_size_pt=8, color="#606060", align="right",
        ),
    ]
    return lay


def create_default_profile(name: str = "Standard") -> Profile:
    lay = create_default_layout()
    prof = Profile(id=f"profile-{uuid.uuid4().hex[:6]}", name=name, layouts=[lay])
    prof.active_layout_id = lay.id
    return prof


# ---------------------------------------------------------------------------
# Persistenz
# ---------------------------------------------------------------------------

def profile_path(profile_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", profile_id) or "profil"
    return paths.profiles_dir() / f"{safe}.json"


# ---------------------------------------------------------------------------
# Profil-Logo (pro Profil eigenes Logo, portabel im Datenordner)
# ---------------------------------------------------------------------------

def logo_dir() -> Path:
    """Ordner für Profil-Logos (neben den Profilen, reist mit dem Datenordner)."""
    d = paths.profiles_dir() / "logos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def logo_path(profile: Profile) -> Path | None:
    """Löst das Logo des Profils auf (None, wenn keines gesetzt/lesbar)."""
    rel = (getattr(profile, "logo", "") or "").strip()
    if not rel:
        return None
    kandidat = Path(rel)
    if not kandidat.is_absolute():
        kandidat = paths.profiles_dir() / rel
    return kandidat if kandidat.is_file() else None


def load_profile_logo(profile: Profile):
    """Lädt das Profil-Logo als PIL-Bild (RGBA) oder None."""
    pfad = logo_path(profile)
    if pfad is None:
        return None
    try:
        from PIL import Image

        with Image.open(str(pfad)) as img:
            return img.convert("RGBA")
    except Exception:
        return None


def set_profile_logo(profile: Profile, source: str | Path) -> Path:
    """Übernimmt eine Logodatei ins Profil (Kopie als PNG im Datenordner)."""
    from PIL import Image

    ziel = logo_dir() / f"{profile.id}.png"
    with Image.open(str(source)) as img:
        img.convert("RGBA").save(ziel, "PNG")
    profile.logo = f"logos/{profile.id}.png"
    return ziel


def clear_profile_logo(profile: Profile) -> None:
    """Entfernt das Profil-Logo (Datei und Eintrag)."""
    pfad = logo_path(profile)
    if pfad is not None:
        try:
            pfad.unlink()
        except OSError:
            pass
    profile.logo = ""


def save_profile(profile: Profile) -> Path:
    path = profile_path(profile.id)
    path.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_profile(path: Path) -> Profile:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data, hinweise = migrate_dict(data, f"Profil '{Path(path).name}'")
    for hinweis in hinweise:
        logging.getLogger("dienstausweis").warning(hinweis)
    return Profile.from_dict(data)


def list_profiles() -> list[Profile]:
    """Alle gespeicherten Profile (sortiert nach Name)."""
    result: list[Profile] = []
    for path in sorted(paths.profiles_dir().glob("*.json")):
        try:
            result.append(load_profile(path))
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            continue  # defekte Datei überspringen
    result.sort(key=lambda p: p.name.lower())
    return result


def delete_profile(profile: Profile) -> None:
    clear_profile_logo(profile)   # Logodatei mit entfernen
    try:
        profile_path(profile.id).unlink(missing_ok=True)
    except OSError:
        pass


def duplicate_profile(profile: Profile) -> Profile:
    data = profile.to_dict()
    data["id"] = f"profile-{uuid.uuid4().hex[:6]}"
    data["name"] = f"{profile.name} (Kopie)"
    # Auch Layout-IDs erneuern, damit keine Kollisionen entstehen
    for lay in data.get("layouts", []):
        old = lay.get("id", "")
        lay["id"] = f"layout-{uuid.uuid4().hex[:6]}"
        if data.get("active_layout_id") == old:
            data["active_layout_id"] = lay["id"]
    logo_quelle = logo_path(profile)
    new = Profile.from_dict(data)
    if logo_quelle is not None:
        set_profile_logo(new, logo_quelle)   # eigene Logodatei für die Kopie
    else:
        new.logo = ""
    save_profile(new)
    return new


def export_profile(profile: Profile, path: Path) -> None:
    Path(path).write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def import_profile(path: Path) -> Profile:
    profile = load_profile(path)
    logo_quelle = logo_path(profile)   # vor der ID-Änderung auflösen
    # Neue IDs vergeben, damit Importe nichts überschreiben
    profile.id = f"profile-{uuid.uuid4().hex[:6]}"
    for lay in profile.layouts:
        old = lay.id
        lay.id = f"layout-{uuid.uuid4().hex[:6]}"
        if profile.active_layout_id == old:
            profile.active_layout_id = lay.id
    if logo_quelle is not None:
        set_profile_logo(profile, logo_quelle)   # Logo mit übernehmen
    else:
        profile.logo = ""
    save_profile(profile)
    return profile


def export_layout(layout: CardLayout, path: Path) -> None:
    Path(path).write_text(json.dumps(layout.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def import_layout(path: Path) -> CardLayout:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data, hinweise = migrate_dict(data, f"Layout '{Path(path).name}'")
    for hinweis in hinweise:
        logging.getLogger("dienstausweis").warning(hinweis)
    layout = CardLayout.from_dict(data)
    layout.id = f"layout-{uuid.uuid4().hex[:6]}"
    return layout


def ensure_default_profiles() -> list[Profile]:
    """Legt bei Erststart ein Standard-Profil an, falls keine vorhanden sind."""
    profiles = list_profiles()
    if not profiles:
        prof = create_default_profile("Standard")
        save_profile(prof)
        profiles = [prof]
    return profiles
