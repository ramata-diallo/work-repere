"""Moteur de recommandation explicable : compatibilité entre un profil candidat et des offres.

Principes (documentés dans docs/matching.md) :
- score borné entre 0 et 100, déterministe (aucun hasard), calculé uniquement sur les critères que le candidat
  a renseignés ET que l'offre permet d'évaluer : une information absente de l'offre ne pénalise pas le candidat et
  n'améliore pas non plus son score ; elle diminue la COUVERTURE, affichée à part ;
- classement par score ajusté = compatibilité × (0,5 + 0,5 × couverture) : une compatibilité élevée obtenue sur peu
  de critères ne domine pas systématiquement une compatibilité un peu plus faible mais mieux documentée ;
- départage déterministe : score ajusté, couverture, date de publication la plus récente, identifiant ;
- filtres éliminatoires seulement s'ils sont demandés (contrat ou région obligatoires) ; les offres expirées à la
  date de référence de leur source sont toujours exclues ; un statut inconnu est signalé, jamais présenté comme actif ;
- aucun attribut personnel (âge, sexe, nom, nationalité…) n'existe dans le profil ; aucun salaire dans le score
  (aucune donnée salariale exploitable dans les offres) ; le score n'est pas une probabilité d'embauche ;
- compétences : seules les compétences DÉTECTÉES dans l'annonce (dictionnaire fermé) sont comparées. Les compétences
  de référence ROME d'un métier ne sont pas des exigences du recruteur et ne sont pas chargées (référentiel absent).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from competences import COMPETENCES

# Pondérations centralisées (somme = 1). Justification : le métier et les compétences décrivent le poste lui-même ;
# la localisation conditionne la faisabilité ; le contrat est renseigné pour peu d'offres (CSP : 8 %).
POIDS = {"metier": 0.35, "competences": 0.35, "localisation": 0.20, "contrat": 0.10}
SCORE_MEME_REGION = 0.6          # même région, autre département : partiellement compatible
LIMITE_PRESELECTION = 5000       # offres examinées au plus par requête (présélection MongoDB)
TOP = 5
MOTS_VIDES = {"de", "du", "des", "la", "le", "les", "et", "en", "a", "au", "aux", "un", "une", "pour", "sur", "d", "l",
              "h", "f", "hf", "fh", "x"}
CONTRATS = ("CDI", "CDD", "Alternance", "Stage", "Freelance", "Intérim", "Autre")   # catégories du nettoyage (config.CONTRAT_MAP)


class ProfilInvalide(ValueError):
    """Profil vide ou contradictoire : aucun score n'est calculé."""


def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", str(texte).lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


def mots(texte) -> set[str]:
    if not texte:
        return set()
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in MOTS_VIDES and len(m) > 1}


@dataclass(frozen=True)
class Profil:
    """Profil candidat : préférences professionnelles uniquement, jamais enregistré."""
    metier: str | None = None
    competences: tuple[str, ...] = ()
    departement: str | None = None
    region: str | None = None
    contrat: str | None = None
    contrat_obligatoire: bool = False
    region_obligatoire: bool = False
    actives_seulement: bool = False      # exclure aussi les offres au statut inconnu

    def __post_init__(self):
        inconnues = [c for c in self.competences if c not in COMPETENCES]
        if inconnues:
            raise ProfilInvalide(f"compétences inconnues du dictionnaire : {inconnues}")
        object.__setattr__(self, "competences", tuple(sorted(set(self.competences))))   # doublons retirés
        if self.contrat is not None and self.contrat not in CONTRATS:
            raise ProfilInvalide(f"contrat inconnu : {self.contrat}")
        if self.contrat_obligatoire and not self.contrat:
            raise ProfilInvalide("contrat obligatoire demandé sans contrat choisi")
        if self.region_obligatoire and not self.region:
            raise ProfilInvalide("région obligatoire demandée sans région choisie")
        if not self.criteres_demandes():
            raise ProfilInvalide("aucun critère renseigné : aucun score ne peut être calculé")

    def criteres_demandes(self) -> list[str]:
        return [c for c, ok in (("metier", bool(mots(self.metier))), ("competences", bool(self.competences)),
                                ("localisation", bool(self.departement or self.region)), ("contrat", bool(self.contrat)))
                if ok]


@dataclass
class Resultat:
    id_offre: str
    compatibilite: float          # 0–100, sur les critères évaluables
    couverture: float             # 0–100, part (pondérée) des critères demandés que l'offre permet d'évaluer
    score_ajuste: float           # 0–100, sert au classement
    details: dict = field(default_factory=dict)
    competences_communes: list = field(default_factory=list)
    competences_manquantes: list = field(default_factory=list)
    criteres_non_evaluables: list = field(default_factory=list)
    statut: str = ""
    offre: dict = field(default_factory=dict)


def statut_offre(offre: dict) -> str:
    actif = offre.get("offre_active_au_fichier")
    if actif is True:
        return "active à la date de référence de la source"
    if actif is False:
        return "expirée à la date de référence de la source"
    return "statut inconnu"


def score_localisation(profil: Profil, dep, reg) -> float | None:
    """1 = même département (ou même région si seule la région est demandée) ; 0,6 = même région, autre
    département ; 0 = ailleurs ; None = l'offre ne donne pas l'information comparable."""
    if profil.departement and dep:
        if dep == profil.departement:
            return 1.0
        return SCORE_MEME_REGION if profil.region and reg == profil.region else 0.0
    if profil.region and reg:
        if reg != profil.region:
            return 0.0
        return SCORE_MEME_REGION if profil.departement else 1.0   # département demandé mais inconnu dans l'offre
    return None


def evaluer(profil: Profil, offre: dict) -> Resultat | None:
    """Score d'une offre ; None si un filtre éliminatoire l'exclut."""
    statut = statut_offre(offre)
    if offre.get("offre_active_au_fichier") is False:
        return None
    if profil.actives_seulement and offre.get("offre_active_au_fichier") is not True:
        return None
    if profil.contrat_obligatoire and offre.get("contrat") != profil.contrat:
        return None
    if profil.region_obligatoire and offre.get("region") != profil.region:
        return None

    details, non_evaluables, communes, manquantes = {}, [], [], []
    for critere in profil.criteres_demandes():
        if critere == "metier":
            cible = mots(" ".join(str(offre.get(c) or "") for c in ("titre", "metier", "metier_rome")))
            demandes = mots(profil.metier)
            details["metier"] = len(demandes & cible) / len(demandes) if cible else None
        elif critere == "competences":
            observees = set(offre.get("competences") or [])
            if observees:
                communes = sorted(observees & set(profil.competences))
                manquantes = sorted(observees - set(profil.competences))
                details["competences"] = len(communes) / len(observees)
            else:
                details["competences"] = None
        elif critere == "localisation":
            details["localisation"] = score_localisation(profil, offre.get("departement"), offre.get("region"))
        elif critere == "contrat":
            details["contrat"] = None if not offre.get("contrat") else float(offre.get("contrat") == profil.contrat)
        if details[critere] is None:
            non_evaluables.append(critere)

    poids_demandes = sum(POIDS[c] for c in details)
    evaluables = {c: s for c, s in details.items() if s is not None}
    if not evaluables:
        compat, couverture = 0.0, 0.0
    else:
        poids_eval = sum(POIDS[c] for c in evaluables)
        compat = sum(POIDS[c] * s for c, s in evaluables.items()) / poids_eval
        couverture = poids_eval / poids_demandes
    ajuste = compat * (0.5 + 0.5 * couverture)
    return Resultat(id_offre=str(offre.get("id_offre")), compatibilite=round(100 * compat, 1),
                    couverture=round(100 * couverture, 1), score_ajuste=round(100 * ajuste, 1),
                    details={c: (None if s is None else round(100 * s, 1)) for c, s in details.items()},
                    competences_communes=communes, competences_manquantes=manquantes,
                    criteres_non_evaluables=non_evaluables, statut=statut, offre=offre)


def classer(profil: Profil, offres, top: int = TOP) -> list[Resultat]:
    """Évalue et classe ; les offres sans aucun critère évaluable ne sont pas recommandées."""
    resultats = [r for r in (evaluer(profil, o) for o in offres) if r is not None and r.couverture > 0]
    resultats.sort(key=lambda r: (-r.score_ajuste, -r.couverture, -_horodatage(r.offre.get("date_publication")),
                                  r.id_offre))
    return resultats[:top]


def _horodatage(valeur) -> float:
    try:
        return valeur.timestamp()
    except (AttributeError, ValueError, OSError):
        return float("-inf")


def explication(r: Resultat) -> str:
    morceaux = [f"Compatibilité {r.compatibilite:.0f}/100, calculée sur {r.couverture:.0f} % (pondérés) des critères demandés."]
    if r.competences_communes:
        morceaux.append("Compétences communes : " + ", ".join(r.competences_communes) + ".")
    if r.competences_manquantes:
        morceaux.append("Compétences citées par l'annonce que vous n'avez pas indiquées : " + ", ".join(r.competences_manquantes) + ".")
    if r.criteres_non_evaluables:
        morceaux.append("Non évaluable faute d'information dans l'annonce : " + ", ".join(r.criteres_non_evaluables) + ".")
    morceaux.append(f"Statut : {r.statut}.")
    return " ".join(morceaux)


# ── Présélection MongoDB : opérateurs construits côté serveur, texte échappé ────────────────────────────────
CHAMPS_PROJETES = {"_id": 0, "id_offre": 1, "titre": 1, "metier": 1, "metier_rome": 1, "code_rome": 1, "entreprise": 1,
                   "ville": 1, "departement": 1, "region": 1, "contrat": 1, "competences": 1, "source": 1,
                   "offre_active_au_fichier": 1, "date_publication": 1, "date_reference_collecte": 1, "url_offre": 1}


VARIANTES = {"a": "aàâä", "e": "eéèêë", "i": "iîï", "o": "oôö", "u": "uùûü", "c": "cç", "y": "yÿ"}


def motif_sans_accent(mot: str) -> str:
    """Expression régulière qui trouve le mot avec ou sans accents (« developpeur » trouve « Développeur »)."""
    return "".join(f"[{VARIANTES[c]}]" if c in VARIANTES else re.escape(c) for c in mot)


def filtre_preselection(profil: Profil) -> dict:
    """Offres non expirées liées au critère le plus sélectif du profil : mots du métier (intitulé ou métier de la
    source, 3 mots les plus longs) ; à défaut, compétences ; à défaut, lieu. Les autres critères sont notés ensuite."""
    mots_metier = sorted(mots(profil.metier), key=lambda m: (-len(m), m))[:3]
    if mots_metier:
        ou = [{champ: {"$regex": motif_sans_accent(m), "$options": "i"}} for m in mots_metier for champ in ("titre", "metier")]
    elif profil.competences:
        ou = [{"competences": {"$in": list(profil.competences)}}]
    elif profil.departement:
        ou = [{"departement": profil.departement}]
    else:
        ou = [{"region": profil.region}]
    filtre = {"offre_active_au_fichier": {"$ne": False}}
    if profil.actives_seulement:
        filtre["offre_active_au_fichier"] = True
    if profil.contrat_obligatoire:
        filtre["contrat"] = profil.contrat
    if profil.region_obligatoire:
        filtre["region"] = profil.region
    if ou:
        filtre["$or"] = ou
    return filtre


DUREE_MAX_MS = 15000             # au-delà, MongoDB interrompt la présélection (ExecutionTimeout)


def recommander(col, profil: Profil, top: int = TOP, limite: int = LIMITE_PRESELECTION):
    """Top N depuis MongoDB ; renvoie (résultats, nombre d'offres examinées, présélection tronquée ?)."""
    curseur = col.find(filtre_preselection(profil), CHAMPS_PROJETES).sort(
        [("date_publication", -1), ("id_offre", 1)]).limit(limite + 1).max_time_ms(DUREE_MAX_MS)
    offres = list(curseur)
    tronquee = len(offres) > limite
    offres = offres[:limite]
    return classer(profil, offres, top), len(offres), tronquee
