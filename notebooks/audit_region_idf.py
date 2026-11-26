"""Audit du nettoyage Région IDF : doublons candidats et complétude avant / après."""
import sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
brut = pd.read_csv(sys.argv[1], sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
propre = pd.read_csv(sys.argv[2], dtype=str)
pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 45)

print("Identifiants (ref) distincts dans le brut :", brut["ref"].nunique(), "/", len(brut))
print("Sources présentes :", propre["source"].unique().tolist())

# Candidats : même titre + date (normalisés), toutes villes confondues
cle = propre["titre"].str.lower() + "|" + propre["date_publication"].str[:10].fillna("")
groupes = propre[cle.duplicated(keep=False)].assign(cle=cle).sort_values("cle")
print(f"\nGroupes d'offres de même titre et même date : {groupes['cle'].nunique()}")
for _, g in groupes.groupby("cle"):
    print("\n" + g[["id_offre", "titre", "entreprise", "ville", "date_publication"]].to_string(index=False))
    d = g["description"].fillna("")
    print("  descriptions identiques :", d.nunique() == 1)

def taux(serie):
    s = serie.astype("string").str.strip()
    return (s.notna() & (s != "")).mean()

lignes = [
    ("titre", ["Titre du poste"]),
    ("entreprise", ["Nom de la collectivité"]),
    ("ville", ["Commune du lycée", "Lieu de Travail"]),
    ("code_postal", ["Code postal du lycée", "Adresse lieu de travail"]),
    ("region", []),
    ("contrat", ["Type de contrat"]),
    ("date_publication", ["Date de mise en ligne"]),
    ("description", ["Vos Missions (format texte)", "Votre Profil (format texte)"]),
    ("salaire_moyen", []),
]
print("\nComplétude (part des offres où le champ est renseigné)")
print(f"{'champ':18} | {'colonne(s) brute(s)':60} | avant | après")
for champ, cols in lignes:
    avant = "—" if not cols else " / ".join(f"{taux(brut[c]):.1%}" for c in cols)
    apres = f"{taux(propre[champ]):.1%}" if champ in propre else "absent"
    print(f"{champ:18} | {', '.join(cols) or '(aucune)':60} | {avant:>13} | {apres}")
m = propre["contrat"].notna().sum()
print(f"\nContrat renseigné : {m} offres sur {len(propre)}")
