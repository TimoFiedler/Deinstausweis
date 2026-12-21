"""Orchestriert einen kompletten Generator-Lauf:

Mitarbeiter.xlsx + Foto-Ordner -> Personen -> Zuschnitt -> Karten (vorne/hinten)
-> PDFs (Front/Back, optional Einzel-/Kombidateien) -> Status/CSV -> Log.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import time
from concurrent.futures import Future, ProcessPoolExecutor
from pathlib import Path

from PIL import Image

from . import matching, paths, pdfout
from . import status as status_mod
from .excel_parser import norm_key, parse_workbook
from .models import CardLayout, GenerationResult, Person, PersonRecord
from .photo import process_photo
from .rendering import mm_to_px, photo_window_of, render_side


def _foto_worker_start(worker_threads: int) -> None:
    """Pool-Worker: OpenCV-Eigenthreads begrenzen.

    cv2 parallelisiert detectMultiScale intern; bei mehreren Pool-Prozessen
    würden sie sich sonst um dieselben Kerne streiten. Die Begrenzung pro
    Worker (cpu / worker) sorgt insgesamt für die beste Auslastung. Im
    Hauptprozess (seriell) bleibt cv2 bei seinen Standard-Threads.
    """
    try:
        import cv2

        cv2.setNumThreads(max(1, worker_threads))
    except Exception:
        pass


def _collect_photos(input_dir: Path, formats: list[str], recursive: bool) -> list[Path]:
    fmts = {f.lower() if f.startswith(".") else f".{f.lower()}" for f in formats}
    iterator = input_dir.rglob("*") if recursive else input_dir.glob("*")
    photos = [p for p in iterator if p.is_file() and p.suffix.lower() in fmts]
    return sorted(photos, key=lambda p: p.name.lower())


def _person_label(person: Person) -> str:
    """Neutraler Personen-Bezeichner für Logs (keine Namen – Datenschutz)."""
    return f"Person (Blatt '{person.sheet}', Zeile {person.row})"


def _verwaiste_berechtigungen(layout: CardLayout, settings, headers: list[str]) -> list[str]:
    """Kreuze, deren Berechtigung umbenannt oder gelöscht wurde."""
    bekannt = {norm_key(e.get("name", "")) for e in settings.berechtigungen
               if str(e.get("spalte", "") or "").strip()}
    bekannt |= {norm_key(h) for h in headers}
    fehlend = []
    for element in layout.front_elements + layout.back_elements:
        feld = str(element.field or "")
        if element.type != "kreuz" or not element.visible or not feld.startswith("berechtigungen."):
            continue
        name = feld.split(".", 1)[1].strip()
        if norm_key(name) not in bekannt and name not in fehlend:
            fehlend.append(name)
    return fehlend


def run_generation(
    settings,
    profile,
    layout: CardLayout | None,
    input_dir: str | Path,
    excel_path: str | Path,
    output_dir: str | Path,
    logger: logging.Logger | None = None,
    progress_cb=None,
    cancel_event=None,
    max_workers: int | None = None,
) -> GenerationResult:
    """Führt die komplette Verarbeitung aus und liefert das Ergebnis.

    cancel_event (optional, threading.Event): wird es gesetzt, bricht der Lauf
    sauber ab – es werden keine Ausgabedateien geschrieben (result.cancelled).
    max_workers (optional): Anzahl paralleler Foto-Verarbeitungen (Standard:
    automatisch nach CPU-Kernzahl, max. 8).
    """
    log = logger or logging.getLogger("dienstausweis")
    layout = layout or profile.active_layout()
    result = GenerationResult()
    t0 = time.time()

    def progress(done: int, total: int, message: str) -> None:
        if progress_cb:
            progress_cb(done, total, message)

    def cancelled() -> bool:
        return cancel_event is not None and cancel_event.is_set()

    log.info("Lauf gestartet – Profil '%s', Layout '%s' (%s).",
             profile.name, layout.name, layout.id)
    # Datenschutz: nur Datei-/Ordnerkürzel protokollieren (keine vollen Pfade)
    log.info("Input: '%s' | Mitarbeiter: '%s' | Ausgabe: '%s'",
             Path(input_dir).name, Path(excel_path).name, Path(output_dir).name)

    input_dir, excel_path = Path(input_dir), Path(excel_path)
    out_cfg = settings.output
    target_dir = Path(out_cfg.get("target_dir") or output_dir)
    # Rechte und Dateisperren VOR der (langen) Verarbeitung prüfen.
    ausgaben = [out_cfg.get("front_filename", "Front.pdf"), out_cfg.get("back_filename", "Back.pdf")]
    if out_cfg.get("combined_pdf"):
        ausgaben.append(out_cfg.get("combined_filename", "Kombiniert.pdf"))
    if out_cfg.get("auto_status_csv", True):
        ausgaben.append(out_cfg.get("status_filename", "Status.csv"))
    problem = paths.check_writable(target_dir, ausgaben)
    if problem:
        result.errors.append(problem)
        log.error("%s", problem)
        return result

    # --- 1) Mitarbeiter.xlsx einlesen ---------------------------------
    try:
        workbook = parse_workbook(excel_path, settings)
    except Exception as exc:
        grund = paths.access_error_text(exc) if isinstance(exc, PermissionError) else exc
        result.errors.append(f"Mitarbeiter-Datei konnte nicht gelesen werden: {grund}")
        log.error("Excel-Parsing fehlgeschlagen: %s", exc)
        return result

    sheet = workbook.pick(layout.back_format)
    if sheet is None:
        result.errors.append("Keine gültigen Datenblätter in der Mitarbeiter.xlsx gefunden.")
        log.error("Keine Datenblätter gefunden.")
        return result
    for warning in sheet.warnings:
        result.warnings.append(warning)
        log.warning("%s", warning)

    persons = sheet.persons
    for name in _verwaiste_berechtigungen(layout, settings, sheet.headers):
        msg = (f"Layout verweist auf die Berechtigung '{name}', die es weder in den "
               "Einstellungen noch als Excel-Spalte gibt – das Kreuz bleibt leer.")
        result.warnings.append(msg)
        log.warning("%s", msg)
    log.info("Blatt '%s' (%s): %d Personen gelesen.", sheet.name, sheet.format, len(persons))
    if layout.back_format not in ("auto", sheet.format):
        msg = (f"Layout erwartet '{layout.back_format}', Blatt liefert "
               f"'{sheet.format}' – Blatt wird trotzdem verwendet.")
        result.warnings.append(msg)
        log.warning("%s", msg)

    # --- 2) Fotos zuordnen -------------------------------------------
    photo_files = _collect_photos(input_dir, settings.get("photo_formats"), settings.get("scan_recursive", True))
    log.info("%d Fotodateien im Input-Ordner gefunden.", len(photo_files))

    threshold = float(settings.get("matching_threshold", 0.62))
    foto_nr = {p: i for i, p in enumerate(photo_files, start=1)}   # neutrale Kennung
    assigned: dict[int, tuple[Path, float]] = {}   # id(person) -> (datei, score)
    for photo_path in photo_files:
        # Alle Kandidaten über der Schwelle, bester zuerst.
        kandidaten = sorted(
            ((p, matching.score_match(photo_path.name, p)) for p in persons),
            key=lambda ts: ts[1], reverse=True)
        kandidaten = [(p, s) for p, s in kandidaten if s >= threshold]
        if not kandidaten:
            result.orphans.append(str(photo_path))
            log.warning("Kein Excel-Eintrag für Foto Nr. %d (%s).",
                        foto_nr[photo_path], photo_path.suffix.lower())
            continue
        person, score = kandidaten[0]
        # Gleiche Namen: die noch nicht versorgte Person bekommt das Foto,
        # statt dass beide Dateien an dieselbe Person gehen.
        if id(person) in assigned:
            for p, s in kandidaten[1:]:
                if id(p) not in assigned:
                    person, score = p, s
                    break
        key = id(person)
        prev = assigned.get(key)
        if prev is None:
            assigned[key] = (photo_path, score)
        elif score > prev[1]:
            log.warning("%s: Mehrere Fotos – Nr. %d gewählt (besserer Score).",
                        _person_label(person), foto_nr[photo_path])
            assigned[key] = (photo_path, score)
        else:
            log.warning("%s: Foto Nr. %d passt ebenfalls – Nr. %d bleibt zugeordnet.",
                        _person_label(person), foto_nr[photo_path], foto_nr[prev[0]])

    # --- 3) Reihenfolge festlegen ------------------------------------
    order = str(settings.get("sort_order", "name"))
    if order == "excel":
        ordered = list(persons)
    elif order == "dateiname":
        def fname(p: Person) -> str:
            a = assigned.get(id(p))
            return a[0].name.lower() if a else "\uffff"
        ordered = sorted(persons, key=fname)
    else:
        ordered = sorted(persons, key=lambda p: (p.nachname.lower(), p.vorname.lower()))
    log.info("Ausgabereihenfolge: %s (%d Personen).", order, len(ordered))

    # --- 4) Fotos zuschneiden (parallel) und Karten bauen -------------
    dpi = int(out_cfg.get("dpi", 300))
    win_w, win_h = photo_window_of(layout)
    pw = layout.photo_window or {}
    front_images, back_images = [], []

    # Profil-Logo (pro Profil eigenes Bild) für Logo-Elemente im Layout
    from .profiles_io import load_profile_logo

    profil_logo = load_profile_logo(profile)
    if getattr(profile, "logo", "") and profil_logo is None:
        log.warning("Profil-Logo ist gesetzt, aber nicht lesbar – Layout wird ohne Logo gerendert.")

    # Foto-Verarbeitung läuft in separaten Prozessen (echte Parallelität,
    # cv2/numpy rechnen sonst hinter der GIL serialisiert); die Auswertung
    # erfolgt weiterhin streng in Ausgabereihenfolge. Bei max_workers=1 oder
    # wenn kein Prozesspool möglich ist, wird seriell inline gearbeitet.
    if max_workers is None:
        max_workers = max(1, min(8, os.cpu_count() or 2))

    def foto_argumente(person: Person) -> dict:
        photo_path = assigned[id(person)][0]
        # Gespeicherte manuelle Zuschnittkorrekturen (Vorschau-Fenster)
        override = (settings.get("crop_overrides") or {}).get(photo_path.name) or {}
        return {
            "window_w_mm": win_w,
            "window_h_mm": win_h,
            "eye_height_ratio": float(pw.get("eye_height_ratio", 0.42)),
            "head_margin_mm": float(pw.get("head_margin_mm", 3.0)),
            "face_fill_ratio": float(pw.get("face_fill_ratio", 0.70)),
            "dpi": dpi,
            "crop_offset": (float(override.get("offset_x", 0.0)),
                            float(override.get("offset_y", 0.0))),
            "crop_zoom": float(override.get("zoom", 1.0)),
        }

    pool = None
    futures: dict[int, Future] = {}
    if max_workers > 1:
        try:
            # "spawn" wie unter Windows – vermeidet Fork-Deadlocks mit
            # OpenCV-Threads und entspricht der Zielplattform.
            worker_threads = max(1, (os.cpu_count() or 2) // max_workers)
            pool = ProcessPoolExecutor(max_workers=max_workers,
                                       mp_context=multiprocessing.get_context("spawn"),
                                       initializer=_foto_worker_start,
                                       initargs=(worker_threads,))
            for person in ordered:
                if id(person) in assigned:
                    futures[id(person)] = pool.submit(
                        process_photo, assigned[id(person)][0], **foto_argumente(person))
        except Exception as exc:  # z. B. kein Multiprocessing möglich -> seriell
            log.info("Prozesspool nicht verfügbar (%s) – Fotos werden seriell verarbeitet.", exc)
            for wartend in futures.values():
                wartend.cancel()
            pool = None
            futures = {}

    total = max(1, len(ordered))
    try:
        for index, person in enumerate(ordered, start=1):
            if cancelled():
                break
            label = _person_label(person)
            progress(index - 1, total, f"Verarbeite {label} …")
            record = PersonRecord(person=person)
            entry = assigned.get(id(person))

            if entry is not None:
                photo_path = entry[0]
                record.photo_path = str(photo_path)
                future = futures.get(id(person))
                if future is not None:
                    photo_result = future.result()
                else:  # seriell (max_workers=1 oder Fallback ohne Prozesspool)
                    photo_result = process_photo(photo_path, **foto_argumente(person))
                record.photo = photo_result
                foto_text = f"Foto Nr. {foto_nr[photo_path]} ({photo_path.suffix.lower()})"
                if photo_result.status == "ok":
                    log.info("%s: %s – %s", label, foto_text, photo_result.message)
                elif photo_result.status == "pruefen":
                    log.warning("%s: %s – %s", label, foto_text, photo_result.message)
                else:
                    log.error("%s: %s – %s", label, foto_text, photo_result.message)
            else:
                record.photo = None
                log.warning("%s: Kein Foto gefunden – Karte ohne Foto.", label)

            photo_img = record.photo.image if record.photo else None
            try:
                front = render_side(layout, "front", person, photo_img, dpi=dpi, logo=profil_logo)
                back = render_side(layout, "back", person, photo_img, dpi=dpi, logo=profil_logo)
            except Exception as exc:  # Sicherheitsnetz: weiße Karte statt Abbruch
                log.error("Rendern fehlgeschlagen (Excel-Zeile %s): %s", person.row, exc)
                result.errors.append(f"Karte konnte nicht gerendert werden (Excel-Zeile {person.row}).")
                karte = Image.new("RGB", (mm_to_px(layout.card.get("width_mm", 85.6), dpi),
                                          mm_to_px(layout.card.get("height_mm", 53.98), dpi)),
                                  (255, 255, 255))
                front = back = karte
            front_images.append(front)
            back_images.append(back)
            result.records.append(record)
    finally:
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    if cancelled():
        result.cancelled = True
        log.info("Lauf auf Wunsch abgebrochen – keine Ausgabedateien geschrieben "
                 "(%d von %d Karten verarbeitet).", len(result.records), total)
        return result

    progress(total, total, "PDFs werden erzeugt …")

    try:
        # --- 5) PDF-Ausgabe ----------------------------------------------
        card_w, card_h = float(layout.card.get("width_mm", 85.6)), float(layout.card.get("height_mm", 53.98))

        if result.records:
            front_pages = pdfout.build_pages(front_images, out_cfg, card_w, card_h)
            back_pages = pdfout.build_pages(back_images, out_cfg, card_w, card_h)
            back_pages = pdfout.apply_duplex(back_pages, out_cfg.get("mirror_back", "none"))

            front_pdf = pdfout.save_pdf(front_pages, target_dir / out_cfg.get("front_filename", "Front.pdf"), dpi)
            back_pdf = pdfout.save_pdf(back_pages, target_dir / out_cfg.get("back_filename", "Back.pdf"), dpi)
            result.output_files += [front_pdf, back_pdf]
            log.info("Front.pdf (%d Seiten) und Back.pdf (%d Seiten) geschrieben.",
                     len(front_pages), len(back_pages))
            if len(front_pages) != len(back_pages):
                msg = "Front und Back haben unterschiedliche Seitenzahlen!"
                result.errors.append(msg)
                log.error("%s", msg)

            # Kombiniertes PDF (abwechselnd)
            if out_cfg.get("combined_pdf"):
                combined = []
                for i in range(max(len(front_pages), len(back_pages))):
                    if i < len(front_pages):
                        combined.append(front_pages[i])
                    if i < len(back_pages):
                        combined.append(back_pages[i])
                path = pdfout.save_pdf(combined, target_dir / out_cfg.get("combined_filename", "Kombiniert.pdf"), dpi)
                result.output_files.append(path)
                log.info("Kombiniertes PDF: %d Seiten.", len(combined))

            # Einzeldateien pro Person
            if out_cfg.get("single_files"):
                fmt = str(out_cfg.get("single_format", "pdf")).lower()
                for rec, fimg, bimg in zip(result.records, front_images, back_images, strict=True):
                    for side, img in (("front", fimg), ("back", bimg)):
                        name = pdfout.single_file_name(rec.person, side, fmt)
                        single_path = target_dir / name
                        if fmt == "png":
                            img.save(str(single_path), "PNG")
                        else:
                            pdfout.save_pdf([img], single_path, dpi)
                        if side == "front":
                            rec.front_path = str(single_path)
                        else:
                            rec.back_path = str(single_path)
                        result.output_files.append(str(single_path))
                log.info("%d Einzeldateien erzeugt.", 2 * len(result.records))

        # --- 6) Status ----------------------------------------------------
        if out_cfg.get("auto_status_csv", True):
            rows = status_mod.build_status_rows(result)
            csv_path = status_mod.export_csv(rows, target_dir / out_cfg.get("status_filename", "Status.csv"))
            result.output_files.append(csv_path)
            log.info("Status-CSV geschrieben: %s", Path(csv_path).name)
    except OSError as exc:
        msg = paths.access_error_text(exc)
        result.errors.append(msg)
        log.error("Ausgabe fehlgeschlagen: %s", msg)

    elapsed = time.time() - t0
    log.info("Lauf beendet in %.1f s: %d Karten (%d ok, %d prüfen, %d ohne Foto), "
             "%d Fotos ohne Eintrag, %d Warnungen, %d Fehler.",
             elapsed, len(result.records), result.ok_count, result.pruefen_count,
             result.missing_count, len(result.orphans), len(result.warnings), len(result.errors))
    return result
