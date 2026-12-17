"""Lecture locale d'un CV et propositions de profil (aucune bibliothèque externe, aucun envoi, aucun stockage).

- Formats : PDF texte simple (polices standard, codage WinAnsi), DOCX, TXT. Un PDF scanné, protégé ou à polices
  composites (CID) est refusé avec un message clair : la saisie manuelle reste possible.
- Le texte n'existe qu'en mémoire le temps de l'analyse ; il n'est ni journalisé, ni renvoyé, ni écrit.
- Les coordonnées (courriel, téléphone, adresse web) sont écartées ; aucune caractéristique personnelle (nom, âge,
  genre, photo, origine) n'est extraite ni utilisée.
- Tout est proposé à l'utilisateur, qui valide, corrige ou supprime avant le matching.
"""
from __future__ import annotations

import base64
import io
import re
import zipfile
import zlib
from xml.etree import ElementTree

from competences import COMPETENCES
from lexique_metiers import extraire, norm

TAILLE_MAX = 2_000_000          # octets
PAGES_MAX = 5
TITRES = {
    "experiences": "experiences", "experience": "experiences", "experience professionnelle": "experiences",
    "experiences professionnelles": "experiences", "parcours professionnel": "experiences",
    "competences": "competences", "competences techniques": "competences", "savoir faire": "competences",
    "outils": "outils", "logiciels": "outils", "informatique": "outils",
    "formations": "formations", "formation": "formations", "diplomes": "formations", "etudes": "formations",
    "certifications": "certifications", "certification": "certifications",
    "langues": "langues", "contact": "ignore", "coordonnees": "ignore", "loisirs": "ignore",
    "centres d interet": "ignore", "interets": "ignore", "profil": "profil", "a propos": "profil",
}
PERSONNEL = re.compile(r"@|https?://|www\.|\d{2}(?:[ .-]?\d{2}){4}|\b\d{5}\b|\b(?:ne|nee) le\b|\bans\b", re.I)


class CVIllisible(ValueError):
    """Fichier vide, invalide, protégé ou sans texte extractible : la saisie manuelle reste possible."""


# --- Lecture -----------------------------------------------------------------------------------------------------

def _chaine_pdf(b: bytes) -> str:
    """Décode une chaîne littérale PDF « (…) » (échappements standard), codage WinAnsi."""
    sortie, i = bytearray(), 0
    while i < len(b):
        c = b[i]
        if c == 0x5C and i + 1 < len(b):                     # barre oblique inverse
            n = b[i + 1:i + 2]
            if n in b"nrtbf":
                sortie += {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}[n]
                i += 2
            elif n.isdigit():
                m = re.match(rb"[0-7]{1,3}", b[i + 1:i + 4])
                sortie.append(int(m.group(), 8) & 0xFF)
                i += 1 + len(m.group())
            elif n in b"\r\n":
                i += 2
            else:
                sortie += n
                i += 2
        else:
            sortie.append(c)
            i += 1
    return sortie.decode("cp1252", errors="replace")


def _flux(pdf: bytes):
    for m in re.finditer(rb"(?<!end)stream\r?\n", pdf):
        debut = m.end()
        dico = pdf[pdf.rfind(b"obj", 0, m.start()):m.start()]       # dictionnaire de l'objet qui porte le flux
        fin = pdf.find(b"endstream", debut)
        if fin < 0:
            continue
        donnees = pdf[debut:fin].rstrip(b"\r\n")
        filtres = re.findall(rb"/(ASCII85Decode|FlateDecode|DCTDecode|ASCIIHexDecode)", dico)
        try:
            for f in filtres:
                if f == b"ASCII85Decode":
                    a85 = donnees.strip()
                    a85 = a85[2:] if a85.startswith(b"<~") else a85
                    donnees = base64.a85decode(a85[:-2] if a85.endswith(b"~>") else a85)
                elif f == b"FlateDecode":
                    donnees = zlib.decompress(donnees)
                elif f == b"ASCIIHexDecode":
                    donnees = bytes.fromhex(re.sub(rb"[^0-9A-Fa-f]", b"", donnees).decode())
                else:
                    donnees = b""                              # image (scan) : pas de texte
        except (ValueError, zlib.error):
            continue
        yield donnees


def _texte_pdf(pdf: bytes) -> str:
    if not pdf.startswith(b"%PDF"):
        raise CVIllisible("Ce fichier n'est pas un PDF valide.")
    if b"/Encrypt" in pdf:
        raise CVIllisible("PDF protégé par mot de passe : utilisez la saisie manuelle.")
    if len(re.findall(rb"/Type\s*/Page\b", pdf)) > PAGES_MAX:
        raise CVIllisible(f"CV de plus de {PAGES_MAX} pages.")
    if re.search(rb"/Identity-H|/Type0", pdf):
        raise CVIllisible("Ce PDF utilise des polices composites que la lecture locale simplifiée ne décode pas. "
                          "Enregistrez le CV au format DOCX ou TXT, ou utilisez la saisie manuelle.")
    lignes = []
    for flux in _flux(pdf):
        if b"BT" not in flux:
            continue
        # Un seul passage : les chaînes sont lues en premier, si bien qu'un « ET » écrit dans le texte (« ETL »,
        # « RECHERCHE ET DÉVELOPPEMENT ») n'est jamais pris pour la fin du bloc de texte.
        morceaux, dans_bloc = [], False
        for jeton in re.finditer(rb"\((?:\\.|[^\\)])*\)|\[(?:\((?:\\.|[^\\)])*\)|[^\]])*\]\s*TJ"
                                 rb"|\bBT\b|\bET\b|T\*|\bTd\b|\bTD\b|'", flux, re.S):
            t = jeton.group()
            if t == b"BT":
                dans_bloc, morceaux = True, []
            elif t == b"ET":
                if dans_bloc:
                    lignes.append("".join(morceaux))
                dans_bloc = False
            elif not dans_bloc:
                continue
            elif t.startswith(b"("):
                morceaux.append(_chaine_pdf(t[1:-1]))
            elif t.endswith(b"TJ"):
                morceaux.append("".join(_chaine_pdf(s[1:-1]) for s in re.findall(rb"\((?:\\.|[^\\)])*\)", t, re.S)))
            elif morceaux:
                morceaux.append("\n")
    return "\n".join(lignes)


def _texte_docx(contenu: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(contenu)) as z:
            xml = z.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise CVIllisible("Ce fichier n'est pas un document Word (DOCX) valide.") from None
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    racine = ElementTree.fromstring(xml)
    return "\n".join("".join(t.text or "" for t in p.iter(ns + "t")) for p in racine.iter(ns + "p"))


def lire_texte(contenu: bytes, format_: str) -> str:
    if not contenu:
        raise CVIllisible("Fichier vide.")
    if len(contenu) > TAILLE_MAX:
        raise CVIllisible("Fichier trop volumineux (2 Mo au plus).")
    if format_ == "pdf":
        texte = _texte_pdf(contenu)
    elif format_ == "docx":
        texte = _texte_docx(contenu)
    elif format_ == "txt":
        try:
            texte = contenu.decode("utf-8")
        except UnicodeDecodeError:
            texte = contenu.decode("cp1252", errors="replace")
    else:
        raise CVIllisible("Format non pris en charge : PDF, DOCX ou TXT.")
    lettres = sum(ch.isalpha() for ch in texte)
    if lettres < 20 or texte.count("�") > lettres * 0.05:
        raise CVIllisible("Aucun texte lisible dans ce fichier (CV scanné ou image ?). "
                          "La reconnaissance d'image n'est pas prise en charge : utilisez la saisie manuelle.")
    return texte


# --- Analyse -----------------------------------------------------------------------------------------------------

def _formes_appellation(libelle: str) -> list[str]:
    """« Assistant / Assistante comptable » → « assistant comptable », « assistante comptable »."""
    m = re.match(r"^(\S+) / (\S+)(.*)$", libelle)
    if m:
        return [norm(m.group(1) + m.group(3)), norm(m.group(2) + m.group(3))]
    return [norm(p) for p in libelle.split(" / ")]


def index_appellations(fiches) -> dict[str, tuple[str, str]]:
    """Forme normalisée → (code ROME, libellé). Une forme rattachée à plusieurs fiches est écartée (ambiguë)."""
    index, ambigues = {}, set()
    for f in fiches:
        for lib in [f.get("libelle_rome") or "", *(f.get("appellations") or [])]:
            for forme in _formes_appellation(lib):
                if not forme:
                    continue
                if forme in index and index[forme][0] != f["code_rome"]:
                    ambigues.add(forme)
                index.setdefault(forme, (f["code_rome"], lib))
    for forme in ambigues:
        index.pop(forme, None)
    return index


def analyser(texte: str, appellations: dict[str, tuple[str, str]] | None = None) -> dict:
    """Propositions de profil. Les lignes de coordonnées sont écartées avant toute analyse."""
    rubriques = decouper(texte)
    return _propositions(rubriques, appellations)


def decouper(texte: str) -> dict[str, list[str]]:
    """Lignes utiles du CV par rubrique ; coordonnées, âge et lignes de dates seules écartées."""
    rubriques: dict[str, list[str]] = {}
    rubrique = "entete"
    for brute in texte.splitlines():
        ligne = " ".join(brute.split())
        if not ligne:
            continue
        cle = norm(ligne)
        if cle in TITRES:
            rubrique = TITRES[cle]
            continue
        if rubrique == "ignore" or PERSONNEL.search(ligne) or not re.search(r"[^\W\d_]", ligne):
            continue                                       # coordonnées, rubriques ignorées, lignes de dates seules
        rubriques.setdefault(rubrique, []).append(ligne)
    return rubriques


def _propositions(rubriques: dict[str, list[str]], appellations) -> dict:
    # Métier : seulement une ligne d'en-tête qui est une appellation ROME exacte (un nom propre n'en est pas une).
    metiers = []
    for ligne in rubriques.get("entete", []) + rubriques.get("profil", []):
        for morceau in re.split(r"\s+/\s+|\s+[|·–-]\s+", ligne):
            trouve = (appellations or {}).get(norm(morceau))
            if trouve and trouve not in metiers:
                metiers.append((morceau.strip(), *trouve))
    notions = sorted(extraire("\n".join(l for r, ls in rubriques.items() if r != "entete" for l in ls)
                             + "\n" + "\n".join(rubriques.get("entete", []))))
    return {
        "metiers_proposes": [{"libelle": m, "code_rome": c, "appellation_rome": a} for m, c, a in metiers[:3]],
        "competences_matching": [c for c in notions if c in COMPETENCES],
        "autres_notions": [c for c in notions if c not in COMPETENCES],
        "formations": rubriques.get("formations", [])[:6],
        "experiences": [l for l in rubriques.get("experiences", []) if len(l) <= 90][:8],
        "rubriques_reconnues": sorted(r for r in rubriques if r not in ("entete", "ignore")),
    }
