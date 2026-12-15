"""API : enrichissement ROME (champs déduits, filtre par code, fiche métier) — données synthétiques de test.

Vérifie que le contrat existant est conservé (résumé d'offre inchangé), que le code natif et le code enrichi
restent distincts, et que la fiche ROME est présentée comme une description générale du métier.
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import config
from api.main import app, collection
from api.modeles import OffreResume
from tests.test_api import Collection, doc

DOCS = [
    doc("o1", "Alternant cuisine", source="la_bonne_alternance", code_rome="G1602", metier_rome="Commis de cuisine"),
    doc("o2", "Aide-soignante / Aide-soignant", metier="Aide-soignante / Aide-soignant",
        code_rome_enrichi="J1501", metier_rome_enrichi="Aide-soignant / Aide-soignante",
        appellation_rome_enrichie="Aide-soignant / Aide-soignante", methode_rome_enrichi="exacte_et_romeo",
        confiance_rome_enrichi="elevee"),
    doc("o3", "Enseignant", metier="Enseignante / Enseignant"),          # libellé ambigu : aucun code enrichi
]
FICHE = {"code_rome": "J1501", "libelle_rome": "Aide-soignant / Aide-soignante", "domaine_professionnel": "Soins",
         "definition": "Réalise des soins d'hygiène et de confort.", "savoir_faire": ["Réaliser des soins"],
         "savoir_faire_coeur_metier": ["Réaliser des soins"], "savoirs": [], "savoir_etre": ["Sens de l'écoute"],
         "contexte_travail": [], "mobilites": ["J1506"], "version_rome": "62", "appellations": ["ignorée"]}


class Base(dict):
    def __missing__(self, nom):
        raise KeyError(nom)


@pytest.fixture
def api():
    col = Collection(DOCS)
    fiches = Collection([FICHE])
    col.database = Base({config.MONGO_COLLECTION_FICHES_ROME: fiches})
    app.dependency_overrides[collection] = lambda: col
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, col, fiches
    app.dependency_overrides.clear()


def test_resume_d_offre_inchange():
    """Contrat existant : aucun champ ROME ajouté au résumé des listes."""
    assert set(OffreResume.model_fields) == {"id_offre", "titre", "entreprise", "ville", "departement", "region",
                                             "contrat", "source", "date_publication", "statut", "competences"}


def test_detail_expose_les_champs_enrichis_separes(api):
    client, *_ = api
    enrichie = client.get("/api/offres/o2").json()
    assert enrichie["code_rome"] is None and enrichie["code_rome_enrichi"] == "J1501"
    assert enrichie["methode_rome_enrichi"] == "exacte_et_romeo" and enrichie["confiance_rome_enrichi"] == "elevee"
    native = client.get("/api/offres/o1").json()
    assert native["code_rome"] == "G1602" and native["code_rome_enrichi"] is None
    ambigue = client.get("/api/offres/o3").json()
    assert ambigue["code_rome"] is None and ambigue["code_rome_enrichi"] is None


def test_filtre_code_rome_natif_ou_enrichi(api):
    client, col, _ = api
    assert [o["id_offre"] for o in client.get("/api/offres", params={"code_rome": "J1501"}).json()["offres"]] == ["o2"]
    assert col.filtres[-1]["$or"] == [{"code_rome": "J1501"}, {"code_rome_enrichi": "J1501"}]
    assert [o["id_offre"] for o in client.get("/api/offres", params={"code_rome": "G1602"}).json()["offres"]] == ["o1"]
    assert client.get("/api/offres", params={"code_rome": "Z9999"}).status_code == 422
    assert client.get("/api/offres", params={"code_rome": "{'$ne': null}"}).status_code == 422


def test_fiche_rome_description_generale(api):
    client, _, fiches = api
    r = client.get("/api/metiers-rome/J1501")
    assert r.status_code == 200
    corps = r.json()
    assert corps["libelle_rome"] == "Aide-soignant / Aide-soignante" and corps["savoir_etre"] == ["Sens de l'écoute"]
    assert "pas des exigences" in corps["avertissement"] and "appellations" not in corps
    assert fiches.filtres[-1] == {"code_rome": "J1501"}


def test_fiche_rome_introuvable_ou_invalide(api):
    client, *_ = api
    assert client.get("/api/metiers-rome/A1101").status_code == 404
    assert client.get("/api/metiers-rome/j1501").status_code == 422
    assert client.get("/api/metiers-rome/J15011").status_code == 422
    assert client.get("/api/metiers-rome/J1501", params={"x": "1"}).status_code == 422


def test_tableau_de_bord_metier_rome_deduit_separe():
    """Le métier ROME déduit est un filtre et un indicateur distincts du métier ROME natif."""
    import pandas as pd
    from dashboard import requetes as r

    vue = pd.DataFrame([
        {"id_offre": "a", "source": "la_bonne_alternance", "metier_rome": "Commis de cuisine", "competences": []},
        {"id_offre": "b", "source": "choisir_service_public", "metier_rome_enrichi": "Aide-soignant", "competences": []},
        {"id_offre": "c", "source": "choisir_service_public", "metier_rome_enrichi": "Aide-soignant", "competences": []},
        {"id_offre": "d", "source": "choisir_service_public", "competences": []},
    ])
    assert "metier_rome_enrichi" in r.FILTRES and "metier_rome_enrichi" in r.COLONNES_PAGE
    stats = r.indicateurs_fichier(vue)
    assert stats["offres_rome_enrichi"] == [{"n": 2}]
    assert stats["top_metiers_rome_enrichis"] == [{"_id": "Aide-soignant", "n": 2}]
    assert stats["top_metiers_rome"] == [{"_id": "Commis de cuisine", "n": 1}]      # natif inchangé
    filtre = r.filtre_mongo({"metier_rome_enrichi": ["Aide-soignant"]}, "")
    assert list(r.filtrer_fichier(vue, filtre)["id_offre"]) == ["b", "c"]


def test_tableau_de_bord_mongo_projette_le_metier_rome_deduit():
    """Mode MongoDB : le champ déduit doit traverser la projection, sinon ses compteurs restent vides."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
    from requetes import indicateurs_mongo

    class Enregistreur:
        def aggregate(self, pipeline, **_):
            self.pipeline = pipeline
            return iter([{"sources": [], "metiers": [], "top_metiers": [], "metiers_rome": [], "top_metiers_rome": [],
                          "metiers_rome_enrichis": [], "top_metiers_rome_enrichis": [], "offres_rome_enrichi": [],
                          "villes": [], "mois": [], "competences": []}])

    col = Enregistreur()
    try:
        indicateurs_mongo(col, {})
    except Exception:
        pass                                   # seul le pipeline envoyé à MongoDB est contrôlé
    projection = next(e["$project"] for e in col.pipeline if "$project" in e)
    assert projection.get("metier_rome_enrichi") == 1
