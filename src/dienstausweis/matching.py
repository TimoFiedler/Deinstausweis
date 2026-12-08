"""Zuordnung von Foto-Dateinamen zu Personen aus der Mitarbeiter.xlsx.

Tolerant gegenüber Groß-/Kleinschreibung, Umlauten (ae/ä), ß/ss sowie
Trennzeichen (Unterstrich, Leerzeichen, Bindestrich, Punkt).
Beispiele: "Müller_Anna.jpg", "mueller anna.png", "ANNA-MÜLLER.webp".
"""

from __future__ import annotations

import re
import unicodedata

from .models import Person

_SPLIT_RE = re.compile(r"[_\-\s.]+")


def norm_text(value: str) -> str:
    """Klein, Umlaute/ß transliteriert, nur a-z0-9."""
    s = str(value or "").strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", s)


def _tokens(value: str) -> list[str]:
    return [t for t in (norm_text(x) for x in _SPLIT_RE.split(str(value or ""))) if t]


def person_variants(person: Person) -> list[str]:
    """Mögliche Schreibweisen des Personennamens (normalisiert, ohne Trenner)."""
    n, v = norm_text(person.nachname), norm_text(person.vorname)
    variants = {n + v, v + n, n, v}
    return [x for x in variants if x]


def score_match(filename: str, person: Person) -> float:
    """Score 0..1: Wie gut passt der Dateiname zur Person?"""
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", str(filename or ""))
    file_norm = norm_text(stem)
    file_tokens = set(_tokens(stem))
    if not file_norm:
        return 0.0

    best = 0.0
    n, v = norm_text(person.nachname), norm_text(person.vorname)
    name_tokens = {t for t in (n, v) if t}

    for variant in person_variants(person):
        if not variant:
            continue
        if file_norm == variant:
            if n and v and variant in (n + v, v + n):
                best = max(best, 1.0)      # Vor- und Nachname vorhanden
            else:
                # Nur ein Namensteil im Dateinamen – bei zweiteiligen Namen
                # etwas unsicherer (z. B. "Müller.jpg" bei "Müller Anna").
                best = max(best, 1.0 if len(name_tokens) <= 1 else 0.95)
        elif variant in file_norm or file_norm in variant:
            # Teil-Übereinstimmung: nie als „sicher" werten (Deckel 0.95)
            partial = 0.8 * len(variant) / max(len(file_norm), 1) + 0.2
            best = max(best, min(0.95, partial))

    # Token-Sicht: Nachname und Vorname als eigene Teile
    if name_tokens and name_tokens <= file_tokens:
        best = max(best, 1.0 if len(name_tokens) == 2 else 0.75)
    elif name_tokens and file_tokens:
        overlap = len(name_tokens & file_tokens) / len(name_tokens)
        best = max(best, 0.7 * overlap)

    return min(1.0, best)


def best_match(
    filename: str, persons: list[Person], threshold: float = 0.62
) -> tuple[Person | None, float]:
    """Beste Person für einen Dateinamen (oder (None, score))."""
    best_person: Person | None = None
    best_score = 0.0
    for person in persons:
        s = score_match(filename, person)
        if s > best_score:
            best_person, best_score = person, s
    if best_score < threshold:
        return None, best_score
    return best_person, best_score
