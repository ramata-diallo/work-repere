"""Bonus : extraction des compétences dans les descriptions de postes.

Méthode volontairement simple et explicable à l'oral :
un dictionnaire de compétences + recherche par expression régulière.
Complète la liste COMPETENCES selon les métiers de ton dataset.
"""
import re

import pandas as pd

COMPETENCES = {
    # Data / tech
    "Python": r"\bpython\b", "SQL": r"\bsql\b", "Excel": r"\bexcel\b",
    "Power BI": r"\bpower\s?bi\b", "Tableau": r"tableau software|\btableau\b(?! de bord)",
    "Java": r"\bjava\b(?!script)", "JavaScript": r"\bjavascript\b|\bjs\b", "React": r"\breact\b",
    "Cloud (AWS/Azure/GCP)": r"\baws\b|\bazure\b|\bgcp\b|google cloud",
    "Docker": r"\bdocker\b", "Git": r"\bgit(hub|lab)?\b", "Machine learning": r"machine learning|apprentissage automatique",
    "Spark": r"\bspark\b", "MongoDB": r"\bmongo(db)?\b",
    # Transverses
    "Anglais": r"\banglais\b|\benglish\b", "Gestion de projet": r"gestion de projets?|project management",
    "Communication": r"\bcommunication\b", "Travail en équipe": r"travail en équipe|esprit d'équipe|teamwork",
    "Autonomie": r"\bautonom", "Relation client": r"relation client|service client",
    "Marketing digital": r"marketing digital|webmarketing|\bseo\b|\bsea\b",
    "Permis B": r"permis b\b",
}
_PATTERNS = {k: re.compile(v, re.I) for k, v in COMPETENCES.items()}


def competences_offre(texte) -> list[str]:
    if pd.isna(texte):
        return []
    return [nom for nom, pat in _PATTERNS.items() if pat.search(str(texte))]


def extraire_competences(descriptions: pd.Series) -> pd.DataFrame:
    """Retourne le nombre et la part d'offres citant chaque compétence."""
    return compter_competences(descriptions.map(competences_offre), int(descriptions.notna().sum()))


def compter_competences(listes: pd.Series, total: int) -> pd.DataFrame:
    """Agrège les compétences déjà extraites sur les offres avec description."""
    counts = listes.explode().dropna().value_counts()
    return (counts.rename_axis("competence").reset_index(name="nb_offres")
            .assign(part_pct=lambda d: (d["nb_offres"] / total * 100).round(1)))
