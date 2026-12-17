"""Comparaison V6 corrigée / variante « ancrée » (laboratoire de l'audit indépendant) / V7 sur 13 profils (10 profils historiques +
3 CV fictifs). Même base MongoDB (lecture seule), mêmes critères, même définition de l'éligibilité.

    py notebooks/v7/comparer_variantes.py [chemin du classements.csv du laboratoire]

Sorties (docs/preuves_v7/) : comparaison_top5.csv (tous les top 5), comparaison_mesures.json (mesures automatiques),
grille_annotation.csv (relecture humaine anonymisée, variantes masquées, ordre aléatoire à graine fixe) et
grille_cle.csv (correspondance, à ne pas ouvrir avant l'annotation).

Mesures automatiques, aucune n'est une précision : respect des critères obligatoires, cohérence ROME (offre rattachée à
une fiche du métier demandé ; partiellement circulaire pour la V7 qui utilise ce signal), repère lexical de l'intitulé
(expression du laboratoire), part des recommandations avec compétences observées, temps de réponse, recouvrement.
"""
import csv
import json
import os
import random
import re
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE), str(RACINE / "notebooks" / "matching_lab")]
import config  # noqa: E402
import cv  # noqa: E402
import matching as v6  # noqa: E402
from pymongo import MongoClient  # noqa: E402
from v7 import cv_v7, moteur  # noqa: E402
from v7.referentiel import slug  # noqa: E402

SORTIE = RACINE / "docs" / "preuves_v7"
GRAINE = 20261216
PROFILS = [  # (nom, métier, compétences (notions), expression de contrôle de l'intitulé, obligation)
    ("Data", "data analyst", ["Python", "SQL", "Excel", "Analyse de données"], r"data analyst|analyste (?:de |des )?donnees", None),
    ("RH", "assistant ressources humaines", ["Excel", "Gestion du personnel", "Gestion de dossiers"], r"assistant.*(?:ressources humaines|\brh\b)", None),
    ("Administration", "assistant administratif", ["Excel", "Accueil du public", "Traitement du courrier"], r"assistant.*administrati", None),
    ("Finance", "Assistant comptable", ["Comptabilité générale", "Saisie comptable", "Rapprochement bancaire", "Facturation", "TVA", "Lettrage", "Excel", "Sage", "Travail en équipe", "Autonomie", "Rigueur", "Tableaux croisés dynamiques"], r"assistant.*comptab|aide comptab", None),
    ("Santé", "infirmier", ["Soins infirmiers", "Prélèvements sanguins", "Surveillance clinique", "Travail en équipe"], r"infirmi|\bide\b", None),
    ("Restauration", "cuisinier", ["Cuisson", "Hygiène alimentaire", "Préparation culinaire", "Travail en équipe"], r"cuisin", "Bretagne"),
    ("Commerce", "vendeur", ["Encaissement", "Mise en rayon", "Relation client"], r"vendeu|conseill.*vente", "Alternance"),
    ("Enseignement", "professeur de mathématiques", ["Évaluation des acquis", "Gestion de classe"], r"math", None),
    ("Transport", "chauffeur poids lourd", ["Conduite poids lourd", "Manutention", "Permis B"], r"(?:chauffeur|conducteur).*(?:poids lourd|routier|\bpl\b|spl)", None),
    ("Technique", "technicien de maintenance", ["Maintenance préventive", "Diagnostic de panne", "Lecture de plans"], r"technicien.*maintenance|maintenance.*technic", None),
]
CV = {"CV01 Data engineer": ("cv01_data_engineer", r"data engineer|ingenieur.*donnee|data ingenieur"),
      "CV02 Infirmière": ("cv02_infirmiere", r"infirmi|\bide\b"),
      "CV03 Assistant comptable": ("cv03_assistant_comptable", r"assistant.*comptab|aide comptab|comptable")}


def sans_accents(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", (t or "").lower()) if not unicodedata.combining(c))


def main():
    labo = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    col = MongoClient(config.MONGO_URI if hasattr(config, "MONGO_URI") else "mongodb://localhost:27017")[config.MONGO_DB].offres
    ctx = moteur.charger_contexte(Path(os.getenv("WR_V7_INDEX", config.PROCESSED_DIR / "v7")), config.ROME_CSV_DIR)
    profils = []
    for nom, metier, notions, expr, obl in PROFILS:
        profils.append((nom, metier, notions, None, expr, obl))
    for nom, (fichier, expr) in CV.items():
        verite = json.loads((RACINE / "docs" / "demo" / "v7" / f"{fichier}_verite.json").read_text(encoding="utf-8"))
        texte = (RACINE / "docs" / "demo" / "v7" / f"{fichier}.txt").read_text(encoding="utf-8")
        a7 = cv_v7.analyser(texte, ctx)
        a6 = cv.analyser(texte)
        profils.append((nom, verite["metier_cible"].split(" / ")[0], a6["competences_matching"],
                        [c["skill_id"] for c in a7["competences"]], expr, None))
    ancre = {}
    if labo and labo.exists():
        with open(labo, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r["methode"] == "ancre":
                    ancre.setdefault(r["profil"], []).append(r["id_offre"])
    lignes, mesures = [], {}
    for nom, metier, notions, ids_v7, expr, obl in profils:
        cle_obl = None if not obl else ("contrat" if obl == "Alternance" else "region")
        extra = {cle_obl: obl, cle_obl + "_obligatoire": True} if obl else {}
        comps_v6 = tuple(n for n in notions if n in v6.COMPETENCES)
        t = time.perf_counter()
        r6, n6, _ = v6.recommander(col, v6.Profil(metier=metier, competences=comps_v6, **extra))
        d6 = time.perf_counter() - t
        ids7 = tuple(ids_v7) if ids_v7 is not None else tuple(slug(n) for n in notions)
        p7 = moteur.ProfilV7(metier=metier, competences=ids7, **extra)
        t = time.perf_counter()
        r7, n7, _, info = moteur.recommander(col, p7, ctx)
        d7 = time.perf_counter() - t
        exacts, proches = set(info["codes_rome_exacts"]), set(info["codes_rome_proches"])
        variantes = {"V6": [r.id_offre for r in r6], "V7": [r.id_offre for r in r7]}
        if nom in ancre:
            variantes["ancre"] = ancre[nom]
        docs = {d["id_offre"]: d for d in col.find({"id_offre": {"$in": sorted({i for v in variantes.values() for i in v})}},
                                                   {"_id": 0, "id_offre": 1, "titre": 1, "metier": 1, "entreprise": 1, "contrat": 1,
                                                    "region": 1, "code_rome": 1, "code_rome_enrichi": 1, "description": 1,
                                                    "offre_active_au_fichier": 1})}
        m = {}
        for var, ids in variantes.items():
            rx = re.compile(expr)
            def ok_obl(d):
                return not obl or d.get(cle_obl) == obl
            m[var] = {"n": len(ids),
                      "criteres_obligatoires_respectes": sum(ok_obl(docs[i]) for i in ids if i in docs),
                      "non_expirees": sum(docs[i].get("offre_active_au_fichier") is not False for i in ids if i in docs),
                      "rome_coherent": sum((docs[i].get("code_rome") or docs[i].get("code_rome_enrichi")) in (exacts | proches)
                                           for i in ids if i in docs),
                      "rome_connu": sum(bool(docs[i].get("code_rome") or docs[i].get("code_rome_enrichi")) for i in ids if i in docs),
                      "repere_lexical": sum(bool(rx.search(sans_accents(docs[i].get("titre")))) for i in ids if i in docs),
                      "avec_competences_observees": sum(bool(ctx.offres.get(i, (0, 0, ()))[2]) for i in ids)}
            for rang, i in enumerate(ids, 1):
                d = docs.get(i, {})
                lignes.append({"profil": nom, "variante": var, "rang": rang, "id_offre": i, "titre": d.get("titre", ""),
                               "code_rome": d.get("code_rome") or d.get("code_rome_enrichi") or ""})
        m["V6"]["duree_s"], m["V6"]["examinees"] = round(d6, 2), n6
        m["V7"]["duree_s"], m["V7"]["examinees"] = round(d7, 2), n7
        m["recouvrement_V6_V7"] = len(set(variantes["V6"]) & set(variantes["V7"]))
        m["codes_rome_metier"] = sorted(exacts | proches)
        mesures[nom] = m
        print(nom, {v: (x["n"], x["repere_lexical"], x["rome_coherent"], x["avec_competences_observees"]) for v, x in m.items() if isinstance(x, dict)},
              "V6", m["V6"]["duree_s"], "s V7", m["V7"]["duree_s"], "s", flush=True)
    tot = {v: {k: sum(mesures[p][v][k] for p in mesures if v in mesures[p]) for k in
               ("n", "criteres_obligatoires_respectes", "non_expirees", "rome_coherent", "rome_connu", "repere_lexical",
                "avec_competences_observees")} for v in ("V6", "ancre", "V7")}
    mesures["_total"] = tot
    print("TOTAL", tot)
    SORTIE.mkdir(exist_ok=True)
    with open(SORTIE / "comparaison_top5.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    (SORTIE / "comparaison_mesures.json").write_text(json.dumps(mesures, ensure_ascii=False, indent=1), encoding="utf-8")
    # Grille d'annotation : une ligne par (profil, offre) distincte, variantes masquées, ordre aléatoire fixe.
    paires = sorted({(l["profil"], l["id_offre"]) for l in lignes})
    random.Random(GRAINE).shuffle(paires)
    textes = {d["id_offre"]: d for d in col.find({"id_offre": {"$in": sorted({p[1] for p in paires})}},
                                                 {"_id": 0, "id_offre": 1, "titre": 1, "contrat": 1, "region": 1, "description": 1})}
    desc_profil = {p[0]: f"{p[1]} ; compétences : {', '.join(p[2]) if p[3] is None else ', '.join(ctx.libelles.get(s, s) for s in p[3])}"
                   + (f" ; obligatoire : {p[5]}" if p[5] else "") for p in profils}
    with open(SORTIE / "grille_annotation.csv", "w", encoding="utf-8-sig", newline="") as f, \
            open(SORTIE / "grille_cle.csv", "w", encoding="utf-8", newline="") as g:
        w = csv.writer(f, delimiter=";")
        w.writerow(["ligne", "profil_recherche", "intitule_offre", "contrat", "region", "extrait_description",
                    "pertinence_metier_0_1_2", "pertinence_competences_0_1_2", "hors_sujet_oui_non", "commentaire"])
        k = csv.writer(g)
        k.writerow(["ligne", "profil", "id_offre", "variantes"])
        for n, (prof, oid) in enumerate(paires, 1):
            d = textes.get(oid, {})
            w.writerow([n, desc_profil[prof], d.get("titre", ""), d.get("contrat") or "", d.get("region") or "",
                        " ".join((d.get("description") or "").split())[:300], "", "", "", ""])
            k.writerow([n, prof, oid, " ".join(sorted(l["variante"] for l in lignes if l["profil"] == prof and l["id_offre"] == oid))])
    print("grille :", len(paires), "lignes")


if __name__ == "__main__":
    main()
