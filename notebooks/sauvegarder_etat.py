"""Sauvegarde vérifiée de l'état des données avant une opération qui modifie MongoDB ou les exports.

Usage, depuis le dossier du projet :
    py -I notebooks/sauvegarder_etat.py <etiquette>          # ex. avant_html_2026-12-08

Ce que fait le script (aucune suppression, aucun écrasement) :
1. copie les exports de data/processed (offres propres CSV et Parquet, doublons, rapports, KPI) dans
   data/processed/sauvegarde_<etiquette>/ et écrit leurs empreintes SHA-256 ;
2. copie la collection MongoDB `offres` dans `offres_sauvegarde_<etiquette>` (agrégation $out, côté serveur) ;
3. contrôle la copie : même nombre de documents et même empreinte dbHash que la collection d'origine ;
4. écrit un manifeste (effectifs, empreintes, liste des index à recréer) et la procédure de restauration.

Le script s'arrête (code 1) si le dossier ou la collection de sauvegarde existe déjà, ou si le contrôle échoue.
Variables facultatives : MONGO_URI, MONGO_DB (sinon lues par config.py).
"""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

from pymongo import MongoClient

sys.stdout.reconfigure(encoding="utf-8")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
import config  # noqa: E402

EXPORTS = ["offres_clean.parquet", "offres_clean.csv", "doublons_supprimes.csv", "lba_objets_ambigus.csv",
           "exploration.md", "rapport_nettoyage.md"]


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def main(etiquette: str) -> int:
    if not etiquette.replace("-", "_").replace("_", "").isalnum():
        print("Étiquette invalide : lettres, chiffres, « - » et « _ » seulement.")
        return 1
    processed = Path(config.PROCESSED_DIR)
    dossier = processed / f"sauvegarde_{etiquette}"
    nom_collection = "offres_sauvegarde_" + etiquette.replace("-", "_")
    db = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)[config.MONGO_DB]
    if dossier.exists() or nom_collection in db.list_collection_names():
        print(f"Sauvegarde déjà présente ({dossier.name} ou {nom_collection}) : rien n'est écrasé.")
        return 1

    # 1. Exports
    fichiers = [processed / n for n in EXPORTS if (processed / n).exists()]
    fichiers += sorted((processed / "kpi").glob("*.csv"))
    taille = sum(f.stat().st_size for f in fichiers)
    libre = shutil.disk_usage(processed).free
    if libre < 3 * taille:
        print(f"Espace disque insuffisant : {libre} octets libres pour {taille} à copier (marge x3).")
        return 1
    empreintes = []
    for f in fichiers:
        cible = dossier / f.relative_to(processed)
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, cible)
        e_orig, e_copie = sha256(f), sha256(cible)
        if e_orig != e_copie:
            print(f"Copie différente de l'original : {f.name}")
            return 1
        empreintes.append(f"{e_copie}  {f.relative_to(processed).as_posix()}")
    (dossier / "empreintes_exports.sha256").write_text("\n".join(empreintes) + "\n", encoding="utf-8")

    # 2. et 3. MongoDB
    n_orig = db.offres.count_documents({})
    index = [{"cle": list(i["key"].items()), "unique": bool(i.get("unique", False)), "nom": i["name"]}
             for i in db.offres.list_indexes()]
    db.offres.aggregate([{"$match": {}}, {"$out": nom_collection}])
    n_copie = db[nom_collection].count_documents({})
    hashes = db.command("dbHash", collections=["offres", nom_collection])["collections"]
    if n_copie != n_orig or hashes["offres"] != hashes[nom_collection]:
        print(f"Contrôle MongoDB échoué : {n_orig} / {n_copie} documents ; dbHash différents.")
        return 1
    par_source = {d["_id"]: d["n"] for d in db.offres.aggregate([{"$group": {"_id": "$source", "n": {"$sum": 1}}}])}

    # 4. Manifeste et procédure
    manifeste = {"date": datetime.now().isoformat(timespec="seconds"), "base": config.MONGO_DB,
                 "collection_origine": "offres", "collection_sauvegarde": nom_collection,
                 "documents": n_copie, "documents_par_source": par_source, "dbhash": hashes["offres"],
                 "index_a_recreer": index, "exports": len(fichiers), "octets_exports": taille}
    (dossier / "manifeste_mongodb.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    (dossier / "RESTAURATION.md").write_text(f"""# Restauration de la sauvegarde « {etiquette} »

Sauvegarde vérifiée le {manifeste['date']} : {n_copie} documents, dbHash identique à `offres` au moment de la copie,
{len(fichiers)} exports copiés et contrôlés par empreinte. Les index ne sont pas copiés par `$out` : leur liste est
dans `manifeste_mongodb.json`.

## Restaurer MongoDB (seulement sur décision de Ramata)
1. Contrôler la sauvegarde : `db.{nom_collection}.count_documents({{}})` = {n_copie} et dbHash = celui du manifeste.
2. Copier la sauvegarde vers `offres` (remplace la collection, la sauvegarde reste intacte) :
   `py -I -c "from pymongo import MongoClient; db=MongoClient()['{config.MONGO_DB}']; db.{nom_collection}.aggregate([{{'$match': {{}}}}, {{'$out': 'offres'}}])"`
3. Recréer les index : relancer `py run_pipeline.py --from chargement` après avoir restauré les exports (le chargement
   recrée les index et ne modifie pas les documents identiques).
4. Contrôler : effectif et dbHash égaux au manifeste.

## Restaurer les exports
Depuis `data/processed`, recopier les fichiers de ce dossier à leur place, puis vérifier :
`sha256sum -c sauvegarde_{etiquette}/empreintes_exports.sha256` (chemins relatifs à `data/processed`).
""", encoding="utf-8")
    print(f"Sauvegarde vérifiée : {dossier} ; {nom_collection} ({n_copie} documents, dbHash identique) ; "
          f"{len(fichiers)} exports ({taille} octets).")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(sys.argv[1]))
