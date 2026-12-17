"""Construction reproductible du référentiel canonique de compétences V7.

Entrées (toutes locales) :
- dictionnaire historique des annonces (22 compétences, `competences.COMPETENCES`) ;
- lexique expérimental (51 règles en plus des 22, `lexique_metiers.REGLES`) ;
- ROME 4.0 v62 (France Travail) : savoirs (`referentiel_savoir`), savoir-faire et savoir-être
  (`referentiel_competence`), liens fiche ↔ compétence (`liens_rome_referentiels`), cœur de métier
  (`coherence_item`), appellations (`referentiel_appellation`).

Règles :
- identifiant officiel quand il existe (`ROME-S-<code OGR>` savoir, `ROME-C-<code OGR>` savoir-faire / savoir-être),
  sinon identifiant interne stable tiré du libellé (`WR-<libellé simplifié>`) ;
- deux entrées fusionnent seulement si leurs libellés sont identiques après normalisation (même texte = même
  notion) ; aucune fusion approchée. Priorité du libellé canonique : historique > lexique > savoir ROME >
  savoir-faire ROME ; toutes les provenances sont conservées ;
- un libellé ROME devient alias de détection s'il compte au plus `max_jetons_alias` mots utiles (les phrases
  longues du ROME ne se retrouvent presque jamais telles quelles dans une annonce : mesuré sur échantillon) ;
  les autres restent dans le référentiel comme compétences référentielles non détectables dans un texte ;
- ne deviennent pas alias : les noms de métiers (appellations ROME), les mots uniques hors langages, logiciels,
  langues, méthodes et expertises spécialisées (sauf acronymes), et les alias exclus après audit (homonymes,
  rubriques d'annonce), listés et justifiés dans `referentiels/v7/config_v7.json`.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from competences import COMPETENCES, _PATTERNS
from lexique_metiers import REGLES, RX, norm
from v7.extraction import Extracteur
from v7.normalisation import formes, sans_accents

VERSION = "referentiel-v7.3.1"
_PARENTHESES = re.compile(r"\s*\(([^)]*)\)")

CATEGORIES_HISTORIQUES = {
    "Python": "Numérique et données", "SQL": "Numérique et données", "Excel": "Bureautique",
    "Power BI": "Numérique et données", "Tableau": "Numérique et données", "Java": "Numérique et données",
    "JavaScript": "Numérique et données", "React": "Numérique et données", "Cloud (AWS/Azure/GCP)": "Numérique et données",
    "Docker": "Numérique et données", "Git": "Numérique et données", "Machine learning": "Numérique et données",
    "Spark": "Numérique et données", "MongoDB": "Numérique et données", "Anglais": "Langues",
    "Gestion de projet": "Organisation", "Communication": "Savoir-être", "Travail en équipe": "Savoir-être",
    "Autonomie": "Savoir-être", "Relation client": "Commerce et relation client",
    "Marketing digital": "Commerce et relation client", "Permis B": "Permis et habilitations",
}
TYPES_HISTORIQUES = {"Anglais": "langue", "Communication": "savoir_etre", "Travail en équipe": "savoir_etre",
                     "Autonomie": "savoir_etre", "Rigueur": "savoir_etre", "Permis B": "certification",
                     "Gestion de projet": "savoir_faire", "Relation client": "savoir_faire",
                     "Marketing digital": "savoir_faire"}
CATEGORIES_LEXIQUE = {
    "Comptabilité, gestion et administration": ["Comptabilité générale", "Saisie comptable", "Rapprochement bancaire",
        "Facturation", "Lettrage", "TVA", "Sage", "Tableaux croisés dynamiques", "Contrôle de gestion",
        "Gestion budgétaire", "Gestion de la paie", "Gestion du personnel", "Conduite d'entretien", "Sourcing",
        "Accueil du public", "Gestion de dossiers", "Gestion documentaire", "Rédaction de comptes rendus",
        "Traitement du courrier"],
    "Santé et soin": ["Soins infirmiers", "Soins d'hygiène", "Prélèvements sanguins", "Surveillance clinique",
                      "Administration des médicaments"],
    "Hôtellerie et restauration": ["Hygiène alimentaire", "Préparation culinaire", "Cuisson", "Dressage de plats"],
    "Commerce et relation client": ["Gestion des stocks", "Mise en rayon", "Encaissement", "Prospection", "Vente conseil"],
    "Formation et enseignement": ["Évaluation des acquis", "Conception pédagogique", "Animation de formation",
                                  "Gestion de classe"],
    "Transport et logistique": ["Conduite poids lourd", "Manutention", "Préparation de commandes"],
    "Industrie et maintenance": ["Maintenance préventive", "Maintenance corrective", "Lecture de plans", "Câblage",
                                 "Soudage", "Usinage", "Diagnostic de panne"],
    "Numérique et données": ["Analyse de données", "Visualisation de données", "Modélisation de données"],
    "Savoir-être": ["Rigueur"],
}
CATEGORIE_LEXIQUE = {nom: cat for cat, noms in CATEGORIES_LEXIQUE.items() for nom in noms}


VERBES_NON_RETIRES = {"faire", "etre", "être", "avoir"}   # « Faire preuve de … » : le reste n'est pas une notion


def slug(libelle: str) -> str:
    return "WR-" + "-".join(re.findall("[a-z0-9]+", sans_accents(libelle).lower().replace("+", "plus")))


def _csv(dossier: Path, nom: str) -> list[dict]:
    with open(dossier / f"unix_{nom}_v462_utf8.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def variantes_metier(libelle: str) -> list[str]:
    """« Commis / Commise de cuisine » → « Commis de cuisine », « Commise de cuisine »."""
    m = re.match(r"^(\S+) / (\S+)(.*)$", libelle.strip())
    if m:
        return [m.group(1) + m.group(3), m.group(2) + m.group(3)]
    return [p for p in libelle.split(" / ") if p.strip()]


def regles_historiques() -> dict:
    """Règles d'extraction reprises sans changement : 22 compétences des annonces (avec les règles de contexte du
    lexique pour « Tableau » et « Autonomie ») et 51 expressions du lexique expérimental."""
    regles = {}
    for nom, motif in _PATTERNS.items():
        regles[slug(nom)] = (motif, "brut")
    regles[slug("Tableau")] = (re.compile(r"\b(?:tableau (?:software|desktop|server|prep)|logiciel tableau)\b"), "norm")
    regles[slug("Autonomie")] = (
        re.compile(r"\bautonom(?:e|es|ie)\b(?! (?:des|du|de |dans la vie|fonctionnelle|financiere))"), "norm")
    for nom, motif in RX.items():
        regles[slug(nom)] = (motif, "norm")
    return regles


def construire(dossier_rome: Path, config: dict) -> tuple[list[dict], list[dict], dict]:
    """Renvoie (compétences, liens ROME → compétence, statistiques de construction)."""
    alias_exclus = config["alias_exclus"]
    mot_unique_ok = set(config["sous_categories_mot_unique"])
    max_jetons = config["max_jetons_alias"]
    # Appellations ROME (noms de métiers) : « Comptable », « Auxiliaire de vie » sont aussi des certifications ROME,
    # mais dans une annonce ils nomment le poste, pas une compétence détenue. Ils ne servent pas d'alias.
    metiers = {formes(f) for a in _csv(dossier_rome, "referentiel_appellation")
               for champ in ("libelle_appellation_court", "libelle_appellation_long") for f in variantes_metier(a[champ])}
    metiers |= {formes(f) for r in _csv(dossier_rome, "referentiel_code_rome") for f in variantes_metier(r["libelle_rome"])}
    entrees: dict[str, dict] = {}      # skill_id → entrée
    par_cle: dict[tuple, str] = {}     # libellé normalisé → skill_id
    stats = {"rome_savoirs": 0, "rome_competences": 0, "fusions": 0, "alias_exclus": 0, "alias_trop_longs": 0,
             "alias_secondaires": 0, "fusions_regle": 0,
             "alias_metier": 0, "alias_mot_general": 0, "alias_nominaux_ecartes": 0}

    regles = regles_historiques()

    def couvert_par_regle(libelle):
        """Compétence historique dont la règle reconnaît le libellé ROME en entier (« Esprit d'équipe » est
        reconnu par la règle « Travail en équipe ») : même notion, fusion plutôt que doublon."""
        versions = {"brut": libelle.strip(), "norm": norm(libelle)}
        for sid, (motif, version) in regles.items():
            m = motif.fullmatch(versions[version])
            if m and sid in entrees:
                return sid
        return None

    def ajouter(sid, libelle, categorie, type_, source, identifiant, statut, regle=None):
        cle = formes(libelle)
        if cle not in par_cle and statut == "officiel_rome":
            cible = couvert_par_regle(libelle)
            if cible:
                par_cle[cle] = cible
                stats["fusions_regle"] += 1
        if cle in par_cle:                       # même libellé normalisé : même notion, provenance ajoutée
            e = entrees[par_cle[cle]]
            e["source"].append(source)
            e["source_identifier"].append(identifiant)
            stats["fusions"] += 1
            return par_cle[cle]
        e = {"skill_id": sid, "canonical_label": libelle.strip(), "aliases": [], "aliases_nominaux": [], "category": categorie,
             "_sous_categorie": categorie.split(" / ", 1)[-1],
             "skill_type": type_, "source": [source], "source_identifier": [identifiant],
             "context_rules": regle or "", "validation_status": statut, "dictionary_version": VERSION}
        entrees[sid] = e
        par_cle[cle] = sid
        return sid

    for nom in COMPETENCES:
        ajouter(slug(nom), nom, CATEGORIES_HISTORIQUES[nom], TYPES_HISTORIQUES.get(nom, "technologie_outil"),
                "dictionnaire_historique", nom, "valide_historique",
                regle="expression régulière historique (competences.py)" + (
                    " ; contexte du lexique" if nom in ("Tableau", "Autonomie") else ""))
    for nom in REGLES:
        ajouter(slug(nom), nom, CATEGORIE_LEXIQUE[nom], TYPES_HISTORIQUES.get(nom, "savoir_faire"),
                "lexique_experimental_v1", nom, "valide_experimental", regle="expression régulière (lexique_metiers.py)")

    rome_vers_skill = {}
    for s in sorted(_csv(dossier_rome, "referentiel_savoir"), key=lambda r: int(r["code_ogr_savoir"])):
        stats["rome_savoirs"] += 1
        type_ = "certification" if s["categorie_savoir"] == "Certifications et habilitations" else "savoir"
        cat = s["categorie_savoir"] + (" / " + s["sous_categorie_savoir"] if s["sous_categorie_savoir"] else "")
        rome_vers_skill[s["code_ogr_savoir"]] = ajouter(
            f"ROME-S-{s['code_ogr_savoir']}", s["libelle_savoir"], cat, type_, "rome_v62_savoir",
            s["code_ogr_savoir"], "officiel_rome")
    for c in sorted(_csv(dossier_rome, "referentiel_competence"), key=lambda r: int(r["code_ogr"])):
        if c["nature"] != "Compétence":         # macro-compétences : regroupements, pas des compétences détectables
            continue
        stats["rome_competences"] += 1
        type_ = "savoir_etre" if c["cat_comp"].startswith("Savoir-être") else "savoir_faire"
        cat = c["cat_comp"] + (" / " + c["sous_cat_comp"] if c["sous_cat_comp"] else "")
        rome_vers_skill[c["code_ogr"]] = ajouter(f"ROME-C-{c['code_ogr']}", c["libelle_competence"], cat, type_,
                                                 "rome_v62_competence", c["code_ogr"], "officiel_rome")

    # Alias de détection (les entrées historiques sont détectées par leurs règles, pas par alias).
    alias: dict[tuple, str] = {}
    for sid, e in entrees.items():
        if e["validation_status"] != "officiel_rome":
            continue
        brut = e["canonical_label"]
        candidats = [brut]
        nominal = None
        sans_par = _PARENTHESES.sub("", brut).strip()
        if sans_par and sans_par != brut:
            candidats.append(sans_par)
            for contenu in _PARENTHESES.findall(brut):           # acronyme entre parenthèses : « (HACCP) »
                if re.fullmatch(r"[A-Z0-9][A-Z0-9\-\.]{1,9}", contenu.strip()):
                    candidats.append(contenu.strip())
        if len(formes(sans_par or brut)) > max_jetons:
            # Libellé long : son acronyme n'est gardé que s'il compte au moins 4 caractères (« AFGSU », « CACES ») ;
            # les sigles de 2-3 lettres sont trop ambigus (« CDI » du centre de documentation = contrat).
            candidats = [brut] + [a for a in candidats[2:] if len(re.sub(r"[^A-Z0-9]", "", a)) >= 4]
        if e["skill_type"] == "savoir_faire":
            # Forme nominale d'un savoir-faire à l'infinitif : « Alimenter un tableau de bord » → « tableau de bord ».
            # Gardée seulement si le reste compte au moins 2 mots utiles (un nom seul serait trop général).
            m = re.match(r"^(\w+(?:er|ir|re))\s+(.*)$", sans_par or brut)
            if m and m.group(1).lower() not in VERBES_NON_RETIRES and 2 <= len(formes(m.group(2))) <= max_jetons:
                if not couvert_par_regle(m.group(2)):
                    candidats.append(m.group(2))
                    nominal = m.group(2)
                else:
                    # « Organiser le travail des équipes » → « travail des équipes » serait reconnu comme
                    # « Travail en équipe » (autre notion, règle historique) : forme nominale non retenue.
                    stats["alias_nominaux_ecartes"] += 1
        for i, texte in enumerate(candidats):
            cle = formes(texte)
            if not cle:
                continue
            if i > 0 and cle in par_cle and par_cle[cle] != sid:
                continue                          # alias secondaire = libellé d'une autre notion : pas d'usurpation
            if len(cle) > max_jetons:
                stats["alias_trop_longs"] += 1
                continue
            if len(cle) == 1 and len(cle[0]) < 3:
                continue
            if cle in metiers:
                stats["alias_metier"] += 1
                continue
            acronyme = bool(re.search(r"[A-Z].*[A-Z]|\d", texte.strip()[1:]))
            if len(cle) == 1 and not acronyme and e["_sous_categorie"] not in mot_unique_ok:
                stats["alias_mot_general"] += 1     # « Finance », « Sacs », « Décoration » : trop généraux seuls
                continue
            texte_cle = " ".join(cle)
            if texte_cle in alias_exclus:
                stats["alias_exclus"] += 1
                continue
            if cle in alias and alias[cle] != sid:
                continue                          # alias secondaire déjà pris par une autre notion : pas de fusion
            alias[cle] = sid
            e["aliases"].append(texte_cle)
            if texte == nominal:
                # Forme nominale : indice d'activité, pas libellé officiel. Non utilisée sur les intitulés de poste
                # (« Responsable de service » nomme le poste, pas « Conseiller des responsables de service »).
                e["aliases_nominaux"].append(texte_cle)
            stats["alias_secondaires"] += i > 0

    liens = []
    coeur = {(r["code_rome"], r["code_ogr"]) for r in _csv(dossier_rome, "coherence_item") if r["coeur_metier"]}
    for r in _csv(dossier_rome, "liens_rome_referentiels"):
        sid = rome_vers_skill.get(r["code_ogr"])
        if sid:
            liens.append({"code_rome": r["code_rome"], "skill_id": sid, "code_ogr": r["code_ogr"],
                          "coeur_metier": (r["code_rome"], r["code_ogr"]) in coeur})
    competences = sorted(entrees.values(), key=lambda e: e["skill_id"])
    for e in competences:
        e["aliases"] = sorted(set(e["aliases"]))
        e["aliases_nominaux"] = sorted(set(e["aliases_nominaux"]))
        e.pop("_sous_categorie")
        e["detectable"] = bool(e["aliases"]) or e["validation_status"] != "officiel_rome"
    stats["competences"] = len(competences)
    stats["alias"] = len(alias)
    return competences, liens, stats


def extracteur(competences: list[dict]) -> Extracteur:
    alias, nominaux = {}, set()
    for e in competences:
        for a in e["aliases"]:
            alias.setdefault(tuple(a.split()), e["skill_id"])
        nominaux.update(tuple(a.split()) for a in e.get("aliases_nominaux") or ())
    ids = {e["skill_id"] for e in competences}
    regles = {sid: r for sid, r in regles_historiques().items() if sid in ids}
    return Extracteur(alias=alias, regles=regles, nominaux=frozenset(nominaux))


def charger_config(chemin: Path) -> dict:
    return json.loads(chemin.read_text(encoding="utf-8"))
