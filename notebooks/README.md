# Analyses exploratoires et preuves de contrôle

Scripts d'analyse ponctuelle, **hors pipeline** : ils lisent les données sans jamais les modifier
et n'écrivent aucun fichier (leurs résultats s'affichent dans le terminal). Ils servent à comprendre
une source avant d'écrire ses règles de nettoyage, puis à prouver que le résultat est exact.

Tous sont conservés **tels qu'ils ont été exécutés le 25/11/2026** (copies vérifiées à l'identique par
empreinte SHA-256). Ils se lancent depuis le dossier du projet ; `-I` lance Python en mode isolé,
recommandé pour lire un fichier téléchargé.

## 1. Profilage d'une source (avant d'écrire les règles)

| Script | Rôle | Lancement |
| --- | --- | --- |
| `profil_source.py` | Profil générique d'un CSV : BOM, encodage lisible, séparateur, nombre de lignes et de colonnes, lignes identiques, puis pour chaque colonne le taux de remplissage, le nombre de valeurs distinctes et 3 exemples | `py -I notebooks\profil_source.py <chemin du CSV>` |
| `profil_region_idf.py` | Compléments sur le fichier Région Île-de-France : plage des dates, valeurs de `Localisation`, `Entité`, `Type de contrat`, `Catégorie`, `Filière`, remplissage de la ville combinée, montants en euros dans les textes, colonnes contenant des liens | `py -I notebooks\profil_region_idf.py <chemin du CSV>` |

Exécutés sur `Downloads\offres-emploi-region-iledefrance.csv`, copié ensuite dans
`data/raw/region_idf__2026-11-24.csv`.

## 2. Contrôles après transformation (données réelles)

| Script | Rôle | Lancement |
| --- | --- | --- |
| `audit_region_idf.py` | Offres de même titre et même date (candidats doublons) ; complétude avant / après transformation | `py -I notebooks\audit_region_idf.py data\raw\region_idf__2026-11-24.csv data\processed\offres_clean.csv` |
| `controle_exactitude_region_idf.py` | Compare ligne à ligne le fichier brut, les offres propres et MongoDB : mêmes offres, dates identiques, ville vide exactement quand la source n'en donne pas, code postal cohérent avec le département, correspondance des contrats, exemples avant / après, valeurs `null` dans MongoDB. Lit la base `work_repere` à l'adresse `mongodb://localhost:27017` (écrite dans le script) | `py -I notebooks\controle_exactitude_region_idf.py data\raw\region_idf__2026-11-24.csv data\processed\offres_clean.csv` |

## 3. Preuve de non-régression de la démonstration (changement de la règle de doublons)

Avant de modifier la règle 2 des doublons et l'échantillon, les résultats de la démonstration ont été
photographiés dans `preuves_regle_doublons/reference_demo/` (sortie du pipeline, offres propres,
offres supprimées, 6 KPI). Après modification, ils ont été comparés fichier par fichier.

| Élément | Rôle | Lancement |
| --- | --- | --- |
| `preuves_regle_doublons/reference_demo/` | Photo de la démonstration **avant** modification (KPI, offres propres, offres supprimées). La sortie du pipeline y est publiée en version anonymisée, `sortie_anonymisee.txt` (voir plus bas) | — |
| `comparer_demo_avant_apres.py` | Compare la référence et la démonstration actuelle : chaque KPI, puis les offres propres (identifiants, colonnes, contenu) ; affiche les offres supprimées et `doublon_de` | `py -I notebooks\comparer_demo_avant_apres.py notebooks\preuves_regle_doublons\reference_demo data\processed\sample` |
| `comparer_demo_kpi_avant_apres.py` | Même comparaison des KPI lorsque des colonnes ont été ajoutées : compare les colonnes d'origine et liste les colonnes et fichiers nouveaux | `py -I notebooks\comparer_demo_kpi_avant_apres.py notebooks\preuves_regle_doublons\reference_demo data\processed\sample` |
| `preuves_regle_doublons/lancer_demo_sortie_25-11.txt` | Sortie complète de `lancer_demo.ps1` après modification. **Conservé en local seulement** (exclu de Git : contient les adresses IP affichées par Streamlit) | — |

Ces comparaisons portent sur des données synthétiques de test. Relancées aujourd'hui, elles décrivent
l'écart entre la référence du 25/11 et l'état actuel du code, qui peut avoir évolué depuis. Par exemple,
`comparer_demo_avant_apres.py` indique « identique : False » pour `offres_par_contrat` et
`salaire_par_metier`, qui ont reçu depuis deux colonnes de dénominateur ; `comparer_demo_kpi_avant_apres.py`
confirme que leurs valeurs d'origine sont inchangées.

## Éléments anonymisés ou conservés en local

| Fichier | Publié ? | Raison | Ce qui a été fait |
| --- | --- | --- | --- |
| `preuves_regle_doublons/reference_demo/sortie.txt` | Non (local) | Contient le chemin complet du dossier, donc le nom d'utilisateur Windows | Copie publiée : `sortie_anonymisee.txt` |
| `preuves_regle_doublons/reference_demo/sortie_anonymisee.txt` | Oui | — | Créée par `anonymiser_sortie.py` : seules 2 lignes sur 85 changent (lignes 4 et 62), où le chemin du projet devient `<DOSSIER_PROJET>` ; tous les nombres, résultats et métriques sont identiques à l'original |
| `preuves_regle_doublons/lancer_demo_sortie_25-11.txt` | Non (local) | Contient les adresses IP locale et publique affichées par Streamlit | Non publié |

Les scripts de comparaison ne lisent pas `sortie.txt` : l'anonymisation ne change rien à leur exécution.
Les fins de ligne de la copie sont au format `LF` ; l'original peut être en `CRLF`.

Pour recréer la copie anonymisée à partir de l'original :
`py -I notebooks\anonymiser_sortie.py notebooks\preuves_regle_doublons\reference_demo\sortie.txt notebooks\preuves_regle_doublons\reference_demo\sortie_anonymisee.txt`

## Rapport d'exploration du pipeline

Distinct de ces scripts : `src/01_exploration.py` écrit `exploration.md` (profil des données brutes) et
`src/02_nettoyage.py` écrit `rapport_nettoyage.md` (ce que le nettoyage a fait, dont les doublons supprimés
par règle), dans le dossier des données traitées (`data/processed/` pour les données réelles,
`data/processed/sample/` pour la démonstration). Ces fichiers sont régénérés à chaque exécution et ne sont
pas versionnés.
