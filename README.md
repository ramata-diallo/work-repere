# WORKREPÈRE

**Plateforme Big Data d'analyse du marché de l'emploi.**
Accessible à tous les candidats (étudiants, débutants, personnes en reconversion) et utile aux entreprises qui recrutent : WORKREPÈRE centralise des offres d'emploi, les nettoie et révèle les métiers, compétences, salaires et territoires qui recrutent.

Projet de fin d'études — Mastère Data Engineer, Digital School of Paris — Ramata Diallo, 2026.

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

## Démonstration (Windows)

Une seule commande lance les tests, la pipeline sur les données synthétiques de test (base MongoDB `work_repere_demo`) puis l'interface :

```powershell
powershell -ExecutionPolicy Bypass -File .\lancer_demo.ps1
```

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

Les tests couvrent : lecture de plusieurs sources, adaptateurs par source, règles de nettoyage (salaires, contrats, titres, villes, dates), identifiant stable, doublons entre sources, complétude des indicateurs (valeurs collectées et déduites), signalement des octets illisibles et des dates illisibles, rapport d'exploration, extraction des compétences, source Choisir le Service Public (dates, référentiel département–région BMO, catégories, offres fragmentées), lecture par morceaux, chargement par lots, requêtes, indicateurs et pagination de l'interface, pipeline de bout en bout sur `data/sample` et lecture de secours de la plateforme. La suite compte 74 tests.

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
