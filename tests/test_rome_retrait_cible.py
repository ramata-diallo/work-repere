"""Sécurisation ciblée des rattachements ROME : retrait ou conservation des seuls libellés désignés (données synthétiques)."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rome_retrait_cible", RACINE / "notebooks" / "rome_retrait_cible.py")
retrait = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retrait)

SOURCE = (
    "0001|v|K1104|r|e|psychologue validé\n"
    "0002|v|J1304|r|e|auxiliaire validé\n"
    "0003|a|||ambigu\n"
    "0004|v|A1203|r|m|espaces verts validé\n"
)
IDENT = {f"000{i}": f"CSP-000{i}" for i in range(1, 5)}


def feuille(lignes):
    return pd.DataFrame(lignes, columns=["id_correspondance", "decision", "motif"]).set_index("id_correspondance")


@pytest.fixture
def source(tmp_path):
    d = tmp_path / "decisions_2026-12-14"
    d.mkdir()
    (d / "lot01.txt").write_text(SOURCE, encoding="utf-8")
    return d


def test_seuls_les_libelles_designes_changent(source, tmp_path):
    cible = tmp_path / "decisions_2026-12-15"
    f = feuille([("CSP-0001", "retirer", "spécialités séparées par le ROME"),
                 ("CSP-0002", "conserver", "confirmé par la contre-vérification")])
    rapport = retrait.appliquer(source, cible, f, IDENT, "15/12/2026")
    lignes = (cible / "lot01.txt").read_text(encoding="utf-8").splitlines()
    assert lignes[0] == "0001|a|||Retiré le 15/12/2026 (K1104 validé auparavant) : spécialités séparées par le ROME"
    assert lignes[1].startswith("0002|v|J1304|r|e|auxiliaire validé — Sécurisation du 15/12/2026 : conservé ;")
    assert lignes[2:] == SOURCE.splitlines()[2:]        # lignes non désignées recopiées à l'identique
    assert rapport["decision"].tolist() == ["retirer", "conserver"]


def test_aucun_nouveau_code_ni_libelle_non_valide(source, tmp_path):
    with pytest.raises(ValueError, match="pas validé"):
        retrait.appliquer(source, tmp_path / "c1", feuille([("CSP-0003", "conserver", "x")]), IDENT, "15/12/2026")
    with pytest.raises(ValueError, match="absents"):
        retrait.appliquer(source, tmp_path / "c2", feuille([("CSP-0009", "retirer", "x")]), {**IDENT}, "15/12/2026")
    assert not (tmp_path / "c1").exists() and not (tmp_path / "c2").exists()


def test_refuse_ecrasement_et_feuille_invalide(source, tmp_path):
    with pytest.raises(SystemExit):
        retrait.appliquer(source, source, feuille([("CSP-0001", "retirer", "x")]), IDENT, "15/12/2026")
    for lignes, message in [([("CSP-0001", "garder", "x")], "inconnues"),
                            ([("CSP-0001", "retirer", " ")], "motif vide"),
                            ([("CSP-0001", "retirer", "x"), ("CSP-0001", "conserver", "y")], "double")]:
        chemin = tmp_path / "feuille.csv"
        pd.DataFrame(lignes, columns=["id_correspondance", "decision", "motif"]).to_csv(chemin, index=False)
        with pytest.raises(ValueError, match=message):
            retrait.lire_feuille(chemin)
