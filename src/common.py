"""Fonctions partagées : lecture des sources, sauvegarde et chargement des offres.

Ordre de lecture d'une source (une source = un fichier de data/raw) :
    lire le fichier -> l'adapter si besoin (adaptateurs.py) -> renommer ses colonnes
    -> ajouter sa provenance -> vérifier son schéma -> seulement ensuite, coller toutes les sources.
Renommer AVANT de coller évite les colonnes en double quand deux sources
n'utilisent pas les mêmes noms (ex. « title » et « intitule »).
"""
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from adaptateurs import CHAMPS_DEDUITS, CHAMPS_NON_APPLICABLES, LECTURE_PAR_MORCEAUX, adapter  # noqa: E402
import la_bonne_alternance as lba  # noqa: E402

# Sources livrées sous forme d'export dans un sous-dossier daté, avec un manifeste de collecte :
# data/raw/<source>/<AAAA-MM-JJ>/<fichier> + manifeste_collecte.json
SOURCES_EXPORT = {lba.SOURCE}


def lire_csv_par_morceaux(octets: bytes, source: str, sep: str, lignes_par_morceau: int,
                          date_extraction=None) -> pd.DataFrame:
    """Lit un gros CSV par morceaux (moteur C, séparateur connu) et adapte chaque morceau avant l'assemblage.

    Seules les colonnes gardées par l'adaptateur restent en mémoire : le tableau brut complet
    (toutes les colonnes de toutes les lignes) n'est jamais construit.
    """
    morceaux = pd.read_csv(io.BytesIO(octets), sep=sep, encoding="utf-8-sig", encoding_errors="replace",
                           dtype=str, chunksize=lignes_par_morceau)
    return pd.concat([adapter(m, source, date_extraction) for m in morceaux], ignore_index=True)


def date_du_fichier(path: Path):
    """Date d'extraction lue dans le nom du fichier (« <source>__AAAA-MM-JJ.ext »), ou None."""
    morceaux = path.stem.split("__")
    if len(morceaux) < 2:
        return None
    date = pd.to_datetime(morceaux[1], format="%Y-%m-%d", errors="coerce")
    return None if pd.isna(date) else date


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


def regions_bmo(path: Path) -> pd.Series:
    """Vérifie l'unicité des correspondances département et des libellés régionaux."""
    colonnes = ["Dept", "REG", "NOM_REG"]
    table = pd.read_excel(path, sheet_name="BMO_2026_open_data", usecols=colonnes, dtype="string")
    for champ in colonnes:
        table[champ] = table[champ].str.strip().replace("", pd.NA)
    table["Dept"] = table["Dept"].str.upper().str.zfill(2)
    table["REG"] = table["REG"].str.zfill(2)
    table = table.drop_duplicates()
    regions = table[["REG", "NOM_REG"]].drop_duplicates()
    if (table.empty or table.isna().any().any() or table["Dept"].duplicated().any()
            or regions["REG"].duplicated().any() or regions["NOM_REG"].duplicated().any()):
        raise ValueError("BMO 2026 : correspondances département–région manquantes ou contradictoires.")
    return table.set_index("Dept")["NOM_REG"]


def metiers_rome(path: Path) -> pd.Series:
    """Code de fiche ROME -> libellé de la fiche, lu dans l'arborescence principale du ROME (France Travail).

    Structure contrôlée (feuille « Arbo Principale … ») : colonnes lettre, deux chiffres, deux chiffres,
    libellé, code OGR. Une ligne à 5 caractères de code est une fiche ou une appellation ; la PREMIÈRE ligne
    de chaque code est la fiche (libellé de référence), les suivantes ses appellations. Les effectifs
    (domaines, domaines professionnels, fiches, appellations) doivent égaler ceux annoncés par la feuille
    « Définition », sinon le référentiel est refusé. Codes et libellés de fiche doivent être uniques.
    """
    import re as _re
    import warnings
    # Le classeur officiel n'a pas de style par défaut : avertissement d'openpyxl sans effet sur les valeurs lues
    warnings.filterwarnings("ignore", message="Workbook contains no default style", category=UserWarning,
                            module="openpyxl")
    feuilles = pd.ExcelFile(path).sheet_names
    arbo = [f for f in feuilles if f.lower().startswith("arbo")]
    if len(arbo) != 1 or "Définition" not in feuilles:
        raise ValueError(f"ROME : feuilles inattendues ({', '.join(feuilles)}).")
    definition = " ".join(pd.read_excel(path, sheet_name="Définition", header=None, dtype="string")[0].dropna())
    annonce = _re.search(r"(\d+)\s+grands domaines,\s*(\d+)\s+domaines professionnels,\s*(\d+)\s+fiches ROME"
                         r"\s+avec leurs\s+(\d+)\s+appellations", definition)
    table = pd.read_excel(path, sheet_name=arbo[0], header=None, dtype="string").iloc[1:]
    if table.shape[1] != 5 or annonce is None:
        raise ValueError("ROME : structure de l'arborescence ou de la définition non reconnue.")
    table.columns = ["domaine", "groupe", "fiche", "libelle", "ogr"]
    for col in table:
        table[col] = table[col].str.strip().replace("", pd.NA)
    lignes = table[table["fiche"].notna()].copy()
    lignes["code"] = lignes["domaine"] + lignes["groupe"] + lignes["fiche"]
    fiches = lignes.groupby("code", sort=False).head(1).set_index("code")["libelle"]
    observe = (int(table["groupe"].isna().sum()), int((table["groupe"].notna() & table["fiche"].isna()).sum()),
               len(fiches), len(lignes) - len(fiches))
    if (observe != tuple(int(n) for n in annonce.groups()) or not lignes["code"].str.fullmatch(r"[A-N]\d{4}").all()
            or fiches.isna().any() or fiches.duplicated().any()):
        raise ValueError(f"ROME : effectifs observés {observe} différents de ceux annoncés {annonce.groups()}, "
                         "ou codes et libellés non conformes.")
    return fiches


def empreinte_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()


def exports_disponibles(raw_dir: Path) -> list[tuple[str, Path, dict]]:
    """Dernier export terminé de chaque source livrée en sous-dossier (voir SOURCES_EXPORT).

    Le fichier n'est utilisé que si le manifeste indique « terminé » et si son empreinte SHA-256
    est identique à celle du manifeste : un fichier modifié ou incomplet arrête le pipeline.
    """
    trouves = []
    for source in sorted(SOURCES_EXPORT):
        dossier_source = raw_dir / source
        if not dossier_source.is_dir():
            continue
        termines = []
        for dossier in sorted(d for d in dossier_source.iterdir() if d.is_dir()):
            if not (dossier / "manifeste_collecte.json").is_file():
                continue
            manifeste = lba.lire_manifeste(dossier)
            if manifeste.get("statut") == "terminé" and (dossier / str(manifeste.get("fichier"))).is_file():
                termines.append((dossier, manifeste))
        if not termines:
            print(f"  {source} : aucun export terminé dans {dossier_source.name}/")
            continue
        dossier, manifeste = termines[-1]
        fichier = dossier / manifeste["fichier"]
        if empreinte_sha256(fichier) != manifeste.get("sha256"):
            raise ValueError(f"{source} : l'empreinte de {fichier.name} ne correspond pas au manifeste.")
        trouves.append((source, fichier, manifeste))
    return trouves


def lire_export_lba(fichier: Path, manifeste: dict, correspondance_bmo, referentiel_rome) -> pd.DataFrame:
    """Lit l'export La Bonne Alternance, écrit ses compteurs et ses objets ambigus, et renvoie les offres."""
    offres, ambigus, compteurs = lba.lire_export(fichier, manifeste["lastUpdate"], correspondance_bmo, referentiel_rome)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ambigus.to_csv(config.PROCESSED_DIR / "lba_objets_ambigus.csv", index=False, encoding="utf-8-sig")
    rapport = {"fichier": fichier.name, "sha256": manifeste.get("sha256"), "lastUpdate": manifeste["lastUpdate"],
               "referentiel_rome": "disponible" if referentiel_rome is not None else "indisponible",
               "compteurs": dict(compteurs)}
    (config.PROCESSED_DIR / "lecture_la_bonne_alternance.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"    {compteurs['objets_lus']:,} objets lus : {compteurs['offre']:,} offres, "
          f"{compteurs['recruteur']:,} recruteurs potentiels (non chargés), {compteurs['ambigu']:,} objet(s) ambigu(s)")
    offres = standardize_columns(offres)
    offres["source"] = lba.SOURCE
    offres["source_fichier"] = f"{fichier.parent.name}/{fichier.name}"
    verifier_schema(offres, fichier.name)
    return offres


def lire_une_source(path: Path, correspondance_bmo: pd.Series | None = None) -> pd.DataFrame:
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
    source, date_extraction = nom_de_source(path), date_du_fichier(path)
    if octets is not None and source in LECTURE_PAR_MORCEAUX:       # gros fichier : lu et adapté par morceaux
        df = lire_csv_par_morceaux(octets, source, date_extraction=date_extraction, **LECTURE_PAR_MORCEAUX[source])
    else:
        df = lire_csv(io.BytesIO(octets)) if octets is not None else READERS[path.suffix.lower()](path)
        df = adapter(df, source, date_extraction)
    df = standardize_columns(df)
    if source == "choisir_service_public":
        if correspondance_bmo is None:
            df["region"] = pd.Series(pd.NA, index=df.index, dtype="string")
        else:
            df["region"] = df["departement"].map(correspondance_bmo).astype("string")
    df["source"] = nom_de_source(path)
    df["source_fichier"] = path.name
    verifier_schema(df, path.name)
    print(f"  lu : {path.name} -> source « {df['source'].iloc[0] if len(df) else '?'} » "
          f"({len(df):,} lignes)")
    return df


def read_raw() -> pd.DataFrame:
    """Lit toutes les sources de data/raw, chacune normalisée séparément, puis les assemble."""
    fichiers = [p for p in sorted(config.RAW_DIR.iterdir()) if p.is_file() and p.suffix.lower() in READERS]
    exports = exports_disponibles(config.RAW_DIR)
    if not fichiers and not exports:
        raise FileNotFoundError(f"Aucun fichier lisible dans {config.RAW_DIR}")
    correspondance_bmo = None
    if any(nom_de_source(p) == "choisir_service_public" for p in fichiers) or exports:
        if config.BMO_FILE.is_file():
            correspondance_bmo = regions_bmo(config.BMO_FILE)
            print(f"  BMO 2026 : {len(correspondance_bmo)} codes département vérifiés")
        else:
            print("  BMO 2026 indisponible : régions déduites laissées vides (WR_BMO_FILE).")
    sources = [lire_une_source(p, correspondance_bmo) for p in fichiers]
    if exports:
        referentiel_rome = None
        if config.ROME_FILE.is_file():
            referentiel_rome = metiers_rome(config.ROME_FILE)
            print(f"  ROME : {len(referentiel_rome)} fiches vérifiées ({config.ROME_FILE.name})")
        else:
            print("  Référentiel ROME indisponible : metier_rome laissé vide (WR_ROME_FILE).")
        for source, fichier, manifeste in exports:
            print(f"  lu : {source}/{fichier.parent.name}/{fichier.name} (export du {manifeste['lastUpdate']})")
            sources.append(lire_export_lba(fichier, manifeste, correspondance_bmo, referentiel_rome))
    return pd.concat(sources, ignore_index=True)


# Champs dont on mesure le remplissage (KPI, interface, documentation)
CHAMPS_COMPLETUDE = {
    "titre": "Intitulé (titre)",
    "metier": "Métier",
    "entreprise": "Entreprise",
    "ville": "Ville",
    "region": "Région",
    "contrat": "Type de contrat",
    "statut_emploi": "Statut d'emploi (titulaire, contractuel)",
    "versant": "Versant de la fonction publique",
    "categorie": "Catégorie (A, A+, B, C)",
    "teletravail": "Télétravail",
    "salaire_moyen": "Salaire",
    "date_publication": "Date de publication",
    "date_fin_publication": "Date de fin de publication",
    "offre_active_au_fichier": "Offre active à la date du fichier",
    "description": "Description (compétences)",
    "sous_source": "Partenaire d'origine (sous-source)",
    "statut_offre": "Statut collecté de l'offre",
    "code_rome": "Code ROME",
    "metier_rome": "Métier ROME (référentiel)",
    "url_offre": "Lien vers l'annonce d'origine",
}


def non_applicable(df: pd.DataFrame, champ: str) -> pd.Series:
    """Vrai pour les offres d'une source où le champ est sans objet (registre CHAMPS_NON_APPLICABLES)."""
    sources = df["source"].astype("string") if "source" in df else pd.Series(pd.NA, index=df.index, dtype="string")
    concernees = [s for s, champs in CHAMPS_NON_APPLICABLES.items() if champ in champs]
    return sources.isin(concernees).fillna(False).astype(bool)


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
        sans_objet = non_applicable(df, champ)
        if champ in df:
            valeurs = df[champ].astype("string").str.strip()
            renseignee = valeurs.notna() & (valeurs != "") & ~sans_objet
        else:
            renseignee = pd.Series(False, index=df.index)
        applicables = total - int(sans_objet.sum())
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

        sources_sans_objet = sorted({s for s in sources[sans_objet].dropna().unique()})
        lignes.append({"champ": champ, "libelle": libelle,
                       "nb_offres_renseignees": nb_renseignees,
                       "nb_offres_collectees": nb_collectees,
                       "nb_offres_deduites": nb_deduites,
                       "nb_offres_indisponibles": applicables - nb_renseignees,
                       "nb_offres_non_applicables": total - applicables,
                       "nb_offres_applicables": applicables,
                       "nb_offres_total": total,
                       # dénominateur : offres pour lesquelles le champ a un sens (applicables)
                       "taux_pct": round(100 * nb_renseignees / applicables, 1) if applicables else 0.0,
                       "taux_collecte_pct": round(100 * nb_collectees / applicables, 1) if applicables else 0.0,
                       "origine": origine,
                       "regle_deduction": regle,
                       "non_applicable_pour": " | ".join(f"{s} : {CHAMPS_NON_APPLICABLES[s][champ]}"
                                                         for s in sources_sans_objet)})
    return pd.DataFrame(lignes)


def verifier_espace_libre(dossier: Path) -> None:
    """Arrête avant d'écrire des exports si l'espace libre du disque passe sous config.ESPACE_LIBRE_MIN."""
    dossier.mkdir(parents=True, exist_ok=True)
    libre = shutil.disk_usage(dossier).free
    if libre < config.ESPACE_LIBRE_MIN:
        raise OSError(f"Espace disque libre insuffisant : {libre:,} octets (< {config.ESPACE_LIBRE_MIN:,}). "
                      "Aucun export écrit.")


def save_clean(df: pd.DataFrame) -> None:
    """Sauvegarde les offres propres : Parquet (pipeline) + CSV (Power BI)."""
    verifier_espace_libre(config.PROCESSED_DIR)
    try:
        df.to_parquet(config.CLEAN_FILE, index=False)
        print(f"  écrit : {config.CLEAN_FILE.name}")
    except ImportError:
        print("  pyarrow absent : Parquet ignoré, CSV seulement")
    export = df.assign(competences=df["competences"].map(
        lambda valeurs: json.dumps(valeurs, ensure_ascii=False))) if "competences" in df else df
    export.to_csv(config.CLEAN_CSV, index=False, encoding="utf-8-sig")
    print(f"  écrit : {config.CLEAN_CSV.name}")


def load_clean() -> pd.DataFrame:
    """Recharge les offres propres depuis les fichiers (Parquet si disponible, sinon CSV)."""
    if config.CLEAN_FILE.exists():
        try:
            df = pd.read_parquet(config.CLEAN_FILE)
            if "competences" in df:
                df["competences"] = df["competences"].map(list, na_action="ignore")
            return df
        except ImportError:
            pass
    df = pd.read_csv(config.CLEAN_CSV, encoding="utf-8-sig",
                     dtype={"departement": "string", "code_postal": "string", "id_source": "string",
                            "id_partenaire": "string", "code_rome": "string"})
    if "competences" in df:
        df["competences"] = df["competences"].map(json.loads, na_action="ignore")
    for champ in ("date_publication", "date_fin_publication", "date_debut_publication_defaut"):
        if champ in df:
            df[champ] = pd.to_datetime(df[champ], errors="coerce")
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
