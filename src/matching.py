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
  de référence ROME d'un métier ne sont pas des exigences du recruteur et ne participent pas au calcul.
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


# Couples administratifs du corpus, hors valeurs composites. Les collectivités
# sans région comparable s'utilisent avec leur code seul.
DEPARTEMENTS = {
    "Auvergne-Rhône-Alpes": "01 03 07 15 26 38 42 43 63 69 73 74",
    "Bourgogne-Franche-Comté": "21 25 39 58 70 71 89 90",
    "Bretagne": "22 29 35 56", "Centre-Val de Loire": "18 28 36 37 41 45",
    "Corse": "2A 2B", "Grand Est": "08 10 51 52 54 55 57 67 68 88",
    "Guadeloupe": "971", "Martinique": "972", "Guyane": "973", "La Réunion": "974",
    "Mayotte": "976", "Hauts-de-France": "02 59 60 62 80", "Normandie": "14 27 50 61 76",
    "Nouvelle-Aquitaine": "16 17 19 23 24 33 40 47 64 79 86 87",
    "Occitanie": "09 11 12 30 31 32 34 46 48 65 66 81 82",
    "Pays de la Loire": "44 49 53 72 85", "Provence-Alpes-Côte d'Azur": "04 05 06 13 83 84",
    "Île-de-France": "75 77 78 91 92 93 94 95",
}
TRANSVERSALES = {"Autonomie", "Communication", "Travail en équipe"}


class ProfilInvalide(ValueError):
    """Profil vide ou contradictoire : aucun score n'est calculé."""


def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", str(texte).lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


def mots(texte) -> set[str]:
    if not texte:
        return set()
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in MOTS_VIDES and len(m) > 1}


FEMININS = (("trices", "t"), ("trice", "t"), ("teurs", "t"), ("teur", "t"),          # les finales longues d'abord
            ("ieres", "ier"), ("iere", "ier"), ("iennes", "ien"), ("ienne", "ien"),
            ("euses", "eu"), ("euse", "eu"), ("eurs", "eu"), ("eur", "eu"))


def forme_commune(mot: str) -> str:
    """Radical commun au masculin, au féminin et au pluriel réguliers d'un mot du profil (« infirmières »,
    « infirmiers » → « infirmier » ; « vendeuse » → « vendeu » ; « animatrice » → « animat »). Le préfixe retrouve
    ensuite toutes ces formes dans les annonces. Les mots courts et les finales « ss » sont conservés."""
    for fin, radical in FEMININS:
        if mot.endswith(fin) and len(mot) - len(fin) + len(radical) >= 5:
            return mot[:-len(fin)] + radical
    return mot[:-1] if len(mot) > 4 and mot[-1] in "sx" and not mot.endswith("ss") else mot


def mots_profil(texte) -> dict[str, bool]:
    """Mots du métier demandé, ramenés à leur forme commune ; la valeur indique une forme réduite (genre, nombre)."""
    return {forme_commune(m): forme_commune(m) != m for m in mots(texte)}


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
        if self.region and self.region not in DEPARTEMENTS:
            raise ProfilInvalide("Région inconnue.")
        if self.departement and self.region and self.departement not in DEPARTEMENTS[self.region].split():
            raise ProfilInvalide("Ce département ne correspond pas à la région choisie. Vérifiez le lieu.")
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
            demandes = mots_profil(profil.metier)
            details["metier"] = sum(
                max((_proximite(m, t, reduit) for t in cible if t == m or (len(m) >= 4 and t.startswith(m))), default=0)
                for m, reduit in demandes.items()
            ) / len(demandes) if cible else None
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


def _proximite(m: str, t: str, reduit: bool) -> float:
    """1 pour le même mot ou une autre forme régulière du même mot (genre, nombre : « infirmière » et « infirmiers »
    se ramènent tous deux à « infirmier ») ; sinon part du mot de l'annonce couverte par le préfixe saisi
    (« compt » / « comptable » = 5/9 ; « directeur » / « direction » = 6/9). Un préfixe non réduit ne profite pas
    des règles de genre : « compt » / « compteurs » = 5/9."""
    if t == m or (forme_commune(t) == m if reduit else t in (m + "s", m + "x", m + "e", m + "es")):
        return 1.0
    return len(m) / len(t)


def classer(profil: Profil, offres, top: int = TOP) -> list[Resultat]:
    """Évalue et classe ; les offres sans aucun critère évaluable ne sont pas recommandées."""
    resultats = []
    for offre in offres:
        r = evaluer(profil, offre)
        if r is None or r.score_ajuste <= 0:
            continue
        if "metier" in r.details and not r.details["metier"]:
            continue
        if "metier" not in r.details and profil.competences:
            # Un contrat ou une ville ne confirment pas une compétence ; des compétences transversales seules
            # (autonomie, communication, travail en équipe) ne rattachent pas un profil à un métier.
            if not set(r.competences_communes) - TRANSVERSALES:
                continue
        resultats.append(r)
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
    lettres = "".join(f"[{VARIANTES[c]}]" if c in VARIANTES else re.escape(c) for c in mot)
    bord = r"[^a-z0-9à-öø-ÿ]"
    return f"(?:^|{bord}){lettres}" + (f"(?:$|{bord})" if len(mot) < 4 else "")


def filtre_preselection(profil: Profil) -> dict:
    """Offres non expirées liées au critère le plus sélectif du profil : mots du métier (intitulé ou métier de la
    source, 3 mots les plus longs) ; à défaut, compétences ; à défaut, lieu. Les autres critères sont notés ensuite."""
    mots_metier = sorted(mots_profil(profil.metier), key=lambda m: (-len(m), m))[:3]
    if mots_metier:
        ou = [{champ: {"$regex": motif_sans_accent(m), "$options": "i"}} for m in mots_metier for champ in ("titre", "metier")]
    elif profil.competences:
        ou = [{"competences": {"$in": list(profil.competences)}}]
    elif profil.departement:
        ou = [{"departement": profil.departement}]
    elif profil.region:
        ou = [{"region": profil.region}]
    else:
        # Contrat seul : seules les correspondances exactes auront un score positif.
        ou = [{"contrat": profil.contrat}]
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
