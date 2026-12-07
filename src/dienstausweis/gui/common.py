"""Gemeinsame GUI-Helfer: Drag & Drop, Farbwahl, Eingabefelder, Formatierung."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, filedialog, ttk

try:
    from tkinterdnd2 import DND_FILES

    DND_AVAILABLE = True
except Exception:  # pragma: no cover - tkinterdnd2 optional
    DND_FILES = None
    DND_AVAILABLE = False


def parse_drop_paths(data: str, widget: tk.Misc) -> list[str]:
    """Zerlegt Drop-Daten in Pfade (berücksichtigt Klammern/Leerzeichen)."""
    try:
        parts = list(widget.tk.splitlist(data))
    except tk.TclError:
        parts = [data]
    return [p for p in parts if p]


def enable_dnd(widget: tk.Misc, on_paths) -> None:
    """Hängt Drag & Drop an ein Widget (falls tkinterdnd2 verfügbar)."""
    if not DND_AVAILABLE:
        return
    try:
        widget.drop_target_register(DND_FILES)

        def _handler(event):
            paths = parse_drop_paths(event.data, widget)
            if paths:
                on_paths(paths)

        widget.dnd_bind("<<Drop>>", _handler)
    except Exception:
        pass


def fmt_mm(value: float) -> str:
    return f"{float(value):.1f}"


def mm_to_px_str(value: float, dpi: int) -> str:
    return f"{float(value) / 25.4 * dpi:.0f}"


def px_to_mm(value: float, dpi: int) -> float:
    return float(value) * 25.4 / dpi


class ColorButton(tk.Button):
    """Schaltfläche, die eine Farbe anzeigt und per Farbdialog ändert."""

    def __init__(self, master, color: str = "#000000", allow_empty: bool = False, **kwargs):
        self._color = color
        self._allow_empty = allow_empty
        self._callback = kwargs.pop("command", None)
        super().__init__(master, command=self._pick, width=8, **kwargs)
        self._apply_color()

    def configure(self, cnf=None, **kwargs):
        """'command' wird als eigener Callback gespeichert (Öffnen der Farbwahl bleibt)."""
        cnf = dict(cnf or {})
        if "command" in cnf:
            self._callback = cnf.pop("command")
        if "command" in kwargs:
            self._callback = kwargs.pop("command")
        super().configure(cnf, **kwargs)

    config = configure

    def _apply_color(self) -> None:
        bg = self._color if self._color else "#dddddd"
        self.configure(bg=bg, relief="ridge", text="" if self._color else "ohne")

    def _pick(self) -> None:
        initial = self._color or "#000000"
        result = colorchooser.askcolor(color=initial, parent=self)
        if result and result[1]:
            self._color = result[1]
            self._apply_color()
            if self._callback:
                self._callback()

    def get(self) -> str:
        return self._color

    def set(self, color: str) -> None:
        self._color = color or ""
        self._apply_color()


class LabeledEntry(tk.Frame):
    """Beschriftetes Eingabefeld (optional mit Einheit und px-Gegenwert)."""

    def __init__(self, master, label: str, width: int = 8, unit: str = ""):
        super().__init__(master)
        self.var = tk.StringVar()
        ttk.Label(self, text=label, width=16, anchor="w").pack(side="left")
        self.entry = ttk.Entry(self, textvariable=self.var, width=width)
        self.entry.pack(side="left")
        if unit:
            ttk.Label(self, text=unit, width=4).pack(side="left")

    def get(self) -> str:
        return self.var.get().strip()

    def get_float(self, default: float = 0.0) -> float:
        try:
            return float(self.get().replace(",", "."))
        except ValueError:
            return default

    def get_int(self, default: int = 0) -> int:
        try:
            return int(round(self.get_float()))
        except ValueError:
            return default

    def set(self, value) -> None:
        self.var.set(str(value))
