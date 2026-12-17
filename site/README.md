# Site WORKREPÈRE (interface V6)

Interface web statique (HTML, CSS, JavaScript en modules natifs) branchée sur l'API FastAPI en lecture seule.
Architecture : pipeline Python → MongoDB → FastAPI → site. Le navigateur ne parle qu'à l'API ; MongoDB n'est jamais
exposé. Aucune dépendance à installer, aucune étape de construction, aucune ressource externe (polices, scripts, images).

## Prérequis (clone propre)

- Windows avec PowerShell 5.1 ou 7, Python 3, dépendances du projet installées
  (`py -m pip install -r requirements.txt`), aucune autre installation (pas de Node, pas de construction).
- MongoDB local démarré, avec la collection des offres chargée : pipeline (`py run_pipeline.py`) à partir des
  données sources, ou démonstration (`lancer_demo.ps1`, données synthétiques de test). Fiches ROME : collection
  `rome_fiches` (référentiel v62). Connexion lue dans `.env` (modèle : `.env.example`).
- Ports 8000 et 8080 libres ou session WORKREPÈRE compatible sur `127.0.0.1`.
- Aucune connexion Internet nécessaire à l'utilisation : polices, carte, illustrations et photographies sont servies localement.

## Lancement local

1. Double-cliquez sur **WORKREPÈRE** sur le Bureau ou sur **WORKREPERE.bat** à la racine du projet. Aucun terminal à préparer. Le fichier batch retrouve le script voisin même si le dossier de départ est différent.
2. Attendez l’ouverture automatique de [http://127.0.0.1:8080](http://127.0.0.1:8080). Le lanceur contrôle MongoDB, l’identité de l’API, sa santé, le nombre d’offres, l’autorisation d’accès depuis le site et le contenu de la page, des scripts principaux et d’une feuille de style. Utilisez cette adresse exacte, sans remplacer 127.0.0.1 par localhost.
3. Gardez la fenêtre de lancement ouverte pendant la démonstration. Si le navigateur est fermé, un deuxième double-clic rouvre une session compatible. Ce deuxième lanceur se ferme automatiquement.
4. Pour terminer, revenez dans la **première fenêtre** et appuyez sur **Entrée**. Le serveur du site et Uvicorn s’arrêtent, MongoDB reste actif. Fermer un onglet ne coupe pas les serveurs.

### Préparer une autre machine

Le raccourci du Bureau est propre au poste. Après déplacement du projet, créez un nouveau raccourci par clic droit sur `WORKREPERE.bat`, puis **Afficher plus d’options → Envoyer vers → Bureau (créer un raccourci)**. Renommez-le **WORKREPÈRE**.

`lancer_site.ps1` recherche un Python avec les dépendances installées, en priorité dans `.venv`, puis dans l’environnement actif et les installations locales. Il appelle `lanceur_local.py`. Les deux serveurs tournent dans le même processus Python sur la boucle locale. Le lancement ne déclenche ni collecte ni rechargement de la base.

### Si la démonstration ne démarre pas

- **MongoDB indisponible** — Ouvrez Services Windows et vérifiez que le service MongoDB est démarré. Vérifiez la configuration locale dans `.env` et la présence d’offres. Le lanceur ne modifie pas cette configuration.
- **Port 8000 ou 8080 occupé** — Si les deux services WORKREPÈRE sont reconnus et prêts, le lanceur les réutilise. Si un seul service est présent, si la version est incompatible ou si un autre programme occupe le port, le lancement s’interrompt. Arrêtez l’ancienne session depuis sa fenêtre d’origine. Pour identifier un autre programme, ouvrez le Moniteur de ressources, onglet Réseau, section Ports d’écoute. Aucun processus existant n’est arrêté automatiquement.
- **API indisponible ou site incomplet** — Vérifiez les dépendances Python et les fichiers du site. Lisez le message dans la fenêtre avant d’appuyer sur une touche. Si le navigateur seul échoue, utilisez le lien local ci-dessus.
- **Python introuvable** — Installez les dépendances de `requirements.txt` dans le même environnement Python que le projet.

Pour un test sans ouverture de navigateur, lancez `WORKREPERE.bat -SansNavigateur`. L’ancienne option PowerShell `-Ouvrir` reste compatible. L’ouverture est désormais automatique par défaut.

## Organisation

| Chemin | Rôle |
|---|---|
| `index.html` | Page unique, politique de sécurité du contenu (CSP), lien d'évitement, zone d'annonces pour lecteurs d'écran |
| `static/css/tokens.css` | Variables `--wr-*` : couleurs, typographie, espacements (grille de 8 px), rayons, ombres |
| `static/css/base.css` | Remise à zéro, typographie, focus visible global, utilitaires |
| `static/css/composants.css` | Boutons, champs, puces, badges, messages, squelettes, cartes, indicateurs, barres, tableaux |
| `static/css/layout.css` | En-tête public, barre latérale, en-tête d'espace, barre d'onglets mobile |
| `static/css/pages.css` | Mises en page propres à chaque écran et adaptations tablette et mobile |
| `static/js/config.js` | Adresse de l'API |
| `static/js/api.js` | Service d'appel centralisé : erreurs, délai, annulation des réponses obsolètes, cache des référentiels |
| `static/js/dom.js` | Rendu sûr (échappement systématique), formats français |
| `static/js/composants.js`, `layout.js`, `libelles.js` | Composants partagés, gabarits, libellés des codes de l'API |
| `static/js/carte-regions.js` | Contours officiels des 18 régions, générés par `notebooks/generer_carte_regions.py` |
| `static/fonts/` | Polices Inter et Manrope (WOFF2 variables) et leurs licences |
| `static/js/app.js` | Routeur (adresses en `#/…`) |
| `static/js/demo.js` | Espace candidat de démonstration : 4 profils fictifs tirés des CV fictifs, stockage local (seul module qui utilise `localStorage`), favoris, candidatures simulées, dernières recommandations |
| `static/js/actions-offre.js` | Boutons « favori » et « suivre ma candidature » partagés par la recherche, la fiche offre et le matching |
| `static/js/pages/*.js` | Un module par écran |
| `static/illustrations/*.svg` | Illustrations historiques de l'accueil (conservées, plus utilisées par la page) |
| `static/photos/*.webp` | Photographies de l'accueil (licence Unsplash ; crédits et sources dans `static/photos/CREDITS.md`) |

## Routes et points d'accès de l'API

| Route | Écran | API |
|---|---|---|
| `#/` | Accueil | `/api/indicateurs`, `/api/referentiels` |
| `#/a-propos`, `#/services`, `#/donnees`, `#/methodologie` | Pages publiques | `/api/indicateurs` (Nos données) |
| `#/candidat` | Tableau de bord candidat | `/api/indicateurs`, `/api/referentiels` |
| `#/offres?…` | Recherche (filtres et pagination côté serveur) | `/api/offres`, `/api/offres/{id}` (aperçu) |
| `#/offres/{id}` | Fiche offre | `/api/offres/{id}` |
| `#/matching` | Mon matching | `POST /api/matching` |
| `#/metiers?q=…&domaine=…&offres=…&page=…` | Métiers & compétences (catalogue) | `/api/metiers-rome`, `/api/metiers-rome/domaines`, `/api/couverture-rome`, `/api/indicateurs` |
| `#/metiers/{code}` | Fiche métier | `/api/metiers-rome/{code}`, `/api/metiers-rome/{code}/appellations`, `/api/offres?code_rome=…` |
| `#/observatoire`, `#/employeur/marche` | Observatoire, Comprendre le marché | `/api/indicateurs`, `/api/indicateurs/departements`, `/api/indicateurs/mois`, `/api/indicateurs/metiers`, `/api/indicateurs/qualite`, `/api/couverture-rome`, `/api/offres` (comptages) |
| `#/employeur`, `#/employeur/candidatures` | Espace employeur | aucune : démonstration, données fictives étiquetées |

## Choix et limites

- **Adresses en `#/…`** : le serveur statique ne sait pas réécrire les adresses ; servir le site depuis FastAPI
  permettrait des adresses sans `#`.
- **Polices** (servies localement, licence SIL Open Font License 1.1, texte joint dans `static/fonts/`) :
  - Inter 4.1, `InterVariable.woff2`, dépôt officiel `rsms/inter` (étiquette `v4.1`, `docs/font-files/`) ;
    SHA-256 `693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3` ;
  - Manrope, `Manrope[wght].woff2` renommé `Manrope-variable.woff2`, dépôt officiel `googlefonts/manrope`
    (branche `master`, commit `468c0dbe38efa331b80bfe9448256abe27be44c3`, `fonts/webfonts/`) ; le dépôt d'origine
    de la créatrice n'est plus en ligne, Google Fonts renvoie vers celui-ci ;
    SHA-256 `30b83738add8c9edd9e3450b98036a9a8fb5668d0cbd4eb0ce5fe6761197f21f`.
- **Carte** : contours administratifs officiels des régions, Etalab « Contours administratifs » édition 2025,
  simplifiés à 1 000 m (`regions-1000m.geojson`, Licence Ouverte 2.0), copie locale non versionnée dans
  `data/referentiels/contours/` (SHA-256 `7f44a5c4deaeb710c9dc2b043ed4debcf50068a1b0740619a5873f9e878f9786`).
  Tracés SVG produits en Python standard (projection conique conforme aux paramètres de Lambert-93, simplification de
  Douglas-Peucker) par `notebooks/generer_carte_regions.py`. Les 5 régions d'outre-mer sont en cartouches, chacune à sa
  propre échelle. Les collectivités d'outre-mer ne sont pas des régions : leurs annonces n'ont pas de région dans le
  corpus et ne sont pas cartographiées. Les 18 noms produits sont identiques aux valeurs `region` de l'API (vérifié).
- **Départements** : affichés par code ; leurs noms ne figurent dans aucun référentiel local.
- **Encore non servis par l'API** et affichés comme indisponibles : filtres des offres par métier source, versant,
  catégorie et période ; filtres Métier et Période de l'observatoire ; compétences détectées par fiche ROME en un appel
  (calculées à la demande par comptages).
- **Espace candidat de démonstration** (`#/candidat`, `#/candidat/profil`, `/cv`, `/favoris`, `/candidatures`, `/aide`) :
  profil choisi parmi les 4 CV fictifs de `docs/demo/v7` (identité, formation et expériences recopiées, sans
  coordonnées ; compétences issues de l'extraction V7 réelle du CV), modifiable ; favoris et suivi de candidature
  simulé (envoyée, en attente, entretien, refusée, acceptée) par profil ; dernières recommandations résumées telles que
  renvoyées par l'API. Tout est conservé dans le stockage local du navigateur, sur l'appareil seulement ; aucun compte,
  aucune candidature transmise ; réinitialisation dans « Paramètres et aide ». Le matching reprend le profil actif
  (`#/matching?lancer=1` lance directement le calcul) et peut y enregistrer la sélection.
- **Espace employeur** : démonstration ; les chiffres sont fictifs et signalés comme tels à chaque bloc.
- **Accessibilité** : navigation au clavier, focus visible, alternatives textuelles aux graphiques et à la carte.
  Aucune conformité complète au RGAA ou aux WCAG n'est déclarée.
