"""API WORKREPÈRE (FastAPI) : recherche d'offres, fiche détaillée, indicateurs, référentiels, matching Top 5.

Lancement local uniquement (127.0.0.1) : powershell -ExecutionPolicy Bypass -File .\\lancer_api.ps1
Documentation interactive : http://127.0.0.1:8000/docs

Sécurité : lecture seule (find, count, aggregate, distinct ; aucune route d'écriture) ; filtres et tris en liste
blanche ; opérateurs MongoDB construits côté serveur ; texte libre échappé ; paramètres inattendus refusés ;
pagination plafonnée à 50 ; erreurs internes sans détail technique ; aucun profil candidat journalisé.
"""
import ast
import collections
import logging
import os
import re
import sys
import threading
import time
import unicodedata
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pymongo import MongoClient
from pymongo.errors import ExecutionTimeout

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]
import config  # noqa: E402
from competences import COMPETENCES  # noqa: E402
from matching import CONTRATS, Profil, ProfilInvalide, explication, recommander, statut_offre  # noqa: E402
from v7 import cv_v7, index as index_v7, moteur as moteur_v7  # noqa: E402
from v7.normalisation import cle as cle_v7  # noqa: E402
from v7.referentiel import slug as slug_v7  # noqa: E402
import cv  # noqa: E402
from lexique_metiers import VERSION as VERSION_LEXIQUE  # noqa: E402

from api.modeles import (CatalogueCompetencesV7, CompetenceCiteeV7, CompetenceSecteurV7, CVDemo, ProfilDemoV7, SecteurV7,  # noqa: E402
                         CompetenceCV, CompetenceV7, MetierPropose, ProfilCandidatV7, PropositionsCVV7, RecommandationV7, ReponseMatchingV7,  # noqa: E402
                         AppellationsRome, PropositionsCV, FicheRome, MetierCatalogue, OffreDetail, OffreResume, PageMetiers,  # noqa: E402
                         PageOffres, ProfilCandidat, Recommandation, ReponseMatching, Source, Statut)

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
    if os.getenv("WR_V7_PRECHARGER") == "1":     # lanceurs de démonstration : index V7 préparé dès le démarrage
        threading.Thread(target=precharger_v7, daemon=True, name="prechargement-v7").start()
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


@app.post("/api/profil/cv", response_model=PropositionsCV, tags=["Matching"],
          dependencies=[parametres_autorises("format")])
async def profil_cv(request: Request, format: Literal["pdf", "docx", "txt"] = Query(...), col=Depends(collection)):
    """Lit un CV envoyé en corps brut (application/octet-stream) et renvoie des propositions de profil. Le fichier
    reste en mémoire le temps de la requête : ni écrit, ni journalisé, ni transmis ; aucun service externe."""
    contenu = bytearray()
    async for morceau in request.stream():
        contenu += morceau
        if len(contenu) > cv.TAILLE_MAX:
            raise HTTPException(413, "Fichier trop volumineux (2 Mo au plus).")
    try:
        texte = cv.lire_texte(bytes(contenu), format)
    except cv.CVIllisible as erreur:
        raise HTTPException(422, str(erreur)) from None
    index = en_cache(("appellations_cv", id(col)), lambda: cv.index_appellations(_fiches(col)))
    a = cv.analyser(texte, index)
    # Confidentialité : les lignes libres du CV (formations, expériences) ne sont jamais renvoyées, seul leur nombre.
    a["lignes_formations"], a["lignes_experiences"] = len(a.pop("formations")), len(a.pop("experiences"))
    return PropositionsCV(**a, lexique=VERSION_LEXIQUE)



# ── Matching V7 (expérimental, en lecture seule ; la V6 reste le moteur par défaut) ─────────────────────────────────
_contexte_v7 = {}
_verrou_v7 = threading.Lock()


def _charger_v7():
    """Chargement unique, protégé par un verrou : deux premières requêtes simultanées ne chargent pas deux fois."""
    with _verrou_v7:
        if "ctx" not in _contexte_v7 and "erreur" not in _contexte_v7:
            debut = time.perf_counter()
            _contexte_v7["debut"] = time.time()
            try:
                _contexte_v7["ctx"] = moteur_v7.charger_contexte(config.PROCESSED_DIR / "v7", config.ROME_CSV_DIR)
            except (index_v7.IndexInvalide, FileNotFoundError) as erreur:
                _contexte_v7["erreur"] = str(erreur)
            _contexte_v7["duree_s"] = round(time.perf_counter() - debut, 1)


def precharger_v7():
    try:
        _charger_v7()
    except Exception as erreur:                    # le préchargement ne doit jamais arrêter l'API
        _contexte_v7["erreur"] = f"préchargement impossible : {type(erreur).__name__}"


def contexte_v7():
    """Index V7 chargé une fois. Absent ou obsolète : 503 avec la commande de reconstruction (la V6 reste utilisable)."""
    if "ctx" not in _contexte_v7:
        _charger_v7()
    if "erreur" in _contexte_v7 and "ctx" not in _contexte_v7:
        raise HTTPException(503, f"Matching V7 indisponible : {_contexte_v7['erreur']}. "
                                 "Reconstruire : py construire_index_v7.py ; le moteur V6 reste utilisable.")
    return _contexte_v7["ctx"]


@app.get("/api/v7/etat", tags=["Matching V7"], dependencies=[parametres_autorises()])
def etat_v7():
    """Disponibilité du moteur V7 sans déclencher son chargement : pret, chargement, non_charge ou indisponible."""
    if "ctx" in _contexte_v7:
        man = _contexte_v7["ctx"].manifeste or {}
        return {"etat": "pret", "duree_chargement_s": _contexte_v7.get("duree_s"),
                "versions": {"pipeline": man.get("pipeline_version", ""), "referentiel": man.get("dictionary_version", "")}}
    if "erreur" in _contexte_v7:
        return {"etat": "indisponible", "detail": _contexte_v7["erreur"]}
    if _verrou_v7.locked():
        return {"etat": "chargement", "depuis_s": round(time.time() - _contexte_v7.get("debut", time.time()), 1)}
    return {"etat": "non_charge"}


def _competences_v7(ctx, ids):
    return [CompetenceV7(skill_id=s, libelle=ctx.libelles.get(s, s), type=ctx.referentiel_lignes.get(s, {}).get("skill_type"),
                         categorie=ctx.referentiel_lignes.get(s, {}).get("category")) for s in ids]


@app.get("/api/v7/competences", response_model=list[CompetenceV7], tags=["Matching V7"],
         dependencies=[parametres_autorises("q")])
def competences_v7(q: str = Query(..., min_length=2, max_length=60)):
    """Recherche dans le référentiel V7 (ajout manuel d'une compétence) : 20 résultats au plus, compétences détectables."""
    ctx = contexte_v7()
    cle_q = cle_v7(q)
    if not cle_q:
        return []
    trouves = []
    for sid, lib in ctx.libelles.items():
        cle_lib = ctx.cles_libelles.get(sid, "")
        if cle_lib.startswith(cle_q) or f" {cle_q}" in f" {cle_lib}":
            trouves.append((not cle_lib.startswith(cle_q), len(lib), lib, sid))
    return _competences_v7(ctx, [t[3] for t in sorted(trouves)[:20]])


# ── Catalogue de compétences V7 pour le formulaire, profils et CV fictifs de démonstration ─────────────────────────
# Regroupements ergonomiques (pas une nomenclature) : les 10 secteurs du banc de comparaison
# (notebooks/v7/comparer_variantes.py), rattachés à des préfixes de codes ROME. Une compétence n'y figure que si elle
# est détectable par le moteur ; elle reste exploitable par le matching quel que soit le secteur où elle est rangée.
SECTEURS_V7 = (  # (code, libellé, préfixes ROME, nom du profil du banc)
    ("data", "Data et informatique", ("M18",), "Data"),
    ("rh", "Ressources humaines", ("M15",), "RH"),
    ("administration", "Administration", ("M14", "M16"), "Administration"),
    ("finance", "Finance et comptabilité", ("C1", "M12"), "Finance"),
    ("sante", "Santé", ("J",), "Santé"),
    ("restauration", "Restauration", ("G16", "G18"), "Restauration"),
    ("commerce", "Commerce", ("D",), "Commerce"),
    ("enseignement", "Enseignement", ("K21",), "Enseignement"),
    ("transport", "Transport et logistique", ("N",), "Transport"),
    ("technique", "Technique et industrie", ("H", "I"), "Technique"),
)
PAR_SECTEUR = 24                 # compétences proposées par secteur (les autres restent accessibles par la recherche)
SPECIFICITE_MIN = 2.0            # fréquence dans le secteur ≥ 2 × fréquence dans l'ensemble des annonces codées
SPECIFICITE_ANNONCES_MIN = 5     # et au moins 5 annonces du secteur (évite les effets des petits effectifs)
SEUIL_REPRESENTATIVITE = 100     # en deçà, l'usage dans les annonces n'est pas représentatif : fiches ROME seules
PART_FICHES_SECTEUR = 0.5        # compétence « propre au secteur » : au moins la moitié de ses fiches ROME y sont
METHODE_CATALOGUE = ("Par secteur : compétences du profil sectoriel du banc de comparaison, puis compétences les plus "
                     "citées par les annonces rattachées au secteur (code ROME natif ou déduit, formes nominales exclues), "
                     "si elles figurent dans une fiche ROME du secteur, dans le dictionnaire historique ou sont au moins "
                     "deux fois plus fréquentes dans le secteur (5 annonces au moins) ; complété au besoin par les compétences des fiches ROME du "
                     "secteur les plus citées dans l'ensemble des annonces. Secteur peu représenté (moins de 100 annonces) : "
                     "pas de classement par l'usage, compétences propres aux fiches ROME du secteur (la moitié au moins "
                     "de leurs fiches) d'abord. Toutes les compétences détectables restent accessibles par la recherche.")
CV_DEMO = {  # CV fictifs évalués (docs/demo/v7) : PDF quand il existe, sinon DOCX
    "cv01": ("CV01 · Data Engineer", "cv01_data_engineer"),
    "cv02": ("CV02 · Infirmière", "cv02_infirmiere"),
    "cv03": ("CV03 · Assistant comptable", "cv03_assistant_comptable"),
    "cv04": ("CV04 · Chauffeur-livreur", "cv04_chauffeur_livreur"),
}
DOSSIER_CV_DEMO = RACINE / "docs" / "demo" / "v7"
TYPES_MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
ORDRE_MODALITES = {"exige": 0, "souhaite": 1, "facultatif": 2, "mentionne": 3}


def _citees_absentes(ctx, r):
    """Compétences citées par l'annonce et absentes du profil (champ déjà calculé par le moteur), avec leur modalité."""
    entree = ctx.offres.get(r.id_offre) or ()
    speciales = (entree[4] if len(entree) > 4 else None) or {}
    sortie = []
    for c in _competences_v7(ctx, r.competences_offre_non_declarees):
        modalite, methode = speciales.get(c.skill_id, ("mentionne", "alias"))
        sortie.append(CompetenceCiteeV7(**c.model_dump(), modalite=modalite, indice=methode == "nominale"))
    return sorted(sortie, key=lambda c: (c.indice, ORDRE_MODALITES.get(c.modalite, 4), c.libelle))


def profils_banc():
    """Les 10 profils sectoriels du banc, lus dans le script de comparaison sans l'exécuter (source unique)."""
    if "profils" not in _contexte_v7:
        source = (RACINE / "notebooks" / "v7" / "comparer_variantes.py").read_text(encoding="utf-8")
        valeur = next((n.value for n in ast.parse(source).body if isinstance(n, ast.Assign)
                       and any(getattr(t, "id", "") == "PROFILS" for t in n.targets)), None)
        _contexte_v7["profils"] = ast.literal_eval(valeur) if valeur is not None else []
    return _contexte_v7["profils"]


def catalogue_v7(ctx):
    detectables = set(ctx.cles_libelles)
    historiques = {slug_v7(c) for c in COMPETENCES}
    notions = {nom: [slug_v7(n) for n in notions] for nom, _m, notions, _e, _o in profils_banc()}
    local = {code: collections.Counter() for code, *_ in SECTEURS_V7}
    offres_secteur, global_, total = collections.Counter(), collections.Counter(), 0
    for code_rome, _origine, observees, *reste in ctx.offres.values():
        if not code_rome or not observees:
            continue
        speciales = (reste[1] if len(reste) > 1 else None) or {}
        utiles = [s for s in observees if speciales.get(s, ("", ""))[1] != "nominale"]
        total += 1
        secteurs_offre = [code for code, _l, prefixes, _p in SECTEURS_V7 if code_rome.startswith(prefixes)]
        for code in secteurs_offre:
            offres_secteur[code] += 1
        for s in utiles:                  # comptage en mémoire (aucune écriture : l'API reste en lecture seule)
            global_[s] += 1
            for code in secteurs_offre:
                local[code][s] += 1

    def proposable(s):
        return s in detectables and ctx.types.get(s) != "savoir_etre"

    def entree(s, n):
        c = _competences_v7(ctx, [s])[0]
        return CompetenceSecteurV7(**c.model_dump(), annonces=n)

    fiches_par_competence = collections.Counter(s for v in ctx.rome.values() for s in v)
    secteurs = []
    for code, libelle, prefixes, nom in SECTEURS_V7:
        codes_secteur = [k for k in ctx.rome if k.startswith(prefixes)]
        fiches = set().union(*(ctx.rome[k] for k in codes_secteur))
        n_sec = offres_secteur[code] or 1
        peu_represente = offres_secteur[code] < SEUIL_REPRESENTATIVITE
        choisis = [s for s in dict.fromkeys(notions.get(nom, [])) if proposable(s)]
        if peu_represente:          # pas d'usage représentatif : compétences propres aux fiches du secteur
            dans_secteur = collections.Counter(s for k in codes_secteur for s in ctx.rome[k])
            propres = sorted((s for s in fiches if proposable(s) and global_[s] and s not in choisis
                              and dans_secteur[s] >= PART_FICHES_SECTEUR * fiches_par_competence[s]),
                             key=lambda s: (-global_[s], ctx.libelles.get(s, s)))
            choisis += propres[:PAR_SECTEUR - len(choisis)]
        for s, n in sorted(local[code].items(), key=lambda x: (-x[1], ctx.libelles.get(x[0], x[0]))):
            if peu_represente:
                break
            if len(choisis) >= PAR_SECTEUR:
                break
            specifique = total and n >= SPECIFICITE_ANNONCES_MIN and (n / n_sec) >= SPECIFICITE_MIN * global_[s] / total
            if s not in choisis and proposable(s) and (s in fiches or s in historiques or specifique):
                choisis.append(s)
        if len(choisis) < PAR_SECTEUR:
            complement = sorted((s for s in fiches if proposable(s) and global_[s] and s not in choisis),
                                key=lambda s: (-global_[s], ctx.libelles.get(s, s)))
            choisis += complement[:PAR_SECTEUR - len(choisis)]
        secteurs.append(SecteurV7(code=code, libelle=libelle, annonces=offres_secteur[code], peu_represente=peu_represente,
                                  competences=[entree(s, local[code][s]) for s in choisis[:PAR_SECTEUR]]))
    savoir_etre = sorted((s for s in detectables if ctx.types.get(s) == "savoir_etre"), key=lambda s: ctx.libelles.get(s, s))
    return CatalogueCompetencesV7(secteurs=secteurs, savoir_etre=[entree(s, global_[s]) for s in savoir_etre],
                                  competences_recherchables=len(detectables),
                                  referentiel=(ctx.manifeste or {}).get("dictionary_version", ""), methode=METHODE_CATALOGUE)


@app.get("/api/v7/catalogue-competences", response_model=CatalogueCompetencesV7, tags=["Matching V7"],
         dependencies=[parametres_autorises()])
def catalogue_competences_v7():
    """Compétences du référentiel V7 proposées par secteur (regroupement ergonomique) et savoir-être ; calcul unique."""
    ctx = contexte_v7()
    if _contexte_v7.get("catalogue_ctx") is not ctx:
        _contexte_v7["catalogue"], _contexte_v7["catalogue_ctx"] = catalogue_v7(ctx), ctx
    return _contexte_v7["catalogue"]


@app.get("/api/v7/profils-demo", response_model=list[ProfilDemoV7], tags=["Matching V7"],
         dependencies=[parametres_autorises()])
def profils_demo_v7():
    """Les 10 profils fictifs sectoriels du banc de comparaison, prêts à charger dans le formulaire (modifiables)."""
    ctx = contexte_v7()
    secteurs = {nom: libelle for _c, libelle, _p, nom in SECTEURS_V7}
    sortie = []
    for nom, metier, notions, _expr, obligation in profils_banc():
        ids = [s for s in dict.fromkeys(slug_v7(n) for n in notions) if s in ctx.libelles]
        cle = None if not obligation else ("contrat" if obligation in CONTRATS else "region")
        sortie.append(ProfilDemoV7(nom=nom, secteur=secteurs.get(nom, nom), metier=metier, competences=_competences_v7(ctx, ids),
                                   **({cle: obligation, f"{cle}_obligatoire": True} if cle else {})))
    return sortie


@app.get("/api/v7/cv-demo", response_model=list[CVDemo], tags=["Matching V7"], dependencies=[parametres_autorises()])
def cv_demo():
    """CV fictifs disponibles (docs/demo/v7) : ils suivent ensuite le parcours réel POST /api/profil/cv/v7."""
    sortie = []
    for code, (libelle, base) in CV_DEMO.items():
        fmt = next((f for f in ("pdf", "docx") if (DOSSIER_CV_DEMO / f"{base}.{f}").is_file()), None)
        if fmt:
            sortie.append(CVDemo(code=code, libelle=libelle, format=fmt))
    return sortie


@app.get("/api/v7/cv-demo/{code}", tags=["Matching V7"], dependencies=[parametres_autorises()])
def cv_demo_fichier(code: str):
    """Fichier d'un CV fictif, liste blanche fermée (aucun chemin fourni par le client)."""
    if code not in CV_DEMO:
        raise HTTPException(404, "CV fictif inconnu.")
    base = CV_DEMO[code][1]
    for fmt in ("pdf", "docx"):
        chemin = DOSSIER_CV_DEMO / f"{base}.{fmt}"
        if chemin.is_file():
            return Response(chemin.read_bytes(), media_type=TYPES_MIME[fmt],
                            headers={"Content-Disposition": f'inline; filename="{base}.{fmt}"'})
    raise HTTPException(404, "CV fictif introuvable.")


@app.post("/api/matching/v7", response_model=ReponseMatchingV7, tags=["Matching V7"], dependencies=[parametres_autorises()])
def matching_v7(profil: ProfilCandidatV7, col=Depends(collection)):
    ctx = contexte_v7()
    p = moteur_v7.ProfilV7(**{**profil.model_dump(), "competences": tuple(dict.fromkeys(profil.competences))})
    try:
        resultats, examinees, tronquee, info = moteur_v7.recommander(col, p, ctx)
    except ProfilInvalide as erreur:
        raise HTTPException(422, f"Profil invalide : {erreur}") from None
    man = ctx.manifeste or {}
    return ReponseMatchingV7(
        recommandations=[RecommandationV7(
            rang=i, score_ajuste=r.score_ajuste, compatibilite=r.compatibilite, couverture=r.couverture, details=r.details,
            metier_via=r.metier_via, competences_observees_communes=_competences_v7(ctx, r.competences_observees_communes),
            competences_referentielles_communes=_competences_v7(ctx, r.competences_referentielles_communes),
            competences_non_verifiables=_competences_v7(ctx, r.competences_non_verifiables),
            competences_non_mentionnees=_competences_v7(ctx, r.competences_non_mentionnees), modalites=r.modalites,
            competences_offre_non_declarees=_citees_absentes(ctx, r),
            preuves=[x.split("|", 2)[2] for x in moteur_v7.preuves(ctx, r.id_offre, r.competences_observees_communes)][:6],
            criteres_non_evaluables=r.criteres_non_evaluables, niveau_preuve=r.niveau_preuve,
            information_offre=r.information_offre, explication=moteur_v7.explication(r, ctx), offre=resume(r.offre))
            for i, r in enumerate(resultats, start=1)],
        offres_examinees=examinees, preselection_tronquee=tronquee,
        codes_rome_metier=info["codes_rome_exacts"] + info["codes_rome_proches"],
        versions={"pipeline": man.get("pipeline_version", ""), "referentiel": man.get("dictionary_version", "")})


@app.post("/api/profil/cv/v7", response_model=PropositionsCVV7, tags=["Matching V7"],
          dependencies=[parametres_autorises("format")])
async def profil_cv_v7(request: Request, format: Literal["pdf", "docx", "txt"] = Query(...)):
    """Même lecture locale que /api/profil/cv, compétences reconnues avec le référentiel V7 (celui des offres)."""
    ctx = contexte_v7()
    contenu = bytearray()
    async for morceau in request.stream():
        contenu += morceau
        if len(contenu) > cv.TAILLE_MAX:
            raise HTTPException(413, "Fichier trop volumineux (2 Mo au plus).")
    try:
        texte = cv.lire_texte(bytes(contenu), format)
    except cv.CVIllisible as erreur:
        raise HTTPException(422, str(erreur)) from None
    a = cv_v7.analyser(texte, ctx, ctx.libelles_rome)
    return PropositionsCVV7(metiers_proposes=[MetierPropose(**m) for m in a["metiers_proposes"]],
                            competences=[CompetenceCV(**{k: c[k] for k in ("skill_id", "libelle", "type", "categorie",
                                                                           "preuve", "contexte")}) for c in a["competences"]],
                            lignes_formations=a["lignes_formations"], lignes_experiences=a["lignes_experiences"],
                            referentiel=(ctx.manifeste or {}).get("dictionary_version", ""))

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


# ── Extensions en lecture seule pour le site (S13) : catalogue ROME, couverture, agrégats ───────────────────────
# Aucune écriture, aucun index ajouté : petites collections lues en mémoire (1 923 fiches) ou agrégats MongoDB
# mis en cache. Aucune attribution ROME : la recherche par appellation renvoie des fiches du référentiel, pas des offres.

def _sans_accents(texte):
    return unicodedata.normalize("NFD", str(texte or "")).encode("ascii", "ignore").decode().lower()


def _fiches(col):
    """Les 1 923 fiches du référentiel, réduites aux champs du catalogue (lues une fois, puis en cache)."""
    def lire():
        champs = {"_id": 0, "code_rome": 1, "libelle_rome": 1, "domaine_professionnel": 1,
                  "code_domaine_professionnel": 1, "appellations": 1, "version_rome": 1}
        fiches = list(col.database[config.MONGO_COLLECTION_FICHES_ROME].find({}, champs))
        for f in fiches:
            f["_libelle"] = _sans_accents(f.get("libelle_rome"))
            f["_appellations"] = [(a, _sans_accents(a)) for a in f.get("appellations") or []]
        return sorted(fiches, key=lambda f: f["code_rome"])
    return en_cache(("fiches", id(col)), lire)


def _offres_par_code(col, champ):
    etapes = [{"$match": {champ: {"$nin": [None, ""]}}}, {"$group": {"_id": "$" + champ, "n": {"$sum": 1}}}]
    return {d["_id"]: d["n"] for d in col.aggregate(etapes, maxTimeMS=DUREE_MAX_MS)}


def _comptes_rome(col):
    return en_cache(("comptes_rome", id(col)),
                    lambda: (_offres_par_code(col, "code_rome"), _offres_par_code(col, "code_rome_enrichi")))


@app.get("/api/metiers-rome", response_model=PageMetiers, tags=["Référentiels"],
         dependencies=[parametres_autorises("q", "domaine", "offres", "page", "taille")])
def catalogue_rome(col=Depends(collection),
                   q: str | None = Query(None, min_length=2, max_length=100,
                                         description="Code ROME, intitulé de fiche ou appellation (sans accents ni casse)"),
                   domaine: str | None = Query(None, pattern=r"^[A-N](\d{2})?$",
                                               description="Grand domaine (lettre) ou domaine professionnel (ex. M15)"),
                   offres: Literal["avec", "sans"] | None = Query(None, description="Fiches avec ou sans offre associée"),
                   page: int = Query(1, ge=1, le=PAGE_MAX), taille: int = Query(20, ge=1, le=TAILLE_MAX)):
    fiches = _fiches(col)
    natifs, deduits = _comptes_rome(col)
    resultats = []
    cle = _sans_accents(q.strip()) if q else None
    for f in fiches:
        if domaine and not (f.get("code_domaine_professionnel") or f["code_rome"][:3]).startswith(domaine):
            continue
        n_nat, n_ded = natifs.get(f["code_rome"], 0), deduits.get(f["code_rome"], 0)
        if offres == "avec" and not (n_nat or n_ded) or offres == "sans" and (n_nat or n_ded):
            continue
        correspondance, rang, trouvees = None, 0, []
        if cle:
            if f["code_rome"].lower().startswith("".join(cle.split())):
                correspondance, rang = "code", 0
            elif f["_libelle"].startswith(cle):
                correspondance, rang = "intitule", 1
            elif cle in f["_libelle"]:
                correspondance, rang = "intitule", 2
            else:
                trouvees = [a for a, norme in f["_appellations"] if cle in norme]
                if not trouvees:
                    continue
                correspondance, rang = "appellation", 3
        resultats.append((rang, f, n_nat, n_ded, correspondance, trouvees))
    resultats.sort(key=lambda r: (r[0], r[1]["code_rome"]))
    debut = (page - 1) * taille
    return PageMetiers(page=page, taille=taille, total=len(resultats), fiches_referentiel=len(fiches), metiers=[
        MetierCatalogue(code_rome=f["code_rome"], libelle_rome=f["libelle_rome"],
                        domaine_professionnel=f.get("domaine_professionnel"),
                        code_domaine=f.get("code_domaine_professionnel"), offres_natives=n_nat, offres_deduites=n_ded,
                        correspondance=c, appellations_correspondantes=t[:5], appellations_correspondantes_total=len(t))
        for _, f, n_nat, n_ded, c, t in resultats[debut:debut + taille]])


@app.get("/api/metiers-rome/domaines", tags=["Référentiels"], dependencies=[parametres_autorises()])
def domaines_rome(col=Depends(collection)):
    """Domaines professionnels du référentiel (code, libellé, nombre de fiches), pour filtrer le catalogue."""
    domaines = {}
    for f in _fiches(col):
        code = f.get("code_domaine_professionnel") or f["code_rome"][:3]
        d = domaines.setdefault(code, {"code": code, "libelle": f.get("domaine_professionnel"), "fiches": 0})
        d["fiches"] += 1
    return {"domaines": sorted(domaines.values(), key=lambda d: d["code"]), "fiches": len(_fiches(col))}


@app.get("/api/metiers-rome/{code_rome}/appellations", response_model=AppellationsRome, tags=["Référentiels"],
         dependencies=[parametres_autorises()])
def appellations_rome(code_rome: str, col=Depends(collection)):
    if not re.fullmatch(CODE_ROME, code_rome):
        raise HTTPException(422, "Code ROME invalide.")
    fiche = next((f for f in _fiches(col) if f["code_rome"] == code_rome), None)
    if fiche is None:
        raise HTTPException(404, "Fiche ROME introuvable.")
    noms = list(fiche.get("appellations") or [])
    return AppellationsRome(code_rome=code_rome, libelle_rome=fiche["libelle_rome"], total=len(noms), appellations=noms)


@app.get("/api/couverture-rome", tags=["Indicateurs"], dependencies=[parametres_autorises()])
def couverture_rome(col=Depends(collection)):
    return en_cache(("couverture_rome", id(col)), lambda: _couverture_rome(col))


def _couverture_rome(col):
    total = col.estimated_document_count()
    natif = col.count_documents({"code_rome": {"$nin": [None, ""]}}, maxTimeMS=DUREE_MAX_MS)
    deduit = col.count_documents({"code_rome_enrichi": {"$nin": [None, ""]}}, maxTimeMS=DUREE_MAX_MS)
    double = col.count_documents({"code_rome": {"$nin": [None, ""]}, "code_rome_enrichi": {"$nin": [None, ""]}},
                                 maxTimeMS=DUREE_MAX_MS)
    natifs, deduits = _comptes_rome(col)
    avec_code = {"$or": [{"code_rome": {"$nin": [None, ""]}}, {"code_rome_enrichi": {"$nin": [None, ""]}}]}
    fiches = _fiches(col)
    return {
        "offres": total,
        "natif": {"offres": natif, "codes_distincts": len(natifs), "par_source": _groupes_filtre(col, "source", {"code_rome": {"$nin": [None, ""]}}),
                  "definition": "code fourni par la source (La Bonne Alternance)"},
        "deduit": {"offres": deduit, "codes_distincts": len(deduits),
                   "par_source": _groupes_filtre(col, "source", {"code_rome_enrichi": {"$nin": [None, ""]}}),
                   "par_methode": _groupes(col, "methode_rome_enrichi"), "par_confiance": _groupes(col, "confiance_rome_enrichi"),
                   "definition": "correspondance estimée à partir du libellé métier de la source (table validée) ; "
                                 "pas une attribution du recruteur"},
        "global": {"offres": natif + deduit - double, "par_source": _groupes_filtre(col, "source", avec_code),
                   "codes_distincts": len(set(natifs) | set(deduits))},
        "sans_code": total - (natif + deduit - double), "offres_aux_deux_codes": double,
        "referentiel": {"fiches": len(fiches), "fiches_avec_offres": len(set(natifs) | set(deduits)),
                        "appellations": sum(len(f.get("appellations") or []) for f in fiches),
                        "note_appellations": "libellés distincts par fiche (la source en liste 14 330 ; doublons de "
                                             "libellé fusionnés au chargement)",
                        "version": "ROME v" + "/".join(sorted({str(f["version_rome"]) for f in fiches if f.get("version_rome")}))},
        "limites": "Couverture partielle : la plupart des offres n'ont aucun code ROME. Les codes déduits ne sont pas "
                   "tous exacts pour chaque offre.",
    }


def _groupes_filtre(col, champ, filtre, limite=None):
    etapes = [{"$match": {**filtre, champ: {"$nin": [None, ""]}}}, {"$group": {"_id": "$" + champ, "n": {"$sum": 1}}},
              {"$sort": {"n": -1, "_id": 1}}]
    if limite:
        etapes.append({"$limit": limite})
    return [{"valeur": d["_id"], "offres": d["n"]} for d in col.aggregate(etapes, maxTimeMS=DUREE_MAX_MS)]


def _filtre_contexte(source, region):
    filtre = {}
    if source is not None:
        filtre["source"] = source
    if region is not None:
        filtre["region"] = region
    return filtre


def _perimetre(source, region):
    return {"source": source, "region": region, "suit_les_filtres": bool(source or region)}


@app.get("/api/indicateurs/departements", tags=["Indicateurs"],
         dependencies=[parametres_autorises("source", "region")])
def par_departement(col=Depends(collection), source: Source | None = None,
                    region: str | None = Query(None, max_length=60)):
    def calcul():
        filtre = _filtre_contexte(source, region)
        total = col.count_documents(filtre, maxTimeMS=DUREE_MAX_MS) if filtre else col.estimated_document_count()
        groupes = _groupes_filtre(col, "departement", filtre)
        return {"perimetre": _perimetre(source, region), "offres": total,
                "offres_avec_departement": sum(g["offres"] for g in groupes), "departements": groupes,
                "denominateur": "part = offres du département / offres au département connu du périmètre"}
    return en_cache(("departements", id(col), source, region), calcul)


@app.get("/api/indicateurs/mois", tags=["Indicateurs"], dependencies=[parametres_autorises("source", "region")])
def par_mois(col=Depends(collection), source: Source | None = None, region: str | None = Query(None, max_length=60)):
    def calcul():
        filtre = _filtre_contexte(source, region)
        complets = {**filtre, "periode_incomplete": False}
        return {"perimetre": _perimetre(source, region),
                "mois": sorted(_groupes_filtre(col, "mois", complets), key=lambda g: g["valeur"]),
                "offres_mois_complets": col.count_documents(complets, maxTimeMS=DUREE_MAX_MS),
                "offres_mois_incomplets": col.count_documents({**filtre, "periode_incomplete": True}, maxTimeMS=DUREE_MAX_MS),
                "regle": "mois terminés à la date de collecte seulement ; le mois de la collecte et les suivants sont "
                         "exclus car incomplets ; un mois terminé n'est pas pour autant collecté de façon exhaustive"}
    return en_cache(("mois", id(col), source, region), calcul)


NOMENCLATURES = {"source": ("metier", None), "rome_natif": ("code_rome", "metier_rome"),
                 "rome_deduit": ("code_rome_enrichi", "metier_rome_enrichi")}


@app.get("/api/indicateurs/metiers", tags=["Indicateurs"],
         dependencies=[parametres_autorises("nomenclature", "source", "region", "limite")])
def par_metier(col=Depends(collection), nomenclature: Literal["source", "rome_natif", "rome_deduit"] = "rome_natif",
               source: Source | None = None, region: str | None = Query(None, max_length=60),
               limite: int = Query(15, ge=1, le=TAILLE_MAX)):
    def calcul():
        champ, libelle = NOMENCLATURES[nomenclature]
        filtre = {**_filtre_contexte(source, region), champ: {"$nin": [None, ""]}}
        cle = {"c": "$" + champ, "l": "$" + libelle} if libelle else "$" + champ
        etapes = [{"$match": filtre}, {"$group": {"_id": cle, "n": {"$sum": 1}}}, {"$sort": {"n": -1, "_id": 1}}]
        groupes = list(col.aggregate(etapes, maxTimeMS=DUREE_MAX_MS))
        metiers = [({"code": g["_id"]["c"], "valeur": g["_id"].get("l") or g["_id"]["c"]} if libelle
                    else {"code": None, "valeur": g["_id"]}) | {"offres": g["n"]} for g in groupes]
        return {"nomenclature": nomenclature, "perimetre": _perimetre(source, region),
                "offres_renseignees": sum(m["offres"] for m in metiers), "metiers_distincts": len(metiers),
                "metiers": metiers[:limite],
                "note": {"source": "métier de la nomenclature Choisir le service public, indépendante du ROME",
                         "rome_natif": "code ROME fourni par La Bonne Alternance",
                         "rome_deduit": "code ROME estimé par la table de correspondances validée"}[nomenclature]}
    return en_cache(("metiers", id(col), nomenclature, source, region, limite), calcul)


CHAMPS_QUALITE = {"region": "region", "departement": "departement", "ville": "ville", "contrat": "contrat",
                  "employeur": "entreprise", "date_publication": "date_publication", "description": "description",
                  "lien_origine": "url_offre", "salaire": "salaire_moyen"}


def _renseigne(champ):
    """1 si le champ est renseigné (ni absent, ni nul, ni chaîne vide), sinon 0 : expression d'agrégation."""
    return {"$cond": [{"$in": [{"$ifNull": ["$" + champ, None]}, [None, ""]]}, 0, 1]}


@app.get("/api/indicateurs/qualite", tags=["Indicateurs"], dependencies=[parametres_autorises()])
def qualite(col=Depends(collection)):
    def calcul():
        sommes = {nom: {"$sum": _renseigne(champ)} for nom, champ in CHAMPS_QUALITE.items()}
        sommes["competences"] = {"$sum": {"$cond": [{"$gt": [{"$size": {"$ifNull": ["$competences", []]}}, 0]}, 1, 0]}}
        sommes["statut_connu"] = {"$sum": {"$cond": [{"$in": ["$offre_active_au_fichier", [True, False]]}, 1, 0]}}
        sommes["code_rome"] = {"$sum": {"$cond": [{"$or": [{"$eq": [_renseigne("code_rome"), 1]},
                                                            {"$eq": [_renseigne("code_rome_enrichi"), 1]}]}, 1, 0]}}
        etapes = [{"$group": {"_id": "$source", "offres": {"$sum": 1}, **sommes}}, {"$sort": {"_id": 1}}]
        sources = [{"source": d["_id"], "offres": d["offres"],
                    "champs_renseignes": {k: d[k] for k in [*CHAMPS_QUALITE, "competences", "statut_connu", "code_rome"]}}
                   for d in col.aggregate(etapes, maxTimeMS=DUREE_MAX_MS)]
        return {"sources": sources, "denominateur": "taux = offres où le champ est renseigné / offres de la source",
                "limite": "un champ renseigné n'est pas pour autant exact"}
    return en_cache(("qualite", id(col)), calcul)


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
