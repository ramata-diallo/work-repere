"""Lexique multisectoriel expérimental (v1, 73 notions) : 22 compétences du dictionnaire des annonces + 51 expressions
métier repérées dans les descriptions réelles (fréquence par groupe de métiers comparée à la fréquence globale).

Usage limité : proposer des compétences à partir d'un CV. Le lexique ne réécrit pas les compétences des offres
(collection et pipeline inchangés) ; seules les 22 compétences de `competences.COMPETENCES`, détectées dans les annonces,
participent au score de matching. Méthode, mesures et limites : docs/matching.md.
"""
from __future__ import annotations

import re
import unicodedata

from competences import COMPETENCES, competences_offre

# Formes canoniques et variantes sur texte normalisé (minuscules, sans accents). Les mots seuls sont réservés à des
# activités explicites ou des outils identifiables (risque de faux positifs documenté).
REGLES = {
    "Comptabilité générale": "comptabilite generale",
    "Saisie comptable": "saisie (?:des? )?(?:ecritures? )?comptables?",
    "Rapprochement bancaire": "rapprochements? bancaires?",
    "Facturation": "facturation|etablir (?:des|les) factures",
    "Lettrage": "lettrage (?:des )?comptes|lettrage comptable",
    "TVA": "tva", "Sage": "sage (?:100|50|paie|comptabilite|x3)|logiciel sage",
    "Tableaux croisés dynamiques": "tableaux? croises? dynamiques?|tcd",
    "Contrôle de gestion": "controle de gestion", "Gestion budgétaire": "gestion budgetaire",
    "Gestion de la paie": "gestion (?:de la )?paie|bulletins? de (?:paie|salaire)|traitement de la paie",
    "Gestion du personnel": "(?:administration|gestion) du personnel",
    "Conduite d'entretien": "(?:conduire|mener|conduite) (?:d |des |les )?entretiens?",
    "Sourcing": "sourcing (?:de |des )?(?:candidats|profils)|sourcing rh",
    "Accueil du public": "accueil (?:physique|telephonique|du public|des usagers)|accueillir (?:les usagers|le public)",
    "Gestion de dossiers": "(?:instruction|gestion|suivi|traitement) (?:des |de )?dossiers",
    "Gestion documentaire": "gestion documentaire|archivage|classement des documents",
    "Rédaction de comptes rendus": "redaction (?:de |des )?comptes? rendus?",
    "Traitement du courrier": "(?:gestion|traitement) du courrier",
    "Soins infirmiers": "soins (?:infirmiers|techniques|adaptes)",
    "Soins d'hygiène": "soins (?:d )?hygiene|aide a la toilette",
    "Prélèvements sanguins": "prelevements? sanguins?|prises? de sang",
    "Surveillance clinique": "surveillance clinique|surveillance des constantes",
    "Administration des médicaments": "administration (?:des |de )?(?:medicaments|traitements)",
    "Hygiène alimentaire": "haccp|hygiene alimentaire|securite alimentaire",
    "Préparation culinaire": "preparations? culinaires?|(?:preparation|confection) (?:des|de) (?:plats|repas)"
                             "|preparer (?:des|les) repas",
    "Cuisson": "cuisson|cuire (?:les|des) aliments",
    "Dressage de plats": "dressage (?:des|de) (?:assiettes|plats)",
    "Gestion des stocks": "gestion (?:des |de )?stocks?|gerer (?:les |des )?stocks",
    "Mise en rayon": "mise en rayons?|approvisionnement des rayons",
    "Encaissement": "encaissements?|tenue de caisse",
    "Prospection": "prospection (?:commerciale|telephonique|de clients)",
    "Vente conseil": "conseil (?:aux |a la )?(?:clients|clientele)|conseiller (?:les|des) clients",
    "Évaluation des acquis": "evaluation des acquis|evaluer les acquis",
    "Conception pédagogique": "(?:conception|creation|elaboration) (?:de |des )?(?:supports|sequences|outils) "
                              "pedagogiques",
    "Animation de formation": "animation (?:de |des )?formations?|animer (?:des |une )?formations?",
    "Gestion de classe": "gestion de classe",
    "Conduite poids lourd": "conduite (?:de |des )?(?:poids lourds?|camions?|vehicules? lourds?)|permis (?:ce|c|ec)",
    "Manutention": "manutention|chargement et dechargement",
    "Préparation de commandes": "preparation (?:de |des )?commandes",
    "Maintenance préventive": "maintenance preventive",
    "Maintenance corrective": "maintenance (?:corrective|curative)",
    "Lecture de plans": "lecture (?:de |des )?plans?|lire (?:des |les )?plans",
    "Câblage": "cablage|raccordement electrique",
    "Soudage": "soudure|soudage", "Usinage": "usinage",
    "Diagnostic de panne": "diagnostiquer (?:les |des )?pannes|diagnostic (?:de |des )?pannes?",
    "Analyse de données": "analyse (?:de |des )?donnees|data analysis",
    "Visualisation de données": "data visualisation|data visualization|visualisation (?:de |des )?donnees",
    "Modélisation de données": "modelisation (?:de |des )?donnees",
    "Rigueur": "rigueur|rigoureu(?:x|se)",
}
RX = {k: re.compile(r"\b(?:" + v + r")\b") for k, v in REGLES.items()}
GENERIQUES = {"Autonomie", "Communication", "Travail en équipe", "Rigueur"}
CATALOGUE = sorted(set(COMPETENCES) | set(REGLES))
VERSION = f"lexique expérimental v1 ({len(CATALOGUE)} notions)"


def norm(texte: str) -> str:
    s = unicodedata.normalize("NFKD", texte.lower())
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in s if not unicodedata.combining(c))))


def extraire(texte: str) -> set[str]:
    """Notions repérées. Règles de contexte : « Tableau » seulement comme logiciel (« tableau de service » exclu) ;
    « Autonomie » exclue dans « autonomie des patients / des personnes »."""
    if not texte:
        return set()
    t = norm(texte)
    r = set(competences_offre(texte)) - {"Autonomie", "Tableau"}
    if re.search(r"\b(?:tableau (?:software|desktop|server|prep)|logiciel tableau)\b", t):
        r.add("Tableau")
    if re.search(r"\bautonom(?:e|es|ie)\b(?! (?:des|du|de |dans la vie|fonctionnelle|financiere))", t):
        r.add("Autonomie")
    return r | {k for k, rx in RX.items() if rx.search(t)}
