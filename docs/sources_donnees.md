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
| `261014-rome_arboprincipale-octobre-2026.xlsx` (ROME 4.0, arborescence principale) | France Travail | [data.gouv.fr — ROME](https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome) | Licence Ouverte / Open Licence (relevée le 27/11/2026) | Au moins deux fois par an (dernière mise à jour du jeu : 20/10/2026 ; prochaine annoncée : mars 2027) | 0,58 Mo | Feuille `Arbo Principale 19-10-2026` : 16 379 lignes × 5 colonnes ; 14 domaines, 110 domaines professionnels, 1 923 fiches, 14 330 appellations (effectifs égaux à ceux de la feuille « Définition ») | 24/11/2026 (date du fichier) | **Référentiel** : libellé `metier_rome` des offres La Bonne Alternance (correspondance exacte du code de fiche) ; libellé `metier_rome_enrichi` ; contrôle croisé des fiches de l'archive CSV v62 |
| `RefRomeCsv.zip` (ROME 4.0, version 62, archive CSV complète), copié dans `data/referentiels/rome_v62_2026-10/` | France Travail | [francetravail.org — open data ROME](https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article) | Licence Ouverte (`rome_licence_ouverte.pdf`, conservé avec l'archive) | Au moins deux fois par an | 4 556 970 octets | 30 fichiers CSV UTF-8 : 1 923 fiches, 14 330 appellations, compétences, savoirs, contextes de travail | 09/12/2026 | **Référentiel** : table de correspondances ROME, fiches `rome_fiches` (SHA-256 de l'archive : `ae63cf9155c59710175ed214b9ad4310e5d52c88582eb9a8c90e8505cacf7fcb` ; empreinte de chaque fichier extrait dans `manifeste.json`) |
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

## Ressources du site web (16/12/2026)

Téléchargées une seule fois depuis les sources officielles, servies localement par le site (aucun appel externe à
l'utilisation). Empreintes SHA-256 dans `site/README.md`.

| Ressource | Producteur | Source officielle | Licence | Version | Emplacement |
| --- | --- | --- | --- | --- | --- |
| Police Inter, `InterVariable.woff2` | The Inter Project Authors | dépôt `rsms/inter`, étiquette `v4.1` | SIL Open Font License 1.1 (`site/static/fonts/LICENCE-Inter.txt`) | 4.1 | `site/static/fonts/` |
| Police Manrope, `Manrope[wght].woff2` (renommée `Manrope-variable.woff2`) | The Manrope Project Authors | dépôt `googlefonts/manrope`, commit `468c0dbe38efa331b80bfe9448256abe27be44c3` (dépôt d'origine indiqué par Google Fonts) | SIL Open Font License 1.1 (`site/static/fonts/LICENCE-Manrope.txt`) | police variable 200–800 | `site/static/fonts/` |
| Contours administratifs des régions, `regions-1000m.geojson` | Etalab (contours issus de l'IGN) | etalab-datasets.geo.data.gouv.fr, « contours-administratifs », édition 2025 | Licence Ouverte 2.0 | 2025, simplification 1 000 m | copie non versionnée `data/referentiels/contours/` ; tracés dérivés versionnés dans `site/static/js/carte-regions.js` |

Les 18 régions de la carte correspondent exactement aux valeurs `region` des offres. Les collectivités d'outre-mer et la
Nouvelle-Calédonie (codes 975, 977, 978, 986, 987, 988 dans le corpus) ne sont pas des régions et ne sont pas tracées.

## Référentiels métiers : inventaire et exploitation (14/12/2026)

### Intégrité

| Ressource | Statut | Preuve |
| --- | --- | --- |
| Classeur ROME `261014-rome_arboprincipale-octobre-2026.xlsx` (Downloads, novembre 2026) | conservé, toujours utilisé | SHA-256 recalculé le 14/12/2026 identique à l'empreinte consignée ci-dessus |
| Classeur BMO 2026 (Downloads) | conservé, toujours utilisé | SHA-256 identique à l'empreinte consignée ci-dessus |
| Archive ROME v62 `RefRomeCsv.zip` et ses 30 extraits | ajoutés le 09/12/2026, coexistent avec le classeur | archive et 30 extraits conformes à `manifeste.json` le 14/12/2026 |
| Réponses ROMEO (pilote : 10 lots ; production : 42 lots) et journaux d'appels | ajoutées le 12/12/2026, jamais modifiées depuis | aucune empreinte prise le 12/12 ; dates de fichiers du 12/12 ; empreintes prises le 14/12 (copie locale). 52 appels de prédiction et 2 demandes de jeton |
| Décisions de rattachement | archivées par version : `decisions_2026-12-12` (corrigée le 14/12 pour un libellé, état antérieur archivé), `decisions_2026-12-14` (révision après audit) | table reproductible au SHA-256 près depuis chaque version |
| Séries statistiques (offres diffusées, demandeurs d'emploi) | conservées, inutilisées | aucune empreinte historique |

Les deux versions du ROME ne se contredisent pas : le classeur et l'archive décrivent la même version 62 (1 923 fiches,
14 330 appellations) ; le chargement de l'archive vérifie ces effectifs et les libellés de fiche contre le classeur.

### Exploitation du référentiel ROME

| Information (archive v62) | Volume | Collection `rome_fiches` | API | Streamlit | Power BI |
| --- | ---: | --- | --- | --- | --- |
| Fiches : code, libellé, domaine professionnel | 1 923 | oui | oui (`/api/metiers-rome/{code}`) | libellé seulement | code et libellé (`MetierROME`, offres) |
| Appellations | 14 330 | libellés par fiche (doublons de libellé fusionnés : 14 325) | oui (`/api/metiers-rome/{code}/appellations`, recherche `/api/metiers-rome?q=`) | non | non |
| Définition, accès au métier | 1 923 | oui | oui | non | non |
| Savoir-faire (dont cœur de métier), savoirs, savoir-être | 60 517 / 40 715 / 6 343 rattachements | oui | oui | non | non |
| Contextes de travail | 17 335 rattachements | oui | oui | non | non |
| Mobilités professionnelles | 18 601 | oui | oui | non | non |
| Emploi réglementé, emploi cadre, code OGR de fiche | 1 923 | oui | non | non | non |
| Arborescences (compétences, centres d'intérêt, secteurs, NAF, thématiques), RIASEC, liens vers d'autres référentiels | — | non | non | non | non |

Le contenu des fiches est une description générale du métier : il n'est jamais présenté comme une exigence de
l'employeur, et il est consultable par code de fiche sans qu'aucune offre ne porte ce code.

## Données synthétiques de test

`data/sample/offres_sample.csv` et `data/sample/site_partenaire_demo.csv` sont générés par
`data/sample/generer_echantillon.py` (voir `data/sample/README.md`). Ils ne proviennent d'aucune source externe
et ne servent à aucun résultat d'analyse.

## Sources étudiées et sources du corpus final

Cinq fournisseurs d'offres ont été étudiés ; trois alimentent le corpus MongoDB final (`offres`, 340 311 offres).
Aucune donnée n'a été modifiée pour rapprocher ces deux périmètres.

| Source étudiée | Dans le corpus final | Offres | Rôle réel dans le projet |
| --- | --- | ---: | --- |
| Choisir le Service Public (fichier data.gouv.fr) | oui | 327 400 | offres de la fonction publique |
| La Bonne Alternance (export) | oui | 12 767 | offres d'alternance, code ROME natif |
| Région Île-de-France (fichier open data) | oui | 144 | offres régionales |
| France Travail | non, pour les offres | 0 | l'API Offres d'emploi v2 n'est pas ouverte à l'application (`invalid_scope`) ; France Travail fournit en revanche les référentiels (ROME v62, BMO 2026) et les prédictions ROMEO utilisées pour l'enrichissement ROME |
| Adzuna | non | 0 | accès vérifié par un seul appel ; aucune collecte (quota limité, conditions d'affichage à respecter) |

Formulation à retenir : « cinq sources étudiées, trois sources d'offres dans le corpus final, France Travail utilisée
pour ses référentiels ».

## API

| API | Producteur | État |
| --- | --- | --- |
| Offres d'emploi v2 | France Travail | Accès non ouvert à l'application (`invalid_scope`) |
| ROME 4.0 Métiers | France Travail | Accès vérifié par un appel (`src/test_apis.py`) |
| ROMEO v2 (`/predictionMetiers`) | France Travail | 52 appels de prédiction, tous réussis : 10 pour un pilote sur 200 offres La Bonne Alternance (code natif connu : 42,5 % de concordance au premier rang, 58 % dans les cinq premiers), 42 pour les 823 libellés à rattacher. Seuls des libellés métier ou des intitulés ont été envoyés (aucune description, aucune donnée personnelle). Réponses conservées localement ; elles servent de propositions, validées une à une. Le pipeline n'appelle pas ROMEO |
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
