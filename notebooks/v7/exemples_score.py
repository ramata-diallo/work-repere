"""Trois exemples de score V7 détaillés pour la soutenance (élevé, intermédiaire, faible), recalculés depuis les
données de l'index et vérifiés contre le moteur.   py notebooks/v7/exemples_score.py → docs/preuves_v7/exemples_score.json
"""
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
from pymongo import MongoClient  # noqa: E402

import config  # noqa: E402
import cv  # noqa: E402
from v7 import cv_v7, moteur  # noqa: E402

CAS = [("élevé", "la_bonne_alternance:6abd880bd46e986892b9e15f"),
       ("intermédiaire", "choisir_service_public:2026-2463843"),
       ("faible", "choisir_service_public:2026-2465311")]


def main():
    ctx = moteur.charger_contexte(config.PROCESSED_DIR / "v7", config.ROME_CSV_DIR)
    col = MongoClient(config.MONGO_URI)[config.MONGO_DB][config.MONGO_COLLECTION]
    texte = cv.lire_texte((RACINE / "docs" / "demo" / "v7" / "cv01_data_engineer.txt").read_bytes(), "txt")
    a = cv_v7.analyser(texte, ctx, ctx.libelles_rome)
    p = moteur.ProfilV7(metier="Data engineer", competences=tuple(c["skill_id"] for c in a["competences"]))
    ex, pr = moteur.codes_metier(p.metier, ctx.appellations)
    lib = lambda ids: [ctx.libelles.get(s, s) for s in ids]   # noqa: E731
    sortie = {"profil": {"metier": p.metier, "competences": lib(p.competences),
                         "poids_total": sum(moteur.POIDS_SAVOIR_ETRE if ctx.types.get(s) == "savoir_etre" else 1 for s in p.competences)},
              "versions": [ctx.manifeste["pipeline_version"], ctx.manifeste["dictionary_version"]], "exemples": []}
    for niveau, oid in CAS:
        o = col.find_one({"id_offre": oid}, {"_id": 0, "id_offre": 1, "titre": 1, "contrat": 1, "region": 1,
                                             "offre_active_au_fichier": 1, "code_rome": 1, "code_rome_enrichi": 1, "metier": 1})
        r = moteur.evaluer(p, o, ctx, ex, pr)
        code, origine, obs, couv, *reste = ctx.offres[oid]
        sortie["exemples"].append({
            "niveau": niveau, "offre": o, "rome": [code, origine], "information": couv,
            "competences_offre": lib(obs), "modalites": (reste[0] if reste else None) or {},
            "communes_citees": lib(r.competences_observees_communes), "communes_fiche_rome": lib(r.competences_referentielles_communes),
            "non_mentionnees": len(r.competences_non_mentionnees), "non_verifiables": len(r.competences_non_verifiables),
            "details": r.details, "compatibilite": r.compatibilite, "couverture": r.couverture, "score": r.score_ajuste,
            "metier_via": r.metier_via, "explication": moteur.explication(r, ctx)})
        print(niveau, r.score_ajuste, r.details, len(obs))
    (RACINE / "docs" / "preuves_v7" / "exemples_score.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
