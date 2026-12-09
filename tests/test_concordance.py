"""Contrôle de concordance Power BI : un export incomplet ou mal formé ne doit jamais être déclaré valide.

Aucun accès à MongoDB ni à Power BI : la comparaison est testée sur des valeurs synthétiques de test.
"""
import importlib.util
from pathlib import Path

import pytest

CHEMIN = Path(__file__).resolve().parents[1] / "notebooks" / "controle_concordance_powerbi.py"
spec = importlib.util.spec_from_file_location("controle_concordance_powerbi", CHEMIN)
concordance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(concordance)

REFERENCE = {("offres", "total"): 10, ("offres_par_source", "a"): 6, ("offres_par_source", "b"): 4}


def systemes(power_bi=None, mongodb=None, kpi=None):
    s = {"parquet": dict(REFERENCE), "mongodb": dict(REFERENCE if mongodb is None else mongodb),
         "kpi": {("offres", "total"): 10} if kpi is None else kpi}
    if power_bi is not None:
        s["power_bi"] = power_bi
    return s


def test_concordance_complete_valide():
    assert concordance.comparer(systemes(power_bi=dict(REFERENCE)))["valide"]


def test_export_power_bi_incomplet_refuse_meme_si_les_valeurs_presentes_concordent():
    incomplet = {("offres", "total"): 10}
    r = concordance.comparer(systemes(power_bi=incomplet))
    assert not r["valide"]
    assert r["manquants"]["power_bi"] == [("offres_par_source", "a"), ("offres_par_source", "b")]


def test_indicateur_inconnu_de_la_reference_refuse():
    r = concordance.comparer(systemes(power_bi={**REFERENCE, ("offres_par_source", "z"): 1}))
    assert not r["valide"] and r["inattendus"]["power_bi"] == [("offres_par_source", "z")]


def test_ecart_de_valeur_refuse():
    r = concordance.comparer(systemes(power_bi={**REFERENCE, ("offres", "total"): 11}))
    assert not r["valide"] and len(r["ecarts"]) == 1


def test_mongodb_incomplet_refuse_mais_kpi_partiel_accepte():
    assert not concordance.comparer(systemes(mongodb={("offres", "total"): 10}))["valide"]
    assert concordance.comparer(systemes(kpi={}))["valide"]


def ecrire(tmp_path, texte):
    chemin = tmp_path / "export.csv"
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def test_lecture_export_valide_avec_separateur_de_milliers(tmp_path):
    lu = concordance.depuis_power_bi(ecrire(tmp_path, "indicateur;dimension;valeur\noffres;total;340 311\n"))
    assert lu == {("offres", "total"): 340311}


@pytest.mark.parametrize("texte", [
    "indicateur;dimension\noffres;total\n",                                   # colonne manquante
    "indicateur;dimension;valeur\n",                                          # vide
    "indicateur;dimension;valeur\noffres;total;12,7\n",                       # valeur non entière
    "indicateur;dimension;valeur\noffres;total;\n",                           # valeur vide
    "indicateur;dimension;valeur\noffres;total;10\noffres;total;10\n",        # doublon
    "indicateur;dimension;valeur\n;total;10\n",                               # indicateur vide
])
def test_export_mal_forme_refuse(tmp_path, texte):
    with pytest.raises(concordance.ExportInvalide):
        concordance.depuis_power_bi(ecrire(tmp_path, texte))
