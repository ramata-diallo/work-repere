"""Régressions reproduites pendant la recette S13. Base simulée."""
import re
import pytest
import matching as m
from tests.test_matching import offre
from tests.test_api import api


@pytest.mark.parametrize("obligatoire", [False, True])
def test_contrat_seul_sans_region(obligatoire):
    p = m.Profil(contrat="CDI", contrat_obligatoire=obligatoire)
    assert m.filtre_preselection(p)["$or"] == [{"contrat": "CDI"}]
    assert len(m.classer(p, [offre(region="Bretagne"), offre("b", region=None)])) == 2


@pytest.mark.parametrize("q,titre,ok", [("compt", "Aide-comptable", True), ("soign", "Soignant", True),
                                        ("compt", "décompte", False), ("RH", "rhume", False),
                                        ("RH", "Assistant RH", True)])
def test_prefixe(q, titre, ok):
    p = m.Profil(metier=q)
    motif = m.filtre_preselection(p)["$or"][0]["titre"]["$regex"]
    assert bool(re.search(motif, titre, re.I)) == ok
    assert bool(m.classer(p, [offre(titre=titre)])) == ok


def test_preuve_insuffisante():
    assert not m.classer(m.Profil(competences=("Autonomie",)), [offre(competences=["Autonomie"])])
    assert not m.classer(m.Profil(competences=("Python",)), [offre(competences=["Excel"])])
    assert not m.classer(m.Profil(metier="Boulanger", contrat="CDI"), [offre()])
    assert m.classer(m.Profil(competences=("Python",)), [offre()])


def test_lieu(api):
    client, _ = api
    assert client.post("/api/matching", json={"departement": "75", "region": "Bretagne"}).status_code == 422
    for d in ("977", "978", "986", "987", "988"):
        assert client.post("/api/matching", json={"departement": d}).status_code == 200


def test_transversales_seules_ne_suffisent_pas():
    # Trois compétences transversales communes : aucune recommandation sans métier ni compétence spécifique.
    trois = ("Autonomie", "Communication", "Travail en équipe")
    assert not m.classer(m.Profil(competences=trois), [offre(competences=list(trois))])
    assert m.classer(m.Profil(competences=trois + ("SQL",)), [offre(competences=["Autonomie", "SQL"])])


@pytest.mark.parametrize("q", ["infirmiers", "Infirmières", "INFIRMIER"])
def test_pluriel_et_casse(q):
    p = m.Profil(metier=q)
    motif = m.filtre_preselection(p)["$or"][0]["titre"]["$regex"]
    assert re.search(motif, "Infirmier de bloc", re.I)
    assert m.classer(p, [offre(titre="Infirmier de bloc")])


def test_forme_commune_sans_faux_plein():
    assert m.forme_commune("vendeuses") == m.forme_commune("vendeur") == "vendeu"
    p = m.Profil(metier="directeur")
    assert m.classer(p, [offre(titre="Directrice de crèche")])[0].details["metier"] == 100.0
    assert m.classer(p, [offre(titre="Direction des finances")])[0].details["metier"] < 100.0


def test_prefixe_saisi_sans_regle_de_genre():
    assert m.classer(m.Profil(metier="compt"), [offre(titre="Releveur de compteurs")])[0].details["metier"] < 100.0
    assert m.classer(m.Profil(metier="cuisinier"), [offre(titre="Cuisinière")])[0].details["metier"] == 100.0
