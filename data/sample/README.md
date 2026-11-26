# Échantillon de démonstration (données synthétiques)

Deux fichiers **fictifs**, au format des données brutes, qui jouent le rôle de deux sources :

| Fichier | Contenu |
| --- | --- |
| `offres_sample.csv` | 40 offres d'un site fictif |
| `site_partenaire_demo.csv` | 2 de ces offres (S000 et S005) republiées par un second site fictif, sous d'autres références (P001, P002) et avec d'autres noms de colonnes |

Les 2 offres republiées sont les **doublons volontaires** : la même offre vue sur deux plateformes.
Le pipeline doit les retirer (règle `meme_offre_autre_source`) : 42 lignes → 40 offres.

## D'où viennent ces données ?
Elles sont **générées par le script `generer_echantillon.py`**, présent dans ce dossier :
- aucune source externe, aucun téléchargement ;
- métiers, villes et compétences : listes écrites à la main dans le script ;
- entreprises : noms fictifs (« Entreprise Alpha », « Entreprise Bêta »…) ;
- salaires, contrats et dates : tirés au hasard ;
- graine aléatoire fixée (`SEED = 42`) : relancer le script redonne exactement les mêmes fichiers.

```bash
python data/sample/generer_echantillon.py
```

## À quoi servent-elles ?
- Tester la pipeline (tests automatiques `tests/`) et faire une démonstration sans partager le dataset réel.
- Reproduire volontairement les défauts des vraies données (salaires annuels, mensuels, horaires ou absents ; villes avec codes postaux ; mentions H/F ; noms de colonnes différents selon la source ; même offre publiée sur deux sources) pour vérifier que le nettoyage les corrige.

## À quoi ne servent-elles pas ?
Elles ne produisent **aucun résultat d'analyse** présenté dans le rapport ou le tableau de bord : ceux-ci viennent uniquement des données réelles.

```bash
python run_pipeline.py --sample --skip-load
```
