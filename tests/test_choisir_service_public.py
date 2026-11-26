"""Tests de la source Choisir le Service Public : adaptateur, lecture par morceaux, chargement par lots."""
import pandas as pd
import pytest

import adaptateurs
import config
from adaptateurs import adapter
from common import lire_une_source, taux_de_completude
from conftest import load_step

nettoyage = load_step("02_nettoyage.py")
chargement = load_step("03_chargement.py")

COLONNES = ["Organisme de rattachement", "Référence", "Versant", "Métier", "Nature de l'emploi",
            "Intitulé du poste", "Localisation du poste", "Lieu d'affectation", "Date de vacance de l'emploi",
            "Date de fin de publication par défaut", "Date de première publication", "Spécialisation",
            "Télétravail", "Employeur", "Catégorie", "Langues", "Lieu d'affectation (sans géolocalisation)",
            "Compétences attendues", "Nature de contrat"]


def offres():
    """4 lignes au format réel (valeurs inventées) : la 2e et la 4e sont la même offre éclatée (2 langues)."""
    lignes = [
        ["Conseils régionaux", "O0001", "Fonction Publique Territoriale", "Cuisinière / Cuisinier",
         "Emploi ouvert aux titulaires et aux contractuels", "Cuisinier (H/F)", "Creuse (23)",
         "La Valette : 23320 Saint-Vaury", "01/03/2206", "31/12/2026", "01/11/2026", "", "Oui",
         "Texte de présentation\nsur plusieurs lignes", "Catégorie C (employé)", "", "Saint-Vaury", "", ""],
        ["INRAE", "2025-1", "Fonction Publique de l'Etat", "Chargée / Chargé d'études", "Emploi ouvert uniquement aux contractuels",
         "Chargé d'études", "Cher (18 )", "", "", "01/02/2026", "15/01/2026", "", "Non", "", "Catégorie A (cadre)",
         "Anglais", "18000 Bourges", "SQL, Python", "CDD de 3 ans"],
        ["Hôpital", "H-9", "", "Infirmière / Infirmier", "", "Infirmier", "", "", "", "", "20/06/2026", "", "",
         "", "", "", "", "", "CDI"],
        ["INRAE", "2025-1", "Fonction Publique de l'Etat", "Chargée / Chargé d'études", "Emploi ouvert uniquement aux contractuels",
         "Chargé d'études", "Cher (18 )", "", "", "01/02/2026", "15/01/2026", "", "Non", "", "Catégorie A (cadre)",
         "Espagnol", "18000 Bourges", "SQL, Python", "CDD de 3 ans"],
    ]
    return pd.DataFrame(lignes, columns=COLONNES)


def adaptees():
    return adapter(offres(), "choisir_service_public", pd.Timestamp("2026-11-22"))


def test_les_7_champs_ajoutes_et_leur_source():
    df = adaptees()
    for champ in ["metier", "statut_emploi", "versant", "categorie", "date_fin_publication",
                  "offre_active_au_fichier", "teletravail"]:
        assert champ in df, champ
    assert df["metier"].iloc[0] == "Cuisinière / Cuisinier"
    assert df["categorie"].iloc[1] == "Catégorie A (cadre)"
    assert "niveau_etudes" not in df and "experience" not in df


def test_entreprise_organisme_et_date_de_premiere_publication():
    df = adaptees()
    assert df["entreprise"].tolist()[:2] == ["Conseils régionaux", "INRAE"]     # pas le texte « Employeur »
    assert df["date_publication"].iloc[0] == "01/11/2026"                         # pas la date de vacance (2206)


def test_departement_code_postal_ville():
    df = adaptees()
    assert df["departement"].tolist()[:2] == ["23", "18"]                         # « Cher (18 ) » compris
    assert pd.isna(df["departement"].iloc[2])
    assert df["code_postal"].tolist()[:2] == ["23320", "18000"]                   # adresse, sinon lieu simple
    assert df["ville"].iloc[0] == "Saint-Vaury"
    assert "region" not in df                                                     # non renseignée par la source


def test_offre_active_deduite_de_la_date_du_fichier():
    df = adaptees()
    assert df["offre_active_au_fichier"].iloc[0] == True      # fin 31/12/2026 >= 22/11/2026  # noqa: E712
    assert df["offre_active_au_fichier"].iloc[1] == False     # fin 01/02/2026 < 22/11/2026   # noqa: E712
    assert pd.isna(df["offre_active_au_fichier"].iloc[2])      # fin de publication absente


def test_offre_active_comptee_comme_deduite_dans_la_completude():
    df = adaptees().assign(source="choisir_service_public")
    c = taux_de_completude(df).set_index("champ").loc["offre_active_au_fichier"]
    assert c["nb_offres_deduites"] == 3 and c["nb_offres_collectees"] == 0
    assert c["origine"] == "déduite"


def test_offre_eclatee_retiree_par_la_regle_1_et_tracee():
    df = adaptees().assign(source="choisir_service_public")
    propres, supprimees = nettoyage.nettoyer(df, avec_rapport=True)
    assert len(propres) == 3
    assert supprimees["regle_doublon"].tolist() == [nettoyage.FRAGMENTS_CSP]
    assert supprimees["doublon_de"].tolist() == ["choisir_service_public:2025-1"]


def test_lecture_par_morceaux_identique_a_la_lecture_en_une_fois(tmp_path, monkeypatch):
    fichier = tmp_path / "choisir_service_public__2026-11-22.csv"
    offres().to_csv(fichier, sep=";", index=False, encoding="utf-8")
    monkeypatch.setitem(adaptateurs.LECTURE_PAR_MORCEAUX, "choisir_service_public",
                        {"sep": ";", "lignes_par_morceau": 1})          # 4 morceaux d'une ligne
    par_morceaux = lire_une_source(fichier)
    monkeypatch.delitem(adaptateurs.LECTURE_PAR_MORCEAUX, "choisir_service_public")
    en_une_fois = lire_une_source(fichier)
    pd.testing.assert_frame_equal(par_morceaux, en_une_fois)
    assert (par_morceaux["source"] == "choisir_service_public").all()
    assert par_morceaux["offre_active_au_fichier"].tolist()[:2] == [True, False]   # date lue dans le nom


def test_chargement_par_lots_couvre_toutes_les_lignes_une_fois():
    df = pd.DataFrame({"id_offre": [f"x:{i}" for i in range(12_345)]})
    tranches = list(chargement.lots(df, 5_000))
    assert [len(t) for t in tranches] == [5_000, 5_000, 2_345]
    assert pd.concat(tranches)["id_offre"].tolist() == df["id_offre"].tolist()


def test_region_idf_utilise_le_meme_champ_categorie(tmp_path):
    df = adapter(pd.DataFrame({"ref": ["1"], "Titre du poste": ["Cuisinier"], "Catégorie": ["C"]}), "region_idf")
    assert df["categorie"].tolist() == ["C"] and "categorie_fonction_publique" not in df


def test_categories_normalisees_et_valeurs_source_preservees():
    valeurs = pd.Series(["Catégorie A (cadre)", "A", "Catégorie A+ (Encadrement)", "B", "C", "Stage", "Apprenti", None])
    attendu = pd.Series(["A", "A", "A+", "B", "C", pd.NA, pd.NA, pd.NA], dtype="string")
    pd.testing.assert_series_equal(nettoyage.clean_categorie(valeurs), attendu, check_names=False)
    propres = nettoyage.nettoyer(adaptees().assign(source="choisir_service_public"))
    assert propres["categorie_source"].iloc[1] == "Catégorie A (cadre)"


def test_reference_csp_divergente_declenche_une_erreur():
    df = adaptees().assign(source="choisir_service_public")
    df.loc[3, "description"] = "Contenu différent"
    with pytest.raises(ValueError, match="divergent"):
        nettoyage.nettoyer(df)


def test_qualite_date_fin_et_bornes_de_publication():
    donnees = pd.concat([offres().iloc[[0]]] * 6, ignore_index=True)
    donnees["Date de première publication"] = ["22/11/2026"] * 4 + ["23/11/2026", ""]
    donnees["Date de fin de publication par défaut"] = [
        "22/11/2026", "", "11/31/2026", "21/11/2026", "23/11/2026", "23/11/2026"]
    df = adapter(donnees, "choisir_service_public", pd.Timestamp("2026-11-22"))
    assert df["qualite_date_fin_publication"].tolist() == [
        "lisible", "absente", "illisible", "incohérente", "lisible", "lisible"]
    assert df["offre_active_au_fichier"].dropna().tolist() == [True, False]
    assert df["offre_active_au_fichier"].isna().tolist() == [False, True, True, True, False, True]


def test_referentiel_bmo_et_codes_hors_couverture(tmp_path):
    from common import regions_bmo

    classeur = tmp_path / "bmo.xlsx"
    table = pd.DataFrame({"Dept": ["23", "23", "2a"], "REG": ["75", "75", "94"],
                          "NOM_REG": ["Nouvelle-Aquitaine", "Nouvelle-Aquitaine", "Corse"]})
    table.to_excel(classeur, sheet_name="BMO_2026_open_data", index=False)
    bmo = regions_bmo(classeur)
    assert bmo.to_dict() == {"23": "Nouvelle-Aquitaine", "2A": "Corse"}
    fichier = tmp_path / "choisir_service_public__2026-11-22.csv"
    offres().to_csv(fichier, sep=";", index=False)
    assert lire_une_source(fichier, bmo)["region"].dropna().tolist() == ["Nouvelle-Aquitaine"]
    table.loc[1, ["REG", "NOM_REG"]] = ["94", "Corse"]
    table.to_excel(classeur, sheet_name="BMO_2026_open_data", index=False)
    with pytest.raises(ValueError, match="contradictoires"):
        regions_bmo(classeur)


def test_debut_par_defaut_intervient_dans_le_statut_historique():
    donnees = pd.concat([offres().iloc[[0]]] * 4, ignore_index=True)
    donnees["Date de début de publication par défaut"] = ["", "23/11/2026", "01/01/2027", "31/11/2026"]
    df = adapter(donnees, "choisir_service_public", pd.Timestamp("2026-11-22"))
    assert df["offre_active_au_fichier"].dropna().tolist() == [True, False]
    assert df["offre_active_au_fichier"].isna().tolist() == [False, False, True, True]
    assert df["qualite_date_fin_publication"].iloc[2] == "incohérente"


def test_kpi_metiers_et_couverture_par_source():
    df = adaptees().iloc[:3].assign(source="choisir_service_public")
    sans_metier = pd.DataFrame({"titre": ["Intitulé seul"], "source": ["region_idf"]})
    kpi = load_step("04_kpi.py").calculer_kpi(pd.concat([df, sans_metier], ignore_index=True))
    assert set(kpi["offres_par_metier"]["metier"]) == set(df["metier"])
    assert kpi["offres_par_metier"]["nb_offres_total"].tolist() == [4, 4, 4]
    assert kpi["offres_par_metier"]["nb_offres_renseignees"].tolist() == [3, 3, 3]
    assert kpi["couverture_metier_par_source"].set_index("source")["nb_offres_renseignees"].to_dict() == {
        "choisir_service_public": 3, "region_idf": 0}
