"""Performances de démonstration (API réelle, port isolé 8002, MongoDB local en lecture seule) :
5 démarrages à froid du processus (préchargement V7 actif) puis, sur le dernier, requêtes à chaud.

    py notebooks/v7/mesurer_performances.py   → docs/preuves_v7/performances.json

Ne s'arrête que sur les processus qu'il a lui-même lancés.
"""
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
PORT = 8002
BASE = f"http://127.0.0.1:{PORT}"
PROFILS = [{"metier": "infirmier", "competences": []}, {"metier": "data engineer", "region": "Île-de-France"},
           {"metier": "comptable", "contrat": "CDI"}, {"metier": "cuisinier"}, {"metier": "chauffeur livreur"}]


def appel(chemin, corps=None, brut=None, delai=120):
    req = urllib.request.Request(BASE + chemin, data=brut if brut is not None else
                                 (json.dumps(corps).encode() if corps is not None else None),
                                 headers={"Content-Type": "application/json"} if corps is not None else {})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=delai) as r:
        r.read()
    return round(time.perf_counter() - t, 3)


def resume(v):
    return {"n": len(v), "min": min(v), "mediane": round(statistics.median(v), 3), "max": max(v)}


def demarrer():
    env = {**os.environ, "WR_V7_PRECHARGER": "1"}
    t0 = time.perf_counter()
    p = subprocess.Popen([sys.executable, "-I", "-m", "uvicorn", "api.main:app", "--port", str(PORT), "--log-level",
                          "warning"], cwd=RACINE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while True:
        try:
            appel("/api/sante", delai=2)
            break
        except Exception:
            if time.perf_counter() - t0 > 120 or p.poll() is not None:
                p.kill()
                raise RuntimeError("API non démarrée")
            time.sleep(0.2)
    t_api = time.perf_counter() - t0
    while json.loads(urllib.request.urlopen(BASE + "/api/v7/etat", timeout=5).read())["etat"] != "pret":
        if time.perf_counter() - t0 > 180:
            p.kill()
            raise RuntimeError("V7 non prête")
        time.sleep(0.2)
    return p, round(t_api, 2), round(time.perf_counter() - t0, 2)


def main():
    froids = []
    for k in range(5):
        p, t_api, t_v7 = demarrer()
        premiere = appel("/api/matching/v7", PROFILS[0])
        froids.append({"api_disponible_s": t_api, "v7_prete_s": t_v7, "premiere_requete_v7_s": premiere})
        print(froids[-1], flush=True)
        if k < 4:
            p.terminate()
            p.wait(15)
    chauds = {"matching_v7": [], "matching_v6": [], "competences_v7": [], "cv_v7": []}
    cv01 = (RACINE / "docs" / "demo" / "v7" / "cv01_data_engineer.pdf").read_bytes()
    try:
        for i in range(10):
            pr = PROFILS[i % len(PROFILS)]
            chauds["matching_v7"].append(appel("/api/matching/v7", pr))
            chauds["matching_v6"].append(appel("/api/matching", {"metier": pr["metier"]}))
            chauds["competences_v7"].append(appel("/api/v7/competences?q=" + ["pyt", "compta", "soin", "perm", "sql"][i % 5]))
            chauds["cv_v7"].append(appel("/api/profil/cv/v7?format=pdf", brut=cv01))
        try:
            import psutil
            memoire = round(psutil.Process(p.pid).memory_info().rss / 2**20)
        except ImportError:
            memoire = None
    finally:
        p.terminate()
        p.wait(15)
    sortie = {"conditions": {"machine": platform.platform(), "processeur": platform.processor(), "python": sys.version.split()[0],
                             "port": PORT, "mongodb": "local", "remarque": "poste de développement, autres applications ouvertes (dont Power BI Desktop)"},
              "froid": {"essais": froids, **{k: resume([f[k] for f in froids]) for k in froids[0]}},
              "chaud": {k: resume(v) for k, v in chauds.items()}, "memoire_processus_mo": memoire}
    (RACINE / "docs" / "preuves_v7" / "performances.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"froid": {k: v for k, v in sortie["froid"].items() if k != "essais"}, "chaud": sortie["chaud"], "memoire": memoire}, ensure_ascii=False))


if __name__ == "__main__":
    main()
