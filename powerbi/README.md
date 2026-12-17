# Power BI — dossier de travail technique (WORKREPÈRE)

État : Power BI Desktop 2.160 installé (Microsoft Store) ; projet au format **PBIP**, modèle sémantique en **TMDL**
dans `projet/`. Testé dans Power BI : lecture du Parquet (lignes, colonnes et types concordants avec une lecture
indépendante), table de faits `Offres`, dimensions, table de liaison et 6 relations (effectifs relevés dans le moteur
de Power BI). Aucun PBIX ni cache n'est versionné : ils contiennent les données (`.gitignore`).

| Fichier | Rôle |
| --- | --- |
| `projet/WORKREPERE.pbip` | Projet à ouvrir dans Power BI Desktop |
| `projet/WORKREPERE.SemanticModel/definition/` | Modèle en TMDL : **référence** des requêtes Power Query (partitions des tables, `expressions.tmdl`), relations, mesures |
| `neutraliser_chemin.py` | Filtre Git : remplace le chemin local du paramètre `DossierDonnees` par une valeur d'exemple à l'indexation ; échoue (indexation refusée) si le paramètre a une forme non reconnue ou si un chemin du poste subsiste |
| `installer_filtre_git.py` | Inscrit le filtre dans la configuration Git **locale** du clone, interpréteur désigné par son chemin complet |
| `verifier_chemin_indexe.py` | Indexe les `expressions.tmdl` dans un index temporaire (via le filtre), relit le contenu indexé et échoue s'il contient un chemin du poste ; ne modifie ni l'index du dépôt ni l'historique |
| `power_query.m` | Version préparatoire du 27/11/2026, conservée pour la traçabilité ; **ne décrit plus le modèle** (voir son en-tête) |
| `mesures_dax.dax` | Mesures DAX préparées avec leurs dénominateurs |
| `contraintes_power_bi.md` | Fiche des contraintes Power BI pour la conception UX/UI |
| `../notebooks/controle_concordance_powerbi.py` | Concordance Parquet / MongoDB / KPI / export de la page « Contrôle » ; refuse un export incomplet |

Après un clone, et avant tout commit du projet Power BI :

```powershell
python -I powerbi/installer_filtre_git.py
python -I powerbi/verifier_chemin_indexe.py
```

(`py -I` convient aussi là où le lanceur `py` existe ; la configuration écrite ne dépend pas de lui.) Le second
script doit afficher `OK` et se terminer avec le code 0. Ouvrir ensuite le projet, saisir le chemin réel de
`data/processed` dans le paramètre `DossierDonnees`, puis actualiser.

Garanties et limites : avec `required = true`, un filtre absent, introuvable ou en échec fait **refuser**
l'indexation (le chemin n'est jamais stocké en silence). En revanche, un clone où le filtre n'est **pas configuré du
tout** indexe le fichier tel quel : d'où la vérification du contenu indexé avant chaque commit du projet. La copie de
travail garde le chemin réel ; seul le contenu stocké par Git est neutralisé.

## 1. Installation de Power BI Desktop (après autorisation)

| Option | Mise à jour | Droits | Remarque |
| --- | --- | --- | --- |
| **Microsoft Store** (recommandée) | Automatique, mensuelle | Sans droits administrateur | Version Microsoft officielle, désinstallation simple |
| Installateur (`PBIDesktopSetup_x64.exe`, centre de téléchargement Microsoft) | Manuelle | Administrateur | Utile pour figer une version |

Après installation, à noter au journal : version, date. Réglages proposés : ne pas se connecter à un compte
Microsoft (inutile en local) ; Options > Données d'utilisation et rapports d'erreurs : désactiver l'envoi ;
Options > Sécurité : laisser désactivés les visuels cartographiques en ligne ; ne pas installer de visuel tiers.
Configuration du poste (mesurée) : Windows 10 Pro 64 bits, 16 Go de mémoire.

## 2. Protocole de compatibilité du Parquet (premier test, environ 1 h)

1. Créer le paramètre `DossierDonnees`, puis la requête `OffresBrutes` (`power_query.m`, partie 1).
2. Vérifier dans l'éditeur Power Query :
   - nombre de lignes après chargement : comparer au total renvoyé par le script de concordance (pas de valeur imposée) ;
   - 40 colonnes et leurs noms ;
   - type de `date_publication` (date et heure), `offre_active_au_fichier` (vrai, faux, vide), `departement` et `code_postal`
     restés en **texte** (« 01 », « 2A » ne doivent pas devenir des nombres) ;
   - colonne `competences` : affichée comme **liste** (« List ») et développable.
3. Si `competences` n'est pas lisible : variante 3 bis (CSV) pour la seule table de liaison ; noter le constat.
4. Charger le modèle, puis comparer le total et les effectifs par source avec le script de concordance.
5. Noter au journal : version de Power BI, durée de chargement, taille du fichier PBIX (mesurées).

## 3. Déroulé technique progressif

| Étape | Contenu | Preuve attendue |
| --- | --- | --- |
| 1 | Installation (autorisation distincte) | Version notée |
| 2 | Test de compatibilité Parquet (section 2) | Effectifs identiques au script |
| 3 | Requêtes Power Query : Offres, OffreCompetence, dimensions, CompletudeSource | Aperçu de chaque table |
| 4 | Table Date (DAX), relations un à plusieurs, sens unique | Vue du modèle : étoile sans relation bidirectionnelle |
| 5 | Mesures DAX par famille (volumes, statut, territoires, contrats, métiers, compétences, qualité) | Page « Contrôle » |
| 6 | Export de la page « Contrôle » et script de concordance | 0 écart (sinon : analyse avant de continuer) |
| 7 | Reproduction des maquettes validées (4 pages du MVP 1, puis extensions) | Captures |
| 8 | Fichier PBIT sans données, contrôle des chemins et des informations internes | Validation avant tout versionnement |

## 4. Ce qui reste à vérifier dans Power BI, mesure par mesure

| Mesure ou requête | À vérifier |
| --- | --- |
| `OffresBrutes` | Lecture du Parquet, types, colonne liste |
| `Offres` | `departement` en texte ; « Plusieurs départements » pour la seule offre concernée ; date sans heure correcte (fuseau) |
| Table `Date` | Bornes (première et dernière date), tri des mois |
| `Offres (nombre)` | Égal au total du script |
| `Annonces distinctes après regroupement` | Égal au script (filtre « tout ») ; comportement avec un filtre partenaire (groupes multi-partenaires) |
| `Taux d'offres actives` | Dénominateur : offres au statut connu ; Région Île-de-France sans statut |
| `Part de la région` | `REMOVEFILTERS(Geographie)` retire aussi le filtre région de l'utilisateur : voulu pour une part « parmi les régions » |
| `Part du contrat` | Exclure « Non renseigné » de l'axe du visuel (sinon part supérieure à 100 % possible) |
| `Métiers ROME distincts` | Compte des **codes** ; égal à 702 au 27/11/2026 selon le script, à recalculer |
| `Part des offres citant la compétence` | La table de liaison est bien filtrée par la source et la région (sans relation bidirectionnelle) |
| `Taux de remplissage` | Égal au taux de `completude.csv` pour « toutes sources » ; filtrable par source |
| Textes de base (« sur N offres ») | Format des milliers (espace) selon les paramètres régionaux |

## Validation avant ouverture

Power BI Desktop fermé, deux contrôles en lecture seule :

```powershell
powershell -ExecutionPolicy Bypass -File .\powerbi\valider_tmdl.ps1
py -I powerbi/verifier_references.py
```

Le premier utilise le parseur TMDL livré avec Power BI Desktop ; le second vérifie les noms d'objets (apostrophes
internes doublées : `'Taux d''offres actives'`), les références DAX et les champs des visuels. Ils ne remplacent pas
l'ouverture dans Power BI, seule preuve que le modèle se charge et que les mesures se calculent.
Si `Get-AppxPackage` n'est pas disponible, indiquer la DLL : `-CheminDll <dossier Power BI>\bin\Microsoft.PowerBI.Tabular.dll`
ou variable `WR_TMDL_DLL`.

Trois niveaux de preuve, à ne pas confondre :

| Niveau | Outil | Ce qui est prouvé |
| --- | --- | --- |
| Tests Python | `tests/test_tmdl.py`, `tests/test_powerbi_regles.py`, `tests/test_concordance.py` | noms, références, règles écrites dans les formules (comparaisons strictes, périmètres des parts, couverture de la table `Controle`) et logique de concordance, sur le texte du projet et des données synthétiques de test |
| Syntaxe TMDL | `valider_tmdl.ps1` (parseur Microsoft) | le modèle se désérialise : tables, colonnes, mesures, relations |
| Validation fonctionnelle | Power BI Desktop, puis `notebooks/exporter_controle_powerbi.ps1` et `notebooks/controle_concordance_powerbi.py <export>` | valeurs réellement calculées par le moteur, égales au Parquet et à MongoDB ; rendu des visuels (constat humain) |

Statuts : « Active », « Hors période » et « Statut indisponible » à la date de référence de la source sont trois
catégories exclusives (somme = total) ; « hors période » regroupe les fins de publication passées et les
publications pas encore commencées.

### Enrichissement ROME (14/12/2026)

Ajouts écrits par `notebooks/rome_powerbi.py`, Power BI fermé, après sauvegarde du projet
(`powerbi/sauvegardes/projet_avant_rome_2026-12-14`, copie identique vérifiée) :
- colonnes `code_rome_enrichi`, `metier_rome_enrichi`, `methode_rome_enrichi`, `confiance_rome_enrichi` (valeurs
  déduites, séparées du code natif) ;
- mesures « Offres au code ROME déduit », « Offres au code ROME (natif ou déduit) », « Offres aux deux codes ROME »,
  « Couverture ROME globale », « Métiers ROME déduits distincts » ;
- 11 familles dans la table `Controle` (51 indicateurs déclarés) ;
- page « Métiers ROME » (10 visuels, structure reprise des visuels existants).

Validation hors ligne : parseur TMDL Microsoft (10 tables, 40 mesures, modèle valide) et `verifier_references.py`
(aucune anomalie). Validation dans Power BI Desktop (14/12/2026) : projet ouvert et actualisé, page « Métiers ROME » affichée ;
export de la table `Controle` (1 118 indicateurs) identique au Parquet, à MongoDB et aux fichiers KPI (0 écart).
Après la révision des rattachements ROME (14/12/2026), le modèle est inchangé (aucune modification TMDL) ; seules les
données changent. Parquet, MongoDB et fichiers KPI concordent sur 1 000 indicateurs (926 historiques et 74 ROME) ;
après actualisation du modèle (15/12/2026), la table `Controle` de Power BI concorde aussi : 1 000 indicateurs, 0 écart.
La sécurisation du 15/12/2026 ramène les indicateurs à 976 (33 métiers déduits au lieu de 57) ; après actualisation,
la table `Controle` concorde avec le Parquet, MongoDB et les fichiers KPI (0 écart). Modèle inchangé.

### Vérification visuelle et fonctionnelle (09/12/2026)

Les 5 pages sont accessibles, avec leurs tableaux et graphiques. Les deux cartes de dates affichent 25 K et 7 ; la
carte des dates absentes affiche 54. Les filtres fonctionnent, y compris combinés : Île-de-France avec « Statut
indisponible » donne 3 320 offres au statut inconnu, aucune active, aucune hors période. Aucun dysfonctionnement
bloquant.

### Finitions de présentation (mise en page, titres, thème)

Appliquées par `powerbi/mise_en_page.py` (reproductible, idempotent, Power BI Desktop fermé) et vérifiées à l'écran
dans Desktop sur les six pages ; détail et points restants dans `docs/powerbi_procedure_finitions.md`.

```powershell
py -I powerbi/mise_en_page.py --verifier
```

Le modèle sémantique n'est pas modifié. Le tableau ci-dessous, rédigé avant ces finitions, est conservé pour
l'historique : les chevauchements, les chiffres abrégés, les cartes tronquées et la direction artistique sont traités.

### Améliorations de présentation reportées (historique)

Ces points relèvent de l'ergonomie. Ils ne changent ni les mesures ni les indicateurs validés et seront traités avec
la direction artistique :

| Point | Règle à respecter |
| --- | --- |
| « (Vide) » sur une carte de comptage | Afficher 0 seulement quand l'absence de résultat signifie réellement zéro offre (par exemple sous un filtre), avec `COALESCE ( [mesure], 0 )` dans une mesure d'affichage distincte, ou par la mise en forme. Les mesures contrôlées par la concordance restent inchangées. |
| BLANK légitimes | Conserver le vide quand la donnée est indisponible ou l'indicateur non calculable, par exemple la part de la ligne « Non renseignée » ou un taux sans dénominateur. |
| Chiffres abrégés (« 25 K ») | Afficher les effectifs exacts (unités d'affichage « Aucune »). |
| Chevauchements | Courbe sous les deux premières cartes, carte « Annonces distinctes » sous le segment de droite (20 px chacun). |
| Cartes tronquées | Agrandir les cartes dont la valeur ou le titre est coupé. |
| Lisibilité | Tableaux et courbe temporelle : taille du texte, axes, tri. |
| Direction artistique | Thème, couleurs et typographie définis lors de la conception UX/UI. |

## 5. Points de données à connaître (vérifiés le 27/11/2026, lecture seule)

- **Entités HTML** de 125 intitulés et 10 noms d'entreprise La Bonne Alternance : décodées au nettoyage depuis le
  08/12/2026 (données brutes et identifiants inchangés).
- **Dates manquantes** : 54 offres La Bonne Alternance sans date de publication (et donc sans mois) ; aucune pour CSP et IDF.
- **Dernier point des courbes** : novembre 2026 est un **mois incomplet** (données arrêtées au 21/11 pour CSP, au 26/11 pour
  LBA) ; décembre 2026 ne contient que 7 offres IDF datées dans le futur. Règle retenue le 08/12/2026 : les données
  sont conservées ; les courbes utilisent la mesure « Offres publiées (mois complets) », et les dates absentes,
  postérieures à la collecte et les mois incomplets sont comptés sur la page Qualité (`docs/indicateurs.md`).
- **Métiers ROME distincts** : 702 codes et 702 libellés (un libellé par code).
- **Dates de référence du statut** : CSP 22/11/2026 (nom du fichier) ; LBA 26/11/2026 02:01 UTC (`lastUpdate`) ;
  Région Île-de-France : aucun statut.
- **Concentration** : 4 879 des 12 767 offres LBA (38,2 %) portent le métier ROME « Assistant / Assistante de vie
  dépendance » ; 4 869 d'entre elles viennent à la fois d'un seul partenaire (Direct Emploi) et d'un seul employeur
  (les mêmes lignes, vérifié par tableau croisé) ; 3 794 sont dans 970 groupes d'annonces similaires ; 2 055 annonces
  distinctes après regroupement. Cet employeur compte 5 617 des 12 767 offres LBA (44 %) : biais majeur à signaler
  sur la page Alternance et dans les métiers ROME.
