"""Lecture locale de CV : fichiers fictifs construits en mémoire (aucun fichier réel, aucun service externe)."""
import io
import zipfile
import zlib

import pytest

import cv
from tests.test_api_extensions import api  # noqa: F401  (fixture : base simulée)


def pdf(*flux: bytes, polices=b"/BaseFont /Helvetica /Encoding /WinAnsiEncoding", compresse=False, extra=b"") -> bytes:
    """PDF minimal d'une page ; chaque flux est un contenu de page."""
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> >>",
              b"<< /Type /Font /Subtype /Type1 " + polices + b" >>"]
    for f in flux:
        donnees = zlib.compress(f) if compresse else f
        filtre = b" /Filter /FlateDecode" if compresse else b""
        objets.append(b"<< /Length " + str(len(donnees)).encode() + filtre + b" >>\nstream\n" + donnees
                      + b"\nendstream")
    corps = b"%PDF-1.4\n" + extra
    for i, o in enumerate(objets, start=1):
        corps += str(i).encode() + b" 0 obj\n" + o + b"\nendobj\n"
    return corps + b"trailer\n<< /Root 1 0 R >>\n%%EOF"


def lignes(*textes: str) -> bytes:
    return b"".join(b"BT 1 0 0 1 40 " + str(800 - 20 * i).encode() + b" Tm (" + t.encode("cp1252")
                    .replace(b"(", b"\\(").replace(b")", b"\\)") + b") Tj ET\n" for i, t in enumerate(textes))


CV_STRUCTURE = ("Camille Exemple", "Cuisinier", "camille.exemple@example.org", "06 12 34 56 78",
                "EXPÉRIENCES", "Commis de cuisine (2021 - 2024)", "Préparation des repas et cuisson des viandes.",
                "COMPÉTENCES", "Hygiène alimentaire HACCP, travail en équipe, gestion des stocks.",
                "FORMATIONS", "CAP Cuisine", "2021", "LOISIRS", "Randonnée")


def test_pdf_structure_propositions_sans_donnees_personnelles():
    texte = cv.lire_texte(pdf(lignes(*CV_STRUCTURE)), "pdf")
    r = cv.analyser(texte, cv.index_appellations([{"code_rome": "G1602", "libelle_rome": "Personnel de cuisine",
                                                     "appellations": ["Cuisinier / Cuisinière"]}]))
    assert r["metiers_proposes"] == [{"libelle": "Cuisinier", "code_rome": "G1602",
                                      "appellation_rome": "Cuisinier / Cuisinière"}]
    assert r["competences_matching"] == ["Travail en équipe"]
    assert {"Hygiène alimentaire", "Préparation culinaire", "Cuisson", "Gestion des stocks"} <= set(r["autres_notions"])
    assert r["formations"] == ["CAP Cuisine"]
    tout = str(r)
    for personnel in ("Camille", "@", "06 12", "Randonnée"):
        assert personnel not in tout


def test_pdf_autre_mise_en_page_tableau_tj_et_compression():
    contenu = b"BT /F1 11 Tf 40 700 Td [(Comp) -20 (\\351tences)] TJ T* (Excel, SQL et Python) Tj ET"
    texte = cv.lire_texte(pdf(contenu, compresse=True), "pdf")
    assert "Compétences" in texte
    assert {"Excel", "SQL", "Python"} <= set(cv.analyser(texte)["competences_matching"])


def test_competences_inconnues_et_sans_rubrique():
    r = cv.analyser("Assistante de vie\nJ'accompagne des personnes âgées. Tricot et jardinage.\nMaîtrise de Excel.")
    assert r["competences_matching"] == ["Excel"]
    assert r["autres_notions"] == [] and r["metiers_proposes"] == []


@pytest.mark.parametrize("contenu,format_,message", [
    (b"", "pdf", "vide"),
    (b"pas un pdf", "pdf", "pas un PDF"),
    (pdf(b"q 100 0 0 100 0 0 cm /Im1 Do Q"), "pdf", "Aucun texte lisible"),                  # scan : image seule
    (pdf(lignes("Texte")), "pdf", "Aucun texte lisible"),                                      # presque vide
    (pdf(lignes("x" * 40), polices=b"/Subtype /Type0 /Encoding /Identity-H"), "pdf", "polices composites"),
    (pdf(lignes("x" * 40), extra=b"<< /Encrypt 9 0 R >>\n"), "pdf", "protégé"),
    (b"PK\x03\x04 faux", "docx", "DOCX"),
    (b"x" * (cv.TAILLE_MAX + 1), "txt", "volumineux"),
    (b"abc", "odt", "Format"),
])
def test_fichiers_refuses_avec_message(contenu, format_, message):
    with pytest.raises(cv.CVIllisible, match=message):
        cv.lire_texte(contenu, format_)


def test_docx_et_txt():
    tampon = io.BytesIO()
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>Compétences</w:t></w:r>'
                                        f'</w:p><w:p><w:r><w:t>Gestion de la paie et Excel avancé</w:t></w:r></w:p>'
                                        f'</w:body></w:document>')
    r = cv.analyser(cv.lire_texte(tampon.getvalue(), "docx"))
    assert r["competences_matching"] == ["Excel"] and r["autres_notions"] == ["Gestion de la paie"]
    texte = cv.lire_texte("Compétences\nPréparation de commandes, manutention".encode("cp1252"), "txt")
    assert cv.analyser(texte)["autres_notions"] == ["Manutention", "Préparation de commandes"]


def test_appellation_ambigue_non_proposee():
    index = cv.index_appellations([{"code_rome": "A1", "libelle_rome": "Agent", "appellations": ["Opérateur"]},
                                   {"code_rome": "B2", "libelle_rome": "Autre", "appellations": ["Opérateur"]}])
    assert "operateur" not in index and index["agent"] == ("A1", "Agent")


def test_route_cv(api):  # noqa: F811
    client, _ = api
    r = client.post("/api/profil/cv?format=pdf", content=pdf(lignes(*CV_STRUCTURE)),
                    headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 200
    j = r.json()
    assert j["metiers_proposes"][0]["code_rome"] == "G1602" and "Propositions à vérifier" in j["avertissement"]
    assert client.post("/api/profil/cv?format=pdf", content=b"").status_code == 422
    assert client.post("/api/profil/cv?format=exe", content=b"x").status_code == 422
    assert client.post("/api/profil/cv?format=pdf&nom=x", content=b"x").status_code == 422


def test_pdf_texte_contenant_et_en_capitales():
    # Régression : « ET » écrit dans une chaîne (ETL, RECHERCHE ET DÉVELOPPEMENT) coupait le bloc de texte.
    texte = cv.lire_texte(pdf(lignes("COMPETENCES", "Python, SQL, ETL", "RECHERCHE ET DEVELOPPEMENT", "Power BI et Excel")), "pdf")
    assert "Power BI et Excel" in texte and "ETL" in texte
