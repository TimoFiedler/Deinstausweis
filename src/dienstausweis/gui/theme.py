"""Farbschema der Oberfläche: hell, dunkel oder individuell.

Alle Farben und die Schriftgröße sind in den Einstellungen konfigurierbar
("ui"-Abschnitt) und werden sofort auf alle Fenster angewendet – auch auf
bereits geöffnete (Konfigurator, Dialoge).

Hinweis: tkinter wird erst in apply_theme() benötigt – die Konstanten und
resolve_ui() laufen auch ohne GUI (Self-Test).
"""

from __future__ import annotations

# Voreinstellungen für die Farbschemata
PRESETS: dict[str, dict] = {
    "hell": {
        "background": "#f0f0f0",
        "surface": "#ffffff",
        "accent": "#1f4e79",
        "text": "#1a1a1a",
        "muted": "#606060",
        "entry_background": "#ffffff",
    },
    "dunkel": {
        "background": "#2b2b2b",
        "surface": "#3c3c3c",
        "accent": "#4a9eda",
        "text": "#e8e8e8",
        "muted": "#a0a0a0",
        "entry_background": "#454545",
    },
}

DEFAULT_UI: dict = {
    "preset": "hell",           # hell | dunkel | individuell
    "font_size": 10,
    **PRESETS["hell"],
}


def resolve_ui(settings=None) -> dict:
    """Liefert die wirksamen UI-Werte (Einstellungen + Voreinstellungen)."""
    ui = dict(DEFAULT_UI)
    if settings is not None:
        stored = settings.get("ui") or {}
        for key, value in stored.items():
            if key in ui:
                ui[key] = value
    return ui


def _shade(color: str, factor: float) -> str:
    """Farbe abdunkeln (factor < 1) oder aufhellen (factor > 1)."""
    c = (color or "#808080").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        rgb = [min(255, max(0, int(int(c[i:i + 2], 16) * factor))) for i in (0, 2, 4)]
    except (ValueError, IndexError):
        rgb = [128, 128, 128]
    return "#%02x%02x%02x" % tuple(rgb)


def apply_theme(root, ui: dict | None = None, settings=None) -> None:
    """Wendet das Farbschema auf ein Fenster und alle Unterfenster an."""
    import tkinter as tk
    from tkinter import ttk

    ui = ui or resolve_ui(settings)
    bg, surface = ui["background"], ui["surface"]
    accent, text = ui["accent"], ui["text"]
    muted, entry_bg = ui["muted"], ui["entry_background"]
    hover = _shade(accent, 0.85)

    try:
        style = ttk.Style(root)
        style.theme_use("clam")
    except tk.TclError:
        return

    style.configure(".", background=bg, foreground=text, bordercolor=_shade(bg, 0.85),
                    darkcolor=_shade(bg, 0.9), lightcolor=_shade(bg, 1.05),
                    fieldbackground=entry_bg, troughcolor=_shade(bg, 0.9),
                    selectbackground=accent, selectforeground="#ffffff",
                    insertcolor=text, font=("TkDefaultFont", ui["font_size"]))
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=text)
    style.configure("TButton", background=surface, foreground=text, focuscolor=bg)
    style.map("TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7))],
              foreground=[("active", "#ffffff"), ("pressed", "#ffffff")])
    style.configure("Accent.TButton", background=accent, foreground="#ffffff")
    style.map("Accent.TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7))])
    style.configure("TEntry", fieldbackground=entry_bg, foreground=text,
                    insertcolor=text)
    style.configure("TCombobox", fieldbackground=entry_bg, foreground=text,
                    background=surface, arrowcolor=text)
    style.map("TCombobox",
              fieldbackground=[("readonly", entry_bg)],
              foreground=[("readonly", text)],
              selectbackground=[("readonly", entry_bg)],
              selectforeground=[("readonly", text)])
    style.configure("TCheckbutton", background=bg, foreground=text, focuscolor=bg)
    style.configure("TRadiobutton", background=bg, foreground=text, focuscolor=bg)
    style.configure("TLabelframe", background=bg, foreground=text)
    style.configure("TLabelframe.Label", background=bg, foreground=text)
    style.configure("TNotebook", background=bg, bordercolor=_shade(bg, 0.85))
    style.configure("TNotebook.Tab", background=_shade(bg, 0.92), foreground=text,
                    padding=[10, 4])
    style.map("TNotebook.Tab",
              background=[("selected", surface)],
              expand=[("selected", [1, 1, 1, 0])])
    style.configure("Treeview", background=surface, foreground=text,
                    fieldbackground=surface, bordercolor=_shade(bg, 0.85))
    style.map("Treeview",
              background=[("selected", accent)],
              foreground=[("selected", "#ffffff")])
    style.configure("Treeview.Heading", background=_shade(bg, 0.9), foreground=text)
    style.configure("Vertical.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text)
    style.configure("Horizontal.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text)
    style.configure("TProgressbar", background=accent, troughcolor=_shade(bg, 0.9))

    # Schriftgrößen der benannten Schriften (wirkt auf alle Widgets)
    from tkinter import font as tkfont

    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                 "TkCaptionFont", "TkSmallCaptionFont", "TkFixedFont"):
        try:
            f = tkfont.nametofont(name)
            f.configure(size=ui["font_size"] + (1 if "Heading" in name else 0))
        except tk.TclError:
            pass

    _apply_raw_widgets(root, ui)
    try:
        root.configure(bg=bg)
    except tk.TclError:
        pass


def _apply_raw_widgets(widget, ui: dict) -> None:
    """Färbt klassische tk-Widgets (Text, Listbox, Canvas, Toplevel …) ein."""
    import tkinter as tk
    for child in widget.winfo_children():
        cls = child.winfo_class()
        try:
            if cls == "Text":
                child.configure(bg=ui["surface"], fg=ui["text"],
                                insertbackground=ui["text"],
                                selectbackground=ui["accent"],
                                selectforeground="#ffffff")
            elif cls == "Listbox":
                child.configure(bg=ui["surface"], fg=ui["text"],
                                selectbackground=ui["accent"],
                                selectforeground="#ffffff",
                                highlightbackground=ui["background"])
            elif cls == "Canvas":
                child.configure(bg=_shade(ui["background"], 0.95),
                                highlightbackground=_shade(ui["background"], 0.8))
            elif cls in ("Toplevel", "Frame", "Labelframe"):
                child.configure(bg=ui["background"])
        except tk.TclError:
            pass
        _apply_raw_widgets(child, ui)
