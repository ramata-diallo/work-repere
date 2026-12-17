"""Reconstruit la couche dérivée du matching V7 (référentiel de compétences, liens ROME, index des offres).

    py construire_index_v7.py            # sortie : data/processed/v7/
    py construire_index_v7.py --sortie D # autre dossier (contrôle de reproductibilité)

Lecture seule : fichier nettoyé `offres_clean.parquet` et référentiel ROME local. Aucune écriture dans MongoDB.
"""
import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]

import config  # noqa: E402
from v7 import index  # noqa: E402

CONFIG_V7 = RACINE / "referentiels" / "v7" / "config_v7.json"
SORTIE_V7 = config.PROCESSED_DIR / "v7"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sortie", type=Path, default=SORTIE_V7)
    a = p.parse_args()
    try:
        man = index.construire(config.CLEAN_FILE, config.ROME_CSV_DIR, CONFIG_V7, a.sortie,
                               journal=lambda m: print(m, flush=True))
    except (index.IndexInvalide, FileNotFoundError) as e:
        print(f"ÉCHEC : {e}", file=sys.stderr)
        return 1
    s = man["statistiques"]
    print(f"OK : {s['offres']} offres, {s['offres_enrichies']} enrichies, "
          f"{s['competences_detectables']} compétences détectables, durée {man['durees']['total_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
