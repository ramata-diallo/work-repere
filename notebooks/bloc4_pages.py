"""Bloc 4 (structure fonctionnelle, sans direction artistique) : pages du rapport PBIR et page Contrôle.
Chaque visual.json est validé contre le schéma officiel visualContainer 2.4.0 avant écriture (schémas JSON publics
téléchargés depuis developer.microsoft.com). Script ponctuel conservé comme preuve de génération : les tailles
des cartes ont ensuite été ajustées dans Power BI Desktop (le projet fait foi pour la mise en page).

Usage : py -I notebooks/bloc4_pages.py <dossier powerbi/projet>
"""
import json
import sys
import urllib.request
import uuid
from pathlib import Path

import jsonschema
from referencing import Registry, Resource

RAPPORT = Path(sys.argv[1]) / "WORKREPERE.Report" / "definition"
SCHEMA_VISUEL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
CACHE = Path(__file__).parent / "schemas"


def recuperer(uri):
    CACHE.mkdir(exist_ok=True)
    local = CACHE / (uri.split("/definition/")[1].replace("/", "_"))
    if not local.exists():
        with urllib.request.urlopen(uri, timeout=30) as r:
            local.write_bytes(r.read())
    return Resource.from_contents(json.loads(local.read_text(encoding="utf-8")))


registre = Registry(retrieve=recuperer)
valideur_visuel = jsonschema.Draft7Validator(recuperer(SCHEMA_VISUEL).contents, registry=registre)
valideur_page = jsonschema.Draft7Validator(recuperer(SCHEMA_PAGE).contents, registry=registre)


def colonne(table, nom):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def mesure(nom, table="Offres"):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def titre(texte):
    return {"title": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}},
                                      "text": {"expr": {"Literal": {"Value": "'" + texte.replace("'", "''") + "'"}}}}}]}


def visuel(type_, roles, x, y, l, h, z, texte=None, tri=None):
    v = {"visualType": type_, "query": {"queryState": {r: {"projections": p} for r, p in roles.items()}},
         "drillFilterOtherVisuals": True}
    if tri:
        champ, sens = tri
        v["query"]["sortDefinition"] = {"sort": [{"field": champ["field"], "direction": sens}], "isDefaultSort": True}
    if texte:
        v["visualContainerObjects"] = titre(texte)
    return {"$schema": SCHEMA_VISUEL, "name": uuid.uuid4().hex[:20],
            "position": {"x": x, "y": y, "z": z, "width": l, "height": h, "tabOrder": z}, "visual": v}


def carte(nom_mesure, x, y, z, texte=None, h=110):
    return visuel("card", {"Values": [mesure(nom_mesure)]}, x, y, 200, h, z, texte or nom_mesure)


def segments(z0):
    return [visuel("slicer", {"Values": [colonne("Source", "nom_source")]}, 1040, 20, 220, 150, z0, "Source"),
            visuel("slicer", {"Values": [colonne("Geographie", "region_affichage")]}, 1040, 180, 220, 250, z0 + 1, "Région"),
            visuel("slicer", {"Values": [colonne("Offres", "statut_date_reference")]}, 1040, 440, 220, 130, z0 + 2,
                   "Statut à la date de référence")]


PAGES = {
    "Vue d'ensemble": [
        carte("Offres (nombre)", 20, 20, 0, "Offres collectées"),
        carte("Offres actives à la date de référence", 230, 20, 1),
        carte("Offres hors période à la date de référence", 440, 20, 2, "Hors période à la date de référence"),
        carte("Offres au statut inconnu", 650, 20, 3),
        carte("Annonces distinctes après regroupement", 860, 20, 4, "Annonces distinctes"),
        visuel("lineChart", {"Category": [colonne("Date", "mois")], "Y": [mesure("Offres publiées (mois complets)")]},
               20, 150, 620, 320, 5, "Offres publiées par mois (mois complets ; mois de la collecte exclus)"),
        visuel("clusteredBarChart", {"Category": [colonne("Source", "nom_source")], "Y": [mesure("Offres (nombre)")]},
               660, 150, 360, 320, 6, "Offres par source (corpus non représentatif : 96 % fonction publique)"),
        carte("Offres des mois incomplets", 20, 490, 7, "Offres des mois incomplets (hors courbe)", h=206),
        carte("Offres datées après la collecte", 230, 490, 8, "Datées après la collecte (hors courbe)", h=206),
        carte("Offres à la date absente", 440, 490, 9, "Sans date de publication", h=206),
    ] + segments(20),
    "Territoires": [
        visuel("clusteredBarChart", {"Category": [colonne("Geographie", "region_affichage")], "Y": [mesure("Offres (nombre)")]},
               20, 20, 600, 560, 0, "Offres par région", tri=(mesure("Offres (nombre)"), "Descending")),
        visuel("tableEx", {"Values": [colonne("Geographie", "region_affichage"), mesure("Offres (nombre)"), mesure("Part de la région")]},
               640, 20, 380, 440, 1, "Part de chaque région parmi les offres à la région connue"),
        carte("Couverture géographique", 640, 480, 2, "Offres à la région connue"),
    ] + segments(20),
    "Métiers et compétences": [
        visuel("clusteredBarChart", {"Category": [colonne("Competence", "competence")], "Y": [mesure("Offres citant la compétence")]},
               20, 20, 500, 420, 0, "Offres distinctes citant chaque compétence", tri=(mesure("Offres citant la compétence"), "Descending")),
        visuel("tableEx", {"Values": [colonne("MetierROME", "metier_rome"), mesure("Offres (nombre)")]},
               540, 20, 480, 420, 1, "Métiers ROME (La Bonne Alternance uniquement)", tri=(mesure("Offres (nombre)"), "Descending")),
        carte("Couverture des compétences", 20, 460, 2, "Offres avec au moins une compétence détectée"),
        carte("Occurrences de compétences", 230, 460, 3, "Occurrences (couples offre–compétence)"),
        carte("Métiers ROME distincts", 540, 460, 4),
        carte("Métiers source distincts", 750, 460, 5, "Métiers CSP distincts"),
    ] + segments(20),
    "Qualité des données": [
        visuel("tableEx", {"Values": [colonne("Source", "nom_source"), mesure("Offres (nombre)"), mesure("Couverture du statut"),
                                      mesure("Couverture géographique"), mesure("Couverture du contrat"),
                                      mesure("Couverture des compétences"), mesure("Taux de remplissage du métier"),
                                      mesure("Taux de remplissage de la ville"), mesure("Taux de remplissage de l'employeur")]},
               20, 20, 1000, 260, 0, "Taux de couverture par source"),
        visuel("tableEx", {"Values": [colonne("Offres", "qualite_date_publication"), mesure("Offres (nombre)")]},
               20, 300, 480, 200, 1, "Qualité des dates de publication"),
        visuel("tableEx", {"Values": [colonne("Source", "nom_source"), colonne("Source", "date_reference_statut")]},
               520, 300, 500, 200, 2, "Date de référence du statut par source"),
    ],
    "Contrôle": [
        visuel("tableEx", {"Values": [colonne("Controle", "indicateur"), colonne("Controle", "dimension"), colonne("Controle", "valeur")]},
               20, 20, 1000, 660, 0, "Indicateurs de contrôle (à exporter pour la concordance)"),
    ],
}

pages_json = json.loads((RAPPORT / "pages" / "pages.json").read_text(encoding="utf-8"))
ancienne = pages_json["pageOrder"][0]
ordre, erreurs = [], 0
for i, (nom_page, visuels) in enumerate(PAGES.items()):
    nom = ancienne if i == 0 else uuid.uuid4().hex[:20]
    dossier = RAPPORT / "pages" / nom
    page = {"$schema": SCHEMA_PAGE, "name": nom, "displayName": nom_page, "displayOption": "FitToPage",
            "height": 720, "width": 1280}
    erreurs += sum(1 for e in valideur_page.iter_errors(page) if print("page", nom_page, e.message) is None)
    for v in visuels:
        for e in valideur_visuel.iter_errors(v):
            erreurs += 1
            print("visuel", nom_page, v["visual"]["visualType"], list(e.absolute_path), e.message[:200])
    if erreurs:
        continue
    (dossier / "visuals").mkdir(parents=True, exist_ok=True)
    (dossier / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2), encoding="utf-8")
    for v in visuels:
        (dossier / "visuals" / v["name"]).mkdir()
        (dossier / "visuals" / v["name"] / "visual.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    ordre.append(nom)
if erreurs:
    print("ERREURS DE SCHÉMA :", erreurs, "- rien d'écrit pour les pages en erreur")
    sys.exit(1)
pages_json["pageOrder"], pages_json["activePageName"] = ordre, ordre[0]
(RAPPORT / "pages" / "pages.json").write_text(json.dumps(pages_json, ensure_ascii=False, indent=2), encoding="utf-8")
print("pages écrites :", len(ordre), "; visuels :", sum(len(v) for v in PAGES.values()))
