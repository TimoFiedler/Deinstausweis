"""Tests für die tolerant Foto-Zuordnung (matching.py)."""

from __future__ import annotations

from dienstausweis.matching import best_match, norm_text, person_variants, score_match
from dienstausweis.models import Person


def _p(nach, vor) -> Person:
    return Person(nachname=nach, vorname=vor)


class TestNormText:
    def test_umlaute_und_ss(self):
        assert norm_text("Müller") == "mueller"
        assert norm_text("Weiß") == "weiss"
        assert norm_text("Özil") == "oezil"
        assert norm_text("Grün") == "gruen"

    def test_sonderzeichen_und_leerzeichen(self):
        assert norm_text(" Müller-Anna ") == "muelleranna"
        assert norm_text("Müller_Anna") == "muelleranna"

    def test_leer(self):
        assert norm_text("") == ""
        assert norm_text(None) == ""


class TestScoreMatch:
    def test_exakt_nachname_vorname(self):
        assert score_match("Müller_Anna.jpg", _p("Müller", "Anna")) == 1.0

    def test_umlaute_transliteriert(self):
        assert score_match("mueller-anna.png", _p("Müller", "Anna")) == 1.0
        assert score_match("weiss_lars.jpg", _p("Weiß", "Lars")) == 1.0

    def test_gross_klein(self):
        assert score_match("ANNA MÜLLER.webp", _p("Müller", "Anna")) == 1.0

    def test_reiner_nachname(self):
        score = score_match("Müller.jpg", _p("Müller", "Anna"))
        assert 0.9 <= score < 1.0

    def test_doppelname(self):
        p = _p("Müller-Lüdenscheidt", "Anna")
        assert score_match("Müller-Lüdenscheidt_Anna.jpg", p) == 1.0
        assert score_match("mueller-luedenscheidt anna.jpg", p) == 1.0

    def test_unbekannt(self):
        assert score_match("irgendwas.jpg", _p("Müller", "Anna")) < 0.5

    def test_dateiendung_wird_ignoriert(self):
        assert score_match("Müller_Anna.tar.gz", _p("Müller", "Anna")) >= 0.9


class TestBestMatch:
    def test_eindeutig(self):
        persons = [_p("Müller", "Anna"), _p("Schmidt", "Tobias")]
        person, score = best_match("Schmidt_Tobias.jpg", persons)
        assert person is not None and person.nachname == "Schmidt"
        assert score >= 0.9

    def test_unter_schwelle(self):
        persons = [_p("Müller", "Anna")]
        person, score = best_match("Unbekannt_Testperson.jpg", persons, threshold=0.62)
        assert person is None

    def test_gleiche_namen_unterscheiden_vorname(self):
        persons = [_p("Meyer", "Julia"), _p("Meyer", "Jan")]
        person, _ = best_match("Meyer_Jan.jpg", persons)
        assert person is not None and person.vorname == "Jan"

    def test_variants(self):
        variants = person_variants(_p("Müller", "Anna"))
        assert "muelleranna" in variants and "annamueller" in variants

    def test_leerer_dateiname(self):
        person, score = best_match("", [_p("Müller", "Anna")])
        assert person is None and score == 0.0
