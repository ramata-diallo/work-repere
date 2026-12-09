# Contraintes Power BI pour la conception UX/UI — WORKREPÈRE

Fiche destinée à la conception graphique, à utiliser telle quelle. Elle décrit ce que Power BI Desktop
permet de reproduire **sans visuel tiers ni service en ligne**. Rédigée avant l'installation de Power BI
Desktop ; la version 2.160 est désormais installée, mais les points marqués « à vérifier » n'y ont pas encore été contrôlés.

## 1. Pages

- **Format par défaut : 16:9, 1 280 × 720 px.** Autres formats proposés : 4:3 (960 × 720), Lettre, ou taille
  personnalisée en pixels. Concevoir les maquettes en **1 280 × 720**.
- La page ne défile pas. Tout doit tenir dans le cadre ; prévoir des pages d'info-bulle ou des pages d'extraction
  pour le détail.
- Une page peut être **masquée**. La page « Contrôle » et les pages d'info-bulle le seront.
- La disposition mobile est une mise en page séparée, à construire à part ; elle n'est pas prévue pour le MVP.

## 2. Typographie

- Polices proposées dans Power BI Desktop (à vérifier dans la version installée) : la famille **Segoe UI**
  (Segoe UI, Segoe UI Light, Segoe UI Semibold, Segoe UI Bold), Arial, Arial Black, Calibri, Cambria,
  Candara, Comic Sans MS, Consolas, Constantia, Corbel, Courier New, **Georgia**, Lucida Sans Unicode,
  Tahoma, Times New Roman, Trebuchet MS, Verdana, DIN, Wingdings.
- **Aucune police ne peut être incorporée au fichier.** Une police installée seulement sur le poste
  de conception n'apparaîtra pas chez un autre utilisateur. Pour un rendu fiable, choisir dans cette liste.
- Réglages disponibles : police, taille, gras, italique, souligné, couleur, alignement. Il n'y a **pas** de réglage
  de l'interligne ni de l'espacement des lettres, ni d'enrichissement libre (une partie d'un titre en couleur).
- Le visuel « Zone de texte » accepte plusieurs styles dans un même bloc, utile pour l'encadré « À savoir ».

## 3. Thème JSON (design system)

Un thème (Affichage > Thèmes > Parcourir) est un fichier JSON qui fixe :
- `dataColors` : la palette des séries (ordre important : 1re couleur = 1re série) ;
- `background`, `foreground`, `tableAccent` et les couleurs « bonne », « neutre », « mauvaise » ;
- `textClasses` : police, taille et couleur des titres, des étiquettes, des chiffres-clés (`callout`) ;
- `visualStyles` : réglages par défaut de chaque type de visuel (bordure, ombre, **arrondi des coins**,
  arrière-plan, marges, titres).
Ce que le thème ne fait pas : la mise en page, l'emplacement des visuels, les images, les textes.

## 4. Image de fond et éléments graphiques

- Chaque page accepte une **image d'arrière-plan** (« Arrière-plan du canevas » : ajuster, remplir ou ajuster
  la taille). Méthode courante : dessiner le gabarit fixe (bandeaux, cartes vides, logo) dans un outil de
  conception, l'exporter en **PNG ou SVG à 1 280 × 720**, puis poser les visuels dessus.
- Les visuels natifs « Image », « Forme » et « Bouton » permettent de compléter. Ils ne s'animent pas.
- Les **coins arrondis**, les ombres et les bordures se règlent visuel par visuel ou dans le thème.
- Les icônes passent par des images (SVG ou PNG) ou par des boutons à icône prédéfinie.

## 5. Visuels natifs utiles et leurs limites

| Visuel | Usage WORKREPÈRE | Limites |
| --- | --- | --- |
| Carte (nouvelle carte) | Chiffres-clés avec la mention « sur N offres » | Mise en forme du libellé limitée ; la mention passe par une mesure texte |
| Barres et colonnes | Classements (régions, métiers, compétences) | Étiquettes longues tronquées (les intitulés de métiers sont longs) ; tri par valeur ou alphabétique |
| Courbes | Évolution mensuelle | Une courbe par source ; pas d'annotation libre sur la courbe |
| Anneau / secteurs | À limiter à 2 ou 3 catégories | Lecture difficile au-delà ; peu accessible |
| Tableau / matrice | Liste d'offres avec lien, matrice de complétude | Mise en forme conditionnelle des cellules possible ; un lien s'affiche comme URL ou icône |
| Segment (slicer) | Filtres source, région, période | Style réglable dans le thème ; pas de CSS libre |
| Info-bulle de rapport | Dénominateurs et définitions au survol | Page dédiée de petite taille |
| Petits multiples | Une mini-courbe par source | Disponible sur barres, colonnes, courbes |
| Carte de formes (Shape Map) | Carte des régions, **décision reportée** | Fonction en préversion ; nécessite un fond TopoJSON local à valider |
| Cartes Bing / Azure Maps | **Exclues** | Envoient des noms de lieux à un service en ligne |

**Performance :** 15 à 20 visuels au maximum par page. Chaque visuel est une requête : au-delà, l'affichage ralentit.

## 6. Navigation

- **Boutons** avec action « Navigation entre les pages », ou visuel natif « Navigateur de pages »,
  qui génère automatiquement un bouton par page visible.
- **Signets** : mémorisent un état (filtres, visuels affichés ou masqués). Utiles pour un bouton
  « Réinitialiser les filtres ».
- **Extraction (drill-through)** : d'une région vers une page de détail.
- Synchronisation des segments entre pages : réglage « Synchroniser les segments ».

## 7. Accessibilité

- **Texte alternatif** pour chaque visuel (lu par les lecteurs d'écran).
- **Ordre de tabulation** réglable dans le volet « Sélection » ; navigation au clavier.
- « **Afficher sous forme de tableau** » est disponible sur chaque visuel : la donnée reste lisible sans le graphique.
- Contraste : à garantir dans la palette (4,5:1 pour le texte, 3:1 pour les éléments graphiques), car Power BI
  ne le vérifie pas. Ne jamais coder une information par la seule couleur ; doubler par un libellé ou un motif.
- Taille de texte : 12 pt minimum recommandé pour les étiquettes.
- Thèmes à contraste élevé de Windows : pris en charge à l'affichage.

## 8. Contraintes venant des données (à refléter dans la conception)

- Toujours prévoir la place de la **base de calcul** sous un chiffre (« sur N offres »).
- Les **métiers source et les métiers ROME** sont deux visuels distincts, jamais une même liste.
- Libellés longs : les métiers dépassent souvent 40 caractères (ex. « Chargée / Chargé de gestion administrative et/ou… »).
- Départements affichés par **code** (pas de noms disponibles sans nouveau référentiel).
- Prévoir un emplacement d'**avertissement** par page (« À savoir »).
- Couleurs par source : 3 sources, dont une très majoritaire (96 % des offres). Les échelles doivent rester lisibles
  pour la Région Île-de-France (144 offres).
- Données statiques : un fichier par actualisation ; pas de données en temps réel.
