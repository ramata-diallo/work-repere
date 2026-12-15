"""Révision des décisions ROME après l'audit sémantique indépendant (14/12/2026).

Entrées :
- le dossier des décisions en vigueur (`ID|statut|code|appellation|confiance|justification`, non modifié) ;
- la mesure de concordance des intitulés (`rome_concordance_intitules.py`, 100 % des offres de chaque libellé) ;
- la feuille de revue sémantique remplie par l'auditeur et son contre-échantillon (colonnes `id_correspondance`,
  une colonne d'avis dont le nom commence par `avis` : confirme / douteux / a_retirer, une colonne de motif dont le nom
  commence par `motif`).

Règle appliquée aux seuls libellés VALIDÉS (les autres décisions sont recopiées telles quelles) :
1. avis « a_retirer » -> retiré (statut ambigu), quel que soit le taux : la lecture humaine prime sur la mesure lexicale ;
2. avis « confirme » -> conservé ; la justification mentionne l'audit et le taux mesuré ;
3. avis « douteux » ou libellé non revu -> conservé seulement si au moins 90 % des intitulés réels portent le
   vocabulaire de la fiche ; sinon retiré. Un libellé douteux conservé passe en confiance moyenne.
Le seuil de 90 % est calibré sur les avis de l'audit (libellés confirmés : médiane 100 %, premier quartile 95 % ;
libellés à retirer : médiane 53 %). La mesure lexicale ne peut que sous-estimer une concordance (synonymes non
reconnus) ou la surestimer par un mot commun ; elle ne remplace pas la lecture, d'où la priorité donnée à l'avis.

Usage : py -I notebooks/rome_revision_audit.py <decisions_source> <decisions_cible> <concordance.csv>
        <revue_auditeur.csv> <contre_echantillon.csv> <rapport.csv>
Le dossier cible ne doit pas exister (aucun écrasement).
"""
import sys
from pathlib import Path

import pandas as pd

SEUIL = 0.90
DATE = "14/12/2026"


def _avis(chemin: Path) -> pd.DataFrame:
    """id_correspondance, avis, motif : colonnes d'avis et de motif repérées par le début de leur nom."""
    d = pd.read_csv(chemin, dtype=str, encoding="utf-8-sig")
    col_avis = next(c for c in d.columns if c.startswith("avis"))
    col_motif = next(c for c in d.columns if c.startswith("motif"))
    return d.rename(columns={col_avis: "avis", col_motif: "motif"})[["id_correspondance", "avis", "motif"]]


def lire_avis(revue: Path, contre: Path) -> pd.DataFrame:
    avis = pd.concat([_avis(revue), _avis(contre)], ignore_index=True)
    # Un même libellé peut figurer dans deux lots (CSP-0026) : avis identiques exigés, une seule ligne gardée.
    doublons = avis[avis.duplicated("id_correspondance", keep=False)]
    if doublons.groupby("id_correspondance")["avis"].nunique().gt(1).any():
        raise ValueError("Avis contradictoires pour un même libellé.")
    return avis.drop_duplicates("id_correspondance")


def main(source: Path, cible: Path, concordance: Path, revue: Path, contre: Path, rapport: Path) -> None:
    if cible.exists():
        raise SystemExit(f"{cible} existe déjà : aucun écrasement.")
    conc = pd.read_csv(concordance, encoding="utf-8-sig").set_index("id_correspondance")
    avis = lire_avis(revue, contre).set_index("id_correspondance")
    feuille = pd.read_csv(source.parents[0] / "feuille_validation.csv", dtype=str, keep_default_na=False)
    ident = dict(zip(feuille["identifiant"].str[4:], feuille["identifiant"]))
    cible.mkdir(parents=True)
    lignes_rapport = []
    for fichier in sorted(source.glob("lot*.txt")):
        sortie = []
        for brut in fichier.read_text(encoding="utf-8").splitlines():
            if not brut.strip():
                continue
            num, statut = brut.split("|", 2)[:2]
            idc = ident[num]
            a = avis["avis"].get(idc, "non_revu")
            motif = avis["motif"].get(idc, "")
            if statut != "v":
                sortie.append(brut)
                if idc in avis.index:
                    lignes_rapport.append({"id_correspondance": idc, "avis_audit": a, "taux_concordance": None,
                                           "decision_avant": statut, "decision_apres": statut,
                                           "regle": "non validé : décision prudente maintenue"})
                continue
            _, _, code, app, conf, texte = brut.split("|", 5)
            taux = float(conc.loc[idc, "taux_concordance"])
            pct = f"{taux:.0%}".replace("%", " %")
            if a == "a_retirer":
                regle, garde = "1 : retiré sur avis de l'audit", False
            elif a == "confirme":
                regle, garde = "2 : conservé, confirmé par l'audit", True
            elif taux >= SEUIL:
                regle, garde = f"3 : conservé, concordance >= {SEUIL:.0%}", True
            else:
                regle, garde = f"3 : retiré, concordance < {SEUIL:.0%}", False
            if garde:
                nconf = "m" if a == "douteux" else conf
                ajout = f" — Révision du {DATE} : {pct} des intitulés réels concordent avec la fiche"
                ajout += " ; confirmé par l'audit indépendant" if a == "confirme" else ""
                ajout += f" ; réserve de l'audit : {motif}" if a == "douteux" else ""
                sortie.append(f"{num}|v|{code}|{app}|{nconf}|{texte}{ajout}")
                apres = "v" + ("" if nconf == conf else " (confiance moyenne)")
            else:
                raison = (f"avis de l'audit indépendant : {motif}" if a == "a_retirer" else
                          f"groupe d'offres hétérogène, {pct} des intitulés réels concordent avec la fiche {code} "
                          f"(seuil {SEUIL:.0%})" + (f" ; réserve de l'audit : {motif}" if a == "douteux" else ""))
                sortie.append(f"{num}|a|||Retiré le {DATE} ({code} validé le 12/12) : {raison}")
                apres = "a"
            lignes_rapport.append({"id_correspondance": idc, "avis_audit": a, "taux_concordance": taux,
                                   "decision_avant": "v", "decision_apres": apres, "regle": regle})
        (cible / fichier.name).write_text("\n".join(sortie) + "\n", encoding="utf-8")
    pd.DataFrame(lignes_rapport).to_csv(rapport, index=False, encoding="utf-8-sig")
    r = pd.DataFrame(lignes_rapport)
    print(r.groupby(["avis_audit", "decision_apres"]).size().to_string())


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:7]))
