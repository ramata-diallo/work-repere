# Moteur de recommandation (matching) — WORKREPÈRE

Code : `src/matching.py` · Tests : `tests/test_matching.py` (23 tests) · Mesures : `notebooks/mesurer_matching.py`.
Le moteur est en Python, indépendant de Power BI : Power BI décrit le corpus (indicateurs agrégés), le moteur compare
un profil à des offres une par une. Il ne s'agit pas d'un modèle appris sur des données : c'est un
**score déterministe et explicable**, fondé sur des règles et des pondérations écrites à la main.

Ce document décrit le moteur standard (V6, historique), qui reste disponible. Le moteur enrichi (V7.3.1, sélectionné par défaut dans l'interface, référentiel ROME,
mêmes pondérations, état de chaque compétence) est décrit dans `docs/matching_v7.md`.

## 1. Profil candidat

| Champ | Type | Rôle |
| --- | --- | --- |
| `metier` | texte (100 caractères max.) | Métier recherché ; comparé à l'intitulé et au métier de l'offre |
| `competences` | liste fermée (22 compétences du dictionnaire `src/competences.py`) | Comparées aux compétences **détectées** dans l'annonce |
| `departement`, `region` | code (01–95, 2A, 2B, 971–976), texte | Localisation souhaitée |
| `contrat` | CDI, CDD, Alternance, Stage, Freelance, Intérim, Autre | Contrat souhaité |
| `contrat_obligatoire`, `region_obligatoire` | booléens | Transforment la préférence en **filtre éliminatoire** |
| `actives_seulement` | booléen | Exclut aussi les offres au statut inconnu |

Aucun attribut personnel (nom, âge, sexe, nationalité, adresse) n'existe dans le profil ; un champ inattendu est
refusé par l'API. Le profil n'est ni enregistré en base, ni journalisé. Un profil sans aucun critère, ou contradictoire
(contrat obligatoire sans contrat, région obligatoire sans région), est refusé : aucun score artificiel n'est produit.

## 2. Critères, scores et pondérations

| Critère | Poids | Score du critère (0 à 1) | Non évaluable si |
| --- | --- | --- | --- |
| Métier | 0,35 | part des mots du métier recherché présents dans l'intitulé, le métier source ou le métier ROME (sans accents ni casse, mots vides retirés) | l'offre n'a ni intitulé ni métier |
| Compétences | 0,35 | compétences communes ÷ compétences détectées dans l'annonce | aucune compétence détectée dans l'annonce |
| Localisation | 0,20 | 1 même département (ou même région si seule la région est demandée) ; 0,6 même région, autre département ; 0 ailleurs | l'offre n'a pas l'information comparable |
| Contrat | 0,10 | 1 identique ; 0 différent | contrat non renseigné dans l'offre |

Justification des poids (centralisés dans `POIDS`) : le métier et les compétences décrivent le poste lui-même ; la
localisation conditionne la faisabilité ; le contrat pèse peu car il n'est renseigné que pour 8 % des offres CSP. Aucun
salaire n'entre dans le score : aucune offre du corpus n'a de salaire exploitable.

## 3. Formules

Pour les critères **demandés** par le candidat :

- **Compatibilité** = Σ (poids × score) ÷ Σ poids, sur les seuls critères **évaluables** ;
- **Couverture** = Σ poids des critères évaluables ÷ Σ poids des critères demandés ;
- **Score ajusté** (classement) = compatibilité × (0,5 + 0,5 × couverture).

Une information absente de l'annonce ne pénalise pas le candidat et n'améliore pas son score : le critère sort du
calcul de compatibilité et fait baisser la couverture. Le score ajusté évite qu'une offre parfaite sur un seul critère
domine une offre un peu moins compatible mais mieux renseignée (test `test_score_eleve_sur_peu_de_criteres_ne_domine_pas_toujours`).

**Départage** (déterministe) : score ajusté décroissant, couverture décroissante, date de publication la plus récente,
identifiant croissant. Le résultat ne dépend pas de l'ordre des offres en entrée (test de stabilité).

## 4. Exemple complet (calcul vérifié par `test_calcul_detaille_verifiable_a_la_main`)

Profil fictif : métier « développeur python », compétences Python et SQL, département 75, région Île-de-France, contrat CDI.
Offre fictive : « Développeur Java », compétences détectées Python et Git, département 92, Île-de-France, CDI.

| Critère | Comparaison | Score | Poids | Points |
| --- | --- | --- | --- | --- |
| Métier | « developpeur » trouvé, « python » absent de l'intitulé : 1 mot sur 2 | 0,5 | 0,35 | 0,175 |
| Compétences | détectées : Python, Git ; communes : Python → 1 sur 2 | 0,5 | 0,35 | 0,175 |
| Localisation | 92 ≠ 75, même région | 0,6 | 0,20 | 0,120 |
| Contrat | CDI = CDI | 1 | 0,10 | 0,100 |
| **Total** | | | **1,00** | **0,570** |

Compatibilité = 0,570 ÷ 1,00 = **57/100** ; couverture = 100 % ; score ajusté = 57 × (0,5 + 0,5 × 1) = **57**.
Explication affichée : « Compatibilité 57/100, calculée sur 100 % (pondérés) des critères demandés. Compétences
communes : Python. Compétences citées par l'annonce que vous n'avez pas indiquées : Git. Statut : active… ».

Même profil, offre sans contrat renseigné et parfaite ailleurs : compatibilité 100 (sur 0,90 de poids), couverture
90 %, score ajusté 100 × (0,5 + 0,45) = 95.

## 5. Statut des offres

Les offres **hors période à la date de référence de leur source** ne sont jamais recommandées. Les offres au statut inconnu
(17 241 offres CSP, 54 LBA et toute la source Région Île-de-France) sont recommandables mais signalées « statut inconnu ». Une offre « active » l'est
à la date de référence de sa source (CSP 22/11/2026, La Bonne Alternance 26/11/2026), pas aujourd'hui.

## 6. Compétences : ce qui est comparé

| Nature | Utilisée dans le score | Disponible |
| --- | --- | --- |
| Compétences détectées dans l'annonce (dictionnaire fermé, 22 entrées) | Oui | 12 282 offres sur 340 311 |
| Compétences associées à un métier dans le référentiel ROME | Non (ce ne sont pas des exigences du recruteur) | Oui (collection `rome_fiches`, affichage seulement) |
| Compétences déduites par rapprochement | Non | — |
| Compétences déclarées par le candidat | Oui | Saisie du profil |

## 7. Présélection dans MongoDB et performances

Le corpus n'est jamais chargé en entier : une requête MongoDB, construite côté serveur, présélectionne au plus 5 000
offres actives ou au statut inconnu liées au critère le plus sélectif (mots du métier dans l'intitulé ou le métier source, insensibles
aux accents ; à défaut compétences ; à défaut lieu), triées par date. Les autres critères sont notés ensuite en Python.
Si plus de 5 000 offres correspondent, la présélection est tronquée et la réponse le signale (`preselection_tronquee`).

Mesures du 08/12/2026 (poste local, 340 311 offres, médiane de 5 exécutions, `notebooks/mesurer_matching.py` puis API) :

| Profil fictif | Offres examinées | Durée médiane |
| --- | --- | --- |
| Data à Paris (« analyste données ») | 334 (moteur) ; 635 (API, profil différent) | 1,6 s ; 3,4 s par l'API |
| Alternance cuisine en Bretagne, contrat obligatoire | 140 | 47 ms ; 90 ms par l'API |
| Reconversion administratif, actives seulement | 5 000 (tronquée) | 451 ms |

Durée maximale d'une présélection : 15 s, puis réponse 503 « précisez les critères ».

## 8. Limites

- Pas de vérité terrain : les tests prouvent que le calcul est **juste** (formules, cas limites), pas que les
  recommandations sont **pertinentes** pour un candidat réel. Une évaluation demanderait des jugements humains.
- Le métier est comparé par mots : « analyste données » rapproche des postes que la nomenclature CSP classe
  « Analyste de données financières » ; un synonyme absent (« data analyst ») n'est pas reconnu.
- Les compétences reposent sur un dictionnaire fermé de 22 entrées : 96 % des offres CSP n'en ont aucune détectée,
  le critère y est donc souvent non évaluable.
- Le corpus est dominé par la fonction publique : le moteur ne peut pas recommander ce qui n'est pas collecté.
- Recherche du métier par expression régulière : parcours de la collection, 1 à 4 s pour un métier fréquent.

## 9. Fiabilisation de la version V6 (corrections vérifiées)

Pondérations inchangées : métier 35, compétences 35, localisation 20, contrat 10 (`POIDS`). Les corrections portent
sur la sélection des offres et sur les cas où un score élevé n'était pas justifié.

| Défaut constaté sur la base réelle | Avant | Correction | Après |
| --- | --- | --- | --- |
| Contrat seul (CDI) : la présélection filtrait sur une région vide | 21 offres examinées (les CDI sans région) | présélection sur le contrat | 770 offres examinées (CDI actifs ou au statut inconnu) |
| Préfixe (« compt », « soign ») trouvé à la présélection, perdu au calcul | recommandations à 0 % | score proportionnel au préfixe (« compt » / « comptable » = 5/9) ; scores nuls exclus | aucune recommandation à 0 % |
| Département incompatible avec la région (75 + Bretagne) | offres d'Île-de-France à 100 % | profil refusé (422) avec message | contradiction signalée |
| Une compétence transversale suffisait sans métier | offres sans rapport à 100 % | sans métier, au moins une compétence commune non transversale (hors autonomie, communication, travail en équipe) | aucune recommandation, message « précisez le métier » |
| Pluriel ou féminin du métier (« infirmiers ») | 9 offres examinées | forme commune genre/nombre (« infirmières », « infirmiers » → « infirmier ») ; score plein seulement pour une autre forme du même mot | 1 271 offres examinées, comme « infirmier » |
| Collectivités d'outre-mer (977, 978, 986, 987, 988) | code refusé | codes acceptés seuls (pas de région) | 27 offres examinées pour 987 |
| Résultats d'un ancien profil affichés après changement de métier ; Effacer incomplet | anciens résultats visibles | résultats invalidés à chaque modification ; réponses obsolètes ignorées ; Effacer vide champs, cases et résultats | vérifié dans le navigateur |

Les chiffres « avant » ont été mesurés sur la base complète avec le code du commit `d7989d9`, les chiffres « après »
avec le code actuel (requêtes en lecture seule). Tests : `tests/test_matching_s13.py`.

### Évaluation comparative sur dix profils (prototype)

Script : `notebooks/matching_lab/comparaison.py` (offres actives ou au statut inconnu : 62 852 ; mêmes profils et mêmes données pour
chaque variante ; résultats reproduits à l'identique). Indicateur automatique : nombre d'intitulés, parmi les cinq
premiers, qui contiennent une expression attendue pour le profil (sur 50).

| Variante | Repère lexical (sur 50) | Remarque |
| --- | ---: | --- |
| Moteur historique (`d7989d9`) | 45 | |
| Moteur corrigé (version stable) | 43 | corrections ci-dessus ; écart d'un intitulé sur le profil Data |
| TF-IDF (mots et paires de mots, intitulé + description) | 40 | |
| BM25 | 32 | |
| Hybride (BM25 + appellations ROME + lexique 73 notions) | 42 | |
| Hybride ancré sur l'intitulé | 50 | départage par les mots du métier dans l'intitulé, proche du contrôle lui-même : score en partie circulaire |

Lecture : ce repère n'est pas une précision. Il vérifie seulement que l'intitulé ressemble au métier demandé, sans
juger l'adéquation réelle. La grille de relecture humaine préparée (`revue_anonyme.csv`) n'a pas été remplie : aucune
Precision@5 n'est calculée. **Décision** : le moteur corrigé reste la version en service ; le lexique et les variantes
lexicales restent un prototype documenté.

### Lexique multisectoriel expérimental (73 notions)

`src/lexique_metiers.py` : les 22 compétences du dictionnaire + 51 expressions métier (comptabilité, paie, accueil,
soins, restauration, vente, enseignement, transport, maintenance, données). Méthode : fréquence d'une expression dans
les descriptions d'un groupe de métiers comparée à sa fréquence globale (ex. « soins techniques » : 14 descriptions sur
166 dans le groupe infirmier, soit 8,4 %, contre 21 sur 19 973 dans tout le corpus décrit, soit 0,1 %). Sur les 19 973
descriptions, 2 574 offres gagnent au moins une notion et 43 perdent leur dernière détection après les règles de
contexte (« autonomie des patients », « tableau de service »). Ces effectifs mesurent une couverture, pas une
pertinence. Le lexique sert uniquement à proposer des compétences à partir d'un CV : les compétences des offres ne
sont pas recalculées (collection et pipeline inchangés).

## 10. Lecture du CV (proposition de profil)

`POST /api/profil/cv?format=pdf|docx|txt` (corps brut, 2 Mo au plus) ; code : `src/cv.py`.

- Lecture en mémoire sur le poste, sans bibliothèque ni service externe ; rien n'est écrit, journalisé ni renvoyé du
  texte brut. Coordonnées écartées ; aucune caractéristique personnelle (nom, âge, genre, photo) n'est extraite.
- Formats : PDF texte à polices standard, DOCX, TXT. Refus motivés : fichier vide, invalide, protégé, polices
  composites, PDF scanné (aucune reconnaissance d'image), plus de 5 pages. La saisie manuelle reste toujours possible.
- Propositions : métier (seulement une appellation ROME exacte et non ambiguë), compétences utilisables par le moteur
  (dictionnaire des annonces), autres notions repérées (hors score), formations et expériences (affichées pour
  contrôle ; le moteur ne les utilise pas, les sources ne les décrivent pas).
- L'utilisateur reporte, corrige ou ignore les propositions avant le calcul.
- Test contrôlé sur un CV fictif (`docs/demo/`, corrigé établi avant la lecture) : 12 compétences attendues sur 12,
  aucune des 3 notions pièges, métier reconnu (appellation ROME M1213). Résultat sur un seul document structuré :
  ce n'est pas une précision générale. Cas de robustesse : `tests/test_cv.py`.
