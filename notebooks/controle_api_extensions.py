"""Contrôle des routes d'extension de l'API (site V6) sur la base réelle : durées et concordance avec les indicateurs
validés (`data/processed/controle_powerbi_rome_v3_2026-12-15.csv`).

Prérequis : API locale lancée sur http://127.0.0.1:8000 (lecture seule). Ce script n'écrit rien et n'appelle
aucune API externe. Usage : py notebooks/controle_api_extensions.py
"""
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

API = "http://127.0.0.1:8000"
REFERENCE = Path(__file__).resolve().parents[1] / "data" / "processed" / "controle_powerbi_rome_v3_2026-12-15.csv"


def lire(chemin):
    debut = time.perf_counter()
    with urllib.request.urlopen(API + chemin, timeout=60) as reponse:
        corps = json.load(reponse)
    return corps, (time.perf_counter() - debut) * 1000


def reference():
    valeurs = {}
    with REFERENCE.open(encoding="utf-8") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            valeurs.setdefault(ligne["indicateur"], {})[ligne["dimension"]] = int(ligne["valeur"])
    return valeurs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ref = reference()
    ecarts = []

    def verifier(nom, obtenu, attendu):
        etat = "OK" if obtenu == attendu else "ÉCART"
        if obtenu != attendu:
            ecarts.append(nom)
        print(f"  {etat:5} {nom} : API {obtenu} / référence {attendu}")

    routes = ["/api/metiers-rome?taille=5", "/api/metiers-rome?q=fauconnier", "/api/metiers-rome?q=M1607",
              "/api/metiers-rome?offres=sans&taille=1", "/api/metiers-rome/domaines", "/api/metiers-rome/M1607/appellations",
              "/api/couverture-rome", "/api/indicateurs/departements", "/api/indicateurs/departements?region=Bretagne",
              "/api/indicateurs/mois", "/api/indicateurs/metiers?nomenclature=source", "/api/indicateurs/metiers?nomenclature=rome_natif",
              "/api/indicateurs/metiers?nomenclature=rome_deduit", "/api/indicateurs/qualite"]
    corps = {}
    print("Durées (premier appel, puis appel en cache) :")
    for r in routes:
        corps[r], t1 = lire(r)
        _, t2 = lire(r)
        print(f"  {t1:8.0f} ms  {t2:6.0f} ms  {r}")

    print("Concordance avec les indicateurs validés :")
    c = corps["/api/couverture-rome"]
    verifier("offres au code ROME natif", c["natif"]["offres"], ref["offres_rome_natif"]["total"])
    verifier("offres au code ROME déduit", c["deduit"]["offres"], ref["offres_rome_enrichi"]["total"])
    verifier("offres au code ROME (natif ou déduit)", c["global"]["offres"], ref["offres_rome_global"]["total"])
    verifier("offres aux deux codes", c["offres_aux_deux_codes"], ref["offres_double_code_rome"]["total"])
    verifier("codes natifs distincts", c["natif"]["codes_distincts"], ref["metiers_rome_distincts"]["total"])
    verifier("codes déduits distincts", c["deduit"]["codes_distincts"], ref["metiers_rome_enrichis_distincts"]["total"])
    verifier("fiches du référentiel", c["referentiel"]["fiches"], 1923)
    for g in c["deduit"]["par_methode"]:
        verifier(f"déduit, méthode {g['valeur']}", g["offres"], ref["offres_rome_enrichi_par_methode"][g["valeur"]])
    for g in c["global"]["par_source"]:
        verifier(f"ROME global, source {g['valeur']}", g["offres"], ref["offres_rome_global_par_source"][g["valeur"]])
    m = corps["/api/indicateurs/mois"]
    verifier("offres des mois complets", m["offres_mois_complets"], ref["offres_mois_complets"]["total"])
    verifier("offres des mois incomplets", m["offres_mois_incomplets"], ref["offres_mois_incomplets"]["total"])
    verifier("mois complets (série)", {g["valeur"]: g["offres"] for g in m["mois"]}, ref["offres_mois_complets_par_mois"])
    d = corps["/api/indicateurs/departements"]
    # Pas d'indicateur validé par département : comparaison avec un comptage direct en lecture dans MongoDB.
    # L'écart avec la région connue vient des collectivités d'outre-mer sans région (docs/limites_projet.md).
    from pymongo import MongoClient
    sys.path.insert(0, str(REFERENCE.parents[2]))
    import config
    offres = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000)[config.MONGO_DB][config.MONGO_COLLECTION]
    verifier("offres au département connu (comptage MongoDB direct)", d["offres_avec_departement"],
             offres.count_documents({"departement": {"$nin": [None, ""]}}))
    verifier("départements, Bretagne (somme = région)", corps["/api/indicateurs/departements?region=Bretagne"]["offres"],
             ref["offres_par_region"]["Bretagne"])
    s = corps["/api/indicateurs/metiers?nomenclature=source"]
    verifier("métiers source distincts", s["metiers_distincts"], ref["metiers_source_distincts"]["total"])
    n = corps["/api/indicateurs/metiers?nomenclature=rome_natif"]
    verifier("métiers ROME natifs distincts", n["metiers_distincts"], ref["metiers_rome_distincts"]["total"])
    q = corps["/api/indicateurs/qualite"]
    contrat = sum(x["champs_renseignes"]["contrat"] for x in q["sources"])
    verifier("offres au contrat connu", contrat, ref["offres_contrat_connu"]["total"])
    statut = sum(x["champs_renseignes"]["statut_connu"] for x in q["sources"])
    verifier("offres au statut connu", statut, ref["offres_statut_connu"]["total"])
    region = sum(x["champs_renseignes"]["region"] for x in q["sources"])
    verifier("offres à la région connue", region, ref["offres_region_connue"]["total"])
    print(f"Écarts : {len(ecarts)} {ecarts if ecarts else ''}")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
