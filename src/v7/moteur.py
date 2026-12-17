"""Moteur de recommandation V7 (expérimental, la V6 `matching.py` reste le moteur par défaut).

Deux étapes :
1. Récupération (MongoDB, lecture seule) : offres non expirées liées au profil par l'intitulé (mêmes motifs que la V6),
   par les codes ROME du métier demandé (natifs ou déduits existants) ou par les compétences du profil (index dérivé).
   Critères obligatoires appliqués dans la requête. Limite plus large que la V6 (20 000 au lieu de 5 000).
2. Classement : mêmes critères et mêmes poids que la V6 (métier 35, compétences 35, lieu 20, contrat 10), signaux
   enrichis à l'intérieur de deux critères :
   - métier = max(proximité de l'intitulé [formule V6], correspondance ROME) ; le maximum évite de compter deux fois
     deux signaux corrélés. ROME : 1,0 appellation exacte (code natif), 0,9 (code déduit) ; 0,8 / 0,7 appellation proche ;
   - compétences = max(part des compétences du profil retrouvées dans l'offre, part des compétences observées de
     l'offre couvertes par le profil [dénominateur au moins 3]). Dans la première part, une compétence observée dans
     l'annonce vaut 1, une compétence seulement référentielle (fiche ROME de l'offre) vaut 0,5 : elle est plausible,
     pas exigée. Savoir-être : poids 0,5. Sans compétence observée ni fiche ROME : critère non vérifiable (≠ absent).
   Score : compatibilité sur les critères évaluables et couverture pondérée, comme la V6. Score de classement :
   moyenne pondérée où des compétences non vérifiables valent 0,5 (neutre), × (0,5 + 0,5 × couverture) : une offre
   pauvre en informations n'atteint pas artificiellement 100 et ne passe pas devant une offre qui confirme les
   compétences du profil.
   Le niveau de preuve (observée / référentielle / intitulé seul) est un indicateur descriptif, pas une probabilité.
"""
from __future__ import annotations

import csv
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import matching as v6
from v7 import index as idx
from v7.normalisation import formes
from v7.referentiel import extracteur as extracteur_v7, variantes_metier

POIDS = v6.POIDS
LIMITE_V7 = 20000
SCORES_ROME = {("exact", "natif"): 1.0, ("exact", "deduit"): 0.9, ("proche", "natif"): 0.8, ("proche", "deduit"): 0.7}
CREDIT_REFERENTIEL = 0.5
VALEUR_NEUTRE = 0.5               # compétences non vérifiables (annonce sans information)
POIDS_SAVOIR_ETRE = 0.5
DENOMINATEUR_MIN_OFFRE = 3
CHAMPS = {**v6.CHAMPS_PROJETES, "code_rome_enrichi": 1}


@dataclass(frozen=True)
class ProfilV7:
    metier: str | None = None
    competences: tuple[str, ...] = ()          # identifiants du référentiel V7
    departement: str | None = None
    region: str | None = None
    contrat: str | None = None
    contrat_obligatoire: bool = False
    region_obligatoire: bool = False
    actives_seulement: bool = False

    def __post_init__(self):
        # Une compétence répétée ne compte qu'une fois (sinon le score pourrait dépasser 100).
        object.__setattr__(self, "competences", tuple(dict.fromkeys(self.competences)))

    def valider(self, referentiel_ids) -> None:
        if self.region and self.region not in v6.DEPARTEMENTS:
            raise v6.ProfilInvalide("Région inconnue.")
        if self.departement and self.region and self.departement not in v6.DEPARTEMENTS[self.region].split():
            raise v6.ProfilInvalide("Ce département ne correspond pas à la région choisie. Vérifiez le lieu.")
        inconnues = [c for c in self.competences if c not in referentiel_ids]
        if inconnues:
            raise v6.ProfilInvalide(f"compétences inconnues du référentiel V7 : {inconnues[:5]}")
        if self.contrat is not None and self.contrat not in v6.CONTRATS:
            raise v6.ProfilInvalide(f"contrat inconnu : {self.contrat}")
        if self.contrat_obligatoire and not self.contrat:
            raise v6.ProfilInvalide("contrat obligatoire demandé sans contrat choisi")
        if self.region_obligatoire and not self.region:
            raise v6.ProfilInvalide("région obligatoire demandée sans région choisie")
        if not self.criteres_demandes():
            raise v6.ProfilInvalide("aucun critère renseigné : aucun score ne peut être calculé")

    def criteres_demandes(self) -> list[str]:
        return [c for c, ok in (("metier", bool(v6.mots(self.metier))), ("competences", bool(self.competences)),
                                ("localisation", bool(self.departement or self.region)), ("contrat", bool(self.contrat)))
                if ok]


@dataclass
class Contexte:
    """Données dérivées chargées une fois : index par offre, référentiel, liens ROME, appellations."""
    offres: dict                      # id → (code ROME, origine, compétences observées, couverture)
    types: dict                       # skill_id → skill_type
    libelles: dict                    # skill_id → libellé canonique
    rome: dict                        # code ROME → compétences référentielles
    appellations: dict                # forme normalisée → codes ROME
    inverse: dict = field(default_factory=dict)   # skill_id → ids d'offres où elle est observée
    preuves: object = None            # DataFrame indexé (preuves textuelles)
    manifeste: dict | None = None
    extracteur: object = None         # même extracteur que pour les offres (CV symétrique)
    referentiel_lignes: dict = field(default_factory=dict)
    libelles_rome: dict = field(default_factory=dict)
    cles_libelles: dict = field(default_factory=dict)   # libellé normalisé (recherche d'une compétence)


def charger_appellations(dossier_rome: Path) -> dict:
    sortie: dict[tuple, set] = {}
    with open(dossier_rome / "unix_referentiel_appellation_v462_utf8.csv", encoding="utf-8") as f:
        for a in csv.DictReader(f):
            for champ in ("libelle_appellation_court", "libelle_appellation_long"):
                for v in variantes_metier(a[champ]):
                    sortie.setdefault(formes(v), set()).add(a["code_rome"])
    with open(dossier_rome / "unix_referentiel_code_rome_v462_utf8.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for v in variantes_metier(r["libelle_rome"]):
                sortie.setdefault(formes(v), set()).add(r["code_rome"])
    sortie.pop((), None)
    return sortie


def charger_contexte(dossier_index: Path, dossier_rome: Path) -> Contexte:
    donnees = idx.charger(dossier_index)
    i = donnees["index"]
    offres, inverse = {}, {}
    for oid, code, origine, obs, couv, mods in zip(i.index, i["rome_code"], i["rome_origin"], i["observed_skill_ids"],
                                                   i["information_coverage"], i["skill_modalities"]):
        obs = tuple(obs)
        # Seules les modalités autres que « mentionnée / alias » sont gardées en mémoire (économie de mémoire).
        speciales = {}
        for m in mods:
            sid, mod, meth = m.split("|")
            if mod != "mentionne" or meth == "nominale":
                speciales[sid] = (mod, meth)
        offres[oid] = (code, origine, obs, couv, speciales or None)
        for s in obs:
            inverse.setdefault(s, []).append(oid)
    ref = donnees["referentiel"]
    entrees = [{"skill_id": sid, "aliases": list(a), "aliases_nominaux": list(n)}
               for sid, a, n in zip(ref.index, ref["aliases"], ref["aliases_nominaux"])]
    with open(dossier_rome / "unix_referentiel_code_rome_v462_utf8.csv", encoding="utf-8") as f:
        libelles_rome = {r["code_rome"]: r["libelle_rome"] for r in csv.DictReader(f)}
    return Contexte(extracteur=extracteur_v7(entrees),
                    referentiel_lignes=ref[["skill_type", "category"]].to_dict(orient="index"),
                    libelles_rome=libelles_rome,
                    cles_libelles={sid: " ".join(formes(l)) for sid, l in ref["canonical_label"].items()
                                   if ref.at[sid, "detectable"]}, offres=offres, types=ref["skill_type"].to_dict(), libelles=ref["canonical_label"].to_dict(),
                    rome=donnees["rome"], appellations=charger_appellations(dossier_rome), inverse=inverse,
                    preuves=i["extraction_evidence"], manifeste=donnees["manifeste"])


def codes_metier(metier: str | None, appellations: dict) -> tuple[set, set]:
    """(codes d'une appellation identique, codes des appellations contenant tous les mots saisis)."""
    cle = formes(metier or "")
    if not cle:
        return set(), set()
    exacts = set(appellations.get(cle, ()))
    proches: dict[str, int] = {}
    if not exacts:
        mots = set(cle)
        for forme, codes in appellations.items():
            if mots <= set(forme):
                for c in codes:
                    proches[c] = proches.get(c, 0) + 1
    # Au plus 5 fiches proches (les plus représentées) : un mot seul (« agent ») toucherait des centaines de fiches.
    return exacts, set(sorted(proches, key=lambda c: (-proches[c], c))[:5])


def filtre_recuperation(p: ProfilV7, ctx: Contexte, exacts: set, proches: set) -> dict:
    ou = []
    mots_metier = sorted(v6.mots_profil(p.metier), key=lambda m: (-len(m), m))[:3]
    ou += [{champ: {"$regex": v6.motif_sans_accent(m), "$options": "i"}} for m in mots_metier for champ in ("titre", "metier")]
    codes = sorted(exacts | proches)
    if codes:
        ou += [{"code_rome": {"$in": codes}}, {"code_rome_enrichi": {"$in": codes}}]
    if not mots_metier and p.competences:
        ids = sorted({o for s in p.competences if ctx.types.get(s) != "savoir_etre" for o in ctx.inverse.get(s, ())})
        ou.append({"id_offre": {"$in": ids[:LIMITE_V7]}})
    if not ou:
        ou = ([{"departement": p.departement}] if p.departement else [{"region": p.region}] if p.region
              else [{"contrat": p.contrat}])
    filtre = {"offre_active_au_fichier": True if p.actives_seulement else {"$ne": False}, "$or": ou}
    if p.contrat_obligatoire:
        filtre["contrat"] = p.contrat
    if p.region_obligatoire:
        filtre["region"] = p.region
    return filtre


@dataclass
class ResultatV7:
    id_offre: str
    compatibilite: float
    couverture: float
    score_ajuste: float
    details: dict
    metier_via: str
    competences_observees_communes: list
    competences_referentielles_communes: list
    competences_non_verifiables: list
    competences_offre_non_declarees: list
    criteres_non_evaluables: list
    niveau_preuve: str
    information_offre: str
    statut: str
    offre: dict
    modalites: dict = field(default_factory=dict)          # compétence commune → {modalite, methode}
    competences_non_mentionnees: list = field(default_factory=list)


def evaluer(p: ProfilV7, offre: dict, ctx: Contexte, exacts: set, proches: set) -> ResultatV7 | None:
    if offre.get("offre_active_au_fichier") is False:
        return None
    if p.actives_seulement and offre.get("offre_active_au_fichier") is not True:
        return None
    if p.contrat_obligatoire and offre.get("contrat") != p.contrat:
        return None
    if p.region_obligatoire and offre.get("region") != p.region:
        return None
    code, origine, observees, couverture_info, *reste = ctx.offres.get(
        offre.get("id_offre"), (offre.get("code_rome") or offre.get("code_rome_enrichi"),
                                "natif" if offre.get("code_rome") else "deduit", (), "inconnue", None))
    speciales = (reste[0] if reste else None) or {}
    O = set(observees)
    O_exprimees = {s for s in O if speciales.get(s, ("mentionne",))[0] not in ("facultatif", "souhaite")}
    Rf = ctx.rome.get(code, set()) if code else set()
    description = couverture_info in ("description_et_rome", "description_seule")
    details, non_eval, via = {}, [], ""
    obs_c, ref_c, non_verif, offre_seule, non_mentionnees, modalites = [], [], [], [], [], {}
    part_verifiee = 1.0
    for critere in p.criteres_demandes():
        if critere == "metier":
            titre = v6.evaluer(v6.Profil(metier=p.metier), offre)
            s_titre = (titre.details.get("metier") or 0) / 100 if titre else 0
            s_rome = 0.0
            if code and origine in ("natif", "deduit"):
                genre = "exact" if code in exacts else "proche" if code in proches else None
                s_rome = SCORES_ROME[(genre, origine)] if genre else 0.0
            details["metier"] = max(s_titre, s_rome)
            via = (f"fiche ROME {code} ({'native' if origine == 'natif' else 'déduite'}"
                   f"{', code exact' if code in exacts else ', code proche'})" if s_rome >= s_titre and s_rome
                   else "intitulé ou métier indiqué par la source" if s_titre else "")
        elif critere == "competences":
            # États d'une compétence du profil (V7.3.1) :
            #   citée par l'annonce → 1 (forme nominale seule : indice, 0,5) ; fiche ROME seulement → 0,5 ;
            #   absente d'une description disponible → 0 (non demandée) ;
            #   annonce sans description et absente de la fiche ROME → non vérifiable : ni 0 ni 1. Le silence
            #   d'une fiche ROME n'est pas une preuve d'incompatibilité (correction de l'anomalie « fiche muette »).
            total = total_verif = credit_verif = 0.0
            for s in p.competences:
                w = POIDS_SAVOIR_ETRE if ctx.types.get(s) == "savoir_etre" else 1.0
                total += w
                if s in O:
                    mod, meth = speciales.get(s, ("mentionne", "alias"))
                    modalites[s] = {"modalite": mod, "methode": meth}
                    c = CREDIT_REFERENTIEL if meth == "nominale" else 1.0
                    obs_c.append(s)
                elif s in Rf:
                    c = CREDIT_REFERENTIEL
                    ref_c.append(s)
                elif description:
                    c = 0.0
                    non_mentionnees.append(s)
                else:
                    non_verif.append(s)
                    continue
                total_verif += w
                credit_verif += c * w
            part_verifiee = total_verif / total if total else 0.0
            if not total_verif:
                details["competences"] = None
            else:
                part_profil = credit_verif / total_verif
                communes_exprimees = [s for s in obs_c if s in O_exprimees and modalites[s]["methode"] != "nominale"]
                part_offre = (len(communes_exprimees) / max(len(O_exprimees), DENOMINATEUR_MIN_OFFRE)
                              if O_exprimees else 0.0)
                details["competences"] = max(part_profil, part_offre)
            offre_seule = sorted(O - set(p.competences))
        elif critere == "localisation":
            details["localisation"] = v6.score_localisation(v6.Profil(departement=p.departement, region=p.region),
                                                            offre.get("departement"), offre.get("region"))
        elif critere == "contrat":
            details["contrat"] = None if not offre.get("contrat") else float(offre.get("contrat") == p.contrat)
        if details[critere] is None:
            non_eval.append(critere)
    # Poids effectif de chaque critère : le critère compétences ne compte que pour la part vérifiable du profil.
    poids = {c: POIDS[c] * (part_verifiee if c == "competences" else 1.0) for c in details}
    poids_dem = sum(POIDS[c] for c in details)
    ev = {c: s for c, s in details.items() if s is not None and poids[c] > 0}
    if ev:
        pe = sum(poids[c] for c in ev)
        compat, couv = sum(poids[c] * s for c, s in ev.items()) / pe, pe / poids_dem
    else:
        compat = couv = 0.0
    # Score de classement : la part non vérifiable des compétences vaut la valeur neutre (0,5), ni 0 ni 1 ; la
    # couverture réduite reste appliquée et affichée. Ajouter une information compatible ne fait jamais baisser
    # le score ; une offre sans information ne dépasse pas une offre où la compétence est confirmée.
    classement = {c: s for c, s in details.items() if s is not None and c != "competences"}
    if "competences" in details:
        verifiee = details["competences"] if details["competences"] is not None else 0.0
        classement["competences"] = part_verifiee * verifiee + (1 - part_verifiee) * VALEUR_NEUTRE
    base = sum(POIDS[c] * s for c, s in classement.items()) / sum(POIDS[c] for c in classement) if classement else 0.0
    ajuste = base * (0.5 + 0.5 * couv)
    niveau = ("observée" if obs_c else "référentielle" if ref_c else
              "non vérifiable" if "competences" in non_eval else "aucune" if p.competences else "sans objet")
    return ResultatV7(str(offre.get("id_offre")), round(100 * compat, 1), round(100 * couv, 1), round(100 * ajuste, 1),
                      {c: None if s is None else round(100 * s, 1) for c, s in details.items()}, via,
                      sorted(obs_c), sorted(ref_c), sorted(non_verif), offre_seule, non_eval, niveau, couverture_info,
                      v6.statut_offre(offre), offre, modalites, sorted(non_mentionnees))


def classer(p: ProfilV7, offres, ctx: Contexte, top: int = v6.TOP) -> list[ResultatV7]:
    exacts, proches = codes_metier(p.metier, ctx.appellations)
    res = []
    for o in offres:
        r = evaluer(p, o, ctx, exacts, proches)
        if r is None or r.score_ajuste <= 0:
            continue
        if "metier" in r.details and not r.details["metier"]:
            continue
        if "metier" not in r.details and p.competences:
            specifiques = [s for s in r.competences_observees_communes + r.competences_referentielles_communes
                           if ctx.types.get(s) != "savoir_etre" and s not in TRANSVERSALES_V7]
            if not specifiques:
                continue
        res.append(r)
    res.sort(key=lambda r: (-r.score_ajuste, -r.couverture, -v6._horodatage(r.offre.get("date_publication")), r.id_offre))
    return res[:top]


TRANSVERSALES_V7 = {"WR-autonomie", "WR-communication", "WR-travail-en-equipe", "WR-rigueur"}


def recommander(col, p: ProfilV7, ctx: Contexte, top: int = v6.TOP, limite: int = LIMITE_V7):
    p.valider(ctx.types)
    exacts, proches = codes_metier(p.metier, ctx.appellations)
    t = time.perf_counter()
    offres = list(col.find(filtre_recuperation(p, ctx, exacts, proches), CHAMPS)
                  .sort([("date_publication", -1), ("id_offre", 1)]).limit(limite + 1).max_time_ms(v6.DUREE_MAX_MS))
    tronquee = len(offres) > limite
    offres = offres[:limite]
    duree_recup = time.perf_counter() - t
    return classer(p, offres, ctx, top), len(offres), tronquee, {"codes_rome_exacts": sorted(exacts),
                                                                  "codes_rome_proches": sorted(proches),
                                                                  "recuperation_s": round(duree_recup, 2)}


def preuves(ctx: Contexte, id_offre: str, competences) -> list[str]:
    """Extraits de l'annonce qui justifient les compétences observées communes."""
    try:
        liste = ctx.preuves.loc[id_offre]
    except KeyError:
        return []
    voulues = set(competences)
    return [p for p in liste if p.split("|", 1)[0] in voulues]


def explication(r: ResultatV7, ctx: Contexte) -> str:
    lib = lambda ids: ", ".join(ctx.libelles.get(s, s) for s in ids)   # noqa: E731
    m = [f"Compatibilité {r.compatibilite:.1f}/100 sur {r.couverture:.1f} % (pondérés) des critères demandés ; "
         f"score de classement {r.score_ajuste:.1f}/100."]
    if r.metier_via:
        m.append(f"Métier : correspondance par {r.metier_via}.")
    explicites = [s for s in r.competences_observees_communes if r.modalites.get(s, {}).get("methode") != "nominale"]
    indices = [s for s in r.competences_observees_communes if s not in explicites]
    fac = [s for s in explicites if r.modalites.get(s, {}).get("modalite") in ("facultatif", "souhaite")]
    exig = [s for s in explicites if r.modalites.get(s, {}).get("modalite") == "exige"]
    if explicites:
        m.append("Compétences citées dans l'annonce et présentes dans votre profil : " + lib(explicites) + ".")
    if exig:
        m.append("Dont présentées comme exigées : " + lib(exig) + ".")
    if fac:
        m.append("Dont présentées comme souhaitées ou facultatives : " + lib(fac) + ".")
    if indices:
        m.append("Indices relevés dans l'annonce (forme proche du libellé, crédit partiel) : " + lib(indices) + ".")
    if r.competences_referentielles_communes:
        m.append("Compétences de la fiche métier ROME (non exigées explicitement par l'annonce) : "
                 + lib(r.competences_referentielles_communes) + ".")
    if r.competences_non_mentionnees:
        m.append("Non mentionnées dans la description de l'annonce : " + lib(r.competences_non_mentionnees) + ".")
    if r.competences_non_verifiables:
        m.append("Non vérifiables (annonce sans description, absentes de la fiche ROME) : "
                 + lib(r.competences_non_verifiables) + ".")
    if r.criteres_non_evaluables:
        m.append("Critères non évaluables : " + ", ".join(r.criteres_non_evaluables) + ".")
    m.append(f"Niveau de preuve des compétences : {r.niveau_preuve}. Statut : {r.statut}.")
    return " ".join(m)
