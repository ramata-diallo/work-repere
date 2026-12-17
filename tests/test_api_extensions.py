"""API : routes d'extension du site (catalogue ROME, appellations, couverture ROME, agrégats) — données synthétiques.

La base est remplacée par une collection en mémoire qui exécute un sous-ensemble des étapes d'agrégation
($match, $group, $sort, $limit) : on vérifie les valeurs, les filtres, la pagination, les erreurs, la séparation
natif / déduit, et l'absence d'attribution ROME par la recherche d'appellation.
"""
import pytest
from fastapi.testclient import TestClient

import api.main as principal
import config
from api.main import app, collection
from tests.test_api import Collection, correspond, doc

FICHES = [
    {"code_rome": "A1508", "libelle_rome": "Dresseur animalier / Dresseuse animalière", "code_domaine_professionnel": "A15",
     "domaine_professionnel": "Soins aux animaux", "appellations": ["Fauconnier / Fauconnière", "Dresseur de chiens"]},
    {"code_rome": "G1602", "libelle_rome": "Personnel de cuisine", "code_domaine_professionnel": "G16",
     "domaine_professionnel": "Production culinaire", "appellations": ["Commis de cuisine", "Cuisinier / Cuisinière"]},
    {"code_rome": "B1101", "libelle_rome": "Artiste plasticien / Artiste plasticienne", "code_domaine_professionnel": "B11",
     "domaine_professionnel": "Arts plastiques", "appellations": ["Sculpteur / Sculptrice"]},
    {"code_rome": "M1607", "libelle_rome": "Secrétaire", "code_domaine_professionnel": "M16",
     "domaine_professionnel": "Secrétariat et assistanat", "appellations": ["Secrétaire médicale", "Élève fauconnier"]},
]
DOCS = [
    doc("o1", "Commis", source="la_bonne_alternance", code_rome="G1602", metier_rome="Personnel de cuisine",
        departement="35", region="Bretagne", contrat="Alternance", mois="2026-09", periode_incomplete=False,
        url_offre="https://exemple.test/o1", description="Texte"),
    doc("o2", "Agent fauconnier", metier="Fauconnière / Fauconnier", code_rome_enrichi="A1508",
        metier_rome_enrichi="Dresseur animalier / Dresseuse animalière", methode_rome_enrichi="exacte_et_romeo",
        confiance_rome_enrichi="elevee", departement="18", region="Centre-Val de Loire", mois="2026-09",
        periode_incomplete=False),
    doc("o3", "Secrétaire", metier="Secrétaire administratif", departement="35", region="Bretagne", mois="2026-10",
        periode_incomplete=False, competences=["Excel"]),
    doc("o4", "Gestionnaire", actif=None, departement="978", mois="2026-11", periode_incomplete=True),
]


def _expr(d, e):
    """Évalue les expressions d'agrégation utilisées par l'API (sous-ensemble)."""
    if isinstance(e, str) and e.startswith("$"):
        return d.get(e[1:])
    if isinstance(e, dict):
        (op, arg), = e.items()
        if op == "$ifNull":
            v = _expr(d, arg[0])
            return arg[1] if v is None else v
        if op == "$in":
            return _expr(d, arg[0]) in arg[1]
        if op == "$cond":
            return _expr(d, arg[1]) if _expr(d, arg[0]) else _expr(d, arg[2])
        if op == "$size":
            return len(_expr(d, arg))
        if op == "$gt":
            return _expr(d, arg[0]) > _expr(d, arg[1])
        if op == "$eq":
            return _expr(d, arg[0]) == _expr(d, arg[1])
        if op == "$or":
            return any(_expr(d, x) for x in arg)
        if op == "$sum":
            return arg
        raise AssertionError(f"expression inattendue {op}")
    return e


class CollectionAgregee(Collection):
    def aggregate(self, etapes, **_):
        docs = [dict(d) for d in self.docs]
        for etape in etapes:
            (op, arg), = etape.items()
            if op == "$match":
                self.filtres.append(arg)
                docs = [d for d in docs if correspond(d, arg)]
            elif op == "$group":
                groupes = {}
                for d in docs:
                    cle = ({k: _expr(d, v) for k, v in arg["_id"].items()} if isinstance(arg["_id"], dict)
                           else _expr(d, arg["_id"]))
                    g = groupes.setdefault(repr(cle), {"_id": cle, **{k: 0 for k in arg if k != "_id"}})
                    for k, v in arg.items():
                        if k != "_id":
                            g[k] += _expr(d, v["$sum"])
                docs = list(groupes.values())
            elif op == "$sort":
                for champ, sens in reversed(list(arg.items())):
                    docs.sort(key=lambda d: repr(d[champ]) if isinstance(d[champ], dict) else d[champ], reverse=sens < 0)
            elif op == "$limit":
                docs = docs[:arg]
            else:
                raise AssertionError(f"étape inattendue {op}")
        return docs


class Base(dict):
    def __missing__(self, nom):
        raise KeyError(nom)


@pytest.fixture
def api():
    principal._cache.clear()
    col = CollectionAgregee(DOCS)
    col.database = Base({config.MONGO_COLLECTION_FICHES_ROME: Collection(FICHES)})
    app.dependency_overrides[collection] = lambda: col
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, col
    app.dependency_overrides.clear()
    principal._cache.clear()


def test_catalogue_complet_independant_des_offres(api):
    client, _ = api
    corps = client.get("/api/metiers-rome").json()
    assert corps["total"] == corps["fiches_referentiel"] == 4
    par_code = {m["code_rome"]: m for m in corps["metiers"]}
    assert par_code["G1602"]["offres_natives"] == 1 and par_code["G1602"]["offres_deduites"] == 0
    assert par_code["A1508"]["offres_natives"] == 0 and par_code["A1508"]["offres_deduites"] == 1
    assert par_code["B1101"]["offres_natives"] == par_code["B1101"]["offres_deduites"] == 0   # sans offre, listée


def test_catalogue_recherche_code_intitule_appellation(api):
    client, _ = api
    assert [m["code_rome"] for m in client.get("/api/metiers-rome?q=g16").json()["metiers"]] == ["G1602"]
    intitule = client.get("/api/metiers-rome?q=secretaire").json()["metiers"]          # accents et casse ignorés
    assert intitule[0]["code_rome"] == "M1607" and intitule[0]["correspondance"] == "intitule"
    appel = client.get("/api/metiers-rome?q=fauconni").json()["metiers"]
    assert [m["code_rome"] for m in appel] == ["A1508", "M1607"]
    assert appel[0]["correspondance"] == "appellation" and appel[0]["appellations_correspondantes"] == ["Fauconnier / Fauconnière"]
    assert client.get("/api/metiers-rome?q=zzzz").json()["total"] == 0


def test_recherche_par_appellation_sans_attribution(api):
    """Chercher une appellation ne rattache aucune offre : les comptes d'offres restent ceux des codes existants."""
    client, col = api
    avant = [dict(d) for d in col.docs]
    m = client.get("/api/metiers-rome?q=secretaire medicale").json()["metiers"][0]
    assert m["code_rome"] == "M1607" and m["offres_natives"] == m["offres_deduites"] == 0
    assert col.docs == avant


def test_catalogue_filtres_et_pagination(api):
    client, _ = api
    assert {m["code_rome"] for m in client.get("/api/metiers-rome?offres=sans").json()["metiers"]} == {"B1101", "M1607"}
    assert {m["code_rome"] for m in client.get("/api/metiers-rome?offres=avec").json()["metiers"]} == {"A1508", "G1602"}
    assert [m["code_rome"] for m in client.get("/api/metiers-rome?domaine=G").json()["metiers"]] == ["G1602"]
    assert [m["code_rome"] for m in client.get("/api/metiers-rome?domaine=M16").json()["metiers"]] == ["M1607"]
    page2 = client.get("/api/metiers-rome?taille=3&page=2").json()
    assert page2["total"] == 4 and [m["code_rome"] for m in page2["metiers"]] == ["M1607"]


@pytest.mark.parametrize("requete", ["/api/metiers-rome?q=a", "/api/metiers-rome?taille=51", "/api/metiers-rome?domaine=Z1",
                                     "/api/metiers-rome?offres=toutes", "/api/metiers-rome?tri=code",
                                     "/api/indicateurs/metiers?nomenclature=autre", "/api/indicateurs/mois?source=x",
                                     "/api/indicateurs/departements?region[$ne]=x", "/api/couverture-rome?x=1"])
def test_parametres_invalides_refuses(api, requete):
    client, _ = api
    assert client.get(requete).status_code == 422


def test_domaines_et_appellations(api):
    client, _ = api
    domaines = client.get("/api/metiers-rome/domaines").json()
    assert domaines["fiches"] == 4 and domaines["domaines"][0] == {"code": "A15", "libelle": "Soins aux animaux", "fiches": 1}
    corps = client.get("/api/metiers-rome/G1602/appellations").json()
    assert corps["total"] == 2 and "Commis de cuisine" in corps["appellations"] and "aucune offre" in corps["avertissement"]
    assert client.get("/api/metiers-rome/Z9999/appellations").status_code == 422
    assert client.get("/api/metiers-rome/K1302/appellations").status_code == 404


def test_fiche_existante_inchangee_sans_appellations(api):
    """Contrat de la route historique conservé : les appellations ne sont servies que par la nouvelle route."""
    client, col = api
    col.database[config.MONGO_COLLECTION_FICHES_ROME].docs[1].update(version_rome="62")
    corps = client.get("/api/metiers-rome/G1602").json()
    assert corps["code_rome"] == "G1602" and "appellations" not in corps


def test_couverture_rome_natif_deduit_global(api):
    client, _ = api
    c = client.get("/api/couverture-rome").json()
    assert c["offres"] == 4 and c["natif"]["offres"] == 1 and c["deduit"]["offres"] == 1
    assert c["global"]["offres"] == 2 and c["sans_code"] == 2 and c["offres_aux_deux_codes"] == 0
    assert c["natif"]["codes_distincts"] == 1 and c["deduit"]["codes_distincts"] == 1
    assert c["referentiel"] == {**c["referentiel"], "fiches": 4, "fiches_avec_offres": 2, "appellations": 7}
    assert c["deduit"]["par_methode"] == [{"valeur": "exacte_et_romeo", "offres": 1}]
    assert "pas une attribution du recruteur" in c["deduit"]["definition"]


def test_departements_global_et_filtre(api):
    client, _ = api
    tout = client.get("/api/indicateurs/departements").json()
    assert tout["perimetre"]["suit_les_filtres"] is False and tout["offres"] == 4
    assert tout["departements"][0] == {"valeur": "35", "offres": 2} and tout["offres_avec_departement"] == 4
    bzh = client.get("/api/indicateurs/departements?region=Bretagne").json()
    assert bzh["perimetre"]["suit_les_filtres"] is True and bzh["offres"] == 2 and bzh["departements"] == [{"valeur": "35", "offres": 2}]


def test_mois_complets_seulement(api):
    client, _ = api
    m = client.get("/api/indicateurs/mois").json()
    assert m["mois"] == [{"valeur": "2026-09", "offres": 2}, {"valeur": "2026-10", "offres": 1}]
    assert m["offres_mois_complets"] == 3 and m["offres_mois_incomplets"] == 1 and "exclus" in m["regle"]
    assert client.get("/api/indicateurs/mois?source=la_bonne_alternance").json()["offres_mois_complets"] == 1


def test_metiers_par_nomenclature_separees(api):
    client, _ = api
    natif = client.get("/api/indicateurs/metiers?nomenclature=rome_natif").json()
    assert natif["metiers"] == [{"code": "G1602", "valeur": "Personnel de cuisine", "offres": 1}]
    deduit = client.get("/api/indicateurs/metiers?nomenclature=rome_deduit").json()
    assert deduit["metiers"][0]["code"] == "A1508" and "estimé" in deduit["note"]
    source = client.get("/api/indicateurs/metiers?nomenclature=source&limite=1").json()
    assert source["metiers_distincts"] == 2 and len(source["metiers"]) == 1 and source["metiers"][0]["code"] is None


def test_qualite_par_source(api):
    client, _ = api
    q = {s["source"]: s for s in client.get("/api/indicateurs/qualite").json()["sources"]}
    lba, csp = q["la_bonne_alternance"]["champs_renseignes"], q["choisir_service_public"]["champs_renseignes"]
    assert q["la_bonne_alternance"]["offres"] == 1 and lba["lien_origine"] == 1 and lba["contrat"] == 1
    assert q["choisir_service_public"]["offres"] == 3 and csp["lien_origine"] == 0 and csp["salaire"] == 0
    assert csp["competences"] == 1 and csp["statut_connu"] == 2 and csp["code_rome"] == 1 and csp["region"] == 2


def test_extensions_sans_operation_d_ecriture():
    source = principal.__file__
    texte = open(source, encoding="utf-8").read()
    for interdit in ("insert_", "update_", "delete_", "replace_one", "create_index", "drop", "bulk_write", "$out", "$merge"):
        assert interdit not in texte


def test_recherche_dans_l_intitule_hors_debut(api):
    client, _ = api
    m = client.get("/api/metiers-rome?q=plasticien").json()["metiers"]
    assert [x["code_rome"] for x in m] == ["B1101"] and m[0]["correspondance"] == "intitule"


def test_couverture_globale_compte_une_fois_une_offre_aux_deux_codes():
    """Contrôle de cohérence : une offre aux deux codes (cas interdit, attendu à 0) n'est comptée qu'une fois."""
    principal._cache.clear()
    docs = DOCS + [doc("o5", "Double", code_rome="G1602", code_rome_enrichi="G1602")]
    col = CollectionAgregee(docs)
    col.database = Base({config.MONGO_COLLECTION_FICHES_ROME: Collection(FICHES)})
    app.dependency_overrides[collection] = lambda: col
    try:
        with TestClient(app) as client:
            c = client.get("/api/couverture-rome").json()
        assert c["offres_aux_deux_codes"] == 1 and c["global"]["offres"] == 3 and c["sans_code"] == 2
    finally:
        app.dependency_overrides.clear()
        principal._cache.clear()
