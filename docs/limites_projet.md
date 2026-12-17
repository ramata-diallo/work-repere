# Limites connues et état de validation — WORKREPÈRE

Ce document distingue ce qui a été **exécuté et vérifié** de ce qui reste **à valider**.
Il est mis à jour à chaque version (voir `CHANGELOG.md`).

## État de validation

| Élément | État |
| --- | --- |
| Tests automatisés | Résultat historique du 27/11/2026 : 122 tests réussis sous Windows avec Python 3.14. 392 tests réussis sur le poste de développement (17/12/2026). 391 tests réussis et un test ignoré dans l'environnement isolé de l'audit indépendant, en raison de l'indisponibilité du parseur Microsoft TMDL. |
| Rapports d'exploration séparés (démonstration / réel) | Vérifié : `data/processed/sample/exploration.md` et `data/processed/exploration.md` régénérés sans s'écraser |
| Nettoyage exécuté une seule fois par lancement | Vérifié : l'exploration n'appelle plus le nettoyage (test) ; offres propres, doublons et KPI identiques à ceux d'avant la modification (démonstration et réel) |
| Signalement des octets illisibles et des dates illisibles | Vérifié par tests ; sur les fichiers actuels : 0 octet illisible, 0 date illisible |
| Pipeline sur les données synthétiques de test | Vérifié : 42 lignes (2 sources) → 40 offres → 6 indicateurs + complétude |
| Démonstration complète (`lancer_demo.ps1`) avec l'interface paginée | Vérifiée le 27/11/2026 : 74 tests, pipeline de démonstration (8 fichiers d'indicateurs exportés), interface sur `work_repere_demo` (40 offres, recherche d'intitulé, aucune erreur affichée). Empreintes de la base `work_repere` et des exports réels identiques avant et après. Les données synthétiques n'ont pas de métier : le KPI « Métiers distincts » et le graphique par métier sont vides en démonstration. |
| Sauvegarde Parquet | Vérifiée |
| Chargement dans MongoDB (base de démonstration `work_repere_demo`) | Vérifié : 40 offres ; relance sans doublon |
| Données réelles sourcées : Région Île-de-France | Vérifié : 144 lignes → 144 offres, chargées dans `work_repere` ; relance sans doublon |
| Relance MongoDB sur le corpus complet | Vérifiée sur MongoDB local 8.2.3 en collection d'audit : 327 544 insertions au premier passage, puis 0 insertion et 0 modification. Empreinte de la collection identique. |
| Interface Streamlit historique, avant optimisation | Un premier relevé, fait avec un protocole différent, indiquait 30,5 s au premier affichage des indicateurs sur 327 544 offres, puis 4,4 s. Il signalait une erreur du filtre Métier, alimenté par 251 626 intitulés. |
| Interface Streamlit paginée | Vérifiée dans Chrome sur les données réelles et synthétiques. Sur les données réelles, la recherche d'intitulé, le filtre Métier, sa combinaison avec Source, les résultats vides, la réinitialisation et la navigation entre pages ont été exercés. |
| Interface Streamlit en mode dégradé (lecture du fichier) | Vérifiée |
| Accès aux API France Travail (ROME 4.0), La Bonne Alternance, Adzuna | Vérifiés par un appel unique (`src/test_apis.py`) ; collecte à écrire |
| La Bonne Alternance (export du 26/11/2026) | Intégrée dans la base principale `work_repere` après vérification en environnement isolé : 395 006 objets → 12 767 offres (382 239 recruteurs potentiels non chargés, 0 objet ambigu) ; 340 311 offres au total, identifiants uniques ; base principale identique document par document à l'environnement isolé validé et exports identiques ; contrôle indépendant brut / propres / MongoDB sans écart sur les champs collectés ; idempotence vérifiée (0 insertion, 0 modification, même empreinte) ; sources précédentes inchangées (327 544 offres, aucune valeur différente) ; démonstration intacte. Sauvegarde préalable de la collection et des exports, vérifiée par effectif et empreinte. |
| Choisir le Service Public (fichier de 145 Mo) | Vérifié sur 330 820 lignes → 327 400 offres. Ont été comptées 3 420 lignes d'offres fragmentées, identiques sur les champs retenus, retirées et tracées. |
| Enrichissement ROME | Intégré dans la base principale `work_repere` et les exports, révisé le 14/12/2026 après une relecture indépendante, puis sécurisé le 15/12/2026 après une contre-vérification : 16 834 offres reçoivent un code ROME déduit (CSP 16 828, Région IDF 6), contre 41 772 après la révision et 123 068 au départ ; les 12 767 codes natifs de La Bonne Alternance sont inchangés ; 0 offre avec les deux codes. Contrôles de la révision : essai isolé, toutes les colonnes historiques identiques par identifiant (export et MongoDB, `_id` compris), seules les offres des libellés retirés ou abaissés modifiées, moteur de recommandation identique, relance sans effet. Sauvegardes de l'état d'avant ROME et de l'état avant révision, vérifiées par empreinte ; procédure de restauration documentée. |
| Tableau de bord Power BI | Projet PBIP/TMDL validé le 08/12/2026 : parseur Microsoft, ouverture et actualisation dans Power BI Desktop, concordance de 926 indicateurs avec le Parquet et MongoDB (0 écart), contre-vérification indépendante. Vérification visuelle et fonctionnelle le 09/12/2026 : 5 pages accessibles, cartes de dates affichées, filtres combinés opérationnels. Finitions de présentation appliquées par script (`powerbi/mise_en_page.py`) et vérifiées à l'écran sur les 6 pages : 0 chevauchement, titres et sous-titres de méthode, thème WORKREPÈRE ; restent facultatifs l'axe de la courbe mensuelle (défilement), le segment « Statut » tronqué et le texte de remplacement des visuels (`docs/powerbi_procedure_finitions.md`). Les compétences du rapport viennent du dictionnaire historique de 22 compétences, pas du moteur V7. Accessibilité améliorée, sans conformité complète revendiquée. |

## Limites connues

### Site web

- Le site est une démonstration locale : pas d'authentification, pas de comptes, pas de candidatures réelles ; l'espace
  employeur affiche des données fictives étiquetées.
- Espace candidat de démonstration : les 4 profils sont des personnes fictives (CV de `docs/demo/v7`) ; profil,
  favoris et candidatures simulées sont conservés dans le stockage local du navigateur (perdus si l'utilisateur vide ses
  données de navigation ; non partagés entre navigateurs). Un favori garde les informations de l'offre au moment de
  l'ajout. Les compétences d'un profil viennent de l'extraction V7 du CV : propositions, avec les limites de rappel
  décrites plus bas (CV02 : métier non reconnu par l'extraction, le métier du profil est celui écrit sur le CV). Le
  moteur V7 doit être prêt pour la première analyse d'un profil.
- Le statut d'une offre est observé à la date de référence de chaque source : « Active à la date source » ne signifie
  pas disponible aujourd'hui. « Hors période » regroupe les publications terminées et les 37 publications non encore
  commencées à cette date.
- Couverture du contrat : 11,3 % des offres ; la répartition des contrats est calculée parmi les offres au contrat connu
  seulement, jamais sur tout le corpus.
- La carte ne montre pas les offres sans région (4 555), dont 486 offres de collectivités d'outre-mer, qui ne sont pas
  des régions. Les cartouches d'outre-mer sont à des échelles différentes de la métropole.
- Les départements sont affichés par code : aucun référentiel local ne fournit leurs noms.
- Les captures de recette et la comparaison aux maquettes ne valent pas audit d'accessibilité : aucune conformité
  RGAA ou WCAG n'est déclarée.
- Lecture du CV : PDF texte à polices standard, DOCX et TXT seulement ; un PDF scanné, protégé ou à polices composites
  (fréquent pour les CV exportés par certains traitements de texte) est refusé et la saisie manuelle est proposée. Le
  métier n'est proposé que s'il correspond exactement à une appellation ROME. Formation et expérience sont affichées
  pour contrôle mais ne sont pas des critères du moteur. Évaluation : un seul CV fictif (12 compétences sur 12) et des
  cas de robustesse synthétiques ; aucune mesure sur de vrais CV.
- Matching : les compétences comparées restent les 22 du dictionnaire des annonces ; le lexique de 73 notions n'est
  pas utilisé dans le score (il faudrait recalculer les compétences des offres). Aucune vérité terrain : la comparaison
  des variantes repose sur un repère lexical automatique, pas sur une Precision@5.

### Mesures de performance

- Sur les mêmes fichiers bruts et avec Python 3.14 sous Windows, un passage de
  `run_pipeline.py --skip-load` a pris 125,2 s avant les corrections et 109,0 s après.
  Ces temps muraux sont issus d'un seul passage par version, avec un cache et une
  charge du poste susceptibles de varier.
- Les essais de chargement MongoDB avant et après la correction ont partiellement
  tourné en parallèle sur le même serveur local. La contention CPU, disque et cache
  empêche d'attribuer l'écart de durée au changement de code. Le test d'idempotence
  repose sur les compteurs d'écriture et l'empreinte de la collection d'audit.

Sur la même collection locale de 327 544 offres, Chrome headless a donné les
mesures suivantes. Les passages à chaud réutilisent le serveur Streamlit.

| Mesure | Avant | Après |
| --- | ---: | ---: |
| Serveur joignable | 5,59 s | 2,26 s |
| À froid, premiers KPI / affichage complet | 52,72 s / 52,97 s | 22,38 s / 22,80 s |
| À chaud, premiers KPI / affichage complet | 5,17 s / 20,06 s | 1,67 s / 1,84 s |
| RSS maximal observé du processus Streamlit sur le parcours | 2 171,8 Mio | 224,7 Mio |
| Recherche `cuisinier` | 5,12 s | 1,08 s |
| Passage de la première à la deuxième page après recherche | Pagination absente | 0,32 s |

Chaque version a un seul relevé comparé. Le RSS échantillonné concerne le
serveur Streamlit. Les caches système et MongoDB et la charge du poste peuvent
varier. La recherche ancienne couvrait aussi les descriptions, ce qui explique
la différence de périmètre pour ce test d'interaction. Les écarts observés
caractérisent le poste de validation. Leur reproductibilité reste à établir.
Les essais Chrome ont été documentés par les sorties d'exécution et les journaux
locaux, sans capture d'écran ni vidéo.
Les durées et la mémoire ont été affichées dans le terminal par le banc de mesure et ne sont pas
enregistrées dans un fichier ; les journaux du serveur conservés ne les contiennent pas. Le banc est
versionné dans `notebooks/banc_streamlit_chrome.py` (voir `notebooks/README.md`).
Le relevé historique de l'interface (30,5 s puis 4,4 s) et le comparatif ci-dessus reposent sur des protocoles
différents et ne doivent pas être comparés entre eux.

### Données
- Les données synthétiques de test servent uniquement à vérifier le fonctionnement de l'outil ; elles ne décrivent pas le marché de l'emploi.
- La source Région Île-de-France compte 144 offres d'un seul employeur, surtout des postes techniques en lycée : elle ne représente pas le marché de l'emploi.
- Région Île-de-France : aucun salaire, contrat renseigné pour 3,5 % des offres, ville pour 61,8 %, aucune URL d'annonce ; 7 offres ont une date de mise en ligne postérieure au jour du traitement (signalées, conservées).
- Région Île-de-France : la référence d'offre contient parfois un commentaire saisi à la main (ex. « 26-15712, création de poste, fin DSP. ») ; les références restent uniques.
- Choisir le Service Public : 16 offres portent le libellé métier littéral « Non renseigné », conservé et compté comme un libellé métier source (convention dans `docs/indicateurs.md`).
- Le fichier CSP est un instantané historique. Sur 327 400 offres, 32 700 ont un intervalle de publication qui couvre la date du fichier et 17 241 ont un statut indisponible. Le fichier ne fournit ni salaire, ni URL d'annonce, ni code ROME. Il contient 60 caractères « � » à la lecture, déjà présents dans la source.
- La région est déduite pour 322 894 des 327 400 offres CSP. Les offres sans code extrait ou sans correspondance conservent une région vide : aucune région n'est attribuée par défaut ni par approximation.
  Répartition des 4 506 offres sans région, comptée par offre dans `work_repere.offres` le 27/11/2026 :

  | Cause | Offres |
  | --- | ---: |
  | Aucun code département extrait de la localisation fournie par la source | 4 020 |
  | Code extrait absent du référentiel BMO 2026 : 978 (125), 987 (120), 977 (98), 988 (93), 975 (28), 986 (22) | 486 |

  Le référentiel BMO 2026 couvre 101 codes de département. Les six codes ci-dessus n'y figurent pas ;
  dans le Code officiel géographique (COG), ils correspondent à des collectivités d'outre-mer.
  Le rattachement de ces codes et l'étude du COG sont prévus avec le chantier des référentiels.
  La cause de l'absence de code pour les 4 020 offres n'a pas encore été étudiée offre par offre.

- La Bonne Alternance ne couvre que l'alternance (apprentissage et professionnalisation) : elle ne représente pas
  l'ensemble du marché de l'emploi. L'export est un instantané quotidien (`lastUpdate`) ; le statut à la date du
  fichier n'est pas un statut en temps réel.
- La Bonne Alternance : 97 % des objets de l'export sont des recruteurs potentiels, sans offre publiée ; ils restent
  dans le fichier brut. L'export du 26/11/2026 ne contient que des offres au statut « Active ».
- La Bonne Alternance : aucun salaire ni date de modification ; création absente pour 54 offres (une sous-source).
- Dates de publication et courbes temporelles : les dates de la source ne sont jamais modifiées. Chaque offre porte
  la date de collecte de son fichier (`date_reference_collecte` : CSP 22/11/2026, Région Île-de-France 24/11/2026,
  La Bonne Alternance 27/11/2026) et une qualité de date : 340 250 renseignées, 54 absentes (La Bonne Alternance),
  7 postérieures à la collecte (Région Île-de-France, du 01/12 au 11/12/2026). Règles d'affichage : une courbe
  mensuelle n'utilise que les mois complets (`periode_incomplete` faux) et les dates renseignées ; les offres
  exclues (25 328 des mois incomplets, 7 datées après la collecte, 54 sans date) sont affichées à côté, jamais
  supprimées. Novembre 2026 est incomplet pour les trois sources.
- Le signalement « offres datées dans le futur » du rapport de nettoyage compare à la date du jour : son résultat
  change avec la date d'exécution (7 le 27/11/2026, 5 le 08/12/2026). La qualité de date par rapport à la collecte,
  stable, est celle utilisée par les indicateurs.
  Pour les offres « déléguées » (`is_delegated`), l'adresse peut être celle de l'organisme de formation. Les codes
  postaux 20xxx ne permettent pas de distinguer la Corse-du-Sud de la Haute-Corse.
- Annonces similaires : une même annonce peut être publiée plusieurs fois avec des identifiants et des liens
  différents (surtout chez un partenaire). Elles sont conservées et tracées, faute de preuve de doublon : les
  volumes d'offres peuvent donc compter plusieurs fois un même poste.
- Le masquage des coordonnées repose sur des expressions régulières : un numéro écrit autrement (lettres,
  séparateurs inhabituels, format étranger) peut échapper au masquage ; une suite de chiffres au format d'un
  téléphone peut être masquée à tort.
- Le libellé ROME vient de l'arborescence d'octobre 2026 ; un code d'une autre version du ROME resterait sans
  libellé. Le référentiel est publié sous Licence Ouverte (France Travail, data.gouv.fr).

### Traitement
- Les CSV sont lus avec `encoding_errors="replace"` : un octet illisible est remplacé par « � ». Il est désormais compté et signalé (`diagnostic_encodage`), mais pas corrigé. Un texte mal encodé en amont par la source (par exemple « Ã© » à la place de « é ») reste lisible en UTF-8 et n'est pas détecté.
- Le diagnostic d'encodage ne porte que sur les fichiers CSV (le format JSON n'utilise pas `encoding_errors`). Il analyse les octets du fichier ligne par ligne, en plus de la lecture par pandas (le fichier n'est lu qu'une fois sur le disque).
- Chaque étape du pipeline est un processus séparé : les étapes d'exploration et de nettoyage lisent donc chacune les fichiers bruts.
- Les dates de fin CSP sont signalées dans le rapport de nettoyage. Sur les lignes source, 17 100 sont absentes, 223 illisibles et 694 précèdent la première publication ou le début par défaut.
- Les KPI exportés et Streamlit utilisent `metier` (743 valeurs, 327 398 offres renseignées sur 327 400 pour CSP et 0 sur 144 pour Région Île-de-France).
- La lecture des dates françaises passe, si pandas ne reconnaît pas le format, par une analyse valeur par valeur (avertissement « Could not infer format ») : le résultat peut varier selon l'écriture de chaque date.
- La région de la source Région Île-de-France est une valeur déduite (registre `CHAMPS_DEDUITS`) : elle s'applique à toute la source, sans relire l'employeur offre par offre. La complétude la compte à part (taux collecté : 0 %).
- Aucun référentiel officiel (COG) n'est encore utilisé pour vérifier les villes. Le ROME sert au rattachement des métiers (voir « Enrichissement ROME »).
- Les tests automatisés de l'adaptateur Région Île-de-France utilisent des offres au format réel, mais aux valeurs inventées ; la vérification sur le fichier réel est faite par exécution et contrôle (`notebooks/audit_region_idf.py`).
- Une même offre republiée par une autre source avec une description reformulée est conservée deux fois : la règle de doublon privilégie la prudence (voir `docs/regles_nettoyage.md`).
- L'extraction des compétences repose sur une liste fermée : une compétence absente du dictionnaire n'est pas détectée.
- La suppression des mentions de genre dans les titres (`clean_titre`) ne traite que « H/F » et « F/H » : des
  variantes comme « (H/F/D) » ou « (H/F/X) » laissent un résidu (« /D) »). Une détection approximative en trouve
  218 titres CSP et 20 titres La Bonne Alternance (27/11/2026). Corriger la règle modifierait des titres CSP déjà
  validés : correction à valider séparément.

### Enrichissement ROME
- La table de correspondances est décidée par libellé distinct, pas par offre : toutes les offres d'un libellé validé
  reçoivent le même code. Le champ métier de CSP est choisi par l'employeur ; un même libellé réunit parfois des postes
  de niveaux ou de domaines différents. La première validation (12/12/2026) comparait le libellé à la fiche, sans
  mesurer l'homogénéité des offres : une relecture indépendante, puis une mesure sur toutes les offres, ont conduit à
  retirer 146 des 206 rattachements validés (84 468 offres) le 14/12, puis 25 autres (24 938 offres) le 15/12 après une
  contre-vérification et une analyse métier des libellés gardés au seul seuil de 90 % de concordance lexicale. Ce seuil
  ne borne pas le taux d'erreur : la proximité lexicale n'est pas une preuve d'exactitude (un intitulé peut partager
  un mot avec la fiche et relever d'un autre métier), et le taux réel d'offres mal rattachées n'est pas mesuré. La
  validation repose sur des relectures, une mesure lexicale et une analyse par marqueurs explicites, pas sur un examen
  de chaque offre.
- La mesure lexicale ne reconnaît pas les synonymes et exclut les mots génériques (« directeur », « responsable ») : les
  libellés de direction ne peuvent presque pas atteindre le seuil et ont été retirés par prudence, faute de preuve.
- Les offres des libellés retirés (109 406 au total) ne sont pas des erreurs démontrées une à une : le rattachement
  de leur groupe n'était pas prouvé. Inversement, les 35 libellés conservés ne sont pas garantis exacts : leur
  précision n'est pas mesurée offre par offre. CSP-0200 (auxiliaire de puériculture), confirmé par la
  contre-vérification, est conservé bien que 86,5 % seulement de ses intitulés nomment explicitement le métier ; 7,8 %
  de ses intitulés désignent d'autres métiers, une part comparable à celle de libellés retirés (voir
  `docs/regles_nettoyage.md`). Le critère de 95 % n'a été appliqué qu'aux libellés douteux.
- Couverture partielle assumée : 94,9 % des offres CSP et 95,8 % des offres Région IDF restent sans code ; couverture
  ROME globale 8,7 % (natif et déduit). Les libellés génériques, composés, hétérogènes ou propres à un autre secteur
  ne reçoivent aucun code plutôt qu'un code approximatif (534 libellés ambigus, 253 rejetés, 1 non résolu).
- Perspectives après le MVP : classification offre par offre (intitulé et descriptif) plutôt que par libellé ; mesure
  de la précision sur un échantillon tiré au hasard et relu à l'aveugle ; relecture par un professionnel des
  ressources humaines publiques ; rattachement des spécialités (psychologie du travail, santé au travail) à leurs
  fiches propres. Aucune n'est engagée.
- Les intitulés Région IDF (titres d'offres, pas libellés métier) sont rarement rattachables : 6 offres sur 144.
- ROMEO est un outil de proposition : sur un pilote de 200 offres La Bonne Alternance au code connu, son premier
  rang concordait dans 42,5 % des cas, et le bon code figurait parmi ses cinq propositions dans 58 % des cas. Ses scores ne sont pas des
  probabilités de justesse : chaque proposition retenue a été validée à la lecture de la fiche officielle, y compris
  aux scores élevés.
- La validation sémantique repose sur un jugement documenté ligne par ligne (justification dans la table), sur une
  relecture indépendante de 162 libellés distincts (10 intitulés chacun) et sur la mesure d'homogénéité ; elle n'a pas été
  contre-validée par un professionnel des ressources humaines publiques. Confiance « moyenne » : 17 libellés, 8 847 offres.
- Les compétences de la fiche ROME décrivent le métier en général : elles ne sont pas des exigences de l'employeur
  et ne sont pas utilisées par le score de recommandation.
- Référentiel ROME version 62 : une nouvelle version (annoncée pour mars 2027) imposera de revoir la table, puisque des codes
  peuvent être fusionnés ou scindés.

### Champs CSP non intégrés (perspectives d'enrichissement)
Le fichier Choisir le Service Public compte 30 colonnes ; plusieurs ne sont pas reprises dans les offres depuis la
première version du pipeline. Elles restent intactes dans le fichier brut. Taux de remplissage mesurés sur les
330 820 lignes brutes (avant suppression des doublons) :

| Colonne source | Remplissage | Intérêt possible |
| --- | ---: | --- |
| Management | 51,2 % | niveau de responsabilité ; aide à contrôler un rattachement ROME (encadrement ou non) |
| Niveau d'expérience min. requis | 33,8 % | filtre pour le candidat |
| Niveau d'études | 13,6 % | filtre et matching |
| Langues | 5,9 % | filtre |
| Spécialisation | 4,0 % | précision du métier |
| Compétences attendues | 2,4 % | compétences exprimées par l'employeur, distinctes de celles du ROME |

Leur intégration demandera une règle de lecture, des tests et une nouvelle non-régression ; elle n'est pas engagée.

### Interface

- Les pages utilisent l'ordre décroissant de date de publication, puis l'identifiant stable. Les index
  `date_publication_-1_id_offre_1` et `source_1_date_publication_-1_id_offre_1` servent la navigation
  globale et par source. Sur le corpus local, ils occupent ensemble 10 272 768 octets. Leur maintenance
  ajoute des écritures lors des chargements. L'index unique `id_offre_1` est conservé.
- La recherche d'un fragment d'intitulé peut parcourir de nombreux documents. La pagination par décalage
  nécessite de parcourir les entrées qui précèdent les pages éloignées.
- Le cache expire après 60 s. La version écrite par le chargeur après un chargement qui modifie le corpus
  renouvelle les résultats. L'actualisation manuelle couvre aussi les modifications effectuées hors chargeur.
  Une navigation pendant un chargement ou une modification concurrente peut voir évoluer les résultats.
- Les coupures MongoDB intermittentes et les écritures concurrentes pendant la
  pagination n'ont pas été testées.
- La version publiée dans `versions_offres` (base `work_repere`) existe depuis le chargement de La Bonne Alternance (27/11/2026). Un chargement sans changement n'écrit pas de nouvelle version.
- Lancée par `lancer_demo.ps1`, l'interface écoute sur toutes les interfaces réseau du poste et
  Streamlit affiche ses adresses locale, réseau et publique. Elle reste donc joignable depuis le réseau
  local, voire au-delà si un routeur le permet. L'option `--server.address 127.0.0.1` la limiterait au poste.
- Le repli fichier lit l'export local en mémoire. Sur un export préparé avant l'ajout du champ
  `competences`, l'extraction est faite au chargement du fichier mis en cache.
- Les graphiques en barres sont triés par ordre alphabétique et non par valeur décroissante.
- La traduction automatique du navigateur peut modifier les libellés (ex. « TRAVAILREPÈRE ») : à désactiver pour la page.
- Au lancement, Streamlit affiche un avertissement de compatibilité entre les bibliothèques uvicorn et websockets ; il ne concerne qu'un usage derrière un serveur intermédiaire et n'a pas d'effet en local.

### Matching V7 (expérimental)

- La V7 est sélectionnée par défaut dans l'interface, la V6 restant disponible. Aucune évaluation humaine indépendante de la pertinence de ses recommandations
  n'a été faite : les indicateurs automatiques (critères respectés, correspondance lexicale, compétences observées) ne
  mesurent pas la pertinence. La grille anonymisée `docs/preuves_v7/grille_annotation.csv` attend une annotation.
- Secteur Enseignement peu représenté : 20 annonces seulement portent des compétences observées (codes ROME K21),
  contre 113 à 2 079 pour les autres regroupements. L'interface le signale ; ses compétences proposées viennent des
  fiches ROME du secteur, sans classement par usage. Aucune donnée ni règle n'a été ajoutée pour l'enrichir, et
  quelques propositions issues des fiches restent génériques (par exemple « Enrichir une base de données »).
- Catalogue par secteur : quelques propositions incongrues restent visibles, par exemple « Démarche de Soins Infirmiers
  (DSI) » dans le secteur Data (sigle ambigu reconnu par l'extraction). Elles ne sont pas corrigées : le référentiel
  et les règles d'extraction sont figés.
- Le script `notebooks/v7/comparer_variantes.py` importe un laboratoire de l'audit indépendant (`notebooks/matching_lab/`)
  conservé hors du dépôt : la grille d'annotation publiée n'est pas régénérable depuis le seul dépôt ; les tests n'en
  dépendent pas.
- L'extraction est à base de règles :
  - elle ne reconnaît que les formulations prévues : rappel de 0,375 sur le CV inédit (chauffeur livreur),
    0,76 sur les trois CV ayant servi au réglage ;
  - l'évaluation porte sur quatre CV fictifs : aucune généralisation statistique n'est possible.
- Les négations sont traitées dans la proposition, avec une portée limitée. Sur le corpus, 23 occurrences sont jugées
  non exigées ; leur relecture est assistée et non indépendante. Des formulations rares peuvent échapper aux règles.
- Les formes nominales des savoir-faire (« prélèvement sanguin ») sont des indices et non des mentions explicites :
  crédit partiel, jamais lues dans un intitulé de poste.
- Une compétence de la fiche ROME décrit le métier, pas l'exigence de l'employeur : crédit partiel, affichée séparément.
- Sans métier, la présélection est limitée à 20 000 offres avant filtres.
- **Anomalie connue, non corrigée** (le moteur n'est pas modifié pendant la contre-expertise) : sans métier, la liste
  des offres trouvées par les compétences est coupée à 20 000 identifiants (`ids[:LIMITE_V7]`, `src/v7/moteur.py`) après
  un tri **alphabétique** des identifiants, sans signalement à l'utilisateur. Les identifiants commencent par le nom de
  la source (`choisir_service_public:` avant `la_bonne_alternance:` et `region_idf:`) : quand plus de 20 000 offres
  correspondent, celles de La Bonne Alternance et de la Région Île-de-France peuvent être exclues. Le second plafond
  (requête triée par date) est, lui, signalé (« présélection plafonnée »).
- Annonces similaires : 4 981 offres de La Bonne Alternance (39,0 % de la source) appartiennent à 1 367 groupes d'annonces similaires ; le regroupement analytique réduit le décompte de 3 614 unités (28,3 % des offres de la source).
  Les doublons exacts sont supprimés dans le pipeline ; les annonces similaires sont conservées (traçabilité) et
  seulement regroupées dans les indicateurs. Le matching ne les regroupe pas : plusieurs offres d'un même groupe
  peuvent apparaître dans un même top 5.
- Évaluation de l'extraction sur CV : les compétences « neutres » (plausibles mais absentes de la vérité de référence)
  sont exclues des métriques ; certaines règles de neutralisation sont larges (« conduite » neutralise « Conduite poids
  lourd » pour le CV 04). Les CV 01 à 03 ont servi au réglage des règles ; le CV 04 a été évalué avec une vérité figée
  avant exécution (empreintes dans `docs/preuves_v7/cv04_fige_avant_evaluation.sha256`). Quatre CV fictifs ne
  permettent aucune généralisation statistique.
- Une compétence citée comme souhaitée ou facultative reçoit un crédit complet dans la part du profil : la composante
  compétences peut être surévaluée. La pertinence des recommandations n'a pas été validée par une annotation humaine
  indépendante.
- Les pondérations (35/35/20/10) et le maximum entre part du profil et part de l'annonce sont des choix heuristiques,
  non appris et non validés par une annotation humaine.
- L'index V7 se charge en mémoire (environ 10 s au démarrage, préchargé par le lanceur). Il doit être reconstruit après
  toute modification des offres préparées (`py construire_index_v7.py`, environ 4 min) ; un index obsolète est refusé.
  L'audit indépendant a observé une fois un chargement de 19,82 s sous charge : ce n'est ni un maximum garanti ni une
  médiane.

### Réserves précisées par l'audit indépendant (17/12/2026)

**Données**
- Corpus historique (instantanés de novembre 2026), non représentatif du marché national : 96,2 % des offres viennent
  de Choisir le Service Public.
- 19 973 offres ont une description ; 320 338 n'en ont pas (dont 303 688 sans description ni code ROME).
- Aucune valeur salariale positive exploitable.
- Statut à la date de référence de chaque source : 45 413 offres actives, 277 459 hors période à la date de référence,
  17 439 au statut inconnu. Aucune disponibilité actuelle n'en est déduite.
- Sur les 4 981 annonces similaires, 3 369 ont une description identique et 1 612 appartiennent à des groupes aux
  descriptions différentes.

**NLP et référentiel**
- Volumes distincts : 35 239 notions canoniques, 29 244 détectables, 41 820 alias (dont 14 775 formes nominales),
  3 329 notions réellement observées dans le corpus (120 330 couples offre-notion).
- Couverture n'est pas précision : 18 028 descriptions sur 19 973 contiennent au moins une détection V7 (12 282 en V6) ;
  aucune précision n'est mesurée sur le corpus. 33 850 des 51 878 offres enrichies le sont par leur seul intitulé.
- Savoir-être : les 6 343 relations sources renvoient à 16 macro-compétences exclues ; le moteur ne compte que
  4 notions de savoir-être (détail : `docs/matching_v7.md`).
- Formulations encore mal traitées : « Python exclu » reste positif ; « travail en equipe » sans accent et « C++ » isolé
  ne sont pas reconnus ; « R » isolé est ambigu ; synonymes absents (ETL, Airflow, PostgreSQL dans les CV de test).
  Le métier infirmier n'est pas reconnu automatiquement dans le CV 02.
- Le F1 dépend de la convention d'évaluation : 85,4 % et 52,2 % (convention du projet) contre 72,9 % et 32,0 %
  (protocole indépendant initial) sur les CV 01 à 03 et le CV 04 (détail : `docs/matching_v7.md`).

**Matching et scoring**
- Le maximum entre part du profil et part de l'annonce et le crédit complet des compétences facultatives peuvent
  surestimer le score : une compétence obligatoire manquante peut coexister avec un score de 100/100 (Python seul
  face à une annonce exigeant Python et SQL). Le score est un indicateur heuristique de compatibilité, pas une
  probabilité de recrutement.
- Interface V7 : les compétences demandées par l'annonce et absentes du profil ne sont pas listées (la réponse V7
  ne contient pas ce champ) ; seule la V6 les affiche. Perspective : les ajouter à la réponse et à l'écran.

- **Présélection et troncature (mesures de l'audit indépendant)** — deux mécanismes distincts :
1. *Récupération incomplète* : la requête de présélection ne récupère pas toutes les offres que le classement
   accepterait (par exemple une offre rattachée seulement par sa fiche ROME). Sur 32 scénarios (16 par moteur) comparés
   à une recherche exhaustive, 29 listes sont identiques, dont 2 listes vides dans les deux configurations ; les
   3 listes différentes concernent des scénarios **sans** troncature signalée, avec des offres admissibles non
   récupérées. Les 3 scénarios V6 qui atteignent le plafond de 5 000 offres gardent un top 5 identique.
2. *Troncature par le plafond* : test de stress réalisé après le gel du protocole, sur les 40 compétences spécifiques les
   plus fréquentes (24 419 identifiants candidats). La coupe à 20 000 conserve 15 022 offres de Choisir le Service
   Public, 4 978 de La Bonne Alternance et aucune de la Région Île-de-France. Sans la coupe : 2 recommandations sur 5
   remplacées sans contrainte, 3 sur 5 avec l'alternance obligatoire ; meilleur score 100 avant et après ; aucune alerte.
   Ce test démontre un biais possible, sans en estimer la fréquence en conditions réelles.

Formulation à employer : « les cinq meilleures recommandations parmi les offres examinées », jamais « les cinq
meilleures offres du corpus ».
- Perspectives (non réalisées) : appliquer les contraintes obligatoires avant la limitation ; supprimer ou réviser
  le plafond silencieux ; récupérer par lots ; signaler les résultats potentiellement incomplets ; évaluer la
  pertinence métier par une annotation humaine indépendante.
