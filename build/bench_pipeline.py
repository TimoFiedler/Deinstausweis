#!/usr/bin/env python3
"""Benchmark: Foto-Pipeline seriell vs. parallel (Block D, Performance).

Erzeugt N erfundene Testpersonen mit Foto (aufbereitete Beispieldaten aus
assets/faces) und misst die Laufzeit von run_generation mit max_workers=1
(= Vorher, seriell) gegen den automatischen Parallelbetrieb (= Nachher).

Aufruf (aus dem Repo-Wurzelverzeichnis):
    PYTHONPATH=src python build/bench_pipeline.py --photos 200
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from PIL import Image  # noqa: E402

from dienstausweis import paths  # noqa: E402
from dienstausweis.pipeline import run_generation  # noqa: E402
from dienstausweis.profiles_io import create_default_profile  # noqa: E402
from dienstausweis.settings import AppSettings  # noqa: E402


def build_dataset(workdir: Path, n: int) -> tuple[Path, Path]:
    """Erzeugt n erfundene Personen mit Fotos und passender Excel-Datei."""
    from openpyxl import Workbook

    input_dir = workdir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    quellen = [paths.faces_dir() / "face_a.jpg", paths.faces_dir() / "face_b.jpg"]

    wb = Workbook()
    ws = wb.active
    ws.title = "Mitarbeiter"
    ws.append(["Nachname", "Vorname", "Personalnummer", "Geburtsdatum",
               "Zugehörigkeit", "Tätigkeit", "Eintritt"])
    for i in range(1, n + 1):
        ws.append([f"Beispiel{i:03d}", "Test", f"{i:06d}", "01.01.1990",
                   "Musterdienststelle", "Beispieltätigkeit", "01.01.2020"])
        quelle = quellen[i % 2]
        with Image.open(quelle) as img:
            # Leichte Variation der Größe, damit die Messung realistisch bleibt
            faktor = 1.0 + (i % 5) * 0.15
            img = img.resize((int(img.width * faktor), int(img.height * faktor)),
                             Image.Resampling.LANCZOS)
            img.save(input_dir / f"BEISPIEL{i:03d} TEST.jpg", quality=88)
    excel_path = workdir / "Mitarbeiter.xlsx"
    wb.save(excel_path)
    return input_dir, excel_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Pipeline-Benchmark")
    parser.add_argument("--photos", type=int, default=200)
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args()

    workdir = paths.data_dir() / "bench"
    input_dir, excel_path = build_dataset(workdir, args.photos)
    profile = create_default_profile("Benchmark")
    settings = AppSettings(path=workdir / "bench_settings.json")
    settings.output["dpi"] = args.dpi

    zeiten: dict[str, float] = {}
    for name, workers in (("seriell (Vorher)", 1), ("parallel (Nachher)", None)):
        out = workdir / "out"
        for f in out.glob("*.pdf"):
            f.unlink()
        start = time.perf_counter()
        ergebnis = run_generation(
            settings, profile, profile.active_layout(),
            input_dir, excel_path, out, max_workers=workers,
        )
        dauer = time.perf_counter() - start
        zeiten[name] = dauer
        print(f"{name:22s}: {dauer:6.2f} s für {len(ergebnis.records)} Personen "
              f"({dauer / max(1, len(ergebnis.records)) * 1000:.0f} ms/Person)")

    faktor = zeiten["seriell (Vorher)"] / max(0.01, zeiten["parallel (Nachher)"])
    import os

    print(f"\nBeschleunigung: {faktor:.2f}× (System: {os.cpu_count()} Kerne)")
    print("Hinweis: cv2 parallelisiert die Gesichtserkennung intern bereits über "
          "mehrere Kerne; auf Systemen mit wenigen Kernen ist der Pool-Gewinn daher "
          "klein. Auf 8-Kern-PCs rechnen mehrere Fotos gleichzeitig und der "
          "Gewinn wächst deutlich.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
