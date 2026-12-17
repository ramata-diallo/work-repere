# Changelog — WORKREPÈRE

Toutes les évolutions notables du projet sont consignées dans ce fichier.

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ;
numérotation selon le [versionnage sémantique](https://semver.org/lang/fr/) :
`MAJEUR.MINEUR.CORRECTIF`.

Catégories : **Ajouté** (nouvelle fonctionnalité), **Modifié** (changement d'une fonctionnalité existante),
**Corrigé** (correction d'anomalie), **Supprimé**.

Les effectifs cités dans une version publiée (nombre de tests, volumes) décrivent l'état à cette version.
La section « Non publié » décrit l'état actuel.

---

## [Non publié]

### Ajouté
- Matching V7 expérimental (`src/v7/`, `construire_index_v7.py`, `docs/matching_v7.md`) :
  - référentiel canonique de 35 239 notions (22 compétences historiques, 51 règles du lexique, savoirs et compétences ROME v62) ;
  - extraction à base de règles commune aux offres et aux CV (alias, contexte, modalités exigée, souhaitée, facultative, non exigée) ;
  - index Parquet dérivé et reproductible avec manifeste ;
  - routes `/api/matching/v7`, `/api/profil/cv/v7`, `/api/v7/competences`, `/api/v7/etat` ;
  - choix du moteur sur la page de matching : moteur enrichi V7.3.1 par défaut, moteur standard V6 (historique) disponible ;
  - interface du moteur enrichi : compétences par secteur (10 regroupements, 185 compétences proposées, secteurs peu représentés signalés), recherche dans les 29 244 compétences détectables, savoir-être, profils et CV fictifs de démonstration (`/api/v7/catalogue-competences`, `/api/v7/profils-demo`, `/api/v7/cv-demo`) ;
  - compétences citées par l'annonce et absentes du profil (`competences_offre_non_declarees`), par modalité, avec compteur concordant avec l'API et indices nominaux séparés, sans effet sur le score ;
  - page d'accueil : photographies en WebP local (licence Unsplash, photographie d'équipe du hero fournie par l'autrice ; crédits dans `site/static/photos/CREDITS.md`), bandeau de chiffres clés alimenté par l'API (annonces du corpus distinctes des annonces actives).
- Espace candidat de démonstration (site) : tableau de bord personnalisé, Mon profil (4 profils fictifs tirés des CV
  fictifs, modifiables), Mon CV (consultation et analyse par l'extraction V7), Mes favoris, Mes candidatures (suivi
  simulé, cinq statuts), Paramètres et aide (fonctionnement, limites, réinitialisation) ; stockage local du navigateur
  pour ces seules données fictives ; matching repris du profil, sélecteur de secteur en liste déroulante ; mention de
  disponibilité à confirmer près des boutons de candidature ; rubriques « Bientôt » de l'espace candidat retirées.
- Évaluation : quatre CV fictifs avec vérités de référence figées, dont un test inédit ; comparaison des moteurs sur 13 profils ; grille d'annotation anonymisée ; analyse de sensibilité du score ; échantillons de contrôle à graine fixe (`docs/preuves_v7/`).
- Diagnostic de mise en page du rapport Power BI en lecture seule et procédure de finitions (`docs/powerbi_diagnostic_mise_en_page.md`, `docs/powerbi_procedure_finitions.md`).
- Mise en page du rapport Power BI par script reproductible et idempotent (`powerbi/mise_en_page.py`, option `--verifier`) : grille commune, en-tête par page, thème WORKREPÈRE, titres et sous-titres de méthode, libellés et largeurs de colonnes, filtres « non vide » sur deux visuels ; modèle sémantique inchangé ; test dédié (`tests/test_powerbi_mise_en_page.py`).
- Site web (`site/`, HTML, CSS et JavaScript sans construction) branché sur l'API en lecture seule, et script `lancer_site.ps1` (vérification des ports et de MongoDB, contrôle de disponibilité, arrêt des seuls processus lancés).
- API, routes en lecture seule pour le site : catalogue paginé des 1 923 fiches ROME avec recherche par code, intitulé ou appellation (`/api/metiers-rome`), domaines, appellations d'une fiche, couverture ROME (natif, déduit, global), agrégats par département, par mois complet, par métier (trois nomenclatures séparées) et qualité des champs par source ; tests dédiés (`tests/test_api_extensions.py`) et contrôle de concordance avec les indicateurs validés (`notebooks/controle_api_extensions.py`).
- Polices Inter et Manrope servies localement (licence SIL OFL) et carte des 18 régions à partir des contours administratifs officiels (`notebooks/generer_carte_regions.py`).
- Lecture locale d'un CV (PDF texte, DOCX, TXT) et propositions de profil à valider (`POST /api/profil/cv`, `src/cv.py`), sans bibliothèque ni service externe, ni conservation ; bloc « Partir de mon CV » dans la page de matching ; CV fictif et corrigé dans `docs/demo/`.
- Lexique multisectoriel expérimental de 73 notions (`src/lexique_metiers.py`), utilisé seulement pour proposer des compétences ; laboratoire de comparaison des variantes de classement (`notebooks/matching_lab/`).
- Lanceur local en double-clic (`WORKREPERE.bat`, `lanceur_local.py`) ; `lancer_site.ps1` l'appelle.
- Document de preuves et de démonstrations (`docs/preuves_soutenance.md`) ; inventaire des sources étudiées et des sources du corpus final.
- Filtres Streamlit par source, région, département, versant, compétence et statut à la date du fichier.
- Script `lancer_demo.ps1` : tests, pipeline de démonstration et interface en une seule commande.
- Variables `FT_CLIENT_ID`, `FT_CLIENT_SECRET`, `LBA_API_KEY`, `ADZUNA_APP_ID` et `ADZUNA_APP_KEY` dans `.env.example`.
- Dépendance `requests` dans `requirements.txt`.
- Adaptateurs par source (`src/adaptateurs.py`), appliqués avant le renommage des colonnes ; premier adaptateur pour les offres de la Région Île-de-France.
- Signalement des offres datées dans le futur lors du nettoyage.
- Règle de contrat « stagiaire » → Stage.
- Tests de l'adaptateur Région Île-de-France, de la lecture des dates, des villes, des doublons entre sources, de la complétude collectée et déduite, des signalements d'encodage et de dates, des rapports d'exploration et de nettoyage, de la lecture unique des fichiers, de la source Choisir le Service Public, de la lecture par morceaux, du chargement par lots, des requêtes paginées de l'interface, de la source La Bonne Alternance et du script de collecte (sans réseau), du décodage des entités HTML, de la qualification des dates, du contrôle de concordance, du filtre de chemin Power BI, du moteur de recommandation, de l'API et des noms, références et règles du projet Power BI (partition des statuts, parts, couverture de la table de contrôle), de l'enrichissement ROME (table de correspondances, codes natifs préservés, API, tableau de bord, couverture sans double compte, règle de révision, retrait ciblé) ; refus du filtre de chemin en cas de forme non reconnue : la suite compte 256 tests.
- Banc de mesure navigateur de l'interface versionné dans `notebooks/banc_streamlit_chrome.py`, avec ses dépendances propres (`notebooks/requirements-audit.txt`).
- Source La Bonne Alternance : lecture en flux de l'export JSON (`src/la_bonne_alternance.py`), offres seules (recruteurs potentiels conservés dans le fichier brut, objets ambigus tracés), champs `sous_source`, `id_partenaire`, `contrat_detail`, `statut_offre`, `code_rome`, `niveau_diplome`, `url_offre`, `nb_coordonnees_masquees` ; statut à la date du fichier calculé sur `lastUpdate` du manifeste.
- Découverte des exports collectés par API dans un sous-dossier daté avec manifeste, et contrôle de leur empreinte SHA-256.
- Script de collecte `src/collecte_la_bonne_alternance.py` : un appel, téléchargement en flux, seuil d'espace disque, manifeste, sans nouvel essai automatique.
- Libellé métier ROME (`metier_rome`) par correspondance exacte avec l'arborescence principale du ROME (`WR_ROME_FILE`), contrôlée contre sa feuille « Définition » ; KPI `offres_par_metier_rome` et `couverture_metier_rome_par_source`, séparés des métiers fournis par les sources.
- Annonces similaires de La Bonne Alternance conservées et tracées (`groupe_similaire`, `similarite_description`, `similarite_partenaires`).
- Masquage des courriels et téléphones dans les descriptions La Bonne Alternance, avant l'extraction des compétences.
- Champs sans objet par source (`CHAMPS_NON_APPLICABLES`) exclus du dénominateur de la complétude ; colonnes `nb_offres_indisponibles`, `nb_offres_non_applicables`, `nb_offres_applicables`.
- Interface : filtre et graphique « Métier ROME », lien « Voir l'annonce » vers l'annonce d'origine, partenaire d'origine dans la liste.
- Contrôle de l'espace disque libre avant l'écriture des exports (`WR_ESPACE_LIBRE_MIN`, 5 Go par défaut).
- Scripts `notebooks/profil_la_bonne_alternance.py` et `notebooks/controle_exactitude_la_bonne_alternance.py`.
- Script `src/test_apis.py` : vérification en lecture seule des accès aux API France Travail (jeton OAuth2 et ROME 4.0 Métiers), La Bonne Alternance et Adzuna, avec un seul appel par service et masquage des clés dans les messages d'erreur.
- Complétude des données : fonction `taux_de_completude`, fichier `kpi/completude.csv`, colonnes `nb_offres_renseignees` et `nb_offres_total` dans les KPI contrat et salaire.
- Interface : chaque indicateur et chaque graphique affiche le nombre d'offres sur lequel il est calculé ; tableau « Complétude des données ».
- Traçabilité des doublons : colonne `doublon_de` (identifiant de l'offre conservée).
- Première source de données réelles chargée dans MongoDB (`work_repere`) : offres de la Région Île-de-France.
- Valeurs déduites distinguées des valeurs collectées : registre `CHAMPS_DEDUITS` (provenance et règle), colonnes `nb_offres_collectees`, `nb_offres_deduites`, `taux_collecte_pct`, `origine` et `regle_deduction` dans `kpi/completude.csv` et dans l'interface.
- Signalement des octets illisibles à la lecture des CSV (`diagnostic_encodage`), distingués des caractères « � » déjà présents dans la source.
- Signalement des dates illisibles devenues vides à la conversion, distinguées des dates absentes dans la source (`diagnostic_dates`).
- Rapport d'exploration : sources lues, doublons comptés par les règles réellement appliquées, dates absentes et illisibles.
- Source Choisir le Service Public (DGAFP) : adaptateur `choisir_service_public`, lecture par morceaux (`LECTURE_PAR_MORCEAUX`), champs `metier`, `statut_emploi`, `versant`, `categorie`, `teletravail`, `date_fin_publication` et `offre_active_au_fichier` (valeur déduite de la date d'extraction lue dans le nom du fichier).
- Dossier `notebooks/` : scripts de profilage, de contrôle d'exactitude et de comparaison avant / après, avec la référence de la démonstration ; copie anonymisée de la sortie de référence (`anonymiser_sortie.py`).
- `pytest.ini` : les tests sont collectés uniquement dans `tests/`, pour qu'aucun script de vérification des API ne soit exécuté par les tests.
- `.gitignore` : exclusion de toutes les variantes de `.env` (sauf `.env.example`), des documents de cadrage internes et des preuves contenant des informations personnelles.
- Qualification des dates de publication par rapport à la date de collecte du fichier source : `date_reference_collecte`, `qualite_date_publication` (renseignée, absente, postérieure à la collecte) et `periode_incomplete` (mois de la collecte ou postérieur), comptés dans le rapport de nettoyage. Les dates de la source ne sont pas modifiées.
- Projet Power BI au format PBIP (modèle en TMDL) : table de faits, dimensions, table de liaison offre–compétence, relations, mesures documentées (numérateur, dénominateur), table `Controle` et pages du rapport.
- `powerbi/neutraliser_chemin.py` et `.gitattributes` : le chemin local du paramètre Power Query `DossierDonnees` est remplacé par une valeur d'exemple à l'indexation.
- `powerbi/installer_filtre_git.py` (filtre inscrit dans la configuration Git locale, interpréteur désigné par son chemin complet) et `powerbi/verifier_chemin_indexe.py` (contrôle du contenu réellement indexé, dans un index temporaire).
- Convention documentée pour le libellé métier source « Non renseigné » (16 offres CSP, compté comme un libellé métier).
- `notebooks/sauvegarder_etat.py` : sauvegarde vérifiée des exports et de la collection MongoDB (empreintes, dbHash, procédure de restauration) avant une opération qui modifie les données.
- `notebooks/exporter_controle_powerbi.ps1` : export en lecture seule de la table `Controle` du modèle Power BI ouvert.
- `.gitignore` : fichiers Power BI contenant des données ou des réglages locaux, sauvegardes, journaux et fichiers temporaires.
- Moteur de recommandation explicable (`src/matching.py`, `docs/matching.md`) : score pondéré (métier, compétences, localisation, contrat), couverture des critères évaluables, score ajusté, filtres éliminatoires, offres expirées exclues, présélection MongoDB bornée et explication de chaque résultat.
- API FastAPI en lecture seule (`api/`, `lancer_api.ps1`, `docs/api.md`) : recherche paginée (50 résultats au plus), fiche d'offre, indicateurs, référentiels et recommandation Top 5 ; paramètres en liste blanche, profils non enregistrés, erreurs sans détail technique, écoute sur 127.0.0.1.
- Index MongoDB `(region, date_publication, id_offre)` et `(competences, date_publication, id_offre)` pour la recherche filtrée.
- Catalogue des indicateurs (`docs/indicateurs.md`) et registre des anomalies de données (`docs/registre_anomalies.md`).
- Scripts de mesure `notebooks/mesurer_matching.py` et `notebooks/mesurer_api.py`.
- Dépendances `fastapi`, `uvicorn` et `httpx` dans `requirements.txt`.
- Référentiel ROME 4.0 version 62 (archive CSV officielle de France Travail, Licence Ouverte) lu par `src/rome_referentiel.py` : 1 923 fiches, 14 330 appellations, compétences et contextes de travail ; empreintes SHA-256 des fichiers dans un manifeste.
- Enrichissement ROME des sources sans code natif (`src/enrichissement_rome.py`) : table de correspondances figée et versionnée (`referentiels/correspondances_rome.csv`, 823 libellés distincts dont 35 validés, couvrant 16 834 offres), décidée par libellé et non par offre, versionnée par jeu de décisions daté ; champs déduits séparés (`code_rome_enrichi`, `metier_rome_enrichi`, `appellation_rome_enrichie`, `code_ogr_appellation_enrichie`, `methode_rome_enrichi`, `confiance_rome_enrichi`, `id_correspondance_rome`), inscrits dans `CHAMPS_DEDUITS` ; aucun code natif complété ni remplacé.
- Fiches ROME (`rome_fiches.parquet`, collection `rome_fiches`) : savoir-faire, savoirs et savoir-être associés au métier par le référentiel, distincts des compétences citées dans l'offre.
- Client ROMEO v2 (`src/romeo.py`) utilisé seulement pour préparer la table : ses propositions sont validées une à une ; le pipeline ne l'appelle jamais.
- Indicateurs `couverture_rome_par_source` (natif, déduit, global, sans double compte), `rome_enrichi_par_methode`, `correspondances_rome_par_statut`, `offres_par_metier_rome_enrichi` et `couverture_competences_par_source`.
- API : paramètre `code_rome` de `/api/offres` (code natif ou déduit) et route `GET /api/metiers-rome/{code_rome}` (fiche ROME, avec avertissement : compétences du métier, pas exigences de l'employeur) ; champs déduits dans la fiche d'offre ; résumé d'offre inchangé.
- Interface : filtre, colonne et graphique « Métier ROME déduit », séparés du métier ROME natif.
- Power BI : colonnes déduites, mesures de couverture ROME (natif, déduit, global, double code), page « Métiers ROME » et 11 familles d'indicateurs de contrôle (générateur `notebooks/rome_powerbi.py`).
- `.gitattributes` : la table `referentiels/correspondances_rome.csv` est conservée sans conversion des fins de ligne, pour que son empreinte reste vérifiable après un clone.
- Scripts `notebooks/rome_table_correspondances.py` (construction et contrôle de la table), `notebooks/rome_feuille_validation.py` et `notebooks/rome_non_regression.py` (comparaison par identifiant de toutes les colonnes historiques et des indicateurs historiques).
- Documentation : feuille de route de l'API pour le site (filtres par métier source, versant et catégorie ; recherche de métiers par appellation ROME) et champs Choisir le Service Public non intégrés, avec leur taux de remplissage (`docs/api.md`, `docs/limites_projet.md`).
- Contrôle d'homogénéité des rattachements : `notebooks/rome_concordance_intitules.py` (part des intitulés réels qui portent le vocabulaire de la fiche, sur toutes les offres d'un libellé) et `notebooks/rome_revision_audit.py` (révision des décisions après relecture indépendante : retrait sur avis, conservation sur confirmation ou à partir de 90 % de concordance) ; `notebooks/rome_retrait_cible.py` (sécurisation : conservation ou retrait des seuls libellés désignés, avec motif, sans nouveau code).
- Validation du projet Power BI hors ligne : `powerbi/valider_tmdl.ps1` (parseur TMDL livré avec Power BI Desktop) et `powerbi/verifier_references.py` (noms TMDL, références DAX et PBIR, littéraux texte) ; générateur des mesures `notebooks/bloc3_tmdl.py`.

### Modifié
- Indicateurs Streamlit calculés par agrégation MongoDB, liste paginée et compétences relues depuis les offres préparées.
- Cache Streamlit indexé sur la version publiée après chargement, avec actualisation manuelle et expiration.
- Lecture des CSV en `utf-8-sig`, qui accepte les fichiers avec ou sans BOM.
- Règle 2 des doublons (`meme_offre_autre_source`) limitée aux offres de sources différentes, avec titre, entreprise, ville et date renseignés et identiques, et descriptions compatibles ; en cas de doute, les deux offres sont conservées.
- Échantillon de démonstration réparti sur deux sources fictives (`offres_sample.csv`, `site_partenaire_demo.csv`) : les 2 doublons volontaires illustrent le dédoublonnage entre sources. Résultats de la démonstration inchangés.
- Part de CDI calculée parmi les offres dont le contrat est connu.
- Le nettoyage n'est exécuté qu'une fois par lancement : l'exploration ne l'appelle plus ; les doublons supprimés par règle sont comptés dans `rapport_nettoyage.md`, écrit par l'étape de nettoyage.
- Un fichier CSV n'est lu qu'une fois sur le disque : le diagnostic d'encodage et pandas utilisent les mêmes octets.
- Brouillon de `docs/sources_donnees.md` (origine, licence et volume des fichiers de données).
- Le champ `categorie_fonction_publique` de la source Région Île-de-France devient `categorie`, commun à toutes les sources.
- Chargement dans MongoDB par lots de 5 000 offres (`ordered=False`).
- Catégories harmonisées en A, A+, B et C avec conservation du libellé source.
- Régions de Choisir le Service Public déduites du référentiel département–région BMO 2026.
- KPI par métier fondés sur `metier`, avec dénominateur et couverture par source. Compétences extraites au nettoyage et persistées avec chaque offre.
- Index unique sur `id_offre` établi avant les écritures MongoDB.
- Remplacements MongoDB par pipeline de mise à jour, avec conservation de `_id` et détection des offres inchangées à la relance.
- Interface : « Métier » devient « Métier (source) » ; le tableau de complétude distingue indisponibles et sans objet.
- Fins de publication lues au format ISO 8601 pour les sources autres que Choisir le Service Public.
- Contrôle de concordance Power BI étendu à l'enrichissement ROME : 51 indicateurs déclarés dans la table de contrôle (49 produits par la référence Python, hors 2 gardes d'écart) ; fichiers KPI ROME comparés.

### Corrigé
- Power BI : six chevauchements de visuels supprimés ; valeurs des cartes affichées en effectifs exacts ; lignes vides (« (Vide) ») retirées du graphique des métiers déduits et du tableau des métiers natifs ; vérificateur de références capable de résoudre les alias de table des filtres de visuel.
- Site : bouton à libellé long et champ de fichier qui élargissaient la page (fiche métier à 768 px, formulaire de matching à 320 et 390 px) ; puces des extraits d'annonce sorties de la carte de recommandation.
- Matching V7 (version 7.3.1) :
  - négations et caractère facultatif pris en compte, y compris pour les règles historiques, avec une portée limitée à la proposition ;
  - quotités « 0,50 ETP » non lues comme une compétence ;
  - formes nominales non lues dans les intitulés de poste ;
  - fiche ROME muette traitée comme une information absente, non comme une incompatibilité ;
  - compétences répétées comptées une fois (score borné à 100).
- Lecture des CV : la réponse ne contient plus de texte libre du CV (preuve réduite au terme reconnu ; formations et expériences comptées). Réinitialisation de la page de matching étendue aux propositions du CV et aux réponses tardives.
- Matching : présélection sur le contrat quand il est le seul critère (21 offres examinées au lieu de 770 pour un CDI), plus de recommandation à score nul, préfixes notés en proportion, région et département contradictoires refusés, collectivités d'outre-mer acceptées, compétences transversales seules insuffisantes sans métier, pluriel et féminin du métier reconnus.
- Page de matching : résultats invalidés à chaque modification des critères, réponses obsolètes ignorées, bouton Effacer complet.
- Site : entrées de navigation non disponibles retirées ; champ « Où ? » de l'accueil élargi (texte tronqué).
- Filtre de neutralisation du chemin Power BI : échec explicite (indexation refusée) si le paramètre `DossierDonnees` a une forme non reconnue ou si un chemin du poste subsiste, au lieu d'un passage silencieux ; plus de dépendance au lanceur `py`.
- Le filtre Métier et les KPI Streamlit utilisent `metier`. Le champ `titre` est recherché en texte littéral.
- Les fins de publication CSP absentes, illisibles et incohérentes sont distinguées. Le statut à la date du fichier utilise la première publication, le début par défaut lorsqu'il est renseigné et la fin par défaut.
- CSP : lignes d'offres fragmentées, identiques sur les champs retenus, retirées et tracées sous `fragment_csp_identique`. Toute référence répétée dont les champs retenus divergent arrête le nettoyage.
- Dates au format ISO (`2026-11-02`) lues avec le jour et le mois inversés, ou perdues : le format ISO est désormais lu en premier.
- Villes : « PARIS 15EME » donnait « Pariseme » ; la mention « Cedex » est retirée ; « Saint-Ouen » et « Saint Ouen » ne sont plus deux villes différentes.
- Un contrat non renseigné reste vide au lieu d'être classé « Autre ».
- Deux offres distinctes d'une même source (références différentes) pouvaient être fusionnées comme doublons.
- Rapport d'exploration écrasé : la démonstration et les données réelles écrivaient le même `docs/exploration.md`. Il est désormais écrit dans le dossier des données traitées (`data/processed/exploration.md`, `data/processed/sample/exploration.md`).
- Indicateur de doublons de l'exploration (titre + entreprise + ville) qui ne correspondait à aucune règle appliquée.
- La Bonne Alternance : entités HTML non décodées dans 125 titres et 10 noms d'employeur (« &amp;amp; » au lieu de « & ») ; décodées une seule fois, identifiants inchangés.
- `run_pipeline.py` s'arrêtait avant la première étape quand sa sortie était redirigée vers un fichier (encodage de la console Windows).
- Power BI : les offres au statut inconnu étaient comptées aussi comme expirées (comparaison `= FALSE ()`, vraie pour une valeur vide en DAX) ; les trois catégories de statut sont désormais exclusives et conservent les sélections des segments.
- Power BI : « Offres expirées » devient « Offres hors période à la date de référence » (la catégorie comprend aussi 37 publications pas encore commencées).
- Power BI : les parts régionales, de contrat et de métier ROME rapportaient toutes les offres aux seules offres où l'information est connue (total de 101,36 % pour les régions) ; numérateur et dénominateur portent désormais sur le même périmètre.
- Power BI : le taux de remplissage de la ville comptait les chaînes vides comme renseignées.
- Validation dans Power BI Desktop : 926 indicateurs de la table de contrôle identiques au Parquet et à MongoDB.
- Table de contrôle Power BI complétée (40 indicateurs, dont 2 gardes d'écart qui n'exportent aucune ligne quand la partition est juste : partition des statuts par source, par segment, par région et par mois, parts régionales, cartes de dates, compétences, taux) et script de concordance étendu en conséquence ; une valeur vide est signalée comme telle.
- Projet Power BI refusé à l'ouverture (TMDL Format Error, InvalidLineType) : les noms de mesure contenant une apostrophe (« Taux d'offres actives », « Taux de remplissage de l'employeur ») n'avaient pas l'apostrophe doublée exigée par TMDL. Le générateur écrit désormais tous les noms par `powerbi/tmdl_noms.py` ; mesures, visuels et calculs inchangés.
- Contrôle de concordance Power BI : un export incomplet était déclaré concordant (indicateurs absents seulement affichés). Il est désormais refusé, ainsi qu'un export mal formé (colonnes, valeurs non entières, doublons, indicateurs inconnus).

### Supprimé
- Script `src/test_connexion_api.py` (vérification de l'API Offres d'emploi de France Travail) : l'accès à cette API n'est pas ouvert à l'application ; les accès utilisés sont vérifiés par `src/test_apis.py`.

---

## [0.8.0] — Fiabilité de l'interface et démonstration réaliste

### Ajouté
- Base MongoDB dédiée à la démonstration (`work_repere_demo`) : en mode `--sample`, les données synthétiques de test ne se mélangent jamais aux données réelles.

### Modifié
- Interface : titre « WORKREPÈRE » ; dates affichées au format JJ/MM/AAAA ; salaires affichés en euros, « — » lorsqu'ils sont absents.
- Données synthétiques de test plus réalistes : dates de publication dans les 90 jours précédant une date de référence fixe ; contrat déterminé avant le salaire (stages et alternances « selon profil »).
- Remplacement de l'option Streamlit obsolète `use_container_width` par `width`.

### Corrigé
- Message « MongoDB est inaccessible » affiché à tort lorsque la base est simplement vide.

---

## [0.7.0] — Ingestion multi-sources et plateforme connectée à MongoDB

### Ajouté
- Lecture de la plateforme dans MongoDB, avec mode dégradé sur le fichier d'offres propres si la base est indisponible.
- Bandeau « Mode démonstration » lorsque l'interface affiche les données synthétiques de test.
- Identifiant d'offre stable (`id_offre`) : `source:identifiant_d_origine`, ou empreinte du contenu à défaut.
- Traçabilité des doublons supprimés dans `doublons_supprimes.csv`, avec la règle appliquée.
- Contrôle du schéma de chaque source à l'entrée du pipeline.
- Documentation des règles de nettoyage (`docs/regles_nettoyage.md`).
- 9 tests automatisés (lecture multi-sources, identifiants, doublons, mode dégradé) : 27 au total.

### Modifié
- Chaque source est lue, renommée, identifiée et contrôlée séparément avant l'assemblage.
- Règles de dédoublonnage : même identifiant, puis même titre, entreprise, ville **et date**.
- L'identifiant fourni par le site d'origine est désormais nommé `id_source`.

### Corrigé
- Assemblage de sources aux noms de colonnes différents : colonnes en double et arrêt du nettoyage.
- Identifiants dépendant de l'ordre des lignes.
- Suppression à tort d'offres distinctes publiées à des dates différentes.

---

## [0.6.0] — Données synthétiques de test reproductibles

### Ajouté
- Script de génération des données synthétiques de test (`data/sample/generer_echantillon.py`), à graine fixe.
- Documentation de l'origine et de l'usage de l'échantillon (`data/sample/README.md`).

### Modifié
- Échantillon régénéré avec des noms d'entreprises fictifs.



---

## [0.5.0] — Maintenance

### Modifié
- Caractère d'espacement invisible remplacé par son code explicite dans le nettoyage des salaires (comportement inchangé).


---

## [0.4.0] — Documentation

### Ajouté
- Vision du projet et trame du projet dans `docs/`.

---

## [0.3.0] — Pilotage

### Ajouté
- Journal de bord du projet (document de pilotage, conservé hors du dépôt depuis la version 0.6.0).

---

## [0.2.0] — Fiabilisation et démonstration

### Ajouté
- Exécution du pipeline complet en une commande (`run_pipeline.py`), avec mode démonstration et reprise à une étape.
- Configuration de la connexion MongoDB par fichier `.env` (modèle `.env.example`).
- Échantillon de démonstration (`data/sample/`).
- Interface Streamlit (`dashboard/app.py`).
- Suite de 18 tests automatisés (pytest).
- Sauvegarde des offres propres au format Parquet, avec repli sur CSV.

### Modifié
- Nettoyage et calcul des indicateurs regroupés en fonctions testables.

### Corrigé
- Nombre d'heures hebdomadaires (« 35 heures ») interprété comme un salaire.
- Doublons non détectés lorsque seules les majuscules différaient.

---

## [0.1.0] — Première version du pipeline

### Ajouté
- Configuration centralisée (`config.py`) : chemins, correspondance des colonnes, catégories de contrats.
- Étapes du pipeline : exploration, nettoyage, chargement MongoDB, calcul de 6 indicateurs.
- Extraction des compétences par dictionnaire et expressions régulières.

### Corrigé
- Expression « tableau de bord » détectée comme le logiciel Tableau.
- Salaire annuel converti à tort en salaire horaire.
- Règle de détection de l'intérim trop large.
- Sigles (RH, BI) mis en minuscules dans les intitulés de poste.
