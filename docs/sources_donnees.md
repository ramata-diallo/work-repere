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
| `261014-rome_arboprincipale-octobre-2026.xlsx` (ROME 4.0, arborescence principale) | France Travail | [data.gouv.fr — ROME](https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome) | Licence Ouverte / Open Licence (relevée le 27/11/2026) | Au moins deux fois par an (dernière mise à jour du jeu : 20/10/2026 ; prochaine annoncée : mars 2027) | 0,58 Mo | Feuille `Arbo Principale 19-10-2026` : 16 379 lignes × 5 colonnes ; 14 domaines, 110 domaines professionnels, 1 923 fiches, 14 330 appellations (effectifs égaux à ceux de la feuille « Définition ») | 24/11/2026 (date du fichier) | **Référentiel** : libellé `metier_rome` des offres La Bonne Alternance (correspondance exacte du code de fiche) |
| `series_offres_diffusees_T12026.xlsx` | À confirmer par Ramata (probablement France Travail) | À confirmer par Ramata. Jeu de données probablement associé : [Offres d'emploi diffusées à France Travail](https://www.data.gouv.fr/datasets/offres-demploi-diffusees-a-france-travail) (à vérifier) | À confirmer par Ramata | Trimestrielle (à confirmer) | 0,04 Mo | 3 feuilles : `Total` (136 lignes), `Contrat` (136), `Metier` (119) | 24/11/2026 (date du fichier) | Non intégré (contexte) |
| `Séries_CVS_3e_trimestre_2026.xlsx` (demandeurs d'emploi, séries corrigées des variations saisonnières) | À confirmer par Ramata | À confirmer par Ramata | À confirmer par Ramata | Trimestrielle (à confirmer) | 0,34 Mo | 13 feuilles (catégories A à E, âge, région, ancienneté, motifs d'entrée et de sortie), de 37 à 498 lignes | 24/11/2026 (date du fichier) | Non intégré (contexte) |

Pour Choisir le Service Public, le champ standard `entreprise` reprend la colonne
« Organisme de rattachement ». La colonne « Employeur » contient souvent un texte de présentation.
Le classeur BMO sert uniquement à déduire la région depuis le code département extrait.
Le classeur ROME contrôlé occupe 612 776 octets. Son SHA-256 est
`8bf3a618c1dc25d9907e1eece1909c970954a222d90f99715aa756dc4759a11c`. Il est lu depuis `Downloads` ou `WR_ROME_FILE`.
Le fichier contrôlé occupe 3 755 481 octets. Son SHA-256 est
`735d0443b799b4c18c145055f87244a355a48b6286ee98ddbab272491d9792e0`.
Les modalités d'installation sont décrites dans le [README](../README.md#installer-le-référentiel-bmo-2026).

## Données synthétiques de test

`data/sample/offres_sample.csv` et `data/sample/site_partenaire_demo.csv` sont générés par
`data/sample/generer_echantillon.py` (voir `data/sample/README.md`). Ils ne proviennent d'aucune source externe
et ne servent à aucun résultat d'analyse.

## API

| API | Producteur | État |
| --- | --- | --- |
| Offres d'emploi v2 | France Travail | Accès non ouvert à l'application (`invalid_scope`) |
| ROME 4.0 Métiers | France Travail | Accès vérifié par un appel (`src/test_apis.py`) |
| Recherche et export d'offres | La Bonne Alternance | Export collecté le 27/11/2026 (données du 26/11/2026) : `data/raw/la_bonne_alternance/2026-11-27/export_offres.json`, 775 772 556 octets, SHA-256 `ba42e08d236037e3eb184dd2776b7e072cd22b59573668123358427178fca2e7` ; 395 006 objets dont 12 767 offres et 382 239 recruteurs potentiels. **Intégré** (offres seulement). Conditions : voir ci-dessous |
| Recherche d'offres | Adzuna ([developer.adzuna.com](https://developer.adzuna.com/)) | Accès vérifié par un appel ; quota d'appels limité |

## La Bonne Alternance : conditions de réutilisation

### Conditions officielles

Relevées le 27/11/2026 dans les
[conditions générales d'utilisation](https://api.apprentissage.beta.gouv.fr/cgu) (version 1.0 du 31/03/2025) et la
[documentation technique](https://api.apprentissage.beta.gouv.fr/api/documentation/json) de l'espace développeurs.

| Point | Texte officiel (résumé) |
| --- | --- |
| Éditeur | Délégation générale à l'emploi et à la formation professionnelle (DGEFP) |
| Jeton d'accès | L'utilisateur le garde secret ; toute divulgation est interdite |
| Usage des données | L'utilisateur s'engage à ne pas commercialiser les données reçues et à ne pas les communiquer à des tiers en dehors des cas prévus par la loi |
| Fiabilité | Sources réputées fiables, sans garantie d'absence d'erreurs ou d'omissions |
| Évolution | Les CGU peuvent être modifiées à tout moment ; chaque modification donne lieu à une nouvelle version |
| Licence | Les contenus du site sont proposés sous licence Etalab 2.0, sauf mention de propriété intellectuelle de tiers ; la documentation technique déclare la même licence. Les CGU ne précisent pas explicitement si elle s'applique aux offres exportées. |
| Export des offres | Offres d'emploi et entreprises acceptant les candidatures spontanées, au format JSON ; mise à jour quotidienne à 3 h (heure de Paris) ; 2 appels par minute ; URL de téléchargement valable 2 minutes |

### Engagements du projet

Ces engagements sont ceux déclarés par Ramata Diallo pour sa demande d'accès. Ils s'ajoutent
aux conditions officielles sans les remplacer. Le formulaire de demande d'accès n'est pas archivé dans le dépôt.

- Usage prévu : affichage des offres avec redirection vers l'annonce d'origine.
- Aucune redistribution du corpus brut, en particulier sur GitHub : le fichier exporté reste dans `data/raw/`, exclu du dépôt.
- Aucun usage commercial. Un usage commercial éventuel exigerait un accord distinct et préalable avec la DGEFP.

### Mise en œuvre dans WORKREPÈRE

- Le fichier exporté est conservé intact, accompagné d'un manifeste (date, empreinte SHA-256, taille, nombre d'appels).
- Les numéros de téléphone de candidature (`apply.phone`) restent dans le fichier brut et ne sont chargés ni dans MongoDB ni dans l'interface.
- La signature de l'URL de téléchargement n'est ni affichée ni conservée.

## Points à compléter

- Lien officiel de téléchargement de chacun des 6 fichiers.
- Licence exacte de chaque fichier, et obligations de citation (mention de la source, de la date de mise à jour).
- Producteur des deux fichiers de séries statistiques.
- Conditions d'utilisation de l'API Adzuna pour l'affichage des offres.
- La Bonne Alternance : confirmer que la licence Etalab 2.0 couvre les offres exportées, ou relever la licence applicable.
