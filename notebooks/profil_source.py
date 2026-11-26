"""Profil en lecture seule d'un CSV : encodage, séparateur, colonnes, remplissage, exemples."""
import csv
import sys

import pandas as pd

chemin = sys.argv[1]
brut = open(chemin, "rb").read(200_000)
print("BOM UTF-8 :", brut.startswith(b"\xef\xbb\xbf"))
encodage = None
for enc in ("utf-8-sig", "cp1252", "latin-1"):
    try:
        brut.decode(enc)
        encodage = enc
        break
    except UnicodeDecodeError:
        continue
print("Encodage lisible :", encodage)
echantillon = brut.decode(encodage, errors="replace")
sep = csv.Sniffer().sniff(echantillon.split("\n", 5)[0] + "\n").delimiter
print("Séparateur détecté :", repr(sep))

df = pd.read_csv(chemin, sep=sep, encoding=encodage, dtype=str, keep_default_na=False)
print(f"\nLignes : {len(df):,} | Colonnes : {df.shape[1]}")
print(f"Lignes entièrement identiques : {df.duplicated().sum():,}\n")
pd.set_option("display.width", 250)
for c in df.columns:
    s = df[c].str.strip()
    rempli = (s != "").mean()
    uniques = s[s != ""].nunique()
    ex = s[s != ""].head(3).map(lambda v: (v[:70] + "…") if len(v) > 70 else v).tolist()
    print(f"- {c!r:45} rempli {rempli:6.1%} | {uniques:>6} valeurs distinctes | ex. {ex}")
