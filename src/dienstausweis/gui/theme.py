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
# Hinweis: Alle Textpaare erfüllen WCAG AA (>= 4.5:1) – automatisch geprüft
# durch build/check_contrast.py (auch in der CI).
PRESETS: dict[str, dict] = {
    "hell": {
        "background": "#F3F6FB",      # Seitenhintergrund (dezent hellgrau)
        "surface": "#FFFFFF",         # weiße Karten
        "border": "#E2E8F0",          # dezente Kartenränder
        "primary": "#172554",         # dunkles Marineblau (Panels)
        "title": "#172554",           # Titeltext (auf hellen Flächen)
        "accent": "#2563EB",          # kräftiges Blau (Aktionen, Flächen)
        "accent_text": "#2563EB",     # Akzent als Textfarbe (Links, Hinweise)
        "text": "#1E293B",
        "muted": "#5C6B80",
        "entry_background": "#FFFFFF",
        "console_bg": "#111827",      # Protokoll-Konsole
        "console_fg": "#E5E7EB",
        "success": "#15803D",
        "danger": "#D12020",
        "on_primary": "#FFFFFF",
    },
    "dunkel": {
        "background": "#0F172A",
        "surface": "#1E293B",
        "border": "#334155",
        "primary": "#0B1220",         # Marineblau-Panel (dunkel)
        "title": "#E2E8F0",           # Titeltext (auf dunklen Flächen)
        "accent": "#2563EB",          # Flächen/Aktionen (weiße Schrift: 5,2:1)
        "accent_text": "#60A5FA",     # Akzent als Textfarbe auf dunklem Grund
        "text": "#E2E8F0",
        "muted": "#94A3B8",
        "entry_background": "#273549",
        "console_bg": "#0B1220",
        "console_fg": "#E5E7EB",
        "success": "#22C55E",
        "danger": "#F87171",
        "on_primary": "#FFFFFF",
    },
}

DEFAULT_UI: dict = {
    "preset": "hell",           # hell | dunkel | system | individuell
    "font_size": 10,
    "font_family": "Segoe UI",
    **PRESETS["hell"],
}

# Layout-Tokens (Pixel bei 96 dpi) – die einzige Quelle für Abstände.
SPACE = {"xs": 2, "s": 4, "m": 8, "l": 12}
PAD = {                       # Innenabstände (waagerecht, senkrecht)
    "button": (10, 3), "accent": (12, 4), "cta": (18, 7),
    "field": (6, 3), "tab": (12, 3), "heading": (6, 3),
}
ROW_EXTRA = 8                 # Zeilenhöhe in Tabellen = Schrifthöhe + ROW_EXTRA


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


def system_high_contrast() -> bool:
    """True, wenn der Windows-Hochkontrastmodus aktiv ist (sonst False)."""
    import sys

    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        class HIGHCONTRAST(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint),
                        ("dwFlags", ctypes.c_uint),
                        ("lpszDefaultScheme", ctypes.c_wchar_p)]

        hcf = HIGHCONTRAST()
        hcf.cbSize = ctypes.sizeof(HIGHCONTRAST)
        # SPI_GETHIGHCONTRAST = 0x0042, HCF_HIGHCONTRASTON = 0x01
        ok = ctypes.windll.user32.SystemParametersInfoW(
            0x0042, hcf.cbSize, ctypes.byref(hcf), 0)
        return bool(ok) and bool(hcf.dwFlags & 0x01)
    except Exception:
        return False


def _bgr_to_hex(bgr: int) -> str:
    """Windows-Farbwert (BGR-Integer) nach #RRGGBB."""
    return f"#{bgr & 0xFF:02x}{(bgr >> 8) & 0xFF:02x}{(bgr >> 16) & 0xFF:02x}"


def system_high_contrast_ui() -> dict:
    """Farbpalette aus den Windows-Systemfarben (Hochkontrastmodus).

    Liefert außerhalb von Windows bzw. ohne Hochkontrast ein leeres Dict;
    dann greifen die normalen Voreinstellungen.
    """
    import sys

    if not sys.platform.startswith("win") or not system_high_contrast():
        return {}
    try:
        import ctypes

        def sys_color(index: int) -> str:
            return _bgr_to_hex(ctypes.windll.user32.GetSysColor(index))

        window = sys_color(5)        # COLOR_WINDOW
        window_text = sys_color(0)   # COLOR_WINDOWTEXT
        btn_face = sys_color(15)     # COLOR_BTNFACE
        gray_text = sys_color(17)    # COLOR_GRAYTEXT
        highlight = sys_color(13)    # COLOR_HIGHLIGHT
        highlight_text = sys_color(14)  # COLOR_HIGHLIGHTTEXT
        return {
            "background": btn_face,
            "surface": window,
            "border": sys_color(16),      # COLOR_BTNSHADOW
            "primary": window_text,       # Panels: Systemfarben bleiben lesbar
            "title": window_text,
            "accent": highlight,
            "accent_text": highlight,
            "text": window_text,
            "muted": gray_text,
            "entry_background": window,
            "console_bg": window,
            "console_fg": window_text,
            "success": window_text,
            "danger": window_text,
            "on_primary": highlight_text,
        }
    except Exception:
        return {}


def resolve_ui(settings=None) -> dict:
    """Liefert die wirksamen UI-Werte (Einstellungen + Voreinstellungen).

    Preset 'system' folgt automatisch der Windows-Einstellung (hell/dunkel);
    dabei überschreibt die Systempalette die gespeicherten Einzelfarben.
    Im Windows-Hochkontrastmodus werden IMMER die Systemfarben verwendet –
    die Oberfläche bleibt dann in jedem gewählten Hochkontrast-Schema lesbar.
    """
    ui = dict(DEFAULT_UI)

    hochkontrast = system_high_contrast_ui()
    if hochkontrast:
        ui.update(hochkontrast)
        ui["preset"] = "hochkontrast"
        if settings is not None:
            stored = settings.get("ui") or {}
            for key in ("font_size", "font_family"):
                if key in stored:
                    ui[key] = stored[key]
        return ui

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


def mix(a: str, b: str, anteil: float) -> str:
    """Mischt zwei #RRGGBB-Farben (anteil = Gewicht von ``b``)."""
    try:
        werte = [round(int(a[i:i + 2], 16) * (1 - anteil) + int(b[i:i + 2], 16) * anteil)
                 for i in (1, 3, 5)]
    except (ValueError, IndexError):
        return a
    return "#{:02x}{:02x}{:02x}".format(*werte)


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

    def pad(name: str) -> tuple[int, int]:
        return px(PAD[name][0]), px(PAD[name][1])

    from tkinter import font as tkfont

    zeile = tkfont.Font(root=root, font=base_font).metrics("linespace") + px(ROW_EXTRA)

    style.configure(".", background=bg, foreground=text, bordercolor=border,
                    darkcolor=_shade(bg, 0.9), lightcolor=_shade(bg, 1.05),
                    fieldbackground=entry_bg, troughcolor=_shade(bg, 0.88),
                    selectbackground=accent, selectforeground="#ffffff",
                    insertcolor=text, font=base_font)
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=text)
    style.configure("TButton", background=surface, foreground=text,
                    focuscolor=_shade(accent, 0.7),  # sichtbarer Fokusring
                    padding=pad("button"), font=base_font)
    style.map("TButton",
              background=[("active", _shade(surface, 0.94)), ("pressed", _shade(surface, 0.88)),
                          ("disabled", _shade(surface, 1.0))],
              foreground=[("active", text), ("pressed", text),
                          ("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("Accent.TButton", background=accent, foreground=ui.get("on_primary", "#ffffff"),
                    padding=pad("accent"), font=bold_font)
    style.map("Accent.TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7)),
                          ("disabled", _shade(accent, 1.4))],
              foreground=[("active", ui.get("on_primary", "#ffffff")),
                          ("pressed", ui.get("on_primary", "#ffffff")),
                          ("disabled", _shade(ui.get("on_primary", "#ffffff"), 0.85))])
    style.configure("CTA.TButton", background=accent, foreground=ui.get("on_primary", "#ffffff"),
                    padding=pad("cta"), font=(family, ui["font_size"] + 1, "bold"))
    style.map("CTA.TButton",
              background=[("active", hover), ("pressed", _shade(accent, 0.7)),
                          ("disabled", _shade(accent, 1.35))],
              foreground=[("disabled", _shade(ui.get("on_primary", "#ffffff"), 0.95))])
    style.configure("Ghost.TButton", background=bg, foreground=text,
                    padding=pad("button"), font=base_font)
    # Editor (Canva-Stil): kompakte Werkzeugknöpfe, Elementpalette, Seitenumschalter
    on_primary = ui.get("on_primary", "#ffffff")
    for name, padding, anchor_ in (("Tool.TButton", (6, 2), "center"),
                                   ("Palette.TButton", (SPACE["m"], 6), "w")):
        style.configure(name, background=surface, foreground=text, padding=padding,
                        anchor=anchor_, font=base_font)
        style.map(name,
                  background=[("active", _shade(surface, 0.94)), ("pressed", _shade(surface, 0.88)),
                              ("disabled", surface)],
                  foreground=[("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("Segment.Toolbutton", background=surface, foreground=text,
                    padding=(14, 4), anchor="center", font=base_font, relief="flat")
    style.map("Segment.Toolbutton",
              background=[("selected", accent), ("active", _shade(surface, 0.94))],
              foreground=[("selected", on_primary)])
    style.map("Ghost.TButton",
              background=[("active", _shade(bg, 0.94)), ("pressed", _shade(bg, 0.88)),
                          ("disabled", bg)],
              foreground=[("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("TEntry", fieldbackground=entry_bg, foreground=text,
                    insertcolor=text, padding=pad("field"))
    style.map("TEntry",
              fieldbackground=[("disabled", _shade(entry_bg, 0.96))],
              foreground=[("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("TCombobox", fieldbackground=entry_bg, foreground=text,
                    background=surface, arrowcolor=text, padding=pad("field"))
    style.map("TCombobox",
              fieldbackground=[("readonly", entry_bg), ("disabled", _shade(entry_bg, 0.96))],
              foreground=[("readonly", text),
                          ("disabled", ui.get("muted", _shade(text, 1.6)))],
              selectbackground=[("readonly", entry_bg)],
              selectforeground=[("readonly", text)],
              arrowcolor=[("readonly", text)])
    # Auswahlliste der Combobox (tk-Listbox im Popdown) ebenfalls einfärben
    try:
        root.option_add("*TCombobox*Listbox.background", entry_bg)
        root.option_add("*TCombobox*Listbox.foreground", text)
        root.option_add("*TCombobox*Listbox.selectBackground", accent)
        root.option_add("*TCombobox*Listbox.selectForeground", ui.get("on_primary", "#ffffff"))
    except tk.TclError:
        pass
    style.configure("TCheckbutton", background=bg, foreground=text,
                    focuscolor=_shade(accent, 0.7))
    style.map("TCheckbutton",
              background=[("active", bg)],
              foreground=[("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("TRadiobutton", background=bg, foreground=text,
                    focuscolor=_shade(accent, 0.7))
    style.map("TRadiobutton",
              background=[("active", bg)],
              foreground=[("disabled", ui.get("muted", _shade(text, 1.6)))])
    style.configure("TLabelframe", background=bg, foreground=text)
    style.configure("TLabelframe.Label", background=bg, foreground=text)
    style.configure("TNotebook", background=bg, bordercolor=border)
    style.configure("TNotebook.Tab", background=_shade(bg, 0.93), foreground=text,
                    padding=pad("tab"), font=bold_font)
    style.map("TNotebook.Tab",
              background=[("selected", surface), ("active", _shade(bg, 0.88))],
              foreground=[("selected", ui.get("title", text))],
              expand=[("selected", [1, 1, 1, 0])])
    style.configure("Treeview", background=surface, foreground=text,
                    fieldbackground=surface, bordercolor=border,
                    rowheight=zeile, font=base_font)
    style.map("Treeview",
              background=[("selected", accent)],
              foreground=[("selected", "#ffffff")])
    style.configure("Treeview.Heading", background=_shade(bg, 0.9), foreground=text,
                    font=bold_font, padding=pad("heading"))
    style.map("Treeview.Heading", background=[("active", _shade(bg, 0.86))])
    style.configure("TMenubutton", background=surface, foreground=text,
                    arrowcolor=text, padding=pad("button"))
    style.map("TMenubutton", background=[("active", _shade(surface, 0.94))])
    muted = ui.get("muted", text)
    style.configure("Muted.TLabel", foreground=muted)
    style.configure("Section.TLabel", font=bold_font, foreground=ui.get("title", text))
    style.configure("Title.TLabel", font=(family, ui["font_size"] + 3, "bold"),
                    foreground=ui.get("title", text))
    style.configure("Vertical.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text, bordercolor=bg)
    style.configure("Horizontal.TScrollbar", background=_shade(bg, 0.92),
                    troughcolor=bg, arrowcolor=text, bordercolor=bg)
    style.map("Vertical.TScrollbar",
              background=[("active", _shade(bg, 0.86)), ("pressed", _shade(bg, 0.8))])
    style.map("Horizontal.TScrollbar",
              background=[("active", _shade(bg, 0.86)), ("pressed", _shade(bg, 0.8))])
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


def paint_window(win) -> None:
    """Färbt ein neu geöffnetes Fenster passend zum aktiven Farbschema."""
    win.configure(bg=CURRENT_UI["background"])
    _apply_raw_widgets(win, CURRENT_UI)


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
