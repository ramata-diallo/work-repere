# Matching V7 : référentiel de compétences, extraction linguistique, index dérivé et score

La V7 est un moteur **expérimental**, sélectionné par défaut dans l'interface (V7.3.1). La V6 (`docs/matching.md`) reste disponible comme moteur standard (historique) et moteur de secours. Le moteur utilisé est toujours affiché ; aucun basculement silencieux n'a lieu de l'un à l'autre.

Versions décrites :
- `index-v7.3.1` ;
- `referentiel-v7.3.1` ;
- `normalisation-v7.2` ;
- `config-v7.1` ;
- ROME 4.0 v62.

## 1. Architecture

```
offres_clean.parquet (340 311 offres)       ROME v62 (CSV)        config_v7.json
          │                                      │                     │
          ▼                                      ▼                     ▼
   construire_index_v7.py ── src/v7/referentiel.py : notions canoniques, alias, liens ROME
          │                  src/v7/normalisation.py + extraction.py : jetons, alias, règles, contexte
          ▼
 data/processed/v7/ : referentiel_competences.parquet, rome_competences.parquet,
                      offres_index_v7.parquet, manifeste_v7.json (versions, empreintes, statistiques, contrôles)
          │
          ▼
 api/main.py : /api/matching/v7, /api/profil/cv/v7, /api/v7/competences, /api/v7/etat
          │   (MongoDB en lecture seule pour la présélection des offres)
          ▼
 site : page « Mon matching », choix du moteur V7 (enrichi, par défaut) ou V6 (standard, historique)
```

L'index est un **fichier dérivé**. Il ne modifie ni MongoDB ni les données brutes, et il se reconstruit à l'identique (§ 7).

## 2. Référentiel canonique (35 239 notions)

| Origine | Nombre | Identifiant |
|---|---:|---|
| Compétences historiques (expressions régulières de `competences.py`) | 22 | `WR-…` |
| Lexique expérimental (`lexique_metiers.REGLES`) | 51 | `WR-…` |
| Savoirs ROME v62 | 15 699 | `ROME-S-<code OGR>` |
| Compétences ROME v62, hors 506 macro-compétences | 19 582 | `ROME-C-<code OGR>` |
| Notions canoniques : 35 354 entrées − 115 fusions (108 libellés identiques après normalisation + 7 libellés ROME couverts par une règle historique, comptés dans les 115) | **35 239** | |

- **Détectables** : 29 244 notions (au moins un alias ou une règle).
- **Alias** : 41 820, dont 14 775 formes nominales.
- **Liens ROME → notion** : 88 157. Le fichier source annonce 107 575 liens de savoirs et savoir-faire :
  - 60 517 savoir-faire + 6 343 savoir-être + 40 715 savoirs = 107 575 (les 17 335 rattachements de contextes de travail, qui portent le total de l'archive à 124 910, ne sont pas des compétences) ;
  - les 6 343 relations « savoir-être » renvoient toutes à 16 macro-compétences (nature « Macro-compétence » du
    fichier `referentiel_competence`), exclues du référentiel opérationnel. Le moteur ne compte que **4 notions de
    savoir-être** : Autonomie, Communication et Travail en équipe (dictionnaire historique, Travail en équipe fusionné
    avec deux savoirs ROME) et Rigueur (lexique expérimental des CV). Les savoir-être sont donc peu reconnus dans les
    annonces et les CV, et pèsent peu dans le score (poids 0,5) : le volume des sources ne mesure pas la couverture ;
  - moins 19 380 liens vers des macro-compétences, non détectables ;
  - moins 38 doublons (même fiche et même notion après fusion) ;
  - soit 88 157.

**Construction des alias** (`src/v7/referentiel.py`) :
- libellé officiel ;
- libellé sans parenthèses ;
- acronyme entre parenthèses, gardé seulement s'il est distinctif (au moins 4 caractères quand le libellé est long) ;
- forme nominale d'un savoir-faire : « Réaliser un prélèvement sanguin » donne « prélèvement sanguin ».

**Exclusions justifiées** :
- noms de métiers (appellations ROME), qui nomment un poste et non une compétence ;
- mots seuls trop généraux, sauf sous-catégories autorisées (langages, logiciels, langues…) ;
- liste `alias_exclus` de la configuration (CDI, titre de transport…) ;
- alias déjà pris par une autre notion ;
- alias de plus de 5 jetons.

## 3. Normalisation (`src/v7/normalisation.py`)

Il s'agit d'un traitement à base de règles :
- aucun modèle statistique ;
- aucune lemmatisation par dictionnaire ;
- aucune bibliothèque linguistique externe.

Étapes :
1. Réécritures techniques avant normalisation : C++, C#, .NET, Node.js, Power BI → `powerbi`.
2. Unicode décomposé, accents retirés, minuscules.
3. Découpage en jetons alphanumériques.
4. Retrait d'une courte liste de mots vides (de, la, et…).
5. Ramenage des pluriels et des féminins simples (`forme_commune`) : infirmières → infirmier. Les jetons techniques sont protégés (nodejs, cplusplus, jetons contenant un chiffre).
6. Sigles courts ambigus (CE, RH, SA…) reconnus seulement s'ils sont écrits en capitales.

## 4. Extraction et contexte (`src/v7/extraction.py`)

La recherche est multi-motifs : en chaque position, l'alias le plus long (au plus 5 jetons) est retenu, sans chevauchement. Les 73 règles historiques et expérimentales sont ensuite appliquées, puis ancrées dans les jetons pour recevoir le même contexte.

**Modalité de chaque occurrence**, lue dans sa *proposition*. Une proposition est délimitée par une ponctuation forte, un retour à la ligne, une puce « - », « * », « # » ou « • », ou un mot comme « mais ». Dans la proposition, le *segment* est délimité par une virgule, deux-points ou une parenthèse.

| Formulation | Modalité |
|---|---|
| Python obligatoire, maîtrise de Python indispensable, compétences requises : Python | exigée |
| Python apprécié, un atout | souhaitée |
| Python serait un plus, Excel facultatif | facultative |
| Sans Python, Python non requis, aucune connaissance en Python nécessaire | non exigée : occurrence écartée |
| Autre mention | mentionnée |

**Portée de la négation** :
- antéposée : au plus 4 jetons, séparés de la compétence seulement par des mots-ponts (connaissance, expérience, maîtrise, notion…). « Pas d'objectifs commerciaux, de l'autonomie » ne nie donc pas l'autonomie ;
- postposée : au plus 2 jetons après la compétence, dans le même segment (« Le permis B n'est pas obligatoire ») ;
- double négation usuelle (« pas sans Excel ») : annulée ;
- « non » ne nie que le mot suivant (« statut non cadre »).

**Autres règles de contexte** :
- **Quantités** : un sigle court précédé d'un nombre est une quantité. « 0,50 ETP » n'est pas l'éducation thérapeutique du patient.
- **Formes nominales** : elles ne sont pas lues dans les intitulés de poste (« Responsable de service »). Dans une description, ce sont des *indices* (méthode `nominale`, crédit partiel).
- **CV** : même extracteur, lecture ligne par ligne. La preuve renvoyée est le seul terme reconnu.

## 5. Index (`data/processed/v7/offres_index_v7.parquet`)

| Colonne | Contenu |
|---|---|
| `offer_id`, `source` | Identifiant de la source, inchangé |
| `normalized_title` | Intitulé normalisé |
| `rome_code`, `rome_origin`, `rome_method` | Code ROME, `natif` / `deduit` / `absent`, méthode de déduction |
| `observed_skill_ids` | Notions citées (description et intitulé), hors notions non exigées |
| `optional_skill_ids` | Notions souhaitées ou facultatives de la description |
| `skill_modalities` | `id|modalité|méthode` (méthode : alias, règle, nominale) |
| `extraction_evidence` | `id|champ|extrait` |
| `information_coverage` | `description_et_rome`, `description_seule`, `rome_sans_description`, `intitule_seul` |
| `dictionary_version`, `pipeline_version` | Versions |

### Couverture (340 311 offres, catégories disjointes)

| Information disponible | Offres |
|---|---:|
| Description et code ROME | 12 951 |
| Description sans code ROME | 7 022 |
| Code ROME sans description | 16 650 |
| Intitulé seul | 303 688 |

| Origine des compétences observées | Offres |
|---|---:|
| Description seule | 16 264 |
| Intitulé et description | 1 764 |
| Intitulé seul | 33 850 |
| Aucune | 288 433 |
| **Enrichies (au moins une notion citée)** | **51 878** |

| Par source | Enrichies |
|---|---:|
| Choisir le Service Public | 39 428 |
| La Bonne Alternance | 12 306 |
| Région Île-de-France | 144 |

**Mesures de l'index** :
- mentions observées : 120 330 ;
- notions distinctes observées : 3 329 ;
- modalités (occurrences retenues) : exigées 3 140, souhaitées 1 908, facultatives 412.

**Une offre sans description reste comparable** par son intitulé, son code ROME (avec les compétences de la fiche), sa localisation et son contrat. Ses compétences sont « non vérifiables » plutôt qu'absentes.

### Évolution V7.3 → V7.3.1

| Mesure | V7.3 | V7.3.1 |
|---|---:|---:|
| Offres enrichies | 68 319 | 51 878 |
| Mentions observées | 137 972 | 120 330 |
| Notions distinctes observées | 3 488 | 3 329 |

La baisse vient surtout de formes nominales lues dans des intitulés de poste :

| Notion retirée | Offres | Intitulés concernés |
|---|---:|---|
| Planifier une intervention technique | 5 937 | « Technicien d'intervention » |
| Conseiller des responsables de service | 4 657 | « Responsable de service » |
| Entretenir un espace vert | 1 866 | « Agent des espaces verts » |

Un échantillon de 100 offres (graine 20261216) des 4 052 offres où « Conseiller des responsables de service » était la seule notion, tirée de l'intitulé, a été relu. Dans les 100 cas, l'intitulé nomme le poste de responsable : la détection était erronée. Cette relecture est assistée et non indépendante (`docs/preuves_v7/echantillon_formes_nominales.csv`).

Une baisse de couverture qui supprime des faux positifs n'est pas une régression. Le solde de −16 441 offres est une diminution nette : les erreurs sont confirmées sur l'échantillon relu, pas offre par offre, et aucun décompte ne sépare les offres ayant perdu ou gagné des détections.

## 6. Score

Les pondérations sont celles de la V6 et n'ont pas été modifiées :

| Critère | Poids |
|---|---:|
| Métier | 35 % |
| Compétences | 35 % |
| Localisation | 20 % |
| Contrat | 10 % |

Seuls les critères demandés par le candidat comptent : les poids sont renormalisés sur leur somme (métier + compétences : 50 % chacun ; métier + localisation : 63,6 % et 36,4 %).

Ces pondérations sont un **choix de conception** (métier et compétences décrivent le poste, la localisation conditionne la faisabilité, le contrat n'est renseigné que pour 8 % des offres de Choisir le Service Public). Elles n'ont été ni apprises ni optimisées ; `docs/preuves_v7/sensibilite_scoring.csv` teste l'information manquante, pas la variation des poids.

**Métier** : `max(proximité d'intitulé V6, correspondance ROME)`. La correspondance ROME vaut :

| Origine du code ROME | Code exact | Code proche |
|---|---:|---:|
| Natif | 1,0 | 0,8 |
| Déduit | 0,9 | 0,7 |

**Compétences : état de chaque compétence du profil.** Les savoir-être ont un poids de 0,5.

| État | Crédit |
|---|---:|
| Citée par l'annonce (exigée, souhaitée, facultative ou mentionnée) | 1 |
| Indice : forme nominale seulement | 0,5 |
| Liée au métier par la fiche ROME de l'offre, non exigée par l'annonce | 0,5 |
| Absente d'une description disponible (« non mentionnée ») | 0 |
| Annonce sans description et absente de la fiche ROME (« non vérifiable ») | hors calcul |

On note *V* la part (pondérée) des compétences du profil qui sont vérifiables. Sur cette part :
- `part_profil = crédits / poids vérifiables` ;
- `part_annonce = communes citées explicitement / max(notions exprimées de l'annonce, 3)`. Les compétences **souhaitées** et **facultatives** sont exclues du numérateur et du dénominateur ; les **indices** (formes nominales) sont exclus du numérateur (`O_exprimees` dans `src/v7/moteur.py`) ;
- `compétences = max(part_profil, part_annonce)`.

Le maximum est un **choix heuristique**, sans validation expérimentale à ce jour : il évite de pénaliser un profil plus riche que l'annonce (la part du profil seule plafonnerait à 7/18 un profil de 18 compétences face à une annonce de 7) ou un profil court face à une annonce riche. Il favorise les scores élevés (le maximum est toujours supérieur ou égal à chaque part) et une compétence citée comme souhaitée ou facultative reçoit un crédit complet dans la part du profil : une annonce peut obtenir un score de compétences élevé alors que le candidat n'a pas ses compétences exigées (exemple vérifié : Python seul donne 100/100 face à une annonce qui exige Python et SQL). La comparaison avec une moyenne attend la grille d'annotation.

**Agrégation** :
- `compatibilité` = moyenne pondérée des critères évaluables. Le critère compétences y pèse 35 % × *V*.
- `couverture` = poids évalué / poids demandé.
- `score de classement` = `[Σ poids × valeur, avec compétences = V × compétences + (1 − V) × 0,5] / Σ poids demandés × (0,5 + 0,5 × couverture)`.
- **Départage** : score décroissant, couverture décroissante, date de publication décroissante, puis identifiant.

**Propriétés vérifiées par les tests** (`tests/test_v7_correctifs.py`, `docs/preuves_v7/sensibilite_scoring.csv`) :
- le score reste compris entre 0 et 100 ;
- une compétence répétée ne compte qu'une fois (V7.3 : 116,7) ;
- une fiche ROME muette ne pénalise pas. Profil « Python », métier exact : aucune information 56,2 ; fiche citant SQL seulement 56,2 (V7.3 : 50) ; fiche citant Python 75 ; description citant Python 100 ;
- une compétence référentielle n'est jamais présentée comme exigée par l'employeur.

Le score ordonne des offres. **Ce n'est pas une probabilité d'embauche.**

Exemples détaillés : `docs/preuves_v7/exemples_score.json`. L'exemple élevé : CV fictif Data Engineer, offre « Data Engineer - en Alternance », 92,9 :
- métier 1 (fiche M1811 native, code exact) ;
- compétences max(5/18, 6/7) = 6/7 ;
- score (0,35 × 1 + 0,35 × 6/7) / 0,70 = 92,86, affiché 92,9.

### Interface (page « Mon matching », moteur enrichi)
- Bloc « Tester avec un profil fictif » : les 10 profils sectoriels du banc (préremplissage modifiable) et les 4 CV
  fictifs évalués (analyse réelle par `POST /api/profil/cv/v7`).
- Bloc « Mes compétences » : recherche avec autocomplétion dans les 29 244 compétences détectables, 10 secteurs
  (185 compétences distinctes proposées, 24 au plus par secteur ; nombre d'annonces du secteur affiché ; un secteur de moins de
  100 annonces avec compétences observées, ici l'enseignement avec 20 annonces, est signalé comme peu représenté et ses
  propositions viennent des fiches ROME du secteur, sans classement par usage), section savoir-être (4 notions, poids 0,5),
  sélection multiple, badges retirables, compteur, réinitialisation. Identifiants canoniques transmis tels quels.
- Chaque recommandation affiche « Compétences citées par l'annonce, absentes de votre profil », groupées par
  modalité (exigée, souhaitée, facultative, citée sans précision) ; le compteur affiché est le nombre d'éléments de
  `competences_offre_non_declarees` dans la réponse de l'API, détaillé en formulations explicites et indices nominaux ;
  huit visibles, les autres repliées ; les indices nominaux sont repliés à part, « à interpréter avec prudence, pas une
  exigence » ; les compétences de la fiche ROME restent dans leur rubrique (référentiel, non citées par l'annonce).
- Le moteur enrichi est sélectionné à l'ouverture ; le moteur standard V6 (22 compétences historiques) reste
  accessible par le sélecteur. Si l'index V7 est absent, la page le signale et propose de passer au moteur V6, sans
  basculement silencieux. Non-régression : 32 scénarios gelés de l'audit, top 5 et scores identiques avant et
  après ces ajouts.

## 7. Reproductibilité

```
py construire_index_v7.py                      # écrit data/processed/v7 (≈ 4 min)
py construire_index_v7.py --sortie <dossier>   # construction isolée
```

Deux constructions indépendantes (`data/processed/v7_3_1_a` et `_b`) ont donné des fichiers identiques au bit près :

| Fichier | Empreinte SHA-256 (début) |
|---|---|
| Référentiel | `662cf196…` |
| Liens ROME | `530a9127…` |
| Index | `450da5c8…` |

Les statistiques et les contrôles sont identiques aussi. Les manifestes sont copiés dans `docs/preuves_v7/manifeste_v7.3.1_construction{1,2}.json`.

**Contrôles bloquants** :
- identifiants uniques et égaux à la source ;
- notions observées connues du référentiel ;
- codes ROME connus ;
- manifeste exigé au chargement (version du pipeline et du référentiel).

## 8. Évaluation

**Extraction sur CV fictifs**. La vérité de référence est rédigée avant l'exécution. Agrégation micro : somme des VP, FP et FN, puis ratios.

| CV | Précision | Rappel | F1 |
|---|---:|---:|---:|
| Trois CV historiques (ayant servi au réglage) | 0,974 | 0,760 | 0,854 |
| CV 04 inédit (chauffeur livreur, aucun réglage) | 0,857 | 0,375 | 0,522 |

Le permis CE, explicitement non détenu, n'est pas proposé. Résultats : `docs/demo/v7/evaluation_cv_v7_3_1.json`.

Règle de décompte (`notebooks/v7/evaluer_cv.py`) : une détection est un VP si son libellé contient une variante d'une
compétence attendue, sinon **neutre** si elle contient un terme de la liste `neutres` de la vérité, sinon FP ; les VP
comptent des notions attendues **distinctes** et les neutres sont hors métriques.
- Trois CV historiques : VP 38, FP 1, FN 12 (F1 85,4 %). CV 01 : 19 compétences affichées = 16 correspondances validant
  15 notions (« Anglais » et « Anglais professionnel » valident la même notion) + 3 neutres (Espagnol, Analyser les
  données de vente, Assurer le suivi de la qualité des données).
- CV 04 inédit : VP 6, FP 1, FN 10 (F1 52,2 %). 9 détections = 6 VP + 1 FP (Manutention) + 2 neutres (Conduite poids
  lourd, Anglais). Une saisie manuelle du candidat n'entre jamais dans ces mesures.

**Deux conventions d'évaluation, présentées côte à côte** (micro-F1) :

| Convention | CV 01 à 03 (réglage) | CV 04 (inédit) |
|---|---:|---:|
| Convention du projet (`notebooks/v7/evaluer_cv.py`, définie avant l'évaluation) | 85,4 % (P 97,4 %, R 76,0 %) | 52,2 % (P 85,7 %, R 37,5 %) |
| Protocole indépendant initial (égalité normalisée avec le libellé ou une variante fournie) | 72,9 % (P 76,1 %, R 70,0 %) | 32,0 % (P 44,4 %, R 25,0 %) |

Différences :
- **appariement** : le projet accepte une détection qui contient tous les mots d'une variante, dans n'importe quel ordre ;
  le protocole indépendant exige l'égalité avec le libellé ou une variante ;
- **variantes** : normalisées par le projet (accents, casse, pluriels) ; utilisées telles que fournies par le protocole ;
- **neutralisation** : le projet sort des métriques les détections plausibles listées comme « neutres » ; le protocole
  les compte en faux positifs ;
- **redondances** : le projet compte des notions attendues distinctes (deux sorties pour une même notion ne créent pas de
  faux positif) ; le protocole impose une sortie par notion ;
- **effet** : la convention du projet relève la précision (neutres et redondances hors FP) et le rappel (correspondances
  par inclusion) ; les deux conventions sont explicables, aucune n'est une erreur de calcul.

Les quatre CV réunis donnent, selon la convention du projet, VP 44, FP 2, FN 22 (F1 78,6 %). Ces résultats portent sur
quatre CV fictifs, dont trois ont servi au réglage : ils ne démontrent aucune généralisation aux CV réels.

**Comparaison des moteurs sur 13 profils** (65 recommandations par moteur) : `docs/preuves_v7/comparaison_top5.csv` et `comparaison_mesures.json`.

**Grille d'annotation** (`notebooks/v7/comparer_variantes.py`) : 180 recommandations initiales = V6 (13 × 5 = 65) + V7.3.1 (65) + variante « ancrée » (10 profils historiques × 5 = 50). Cette variante est produite par un script du laboratoire de l'audit indépendant (méthode `ancre`, fichier `classements.csv`), conservé hors du dépôt et lue par `comparer_variantes.py`. Après regroupement des recommandations communes à plusieurs variantes (43), la grille compte **137 couples profil-offre distincts** ; la clé `grille_cle.csv` indique les variantes de chaque ligne. La grille de 102 recommandations de l'audit indépendant relève d'un autre périmètre et reste conservée dans son dossier.

| Indicateur automatique | V6 | V7.3.1 |
|---|---:|---:|
| Critères obligatoires respectés | 65 | 65 |
| Correspondance lexicale avec le métier | 54 | 55 |
| Offres avec compétences observées | 56 | 62 |

Ces indicateurs ne mesurent **pas** la pertinence.

La grille anonymisée (`grille_annotation.csv`, note de 0 à 3, moteur et score masqués, clé séparée) attend une annotation humaine. La précision@5 et le nDCG@5 ne seront calculés qu'avec ces notes.

## 9. Limites

- Les règles linguistiques ne couvrent pas toutes les formulations. Le rappel sur le CV inédit est faible (0,375).
- Aucune évaluation humaine indépendante des recommandations n'a été faite.
- Le référentiel ROME est générique, et les formes nominales restent des indices.
- Deux plafonds de 20 000 offres (`LIMITE_V7`, précaution de performance, aucun seuil mesuré) :
  - la requête MongoDB renvoie au plus 20 000 offres, les plus récentes d'abord ; le dépassement est signalé (`preselection_tronquee`, « présélection plafonnée » sur le site) ;
  - sans métier, la liste d'identifiants trouvés par les compétences est coupée à 20 000 **dans l'ordre alphabétique des identifiants**, sans signalement (anomalie connue, `docs/limites_projet.md`).

**Présélection et troncature (mesures de l'audit indépendant)** — deux mécanismes distincts :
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

- Le matching ne regroupe pas les annonces similaires : deux offres d'un même groupe (`groupe_similaire`) peuvent figurer dans le même top 5.
- L'index se charge en mémoire au démarrage de l'API : préchargement par le lanceur et état visible via `/api/v7/etat`.
