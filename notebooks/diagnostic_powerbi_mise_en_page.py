"""Diagnostic de mise en page du rapport Power BI (PBIR), en lecture seule : pages, visuels, chevauchements,
débordements de page, titres probablement tronqués, axes de catégories longues en colonnes.

    py notebooks/diagnostic_powerbi_mise_en_page.py   → docs/powerbi_diagnostic_mise_en_page.md

Ne modifie aucun fichier Power BI. Les constats sont des présomptions géométriques : la validation visuelle se fait
dans Power BI Desktop (procédure : docs/powerbi_procedure_finitions.md).
"""
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DEF = RACINE / "powerbi" / "projet" / "WORKREPERE.Report" / "definition"
LARGEUR_CAR = 7.0          # px par caractère, police de titre 12 pt environ (estimation)


def titre(v):
    for t in v.get("visual", {}).get("visualContainerObjects", {}).get("title", []):
        e = t.get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value")
        if e:
            return e.strip("'")
    return None


def main():
    pages = json.loads((DEF / "pages" / "pages.json").read_text(encoding="utf-8"))
    lignes = ["# Diagnostic de mise en page Power BI (automatique, lecture seule)", "",
              "Présomptions géométriques calculées sur les fichiers PBIR ; à confirmer dans Power BI Desktop.", ""]
    total = {"visuels": 0, "chevauchements": 0, "debordements": 0, "titres": 0, "colonnes": 0}
    for pid in pages.get("pageOrder", []):
        p = json.loads((DEF / "pages" / pid / "page.json").read_text(encoding="utf-8"))
        W, H = p.get("width", 1280), p.get("height", 720)
        vis = []
        for f in sorted((DEF / "pages" / pid / "visuals").glob("*/visual.json")):
            v = json.loads(f.read_text(encoding="utf-8"))
            pos = v["position"]
            vis.append((v["name"], v.get("visual", {}).get("visualType", "groupe"), pos, titre(v)))
        lignes += [f"## {p.get('displayName', pid)} ({len(vis)} visuels, {W}×{H})", ""]
        total["visuels"] += len(vis)
        constats = []
        for i, (n, t, a, ti) in enumerate(vis):
            if a["x"] < 0 or a["y"] < 0 or a["x"] + a["width"] > W + 1 or a["y"] + a["height"] > H + 1:
                constats.append(f"- Débordement de page : `{t}` « {ti or n} » (x={a['x']:.0f}, y={a['y']:.0f}, "
                                f"{a['width']:.0f}×{a['height']:.0f})")
                total["debordements"] += 1
            if ti and len(ti) * LARGEUR_CAR > a["width"] - 16:
                constats.append(f"- Titre probablement tronqué : `{t}` « {ti} » ({len(ti)} caractères pour "
                                f"{a['width']:.0f} px)")
                total["titres"] += 1
            if t in ("clusteredColumnChart", "columnChart", "stackedColumnChart") and a["width"] < 500:
                constats.append(f"- Colonnes dans un cadre étroit ({a['width']:.0f} px) : `{t}` « {ti or n} » ; "
                                "étiquettes de catégories longues probables → envisager des barres horizontales")
                total["colonnes"] += 1
            for n2, t2, b, ti2 in vis[i + 1:]:
                ix = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
                iy = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"])
                if ix > 2 and iy > 2 and "groupe" not in (t, t2) and "shape" not in (t, t2) and "textbox" not in (t, t2):
                    constats.append(f"- Chevauchement {ix:.0f}×{iy:.0f} px : `{t}` « {ti or n} » / `{t2}` « {ti2 or n2} »")
                    total["chevauchements"] += 1
        lignes += (constats or ["- Aucun constat géométrique."]) + [""]
    lignes.insert(4, f"Total : {total}")
    lignes.insert(5, "")
    (RACINE / "docs" / "powerbi_diagnostic_mise_en_page.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(total)


if __name__ == "__main__":
    main()
