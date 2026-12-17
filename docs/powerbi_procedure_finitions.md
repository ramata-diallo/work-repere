# Power BI — finitions visuelles : réalisé, vérifié et restant

Constats de départ : `docs/powerbi_diagnostic_mise_en_page.md` (diagnostic en lecture seule des fichiers PBIR,
`py notebooks/diagnostic_powerbi_mise_en_page.py`) — état initial : 42 visuels, 6 chevauchements, 12 titres trop
longs pour la largeur du visuel.

## Principe

- Les finitions sont appliquées par un script reproductible et idempotent, `powerbi/mise_en_page.py`, qui ne modifie
  que la **présentation** : position, taille, ordre de tabulation, titres, sous-titres, en-têtes de page, libellés
  d'affichage des colonnes, largeur des colonnes, filtres « non vide » de deux visuels et thème du rapport.
- Il ne touche pas au modèle sémantique : mesures DAX, relations, Power Query et tables restent identiques
  (`git diff` vide sur `WORKREPERE.SemanticModel`).
- Power BI Desktop doit être **fermé** pendant l'exécution : Desktop ne relit pas les fichiers ouverts et
  écraserait les changements au prochain enregistrement.
- Une mise en page n'est déclarée validée qu'après contrôle à l'écran dans Desktop, jamais sur les seules
  coordonnées JSON.

```powershell
py -I powerbi/mise_en_page.py              # applique (sans effet si tout est déjà conforme)
py -I powerbi/mise_en_page.py --verifier   # code 1 si un fichier diffère de la mise en page attendue
```

## Changements enregistrés par Power BI Desktop avant les finitions (conservés)

- thème de base `Fluent2-CY26SU11` remplacé par `Fluent2-CY26SU12` ;
- thème « Divergent » ajouté (`BuiltInThemes/Divergent.json`, conservé dans le projet) ;
- schéma du rapport 3.4.0 → 3.5.0 ;
- carte `0c0ba98e4c8a475eaa7c` (page Territoires) agrandie de 110 à 167 px.

Le thème actif est désormais le thème WORKREPÈRE (`RegisteredResources/WORKREPERE.json`). Revenir à « Divergent »
reste possible dans Desktop (Affichage > Thèmes).

## Direction artistique appliquée

| Élément | Règle |
| --- | --- |
| Grille | Page 1280 × 720 ; marges 20 px ; gouttière 16 px ; colonne des filtres à droite (x = 1040, largeur 220) sur les pages filtrables |
| En-tête | Zone de texte en haut de chaque page : titre 16 pt Segoe UI Semibold `#142D32`, question de lecture 10 pt `#5B6B70` |
| Couleurs | Orange `#B84920` (série principale), vert forêt `#0F5C63`, orange clair `#F4B88C` ; fond de page `#F7F8FA` ; cartes blanches bordées `#ECE7DF`, coins arrondis 8 px |
| Titres | 12 pt avec retour à la ligne ; un sous-titre seulement quand il apporte une précision de méthode |
| Nombres | Effectifs exacts (unités « Aucune ») ; pourcentages à une décimale ; étiquettes de barres à l'extérieur, axe de valeurs masqué |
| Tableaux | En-têtes sur fond `#F5F2EB`, retour à la ligne, largeurs de colonnes fixées, libellés lisibles (« Région », « Source », « Méthode »…) |
| Segments | Libellé du champ renommé (« Source », « Région », « Statut ») |
| Ordre de lecture | Ordre de tabulation de haut en bas puis de gauche à droite |

## Constats initiaux et corrections

| Page | Constat initial | Correction | Vérification |
| --- | --- | --- | --- |
| Vue d'ensemble | Courbe sur deux cartes (20 px) ; segment sur une carte | Grille : 5 indicateurs en haut, courbe et barres au milieu, 3 cartes en bas, filtres à droite | Diagnostic : 0 chevauchement ; Desktop : vérifié |
| Vue d'ensemble | Titre de 69 caractères sur les barres | « Offres par source » + sous-titre « Corpus non représentatif du marché national : 96,2 % des offres viennent de la fonction publique (Choisir le Service Public). » | Desktop : vérifié |
| Vue d'ensemble | Cartes à titres longs, valeurs abrégées (« 25 K ») | Retour à la ligne, effectifs exacts | Desktop : 25 328 / 7 / 54 |
| Territoires | Titre de 57 caractères | « Part de chaque région » + « Parmi les offres dont la région est connue. » | Desktop : 98,7 % visible |
| Territoires | Ligne « Non renseignée » sans explication | Sous-titre des barres : région inconnue, dont collectivités d'outre-mer sans rattachement régional | Desktop : vérifié |
| Métiers et compétences | Titres longs ; compétences issues du dictionnaire historique sans mention | Sous-titre : dictionnaire de 22 compétences, moteur V7 non intégré à ce modèle | Desktop : 3,6 % ; 22 549 ; 702 ; 743 |
| Métiers et compétences | Tableau des métiers LBA : ligne vide de 327 544 offres | Filtre « non vide » sur le métier ROME | Desktop : total 12 767 |
| Métiers ROME | Tableau sur trois cartes ; lignes masquées ; colonnes coupées | Tableau sous les cartes (hauteur 240), colonnes à largeur fixe | Desktop : CSP 16 828, LBA 12 767, IDF 6, total 29 601 (8,7 %) |
| Métiers ROME | Catégorie « (Vide) » de 323 477 offres écrasant le graphique des métiers déduits | Filtre « non vide » + sous-titre (offres sans code déduit exclues du graphique) | Desktop : 33 métiers lisibles |
| Qualité des données | Cellules vides sans explication | Sous-titre : une cellule vide signifie un champ absent de la source, pas un taux nul | Desktop : vides conservés pour la Région IDF |
| Contrôle | Origine du contrôle non indiquée | Sous-titre : valeurs DAX, comparaison faite hors Power BI par `notebooks/controle_concordance_powerbi.py` | Desktop : vérifié ; script : 976/976 |

Scénario de filtre vérifié dans Desktop : Source = La Bonne Alternance sur « Métiers et compétences » → 65,8 %
d'offres avec au moins une compétence (identique au tableau de qualité), 15 675 occurrences, métiers CSP vides (pas 0) ;
retour à l'état initial après effacement du filtre.

## Restant à faire manuellement dans Desktop (facultatif)

| Point | Pourquoi ce n'est pas automatisé | Action |
| --- | --- | --- |
| Courbe mensuelle : axe des mois en mode catégoriel, défilement horizontal, début de courbe peu lisible | La propriété de largeur de catégorie testée n'a eu aucun effet visible ; changer le type d'axe touche au champ utilisé | Format > Axe X > Type « Continu » si le champ le permet, ou filtrer les mois incomplets |
| Segment « Statut » : libellés longs tronqués à 220 px | Élargir le segment casserait la grille | Accepter, ou passer le segment en liste déroulante |
| Texte de remplacement des visuels | Non renseigné | Format > Général > Texte de remplacement sur les visuels principaux |
| Couleurs « natif » et « déduit » distinctes sur la page Métiers ROME | Nécessite une mise en forme conditionnelle par valeur | Facultatif |

L'accessibilité a été améliorée (ordre de tabulation, contrastes du thème, libellés lisibles) ; aucune conformité
complète au RGAA ou aux WCAG n'est revendiquée.

## Contrôles à relancer après toute modification

1. `py -I powerbi/mise_en_page.py --verifier` (code 0).
2. `py notebooks/diagnostic_powerbi_mise_en_page.py` : 0 chevauchement, 0 débordement. Les titres encore signalés
   sont repliés à la ligne par le thème, ce que le diagnostic ne sait pas mesurer ; leur lisibilité a été vérifiée
   à l'écran.
3. `py -m pytest -q tests/test_tmdl.py tests/test_powerbi_regles.py tests/test_powerbi_mise_en_page.py`, puis
   `py -m pytest -q`.
4. `py -I -B notebooks/controle_concordance_powerbi.py data/processed/controle_powerbi_rome_v3_2026-12-15.csv`
   (« CONCORDANCE COMPLÈTE »).
5. Ouverture dans Desktop et contrôle visuel des six pages.
