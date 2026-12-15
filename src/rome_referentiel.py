"""Référentiel ROME 4.0 complet (open data France Travail, fichiers CSV), lu et contrôlé.

Source officielle : archive « RefRomeCsv.zip » publiée par France Travail (Licence Ouverte), version indiquée
dans `version.txt`. Le dossier est désigné par `config.ROME_CSV_DIR` (variable WR_ROME_CSV_DIR) ; les fichiers
d'origine ne sont jamais modifiés.

Le module construit une table PAR FICHE (`fiches_rome`) : code, libellé, domaine professionnel, définition,
accès au métier, savoir-faire, savoirs, savoir-être professionnels, contextes de travail, mobilités. Ces
informations décrivent le métier en général : elles ne sont jamais recopiées dans une offre ni présentées comme
une exigence de l'employeur (voir docs/regles_nettoyage.md, « Enrichissement ROME »).

Contrôles bloquants : numéro de version attendu, effectifs (fiches, appellations) égaux à ceux de
l'arborescence principale déjà vérifiée par `common.metiers_rome`, mêmes codes et mêmes libellés de fiche.

Anomalie connue de la source : des apostrophes doublées (« l''analyse ») dans les textes. Elles sont remplacées
par une apostrophe simple ; le nombre de textes concernés est compté et renvoyé, jamais corrigé en silence.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

VERSION_ATTENDUE = "62"
FICHIERS = ("referentiel_code_rome", "referentiel_appellation", "texte", "coherence_item", "item",
            "referentiel_competence", "referentiel_savoir", "referentiel_contexte_travail", "rubrique_mobilite",
            "cr_gd_dp_appellations")
RUBRIQUES = {"1": "savoir_faire", "2": "savoir_etre", "3": "savoirs"}


class ReferentielRomeInvalide(ValueError):
    """Le référentiel ne correspond pas à la version ou aux effectifs attendus."""


def lire_version(dossier: Path) -> str:
    texte = (Path(dossier) / "version.txt").read_text(encoding="utf-8")
    trouve = re.search(r"Numero de version\s*:\s*(\d+)", texte)
    if not trouve:
        raise ReferentielRomeInvalide("ROME : numéro de version introuvable dans version.txt.")
    return trouve.group(1)


def _lire(dossier: Path, nom: str, version_fichier: str) -> pd.DataFrame:
    chemin = Path(dossier) / f"unix_{nom}_v4{version_fichier}_utf8.csv"
    if not chemin.is_file():
        raise ReferentielRomeInvalide(f"ROME : fichier attendu absent ({chemin.name}).")
    return pd.read_csv(chemin, dtype="string", keep_default_na=False).replace("", pd.NA)


def corriger_apostrophes(serie: pd.Series) -> tuple[pd.Series, int]:
    """Remplace les apostrophes doublées de la source ; renvoie la série et le nombre de textes modifiés."""
    modifies = serie.fillna("").str.contains("''", regex=False)
    return serie.str.replace("''", "'", regex=False), int(modifies.sum())


def _liste(groupe: pd.Series) -> list[str]:
    return sorted(dict.fromkeys(groupe.dropna()))


def charger(dossier: Path, fiches_arborescence: pd.Series | None = None,
            version: str = VERSION_ATTENDUE) -> dict:
    """Charge et contrôle le référentiel. Renvoie un dictionnaire :

    - `version` : numéro lu ;
    - `fiches` : DataFrame indexé par code de fiche (une ligne par fiche, listes de libellés) ;
    - `appellations` : DataFrame (code_ogr, libelle, code_rome, classification, peu_usite) ;
    - `anomalies` : décomptes des corrections documentées (apostrophes doublées).
    """
    lue = lire_version(dossier)
    if lue != version:
        raise ReferentielRomeInvalide(f"ROME : version {lue} lue, version {version} attendue.")
    t = {nom: _lire(dossier, nom, version) for nom in FICHIERS}

    codes = t["referentiel_code_rome"]
    app = t["referentiel_appellation"]
    if codes["code_rome"].duplicated().any() or app["code_ogr"].duplicated().any():
        raise ReferentielRomeInvalide("ROME : codes de fiche ou d'appellation en double.")
    if not codes["code_rome"].str.fullmatch(r"[A-N]\d{4}").all():
        raise ReferentielRomeInvalide("ROME : code de fiche non conforme.")
    if not app["code_rome"].isin(set(codes["code_rome"])).all():
        raise ReferentielRomeInvalide("ROME : appellation rattachée à une fiche inconnue.")
    if fiches_arborescence is not None:
        arbo = fiches_arborescence
        if set(codes["code_rome"]) != set(arbo.index):
            raise ReferentielRomeInvalide("ROME : les codes de fiche diffèrent de ceux de l'arborescence.")
        libelles = codes.set_index("code_rome")["libelle_rome"].reindex(arbo.index)
        if not libelles.eq(arbo).all():
            raise ReferentielRomeInvalide("ROME : des libellés de fiche diffèrent de ceux de l'arborescence.")

    anomalies = {}
    textes = t["texte"].copy()
    textes["libelle_texte"], anomalies["apostrophes_doublees_textes"] = corriger_apostrophes(textes["libelle_texte"])
    textes["position_phrase"] = pd.to_numeric(textes["position_phrase"])
    textes = textes.sort_values(["code_rome", "libelle_type_texte", "position_phrase"])

    def assembler(type_texte):
        sel = textes[textes["libelle_type_texte"] == type_texte]
        return sel.groupby("code_rome")["libelle_texte"].agg(lambda s: "\n".join(s.dropna()))

    # Domaine professionnel : lignes de type 2 (grand domaine + domaine) de l'arborescence CSV
    dom = t["cr_gd_dp_appellations"]
    dom = dom[dom["type_provenance"] == "2"].assign(code_dp=lambda d: d["code_grand_domaine"]
                                                    + d["code_domaine_professionnel"])
    libelle_dp = dom.set_index("code_dp")["intitule"]

    # Compétences et savoirs liés à chaque fiche (table de cohérence fiche -> item)
    item = t["item"]
    item["libelle"], anomalies["apostrophes_doublees_items"] = corriger_apostrophes(item["libelle"])
    liens = t["coherence_item"].merge(item, on="code_ogr", how="left")
    liens["nature"] = liens["code_rubrique"].map(RUBRIQUES)
    contextes = set(t["referentiel_contexte_travail"]["code_ogr"])
    liens.loc[liens["code_ogr"].isin(contextes), "nature"] = "contexte_travail"
    sans_nature = int(liens["nature"].isna().sum())
    if sans_nature:
        raise ReferentielRomeInvalide(f"ROME : {sans_nature} liens fiche -> item de nature inconnue.")
    liens["coeur_metier"] = liens["coeur_metier"].eq("Principale").fillna(False)

    fiches = codes.set_index("code_rome")[["libelle_rome", "code_ogr", "emploi_reglemente", "emploi_cadre",
                                          "code_rome_parent"]].copy()
    fiches["code_domaine_professionnel"] = fiches.index.str[:3]
    fiches["domaine_professionnel"] = fiches["code_domaine_professionnel"].map(libelle_dp)
    fiches["definition"] = assembler("definition")
    fiches["acces_metier"] = assembler("acces_metier")
    for nature in ("savoir_faire", "savoirs", "savoir_etre", "contexte_travail"):
        sel = liens[liens["nature"] == nature]
        fiches[nature] = sel.groupby("code_rome")["libelle"].agg(_liste)
        if nature == "savoir_faire":
            fiches["savoir_faire_coeur_metier"] = sel[sel["coeur_metier"]].groupby("code_rome")["libelle"].agg(_liste)
    mob = t["rubrique_mobilite"].copy()
    mob["numero_ordre"] = pd.to_numeric(mob["numero_ordre"])
    fiches["mobilites"] = mob.sort_values(["code_rome", "numero_ordre"]).groupby("code_rome")["code_rome_cible"].agg(list)
    fiches["appellations"] = app.groupby("code_rome")["libelle_appellation_long"].agg(_liste)
    for col in ("savoir_faire", "savoir_faire_coeur_metier", "savoirs", "savoir_etre", "contexte_travail",
                "mobilites", "appellations"):
        fiches[col] = fiches[col].map(lambda v: v if isinstance(v, list) else [])
    fiches["version_rome"] = version
    fiches.index.name = "code_rome"

    appellations = app.rename(columns={"libelle_appellation_long": "libelle"})[
        ["code_ogr", "libelle", "libelle_appellation_court", "code_rome", "classification", "peu_usite"]]
    return {"version": lue, "fiches": fiches, "appellations": appellations, "anomalies": anomalies}


def table_fiches(referentiel: dict) -> pd.DataFrame:
    """Table plate des fiches (une ligne par fiche), prête pour le Parquet et MongoDB (collection rome_fiches)."""
    return referentiel["fiches"].reset_index()
