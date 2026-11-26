import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ref = Path(sys.argv[1])
now = Path(sys.argv[2])
for f in sorted((ref / "kpi").glob("*.csv")):
    a, b = pd.read_csv(f), pd.read_csv(now / "kpi" / f.name)
    print(f"KPI {f.stem:22} identique : {a.equals(b)}")
a = pd.read_csv(ref / "offres_clean.csv", dtype=str).sort_values("id_offre").reset_index(drop=True)
b = pd.read_csv(now / "offres_clean.csv", dtype=str).sort_values("id_offre").reset_index(drop=True)
print("Offres propres : mêmes identifiants :", a["id_offre"].tolist() == b["id_offre"].tolist(),
      "| mêmes colonnes :", list(a.columns) == list(b.columns), "| contenu identique :", a.equals(b))
d = pd.read_csv(now / "doublons_supprimes.csv", dtype=str)
print(d[["id_offre", "source", "titre", "regle_doublon", "doublon_de"]].to_string(index=False))
