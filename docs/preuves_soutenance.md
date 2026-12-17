# Chiffres de référence, preuves et démonstrations

Chaque chiffre est relié à sa méthode et à sa preuve. Statuts : **Vérifié** (recalculé sur l'état actuel du projet),
**Expérimental** (mesuré sur un prototype non intégré au score), **Historique** (bilan antérieur, non recalculé),
**Non confirmé**.

## 1. Chiffres

| Chiffre | Valeur | Périmètre | Méthode de calcul | Preuve | Statut |
| --- | --- | --- | --- | --- | --- |
| Offres du corpus | 340 311 | collection `offres` | comptage MongoDB | `notebooks/controle_concordance_powerbi.py` | Vérifié |
| Offres par source | 327 400 / 12 767 / 144 | Choisir le Service Public / La Bonne Alternance / Région IDF | `$group` par source | idem | Vérifié |
| Sources | 5 étudiées, 3 dans le corpus | fournisseurs d'offres | inventaire des collectes | `docs/sources_donnees.md` (« Sources étudiées ») | Vérifié |
| Fiches métiers ROME | 1 923 | référentiel v62 | comptage `rome_fiches` | `docs/sources_donnees.md` | Vérifié |
| Appellations ROME | 14 330 codes OGR, 14 325 libellés servis | référentiel v62 | 5 paires de codes au même libellé dans la même fiche, fusionnées | `docs/api.md` | Vérifié |
| Offres avec code ROME natif | 12 767 (702 codes) | La Bonne Alternance | champ `code_rome` | `/api/couverture-rome` | Vérifié |
| Offres avec code ROME déduit | 16 834 (33 codes) | CSP 16 828, IDF 6 | table de correspondances v3 | idem | Vérifié |
| Offres rattachées au ROME | 29 601 (8,7 %), 724 codes distincts, 11 communs | union natif + déduit | une offre comptée une fois | idem | Vérifié |
| Offres avec description | 19 973 | CSP 7 062, LBA 12 767, IDF 144 | description non vide | requête MongoDB du 16/12 | Vérifié |
| Offres sans lien d'origine | 327 546 | CSP 327 400, IDF 144, LBA 2 | `url_offre` vide | idem | Vérifié |
| Sans région | 4 555 = 486 + 4 069 | 486 collectivités d'outre-mer (légitime), 4 069 sans lieu (données manquantes) ; 15 offres corses avec région sans département (limite d'extraction 20xxx) | requête MongoDB | `docs/limites_projet.md` | Vérifié |
| Concordance des indicateurs | 976 indicateurs, 0 écart | Parquet, MongoDB, Power BI (+ 88 valeurs comparables provenant de trois fichiers KPI) | recalcul indépendant par système | `controle_concordance_powerbi.py` + `data/processed/controle_powerbi_rome_v3_2026-12-15.csv` | Vérifié |
| Mise en page Power BI | 6 → 0 chevauchements, 42 visuels revus, 6 en-têtes de page | 6 pages du rapport | diagnostic PBIR + contrôle à l'écran dans Desktop | `notebooks/diagnostic_powerbi_mise_en_page.py`, `powerbi/mise_en_page.py --verifier`, captures Power BI | Vérifié |
| Responsive du site | 0 débordement horizontal sur 91 combinaisons | 13 pages × 7 largeurs (320 à 1920 px) | mesure `scrollWidth` dans un navigateur sans interface | recette locale de finalisation | Vérifié |
| Détection de compétences, périmètre identique (descriptions) | 12 282 / 19 973 = 61,49 % (dictionnaire historique) → 18 028 / 19 973 = 90,26 % (V7.3.1) ; +28,77 points ; +46,78 % d'offres (5 746 de plus) | 19 973 offres à description non vide | une offre comptée si au moins une compétence est détectée dans sa description | manifeste V7.3.1 (`offres_avec_description`) ; `docs/matching_v7.md` §5 | Vérifié (couverture de détection, pas précision) |
| Offres enrichies V7.3.1, intitulés compris | 51 878 (dont 33 850 par le seul intitulé) | 340 311 offres | au moins une notion citée dans l'intitulé ou la description | manifeste V7.3.1 | Vérifié ; non comparable aux 12 282 (sources textuelles différentes) |
| Annonces similaires regroupées | 4 981 offres de La Bonne Alternance (39,0 % de la source) appartiennent à 1 367 groupes d'annonces similaires ; le regroupement analytique réduit le décompte de 3 614 unités (28,3 % des offres de la source) ; 340 311 − 3 614 = 336 697 annonces distinctes | La Bonne Alternance | clé titre + entreprise + adresse normalisés | mesure DAX `Annonces distinctes après regroupement` | Vérifié ; le matching ne les regroupe pas |
| Concordance (bilan antérieur) | 1 118 (926 historiques + 192 ROME) | autre périmètre de contrôle | bilan de séance | journal du projet | Historique |
| Concordance des routes du site | 23 contrôles, 0 écart | routes ajoutées | comparaison aux indicateurs validés | `notebooks/controle_api_extensions.py` | Vérifié |
| Tests automatisés | 408 réussis sur le poste de développement (version finale, dont 7 contrôles statiques de l'espace candidat), 1 avertissement (dates volontairement illisibles d'un test) ; 399 réussis et 2 ignorés dans une copie de livraison sans sauvegarde Power BI locale (version 68fc65b) ; 391 réussis et 1 ignoré dans l'environnement isolé de l'audit indépendant, sur une version antérieure (parseur Microsoft TMDL indisponible) | suite `tests/` (sans appel externe) | `py -m pytest -q` | sortie de la commande | Vérifié |
| Non-régression API | 10 requêtes identiques ; 3 matching au top 5 identique | API du commit `d7989d9` contre API actuelle, base réelle | réponses comparées | journal technique | Vérifié |
| Présélection CDI seul | 21 → 770 offres examinées | CDI actifs ou au statut inconnu ; 4 846 CDI tous statuts | code avant/après, MongoDB | `docs/matching.md` §9 | Vérifié |
| Pluriel « infirmiers » | 9 → 1 271 offres examinées | métier seul | idem | idem | Vérifié |
| Compétences transversales seules | 5 offres à 100 % → 0 | sans métier | idem | idem | Vérifié |
| Comparaison de variantes (repère lexical /50) | historique 45, corrigé 43, TF-IDF 40, BM25 32, hybride 42, ancré 50 | 10 profils × top 5, 62 852 offres actives ou au statut inconnu | intitulé conforme à une expression du profil | `notebooks/matching_lab/comparaison.py` | Expérimental (l'ancré est en partie circulaire ; pas de Precision@5) |
| Lexique | 22 → 73 notions | dictionnaire des annonces → lexique expérimental | règles par expression | `src/lexique_metiers.py` | Expérimental |
| Effet du lexique sur les descriptions | +2 574 offres avec au moins une notion, −43 après règles de contexte ; 12 282 → 14 813 | 19 973 descriptions | détection avant/après | `notebooks/matching_lab/detection.py` (rejoué : identique) | Expérimental (couverture, pas pertinence) |
| Extraction du CV fictif | 12/12 compétences, 0/3 notion piège, métier M1213 | un CV fictif structuré | corrigé établi avant lecture | `docs/demo/`, `tests/test_cv.py` | Vérifié (test contrôlé, pas une précision générale) |
| Route qualité | 14 302 ms → 3 712 ms (premier appel), 4 ms en cache | une mesure chacune | chronométrage après redémarrage | `docs/api.md` | Vérifié (mesures uniques, pas un banc d'essai) |
| Référentiel V7 | 35 239 notions, 29 244 détectables, 41 820 alias | 22 historiques + 51 lexique + ROME v62 (savoirs, compétences hors macro) | construction déterministe | `docs/matching_v7.md`, manifeste | Vérifié |
| Liens ROME → notion | 88 157 | 107 575 liens savoirs et savoir-faire − 19 380 macro − 38 doublons | lecture des CSV ROME | `docs/matching_v7.md` §2 | Vérifié |
| Offres enrichies V7.3.1 | 51 878 (V7.3 : 68 319) | 340 311 offres | au moins une notion citée | `docs/preuves_v7/manifeste_v7.3.1_construction1.json` | Expérimental |
| Reproductibilité de l'index V7 | 2 constructions, empreintes identiques | référentiel, liens, index | SHA-256 des fichiers et du contenu | manifestes construction 1 et 2 | Vérifié |
| Extraction CV V7 (3 CV de réglage) | P 0,974, R 0,76, F1 0,854 (convention du projet) ; F1 0,729 (protocole indépendant initial) | CV fictifs 01 à 03 | agrégation micro, vérité figée avant exécution | `docs/demo/v7/evaluation_cv_v7_3_1.json` | Expérimental |
| Extraction CV V7 (CV inédit) | P 0,857, R 0,375, F1 0,522 (convention du projet) ; F1 0,320 (protocole indépendant initial) | CV fictif 04, aucune règle réglée dessus | idem | idem, `docs/preuves_v7/cv04_fige_avant_evaluation.sha256` | Expérimental |
| Négations dans le corpus | 23 occurrences : 14 justifiées, 9 retirent des détections fausses, 0 à tort | 19 973 descriptions | relecture assistée, non indépendante | `docs/preuves_v7/echantillon_negations.csv` | Expérimental |
| Formes nominales sur intitulé | 100/100 erronées | échantillon (graine 20261216) de 4 052 offres | relecture assistée | `docs/preuves_v7/echantillon_formes_nominales.csv` | Expérimental |
| Fiche ROME muette | 50 → 56,2 (= aucune information) | cas contrôlé, profil « Python » | moteur V7.3 contre V7.3.1 | `docs/preuves_v7/sensibilite_scoring.csv` | Vérifié |
| Comparaison des moteurs (repère lexical /65) | V6 54, V7.3.1 55 | 13 profils × top 5 | indicateur automatique, pas la pertinence | `docs/preuves_v7/comparaison_mesures.json` | Expérimental |
| Disponibilité de la V7 à froid | 8,9 / 9,8 / 11,0 s (min / médiane / max, 5 essais) ; matching V7 à chaud 2,9 s (médiane) | poste de développement, port 8002 | chronométrage | `docs/preuves_v7/performances.json` | Vérifié |
| Exemple de score Data Engineer | 92,9 | CV fictif 01, rang 1 | (0,35 × 1 + 0,35 × 6/7) / 0,70 | `docs/preuves_v7/exemples_score.json` | Vérifié |

À ne pas dire : « la V7 est plus pertinente que la V6 » (aucune annotation humaine) ; « le matching est 232 % meilleur » (22 → 73 notions mesure un vocabulaire), « 100 % de précision »
(un seul CV fictif), « probabilité d'embauche » (le score mesure une compatibilité avec des critères).

## 2. Démonstrations (aucun appel à un service externe)

Prérequis : MongoDB local démarré, base `work_repere` chargée ; double-clic sur `WORKREPERE.bat` (ou
`powershell -ExecutionPolicy Bypass -File .\lancer_site.ps1`) ; le navigateur s'ouvre sur `http://127.0.0.1:8080`.
Secours général : captures du site (recette) et de Power BI ; API seule sur `http://127.0.0.1:8000/docs`.

| Démonstration | Étapes | Résultat attendu | Durée | Risque et secours |
| --- | --- | --- | --- | --- |
| 1. Explorer les offres | Accueil → « Quoi ? » `infirmier`, « Où ? » Bretagne → Rechercher → ouvrir une offre | liste filtrée, fiche avec statut à la date de la source, lien d'origine si disponible | 2 min | API arrêtée : message « injoignable », relancer `WORKREPERE.bat` |
| 2. Catalogue ROME | Métiers → rechercher `fauconnier` → fiche A1508 → appellations | fiche trouvée par appellation ; offres natives et déduites distinguées | 2 min | captures 06 et 07 |
| 3. CV et recommandations | Mon matching → « Partir de mon CV » → `docs/demo/CV_fictif_assistant_comptable.pdf` → Lire mon CV → Reporter dans le formulaire → corriger (ex. région) → Calculer → ouvrir « Détail du score » → Voir l'offre | métier M1213 proposé, 3 compétences utilisables et 9 hors score, recommandations d'assistant comptable avec explication | 4 min | PDF refusé : montrer la saisie manuelle (métier `assistant comptable`, Excel) |
| 4. Observatoire Power BI | ouvrir `powerbi/projet/WORKREPERE.pbip` → Vue d'ensemble, Territoires, Métiers et compétences, Métiers ROME, Qualité, Contrôle ; filtre Source = La Bonne Alternance sur « Métiers et compétences » | indicateurs et filtres ; 65,8 % d'offres avec compétence sous le filtre LBA ; page Contrôle alignée sur la concordance | 3 min | captures `FINALISATION_POWERBI_WORKREPERE/Captures_PowerBI/` et export PDF |
| 5. Fiabilité | `py -m pytest -q` ; `py -I -B notebooks/controle_concordance_powerbi.py data/processed/controle_powerbi_rome_v3_2026-12-15.csv` ; montrer le cas CDI (21 → 770) dans `docs/matching.md` §9 | 392 tests réussis ; « CONCORDANCE COMPLÈTE » | 2 min | sorties enregistrées |
