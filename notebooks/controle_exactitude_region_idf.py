"""Contrôle en lecture seule : les offres propres disent-elles la même chose que le fichier brut ?"""
import sys

import pandas as pd
from pymongo import MongoClient

sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 60)

brut = pd.read_csv(sys.argv[1], sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
propre = pd.read_csv(sys.argv[2], dtype=str)
b = brut.assign(id_offre="region_idf:" + brut["ref"].str.strip()).set_index("id_offre")
p = propre.set_index("id_offre")
print("Mêmes offres des deux côtés :", set(b.index) == set(p.index), f"({len(b)} / {len(p)})")
p = p.loc[b.index]

def vide(s):
    return s.isna() | (s.astype(str).str.strip() == "")

# 1. Dates
d_brut = b["Date de mise en ligne"].str.strip()
d_propre = p["date_publication"].str[:10]
print("Dates identiques au brut :", (d_brut == d_propre).sum(), "/", len(b))

# 2. Ville : vide en sortie exactement quand les deux colonnes brutes sont vides
deux_vides = vide(b["Commune du lycée"]) & vide(b["Lieu de Travail"])
print("Ville vide en sortie :", vide(p["ville"]).sum(), "| les 2 colonnes brutes vides :", deux_vides.sum(),
      "| mêmes offres :", (vide(p["ville"]) == deux_vides).all())
source_ville = b["Commune du lycée"].where(~vide(b["Commune du lycée"]), b["Lieu de Travail"])
corresp = pd.DataFrame({"brut": source_ville, "propre": p["ville"]})[~deux_vides].drop_duplicates()
print(f"Correspondances brut -> propre distinctes : {len(corresp)} ; exemples transformés :")
print(corresp[corresp["brut"].str.upper() != corresp["propre"].str.upper()].head(12).to_string(index=False))

# 3. Code postal cohérent avec le département (contrôle de cohérence)
cp = p["code_postal"].dropna()
dep = p.loc[cp.index, "departement"]
coherent = [str(c)[:2] in str(d).split(",") for c, d in zip(cp, dep)]
print(f"\nCode postal renseigné : {len(cp)} ; cohérent avec le département : {sum(coherent)}")
incoh = pd.DataFrame({"code_postal": cp, "departement": dep, "ville": p.loc[cp.index, "ville"]})[[not c for c in coherent]]
if len(incoh):
    print(incoh.to_string())
print("Départements multiples (ex. '75,77,...') :", p["departement"].str.contains(",", na=False).sum())

# 4. Contrat
print("\nContrat brut -> propre :")
print(pd.crosstab(b["Type de contrat"].replace("", "(vide)"), p["contrat"].fillna("(vide)")).to_string())

# 5. Exemples avant / après
ex_ids = []
for masque in [~vide(b["Commune du lycée"]), vide(b["Commune du lycée"]) & ~vide(b["Lieu de Travail"]), deux_vides]:
    ex_ids.append(b.index[masque][0])
cols_b = ["Titre du poste", "Commune du lycée", "Lieu de Travail", "Adresse lieu de travail", "Code postal du lycée",
          "Localisation", "Type de contrat", "Date de mise en ligne"]
cols_p = ["titre", "ville", "code_postal", "departement", "region", "contrat", "date_publication", "mois"]
for i in ex_ids:
    print(f"\n=== {i} ===\nAVANT :", {c: b.at[i, c] for c in cols_b})
    print("APRÈS :", {c: p.at[i, c] for c in cols_p})

# 6. MongoDB
col = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=3000)["work_repere"]["offres"]
doc = col.find_one({"id_offre": ex_ids[2]}, {"_id": 0, "description": 0})
print("\nMongoDB, document", ex_ids[2], ":", doc)
print("Documents à ville nulle :", col.count_documents({"ville": None}), "| à contrat nul :", col.count_documents({"contrat": None}))
