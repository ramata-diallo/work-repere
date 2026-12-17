"""Intégration V7.3.1 dans l'interface : compétences citées absentes du profil, catalogue par secteur, profils et CV
fictifs de démonstration. Contexte V7 synthétique : aucun index, aucune base, aucune API externe."""
import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api.main as m
from v7 import moteur
from v7.referentiel import slug

RACINE = Path(__file__).resolve().parents[1]


def ctx_synthetique():
    py, sql, compta = slug("Python"), slug("SQL"), slug("Comptabilité générale")
    offres = {
        "o1": ("M1811", "natif", ("S1", "S3", "S4", "S5", "S6", py), "description_et_rome",
               {"S3": ("exige", "alias"), "S4": ("facultatif", "alias"), "S5": ("mentionne", "nominale")}),
        "o2": ("M1203", "natif", (compta, "S6"), "description_et_rome", None),
        "o3": ("M1811", "deduit", (py, sql, "SE"), "description_et_rome", None),
    }
    libelles = {"S1": "Soins", "S2": "Hygiène", "S3": "Docker", "S4": "Git", "S5": "Pilotage", "S6": "Excel avancé",
                "SE": "Rigueur", "NX": "Non détectable", py: "Python", sql: "SQL", compta: "Comptabilité générale"}
    types = {k: ("savoir_etre" if k == "SE" else "savoir") for k in libelles}
    return moteur.Contexte(offres=offres, types=types, libelles=libelles, rome={"M1811": {"S2", "S3", "NX"}},
                           appellations={}, cles_libelles={k: v.lower() for k, v in libelles.items() if k != "NX"},
                           referentiel_lignes={k: {"skill_type": types[k], "category": "test"} for k in libelles})


@pytest.fixture
def client():
    m._contexte_v7.clear()
    m._contexte_v7["ctx"] = ctx_synthetique()
    with TestClient(m.app, raise_server_exceptions=False) as c:
        yield c
    m._contexte_v7.clear()


def doc(i):
    return {"id_offre": i, "titre": "Data engineer", "offre_active_au_fichier": True}


def test_citees_absentes_modalites_indices_et_rome_separes():
    ctx = ctx_synthetique()
    r = moteur.classer(moteur.ProfilV7(metier="data engineer", competences=("S1",)), [doc("o1")], ctx)[0]
    sortie = m._citees_absentes(ctx, r)
    assert [(c.skill_id, c.modalite, c.indice) for c in sortie] == [
        ("S3", "exige", False), ("S4", "facultatif", False), ("S6", "mentionne", False),
        (slug("Python"), "mentionne", False), ("S5", "mentionne", True)]
    assert "S2" not in {c.skill_id for c in sortie} and "S1" not in {c.skill_id for c in sortie}  # ROME, profil


def test_citees_absentes_sans_effet_sur_le_score():
    ctx = ctx_synthetique()
    p = moteur.ProfilV7(metier="data engineer", competences=("S1", "S3"))
    avant = [(r.id_offre, r.score_ajuste, r.compatibilite) for r in moteur.classer(p, [doc("o1"), doc("o3")], ctx)]
    for r in moteur.classer(p, [doc("o1"), doc("o3")], ctx):
        m._citees_absentes(ctx, r)
    assert [(r.id_offre, r.score_ajuste, r.compatibilite) for r in moteur.classer(p, [doc("o1"), doc("o3")], ctx)] == avant


def test_recommandation_v7_expose_le_champ():
    assert "competences_offre_non_declarees" in m.RecommandationV7.model_fields


def test_profils_banc_lus_depuis_le_script_de_comparaison():
    source = (RACINE / "notebooks" / "v7" / "comparer_variantes.py").read_text(encoding="utf-8")
    noeud = next(n for n in ast.parse(source).body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") == "PROFILS")
    m._contexte_v7.clear()
    assert m.profils_banc() == ast.literal_eval(noeud.value) and len(m.profils_banc()) == 10
    assert [p[0] for p in m.profils_banc()] == [s[3] for s in m.SECTEURS_V7]   # un secteur par profil du banc
    m._contexte_v7.clear()


def test_profils_demo_competences_connues_et_obligations(client):
    profils = {p["nom"]: p for p in client.get("/api/v7/profils-demo").json()}
    assert len(profils) == 10
    assert [c["skill_id"] for c in profils["Data"]["competences"]] == [slug("Python"), slug("SQL")]  # inconnues écartées
    assert profils["Commerce"]["contrat"] == "Alternance" and profils["Commerce"]["contrat_obligatoire"]
    assert profils["Restauration"]["region"] == "Bretagne" and profils["Restauration"]["region_obligatoire"]
    assert profils["Data"]["secteur"] == "Data et informatique" and not profils["Data"]["contrat_obligatoire"]


def test_catalogue_secteurs_et_savoir_etre(client):
    cat = client.get("/api/v7/catalogue-competences").json()
    secteurs = {s["code"]: s for s in cat["secteurs"]}
    assert [s["libelle"] for s in cat["secteurs"]] == [s[1] for s in m.SECTEURS_V7]
    data = [c["skill_id"] for c in secteurs["data"]["competences"]]
    assert data[:2] == [slug("Python"), slug("SQL")]                 # notions du profil sectoriel en tête
    assert "S5" not in data                                          # forme nominale seule : pas un usage réel
    assert "NX" not in data and "SE" not in data                     # non détectable ; savoir-être à part
    assert "S3" in data                                              # fiche ROME du secteur, citée par une annonce
    assert slug("Comptabilité générale") in [c["skill_id"] for c in secteurs["finance"]["competences"]]
    assert [c["skill_id"] for c in cat["savoir_etre"]] == ["SE"]
    assert cat["competences_recherchables"] == 10
    assert all(len(s["competences"]) <= m.PAR_SECTEUR for s in cat["secteurs"])


def test_cv_demo_liste_blanche(client):
    liste = client.get("/api/v7/cv-demo").json()
    assert [c["code"] for c in liste] == ["cv01", "cv02", "cv03", "cv04"]
    assert {c["code"]: c["format"] for c in liste}["cv03"] == "docx"          # pas de PDF pour CV03
    r = client.get("/api/v7/cv-demo/cv01")
    assert r.status_code == 200 and r.content == (RACINE / "docs/demo/v7/cv01_data_engineer.pdf").read_bytes()
    assert client.get("/api/v7/cv-demo/cv05").status_code == 404
    assert client.get("/api/v7/cv-demo/..%2F..%2F.env").status_code == 404
    assert client.get("/api/v7/cv-demo?chemin=x").status_code == 422


def test_catalogue_secteur_peu_represente_sans_classement_par_usage(client, monkeypatch):
    cat = client.get("/api/v7/catalogue-competences").json()
    data = next(s for s in cat["secteurs"] if s["code"] == "data")
    assert data["peu_represente"] and data["annonces"] == 2           # o1 et o3 (M18), sous le seuil de 100
    assert "S6" not in [c["skill_id"] for c in data["competences"]]   # citée, mais hors fiche : usage non représentatif


def test_catalogue_secteur_represente_classe_par_usage(client, monkeypatch):
    monkeypatch.setattr(m, "SEUIL_REPRESENTATIVITE", 0)
    m._contexte_v7.pop("catalogue_ctx", None)
    data = next(s for s in client.get("/api/v7/catalogue-competences").json()["secteurs"] if s["code"] == "data")
    assert not data["peu_represente"]
    ids = [c["skill_id"] for c in data["competences"]]
    assert "S3" in ids and "S5" not in ids                            # fiche du secteur ; forme nominale exclue
    assert {c["skill_id"]: c["annonces"] for c in data["competences"]}["S3"] == 1
