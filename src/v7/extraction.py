"""Extraction contextualisée des compétences canoniques (offres et CV, même code).

Méthode : recherche multi-motifs sur les jetons normalisés. Les alias du référentiel sont rangés dans un dictionnaire
{suite de formes → compétence} ; à chaque position du texte on cherche l'alias le plus long (au plus `L` jetons), puis
on saute après lui : la correspondance est « la plus à gauche, la plus longue », sans chevauchement (« gestion de la
paie » l'emporte sur « paie »). Coût ≈ nombre de jetons × L recherches dans une table de hachage, indépendant du
nombre de compétences (une boucle « chaque compétence × chaque offre » serait proportionnelle aux deux).

Les règles historiques (22 compétences, expressions régulières de `competences.py`) et les 51 règles du lexique
expérimental sont appliquées telles quelles : la V7 retrouve donc au minimum ce que la V6 détectait.

Contexte relevé pour chaque occurrence, dans les limites de sa proposition (ponctuation forte, retour à la ligne,
« mais ») : modalité exigée, souhaitée, facultative, non exigée (négation qui précède ou qui suit : « sans Python »,
« Python non requis » ; occurrence écartée) ou simplement mentionnée ; contexte de formation. Les règles
historiques sont ancrées dans les jetons et reçoivent le même contexte. Un sigle court précédé d'un nombre
(« 0,50 ETP ») est une quantité, pas une compétence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from lexique_metiers import norm
from v7.normalisation import ACRONYMES_AMBIGUS, formes, jetons, preparer

def _formes_de(mots: str) -> frozenset:
    return frozenset(f for m in mots.split() for f in formes(m))


# Indices de modalité, comparés aux formes normalisées (pluriels et féminins ramenés par `formes`).
NEGATIONS = frozenset({"sans", "pas", "aucun", "aucune", "ni", "jamai", "jamais", "n", "ne", "nul", "nulle"})
NEGATION_ADJACENTE = frozenset({"non"})            # « non » ne nie que le mot qui suit (« statut non cadre »)
EXIGE = _formes_de("obligatoire obligatoires indispensable indispensables exige exigee exiges exigees requis requise "
                   "requises necessaire necessaires imperatif imperative imperatifs incontournable impose imposee")
SOUHAITE = _formes_de("souhaite souhaitee souhaites souhaitees apprecie appreciee apprecies appreciees idealement "
                      "atout bienvenu bienvenue valorise valorisee")
FACULTATIF = _formes_de("facultatif facultative facultatifs optionnel optionnelle eventuellement bonus")
VERBES_PLUS = frozenset({"serait", "est", "sera", "constitue", "constituerait"})
FORMATION = frozenset({"formation", "diplome", "diplomee", "bts", "dut", "licence", "master", "cap", "bac",
                       "titre", "certificat", "cursu", "etude"})
MOTS_RUPTURE = frozenset({"mais", "cependant", "toutefois", "neanmoins", "sauf", "hormis"})
FENETRE_NEGATION = 4
FENETRE_CONTEXTE = 4
LARGEUR_PREUVE = 60
LONGUEUR_UNITE = 4                                  # « ETP », « H »… : sigle court précédé d'un nombre = quantité
_RUPTURE_PROPOSITION = re.compile(r"[.;!?\n\r•·|#*]|(?:^|\s)[-–—](?:\s|$)")   # puces « - », « * », « # » comprises
MOTS_OUTILS = frozenset({"est", "sont", "pas", "n", "ne", "etre", "plus", "du", "tout", "forcement", "obligatoirement"})
DISTANCE_NEGATION_APRES = 2
# Mots qui peuvent séparer une négation de la compétence qu'elle vise : « aucune connaissance en Python »,
# « sans expérience préalable de SQL ». Tout autre nom arrête la portée (« pas d'objectifs commerciaux, de
# l'autonomie » ; « sans oublier l'autonomie »).
PONTS_NEGATION = _formes_de("connaissance connaissances experience experiences maitrise notion notions besoin "
                            "competence competences prealable prealables pratique usage utilisation niveau particulier "
                            "particuliere specifique specifiques requis requise necessaire")      # « Python n'est pas requis » : au plus 2 jetons entre la compétence et la négation
MODALITES = ("exige", "souhaite", "facultatif", "non_exige", "mentionne")


@dataclass
class Occurrence:
    skill_id: str
    alias: str
    preuve: str                # extrait du texte (offres) ; terme reconnu seul (`segment`) pour un CV
    nie: bool = False
    facultatif: bool = False
    formation: bool = False
    methode: str = "alias"
    modalite: str = "mentionne"
    segment: str = ""          # le terme reconnu tel qu'écrit, sans contexte


def _bornes(js, prepare) -> tuple[list, list]:
    """Pour chaque jeton : numéro de proposition (rupture : ponctuation forte, retour à la ligne, « mais »…) et
    numéro de segment (rupture supplémentaire : virgule, deux-points)."""
    prop, seg, p, s_ = [], [], 0, 0
    for j, t in enumerate(js):
        if j:
            ecart = prepare[js[j - 1].fin:t.debut]
            if _RUPTURE_PROPOSITION.search(ecart) or t.forme in MOTS_RUPTURE:
                p += 1
                s_ += 1
            elif "," in ecart or ":" in ecart or "(" in ecart or ")" in ecart:
                s_ += 1
        prop.append(p)
        seg.append(s_)
    return prop, seg


def _indices(formes_, debut, fin) -> list[tuple[int, str]]:
    """Indices de modalité entre debut et fin (exclus) : (position, nature). « pas nécessaire », « non requis »,
    « n'est pas obligatoire » → non exigé ; « sans être obligatoire » → facultatif ; « serait un plus » → facultatif."""
    sortie, j = [], debut
    while j < fin:
        f = formes_[j]
        # Indice d'exigence qui suit, séparé seulement par des mots outils (« n'est pas obligatoire ») ; « non » ne
        # porte que sur le mot qui le suit immédiatement (« non requis », pas « non verbale … requises »).
        exige_suivant = None
        for x, g in enumerate(formes_[j + 1:min(fin, j + 4)]):
            if g in EXIGE:
                exige_suivant = x
                break
            if g not in MOTS_OUTILS or f in NEGATION_ADJACENTE:
                break
        if f == "sans" and exige_suivant is not None:
            sortie.append((j, "facultatif"))
            j += exige_suivant + 2
            continue
        if (f in NEGATIONS or f in NEGATION_ADJACENTE) and exige_suivant is not None:
            sortie.append((j, "non_exige"))
            j += exige_suivant + 2
            continue
        if f in EXIGE:
            sortie.append((j, "exige"))
        elif f in SOUHAITE:
            sortie.append((j, "souhaite"))
        elif f in FACULTATIF:
            sortie.append((j, "facultatif"))
        elif f == "plus" and j > 0 and formes_[j - 1] in VERBES_PLUS | {"un"}:
            sortie.append((j, "facultatif"))
        j += 1
    return sortie


def modalite(formes_, prop, seg, i, k) -> str:
    """Modalité d'une occurrence (jetons i à i+k-1), dans les limites de sa proposition.

    1. Négation qui précède dans le même segment (« sans Python », « aucune connaissance en SQL ») : non exigé,
       sauf double négation usuelle (« pas sans », « non sans ») ;
    2. sinon l'indice le plus proche dans le même segment (« SQL obligatoire, Python facultatif ») ;
    3. sinon l'indice le plus proche dans la proposition (« SQL, Python et Excel indispensables ») ;
    4. sinon : mentionné."""
    s, p = seg[i], prop[i]
    debut_seg = i
    while debut_seg > 0 and seg[debut_seg - 1] == s:
        debut_seg -= 1
    fenetre = range(max(debut_seg, i - FENETRE_NEGATION), i)
    # Double négation usuelle (« pas sans », « non sans », « jamais sans ») : les deux négations s'annulent.
    annulees = {x for j in fenetre if formes_[j] == "sans"
                for x in (j, j - 1, j - 2) if x >= debut_seg and (x == j or formes_[x] in NEGATIONS | NEGATION_ADJACENTE)}
    if not any(formes_[x] in NEGATIONS | NEGATION_ADJACENTE for x in annulees if x != max(annulees, default=-1)):
        annulees = set()
    for j in fenetre:
        f = formes_[j]
        if j in annulees:
            continue
        if f in NEGATIONS and not any(formes_[x] in EXIGE for x in range(j + 1, i)) and all(
                formes_[x] in PONTS_NEGATION or formes_[x] in MOTS_OUTILS or formes_[x] in NEGATIONS
                for x in range(j + 1, i)):
            return "non_exige"
        if f in NEGATION_ADJACENTE and j == i - 1:
            return "non_exige"
    n = len(formes_)
    debut_p, fin_p = i, i + k
    while debut_p > 0 and prop[debut_p - 1] == p:
        debut_p -= 1
    while fin_p < n and prop[fin_p] == p:
        fin_p += 1
    # Une négation postposée ne porte sur la compétence que si elle la suit de près : « … le travail en équipe.
    # Aucune expérience n'est requise » concerne l'expérience, pas le travail en équipe.
    indices = [(j, m) for j, m in _indices(formes_, debut_p, fin_p) if not i <= j < i + k
               and not (m == "non_exige" and (seg[j] != s or j >= i + k and j - (i + k) > DISTANCE_NEGATION_APRES))]
    if not indices:
        return "mentionne"
    distance = lambda j: i - j if j < i else j - (i + k - 1)   # noqa: E731
    dans_segment = [(distance(j), m) for j, m in indices if seg[j] == s]
    if any(m == "non_exige" for _, m in dans_segment):
        avant = [(d, m) for d, m in dans_segment if m == "non_exige"]
        return min(avant)[1]
    if dans_segment:
        return min(dans_segment)[1]
    return min((distance(j), m) for j, m in indices)[1]


def _quantite(formes_, js, prepare, i) -> bool:
    """« 0,50 ETP », « 1 ETP », « 50 % ETP » : un sigle court précédé d'un nombre exprime une quantité."""
    if i == 0 or len(formes_[i]) > LONGUEUR_UNITE:
        return False
    return formes_[i - 1].isdigit() and len(prepare[js[i - 1].fin:js[i].debut].strip(" %")) == 0


@dataclass
class Extracteur:
    """alias : {suite de formes : skill_id} ; regles : {skill_id : (expression compilée, "brut" | "norm")} ;
    nominaux : alias obtenus par forme nominale d'un savoir-faire (non utilisés sur les intitulés de poste)."""
    alias: dict
    regles: dict = field(default_factory=dict)
    nominaux: frozenset = frozenset()

    def __post_init__(self):
        self.longueur_max = max((len(k) for k in self.alias), default=1)

    def occurrences(self, texte: str, nominaux: bool = True) -> list[Occurrence]:
        if not texte:
            return []
        prepare = preparer(texte)
        js = jetons(texte)
        formes_ = [j.forme for j in js]
        prop, seg = _bornes(js, prepare)
        sortie, i, n = [], 0, len(js)
        while i < n:
            trouve = None
            for k in range(min(self.longueur_max, n - i), 0, -1):
                cle_ = tuple(formes_[i:i + k])
                sid = self.alias.get(cle_)
                if sid is None or (not nominaux and cle_ in self.nominaux):
                    continue
                if k == 1 and formes_[i] in ACRONYMES_AMBIGUS and not js[i].capitales:
                    continue          # « ce », « rh »… en minuscules : mot courant, pas l'acronyme
                if k == 1 and _quantite(formes_, js, prepare, i):
                    continue          # « 0,50 ETP » : quotité de travail, pas l'éducation thérapeutique
                trouve = (k, sid)
                break
            if not trouve:
                i += 1
                continue
            k, sid = trouve
            sortie.append(self._occurrence(sid, formes_, js, prepare, prop, seg, i, k, "alias"))
            i += k
        vus = {o.skill_id for o in sortie}
        versions = {"brut": texte, "norm": normaliser_regles(texte)}
        for sid, (motif, version) in self.regles.items():
            if sid in vus:
                continue
            m = motif.search(versions[version])
            if not m:
                continue
            # Ancrage de la règle dans les jetons pour lui appliquer le même contexte que les alias.
            cible = tuple(formes(m.group(0)))
            pos = next((j for j in range(n - len(cible) + 1) if cible and tuple(formes_[j:j + len(cible)]) == cible),
                       None)
            if pos is not None:
                sortie.append(self._occurrence(sid, formes_, js, prepare, prop, seg, pos, len(cible), "regle"))
            else:
                extrait = m.group(0).strip()[:LARGEUR_PREUVE]
                sortie.append(Occurrence(sid, extrait, extrait, methode="regle", segment=extrait))
        return sortie

    @staticmethod
    def _occurrence(sid, formes_, js, prepare, prop, seg, i, k, methode) -> Occurrence:
        d, f = js[i].debut, js[i + k - 1].fin
        mod = modalite(formes_, prop, seg, i, k)
        extrait = prepare[max(0, d - LARGEUR_PREUVE // 2):f + LARGEUR_PREUVE // 2]
        return Occurrence(sid, " ".join(formes_[i:i + k]), " ".join(extrait.split()), nie=mod == "non_exige",
                          facultatif=mod in ("facultatif", "souhaite"),
                          formation=bool(set(formes_[max(0, i - FENETRE_CONTEXTE):i]) & FORMATION),
                          methode=methode, modalite=mod, segment=" ".join(prepare[d:f].split()))

    def competences(self, texte: str, nominaux: bool = True) -> dict[str, Occurrence]:
        """Une occurrence retenue par compétence : la plus forte modalité non niée (exigé > souhaité > facultatif >
        mentionné) ; les compétences seulement niées (non exigées) sont absentes du résultat."""
        rang = {"exige": 0, "mentionne": 1, "souhaite": 2, "facultatif": 3}
        retenues = {}
        for o in self.occurrences(texte, nominaux):
            if o.nie:
                continue
            if o.skill_id not in retenues or rang[o.modalite] < rang[retenues[o.skill_id].modalite]:
                retenues[o.skill_id] = o
        return retenues


def normaliser_regles(texte: str) -> str:
    """Texte tel que l'attendent les règles du lexique (minuscules, sans accents, ponctuation retirée)."""
    return norm(texte)
