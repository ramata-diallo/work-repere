"""Configuration centrale de WORKREPÈRE.

Seul fichier à adapter quand tu changes de dataset :
renseigne COLUMN_MAP avec les noms de colonnes de TES fichiers.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Variables d'environnement lues depuis .env (copie .env.example en .env)
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# --- Chemins ---------------------------------------------------------------
# WR_RAW_DIR / WR_PROCESSED_DIR permettent de basculer sur data/sample (démo, tests)
RAW_DIR = Path(os.getenv("WR_RAW_DIR", ROOT / "data" / "raw"))          # tes datasets (CSV, JSON, XLSX)
SAMPLE_DIR = ROOT / "data" / "sample"                                    # petit échantillon versionné
PROCESSED_DIR = Path(os.getenv("WR_PROCESSED_DIR", ROOT / "data" / "processed"))
CLEAN_FILE = PROCESSED_DIR / "offres_clean.parquet"
CLEAN_CSV = PROCESSED_DIR / "offres_clean.csv"   # pour Power BI
KPI_DIR = PROCESSED_DIR / "kpi"
BMO_FILE = Path(os.getenv("WR_BMO_FILE", Path.home() / "Downloads" / "Base-open-data-BMO-2026.xlsx"))
ROME_FILE = Path(os.getenv("WR_ROME_FILE", Path.home() / "Downloads" / "261014-rome_arboprincipale-octobre-2026.xlsx"))
# Référentiel ROME complet (CSV de l'open data France Travail, extrait de RefRomeCsv.zip ; non versionné)
ROME_CSV_DIR = Path(os.getenv("WR_ROME_CSV_DIR", ROOT / "data" / "referentiels" / "rome_v62_2026-10" / "RefRomeCsv"))
# Table de correspondance figée « libellé métier de la source -> fiche ROME » (versionnée, sans appel d'API)
ROME_CORRESPONDANCES = Path(os.getenv("WR_ROME_CORRESPONDANCES", ROOT / "referentiels" / "correspondances_rome.csv"))
FICHES_ROME_FILE = PROCESSED_DIR / "rome_fiches.parquet"
# Espace disque libre minimal avant d'écrire les exports (5 Go, seuil validé ; modifiable par WR_ESPACE_LIBRE_MIN)
ESPACE_LIBRE_MIN = int(os.getenv("WR_ESPACE_LIBRE_MIN", 5_000_000_000))

# --- Correspondance des colonnes -------------------------------------------
# clé = nom standard utilisé dans tout le projet
# valeur = liste des noms possibles dans tes fichiers (le premier trouvé est pris)
COLUMN_MAP = {
    "id_source":        ["id", "job_id", "offer_id", "reference"],   # identifiant donné par le site d'origine
    "titre":            ["title", "intitule", "job_title", "poste"],
    "entreprise":       ["company", "entreprise", "company_name"],
    "ville":            ["city", "ville", "location", "lieu"],
    "region":           ["region", "state"],
    "contrat":          ["contract_type", "contrat", "type_contrat", "job_type"],
    "salaire_min":      ["salary_min", "salaire_min", "min_salary"],
    "salaire_max":      ["salary_max", "salaire_max", "max_salary"],
    "salaire_texte":    ["salary", "salaire", "salaire_texte"],
    "date_publication": ["date", "date_publication", "published_at", "date_creation"],
    "description":      ["description", "job_description", "texte"],
    "secteur":          ["sector", "secteur", "industry"],
}

# --- Normalisation des contrats --------------------------------------------
CONTRAT_MAP = {
    "cdi": "CDI", "permanent": "CDI", "full-time": "CDI",
    "cdd": "CDD", "temporary": "CDD", "contract": "CDD",
    "alternance": "Alternance", "apprentissage": "Alternance",
    "stage": "Stage", "stagiaire": "Stage", "internship": "Stage",
    "freelance": "Freelance", "independant": "Freelance", "indépendant": "Freelance",
    "interim": "Intérim", "intérim": "Intérim",
}

# --- Base de données (définie dans .env) ----------------------------------
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "work_repere")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "offres")
MONGO_COLLECTION_FICHES_ROME = os.getenv("MONGO_COLLECTION_FICHES_ROME", "rome_fiches")
