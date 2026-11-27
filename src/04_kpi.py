"""Étape 4 : calculer les indicateurs et les exporter en CSV pour Power BI.

Sorties dans data/processed/kpi/ :
offres_par_metier, offres_par_ville, offres_par_contrat,
salaire_par_metier, competences_top, offres_par_mois,
couverture_metier_par_source et completude (taux de remplissage par champ) ;
si le métier ROME existe : offres_par_metier_rome et couverture_metier_rome_par_source.
Les KPI contrat et salaire indiquent aussi sur combien d'offres ils sont calculés
(nb_offres_renseignees sur nb_offres_total).
"""
import pandas as pd

from common import config, load_clean, taux_de_completude
from competences import compter_competences, extraire_competences


def calculer_kpi(df: pd.DataFrame) -> dict:
    """Retourne un dictionnaire {nom_du_kpi: DataFrame}."""
    kpi = {}

    total = len(df)
    metier = df.get("metier", pd.Series(pd.NA, index=df.index, dtype="string")).astype("string").str.strip()
    metier = metier.mask(metier.eq(""))
    kpi["offres_par_metier"] = (metier.value_counts().head(20).rename_axis("metier").reset_index(name="nb_offres")
                               .assign(nb_offres_renseignees=int(metier.notna().sum()), nb_offres_total=total))
    sources = df.get("source", pd.Series(pd.NA, index=df.index, dtype="string"))
    couverture = (metier.notna().groupby(sources, dropna=False).agg(
        nb_offres_renseignees="sum", nb_offres_total="size").rename_axis("source").reset_index())
    kpi["couverture_metier_par_source"] = couverture.assign(
        taux_pct=(100 * couverture["nb_offres_renseignees"] / couverture["nb_offres_total"]).round(3))
    # Métiers ROME (référentiel) : indicateurs SÉPARÉS des métiers fournis par les sources,
    # pour ne jamais mélanger deux nomenclatures dans un même KPI.
    if "metier_rome" in df:
        rome = df["metier_rome"].astype("string").str.strip()
        rome = rome.mask(rome.eq(""))
        kpi["offres_par_metier_rome"] = (rome.value_counts().head(20).rename_axis("metier_rome")
                                         .reset_index(name="nb_offres")
                                         .assign(nb_offres_renseignees=int(rome.notna().sum()), nb_offres_total=total))
        couverture_rome = (rome.notna().groupby(sources, dropna=False).agg(
            nb_offres_renseignees="sum", nb_offres_total="size").rename_axis("source").reset_index())
        kpi["couverture_metier_rome_par_source"] = couverture_rome.assign(
            taux_pct=(100 * couverture_rome["nb_offres_renseignees"] / couverture_rome["nb_offres_total"]).round(3))
    if "ville" in df:
        kpi["offres_par_ville"] = df["ville"].value_counts().head(20).rename_axis("ville").reset_index(name="nb_offres")
    if "contrat" in df:
        # part_pct : part PARMI les offres dont le contrat est renseigné (dénominateur affiché à côté)
        kpi["offres_par_contrat"] = (df["contrat"].value_counts(normalize=True).mul(100).round(1)
                                     .rename_axis("contrat").reset_index(name="part_pct")
                                     .assign(nb_offres_renseignees=int(df["contrat"].notna().sum()),
                                             nb_offres_total=total))
    if "salaire_moyen" in df:
        salaires_avec_metier = df["salaire_moyen"].where(metier.notna())
        sal = salaires_avec_metier.groupby(metier)
        kpi["salaire_par_metier"] = (sal.agg(nb_offres="count", salaire_median="median",
                                             salaire_min=lambda s: s.quantile(.25), salaire_max=lambda s: s.quantile(.75))
                                     .query("nb_offres >= 5").sort_values("salaire_median", ascending=False)
                                     .head(20).round(0).rename_axis("metier").reset_index()
                                     .assign(nb_offres_renseignees=int(salaires_avec_metier.notna().sum()),
                                             nb_offres_total=total))
    if "description" in df:
        if "competences" in df:
            comp = compter_competences(df["competences"], int(df["description"].notna().sum()))
        else:
            comp = extraire_competences(df["description"])
        kpi["competences_top"] = comp.head(15)
    if "mois" in df:
        kpi["offres_par_mois"] = df["mois"].value_counts().sort_index().rename_axis("mois").reset_index(name="nb_offres")

    kpi["completude"] = taux_de_completude(df)
    return kpi


def main():
    kpi = calculer_kpi(load_clean())
    config.KPI_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in kpi.items():
        table.to_csv(config.KPI_DIR / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"\n== {name} ==\n{table.head(5).to_string(index=False)}")
    print(f"\n{len(kpi)} KPI exportés dans {config.KPI_DIR}")


if __name__ == "__main__":
    main()
