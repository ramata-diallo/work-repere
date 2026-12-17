"""Échantillons reproductibles (graine 20261216) pour contrôler les règles V7.3.1 :
- 40 occurrences jugées « non exigées » dans les descriptions ;
- 100 offres dont l'ancienne version tirait de l'intitulé la seule notion « Conseiller des responsables de service »
  (forme nominale), pour classer la détection supprimée.

    py notebooks/v7/echantillon_modalites.py   → docs/preuves_v7/echantillon_negations.csv, echantillon_formes_nominales.csv
"""
import csv
import random
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
import pandas as pd  # noqa: E402

import config  # noqa: E402
from v7 import referentiel as R  # noqa: E402

GRAINE = 20261216
ANCIEN = RACINE / ".claude" / "sauvegardes" / "v7.3_avant_correctifs_2026-12-17" / "index_v7.3"


def ecrire(nom, lignes):
    with open(RACINE / "docs" / "preuves_v7" / nom, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]), delimiter=";")
        w.writeheader()
        w.writerows(lignes)


def main():
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else config.PROCESSED_DIR / "v7"
    ref = pd.read_parquet(dossier / "referentiel_competences.parquet")
    lib = dict(zip(ref.skill_id, ref.canonical_label))
    ext = R.extracteur([{"skill_id": s, "aliases": list(a), "aliases_nominaux": list(n)}
                        for s, a, n in zip(ref.skill_id, ref.aliases, ref.aliases_nominaux)])
    off = pd.read_parquet(config.PROCESSED_DIR / "offres_clean.parquet", columns=["id_offre", "source", "titre", "description"])
    desc = off[off.description.fillna("").str.strip().ne("")].sort_values("id_offre")
    nie = []
    for o in desc.itertuples():
        nie += [(o.id_offre, x) for x in ext.occurrences(o.description) if x.nie]
    rnd = random.Random(GRAINE)
    tirage = rnd.sample(nie, min(40, len(nie)))
    ecrire("echantillon_negations.csv", [{"id_offre": i, "competence": lib.get(x.skill_id, x.skill_id), "extrait": x.preuve,
                                          "classement": ""} for i, x in sorted(tirage, key=lambda t: t[0])])
    print("occurrences non exigées :", len(nie))
    # Forme nominale tirée de l'intitulé (V7.3) : seule notion de l'offre.
    a = pd.read_parquet(ANCIEN / "offres_index_v7.parquet", columns=["offer_id", "observed_skill_ids", "extraction_evidence"])
    cible = [s for s, l in lib.items() if l == "Conseiller des responsables de service"][0]
    concernees = a[a.observed_skill_ids.map(lambda x: list(x) == [cible])]
    titres = off.set_index("id_offre")
    ids = sorted(concernees.offer_id)
    print("offres V7.3 n'ayant que cette notion :", len(ids),
          "dont depuis l'intitulé :", int(concernees.extraction_evidence.map(lambda e: all("|titre|" in x for x in e)).sum()))
    ech = random.Random(GRAINE).sample(ids, min(100, len(ids)))
    ecrire("echantillon_formes_nominales.csv", [
        {"id_offre": i, "source": titres.at[i, "source"], "titre": titres.at[i, "titre"],
         "description_disponible": isinstance(titres.at[i, "description"], str) and bool(titres.at[i, "description"].strip()),
         "classement": ""} for i in sorted(ech)])


if __name__ == "__main__":
    main()
