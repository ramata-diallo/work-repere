import sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
df = pd.read_csv(sys.argv[1], sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
d = pd.to_datetime(df["Date de mise en ligne"], errors="coerce")
print("Dates : du", d.min().date(), "au", d.max().date(), "| non lisibles :", d.isna().sum())
print("Par année :", d.dt.year.value_counts().sort_index().to_dict())
for c in ["Localisation", "Entité", "Type de contrat", "Catégorie", "Filière"]:
    print(f"\n{c} :", df[c].replace("", "(vide)").value_counts().to_dict())
ville = df["Commune du lycée"].where(df["Commune du lycée"] != "", df["Lieu de Travail"])
print("\nVille (commune du lycée, sinon lieu de travail) remplie :", f"{(ville != '').mean():.0%}")
print("Titres les plus fréquents :", df["Titre du poste"].value_counts().head(5).to_dict())
txt = df["Vos Missions (format texte)"] + " " + df["Votre Profil (format texte)"] + " " + df["Spécificités du poste (format texte)"]
print("Mentions d'un montant en euros :", txt.str.contains("€|euros", case=False).sum())
print("Colonnes qui contiennent 'http' :", [c for c in df.columns if df[c].str.contains("http", case=False).any()])
