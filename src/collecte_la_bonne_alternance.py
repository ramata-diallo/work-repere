"""Collecte de l'export La Bonne Alternance : un appel, puis téléchargement immédiat en flux.

À lancer seulement avec une autorisation explicite (appel à une API externe), depuis le dossier du projet :
    py -I src/collecte_la_bonne_alternance.py --type-cle production
Le fichier est écrit dans data/raw/la_bonne_alternance/<date du jour>/ (dossier neuf, jamais écrasé).

Garanties :
- un seul appel à /api/job/v1/export, aucun nouvel essai automatique : arrêt sur HTTP 419/429 ou toute erreur ;
- l'URL signée (valable 2 minutes) est utilisée aussitôt ; sa signature n'est ni affichée ni enregistrée ;
- écriture dans un fichier .part, renommé seulement si les contrôles d'intégrité réussissent ;
- arrêt si l'espace libre du disque passe sous config.ESPACE_LIBRE_MIN (fichier .part conservé, incomplet) ;
- fichier final en lecture seule et manifeste de collecte (date, en-têtes de quota, taille, SHA-256) ;
- la clé LBA_API_KEY est lue dans .env et n'est jamais affichée.
Après une exécution, mettre à jour le compteur local des appels (voir .claude, hors dépôt).
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import stat
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import requests

sys.path.append(str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402  (charge .env)

URL_EXPORT = "https://api.apprentissage.beta.gouv.fr/api/job/v1/export"
BLOC = 1024 * 1024
CONTROLE_ESPACE_TOUS = 64 * BLOC


def maintenant():
    return datetime.now(timezone.utc).isoformat()


def libre(dossier):
    return shutil.disk_usage(dossier).free


def ecrire_manifeste(dossier, manifeste):
    (dossier / "manifeste_collecte.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=1), encoding="utf-8")


def arreter(dossier, manifeste, statut):
    manifeste["statut"] = statut
    ecrire_manifeste(dossier, manifeste)
    sys.exit(statut)


def collecter(dossier: Path, type_cle: str) -> dict:
    if dossier.exists() and any(dossier.iterdir()):
        sys.exit(f"Le dossier {dossier} n'est pas vide : arrêt, rien n'est écrasé.")
    dossier.mkdir(parents=True, exist_ok=True)
    m = {"source": "La Bonne Alternance", "route": "GET /api/job/v1/export", "type_cle": type_cle,
         "seuil_libre_octets": config.ESPACE_LIBRE_MIN, "libre_avant_octets": libre(dossier),
         "appels_api": 0, "statut": "en cours"}
    if m["libre_avant_octets"] < config.ESPACE_LIBRE_MIN:
        arreter(dossier, m, "non lancé : espace libre sous le seuil")
    cle = os.getenv("LBA_API_KEY")
    if not cle:
        arreter(dossier, m, "non lancé : LBA_API_KEY absente du .env")

    m["appel_utc"] = maintenant()
    try:
        r = requests.get(URL_EXPORT, headers={"Authorization": f"Bearer {cle}"}, timeout=60)
    except requests.RequestException as erreur:
        m["appels_api"] = 1
        arreter(dossier, m, f"arrêt : erreur réseau à l'appel d'export ({type(erreur).__name__}), aucun nouvel essai")
    finally:
        del cle
    m["appels_api"] = 1
    m["appel_http"] = r.status_code
    m["appel_entetes"] = {k: v for k, v in r.headers.items() if k.lower().startswith(("x-ratelimit", "retry-after"))}
    if r.status_code != 200:
        arreter(dossier, m, f"arrêt : HTTP {r.status_code} à l'appel d'export (aucun nouvel essai)")
    corps = r.json()
    url = corps["url"]
    parties, q = urlsplit(url), parse_qs(urlsplit(url).query)
    m.update({"lastUpdate": corps.get("lastUpdate"), "objet_hote": parties.netloc, "objet_chemin": parties.path,
              "url_validite_s": q.get("X-Amz-Expires", [None])[0], "url_signee_le": q.get("X-Amz-Date", [None])[0]})

    t0 = time.perf_counter()
    m["telechargement_debut_utc"] = maintenant()
    sha, md5, taille, minimum = hashlib.sha256(), hashlib.md5(), 0, libre(dossier)
    part = None
    try:
        g = requests.get(url, stream=True, timeout=(30, 120))
        m["telechargement_http"] = g.status_code
        garder = ("content-length", "content-type", "content-encoding", "etag", "last-modified")
        m["telechargement_entetes"] = {k: v for k, v in g.headers.items()
                                       if k.lower() in garder or k.lower().startswith("x-amz-checksum")}
        if g.status_code != 200:
            arreter(dossier, m, f"arrêt : HTTP {g.status_code} au téléchargement "
                                "(URL peut-être expirée : un nouvel appel serait nécessaire)")
        nom = "export_offres.json" + (".gz" if g.headers.get("Content-Encoding", "").lower() == "gzip" else "")
        part = dossier / (nom + ".part")
        with part.open("wb") as f:
            for bloc in g.raw.stream(BLOC, decode_content=False):   # octets exactement tels qu'envoyés
                f.write(bloc)
                sha.update(bloc)
                md5.update(bloc)
                taille += len(bloc)
                if taille % CONTROLE_ESPACE_TOUS < len(bloc):
                    minimum = min(minimum, libre(dossier))
                    if minimum < config.ESPACE_LIBRE_MIN:
                        m.update({"octets_ecrits": taille, "libre_min_octets": minimum})
                        arreter(dossier, m, "arrêt : seuil d'espace libre atteint (fichier .part conservé, incomplet)")
    except (requests.RequestException, OSError) as erreur:     # le message d'erreur pourrait contenir l'URL signée
        m["octets_ecrits"] = taille
        arreter(dossier, m, f"arrêt : erreur pendant le téléchargement ({type(erreur).__name__}), "
                            ".part conservé, incomplet")
    m.update({"telechargement_fin_utc": maintenant(), "duree_s": round(time.perf_counter() - t0, 1),
              "octets": taille, "sha256": sha.hexdigest(), "libre_min_octets": min(minimum, libre(dossier))})

    cl, etag = g.headers.get("Content-Length"), g.headers.get("ETag", "").strip('"')
    cs = g.headers.get("x-amz-checksum-sha256")
    m["controles_integrite"] = {
        "taille_egale_content_length": None if cl is None else int(cl) == taille,
        "md5_egal_etag": None if (not etag or "-" in etag) else md5.hexdigest() == etag,
        "sha256_egal_x_amz_checksum": None if not cs or "-" in cs else base64.b64encode(sha.digest()).decode() == cs,
    }
    if any(v is False for v in m["controles_integrite"].values()):
        arreter(dossier, m, "arrêt : contrôle d'intégrité en échec (fichier .part conservé)")
    final = dossier / nom
    part.rename(final)
    os.chmod(final, stat.S_IREAD)            # lecture seule : la donnée brute n'est jamais modifiée
    m["fichier"] = final.name
    m["statut"] = "terminé"
    ecrire_manifeste(dossier, m)
    return m


def main():
    parser = argparse.ArgumentParser(description="Collecte de l'export La Bonne Alternance (1 appel)")
    parser.add_argument("--type-cle", required=True, choices=("production", "sandbox"),
                        help="type de la clé LBA_API_KEY (une clé sandbox renvoie les données de recette)")
    parser.add_argument("--dossier", type=Path,
                        default=config.RAW_DIR / "la_bonne_alternance" / date.today().isoformat())
    args = parser.parse_args()
    manifeste = collecter(args.dossier, args.type_cle)
    print(json.dumps(manifeste, ensure_ascii=False, indent=1))
    print("Penser à enregistrer l'appel dans le compteur local des API.")


if __name__ == "__main__":
    main()
