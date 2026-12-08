"""Farbschema und Design-Tokens der Oberfläche.

Das Design folgt einer modernen Business-Optik: heller Hintergrund (#F3F6FB),
weiße Karten, Marineblau (#172554) und kräftiges Blau (#2563EB), Segoe UI.

Alle Farben sind in den Einstellungen konfigurierbar ("ui"-Abschnitt) und
werden sofort auf alle Fenster angewendet – auch auf bereits geöffnete.

Hinweis: tkinter wird erst in apply_theme() benötigt – die Konstanten und
resolve_ui() laufen auch ohne GUI (Self-Test).
"""

from __future__ import annotations

# Voreinstellungen für die Farbschemata (Design-Tokens)
PRESETS: dict[str, dict] = {
    "hell": {
        "background": "#F3F6FB",      # Seitenhintergrund (dezent hellgrau)
        "surface": "#FFFFFF",         # weiße Karten
        "border": "#E2E8F0",          # dezente Kartenränder
        "primary": "#172554",         # dunkles Marineblau (Panels, Titel)
        "accent": "#2563EB",          # kräftiges Blau (Aktionen)
        "text": "#1E293B",
        "muted": "#64748B",
        "entry_background": "#FFFFFF",
        "console_bg": "#111827",      # Protokoll-Konsole
        "console_fg": "#E5E7EB",
        "success": "#16A34A",
        "danger": "#DC2626",
        "on_primary": "#FFFFFF",
    },
    "dunkel": {
        "background": "#0F172A",
        "surface": "#1E293B",
        "border": "#334155",
        "primary": "#0B1220",
        "accent": "#3B82F6",
        "text": "#E2E8F0",
        "muted": "#94A3B8",
        "entry_background": "#273549",
        "console_bg": "#0B1220",
        "console_fg": "#E5E7EB",
        "success": "#22C55E",
        "danger": "#EF4444",
        "on_primary": "#FFFFFF",
    },
}

DEFAULT_UI: dict = {
    "preset": "hell",           # hell | dunkel | system | individuell
    "font_size": 10,
    "font_family": "Segoe UI",
    **PRESETS["hell"],
}

# Wird von apply_theme() aktualisiert; Bausteine (Karten etc.) lesen daraus.
CURRENT_UI: dict = dict(DEFAULT_UI)


def system_is_dark() -> bool:
    """True, wenn Windows im dunklen Modus eingestellt ist (sonst False)."""
    import sys

    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except Exception:
        return False


def resolve_ui(settings=None) -> dict:
    """Liefert die wirksamen UI-Werte (Einstellungen + Voreinstellungen).

    Preset 'system' folgt automatisch der Windows-Einstellung (hell/dunkel);
    dabei überschreibt die Systempalette die gespeicherten Einzelfarben.
    """
    ui = dict(DEFAULT_UI)
    if settings is not None:
        stored = settings.get("ui") or {}
        preset = str(stored.get("preset", "hell"))
        if preset == "system":
            gewaehlt = "dunkel" if system_is_dark() else "hell"
            ui.update(PRESETS[gewaehlt])
            ui["preset"] = "system"
            for key in ("font_size", "font_family"):
                if key in stored:
                    ui[key] = stored[key]
            return ui
        for key, value in stored.items():
            if key in ui:
                ui[key] = value
    return ui


def color(ui: dict, name_or_color: str, fallback: str = "#000000") -> str:
    """Löst einen UI-Farbschlüssel auf (oder gibt die Farbe selbst zurück)."""
    return ui.get(name_or_color, name_or_color or fallback)


def _shade(color_hex: str, factor: float) -> str:
    """Farbe abdunkeln (factor < 1) oder aufhellen (factor > 1)."""
    c = (color_hex or "#808080").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        rgb = [min(255, max(0, int(int(c[i:i + 2], 16) * factor))) for i in (0, 2, 4)]
    except (ValueError, IndexError):
        rgb = [128, 128, 128]
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def apply_theme(root, ui: dict | None = None, settings=None) -> None:
    """Wendet das Farbschema auf ein Fenster und alle Unterfenster an."""
    import tkinter as tk
    from tkinter import ttk

    global CURRENT_UI
    ui = ui or resolve_ui(settings)
    CURRENT_UI = dict(ui)

    bg, surface = ui["background"], ui["surface"]
    accent, text = ui["accent"], ui["text"]
    entry_bg = ui["entry_background"]
    border = ui.get("border", _shade(bg, 0.9))
    hover = _shade(accent, 0.85)

    try:
        style = ttk.Style(root)
        style.theme_use("clam")
    except tk.TclError:
        return

    family = ui.get("font_family") or "Segoe UI"
    base_font = (family, ui["font_size"])
    bold_font = (family, ui["font_size"], "bold")

    # Hoch-DPI: Abstände und Zeilenhöhen mit dem Skalierungsfaktor ziehen
    from .dpi import scale_factor

    sp = scale_factor(root)

    def px(v: float) -> int:
        return int(round(v * sp))

    style.configure(".", background=bg, foreground=text, bordercolor=border,
                    darkcolor=_shade(bg, 0.9), lightcolor=_shade(bg, 1.05),
                    fieldbackground=entry_bg, troughcolor=_shade(bg, 0.88),
                    selectbackground=accent, selectforeground="#ffffff",
                    insertcolor=text, font=base_font)
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=text)
    style.configure("TButton", background=surface, foreground=text, focuscolor=bg,
                    padding=(px(12), px(8)), font=base_font)
    style.map("TButton",
              background=[("active", _shade(surface, 0.94)), ("pressed", _shade(surface, 0.88))],
              foreground=[("active", text), ("pressed", text)])
    style.configure("Accent.TButton", background=accent, foreground="#ffffff",
                    padding=(px(14), px(9)), font=bold_font)
    style.map("Accent.TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7))],
              foreground=[("active", "#ffffff"), ("pressed", "#ffffff")])
    style.configure("CTA.TButton", background=accent, foreground="#ffffff",
                    padding=(px(28), px(14)), font=(family, ui["font_size"] + 2, "bold"))
    style.map("CTA.TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7)),
                          ("disabled", _shade(accent, 1.35))],
              foreground=[("disabled", _shade("#ffffff", 0.95))])
    style.configure("Ghost.TButton", background=bg, foreground=text,
                    padding=(px(12), px(8)), font=base_font)
    style.map("Ghost.TButton",
              background=[("active", _shade(bg, 0.94)), ("pressed", _shade(bg, 0.88))])
    style.configure("TEntry", fieldbackground=entry_bg, foreground=text,
                    insertcolor=text, padding=(px(10), px(8)))
    style.configure("TCombobox", fieldbackground=entry_bg, foreground=text,
                    background=surface, arrowcolor=text, padding=(px(10), px(8)))
    style.map("TCombobox",
              fieldbackground=[("readonly", entry_bg)],
              foreground=[("readonly", text)],
              selectbackground=[("readonly", entry_bg)],
              selectforeground=[("readonly", text)],
              arrowcolor=[("readonly", text)])
    style.configure("TCheckbutton", background=bg, foreground=text, focuscolor=bg)
    style.configure("TRadiobutton", background=bg, foreground=text, focuscolor=bg)
    style.configure("TLabelframe", background=bg, foreground=text)
    style.configure("TLabelframe.Label", background=bg, foreground=text)
    style.configure("TNotebook", background=bg, bordercolor=border)
    style.configure("TNotebook.Tab", background=_shade(bg, 0.93), foreground=text,
                    padding=[18, 9], font=bold_font)
    style.map("TNotebook.Tab",
              background=[("selected", surface)],
              expand=[("selected", [1, 1, 1, 0])])
    style.configure("Treeview", background=surface, foreground=text,
                    fieldbackground=surface, bordercolor=border,
                    rowheight=px(30), font=base_font)
    style.map("Treeview",
              background=[("selected", accent)],
              foreground=[("selected", "#ffffff")])
    style.configure("Treeview.Heading", background=_shade(bg, 0.9), foreground=text,
                    font=bold_font, padding=(px(8), px(8)))
    style.map("Treeview.Heading", background=[("active", _shade(bg, 0.86))])
    style.configure("Vertical.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text, bordercolor=bg)
    style.configure("Horizontal.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text, bordercolor=bg)
    style.configure("TProgressbar", background=accent,
                    troughcolor=_shade(bg, 0.88), bordercolor=_shade(bg, 0.88))
    style.configure("Navy.TProgressbar", background=ui.get("accent", accent),
                    troughcolor=_shade(ui.get("primary", "#172554"), 1.6),
                    bordercolor=_shade(ui.get("primary", "#172554"), 1.6))
    # Progressbar-Stile brauchen eine eigene Layout-Kopie (ttk sucht '<orient>.<Stil>')
    try:
        base_h = style.layout("Horizontal.TProgressbar")
        if base_h:
            style.layout("Horizontal.Navy.TProgressbar", base_h)
        base_v = style.layout("Vertical.TProgressbar")
        if base_v:
            style.layout("Vertical.Navy.TProgressbar", base_v)
    except Exception:
        pass

    # Schriftgrößen/-familie der benannten Schriften (wirkt auf alle Widgets)
    from tkinter import font as tkfont

    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                 "TkCaptionFont", "TkSmallCaptionFont", "TkFixedFont"):
        try:
            f = tkfont.nametofont(name)
            f.configure(family=family if name != "TkFixedFont" else "Consolas",
                        size=ui["font_size"] + (1 if "Heading" in name else 0))
        except tk.TclError:
            pass

    _apply_raw_widgets(root, ui)
    try:
        root.configure(bg=bg)
    except tk.TclError:
        pass


def _apply_raw_widgets(widget, ui: dict) -> None:
    """Färbt klassische tk-Widgets (Text, Listbox, Canvas, Label, Frame …) ein.

    Widgets mit dem Attribut ``ui_key`` (Schlüssel aus dem Farbschema bzw.
    Literal) erhalten diese Hintergrundfarbe; ``ui_fg`` steuert die Schrift.
    """
    import tkinter as tk

    for child in widget.winfo_children():
        cls = child.winfo_class()
        ui_key = getattr(child, "ui_key", None)
        ui_fg = getattr(child, "ui_fg", None)
        try:
            if cls == "Text":
                child.configure(bg=ui.get("console_bg", ui["surface"])
                                if getattr(child, "is_console", False) else ui["surface"],
                                fg=ui.get("console_fg", ui["text"]),
                                insertbackground=ui["text"],
                                selectbackground=ui["accent"],
                                selectforeground="#ffffff")
            elif cls == "Listbox":
                child.configure(bg=ui["surface"], fg=ui["text"],
                                selectbackground=ui["accent"],
                                selectforeground="#ffffff",
                                highlightbackground=ui["background"])
            elif cls == "Canvas":
                if ui_key:
                    child.configure(bg=color(ui, ui_key))
                elif not getattr(child, "is_card_canvas", False):
                    child.configure(bg=_shade(ui["background"], 0.95),
                                    highlightbackground=_shade(ui["background"], 0.8))
                redraw = getattr(child, "redraw_card", None)
                if redraw is not None:
                    redraw(ui)
            elif cls in ("Toplevel", "Frame", "Labelframe"):
                child.configure(bg=color(ui, ui_key) if ui_key else ui["background"])
            elif cls == "Label":
                cfg = {}
                if ui_key:
                    cfg["bg"] = color(ui, ui_key)
                if ui_fg:
                    cfg["fg"] = color(ui, ui_fg)
                if cfg:
                    child.configure(**cfg)
            elif cls == "Checkbutton" and (ui_key or ui_fg):
                child.configure(**({"bg": color(ui, ui_key)} if ui_key else {}),
                                **({"fg": color(ui, ui_fg)} if ui_fg else {}))
        except tk.TclError:
            pass
        _apply_raw_widgets(child, ui)
