"""Noms d'objets TMDL (tables, colonnes, mesures) : écriture et contrôle.

Règle TMDL (documentation Microsoft, « TMDL overview », Object names) : un nom qui contient un espace, un point,
un signe égal, deux-points, une apostrophe ou tout autre caractère spécial est écrit entre apostrophes, et une
apostrophe interne est doublée : la mesure « Taux d'offres actives » s'écrit 'Taux d''offres actives'.
Dans une expression DAX entre crochets ([Taux d'offres actives]) et dans le rapport PBIR (JSON), le nom reste écrit
sans échappement.
"""
import re

NOM_SIMPLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DECLARATION = re.compile(r"^(\t*)(table|column|measure|partition|hierarchy|level|expression|calculationItem)\s+(.*)$")


def nom_tmdl(nom: str) -> str:
    """Nom tel qu'il doit être écrit dans une déclaration TMDL."""
    if not nom or nom != nom.strip() or "\n" in nom or "\r" in nom:
        raise ValueError(f"Nom d'objet TMDL invalide : {nom!r}")
    if NOM_SIMPLE.fullmatch(nom):
        return nom
    return "'" + nom.replace("'", "''") + "'"


def lire_nom(reste: str) -> tuple[str, str]:
    """Découpe le début d'une déclaration en (nom lu, suite). Lève ValueError si le nom est mal écrit."""
    if reste.startswith("'"):
        i, nom = 1, []
        while i < len(reste):
            if reste[i] == "'":
                if reste[i + 1:i + 2] == "'":
                    nom.append("'")
                    i += 2
                    continue
                suite = reste[i + 1:]
                if suite and not re.match(r"\s*(=|$)", suite):
                    raise ValueError(f"texte inattendu après le nom entre apostrophes : {suite[:30]!r}")
                return "".join(nom), suite
            nom.append(reste[i])
            i += 1
        raise ValueError("apostrophe fermante manquante")
    m = re.match(r"([^\s=]+)(.*)$", reste)
    if not m:
        raise ValueError("nom absent")
    if not NOM_SIMPLE.fullmatch(m.group(1)) or not re.match(r"\s*(=|$)", m.group(2)):
        raise ValueError(f"nom avec caractère spécial non entouré d'apostrophes : {reste[:40]!r}")
    return m.group(1), m.group(2)


def controler_document(texte: str) -> tuple[list[tuple[int, str, str]], list[tuple[int, str]]]:
    """Renvoie (déclarations [(ligne, type, nom)], erreurs [(ligne, message)]) d'un fichier TMDL."""
    declarations, erreurs = [], []
    for numero, ligne in enumerate(texte.splitlines(), start=1):
        m = DECLARATION.match(ligne)
        if not m:
            continue
        try:
            nom, _ = lire_nom(m.group(3))
            declarations.append((numero, m.group(2), nom))
        except ValueError as erreur:
            erreurs.append((numero, f"{m.group(2)} : {erreur}"))
    return declarations, erreurs
