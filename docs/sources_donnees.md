# Sources de données — WORKREPÈRE

> **Brouillon.** Les liens officiels et licences marqués « à confirmer par Ramata » ne sont pas encore
> renseignés dans le projet ; ils doivent être relevés sur la page de téléchargement de chaque jeu de données.

Ce document recense les fichiers de données présents sur le poste de travail, leur origine, leur licence
et leur utilisation dans le pipeline. Les fichiers eux-mêmes ne sont pas versionnés (`data/raw/` est exclu
du dépôt) : leurs licences n'autorisent pas forcément leur republication, et leur volume est important.

Volumes mesurés le 26/11/2026 par lecture des fichiers. Pour les fichiers Excel, le nombre de lignes est celui
que déclare le fichier (bornes de la feuille), pas un décompte des lignes remplies.

## Fichiers présents

| Fichier | Producteur | Lien officiel | Licence | Mise à jour | Taille | Contenu mesuré | Téléchargé le | Utilisation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `offres-emploi-region-iledefrance.csv` (copié en `data/raw/region_idf__2026-11-24.csv`) | Région Île-de-France | À confirmer par Ramata | Etalab 2.0 (à confirmer sur la page de téléchargement) | Quotidienne (à confirmer) | 1,55 Mo | 144 offres, 50 colonnes, CSV « ; », UTF-8 avec BOM | 24/11/2026 (date du fichier) | **Intégré** : adaptateur `region_idf`, nettoyage, MongoDB `work_repere`, KPI |
| `offres-datagouv-20261122.csv` (Choisir le Service Public) | DGAFP, diffusé sur data.gouv.fr | À confirmer par Ramata | Etalab 2.0 (à confirmer sur la page de téléchargement) | Hebdomadaire (à confirmer) | 144,87 Mo | 330 820 enregistrements, 327 400 références distinctes, 30 colonnes, CSV « ; » | 24/11/2026 (date du fichier ; extraction du 22/11/2026 d'après son nom) | **Intégré** (copié en `data/raw/choisir_service_public__2026-11-22.csv`) : adaptateur `choisir_service_public`, 327 400 offres dans MongoDB `work_repere` |
| `Base-open-data-BMO-2026.xlsx` (Besoins en main-d'œuvre 2026) | France Travail | À confirmer par Ramata | À confirmer par Ramata | Annuelle (à confirmer) | 3,58 Mo | Feuille `BMO_2026_open_data` : 53 787 lignes × 15 colonnes ; feuille `Description_des_variables` | 24/11/2026 (date du fichier) | Référentiel département–région CSP. 101 codes pour 18 régions, sans correspondance ambiguë. |
| `261014-rome_arboprincipale-octobre-2026.xlsx` (ROME 4.0, arborescence principale) | France Travail | À confirmer par Ramata | À confirmer par Ramata | À confirmer | 0,58 Mo | Feuille `Arbo Principale 19-10-2026` : 16 379 lignes × 5 colonnes | 24/11/2026 (date du fichier) | Non intégré (référentiel) |
| `series_offres_diffusees_T12026.xlsx` | À confirmer par Ramata (probablement France Travail) | À confirmer par Ramata. Jeu de données probablement associé : [Offres d'emploi diffusées à France Travail](https://www.data.gouv.fr/datasets/offres-demploi-diffusees-a-france-travail) (à vérifier) | À confirmer par Ramata | Trimestrielle (à confirmer) | 0,04 Mo | 3 feuilles : `Total` (136 lignes), `Contrat` (136), `Metier` (119) | 24/11/2026 (date du fichier) | Non intégré (contexte) |
| `Séries_CVS_3e_trimestre_2026.xlsx` (demandeurs d'emploi, séries corrigées des variations saisonnières) | À confirmer par Ramata | À confirmer par Ramata | À confirmer par Ramata | Trimestrielle (à confirmer) | 0,34 Mo | 13 feuilles (catégories A à E, âge, région, ancienneté, motifs d'entrée et de sortie), de 37 à 498 lignes | 24/11/2026 (date du fichier) | Non intégré (contexte) |

Pour Choisir le Service Public, le champ standard `entreprise` reprend la colonne
« Organisme de rattachement ». La colonne « Employeur » contient souvent un texte de présentation.
Le classeur BMO sert uniquement à déduire la région depuis le code département extrait.
Le fichier contrôlé occupe 3 755 481 octets. Son SHA-256 est
`735d0443b799b4c18c145055f87244a355a48b6286ee98ddbab272491d9792e0`.
Les modalités d'installation sont décrites dans le [README](../README.md#installer-le-référentiel-bmo-2026).

## Données synthétiques de test

`data/sample/offres_sample.csv` et `data/sample/site_partenaire_demo.csv` sont générés par
`data/sample/generer_echantillon.py` (voir `data/sample/README.md`). Ils ne proviennent d'aucune source externe
et ne servent à aucun résultat d'analyse.

## API (accès vérifiés, aucune donnée collectée à ce jour)

| API | Producteur | État |
| --- | --- | --- |
| Offres d'emploi v2 | France Travail | Accès non ouvert à l'application (`invalid_scope`) |
| ROME 4.0 Métiers | France Travail | Accès vérifié par un appel (`src/test_apis.py`) |
| Recherche d'offres | La Bonne Alternance | Accès vérifié par un appel ; conditions d'utilisation à relever |
| Recherche d'offres | Adzuna ([developer.adzuna.com](https://developer.adzuna.com/)) | Accès vérifié par un appel ; quota d'appels limité |

## Points à compléter

- Lien officiel de téléchargement de chacun des 6 fichiers.
- Licence exacte de chaque fichier, et obligations de citation (mention de la source, de la date de mise à jour).
- Producteur des deux fichiers de séries statistiques.
- Conditions d'utilisation des API La Bonne Alternance et Adzuna pour l'affichage des offres.
