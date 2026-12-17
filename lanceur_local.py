"""Lanceur local WORKREPÈRE. Aucun service externe à ce processus n'est arrêté."""
import argparse
import json
import os
import socket
import sys
import time
from contextlib import ExitStack, closing
from http.client import HTTPConnection, HTTPException
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

RACINE = Path(__file__).resolve().parent
SITE = RACINE / "site"
HOTE = "127.0.0.1"
API, WEB = 8000, 8080
ORIGINE = f"http://{HOTE}:{WEB}"
sys.path.insert(0, str(RACINE))


class Indisponible(Exception):
    pass


def verifier_mongo():
    import config
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError

    try:
        with MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000,
                         connectTimeoutMS=3000, socketTimeoutMS=5000) as client:
            client.admin.command("ping")
            if not client[config.MONGO_DB][config.MONGO_COLLECTION].estimated_document_count():
                raise Indisponible("MongoDB répond mais la collection des offres est vide ou absente. "
                                   "Vérifiez la base sélectionnée dans .env.")
    except (PyMongoError, ValueError):
        raise Indisponible("MongoDB indisponible. Vérifiez le service MongoDB dans Services Windows "
                           "et les paramètres de connexion dans .env, puis relancez WORKREPÈRE.") from None


def lire(port, chemin):
    # Connexion directe à la boucle locale, sans proxy ni redirection.
    with closing(HTTPConnection(HOTE, port, timeout=4)) as connexion:
        connexion.request("GET", chemin, headers={"Origin": ORIGINE})
        r = connexion.getresponse()
        if r.status != 200:
            raise OSError(f"HTTP {r.status}")
        return r.read(2_000_000), r.getheader("Access-Control-Allow-Origin")


def api_reconnue():
    schema = json.loads(lire(API, "/openapi.json")[0])
    return (isinstance(schema, dict) and schema.get("info", {}).get("title") == "API WORKREPÈRE"
            and "/api/metiers-rome" in schema.get("paths", {}))


def site_reconnu():
    return "<title>WORKREPÈRE</title>".encode() in lire(WEB, "/")[0]


def verifier_services():
    if not api_reconnue():
        raise Indisponible("L'API sur le port 8000 ne correspond pas à WORKREPÈRE V6.")
    corps, origine = lire(API, "/api/sante")
    sante = json.loads(corps)
    if origine != ORIGINE or sante.get("statut") != "ok" or not sante.get("offres"):
        raise Indisponible("API indisponible pour le site. Vérifiez MongoDB et relancez "
                           "l'ancienne instance depuis sa fenêtre de lancement.")
    for fichier in ("index.html", "static/js/config.js", "static/js/app.js", "static/css/base.css"):
        url = "/" if fichier == "index.html" else "/" + fichier
        if lire(WEB, url)[0] != (SITE / fichier).read_bytes():
            raise Indisponible("Le site sur 8080 diffère des fichiers locaux. "
                               "Arrêtez l'ancienne instance dans sa fenêtre avant de relancer.")
    print(f"API et site disponibles - {sante['offres']} offres - {ORIGINE}", flush=True)


def conflits():
    occupes = []
    for port, reconnaitre in ((API, api_reconnue), (WEB, site_reconnu)):
        with socket.socket() as test:
            test.settimeout(0.5)
            if test.connect_ex((HOTE, port)) != 0:
                continue
        try:
            connu = reconnaitre()
        except (OSError, HTTPException, ValueError, AttributeError, TypeError):
            connu = False
        occupes.append((port, connu))
        print(f"Port {port} : " + ("WORKREPÈRE détecté." if connu else "programme non identifié."))
    if not occupes:
        return False
    if len(occupes) == 2 and all(connu for _, connu in occupes):
        return True
    raise Indisponible("Ports requis : 8000 et 8080. Si une ancienne session est ouverte, "
                       "appuyez sur Entrée dans sa fenêtre. Sinon, vérifiez le programme indiqué "
                       "dans le Moniteur de ressources Windows (Réseau > Ports d'écoute). "
                       "Aucun processus existant n'a été arrêté.")


class Fichiers(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def end_headers(self):
        # Sans cet en-tête, le navigateur réutilise d'anciens modules JavaScript et CSS après une mise à jour du site.
        # « no-cache » impose une revalidation (réponse 304 si le fichier n'a pas changé).
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


class ServeurLocal(ThreadingHTTPServer):
    allow_reuse_address = False


def arreter_api(serveur, fil):
    serveur.should_exit = True
    fil.join(timeout=10)


def demarrer(pile):
    os.environ["WR_API_ORIGINES"] = ORIGINE
    os.environ["WR_V7_PRECHARGER"] = "1"         # index V7 chargé en arrière-plan dès le démarrage (démonstration)
    import uvicorn
    from api.main import app

    # Les deux sockets sont réservées avant de lancer les serveurs.
    sock = pile.enter_context(socket.socket())
    web = pile.enter_context(ServeurLocal((HOTE, WEB), Fichiers, bind_and_activate=False))
    for port, s in ((API, sock), (WEB, web.socket)):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind((HOTE, port))
        except OSError:
            raise Indisponible(f"Port {port} occupé ou réservé par Windows. "
                               "Vérifiez les ports d'écoute avant de réessayer.") from None
    web.server_activate()
    serveur = uvicorn.Server(uvicorn.Config(app, host=HOTE, port=API, access_log=False,
                                            log_level="warning", timeout_graceful_shutdown=5))
    fil = Thread(target=serveur.run, kwargs={"sockets": [sock]}, daemon=True)
    fil.start()
    pile.callback(arreter_api, serveur, fil)
    limite = time.monotonic() + 30
    while not serveur.started:
        if not fil.is_alive() or time.monotonic() >= limite:
            raise Indisponible("L'API ne démarre pas sur 8000. Vérifiez les dépendances Python et MongoDB.")
        time.sleep(0.1)
    Thread(target=web.serve_forever, daemon=True).start()
    pile.callback(web.shutdown)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sans-navigateur", action="store_true")
    options = parser.parse_args()
    print("WORKREPÈRE - Vérification de MongoDB et des ports locaux...", flush=True)
    try:
        verifier_mongo()
        existant = conflits()
        with ExitStack() as pile:
            if not existant:
                demarrer(pile)
            try:
                verifier_services()
            except (OSError, HTTPException, ValueError, AttributeError, TypeError):
                raise Indisponible("L'API (8000) ou le site (8080) ne répond pas correctement. "
                                   "Vérifiez MongoDB et les fichiers du site puis réessayez.") from None
            if not options.sans_navigateur:
                try:
                    os.startfile(ORIGINE)
                except OSError:
                    print(f"Ouverture automatique impossible. Ouvrez {ORIGINE} dans votre navigateur.")
            if existant:
                print("Session déjà ouverte. Utilisez sa fenêtre d'origine pour l'arrêter.")
                return 0
            input("Gardez cette fenêtre ouverte. Appuyez sur Entrée ici pour arrêter le site et l'API.\n")
    except (KeyboardInterrupt, EOFError):
        pass
    except Indisponible as erreur:
        print(f"Démarrage impossible : {erreur}")
        return 1
    except ImportError as erreur:
        print(f"Module Python indisponible ({erreur.name}). Vérifiez les dépendances de requirements.txt.")
        return 1
    except Exception as erreur:
        print(f"Erreur de lancement ({type(erreur).__name__}). Vérifiez la configuration de l'API et du site.")
        return 1
    print("Site et API arrêtés. MongoDB reste disponible.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
