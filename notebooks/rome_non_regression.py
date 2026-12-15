"""Non-régression de l'enrichissement ROME : compare une exécution à l'export de référence, offre par offre.

Lecture seule. Contrôles :
1. mêmes identifiants d'offres (id_offre), sans doublon ;
2. toutes les colonnes historiques identiques valeur par valeur (NA compris), après alignement sur id_offre ;
3. seules les colonnes enrichies sont ajoutées ;
4. codes natifs : jamais de code natif et de code enrichi sur la même offre ; LBA inchangé (effectif, codes) ;
5. indicateurs historiques : fichiers CSV de référence identiques dans le nouveau dossier kpi/.

Usage : py -I notebooks/rome_non_regression.py <dossier_reference> <dossier_essai>
Code de sortie 0 si tout est conforme, 1 sinon.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd

ENRICHIES = {"code_rome_enrichi", "metier_rome_enrichi", "appellation_rome_enrichie",
             "code_ogr_appellation_enrichie", "methode_rome_enrichi", "confiance_rome_enrichi",
             "id_correspondance_rome"}


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def comparer(ref: pd.DataFrame, essai: pd.DataFrame) -> list[str]:
    ecarts = []
    if ref["id_offre"].duplicated().any() or essai["id_offre"].duplicated().any():
        ecarts.append("identifiant d'offre en double")
    if set(ref["id_offre"]) != set(essai["id_offre"]):
        ecarts.append(f"identifiants différents : {len(set(ref['id_offre']) ^ set(essai['id_offre']))}")
        return ecarts
    ajoutees = set(essai.columns) - set(ref.columns)
    if ajoutees != ENRICHIES:
        ecarts.append(f"colonnes ajoutées inattendues : {sorted(ajoutees ^ ENRICHIES)}")
    if set(ref.columns) - set(essai.columns):
        ecarts.append(f"colonnes historiques disparues : {sorted(set(ref.columns) - set(essai.columns))}")
    a = ref.set_index("id_offre").sort_index()
    b = essai.set_index("id_offre").sort_index()[a.columns]
    for col in a.columns:
        x, y = a[col], b[col]
        if str(x.dtype) != str(y.dtype):
            ecarts.append(f"{col} : type {x.dtype} -> {y.dtype}")
            continue
        if x.map(type).eq(list).any() or x.dtype == object and x.map(lambda v: hasattr(v, "tolist")).any():
            diff = (x.map(lambda v: repr(list(v)) if v is not None and not isinstance(v, float) else repr(v))
                    != y.map(lambda v: repr(list(v)) if v is not None and not isinstance(v, float) else repr(v)))
        else:
            diff = ~((x == y).fillna(False) | (x.isna() & y.isna()))
        if diff.any():
            ecarts.append(f"{col} : {int(diff.sum())} valeurs modifiées")
    if (b["code_rome"].notna() & essai.set_index("id_offre").sort_index()["code_rome_enrichi"].notna()).any():
        ecarts.append("une offre porte à la fois un code natif et un code enrichi")
    return ecarts


def main() -> int:
    ref_dir, essai_dir = Path(sys.argv[1]), Path(sys.argv[2])
    ref = pd.read_parquet(ref_dir / "offres_clean.parquet")
    essai = pd.read_parquet(essai_dir / "offres_clean.parquet")
    print(f"référence : {len(ref)} offres, sha256 {empreinte(ref_dir / 'offres_clean.parquet')[:12]}…")
    print(f"essai     : {len(essai)} offres")
    ecarts = comparer(ref, essai)

    lba_ref, lba = ref[ref["source"] == "la_bonne_alternance"], essai[essai["source"] == "la_bonne_alternance"]
    print(f"LBA : {len(lba)} offres, {lba['code_rome'].nunique()} codes natifs distincts "
          f"(référence : {len(lba_ref)}, {lba_ref['code_rome'].nunique()})")
    enr = essai[essai["code_rome_enrichi"].notna()]
    print(f"offres enrichies : {len(enr)} ; par source : {enr['source'].value_counts().to_dict()}")
    print(f"par méthode : {enr['methode_rome_enrichi'].value_counts().to_dict()}")
    print(f"par confiance : {enr['confiance_rome_enrichi'].value_counts().to_dict()}")

    kpi_ref, kpi_essai = ref_dir / "kpi", essai_dir / "kpi"
    if kpi_ref.is_dir():
        for f in sorted(kpi_ref.glob("*.csv")):
            g = kpi_essai / f.name
            if not g.exists():
                ecarts.append(f"indicateur historique absent : {f.name}")
            elif empreinte(f) != empreinte(g):
                ecarts.append(f"indicateur historique modifié : {f.name}")
        nouveaux = sorted({g.name for g in kpi_essai.glob("*.csv")} - {f.name for f in kpi_ref.glob("*.csv")})
        print(f"indicateurs historiques comparés : {len(list(kpi_ref.glob('*.csv')))} ; nouveaux : {nouveaux}")

    print("CONFORME" if not ecarts else "ÉCARTS :\n- " + "\n- ".join(ecarts))
    return 0 if not ecarts else 1


if __name__ == "__main__":
    raise SystemExit(main())
