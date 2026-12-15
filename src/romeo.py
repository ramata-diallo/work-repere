"""Client de l'API ROMEO v2 de France Travail (prédiction d'appellations ROME à partir d'un texte court).

Usage PONCTUEL et manuel, jamais par le pipeline ni par les tests :
    py -I src/romeo.py <entree.csv> <dossier_sortie> --budget N [--contexte-colonne contexte]

- `entree.csv` : colonnes `identifiant` et `intitule` (et facultativement `contexte`). Rien d'autre n'est envoyé :
  ni description, ni employeur, ni coordonnée.
- `--budget` : nombre MAXIMAL d'appels de prédiction autorisés pour cette exécution. Le client refuse de démarrer
  si le nombre de lots dépasse le budget ; chaque tentative (réussie, échouée ou répétée) est décomptée.
- Identifiants lus dans `.env` (FT_CLIENT_ID, FT_CLIENT_SECRET) : jamais affichés, jamais écrits.
- Chaque réponse est enregistrée telle quelle (licence Etalab) dans le dossier de sortie, avec un journal
  `appels.jsonl` (horodatage, type, lot, statut HTTP, durée) qui distingue authentification et prédiction.

Documentation officielle : https://francetravail.io/produits-partages/catalogue/romeo/documentation
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

URL_JETON = "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
URL_PREDICTION = "https://api.francetravail.io/partenaire/romeo/v2/predictionMetiers"
SCOPE = "api_romeov2"
NOM_APPELANT = "workrepere"
MAX_PAR_APPEL = 20            # limite documentée
NB_RESULTATS = 5              # valeur par défaut documentée
DELAI_ENTRE_APPELS = 1.5      # secondes ; quota non publié : prudence
TIMEOUT = (10, 60)
REPETITIONS_MAX = 1           # une seule nouvelle tentative, après erreur serveur ou délai dépassé
ATTENTE_REPETITION = 10
CODE_ROME = re.compile(r"[A-N]\d{4}")


class ArretRomeo(RuntimeError):
    """Arrêt volontaire : authentification, quota, budget, réponse incohérente ou erreur répétée."""


class Journal:
    """Décompte et journal des requêtes, sans aucun secret."""

    def __init__(self, dossier: Path, budget: int):
        self.dossier, self.budget = Path(dossier), budget
        self.predictions = 0
        self.jetons = 0
        self.dossier.mkdir(parents=True, exist_ok=True)

    def noter(self, type_requete: str, lot, statut, duree: float, detail: str = ""):
        if type_requete == "prediction":
            self.predictions += 1
        else:
            self.jetons += 1
        ligne = {"horodatage": datetime.now(timezone.utc).isoformat(timespec="seconds"), "type": type_requete,
                 "lot": lot, "statut_http": statut, "duree_s": round(duree, 2), "detail": detail[:200]}
        with open(self.dossier / "appels.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")

    def verifier_budget(self):
        if self.predictions >= self.budget:
            raise ArretRomeo(f"Budget atteint ({self.budget} appels de prédiction) : arrêt.")


def construire_lots(lignes: list[dict], taille: int = MAX_PAR_APPEL) -> list[list[dict]]:
    if not 1 <= taille <= MAX_PAR_APPEL:
        raise ValueError(f"Taille de lot hors limites (1 à {MAX_PAR_APPEL}).")
    ids = [l["identifiant"] for l in lignes]
    if len(set(ids)) != len(ids):
        raise ValueError("Identifiants en double dans l'entrée.")
    for l in lignes:
        if not str(l.get("intitule") or "").strip():
            raise ValueError(f"Intitulé vide (identifiant {l['identifiant']}).")
    return [lignes[i:i + taille] for i in range(0, len(lignes), taille)]


def corps_requete(lot: list[dict]) -> dict:
    appellations = []
    for l in lot:
        a = {"intitule": str(l["intitule"]).strip(), "identifiant": str(l["identifiant"])}
        if l.get("contexte"):
            a["contexte"] = str(l["contexte"]).strip()
        appellations.append(a)
    return {"appellations": appellations, "options": {"nomAppelant": NOM_APPELANT, "nbResultats": NB_RESULTATS}}


def controler_reponse(lot: list[dict], reponse) -> list[dict]:
    """Vérifie la cohérence : une prédiction par intitulé envoyé, codes ROME conformes, scores entre 0 et 1."""
    if not isinstance(reponse, list):
        raise ArretRomeo("Réponse ROMEO incohérente : une liste était attendue.")
    envoyes = {str(l["identifiant"]) for l in lot}
    recus = {str(p.get("identifiant")) for p in reponse if isinstance(p, dict)}
    if recus != envoyes:
        raise ArretRomeo(f"Réponse ROMEO incohérente : {len(recus & envoyes)} identifiants sur {len(envoyes)}.")
    for p in reponse:
        for m in p.get("metiersRome") or []:
            score = m.get("scorePrediction")
            if not CODE_ROME.fullmatch(str(m.get("codeRome"))) or not isinstance(score, (int, float)) \
                    or not 0 <= score <= 1:
                raise ArretRomeo("Réponse ROMEO incohérente : code ROME ou score non conforme.")
    return reponse


def _message_sur(reponse) -> str:
    """Message d'erreur sans en-têtes ni corps de requête (aucun secret)."""
    try:
        texte = reponse.text
    except Exception:
        texte = ""
    return re.sub(r"[A-Za-z0-9_\-]{30,}", "***", texte)[:200]


def obtenir_jeton(session, journal: Journal, identifiant: str, secret: str) -> str:
    debut = time.monotonic()
    try:
        r = session.post(URL_JETON, params={"realm": "/partenaire"}, timeout=TIMEOUT,
                         data={"grant_type": "client_credentials", "client_id": identifiant,
                               "client_secret": secret, "scope": SCOPE})
    except Exception as exc:
        journal.noter("jeton", None, None, time.monotonic() - debut, type(exc).__name__)
        raise ArretRomeo(f"Authentification impossible ({type(exc).__name__}).") from None
    journal.noter("jeton", None, r.status_code, time.monotonic() - debut,
                  "" if r.status_code == 200 else _message_sur(r))
    if r.status_code != 200:
        raise ArretRomeo(f"Authentification refusée (HTTP {r.status_code}) : arrêt.")
    jeton = r.json().get("access_token")
    if not jeton:
        raise ArretRomeo("Authentification : jeton absent de la réponse.")
    return jeton


def predire_lot(session, journal: Journal, jeton: str, numero: int, lot: list[dict]) -> list[dict]:
    for tentative in range(REPETITIONS_MAX + 1):
        journal.verifier_budget()
        debut = time.monotonic()
        try:
            r = session.post(URL_PREDICTION, json=corps_requete(lot), timeout=TIMEOUT,
                             headers={"Authorization": f"Bearer {jeton}", "Accept": "application/json"})
        except Exception as exc:
            journal.noter("prediction", numero, None, time.monotonic() - debut, type(exc).__name__)
            if tentative < REPETITIONS_MAX:
                time.sleep(ATTENTE_REPETITION)
                continue
            raise ArretRomeo(f"Lot {numero} : échec répété ({type(exc).__name__}).") from None
        journal.noter("prediction", numero, r.status_code, time.monotonic() - debut,
                      "" if r.status_code == 200 else _message_sur(r))
        if r.status_code == 200:
            return controler_reponse(lot, r.json())
        if r.status_code in (401, 403, 429) or r.status_code < 500 or tentative == REPETITIONS_MAX:
            raise ArretRomeo(f"Lot {numero} : HTTP {r.status_code} ; arrêt des appels.")
        time.sleep(ATTENTE_REPETITION)
    raise ArretRomeo(f"Lot {numero} : échec.")


def executer(lignes: list[dict], dossier: Path, budget: int, session=None, identifiants=None) -> dict:
    lots = construire_lots(lignes)
    if len(lots) > budget:
        raise ArretRomeo(f"{len(lots)} lots pour un budget de {budget} appels : rien n'est envoyé.")
    journal = Journal(dossier, budget)
    if session is None:
        import requests
        session = requests.Session()
    identifiant, secret = identifiants or (os.getenv("FT_CLIENT_ID"), os.getenv("FT_CLIENT_SECRET"))
    if not identifiant or not secret:
        raise ArretRomeo("FT_CLIENT_ID ou FT_CLIENT_SECRET absent de .env : rien n'est envoyé.")
    jeton = obtenir_jeton(session, journal, identifiant, secret)
    resultats, erreur = [], None
    try:
        for numero, lot in enumerate(lots, start=1):
            if numero > 1:
                time.sleep(DELAI_ENTRE_APPELS)
            reponse = predire_lot(session, journal, jeton, numero, lot)
            (Path(dossier) / f"reponse_lot_{numero:03d}.json").write_text(
                json.dumps(reponse, ensure_ascii=False, indent=1), encoding="utf-8")
            resultats.extend(reponse)
    except ArretRomeo as exc:
        erreur = str(exc)
    return {"lots": len(lots), "predictions_recues": len(resultats), "appels_prediction": journal.predictions,
            "requetes_jeton": journal.jetons, "erreur": erreur, "resultats": resultats}


def main(argv=None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import config  # noqa: F401  (charge .env)
    import pandas as pd
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("entree", type=Path)
    p.add_argument("sortie", type=Path)
    p.add_argument("--budget", type=int, required=True)
    a = p.parse_args(argv)
    entree = pd.read_csv(a.entree, dtype=str, keep_default_na=False)
    colonnes = [c for c in ("identifiant", "intitule", "contexte") if c in entree]
    bilan = executer(entree[colonnes].to_dict("records"), a.sortie, a.budget)
    resume = {k: v for k, v in bilan.items() if k != "resultats"}
    (a.sortie / "bilan.json").write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resume, ensure_ascii=False))
    return 0 if bilan["erreur"] is None else 1


if __name__ == "__main__":
    sys.exit(main())
