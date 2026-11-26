"""Tests de l'extraction des compétences."""
import pandas as pd

from competences import competences_offre, extraire_competences


def test_detecte_competences():
    comp = competences_offre("Maîtrise de SQL, Python et Power BI. Anglais courant.")
    assert {"SQL", "Python", "Power BI", "Anglais"} <= set(comp)


def test_java_different_de_javascript():
    assert "Java" not in competences_offre("Développement JavaScript")
    assert "Java" in competences_offre("Développement Java / Spring")


def test_tableau_de_bord_nest_pas_le_logiciel_tableau():
    assert "Tableau" not in competences_offre("Création de tableau de bord")


def test_extraire_competences_parts():
    out = extraire_competences(pd.Series(["Python et SQL", "Python", None]))
    python = out.set_index("competence").loc["Python"]
    assert python["nb_offres"] == 2 and python["part_pct"] == 100.0
