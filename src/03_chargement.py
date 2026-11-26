"""Étape 3 : charger les offres propres dans MongoDB.

Prérequis : MongoDB lancé en local (ou modifie MONGO_URI dans config.py).
Le chargement est idempotent : relancer le script remplace les offres existantes.
"""
from pymongo import MongoClient, ReplaceOne

from common import config, load_clean


def main():
    df = load_clean()
    df = df.astype(object).where(df.notna(), None)          # NaN -> null pour MongoDB
    records = df.to_dict("records")

    client = MongoClient(config.MONGO_URI)
    col = client[config.MONGO_DB][config.MONGO_COLLECTION]
    ops = [ReplaceOne({"id_offre": r["id_offre"]}, r, upsert=True) for r in records]
    result = col.bulk_write(ops)

    for field in ["id_offre", "titre", "ville", "contrat", "date_publication"]:
        if field in df.columns:
            col.create_index(field, unique=(field == "id_offre"))

    print(f"Insérées : {result.upserted_count:,} · mises à jour : {result.modified_count:,}")
    print(f"Total dans {config.MONGO_DB}.{config.MONGO_COLLECTION} : {col.count_documents({}):,}")


if __name__ == "__main__":
    main()
