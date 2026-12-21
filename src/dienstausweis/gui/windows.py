"""Fenster-Verwaltung: Öffnen, Fokus, Position, Einzelinstanz und Mausrad.

Alle Dialoge laufen über ``show_window`` (Größe nach DPI, mittig zum
Elternfenster, modal) und ``open_once`` (nie doppelt).
"""

from __future__ import annotations

import tkinter as tk

from . import theme
from .dpi import centered_position, clamp_to_screen, format_geometry, scale_factor, scaled


def show_window(win: tk.Toplevel, parent: tk.Misc, width: int, height: int,
                min_width: int, min_height: int, *, modal: bool = True,
                transient: bool = True) -> None:
    """Zeigt ein fertig aufgebautes Fenster im Vordergrund (Maße bei 96 dpi)."""
    factor = scale_factor(win)
    screen_w, screen_h = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = clamp_to_screen(screen_w, screen_h, scaled(width, factor), scaled(height, factor))
    win.minsize(min(scaled(min_width, factor), w), min(scaled(min_height, factor), h))
    rect = None
    if parent.winfo_viewable():
        top = parent.winfo_toplevel()
        rect = (top.winfo_rootx(), top.winfo_rooty(), top.winfo_width(), top.winfo_height())
        if transient:   # bleibt über dem Elternfenster (kein Taskleisten-Eintrag)
            win.transient(top)
    x, y = centered_position(rect, w, h, screen_w, screen_h)
    win.geometry(format_geometry(w, h, x, y))
    theme.paint_window(win)
    win.deiconify()
    win.lift()
    win.focus_force()
    if modal:
        _grab(win)


def _grab(win: tk.Toplevel, versuche: int = 25) -> None:
    """Modal setzen; unter X11 erst möglich, wenn das Fenster sichtbar ist."""
    try:
        if win.winfo_exists():
            win.grab_set()
    except tk.TclError:
        if versuche:
            win.after(40, _grab, win, versuche - 1)


def open_once(owner: tk.Misc, key: str, factory):
    """Öffnet ein Fenster höchstens einmal; sonst wird das vorhandene fokussiert."""
    registry = owner.__dict__.setdefault("_open_windows", {})
    win = registry.get(key)
    if win is not None and win.winfo_exists():
        win.deiconify()
        win.lift()
        win.focus_force()
        return win
    vorher = set(owner.winfo_children())
    try:
        win = factory()
    except Exception:
        for rest in set(owner.winfo_children()) - vorher:   # halb gebaute Fenster
            rest.destroy()
        raise
    registry[key] = win
    return win


def close_all(owner: tk.Misc) -> None:
    """Schließt alle Dialoge regulär (mit Speichern), z. B. beim Beenden."""
    for win in list(owner.__dict__.get("_open_windows", {}).values()):
        if win.winfo_exists():
            getattr(win, "close", win.destroy)()


# --- Mausrad ---------------------------------------------------------------

def _scroll_einheiten(event) -> int:
    delta = getattr(event, "delta", 0)
    if delta:
        return (-1 if delta > 0 else 1) * max(1, abs(delta) // 120)
    return {4: -1, 5: 1}.get(getattr(event, "num", None), 0)


def on_mousewheel(event) -> None:
    """Scrollt nur das Element unter der Maus bzw. dessen Scrollbereich."""
    widget, units = event.widget, _scroll_einheiten(event)
    if isinstance(widget, str) or not units:   # z. B. Liste einer Combobox
        return
    while widget is not None:
        scrollbar = isinstance(widget, tk.Canvas) and getattr(widget, "is_scroll_canvas", False)
        rollbar = scrollbar or widget.winfo_class() in ("Treeview", "Text", "Listbox")
        if rollbar and widget.yview() != (0.0, 1.0):
            if scrollbar:   # die übrigen scrollen über ihre Klassen-Bindung
                widget.yview_scroll(units, "units")
            return
        if widget is widget.winfo_toplevel():
            return
        widget = widget.master


def install_mousewheel(root: tk.Misc) -> None:
    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_all(sequence, on_mousewheel)
        # Sonst verstellt das Mausrad beim Scrollen unbemerkt Auswahllisten.
        root.unbind_class("TCombobox", sequence)
