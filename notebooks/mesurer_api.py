"""Mesure des temps de réponse de l'API locale (127.0.0.1:8000) sur la base réelle, lecture seule.
Profils candidats fictifs (données synthétiques de test). Médiane de 5 appels, premier appel compris.

Usage : lancer l'API (lancer_api.ps1), puis py -I notebooks/mesurer_api.py
"""
import statistics
import sys
import time

import httpx

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:8000"
APPELS = [
    ("GET", "/api/sante", None, None),
    ("GET", "/api/offres", {"taille": 20}, None),
    ("GET", "/api/offres", {"q": "infirmier", "taille": 20}, None),
    ("GET", "/api/offres", {"q": "zzzzzz", "taille": 20}, None),
    ("GET", "/api/offres", {"source": "la_bonne_alternance", "statut": "active", "page": 3}, None),
    ("GET", "/api/offres", {"region": "Bretagne", "competence": "Anglais"}, None),
    ("GET", "/api/offres/la_bonne_alternance:6aea6c5dcc766074572b57f0", None, None),
    ("GET", "/api/indicateurs", None, None),
    ("GET", "/api/referentiels", None, None),
    ("POST", "/api/matching", None, {"metier": "analyste données", "competences": ["Python", "SQL"], "departement": "75"}),
    ("POST", "/api/matching", None, {"metier": "cuisinier", "region": "Bretagne", "contrat": "Alternance",
                                     "contrat_obligatoire": True}),
]
with httpx.Client(base_url=BASE, timeout=60) as client:
    for methode, chemin, params, corps in APPELS:
        durees, statut, info = [], None, ""
        for _ in range(5):
            t = time.perf_counter()
            r = client.request(methode, chemin, params=params, json=corps)
            durees.append(time.perf_counter() - t)
            statut = r.status_code
        j = r.json()
        if "total" in j:
            info = f"total {j['total']}, {len(j['offres'])} offres"
        elif "recommandations" in j:
            info = f"{len(j['recommandations'])} recommandations, {j['offres_examinees']} examinées, tronquée={j['preselection_tronquee']}"
        print(f"{methode:4s} {chemin:55s} {str(params or ''):55.55s} -> {statut} | médiane {statistics.median(durees) * 1000:6.0f} ms "
              f"(max {max(durees) * 1000:.0f}) | {info}")
