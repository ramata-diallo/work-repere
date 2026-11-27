# Analyses exploratoires et preuves de contrôle

Scripts d'analyse ponctuelle, **hors pipeline** : ils lisent les données sans jamais les modifier
et n'écrivent aucun fichier (leurs résultats s'affichent dans le terminal). Ils servent à comprendre
une source avant d'écrire ses règles de nettoyage, puis à prouver que le résultat est exact.
Seul le banc de mesure de l'interface (section 4) écrit des fichiers, uniquement dans `data/processed/`.

Les scripts des sections 1 à 3 sont conservés **tels qu'ils ont été exécutés le 25/11/2026** (copies vérifiées à l'identique par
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

## 4. Banc de mesure de l'interface Streamlit (navigateur)

`banc_streamlit_chrome.py` est la copie, identique octet pour octet (même empreinte SHA-256), du banc
utilisé les 26 et 27/11/2026 pour comparer l'interface avant et après la pagination. L'original reste
dans `data/processed/audit_navigateur_codex.py`, avec les journaux du serveur et les profils Chrome.

| Élément | Contenu |
| --- | --- |
| Fonctionnement | Lance un serveur Streamlit sur `127.0.0.1` (port libre), puis Google Chrome sans fenêtre (`--headless=new`), piloté par le protocole DevTools. Chrome n'a accès qu'à la machine locale (`--host-resolver-rules`). Mesure l'apparition des 4 indicateurs et des tableaux, et le RSS du seul processus Streamlit (via `psutil`). |
| Modes | `avant` (version du 3ᵉ commit : premier affichage, affichage suivant, recherche « cuisinier ») ; `apres` (version paginée : en plus, navigation entre pages, filtre Métier, combinaison avec Source, réinitialisation) ; `verifier` (filtre Métier seul, fenêtre de 1 440 × 900) ; `controle` (accepté par la ligne de commande, sans traitement propre : seulement les deux affichages). |
| Lancement | Depuis le dossier du projet : `py notebooks\banc_streamlit_chrome.py apres <libellé>` (options `--db` et `--processed`). |
| Fichiers écrits | `data/processed/audit_streamlit_<libellé>.log` (journal du serveur) et un profil Chrome `data/processed/audit_chrome_<code>/`, exclus de Git. |
| Prérequis | MongoDB local ; Google Chrome à l'emplacement `C:\Program Files\Google\Chrome\Application\chrome.exe` (écrit dans le script) ; dépendances de `requirements-audit.txt` : `py -m pip install -r notebooks\requirements-audit.txt`. |

Limites de preuve :

- Les mesures (durées, RSS) ont été **affichées dans le terminal** et ne sont pas enregistrées dans un
  fichier. Les journaux du serveur conservés ne les contiennent pas. Les valeurs retenues figurent dans
  `docs/limites_projet.md`, avec leurs limites méthodologiques.
- Portabilité : le chemin de Google Chrome est écrit en dur pour Windows
  (`C:\Program Files\Google\Chrome\Application\chrome.exe`). Sur un autre poste ou un autre système, le
  banc ne démarre pas sans modifier ce chemin. Il suppose aussi un lancement depuis le dossier du projet.
- Le mode `avant` suppose la version de l'interface du 3ᵉ commit. Un passage unique a été mesuré par
  version ; la reproductibilité reste à établir.
- Le contrôle de sécurité de la copie porte sur : aucune adresse ni ressource externe, aucun
  identifiant, port de débogage limité à `127.0.0.1`, écritures limitées à `data/processed/`.

## 5. La Bonne Alternance

| Script | Rôle | Lancement |
| --- | --- | --- |
| `profil_la_bonne_alternance.py` | Profil en lecture seule de l'export JSON (lecture en flux) : volumes, sous-sources, offres et recruteurs, statuts, identifiants, annonces similaires, géographie, codes ROME, contrats, diplômes, dates, liens, complétude par champ, repérage approximatif des coordonnées. Périmètre `tous`, `offres` ou `recruteurs`. Écrit un rapport JSON (à placer dans `data/processed/`, exclu de Git : il contient des exemples de valeurs). | `py -I notebooks\profil_la_bonne_alternance.py <export_offres.json> data\processed\profil_lba.json offres` |
| `controle_exactitude_la_bonne_alternance.py` | Relit le fichier brut avec un code indépendant du pipeline et le compare aux offres propres (Parquet et CSV) et à MongoDB : identifiants, recruteurs exclus, champs collectés, dates, liens, coordonnées masquées, non-régression des sources précédentes. N'affiche que des comptes. | voir l'en-tête du script |

Ces deux scripts écrivent ou lisent des fichiers de `data/processed/` ; ils n'écrivent jamais dans `data/raw/`.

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
