# API WORKREPÈRE (FastAPI)

Code : `api/main.py`, `api/modeles.py` · Tests : `tests/test_api.py` (17 tests, base remplacée par une collection en
mémoire) · Mesures : `notebooks/mesurer_api.py`.

## Lancement (local uniquement)

```powershell
powershell -ExecutionPolicy Bypass -File .\lancer_api.ps1
```

Le serveur écoute sur `127.0.0.1:8000` (jamais `0.0.0.0`). Documentation interactive : `http://127.0.0.1:8000/docs`,
schéma : `/openapi.json`. MongoDB local doit être démarré (base `work_repere`, ou variable `MONGO_DB`).
CORS : aucun en-tête par défaut ; pour un frontend sur une autre origine, définir `WR_API_ORIGINES`
(liste séparée par des virgules, par exemple `http://127.0.0.1:5173`).

## Routes

Toutes les routes sont en lecture seule. `POST /api/matching` calcule un classement et n'écrit rien.

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/api/sante` | Vérifie la connexion à MongoDB ; nombre d'offres |
| GET | `/api/offres` | Recherche paginée et filtrée |
| GET | `/api/offres/{id_offre}` | Fiche détaillée (description, lien d'origine, métier ROME natif, métier ROME déduit avec méthode et confiance, qualité de la date) |
| POST | `/api/matching` | Top 5 des offres pour un profil, avec explication |
| GET | `/api/indicateurs` | Indicateurs agrégés (sources, statuts, régions, contrats, compétences), avec dénominateurs et limites |
| GET | `/api/metiers-rome/{code_rome}` | Fiche ROME (référentiel v62) : définition, accès, savoir-faire, savoirs, savoir-être, contextes de travail, mobilités. Avertissement joint : compétences associées au métier, pas exigences de l'employeur. Code au format `[A-N]` + 4 chiffres (sinon 422) ; fiche absente : 404 |
| GET | `/api/referentiels` | Valeurs autorisées : sources, régions, contrats, compétences, statuts, métiers ROME |

### `GET /api/offres` — paramètres

| Paramètre | Contrôle |
| --- | --- |
| `q` | 2 à 100 caractères ; cherché dans l'intitulé, sans tenir compte de la casse, comme texte littéral |
| `source` | `choisir_service_public`, `la_bonne_alternance`, `region_idf` |
| `region` | 60 caractères max., égalité stricte |
| `departement` | 01–95, 2A, 2B, 971–976 |
| `contrat` | valeur de `/api/referentiels` |
| `statut` | `active`, `expiree`, `inconnu` (à la date de référence de la source) |
| `competence` | valeur du dictionnaire de compétences |
| `code_rome` | `[A-N]` + 4 chiffres ; retient les offres dont le code natif **ou** le code déduit est égal |
| `page` | 1 à 500 (au-delà, affiner la recherche) |
| `taille` | 1 à 50, 20 par défaut |

Tri fixe : date de publication décroissante, puis identifiant. Tout autre paramètre est refusé (422).

Exemple réel (08/12/2026) : `GET /api/offres?source=la_bonne_alternance&taille=1`

```json
{"page": 1, "taille": 1, "total": 12767,
 "offres": [{"id_offre": "la_bonne_alternance:6b076c2a01bbb0090c4b3b82",
             "titre": "Assistant Ressources Humaines en alternance", "entreprise": "TRANSLUMINAL",
             "ville": "Pompey", "departement": "54", "region": "Grand Est", "contrat": "Alternance",
             "source": "la_bonne_alternance", "date_publication": "2026-11-26T00:02:09.119000",
             "statut": "active à la date de référence de la source", "competences": ["Excel"]}]}
```

### `POST /api/matching` — corps

```json
{"metier": "cuisinier", "competences": [], "region": "Bretagne", "contrat": "Alternance",
 "contrat_obligatoire": true, "region_obligatoire": false, "actives_seulement": false}
```

Champs autorisés uniquement (tout autre champ, par exemple un âge, est refusé). Règles et formules : `docs/matching.md`.
Réponse : `recommandations` (rang, `score_ajuste`, `compatibilite`, `couverture`, `details` par critère,
compétences communes et manquantes, critères non évaluables, explication, résumé de l'offre), `offres_examinees`,
`preselection_tronquee`, `avertissement` (« ce n'est pas une probabilité d'embauche »).

Exemple réel (profil ci-dessus) : 494 offres examinées ; première recommandation : score ajusté 90, compatibilité 100,
couverture 80 %, localisation non évaluable pour cette offre.

## Erreurs

| Code | Cas | Corps |
| --- | --- | --- |
| 404 | offre introuvable | `{"detail": "Offre introuvable."}` |
| 422 | paramètre invalide ou inattendu, profil invalide | `{"detail": "Requête invalide.", "erreurs": [{"champ": "taille", "message": "Input should be less than or equal to 50"}]}` |
| 503 | requête MongoDB au-delà de la durée maximale (5 s, 15 s pour la présélection du matching) | `{"detail": "Recherche trop large ou trop longue : précisez les critères."}` |
| 500 | erreur interne | `{"detail": "Erreur interne du serveur."}` (aucun chemin ni trace ; le type d'erreur est journalisé côté serveur) |

## Sécurité

- Lecture seule : aucune route ni aucun appel d'écriture MongoDB (vérifié par deux tests).
- Filtres en liste blanche ; opérateurs MongoDB construits côté serveur ; texte libre échappé (`re.escape`) :
  `q=$where .*` est cherché littéralement, `source[$ne]=x` est refusé (tests d'injection).
- Pagination plafonnée à 50 résultats et 500 pages ; durée maximale par requête.
- Profil candidat : ni enregistré, ni journalisé ; aucun attribut personnel accepté.
- Erreurs internes sans détail technique ; serveur limité à `127.0.0.1` ; aucun secret dans le code
  (connexion MongoDB lue par `src/config.py`).
- Pas d'authentification : l'API n'est pas destinée à être exposée sur un réseau.

## Performances mesurées

08/12/2026, poste local, base réelle (340 311 offres), médiane de 5 appels, `notebooks/mesurer_api.py`.

| Appel | Avant index et cache | Après |
| --- | --- | --- |
| Liste sans filtre (20 offres) | 487 ms | 8 ms |
| Région + compétence | 2 506 ms | 14 ms |
| Indicateurs | 4 140 ms | 5 ms (en cache ; premier appel ≈ 4 s) |
| Recherche libre « infirmier » | — | 748 ms |
| Recherche libre d'un mot absent | — | 3,5 s (parcours complet) |
| Fiche détaillée | — | 6 ms |
| Matching « analyste données », Paris | — | 3,4 s (635 offres examinées) |
| Matching cuisinier, Bretagne, alternance | — | 90 ms |

Index ajoutés (`src/03_chargement.py`) : `(region, date_publication, id_offre)` et `(competences, date_publication, id_offre)`.
Limite connue : la recherche libre utilise une expression régulière non ancrée, qui ne profite d'aucun index.

## Feuille de route pour le site (non implémentée)

Fonctionnalités retenues le 15/12/2026 pour le site ; l'API actuelle ne les propose pas.

| Fonctionnalité | Données disponibles | Remarque |
| --- | --- | --- |
| Filtre par métier source CSP | champ `metier` (743 libellés, offres CSP) | classification d'origine, indépendante du ROME ; index à prévoir |
| Filtre par versant | champ `versant` (territoriale, État, hospitalière) | offres CSP seulement ; à exposer aussi dans le résumé ou le détail de l'offre |
| Filtre par catégorie de la fonction publique | champs `categorie` (A+, A, B, C) et `categorie_source` | offres CSP seulement |
| Recherche de métiers par appellation ROME | 14 330 appellations du ROME v62 (listes par fiche dans `rome_fiches`) | retrouver une fiche à partir d'un intitulé d'emploi ; consultation du référentiel, sans attribuer de code aux offres |

Les valeurs de ces filtres devront être validées par une liste fermée, comme les autres paramètres.
