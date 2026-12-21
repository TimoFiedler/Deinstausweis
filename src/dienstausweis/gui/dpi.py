"""DPI-Awareness und Skalierung für hochauflösende Bildschirme (Windows).

- Vor dem Tk-Start wird die Prozess-DPI-Awareness gesetzt (kein unscharfes
  Bitmap-Scaling von Windows bei 125/150/200 %).
- Danach wird die Tk-Skalierung an die tatsächliche Bildschirm-DPI angepasst;
  Schriftgrößen in Punkt bleiben dadurch physisch korrekt.
- Pixelmaße (Zeilenhöhen, Abstände in ttk-Stilen) werden über den
  Skalierungsfaktor mitgezogen.

tkinter wird erst in den Funktionen benötigt – der Import des Moduls bleibt
ohne GUI möglich (Tests, Self-Test).
"""

from __future__ import annotations

DEFAULT_DPI = 96.0


def enable_windows_dpi_awareness() -> None:
    """Setzt die DPI-Awareness des Prozesses (Windows, sonst No-Op).

    Reihenfolge: Per-Monitor-V2 (Win10 1703+) -> Per-Monitor -> System.
    """
    import sys

    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        # Per-Monitor-V2 (verhindert Skalierungsartefakte komplett)
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(
                ctypes.c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            return
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_AWARE
            return
        except Exception:
            pass
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def screen_dpi(root) -> float:
    """Tatsächliche DPI des Fensters (Fallback 96)."""
    try:
        return float(root.winfo_fpixels("1i"))
    except Exception:
        return DEFAULT_DPI


def scale_factor(root) -> float:
    """Skalierungsfaktor gegenüber 96 dpi (1.0 bei Standardanzeige)."""
    return max(1.0, screen_dpi(root) / DEFAULT_DPI)


def scaled(value: float, factor: float) -> int:
    """Pixelwert mit Skalierungsfaktor (mindestens der Originalwert)."""
    return int(round(float(value) * max(1.0, factor)))


def apply_scaling(root) -> float:
    """Setzt die Tk-Skalierung auf die Bildschirm-DPI und liefert den Faktor."""
    dpi = screen_dpi(root)
    try:
        root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass
    return max(1.0, dpi / DEFAULT_DPI)


# ---------------------------------------------------------------------------
# Fenstergemerke (Größe/Position) – rein rechnerisch, ohne tkinter
# ---------------------------------------------------------------------------

_GEOMETRY_RE = __import__("re").compile(r"^(\d+)x(\d+)(\+?-?\d+)(\+?-?\d+)$")


def format_geometry(width: int, height: int, x: int, y: int) -> str:
    """Fenstergeometrie als speicherbaren String (Tk-Syntax)."""
    # "+-8" = 8 px links vom Bildschirmrand; "-8" hieße für Tk "vom rechten Rand".
    return f"{int(width)}x{int(height)}+{int(x)}+{int(y)}"


def parse_geometry(value: str) -> tuple[int, int, int, int] | None:
    """Parst 'WxH+X+Y' – None, wenn ungültig (dann Standard verwenden)."""
    match = _GEOMETRY_RE.match(str(value or "").strip())
    if not match:
        return None
    w, h, x, y = match.groups()
    width, height = int(w), int(h)
    if width < 200 or height < 150:      # unplausibel klein -> verwerfen
        return None
    return width, height, int(x.lstrip("+")), int(y.lstrip("+"))


def clamp_to_screen(screen_w: int, screen_h: int, width: int, height: int,
                    reserve_w: int = 40, reserve_h: int = 90) -> tuple[int, int]:
    """Begrenzt eine Fenstergröße auf den Bildschirm (Taskleiste/Titelzeile).

    Reine Rechnung ohne tkinter – so testbar. Die Reserve berücksichtigt
    Titelzeile und Taskleiste, damit auch 1366×768 vollständig bedienbar bleibt.
    """
    max_w = max(600, int(screen_w) - int(reserve_w))
    max_h = max(400, int(screen_h) - int(reserve_h))
    return min(int(width), max_w), min(int(height), max_h)


def centered_position(parent: tuple[int, int, int, int] | None, width: int, height: int,
                      screen_w: int, screen_h: int) -> tuple[int, int]:
    """Position mittig zum Elternfenster (x, y, w, h), sonst mittig am Bildschirm."""
    px, py, pw, ph = parent or (0, 0, screen_w, screen_h - 60)
    x, y = px + (pw - width) // 2, py + (ph - height) // 2
    # Auf dem Hauptbildschirm vollständig sichtbar halten; Nebenmonitore
    # (Koordinaten außerhalb) bleiben unangetastet.
    if 0 <= px + pw // 2 < screen_w and 0 <= py + ph // 2 < screen_h:
        x = max(0, min(x, screen_w - width))
        y = max(0, min(y, screen_h - height - 60))
    return x, y


def position_visible(x: int, y: int, width: int, root) -> bool:
    """True, wenn die Titelzeile einer gespeicherten Position erreichbar ist."""
    import sys

    punkt_x, punkt_y = x + width // 2, y + 15
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.MonitorFromPoint.restype = ctypes.c_void_p
            user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
            return bool(user32.MonitorFromPoint(wintypes.POINT(punkt_x, punkt_y), 0))
        except Exception:
            pass
    return 0 <= punkt_x < root.winfo_screenwidth() and 0 <= punkt_y < root.winfo_screenheight()


def fit_window(root, width: int, height: int) -> None:
    """Setzt eine Startgröße, die auf jeden Bildschirm vollständig sichtbar ist."""
    try:
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
    except Exception:
        screen_w, screen_h = 1280, 800
    w, h = clamp_to_screen(screen_w, screen_h, width, height)
    root.geometry(f"{w}x{h}")
