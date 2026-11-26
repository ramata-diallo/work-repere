"""Vérification des accès aux API externes de WORKREPÈRE.

A lancer depuis le dossier du projet :
    py src\\test_apis.py

Teste, dans cet ordre, et s'arrête au premier échec :
  1. France Travail : obtention d'un jeton OAuth2 (scope ROME 4.0 Métiers) ;
  2. France Travail : un appel à l'API ROME 4.0 Métiers ;
  3. La Bonne Alternance : une recherche d'offres ;
  4. Adzuna : un seul appel de recherche (quota limité, jamais de nouvel essai).

Le script n'écrit aucun fichier et ne charge rien en base.
Les clés sont lues dans .env et ne sont jamais affichées.
"""

import os
import sys
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

TIMEOUT = 20

# --- Adresses (documentation officielle de chaque fournisseur) --------------
# Jeton France Travail. La documentation OpenAPI de ROME 4.0 cite aussi
# https://authentification-partenaire.francetravail.io/connexion/oauth2/access_token
URL_JETON_FT = "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
SCOPE_ROME_METIERS = "api_rome-metiersv1 nomenclatureRome"
URL_ROME_METIERS = "https://api.francetravail.io/partenaire/rome-metiers/v1/metiers/metier"
URL_LBA_RECHERCHE = "https://api.apprentissage.beta.gouv.fr/api/job/v1/search"
URL_ADZUNA_RECHERCHE = "https://api.adzuna.com/v1/api/jobs/fr/search/1"

CODE_ROME_TEST = "M1805"   # Études et développement informatique
MOT_CLE_ADZUNA = "data"


def lire_variable(nom):
    """Lit une variable de .env ; arrête le script si elle est absente."""
    valeur = os.getenv(nom)
    if not valeur:
        print(f"X Variable {nom} absente du fichier .env")
        sys.exit(1)
    return valeur


SECRETS = []   # valeurs à masquer dans tout message affiché


def masquer(texte):
    """Remplace toute clé présente dans un texte par ***."""
    for secret in SECRETS:
        texte = texte.replace(secret, "***")
    return texte


def appeler(methode, url, **options):
    """Fait UN appel HTTP, sans nouvel essai. Arrête le script en cas d'erreur réseau."""
    try:
        return requests.request(methode, url, timeout=TIMEOUT, **options)
    except requests.RequestException as erreur:
        print(f"X Erreur réseau : {masquer(str(erreur))[:300]}")
        sys.exit(1)


def verifier(reponse, codes_ok=(200,)):
    """Affiche le code HTTP ; arrête le script si la réponse est un échec."""
    print(f"  code HTTP : {reponse.status_code}")
    if reponse.status_code not in codes_ok:
        print(f"X Échec. Début de la réponse : {masquer(reponse.text[:300])}")
        sys.exit(1)


def afficher(elements, intitule, entreprise, lieu, date, url):
    """Affiche les 3 premiers éléments ; chaque argument est une fonction d'extraction."""
    for e in elements[:3]:
        print(f"  - {intitule(e) or '?'}")
        print(f"    entreprise : {entreprise(e) or '?'}")
        print(f"    lieu       : {lieu(e) or '?'}")
        print(f"    date       : {str(date(e) or '?')[:10]}")
        print(f"    URL        : {url(e) or '?'}")


def champ(objet, *chemin):
    """Lit un champ imbriqué sans planter s'il manque : champ(o, 'a', 'b') = o['a']['b']."""
    for cle in chemin:
        if not isinstance(objet, dict):
            return None
        objet = objet.get(cle)
    return objet


# Les fonctions s'appellent verif_… et non test_… : pytest exécute toute fonction
# test_… qu'il trouve, ce qui consommerait le quota Adzuna à chaque lancement des tests.

def verif_jeton_france_travail():
    print("\n1/4 France Travail : jeton OAuth2 (scope ROME 4.0 Métiers)")
    identifiant = lire_variable("FT_CLIENT_ID")
    cle = lire_variable("FT_CLIENT_SECRET")
    SECRETS.extend([identifiant, cle])
    r = appeler("POST", URL_JETON_FT,
                params={"realm": "/partenaire"},
                data={"grant_type": "client_credentials",
                      "client_id": identifiant,
                      "client_secret": cle,
                      "scope": SCOPE_ROME_METIERS})
    verifier(r)
    jeton = r.json()["access_token"]
    SECRETS.append(jeton)
    print(f"  OK : jeton obtenu, valable {r.json().get('expires_in', '?')} s")
    return jeton


def verif_rome_metiers(jeton):
    print("\n2/4 France Travail : ROME 4.0 Métiers (liste des métiers)")
    r = appeler("GET", URL_ROME_METIERS,
                headers={"Authorization": f"Bearer {jeton}", "Accept": "application/json"},
                params={"champs": "libelle,code"})
    verifier(r)
    metiers = r.json()
    print(f"  éléments reçus : {len(metiers)} métiers")
    print("  (référentiel des métiers : pas d'entreprise, de lieu ni d'URL d'annonce)")
    for m in metiers[:3]:
        print(f"  - {m.get('code', '?')} : {m.get('libelle', '?')}")


def verif_la_bonne_alternance():
    print(f"\n3/4 La Bonne Alternance : recherche d'offres (ROME {CODE_ROME_TEST})")
    cle = lire_variable("LBA_API_KEY")
    SECRETS.append(cle)
    r = appeler("GET", URL_LBA_RECHERCHE,
                headers={"Authorization": f"Bearer {cle}", "Accept": "application/json"},
                params={"romes": CODE_ROME_TEST})
    verifier(r)
    donnees = r.json()
    offres = donnees.get("jobs", [])
    print(f"  éléments reçus : {len(offres)} offres, "
          f"{len(donnees.get('recruiters', []))} recruteurs potentiels")
    print(f"  quota restant : {r.headers.get('x-ratelimit-remaining', '?')}"
          f" / {r.headers.get('x-ratelimit-limit', '?')}")
    afficher(offres,
             intitule=lambda o: champ(o, "offer", "title"),
             entreprise=lambda o: champ(o, "workplace", "name"),
             lieu=lambda o: champ(o, "workplace", "location", "address"),
             date=lambda o: champ(o, "offer", "publication", "creation"),
             url=lambda o: champ(o, "apply", "url"))


def verif_adzuna():
    print(f"\n4/4 Adzuna : UN appel de recherche (« {MOT_CLE_ADZUNA} », France)")
    print("  appel Adzuna n° 1 sur ce lancement (quota total du compte : 25)")
    app_id = lire_variable("ADZUNA_APP_ID")
    app_key = lire_variable("ADZUNA_APP_KEY")
    SECRETS.extend([app_id, app_key])
    r = appeler("GET", URL_ADZUNA_RECHERCHE,
                headers={"Accept": "application/json"},
                params={"app_id": app_id, "app_key": app_key,
                        "results_per_page": 10, "what": MOT_CLE_ADZUNA,
                        "content-type": "application/json"})
    verifier(r)
    donnees = r.json()
    offres = donnees.get("results", [])
    print(f"  éléments reçus : {len(offres)} offres sur {donnees.get('count', '?')} disponibles")
    afficher(offres,
             intitule=lambda o: o.get("title"),
             entreprise=lambda o: champ(o, "company", "display_name"),
             lieu=lambda o: champ(o, "location", "display_name"),
             date=lambda o: o.get("created"),
             url=lambda o: o.get("redirect_url"))


def main():
    jeton = verif_jeton_france_travail()
    verif_rome_metiers(jeton)
    verif_la_bonne_alternance()
    verif_adzuna()
    print("\nOK : les 4 accès fonctionnent.")


if __name__ == "__main__":
    main()
