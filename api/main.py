"""API WORKREPÈRE (FastAPI) : recherche d'offres, fiche détaillée, indicateurs, référentiels, matching Top 5.

Lancement local uniquement (127.0.0.1) : powershell -ExecutionPolicy Bypass -File .\\lancer_api.ps1
Documentation interactive : http://127.0.0.1:8000/docs

Sécurité : lecture seule (find, count, aggregate, distinct ; aucune route d'écriture) ; filtres et tris en liste
blanche ; opérateurs MongoDB construits côté serveur ; texte libre échappé ; paramètres inattendus refusés ;
pagination plafonnée à 50 ; erreurs internes sans détail technique ; aucun profil candidat journalisé.
"""
import logging
import os
import re
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo import MongoClient
from pymongo.errors import ExecutionTimeout

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]
import config  # noqa: E402
from competences import COMPETENCES  # noqa: E402
from matching import CONTRATS, Profil, ProfilInvalide, explication, recommander, statut_offre  # noqa: E402

from api.modeles import (FicheRome, OffreDetail, OffreResume, PageOffres, ProfilCandidat, Recommandation,  # noqa: E402
                         ReponseMatching, Source, Statut)

journal = logging.getLogger("workrepere.api")
TAILLE_MAX = 50
PAGE_MAX = 500                        # au-delà, affiner la recherche (évite les sauts coûteux)
DUREE_MAX_MS = 5000                   # durée maximale d'une requête MongoDB
STATUTS = {"active": True, "expiree": False, "inconnu": None}
CHAMPS_RESUME = {"_id": 0, "id_offre": 1, "titre": 1, "entreprise": 1, "ville": 1, "departement": 1, "region": 1,
                 "contrat": 1, "source": 1, "date_publication": 1, "offre_active_au_fichier": 1, "competences": 1}
CHAMPS_DETAIL = {**CHAMPS_RESUME, "metier": 1, "code_rome": 1, "metier_rome": 1, "description": 1, "url_offre": 1,
                 "niveau_diplome": 1, "date_reference_collecte": 1, "qualite_date_publication": 1,
                 "code_rome_enrichi": 1, "metier_rome_enrichi": 1, "appellation_rome_enrichie": 1,
                 "methode_rome_enrichi": 1, "confiance_rome_enrichi": 1}
CODE_ROME = r"^[A-N]\d{4}$"


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000)
    app.state.client = client
    app.state.col = client[config.MONGO_DB][config.MONGO_COLLECTION]
    yield
    client.close()


app = FastAPI(title="API WORKREPÈRE", version="1.0.0", lifespan=cycle_de_vie,
              description="Offres d'emploi de trois sources publiques (corpus non représentatif du marché français : "
                          "96 % de fonction publique). Lecture seule.")
ORIGINES = [o for o in os.getenv("WR_API_ORIGINES", "").split(",") if o.strip()]
if ORIGINES:                                    # même origine par défaut : aucun en-tête CORS
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINES, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"], allow_credentials=False)


def collection(request: Request):
    return request.app.state.col


def parametres_autorises(*noms):
    """Refuse tout paramètre de requête inattendu (422) au lieu de l'ignorer."""
    def verifier(request: Request):
        inattendus = sorted(set(request.query_params) - set(noms))
        if inattendus:
            raise HTTPException(422, f"Paramètre(s) non autorisé(s) : {', '.join(inattendus)}")
    return Depends(verifier)


@app.exception_handler(Exception)
async def erreur_interne(request: Request, exc: Exception):
    journal.error("Erreur interne sur %s %s : %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur."})


@app.exception_handler(ExecutionTimeout)
async def trop_long(request: Request, exc: ExecutionTimeout):
    journal.warning("Requête interrompue (durée maximale) sur %s", request.url.path)
    return JSONResponse(status_code=503, content={"detail": "Recherche trop large ou trop longue : précisez les critères."})


@app.exception_handler(RequestValidationError)
async def erreur_validation(request: Request, exc: RequestValidationError):
    erreurs = [{"champ": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Requête invalide.", "erreurs": erreurs})


def resume(doc: dict, modele=OffreResume):
    doc = {k: v for k, v in doc.items() if v is not None and v == v}            # NaN éventuels retirés
    return modele(**doc, statut=statut_offre(doc))


@app.get("/api/sante", tags=["Service"])
def sante(col=Depends(collection)):
    col.database.client.admin.command("ping")
    return {"statut": "ok", "offres": col.estimated_document_count()}


@app.get("/api/offres", response_model=PageOffres, tags=["Offres"],
         dependencies=[parametres_autorises("q", "source", "region", "departement", "contrat", "statut", "competence",
                                            "code_rome", "page", "taille")])
def rechercher(col=Depends(collection),
               q: str | None = Query(None, min_length=2, max_length=100, description="Texte cherché dans l'intitulé"),
               source: Source | None = None,
               region: str | None = Query(None, max_length=60),
               departement: str | None = Query(None, pattern=r"^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-6])$"),
               contrat: str | None = Query(None, max_length=30),
               statut: Statut | None = None,
               competence: str | None = Query(None, max_length=40),
               code_rome: str | None = Query(None, pattern=CODE_ROME,
                                             description="Code de fiche ROME, natif ou enrichi validé"),
               page: int = Query(1, ge=1, le=PAGE_MAX),
               taille: int = Query(20, ge=1, le=TAILLE_MAX)):
    if contrat is not None and contrat not in CONTRATS:
        raise HTTPException(422, "Contrat inconnu.")
    if competence is not None and competence not in COMPETENCES:
        raise HTTPException(422, "Compétence inconnue.")
    filtre = {}
    if q:
        filtre["titre"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    for champ, valeur in (("source", source), ("region", region), ("departement", departement),
                          ("contrat", contrat), ("competences", competence)):
        if valeur is not None:
            filtre[champ] = valeur                      # égalité stricte sur une chaîne : aucun opérateur possible
    if statut is not None:
        filtre["offre_active_au_fichier"] = STATUTS[statut]
    if code_rome is not None:                           # natif OU enrichi : jamais les deux sur une offre
        filtre["$or"] = [{"code_rome": code_rome}, {"code_rome_enrichi": code_rome}]
    total = col.count_documents(filtre, maxTimeMS=DUREE_MAX_MS) if filtre else col.estimated_document_count()
    docs = (col.find(filtre, CHAMPS_RESUME).sort([("date_publication", -1), ("id_offre", 1)])
            .skip((page - 1) * taille).limit(taille).max_time_ms(DUREE_MAX_MS))
    return PageOffres(page=page, taille=taille, total=total, offres=[resume(d) for d in docs])


@app.get("/api/offres/{id_offre}", response_model=OffreDetail, tags=["Offres"], dependencies=[parametres_autorises()])
def detail(id_offre: str, col=Depends(collection)):
    if len(id_offre) > 200 or any(ord(c) < 32 for c in id_offre):
        raise HTTPException(422, "Identifiant invalide.")
    doc = col.find_one({"id_offre": id_offre}, CHAMPS_DETAIL)
    if doc is None:
        raise HTTPException(404, "Offre introuvable.")
    return resume(doc, OffreDetail)


@app.post("/api/matching", response_model=ReponseMatching, tags=["Matching"], dependencies=[parametres_autorises()])
def matching(profil: ProfilCandidat, col=Depends(collection)):
    try:
        p = Profil(**profil.model_dump(), )
    except ProfilInvalide as erreur:
        raise HTTPException(422, f"Profil invalide : {erreur}") from None
    resultats, examinees, tronquee = recommander(col, p)
    return ReponseMatching(
        recommandations=[Recommandation(rang=i, score_ajuste=r.score_ajuste, compatibilite=r.compatibilite,
                                        couverture=r.couverture, details=r.details,
                                        competences_communes=r.competences_communes,
                                        competences_manquantes=r.competences_manquantes,
                                        criteres_non_evaluables=r.criteres_non_evaluables,
                                        explication=explication(r), offre=resume(r.offre))
                         for i, r in enumerate(resultats, start=1)],
        offres_examinees=examinees, preselection_tronquee=tronquee)


CACHE_SECONDES = 300
_cache = {}


def en_cache(cle, calcul):
    """Résultat agrégé conservé CACHE_SECONDES (les données ne changent qu'au rechargement du pipeline)."""
    maintenant = time.monotonic()
    if cle in _cache and maintenant - _cache[cle][0] < CACHE_SECONDES:
        return _cache[cle][1]
    valeur = calcul()
    _cache[cle] = (maintenant, valeur)
    return valeur


def _groupes(col, champ, limite=None):
    etapes = [{"$match": {champ: {"$nin": [None, ""]}}}, {"$group": {"_id": "$" + champ, "n": {"$sum": 1}}},
              {"$sort": {"n": -1, "_id": 1}}]
    if limite:
        etapes.append({"$limit": limite})
    return [{"valeur": d["_id"], "offres": d["n"]} for d in col.aggregate(etapes, maxTimeMS=DUREE_MAX_MS)]


@app.get("/api/indicateurs", tags=["Indicateurs"], dependencies=[parametres_autorises()])
def indicateurs(col=Depends(collection)):
    return en_cache(("indicateurs", id(col)), lambda: _indicateurs(col))


def _indicateurs(col):
    total = col.estimated_document_count()
    statut = {nom: col.count_documents({"offre_active_au_fichier": v}, maxTimeMS=DUREE_MAX_MS) for nom, v in STATUTS.items()}
    avec_competence = col.count_documents({"competences.0": {"$exists": True}}, maxTimeMS=DUREE_MAX_MS)
    competences = [{"valeur": d["_id"], "offres": d["n"]} for d in col.aggregate(
        [{"$unwind": "$competences"}, {"$group": {"_id": "$competences", "n": {"$sum": 1}}}, {"$sort": {"n": -1, "_id": 1}}],
        maxTimeMS=DUREE_MAX_MS)]
    return {"offres": total, "par_source": _groupes(col, "source"), "statut_a_la_date_de_reference": statut,
            "par_region": _groupes(col, "region"), "par_contrat": _groupes(col, "contrat"),
            "offres_avec_competence": avec_competence, "competences": competences,
            "denominateurs": {"competences": "part = offres citant la compétence / offres avec au moins une compétence",
                              "contrat": "renseigné pour une minorité d'offres CSP : ne pas calculer de part globale"},
            "limites": "Corpus non représentatif (96 % fonction publique). Statuts observés à la date de référence de chaque source."}


@app.get("/api/metiers-rome/{code_rome}", response_model=FicheRome, tags=["Référentiels"],
         dependencies=[parametres_autorises()])
def fiche_rome(code_rome: str, col=Depends(collection)):
    if not re.fullmatch(CODE_ROME, code_rome):
        raise HTTPException(422, "Code ROME invalide.")
    doc = col.database[config.MONGO_COLLECTION_FICHES_ROME].find_one({"code_rome": code_rome}, {"_id": 0})
    if doc is None:
        raise HTTPException(404, "Fiche ROME introuvable.")
    return FicheRome(**{k: v for k, v in doc.items() if k in FicheRome.model_fields})


@app.get("/api/referentiels", tags=["Référentiels"], dependencies=[parametres_autorises()])
def referentiels(col=Depends(collection)):
    return en_cache(("referentiels", id(col)), lambda: _referentiels(col))


def _referentiels(col):
    return {"sources": sorted(col.distinct("source")), "regions": sorted(r for r in col.distinct("region") if r),
            "contrats": list(CONTRATS), "competences": sorted(COMPETENCES), "statuts": list(STATUTS),
            "metiers_rome": sorted(({"code": d["_id"]["c"], "libelle": d["_id"]["l"]} for d in col.aggregate(
                [{"$match": {"metier_rome": {"$nin": [None, ""]}}},
                 {"$group": {"_id": {"c": "$code_rome", "l": "$metier_rome"}}}], maxTimeMS=DUREE_MAX_MS)),
                key=lambda m: m["code"])}
