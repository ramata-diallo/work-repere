# Registre des anomalies de données

Comptes mesurés le 08/12/2026 sur `data/processed/offres_clean.parquet` (340 311 offres). Aucune anomalie n'est
corrigée en silence : chaque traitement est compté dans le rapport de nettoyage. Règles détaillées :
`docs/regles_nettoyage.md` ; limites : `docs/limites_projet.md`.

| Anomalie | Source(s) | Volume | Traitement | Conséquence pour l'affichage et le calcul |
| --- | --- | --- | --- | --- |
| Entités HTML dans les textes (`&amp;`, `&#39;`…) | La Bonne Alternance | 125 titres, 10 entreprises | décodées une fois au nettoyage ; données brutes et identifiants inchangés | aucune ; la clé de similarité utilise le texte décodé (7 rattachements de groupe modifiés) |
| Date de publication absente | La Bonne Alternance | 54 | conservée, `qualite_date_publication = absente` | exclue des courbes, comptée en Qualité |
| Date postérieure à la date de collecte | Région Île-de-France | 7 | conservée, qualifiée « postérieure à la collecte » | exclue des courbes, comptée en Qualité |
| Mois incomplets (mois de la collecte ou suivants) | toutes | 25 328 | `periode_incomplete = vrai` | exclues des courbes mensuelles |
| Statut actif / hors période inconnu | CSP, LBA, Région IDF | 17 241 + 54 + 144 | conservé vide | dénominateur « statut connu » ; recommandable, signalé |
| Région inconnue | CSP, LBA | 4 506 + 49 | conservée vide | dénominateur « région connue » ; localisation non évaluable dans le matching |
| Contrat non renseigné | CSP, Région IDF | 301 564 (CSP) + 139 (Région IDF) | conservé vide | part du contrat sur les offres au contrat connu ; critère non évaluable |
| Aucune compétence détectée | toutes | 328 029 | — (dictionnaire fermé) | part sur les offres avec compétence ; critère non évaluable |
| Annonces similaires | La Bonne Alternance | 4 981 offres en 1 367 groupes | regroupées, aucune supprimée | « annonces distinctes » : 336 697 |
| Employeur non renseigné | La Bonne Alternance | 386 | conservé vide | taux de remplissage en Qualité |
| Ville non renseignée | CSP, LBA, Région IDF | 12 538 + 75 + 55 | conservée vide | taux de remplissage en Qualité |
| Lien d'origine absent | CSP (toutes), Région IDF (toutes), LBA | 327 400 + 144 + 2 | conservé vide | la fiche n'affiche pas de lien |
| Description absente | CSP | 320 338 | conservée vide | la fiche n'affiche pas de description |

## Enrichissement ROME (14/12/2026)

| Anomalie | Source(s) | Volume | Traitement | Conséquence pour l'affichage et le calcul |
| --- | --- | --- | --- | --- |
| Libellé métier générique ou composé, sans métier ROME unique | CSP, Région IDF | 364 libellés « ambigus » à la première validation | aucun code déduit | offre comptée « sans ROME » ; couverture ROME affichée par source |
| Libellé rattaché à une fiche, mais offres hétérogènes (niveau ou domaine différents de la fiche) | CSP | 146 libellés validés le 12/12 puis retirés le 14/12 (84 468 offres) : « Responsable sectorielle / sectoriel » à la relecture des intitulés, puis 145 après relecture indépendante et mesure sur toutes les offres | passés en « ambigus », aucun code déduit (509 ambigus au total) | idem ; la version précédente de la table est archivée |
| Rattachement gardé au seul seuil lexical, mais métier non établi (spécialité classée ailleurs par le ROME, autre métier, intitulés non descriptifs) | CSP | 25 libellés retirés le 15/12 (24 938 offres) après contre-vérification indépendante (9 rejetés) et analyse métier de tous les intitulés (16 douteux) | passés en « ambigus », aucun code déduit (534 ambigus au total) ; aucun code de remplacement | règle de prudence documentée (`docs/regles_nettoyage.md`) ; décisions archivées par date |
| Libellé sans fiche ROME correspondante, ou propre à un autre secteur que celui des employeurs | CSP, Région IDF | 253 libellés « rejetés » | aucun code déduit | idem |
| Libellé « Non renseigné » | CSP | 1 libellé, 16 offres | « non résolu » | idem |
| Code natif et code déduit sur une même offre | — | 0 | contrôle bloquant (pipeline et non-régression) | couverture globale sans double compte |

## Anomalies hors données

| Anomalie | État |
| --- | --- |
| `powerbi/power_query.m` ne décrit plus le modèle (version préparatoire) | signalé dans l'en-tête du fichier ; le modèle de référence est le TMDL |
| Corpus non représentatif (96 % fonction publique) | limite documentée, rappelée par l'API et le tableau de bord |

## Anomalies du modèle Power BI (audit technique indépendant du 08/12/2026)

Corrections faites dans le modèle et les scripts de génération ; données, pipeline et MongoDB inchangés.
Résultats « avant » déduits de la sémantique DAX et des données. Résultats « après » mesurés le 08/12/2026 dans le
moteur de Power BI Desktop (export de la table `Controle` et requêtes DAX de lecture) : voir la validation ci-dessous.

| Anomalie | Cause | Impact | Correction | Preuves de non-régression |
| --- | --- | --- | --- | --- |
| Statuts comptés deux fois | `Offres[offre_active_au_fichier] = FALSE ()` : en DAX, BLANK = FALSE () est vrai | les 17 439 statuts inconnus comptés aussi « expirés » (294 898 au lieu de 277 459 ; somme des trois cartes 357 750) | comparaison stricte `==` dans `KEEPFILTERS ( FILTER ( ALL ( colonne ), … ) )` pour les trois catégories | tests de partition selon la sémantique TRUE/FALSE/BLANK ; familles de contrôle (écart de partition, par source, par segment, par région, par mois) |
| Libellé « expirées » inexact | la catégorie « faux » contient 277 422 fins de publication passées et 37 publications à venir (début 01/01/2027) | terminologie trompeuse | mesure, carte et documentation : « Hors période à la date de référence » (même libellé que le segment) | test de terminologie |
| Parts régionales > 100 % | numérateur sur toutes les offres, dénominateur sur les régions connues | ligne « Non renseignée » à 1,36 %, total 101,36 % | numérateur et dénominateur sur les offres à la région connue ; même règle pour les parts du contrat et du métier ROME | test numérateur = dénominateur ; somme des parts contrôlée (1 000 000 ppm) |
| Contrôle de concordance incomplet | la table `Controle` n'exportait ni les hors période, ni les inconnues, ni les mesures des cartes | le double comptage passait inaperçu | 40 indicateurs (44 blocs DAX ; 38 présents dans un export correct, les 2 gardes d'écart n'ayant aucune ligne) couvrant toutes les mesures des visuels, valeurs attendues recalculées sur le Parquet et dans MongoDB | test de couverture ; test montrant que l'ancienne table et l'ancienne sémantique sont refusées |
| Ville « renseignée » vide | 350 chaînes vides comptées par `NOT ISBLANK` | taux de remplissage de la ville légèrement surestimé | `LEN ( ville ) > 0`, comme le KPI Python | famille `taux_ville_ppm` |
| Deux cartes vides à l'ouverture | non confirmée : hauteur de 110 px pour un titre sur deux lignes (seules cartes non agrandies) ; les mesures ont des données (25 328 et 7 offres) | valeur invisible | hauteur alignée sur la carte voisine (206 px) | valeurs des deux mesures exportées par `Controle` ; constat visuel à l'ouverture |

### Validation dans le moteur Power BI (08/12/2026, après actualisation)

| Anomalie | Mesuré dans Power BI | Statut |
| --- | --- | --- |
| Statuts | 45 413 actives + 277 459 hors période + 17 439 inconnues = 340 311 ; écart de partition 0 au total, par source, par région et par mois ; sous chaque choix du segment de statut, seule la catégorie choisie est non vide ; Région Île-de-France : 144 inconnues | résolu |
| Terminologie | carte et mesure « Hors période à la date de référence » | résolu |
| Parts régionales | somme des parts = 1 (sans filtre, source CSP, mois 2026-10, segment hors période) ; « Non renseignée » : 4 555 offres, sans part | résolu |
| Contrôle de concordance | 926 indicateurs, Power BI = Parquet = MongoDB, 0 manquant, 0 écart | résolu |
| Ville | taux de remplissage 96,1747 % (327 293 / 340 311) | résolu |
| Cartes vides | mesures calculées par le moteur : 25 328 (mois incomplets) et 7 (datées après la collecte) ; la cause n'était donc pas le DAX ; cartes agrandies à 206 px | résolu : affichage constaté le 09/12/2026 (25 K et 7 ; format abrégé à remplacer, voir `powerbi/README.md`) |

### Contre-vérification indépendante après correction (08/12/2026)

Une contre-vérification indépendante ciblée, en lecture seule, a porté sur les corrections ci-dessus et sur la
concordance dans le moteur Power BI ; elle a validé l'ensemble. Elle a relevé trois points, traités sans modifier les
données, le pipeline ni les indicateurs :

| Point | Traitement |
| --- | --- |
| Nombre de familles de contrôle annoncé de façon incohérente (44, 40, 38) | documentation alignée : 44 blocs DAX, 40 indicateurs déclarés, 38 présents dans un export correct (2 gardes sans ligne attendue) ; test qui fige cette différence |
| 16 offres au libellé métier « Non renseigné » comptées comme un métier | convention documentée (`docs/indicateurs.md`), valeurs inchangées |
| Filtre de neutralisation du chemin dépendant du lanceur `py`, absent de certains environnements | interpréteur désigné par son chemin complet (`powerbi/installer_filtre_git.py`) ; filtre en échec explicite si le paramètre n'est pas reconnu ou si un chemin du poste subsiste ; vérification du contenu réellement indexé (`powerbi/verifier_chemin_indexe.py`) |
