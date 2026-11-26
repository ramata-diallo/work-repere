# Limites connues et état de validation — WORKREPÈRE

Ce document distingue ce qui a été **exécuté et vérifié** de ce qui reste **à valider**.
Il est mis à jour à chaque version (voir `CHANGELOG.md`).

## État de validation (version en cours, non publiée)

| Élément | État |
| --- | --- |
| Tests automatisés | 71 tests réussis sous Windows avec Python 3.14. |
| Rapports d'exploration séparés (démonstration / réel) | Vérifié : `data/processed/sample/exploration.md` et `data/processed/exploration.md` régénérés sans s'écraser |
| Nettoyage exécuté une seule fois par lancement | Vérifié : l'exploration n'appelle plus le nettoyage (test) ; offres propres, doublons et KPI identiques à ceux d'avant la modification (démonstration et réel) |
| Signalement des octets illisibles et des dates illisibles | Vérifié par tests ; sur les fichiers actuels : 0 octet illisible, 0 date illisible |
| Pipeline sur les données synthétiques de test | Vérifié : 42 lignes (2 sources) → 40 offres → 6 indicateurs + complétude |
| Sauvegarde Parquet | Vérifiée |
| Chargement dans MongoDB (base de démonstration `work_repere_demo`) | Vérifié : 40 offres ; relance sans doublon |
| Données réelles sourcées : Région Île-de-France | Vérifié : 144 lignes → 144 offres, chargées dans `work_repere` ; relance sans doublon |
| Relance MongoDB sur le corpus complet | Vérifiée sur MongoDB local 8.2.3 en collection d'audit : 327 544 insertions au premier passage, puis 0 insertion et 0 modification. Empreinte de la collection identique. |
| Interface Streamlit lisant MongoDB (données réelles) | Vérifiée sur 144 offres. Avec 327 544 offres : indicateurs affichés après 30,5 s au premier chargement (4,4 s ensuite), et **filtre « Métier » en erreur** (251 626 intitulés proposés) : à corriger |
| Interface Streamlit en mode dégradé (lecture du fichier) | Vérifiée |
| Accès aux API France Travail (ROME 4.0), La Bonne Alternance, Adzuna | Vérifiés par un appel unique (`src/test_apis.py`) ; collecte à écrire |
| Choisir le Service Public (fichier de 145 Mo) | Vérifié sur 330 820 lignes → 327 400 offres. Ont été comptées 3 420 lignes d'offres fragmentées, identiques sur les champs retenus, retirées et tracées. |
| Tableau de bord Power BI | À construire |

## Limites connues

### Mesures de performance

- Sur les mêmes fichiers bruts et avec Python 3.14 sous Windows, un passage de
  `run_pipeline.py --skip-load` a pris 125,2 s avant les corrections et 109,0 s après.
  Ces temps muraux sont issus d'un seul passage par version, avec un cache et une
  charge du poste susceptibles de varier.
- Les essais de chargement MongoDB avant et après la correction ont partiellement
  tourné en parallèle sur le même serveur local. La contention CPU, disque et cache
  empêche d'attribuer l'écart de durée au changement de code. Le test d'idempotence
  repose sur les compteurs d'écriture et l'empreinte de la collection d'audit.

### Données
- Les données synthétiques de test servent uniquement à vérifier le fonctionnement de l'outil ; elles ne décrivent pas le marché de l'emploi.
- La source Région Île-de-France compte 144 offres d'un seul employeur, surtout des postes techniques en lycée : elle ne représente pas le marché de l'emploi.
- Région Île-de-France : aucun salaire, contrat renseigné pour 3,5 % des offres, ville pour 61,8 %, aucune URL d'annonce ; 7 offres ont une date de mise en ligne postérieure au jour du traitement (signalées, conservées).
- Région Île-de-France : la référence d'offre contient parfois un commentaire saisi à la main (ex. « 26-15712, création de poste, fin DSP. ») ; les références restent uniques.
- Le fichier CSP est un instantané historique. Sur 327 400 offres, 32 700 ont un intervalle de publication qui couvre la date du fichier et 17 241 ont un statut indisponible. Le fichier ne fournit ni salaire, ni URL d'annonce, ni code ROME. Il contient 60 caractères « � » à la lecture, déjà présents dans la source.
- La région est déduite pour 322 894 des 327 400 offres CSP. Les codes 975, 977, 978, 986, 987 et 988 figurent dans CSP et sont hors couverture BMO. Les offres sans code extrait ou sans correspondance conservent une région vide.

### Traitement
- Les CSV sont lus avec `encoding_errors="replace"` : un octet illisible est remplacé par « � ». Il est désormais compté et signalé (`diagnostic_encodage`), mais pas corrigé. Un texte mal encodé en amont par la source (par exemple « Ã© » à la place de « é ») reste lisible en UTF-8 et n'est pas détecté.
- Le diagnostic d'encodage ne porte que sur les fichiers CSV (le format JSON n'utilise pas `encoding_errors`). Il analyse les octets du fichier ligne par ligne, en plus de la lecture par pandas (le fichier n'est lu qu'une fois sur le disque).
- Chaque étape du pipeline est un processus séparé : les étapes d'exploration et de nettoyage lisent donc chacune les fichiers bruts.
- Les dates de fin CSP sont signalées dans le rapport de nettoyage. Sur les lignes source, 17 100 sont absentes, 223 illisibles et 694 précèdent la première publication ou le début par défaut.
- Le KPI exporté utilise `metier` (743 valeurs, 327 398 offres renseignées sur 327 400 pour CSP et 0 sur 144 pour Région Île-de-France). Streamlit utilise encore `titre` pour son indicateur métier.
- La lecture des dates françaises passe, si pandas ne reconnaît pas le format, par une analyse valeur par valeur (avertissement « Could not infer format ») : le résultat peut varier selon l'écriture de chaque date.
- La région de la source Région Île-de-France est une valeur déduite (registre `CHAMPS_DEDUITS`) : elle s'applique à toute la source, sans relire l'employeur offre par offre. La complétude la compte à part (taux collecté : 0 %).
- Aucun référentiel officiel (COG, ROME) n'est encore utilisé pour vérifier les villes et les métiers.
- Les tests automatisés de l'adaptateur Région Île-de-France utilisent des offres au format réel, mais aux valeurs inventées ; la vérification sur le fichier réel est faite par exécution et contrôle (`notebooks/audit_region_idf.py`).
- Une même offre republiée par une autre source avec une description reformulée est conservée deux fois : la règle de doublon privilégie la prudence (voir `docs/regles_nettoyage.md`).
- Le rattachement au code ROME reste à développer pour rapprocher les métiers de nomenclatures différentes.
- L'extraction des compétences repose sur une liste fermée : une compétence absente du dictionnaire n'est pas détectée.

### Interface
- Les graphiques en barres sont triés par ordre alphabétique et non par valeur décroissante.
- La traduction automatique du navigateur peut modifier les libellés (ex. « TRAVAILREPÈRE ») : à désactiver pour la page.
- Au lancement, Streamlit affiche un avertissement de compatibilité entre les bibliothèques uvicorn et websockets ; il ne concerne qu'un usage derrière un serveur intermédiaire et n'a pas d'effet en local.
