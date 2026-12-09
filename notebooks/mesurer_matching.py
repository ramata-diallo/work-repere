"""Mesure du moteur de matching sur la base MongoDB réelle, avec des profils candidats FICTIFS (données
synthétiques de test). Lecture seule. Affiche, pour chaque profil : offres examinées, présélection tronquée ou non,
durée (médiane de 5 exécutions, première exécution comprise) et Top 5 (identifiant, scores, intitulé).

Usage : py -I notebooks/mesurer_matching.py
"""
import statistics
import sys
import time
from pathlib import Path

from pymongo import MongoClient

sys.stdout.reconfigure(encoding="utf-8")
RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]
import config  # noqa: E402
from matching import Profil, recommander  # noqa: E402

PROFILS = {
    "fictif 1 — data, Paris": Profil(metier="analyste données", competences=("Python", "SQL", "Excel"),
                                     departement="75", region="Île-de-France"),
    "fictif 2 — alternance cuisine": Profil(metier="cuisinier", competences=("Travail en équipe",), region="Bretagne",
                                            contrat="Alternance", contrat_obligatoire=True),
    "fictif 3 — reconversion administratif": Profil(metier="assistant administratif", competences=("Excel", "Communication"),
                                                    departement="69", actives_seulement=True),
}

with MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000) as client:
    col = client[config.MONGO_DB][config.MONGO_COLLECTION]
    print(f"Collection : {col.estimated_document_count()} documents")
    for nom, profil in PROFILS.items():
        durees = []
        for _ in range(5):
            t = time.perf_counter()
            resultats, examinees, tronquee = recommander(col, profil)
            durees.append(time.perf_counter() - t)
        print(f"\n{nom} : {examinees} offres examinées{' (présélection tronquée)' if tronquee else ''} ; "
              f"durée médiane {statistics.median(durees) * 1000:.0f} ms (min {min(durees) * 1000:.0f}, max {max(durees) * 1000:.0f})")
        for r in resultats:
            print(f"  {r.score_ajuste:5.1f} | compat {r.compatibilite:5.1f} | couv {r.couverture:5.1f} | {r.id_offre} | "
                  f"{str(r.offre.get('titre'))[:60]} | {r.statut}")
