# Limites connues et état de validation — WORKREPÈRE

Ce document distingue ce qui a été **exécuté et vérifié** de ce qui reste **à valider**.
Il est mis à jour à chaque version (voir `CHANGELOG.md`).

## État de validation (version en cours, non publiée)

| Élément | État |
| --- | --- |
| Tests automatisés | Exécutés sur poste Windows, Python 3.14 (résultat de la dernière exécution : voir la trame de séance) |
| Rapports d'exploration séparés (démonstration / réel) | Vérifié : `data/processed/sample/exploration.md` et `data/processed/exploration.md` régénérés sans s'écraser |
| Nettoyage exécuté une seule fois par lancement | Vérifié : l'exploration n'appelle plus le nettoyage (test) ; offres propres, doublons et KPI identiques à ceux d'avant la modification (démonstration et réel) |
| Signalement des octets illisibles et des dates illisibles | Vérifié par tests ; sur les fichiers actuels : 0 octet illisible, 0 date illisible |
| Pipeline sur les données synthétiques de test | Vérifié : 42 lignes (2 sources) → 40 offres → 6 indicateurs + complétude |
| Sauvegarde Parquet | Vérifiée |
| Chargement dans MongoDB (base de démonstration `work_repere_demo`) | Vérifié : 40 offres ; relance sans doublon |
| Données réelles sourcées : Région Île-de-France | Vérifié : 144 lignes → 144 offres, chargées dans `work_repere` ; relance sans doublon |
| Interface Streamlit lisant MongoDB (données réelles) | Vérifiée : 144 offres, dénominateur affiché sous chaque indicateur |
| Interface Streamlit en mode dégradé (lecture du fichier) | Vérifiée |
| Accès aux API France Travail (ROME 4.0), La Bonne Alternance, Adzuna | Vérifiés par un appel unique (`src/test_apis.py`) ; collecte à écrire |
| Choisir le Service Public (fichier de 145 Mo) | À intégrer |
| Tableau de bord Power BI | À construire |

## Limites connues

### Données
- Les données synthétiques de test servent uniquement à vérifier le fonctionnement de l'outil ; elles ne décrivent pas le marché de l'emploi.
- La source Région Île-de-France compte 144 offres d'un seul employeur, surtout des postes techniques en lycée : elle ne représente pas le marché de l'emploi.
- Région Île-de-France : aucun salaire, contrat renseigné pour 3,5 % des offres, ville pour 61,8 %, aucune URL d'annonce ; 7 offres ont une date de mise en ligne postérieure au jour du traitement (signalées, conservées).
- Région Île-de-France : la référence d'offre contient parfois un commentaire saisi à la main (ex. « 26-15712, création de poste, fin DSP. ») ; les références restent uniques.

### Traitement
- Les CSV sont lus avec `encoding_errors="replace"` : un octet illisible est remplacé par « � ». Il est désormais compté et signalé (`diagnostic_encodage`), mais pas corrigé. Un texte mal encodé en amont par la source (par exemple « Ã© » à la place de « é ») reste lisible en UTF-8 et n'est pas détecté.
- Le diagnostic d'encodage ne porte que sur les fichiers CSV (le format JSON n'utilise pas `encoding_errors`). Il analyse les octets du fichier ligne par ligne, en plus de la lecture par pandas (le fichier n'est lu qu'une fois sur le disque).
- Chaque étape du pipeline est un processus séparé : les étapes d'exploration et de nettoyage lisent donc chacune les fichiers bruts.
- La lecture des dates françaises passe, si pandas ne reconnaît pas le format, par une analyse valeur par valeur (avertissement « Could not infer format ») : le résultat peut varier selon l'écriture de chaque date.
- La région de la source Région Île-de-France est une valeur déduite (registre `CHAMPS_DEDUITS`) : elle s'applique à toute la source, sans relire l'employeur offre par offre. La complétude la compte à part (taux collecté : 0 %).
- Aucun référentiel officiel (COG, ROME) n'est encore utilisé pour vérifier les villes et les métiers.
- Les tests automatisés de l'adaptateur Région Île-de-France utilisent des offres au format réel, mais aux valeurs inventées ; la vérification sur le fichier réel est faite par exécution et contrôle (`notebooks/audit_region_idf.py`).
- Une même offre republiée par une autre source avec une description reformulée est conservée deux fois : la règle de doublon privilégie la prudence (voir `docs/regles_nettoyage.md`).
- Deux intitulés différents pour un même métier (« Chef ou Cheffe cuisine », « Chef cuisine Homme/Femme ») sont comptés séparément ; le rattachement au code ROME est prévu.
- L'extraction des compétences repose sur une liste fermée : une compétence absente du dictionnaire n'est pas détectée.

### Interface
- Les graphiques en barres sont triés par ordre alphabétique et non par valeur décroissante.
- La traduction automatique du navigateur peut modifier les libellés (ex. « TRAVAILREPÈRE ») : à désactiver pour la page.
- Au lancement, Streamlit affiche un avertissement de compatibilité entre les bibliothèques uvicorn et websockets ; il ne concerne qu'un usage derrière un serveur intermédiaire et n'a pas d'effet en local.
