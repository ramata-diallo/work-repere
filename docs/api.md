# API WORKREPÈRE (FastAPI)

Code : `api/main.py`, `api/modeles.py` · Tests : `tests/test_api.py`, `tests/test_api_rome.py`,
`tests/test_api_extensions.py` (base remplacée par une collection en mémoire) · Mesures : `notebooks/mesurer_api.py`,
`notebooks/controle_api_extensions.py` (durées et concordance des extensions avec les indicateurs validés).

## Lancement (local uniquement)

```powershell
powershell -ExecutionPolicy Bypass -File .\lancer_api.ps1
```

Le serveur écoute sur `127.0.0.1:8000` (jamais `0.0.0.0`). Documentation interactive : `http://127.0.0.1:8000/docs`,
schéma : `/openapi.json`. MongoDB local doit être démarré (base `work_repere`, ou variable `MONGO_DB`).
CORS : aucun en-tête par défaut ; pour un frontend sur une autre origine, définir `WR_API_ORIGINES`
(liste séparée par des virgules, par exemple `http://127.0.0.1:5173`).

## Routes

Toutes les routes sont en lecture seule. `POST /api/matching` calcule un classement et `POST /api/profil/cv` lit un CV
en mémoire : aucune des deux n'écrit.

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/api/sante` | Vérifie la connexion à MongoDB ; nombre d'offres |
| GET | `/api/offres` | Recherche paginée et filtrée |
| GET | `/api/offres/{id_offre}` | Fiche détaillée (description, lien d'origine, métier ROME natif, métier ROME déduit avec méthode et confiance, qualité de la date) |
| POST | `/api/matching` | Top 5 des offres pour un profil, avec explication |
| POST | `/api/profil/cv?format=pdf\|docx\|txt` | Propositions de profil lues dans un CV (métier ROME, compétences, nombre de lignes de formation et d'expérience), à valider |
| POST | `/api/matching/v7` | Moteur V7 expérimental (référentiel enrichi, index dérivé) ; 503 si l'index est absent ou obsolète, la V6 restant utilisable |
| POST | `/api/profil/cv/v7?format=pdf\|docx\|txt` | Propositions de profil avec le référentiel V7 (identifiants canoniques, terme reconnu seul) |
| GET | `/api/v7/competences?q=` | Recherche dans le référentiel V7 (20 résultats au plus) |
| GET | `/api/v7/catalogue-competences` | Compétences proposées par secteur (10 regroupements ergonomiques, 24 au plus chacun) et 4 savoir-être |
| GET | `/api/v7/profils-demo` | Les 10 profils fictifs sectoriels du banc de comparaison, compétences résolues dans le référentiel V7 |
| GET | `/api/v7/cv-demo` · `/api/v7/cv-demo/{code}` | Liste et contenu des 4 CV fictifs évalués (liste blanche `cv01` à `cv04`) |
| GET | `/api/v7/etat` | Disponibilité du moteur V7 sans déclencher son chargement : `pret`, `chargement`, `non_charge`, `indisponible` |
| GET | `/api/indicateurs` | Indicateurs agrégés (sources, statuts, régions, contrats, compétences), avec dénominateurs et limites |
| GET | `/api/metiers-rome/{code_rome}` | Fiche ROME (référentiel v62) : définition, accès, savoir-faire, savoirs, savoir-être, contextes de travail, mobilités. Avertissement joint : compétences associées au métier, pas exigences de l'employeur. Code au format `[A-N]` + 4 chiffres (sinon 422) ; fiche absente : 404 |
| GET | `/api/referentiels` | Valeurs autorisées : sources, régions, contrats, compétences, statuts, métiers ROME (codes natifs seulement : 702) |
| GET | `/api/metiers-rome` | Catalogue paginé des 1 923 fiches du référentiel, avec ou sans offre |
| GET | `/api/metiers-rome/domaines` | Domaines professionnels du référentiel et nombre de fiches |
| GET | `/api/metiers-rome/{code_rome}/appellations` | Appellations (intitulés d'emploi) d'une fiche |
| GET | `/api/couverture-rome` | Couverture des offres par un code ROME : natif, déduit, global, sans code ; référentiel |
| GET | `/api/indicateurs/departements` | Offres par département (`?source`, `?region`) |
| GET | `/api/indicateurs/mois` | Offres par mois de publication, mois complets seulement (`?source`, `?region`) |
| GET | `/api/indicateurs/metiers` | Volumes par métier, une nomenclature à la fois (`?nomenclature`, `?source`, `?region`, `?limite`) |
| GET | `/api/indicateurs/qualite` | Champs renseignés par source |

Les routes ajoutées pour le site (sept dernières lignes) ne modifient aucune route existante : la fiche
`/api/metiers-rome/{code_rome}` garde son contrat (sans appellations), qui sont servies par la route dédiée.

### `GET /api/offres` — paramètres

| Paramètre | Contrôle |
| --- | --- |
| `q` | 2 à 100 caractères ; cherché dans l'intitulé, sans tenir compte de la casse, comme texte littéral |
| `source` | `choisir_service_public`, `la_bonne_alternance`, `region_idf` |
| `region` | 60 caractères max., égalité stricte |
| `departement` | 01–95, 2A, 2B, 971–976 |
| `contrat` | valeur de `/api/referentiels` |
| `statut` | `active`, `expiree` (hors période à la date de référence), `inconnu` (à la date de référence de la source) |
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

Depuis la fiabilisation V6, un profil dont le département contredit la région, une région inconnue ou un code
inconnu est refusé (422) ; les codes 977, 978, 986, 987 et 988 sont acceptés seuls. Les offres sans correspondance
positive ne sont pas renvoyées : la liste peut contenir moins de cinq offres, ou aucune (détail : `docs/matching.md`).

### `POST /api/profil/cv?format=pdf|docx|txt` — corps brut

Corps : le fichier lui-même (`Content-Type: application/octet-stream`, 2 Mo au plus). Le fichier est lu en mémoire
(`src/cv.py`, sans bibliothèque externe) ; il n'est ni enregistré, ni journalisé, ni transmis. Réponse :
`metiers_proposes` (libellé lu, `code_rome`, appellation ROME exacte), `competences_matching` (utilisables dans le
score), `autres_notions` (lexique expérimental, hors score), `lignes_formations`, `lignes_experiences` (nombres
seulement : le texte libre du CV n'est jamais renvoyé), `rubriques_reconnues`,
`lexique`, `avertissement`. Erreurs : 422 avec un message lisible (fichier vide, invalide, protégé, PDF scanné ou à
polices composites, format inconnu), 413 au-delà de 2 Mo.

### Extensions pour le site — paramètres, réponses et provenance

Toutes en lecture seule, sans index ni écriture ajoutés. Les agrégats sont calculés par MongoDB (`$match`, `$group`)
et gardés 5 minutes en mémoire (même cache que `/api/indicateurs`) ; le référentiel ROME (1 923 fiches, champs du
catalogue seulement) est lu une fois puis gardé en mémoire. Tout paramètre inattendu est refusé (422).

| Route | Paramètres | Réponse | Provenance |
| --- | --- | --- | --- |
| `/api/metiers-rome` | `q` (2–100 car., code, intitulé ou appellation, sans accents ni casse), `domaine` (`A` à `N` ou `A15`), `offres` (`avec`, `sans`), `page` (1–500), `taille` (1–50, 20) | `page`, `taille`, `total`, `fiches_referentiel`, `metiers` : `code_rome`, `libelle_rome`, `domaine_professionnel`, `code_domaine`, `offres_natives`, `offres_deduites`, `correspondance` (`code`, `intitule`, `appellation`), `appellations_correspondantes` (5 au plus) et leur total | collection `rome_fiches` ; comptes par `code_rome` et `code_rome_enrichi` des offres |
| `/api/metiers-rome/domaines` | aucun | `domaines` (`code`, `libelle`, `fiches`), `fiches` | `rome_fiches` |
| `/api/metiers-rome/{code}/appellations` | code `[A-N]` + 4 chiffres (sinon 422 ; absente : 404) | `code_rome`, `libelle_rome`, `total`, `appellations`, `avertissement` | `rome_fiches.appellations` |
| `/api/couverture-rome` | aucun | `offres`, `natif` / `deduit` (`offres`, `codes_distincts`, `par_source`, définition ; méthodes et confiance pour le déduit), `global`, `sans_code`, `offres_aux_deux_codes`, `referentiel` (`fiches`, `fiches_avec_offres`, `appellations`), `limites` | offres : `code_rome` (natif), `code_rome_enrichi` (déduit) ; `rome_fiches` |
| `/api/indicateurs/departements` | `source`, `region` (60 car.) | `perimetre` (`suit_les_filtres`), `offres`, `offres_avec_departement`, `departements` (`valeur`, `offres`), `denominateur` | offres : `departement` |
| `/api/indicateurs/mois` | `source`, `region` | `perimetre`, `mois` (`valeur` AAAA-MM, `offres`), `offres_mois_complets`, `offres_mois_incomplets`, `regle` | offres : `mois`, `periode_incomplete` (faux seulement) |
| `/api/indicateurs/metiers` | `nomenclature` (`source`, `rome_natif`, `rome_deduit`), `source`, `region`, `limite` (1–50, 15) | `nomenclature`, `perimetre`, `offres_renseignees`, `metiers_distincts`, `metiers` (`code`, `valeur`, `offres`), `note` | offres : `metier` (nomenclature CSP) ; `code_rome` + `metier_rome` ; `code_rome_enrichi` + `metier_rome_enrichi` |
| `/api/indicateurs/qualite` | aucun | `sources` (`source`, `offres`, `champs_renseignes` : région, département, ville, contrat, employeur, date de publication, description, lien d'origine, salaire, compétences, statut connu, code ROME), `denominateur`, `limite` | offres (une seule agrégation) |

Distinctions maintenues : **codes natifs** (fournis par la source, 702 codes distincts sur 12 767 offres La Bonne
Alternance), **codes déduits** (table de correspondances validée, 33 codes sur 16 834 offres), **codes distincts**
(724 au total, 11 communs aux deux) et **fiches du référentiel** (1 923, consultables avec ou sans offre). La recherche par
appellation retrouve des fiches : elle n'attribue aucun code aux offres.

Appellations : le référentiel v62 compte 14 330 appellations (codes OGR distincts). Au chargement de `rome_fiches`
(`src/rome_referentiel.py`), la liste d'une fiche garde chaque libellé long une seule fois. Cinq paires de codes OGR
portent le même libellé dans la même fiche (N1112, M1404, A1318 et deux dans I1620) : l'API sert donc 14 325 libellés.
Aucun libellé n'est perdu ; seule la distinction entre ces codes OGR n'est pas exposée.

Concordance vérifiée le 16/12/2026 (`notebooks/controle_api_extensions.py`, 23 contrôles, 0 écart) avec
`data/processed/controle_powerbi_rome_v3_2026-12-15.csv` : offres au code natif, déduit et global (12 767, 16 834,
29 601), codes distincts (702, 33), méthodes et sources des codes déduits, série des 48 mois complets (314 929 offres)
et offres des mois incomplets (25 328), métiers source distincts (743), contrat connu (38 608), statut connu
(322 872), région connue (335 756). Les départements, sans indicateur validé, sont comparés à un comptage MongoDB
direct (336 227) et à la région Bretagne (14 325). L'écart entre département connu et région connue (+471) vient des
486 offres des collectivités d'outre-mer, qui ont un département mais pas de région, moins 15 offres avec une région
mais sans département.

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

Extensions du site, 16/12/2026, même poste, base réelle, API redémarrée (cache vide), un appel puis un second appel
servi par le cache (`notebooks/controle_api_extensions.py`) :

| Appel | Premier appel | En cache |
| --- | --- | --- |
| Catalogue, première page (lecture du référentiel et comptes par code) | 137 ms | 6 ms |
| Catalogue, recherche d'appellation « fauconnier » | 8 ms | 9 ms |
| Appellations d'une fiche | 5 ms | 4 ms |
| Couverture ROME | 1 423 ms | 3 ms |
| Départements, France entière (sans index sur `departement`) | 524 ms | 27 ms |
| Départements, Bretagne (index région) | 51 ms | 27 ms |
| Mois complets | 1 384 ms | 4 ms |
| Métiers, nomenclature source | 544 ms | 5 ms |
| Métiers ROME natifs / déduits | 73 ms / 93 ms | 28 ms / 3 ms |
| Qualité par source (une agrégation) | 3 712 ms | 4 ms |

Mesures uniques, non médianes : ordres de grandeur. La qualité par source parcourt toute la collection ; elle n'est
calculée qu'une fois toutes les 5 minutes au plus.

Index ajoutés (`src/03_chargement.py`) : `(region, date_publication, id_offre)` et `(competences, date_publication, id_offre)`.
Limite connue : la recherche libre utilise une expression régulière non ancrée, qui ne profite d'aucun index.

## Feuille de route pour le site (non implémentée)

Fonctionnalités retenues le 15/12/2026 pour le site et non encore proposées par l'API. La recherche de métiers par
appellation ROME est désormais servie par `GET /api/metiers-rome?q=…`.

| Fonctionnalité | Données disponibles | Remarque |
| --- | --- | --- |
| Filtre des offres par métier source CSP | champ `metier` (743 libellés, offres CSP) | classification d'origine, indépendante du ROME ; index à prévoir (volumes déjà servis par `/api/indicateurs/metiers`) |
| Filtre par versant | champ `versant` (territoriale, État, hospitalière) | offres CSP seulement ; à exposer aussi dans le résumé ou le détail de l'offre |
| Filtre par catégorie de la fonction publique | champs `categorie` (A+, A, B, C) et `categorie_source` | offres CSP seulement |
| Filtre par période de publication | champ `mois` | index à prévoir |

Les valeurs de ces filtres devront être validées par une liste fermée, comme les autres paramètres.

## Matching V7 (expérimental)

Description complète : `docs/matching_v7.md`. Le moteur enrichi V7.3.1 est sélectionné par défaut dans l'interface ; la V6 reste disponible comme moteur standard (historique) et moteur de secours.

- `POST /api/matching/v7` : corps `ProfilCandidatV7` (`metier`, `competences` = identifiants du référentiel V7,
  `departement`, `region`, `contrat`, options `*_obligatoire`, `actives_seulement`). Chaque recommandation donne :
  - `score_ajuste`, `compatibilite`, `couverture`, `details` ;
  - `metier_via` (fiche ROME native ou déduite, code exact ou proche, ou intitulé) ;
  - `competences_observees_communes`, avec `modalites` (exige, souhaite, facultatif, mentionne ; méthode alias, regle
    ou nominale = indice) ;
  - `competences_referentielles_communes` (fiche ROME, non exigées par l'annonce) ;
  - `competences_non_mentionnees` (absentes d'une description disponible) ;
  - `competences_non_verifiables` (annonce sans description, absentes de la fiche) ;
  - `competences_offre_non_declarees` : compétences citées par l'annonce et absentes du profil, déjà calculées par le
    moteur, avec `modalite` (exige, souhaite, facultatif, mentionne) et `indice` (forme nominale seule) ; triées
    exigées d'abord, indices en dernier ; les compétences de la seule fiche ROME n'y figurent pas ; sans effet sur le
    score ni le classement ;
  - `preuves` (extraits de l'annonce), `niveau_preuve`, `explication`.

  `versions` donne les versions du pipeline et du référentiel chargés.
- `POST /api/profil/cv/v7` : mêmes règles de lecture que la V6. Pour chaque compétence, `preuve` est le seul terme
  reconnu, jamais la ligne du CV. Formations et expériences sont comptées, pas renvoyées.
- `GET /api/v7/catalogue-competences` : calcul unique en mémoire à partir de l'index chargé. Par secteur : notions du
  profil sectoriel du banc, puis compétences les plus citées par les annonces rattachées au secteur (code ROME natif
  ou déduit, formes nominales exclues) si elles figurent dans une fiche ROME du secteur, dans le dictionnaire
  historique, ou sont au moins deux fois plus fréquentes dans le secteur (5 annonces au moins) ; complément par les
  compétences des fiches du secteur les plus citées. Les secteurs sont des regroupements d'interface, pas une
  nomenclature ; les 29 244 compétences détectables restent accessibles par `GET /api/v7/competences`.
- `GET /api/v7/profils-demo` : profils lus dans `notebooks/v7/comparer_variantes.py` (analyse du code, sans
  l'exécuter) ; obligations reprises (Commerce : alternance obligatoire ; Restauration : Bretagne obligatoire).
- `GET /api/v7/cv-demo/{code}` : renvoie le PDF (DOCX pour CV03, sans PDF) ; le site l'envoie ensuite à
  `POST /api/profil/cv/v7`, le parcours réel d'extraction.
- `GET /api/v7/etat` : ne charge rien. Le lanceur de démonstration précharge l'index en arrière-plan
  (`WR_V7_PRECHARGER=1`).
