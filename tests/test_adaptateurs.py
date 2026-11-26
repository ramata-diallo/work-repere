"""Tests des adaptateurs par source (préparation des colonnes avant le renommage)."""
import pandas as pd
import pytest

import config
from adaptateurs import adapter
from common import read_raw
from conftest import load_step

nettoyage = load_step("02_nettoyage.py")


def offres_region_idf():
    """Trois offres au format du fichier Région Île-de-France (colonnes réelles, valeurs inventées)."""
    return pd.DataFrame({
        "ref": ["26-001", "26-002", "26-003"],
        "Titre du poste": ["Chef ou Cheffe cuisine", "Chargé de mission (H/F)", "Stagiaire RH"],
        "Nom de la collectivité": ["Région Île-de-France"] * 3,
        "Commune du lycée": ["VERSAILLES", "", ""],
        "Code postal du lycée": ["78000", "", ""],
        "Lieu de Travail": ["", "Saint-Ouen", ""],
        "Adresse lieu de travail": ["", "2, rue Simone Veil 93400 SAINT-OUEN", ""],
        "Localisation": ["78", "93", "75,77,78,91,92,93,94,95"],
        "Type de contrat": ["", "", "Stagiaire école"],
        "Date de mise en ligne": ["2026-11-02", "2026-10-15", "2026-11-20"],
        "Vos Missions (format texte)": ["Gérer la production des repas", "Piloter des projets", ""],
        "Votre Profil (format texte)": ["Maîtriser l'hygiène", "", "Bac+3"],
        "Catégorie": ["C", "A", "Stage"],
    })


def test_ville_du_lycee_sinon_lieu_de_travail():
    df = adapter(offres_region_idf(), "region_idf")
    assert df["ville"].tolist()[:2] == ["VERSAILLES", "Saint-Ouen"]
    assert pd.isna(df["ville"].iloc[2])                     # aucune des deux colonnes remplie


def test_code_postal_du_lycee_sinon_lu_dans_l_adresse():
    df = adapter(offres_region_idf(), "region_idf")
    assert df["code_postal"].tolist()[:2] == ["78000", "93400"]


def test_region_et_description():
    df = adapter(offres_region_idf(), "region_idf")
    assert (df["region"] == "Île-de-France").all()
    assert df["description"].iloc[0] == "Gérer la production des repas\n\nMaîtriser l'hygiène"
    assert df["description"].iloc[2] == "Bac+3"             # missions vides : pas de ligne blanche en tête


def test_contrat_vide_reste_vide_apres_nettoyage():
    """Une case vide ne doit pas devenir « Autre » : c'est une information absente, pas un autre contrat."""
    df = nettoyage.nettoyer(adapter(offres_region_idf(), "region_idf"))
    assert df["contrat"].isna().sum() == 2
    assert df.loc[df["titre"] == "Stagiaire RH", "contrat"].item() == "Stage"


def test_source_sans_adaptateur_inchangee():
    brut = pd.DataFrame({"title": ["Data Analyst"]})
    assert adapter(brut, "source_inconnue").equals(brut)


def test_fichier_region_idf_lu_de_bout_en_bout(tmp_path, monkeypatch):
    """Vrai format du fichier : UTF-8 avec BOM, séparateur « ; », texte sur plusieurs lignes."""
    offres_region_idf().to_csv(tmp_path / "region_idf__2026-11-24.csv", sep=";", index=False,
                               encoding="utf-8-sig")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    df = read_raw()
    assert df["titre"].tolist()[0] == "Chef ou Cheffe cuisine"
    assert (df["source"] == "region_idf").all()
    assert df["id_source"].tolist() == ["26-001", "26-002", "26-003"]


def test_completude_donne_le_denominateur():
    from common import taux_de_completude
    df = pd.DataFrame({"titre": ["A", "B", "C", "D"], "contrat": ["CDI", None, "", None]})
    c = taux_de_completude(df).set_index("champ")
    assert c.loc["titre", "nb_offres_renseignees"] == 4
    assert c.loc["contrat", "nb_offres_renseignees"] == 1          # case vide = non renseignée
    assert c.loc["contrat", "nb_offres_total"] == 4 and c.loc["contrat", "taux_pct"] == 25.0
    assert c.loc["salaire_moyen", "nb_offres_renseignees"] == 0    # colonne absente


def test_kpi_contrat_affiche_son_denominateur():
    """« Stage 80 % » doit dire qu'il est calculé sur 5 offres, pas sur toutes."""
    kpi = load_step("04_kpi.py").calculer_kpi(
        pd.DataFrame({"titre": ["A"] * 4, "contrat": ["Stage", "Stage", None, None], "salaire_moyen": [None] * 4}))
    contrat = kpi["offres_par_contrat"]
    assert contrat["part_pct"].tolist() == [100.0]
    assert contrat["nb_offres_renseignees"].tolist() == [2] and contrat["nb_offres_total"].tolist() == [4]


def test_dates_iso_et_francaises_bien_lues():
    """Bug I : une date ISO lue avec dayfirst=True inversait jour et mois, ou devenait vide."""
    dates = nettoyage.clean_date(pd.Series(["2026-11-02", "2026-10-15", "02/11/2026", "", None]))
    assert dates.dt.strftime("%Y-%m-%d").tolist()[:3] == ["2026-11-02", "2026-10-15", "2026-11-02"]
    assert dates.iloc[3:].isna().all()


def test_date_dans_le_futur_signalee():
    df = nettoyage.nettoyer(adapter(offres_region_idf(), "region_idf"))
    futures = nettoyage.offres_datees_dans_le_futur(df, aujourdhui="2026-11-10")
    assert futures["titre"].tolist() == ["Stagiaire RH"]      # publiée le 20/11, après le 10/11
