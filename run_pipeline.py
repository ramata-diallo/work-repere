"""Exécute toute la pipeline WORKREPÈRE en une commande.

Exemples :
    python run_pipeline.py                 # pipeline complète sur data/raw
    python run_pipeline.py --sample        # démo sur data/sample (sans gros dataset)
    python run_pipeline.py --skip-load     # sans MongoDB
    python run_pipeline.py --from kpi      # reprendre à une étape
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")   # sortie redirigée vers un fichier : pas d'encodage cp1252
ROOT = Path(__file__).resolve().parent
STEPS = [
    ("exploration", "01_exploration.py"),
    ("nettoyage", "02_nettoyage.py"),
    ("chargement", "03_chargement.py"),
    ("kpi", "04_kpi.py"),
]


def main():
    parser = argparse.ArgumentParser(description="Pipeline WORKREPÈRE")
    parser.add_argument("--sample", action="store_true", help="utiliser data/sample au lieu de data/raw")
    parser.add_argument("--skip-load", action="store_true", help="ne pas charger dans MongoDB")
    parser.add_argument("--from", dest="start", choices=[s for s, _ in STEPS], default="exploration",
                        help="étape de départ")
    args = parser.parse_args()

    env = os.environ.copy()
    if args.sample:
        env["WR_RAW_DIR"] = str(ROOT / "data" / "sample")
        env["WR_PROCESSED_DIR"] = str(ROOT / "data" / "processed" / "sample")
        env["MONGO_DB"] = "work_repere_demo"     # base séparée : la démo ne se mélange jamais aux vraies offres
        print("Mode démo : data/sample, base MongoDB « work_repere_demo »")

    names = [s for s, _ in STEPS]
    steps = STEPS[names.index(args.start):]
    if args.skip_load:
        steps = [s for s in steps if s[0] != "chargement"]

    t0 = time.time()
    for name, script in steps:
        print(f"\n{'=' * 60}\n▶ {name}\n{'=' * 60}")
        t = time.time()
        result = subprocess.run([sys.executable, script], cwd=ROOT / "src", env=env)
        if result.returncode != 0:
            print(f"\n✖ Échec à l'étape « {name} » (code {result.returncode}). Pipeline arrêtée.")
            sys.exit(result.returncode)
        print(f"✔ {name} terminé en {time.time() - t:.1f} s")
    print(f"\nPipeline terminée en {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
