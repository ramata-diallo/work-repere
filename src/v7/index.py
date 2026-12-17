"""Couche de données dérivée du matching V7 : construction reproductible et chargement.

Sorties (dossier `data/processed/v7/`, non versionné ; le manifeste et la configuration suffisent à reconstruire) :
- `referentiel_competences.parquet` : compétences canoniques, alias, provenance, fréquences documentaires ;
- `rome_competences.parquet` : liens fiche ROME → compétence (compétences référentielles, cœur de métier) ;
- `offres_index_v7.parquet` : une ligne par offre du fichier de référence (340 311), compétences observées et preuve ;
- `manifeste_v7.json` : versions, paramètres, empreintes des entrées et des sorties, contrôles, durées.

MongoDB n'est ni lu ni modifié pendant la construction : l'entrée est le fichier nettoyé qui l'alimente
(`offres_clean.parquet`), dont l'empreinte est enregistrée. Aucune correspondance ROME n'est créée : le code ROME
de l'index est le code natif, à défaut le code déduit existant (`code_rome_enrichi`), avec son origine.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import pandas as pd

from v7 import referentiel as R
from v7.normalisation import VERSION as VERSION_NORMALISATION, cle

VERSION_PIPELINE = "index-v7.3.1"
COLONNES_SOURCE = ["id_offre", "source", "titre", "metier", "description", "code_rome", "code_rome_enrichi",
                   "methode_rome_enrichi", "competences"]
FICHIERS = {"referentiel": "referentiel_competences.parquet", "rome": "rome_competences.parquet",
            "index": "offres_index_v7.parquet", "manifeste": "manifeste_v7.json"}


class IndexInvalide(RuntimeError):
    pass


def empreinte_fichier(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def empreinte_contenu(df: pd.DataFrame) -> str:
    """Empreinte du contenu métier (indépendante des métadonnées du fichier Parquet)."""
    h = hashlib.sha256()
    for ligne in df.itertuples(index=False):
        h.update(json.dumps([list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v for v in ligne],
                            ensure_ascii=False, default=str).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def _origine_rome(natif, deduit) -> tuple[str | None, str]:
    if isinstance(natif, str) and natif:
        return natif, "natif"
    if isinstance(deduit, str) and deduit:
        return deduit, "deduit"
    return None, "absent"


def construire(chemin_offres: Path, dossier_rome: Path, chemin_config: Path, sortie: Path, journal=print) -> dict:
    debut = time.perf_counter()
    config = R.charger_config(chemin_config)
    durees = {}

    t = time.perf_counter()
    competences, liens, stats_ref = R.construire(dossier_rome, config)
    extracteur = R.extracteur(competences)
    durees["referentiel_s"] = round(time.perf_counter() - t, 1)
    journal(f"référentiel : {len(competences)} compétences, {len(extracteur.alias)} alias ({durees['referentiel_s']} s)")

    t = time.perf_counter()
    offres = pd.read_parquet(chemin_offres, columns=COLONNES_SOURCE)
    if offres["id_offre"].duplicated().any():
        raise IndexInvalide("identifiants d'offre en double dans le fichier source")
    offres = offres.sort_values("id_offre", kind="stable").reset_index(drop=True)
    journal(f"offres lues : {len(offres)}")

    lignes, df_desc, df_titre, facultatives = [], Counter(), Counter(), Counter()
    ecarts_historique = Counter()
    champs_enrichissement, modalites_comptees = Counter(), Counter()
    ids_historiques = {R.slug(n) for n in R.COMPETENCES}
    for i, o in enumerate(offres.itertuples(index=False)):
        titre = o.titre if isinstance(o.titre, str) else ""
        desc = o.description if isinstance(o.description, str) and o.description.strip() else ""
        obs_desc = extracteur.competences(desc) if desc else {}
        obs_titre = extracteur.competences(titre, nominaux=False) if titre else {}
        df_desc.update(obs_desc.keys())
        df_titre.update(obs_titre.keys())
        observees = sorted(set(obs_desc) | set(obs_titre))
        preuves = [f"{sid}|description|{oc.preuve}" for sid, oc in sorted(obs_desc.items())]
        preuves += [f"{sid}|titre|{oc.preuve}" for sid, oc in sorted(obs_titre.items()) if sid not in obs_desc]
        fac = sorted(sid for sid, oc in obs_desc.items() if oc.facultatif)
        # Modalité et méthode de chaque compétence observée : « sid|modalité|méthode » (méthode « nominale » =
        # forme nominale d'un savoir-faire, indice et non mention explicite du libellé).
        modalites = [f"{sid}|{oc.modalite}|{'nominale' if tuple(oc.alias.split()) in extracteur.nominaux else oc.methode}"
                     for sid, oc in sorted({**obs_titre, **obs_desc}.items())]
        facultatives.update(fac)
        champs_enrichissement["titre et description" if obs_titre and obs_desc else "description seule" if obs_desc
                              else "titre seul" if obs_titre else "aucun"] += 1
        modalites_comptees.update(m.split("|", 1)[1] for m in modalites)
        # Contrôle de non-régression : compétences historiques du champ `competences` (V6) retrouvées par la V7.
        v6 = {R.slug(c) for c in (o.competences if o.competences is not None else [])}
        v7 = set(obs_desc) & ids_historiques
        for sid in v6 - v7:
            ecarts_historique["v6_seulement:" + sid] += 1
        for sid in v7 - v6:
            ecarts_historique["v7_seulement:" + sid] += 1
        code, origine = _origine_rome(o.code_rome, o.code_rome_enrichi)
        couverture = ("description_et_rome" if desc and code else "description_seule" if desc
                      else "rome_sans_description" if code else "intitule_seul")
        lignes.append({"offer_id": o.id_offre, "source": o.source, "normalized_title": cle(titre),
                       "rome_code": code, "rome_origin": origine,
                       "rome_method": o.methode_rome_enrichi if origine == "deduit" else ("source" if code else None),
                       "observed_skill_ids": observees, "optional_skill_ids": fac, "skill_modalities": modalites,
                       "extraction_evidence": preuves, "information_coverage": couverture,
                       "dictionary_version": R.VERSION, "pipeline_version": VERSION_PIPELINE})
        if i and i % 50000 == 0:
            journal(f"  {i} offres traitées")
    index = pd.DataFrame(lignes)
    durees["extraction_s"] = round(time.perf_counter() - t, 1)
    journal(f"extraction : {durees['extraction_s']} s")

    # Fréquences documentaires et statut de validation des compétences ROME.
    n_desc = int((offres["description"].fillna("").str.strip() != "").sum())
    seuil = config["seuil_generique"]
    for e in competences:
        e["document_frequency_description"] = int(df_desc.get(e["skill_id"], 0))
        e["document_frequency_title"] = int(df_titre.get(e["skill_id"], 0))
        e["optional_mentions"] = int(facultatives.get(e["skill_id"], 0))
        if e["validation_status"] == "officiel_rome":
            if not e["detectable"]:
                e["validation_status"] = "officiel_referentiel_seulement"
            elif e["document_frequency_description"] / max(n_desc, 1) > seuil:
                e["validation_status"] = "officiel_generique"
            elif e["document_frequency_description"] + e["document_frequency_title"] > 0:
                e["validation_status"] = "officiel_observe"
            else:
                e["validation_status"] = "officiel_non_observe"
    referentiel = pd.DataFrame(competences)
    rome = pd.DataFrame(liens).sort_values(["code_rome", "skill_id"]).drop_duplicates(["code_rome", "skill_id"])

    controles = controler(index, referentiel, rome, offres, dossier_rome)

    sortie.mkdir(parents=True, exist_ok=True)
    # Manifeste d'une construction précédente retiré d'abord : jamais de manifeste décrivant d'autres fichiers.
    (sortie / FICHIERS["manifeste"]).unlink(missing_ok=True)
    referentiel.to_parquet(sortie / FICHIERS["referentiel"], index=False)
    rome.to_parquet(sortie / FICHIERS["rome"], index=False)
    t = time.perf_counter()
    index.to_parquet(sortie / FICHIERS["index"], index=False)
    durees["ecriture_index_s"] = round(time.perf_counter() - t, 1)
    t = time.perf_counter()
    charger(sortie, exiger_manifeste=False)       # relecture de contrôle, manifeste écrit ensuite
    durees["chargement_index_s"] = round(time.perf_counter() - t, 1)
    durees["total_s"] = round(time.perf_counter() - debut, 1)

    entrees = {"offres": {"chemin": chemin_offres.name, "sha256": empreinte_fichier(chemin_offres)},
               "config": {"chemin": chemin_config.as_posix().split("/")[-1], "sha256": empreinte_fichier(chemin_config)},
               "rome": {f.name: empreinte_fichier(f) for f in sorted(dossier_rome.glob("*.csv"))
                        if f.name.split("_v462")[0].removeprefix("unix_") in {
                            "referentiel_savoir", "referentiel_competence", "liens_rome_referentiels",
                            "coherence_item", "referentiel_appellation", "referentiel_code_rome"}}}
    sorties = {nom: {"fichier": f, "sha256": empreinte_fichier(sortie / f), "octets": (sortie / f).stat().st_size}
               for nom, f in FICHIERS.items() if nom != "manifeste"}
    sorties["referentiel"]["contenu_sha256"] = empreinte_contenu(referentiel)
    sorties["index"]["contenu_sha256"] = empreinte_contenu(index)
    sorties["rome"]["contenu_sha256"] = empreinte_contenu(rome)

    statuts = referentiel["validation_status"].value_counts().to_dict()
    manifeste = {
        "pipeline_version": VERSION_PIPELINE, "dictionary_version": R.VERSION,
        "normalisation_version": VERSION_NORMALISATION, "config": config, "entrees": entrees, "sorties": sorties,
        "statistiques": {
            "referentiel": stats_ref, "statuts": statuts,
            "competences_detectables": int(referentiel["detectable"].sum()),
            "alias": int(referentiel["aliases"].map(len).sum()),
            "offres": len(index), "offres_avec_description": n_desc,
            "offres_enrichies": int(index["observed_skill_ids"].map(len).gt(0).sum()),
            "offres_enrichies_par_source": index[index["observed_skill_ids"].map(len) > 0]["source"].value_counts().to_dict(),
            "couverture": index["information_coverage"].value_counts().to_dict(),
            "couverture_par_source": index.groupby(["source", "information_coverage"]).size()
                .unstack(fill_value=0).to_dict(orient="index"),
            "origine_rome": index["rome_origin"].value_counts().to_dict(),
            "mentions_observees": int(index["observed_skill_ids"].map(len).sum()),
            "competences_distinctes_observees": int(len(set(df_desc) | set(df_titre))),
            "liens_rome": len(rome),
            "ecarts_historique_v6": dict(sorted(ecarts_historique.items())),
            "champs_enrichissement": dict(sorted(champs_enrichissement.items())),
            "modalites_methodes": dict(sorted(modalites_comptees.items())),
            "alias_nominaux": int(referentiel["aliases_nominaux"].map(len).sum()),
        },
        "controles": controles, "durees": durees,
    }
    (sortie / FICHIERS["manifeste"]).write_text(json.dumps(manifeste, ensure_ascii=False, indent=1, default=str),
                                               encoding="utf-8")
    journal(f"index écrit ({durees['total_s']} s) ; contrôles : {controles}")
    return manifeste


def controler(index, referentiel, rome, offres, dossier_rome) -> dict:
    """Schéma, unicité, intégrité référentielle ; lève IndexInvalide au premier défaut bloquant."""
    erreurs = []
    if index["offer_id"].duplicated().any():
        erreurs.append("identifiants d'offre en double dans l'index")
    if set(index["offer_id"]) != set(offres["id_offre"]):
        erreurs.append("identifiants de l'index différents de ceux du fichier source")
    if referentiel["skill_id"].duplicated().any():
        erreurs.append("identifiants de compétence en double")
    connus = set(referentiel["skill_id"])
    inconnus = {s for liste in index["observed_skill_ids"] for s in liste} - connus
    if inconnus:
        erreurs.append(f"{len(inconnus)} compétences observées absentes du référentiel")
    if set(rome["skill_id"]) - connus:
        erreurs.append("liens ROME vers des compétences absentes du référentiel")
    codes = set(pd.read_csv(dossier_rome / "unix_referentiel_code_rome_v462_utf8.csv", dtype=str)["code_rome"])
    hors = set(index["rome_code"].dropna()) - codes
    if erreurs:
        raise IndexInvalide(" ; ".join(erreurs))
    return {"offres_index": len(index), "identifiants_uniques": True, "identifiants_identiques_source": True,
            "competences_observees_connues": True, "liens_rome_connus": True,
            "codes_rome_hors_referentiel_v62": sorted(hors)}


def charger(dossier: Path, versions_attendues: tuple[str, str] | None = None, exiger_manifeste: bool = True) -> dict:
    """Charge l'index ; refuse un index absent, incomplet ou d'une autre version."""
    manifeste_ = dossier / FICHIERS["manifeste"]
    for f in FICHIERS.values():
        if not (dossier / f).exists() and f != FICHIERS["manifeste"]:
            raise IndexInvalide(f"index V7 absent : {f}")
    if not manifeste_.exists() and exiger_manifeste:
        raise IndexInvalide("manifeste V7 absent : index non vérifiable (reconstruire : py construire_index_v7.py)")
    man = json.loads(manifeste_.read_text(encoding="utf-8")) if manifeste_.exists() else None
    attendu = versions_attendues or (VERSION_PIPELINE, R.VERSION)
    if man and (man["pipeline_version"], man["dictionary_version"]) != attendu:
        raise IndexInvalide(f"index V7 obsolète : {man['pipeline_version']} / {man['dictionary_version']}, "
                            f"attendu {attendu[0]} / {attendu[1]} (reconstruire : py construire_index_v7.py)")
    index = pd.read_parquet(dossier / FICHIERS["index"],
                            columns=["offer_id", "rome_code", "rome_origin", "observed_skill_ids",
                                     "optional_skill_ids", "skill_modalities", "extraction_evidence",
                                     "information_coverage"])
    ref = pd.read_parquet(dossier / FICHIERS["referentiel"])
    rome = pd.read_parquet(dossier / FICHIERS["rome"])
    par_rome: dict[str, set] = {}
    for code, sid in zip(rome["code_rome"], rome["skill_id"]):
        par_rome.setdefault(code, set()).add(sid)
    return {"index": index.set_index("offer_id"), "referentiel": ref.set_index("skill_id"),
            "rome": par_rome, "manifeste": man}
