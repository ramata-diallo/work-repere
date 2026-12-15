"""Concordance des indicateurs entre l'export Parquet, MongoDB (requêtes de l'interface Streamlit),
les fichiers KPI et, si fourni, l'export de la page « Contrôle » de Power BI. Lecture seule.

Aucune valeur attendue n'est écrite dans ce script : chaque valeur est CALCULÉE indépendamment
dans chaque système, puis les systèmes sont comparés entre eux.

Usage, depuis le dossier du projet :
    py -I notebooks\\controle_concordance_powerbi.py [<export_power_bi.csv>]
L'export Power BI attendu (page « Contrôle », tableau exporté en CSV) a trois colonnes :
    indicateur ; dimension ; valeur     (ex. « offres_par_source ; la_bonne_alternance ; 12767 »)
Variables facultatives : MONGO_URI, MONGO_DB (sinon lues par config.py).
Code de retour : 0 si tous les systèmes concordent ET si Parquet, MongoDB et l'export Power BI
fournissent chacun tous les indicateurs de référence ; 1 sinon (export incomplet, mal formé,
valeur non entière, indicateur en double ou inconnu).
"""
import sys
from pathlib import Path

import pandas as pd
from pymongo import MongoClient

sys.stdout.reconfigure(encoding="utf-8")
RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src"), str(RACINE / "dashboard")]
import config  # noqa: E402
from requetes import filtre_mongo, indicateurs_mongo  # noqa: E402


def depuis_parquet(df: pd.DataFrame) -> dict:
    """Indicateurs de contrôle calculés avec pandas sur l'export."""
    v = {}
    v[("offres", "total")] = len(df)
    for s, n in df["source"].value_counts().items():
        v[("offres_par_source", s)] = int(n)
    for r, n in df["region"].dropna().value_counts().items():
        v[("offres_par_region", r)] = int(n)
    for m, n in df["mois"].dropna().value_counts().items():
        v[("offres_par_mois", m)] = int(n)
    v[("offres_statut_connu", "total")] = int(df["offre_active_au_fichier"].notna().sum())
    v[("offres_actives", "total")] = int(df["offre_active_au_fichier"].eq(True).sum())
    v[("offres_region_connue", "total")] = int(df["region"].notna().sum())
    v[("offres_contrat_connu", "total")] = int(df["contrat"].notna().sum())
    for c, n in df["contrat"].dropna().value_counts().items():
        v[("offres_par_contrat", c)] = int(n)
    v[("metiers_source_distincts", "total")] = int(df["metier"].nunique(dropna=True))
    v[("metiers_rome_distincts", "total")] = int(df["code_rome"].nunique(dropna=True))
    comp = df["competences"].map(lambda x: list(x) if x is not None else [])
    v[("offres_avec_competence", "total")] = int((comp.map(len) > 0).sum())
    for c, n in comp.explode().dropna().value_counts().items():
        v[("offres_par_competence", c)] = int(n)
    groupe = df["groupe_similaire"]
    v[("annonces_distinctes_apres_regroupement", "total")] = int(groupe.isna().sum() + groupe.nunique(dropna=True))
    # ── Ajouts après audit : statuts (partition, sources, segment), régions, dates, compétences, taux ──
    actif = df["offre_active_au_fichier"]
    # fillna(False) : avec le booléen nullable, eq() renvoie NA pour un statut vide et mask() traiterait NA comme vrai
    statut = (pd.Series("inconnues", index=df.index).mask(actif.eq(True).fillna(False), "actives")
              .mask(actif.eq(False).fillna(False), "hors_periode"))
    comptes = {
        "total": len(df), "actives": int(actif.eq(True).sum()), "hors_periode": int(actif.eq(False).sum()),
        "inconnues": int(actif.isna().sum()),
        "par_source_et_statut": {(s, st): int(n) for (s, st), n in df.groupby([df["source"], statut]).size().items()},
        "par_segment": {st: int(n) for st, n in statut.value_counts().items()},
        "region_connue": int(df["region"].notna().sum()),
        "par_region_affichage": {r: int(n) for r, n in df["region"].fillna(REGION_INCONNUE).value_counts().items()},
        "region_connue_par_affichage": {r: int(n) for r, n in df["region"].dropna().value_counts().items()},
        "mois_complets": int((df["periode_incomplete"].eq(False) & df["qualite_date_publication"].eq("renseignée")).sum()),
        "mois_complets_par_mois": {m: int(n) for m, n in df.loc[df["periode_incomplete"].eq(False)
                                                                  & df["qualite_date_publication"].eq("renseignée"), "mois"]
                                   .value_counts().items()},
        "mois_incomplets": int(df["periode_incomplete"].eq(True).sum()),
        "par_qualite_date": {q: int(n) for q, n in df["qualite_date_publication"].dropna().value_counts().items()},
        "occurrences_competences": int(comp.map(len).sum()),
        "offres_citant_competence": {c: int(n) for c, n in comp.explode().dropna().reset_index()
                                     .drop_duplicates().iloc[:, 1].value_counts().items()},
        "par_metier_rome": {m: int(n) for m, n in df["metier_rome"].dropna().value_counts().items()},
        "statut_connu": int(actif.notna().sum()), "contrat_connu": int(df["contrat"].notna().sum()),
        "avec_competence": int((comp.map(len) > 0).sum()),
        "metier_connu": int((df["metier"].notna() | df["code_rome"].notna()).sum()),
        "ville_renseignee": int(renseigne(df["ville"]).sum()), "employeur_renseigne": int(renseigne(df["entreprise"]).sum()),
    }
    v.update(indicateurs_ajoutes(comptes))
    natif, enrichi = renseigne(df["code_rome"]), renseigne(df["code_rome_enrichi"])
    v.update(indicateurs_rome({
        "natif": int(natif.sum()), "enrichi": int(enrichi.sum()), "global": int((natif | enrichi).sum()),
        "double": int((natif & enrichi).sum()), "total": len(df),
        "codes_enrichis": int(df["code_rome_enrichi"].nunique(dropna=True)),
        "global_par_source": {s: int(n) for s, n in df.loc[natif | enrichi, "source"].value_counts().items()},
        "enrichi_par_source": {s: int(n) for s, n in df.loc[enrichi, "source"].value_counts().items()},
        "par_methode": {m: int(n) for m, n in df["methode_rome_enrichi"].dropna().value_counts().items()},
        "par_confiance": {c: int(n) for c, n in df["confiance_rome_enrichi"].dropna().value_counts().items()},
        "par_metier": {m: int(n) for m, n in df["metier_rome_enrichi"].dropna().value_counts().items()},
    }))
    return v


def indicateurs_rome(c: dict) -> dict:
    """Couverture ROME sans double compte (code natif ou code déduit par la table validée).
    Les totaux sont toujours fournis, même nuls (CONVERT ( mesure + 0 ) dans Power BI) ; les répartitions n'ont
    que les effectifs non nuls."""
    v = {("offres_rome_natif", "total"): c["natif"], ("offres_rome_enrichi", "total"): c["enrichi"],
         ("offres_rome_global", "total"): c["global"], ("offres_double_code_rome", "total"): c["double"],
         ("metiers_rome_enrichis_distincts", "total"): c["codes_enrichis"],
         ("couverture_rome_globale_ppm", "total"): ppm(c["global"], c["total"])}
    for indicateur, cle in (("offres_rome_global_par_source", "global_par_source"),
                            ("offres_rome_enrichi_par_source", "enrichi_par_source"),
                            ("offres_rome_enrichi_par_methode", "par_methode"),
                            ("offres_rome_enrichi_par_confiance", "par_confiance"),
                            ("offres_par_metier_rome_enrichi", "par_metier")):
        v.update({(indicateur, d): n for d, n in c[cle].items() if n})
    return v


REGION_INCONNUE = "Non renseignée"            # libellé de Geographie[region_affichage] (Power Query)
LIBELLES_SEGMENT = {"actives": "Active à la date de référence", "hors_periode": "Hors période à la date de référence",
                    "inconnues": "Statut indisponible"}  # valeurs de Offres[statut_date_reference] (segment de statut)


def renseigne(serie: pd.Series) -> pd.Series:
    """Valeur présente et non vide (une chaîne vide n'est pas une information)."""
    return serie.notna() & serie.astype("string").str.len().fillna(0).gt(0)


def ppm(numerateur: int, denominateur: int) -> int:
    """Taux en parties par million, arrondi demi vers l'extérieur comme ROUND en DAX (entiers exacts)."""
    return (2 * numerateur * 1_000_000 + denominateur) // (2 * denominateur) if denominateur else 0


def indicateurs_ajoutes(c: dict) -> dict:
    """Indicateurs ajoutés après l'audit, à partir de comptages faits indépendamment dans chaque système.

    Les valeurs attendues ne sont pas écrites ici : elles découlent des définitions métier (catégories exclusives,
    part = offres de la région connue / offres à la région connue)."""
    v = {("offres_hors_periode", "total"): c["hors_periode"], ("offres_statut_inconnu", "total"): c["inconnues"],
         ("ecart_partition_statut", "total"): c["actives"] + c["hors_periode"] + c["inconnues"] - c["total"],
         ("offres_region_inconnue", "total"): c["total"] - c["region_connue"],
         ("offres_mois_complets", "total"): c["mois_complets"], ("offres_mois_incomplets", "total"): c["mois_incomplets"],
         ("offres_date_absente", "total"): c["par_qualite_date"].get("absente", 0),
         ("offres_datees_apres_collecte", "total"): c["par_qualite_date"].get("postérieure à la collecte", 0),
         ("occurrences_competences", "total"): c["occurrences_competences"]}
    v = {k: n for k, n in v.items() if n != 0 or k[0] == "ecart_partition_statut"}   # BLANK en DAX si l'ensemble est vide
    for (s, st), n in c["par_source_et_statut"].items():
        if n:
            v[("offres_par_source_et_statut", f"{s}|{st}")] = n
    for st, n in c["par_segment"].items():           # sous un segment, seule la catégorie du segment est non nulle
        if n:
            v[("statut_sous_segment", f"{LIBELLES_SEGMENT[st]}|{st}")] = n
    for r, n in c["par_region_affichage"].items():
        v[("offres_par_region_affichage", r)] = n
    parts = sum(c["region_connue_par_affichage"].get(r, 0) for r in c["par_region_affichage"])
    v[("parts_regionales_somme_ppm", "total")] = ppm(parts, c["region_connue"])
    for m, n in c["mois_complets_par_mois"].items():
        v[("offres_mois_complets_par_mois", m)] = n
    for q, n in c["par_qualite_date"].items():
        v[("offres_par_qualite_date", q)] = n
    for comp, n in c["offres_citant_competence"].items():
        v[("offres_citant_competence", comp)] = n
    for m, n in c["par_metier_rome"].items():
        v[("offres_par_metier_rome", m)] = n
    for cle, num in (("couverture_statut_ppm", "statut_connu"), ("couverture_geographique_ppm", "region_connue"),
                     ("couverture_contrat_ppm", "contrat_connu"), ("couverture_competences_ppm", "avec_competence"),
                     ("taux_metier_ppm", "metier_connu"), ("taux_ville_ppm", "ville_renseignee"),
                     ("taux_employeur_ppm", "employeur_renseigne")):
        v[(cle, "total")] = ppm(c[num], c["total"])
    return v


def depuis_mongo(col) -> dict:
    """Mêmes indicateurs dans MongoDB : requêtes de l'interface (indicateurs_mongo) et agrégations directes."""
    v = {}
    stats = indicateurs_mongo(col, filtre_mongo({}, ""))
    sources = stats["sources"]
    v[("offres", "total")] = sum(r["total"] for r in sources)
    for r in sources:
        v[("offres_par_source", r["_id"])] = r["total"]
    v[("offres_region_connue", "total")] = sum(r["region"] for r in sources)
    v[("offres_contrat_connu", "total")] = sum(r["contrat"] for r in sources)
    v[("offres_statut_connu", "total")] = sum(r["offre_active_au_fichier"] for r in sources)
    for r in stats["mois"]:
        v[("offres_par_mois", r["_id"])] = r["n"]
    v[("metiers_source_distincts", "total")] = stats["metiers"][0]["n"] if stats["metiers"] else 0
    v[("metiers_rome_distincts", "total")] = stats["metiers_rome"][0]["n"] if stats["metiers_rome"] else 0
    agreger = lambda champ: {r["_id"]: r["n"] for r in col.aggregate(
        [{"$match": {champ: {"$nin": [None, ""]}}}, {"$group": {"_id": "$" + champ, "n": {"$sum": 1}}}], allowDiskUse=True)}
    for r, n in agreger("region").items():
        v[("offres_par_region", r)] = n
    for c, n in agreger("contrat").items():
        v[("offres_par_contrat", c)] = n
    v[("offres_actives", "total")] = col.count_documents({"offre_active_au_fichier": True})
    v[("offres_avec_competence", "total")] = col.count_documents({"competences.0": {"$exists": True}})
    for r in col.aggregate([{"$unwind": "$competences"}, {"$group": {"_id": "$competences", "n": {"$sum": 1}}}], allowDiskUse=True):
        v[("offres_par_competence", r["_id"])] = r["n"]
    hors = col.count_documents({"groupe_similaire": {"$in": [None]}})
    groupes = next(col.aggregate([{"$match": {"groupe_similaire": {"$nin": [None, ""]}}},
                                  {"$group": {"_id": "$groupe_similaire"}}, {"$count": "n"}]), {"n": 0})["n"]
    v[("annonces_distinctes_apres_regroupement", "total")] = hors + groupes
    # ── Ajouts après audit (requêtes MongoDB indépendantes du Parquet) ──
    compter = col.count_documents
    noms_statut = {True: "actives", False: "hors_periode", None: "inconnues"}
    par_source_statut = {(r["_id"]["s"], noms_statut[r["_id"]["a"]]): r["n"] for r in col.aggregate(
        [{"$group": {"_id": {"s": "$source", "a": "$offre_active_au_fichier"}, "n": {"$sum": 1}}}], allowDiskUse=True)}
    par_affichage = {(r["_id"] if r["_id"] not in (None, "") else REGION_INCONNUE): r["n"] for r in col.aggregate(
        [{"$group": {"_id": "$region", "n": {"$sum": 1}}}], allowDiskUse=True)}
    complets = {"periode_incomplete": False, "qualite_date_publication": "renseignée"}
    segment = {}
    for (_, st), n in par_source_statut.items():
        segment[st] = segment.get(st, 0) + n
    comptes = {
        "total": col.count_documents({}), "actives": compter({"offre_active_au_fichier": True}),
        "hors_periode": compter({"offre_active_au_fichier": False}), "inconnues": compter({"offre_active_au_fichier": None}),
        "par_source_et_statut": par_source_statut, "par_segment": segment,
        "region_connue": compter({"region": {"$nin": [None, ""]}}),
        "par_region_affichage": par_affichage,
        "region_connue_par_affichage": {r: n for r, n in agreger("region").items()},
        "mois_complets": compter(complets),
        "mois_complets_par_mois": {r["_id"]: r["n"] for r in col.aggregate(
            [{"$match": complets}, {"$group": {"_id": "$mois", "n": {"$sum": 1}}}], allowDiskUse=True)},
        "mois_incomplets": compter({"periode_incomplete": True}),
        "par_qualite_date": {q: n for q, n in agreger("qualite_date_publication").items()},
        "occurrences_competences": next(col.aggregate([{"$unwind": "$competences"}, {"$count": "n"}]), {"n": 0})["n"],
        "offres_citant_competence": {r["_id"]: r["n"] for r in col.aggregate(
            [{"$unwind": "$competences"}, {"$group": {"_id": {"c": "$competences", "o": "$_id"}}},
             {"$group": {"_id": "$_id.c", "n": {"$sum": 1}}}], allowDiskUse=True)},
        "par_metier_rome": agreger("metier_rome"),
        "statut_connu": compter({"offre_active_au_fichier": {"$ne": None}}),
        "contrat_connu": compter({"contrat": {"$nin": [None, ""]}}),
        "avec_competence": compter({"competences.0": {"$exists": True}}),
        "metier_connu": compter({"$or": [{"metier": {"$nin": [None, ""]}}, {"code_rome": {"$nin": [None, ""]}}]}),
        "ville_renseignee": compter({"ville": {"$nin": [None, ""]}}),
        "employeur_renseigne": compter({"entreprise": {"$nin": [None, ""]}}),
    }
    v.update(indicateurs_ajoutes(comptes))
    natif, enrichi = {"code_rome": {"$nin": [None, ""]}}, {"code_rome_enrichi": {"$nin": [None, ""]}}
    par_source = lambda filtre: {r["_id"]: r["n"] for r in col.aggregate(
        [{"$match": filtre}, {"$group": {"_id": "$source", "n": {"$sum": 1}}}], allowDiskUse=True)}
    v.update(indicateurs_rome({
        "natif": compter(natif), "enrichi": compter(enrichi), "global": compter({"$or": [natif, enrichi]}),
        "double": compter({"$and": [natif, enrichi]}), "total": comptes["total"],
        "codes_enrichis": len(agreger("code_rome_enrichi")),
        "global_par_source": par_source({"$or": [natif, enrichi]}), "enrichi_par_source": par_source(enrichi),
        "par_methode": agreger("methode_rome_enrichi"), "par_confiance": agreger("confiance_rome_enrichi"),
        "par_metier": agreger("metier_rome_enrichi"),
    }))
    return v


def depuis_kpi(dossier: Path) -> dict:
    """Valeurs comparables présentes dans les fichiers KPI exportés par le pipeline."""
    v = {}
    mois = pd.read_csv(dossier / "offres_par_mois.csv", encoding="utf-8-sig", dtype={"mois": str})
    for r in mois.itertuples():
        v[("offres_par_mois", r.mois)] = int(r.nb_offres)
    comp = pd.read_csv(dossier / "completude.csv", encoding="utf-8-sig").set_index("champ")
    v[("offres", "total")] = int(comp.loc["titre", "nb_offres_total"])
    v[("offres_region_connue", "total")] = int(comp.loc["region", "nb_offres_renseignees"])
    v[("offres_contrat_connu", "total")] = int(comp.loc["contrat", "nb_offres_renseignees"])
    v[("offres_statut_connu", "total")] = int(comp.loc["offre_active_au_fichier", "nb_offres_renseignees"])
    rome = dossier / "couverture_rome_par_source.csv"
    if rome.exists():                        # indicateur ROME (absent des exports antérieurs à l'enrichissement)
        r = pd.read_csv(rome, encoding="utf-8-sig")
        for indicateur, colonne in (("offres_rome_natif", "nb_offres_rome_natif"), ("offres_rome_enrichi", "nb_offres_rome_enrichi"),
                                    ("offres_rome_global", "nb_offres_rome_global")):
            v[(indicateur, "total")] = int(r[colonne].sum())
        for ligne in r.itertuples():
            for indicateur, n in (("offres_rome_global_par_source", ligne.nb_offres_rome_global),
                                  ("offres_rome_enrichi_par_source", ligne.nb_offres_rome_enrichi)):
                if n:
                    v[(indicateur, ligne.source)] = int(n)
        m = pd.read_csv(dossier / "rome_enrichi_par_methode.csv", encoding="utf-8-sig")
        for indicateur, colonne in (("offres_rome_enrichi_par_methode", "methode_rome_enrichi"),
                                    ("offres_rome_enrichi_par_confiance", "confiance_rome_enrichi")):
            for d, n in m.groupby(colonne)["nb_offres"].sum().items():
                v[(indicateur, d)] = int(n)
        top = pd.read_csv(dossier / "offres_par_metier_rome_enrichi.csv", encoding="utf-8-sig")   # 20 premiers seulement
        for ligne in top.itertuples():
            v[("offres_par_metier_rome_enrichi", ligne.metier_rome_enrichi)] = int(ligne.nb_offres)
    return v


class ExportInvalide(ValueError):
    """L'export Power BI ne peut pas servir de preuve (format, valeurs ou doublons)."""


def depuis_power_bi(chemin: Path) -> dict:
    """Lit l'export de la page « Contrôle » et refuse tout export inexploitable (aucune valeur devinée)."""
    export = pd.read_csv(chemin, sep=None, engine="python", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    export.columns = [c.strip().lower() for c in export.columns]
    if list(export.columns) != ["indicateur", "dimension", "valeur"]:
        raise ExportInvalide(f"colonnes attendues indicateur ; dimension ; valeur, reçues : {list(export.columns)}")
    if export.empty:
        raise ExportInvalide("export vide")
    valeurs, erreurs = {}, []
    for n, r in enumerate(export.itertuples(), start=2):
        cle = (r.indicateur.strip(), r.dimension.strip())
        brut = str(r.valeur).replace(" ", "").replace(" ", "").replace(" ", "")
        if not cle[0] or not cle[1]:
            erreurs.append(f"ligne {n} : indicateur ou dimension vide")
        elif brut == "":
            erreurs.append(f"ligne {n} : valeur vide (BLANK dans le modèle) pour {cle}")
        elif not (brut.lstrip("-").isdigit() and brut.count("-") <= 1 and not brut.endswith("-")):
            erreurs.append(f"ligne {n} : valeur non entière « {r.valeur} » pour {cle}")
        elif cle in valeurs:
            erreurs.append(f"ligne {n} : indicateur en double {cle}")
        else:
            valeurs[cle] = int(brut)
    if erreurs:
        raise ExportInvalide("; ".join(erreurs[:10]) + (f" (+{len(erreurs) - 10})" if len(erreurs) > 10 else ""))
    return valeurs


def comparer(systemes: dict, complets: tuple = ("parquet", "mongodb", "power_bi")) -> dict:
    """Compare les systèmes. La référence est l'ensemble des indicateurs calculés sur le Parquet.

    Un système « complet » doit fournir TOUS les indicateurs de référence et aucun autre : un indicateur
    manquant ou inconnu est une anomalie (sinon un export incomplet passerait pour concordant).
    Les fichiers KPI ne couvrent qu'une partie des indicateurs : seules leurs valeurs présentes sont comparées.
    """
    reference = set(systemes["parquet"])
    cles = sorted(set().union(*systemes.values()))
    table = pd.DataFrame({nom: [vals.get(k) for k in cles] for nom, vals in systemes.items()},
                         index=pd.MultiIndex.from_tuples(cles, names=["indicateur", "dimension"]), dtype="Int64")
    concordant = table.apply(lambda ligne: ligne.dropna().nunique() <= 1, axis=1)
    manquants = {nom: sorted(reference - set(vals)) for nom, vals in systemes.items() if nom in complets}
    inattendus = {nom: sorted(set(vals) - reference) for nom, vals in systemes.items()}
    valide = bool(concordant.all()) and not any(manquants.values()) and not any(inattendus.values())
    return {"table": table, "ecarts": table[~concordant], "manquants": manquants, "inattendus": inattendus,
            "valide": valide}


def main():
    df = pd.read_parquet(config.CLEAN_FILE)
    with MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000) as client:
        systemes = {"parquet": depuis_parquet(df),
                    "mongodb": depuis_mongo(client[config.MONGO_DB][config.MONGO_COLLECTION]),
                    "kpi": depuis_kpi(config.KPI_DIR)}
    if len(sys.argv) > 1:
        try:
            systemes["power_bi"] = depuis_power_bi(Path(sys.argv[1]))
        except (ExportInvalide, OSError) as erreur:
            print(f"Export Power BI refusé : {erreur}")
            sys.exit(1)
    else:
        print("Aucun export Power BI fourni : seuls Parquet, MongoDB et KPI sont comparés.")
    r = comparer(systemes)
    table = r["table"]
    print(f"Indicateurs de référence (Parquet) : {len(systemes['parquet'])} ; lignes comparées : {len(table)}")
    print("Valeurs par système :", {nom: int(table[nom].notna().sum()) for nom in table.columns})
    for nom, liste in r["manquants"].items():
        print(f"Indicateurs manquants dans {nom} : {len(liste)}" + (f" ; ex. {liste[:5]}" if liste else ""))
    for nom, liste in r["inattendus"].items():
        if liste:
            print(f"Indicateurs inconnus de la référence dans {nom} : {len(liste)} ; ex. {liste[:5]}")
    print(f"Écarts de valeur : {len(r['ecarts'])}")
    if len(r["ecarts"]):
        print(r["ecarts"].to_string())
    print("Résultat :", "CONCORDANCE COMPLÈTE" if r["valide"] else "ÉCHEC (voir ci-dessus)")
    sys.exit(0 if r["valide"] else 1)


if __name__ == "__main__":
    main()
