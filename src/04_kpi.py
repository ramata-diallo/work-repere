"""Étape 4 : calculer les 6 KPI et les exporter en CSV pour Power BI.

Sorties dans data/processed/kpi/ :
offres_par_metier, offres_par_ville, offres_par_contrat,
salaire_par_metier, competences_top, offres_par_mois,
et completude (taux de remplissage de chaque champ : le dénominateur des KPI).
Les KPI contrat et salaire indiquent aussi sur combien d'offres ils sont calculés
(nb_offres_renseignees sur nb_offres_total).
"""
import pandas as pd

from common import config, load_clean, taux_de_completude
from competences import extraire_competences


def calculer_kpi(df: pd.DataFrame) -> dict:
    """Retourne un dictionnaire {nom_du_kpi: DataFrame}."""
    kpi = {}

    if "titre" in df:
        kpi["offres_par_metier"] = df["titre"].value_counts().head(20).rename_axis("metier").reset_index(name="nb_offres")
    if "ville" in df:
        kpi["offres_par_ville"] = df["ville"].value_counts().head(20).rename_axis("ville").reset_index(name="nb_offres")
    total = len(df)
    if "contrat" in df:
        # part_pct : part PARMI les offres dont le contrat est renseigné (dénominateur affiché à côté)
        kpi["offres_par_contrat"] = (df["contrat"].value_counts(normalize=True).mul(100).round(1)
                                     .rename_axis("contrat").reset_index(name="part_pct")
                                     .assign(nb_offres_renseignees=int(df["contrat"].notna().sum()),
                                             nb_offres_total=total))
    if "titre" in df and df["salaire_moyen"].notna().any():
        sal = df.dropna(subset=["salaire_moyen"]).groupby("titre")["salaire_moyen"]
        kpi["salaire_par_metier"] = (sal.agg(nb_offres="count", salaire_median="median",
                                             salaire_min=lambda s: s.quantile(.25), salaire_max=lambda s: s.quantile(.75))
                                     .query("nb_offres >= 5").sort_values("salaire_median", ascending=False)
                                     .head(20).round(0).reset_index().rename(columns={"titre": "metier"})
                                     .assign(nb_offres_renseignees=int(df["salaire_moyen"].notna().sum()),
                                             nb_offres_total=total))
    if "description" in df:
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
