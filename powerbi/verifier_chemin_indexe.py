"""Vérifie ce que Git stockerait pour les fichiers expressions.tmdl du projet Power BI, sans modifier l'index
du dépôt ni créer de commit : les fichiers sont ajoutés à un index TEMPORAIRE (GIT_INDEX_FILE), donc en passant
réellement par le filtre configuré, puis le contenu indexé est relu et contrôlé.

Échec (code 1) si le filtre n'est pas configuré ou ne s'exécute pas, si le contenu indexé contient un chemin du
poste ou ne contient pas la valeur d'exemple. Le chemin trouvé n'est jamais affiché.
Usage, depuis la racine du dépôt : python -I powerbi/verifier_chemin_indexe.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "powerbi"))
from neutraliser_chemin import CHEMIN_PERSONNEL, VALEUR_EXEMPLE  # noqa: E402


def git(*args, env=None, binaire=False):
    r = subprocess.run(["git", *args], cwd=RACINE, env=env, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} a échoué : {r.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return r.stdout if binaire else r.stdout.decode("utf-8").strip()


def main():
    fichiers = sorted(p.relative_to(RACINE).as_posix() for p in (RACINE / "powerbi" / "projet").rglob("expressions.tmdl"))
    if not fichiers:
        print("Aucun fichier expressions.tmdl : rien à vérifier.")
        return 0
    erreurs = []
    try:
        clean = git("config", "--get", "filter.dossier_donnees.clean")
        requis = git("config", "--get", "filter.dossier_donnees.required")
    except RuntimeError:
        print("ÉCHEC : filtre dossier_donnees non configuré (python -I powerbi/installer_filtre_git.py).")
        return 1
    print("Filtre clean configuré :", "interpréteur désigné par son chemin" if clean.startswith('"') else clean,
          "; required =", requis)
    if requis != "true":
        erreurs.append("filter.dossier_donnees.required doit valoir true")
    with tempfile.TemporaryDirectory() as dossier:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(dossier) / "index_temporaire")}
        for f in fichiers:
            if git("check-attr", "filter", "--", f).rsplit(":", 1)[-1].strip() != "dossier_donnees":
                erreurs.append(f"{f} : attribut filter=dossier_donnees absent")
                continue
            try:
                git("add", "--", f, env=env)
                indexe = git("cat-file", "blob", f":{f}", env=env, binaire=True)
            except RuntimeError as erreur:
                erreurs.append(f"{f} : indexation refusée ({str(erreur).splitlines()[0][:120]})")
                continue
            if CHEMIN_PERSONNEL.search(indexe):
                erreurs.append(f"{f} : chemin du poste présent dans le contenu indexé")
            elif VALEUR_EXEMPLE.encode("utf-8") not in indexe:
                erreurs.append(f"{f} : valeur d'exemple absente du contenu indexé")
            else:
                print(f"OK {f} : contenu indexé neutralisé ({len(indexe)} octets)")
    for e in erreurs:
        print("ÉCHEC", e)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
