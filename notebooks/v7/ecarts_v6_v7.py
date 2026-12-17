"""Écarts entre le champ historique `competences` (V6, 22 compétences) et l'extraction V7 sur les descriptions,
avec un extrait pour chaque cas (contrôle manuel des règles de contexte).

    py notebooks/v7/ecarts_v6_v7.py [dossier_index]   → docs/preuves_v7/ecarts_v6_v7.csv
"""
import csv
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
import pandas as pd  # noqa: E402

import config  # noqa: E402
from competences import COMPETENCES  # noqa: E402
from v7 import referentiel as R  # noqa: E402


def main():
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else config.PROCESSED_DIR / "v7"
    ref = pd.read_parquet(dossier / "referentiel_competences.parquet")
    ext = R.extracteur([{"skill_id": s, "aliases": list(a), "aliases_nominaux": list(n)}
                        for s, a, n in zip(ref.skill_id, ref.aliases, ref.aliases_nominaux)])
    off = pd.read_parquet(config.PROCESSED_DIR / "offres_clean.parquet", columns=["id_offre", "description", "competences"])
    off = off[off.description.fillna("").str.strip().ne("")]
    lignes = []
    for o in off.itertuples():
        v6 = {R.slug(c) for c in (o.competences if o.competences is not None else [])}
        occ = ext.occurrences(o.description)
        v7 = {x.skill_id for x in occ if not x.nie}
        for sid in sorted(v6 - v7):
            mods = [x for x in occ if x.skill_id == sid]
            lignes.append({"id_offre": o.id_offre, "competence": sid, "sens": "v6_seulement",
                           "modalites_v7": ",".join(x.modalite for x in mods) or "non détectée",
                           "extrait": mods[0].preuve if mods else ""})
        for sid in sorted((v7 - v6) & {R.slug(c) for c in COMPETENCES}):
            lignes.append({"id_offre": o.id_offre, "competence": sid, "sens": "v7_seulement", "modalites_v7": "",
                           "extrait": next(x.preuve for x in occ if x.skill_id == sid)})
    sortie = RACINE / "docs" / "preuves_v7" / "ecarts_v6_v7.csv"
    with open(sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id_offre", "competence", "sens", "modalites_v7", "extrait"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    print(len(off), "descriptions ;", len(lignes), "écarts ;",
          pd.DataFrame(lignes).groupby(["sens", "competence", "modalites_v7"]).size().to_string() if lignes else "")


if __name__ == "__main__":
    main()
