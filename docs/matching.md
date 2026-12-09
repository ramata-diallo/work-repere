# Moteur de recommandation (matching) — WORKREPÈRE

Code : `src/matching.py` · Tests : `tests/test_matching.py` (23 tests) · Mesures : `notebooks/mesurer_matching.py`.
Le moteur est en Python, indépendant de Power BI : Power BI décrit le corpus (indicateurs agrégés), le moteur compare
un profil à des offres une par une. Il ne s'agit pas d'un modèle appris sur des données : c'est un
**score déterministe et explicable**, fondé sur des règles et des pondérations écrites à la main.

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

Les offres **expirées à la date de référence de leur source** ne sont jamais recommandées. Les offres au statut inconnu
(17 241 offres CSP, 54 LBA et toute la source Région Île-de-France) sont recommandables mais signalées « statut inconnu ». Une offre « active » l'est
à la date de référence de sa source (CSP 22/11/2026, La Bonne Alternance 26/11/2026), pas aujourd'hui.

## 6. Compétences : ce qui est comparé

| Nature | Utilisée dans le score | Disponible |
| --- | --- | --- |
| Compétences détectées dans l'annonce (dictionnaire fermé, 22 entrées) | Oui | 12 282 offres sur 340 311 |
| Compétences associées à un métier dans le référentiel ROME | Non (ce ne sont pas des exigences du recruteur) | Non : fichier officiel non téléchargé |
| Compétences déduites par rapprochement | Non | — |
| Compétences déclarées par le candidat | Oui | Saisie du profil |

## 7. Présélection dans MongoDB et performances

Le corpus n'est jamais chargé en entier : une requête MongoDB, construite côté serveur, présélectionne au plus 5 000
offres non expirées liées au critère le plus sélectif (mots du métier dans l'intitulé ou le métier source, insensibles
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
