"""Construit la table figée des correspondances ROME à partir des décisions de validation sémantique.

Entrées (aucun appel d'API) :
- la feuille de validation (`data/referentiels/romeo/feuille_validation.csv`) : libellés, correspondance exacte,
  propositions ROMEO conservées ;
- les fichiers de décisions (`ID|statut|code|appellation|confiance|justification`, une ligne par libellé) ;
- le référentiel ROME v62 vérifié (`config.ROME_CSV_DIR`).

Sortie : `referentiels/correspondances_rome.csv`, relue ensuite par `enrichissement_rome.lire_table`.

Usage : py -I notebooks/rome_table_correspondances.py <dossier_decisions> [<sortie>]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]

import pandas as pd  # noqa: E402

import config  # noqa: E402
from enrichissement_rome import COLONNES_TABLE, lire_table, normaliser  # noqa: E402
from rome_referentiel import charger  # noqa: E402

STATUT = {"v": "validee", "a": "ambigue", "r": "rejetee", "n": "non_resolue"}
CONFIANCE = {"e": "elevee", "m": "moyenne"}
DATE_DECISION = "2026-12-12"   # date par défaut : premier jeu de décisions


def date_decisions(dossier: Path) -> str:
    """Date du jeu de décisions, lue dans le nom du dossier « decisions_AAAA-MM-JJ » (sinon la date par défaut)."""
    nom = dossier.name.removeprefix("decisions_")
    return nom if re.fullmatch(r"\d{4}-\d{2}-\d{2}", nom) else DATE_DECISION


def lire_decisions(dossier: Path) -> pd.DataFrame:
    lignes = []
    for fichier in sorted(dossier.glob("lot*.txt")):
        for brut in fichier.read_text(encoding="utf-8").splitlines():
            if not brut.strip():
                continue
            parties = brut.split("|", 5)
            if parties[1] != "v":
                # ligne non validée : « ID|statut|||motif » (pas de code, d'appellation ni de confiance)
                parties = brut.split("|", 4)
                parties = parties[:4] + [""] + parties[4:]
            if len(parties) != 6:
                raise ValueError(f"{fichier.name} : ligne mal formée : {brut[:60]}")
            lignes.append(dict(zip(("num", "statut", "code", "app", "conf", "texte"), parties)))
    d = pd.DataFrame(lignes)
    if d["num"].duplicated().any():
        raise ValueError("Décision en double pour un même libellé.")
    if not d["statut"].isin(STATUT).all():
        raise ValueError("Statut de décision inconnu.")
    return d


def appellations_exactes(texte: str) -> dict[str, tuple[str, str]]:
    """'K1307 404269 Libellé | ...' -> {code: (ogr, libellé)}."""
    sortie = {}
    for morceau in filter(None, (m.strip() for m in texte.split("|"))):
        code, ogr, libelle = morceau.split(" ", 2)
        sortie.setdefault(code, (ogr, libelle))
    return sortie


def construire(feuille: pd.DataFrame, decisions: pd.DataFrame, ref, date: str = DATE_DECISION) -> pd.DataFrame:
    feuille = feuille.assign(num=feuille["identifiant"].str[4:])
    manquants = set(feuille["num"]) ^ set(decisions["num"])
    if manquants:
        raise ValueError(f"Décisions et libellés ne correspondent pas : {sorted(manquants)[:5]}")
    fusion = feuille.merge(decisions, on="num", validate="one_to_one")
    appellations = ref["appellations"].set_index("code_ogr")
    sortie = []
    for _, r in fusion.iterrows():
        exactes = appellations_exactes(r["exacte_appellations"])
        romeo = [(r[f"romeo{k}_code"], r[f"romeo{k}_ogr"], r[f"romeo{k}_appellation"], r[f"romeo{k}_score"])
                 for k in range(1, 6) if r[f"romeo{k}_code"]]
        ligne = {
            "id_correspondance": r["identifiant"], "source": r["source"], "champ_source": r["champ_source"],
            "libelle_source": r["libelle_source"], "libelle_normalise": normaliser(r["libelle_source"]),
            "nb_offres": r["nb_offres"], "contexte_utilise": r["contexte_utilise"],
            "correspondance_exacte": r["exacte_codes"] or pd.NA,
            "romeo_propositions": ";".join(f"{c}:{o}:{s}" for c, o, _, s in romeo) or pd.NA,
            "romeo_score_1": romeo[0][3] if romeo else pd.NA,
            "statut_validation": STATUT[r["statut"]], "version_rome": ref["version"],
            "date_decision": date,
            "code_rome": pd.NA, "libelle_fiche_rome": pd.NA, "code_ogr_appellation": pd.NA,
            "libelle_appellation": pd.NA, "methode": pd.NA, "confiance": pd.NA, "justification": pd.NA,
            "motif": pd.NA,
        }
        if r["statut"] != "v":
            if r["code"] or r["app"] or r["conf"]:
                raise ValueError(f"{r['identifiant']} : code renseigné sur une ligne non validée.")
            ligne["motif"] = r["texte"]
            sortie.append(ligne)
            continue
        code = r["code"]
        if code not in ref["fiches"].index:
            raise ValueError(f"{r['identifiant']} : code {code} absent du référentiel v{ref['version']}.")
        par_exacte, par_romeo = code in exactes, any(c == code for c, *_ in romeo)
        if r["app"] == "ex":
            if not par_exacte:
                raise ValueError(f"{r['identifiant']} : appellation exacte annoncée mais absente.")
            ogr, libelle = exactes[code]
        elif r["app"] == "r":
            if not par_romeo:
                raise ValueError(f"{r['identifiant']} : code {code} absent des propositions ROMEO.")
            _, ogr, libelle, _ = next(p for p in romeo if p[0] == code)
        elif r["app"] == "":
            ogr = libelle = pd.NA
        else:
            raise ValueError(f"{r['identifiant']} : appellation de référence inconnue « {r['app']} ».")
        if pd.notna(ogr):
            ogr_int = str(ogr).strip()
            if ogr_int not in appellations.index or appellations.loc[ogr_int, "code_rome"] != code:
                raise ValueError(f"{r['identifiant']} : appellation {ogr} non rattachée à {code} dans le référentiel.")
            libelle = appellations.loc[ogr_int, "libelle"]   # libellé officiel du référentiel
        methode = ("exacte_et_romeo" if par_exacte and par_romeo else "exacte" if par_exacte
                   else "romeo_verifiee" if par_romeo else "verification_manuelle")
        ligne.update(code_rome=code, libelle_fiche_rome=ref["fiches"].loc[code, "libelle_rome"],
                     code_ogr_appellation=ogr, libelle_appellation=libelle, methode=methode,
                     confiance=CONFIANCE[r["conf"]], justification=r["texte"])
        sortie.append(ligne)
    return pd.DataFrame(sortie, columns=list(COLONNES_TABLE))


def main() -> int:
    dossier = Path(sys.argv[1])
    cible = Path(sys.argv[2]) if len(sys.argv) > 2 else config.ROME_CORRESPONDANCES
    feuille = pd.read_csv(RACINE / "data" / "referentiels" / "romeo" / "feuille_validation.csv",
                          dtype=str, keep_default_na=False)
    ref = charger(config.ROME_CSV_DIR)
    table = construire(feuille, lire_decisions(dossier), ref, date_decisions(dossier))
    cible.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(cible, index=False, encoding="utf-8", lineterminator="\n")
    relue = lire_table(cible)      # mêmes contrôles que le pipeline
    print(f"{len(relue)} libellés ; statuts : {relue['statut_validation'].value_counts().to_dict()}")
    v = relue[relue["statut_validation"] == "validee"]
    print(f"méthodes : {v['methode'].value_counts().to_dict()} ; confiance : {v['confiance'].value_counts().to_dict()}")
    print(f"offres couvertes par les libellés validés : {v['nb_offres'].astype(int).sum()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
