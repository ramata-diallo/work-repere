"""Génère les données SYNTHÉTIQUES (fictives) de démonstration, en deux sources :
- data/sample/offres_sample.csv : 40 offres d'un site fictif ;
- data/sample/site_partenaire_demo.csv : 2 de ces offres republiées par un second site fictif,
  avec ses propres noms de colonnes. Ce sont les 2 doublons volontaires : ils illustrent
  le dédoublonnage ENTRE sources (la même offre vue sur deux plateformes).

Pourquoi un jeu synthétique ?
- tester la pipeline et faire une démonstration sans partager le dataset réel ;
- reproduire volontairement les défauts des vraies données (formats de salaire
  variés, codes postaux, mentions H/F, valeurs manquantes, doublons) pour
  vérifier que le nettoyage les corrige.

D'où viennent les données ?
- De nulle part ailleurs que ce script : aucune source externe, aucun
  téléchargement. Les métiers, villes et compétences sont des listes écrites
  à la main ci-dessous ; les entreprises sont fictives.
- Les valeurs (salaires, dates, contrats) sont tirées au hasard.

Reproductible : la graine (SEED = 42) et la date de référence (DATE_REFERENCE) sont fixes,
donc relancer le script produit exactement le même fichier. Les dates sont tirées dans les
90 jours avant DATE_REFERENCE (jamais dans le futur) ; le contrat est tiré avant le salaire
(stage et alternance : « Selon profil »).

Ces données ne servent JAMAIS à produire les résultats d'analyse présentés :
ceux-ci viennent uniquement des données réelles.

Lancement : python data/sample/generer_echantillon.py
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATE_REFERENCE = date(2026, 11, 15)   # fixe (et non « aujourd'hui ») pour rester reproductible
FENETRE_JOURS = 90                    # les offres sont publiées dans les 90 jours avant cette date
NB_OFFRES = 40
SORTIE = Path(__file__).resolve().parent / "offres_sample.csv"
SORTIE_PARTENAIRE = Path(__file__).resolve().parent / "site_partenaire_demo.csv"

VILLES = ["Paris 75011", "Lyon (69)", "Créteil - 94", "Nanterre", "Lille 59000", "Bordeaux", "Marseille (13)", "Nantes"]

# métier : (format du salaire, fourchette annuelle en k€ ou None, description type)
POSTES = {
    "Data Analyst (H/F)": ("{lo} 000 - {hi} 000 € par an", (36, 48),
                           "Analyse de données avec SQL, Python et Power BI. Anglais apprécié. Travail en équipe."),
    "Développeur web F/H": ("{lo} 000 - {hi} 000 €", (34, 46),
                            "Développement JavaScript et React, Git, Docker. Autonomie et esprit d'équipe."),
    "Data Engineer (H/F)": ("{lo}k - {hi}k € / an", (45, 60),
                            "Pipelines Python, Spark, SQL, cloud AWS ou Azure, MongoDB. Anglais courant."),
    "Chargé de communication": ("{m} € par mois", None,
                                "Communication, marketing digital, SEO, gestion de projets."),
    "Assistant RH": ("{h} € de l'heure", None,
                     "Excel, relation client, rigueur et autonomie."),
    "Conseiller clientèle": ("", None,
                             "Relation client, communication, travail en équipe. Permis B souhaité."),
}

ENTREPRISES = ["Entreprise Alpha", "Entreprise Bêta", "Entreprise Gamma", "Entreprise Delta", "Entreprise Epsilon",
               "Collectivité Zêta", "Entreprise Êta", "Agence Thêta", "Entreprise Iota", "Entreprise Kappa"]

CONTRATS = ["CDI", "CDI", "CDI", "CDD", "Alternance", "Intérim", "Stage", "Freelance"]  # CDI plus fréquent


def generer():
    random.seed(SEED)
    lignes = []
    for i in range(NB_OFFRES):
        titre = random.choice(list(POSTES))
        fmt, fourchette, description = POSTES[titre]
        contrat = random.choice(CONTRATS)          # tiré AVANT le salaire, qui en dépend

        if contrat in ("Stage", "Alternance"):
            salaire = "Selon profil"               # pas de salaire de CDI pour un stage ou une alternance
        elif fourchette:
            salaire = fmt.format(lo=random.randint(fourchette[0], fourchette[0] + 5),
                                 hi=random.randint(fourchette[1] - 3, fourchette[1]))
        elif "{m}" in fmt:
            salaire = fmt.format(m=random.choice([2100, 2300, 2500]))
        elif "{h}" in fmt:
            salaire = fmt.format(h=random.choice([12, 13, 14]))
        else:
            salaire = ""
        if random.random() < 0.15:          # environ 15 % de salaires manquants, comme dans les vraies offres
            salaire = ""

        publication = DATE_REFERENCE - timedelta(days=random.randint(1, FENETRE_JOURS))
        lignes.append([f"S{i:03d}", titre, random.choice(ENTREPRISES), random.choice(VILLES),
                       contrat, salaire, publication.strftime("%d/%m/%Y"), description])

    # 2 doublons volontaires : les offres S000 et S005 republiées par un second site,
    # sous une autre référence et avec d'autres noms de colonnes
    republiees = [[ref] + offre[1:] for ref, offre in [("P001", lignes[0]), ("P002", lignes[5])]]

    with open(SORTIE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["reference", "title", "company", "city", "contract_type", "salary", "date", "description"])
        w.writerows(lignes)
    with open(SORTIE_PARTENAIRE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["reference", "intitule", "entreprise", "ville", "type_contrat", "salaire",
                    "date_publication", "description"])
        w.writerows(republiees)
    print(f"{len(lignes)} offres fictives écrites dans {SORTIE.name}, "
          f"{len(republiees)} republiées dans {SORTIE_PARTENAIRE.name}")


if __name__ == "__main__":
    generer()
