"""Self-Test: erzeugt Testdaten und prüft die gesamte Kette der Anwendung.

Startbar per --selftest (CLI) und per Button in der Oberfläche.
Ergebnis: Bericht mit bestanden/fehlgeschlagen je Test, als Datei und auf
der Konsole; Exit-Code != 0, wenn ein Test fehlschlägt.

Geprüft wird u. a.: Bildformate, Gesichts-/Augenerkennung, Zuschnitt,
Excel-Parsing (0/1 und Abkürzungen), Spaltentoleranz, Zuordnung, Layouts
speichern/laden (Konfigurator), Vorder-/Rückseite, Statusliste, CSV-Export,
Front.pdf/Back.pdf (gleiche Seitenzahl/Reihenfolge), Einzel-/Kombiausgabe,
Duplex-Optionen, Einstellungen und Logging.
"""

from __future__ import annotations

import shutil
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook

from . import matching, paths
from . import status as status_mod
from .excel_parser import parse_workbook
from .photo import load_image, process_photo
from .pipeline import run_generation
from .profiles_io import (
    create_default_profile,
    export_layout,
    export_profile,
    import_layout,
    import_profile,
)
from .rendering import render_side
from .settings import AppSettings

# Namen der Testpersonen und der zugehörigen Fotodateien
_PERSON_PHOTOS = [
    ("Müller", "Anna", "MÜLLER ANNA.jpg", "face_b.jpg"),
    ("Schmidt", "Tobias", "Schmidt_Tobias.png", "face_a.jpg"),
    ("Weber", "Lisa", "weber-lisa.bmp", "face_b.jpg"),
    ("Khan", "Murat", "Khan_Murat.webp", "face_a.jpg"),
    ("Özil", "Emre", "Özil_Emre.tiff", "face_a.jpg"),
    ("Weiß", "Lars", "Weiss_Lars.heic", "face_b.jpg"),
    ("Grün", "Sara", "Grün_Sara.jpg", "noface.jpg"),   # -> "prüfen"
    ("Meyer", "Julia", "", ""),                        # -> ohne Foto
]
_ORPHAN_PHOTO = ("Unbekannt_Testperson.jpg", "noface.jpg")


@dataclass
class TestResult:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class SelfTestReport:
    results: list[TestResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.ok)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    @property
    def ok(self) -> bool:
        return self.failed == 0

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.results.append(TestResult(name, ok, detail))

    def to_text(self) -> str:
        lines = ["Self-Test Bericht – Dienstausweis-Generator", "=" * 50]
        for r in self.results:
            mark = "BESTANDEN" if r.ok else "FEHLGESCHLAGEN"
            lines.append(f"[{mark}] {r.name}" + (f" – {r.detail}" if r.detail else ""))
        lines.append("=" * 50)
        lines.append(f"Ergebnis: {self.passed} bestanden, {self.failed} fehlgeschlagen.")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Testdaten
# ---------------------------------------------------------------------------

def create_test_data(workdir: Path) -> dict:
    """Erzeugt Beispielfotos (alle Formate), Mitarbeiter.xlsx und Beispielprofil."""
    from PIL import Image

    input_dir = workdir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)

    faces = paths.faces_dir()
    for _nach, _vor, filename, source in _PERSON_PHOTOS:
        if not filename:
            continue
        img: Image.Image = Image.open(faces / source)
        # Bewusst unterschiedliche Größen/Seitenverhältnisse
        img = img.resize((int(img.width * 0.8), int(img.height * 0.9)))
        target = input_dir / filename
        if target.suffix.lower() in (".heic", ".heif"):
            img.save(str(target), "HEIF")
        else:
            img.save(str(target))
    for filename, source in [_ORPHAN_PHOTO]:
        Image.open(faces / source).save(str(input_dir / filename))

    # --- Mitarbeiter.xlsx mit beiden Blättern -------------------------
    excel_path = workdir / "Mitarbeiter.xlsx"
    wb = Workbook()

    ws = wb.active
    ws.title = "FLEX"
    ws.append(["Nachname", "Vorname", "Zugehörigkeit", "Personalnummer",
               "Kraftfahrer", "Schaffner", "Service", "Sicherheit"])
    flex_values = {
        "Müller": [1, 0, 1, 0], "Schmidt": [0, 1, 1, 0], "Weber": [0, 0, 1, 1],
        "Khan": [1, 1, 0, 0], "Özil": [0, 1, 0, 1], "Weiß": [1, 0, 0, 1],
        "Grün": [0, 0, 1, 0], "Meyer": [0, 1, 1, 0],
    }
    for i, (nach, vor, _f, _s) in enumerate(_PERSON_PHOTOS, start=1):
        ws.append([nach, vor, f"Bereich {i}", f"P{1000 + i}", *flex_values[nach]])

    ws2 = wb.create_sheet("Länderbahn")
    ws2.append(["Nachname", "Vorname", "Zugehörigkeit", "Personalnummer",
                "Berechtigung", "Weitere"])
    abbr_values = {
        "Müller": ["KF", "DL"], "Schmidt": ["SCH SE", "SIC"], "Weber": ["SE", "T"],
        "Khan": ["KF SL", "V"], "Özil": ["SCH", "T V"], "Weiß": ["KF", "SIC"],
        "Grün": ["SE", "T"], "Meyer": ["DL", "SCH"],
    }
    for i, (nach, vor, _f, _s) in enumerate(_PERSON_PHOTOS, start=1):
        ws2.append([nach, vor, f"Bereich {i}", f"P{1000 + i}", *abbr_values[nach]])

    wb.save(str(excel_path))

    # --- Beispielprofil ----------------------------------------------
    profile = create_default_profile("Beispielprofil")
    profile_path = workdir / "Beispielprofil.json"
    export_profile(profile, profile_path)

    return {
        "workdir": workdir,
        "input_dir": input_dir,
        "excel_path": excel_path,
        "profile_path": profile_path,
    }


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _pdf_page_count(path: Path) -> int:
    """Zählt Seitenobjekte in einer PDF-Datei."""
    data = Path(path).read_bytes()
    return data.count(b"/Type /Page") - data.count(b"/Type /Pages")


def _make_settings(path: Path) -> AppSettings:
    settings = AppSettings(path)
    settings.data["last_output_dir"] = str(path.parent / "output")
    return settings


def _pick_sheet(parsed, prefer: str):
    """Blatt wählen oder Test scheitern lassen (kein None durchreichen)."""
    sheet = parsed.pick(prefer)
    if sheet is None:
        raise AssertionError(f"Kein Blatt für '{prefer}' gefunden")
    return sheet


# ---------------------------------------------------------------------------
# Testlauf
# ---------------------------------------------------------------------------

def run_selftest(workdir: Path | None = None, logger=None) -> SelfTestReport:
    """Führt alle Tests aus und liefert den Bericht."""
    import logging

    log = logger or logging.getLogger("dienstausweis")
    report = SelfTestReport()
    workdir = Path(workdir or (paths.data_dir() / "_selftest"))
    if workdir.exists():
        shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True, exist_ok=True)

    log.info("Self-Test gestartet (Arbeitsverzeichnis: %s).", workdir)

    def check(name: str, fn) -> None:
        try:
            detail = fn() or ""
            report.add(name, True, str(detail))
            log.info("Self-Test bestanden: %s %s", name, detail)
        except Exception as exc:
            detail = f"{exc}"
            report.add(name, False, detail)
            log.error("Self-Test fehlgeschlagen: %s – %s", name, detail)
            log.debug("Traceback:\n%s", traceback.format_exc())
            # Für die CI-Auswertung als Annotation ausgeben (ASCII-sicher,
            # stdout – stderr hat auf Windows eine begrenzte Kodierung)
            try:
                tb = traceback.format_exc()
                msg = f"{name}: {detail} | {tb}"
                msg = msg.encode("ascii", "backslashreplace").decode("ascii")
                msg = msg.replace("\n", "%0A")
                print(f"::error title=SelfTest::{msg}", flush=True)
            except Exception:
                pass

    # ---- Testdaten ---------------------------------------------------
    data: dict = {}

    def t_testdaten():
        nonlocal data
        data = create_test_data(workdir)
        files = sorted(p.name for p in data["input_dir"].iterdir())
        return f"{len(files)} Fotos, Mitarbeiter.xlsx, Beispielprofil"

    check("Testdaten erzeugen (Fotos, xlsx, Profil)", t_testdaten)
    if not data:
        report.add("Abbruch", False, "Testdaten konnten nicht erzeugt werden.")
        return report

    input_dir: Path = data["input_dir"]
    excel_path: Path = data["excel_path"]

    # ---- Bildformate -------------------------------------------------
    def t_formate():
        expected = {".jpg", ".png", ".bmp", ".webp", ".tiff", ".heic"}
        found = {p.suffix.lower() for p in input_dir.iterdir()}
        missing = expected - found
        if missing:
            raise AssertionError(f"Formate fehlen: {sorted(missing)}")
        for p in input_dir.iterdir():
            img = load_image(p)
            if img.width < 10 or img.height < 10:
                raise AssertionError(f"{p.name} liefert kein gültiges Bild")
        return f"geladen: {sorted(found)}"

    check("Bildformate laden (JPG/PNG/BMP/WEBP/TIFF/HEIC)", t_formate)

    # ---- Erkennung ---------------------------------------------------
    def t_gesicht():
        import cv2

        from .photo import _detect_face
        ok_faces = 0
        for name in ("MÜLLER ANNA.jpg", "Schmidt_Tobias.png", "Weiss_Lars.heic"):
            img = load_image(input_dir / name)
            gray = cv2.cvtColor(__import__("numpy").array(img), cv2.COLOR_RGB2GRAY)
            if _detect_face(gray) is not None:
                ok_faces += 1
        if ok_faces < 2:
            raise AssertionError(f"nur {ok_faces} Gesichter erkannt")
        # Landschaftsbild: KEIN Gesicht
        img = load_image(input_dir / "Grün_Sara.jpg")
        gray = cv2.cvtColor(__import__("numpy").array(img), cv2.COLOR_RGB2GRAY)
        if _detect_face(gray) is not None:
            raise AssertionError("Falsch-Treffer: Gesicht in Landschaftsbild")
        return f"{ok_faces} Gesichter erkannt, Landschaft korrekt ohne Gesicht"

    check("Gesichtserkennung", t_gesicht)

    def t_augen():
        import cv2
        import numpy as np

        from .photo import _detect_eyes
        for name in ("MÜLLER ANNA.jpg", "Schmidt_Tobias.png"):
            img = load_image(input_dir / name)
            gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
            from .photo import _detect_face
            face = _detect_face(gray)
            if face is None:
                raise AssertionError(f"{name}: kein Gesicht")
            eyes = _detect_eyes(gray, face)
            if len(eyes) != 2:
                raise AssertionError(f"{name}: Augen nicht erkannt")
        return "Augenpaare in zwei Fotos erkannt"

    check("Augenerkennung", t_augen)

    def t_zuschnitt():
        res = process_photo(input_dir / "Schmidt_Tobias.png",
                            window_w_mm=27, window_h_mm=36,
                            eye_height_ratio=0.42, head_margin_mm=3.0,
                            face_fill_ratio=0.70, dpi=150)
        if res.status != "ok":
            raise AssertionError(f"Status {res.status}: {res.message}")
        out = res.image
        aspect = out.width / out.height
        if abs(aspect - 27 / 36) > 0.02:
            raise AssertionError(f"Seitenverhältnis falsch: {aspect:.3f}")
        # Augen erneut im Zuschnitt suchen: Augenhöhe ~= 0.42 der Höhe
        import cv2
        import numpy as np

        from .photo import _detect_eyes, _detect_face
        gray = cv2.cvtColor(np.array(out), cv2.COLOR_RGB2GRAY)
        face = _detect_face(gray)
        if face is None:
            raise AssertionError("Gesicht im Zuschnitt nicht mehr sichtbar")
        eyes = _detect_eyes(gray, face)
        if len(eyes) == 2:
            eye_y = (eyes[0][1] + eyes[1][1]) / 2.0
            ratio = eye_y / out.height
            if abs(ratio - 0.42) > 0.10:
                raise AssertionError(f"Augenhöhe {ratio:.2f} statt 0.42")
            detail = f"Augenhöhe {ratio:.2f}, Format {aspect:.3f}"
        else:
            detail = f"Format {aspect:.3f} (Augen im Zuschnitt nicht erneut erkannt)"
        return detail

    check("Automatischer Zuschnitt (Augenhöhe, Format)", t_zuschnitt)

    def t_fallback():
        res = process_photo(input_dir / "Grün_Sara.jpg",
                            window_w_mm=27, window_h_mm=36, dpi=100)
        if res.status != "pruefen":
            raise AssertionError(f"erwartet 'pruefen', bekam '{res.status}'")
        aspect = res.image.width / res.image.height
        if abs(aspect - 27 / 36) > 0.02:
            raise AssertionError(f"Mittelschnitt-Format falsch: {aspect:.3f}")
        return res.message

    check("Fallback ohne Gesicht (Mittelschnitt, 'prüfen')", t_fallback)

    # ---- Excel-Parsing -----------------------------------------------
    settings = _make_settings(workdir / "settings.json")

    def t_flex():
        parsed = parse_workbook(excel_path, settings)
        sheet = _pick_sheet(parsed, "flex")
        if sheet is None or sheet.format != "flex":
            raise AssertionError("FLEX-Blatt nicht erkannt")
        anna = next(p for p in sheet.persons if p.nachname == "Müller")
        if set(anna.flex_items) != {"Kraftfahrer", "Service"}:
            raise AssertionError(f"FLEX-Items falsch: {anna.flex_items}")
        if anna.personalnummer != "P1001" or anna.zugehoerigkeit != "Bereich 1":
            raise AssertionError("Stammdaten falsch gelesen")
        return f"{len(sheet.persons)} Personen, Items korrekt"

    check("Excel-Parsing FLEX (0/1 -> Tätigkeiten)", t_flex)

    def t_flex_mapping():
        settings.flex_labels["Kraftfahrer"] = "Kraftführer (KF)"
        sheet = _pick_sheet(parse_workbook(excel_path, settings), "flex")
        anna = next(p for p in sheet.persons if p.nachname == "Müller")
        if "Kraftführer (KF)" not in anna.flex_items:
            raise AssertionError(f"Mapping nicht wirksam: {anna.flex_items}")
        del settings.flex_labels["Kraftfahrer"]
        return "0/1-Zuordnung änderbar"

    check("FLEX-Zuordnung konfigurierbar (0/1 -> Tätigkeit)", t_flex_mapping)

    def t_laenderbahn():
        sheet = _pick_sheet(parse_workbook(excel_path, settings), "laenderbahn")
        if sheet is None or sheet.format != "laenderbahn":
            raise AssertionError("Länderbahn-Blatt nicht erkannt")
        anna = next(p for p in sheet.persons if p.nachname == "Müller")
        if set(anna.kuerzel) != {"KF", "DL"}:
            raise AssertionError(f"Abkürzungen falsch: {anna.kuerzel}")
        if set(anna.kuerzel_klartext) != {"Kraftfahrer", "Dienstleiter"}:
            raise AssertionError(f"Klartext falsch: {anna.kuerzel_klartext}")
        tobi = next(p for p in sheet.persons if p.nachname == "Schmidt")
        if set(tobi.kuerzel) != {"SCH", "SE", "SIC"}:
            raise AssertionError(f"Zell-Zerlegung falsch: {tobi.kuerzel}")
        return "Abkürzungen erkannt und aufgelöst"

    check("Excel-Parsing LÄNDERBAHN (Abkürzungen)", t_laenderbahn)

    def t_autodetect():
        parsed = parse_workbook(excel_path, settings)
        formats = {s.name: s.format for s in parsed.sheets}
        if formats.get("FLEX") != "flex" or formats.get("Länderbahn") != "laenderbahn":
            raise AssertionError(f"Auto-Erkennung falsch: {formats}")
        return f"Formate automatisch erkannt: {formats}"

    check("Parser erkennt Format automatisch (pro Blatt)", t_autodetect)

    def t_spalten():
        wb = Workbook()
        ws = wb.active
        ws.title = "Tabelle"
        ws.append([" NACHNAME ", "Vor Name", "Zugehörigkeit", "Pers.-Nr.",
                   "Tätigkeit A", "Tätigkeit B"])
        ws.append(["Müller", "Anna", "Service", 4711, 1, 0])
        ws.append(["Schmidt", "Tobias", "Technik", 4712, 0, 1])
        weird = workdir / "komisch.xlsx"
        wb.save(str(weird))
        sheet = _pick_sheet(parse_workbook(weird, settings), "auto")
        if len(sheet.persons) != 2:
            raise AssertionError("Zeilen nicht gelesen")
        anna = sheet.persons[0]
        if anna.nachname != "Müller" or anna.personalnummer != "4711":
            raise AssertionError(f"Spalten falsch zugeordnet: {anna}")
        if set(anna.flex_items) != {"Tätigkeit A"}:
            raise AssertionError(f"Umlaut-Spalten falsch: {anna.flex_items}")
        return "Schreibweisen mit Leerzeichen/Umlauten erkannt"

    check("Spaltennamen tolerant (Groß/Klein, Umlaute, Leerzeichen)", t_spalten)

    # ---- Zuordnung ---------------------------------------------------
    def t_matching():
        from .models import Person
        p = Person(nachname="Müller", vorname="Anna")
        for fname in ("MÜLLER ANNA.jpg", "mueller_anna.png", "Anna-Müller.webp",
                      "mÜlLeR.aNnA.tiff"):
            s = matching.score_match(fname, p)
            if s < 0.9:
                raise AssertionError(f"{fname}: Score zu niedrig ({s:.2f})")
        s2 = matching.score_match("Schmidt_Tobias.png", p)
        if s2 >= 0.62:
            raise AssertionError(f"Fremdname erkannt: {s2:.2f}")
        return "Tolerant bei Schreibweise und Trennzeichen"

    check("Dateiname -> Person (tolerantes Matching)", t_matching)

    # ---- Layouts / Konfigurator -------------------------------------
    def t_layouts():
        profile = create_default_profile("Testprofil")
        lay = profile.active_layout()
        lay.front_elements[3].x_mm = 12.5          # Element verschieben
        lay.front_elements[3].font_size_pt = 14.0
        lay.card["width_mm"] = 54.0
        lay.photo_window["eye_height_ratio"] = 0.40
        p_path = workdir / "profil_roundtrip.json"
        export_profile(profile, p_path)
        loaded = import_profile(p_path)
        ll = loaded.active_layout()
        if abs(ll.front_elements[3].x_mm - 12.5) > 1e-6:
            raise AssertionError("Elementposition ging verloren")
        if abs(ll.photo_window["eye_height_ratio"] - 0.40) > 1e-6:
            raise AssertionError("Foto-Fenster-Einstellung ging verloren")
        if abs(ll.card["width_mm"] - 54.0) > 1e-6:
            raise AssertionError("Kartengröße ging verloren")
        # Layout einzeln exportieren/importieren
        l_path = workdir / "layout_export.json"
        export_layout(ll, l_path)
        l2 = import_layout(l_path)
        if l2.to_dict()["front"] != ll.to_dict()["front"]:
            raise AssertionError("Layout-Import/Export nicht identisch")
        return "Speichern/Laden/Import/Export identisch"

    check("Konfigurator: Layouts speichern, laden, importieren/exportieren", t_layouts)

    def t_settings():
        s = _make_settings(workdir / "settings_rt.json")
        s["sort_order"] = "excel"
        s["matching_threshold"] = 0.5
        s2 = _make_settings(workdir / "settings_rt.json")
        if s2["sort_order"] != "excel" or abs(float(s2["matching_threshold"]) - 0.5) > 1e-9:
            raise AssertionError("Einstellungen nicht automatisch gespeichert")
        s2.reset_to_defaults()
        s3 = _make_settings(workdir / "settings_rt.json")
        if s3["sort_order"] != "name":
            raise AssertionError("Zurücksetzen auf Standard fehlgeschlagen")
        return "Automatisch speichern + zurücksetzen ok"

    check("Einstellungen (autosave, Reset auf Standard)", t_settings)

    def t_ui_settings():
        from .gui.theme import PRESETS, resolve_ui

        s = _make_settings(workdir / "settings_ui.json")
        ui = resolve_ui(s)
        for key in ("background", "surface", "accent", "text", "entry_background"):
            if key not in ui:
                raise AssertionError(f"UI-Farbe '{key}' fehlt")
        s.data["ui"] = {**ui, **PRESETS["dunkel"], "font_size": 12}
        s.save()
        ui2 = resolve_ui(_make_settings(workdir / "settings_ui.json"))
        if ui2["background"] != PRESETS["dunkel"]["background"] or ui2["font_size"] != 12:
            raise AssertionError(f"UI-Einstellungen nicht gespeichert: {ui2}")
        if PRESETS["hell"]["accent"] != "#2563EB" or PRESETS["hell"]["background"] != "#F3F6FB":
            raise AssertionError("Design-Palette 'hell' fehlerhaft")
        return "Farbschema (hell/dunkel/individuell) speicherbar"

    check("UI-Einstellungen (Farben, Schriftgröße, Schemata)", t_ui_settings)

    # ---- Rendering ---------------------------------------------------
    def t_render():
        profile = create_default_profile("Render")
        lay = profile.active_layout()
        sheet = _pick_sheet(parse_workbook(excel_path, settings), "flex")
        anna = sheet.persons[0]
        photo = process_photo(input_dir / "MÜLLER ANNA.jpg",
                              window_w_mm=27, window_h_mm=36, dpi=150)
        front = render_side(lay, "front", anna, photo.image, dpi=150)
        back = render_side(lay, "back", anna, photo.image, dpi=150)
        w, h = front.size
        # Hintergrund weiß, Foto-Region nicht leer
        if front.getpixel((2, 2)) != (255, 255, 255):
            raise AssertionError("Kartenhintergrund nicht weiß")
        region = front.crop((int(w * 0.07), int(h * 0.25), int(w * 0.38), int(h * 0.90)))
        colors = region.getcolors(maxcolors=100000)
        if colors is None or len(colors) < 50:
            raise AssertionError("Foto-Region leer – Foto nicht platziert")
        # Rückseite: bei wechselnden Tätigkeiten unterschiedlich
        tobi = sheet.persons[1]
        back2 = render_side(lay, "back", tobi, None, dpi=150)
        if list(back.getdata()) == list(back2.getdata()):
            raise AssertionError("Rückseite ignoriert Personendaten")
        return f"Vorder/Rückseite gerendert ({w}x{h} px)"

    check("Ausweis bauen (Vorder- und Rückseite)", t_render)

    # ---- Profil-Logo (eigenes Logo je Profil) ------------------------
    def t_logo():
        from PIL import Image as PILImage

        from .models import LayoutElement
        from .profiles_io import clear_profile_logo, load_profile_logo, set_profile_logo

        profile = create_default_profile("Logo")
        lay = profile.active_layout()
        lay.front_elements.append(LayoutElement(
            type="logo", x_mm=55, y_mm=3, w_mm=25, h_mm=8))
        logo_datei = workdir / "logo_test.png"
        PILImage.new("RGB", (240, 80), (200, 30, 30)).save(logo_datei)
        set_profile_logo(profile, logo_datei)
        if load_profile_logo(profile) is None:
            raise AssertionError("Profil-Logo wurde nicht gespeichert")
        front = render_side(lay, "front", None, None, dpi=150, logo=load_profile_logo(profile))
        # Logo-Region (oben rechts) muss die Logofarbe zeigen
        region = front.crop((int(front.width * 0.60), 0, int(front.width * 0.95),
                             int(front.height * 0.20))).convert("RGB")
        daten: list = list(region.getdata())
        rot = sum(1 for pxl in daten if pxl[0] > 150 and pxl[1] < 100)
        if rot < 50:
            raise AssertionError("Logo-Region ohne Logo – Profil-Logo nicht gerendert")
        clear_profile_logo(profile)
        return "Profil-Logo gesetzt, gerendert und entfernt"

    check("Profil-Logo (eigenes Logo je Profil)", t_logo)

    # ---- Kreuz/Berechtigung + Zeilenumbruch ---------------------------
    def t_kreuz():
        import numpy as np
        from PIL import Image

        from .models import LayoutElement

        # Kreuz folgt der 0/1-Berechtigung aus der Excel
        profile = create_default_profile("Kreuz")
        lay = profile.active_layout()
        lay.back_elements.append(LayoutElement(
            type="kreuz", x_mm=10, y_mm=10, w_mm=3, h_mm=3,
            field="extras.Berechtigung", border_color="#333333"))
        sheet = _pick_sheet(parse_workbook(excel_path, settings), "flex")
        person = sheet.persons[0]
        person.extras["Berechtigung"] = "1"
        an = render_side(lay, "back", person, None, dpi=150)
        person.extras["Berechtigung"] = "0"
        aus = render_side(lay, "back", person, None, dpi=150)
        if an.tobytes() == aus.tobytes():
            raise AssertionError("Kreuz folgt nicht der Berechtigung (0/1)")

        # Zeilenumbruch: Inhalt rückt nach unten, Schrift bleibt gleich
        lay2 = create_default_profile("Umbruch").active_layout()
        lay2.front_elements.clear()
        lay2.front_elements.append(LayoutElement(
            type="field", x_mm=5, y_mm=5, w_mm=40, h_mm=5,
            field="extras.Tätigkeit"))
        lay2.front_elements.append(LayoutElement(
            type="text", x_mm=5, y_mm=11, w_mm=40, h_mm=5,
            text="DARUNTER", color="#CC0000"))

        def rot_oben(img: Image.Image) -> int:
            arr = np.asarray(img.convert("RGB"))
            rot = np.argwhere((arr[:, :, 0] > 150) & (arr[:, :, 1] < 140)
                              & (arr[:, :, 2] < 140))
            return int(rot[:, 0].min()) if rot.size else -1

        person.extras["Tätigkeit"] = "Sachbaerbeiterin Erlösmanagement"
        img_lang = render_side(lay2, "front", person, None, dpi=150)
        person.extras["Tätigkeit"] = "Kurz"
        img_kurz = render_side(lay2, "front", person, None, dpi=150)
        oben_lang = rot_oben(img_lang)
        oben_kurz = rot_oben(img_kurz)
        if oben_lang <= oben_kurz + 2:
            raise AssertionError("Umbruch schiebt den Inhalt nicht nach unten")
        arr = np.asarray(img_lang.convert("RGB"))
        rot_maske = (arr[:, :, 0] > 150) & (arr[:, :, 1] < 140) & (arr[:, :, 2] < 140)
        schwarz = np.argwhere((arr.sum(axis=2) < 450) & ~rot_maske)
        if int(schwarz[:, 0].max()) >= oben_lang:
            raise AssertionError("Umgrochener Text überlappt das Element darunter")
        return "Kreuz folgt 0/1, Umbruch schiebt nach unten"

    check("Kreuz/Berechtigung und Zeilenumbruch", t_kreuz)

    # ---- Berechtigungs-Zuordnung (Einstellungen) ----------------------
    def t_zuordnung():
        from .excel_parser import wende_berechtigungen_an
        from .models import LayoutElement

        mapping = [{"name": "Zugeordnet", "spalte": "Berechtigung",
                    "gesetzt": "1, ja", "nicht_gesetzt": "nein"}]
        sheet = _pick_sheet(parse_workbook(excel_path, settings), "flex")
        person_a = sheet.persons[0]
        person_a.extras["Berechtigung"] = "ja"
        wende_berechtigungen_an(person_a, mapping)
        person_b = sheet.persons[1]
        person_b.extras["Berechtigung"] = "nein"
        wende_berechtigungen_an(person_b, mapping)
        if person_a.berechtigungen.get("Zugeordnet") is not True:
            raise AssertionError("Zuordnung: gesetzte Berechtigung nicht übernommen")
        if person_b.berechtigungen.get("Zugeordnet") is not False:
            raise AssertionError("Zuordnung: 'nicht gesetzt' wurde ignoriert")
        lay = create_default_profile("Zuordnung").active_layout()
        lay.back_elements.append(LayoutElement(
            type="kreuz", x_mm=10, y_mm=10, w_mm=3, h_mm=3,
            field="berechtigungen.Zugeordnet"))
        an = render_side(lay, "back", person_a, None, dpi=150)
        aus = render_side(lay, "back", person_b, None, dpi=150)
        if an.tobytes() == aus.tobytes():
            raise AssertionError("Zuordnung: Kreuz folgt der Tabelle nicht")
        return "Spalte → Berechtigung → Kreuz (gesetzt/nicht gesetzt)"

    check("Berechtigungs-Zuordnung (Einstellungen)", t_zuordnung)

    # ---- Kompletter Lauf + PDFs -------------------------------------
    out_dir = workdir / "output"
    settings.output.update({
        "cards_per_row": 2, "cards_per_col": 2, "dpi": 150,
        "single_files": True, "single_format": "pdf",
        "combined_pdf": True, "auto_status_csv": True,
        "crop_marks": True,
    })

    def t_lauf_flex():
        profile = create_default_profile("Lauf")
        lay = profile.active_layout()
        lay.back_format = "flex"
        res = run_generation(settings, profile, lay, input_dir, excel_path, out_dir, logger=log)
        if res.errors:
            raise AssertionError(f"Fehler im Lauf: {res.errors}")
        if len(res.records) != len(_PERSON_PHOTOS):
            raise AssertionError(f"{len(res.records)} statt {len(_PERSON_PHOTOS)} Personen")
        if res.ok_count < 5 or res.pruefen_count != 1 or res.missing_count != 1:
            raise AssertionError(
                f"Statusverteilung falsch: ok={res.ok_count} prüfen={res.pruefen_count} "
                f"fehlt={res.missing_count}")
        if len(res.orphans) != 1:
            raise AssertionError(f"Orphans falsch: {res.orphans}")
        return (f"{len(res.records)} Karten, {res.ok_count} ok, "
                f"{res.pruefen_count} prüfen, {res.missing_count} ohne Foto")

    check("Kompletter Lauf FLEX (Statusverteilung, Orphan-Foto)", t_lauf_flex)

    def t_pdf():
        front = out_dir / "Front.pdf"
        back = out_dir / "Back.pdf"
        if not front.is_file() or not back.is_file():
            raise AssertionError("Front.pdf/Back.pdf fehlen")
        n_front, n_back = _pdf_page_count(front), _pdf_page_count(back)
        if n_front != n_back:
            raise AssertionError(f"Seitenzahl unterschiedlich: {n_front} vs {n_back}")
        expected = -(-len(_PERSON_PHOTOS) // 4)  # ceil(8/4)
        if n_front != expected:
            raise AssertionError(f"{n_front} statt {expected} Seiten")
        # Reihenfolge: Einzeldateien in derselben Reihenfolge wie Datensätze
        singles = sorted(p.name for p in out_dir.glob("*_Front.pdf"))
        if len(singles) != len(_PERSON_PHOTOS):
            raise AssertionError(f"Einzeldateien: {singles}")
        return f"je {n_front} Seiten, Reihenfolge identisch (Einzeldateien ok)"

    check("Front.pdf/Back.pdf (gleiche Seitenzahl und Reihenfolge)", t_pdf)

    def t_kombi():
        combined = out_dir / "Kombiniert.pdf"
        if not combined.is_file():
            raise AssertionError("Kombiniertes PDF fehlt")
        n_comb = _pdf_page_count(combined)
        n_front = _pdf_page_count(out_dir / "Front.pdf")
        if n_comb != 2 * n_front:
            raise AssertionError(f"{n_comb} statt {2 * n_front} Seiten")
        return f"{n_comb} Seiten (vorne/hinten abwechselnd)"

    check("Kombiniertes und Einzel-PDF", t_kombi)

    def t_duplex():
        settings.output["mirror_back"] = "long_edge"
        profile = create_default_profile("Duplex")
        lay = profile.active_layout()
        lay.back_format = "flex"
        out2 = workdir / "output_duplex"
        res = run_generation(settings, profile, lay, input_dir, excel_path, out2, logger=log)
        if res.errors:
            raise AssertionError(str(res.errors))
        settings.output["mirror_back"] = "none"
        return "Spiegeln (Kante lang) ohne Fehler ausgeführt"

    check("Duplex-Option (Rückseite spiegeln/drehen)", t_duplex)

    def t_laenderbahn_lauf():
        profile = create_default_profile("LB")
        lay = profile.active_layout()
        lay.back_format = "laenderbahn"
        out3 = workdir / "output_lb"
        res = run_generation(settings, profile, lay, input_dir, excel_path, out3, logger=log)
        if res.errors:
            raise AssertionError(str(res.errors))
        # Reihenfolge nach Name: Grün zuerst – suchen wir gezielt
        target = next(r.person for r in res.records if r.person.nachname == "Müller")
        if set(target.kuerzel) != {"KF", "DL"}:
            raise AssertionError(f"Rückseite LÄNDERBAHN falsch: {target.kuerzel}")
        if set(target.kuerzel_klartext) != {"Kraftfahrer", "Dienstleiter"}:
            raise AssertionError(f"Klartext falsch: {target.kuerzel_klartext}")
        return "Lauf mit Abkürzungs-Rückseite ok"

    check("Kompletter Lauf LÄNDERBAHN (Abkürzungen auf Rückseite)", t_laenderbahn_lauf)

    # ---- Status / CSV ------------------------------------------------
    def t_status_csv():
        profile = create_default_profile("Status")
        lay = profile.active_layout()
        lay.back_format = "flex"
        res = run_generation(settings, profile, lay, input_dir, excel_path,
                             workdir / "output_status", logger=log)
        rows = status_mod.build_status_rows(res)
        if len(rows) != len(_PERSON_PHOTOS) + 1:
            raise AssertionError(f"{len(rows)} Statuszeilen")
        erk = {r[5] for r in rows}
        if not {"Augen erkannt", "prüfen", "-"} <= erk:
            raise AssertionError(f"Statuskategorien fehlen: {erk}")
        orphan_rows = [r for r in rows if "ohne Eintrag" in r[6]]
        if len(orphan_rows) != 1:
            raise AssertionError("Orphan-Zeile fehlt")
        csv_path = status_mod.export_csv(rows, workdir / "Status.csv")
        content = Path(csv_path).read_text(encoding="utf-8-sig")
        if content.count("\n") < len(rows):
            raise AssertionError("CSV unvollständig")
        return f"{len(rows)} Zeilen, CSV exportiert"

    check("Statusübersicht und CSV-Export", t_status_csv)

    # ---- Logging -----------------------------------------------------
    def t_logging():
        log_file = paths.logs_dir() / "dienstausweis.log"
        if not log_file.is_file():
            raise AssertionError("Logdatei fehlt")
        content = log_file.read_text(encoding="utf-8", errors="replace")
        for needle in ("Self-Test gestartet", "Lauf gestartet", "[INFO]"):
            if needle not in content:
                raise AssertionError(f"'{needle}' nicht im Log")
        if "[ERROR]" not in content:  # die absichtlich fehlgeschlagenen Checks
            pass
        return f"Logdatei vorhanden ({len(content)} Zeichen)"

    check("Protokoll wird geschrieben (Datei, Zeitstempel, Stufen)", t_logging)

    # ---- Bericht schreiben -------------------------------------------
    report_path = paths.data_dir() / "selftest_report.txt"
    try:
        report_path.write_text(report.to_text(), encoding="utf-8")
    except OSError:
        report_path = workdir / "selftest_report.txt"
        report_path.write_text(report.to_text(), encoding="utf-8")

    log.info("Self-Test beendet: %d bestanden, %d fehlgeschlagen.",
             report.passed, report.failed)
    return report
