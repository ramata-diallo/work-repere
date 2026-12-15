"""Étape 3 : charger les offres propres dans MongoDB.

Prérequis : MongoDB lancé en local (ou modifie MONGO_URI dans config.py).
Le chargement remplace le contenu par identifiant et laisse les offres identiques intactes.
Les offres sont envoyées par lots de TAILLE_LOT : seul un lot est converti et envoyé à la fois.
"""
from uuid import uuid4

import pandas as pd
from pymongo import MongoClient, UpdateOne

from common import config, load_clean

TAILLE_LOT = 5_000
INDEX_PAGINATION = [
    [("date_publication", -1), ("id_offre", 1)],
    [("source", 1), ("date_publication", -1), ("id_offre", 1)],
    # filtres de l'API (recherche par région ou par compétence, matching par région) avec le même tri
    [("region", 1), ("date_publication", -1), ("id_offre", 1)],
    [("competences", 1), ("date_publication", -1), ("id_offre", 1)],
]


def lots(df, taille=TAILLE_LOT):
    """Découpe un tableau en tranches successives de « taille » lignes."""
    for debut in range(0, len(df), taille):
        yield df.iloc[debut:debut + taille]


def upsert_offre(offre):
    """Remplace les champs de l'offre en conservant l'identifiant interne MongoDB."""
    document = {"$mergeObjects": [{"_id": "$_id"}, {"$literal": offre}]}
    return UpdateOne({"id_offre": offre["id_offre"]}, [{"$replaceWith": document}], upsert=True)


def main():
    df = load_clean()
    with MongoClient(config.MONGO_URI) as client:
        col = client[config.MONGO_DB][config.MONGO_COLLECTION]
        charger(df, col)
        indexer_pagination(col)
        if config.FICHES_ROME_FILE.is_file():
            charger_fiches_rome(pd.read_parquet(config.FICHES_ROME_FILE),
                                client[config.MONGO_DB][config.MONGO_COLLECTION_FICHES_ROME])


def indexer_pagination(col):
    """Indexe la pagination globale et la pagination d'une source sélectionnée."""
    for champs in INDEX_PAGINATION:
        if all(champ != "source" for champ, _ in champs) or col.find_one({"source": {"$exists": True}}, {"_id": 1}):
            col.create_index(champs)


def charger(df, col):
    """Charge par lots et retourne les compteurs utiles pour vérifier une relance."""
    if df["id_offre"].isna().any() or not df["id_offre"].is_unique:
        raise ValueError("Le chargement exige un id_offre renseigné et unique pour chaque ligne.")
    col.create_index("id_offre", unique=True)

    inserees = mises_a_jour = nb_lots = 0
    for tranche in lots(df):
        tranche = tranche.astype(object).where(tranche.notna(), None)   # NaN -> null pour MongoDB
        ops = [upsert_offre(offre) for offre in tranche.to_dict("records")]
        resultat = col.bulk_write(ops, ordered=False)
        inserees += resultat.upserted_count
        mises_a_jour += resultat.modified_count
        nb_lots += 1

    for field in ["titre", "ville", "contrat", "date_publication", "code_rome", "code_rome_enrichi"]:
        if field in df.columns:
            col.create_index(field)

    print(f"Lots envoyés : {nb_lots:,} (au plus {TAILLE_LOT:,} offres chacun)")
    print(f"Insérées : {inserees:,} · mises à jour : {mises_a_jour:,}")
    total = col.count_documents({})
    if inserees or mises_a_jour:
        col.database["versions_offres"].update_one(
            {"_id": col.name}, {"$set": {"version": uuid4().hex}}, upsert=True)
    print(f"Total dans {col.full_name} : {total:,}")
    return inserees, mises_a_jour, total


def charger_fiches_rome(fiches, col):
    """Charge le référentiel des fiches ROME (une par code), séparé des offres : les compétences du métier
    n'y sont jamais recopiées. Remplacement par code, idempotent."""
    if fiches["code_rome"].isna().any() or not fiches["code_rome"].is_unique:
        raise ValueError("Fiches ROME : code_rome renseigné et unique exigé.")
    col.create_index("code_rome", unique=True)
    inserees = mises_a_jour = 0
    for tranche in lots(fiches, 500):
        tranche = tranche.astype(object).where(tranche.notna(), None)
        ops = [UpdateOne({"code_rome": f["code_rome"]},
                         [{"$replaceWith": {"$mergeObjects": [{"_id": "$_id"}, {"$literal": {
                             k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in f.items()}}]}}], upsert=True)
               for f in tranche.to_dict("records")]
        r = col.bulk_write(ops, ordered=False)
        inserees += r.upserted_count
        mises_a_jour += r.modified_count
    print(f"Fiches ROME : insérées {inserees:,} · mises à jour {mises_a_jour:,} · total {col.count_documents({}):,}")
    return inserees, mises_a_jour


if __name__ == "__main__":
    main()
