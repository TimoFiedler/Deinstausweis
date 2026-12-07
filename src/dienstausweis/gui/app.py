"""Hauptfenster: Profil wählen -> Pfade wählen -> Generieren.

Enthält außerdem Statusübersicht, Log-Ansicht, Self-Test-Schaltfläche
und den Zugang zum Layout-Konfigurator und zu den Einstellungen.
"""

from __future__ import annotations

import queue
import threading
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import tkinter as tk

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
from .common import DND_AVAILABLE, enable_dnd
from .theme import apply_theme, resolve_ui

APP_TITLE = "Dienstausweis-Generator"


class MainWindow:
    """Das Hauptfenster der Anwendung."""

    def __init__(self, root: tk.Tk, settings: AppSettings):
        self.root = root
        self.settings = settings
        self.logger = get_logger()
        self.profiles = ensure_default_profiles()
        self.last_result = None
        self._worker: threading.Thread | None = None
        self._msg_queue: "queue.Queue[str]" = queue.Queue()
        self._progress_queue: "queue.Queue[tuple]" = queue.Queue()

        root.title(f"{APP_TITLE} {__version__}")
        root.geometry("980x720")
        root.minsize(860, 620)

        self._build_ui()
        self._restore_paths()
        self._refresh_profile_list()
        self._refresh_theme()
        self._poll_queues()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        add_gui_handler(QueueLogHandler(self._msg_queue))
        self.logger.info("Oberfläche gestartet.")

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        pad = {"padx": 6, "pady": 3}

        # --- Menüleiste --------------------------------------------------
        menubar = tk.Menu(self.root)
        menu_file = tk.Menu(menubar, tearoff=0)
        menu_file.add_command(label="Profil importieren …", command=self._import_profile)
        menu_file.add_command(label="Profil exportieren …", command=self._export_profile)
        menu_file.add_separator()
        menu_file.add_command(label="Beenden", command=self._on_close)
        menubar.add_cascade(label="Datei", menu=menu_file)

        menu_edit = tk.Menu(menubar, tearoff=0)
        menu_edit.add_command(label="Layout-Konfigurator …", command=self._open_configurator)
        menu_edit.add_command(label="Einstellungen …", command=self._open_settings)
        menu_edit.add_command(label="Self-Test …", command=self._open_selftest)
        menubar.add_cascade(label="Bearbeiten", menu=menu_edit)

        menu_tools = tk.Menu(menubar, tearoff=0)
        menu_tools.add_command(label="Status-CSV exportieren …", command=self._export_status_csv)
        menu_tools.add_command(label="Protokoll exportieren …", command=self._export_log)
        menubar.add_cascade(label="Extras", menu=menu_tools)

        menu_help = tk.Menu(menubar, tearoff=0)
        menu_help.add_command(label="Über …", command=self._about)
        menubar.add_cascade(label="Hilfe", menu=menu_help)
        self.root.configure(menu=menubar)

        # --- Profil-Zeile ------------------------------------------------
        top = ttk.Frame(self.root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Profil:", width=8).pack(side="left")
        self.profile_combo = ttk.Combobox(top, state="readonly", width=28)
        self.profile_combo.pack(side="left")
        self.profile_combo.bind("<<ComboboxSelected>>", lambda e: self._on_profile_selected())
        for label, cmd in (
            ("Neu", self._new_profile),
            ("Duplizieren", self._duplicate_profile),
            ("Löschen", self._delete_profile),
            ("Importieren", self._import_profile),
            ("Exportieren", self._export_profile),
        ):
            ttk.Button(top, text=label, command=cmd).pack(side="left", padx=2)

        lay = ttk.Frame(self.root)
        lay.pack(fill="x", **pad)
        ttk.Label(lay, text="Layout:", width=8).pack(side="left")
        self.layout_combo = ttk.Combobox(lay, state="readonly", width=28)
        self.layout_combo.pack(side="left")
        self.layout_combo.bind("<<ComboboxSelected>>", lambda e: self._on_layout_selected())
        ttk.Button(lay, text="Layout-Konfigurator …",
                   command=self._open_configurator).pack(side="left", padx=6)
        ttk.Label(lay, text="Rückseite:").pack(side="left", padx=(18, 2))
        self.back_format_combo = ttk.Combobox(
            lay, state="readonly", width=14,
            values=["auto", "flex", "laenderbahn"])
        self.back_format_combo.pack(side="left")
        self.back_format_combo.bind("<<ComboboxSelected>>", lambda e: self._on_back_format())

        # --- Eingabe-Zeilen ---------------------------------------------
        paths_frame = ttk.LabelFrame(self.root, text="Eingabe (Ordner und Dateien hierher ziehen)")
        paths_frame.pack(fill="x", **pad)

        self.input_entry = self._path_row(
            paths_frame, "1  Foto-Ordner:", self._browse_input,
            lambda p: self._set_path(self.input_var, p))
        self.excel_entry = self._path_row(
            paths_frame, "2  Mitarbeiter.xlsx:", self._browse_excel,
            lambda p: self._set_path(self.excel_var, p))
        self.out_entry = self._path_row(
            paths_frame, "3  Ausgabe-Ordner:", self._browse_output,
            lambda p: self._set_path(self.out_var, p))

        dnd_note = "" if DND_AVAILABLE else "   (Drag & Drop nicht verfügbar – bitte „Durchsuchen“ nutzen)"
        ttk.Label(paths_frame, text=dnd_note, foreground="#888888").pack(anchor="w", padx=6, pady=(0, 4))

        # --- Aktionen ---------------------------------------------------
        action = ttk.Frame(self.root)
        action.pack(fill="x", **pad)
        self.generate_btn = ttk.Button(action, text="GENERIEREN", command=self._generate,
                                       style="Accent.TButton")
        self.generate_btn.pack(side="left", padx=4)
        self.progress = ttk.Progressbar(action, length=320, mode="determinate")
        self.progress.pack(side="left", padx=8)
        self.progress_label = ttk.Label(action, text="Bereit.")
        self.progress_label.pack(side="left")

        ttk.Button(action, text="Einstellungen …",
                   command=self._open_settings).pack(side="right", padx=3)
        ttk.Button(action, text="Self-Test …",
                   command=self._open_selftest).pack(side="right", padx=3)

        # --- Reiter: Status / Protokoll ---------------------------------
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, **pad)

        status_frame = ttk.Frame(notebook)
        notebook.add(status_frame, text="  Statusübersicht  ")
        self.status_tree = ttk.Treeview(status_frame, columns=CSV_HEADER, show="headings")
        for col in CSV_HEADER:
            self.status_tree.heading(col, text=col)
            width = 150 if col in ("Bemerkung", "Zugehoerigkeit") else 110
            self.status_tree.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(status_frame, orient="vertical", command=self.status_tree.yview)
        self.status_tree.configure(yscrollcommand=scroll.set)
        self.status_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="left", fill="y")
        btns = ttk.Frame(status_frame)
        btns.pack(side="left", fill="y", padx=6)
        ttk.Button(btns, text="CSV exportieren …",
                   command=self._export_status_csv).pack(anchor="n", pady=2)

        log_frame = ttk.Frame(notebook)
        notebook.add(log_frame, text="  Protokoll  ")
        self.log_text = tk.Text(log_frame, height=14, state="disabled",
                                font=("Consolas", 9), wrap="none")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.tag_configure("ERROR", foreground="#b00000")
        self.log_text.tag_configure("WARNING", foreground="#b06000")
        self.log_text.tag_configure("INFO", foreground="#000000")
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="left", fill="y")
        log_btns = ttk.Frame(log_frame)
        log_btns.pack(side="left", fill="y", padx=6)
        ttk.Button(log_btns, text="Protokoll exportieren …",
                   command=self._export_log).pack(anchor="n", pady=2)

        # --- Statusleiste ------------------------------------------------
        status_bar = ttk.Label(self.root, anchor="w", relief="sunken")
        status_bar.pack(fill="x", side="bottom")
        self.status_bar = status_bar

    def _path_row(self, parent, label: str, browse_cmd, drop_cb) -> ttk.Entry:
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=4, pady=2)
        ttk.Label(row, text=label, width=20).pack(side="left")
        var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=var)
        entry.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(row, text="Durchsuchen …", command=browse_cmd).pack(side="left")
        enable_dnd(entry, lambda paths_: drop_cb(paths_[0]))
        # Variablen referenzieren
        if "Foto" in label:
            self.input_var = var
        elif "Mitarbeiter" in label:
            self.excel_var = var
        else:
            self.out_var = var
        return entry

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
        self.back_format_combo.set(active.back_format)
        self._update_status_bar(f"Profil '{profile.name}' ausgewählt.")

    def _on_layout_selected(self) -> None:
        profile = self._current_profile()
        if not profile:
            return
        index = self.layout_combo.current()
        if 0 <= index < len(profile.layouts):
            profile.active_layout_id = profile.layouts[index].id
            self.back_format_combo.set(profile.layouts[index].back_format)
            save_profile(profile)

    def _on_back_format(self) -> None:
        profile = self._current_profile()
        if profile:
            profile.active_layout().back_format = self.back_format_combo.get()
            save_profile(profile)

    def _ask_name(self, title: str, initial: str = "") -> str | None:
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.geometry("320x120")
        ttk.Label(dialog, text="Name:").pack(padx=10, pady=(12, 2), anchor="w")
        var = tk.StringVar(value=initial)
        entry = ttk.Entry(dialog, textvariable=var, width=32)
        entry.pack(padx=10, pady=2)
        result: dict = {"value": None}

        def ok():
            value = var.get().strip()
            if value:
                result["value"] = value
                dialog.destroy()

        ttk.Button(dialog, text="OK", command=ok).pack(pady=8)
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
            messagebox.showinfo(APP_TITLE, "Das letzte Profil kann nicht gelöscht werden.")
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
            self.logger.info("Profil '%s' exportiert nach %s.", profile.name, path)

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
    # Generieren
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
        self.progress["value"] = 0
        self._update_status_bar(f"Verarbeite mit Profil '{profile.name}', Layout '{layout.name}' …")
        self.logger.info("Oberfläche: Lauf gestartet (Profil '%s', Layout '%s').",
                         profile.name, layout.name)

        def progress(done: int, total: int, message: str) -> None:
            self._progress_queue.put((done, total, message))

        def work() -> None:
            try:
                result = run_generation(
                    self.settings, profile, layout, input_dir, excel_path, out_dir,
                    logger=self.logger, progress_cb=progress)
                self._progress_queue.put(("done", result, ""))
            except Exception as exc:  # pragma: no cover - Sicherheitsnetz
                self.logger.error("Lauf fehlgeschlagen: %s", exc)
                self.logger.debug("%s", traceback.format_exc())
                self._progress_queue.put(("error", str(exc), ""))

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def _finish_generation(self, result) -> None:
        self.last_result = result
        rows = build_status_rows(result)
        for item in self.status_tree.get_children():
            self.status_tree.delete(item)
        for row in rows:
            self.status_tree.insert("", "end", values=row)

        summary = (f"Fertig: {len(result.records)} Karten – "
                   f"{result.ok_count} ok, {result.pruefen_count} prüfen, "
                   f"{result.missing_count} ohne Foto, "
                   f"{len(result.orphans)} Fotos ohne Eintrag.")
        self._update_status_bar(summary)
        self.progress["value"] = 100
        self.progress_label.configure(text=summary)

        if result.errors:
            messagebox.showerror(
                APP_TITLE,
                "Der Lauf ist mit Fehlern beendet:\n\n" + "\n".join(result.errors[:8]))
        else:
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
            self.logger.info("Status-CSV exportiert: %s", path)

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
            self.logger.info("Protokoll exportiert: %s", path)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Export fehlgeschlagen:\n{exc}")

    def _open_settings(self) -> None:
        from .dialogs import SettingsDialog

        SettingsDialog(self.root, self.settings, on_theme_change=self._refresh_theme)

    def _refresh_theme(self) -> None:
        """Wendet das konfigurierte Farbschema auf alle Fenster an."""
        ui = resolve_ui(self.settings)
        apply_theme(self.root, ui)
        # Log-Farben je nach Helligkeit nachziehen
        luminance = self._luminance(ui.get("background", "#f0f0f0"))
        dark = luminance < 0.5
        self.log_text.tag_configure("ERROR", foreground="#ff7b72" if dark else "#b00000")
        self.log_text.tag_configure("WARNING", foreground="#e8b34b" if dark else "#b06000")
        self.log_text.tag_configure("INFO", foreground=ui.get("text", "#000000"))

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
            "Self-Test: Bearbeiten → Self-Test … (oder --selftest)")

    def _on_close(self) -> None:
        try:
            self._save_paths()
            self.settings.save()
        except Exception:
            pass
        self.root.destroy()

    def _open_selftest(self) -> None:
        from .dialogs import SelfTestDialog

        SelfTestDialog(self.root)

    def _open_configurator(self) -> None:
        from .configurator import LayoutConfigurator

        profile = self._current_profile()
        if not profile:
            return
        LayoutConfigurator(self.root, profile, self.settings,
                           on_saved=self._on_profile_selected)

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
                    self._finish_generation(item[1])
                elif item[0] == "error":
                    self.generate_btn.configure(state="normal")
                    messagebox.showerror(APP_TITLE, f"Der Lauf ist fehlgeschlagen:\n{item[1]}")
                    self._update_status_bar("Fehler – Details im Protokoll.")
                else:
                    done, total, message = item
                    self.progress["maximum"] = max(1, total)
                    self.progress["value"] = done
                    self.progress_label.configure(text=message)
        except queue.Empty:
            pass

        self.root.after(150, self._poll_queues)

    def _update_status_bar(self, text: str) -> None:
        self.status_bar.configure(text=text)


# ---------------------------------------------------------------------------
# Einstieg
# ---------------------------------------------------------------------------

def run_app() -> None:
    setup_logging("INFO")
    try:
        from tkinterdnd2 import TkinterDnD

        root = TkinterDnD.Tk()
    except Exception:
        root = tk.Tk()
    settings = AppSettings()
    MainWindow(root, settings)
    root.mainloop()


def gui_smoke() -> int:
    """Öffnet alle Fenster kurz (Startkontrolle für die Build-CI)."""
    setup_logging("ERROR")
    try:
        try:
            from tkinterdnd2 import TkinterDnD

            root = TkinterDnD.Tk()
        except Exception:
            root = tk.Tk()
        root.withdraw()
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
        cfg.close()

        dlg = SettingsDialog(root, settings)
        root.update()
        dlg.close()

        st = SelfTestDialog(root, autorun=False)
        root.update()
        st.close()

        root.update()
        win.log_text.configure(state="normal")
        win.log_text.insert("end", "GUI-Smoke ok\n")
        win.log_text.configure(state="disabled")
        root.update()
        root.deiconify()
        root.update()

        # Screenshot (Windows/macOS) für die Dokumentation
        try:
            import sys as _sys

            if _sys.platform.startswith(("win", "darwin")):
                from PIL import ImageGrab

                ImageGrab.grab().save("gui_smoke.png")
                print("Screenshot gespeichert: gui_smoke.png")
        except Exception:
            pass

        root.destroy()
        print("GUI-Smoke: Hauptfenster, Konfigurator, Einstellungen, Self-Test-Dialog ok.")
        return 0
    except Exception:
        print("GUI-Smoke FEHLGESCHLAGEN:")
        traceback.print_exc()
        return 1
