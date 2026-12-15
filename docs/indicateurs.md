# Catalogue des indicateurs (KPI)

Mesures DAX du modèle Power BI (`powerbi/projet/…/tables/Offres.tmdl`, dossiers d'affichage 1 à 9). Les mêmes
indicateurs sont recalculés en Python (`notebooks/controle_concordance_powerbi.py`) et dans MongoDB pour la
concordance ; la table calculée `Controle` les expose dans Power BI.

Règle générale : **toute part a pour dénominateur les offres où l'information est connue**, et une mesure de
couverture accompagne chaque part. Une part n'est jamais calculée sur un champ renseigné pour une minorité d'offres
sans afficher sa couverture.

| Dossier | Indicateur | Numérateur | Dénominateur | Filtres et remarques | Limite |
| --- | --- | --- | --- | --- | --- |
| 1. Volumes | Offres (nombre) | lignes de `Offres` | — | suit tous les filtres | une ligne = une offre d'une source, pas une annonce unique |
| 1. Volumes | Annonces distinctes après regroupement | offres sans groupe + groupes de similarité distincts | — | clé titre + entreprise + adresse normalisés, seulement si les trois sont renseignés (La Bonne Alternance : 4 981 offres en 1 367 groupes) | regroupement approché, aucune offre supprimée |
| 1. Volumes | Employeurs distincts | valeurs distinctes non vides de `entreprise` | — | | graphies différentes d'un même employeur comptées à part |
| 2. Statut | Offres actives / hors période / au statut inconnu | offres dont `offre_active_au_fichier` vaut strictement vrai, strictement faux, ou est vide | — | statut **à la date de référence de la source** ; trois catégories exclusives dont la somme est le total, dans tout contexte de filtre (comparaison stricte `==`, sélections conservées par `KEEPFILTERS`). « Hors période » = fin de publication passée (277 422) ou début à venir (37) | statut inconnu : 17 241 offres CSP, 54 LBA, les 144 offres Région IDF |
| 2. Statut | Taux d'offres actives | offres actives | offres au statut connu | | |
| 2. Statut | Couverture du statut | offres au statut connu | toutes les offres | | |
| 3. Territoires | Part de la région | offres à la région connue du contexte | offres à la région connue, filtres géographiques (région, département) retirés ; source, statut et période conservés | la ligne « Non renseignée » (4 555 offres) n'a pas de part : ses offres sont comptées à part ; somme des parts = 100 % | |
| 3. Territoires | Couverture géographique | offres à la région connue | toutes les offres | | |
| 4. Contrats | Part du contrat | offres au contrat connu du contexte | offres au contrat connu, filtre contrat retiré | « Non renseigné » sans part | contrat renseigné pour 7,9 % des offres CSP (25 836 / 327 400) |
| 4. Contrats | Couverture du contrat | offres au contrat connu | toutes les offres | | |
| 5. Métiers | Offres au métier source connu, métiers source distincts | | | métier de la nomenclature CSP | absent pour LBA et Région IDF ; 16 offres CSP portent le libellé « Non renseigné », compté comme un métier |
| 5. Métiers | Offres au métier ROME connu, métiers ROME distincts, part du métier ROME | part : offres au métier ROME connu du contexte | offres au métier ROME connu | code ROME fourni par la source | présent pour LBA seulement (12 767 offres) |
| 5. Métiers | Offres au code ROME déduit, métiers ROME déduits distincts | offres dont `code_rome_enrichi` est renseigné | — | code déduit du libellé métier de la source par la table de correspondances validée (CSP, Région IDF) ; valeur déduite | 16 834 offres (41 772 après la révision du 14/12/2026, 123 068 avant) ; jamais renseigné quand un code natif existe |
| 5. Métiers | Offres au code ROME (natif ou déduit), couverture ROME globale | offres avec un code natif **ou** déduit, chacune comptée une fois | couverture : toutes les offres | page « Métiers ROME » | 29 601 offres (8,7 %) ; 94,9 % des offres CSP restent sans code |
| 5. Métiers | Offres aux deux codes ROME | offres avec un code natif et un code déduit | — | contrôle : doit rester vide | 0 |
| 6. Compétences | Offres avec compétence détectée | offres avec au moins une compétence | — | dictionnaire fermé de 22 compétences | 12 282 offres sur 340 311 |
| 6. Compétences | Offres citant la compétence | offres distinctes citant la compétence | — | table de liaison `OffreCompetence` | |
| 6. Compétences | Part des offres citant la compétence | offres citant la compétence | offres avec compétence détectée, filtre compétence retiré | une offre peut citer plusieurs compétences : les parts ne somment pas à 100 % | |
| 6. Compétences | Occurrences de compétences | couples offre–compétence | — | | |
| 6. Compétences | Offres (filtrées par compétence) | offres, filtre compétence propagé (relation bidirectionnelle locale) | — | à utiliser quand un segment de compétence doit filtrer les autres visuels | |
| 7. Dates | Offres à la date absente, datées après la collecte, des mois incomplets | | | qualification au nettoyage (`qualite_date_publication`, `periode_incomplete`) | |
| 7. Dates | Offres publiées (mois complets) | offres à date renseignée dont le mois est terminé à la collecte (`periode_incomplete` strictement faux) | — | à utiliser pour les courbes mensuelles ; 314 929 offres | un mois terminé n'est pas pour autant collecté de façon exhaustive |
| 8. Qualité | Taux de remplissage du métier | offres au métier source connu + offres au métier ROME connu | toutes les offres | la somme est exacte car aucune offre n'a les deux (vérifié le 08/12/2026) | à revoir si une source fournit les deux |
| 8. Qualité | Taux de remplissage de la ville, de l'employeur | offres où le champ est renseigné (ville : ni vide ni chaîne vide) | toutes les offres | 350 villes sont des chaînes vides dans la source | |
| 9. Textes | Base texte offres, base texte statut | — | — | sous-titres « sur N offres » des visuels | |

## Convention : libellé métier « Non renseigné »

La source Choisir le Service Public fournit, pour 16 offres, le libellé métier littéral « Non renseigné ». Ce libellé
est une valeur de la source, pas une valeur vide : il est conservé tel quel (aucune donnée n'est réécrite) et compté
comme un libellé métier source. En conséquence :

- « Offres au métier source connu » et le taux de remplissage du métier incluent ces 16 offres (effet : 16 / 340 311,
  soit moins de 0,005 point) ;
- « Métiers source distincts » compte ce libellé comme une modalité (une sur 743) ;
- la ligne « Non renseigné » reste visible dans les classements par métier et ne doit pas être lue comme un métier.

Alternative écartée à ce stade : traiter ce libellé comme une valeur manquante. Elle modifierait des indicateurs déjà
validés et la concordance ; elle reste possible dans une version ultérieure, à la fois dans le nettoyage, le modèle
Power BI et la concordance.

## Règles d'affichage des courbes

- Les courbes mensuelles utilisent « Offres publiées (mois complets) » : le mois de la collecte et les suivants sont
  exclus, car incomplets.
- Les offres à date absente (54) ou postérieure à la collecte (7) sont conservées dans les données, comptées sur la
  page Qualité et exclues des courbes.

## Concordance

La table calculée `Controle` déclare 51 indicateurs : 40 indicateurs historiques (44 blocs DAX réunis par `UNION` : un indicateur évalué pour
plusieurs mesures, comme la répartition par source des trois statuts, compte un bloc par mesure). Chaque ligne exportée
est un triplet indicateur ; dimension ; valeur entière. Deux indicateurs sont des gardes sans ligne attendue
(`ecart_partition_par_region`, `ecart_partition_par_mois`) : seuls les écarts non nuls sont exportés, donc un export
correct contient 49 indicateurs distincts (38 historiques + 11 pour l'enrichissement ROME), et toute ligne de garde fait échouer la concordance. Le script
`notebooks/controle_concordance_powerbi.py` recalcule indépendamment chaque valeur sur le Parquet (pandas) et dans
MongoDB (requêtes), puis exige l'égalité de tous les systèmes et refuse un export incomplet, une valeur vide (BLANK)
ou un indicateur inattendu. Les familles couvrent toutes les mesures des visuels, notamment :

- la partition des statuts : total, actives, hors période, inconnues, écart de partition (attendu : 0), répartition
  par source, valeurs sous chaque choix du segment de statut (seule la catégorie choisie doit être non vide), écart
  de partition par région et par mois (aucune ligne attendue) ;
- les régions : effectif par libellé d'affichage (dont « Non renseignée »), offres sans région, somme des parts
  régionales en parties par million (attendu : 1 000 000, découlant de la définition de la part) ;
- les cartes et courbes de dates, les compétences (offres distinctes par compétence, occurrences), les métiers ROME ;
- les taux de couverture et de remplissage, en parties par million ;
- l'enrichissement ROME : offres au code natif, déduit, global, aux deux codes (attendu : 0), codes déduits
  distincts, couverture globale en parties par million, répartitions par source, par méthode, par confiance et par
  métier ROME déduit. Les fichiers `couverture_rome_par_source.csv`, `rome_enrichi_par_methode.csv` et
  `offres_par_metier_rome_enrichi.csv` (20 premiers) sont aussi comparés.

Concordance du 14/12/2026 après l'intégration ROME, Power BI actualisé : 1 118 indicateurs (926 historiques et
192 ROME) identiques dans le Parquet, MongoDB et la table `Controle` de Power BI ; 88 valeurs des fichiers KPI
identiques ; 0 écart.

Après la révision des rattachements (14/12/2026) : 1 000 indicateurs (926 historiques et 74 ROME) identiques dans le
Parquet et MongoDB ; 88 valeurs des fichiers KPI identiques ; 0 écart. Le nombre d'indicateurs ROME suit le nombre de
métiers déduits retenus (57 au lieu de 175). Après actualisation du modèle (15/12/2026), la table `Controle` de Power BI
concorde aussi : 1 000 indicateurs, 0 manquant, 0 écart.

Après la sécurisation du 15/12/2026 (essai isolé, puis base principale) : 976 indicateurs (926 historiques et 50 ROME) identiques dans le
Parquet et MongoDB ; 88 valeurs des fichiers KPI identiques ; 0 écart. La famille « offres par métier ROME déduit »
compte une ligne par métier retenu : 175, puis 57, puis 33. Après actualisation du modèle, la table `Controle` de
Power BI concorde aussi : 976 indicateurs, 0 manquant, 0 inconnu, 0 doublon, 0 écart.

Le 08/12/2026 : 926 indicateurs, Parquet = MongoDB = fichiers KPI (54 valeurs communes), 0 écart. Le même jour, après
actualisation dans Power BI Desktop, export de la table `Controle` (`notebooks/exporter_controle_powerbi.ps1`) :
926 indicateurs, Power BI = Parquet = MongoDB, 0 indicateur manquant, 0 écart.
