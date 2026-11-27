"""Contrôle d'exactitude La Bonne Alternance : fichier brut -> offres propres -> MongoDB (lecture seule).

Le fichier brut est relu ICI, avec un code indépendant du lecteur du pipeline (src/la_bonne_alternance.py
n'est pas importé). Les résultats sont des comptes et des égalités : aucune coordonnée ni description
n'est affichée.

Usage, depuis le dossier du projet :
    py -I notebooks\\controle_exactitude_la_bonne_alternance.py <export_offres.json> <dossier des exports> <base MongoDB> [<export de référence CSP/IDF>]
Exemple : ... data\\raw\\la_bonne_alternance\\2026-11-27\\export_offres.json data\\processed\\integration_lba
          work_repere_integration_lba data\\processed\\offres_clean.parquet
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd
from pymongo import MongoClient

sys.stdout.reconfigure(encoding="utf-8")
COURRIEL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEPHONE = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")


def lire_objets(chemin):
    """Lecture indépendante : on accumule les lignes et on décode dès qu'un objet de premier niveau se ferme."""
    profondeur, dans_chaine, echappe, courant = 0, False, False, []
    with open(chemin, encoding="utf-8") as f:
        for morceau in iter(lambda: f.read(1 << 20), ""):
            debut = 0
            for i, c in enumerate(morceau):
                if dans_chaine:
                    if echappe:
                        echappe = False
                    elif c == "\\":
                        echappe = True
                    elif c == '"':
                        dans_chaine = False
                    continue
                if c == '"':
                    dans_chaine = True
                elif c == "{":
                    if profondeur == 0:
                        debut, courant = i, []
                    profondeur += 1
                elif c == "}":
                    profondeur -= 1
                    if profondeur == 0:
                        courant.append(morceau[debut:i + 1])
                        yield json.loads("".join(courant))
                        courant = []
            if profondeur > 0:
                courant.append(morceau[debut:])
                debut = 0


def utc_naif(texte):
    t = pd.to_datetime(texte, errors="coerce", utc=True)
    return None if pd.isna(t) else t.tz_localize(None)


def egalite(nom, a, b):
    manquants = a.isna() & b.isna()                       # deux valeurs manquantes sont égales
    differents = int(((a.astype("object") != b.astype("object")) & ~manquants).sum())
    print(f"  {nom:38s} égaux : {len(a) - differents:>7,} (dont {int(manquants.sum()):,} manquants des deux côtés)"
          f"   différents : {differents:,}")
    return differents


def main(brut, dossier, base, reference=None):
    print("1. Relecture indépendante du fichier brut")
    lignes, recruteurs, autres = [], set(), 0
    for o in lire_objets(brut):
        ident, label = o["identifier"]["id"], o["identifier"].get("partner_label")
        if label == "recruteurs_lba":
            recruteurs.add(ident)
            continue
        pub = o["offer"].get("publication") or {}
        codes = o["offer"].get("rome_codes") or []
        lignes.append({"id_source": ident, "brut_titre": o["offer"].get("title"),
                       "brut_entreprise": o["workplace"].get("name"),
                       "brut_url": (o.get("apply") or {}).get("url"),
                       "brut_creation": utc_naif(pub.get("creation")), "brut_expiration": utc_naif(pub.get("expiration")),
                       "brut_statut": o["offer"].get("status"), "brut_rome": codes[0] if len(codes) == 1 else None,
                       "brut_contrat": " + ".join(sorted((o.get("contract") or {}).get("type") or [])),
                       "brut_label": label})
    brut_df = pd.DataFrame(lignes).set_index("id_source")
    print(f"  objets d'offres (partner_label ≠ recruteurs_lba) : {len(brut_df):,} ; recruteurs : {len(recruteurs):,}")

    print("2. Offres propres (Parquet) et cohérence CSV")
    propres = pd.read_parquet(Path(dossier) / "offres_clean.parquet")
    lba = propres[propres["source"].eq("la_bonne_alternance")].set_index("id_source")
    ambigus = pd.read_csv(Path(dossier) / "lba_objets_ambigus.csv", dtype=str)
    print(f"  offres LBA propres : {len(lba):,} ; objets ambigus tracés : {len(ambigus):,}")
    print(f"  identifiants : propres ⊂ brut : {set(lba.index) <= set(brut_df.index)} ; "
          f"brut = propres ∪ ambigus : {set(brut_df.index) == set(lba.index) | set(ambigus['id_source'].dropna())} ; "
          f"aucun recruteur chargé : {not (set(lba.index) & recruteurs)} ; id_offre unique : {propres['id_offre'].is_unique}")
    csv = pd.read_csv(Path(dossier) / "offres_clean.csv", encoding="utf-8-sig", dtype=str)
    print(f"  CSV et Parquet : mêmes lignes : {len(csv) == len(propres)} ; mêmes identifiants : "
          f"{set(csv['id_offre']) == set(propres['id_offre'])} ; mêmes colonnes : {list(csv.columns) == list(propres.columns)}")

    print("3. Exactitude des champs (offres propres comparées au brut relu)")
    j = lba.join(brut_df, how="inner")
    espaces = lambda s: s.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    egalite("entreprise (espaces normalisés)", espaces(j["entreprise"]), espaces(j["brut_entreprise"]))
    egalite("lien de candidature", j["url_offre"], j["brut_url"])
    egalite("date de publication (UTC)", pd.to_datetime(j["date_publication"]), pd.to_datetime(j["brut_creation"]))
    egalite("date de fin (UTC)", pd.to_datetime(j["date_fin_publication"]), pd.to_datetime(j["brut_expiration"]))
    egalite("statut collecté", j["statut_offre"], j["brut_statut"])
    egalite("code ROME", j["code_rome"], j["brut_rome"])
    egalite("contrat détaillé", j["contrat_detail"], j["brut_contrat"])
    egalite("sous-source", j["sous_source"], j["brut_label"])
    titres_modifies = int((espaces(j["titre"]) != espaces(j["brut_titre"])).sum())
    print(f"  titres modifiés par clean_titre (H/F, majuscule initiale) : {titres_modifies:,} / {len(j):,}")
    desc = lba["description"].fillna("")
    print(f"  descriptions contenant encore un courriel : {int(desc.str.contains(COURRIEL).sum())} ; "
          f"un téléphone : {int(desc.str.contains(TELEPHONE).sum())}")
    print(f"  liens au format http(s) : {int(lba['url_offre'].dropna().str.match(r'https?://[^/\s]+').sum()):,} / "
          f"{int(lba['url_offre'].notna().sum()):,}")

    print(f"4. MongoDB (base {base})")
    with MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=3000) as client:
        col = client[base]["offres"]
        par_source = {r["_id"]: r["n"] for r in col.aggregate([{"$group": {"_id": "$source", "n": {"$sum": 1}}}])}
        ids_mongo = {d["id_offre"] for d in col.find({"source": "la_bonne_alternance"}, {"id_offre": 1, "_id": 0})}
        print(f"  documents par source : {par_source}")
        print(f"  identifiants LBA MongoDB = Parquet : {ids_mongo == set(propres.loc[propres['source'].eq('la_bonne_alternance'), 'id_offre'])}")
        echantillon = list(col.find({"source": "la_bonne_alternance"}, {"_id": 0}).limit(200))
        champs = ["titre", "entreprise", "url_offre", "code_rome", "metier_rome", "statut_offre", "contrat_detail"]
        ecarts = sum(1 for d in echantillon for c in champs
                     if (d.get(c) if d.get(c) is not None else None)
                     != (None if pd.isna(lba.loc[d["id_source"], c]) else lba.loc[d["id_source"], c]))
        print(f"  200 documents comparés au Parquet sur {len(champs)} champs : {ecarts} écart(s)")
        print(f"  téléphone de candidature présent dans MongoDB : {col.count_documents({'apply.phone': {'$exists': True}})} ; "
              f"champ phone : {col.count_documents({'phone': {'$exists': True}})}")

    if reference:
        print("5. Non-régression des sources précédentes (CSP, Région Île-de-France)")
        avant = pd.read_parquet(reference).set_index("id_offre")
        apres = propres[~propres["source"].eq("la_bonne_alternance")].set_index("id_offre")
        print(f"  offres : avant {len(avant):,}, après {len(apres):,} ; mêmes identifiants : {set(avant.index) == set(apres.index)}")
        communes = [c for c in avant.columns if c in apres.columns]
        nouvelles = [c for c in apres.columns if c not in avant.columns]
        apres = apres.loc[avant.index, communes]
        differences = {}
        for c in communes:
            a, b = avant[c], apres[c]
            if c == "competences":
                a, b = a.map(lambda v: tuple(v) if v is not None else None), b.map(lambda v: tuple(v) if v is not None else None)
            n = int(((a != b) & ~(a.isna() & b.isna())).sum())
            if n:
                differences[c] = n
        print(f"  colonnes communes comparées : {len(communes)} ; valeurs différentes : {differences or 'aucune'}")
        print(f"  colonnes ajoutées (vides pour ces sources, sauf exception signalée) : {nouvelles}")
        for c in nouvelles:
            remplies = propres.loc[~propres['source'].eq('la_bonne_alternance'), c].notna().sum()
            if remplies:
                print(f"    attention : {c} renseigné pour {remplies:,} offre(s) CSP/IDF")


if __name__ == "__main__":
    main(*sys.argv[1:])
