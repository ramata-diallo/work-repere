"""Enrichissement ROME dans le projet Power BI (Power BI fermé, projet sauvegardé dans
powerbi/sauvegardes/projet_avant_rome_2026-12-14) : 4 colonnes déduites, 5 mesures, 11 familles d'indicateurs de
contrôle et une page « Métiers ROME ». UTF-8 sans BOM ; fins de ligne CRLF pour le TMDL.

Script ponctuel conservé comme preuve de génération : chaque remplacement vérifie que le texte attendu est présent
une seule fois, et la page n'est créée que si aucune page « Métiers ROME » n'existe ; une seconde exécution s'arrête
donc sans rien écrire. Les visuels reprennent la structure des visuels du bloc 4 (notebooks/bloc4_pages.py), déjà
acceptés par Power BI Desktop ; la validation contre le schéma officiel n'est pas refaite (pas d'appel externe).

Usage : py -I notebooks/rome_powerbi.py <dossier powerbi/projet>
"""
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "powerbi"))
from tmdl_noms import nom_tmdl  # noqa: E402

NOM_PAGE = "Métiers ROME"


def lire(p):
    return p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def ecrire(p, texte):
    p.write_bytes(texte.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def remplacer(texte, ancien, nouveau):
    assert texte.count(ancien) == 1, ancien[:80]
    return texte.replace(ancien, nouveau)


def tag():
    return str(uuid.uuid4())


# ── Colonnes déduites (séparées du code natif) ────────────────────────────────────────────────────────────
COLONNES = [
    ("code_rome_enrichi", "Code ROME déduit du métier de la source par la table de correspondances validée (CSP, Région IDF) ; "
                          "jamais renseigné quand un code natif existe. Valeur déduite."),
    ("metier_rome_enrichi", "Libellé de la fiche ROME du code déduit (référentiel v62). Valeur déduite."),
    ("methode_rome_enrichi", "Méthode de la correspondance : exacte, exacte_et_romeo, romeo_verifiee, verification_manuelle."),
    ("confiance_rome_enrichi", "Confiance de la correspondance validée : elevee ou moyenne."),
]


def declaration_colonne(nom, desc):
    return (f"\t/// {desc}\n\tcolumn {nom}\n\t\tdataType: string\n\t\tlineageTag: {tag()}\n\t\tsummarizeBy: none\n"
            f"\t\tsourceColumn: {nom}\n\n\t\tannotation SummarizationSetBy = Automatic\n\n")


FILTRE_DEUX = "ALL ( Offres[code_rome], Offres[code_rome_enrichi] )"
MESURES = [
    ("Offres au code ROME déduit",
     "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[code_rome_enrichi] ), NOT ISBLANK ( Offres[code_rome_enrichi] ) ) ) )",
     "#,0", "Code ROME déduit par la table de correspondances validée (CSP, Région IDF) ; valeur déduite."),
    ("Offres au code ROME (natif ou déduit)",
     f"CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( {FILTRE_DEUX}, NOT ISBLANK ( Offres[code_rome] ) "
     "|| NOT ISBLANK ( Offres[code_rome_enrichi] ) ) ) )",
     "#,0", "Offres avec un code ROME natif ou déduit, chaque offre comptée une fois."),
    ("Offres aux deux codes ROME",
     f"CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( {FILTRE_DEUX}, NOT ISBLANK ( Offres[code_rome] ) "
     "&& NOT ISBLANK ( Offres[code_rome_enrichi] ) ) ) )",
     "#,0", "Contrôle : doit rester vide (un code natif n'est jamais complété ni remplacé)."),
    ("Couverture ROME globale", "DIVIDE ( [Offres au code ROME (natif ou déduit)], [Offres (nombre)] )",
     "0.0 %", "Part des offres avec un code ROME natif ou déduit."),
    ("Métiers ROME déduits distincts", "DISTINCTCOUNTNOBLANK ( Offres[code_rome_enrichi] )",
     "#,0", "Codes ROME déduits distincts."),
]


def declaration_mesure(nom, expr, fmt, desc):
    return (f"\t/// {desc}\n\tmeasure {nom_tmdl(nom)} = {expr}\n\t\tformatString: {fmt}\n"
            f"\t\tdisplayFolder: 5. Métiers\n\t\tlineageTag: {tag()}\n\n")


def total(indicateur, mesure):
    """Toujours exporté (0 si vide) : la référence Python produit ces totaux même nuls."""
    return f'ROW ( "indicateur", "{indicateur}", "dimension", "total", "valeur", CONVERT ( {mesure} + 0, INTEGER ) )'


def groupe(indicateur, colonne):
    return (f'SELECTCOLUMNS ( FILTER ( ADDCOLUMNS ( VALUES ( {colonne} ), "n", CALCULATE ( COUNTROWS ( Offres ) ) ), '
            f'NOT ISBLANK ( {colonne} ) && [n] > 0 ), "indicateur", "{indicateur}", "dimension", {colonne}, "valeur", [n] )')


def par_mesure(indicateur, colonne, mesure):
    return (f'SELECTCOLUMNS ( FILTER ( ADDCOLUMNS ( VALUES ( {colonne} ), "n", {mesure} ), NOT ISBLANK ( {colonne} ) '
            f'&& NOT ISBLANK ( [n] ) && [n] <> 0 ), "indicateur", "{indicateur}", "dimension", {colonne}, "valeur", [n] )')


CONTROLE = [
    total("offres_rome_natif", "[Offres au métier ROME connu]"),
    total("offres_rome_enrichi", "[Offres au code ROME déduit]"),
    total("offres_rome_global", "[Offres au code ROME (natif ou déduit)]"),
    total("offres_double_code_rome", "[Offres aux deux codes ROME]"),
    total("metiers_rome_enrichis_distincts", "[Métiers ROME déduits distincts]"),
    'ROW ( "indicateur", "couverture_rome_globale_ppm", "dimension", "total", "valeur", '
    'CONVERT ( ROUND ( [Couverture ROME globale] * 1000000, 0 ), INTEGER ) )',
    par_mesure("offres_rome_global_par_source", "Offres[source]", "[Offres au code ROME (natif ou déduit)]"),
    par_mesure("offres_rome_enrichi_par_source", "Offres[source]", "[Offres au code ROME déduit]"),
    groupe("offres_rome_enrichi_par_methode", "Offres[methode_rome_enrichi]"),
    groupe("offres_rome_enrichi_par_confiance", "Offres[confiance_rome_enrichi]"),
    groupe("offres_par_metier_rome_enrichi", "Offres[metier_rome_enrichi]"),
]


def modele(tables):
    offres, controle = tables / "Offres.tmdl", tables / "Controle.tmdl"
    t = lire(offres)
    t = remplacer(t, '"metier_rome", "versant"',
                  '"metier_rome", ' + ", ".join(f'"{c}"' for c, _ in COLONNES) + ', "versant"')
    t = remplacer(t, "\t/// Versant de la fonction publique",
                  "".join(declaration_colonne(c, d) for c, d in COLONNES) + "\t/// Versant de la fonction publique")
    t = remplacer(t, "\t/// Dénominateur affiché sous les cartes.\n",
                  "".join(declaration_mesure(*m) for m in MESURES) + "\t/// Dénominateur affiché sous les cartes.\n")
    c = lire(controle)
    fin = 'CONVERT ( ROUND ( [Taux de remplissage de l\'employeur] * 1000000, 0 ), INTEGER ) )\n'
    c = remplacer(c, fin, fin.rstrip("\n") + ",\n" + ",\n".join("\t\t\t\t\t" + r for r in CONTROLE) + "\n")
    return {offres: t, controle: c}


# ── Page « Métiers ROME » (même structure que les visuels du bloc 4) ─────────────────────────────────────────
SCHEMA_VISUEL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"


def colonne(table, nom):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def mesure(nom, table="Offres"):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}},
            "queryRef": f"{table}.{nom}", "nativeQueryRef": nom}


def titre(texte):
    return {"title": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}},
                                      "text": {"expr": {"Literal": {"Value": "'" + texte.replace("'", "''") + "'"}}}}}]}


def visuel(type_, roles, x, y, l, h, z, texte, tri=None):
    v = {"visualType": type_, "query": {"queryState": {r: {"projections": p} for r, p in roles.items()}},
         "drillFilterOtherVisuals": True}
    if tri:
        v["query"]["sortDefinition"] = {"sort": [{"field": tri["field"], "direction": "Descending"}], "isDefaultSort": True}
    v["visualContainerObjects"] = titre(texte)
    return {"$schema": SCHEMA_VISUEL, "name": uuid.uuid4().hex[:20],
            "position": {"x": x, "y": y, "z": z, "width": l, "height": h, "tabOrder": z}, "visual": v}


def carte(nom, x, z, texte):
    return visuel("card", {"Values": [mesure(nom)]}, x, 20, 200, 110, z, texte)


VISUELS = [
    carte("Couverture ROME globale", 20, 0, "Couverture ROME (natif ou déduit)"),
    carte("Offres au métier ROME connu", 230, 1, "Offres au code ROME natif (La Bonne Alternance)"),
    carte("Offres au code ROME déduit", 440, 2, "Offres au code ROME déduit (table validée)"),
    carte("Métiers ROME déduits distincts", 650, 3, "Codes ROME déduits distincts"),
    visuel("tableEx", {"Values": [colonne("Source", "nom_source"), mesure("Offres (nombre)"), mesure("Offres au métier ROME connu"),
                                  mesure("Offres au code ROME déduit"), mesure("Offres au code ROME (natif ou déduit)"),
                                  mesure("Couverture ROME globale")]},
           20, 150, 1000, 170, 4, "Couverture ROME par source (natif + déduit, chaque offre comptée une fois)"),
    visuel("clusteredBarChart", {"Category": [colonne("Offres", "metier_rome_enrichi")], "Y": [mesure("Offres (nombre)")]},
           20, 340, 620, 360, 5, "Métiers ROME déduits (jamais appliqués à une offre au code natif)",
           tri=mesure("Offres (nombre)")),
    visuel("tableEx", {"Values": [colonne("Offres", "methode_rome_enrichi"), colonne("Offres", "confiance_rome_enrichi"),
                                  mesure("Offres au code ROME déduit")]},
           660, 340, 360, 360, 6, "Offres au code déduit par méthode et confiance"),
    visuel("slicer", {"Values": [colonne("Source", "nom_source")]}, 1040, 20, 220, 150, 20, "Source"),
    visuel("slicer", {"Values": [colonne("Geographie", "region_affichage")]}, 1040, 180, 220, 250, 21, "Région"),
    visuel("slicer", {"Values": [colonne("Offres", "statut_date_reference")]}, 1040, 440, 220, 130, 22,
           "Statut à la date de référence"),
]


def cles(d, prefixe=""):
    """Chemins de clés d'un JSON (pour comparer la structure aux visuels existants)."""
    if isinstance(d, dict):
        return {k2 for k, v in d.items() for k2 in {prefixe + k} | cles(v, prefixe + k + ".")}
    if isinstance(d, list):
        return set().union(*(cles(v, prefixe) for v in d)) if d else set()
    return set()


def main(projet):
    tables = projet / "WORKREPERE.SemanticModel" / "definition" / "tables"
    RAPPORT = projet / "WORKREPERE.Report" / "definition" / "pages"
    pages_json = json.loads((RAPPORT / "pages.json").read_text(encoding="utf-8"))
    noms = [json.loads((RAPPORT / p / "page.json").read_text(encoding="utf-8"))["displayName"] for p in pages_json["pageOrder"]]
    assert NOM_PAGE not in noms, "page déjà présente : rien n'est écrit"
    # Structure : chaque chemin de clé des nouveaux visuels existe déjà dans un visuel accepté par Power BI
    connus = set()
    for f in RAPPORT.glob("*/visuals/*/visual.json"):
        connus |= cles(json.loads(f.read_text(encoding="utf-8")))
    inconnus = set().union(*(cles(v) for v in VISUELS)) - connus
    assert not inconnus, f"structure inconnue : {sorted(inconnus)}"
    fichiers = modele(tables)                      # tous les remplacements vérifiés avant toute écriture
    for p, t in fichiers.items():
        ecrire(p, t)
    nom = uuid.uuid4().hex[:20]
    dossier = RAPPORT / nom
    (dossier / "visuals").mkdir(parents=True)
    page = {"$schema": SCHEMA_PAGE, "name": nom, "displayName": NOM_PAGE, "displayOption": "FitToPage",
            "height": 720, "width": 1280}
    (dossier / "page.json").write_text(json.dumps(page, ensure_ascii=False, indent=2), encoding="utf-8")
    for v in VISUELS:
        (dossier / "visuals" / v["name"]).mkdir()
        (dossier / "visuals" / v["name"] / "visual.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    ordre = pages_json["pageOrder"]
    ordre.insert(ordre.index(next(p for p, n in zip(ordre, noms) if n == "Métiers et compétences")) + 1, nom)
    (RAPPORT / "pages.json").write_text(json.dumps(pages_json, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"colonnes : {len(COLONNES)} ; mesures : {len(MESURES)} ; familles de contrôle : {len(CONTROLE)} ; "
          f"page « {NOM_PAGE} » : {len(VISUELS)} visuels")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
