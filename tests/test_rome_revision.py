"""Règle de révision des décisions ROME après audit, et mesure de concordance des intitulés (données synthétiques)."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]


def charger(nom):
    spec = importlib.util.spec_from_file_location(nom, RACINE / "notebooks" / f"{nom}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


revision = charger("rome_revision_audit")


@pytest.fixture
def dossier(tmp_path):
    romeo = tmp_path / "romeo"
    source = romeo / "decisions_2026-12-12"
    source.mkdir(parents=True)
    pd.DataFrame({"identifiant": [f"CSP-000{i}" for i in range(1, 7)]}).to_csv(romeo / "feuille_validation.csv", index=False)
    (source / "lot01.txt").write_text(
        "0001|v|K1914|r|e|retirer malgré 100 %\n"
        "0002|v|K1401|ex|e|confirmé malgré 20 %\n"
        "0003|v|K2113|r|e|douteux à 95 %\n"
        "0004|v|M1604|ex|e|non revu à 85 %\n"
        "0005|v|J1506|ex|m|non revu à 90 %\n"
        "0006|a|||générique\n", encoding="utf-8")
    pd.DataFrame({"id_correspondance": [f"CSP-000{i}" for i in range(1, 6)],
                  "taux_concordance": [1.0, 0.2, 0.95, 0.85, 0.90]}).to_csv(tmp_path / "conc.csv", index=False)
    pd.DataFrame({"id_correspondance": ["CSP-0001", "CSP-0002", "CSP-0006"], "lot": ["x", "y", "z"],
                  "avis_auditeur": ["a_retirer", "confirme", "confirme"],
                  "motif_auditeur": ["intitulés étrangers à la fiche", "appellation officielle", "rester vide"]}
                 ).to_csv(tmp_path / "revue.csv", index=False)
    pd.DataFrame({"id_correspondance": ["CSP-0003"], "avis_auditeur": ["douteux"], "motif_auditeur": ["stagiaires"]}
                 ).to_csv(tmp_path / "contre.csv", index=False)
    return tmp_path


def executer(d):
    revision.main(d / "romeo" / "decisions_2026-12-12", d / "romeo" / "decisions_2026-12-14", d / "conc.csv",
                  d / "revue.csv", d / "contre.csv", d / "rapport.csv")
    lignes = (d / "romeo" / "decisions_2026-12-14" / "lot01.txt").read_text(encoding="utf-8").splitlines()
    return {l.split("|")[0]: l.split("|") for l in lignes}


def test_regle_de_revision(dossier):
    r = executer(dossier)
    assert r["0001"][1] == "a" and r["0001"][2] == ""          # avis « à retirer » : prime sur 100 % de concordance
    assert r["0002"][1:5] == ["v", "K1401", "ex", "e"]         # confirmé par la lecture : conservé malgré 20 %
    assert r["0003"][1:5] == ["v", "K2113", "r", "m"]          # douteux mais 95 % : conservé, confiance moyenne
    assert r["0004"][1] == "a" and "85 %" in r["0004"][-1]     # non revu et 85 % < 90 % : retiré
    assert r["0005"][1:5] == ["v", "J1506", "ex", "m"]         # 90 % : seuil atteint, confiance inchangée
    assert r["0006"] == ["0006", "a", "", "", "générique"]     # décision non validée recopiée telle quelle
    rapport = pd.read_csv(dossier / "rapport.csv", encoding="utf-8-sig").set_index("id_correspondance")
    assert rapport.loc["CSP-0004", "decision_apres"] == "a"
    assert rapport.loc["CSP-0003", "decision_apres"] == "v (confiance moyenne)"


def test_revision_n_ecrase_pas_un_jeu_existant(dossier):
    executer(dossier)
    with pytest.raises(SystemExit):
        executer(dossier)


def test_avis_contradictoires_refuses(dossier):
    pd.DataFrame({"id_correspondance": ["CSP-0001"], "avis_auditeur": ["confirme"], "motif_auditeur": ["autre"]}
                 ).to_csv(dossier / "contre.csv", index=False)
    with pytest.raises(ValueError):
        executer(dossier)


def test_date_du_jeu_de_decisions():
    table = charger("rome_table_correspondances")
    assert table.date_decisions(Path("x/decisions_2026-12-14")) == "2026-12-14"
    assert table.date_decisions(Path("x/autre")) == table.DATE_DECISION


def test_racines_ignorent_les_termes_generiques_et_les_accents():
    conc = charger("rome_concordance_intitules")
    assert conc.racines("Animatrice jeunesse - Mairie") == {"anima", "jeune"}
    assert conc.racines("Chargé de mission") == set()
    assert conc.racines("Éducateur spécialisé") == conc.racines("educateur specialise") == {"educa"}
