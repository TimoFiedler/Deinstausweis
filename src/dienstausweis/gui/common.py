"""Gemeinsame GUI-Helfer: Drag & Drop, Farbwahl, Eingabefelder, Formatierung."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import colorchooser, ttk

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


def run_in_background(widget: tk.Misc, func, on_done) -> None:
    """Führt ``func`` im Thread aus und ruft ``on_done(ergebnis, fehler)`` im Tk-Thread.

    Der Thread selbst ruft nie Tk auf; ist ``widget`` inzwischen geschlossen,
    wird das Ergebnis verworfen.
    """
    box: queue.Queue = queue.Queue(maxsize=1)
    root = widget._root()

    def work() -> None:
        try:
            box.put((func(), None))
        except Exception as exc:
            box.put((None, exc))

    def poll() -> None:
        try:
            if not widget.winfo_exists():
                return
            result, error = box.get_nowait()
        except queue.Empty:
            root.after(40, poll)
            return
        except tk.TclError:
            return
        on_done(result, error)

    threading.Thread(target=work, daemon=True).start()
    root.after(10, poll)


def fmt_mm(value: float) -> str:
    return f"{float(value):.1f}"


def mm_to_px_str(value: float, dpi: int) -> str:
    return f"{float(value) / 25.4 * dpi:.0f}"


def px_to_mm(value: float, dpi: int) -> float:
    return float(value) * 25.4 / dpi


class ScrollFrame(ttk.Frame):
    """Senkrecht scrollbarer Bereich; Inhalt gehört in ``inner``.

    ``inner`` ist so breit wie der sichtbare Bereich und mindestens so hoch,
    die Scrollleiste erscheint nur bei Bedarf.
    """

    def __init__(self, master):
        super().__init__(master)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, width=1, height=1)
        self.canvas.ui_key = "background"
        self.canvas.is_scroll_canvas = True
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._pending = False
        self.canvas.bind("<Configure>", self._schedule)
        self.inner.bind("<Configure>", self._schedule)

    def _schedule(self, _event=None) -> None:
        if not self._pending:
            self._pending = True
            self.after_idle(self._layout)

    refresh = _schedule   # nach geändertem Inhalt aufrufen

    def _layout(self) -> None:
        self._pending = False
        if not self.winfo_exists():
            return
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        total = max(height, self.inner.winfo_reqheight())
        self.canvas.itemconfigure(self._window, width=width, height=total)
        self.canvas.configure(scrollregion=(0, 0, width, total))
        if total > height and not self.scrollbar.winfo_manager():
            self.scrollbar.pack(side="right", fill="y", before=self.canvas)
        elif total <= height and self.scrollbar.winfo_manager():
            self.scrollbar.pack_forget()
            self.canvas.yview_moveto(0)


def wrap_label(label: ttk.Label) -> ttk.Label:
    """Bricht den Text auf die tatsächliche Breite um (kein Abschneiden)."""
    label.configure(wraplength=200)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(100, e.width - 4)))
    return label


class Card(tk.Frame):
    """Weiße Karte mit abgerundeten Ecken (moderner Kartenbereich).

    Der Hintergrund wird per PIL gezeichnet (antialiasted), der Inhalt liegt
    im Attribut ``body``. Farben folgen dem Farbschema (theme.CURRENT_UI).
    """

    def __init__(self, master, radius: int = 8, pad: int = 8, **kwargs):
        from . import theme as theme_mod

        self._theme_mod = theme_mod
        ui = theme_mod.CURRENT_UI
        self.ui_key = "background"           # Ecken zeigen den Seitenhintergrund
        super().__init__(master, bg=ui["background"], highlightthickness=0, **kwargs)
        self._radius = radius
        self._pad = pad

        self._canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=ui["background"])
        self._canvas.is_card_canvas = True
        self._canvas.redraw_card = self._redraw
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        # Inhalt liegt gepackt in der Karte (bestimmt die Höhe) und bleibt
        # innerhalb der Rundung, damit die Ecken frei bleiben.
        self.body = tk.Frame(self, bg=ui["surface"])
        self.body.ui_key = "surface"
        self.body.pack(fill="both", expand=True,
                       padx=max(4, self._radius), pady=max(4, self._radius))

        self._bg_ref = None
        self.bind("<Configure>", self._on_configure, add=True)
        self._on_configure()

    def _on_configure(self, _event=None) -> None:
        self._redraw(self._theme_mod.CURRENT_UI)

    def _redraw(self, ui: dict | None = None) -> None:
        ui = ui or self._theme_mod.CURRENT_UI
        w = max(16, self.winfo_width())
        h = max(16, self.winfo_height())
        try:
            from PIL import Image, ImageDraw, ImageTk

            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle(
                [1, 1, w - 2, h - 2], radius=self._radius,
                fill=ui["surface"], outline=ui.get("border", "#E2E8F0"), width=1)
            self._bg_ref = ImageTk.PhotoImage(img)
            self._canvas.delete("all")
            self._canvas.create_image(0, 0, image=self._bg_ref, anchor="nw")
        except Exception:
            self._canvas.configure(bg=ui["surface"])


class Tooltip:
    """Kurzinfo bei Mauszeiger über einem Bedienelement."""

    def __init__(self, widget, text: str, delay_ms: int = 500):
        self.widget = widget
        self.text = text
        self._delay_ms = delay_ms
        self._after = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add=True)
        widget.bind("<Leave>", self._hide, add=True)

    def _schedule(self, _event=None) -> None:
        self._cancel()
        self._after = self.widget.after(self._delay_ms, self._show)

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except Exception:
                pass
            self._after = None

    def _show(self) -> None:
        if self._tip is not None:
            return
        try:
            from . import theme as theme_mod

            ui = theme_mod.CURRENT_UI
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            tip = tk.Toplevel(self.widget)
            tip.wm_overrideredirect(True)
            tip.wm_geometry(f"+{x}+{y}")
            tk.Label(tip, text=self.text,
                     background=ui.get("console_bg", "#FFFFDD"),
                     foreground=ui.get("console_fg", "#222222"),
                     relief="solid", borderwidth=1,
                     font=(ui.get("font_family", "Segoe UI"), ui.get("font_size", 10) - 1),
                     padx=6, pady=3).pack()
            self._tip = tip
        except Exception:
            self._tip = None

    def _hide(self, _event=None) -> None:
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None


class StatusPill(tk.Frame):
    """Statusanzeige oben rechts (Punkt + Text)."""

    STATES: dict[str, tuple[str, str]] = {
        # Zustand: (Text, Farbschlüssel)
        "bereit": ("Bereit", "success"),
        "arbeit": ("Verarbeitung läuft", "accent_text"),
        "fertig": ("Erfolgreich abgeschlossen", "success"),
        "fehler": ("Fehler aufgetreten", "danger"),
    }

    def __init__(self, master, state: str = "bereit", bg_key: str = "surface"):
        from . import theme as theme_mod

        self._theme_mod = theme_mod
        ui = theme_mod.CURRENT_UI
        self.ui_key = bg_key
        super().__init__(master, bg=ui.get(bg_key, ui["surface"]))
        self._dot = tk.Canvas(self, width=12, height=12, highlightthickness=0,
                              bg=ui.get(bg_key, ui["surface"]))
        self._dot.ui_key = bg_key
        self._dot.pack(side="left", padx=(0, 8))
        self._label = tk.Label(self, text="", font=(ui.get("font_family", "Segoe UI"),
                                                    ui.get("font_size", 10), "bold"))
        self._label.ui_key = bg_key
        self._label.pack(side="left")
        self._state = ""
        self.set(state)

    def set(self, state: str) -> None:
        ui = self._theme_mod.CURRENT_UI
        text, color_key = self.STATES.get(state, self.STATES["bereit"])
        dot_color = ui.get(color_key, color_key)
        bg = ui.get(self.ui_key, ui["surface"])
        self._state = state
        self._dot.delete("all")
        self._dot.create_oval(2, 2, 11, 11, fill=dot_color, outline=dot_color)
        self._label.configure(text=text, bg=bg,
                              fg=ui.get(color_key, color_key))


class ColorButton(tk.Button):
    """Schaltfläche, die eine Farbe anzeigt und per Farbdialog ändert."""

    def __init__(self, master, color: str = "#000000", allow_empty: bool = False, **kwargs):
        self._color = color
        self._allow_empty = allow_empty
        self._callback = kwargs.pop("command", None)
        super().__init__(master, command=self._pick, width=7, padx=0, pady=0, **kwargs)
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
