"""Mise en page du rapport Power BI WORKREPÈRE (PBIR) : grille commune, en-têtes de page, sous-titres, thème.

    py -I powerbi/mise_en_page.py            → applique (idempotent)
    py -I powerbi/mise_en_page.py --verifier → contrôle seulement (code 1 si l'état diffère)

Ne touche ni au modèle sémantique (TMDL), ni aux mesures, ni aux relations, ni aux requêtes, ni aux liaisons de champs,
filtres ou interactions des visuels : seuls `position`, `visualContainerObjects.title/subTitle` et les en-têtes de page
(zones de texte ajoutées) sont écrits, plus le thème personnalisé `WORKREPERE` (StaticResources/RegisteredResources).
Fermer Power BI Desktop avant de l'exécuter (Desktop réécrit les fichiers à l'enregistrement).

Grille (canevas 1280 × 720) : marge 20 px ; gouttière 16 px ; colonne de filtres x = 1040, largeur 220 ;
zone de contenu x = 20 à 1024 (pages avec filtres) ou 20 à 1260 (pages sans filtres) ; en-tête y = 12, hauteur 48 ;
contenu y = 72 à 700.
"""
import json
import sys
from pathlib import Path

RAPPORT = Path(__file__).resolve().parent / "projet" / "WORKREPERE.Report"
DEF = RAPPORT / "definition"
VERSIONS = {"visual": "2.16.0", "report": "3.5.0", "page": "2.4.0"}
THEME_NOM = "WORKREPERE.json"
SCHEMA_VISUEL = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
                 "visualContainer/2.4.0/schema.json")

# Couleurs : jetons du site (site/static/css/tokens.css).
FORET, TEXTE_2, INTRO, ACTION, PETROLE, BORDURE, APP = ("#142D32", "#5B6B70", "#3D4F53", "#B84920", "#0F5C63",
                                                       "#ECE7DF", "#F7F8FA")

G, M, Y0, YB = 16, 20, 72, 700           # gouttière, marge, haut et bas du contenu
FILTRES = {"Source": (72, 140), "Région": (228, 250), "Statut à la date de référence": (494, 206)}


def rangee(n, x0, largeur):
    """n cadres de même largeur entre x0 et x0 + largeur, séparés par la gouttière."""
    w = (largeur - G * (n - 1)) / n
    return [(x0 + i * (w + G), w) for i in range(n)]


def _kpi(prefixes, y, h, x0=M, largeur=1004):
    return {p: (x, y, w, h) for p, (x, w) in zip(prefixes, rangee(len(prefixes), x0, largeur))}


# Pages : en-tête (titre, question analytique), positions par préfixe de nom de visuel, sous-titres.
PAGES = {
    "7695324abac16a75a7dc": {
        "titre": "Vue d'ensemble du corpus",
        "question": "Combien d'offres, de quelles sources, publiées quand, et avec quel statut à la date de référence ?",
        "positions": {
            **_kpi(["aee368", "c7ac7a", "d879af", "063bff", "e0f719"], Y0, 104),
            "0f143f": (M, 192, 600, 388),
            "61e3e7": (636, 192, 388, 388),
            **_kpi(["b5e218", "77b5fe", "5cad24"], 596, 104),
        },
        "titres": {"61e3e7": ("Offres par source",
                              "Corpus non représentatif du marché national : 96,2 % des offres viennent de la "
                              "fonction publique (Choisir le Service Public).")},
    },
    "2fcf1acfc13b4fb48f56": {
        "titre": "Territoires",
        "question": "Où se situent les offres, et pour quelle part la région est-elle connue ?",
        "positions": {"2f5311": (M, Y0, 520, 628), "54678c": (556, Y0, 468, 492), "0c0ba9": (556, 580, 468, 120)},
        "titres": {"54678c": ("Part de chaque région", "Parmi les offres dont la région est connue."),
                   "2f5311": ("Offres par région",
                              "« Non renseignée » : offres dont la région est inconnue (dont collectivités "
                              "d'outre-mer sans rattachement régional).")},
    },
    "a708e7507a904943b1c5": {
        "titre": "Métiers et compétences",
        "question": "Quelles compétences les annonces citent-elles, et quels métiers sont représentés ?",
        "positions": {"92b5a5": (M, Y0, 492, 508), "fa7fac": (528, Y0, 496, 508),
                      **_kpi(["29e7b0", "e530a5", "f8ee6e", "a98d8a"], 596, 104)},
        "titres": {"92b5a5": ("Offres distinctes citant chaque compétence",
                              "Dictionnaire historique de 22 compétences, lu dans les descriptions ; le "
                              "référentiel enrichi du moteur V7 n'est pas intégré à ce modèle.")},
    },
    "269621f3f00842268ea7": {
        "titre": "Métiers ROME",
        "question": "Quelle part des offres est rattachée au ROME, par code natif ou déduit ?",
        "positions": {**_kpi(["4b8e41", "7867b6", "561e8a", "5d9b8e"], Y0, 104),
                      "58f5a2": (M, 192, 1004, 240), "be2796": (M, 448, 600, 252), "23727d": (636, 448, 388, 252)},
        "titres": {"58f5a2": ("Couverture ROME par source",
                              "Code natif (fourni par La Bonne Alternance) ou déduit (table de correspondance "
                              "validée) ; chaque offre comptée une fois."),
                   "be2796": ("Métiers ROME déduits",
                              "Codes déduits de l'intitulé par la table validée, jamais appliqués à une offre au "
                              "code natif ; offres sans code déduit exclues du graphique.")},
    },
    "5bfe38caae44490fb332": {
        "titre": "Qualité des données",
        "question": "Quels champs sont renseignés, par source, et quelle confiance accorder aux dates ?",
        "pleine_largeur": True,
        "positions": {"b2d637": (M, Y0, 1240, 300), "d966bb": (M, 388, 612, 312), "858197": (648, 388, 612, 312)},
        "titres": {"b2d637": ("Taux de couverture par source",
                              "Part des offres dont le champ est renseigné ; une cellule vide signifie un champ "
                              "absent de la source, pas un taux nul.")},
    },
    "896b5c090bd048a2a135": {
        "titre": "Contrôle",
        "question": "Les indicateurs de Power BI concordent-ils avec le Parquet et MongoDB ?",
        "pleine_largeur": True,
        "positions": {"1941d3": (M, Y0, 1240, 628)},
        "titres": {"1941d3": ("Indicateurs de contrôle (à exporter pour la concordance)",
                              "Valeurs calculées par les mesures DAX ; la comparaison avec le Parquet et MongoDB "
                              "est faite par notebooks/controle_concordance_powerbi.py, hors de Power BI.")},
    },
}


LIBELLES_COLONNES = {"region_affichage": "Région", "nom_source": "Source", "metier_rome": "Métier ROME",
                     "date_reference_statut": "Date de référence du statut",
                     "qualite_date_publication": "Qualité de la date de publication",
                     "methode_rome_enrichi": "Méthode", "confiance_rome_enrichi": "Confiance"}
COLONNES_LIBRES = ("1941d3",)   # table de contrôle exportée pour la concordance : laissée telle quelle
# Catégorie vide masquée : offres sans code déduit (be2796, elle écrasait l'échelle) ; offres sans code natif
# (fa7fac, table intitulée « La Bonne Alternance uniquement »).
SANS_VIDE = {"be2796": ("Offres", "metier_rome_enrichi"), "fa7fac": ("MetierROME", "metier_rome")}


def filtre_non_vide(table, colonne):
    """Filtre de visuel « n'est pas vide » (format écrit par Power BI Desktop)."""
    return {"name": "wrNonVide" + colonne[:12], "type": "Categorical",
            "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": colonne}},
            "filter": {"Version": 2, "From": [{"Name": "o", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"Not": {"Expression": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "o"}},
                                                       "Property": colonne}}],
                           "Values": [[{"Literal": {"Value": "null"}}]]}}}}}]}}


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def texte(s):
    return lit("'" + s.replace("'", "''") + "'")


def entete(page_id, cfg):
    largeur = 1240 if cfg.get("pleine_largeur") else 1004
    para = [{"textRuns": [{"value": cfg["titre"],
                           "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": "16pt", "color": FORET}}]},
            {"textRuns": [{"value": cfg["question"],
                           "textStyle": {"fontFamily": "Segoe UI", "fontSize": "10pt", "color": TEXTE_2}}]}]
    return {"$schema": SCHEMA_VISUEL, "name": "wrEntete" + page_id[:12],
            "position": {"x": M, "y": 8, "z": 0, "width": largeur, "height": 58, "tabOrder": 0},
            "visual": {"visualType": "textbox",
                       "objects": {"general": [{"properties": {"paragraphs": para}}]},
                       "visualContainerObjects": {"background": [{"properties": {"show": lit("false")}}],
                                                  "border": [{"properties": {"show": lit("false")}}],
                                                  "padding": [{"properties": {k: lit("0D") for k in
                                                                              ("top", "bottom", "left", "right")}}],
                                                  "title": [{"properties": {"show": lit("false")}}]}}}


def theme():
    """Thème WORKREPÈRE : couleurs du site, Segoe UI (présente sous Windows), titres à la ligne, cartes sobres."""
    titre_visuel = {"fontFamily": "Segoe UI Semibold", "fontSize": 12, "fontColor": {"solid": {"color": FORET}},
                    "titleWrap": True}
    return {
        "name": "WORKREPERE",
        "dataColors": [ACTION, PETROLE, "#F4B88C", "#6D5A8F", "#326E9D", "#AD6800", "#267A63", FORET,
                       "#E97832", "#DCEBEA", "#813215", "#9AA5A7"],
        "foreground": FORET, "foregroundNeutralSecondary": TEXTE_2, "foregroundNeutralTertiary": "#9AA5A7",
        "background": "#FFFFFF", "backgroundLight": "#F5F2EB", "backgroundNeutral": "#CFC8BC",
        "tableAccent": PETROLE, "good": "#267A63", "neutral": "#AD6800", "bad": "#B93838",
        "maximum": ACTION, "center": "#F4B88C", "minimum": "#FFF1E7", "null": "#E6E2DA",
        "textClasses": {
            "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 26, "color": FORET},
            "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": FORET},
            "header": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": FORET},
            "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": INTRO},
        },
        "visualStyles": {
            "*": {"*": {
                "title": [titre_visuel],
                "subTitle": [{"show": False, "fontFamily": "Segoe UI", "fontSize": 10, "fontColor": {"solid": {"color": TEXTE_2}},
                              "titleWrap": True}],
                "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": BORDURE}}, "radius": 8}],
                "dropShadow": [{"show": False}],
                "padding": [{"top": 10, "bottom": 10, "left": 12, "right": 12}],
            }},
            "page": {"*": {"background": [{"color": {"solid": {"color": APP}}, "transparency": 0}],
                           "outspace": [{"color": {"solid": {"color": APP}}, "transparency": 0}]}},
            "card": {"*": {
                "title": [{**titre_visuel, "fontFamily": "Segoe UI", "fontSize": 10,
                           "fontColor": {"solid": {"color": INTRO}}}],
                "labels": [{"color": {"solid": {"color": FORET}}, "fontSize": 24, "fontFamily": "Segoe UI Semibold",
                            "labelDisplayUnits": 1}],
                "categoryLabels": [{"show": False}],
            }},
            "slicer": {"*": {"header": [{"fontColor": {"solid": {"color": FORET}}, "textSize": 10}],
                             "items": [{"fontColor": {"solid": {"color": INTRO}}, "textSize": 10}]}},
            "tableEx": {"*": {"columnHeaders": [{"fontColor": {"solid": {"color": FORET}},
                                                 "backColor": {"solid": {"color": "#F5F2EB"}}, "fontSize": 10,
                                                 "wordWrap": True, "autoSizeColumnWidth": False}],
                              "values": [{"fontColor": {"solid": {"color": INTRO}}, "fontSize": 10}],
                              "total": [{"fontColor": {"solid": {"color": FORET}}}]}},
            "clusteredBarChart": {"*": {"categoryAxis": [{"fontSize": 10, "labelColor": {"solid": {"color": INTRO}}}],
                                        "valueAxis": [{"show": False}],
                                        "labels": [{"show": True, "fontSize": 9, "color": {"solid": {"color": INTRO}},
                                                    "labelDisplayUnits": 1, "labelPosition": "OutsideEnd"}]}},
            "lineChart": {"*": {"categoryAxis": [{"fontSize": 9, "labelColor": {"solid": {"color": TEXTE_2}}}],
                                "valueAxis": [{"fontSize": 9, "labelColor": {"solid": {"color": TEXTE_2}}}]}},
        },
    }


def ecrire(chemin, donnees, verifier, ecarts):
    contenu = json.dumps(donnees, ensure_ascii=False, indent=2)
    ancien = chemin.read_text(encoding="utf-8") if chemin.exists() else None
    if ancien is None or json.loads(ancien) != donnees:
        ecarts.append(str(chemin.relative_to(RAPPORT)))
        if not verifier:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(contenu, encoding="utf-8")


def appliquer(verifier=False):
    ecarts = []
    for pid, cfg in PAGES.items():
        dossier = DEF / "pages" / pid / "visuals"
        visuels = {f.parent.name: f for f in dossier.glob("*/visual.json")}
        ecrire(dossier / ("wrEntete" + pid[:12]) / "visual.json", entete(pid, cfg), verifier, ecarts)
        lus = {}
        for nom, f in visuels.items():
            if nom.startswith("wrEntete"):
                continue
            lus[nom] = json.loads(f.read_text(encoding="utf-8"))
        utilises = set()
        filtres = {}
        for nom, v in lus.items():
            t = v["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
            t = t[1:-1].replace("''", "'")
            if v["visual"]["visualType"] == "slicer" and t in FILTRES:
                y, h = FILTRES[t]
                filtres[nom] = (1040, y, 220, h)
        for nom, v in lus.items():
            cle = next((p for p in cfg["positions"] if nom.startswith(p)), None)
            if cle:
                utilises.add(cle)
                x, y, w, h = cfg["positions"][cle]
            elif nom in filtres:
                x, y, w, h = filtres[nom]
            else:
                raise SystemExit(f"visuel sans position prévue : {pid}/{nom}")
            v["position"].update({"x": round(x, 2), "y": y, "width": round(w, 2), "height": h})
            vis = v["visual"]
            if nom in filtres:
                t = vis["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
                for proj in vis["query"]["queryState"]["Values"]["projections"]:
                    proj["displayName"] = t[1:-1].replace("''", "'")
                vis["visualContainerObjects"]["title"][0]["properties"]["show"] = lit("false")
            if vis["visualType"] == "tableEx":
                for projs in vis["query"]["queryState"].values():
                    for proj in projs["projections"]:
                        nom_col = proj["field"].get("Column", {}).get("Property")
                        if nom_col in LIBELLES_COLONNES:
                            proj["displayName"] = LIBELLES_COLONNES[nom_col]
            if vis["visualType"] == "tableEx" and not nom.startswith(COLONNES_LIBRES):
                refs = [proj["queryRef"] for projs in vis["query"]["queryState"].values()
                        for proj in projs["projections"]]
                largeur = int((w - 40) / len(refs))
                vis.setdefault("objects", {})["columnWidth"] = [
                    {"properties": {"value": lit(f"{largeur}D")}, "selector": {"metadata": r}} for r in refs]
            cle_v = next((p for p in SANS_VIDE if nom.startswith(p)), None)
            if cle_v:
                v["filterConfig"] = {"filters": [filtre_non_vide(*SANS_VIDE[cle_v])]}
            cle_t = next((p for p in cfg.get("titres", {}) if nom.startswith(p)), None)
            if cle_t:
                titre, sous = cfg["titres"][cle_t]
                vco = v["visual"]["visualContainerObjects"]
                vco["title"][0]["properties"]["text"] = texte(titre)
                vco["subTitle"] = [{"properties": {"show": lit("true"), "text": texte(sous)}}]
        manquants = set(cfg["positions"]) - utilises
        if manquants:
            raise SystemExit(f"positions sans visuel : {pid} {sorted(manquants)}")
        # Ordre de tabulation = ordre de lecture (haut, puis gauche) ; l'en-tête est lu en premier.
        ordre = sorted(lus, key=lambda n: (lus[n]["position"]["y"], lus[n]["position"]["x"]))
        for i, nom in enumerate(ordre, start=1):
            lus[nom]["position"]["tabOrder"] = i
            ecrire(visuels[nom], lus[nom], verifier, ecarts)
    # Thème personnalisé, enregistré comme ressource du rapport.
    ecrire(RAPPORT / "StaticResources" / "RegisteredResources" / THEME_NOM, theme(), verifier, ecarts)
    rj = DEF / "report.json"
    r = json.loads(rj.read_text(encoding="utf-8"))
    r["themeCollection"]["customTheme"] = {"name": THEME_NOM, "reportVersionAtImport": VERSIONS,
                                           "type": "RegisteredResources"}
    paquets = [p for p in r.get("resourcePackages", []) if p.get("type") != "RegisteredResources"]
    paquets.append({"name": "RegisteredResources", "type": "RegisteredResources",
                    "items": [{"name": THEME_NOM, "path": THEME_NOM, "type": "CustomTheme"}]})
    r["resourcePackages"] = paquets
    ecrire(rj, r, verifier, ecarts)
    return ecarts


if __name__ == "__main__":
    verifier = "--verifier" in sys.argv
    ecarts = appliquer(verifier)
    print(("À appliquer" if verifier else "Écrits") + f" : {len(ecarts)} fichier(s)")
    for e in ecarts:
        print("  " + e)
    sys.exit(1 if verifier and ecarts else 0)
