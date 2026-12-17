"""Contrôle hors ligne du projet Power BI (lecture seule), en complément du parseur TMDL de Microsoft
(`valider_tmdl.ps1`) :

1. noms d'objets TMDL bien écrits (apostrophes internes doublées, `tmdl_noms`) ;
2. références DAX : chaque `[mesure]` isolée désigne une mesure du modèle (ou une colonne d'une table virtuelle
   déclarée dans la même expression) ; chaque `Table[colonne]` désigne une table et une colonne existantes ;
3. rapport PBIR : chaque champ (Measure, Column) d'un visuel désigne un objet existant du bon type ;
4. littéraux texte PBIR (`'…'`) : apostrophes internes doublées.

Ne remplace pas l'ouverture dans Power BI Desktop : la sémantique DAX (types, contexte) n'est pas évaluée ici.
Usage : py -I powerbi/verifier_references.py [dossier powerbi/projet] ; code 1 si une anomalie est trouvée.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmdl_noms import DECLARATION, controler_document, lire_nom  # noqa: E402

PROJET = Path(__file__).resolve().parent / "projet"
REF_COLONNE = re.compile(r"('(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_]*)\[([^\]]+)\]")
REF_ISOLEE = re.compile(r"(?<![\w'\]])\[([^\]]+)\]")
ALIAS = re.compile(r'"([^"]+)"\s*,')            # colonnes nommées par ADDCOLUMNS / SELECTCOLUMNS / ROW
LITTERAL_TEXTE = re.compile(r"^'(?:[^']|'')*'$")


def _table_dax(nom):
    return nom[1:-1].replace("''", "'") if nom.startswith("'") else nom


def lire_modele(definition: Path):
    """{table: {"colonnes": set, "mesures": {nom: expression}}} et anomalies de nommage."""
    modele, anomalies = {}, []
    for fichier in sorted((definition / "tables").glob("*.tmdl")):
        texte = fichier.read_text(encoding="utf-8")
        _, erreurs = controler_document(texte)
        anomalies += [f"{fichier.name}:{ligne} nom TMDL : {msg}" for ligne, msg in erreurs]
        table, mesure_courante = None, None
        for ligne in texte.splitlines():
            m = DECLARATION.match(ligne)
            if m:
                try:
                    nom, suite = lire_nom(m.group(3))
                except ValueError:
                    mesure_courante = None
                    continue
                if m.group(2) == "table":
                    table = nom
                    modele[table] = {"colonnes": set(), "mesures": {}}
                elif m.group(2) == "column" and table:
                    modele[table]["colonnes"].add(nom)
                if m.group(2) == "measure" and table:
                    modele[table]["mesures"][nom] = suite.lstrip(" =")
                    mesure_courante = (table, nom)
                else:
                    mesure_courante = None
            elif mesure_courante and ligne.startswith("\t\t\t"):           # expression sur plusieurs lignes
                t, n = mesure_courante
                modele[t]["mesures"][n] += "\n" + ligne.strip()
            elif mesure_courante and ligne.strip() and not ligne.startswith("\t\t"):
                mesure_courante = None
    return modele, anomalies


def expressions_calculees(definition: Path):
    """Sources DAX des partitions calculées (table Controle) : [(fichier, expression)]."""
    resultats = []
    for fichier in sorted((definition / "tables").glob("*.tmdl")):
        texte = fichier.read_text(encoding="utf-8")
        m = re.search(r"partition .* = calculated\n(?:.*\n)*?\t\tsource =\n((?:\t\t\t.*\n?)+)", texte)
        if m:
            resultats.append((fichier.name, m.group(1)))
    return resultats


def verifier_dax(lieu, expression, modele, toutes_mesures):
    anomalies = []
    for table, colonne in REF_COLONNE.findall(expression):
        t = _table_dax(table)
        if t not in modele:
            anomalies.append(f"{lieu} : table inconnue {t!r}")
        elif colonne not in modele[t]["colonnes"]:
            anomalies.append(f"{lieu} : colonne inconnue {t}[{colonne}]")
    alias = set(ALIAS.findall(expression))
    for nom in REF_ISOLEE.findall(expression):
        if nom not in toutes_mesures and nom not in alias:
            anomalies.append(f"{lieu} : mesure inconnue [{nom}]")
    return anomalies


def champs_pbir(noeud, alias=None):
    """Parcourt un JSON PBIR : (type, entité, propriété) des champs, et littéraux texte.

    Les filtres écrits par Power BI désignent la table par un alias (`"From": [{"Name": "o", "Entity": ...}]`,
    puis `"SourceRef": {"Source": "o"}`) : l'alias est résolu ; un alias inconnu donne une entité None (anomalie).
    """
    alias = dict(alias or {})
    if isinstance(noeud, dict):
        for f in noeud.get("From", []) if isinstance(noeud.get("From"), list) else []:
            if isinstance(f, dict) and "Name" in f and "Entity" in f:
                alias[f["Name"]] = f["Entity"]
        for genre in ("Measure", "Column"):
            if genre in noeud and isinstance(noeud[genre], dict) and "Property" in noeud[genre]:
                ref = noeud[genre].get("Expression", {}).get("SourceRef", {})
                entite = ref.get("Entity") or alias.get(ref.get("Source"))
                yield ("champ", genre, entite, noeud[genre]["Property"])
        if "Literal" in noeud and isinstance(noeud["Literal"], dict):
            valeur = noeud["Literal"].get("Value")
            if isinstance(valeur, str) and valeur.startswith("'"):
                yield ("litteral", None, None, valeur)
        for v in noeud.values():
            yield from champs_pbir(v, alias)
    elif isinstance(noeud, list):
        for v in noeud:
            yield from champs_pbir(v, alias)


def verifier(projet: Path = PROJET):
    definition = projet / "WORKREPERE.SemanticModel" / "definition"
    modele, anomalies = lire_modele(definition)
    toutes_mesures = {n for t in modele.values() for n in t["mesures"]}
    nb_dax = 0
    for table, contenu in modele.items():
        for nom, expr in contenu["mesures"].items():
            anomalies += verifier_dax(f"mesure {nom!r}", expr, modele, toutes_mesures)
            nb_dax += 1
    for fichier, expr in expressions_calculees(definition):
        anomalies += verifier_dax(f"{fichier} (table calculée)", expr, modele, toutes_mesures)
        nb_dax += 1
    nb_champs = nb_litteraux = 0
    for fichier in sorted((projet / "WORKREPERE.Report").rglob("*.json")):
        lieu = fichier.relative_to(projet).as_posix()
        for sorte, genre, entite, valeur in champs_pbir(json.loads(fichier.read_text(encoding="utf-8"))):
            if sorte == "litteral":
                nb_litteraux += 1
                if not LITTERAL_TEXTE.match(valeur):
                    anomalies.append(f"{lieu} : littéral texte mal échappé {valeur!r}")
                continue
            nb_champs += 1
            if entite not in modele:
                anomalies.append(f"{lieu} : table inconnue {entite!r}")
            elif genre == "Measure" and valeur not in modele[entite]["mesures"]:
                anomalies.append(f"{lieu} : mesure inconnue {entite}.{valeur!r}")
            elif genre == "Column" and valeur not in modele[entite]["colonnes"]:
                anomalies.append(f"{lieu} : colonne inconnue {entite}.{valeur!r}")
    bilan = {"tables": len(modele), "mesures": len(toutes_mesures), "expressions_dax": nb_dax,
             "champs_pbir": nb_champs, "litteraux_pbir": nb_litteraux}
    return bilan, anomalies


def main():
    projet = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJET
    bilan, anomalies = verifier(projet)
    print("Contrôlé :", ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in bilan.items()))
    for a in anomalies:
        print("ANOMALIE", a)
    print("Aucune anomalie." if not anomalies else f"{len(anomalies)} anomalie(s).")
    return 1 if anomalies else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
