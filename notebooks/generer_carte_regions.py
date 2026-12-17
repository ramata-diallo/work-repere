"""Génère site/static/js/carte-regions.js à partir des contours administratifs officiels des régions.

Source : Etalab, « Contours administratifs » 2025, régions simplifiées à 1 000 m (GeoJSON, WGS84), Licence Ouverte 2.0,
https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025/geojson/regions-1000m.geojson
Copie locale non versionnée : data/referentiels/contours/regions-1000m-2025.geojson.

Python standard uniquement : projection conique conforme de Lambert (paramètres de Lambert-93, sphère), simplification de
Douglas-Peucker, puis tracés SVG. La métropole occupe la partie gauche ; les cinq régions d'outre-mer sont placées en
cartouches à droite, chacune à sa propre échelle (indiquée). Les collectivités d'outre-mer (975, 977, 978, 984, 986, 987,
988, 989) ne sont pas des régions : les offres qui y sont situées n'ont pas de région dans le corpus et ne sont pas
cartographiées. Les noms produits sont ceux du champ « region » de l'API.

Usage : py -I notebooks/generer_carte_regions.py [chemin_geojson]
"""
import hashlib
import json
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SOURCE = RACINE / "data" / "referentiels" / "contours" / "regions-1000m-2025.geojson"
SORTIE = RACINE / "site" / "static" / "js" / "carte-regions.js"
URL = "https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025/geojson/regions-1000m.geojson"

LARGEUR, HAUTEUR = 620, 520
METROPOLE = (10, 10, 470, 500)                   # x, y, largeur, hauteur de la zone métropolitaine
CARTOUCHES = (500, 10, 110, 92)                  # x, y, largeur, hauteur d'un cartouche ; empilés verticalement
ECART_CARTOUCHE = 8
TOLERANCE = 0.45                                 # simplification en unités SVG (moins d'un demi-pixel à 100 %)
OUTRE_MER = ["01", "02", "03", "04", "06"]       # Guadeloupe, Martinique, Guyane, La Réunion, Mayotte
COLLECTIVITES = {"975", "977", "978", "984", "986", "987", "988", "989"}


def lambert(lon, lat, lat0=46.5, lat1=44.0, lat2=49.0, lon0=3.0):
    """Conique conforme de Lambert sur la sphère (paramètres de Lambert-93) : coordonnées sans unité."""
    r = math.radians
    n = math.log(math.cos(r(lat1)) / math.cos(r(lat2))) / math.log(
        math.tan(math.pi / 4 + r(lat2) / 2) / math.tan(math.pi / 4 + r(lat1) / 2))
    f = math.cos(r(lat1)) * math.tan(math.pi / 4 + r(lat1) / 2) ** n / n
    rho = f / math.tan(math.pi / 4 + r(lat) / 2) ** n
    rho0 = f / math.tan(math.pi / 4 + r(lat0) / 2) ** n
    return rho * math.sin(n * r(lon - lon0)), rho0 - rho * math.cos(n * r(lon - lon0))


def equirectangulaire(lon, lat, lat0):
    return lon * math.cos(math.radians(lat0)), lat


def anneaux(geometrie):
    polygones = geometrie["coordinates"] if geometrie["type"] == "MultiPolygon" else [geometrie["coordinates"]]
    return [anneau for polygone in polygones for anneau in polygone]


def douglas_peucker(points, tolerance):
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norme = math.hypot(dx, dy) or 1e-12
    distances = [abs(dy * (x - x1) - dx * (y - y1)) / norme if (dx or dy) else math.hypot(x - x1, y - y1)
                 for x, y in points[1:-1]]
    i = max(range(len(distances)), key=distances.__getitem__)
    if distances[i] <= tolerance:
        return [points[0], points[-1]]
    return douglas_peucker(points[:i + 2], tolerance)[:-1] + douglas_peucker(points[i + 1:], tolerance)


def ajuster(projetes, zone):
    """Mise à l'échelle uniforme d'un ensemble d'anneaux projetés dans une zone (x, y, l, h), centrée ; renvoie l'échelle."""
    xs = [x for a in projetes for x, _ in a]
    ys = [y for a in projetes for _, y in a]
    zx, zy, zl, zh = zone
    echelle = min(zl / (max(xs) - min(xs)), zh / (max(ys) - min(ys)))
    ox = zx + (zl - (max(xs) - min(xs)) * echelle) / 2 - min(xs) * echelle
    oy = zy + (zh - (max(ys) - min(ys)) * echelle) / 2 + max(ys) * echelle
    return lambda p: (ox + p[0] * echelle, oy - p[1] * echelle), echelle


def trace(anneaux_svg):
    morceaux = []
    for a in anneaux_svg:
        simplifie = douglas_peucker(a, TOLERANCE)
        points = []
        for x, y in simplifie:
            p = (round(x, 1), round(y, 1))
            if not points or p != points[-1]:
                points.append(p)
        if len(points) >= 4:
            morceaux.append("M" + "L".join(f"{x:g} {y:g}" for x, y in points[:-1]) + "Z")
    return "".join(morceaux)


def main():
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    brut = chemin.read_bytes()
    entites = {f["properties"]["code"]: f for f in json.loads(brut)["features"]}
    ignorees = sorted(set(entites) & COLLECTIVITES)
    regions = []

    metro = {c: f for c, f in entites.items() if c not in COLLECTIVITES and c not in OUTRE_MER}
    projetes = {c: [[lambert(*p) for p in a] for a in anneaux(f["geometry"])] for c, f in metro.items()}
    placer, _ = ajuster([a for v in projetes.values() for a in v], METROPOLE)
    for code in sorted(metro):
        regions.append({"code": code, "nom": metro[code]["properties"]["nom"], "outre_mer": False,
                        "d": trace([[placer(p) for p in a] for a in projetes[code]])})

    cartouches = []
    for i, code in enumerate(OUTRE_MER):
        f = entites[code]
        lat0 = sum(p[1] for a in anneaux(f["geometry"]) for p in a) / sum(len(a) for a in anneaux(f["geometry"]))
        proj = [[equirectangulaire(lon, lat, lat0) for lon, lat in a] for a in anneaux(f["geometry"])]
        x, y, l, h = CARTOUCHES
        boite = (x, y + i * (h + ECART_CARTOUCHE), l, h)
        placer, _ = ajuster(proj, (boite[0] + 6, boite[1] + 18, l - 12, h - 24))
        regions.append({"code": code, "nom": f["properties"]["nom"], "outre_mer": True,
                        "d": trace([[placer(p) for p in a] for a in proj])})
        cartouches.append({"code": code, "x": boite[0], "y": boite[1], "l": l, "h": h})

    empreinte = hashlib.sha256(brut).hexdigest()
    lignes = [
        "// Fichier généré par notebooks/generer_carte_regions.py : ne pas modifier à la main.",
        "// Contours administratifs officiels des régions (Etalab, édition 2025, simplifiés à 1 000 m, Licence Ouverte 2.0),",
        f"// {URL}",
        f"// Empreinte SHA-256 du fichier source : {empreinte}",
        "// Projection conique conforme (paramètres de Lambert-93) pour la métropole ; cartouches à échelles propres pour",
        "// l'outre-mer (positions et tailles non comparables). Noms = valeurs « region » de l'API.",
        "// Collectivités d'outre-mer hors régions, non cartographiées : " + ", ".join(ignorees) + ".",
        f'export const VIEWBOX = "0 0 {LARGEUR} {HAUTEUR}";',
        "export const REGIONS = [",
        *[f"  {json.dumps(r, ensure_ascii=False)}," for r in regions],
        "];",
        "export const CARTOUCHES = [",
        *[f"  {json.dumps(c, ensure_ascii=False)}," for c in cartouches],
        "];",
        "export const OUTRE_MER = " + json.dumps([r["nom"] for r in regions if r["outre_mer"]], ensure_ascii=False) + ";",
        "",
    ]
    SORTIE.write_text("\n".join(lignes), encoding="utf-8", newline="\n")
    print(f"{len(regions)} régions écrites dans {SORTIE.relative_to(RACINE)} ({SORTIE.stat().st_size} octets) ;"
          f" collectivités ignorées : {ignorees}")


if __name__ == "__main__":
    main()
