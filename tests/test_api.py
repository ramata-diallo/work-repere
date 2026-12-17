"""API FastAPI : routes, pagination, validation, sécurité (injection, paramètres inattendus, erreurs internes).

La base MongoDB est remplacée par une collection en mémoire (données synthétiques de test) qui enregistre les
filtres reçus : on vérifie ainsi qu'aucun opérateur ne provient de l'utilisateur.
"""
import re
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from api.main import app, collection


def _valeur(doc, champ):
    if champ == "competences.0":
        return (doc.get("competences") or [None])[0]
    return doc.get(champ)


def correspond(doc, filtre):
    for champ, cond in filtre.items():
        if champ == "$or":
            if not any(correspond(doc, f) for f in cond):
                return False
            continue
        v = _valeur(doc, champ)
        if isinstance(cond, dict):
            for op, arg in cond.items():
                if op == "$regex":
                    if v is None or not re.search(arg, str(v), re.I if "i" in cond.get("$options", "") else 0):
                        return False
                elif op == "$options":
                    continue
                elif op == "$ne" and v == arg:
                    return False
                elif op == "$nin" and v in arg:
                    return False
                elif op == "$in" and not (set(v or []) & set(arg) if isinstance(v, list) else v in arg):
                    return False
                elif op == "$exists" and (v is not None) != arg:
                    return False
                elif op not in ("$regex", "$options", "$ne", "$nin", "$in", "$exists"):
                    raise AssertionError(f"opérateur inattendu {op}")
        elif isinstance(v, list):
            if cond not in v:
                return False
        elif v != cond:
            return False
    return True


class Curseur(list):
    def sort(self, cles):
        for champ, sens in reversed(cles):
            super().sort(key=lambda d: (d.get(champ) is None, d.get(champ) or ""), reverse=sens < 0)
        return self

    def skip(self, n):
        return Curseur(self[n:])

    def limit(self, n):
        return Curseur(self[:n])

    def max_time_ms(self, _):
        return self


class Collection:
    def __init__(self, docs):
        self.docs, self.filtres = docs, []

    def _f(self, filtre):
        self.filtres.append(filtre)
        return [dict(d) for d in self.docs if correspond(d, filtre)]

    def find(self, filtre, projection=None):
        return Curseur(self._f(filtre))

    def find_one(self, filtre, projection=None):
        r = self._f(filtre)
        return r[0] if r else None

    def count_documents(self, filtre, **_):
        return len(self._f(filtre))

    def estimated_document_count(self):
        return len(self.docs)

    def distinct(self, champ):
        return sorted({d.get(champ) for d in self.docs if d.get(champ) is not None})

    def aggregate(self, etapes, **_):
        return []


def doc(i, titre, source="choisir_service_public", actif=True, **autres):
    return {"id_offre": i, "titre": titre, "source": source, "offre_active_au_fichier": actif,
            "date_publication": datetime(2026, 11, int(i[-1]) + 1), "competences": [], **autres}


DOCS = [doc("o1", "Développeur Python", competences=["Python", "SQL"], departement="75", region="Île-de-France", contrat="CDI"),
        doc("o2", "Cuisinier (H/F)", source="la_bonne_alternance", contrat="Alternance", region="Bretagne"),
        doc("o3", "Développeur C++", actif=False),
        doc("o4", "Analyste $where .*", actif=None)]


@pytest.fixture
def api():
    col = Collection(DOCS)
    app.dependency_overrides[collection] = lambda: col
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, col
    app.dependency_overrides.clear()


def test_recherche_paginee_triee_et_statuts(api):
    client, _ = api
    r = client.get("/api/offres", params={"taille": 2})
    assert r.status_code == 200
    corps = r.json()
    assert corps["total"] == 4 and len(corps["offres"]) == 2
    assert [o["id_offre"] for o in corps["offres"]] == ["o4", "o3"]          # date décroissante
    assert corps["offres"][1]["statut"].startswith("expirée")


def test_filtres_en_liste_blanche(api):
    client, _ = api
    assert client.get("/api/offres", params={"source": "la_bonne_alternance"}).json()["total"] == 1
    assert client.get("/api/offres", params={"statut": "inconnu"}).json()["offres"][0]["id_offre"] == "o4"
    assert client.get("/api/offres", params={"competence": "Python"}).json()["total"] == 1
    assert client.get("/api/offres", params={"source": "autre"}).status_code == 422
    assert client.get("/api/offres", params={"contrat": "Pirate"}).status_code == 422


def test_pagination_plafonnee(api):
    client, _ = api
    assert client.get("/api/offres", params={"taille": 51}).status_code == 422
    assert client.get("/api/offres", params={"page": 0}).status_code == 422
    assert client.get("/api/offres", params={"page": 501}).status_code == 422


def test_injection_nosql_neutralisee(api):
    client, col = api
    r = client.get("/api/offres", params={"q": "$where .*"})
    assert r.status_code == 200 and [o["id_offre"] for o in r.json()["offres"]] == ["o4"]   # texte littéral
    assert col.filtres[-1]["titre"]["$regex"] == re.escape("$where .*")
    assert client.get("/api/offres?source[$ne]=x").status_code == 422          # paramètre inattendu refusé
    assert client.get("/api/offres", params={"region": "{'$ne': null}"}).json()["total"] == 0   # chaîne, pas un opérateur
    assert all(not k.startswith("$") or k == "$or" for f in col.filtres for k in f)


def test_parametre_inattendu_refuse(api):
    client, _ = api
    r = client.get("/api/offres", params={"tri": "titre"})
    assert r.status_code == 422 and "tri" in r.json()["detail"]


def test_detail_et_introuvable(api):
    client, _ = api
    assert client.get("/api/offres/o1").json()["titre"] == "Développeur Python"
    assert client.get("/api/offres/inexistant").status_code == 404


def test_matching_top_et_exclusion_des_expirees(api):
    client, _ = api
    r = client.post("/api/matching", json={"metier": "développeur", "competences": ["Python"]})
    assert r.status_code == 200
    reco = r.json()["recommandations"]
    assert [x["offre"]["id_offre"] for x in reco] == ["o1"]                    # o3 expirée exclue
    # métier 100 %, compétences 1/2 (l'offre cite aussi SQL) : (0,35 × 1 + 0,35 × 0,5) / 0,70 = 75
    assert reco[0]["compatibilite"] == 75.0 and reco[0]["competences_manquantes"] == ["SQL"]
    assert "probabilité" in r.json()["avertissement"]


@pytest.mark.parametrize("corps", [
    {},                                                   # profil vide
    {"metier": "x" * 101},                                # trop long
    {"competences": ["Licorne"]},                         # hors dictionnaire
    {"metier": "dev", "age": 25},                         # champ inattendu (attribut personnel)
    {"metier": "dev", "departement": "750"},              # format de département
    {"metier": "dev", "contrat_obligatoire": True},       # contradictoire
])
def test_profils_invalides_refuses(api, corps):
    client, _ = api
    assert client.post("/api/matching", json=corps).status_code == 422


def test_erreur_interne_sans_detail_technique(api):
    client, col = api
    col.find = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("C:/chemin/secret"))   # appelé par toute recherche
    r = client.get("/api/offres")
    assert r.status_code == 500 and r.json() == {"detail": "Erreur interne du serveur."}


def test_aucune_route_d_ecriture():
    methodes = {m for route in app.routes for m in getattr(route, "methods", set())}
    assert methodes <= {"GET", "POST", "HEAD"}
    ecritures = [r.path for r in app.routes if "POST" in getattr(r, "methods", set())]
    assert sorted(ecritures) == ["/api/matching", "/api/matching/v7", "/api/profil/cv", "/api/profil/cv/v7"]   # POST = calcul en mémoire, aucune écriture en base


def test_code_de_l_api_sans_operation_d_ecriture():
    from pathlib import Path
    texte = (Path(__file__).resolve().parents[1] / "api" / "main.py").read_text(encoding="utf-8")
    assert not re.search(r"\.(insert|update|delete|replace|drop|bulk_write|create_index)\w*\(", texte)


def test_requete_trop_longue_message_clair(api):
    from pymongo.errors import ExecutionTimeout
    client, col = api
    col.count_documents = lambda *a, **k: (_ for _ in ()).throw(ExecutionTimeout("operation exceeded time limit"))
    r = client.get("/api/offres", params={"q": "rare"})
    assert r.status_code == 503 and "précisez" in r.json()["detail"]
