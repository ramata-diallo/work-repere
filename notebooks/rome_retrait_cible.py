"""Sécurisation ciblée des rattachements ROME validés : conserver ou retirer des libellés désignés, rien d'autre.

Entrées :
- le dossier des décisions en vigueur (`ID|statut|code|appellation|confiance|justification`, non modifié) ;
- une feuille de décisions finales (colonnes `id_correspondance`, `decision` = conserver / retirer, `motif`),
  une ligne par libellé examiné.

Règles :
- seuls les libellés de la feuille sont touchés ; toutes les autres lignes sont recopiées à l'identique ;
- un libellé de la feuille doit être VALIDÉ dans le jeu source (sinon refus : on ne retire pas ce qui n'est pas attribué) ;
- « retirer » -> statut ambigu, sans code ; la justification garde le code retiré et le motif ;
- « conserver » -> ligne inchangée, la justification mentionne la confirmation et son motif ;
- aucun nouveau code n'est proposé : la sécurisation ne fait que confirmer ou retirer l'existant.

Usage : py -I notebooks/rome_retrait_cible.py <decisions_source> <decisions_cible> <decisions_finales.csv> <date JJ/MM/AAAA>
Le dossier cible ne doit pas exister (aucun écrasement).
"""
import sys
from pathlib import Path

import pandas as pd

DECISIONS = {"conserver", "retirer"}


def lire_feuille(chemin: Path) -> pd.DataFrame:
    d = pd.read_csv(chemin, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    manquantes = {"id_correspondance", "decision", "motif"} - set(d.columns)
    if manquantes:
        raise ValueError(f"colonnes absentes : {sorted(manquantes)}")
    if d["id_correspondance"].duplicated().any():
        raise ValueError("libellé en double dans la feuille de décisions")
    inconnues = set(d["decision"]) - DECISIONS
    if inconnues:
        raise ValueError(f"décisions inconnues : {sorted(inconnues)}")
    if (d["motif"].str.strip() == "").any():
        raise ValueError("motif vide : chaque décision doit être justifiée")
    return d.set_index("id_correspondance")


def appliquer(source: Path, cible: Path, feuille: pd.DataFrame, ident: dict, date: str) -> pd.DataFrame:
    """Écrit le nouveau jeu de décisions ; renvoie le rapport (une ligne par libellé de la feuille)."""
    if cible.exists():
        raise SystemExit(f"{cible} existe déjà : aucun écrasement.")
    lots = {f.name: f.read_text(encoding="utf-8").splitlines() for f in sorted(source.glob("lot*.txt"))}
    vus, rapport, sorties = set(), [], {}
    for nom, lignes in lots.items():
        sortie = []
        for brut in lignes:
            if not brut.strip():
                continue
            num, statut = brut.split("|", 2)[:2]
            idc = ident[num]
            if idc not in feuille.index:
                sortie.append(brut)
                continue
            if statut != "v":
                raise ValueError(f"{idc} n'est pas validé dans le jeu source (statut {statut})")
            vus.add(idc)
            _, _, code, app, conf, texte = brut.split("|", 5)
            decision, motif = feuille.loc[idc, "decision"], feuille.loc[idc, "motif"].strip()
            if decision == "retirer":
                sortie.append(f"{num}|a|||Retiré le {date} ({code} validé auparavant) : {motif}")
            else:
                sortie.append(f"{num}|v|{code}|{app}|{conf}|{texte} — Sécurisation du {date} : conservé ; {motif}")
            rapport.append({"id_correspondance": idc, "code_rome": code, "decision": decision, "motif": motif})
        sorties[nom] = sortie
    absents = sorted(set(feuille.index) - vus)
    if absents:
        raise ValueError(f"libellés de la feuille absents du jeu source : {absents}")
    cible.mkdir(parents=True)
    for nom, sortie in sorties.items():
        (cible / nom).write_text("\n".join(sortie) + "\n", encoding="utf-8")
    return pd.DataFrame(rapport)


def main(source: Path, cible: Path, chemin_feuille: Path, date: str) -> None:
    feuille = lire_feuille(chemin_feuille)
    validation = pd.read_csv(source.parents[0] / "feuille_validation.csv", dtype=str, keep_default_na=False)
    ident = dict(zip(validation["identifiant"].str[4:], validation["identifiant"]))
    rapport = appliquer(source, cible, feuille, ident, date)
    rapport.to_csv(cible.parent / f"rapport_{cible.name}.csv", index=False, encoding="utf-8-sig")
    print(rapport.groupby("decision").size().to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
