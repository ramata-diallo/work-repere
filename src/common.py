"""Fonctions partagées : lecture des sources, sauvegarde et chargement des offres.

Ordre de lecture d'une source (une source = un fichier de data/raw) :
    lire le fichier -> l'adapter si besoin (adaptateurs.py) -> renommer ses colonnes
    -> ajouter sa provenance -> vérifier son schéma -> seulement ensuite, coller toutes les sources.
Renommer AVANT de coller évite les colonnes en double quand deux sources
n'utilisent pas les mêmes noms (ex. « title » et « intitule »).
"""
import io
import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from adaptateurs import CHAMPS_DEDUITS, adapter  # noqa: E402


def lire_csv(source) -> pd.DataFrame:
    """Lit un CSV depuis un chemin ou depuis des octets déjà en mémoire (io.BytesIO).

    utf-8-sig : lit l'UTF-8 avec ou sans BOM (la marque invisible en tête de certains fichiers) ;
    sep=None : le séparateur est détecté automatiquement.
    """
    return pd.read_csv(source, sep=None, engine="python", encoding="utf-8-sig",
                       encoding_errors="replace", dtype=str)


READERS = {
    ".csv": lire_csv,
    ".json": lambda p: pd.read_json(p, dtype=False),
    ".jsonl": lambda p: pd.read_json(p, lines=True, dtype=False),
    ".xlsx": lambda p: pd.read_excel(p, dtype=str),
    ".parquet": lambda p: pd.read_parquet(p),
}

# Colonnes sans lesquelles une source est inutilisable
COLONNES_OBLIGATOIRES = ["titre"]


def nom_de_source(path: Path) -> str:
    """Nom de la source tiré du nom de fichier.

    Convention : « <source>__<date>.<ext> », par ex. « france_travail__2026-11-17.json » -> « france_travail ».
    Sans « __ », le nom du fichier entier (sans extension) sert de nom de source.
    """
    return path.stem.split("__")[0]


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Renomme les colonnes d'UNE source vers les noms standard de config.COLUMN_MAP."""
    lower = {c.lower().strip(): c for c in df.columns}
    rename = {}
    for std, candidates in config.COLUMN_MAP.items():
        if std in df.columns:                      # déjà au bon nom : rien à faire
            continue
        for cand in candidates:
            if cand.lower() in lower:
                rename[lower[cand.lower()]] = std
                break
    df = df.rename(columns=rename)
    # Si un fichier contenait deux colonnes pour la même information, on garde la première
    doublons = df.columns[df.columns.duplicated()].tolist()
    if doublons:
        print(f"    colonnes en double ignorées : {', '.join(doublons)}")
        df = df.loc[:, ~df.columns.duplicated()]
    return df


def verifier_schema(df: pd.DataFrame, nom: str) -> None:
    """Arrête le pipeline avec un message clair si une colonne obligatoire manque."""
    manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in df.columns]
    if manquantes:
        raise ValueError(
            f"Source « {nom} » : colonne(s) obligatoire(s) absente(s) : {', '.join(manquantes)}. "
            f"Ajoute le nom utilisé par ce fichier dans COLUMN_MAP (config.py)."
        )
    absentes = [c for c in config.COLUMN_MAP if c not in df.columns]
    if absentes:
        print(f"    colonnes standard absentes : {', '.join(absentes)}")


CARACTERE_DE_REMPLACEMENT = "�"   # « � » : ce que l'option encoding_errors="replace" met à la place d'un octet illisible


def diagnostic_encodage(path: Path) -> dict:
    """Diagnostic d'encodage d'un fichier sur disque (voir diagnostic_encodage_octets)."""
    return diagnostic_encodage_octets(path.read_bytes())


def diagnostic_encodage_octets(data: bytes) -> dict:
    """Compte, dans le contenu d'un fichier texte, les octets illisibles en UTF-8 (vraie corruption à la lecture).

    Le fichier est décodé deux fois, ligne par ligne :
    - avec errors="replace", chaque octet illisible devient « � » ;
    - avec errors="ignore", les octets illisibles disparaissent, mais un « � » déjà écrit
      correctement dans le fichier source est conservé.
    La différence donne les remplacements faits à la lecture. Le contrôle porte sur les octets du
    fichier, pas sur l'affichage : un accent mal affiché par le terminal n'est pas compté.

    Retourne {"remplacements": nombre de « � » créés à la lecture,
              "lignes": numéros des lignes du fichier concernées,
              "deja_dans_la_source": nombre de « � » présents dans le fichier lui-même}.
    """
    remplacements, deja, lignes = 0, 0, []
    for numero, ligne in enumerate(data.split(b"\n"), start=1):
        avec_remplacement = ligne.decode("utf-8", errors="replace").count(CARACTERE_DE_REMPLACEMENT)
        deja_present = ligne.decode("utf-8", errors="ignore").count(CARACTERE_DE_REMPLACEMENT)
        if avec_remplacement > deja_present:
            remplacements += avec_remplacement - deja_present
            lignes.append(numero)
        deja += deja_present
    return {"remplacements": remplacements, "lignes": lignes, "deja_dans_la_source": deja}


def lire_une_source(path: Path) -> pd.DataFrame:
    """Lit un fichier, l'adapte, renomme ses colonnes, ajoute sa provenance et vérifie son schéma.

    Un CSV est lu une seule fois sur le disque : ses octets servent au diagnostic d'encodage,
    puis sont transmis à pandas depuis la mémoire (io.BytesIO), avec les mêmes options de lecture.
    """
    octets = None
    if path.suffix.lower() == ".csv":
        octets = path.read_bytes()
        diag = diagnostic_encodage_octets(octets)
        if diag["remplacements"]:
            print(f"    Attention : {diag['remplacements']} octet(s) illisible(s) en UTF-8 dans {path.name}, "
                  f"remplacé(s) par « � » à la lecture (lignes du fichier : "
                  f"{', '.join(map(str, diag['lignes'][:10]))}{' …' if len(diag['lignes']) > 10 else ''}). "
                  f"Les valeurs concernées sont conservées telles quelles.")
        if diag["deja_dans_la_source"]:
            print(f"    Information : {diag['deja_dans_la_source']} caractère(s) « � » déjà présent(s) "
                  f"dans le fichier source {path.name} (non créés par la lecture).")
    df = lire_csv(io.BytesIO(octets)) if octets is not None else READERS[path.suffix.lower()](path)
    df = adapter(df, nom_de_source(path))
    df = standardize_columns(df)
    df["source"] = nom_de_source(path)
    df["source_fichier"] = path.name
    verifier_schema(df, path.name)
    print(f"  lu : {path.name} -> source « {df['source'].iloc[0] if len(df) else '?'} » "
          f"({len(df):,} lignes)")
    return df


def read_raw() -> pd.DataFrame:
    """Lit toutes les sources de data/raw, chacune normalisée séparément, puis les assemble."""
    fichiers = [p for p in sorted(config.RAW_DIR.iterdir()) if p.suffix.lower() in READERS]
    if not fichiers:
        raise FileNotFoundError(f"Aucun fichier lisible dans {config.RAW_DIR}")
    sources = [lire_une_source(p) for p in fichiers]
    return pd.concat(sources, ignore_index=True)


# Champs dont on mesure le remplissage (KPI, interface, documentation)
CHAMPS_COMPLETUDE = {
    "titre": "Métier (titre)",
    "entreprise": "Entreprise",
    "ville": "Ville",
    "region": "Région",
    "contrat": "Type de contrat",
    "salaire_moyen": "Salaire",
    "date_publication": "Date de publication",
    "description": "Description (compétences)",
}


def taux_de_completude(df: pd.DataFrame) -> pd.DataFrame:
    """Pour chaque champ suivi : offres renseignées, dont collectées et dont déduites, total et taux en %.

    Sert de dénominateur aux indicateurs : un KPI calculé sur 5 offres sur 144
    ne se lit pas comme un KPI calculé sur 144 offres.

    Une valeur est « collectée » si elle vient du fichier source, « déduite » si un adaptateur
    l'a fixée (registre CHAMPS_DEDUITS, src/adaptateurs.py). taux_collecte_pct ne compte que
    les valeurs collectées : c'est le vrai taux de remplissage par la source.
    """
    total = len(df)
    sources = df["source"].astype("string") if "source" in df else pd.Series(pd.NA, index=df.index, dtype="string")
    lignes = []
    for champ, libelle in CHAMPS_COMPLETUDE.items():
        if champ in df:
            valeurs = df[champ].astype("string").str.strip()
            renseignee = valeurs.notna() & (valeurs != "")
        else:
            renseignee = pd.Series(False, index=df.index)
        sources_qui_deduisent = [s for s, champs in CHAMPS_DEDUITS.items() if champ in champs]
        deduite = renseignee & sources.isin(sources_qui_deduisent).fillna(False)
        nb_renseignees, nb_deduites = int(renseignee.sum()), int(deduite.sum())
        nb_collectees = nb_renseignees - nb_deduites

        if nb_renseignees == 0:
            origine = "aucune valeur"
        elif nb_deduites == 0:
            origine = "collectée"
        elif nb_collectees == 0:
            origine = "déduite"
        else:
            origine = "collectée et déduite"
        presentes = [s for s in sources_qui_deduisent if (deduite & (sources == s)).any()]
        regle = " | ".join(f"{s} : {CHAMPS_DEDUITS[s][champ]['regle']} ({CHAMPS_DEDUITS[s][champ]['provenance']})"
                           for s in presentes)

        lignes.append({"champ": champ, "libelle": libelle,
                       "nb_offres_renseignees": nb_renseignees,
                       "nb_offres_collectees": nb_collectees,
                       "nb_offres_deduites": nb_deduites,
                       "nb_offres_total": total,
                       "taux_pct": round(100 * nb_renseignees / total, 1) if total else 0.0,
                       "taux_collecte_pct": round(100 * nb_collectees / total, 1) if total else 0.0,
                       "origine": origine,
                       "regle_deduction": regle})
    return pd.DataFrame(lignes)


def save_clean(df: pd.DataFrame) -> None:
    """Sauvegarde les offres propres : Parquet (pipeline) + CSV (Power BI)."""
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    try:
        df.to_parquet(config.CLEAN_FILE, index=False)
        print(f"  écrit : {config.CLEAN_FILE.name}")
    except ImportError:
        print("  pyarrow absent : Parquet ignoré, CSV seulement")
    df.to_csv(config.CLEAN_CSV, index=False, encoding="utf-8-sig")
    print(f"  écrit : {config.CLEAN_CSV.name}")


def load_clean() -> pd.DataFrame:
    """Recharge les offres propres depuis les fichiers (Parquet si disponible, sinon CSV)."""
    if config.CLEAN_FILE.exists():
        try:
            return pd.read_parquet(config.CLEAN_FILE)
        except ImportError:
            pass
    df = pd.read_csv(config.CLEAN_CSV, encoding="utf-8-sig")
    if "date_publication" in df:
        df["date_publication"] = pd.to_datetime(df["date_publication"], errors="coerce")
    return df


def load_offres() -> tuple[pd.DataFrame, str]:
    """Charge les offres pour la plateforme : MongoDB d'abord, fichiers en secours.

    Retourne (offres, origine). origine vaut :
    - « MongoDB » : les offres viennent de la base ;
    - « fichier (MongoDB vide) » : la base répond mais ne contient aucune offre ;
    - « fichier (MongoDB inaccessible) » : la base ne répond pas (non installée, éteinte, mauvais .env).
    """
    try:
        from pymongo import MongoClient
        client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)
        collection = client[config.MONGO_DB][config.MONGO_COLLECTION]
        documents = list(collection.find({}, {"_id": 0}))
        if documents:
            return pd.DataFrame(documents), "MongoDB"
        print(f"  MongoDB est vide (base « {config.MONGO_DB} ») : lecture du fichier à la place")
        return load_clean(), "fichier (MongoDB vide)"
    except Exception as erreur:                     # pymongo absent, base éteinte, mauvais .env…
        print(f"  MongoDB inaccessible ({type(erreur).__name__}) : lecture du fichier à la place")
        return load_clean(), "fichier (MongoDB inaccessible)"
