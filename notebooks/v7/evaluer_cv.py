"""Évaluation de l'extraction V7 (et rappel V6/lexique) sur les trois CV fictifs, formats PDF, DOCX et TXT.

    py notebooks/v7/evaluer_cv.py   → docs/demo/v7/evaluation_cv.json

Vérités : docs/demo/v7/*_verite.json (rédigées avant la première exécution). Règle d'appariement : voir les fichiers.
"""
import json
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
import config  # noqa: E402
import cv  # noqa: E402
from v7 import cv_v7, moteur  # noqa: E402
from v7.normalisation import cle  # noqa: E402

D = RACINE / "docs" / "demo" / "v7"


def contient(libelle_norm: str, variante: str) -> bool:
    return set(cle(variante).split()) <= set(libelle_norm.split())


def evaluer(detectes: list[dict], verite: dict) -> dict:
    tp_notions, fp, neutres, exclues = set(), [], [], []
    for d in detectes:
        lib = cle(d["libelle"])
        ex = [n for n, v in verite["exclure"].items() if d["skill_id"] in v or any(contient(lib, x) for x in v if not x.startswith("WR-"))]
        if ex:
            exclues.append(d["libelle"])
        notions = [n for n, vs in verite["attendues"].items() if any(contient(lib, v) for v in vs)]
        if notions and not ex:
            tp_notions.update(notions)
        elif any(contient(lib, v) for v in verite["neutres"]) and not ex:
            neutres.append(d["libelle"])
        else:
            fp.append(d["libelle"])
    fn = sorted(set(verite["attendues"]) - tp_notions)
    tp = len(tp_notions)
    p = tp / (tp + len(fp)) if tp + len(fp) else 0.0
    r = tp / len(verite["attendues"])
    return {"vp": tp, "fp": len(fp), "fn": len(fn), "precision": round(p, 3), "rappel": round(r, 3),
            "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0, "faux_positifs": fp, "faux_negatifs": fn,
            "neutres": neutres, "exclusions_violees": exclues}


def main():
    # Usage : py notebooks/v7/evaluer_cv.py [dossier_index] [fichier_sortie]
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else config.PROCESSED_DIR / "v7"
    nom_sortie = sys.argv[2] if len(sys.argv) > 2 else "evaluation_cv.json"
    ctx = moteur.charger_contexte(dossier, config.ROME_CSV_DIR)
    sortie = {"index": ctx.manifeste["sorties"]["index"]["contenu_sha256"],
              "versions": [ctx.manifeste["pipeline_version"], ctx.manifeste["dictionary_version"]], "cv": {}}
    for v in sorted(D.glob("cv0*_verite.json")):
        nom = v.name.removesuffix("_verite.json")
        verite = json.loads(v.read_text(encoding="utf-8"))
        res = {}
        for fmt in ("pdf", "docx", "txt"):
            f = D / f"{nom}.{fmt}"
            if nom.startswith("cv03") and fmt == "pdf":
                f = RACINE / "docs" / "demo" / "CV_fictif_assistant_comptable.pdf"
            t0 = time.perf_counter()
            texte = cv.lire_texte(f.read_bytes(), fmt)
            a = cv_v7.analyser(texte, ctx, ctx.libelles_rome)
            duree = round((time.perf_counter() - t0) * 1000)
            brut = json.dumps(a, ensure_ascii=False)
            fuites = [x for x in verite["confidentialite"]["absents_du_resultat"] if x in brut]
            ev = evaluer(a["competences"], verite)
            # Rappel V6 : lexique de 73 notions (même règle d'appariement, libellés des notions).
            v6 = cv.analyser(texte)
            ev6 = evaluer([{"skill_id": "", "libelle": n} for n in v6["competences_matching"] + v6["autres_notions"]], verite)
            res[fmt] = {"v7": ev, "lexique_73": {k: ev6[k] for k in ("vp", "fp", "fn", "precision", "rappel", "f1")},
                        "metiers": a["metiers_proposes"], "metier_attendu_trouve": any(
                            m["code_rome"] == verite["code_rome_attendu"] for m in a["metiers_proposes"]),
                        "fuites_donnees_personnelles": fuites, "duree_ms": duree,
                        "competences": sorted(c["skill_id"] for c in a["competences"])}
        res["formats_identiques"] = len({tuple(res[f]["competences"]) for f in ("pdf", "docx", "txt")}) == 1
        sortie["cv"][nom] = res
        r = res["txt"]["v7"]
        print(f"{nom}: VP {r['vp']} FP {r['fp']} FN {r['fn']} P {r['precision']} R {r['rappel']} F1 {r['f1']} | "
              f"lexique73 F1 {res['txt']['lexique_73']['f1']} | métier {res['txt']['metier_attendu_trouve']} | "
              f"formats identiques {res['formats_identiques']} | fuites {res['txt']['fuites_donnees_personnelles']}")
    # Agrégation micro (somme des VP, FP, FN puis ratios), séparément pour les CV historiques (01 à 03, ayant servi
    # au réglage des règles) et pour le CV 04 (test inédit, vérité figée avant exécution).
    groupes = {"historiques_cv01_03": [n for n in sortie["cv"] if not n.startswith("cv04")],
               "inedit_cv04": [n for n in sortie["cv"] if n.startswith("cv04")]}
    groupes["ensemble"] = list(sortie["cv"])
    for g, noms in groupes.items():
        if not noms:
            continue
        tot = {k: sum(sortie["cv"][n]["txt"]["v7"][k] for n in noms) for k in ("vp", "fp", "fn")}
        p = tot["vp"] / (tot["vp"] + tot["fp"]) if tot["vp"] + tot["fp"] else 0.0
        r = tot["vp"] / (tot["vp"] + tot["fn"]) if tot["vp"] + tot["fn"] else 0.0
        tot.update(precision=round(p, 3), rappel=round(r, 3), f1=round(2 * p * r / (p + r), 3) if p + r else 0.0)
        sortie[f"agrege_micro_txt_{g}"] = tot
        print(f"agrégé {g} :", tot)
    (D / nom_sortie).write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
