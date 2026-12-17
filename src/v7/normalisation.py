"""Normalisation linguistique commune aux offres, aux CV et aux libellés du référentiel.

Étapes (toujours les mêmes des deux côtés, d'où la symétrie offre / CV) :
1. termes techniques dont la ponctuation compte réécrits avant tout (C++, C#, .NET, Node.js, Power BI…) ;
2. accents retirés, apostrophes et traits d'union traités comme des séparateurs ;
3. découpage en jetons alphanumériques ; la casse d'origine est conservée à part (acronymes) ;
4. mots vides retirés (« gestion de la paie » = « gestion paie ») ;
5. forme commune du mot : pluriel et féminin réguliers ramenés à une même forme (`matching.forme_commune`, règles
   prudentes : rien sous 5 lettres, pas de troncature de préfixe).

Ce n'est ni de la synonymie (les synonymes sont des alias déclarés du référentiel) ni de la compréhension sémantique.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from matching import forme_commune

VERSION = "normalisation-v7.2"

# Réécritures (insensibles à la casse) appliquées avant le retrait de la ponctuation.
SPECIAUX = [
    (re.compile(r"(?<![a-z0-9])c\s?\+\+", re.I), " cplusplus "),
    (re.compile(r"(?<![a-z0-9])c\s?#", re.I), " csharp "),
    (re.compile(r"(?<![a-z0-9])f\s?#", re.I), " fsharp "),
    (re.compile(r"(?<![a-z0-9])\.net\b", re.I), " dotnet "),
    (re.compile(r"\b(node|vue|next|react|angular|express)\.?js\b", re.I), r" \1js "),
    (re.compile(r"\bpower\s?bi\b", re.I), " powerbi "),
    (re.compile(r"\bpower\s?query\b", re.I), " powerquery "),
    (re.compile(r"\bscikit[\s-]?learn\b", re.I), " scikitlearn "),
    (re.compile(r"\bci\s?/\s?cd\b", re.I), " cicd "),
    (re.compile(r"\be[\s-]?mail(s|ing)?\b", re.I), r" email\1 "),
    (re.compile(r"\bpermis\s+b\b", re.I), " permisb "),
]

MOTS_VIDES = frozenset(
    "a au aux avec ce ces d dans de des du en et l la le les leur leurs ou par pour sa se ses son sur un une y".split())

# Mots courts qui sont aussi des mots français courants : comme alias d'une compétence (acronyme), ils ne sont
# reconnus qu'écrits en capitales dans le texte d'origine (« CE » permis poids lourd, pas « ce poste »).
ACRONYMES_AMBIGUS = frozenset(
    "as ce cv do go il ma me ni on or os pc pe ri sa si su ta te tu va bi rh ia ce bac sas ses".split())

# Jetons produits par les réécritures techniques (et jetons avec chiffres) : jamais réduits (« nodejs » ≠ pluriel).
PROTEGES = frozenset({"cplusplus", "csharp", "fsharp", "dotnet", "nodejs", "vuejs", "nextjs", "reactjs", "angularjs",
                      "expressjs", "powerbi", "powerquery", "scikitlearn", "cicd", "permisb", "emails", "emailing"})

_JETON = re.compile(r"[A-Za-z0-9]+", re.I)


def sans_accents(texte: str) -> str:
    s = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in s if not unicodedata.combining(c)).replace("œ", "oe").replace("æ", "ae")


@dataclass(frozen=True)
class Jeton:
    forme: str        # forme normalisée comparée
    capitales: bool   # écrit tout en capitales dans le texte d'origine (≥ 2 lettres)
    debut: int        # position dans le texte préparé (pour la preuve)
    fin: int


def preparer(texte: str) -> str:
    """Texte sans accents, réécritures techniques appliquées ; la casse est conservée."""
    t = sans_accents(texte or "")
    for motif, remplacement in SPECIAUX:
        t = motif.sub(remplacement, t)
    return t


def jetons(texte: str, garder_vides: bool = False) -> list[Jeton]:
    t = preparer(texte)
    lettres = [c for c in t if c.isalpha()]
    # Texte écrit majoritairement en capitales (intitulés « ASSISTANT DE DIRECTION ») : la casse n'informe plus.
    casse_utile = not lettres or sum(c.isupper() for c in lettres) / len(lettres) < 0.6
    sortie = []
    for m in _JETON.finditer(t):
        brut = m.group()
        bas = brut.lower()
        capitales = casse_utile and len(brut) >= 2 and brut.isupper()
        if not garder_vides and bas in MOTS_VIDES and not capitales:   # « CE » (permis) n'est pas « ce »
            continue
        forme = bas if bas in PROTEGES or any(c.isdigit() for c in bas) else forme_commune(bas)
        sortie.append(Jeton(forme, capitales, m.start(), m.end()))
    return sortie


def formes(texte: str) -> tuple[str, ...]:
    """Suite des formes normalisées (clé de comparaison d'un libellé)."""
    return tuple(j.forme for j in jetons(texte))


def cle(texte: str) -> str:
    return " ".join(formes(texte))
