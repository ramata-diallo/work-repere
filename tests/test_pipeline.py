"""Test de bout en bout sur data/sample (sans MongoDB)."""
import pytest

import config
from conftest import load_step


@pytest.fixture
def dossiers_temp(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", config.SAMPLE_DIR)
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(config, "CLEAN_FILE", tmp_path / "offres_clean.parquet")
    monkeypatch.setattr(config, "CLEAN_CSV", tmp_path / "offres_clean.csv")
    monkeypatch.setattr(config, "KPI_DIR", tmp_path / "kpi")
    return tmp_path


def test_pipeline_sur_echantillon(dossiers_temp):
    load_step("02_nettoyage.py").main()
    assert config.CLEAN_CSV.exists()

    from common import load_clean
    df = load_clean()
    assert 0 < len(df) < 42                       # les doublons ont été retirés
    assert df["id_offre"].is_unique
    assert df["contrat"].isin(["CDI", "CDD", "Alternance", "Stage", "Freelance", "Intérim", "Autre"]).all()

    kpi_mod = load_step("04_kpi.py")
    kpi = kpi_mod.calculer_kpi(df)
    for nom in ["offres_par_ville", "offres_par_contrat", "competences_top", "offres_par_mois"]:
        assert nom in kpi and not kpi[nom].empty, nom
    assert kpi["offres_par_metier"].empty
    assert kpi["couverture_metier_par_source"]["nb_offres_renseignees"].sum() == 0

    kpi_mod.main()
    assert len(list(config.KPI_DIR.glob("*.csv"))) == len(kpi)


def test_plateforme_lit_le_fichier_si_mongodb_inaccessible(dossiers_temp, monkeypatch):
    """Option A : la plateforme lit MongoDB, et se replie sur le fichier si la base est inaccessible."""
    load_step("02_nettoyage.py").main()
    monkeypatch.setattr(config, "MONGO_URI", "mongodb://localhost:1")   # adresse volontairement fausse
    from common import load_offres
    df, origine = load_offres()
    assert origine == "fichier (MongoDB inaccessible)"
    assert len(df) == 40
