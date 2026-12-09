# Règles de nettoyage — WORKREPÈRE

Ce document décrit, règle par règle, comment les offres brutes deviennent des offres propres.
Code concerné : `src/common.py` (lecture), `src/adaptateurs.py` (préparation propre à chaque source)
et `src/02_nettoyage.py` (nettoyage).

## 1. Lecture des sources
Une source = un fichier de `data/raw/`, nommé `<source>__<date>.<extension>`
(exemple : `france_travail__2026-11-17.json`).

Chaque source est traitée **séparément**, dans cet ordre :
1. lecture du fichier (CSV en UTF-8, avec ou sans BOM ; séparateur détecté automatiquement) ;
2. adaptation, si la source a un adaptateur dans `src/adaptateurs.py` ;
3. renommage des colonnes vers les noms standard (`COLUMN_MAP` dans `config.py`) ;
4. ajout de la provenance : colonnes `source` et `source_fichier` ;
5. contrôle du schéma : une source sans colonne `titre` est refusée avec un message explicite.

Les sources ne sont assemblées qu'après ces cinq étapes, pour éviter les colonnes en double
quand deux sites n'utilisent pas les mêmes noms (par exemple `title` et `intitule`).

Une source livrée sous forme d'**export collecté par API** est rangée dans un sous-dossier daté, avec son
manifeste : `data/raw/<source>/<AAAA-MM-JJ>/export_offres.json` et `manifeste_collecte.json`
(source concernée : `la_bonne_alternance`, liste `SOURCES_EXPORT` de `src/common.py`). Le pipeline retient
le dernier export dont le manifeste indique « terminé », et s'arrête si l'empreinte SHA-256 du fichier
diffère de celle du manifeste. Les fichiers placés directement dans `data/raw/` sont lus comme avant.

### La Bonne Alternance (`src/la_bonne_alternance.py`)
L'export (tableau JSON de plusieurs centaines de Mo) est lu **en flux**, objet par objet : seuls les objets
reconnus comme des offres restent en mémoire.

| Étape | Règle | Justification |
| --- | --- | --- |
| Classement | Offre : `identifier.partner_label` différent de `recruteurs_lba`, avec un type de contrat et une date d'expiration. Recruteur potentiel : `recruteurs_lba` sans type de contrat ni expiration. Tout autre cas (label absent, informations contradictoires) est **ambigu** : écarté et tracé dans `lba_objets_ambigus.csv` avec son motif. | Un recruteur potentiel est une entreprise sans offre publiée : il n'entre ni dans MongoDB ni dans les KPI d'offres et reste dans le fichier brut. Aucun objet n'est classé en silence. |
| Champs collectés | `id_source` (`identifier.id`), `id_partenaire`, `sous_source` (partenaire d'origine), `titre`, `entreprise` (vide si absente, sans substitution), `contrat_detail` (Apprentissage, Professionnalisation), `date_publication` (création), `date_fin_publication` (expiration), `statut_offre`, `code_rome`, `niveau_diplome`, `teletravail`, `url_offre` | Valeurs de la source, conservées telles quelles. |
| Champs extraits | `code_postal` (dernier groupe de 5 chiffres de l'adresse), `ville` (texte qui suit), `departement` (2 chiffres ; 3 pour 97x/98x ; vide pour 20xxx, 2A ou 2B étant indéterminé) | L'adresse est la seule information géographique textuelle. |
| Champs déduits | `contrat` = « Alternance » ; `offre_active_au_fichier` ; `region` (BMO) ; `metier_rome` (ROME) | Règles détaillées dans le tableau des valeurs déduites ci-dessous. |
| Titre et entreprise | Entités HTML décodées une seule fois (`html.unescape`, par exemple « &amp;amp; » → « & ») ; aucune balise retirée ; nombre de titres et d'entreprises décodés compté dans le rapport de nettoyage. La clé des annonces similaires est calculée sur les valeurs décodées. | La source transmet certains titres encodés pour le HTML (125 titres et 10 entreprises dans l'export du 26/11/2026, uniquement « &amp;amp; »). Un seul décodage : un éventuel double encodage resterait visible au lieu d'être deviné. L'identifiant (`identifier.id`) n'est pas concerné. |
| Indisponible | Salaire (aucun champ dans la source ; les montants cités dans les descriptions ne sont pas exploités) ; date de modification | Aucune valeur n'est fabriquée. |
| Description | HTML converti en texte ; courriels et téléphones détectés remplacés par « [courriel masqué] » et « [téléphone masqué] », avant l'extraction des compétences ; nombre de masquages par offre dans `nb_coordonnees_masquees` | Protection des coordonnées personnelles. Les valeurs masquées ne figurent ni dans MongoDB ni dans les rapports. |
| Lien d'origine | Conservé s'il est au format `http(s)://hôte…`, sans courriel ni téléphone ; sinon vide, avec le motif compté. Aucune requête réseau. Les paramètres de suivi (`utm_`, `xtor`, `at_`…) sont comptés et conservés. | L'usage prévu est l'affichage avec redirection vers l'annonce d'origine. |
| Annonces similaires | Même titre, entreprise et adresse (les trois renseignés, normalisés) : les annonces sont **conservées** et rattachées à `groupe_similaire`, avec `similarite_description` (identiques, différentes, indisponibles) et `similarite_partenaires` (même sous-source, plusieurs partenaires). | Identifiants et liens distincts : rien ne prouve qu'il s'agit d'un doublon. Les règles de doublons existantes s'appliquent sans changement. |

### Valeurs non applicables
Un champ **sans objet** pour une source (registre `CHAMPS_NON_APPLICABLES`, `src/adaptateurs.py`) n'est pas
une valeur indisponible : les offres de cette source sont exclues du dénominateur de la complétude
(`nb_offres_applicables`), et « sans objet » n'est jamais enregistré comme une valeur.

| Source | Champs sans objet | Raison |
| --- | --- | --- |
| `choisir_service_public`, `region_idf` | `sous_source` | Source sans partenaire de diffusion |
| `la_bonne_alternance` | `statut_emploi`, `versant`, `categorie` | Notions propres à la fonction publique |

Pour les sources sans champ non applicable, le dénominateur reste le nombre total d'offres : les taux
historiques ne changent pas.

### Adaptateurs par source
Un adaptateur sert quand renommer ne suffit pas. Il renvoie directement les colonnes standard.
Une case vide y devient une valeur manquante, et non un texte vide.

| Source | Règles d'adaptation |
| --- | --- |
| `region_idf` (offres de la Région Île-de-France) | `ville` = commune du lycée, sinon lieu de travail ; `code_postal` = celui du lycée, sinon celui lu dans l'adresse ; `region` = « Île-de-France » pour toutes les offres (**valeur déduite**, voir ci-dessous) ; `description` = missions puis profil (versions texte) ; `id_source` = référence de l'offre ; `categorie` (A, B, C) |
| `choisir_service_public` (offres de la fonction publique, DGAFP) | Lecture par morceaux de 50 000 lignes (`LECTURE_PAR_MORCEAUX`) ; `entreprise` = « Organisme de rattachement » (la colonne « Employeur » contient souvent un texte de présentation) ; `ville` = « Lieu d'affectation (sans géolocalisation) » ; `code_postal` extrait du lieu d'affectation ; `departement` extrait de « Localisation du poste » ; `date_publication` = « Date de première publication » ; champs `metier`, `statut_emploi`, `versant`, `categorie`, `teletravail`, `date_debut_publication_defaut` et `date_fin_publication` ; région et statut à la date du fichier déduits selon les règles ci-dessous |

### Valeurs collectées et valeurs déduites
Une valeur **collectée** est lue dans une colonne source. Une valeur **extraite** est isolée
dans un texte fourni, comme le code postal, le code département ou une compétence du dictionnaire.
Une valeur **déduite** provient d'une règle ou d'un référentiel. Une valeur **indisponible** reste vide.
Les champs déduits sont déclarés dans le registre `CHAMPS_DEDUITS` de `src/adaptateurs.py`, avec leur
provenance et leur règle :

| Source | Champ | Provenance | Règle de déduction |
| --- | --- | --- | --- |
| `choisir_service_public` | `offre_active_au_fichier` | adaptateur `choisir_service_public` | Vrai à la date du fichier si elle se situe entre la borne de début et la fin par défaut, bornes incluses. La borne de début est la plus tardive entre la première publication et le début par défaut, si celui-ci est renseigné. Faux hors d'un intervalle valide. Vide si la date du fichier, la première publication ou la fin est indisponible, si un début par défaut renseigné est illisible, ou si la fin précède un début. |
| `choisir_service_public` | `region` | France Travail, BMO 2026, feuille `BMO_2026_open_data` | Correspondance unique du code `Dept` vers `NOM_REG`, après contrôle de cohérence avec `REG`. Une correspondance absente laisse la région vide. |
| `region_idf` | `region` | adaptateur `region_idf` | Valeur fixe « Île-de-France » pour toutes les offres de la source : le fichier ne contient aucune colonne région, et toutes ses offres ont pour employeur la Région Île-de-France (colonne « Nom de la collectivité », une seule valeur). La règle s'applique à la source entière ; elle ne relit pas l'employeur offre par offre. |

| `la_bonne_alternance` | `contrat` | lecteur `la_bonne_alternance` | « Alternance » pour toute offre dont `contract.type` contient Apprentissage et/ou Professionnalisation ; le détail collecté reste dans `contrat_detail`. |
| `la_bonne_alternance` | `offre_active_au_fichier` | lecteur `la_bonne_alternance`, `lastUpdate` du manifeste | Vrai si le statut collecté est « Active » et si `lastUpdate` est compris entre la création et l'expiration, bornes incluses ; faux si le statut n'est pas « Active » ; vide si le statut ou une date manque, est illisible ou incohérent. Statut à la date du fichier, pas en temps réel ; le statut collecté reste dans `statut_offre`. |
| `la_bonne_alternance` | `region` | France Travail, BMO 2026 | Correspondance du département extrait. Pour un code postal 20xxx, la région n'est déduite que si 2A et 2B mènent à la même région du référentiel ; le département reste vide. |
| `la_bonne_alternance` | `metier_rome` | France Travail, arborescence principale du ROME (fichier d'octobre 2026, `WR_ROME_FILE`) | Libellé de la fiche ROME dont le code est **exactement** le code collecté (un seul code par offre). Vide si le code est absent, multiple ou inconnu du référentiel. La fiche est la première ligne de chaque code ; le fichier n'est accepté que si ses effectifs (domaines, domaines professionnels, fiches, appellations) égalent ceux de sa feuille « Définition » et si codes et libellés de fiche sont uniques. |

Les métiers ROME ne sont jamais mélangés aux métiers fournis par les sources (`metier`, par exemple la
nomenclature des métiers de Choisir le Service Public) : les KPI et l'interface les présentent séparément
(`offres_par_metier_rome`, `couverture_metier_rome_par_source`).

La complétude (`taux_de_completude`, `src/common.py`, et `kpi/completude.csv`) compte séparément les
offres collectées (`nb_offres_collectees`, `taux_collecte_pct`) et déduites (`nb_offres_deduites`),
avec l'origine du champ et la règle appliquée.

## 2. Normalisation
| Champ | Règle | Exemple |
| --- | --- | --- |
| Titre | Suppression de « (H/F) », « F/H » ; espaces superflus ; majuscule initiale, sigles conservés | « assistant RH F/H » → « Assistant RH » |
| Ville | Suppression des arrondissements, de la mention « Cedex », des codes postaux et numéros de département ; trait d'union remplacé par une espace | « PARIS 15EME » → « Paris » ; « Saint-Ouen » → « Saint Ouen » |
| Contrat | Regroupement en 7 catégories : CDI, CDD, Alternance, Stage, Freelance, Intérim, Autre ; une case vide reste vide | « contrat en alternance » → « Alternance » ; « Stagiaire école » → « Stage » |
| Catégorie | Codes A, A+, B et C. Les autres libellés restent consultables dans `categorie_source` et la catégorie normalisée est vide. | « Catégorie A (cadre) » → A ; « Stage » reste dans `categorie_source` |
| Salaire | Conversion en salaire annuel brut : mensuel × 12, horaire × 1 607 ; valeurs hors 10 000 – 300 000 € écartées | « 2 500 € par mois » → 30 000 € |
| Date | Lecture du format ISO d'abord (non ambigu), puis du format français ; ajout du mois (AAAA-MM) | « 2026-11-05 » et « 05/11/2026 » → 2026-11-05 |

Une offre sans titre est supprimée. Une offre datée dans le futur est **signalée** dans le terminal,
mais conservée : la date vient de la source, et rien n'indique la bonne valeur.

### Signalements (aucune correction automatique)
| Situation | Détection | Fonction | Traitement |
| --- | --- | --- | --- |
| Octet illisible en UTF-8 dans un CSV | Le fichier est décodé ligne par ligne deux fois (`errors="replace"` et `errors="ignore"`) ; la différence compte les « � » créés à la lecture, distincts d'un « � » déjà présent dans la source. Le contrôle porte sur les octets, pas sur l'affichage du terminal. | `diagnostic_encodage` (`src/common.py`) | Nombre et numéros de ligne affichés ; valeur conservée avec « � » |
| Date absente dans la source | Case vide ou manquante avant conversion | `diagnostic_dates` (`src/02_nettoyage.py`) | Nombre affiché (information) |
| Date écrite mais illisible | Valeur présente avant conversion, vide après `clean_date` | `diagnostic_dates` | Nombre et exemples affichés ; offre gardée sans date |
| Date dans le futur | Date postérieure au jour du traitement | `offres_datees_dans_le_futur` | Nombre et identifiants affichés ; date conservée |

Ces décomptes, ainsi que les doublons supprimés par règle, figurent dans le rapport de nettoyage
(`rapport_nettoyage.md`, fonction `rapport_nettoyage`), écrit à partir de l'unique exécution du nettoyage.
Les dates absentes et illisibles figurent aussi dans le rapport d'exploration (`exploration.md`).
Pour CSP, `qualite_date_fin_publication` distingue les dates de fin absentes, illisibles,
incohérentes (fin antérieure à la première publication ou au début par défaut) et lisibles. Le rapport donne les décomptes
sur les lignes source. Les bornes donnent un statut déduit à la date du fichier.

## 3. Identifiant stable (`id_offre`)
- Si le site d'origine fournit un identifiant : `source:identifiant` (ex. `france_travail:206CYPD`).
  Deux sites peuvent utiliser le même numéro : préfixer par la source évite toute confusion.
- Sinon : `h:` + empreinte (hash SHA-1, 16 caractères) de source + titre + entreprise + ville + date.

L'identifiant ne dépend pas de l'ordre des lignes : relancer le pipeline redonne les mêmes identifiants,
ce qui permet de mettre à jour MongoDB sans créer de doublons.

## 4. Suppression des doublons
Fonction : `supprimer_doublons` dans `src/02_nettoyage.py`.

Avant les règles ci-dessous, CSP applique `retirer_fragments_csp` par référence et égalité
sur tous les champs adaptés avant nettoyage : lignes d'offres fragmentées, identiques sur les champs retenus, retirées et tracées.
La trace utilise `fragment_csp_identique`. Une référence avec des champs retenus
divergents arrête le traitement pour contrôle. Les colonnes « Spécialisation », « Langues »
et « Niveaux » restent dans le brut. Ce sont des attributs multivalués dont l'analyse
nécessiterait une table liée par référence pour conserver les associations et éviter de
compter plusieurs fois une même offre.

| Ordre | Règle | Cas visé |
| --- | --- | --- |
| 1 | `meme_identifiant` : même `id_offre` | La même offre collectée deux fois dans la même source |
| 2 | `meme_offre_autre_source` : voir les conditions ci-dessous | La même offre publiée sur deux sources différentes |

Une offre n'est supprimée par la règle 2 que si **toutes** ces conditions sont réunies :
1. elle vient d'une **autre source** que l'offre conservée ;
2. titre, entreprise, ville et date de publication sont identiques (sans tenir compte des majuscules
   ni des accents) **et tous les quatre sont renseignés** ;
3. les descriptions sont compatibles : toutes deux absentes, ou identiques une fois normalisées
   (sans majuscules, accents ni ponctuation) — fonction `descriptions_compatibles`.

Principes :
- dans une même source, deux identifiants différents désignent deux offres différentes : elles sont toujours conservées ;
- en cas de doute (une information manquante, une seule description, deux descriptions différentes),
  les deux offres sont conservées : mieux vaut un doublon qu'une vraie offre perdue ;
- deux offres identiques publiées à des dates différentes sont deux vraies offres.

Chaque offre supprimée est enregistrée dans `data/processed/doublons_supprimes.csv`, avec la règle
appliquée (colonne `regle_doublon`) et l'identifiant de l'offre conservée à sa place (colonne `doublon_de`).

**Limite connue :** une même offre republiée par une autre plateforme avec une description reformulée
est conservée deux fois. C'est le prix de la prudence ; ces cas restent repérables par leur titre,
leur entreprise, leur ville et leur date.

## 5. Rôle des fichiers produits
| Fichier | Utilisé par |
| --- | --- |
| `offres_clean.parquet` / `.csv` | Chargement MongoDB, calcul des KPI, secours de la plateforme |
| `kpi/*.csv` | Power BI ; `kpi/completude.csv` donne le dénominateur de chaque indicateur |
| `doublons_supprimes.csv` | Contrôle qualité et justification des suppressions |
| Base MongoDB | Plateforme Streamlit (lecture en priorité) |
