# WORKREPÈRE

**Plateforme Big Data d'analyse du marché de l'emploi.**
Accessible à tous les candidats (étudiants, débutants, personnes en reconversion) et utile aux entreprises qui recrutent : WORKREPÈRE centralise des offres d'emploi, les nettoie et révèle les métiers, compétences, salaires et territoires qui recrutent.

Projet de fin d'études — Mastère Data Engineer, Digital School of Paris — Ramata Diallo, 2026.

## Démarrer le site sous Windows

Double-cliquez sur **WORKREPÈRE** sur le Bureau ou sur **WORKREPERE.bat** à la racine du projet. MongoDB doit être démarré et les offres déjà chargées. Le navigateur s’ouvre sur [WORKREPÈRE](http://127.0.0.1:8080) après vérification de l’API et du site.

Gardez la fenêtre du lanceur ouverte. Pour arrêter le site et l’API, revenez dans cette fenêtre et appuyez sur **Entrée**. Un deuxième double-clic rouvre le site sans démarrer de serveurs supplémentaires.

Consultez le [guide du site](site/README.md#lancement-local) pour les prérequis, les conflits de ports et la création du raccourci sur un autre ordinateur.

## Architecture

```
data/raw  ──► 01 exploration ──► 02 nettoyage ──► 03 chargement ──► MongoDB ──► Streamlit (plateforme)
 (une source    (rapport qualité)   (identifiant       (pymongo)
  par fichier)                       stable, doublons)
                                        └──────────► 04 kpi ──► data/processed/kpi/*.csv ──► Power BI
```

## Arborescence

```
work-repere/
├── run_pipeline.py        # exécute toute la pipeline en une commande
├── CHANGELOG.md           # évolutions du projet, version par version
├── config.py              # chemins, correspondance des colonnes, MongoDB (lu depuis .env)
├── .env.example           # modèle de configuration MongoDB, à copier en .env
├── requirements.txt
├── data/
│   ├── raw/               # datasets bruts (non versionnés)
│   ├── sample/            # 40 offres fictives + 2 republiées par un 2e site fictif (démo, tests)
│   └── processed/         # offres propres + KPI exportés
├── src/
│   ├── common.py          # lecture, renommage des colonnes, complétude, sauvegarde/chargement
│   ├── adaptateurs.py     # préparation propre à chaque source, avant le renommage
│   ├── la_bonne_alternance.py        # lecture en flux et adaptation de l'export La Bonne Alternance
│   ├── collecte_la_bonne_alternance.py  # collecte de l'export (1 appel API, sur autorisation)
│   ├── 01_exploration.py  # rapport qualité -> data/processed[/sample]/exploration.md
│   ├── 02_nettoyage.py    # doublons, titres, villes, contrats, salaires, dates -> rapport_nettoyage.md
│   ├── 03_chargement.py   # chargement idempotent dans MongoDB
│   ├── 04_kpi.py          # calcul et export des 6 KPI et de leur complétude
│   ├── test_apis.py       # vérification des accès aux API externes (un appel par API)
│   └── competences.py     # bonus : extraction des compétences
├── dashboard/
│   └── app.py             # interface Streamlit (+ fichier Power BI .pbix)
├── tests/                 # tests unitaires et test de bout en bout (pytest)
├── notebooks/             # profilage des sources et scripts de contrôle (hors pipeline)
└── docs/                  # règles de nettoyage, limites, schémas
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Copier `.env.example` en `.env` et renseigner la connexion MongoDB (locale ou Atlas).

## Lancement

1. Déposer les datasets dans `data/raw/`, un fichier par source, nommé `<source>__<date>.<ext>` (ex. `region_idf__2026-11-24.csv`)
2. Adapter `COLUMN_MAP` dans `config.py` si les noms de colonnes diffèrent ; si un renommage ne suffit pas (colonnes à combiner, valeur commune), ajouter un adaptateur dans `src/adaptateurs.py`
3. Lancer la pipeline :

```bash
python run_pipeline.py                 # pipeline complète
python run_pipeline.py --skip-load     # sans MongoDB
python run_pipeline.py --from kpi      # reprendre à une étape
python run_pipeline.py --sample --skip-load   # démo sur l'échantillon fictif
```

4. Construire l'index du matching V7 expérimental (fichier dérivé, environ 4 min, reproductible ; voir
   `docs/matching_v7.md`). Sans cet index, la V7 répond 503 et la V6 reste utilisable :

```bash
python construire_index_v7.py              # écrit data/processed/v7 et son manifeste
```

### Installer le référentiel BMO 2026

Pour reproduire la déduction des régions de Choisir le Service Public, récupérer séparément
le classeur **Base-open-data-BMO-2026.xlsx** de France Travail. Le placer dans le dossier
personnel `Downloads`, ou définir `WR_BMO_FILE` avec le chemin absolu du classeur.
Sous PowerShell, par exemple :

```powershell
$env:WR_BMO_FILE = 'C:\donnees\referentiels\Base-open-data-BMO-2026.xlsx'
```

Garder le classeur hors de `data/raw`, réservé aux fichiers d'offres. La dépendance
`openpyxl` est installée via `requirements.txt`. Le pipeline lit la feuille
`BMO_2026_open_data` et les colonnes `Dept`, `REG` et `NOM_REG`. Si le classeur
est absent, le pipeline le signale et laisse les régions CSP vides. Un classeur
incompatible ou des correspondances contradictoires arrêtent le traitement.
L'empreinte du fichier utilisé pour les tests figure dans [Sources de données](docs/sources_donnees.md).

### Installer le référentiel ROME

Le libellé métier ROME des offres La Bonne Alternance (`metier_rome`) est lu dans l'arborescence
principale du ROME de France Travail (**261014-rome_arboprincipale-octobre-2026.xlsx**), placée dans
`Downloads` ou désignée par `WR_ROME_FILE`. Le classeur reste hors de `data/raw`. Sans lui, le pipeline le
signale et laisse `metier_rome` vide ; un classeur dont la structure ne correspond pas à sa feuille
« Définition » arrête le traitement.

L'enrichissement ROME et l'index V7 lisent aussi l'archive CSV complète du ROME 4.0 (**RefRomeCsv.zip**, version 62,
France Travail, Licence Ouverte), non versionnée : l'extraire dans `data/referentiels/rome_v62_2026-10/RefRomeCsv/`
(le fichier `version.txt` de l'archive doit être présent) ou désigner le dossier par `WR_ROME_CSV_DIR`. Provenance et
empreintes : `docs/sources_donnees.md`.

### Données non versionnées et reconstruction

Le dépôt ne contient ni les données brutes (`data/raw/`), ni les données produites (`data/processed/`, dont l'index
V7), ni les référentiels téléchargés (`data/referentiels/`). Pour reconstruire : déposer les sources (voir
`docs/sources_donnees.md`), lancer `python run_pipeline.py` (MongoDB démarré, `.env` renseigné), puis
`python construire_index_v7.py`. Les tests n'ont besoin d'aucune de ces données.

### Collecter l'export La Bonne Alternance

La collecte appelle une API externe : elle n'est lancée qu'avec une autorisation explicite.

```powershell
py -I src/collecte_la_bonne_alternance.py --type-cle production
```

Le fichier et son manifeste sont écrits dans `data/raw/la_bonne_alternance/<AAAA-MM-JJ>/`
(dossier neuf, fichier en lecture seule). Un seul appel est fait, sans nouvel essai automatique.

## Démonstration (Windows)

Une seule commande lance les tests, la pipeline sur les données synthétiques de test (base MongoDB `work_repere_demo`) puis l'interface :

```powershell
powershell -ExecutionPolicy Bypass -File .\lancer_demo.ps1
```

## API

API en lecture seule, accessible uniquement depuis le poste (`127.0.0.1:8000`), MongoDB démarré :

```powershell
powershell -ExecutionPolicy Bypass -File .\lancer_api.ps1
```

Documentation interactive : http://127.0.0.1:8000/docs. Routes, paramètres et exemples : [API](docs/api.md) ;
règles de recommandation : [Matching](docs/matching.md).

## Interface

```bash
streamlit run dashboard/app.py
```

L'interface propose une recherche littérale dans les intitulés, des filtres par métier, compétence,
source, région, département, ville, contrat, versant et statut à la date du fichier. Les indicateurs,
les graphiques et la liste partagent les mêmes filtres. La liste récupère au plus 50 offres par page
depuis MongoDB. La couverture indique les effectifs renseignés et distingue les valeurs collectées
et déduites.

Si MongoDB est indisponible ou vide, l'interface indique qu'elle utilise l'export local. Le bouton
**Actualiser les données** renouvelle les données mises en cache pour la session.

## Tests

```bash
python -m pytest
```

Les tests couvrent : lecture de plusieurs sources, adaptateurs par source, règles de nettoyage (salaires, contrats, titres, villes, dates), identifiant stable, doublons entre sources, complétude des indicateurs (valeurs collectées et déduites), signalement des octets illisibles et des dates illisibles, rapport d'exploration, extraction des compétences, source Choisir le Service Public (dates, référentiel département–région BMO, catégories, offres fragmentées), lecture par morceaux, chargement par lots, requêtes, indicateurs et pagination de l'interface, source La Bonne Alternance (lecture en flux, classement des objets, adresses, statut à la date du fichier, masquage des coordonnées, liens, annonces similaires, référentiel ROME), collecte sans réseau, complétude des champs sans objet, pipeline de bout en bout sur `data/sample` et lecture de secours de la plateforme, ainsi que le matching V6 et V7,
la lecture des CV, l'API et le projet Power BI. Résultats : 392 tests réussis sur le poste de développement ;
391 réussis et 1 ignoré dans un environnement sans parseur Microsoft TMDL (Power BI Desktop absent). Sur un clone
neuf, deux tests de non-régression Power BI sont ignorés car ils comparent à une sauvegarde locale non versionnée
(`powerbi/sauvegardes/`).

Les règles de nettoyage sont détaillées dans `docs/regles_nettoyage.md`.

## Suivi du projet

- `CHANGELOG.md` : évolutions du projet, version par version.
- `docs/limites_projet.md` : état de validation et limites connues.

## Indicateurs

| KPI | Fichier |
| --- | --- |
| Offres par métier | `offres_par_metier.csv` |
| Couverture du champ métier par source | `couverture_metier_par_source.csv` |
| Offres par ville | `offres_par_ville.csv` |
| Répartition des contrats | `offres_par_contrat.csv` |
| Salaire par métier | `salaire_par_metier.csv` |
| Compétences les plus demandées | `competences_top.csv` |
| Évolution mensuelle | `offres_par_mois.csv` |
| Complétude de chaque champ (dénominateur des KPI), en distinguant valeurs collectées et valeurs déduites | `completude.csv` |

Les KPI contrat et salaire indiquent aussi le nombre d'offres sur lequel ils sont calculés
(`nb_offres_renseignees` sur `nb_offres_total`).
Les exports par métier utilisent le champ `metier`. Une source qui fournit uniquement les
intitulés contribue au total et figure dans la couverture avec zéro métier renseigné.
