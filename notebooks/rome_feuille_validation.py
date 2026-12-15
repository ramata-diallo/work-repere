"""Feuille de validation sémantique des correspondances ROME (lecture seule, aucun appel d'API).

Assemble, pour chaque libellé CSP (champ `metier`) et chaque titre Région IDF sans code natif :
- les correspondances exactes avec les appellations officielles du ROME v62 ;
- les 5 propositions ROMEO figées (code, appellation, score) ;
- le contexte réel des offres (versant, catégorie majoritaires).

Usage : py -I notebooks/rome_feuille_validation.py <dossier des réponses ROMEO> <sortie.csv>
"""
import json
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
import common  # noqa: E402
import config  # noqa: E402
import enrichissement_rome as er  # noqa: E402
import rome_referentiel as rr  # noqa: E402


def principal(dossier_reponses: Path, sortie: Path) -> pd.DataFrame:
    entree = pd.read_csv(config.ROOT / "data/referentiels/romeo/production_entree.csv", dtype=str,
                         keep_default_na=False)
    reponses = {p["identifiant"]: p.get("metiersRome") or []
                for f in sorted(Path(dossier_reponses).glob("reponse_lot_*.json"))
                for p in json.loads(f.read_text(encoding="utf-8"))}
    ref = rr.charger(config.ROME_CSV_DIR, common.metiers_rome(config.ROME_FILE))
    index = er.index_appellations(ref["appellations"])
    offres = pd.read_parquet(config.CLEAN_FILE, columns=["source", "metier", "titre", "code_rome", "versant",
                                                         "categorie"])
    lignes = []
    for _, e in entree.iterrows():
        champ = e["champ_source"]
        sel = offres[(offres["source"] == e["source"]) & offres["code_rome"].isna()
                     & (offres[champ].astype("string").str.strip() == e["intitule"])]
        exact = er.correspondance_exacte(e["intitule"], index)
        props = reponses.get(e["identifiant"], [])
        ligne = {"identifiant": e["identifiant"], "source": e["source"], "champ_source": champ,
                 "libelle_source": e["intitule"], "nb_offres": int(e["nb_offres"]), "nb_offres_controle": len(sel),
                 "contexte_utilise": e["contexte"],
                 "versants": "; ".join(f"{k} {v:.0%}" for k, v in
                                       sel["versant"].value_counts(normalize=True).head(3).items()),
                 "categories": "; ".join(f"{k} {v:.0%}" for k, v in
                                         sel["categorie"].value_counts(normalize=True).head(3).items()),
                 "exacte_codes": ";".join(sorted({c for c, _, _ in exact})),
                 "exacte_appellations": " | ".join(f"{c} {o} {l}" for c, o, l in exact)}
        for i in range(5):
            p = props[i] if i < len(props) else {}
            ligne[f"romeo{i + 1}_code"] = p.get("codeRome")
            ligne[f"romeo{i + 1}_ogr"] = p.get("codeAppellation")
            ligne[f"romeo{i + 1}_appellation"] = p.get("libelleAppellation")
            ligne[f"romeo{i + 1}_score"] = p.get("scorePrediction")
        lignes.append(ligne)
    feuille = pd.DataFrame(lignes)
    feuille["libelle_fiche_romeo1"] = feuille["romeo1_code"].map(ref["fiches"]["libelle_rome"])
    feuille.to_csv(sortie, index=False, encoding="utf-8")
    return feuille


if __name__ == "__main__":
    f = principal(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"{len(f)} libellés ; écarts d'effectif : {int((f.nb_offres != f.nb_offres_controle).sum())} ; "
          f"sans proposition ROMEO : {int(f.romeo1_code.isna().sum())}")
