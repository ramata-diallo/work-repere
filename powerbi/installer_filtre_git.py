"""Installe le filtre Git `dossier_donnees` dans la configuration LOCALE du clone (non versionnée).

L'interpréteur est désigné par son chemin complet (celui qui exécute ce script), et non par le lanceur `py`,
absent de certains environnements : un filtre introuvable bloquerait l'indexation (required = true) sans
jamais laisser passer le chemin, mais empêcherait tout commit du projet Power BI.

Usage, depuis la racine du dépôt : python -I powerbi/installer_filtre_git.py   (ou py -I …)
"""
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def commande_clean(interpreteur: str) -> str:
    chemin = Path(interpreteur).as_posix()
    if '"' in chemin:
        raise ValueError("chemin d'interpréteur inattendu")
    return f'"{chemin}" -I powerbi/neutraliser_chemin.py'


def main():
    reglages = {"filter.dossier_donnees.clean": commande_clean(sys.executable),
                "filter.dossier_donnees.smudge": "cat",
                "filter.dossier_donnees.required": "true"}
    for cle, valeur in reglages.items():
        subprocess.run(["git", "config", "--local", cle, valeur], cwd=RACINE, check=True)
    attribut = subprocess.run(["git", "check-attr", "filter", "--",
                               "powerbi/projet/WORKREPERE.SemanticModel/definition/expressions.tmdl"],
                              cwd=RACINE, check=True, capture_output=True, text=True).stdout.strip()
    print("Filtre installé (configuration locale). Attribut :", attribut.rsplit(":", 1)[-1].strip())
    print("Vérifier ensuite : python -I powerbi/verifier_chemin_indexe.py")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
