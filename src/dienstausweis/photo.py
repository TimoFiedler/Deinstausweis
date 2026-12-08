"""Foto-Einlesen und automatischer Zuschnitt.

Kette: Laden (JPG/PNG/BMP/WEBP/TIFF/HEIC) -> Gesichts-/Augenerkennung ->
Neigungskorrektur -> Zuschnitt so, dass die Augen exakt auf der im Layout
definierten Höhe liegen und der Kopf zentriert ist.

Fallback (keine Augen/kein Gesicht): sauberer Mittelschnitt, Status "pruefen".
"""

from __future__ import annotations

import math
import threading
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

try:  # HEIC/HEIF wird optional unterstützt
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except Exception:  # pragma: no cover - dann nur ohne HEIC
    HEIF_AVAILABLE = False

from . import paths
from .models import PhotoResult

# Kaskaden liegen als eigene Ressourcen im Bündel (unabhängig von cv2.data).
# Pro Thread ein eigener Satz – OpenCV-Classifier sind nicht thread-sicher,
# und die parallele Verarbeitung ruft die Erkennung gleichzeitig auf.
_thread_local = threading.local()


def _cascade(name: str) -> cv2.CascadeClassifier:
    cache = getattr(_thread_local, "cascades", None)
    if cache is None:
        cache = {}
        _thread_local.cascades = cache
    if name not in cache:
        path = paths.cascades_dir() / name
        cls = cv2.CascadeClassifier(str(path))
        if cls.empty():
            raise RuntimeError(f"Erkennungsmodell fehlt oder ist defekt: {path}")
        cache[name] = cls
    return cache[name]


# ---------------------------------------------------------------------------
# Laden
# ---------------------------------------------------------------------------

def load_image(path: str | Path) -> Image.Image:
    """Lädt ein Bild in beliebigem Format und liefert es in RGB zurück."""
    img: Image.Image = Image.open(str(path))
    img = ImageOps.exif_transpose(img)  # Kamera-Drehung berücksichtigen
    if img.mode in ("RGBA", "LA", "P"):
        # Transparenz auf Weiß legen
        base = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        base.paste(rgba, mask=rgba.split()[-1])
        return base
    return img.convert("RGB")


# ---------------------------------------------------------------------------
# Erkennung
# ---------------------------------------------------------------------------

def _detect_faces(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Alle frontal erkannten Gesichter (Bounding-Boxen)."""
    g = cv2.equalizeHist(gray)
    boxes = _cascade("haarcascade_frontalface_default.xml").detectMultiScale(
        g, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40)
    )
    if len(boxes) == 0:
        boxes = _cascade("haarcascade_frontalface_alt2.xml").detectMultiScale(
            g, scaleFactor=1.05, minNeighbors=6, minSize=(40, 40)
        )
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h in boxes]


def _detect_face(gray: np.ndarray) -> tuple[int, int, int, int] | None:
    """Größtes frontal erkanntes Gesicht (Bounding-Box) oder None."""
    faces = _detect_faces(gray)
    if not faces:
        return None
    return max(faces, key=lambda b: b[2] * b[3])


def _detect_eyes(gray: np.ndarray, face: tuple[int, int, int, int]) -> list[tuple[float, float]]:
    """Mittelpunkte beider Augen (Bildkoordinaten) oder [] bei Misserfolg.

    Gesucht wird nur im oberen Bereich des Gesichts – das verhindert
    Falschtreffer (Mund etc.) und erhöht die Trefferquote bei Brillen.
    """
    fx, fy, fw, fh = face
    ry0 = fy
    ry1 = fy + int(fh * 0.65)
    roi = gray[ry0:ry1, fx:fx + fw]
    min_size = max(8, fw // 12)

    candidates: list[tuple[int, int, int, int]] = []
    for name in ("haarcascade_eye_tree_eyeglasses.xml", "haarcascade_eye.xml"):
        found = _cascade(name).detectMultiScale(
            roi, scaleFactor=1.05, minNeighbors=5, minSize=(min_size, min_size)
        )
        if len(found) >= 2:
            candidates = [(int(a), int(b), int(c), int(d)) for a, b, c, d in found]
            break

    if len(candidates) < 2:
        return []

    # Bestes Augenpaar wählen: möglichst waagerecht, deutlich getrennt, groß.
    # Wichtig: Kandidaten aus ROI-Koordinaten in Bildkoordinaten umrechnen.
    best: list[tuple[float, float]] = []
    best_score = -1.0
    for i in range(len(candidates)):
        for j in range(i + 1, len(candidates)):
            (x1, y1, w1, h1), (x2, y2, w2, h2) = candidates[i], candidates[j]
            cx1, cy1 = fx + x1 + w1 / 2.0, ry0 + y1 + h1 / 2.0
            cx2, cy2 = fx + x2 + w2 / 2.0, ry0 + y2 + h2 / 2.0
            dx = abs(cx1 - cx2)
            dy = abs(cy1 - cy2)
            if dx < fw * 0.15:          # zu nah beieinander -> kein Augenpaar
                continue
            if dx > fw * 0.95:          # zu weit auseinander
                continue
            score = (w1 + w2) - 4.0 * dy
            if score > best_score:
                best_score = score
                pts = sorted([(cx1, cy1), (cx2, cy2)], key=lambda p: p[0])
                best = pts
    return best


def _rotate_image(img: np.ndarray, angle_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Rotiert das Bild um -angle_deg (Augenlinie waagerecht).

    Liefert (Bild, 2x3-Affinmatrix), mit der Punkt-Koordinaten mitrotiert
    werden: p' = M @ [x, y, 1].
    """
    h, w = img.shape[:2]
    center = (w / 2.0, h / 2.0)
    m = cv2.getRotationMatrix2D(center, angle_deg, 1.0)  # CCW positiv
    cos_a, sin_a = abs(m[0, 0]), abs(m[0, 1])
    new_w = int(h * sin_a + w * cos_a)
    new_h = int(h * cos_a + w * sin_a)
    m[0, 2] += (new_w / 2.0) - center[0]
    m[1, 2] += (new_h / 2.0) - center[1]
    rotated = cv2.warpAffine(
        img, m, (new_w, new_h), flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255),
    )
    return rotated, m


def _apply_m(m: np.ndarray, x: float, y: float) -> tuple[float, float]:
    return (m[0, 0] * x + m[0, 1] * y + m[0, 2], m[1, 0] * x + m[1, 1] * y + m[1, 2])


# ---------------------------------------------------------------------------
# Zuschnitt
# ---------------------------------------------------------------------------

def process_photo(
    source: str | Path,
    *,
    window_w_mm: float,
    window_h_mm: float,
    eye_height_ratio: float = 0.42,
    head_margin_mm: float = 3.0,
    face_fill_ratio: float = 0.70,
    dpi: int = 300,
    target_px: tuple[int, int] | None = None,
    crop_offset: tuple[float, float] = (0.0, 0.0),
    crop_zoom: float = 1.0,
) -> PhotoResult:
    """Erkennt Gesicht/Augen und schneidet das Foto formatgenau zu.

    window_w_mm/window_h_mm: Foto-Fenster auf der Karte (definiert das
    Seitenverhältnis). eye_height_ratio: Augenhöhe als Anteil der Foto-Höhe.
    crop_offset: manuelle Korrektur (x/y als Anteil der Ausschnittsgröße).
    crop_zoom: > 1 = näher heran (kleinerer Ausschnitt), < 1 = weiter raus.
    """
    result = PhotoResult(source_path=str(source))
    try:
        return _process_photo_impl(
            result, source,
            window_w_mm=window_w_mm, window_h_mm=window_h_mm,
            eye_height_ratio=eye_height_ratio, head_margin_mm=head_margin_mm,
            face_fill_ratio=face_fill_ratio, dpi=dpi, target_px=target_px,
            crop_offset=crop_offset, crop_zoom=crop_zoom,
        )
    except Exception as exc:  # Sicherheitsnetz: nie einen Lauf abbrechen
        result.status = "error"
        result.message = (f"Unerwarteter Verarbeitungsfehler ({type(exc).__name__}) – "
                          "Bild bitte erneut speichern (z. B. als JPG) und wiederholen.")
        return result


def _process_photo_impl(
    result: PhotoResult,
    source: str | Path,
    *,
    window_w_mm: float,
    window_h_mm: float,
    eye_height_ratio: float,
    head_margin_mm: float,
    face_fill_ratio: float,
    dpi: int,
    target_px: tuple[int, int] | None,
    crop_offset: tuple[float, float] = (0.0, 0.0),
    crop_zoom: float = 1.0,
) -> PhotoResult:
    try:
        pil_img = load_image(source)
    except Exception:
        result.status = "error"
        result.message = ("Bild konnte nicht geladen werden (Datei defekt oder Format "
                          "nicht lesbar) – bitte das Bild erneut speichern und wiederholen.")
        return result

    img = np.array(pil_img)
    h, w = img.shape[:2]
    if h < 10 or w < 10:
        result.status = "error"
        result.message = (f"Bild ist mit {w}×{h} Pixeln zu klein – bitte ein größeres "
                          "Bild verwenden (mindestens ca. 100×100 Pixel).")
        return result

    # Erkennung auf ggf. verkleinertem Bild (Geschwindigkeit)
    scale = 1.0
    detect_img = img
    if max(h, w) > 1200:
        scale = 1200.0 / max(h, w)
        detect_img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(detect_img, cv2.COLOR_RGB2GRAY)
    faces = _detect_faces(gray)
    face = max(faces, key=lambda b: b[2] * b[3]) if faces else None
    multi_hint = " – mehrere Gesichter erkannt, das größte wird verwendet" if len(faces) > 1 else ""

    if face is not None:
        # Augen in derselben Auflösung suchen wie die Gesichter (erheblich
        # schneller bei großen Fotos; für Bilder ≤ 1200 px identisch),
        # Koordinaten danach ins Originalbild umrechnen.
        eyes = [(x / scale, y / scale) for x, y in _detect_eyes(gray, face)]
        fx, fy, fw, fh = face
        face = (int(round(fx / scale)), int(round(fy / scale)),
                int(round(fw / scale)), int(round(fh / scale)))  # zurück auf Original
        result.face_rect = face
        result.eyes = eyes

        if len(eyes) == 2:
            (x1, y1), (x2, y2) = eyes
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            rotated, m = _rotate_image(img, angle)
            result.angle_deg = angle
            eye_mid = _apply_m(m, (x1 + x2) / 2.0, (y1 + y2) / 2.0)
            fx, fy, fw, fh = face
            corners = [_apply_m(m, fx, fy), _apply_m(m, fx + fw, fy),
                       _apply_m(m, fx, fy + fh), _apply_m(m, fx + fw, fy + fh)]
            top = min(c[1] for c in corners)
            bottom = max(c[1] for c in corners)
            face_h = bottom - top
            result.status = "ok"
            result.message = f"Augen erkannt (Neigung {angle:+.1f}° korrigiert).{multi_hint}"
        else:
            # Gesicht ohne erkannte Augen: Augenhöhe schätzen, kein Drehen
            rotated = img
            fx, fy, fw, fh = face
            eye_mid = (fx + fw / 2.0, fy + fh * 0.40)
            top, bottom, face_h = float(fy), float(fy + fh), float(fh)
            result.status = "pruefen"
            result.message = ("Augen nicht erkannt – Mittelschnitt (Gesicht erkannt). "
                              "Bitte Ergebnis prüfen, ggf. Foto frontal aufnehmen."
                              f"{multi_hint}")

        cropped = _crop_by_geometry(
            rotated, eye_mid, face_h, top, bottom,
            window_w_mm=window_w_mm, window_h_mm=window_h_mm,
            eye_height_ratio=eye_height_ratio,
            head_margin_mm=head_margin_mm,
            face_fill_ratio=face_fill_ratio,
            offset_x=crop_offset[0], offset_y=crop_offset[1], zoom=crop_zoom,
        )
    else:
        result.status = "pruefen"
        result.message = ("Kein Gesicht erkannt – sauberer Mittelschnitt. Bitte Ergebnis "
                          "prüfen; für bessere Treffer frontal beleuchtete Passfotos verwenden.")
        cropped = _center_crop(img, window_w_mm, window_h_mm,
                              offset_x=crop_offset[0], offset_y=crop_offset[1],
                              zoom=crop_zoom)

    # Auf Zielgröße bringen
    if target_px is None:
        target_px = (
            max(1, int(round(window_w_mm / 25.4 * dpi))),
            max(1, int(round(window_h_mm / 25.4 * dpi))),
        )
    out = Image.fromarray(cropped).resize(target_px, Image.Resampling.LANCZOS)
    result.image = out
    return result


def _crop_by_geometry(
    img: np.ndarray,
    eye_mid: tuple[float, float],
    face_h: float,
    face_top: float,
    face_bottom: float,
    *,
    window_w_mm: float,
    window_h_mm: float,
    eye_height_ratio: float,
    head_margin_mm: float,
    face_fill_ratio: float,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    zoom: float = 1.0,
) -> np.ndarray:
    """Zuschnitt: Augen exakt auf eye_height_ratio, Kopf mittig, Format fix.

    Maßstabs-Anker: Das Fenster ist window_h_mm hoch. Konkurrierende Regeln
    (Gesichtsfüllung, Kopfabstand, Kinn sichtbar) werden über das Maximum
    vereinigt; die Augenhöhe wird durch die Positionierung exakt erfüllt.
    offset_x/offset_y (Anteil der Ausschnittsgröße) und zoom (>1 = näher)
    erlauben die manuelle Nachkorrektur.
    """
    aspect = window_w_mm / max(window_h_mm, 0.01)

    # 1) Gesichtsfüllung: face_fill_ratio = Anteil der Gesichtshöhe am Foto.
    h_fill = face_h / max(face_fill_ratio, 0.05)

    # 2) Kopfabstand: Oberkante Kopf liegt mindestens head_margin_mm unter
    #    Oberkante Foto (in px umgerechnet über crop_h / window_h_mm).
    margin_ratio = head_margin_mm / max(window_h_mm, 0.01)
    denom = eye_height_ratio - margin_ratio
    h_head = (eye_mid[1] - face_top) / denom if denom > 0.1 else h_fill

    # 3) Kinn muss sichtbar bleiben.
    h_chin = (face_bottom - eye_mid[1]) / max(1.0 - eye_height_ratio, 0.05)

    crop_h = max(h_fill, h_head, h_chin) / max(zoom, 0.1)
    crop_w = crop_h * aspect

    # Augenlinie exakt auf Zielhöhe, Kopf/Gesicht horizontal zentriert
    crop_top = eye_mid[1] - eye_height_ratio * crop_h
    crop_left = eye_mid[0] - crop_w / 2.0

    # Manuelle Nachkorrektur
    crop_left += offset_x * crop_w
    crop_top += offset_y * crop_h

    return _crop_with_padding(img, crop_left, crop_top, crop_w, crop_h)


def _center_crop(img: np.ndarray, window_w_mm: float, window_h_mm: float,
                 offset_x: float = 0.0, offset_y: float = 0.0,
                 zoom: float = 1.0) -> np.ndarray:
    """Sauberer Mittelschnitt mit dem Seitenverhältnis des Foto-Fensters."""
    ih, iw = img.shape[:2]
    aspect = window_w_mm / max(window_h_mm, 0.01)
    crop_h = float(ih) / max(zoom, 0.1)
    crop_w = crop_h * aspect
    if crop_w > iw:
        crop_w = float(iw) / max(zoom, 0.1)
        crop_h = crop_w / aspect
    left = (iw - crop_w) / 2.0 + offset_x * crop_w
    top = (ih - crop_h) / 2.0 + offset_y * crop_h
    return _crop_with_padding(img, left, top, crop_w, crop_h)


def _crop_with_padding(
    img: np.ndarray, left: float, top: float, width: float, height: float
) -> np.ndarray:
    """Schneidet ggf. mit weißem Rand heraus (Format bleibt exakt)."""
    ih, iw = img.shape[:2]
    x0, y0 = int(math.floor(left)), int(math.floor(top))
    x1, y1 = int(math.ceil(left + width)), int(math.ceil(top + height))

    canvas = np.full((max(1, y1 - y0), max(1, x1 - x0), 3), 255, dtype=np.uint8)
    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(iw, x1), min(ih, y1)
    if sx1 > sx0 and sy1 > sy0:
        canvas[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = img[sy0:sy1, sx0:sx1]
    return canvas
