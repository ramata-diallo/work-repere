"""Lecture d'un CV avec le référentiel V7 (même normalisation et même extraction que les offres).

Rien n'est conservé ni transmis : le texte reste en mémoire le temps de l'analyse. Les lignes de coordonnées, d'âge
et de dates seules sont écartées avant l'extraction (`cv.decouper`). Les compétences sont des propositions :
le candidat les valide ou les retire avant le calcul.
"""
from __future__ import annotations

import re

import cv
from v7.normalisation import formes

ORDRE_TYPES = {"technologie_outil": 0, "savoir": 1, "savoir_faire": 2, "certification": 3, "langue": 4, "savoir_etre": 5}


def metiers_proposes(rubriques: dict, appellations: dict, libelles_rome: dict) -> list[dict]:
    """Début de ligne d'en-tête ou de profil identique à une appellation ROME (« Data engineer junior, … » →
    « data engineer »). Une forme rattachée à plusieurs fiches reste proposée avec toutes ses fiches."""
    sortie = []
    for ligne in rubriques.get("entete", []) + rubriques.get("profil", []):
        for morceau in re.split(r",|\s+[|·–-]\s+|\s+/\s+", ligne):
            f = formes(morceau)
            for n in range(len(f), 0, -1):
                codes = appellations.get(f[:n])
                if codes:
                    for c in sorted(codes):
                        if all(m["code_rome"] != c for m in sortie):
                            sortie.append({"libelle": libelles_rome.get(c, morceau.strip()), "code_rome": c,
                                           "appellation_rome": libelles_rome.get(c, c)})
                    break
    return sortie[:3]


def analyser(texte: str, ctx, libelles_rome: dict | None = None) -> dict:
    rubriques = cv.decouper(texte)
    # Extraction ligne par ligne ; la preuve renvoyée est le seul terme reconnu (`segment`), jamais le texte qui
    # l'entoure : un nom écrit sur la même ligne qu'une compétence ne peut donc pas ressortir.
    occurrences = {}
    for ligne in (l for ls in rubriques.values() for l in ls):
        for sid, oc in ctx.extracteur.competences(ligne).items():
            occurrences.setdefault(sid, oc)
    competences = []
    for sid, oc in occurrences.items():
        ligne = ctx.referentiel_lignes.get(sid, {})
        competences.append({"skill_id": sid, "libelle": ctx.libelles.get(sid, sid), "type": ligne.get("skill_type"),
                            "categorie": ligne.get("category"), "preuve": oc.segment or oc.alias,
                            "contexte": "formation" if oc.formation else "cité"})
    competences.sort(key=lambda c: (ORDRE_TYPES.get(c["type"], 9), c["libelle"]))
    return {"metiers_proposes": metiers_proposes(rubriques, ctx.appellations, libelles_rome or {}),
            "competences": competences,
            # Lignes libres du CV : comptées, jamais renvoyées (un nom ou une adresse peut s'y trouver).
            "lignes_formations": len(rubriques.get("formations", [])),
            "lignes_experiences": len(rubriques.get("experiences", []))}
