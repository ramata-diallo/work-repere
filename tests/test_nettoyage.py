"""Tests unitaires des règles de nettoyage."""
import math

import pandas as pd
import pytest

from conftest import load_step

nettoyage = load_step("02_nettoyage.py")


@pytest.mark.parametrize("texte, attendu", [
    ("35 000 - 45 000 € par an", (35_000, 45_000)),
    ("40k - 50k € / an", (40_000, 50_000)),
    ("2 500 € par mois", (30_000, 30_000)),
    ("12 € de l'heure", (12 * 1607, 12 * 1607)),
    ("45 000 € par an, 35 heures", (45_000, 45_000)),   # « heures » ne doit pas déclencher l'horaire
])
def test_parse_salaire(texte, attendu):
    assert nettoyage.parse_salaire_texte(texte) == attendu


@pytest.mark.parametrize("texte", [None, "", "Selon profil"])
def test_parse_salaire_absent(texte):
    lo, hi = nettoyage.parse_salaire_texte(texte)
    assert math.isnan(lo) and math.isnan(hi)


def test_clean_contrat():
    s = pd.Series(["CDI", "contrat en alternance", "Intérim", "Mission freelance", "Autre chose", None])
    assert nettoyage.clean_contrat(s).tolist()[:5] == ["CDI", "Alternance", "Intérim", "Freelance", "Autre"]


def test_clean_titre_retire_hf_et_garde_sigles():
    s = pd.Series(["Data Analyst (H/F)", "assistant RH F/H", "  développeur   web  "])
    assert nettoyage.clean_titre(s).tolist() == ["Data Analyst", "Assistant RH", "Développeur web"]


def test_clean_ville_retire_codes_postaux():
    s = pd.Series(["Paris 75011", "Lyon (69)", "Créteil - 94", "nantes"])
    assert nettoyage.clean_ville(s).tolist() == ["Paris", "Lyon", "Créteil", "Nantes"]


def test_clean_ville_arrondissement_cedex_et_trait_d_union():
    """Bug J, vu sur le fichier Région Île-de-France : « PARIS 15EME » devenait « Pariseme »."""
    s = pd.Series(["PARIS 15EME", "Paris 1er", "Lyon 3e", "MEAUX CEDEX", "Saint-Ouen", "SAINT OUEN"])
    assert nettoyage.clean_ville(s).tolist() == ["Paris", "Paris", "Lyon", "Meaux", "Saint Ouen", "Saint Ouen"]


def test_salaires_aberrants_ecartes():
    df = pd.DataFrame({"salaire_texte": ["5 € par an", "40 000 €", "900 000 €"]})
    out = nettoyage.clean_salaires(df)
    assert out["salaire_min"].isna().tolist() == [True, False, True]


def test_identifiant_stable_meme_si_l_ordre_change():
    df = pd.DataFrame({"source": ["siteA", "siteA"], "titre": ["Data analyst", "Développeur web"],
                       "entreprise": ["Alpha", "Beta"], "ville": ["Paris", "Lyon"]})
    ids_1 = nettoyage.nettoyer(df).set_index("titre")["id_offre"]
    ids_2 = nettoyage.nettoyer(df.iloc[::-1]).set_index("titre")["id_offre"]
    assert ids_1.to_dict() == ids_2.to_dict()


def test_identifiant_source_plus_id_d_origine():
    df = pd.DataFrame({"source": ["siteA", "siteB"], "id_source": ["123", "123"],
                       "titre": ["Data analyst", "Data analyst"], "entreprise": ["Alpha", "Beta"]})
    out = nettoyage.nettoyer(df)
    assert out["id_offre"].tolist() == ["siteA:123", "siteB:123"]   # même id d'origine, sources différentes


def test_deux_vraies_offres_a_dates_differentes_sont_gardees():
    df = pd.DataFrame({"titre": ["Data analyst"] * 2, "entreprise": ["Alpha"] * 2, "ville": ["Paris"] * 2,
                       "date_publication": ["01/11/2026", "15/11/2026"]})
    assert len(nettoyage.nettoyer(df)) == 2


def test_doublons_supprimes_sont_traces():
    df = pd.DataFrame({"source": ["siteA", "siteA", "siteB"], "id_source": ["1", "1", "9"],
                       "titre": ["Data analyst"] * 3, "entreprise": ["Alpha"] * 3, "ville": ["Paris"] * 3,
                       "date_publication": ["01/11/2026"] * 3})
    out, supprimes = nettoyage.nettoyer(df, avec_rapport=True)
    assert len(out) == 1
    assert supprimes["regle_doublon"].tolist() == ["meme_identifiant", "meme_offre_autre_source"]
    assert supprimes["doublon_de"].tolist() == ["siteA:1", "siteA:1"]     # l'offre conservée à leur place


def _deux_offres(**differences):
    """Deux offres identiques (titre, entreprise, ville, date), sur deux sources ; on change ce qu'on veut."""
    base = {"source": ["siteA", "siteB"], "id_source": ["1", "2"], "titre": ["Data analyst"] * 2,
            "entreprise": ["Alpha"] * 2, "ville": ["Paris"] * 2, "date_publication": ["01/11/2026"] * 2}
    base.update(differences)
    return nettoyage.nettoyer(pd.DataFrame(base))


def test_meme_source_identifiants_differents_conservees():
    """Le cas réel des deux stages de la Région Île-de-France : deux références, deux offres."""
    assert len(_deux_offres(source=["siteA", "siteA"])) == 2


def test_autre_source_meme_offre_supprimee():
    assert len(_deux_offres()) == 1


def test_autre_source_entreprise_differente_conservees():
    assert len(_deux_offres(entreprise=["Alpha", "Beta"])) == 2


def test_autre_source_ville_absente_conservees():
    """Dans le doute (une information manque), on garde les deux offres."""
    assert len(_deux_offres(ville=[None, None])) == 2


def test_autre_source_descriptions_differentes_conservees():
    assert len(_deux_offres(description=["Analyse SQL et Power BI", "Gestion de la paie"])) == 2


def test_autre_source_une_seule_description_conservees():
    assert len(_deux_offres(description=["Analyse SQL et Power BI", None])) == 2


def test_autre_source_meme_description_mise_en_forme_differente_supprimee():
    """Même texte, autre ponctuation et autres majuscules : c'est la même description."""
    assert len(_deux_offres(description=["Analyse SQL, Power BI.", "analyse sql  power bi"])) == 1


def test_nettoyer_supprime_doublons_et_cree_id():
    df = pd.DataFrame({
        "titre": ["Data Analyst (H/F)", "Data analyst", "Développeur web", None],
        "entreprise": ["Orange", "Orange", "SNCF", "X"],
        "ville": ["Paris 75011", "Paris", "Lyon", "Lille"],
    })
    out = nettoyage.nettoyer(df)
    assert len(out) == 2                         # 1 doublon + 1 titre manquant supprimés
    assert out["id_offre"].is_unique
