"""Tests de la lecture des fichiers bruts (plusieurs sources aux formats différents)."""
import pytest

import config
from common import read_raw


@pytest.fixture
def deux_sources(tmp_path, monkeypatch):
    """Deux fichiers qui décrivent la même chose avec des noms de colonnes différents."""
    (tmp_path / "siteA__2026-11-16.csv").write_text(
        "title;company;city;id\nData Analyst;Alpha;Paris;A1\n", encoding="utf-8")
    (tmp_path / "siteB__2026-11-16.csv").write_text(
        "intitule;entreprise;ville;reference\nDéveloppeur web;Beta;Lyon;B1\n", encoding="utf-8")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    return tmp_path


def test_pas_de_colonnes_en_double(deux_sources):
    df = read_raw()
    assert not df.columns.duplicated().any(), list(df.columns)


def test_chaque_source_est_renommee(deux_sources):
    df = read_raw()
    assert df["titre"].tolist() == ["Data Analyst", "Développeur web"]
    assert df["entreprise"].tolist() == ["Alpha", "Beta"]


def test_la_source_est_tracee(deux_sources):
    df = read_raw()
    assert df["source"].tolist() == ["siteA", "siteB"]
    assert df["id_source"].tolist() == ["A1", "B1"]


def test_source_sans_titre_refusee(tmp_path, monkeypatch):
    (tmp_path / "mauvais.csv").write_text("foo;bar\n1;2\n", encoding="utf-8")
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    with pytest.raises(ValueError, match="titre"):
        read_raw()
