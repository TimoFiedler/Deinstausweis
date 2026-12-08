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
