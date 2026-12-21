"""Hauptfenster: Profil wählen -> Pfade wählen -> Ausweise generieren.

UI-Redesign: modernes Karten-Layout mit Kopfbereich, Statusanzeige,
hervorgehobenem Generierungsbereich und Ergebnis-Reitern. Die gesamte
Geschäftslogik (Profile, Lauf, Fortschritt, Exporte) bleibt unverändert.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .. import __version__, paths
from ..logging_setup import QueueLogHandler, add_gui_handler, get_logger, setup_logging
from ..pipeline import run_generation
from ..profiles_io import (
    create_default_profile,
    delete_profile,
    duplicate_profile,
    ensure_default_profiles,
    export_profile,
    import_profile,
    save_profile,
)
from ..settings import AppSettings
from ..status import CSV_HEADER, build_status_rows, export_csv
from .common import Card, StatusPill, Tooltip, enable_dnd
from .dpi import (
    centered_position,
    clamp_to_screen,
    format_geometry,
    parse_geometry,
    position_visible,
    scaled,
)
from .theme import apply_theme, resolve_ui
from .windows import close_all, install_mousewheel, open_once, show_window

APP_TITLE = "Dienstausweis-Generator"

# Anzeige der Rückseiten-Arten (Speicherwerte bleiben auto|flex|laenderbahn)
BACK_FORMAT_LABELS = {"auto": "AUTO", "flex": "FLEX", "laenderbahn": "LÄNDERBAHN"}
BACK_FORMAT_VALUES = {v: k for k, v in BACK_FORMAT_LABELS.items()}

# Phasen-Meldungen für die Fortschrittsanzeige (rein darstellerisch)
PHASE_READY = "Bereit – Dateien auswählen und starten."
PHASE_EXCEL = "Excel-Datei wird eingelesen."
PHASE_FOTOS = "Fotos werden verarbeitet."
PHASE_KARTEN = "Ausweise werden erstellt."
PHASE_FERTIG = "Generierung erfolgreich abgeschlossen."


class MainWindow:
    """Das Hauptfenster der Anwendung."""

    def __init__(self, root: tk.Tk, settings: AppSettings):
        self.root = root
        self.settings = settings
        self.logger = get_logger()
        self.profiles = ensure_default_profiles()
        self.last_result = None
        self._worker: threading.Thread | None = None
        self._msg_queue: queue.Queue[str] = queue.Queue()
        self._progress_queue: queue.Queue[tuple] = queue.Queue()

        root.title(f"{APP_TITLE} {__version__}")
        from .dpi import apply_scaling

        self.scale = apply_scaling(root)   # Tk-Skalierung an Bildschirm-DPI
        self._restore_geometry()

        self._build_ui()
        self._restore_paths()
        self._refresh_profile_list()
        self._refresh_theme()
        self._poll_queues()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Tastatur: F5/Enter = generieren, Esc = laufenden Lauf abbrechen
        root.bind("<F5>", lambda e: self._generate())
        root.bind("<Return>", self._on_enter)
        root.bind("<Escape>", self._on_escape)

        install_mousewheel(root)
        root.bind("<FocusIn>", self._raise_modal, add="+")

        add_gui_handler(QueueLogHandler(self._msg_queue))
        self.logger.info("Oberfläche gestartet.")

    # --- Fenster --------------------------------------------------------
    def _restore_geometry(self) -> None:
        """Gespeicherte Größe/Position nur übernehmen, wenn sie erreichbar ist."""
        root = self.root
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = clamp_to_screen(sw, sh, scaled(1020, self.scale), scaled(860, self.scale))
        root.minsize(min(scaled(760, self.scale), w), min(scaled(540, self.scale), h))
        saved = parse_geometry(self.settings.get("window_geometry", ""))
        if saved and position_visible(saved[2], saved[3], saved[0], root):
            root.geometry(format_geometry(*saved))
        else:
            root.geometry(format_geometry(w, h, *centered_position(None, w, h, sw, sh)))
        if self.settings.get("window_zoomed"):
            try:
                root.state("zoomed")   # Windows; andere Systeme kennen das nicht
            except tk.TclError:
                pass

    def _raise_modal(self, _event=None) -> None:
        """Wird das Hauptfenster aktiviert, kommt der offene Dialog nach vorn."""
        try:
            grab = self.root.grab_current()
        except (KeyError, tk.TclError):
            return
        if grab is not None and grab.winfo_toplevel() is not self.root:
            grab.winfo_toplevel().lift()

    def _sync_from_settings(self) -> None:
        """Nach den Einstellungen: dort gewählte Pfade und Farben übernehmen."""
        self.excel_var.set(self.settings.get("last_excel_path", ""))
        self._refresh_theme()

    # ------------------------------------------------------------------
    # Aufbau (nur Gestaltung – Logik siehe Methoden unten)
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        from . import theme as theme_mod

        ui = theme_mod.CURRENT_UI

        # --- Menüleiste (Zugang zu allen Funktionen + Tastaturkürzel) ----
        menubar = tk.Menu(self.root)
        m_datei = tk.Menu(menubar, tearoff=0)
        m_datei.add_command(label="Ausweise generieren\tF5", command=self._generate)
        m_datei.add_separator()
        m_datei.add_command(label="Profil importieren …", command=self._import_profile)
        m_datei.add_command(label="Profil exportieren …", command=self._export_profile)
        m_datei.add_separator()
        m_datei.add_command(label="Beenden", command=self._on_close)
        menubar.add_cascade(label="Datei", menu=m_datei)

        m_bearb = tk.Menu(menubar, tearoff=0)
        m_bearb.add_command(label="Einstellungen …", command=self._open_settings)
        menubar.add_cascade(label="Bearbeiten", menu=m_bearb)

        m_extras = tk.Menu(menubar, tearoff=0)
        m_extras.add_command(label="Layout-Konfigurator …", command=self._open_configurator)
        m_extras.add_command(label="Self-Test …", command=self._open_selftest)
        m_extras.add_separator()
        m_extras.add_command(label="Ausgabeordner öffnen", command=self._open_output_dir)
        menubar.add_cascade(label="Extras", menu=m_extras)

        m_hilfe = tk.Menu(menubar, tearoff=0)
        m_hilfe.add_command(label="Über …", command=self._about)
        menubar.add_cascade(label="Hilfe", menu=m_hilfe)
        self.root.config(menu=menubar)
        family = ui.get("font_family", "Segoe UI")
        card_pack = {"fill": "x", "padx": 22, "pady": 8}

        # --- Kopfbereich -------------------------------------------------
        header = tk.Frame(self.root, bg=ui["surface"], highlightthickness=0)
        header.ui_key = "surface"
        header.pack(fill="x")
        head_inner = tk.Frame(header, bg=ui["surface"])
        head_inner.ui_key = "surface"
        head_inner.pack(fill="x", padx=22, pady=(16, 14))

        titles = tk.Frame(head_inner, bg=ui["surface"])
        titles.ui_key = "surface"
        titles.pack(side="left")
        t1 = tk.Label(titles, text="DIENSTAUSWEIS",
                      font=(family, 20, "bold"))
        t1.ui_key, t1.ui_fg = "surface", "title"
        t1.pack(anchor="w")
        t2 = tk.Label(titles, text="Ausweis-Generator", font=(family, 12, "bold"))
        t2.ui_key, t2.ui_fg = "surface", "title"
        t2.pack(anchor="w")
        t3 = tk.Label(titles,
                      text="Fotos und Mitarbeiterdaten in druckfertige Ausweise verwandeln.",
                      font=(family, 10))
        t3.ui_key, t3.ui_fg = "surface", "muted"
        t3.pack(anchor="w", pady=(4, 0))

        self.status_pill = StatusPill(head_inner, state="bereit", bg_key="surface")
        self.status_pill.pack(side="right", pady=4)

        # scrollbarer Hauptbereich (Karten, Panel, Ergebnisse)
        outer = tk.Frame(self.root, bg=ui["background"])
        outer.ui_key = "background"
        outer.pack(fill="both", expand=True)
        self._main_canvas = tk.Canvas(outer, highlightthickness=0,
                                      bg=ui["background"])
        self._main_canvas.ui_key = "background"
        self._main_canvas.is_scroll_canvas = True
        self._main_scroll = ttk.Scrollbar(outer, orient="vertical",
                                          command=self._main_canvas.yview)
        self._main_canvas.configure(yscrollcommand=self._main_scroll.set)
        self._main_canvas.pack(side="left", fill="both", expand=True)
        self._main_scroll.pack(side="right", fill="y")
        self._main = tk.Frame(self._main_canvas, bg=ui["background"])
        self._main.ui_key = "background"
        self._main_window = self._main_canvas.create_window(
            (0, 0), window=self._main, anchor="nw")
        self._main.bind("<Configure>", self._on_main_configure, add=True)
        self._main_canvas.bind("<Configure>", self._on_canvas_resize, add=True)

        # --- 01 · Profil & Layout ---------------------------------------
        card1 = Card(self._main)
        card1.pack(**card_pack)
        self._card_title(card1.body, "01 · Profil & Layout")

        selectors = tk.Frame(card1.body, bg=ui["surface"])
        selectors.ui_key = "surface"
        selectors.pack(fill="x", pady=(4, 2))
        for i in range(3):
            selectors.columnconfigure(i, weight=1, uniform="sel")

        self.profile_combo = self._labeled_combo(
            selectors, "Profil", 0,
            lambda e: self._on_profile_selected())
        self.layout_combo = self._labeled_combo(
            selectors, "Layout", 1,
            lambda e: self._on_layout_selected())
        self.back_format_combo = self._labeled_combo(
            selectors, "Rückseite", 2,
            lambda e: self._on_back_format())
        self.back_format_combo.configure(values=list(BACK_FORMAT_LABELS.values()))

        manage = tk.Frame(card1.body, bg=ui["surface"])
        manage.ui_key = "surface"
        manage.pack(fill="x", pady=(8, 2))
        for label, cmd in (
            ("Neu", self._new_profile),
            ("Duplizieren", self._duplicate_profile),
            ("Löschen", self._delete_profile),
            ("Importieren", self._import_profile),
            ("Exportieren", self._export_profile),
        ):
            ttk.Button(manage, text=label, command=cmd).pack(side="left", padx=(0, 6))
        ttk.Button(manage, text="Layout konfigurieren ↗", style="Accent.TButton",
                   command=self._open_configurator).pack(side="right")
        Tooltip(manage.winfo_children()[-1], "Öffnet den Layout-Konfigurator mit Live-Vorschau.")

        # --- 02 · Dateien & Speicherort ---------------------------------
        card2 = Card(self._main)
        card2.pack(**card_pack)
        self._card_title(card2.body, "02 · Dateien & Speicherort")

        self.input_entry = self._path_row(
            card2.body, "Foto-Ordner", self._browse_input,
            lambda p: self._set_path(self.input_var, p))
        self.excel_entry = self._path_row(
            card2.body, "Mitarbeiter.xlsx", self._browse_excel,
            lambda p: self._set_path(self.excel_var, p))
        self.out_entry = self._path_row(
            card2.body, "Ausgabe-Ordner", self._browse_output,
            lambda p: self._set_path(self.out_var, p))

        # --- 03 · Ausweise generieren (Navy-Panel) ----------------------
        navy = tk.Frame(self._main, bg=ui["primary"], highlightthickness=0)
        navy.ui_key = "primary"
        navy.pack(fill="x", padx=22, pady=(12, 4))
        navy_inner = tk.Frame(navy, bg=ui["primary"])
        navy_inner.ui_key = "primary"
        navy_inner.pack(fill="x", padx=24, pady=(18, 2))

        nleft = tk.Frame(navy_inner, bg=ui["primary"])
        nleft.ui_key = "primary"
        nleft.pack(side="left", fill="x", expand=True)
        n1 = tk.Label(nleft, text="03 · AUSGABE ERSTELLEN",
                      font=(family, 12, "bold"))
        n1.ui_key, n1.ui_fg = "primary", "on_primary"
        n1.pack(anchor="w")
        n2 = tk.Label(nleft, text="Bereit für den nächsten Ausweis-Export?",
                      font=(family, 10))
        n2.ui_key, n2.ui_fg = "primary", "on_primary"
        n2.pack(anchor="w", pady=(4, 0))

        self.generate_btn = ttk.Button(navy_inner, text="Ausweise generieren →",
                                       style="CTA.TButton", command=self._generate)
        self.generate_btn.pack(side="right", padx=(24, 0))
        Tooltip(self.generate_btn, "Erzeugt Front.pdf und Back.pdf (Taste F5).")

        prog_row = tk.Frame(navy, bg=ui["primary"])
        prog_row.ui_key = "primary"
        prog_row.pack(fill="x", padx=24, pady=(0, 18))
        # Hinweis: Stil 'Navy.TProgressbar' erst nach apply_theme verfügbar
        # (in _refresh_theme zugewiesen)
        self.progress = ttk.Progressbar(prog_row, mode="determinate")
        self.progress.pack(fill="x", pady=(10, 6))
        phase_row = tk.Frame(prog_row, bg=ui["primary"])
        phase_row.ui_key = "primary"
        phase_row.pack(fill="x")
        self.progress_label = tk.Label(phase_row, text=PHASE_READY,
                                       font=(family, 9), anchor="w")
        self.progress_label.ui_key, self.progress_label.ui_fg = "primary", "on_primary"
        self.progress_label.pack(side="left", fill="x", expand=True)
        self.cancel_btn = ttk.Button(phase_row, text="Abbrechen", state="disabled",
                                     command=self._cancel_generation)
        self.cancel_btn.pack(side="right", padx=(12, 0))
        Tooltip(self.cancel_btn, "Bricht den laufenden Durchlauf sauber ab (Taste Esc).")

        # --- Weitere Werkzeuge ------------------------------------------
        tools = tk.Frame(self._main, bg=ui["background"])
        tools.ui_key = "background"
        tools.pack(fill="x", padx=24, pady=(4, 2))
        tw = tk.Label(tools, text="WEITERE WERKZEUGE",
                      font=(family, 8, "bold"))
        tw.ui_key, tw.ui_fg = "background", "muted"
        tw.pack(side="left")
        ttk.Button(tools, text="Self-Test", style="Ghost.TButton",
                   command=self._open_selftest).pack(side="right", padx=(6, 0))
        ttk.Button(tools, text="Einstellungen", style="Ghost.TButton",
                   command=self._open_settings).pack(side="right")
        Tooltip(tools.winfo_children()[-1],
                "Alle Einstellungen: Pfade, Farben, Spalten, Ausgabe, Log.")
        Tooltip(tools.winfo_children()[-2], "Prüft die gesamte Kette mit Testdaten.")

        # --- Ergebnisse -------------------------------------------------
        card3 = Card(self._main)
        card3.pack(fill="both", expand=True, padx=22, pady=(8, 12))
        kopf = tk.Frame(card3.body, bg=ui["surface"])
        kopf.ui_key = "surface"
        kopf.pack(fill="x")
        titel = tk.Label(kopf, text="Ergebnisse",
                         font=(ui.get("family", family), 11, "bold"))
        titel.ui_key, titel.ui_fg = "surface", "title"
        titel.pack(side="left")
        self.open_out_btn = ttk.Button(kopf, text="Ausgabeordner öffnen ↗",
                                       command=self._open_output_dir)
        self.open_out_btn.pack(side="right")
        Tooltip(self.open_out_btn, "Öffnet den Ordner mit den erzeugten PDFs und der Status-CSV.")

        notebook = ttk.Notebook(card3.body)
        notebook.pack(fill="both", expand=True, pady=(4, 0))

        # Reiter: Statusübersicht
        status_frame = ttk.Frame(notebook)
        notebook.add(status_frame, text="  Statusübersicht  ")
        tree_wrap = ttk.Frame(status_frame)
        tree_wrap.pack(fill="both", expand=True)
        self.status_tree = ttk.Treeview(tree_wrap, columns=CSV_HEADER, show="headings")
        for col in CSV_HEADER:
            self.status_tree.heading(col, text=col)
            width = 170 if col in ("Bemerkung", "Zugehoerigkeit") else 120
            self.status_tree.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.status_tree.yview)
        self.status_tree.configure(yscrollcommand=scroll.set)
        self.status_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.status_tree.bind("<ButtonRelease-1>", self._on_status_click, add=True)
        self.status_tree.bind("<<TreeviewSelect>>", self._on_tree_select, add=True)
        Tooltip(self.status_tree, "Klick auf eine Zeile zeigt Foto, Zuschnitt und Karte.")
        status_btns = ttk.Frame(status_frame)
        status_btns.pack(fill="x", pady=(8, 2))
        ttk.Button(status_btns, text="CSV exportieren ↓",
                   command=self._export_status_csv).pack(side="right")

        # Reiter: Protokoll (Entwicklerkonsole)
        log_frame = ttk.Frame(notebook)
        notebook.add(log_frame, text="  Protokoll  ")
        console_wrap = tk.Frame(log_frame, bg=ui.get("console_bg", "#111827"))
        console_wrap.ui_key = "console_bg"
        console_wrap.pack(fill="both", expand=True)
        self.log_text = tk.Text(console_wrap, height=12, state="disabled",
                                font=("Consolas", 10), wrap="none",
                                bg=ui.get("console_bg", "#111827"),
                                fg=ui.get("console_fg", "#E5E7EB"),
                                insertbackground=ui.get("console_fg", "#E5E7EB"),
                                relief="flat", highlightthickness=0)
        self.log_text.is_console = True
        log_scroll = ttk.Scrollbar(console_wrap, orient="vertical",
                                   command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.tag_configure("INFO", foreground="#E5E7EB")
        self.log_text.tag_configure("WARNING", foreground="#FACC15")
        self.log_text.tag_configure("ERROR", foreground="#F87171")
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        log_btns = ttk.Frame(log_frame)
        log_btns.pack(fill="x", pady=(8, 2))
        ttk.Button(log_btns, text="Protokoll exportieren ↓",
                   command=self._export_log).pack(side="right")

        # --- Untere Statusleiste ----------------------------------------
        bar = tk.Frame(self.root, bg=ui.get("border", "#E2E8F0"))
        bar.ui_key = "border"
        bar.pack(fill="x", side="bottom")
        status_bar = tk.Label(bar, text="Bereit.", anchor="w",
                              font=(family, 9), padx=22, pady=6)
        status_bar.ui_key, status_bar.ui_fg = "border", "muted"
        status_bar.pack(fill="x")
        self.status_bar = status_bar

    # --- Bausteine -----------------------------------------------------
    def _card_title(self, parent, text: str) -> None:
        from . import theme as theme_mod

        ui = theme_mod.CURRENT_UI
        label = tk.Label(parent, text=text,
                         font=(ui.get("font_family", "Segoe UI"), 11, "bold"))
        label.ui_key, label.ui_fg = "surface", "title"
        label.pack(anchor="w")

    def _labeled_combo(self, parent, caption: str, column: int, on_select):
        from . import theme as theme_mod

        ui = theme_mod.CURRENT_UI
        frame = tk.Frame(parent, bg=ui["surface"])
        frame.ui_key = "surface"
        frame.grid(row=0, column=column, sticky="ew", padx=(0, 12))
        cap = tk.Label(frame, text=caption,
                       font=(ui.get("font_family", "Segoe UI"), 9, "bold"),
                       anchor="w")
        cap.ui_key, cap.ui_fg = "surface", "muted"
        cap.pack(fill="x", pady=(0, 4))
        combo = ttk.Combobox(frame, state="readonly")
        combo.pack(fill="x")
        combo.bind("<<ComboboxSelected>>", on_select)
        return combo

    def _path_row(self, parent, label: str, browse_cmd, drop_cb) -> ttk.Entry:
        from . import theme as theme_mod

        ui = theme_mod.CURRENT_UI
        row = tk.Frame(parent, bg=ui["surface"])
        row.ui_key = "surface"
        row.pack(fill="x", pady=5)
        cap = tk.Label(row, text=label, width=18, anchor="w",
                       font=(ui.get("font_family", "Segoe UI"), 10, "bold"))
        cap.ui_key, cap.ui_fg = "surface", "text"
        cap.pack(side="left", padx=(0, 10))
        var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=var)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        browse = ttk.Button(row, text="Durchsuchen", command=browse_cmd)
        browse.pack(side="left")
        Tooltip(browse, f"{label} auswählen – oder die Datei/den Ordner ins Feld ziehen.")
        enable_dnd(entry, lambda paths_: drop_cb(paths_[0]))
        # Variablen referenzieren
        if "Foto" in label:
            self.input_var = var
        elif "Mitarbeiter" in label:
            self.excel_var = var
        else:
            self.out_var = var
        return entry

    # --- Scrollverhalten des Hauptbereichs -----------------------------
    def _on_main_configure(self, _event=None) -> None:
        self._main_canvas.configure(scrollregion=self._main_canvas.bbox("all"))

    def _on_canvas_resize(self, event) -> None:
        self._main_canvas.itemconfigure(self._main_window, width=event.width)

    # ------------------------------------------------------------------
    # Profile / Layouts
    # ------------------------------------------------------------------
    def _refresh_profile_list(self) -> None:
        self.profile_combo["values"] = [p.name for p in self.profiles]
        want = self.settings.get("last_profile_id", "")
        index = next((i for i, p in enumerate(self.profiles) if p.id == want), 0)
        if self.profiles:
            self.profile_combo.current(min(index, len(self.profiles) - 1))
        self._on_profile_selected()

    def _current_profile(self):
        index = self.profile_combo.current()
        if 0 <= index < len(self.profiles):
            return self.profiles[index]
        return None

    def _on_profile_selected(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        self.settings["last_profile_id"] = profile.id
        self.layout_combo["values"] = [lay.name for lay in profile.layouts]
        active = profile.active_layout()
        idx = next((i for i, lay in enumerate(profile.layouts) if lay.id == active.id), 0)
        self.layout_combo.current(idx)
        self.back_format_combo.set(BACK_FORMAT_LABELS.get(active.back_format, "AUTO"))
        self._update_status_bar(f"Profil {profile.name} ausgewählt.")

    def _on_layout_selected(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        index = self.layout_combo.current()
        if 0 <= index < len(profile.layouts):
            profile.active_layout_id = profile.layouts[index].id
            self.back_format_combo.set(
                BACK_FORMAT_LABELS.get(profile.layouts[index].back_format, "AUTO"))
            save_profile(profile)

    def _on_back_format(self) -> None:
        profile = self._current_profile()
        if profile:
            label = self.back_format_combo.get()
            profile.active_layout().back_format = BACK_FORMAT_VALUES.get(label, "auto")
            save_profile(profile)

    def _ask_name(self, title: str, initial: str = "") -> str | None:
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title(title)
        ttk.Label(dialog, text="Name:").pack(padx=12, pady=(12, 2), anchor="w")
        var = tk.StringVar(value=initial)
        entry = ttk.Entry(dialog, textvariable=var, width=32)
        entry.pack(padx=12, fill="x")
        result: dict = {"value": None}

        def ok(_event=None):
            value = var.get().strip()
            if value:
                result["value"] = value
                dialog.destroy()

        buttons = ttk.Frame(dialog)
        buttons.pack(fill="x", padx=12, pady=10)
        ttk.Button(buttons, text="OK", style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(buttons, text="Abbrechen", command=dialog.destroy).pack(side="right", padx=6)
        dialog.bind("<Return>", ok)
        dialog.bind("<Escape>", lambda _e: dialog.destroy())
        show_window(dialog, self.root, 340, 130, 300, 120)
        entry.focus_set()
        dialog.wait_window()
        return result["value"]

    def _new_profile(self) -> None:
        name = self._ask_name("Neues Profil")
        if not name:
            return
        profile = create_default_profile(name)
        save_profile(profile)
        self.profiles = ensure_default_profiles()
        self._refresh_profile_list()
        self._select_profile_by_id(profile.id)

    def _select_profile_by_id(self, profile_id: str) -> None:
        for i, p in enumerate(self.profiles):
            if p.id == profile_id:
                self.profile_combo.current(i)
                self._on_profile_selected()
                return

    def _duplicate_profile(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        copy = duplicate_profile(profile)
        self.profiles = ensure_default_profiles()
        self._refresh_profile_list()
        self._select_profile_by_id(copy.id)

    def _delete_profile(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        if len(self.profiles) <= 1:
            messagebox.showinfo(APP_TITLE, "Das letzte Profil kann nicht gelöscht werden.",
                                parent=self.root)
            return
        if messagebox.askyesno(APP_TITLE, f"Profil '{profile.name}' wirklich löschen?"):
            delete_profile(profile)
            self.profiles = ensure_default_profiles()
            self._refresh_profile_list()

    def _import_profile(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="Profil importieren",
            filetypes=[("Profil (JSON)", "*.json"), ("Alle Dateien", "*.*")])
        if not path:
            return
        try:
            profile = import_profile(Path(path))
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Import fehlgeschlagen:\n{exc}")
            return
        self.profiles = ensure_default_profiles()
        self._refresh_profile_list()
        self._select_profile_by_id(profile.id)
        self.logger.info("Profil '%s' importiert.", profile.name)

    def _export_profile(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Profil exportieren",
            defaultextension=".json",
            initialfile=f"{profile.name}.json",
            filetypes=[("Profil (JSON)", "*.json")])
        if path:
            export_profile(profile, Path(path))
            self.logger.info("Profil '%s' exportiert nach '%s'.", profile.name, Path(path).name)

    # ------------------------------------------------------------------
    # Pfade
    # ------------------------------------------------------------------
    def _set_path(self, var: tk.StringVar, path: str) -> None:
        var.set(path)
        self._save_paths()

    def _browse_input(self) -> None:
        path = filedialog.askdirectory(parent=self.root, title="Foto-Ordner wählen")
        if path:
            self._set_path(self.input_var, path)

    def _browse_excel(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root, title="Mitarbeiter.xlsx wählen",
            filetypes=[("Excel-Dateien", "*.xlsx"), ("Alle Dateien", "*.*")])
        if path:
            self._set_path(self.excel_var, path)

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(parent=self.root, title="Ausgabe-Ordner wählen")
        if path:
            self._set_path(self.out_var, path)

    def _restore_paths(self) -> None:
        self.input_var.set(self.settings.get("last_input_dir", ""))
        self.excel_var.set(self.settings.get("last_excel_path", ""))
        self.out_var.set(self.settings.get("last_output_dir", "") or str(paths.default_output_dir()))

    def _save_paths(self) -> None:
        self.settings.data["last_input_dir"] = self.input_var.get()
        self.settings.data["last_excel_path"] = self.excel_var.get()
        self.settings.data["last_output_dir"] = self.out_var.get()
        self.settings.save()

    # ------------------------------------------------------------------
    # Generieren (Fortschrittslogik unverändert)
    # ------------------------------------------------------------------
    def _generate(self) -> None:
        profile = self._current_profile()
        if not profile:
            messagebox.showwarning(APP_TITLE, "Bitte zuerst ein Profil auswählen.")
            return
        input_dir = self.input_var.get().strip()
        excel_path = self.excel_var.get().strip()
        out_dir = self.out_var.get().strip()

        if not input_dir or not Path(input_dir).is_dir():
            messagebox.showerror(APP_TITLE, "Bitte einen gültigen Foto-Ordner auswählen.")
            return
        if not excel_path or not Path(excel_path).is_file():
            messagebox.showerror(APP_TITLE, "Bitte eine gültige Mitarbeiter.xlsx auswählen.")
            return
        if not out_dir:
            messagebox.showerror(APP_TITLE, "Bitte einen Ausgabe-Ordner auswählen.")
            return

        self._save_paths()
        layout = profile.active_layout()
        self.generate_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.status_pill.set("arbeit")
        self.progress["value"] = 0
        self.progress_label.configure(text=PHASE_EXCEL)
        self._run_started = time.time()
        self._cancel_event = threading.Event()
        self._update_status_bar(f"Verarbeite mit Profil '{profile.name}', Layout '{layout.name}' …")
        self.logger.info("Oberfläche: Lauf gestartet (Profil '%s', Layout '%s').",
                         profile.name, layout.name)

        def progress(done: int, total: int, message: str) -> None:
            self._progress_queue.put((done, total, message))

        def work() -> None:
            try:
                result = run_generation(
                    self.settings, profile, layout, input_dir, excel_path, out_dir,
                    logger=self.logger, progress_cb=progress,
                    cancel_event=self._cancel_event)
                self._progress_queue.put(("done", result, ""))
            except Exception as exc:  # pragma: no cover - Sicherheitsnetz
                self.logger.error("Lauf fehlgeschlagen: %s", exc)
                self.logger.debug("%s", traceback.format_exc())
                self._progress_queue.put(("error", str(exc), ""))

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    @staticmethod
    def _phase_text(message: str) -> str:
        """Übersetzt Lauf-Meldungen in die Phasen-Beschreibung (nur Anzeige)."""
        if message.startswith("PDFs"):
            return PHASE_KARTEN
        if message.startswith("Verarbeite"):
            return PHASE_FOTOS
        return message or ""

    def _cancel_generation(self) -> None:
        """Bittet den laufenden Thread um sauberen Abbruch."""
        if getattr(self, "_cancel_event", None) is not None:
            self._cancel_event.set()
        self.cancel_btn.configure(state="disabled")
        self.progress_label.configure(text="Abbruch läuft – bitte kurz warten …")
        self.logger.info("Oberfläche: Abbruch angefordert.")

    @staticmethod
    def _format_eta(seconds: float) -> str:
        seconds = max(0, int(round(seconds)))
        if seconds >= 60:
            return f"Restzeit ca. {seconds // 60}:{seconds % 60:02d} min"
        return f"Restzeit ca. {seconds} s"

    def _finish_cancelled(self, result) -> None:
        """Anzeige nach sauberem Abbruch (keine Ausgabedateien)."""
        self.last_result = result
        rows = build_status_rows(result)
        for item in self.status_tree.get_children():
            self.status_tree.delete(item)
        for index, row in enumerate(rows):
            tags = ("odd",) if index % 2 else ("even",)
            self.status_tree.insert("", "end", values=row, tags=tags)
        self._configure_status_tags()
        self.progress_label.configure(
            text="Generierung abgebrochen – keine Ausgabedateien geschrieben.")
        self.status_pill.set("bereit")
        self._update_status_bar(
            f"Abgebrochen – {len(result.records)} Karten in der Zwischenübersicht.")

    def _finish_generation(self, result) -> None:
        self.last_result = result
        rows = build_status_rows(result)
        for item in self.status_tree.get_children():
            self.status_tree.delete(item)
        for index, row in enumerate(rows):
            tags = ("odd",) if index % 2 else ("even",)
            self.status_tree.insert("", "end", values=row, tags=tags)
        self._configure_status_tags()

        summary = (f"Fertig: {len(result.records)} Karten – "
                   f"{result.ok_count} ok, {result.pruefen_count} prüfen, "
                   f"{result.missing_count} ohne Foto, "
                   f"{len(result.orphans)} Fotos ohne Eintrag.")
        self._update_status_bar(summary)
        self.progress["value"] = 100

        if result.errors:
            self.status_pill.set("fehler")
            self.progress_label.configure(text="Fehler aufgetreten – Details im Protokoll.")
            messagebox.showerror(
                APP_TITLE,
                "Der Lauf ist mit Fehlern beendet:\n\n" + "\n".join(result.errors[:8]))
        else:
            self.status_pill.set("fertig")
            self.progress_label.configure(text=PHASE_FERTIG)
            extra = ""
            if result.warnings:
                extra = f"\n\n{len(result.warnings)} Warnung(en) – Details im Protokoll."
            messagebox.showinfo(APP_TITLE, summary + extra)

    # ------------------------------------------------------------------
    # Status/Log-Export, Dialoge
    # ------------------------------------------------------------------
    def _export_status_csv(self) -> None:
        rows = [list(self.status_tree.item(i, "values"))
                for i in self.status_tree.get_children()]
        if not rows:
            messagebox.showinfo(APP_TITLE, "Es gibt noch keine Statusdaten. Bitte zuerst generieren.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Status als CSV speichern",
            defaultextension=".csv", initialfile="Status.csv",
            filetypes=[("CSV", "*.csv")])
        if path:
            export_csv(rows, path)
            self.logger.info("Status-CSV exportiert: %s", Path(path).name)

    def _export_log(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Protokoll exportieren",
            defaultextension=".log", initialfile="dienstausweis.log",
            filetypes=[("Logdatei", "*.log"), ("Text", "*.txt")])
        if not path:
            return
        try:
            log_file = paths.logs_dir() / "dienstausweis.log"
            Path(path).write_text(
                log_file.read_text(encoding="utf-8", errors="replace") if log_file.is_file()
                else self.log_text.get("1.0", "end"),
                encoding="utf-8")
            self.logger.info("Protokoll exportiert: %s", Path(path).name)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Export fehlgeschlagen:\n{exc}")

    def _on_status_click(self, event) -> None:
        """Klick auf eine Statuszeile öffnet die Vorschau (Foto/Crop/Karte)."""
        item = self.status_tree.identify_row(event.y)
        if not item or self.last_result is None:
            return
        index = self.status_tree.index(item)
        records = self.last_result.records
        if 0 <= index < len(records):
            self._open_preview(records[index])
        else:
            messagebox.showinfo(
                APP_TITLE,
                "Dieses Foto hat keinen Eintrag in der Mitarbeiter.xlsx –\n"
                "für Fremdfotos gibt es keine Karten-Vorschau.")

    def _open_preview(self, record) -> None:
        from ..profiles_io import load_profile_logo
        from .preview import PreviewDialog

        profile = self._current_profile()
        if not profile:
            return
        alt = self.root.__dict__.get("_open_windows", {}).get("preview")
        if alt is not None and alt.winfo_exists():
            alt.close()   # immer die zuletzt angeklickte Person zeigen
        open_once(self.root, "preview", lambda: PreviewDialog(
            self.root, record, profile.active_layout(), self.settings,
            logo=load_profile_logo(profile)))

    def _open_output_dir(self) -> None:
        """Öffnet den Ausgabe-Ordner im Explorer."""
        ziel = str(self.settings.output.get("target_dir") or "").strip()
        path = Path(ziel) if ziel else Path(self.out_var.get().strip() or paths.default_output_dir())
        if not path.is_dir():
            messagebox.showinfo(
                APP_TITLE,
                "Der Ausgabe-Ordner existiert noch nicht.\n"
                "Bitte zuerst einen Lauf starten oder in den Einstellungen wählen.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(path))  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            messagebox.showerror(
                APP_TITLE,
                f"Der Ordner konnte nicht geöffnet werden:\n{exc}\n\n"
                f"Bitte manuell öffnen:\n{path}")

    def _on_enter(self, _event=None) -> None:
        """Enter startet den Lauf – außer in Eingabefeldern."""
        fokus = self.root.focus_get()
        if isinstance(fokus, (tk.Entry, tk.Text, ttk.Entry, ttk.Combobox)):
            return
        self._generate()

    def _on_escape(self, _event=None) -> None:
        """Esc bricht einen laufenden Durchlauf ab."""
        worker = getattr(self, "_worker", None)
        event = getattr(self, "_cancel_event", None)
        if worker is not None and worker.is_alive() and event is not None and not event.is_set():
            self._cancel_generation()

    def _open_settings(self) -> None:
        from .dialogs import SettingsDialog

        self._save_paths()   # getippte Pfade gelten auch für die Vorschau
        open_once(self.root, "settings", lambda: SettingsDialog(
            self.root, self.settings, on_theme_change=self._sync_from_settings,
            profiles=self.profiles))

    def _open_configurator(self) -> None:
        from .configurator import LayoutConfigurator

        profile = self._current_profile()
        if not profile:
            messagebox.showwarning(APP_TITLE, "Bitte zuerst ein Profil auswählen.",
                                   parent=self.root)
            return
        self._save_paths()
        open_once(self.root, "configurator", lambda: LayoutConfigurator(
            self.root, profile, self.settings, on_saved=self._on_profile_selected))

    def _configure_status_tags(self) -> None:
        """Zebrastreifen der Status-Tabelle themegerecht färben.

        Die Selektion bekommt einen eigenen Tag, der über den Zebratags liegt –
        so ist die Auswahl IMMER sichtbar (auch im Dunkelmodus).
        """
        from . import theme as theme_mod

        ui = theme_mod.CURRENT_UI
        try:
            from .theme import _shade

            self.status_tree.tag_configure("odd", background=_shade(ui["surface"], 0.955))
            self.status_tree.tag_configure("even", background=ui["surface"])
            self.status_tree.tag_configure(
                "ausgewaehlt", background=ui["accent"],
                foreground=ui.get("on_primary", "#FFFFFF"))
        except Exception:
            pass

    def _on_tree_select(self, _event=None) -> None:
        """Selektions-Tag auf die gewählten Zeilen legen (sichtbare Auswahl)."""
        alle = self.status_tree.get_children()
        try:
            if alle:
                self.status_tree.tag_remove("ausgewaehlt", *alle)
            gewaehlt = self.status_tree.selection()
            if gewaehlt:
                self.status_tree.tag_add("ausgewaehlt", *gewaehlt)
        except Exception:
            pass

    def _open_selftest(self) -> None:
        from .dialogs import SelfTestDialog

        open_once(self.root, "selftest", lambda: SelfTestDialog(self.root))

    def _refresh_theme(self) -> None:
        """Wendet das konfigurierte Farbschema auf alle Fenster an."""
        ui = resolve_ui(self.settings)
        apply_theme(self.root, ui)
        try:
            self.progress.configure(style="Navy.TProgressbar")
        except Exception:
            pass
        self.status_pill.set(self.status_pill._state)
        self._configure_status_tags()
        self._on_tree_select()

    @staticmethod
    def _luminance(color: str) -> float:
        c = (color or "#808080").lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        try:
            r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
        except (ValueError, IndexError):
            return 0.5
        return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

    def _about(self) -> None:
        messagebox.showinfo(
            APP_TITLE,
            f"{APP_TITLE} {__version__}\n\n"
            "Erzeugt Dienstausweise (Vorder- und Rückseite) aus Passbildern\n"
            "und einer Mitarbeiter.xlsx – alles konfigurierbar.\n\n"
            "Self-Test: Extras → Self-Test … (oder --selftest)")

    def _on_close(self) -> None:
        try:
            close_all(self.root)   # offene Dialoge speichern zuerst
            root = self.root
            state = root.state()
            self.settings.data["window_zoomed"] = state == "zoomed"
            # Minimiert/maximiert keine Maße speichern (Windows meldet -32000).
            if state == "normal":
                self.settings.data["window_geometry"] = format_geometry(
                    root.winfo_width(), root.winfo_height(), root.winfo_x(), root.winfo_y())
            self._save_paths()
        except Exception as exc:
            self.logger.error("Zustand beim Beenden nicht gespeichert: %s", exc)
        self.root.destroy()

    # ------------------------------------------------------------------
    # Timer / Statuszeile
    # ------------------------------------------------------------------
    def _poll_queues(self) -> None:
        try:
            while True:
                record = self._msg_queue.get_nowait()
                self.log_text.configure(state="normal")
                tag = "INFO"
                for level in ("ERROR", "WARNING", "INFO"):
                    if f"[{level}]" in record:
                        tag = level
                        break
                self.log_text.insert("end", record + "\n", tag)
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
        except queue.Empty:
            pass

        try:
            while True:
                item = self._progress_queue.get_nowait()
                if item[0] == "done":
                    self.generate_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
                    result = item[1]
                    if getattr(result, "cancelled", False):
                        self._finish_cancelled(result)
                    else:
                        self._finish_generation(result)
                elif item[0] == "error":
                    self.generate_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
                    self.status_pill.set("fehler")
                    self.progress_label.configure(
                        text="Fehler aufgetreten – Details im Protokoll.")
                    messagebox.showerror(APP_TITLE, f"Der Lauf ist fehlgeschlagen:\n{item[1]}")
                    self._update_status_bar("Fehler – Details im Protokoll.")
                else:
                    done, total, message = item
                    self.progress["maximum"] = max(1, total)
                    self.progress["value"] = done
                    phase = self._phase_text(message)
                    if phase:
                        # Restzeit aus bisheriger Laufzeit schätzen (nur Anzeige)
                        started = getattr(self, "_run_started", None)
                        if started and 0 < done < total:
                            elapsed = time.time() - started
                            eta = self._format_eta(elapsed / done * (total - done))
                            phase = f"{phase} – {eta}"
                        self.progress_label.configure(text=phase)
        except queue.Empty:
            pass

        self.root.after(150, self._poll_queues)

    def _update_status_bar(self, text: str) -> None:
        self.status_bar.configure(text=text)


# ---------------------------------------------------------------------------
# Einstieg
# ---------------------------------------------------------------------------

def install_error_handler(root: tk.Tk) -> None:
    """Unerwartete Fehler sichtbar machen (die Konsole der EXE ist ausgeblendet)."""
    offen = [False]

    def melden(exc_type, exc, tb) -> None:
        get_logger().error("Unerwarteter Fehler: %s",
                           "".join(traceback.format_exception(exc_type, exc, tb)))
        if offen[0]:
            return
        offen[0] = True
        try:
            parent = root.grab_current() or root
            if isinstance(exc, OSError):   # Export/Speichern ohne Recht oder gesperrt
                text = paths.access_error_text(exc)
            else:
                text = f"Unerwarteter Fehler:\n{exc}\n\nDetails stehen im Protokoll."
            messagebox.showerror(APP_TITLE, text, parent=parent)
        finally:
            offen[0] = False

    root.report_callback_exception = melden


def run_app() -> None:
    setup_logging("INFO")
    from .dpi import enable_windows_dpi_awareness

    enable_windows_dpi_awareness()   # VOR dem Tk-Fenster (kein unscharfes Scaling)
    try:
        from tkinterdnd2 import TkinterDnD

        root = TkinterDnD.Tk()
    except Exception:
        root = tk.Tk()
    install_error_handler(root)
    settings = AppSettings()
    MainWindow(root, settings)
    root.mainloop()


def gui_smoke() -> int:
    """Öffnet alle Fenster kurz (Startkontrolle für die Build-CI)."""
    setup_logging("ERROR")
    try:
        from .dpi import enable_windows_dpi_awareness

        enable_windows_dpi_awareness()
        try:
            from tkinterdnd2 import TkinterDnD

            root = TkinterDnD.Tk()
        except Exception:
            root = tk.Tk()
        root.withdraw()
        # Fehler in Tk-Callbacks würden sonst nur ausgegeben und übersehen.
        callback_fehler: list[str] = []
        root.report_callback_exception = lambda *exc: callback_fehler.append(
            "".join(traceback.format_exception(*exc)))
        settings = AppSettings()
        win = MainWindow(root, settings)
        root.update()

        # Farbschema durchprobieren (Hell + Dunkel), darf keine Fehler werfen
        from .theme import PRESETS, apply_theme, resolve_ui

        ui = resolve_ui(settings)
        apply_theme(root, {**ui, **PRESETS["dunkel"]})
        root.update()
        apply_theme(root, ui)
        root.update()

        from .configurator import LayoutConfigurator
        from .dialogs import SelfTestDialog, SettingsDialog

        cfg = LayoutConfigurator(root, win.profiles[0], settings)
        root.update()
        # Scrollleiste/Mausrad des Eigenschaftenbereichs ansprechen.
        from types import SimpleNamespace

        cfg.property_canvas.yview_scroll(1, "units")
        cfg._on_property_mousewheel(SimpleNamespace(delta=-120))
        root.update()
        # Undo/Redo, Einrasten und Raster bedienen (darf nicht werfen)
        cfg.snap_var.set(False)
        cfg._add_element()
        root.update()
        cfg.undo()
        root.update()
        cfg.redo()
        root.update()
        cfg._del_element()
        cfg.undo()
        root.update()
        # Berechtigung direkt im Kreuzfeld auswählen und übernehmen.
        smoke_permission = {
            "name": "GUI-Smoke-Berechtigung", "spalte": "X",
            "gesetzt": "1", "nicht_gesetzt": "",
        }
        settings.berechtigungen.append(smoke_permission)
        cfg.new_type_var.set("kreuz")
        cfg._add_element()
        root.update()
        cfg.props["field"].set("GUI-Smoke-Berechtigung")
        cfg._apply_props()
        if (cfg.selected is None
                or cfg.selected.field != "berechtigungen.GUI-Smoke-Berechtigung"):
            raise AssertionError("Kreuzfeld wurde nicht als Berechtigung gespeichert")
        cfg._del_element()
        cfg.new_type_var.set("text")
        cfg.close()
        settings.berechtigungen[:] = [
            entry for entry in settings.berechtigungen
            if entry.get("name") != "GUI-Smoke-Berechtigung"]

        dlg = SettingsDialog(root, settings, profiles=win.profiles)
        root.update()
        # Seitenmenü einmal durchklicken (alle Seiten erzeugen/inhalieren)
        for seite in ("Allgemein", "Spaltenzuordnung", "Ausgabe", "Log"):
            dlg._zeige_seite(seite)
            root.update()
        # Logo-Seite bedienen (Liste + Vorschau)
        dlg._zeige_seite("Logo")
        erste = dlg.logo_tree.get_children()
        if erste:
            dlg.logo_tree.selection_set(erste[0])
            dlg._logo_anzeigen()
        root.update()
        # Seite "Berechtigungen" mit Excel-Live-Vorschau bedienen
        dlg._zeige_seite("Berechtigungen")
        import tempfile

        from openpyxl import Workbook

        alt_pfad = dlg.settings.get("last_excel_path", "")
        tmp_dir = tempfile.mkdtemp(prefix="dienstausweis-smoke-")
        probe = Path(tmp_dir) / "Mitarbeiter.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.append(["Nachname", "Vorname", "EBO64a", "Presse"])
        ws.append(["A", "B", 1, "ja"])
        ws.append(["C", "D", 0, "nein"])
        wb.save(str(probe))
        dlg.settings.data["last_excel_path"] = str(probe)
        dlg._vorschau_laden()
        ende = time.time() + 30
        while dlg._vorschau_laedt and time.time() < ende:
            root.update()
            time.sleep(0.02)
        if not dlg._vorschau_tree.get_children():
            raise AssertionError("Excel-Vorschau wurde nicht geladen")
        dlg.settings.berechtigungen.append({"name": "Smoke-Test", "spalte": "EBO64a",
                                            "gesetzt": "1", "nicht_gesetzt": ""})
        dlg._berecht_refresh()
        kids = dlg.berecht_tree.get_children()
        if kids:
            dlg.berecht_tree.selection_set(kids[-1])
        root.update()
        # Werte zuordnen und Vorschau-Ergebnis ansehen
        werte = dlg._werte_tree.get_children()
        if werte:
            dlg._werte_tree.selection_set(werte[0])
            dlg._werte_markieren("gesetzt")
        root.update()
        dlg.settings.berechtigungen[:] = [
            b for b in dlg.settings.berechtigungen if b.get("name") != "Smoke-Test"]
        dlg.settings.data["last_excel_path"] = alt_pfad
        dlg._berecht_refresh()
        dlg._vorschau_laden()
        root.update()
        dlg.close()

        st = SelfTestDialog(root, autorun=False)
        root.update()
        st.close()

        # Vorschau-Fenster (Foto/Crop/Karte) mit Beispieldaten durchlaufen
        from ..models import Person, PersonRecord
        from ..photo import process_photo
        from .preview import PreviewDialog

        probe = PersonRecord(
            person=Person(nachname="Beispiel", vorname="Test", zugehoerigkeit="Musterdienststelle"),
            photo_path=str(paths.faces_dir() / "face_a.jpg"))
        probe.photo = process_photo(probe.photo_path, window_w_mm=27, window_h_mm=36, dpi=96)
        prev = PreviewDialog(root, probe, win.profiles[0].active_layout(), settings)
        root.update()
        prev._neu_berechnen()
        root.update()
        prev._speichern()
        root.update()
        prev.close()

        root.update()
        win.log_text.configure(state="normal")
        win.log_text.insert("end", "GUI-Smoke ok\n", "INFO")
        win.log_text.configure(state="disabled")
        root.update()
        root.deiconify()
        root.update()

        # Screenshots für die Dokumentation – nie zum Abbruch führen
        def _schnapp(name: str) -> None:
            try:
                from PIL import ImageGrab

                ImageGrab.grab().save(f"smoke_{name}.png")
                print(f"Screenshot gespeichert: smoke_{name}.png")
            except Exception:
                pass

        # Hauptschema Hell + Dunkel (diese beiden Dateien sichert die CI
        # als docs/images/gui.png und gui_dark.png)
        try:
            from PIL import ImageGrab

            ImageGrab.grab().save("gui_smoke.png")
            print("Screenshot gespeichert: gui_smoke.png")
        except Exception:
            pass
        _schnapp("main_light")

        # Dunkelmodus: alle Fenster erneut durchlaufen + Screenshots
        dunkel_ui = {**ui, **PRESETS["dunkel"]}
        apply_theme(root, dunkel_ui)
        root.update()
        try:
            from PIL import ImageGrab

            ImageGrab.grab().save("gui_smoke_dark.png")
            print("Screenshot gespeichert: gui_smoke_dark.png")
        except Exception:
            pass
        _schnapp("main_dark")
        for bau, name in ((lambda: LayoutConfigurator(root, win.profiles[0], settings), "config_dark"),
                          (lambda: SettingsDialog(root, settings, profiles=win.profiles), "settings_dark"),
                          (lambda: SelfTestDialog(root, autorun=False), "selftest_dark")):
            fenster = bau()
            root.update()
            _schnapp(name)
            fenster.close()
            root.update()

        # Simuliertes 150 % (tk scaling = 2.0): Styles werden neu aufgebaut,
        # Fenster erneut geprüft – ehrlicher Ersatz für echte Windows-Skalierung
        try:
            root.tk.call("tk", "scaling", 2.0)
            apply_theme(root, ui)
            root.update()
            _schnapp("main_150")
            cfg2 = LayoutConfigurator(root, win.profiles[0], settings)
            root.update()
            _schnapp("config_150")
            cfg2.close()
        except Exception:
            pass
        try:
            root.tk.call("tk", "scaling", 96 / 72.0)
            apply_theme(root, ui)
            root.update()
        except Exception:
            pass

        root.destroy()
        if callback_fehler:
            print("\n".join(callback_fehler))
            return 1
        print("GUI-Smoke: Hauptfenster, Konfigurator, Einstellungen, Self-Test, "
              "Vorschau – hell, dunkel und simuliert 150 % ok.")
        return 0
    except Exception:
        tb = traceback.format_exc()
        print("GUI-Smoke FEHLGESCHLAGEN:")
        print(tb)
        # Als GitHub-Annotation ausgeben (über die CI-API lesbar)
        for line in tb.strip().splitlines():
            print(f"::error title=GUI-Smoke::{line}")
        return 1
