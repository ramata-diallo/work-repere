"""Génère les CV fictifs V7 en PDF texte et DOCX à partir des fichiers TXT (même contenu dans les trois formats).

    py notebooks/v7/generer_cv_fictifs.py

Données synthétiques de test : noms, adresses électroniques (domaine réservé example.org) et téléphones inventés.
Le CV 03 reprend le PDF fictif existant (docs/demo/CV_fictif_assistant_comptable.pdf) : son texte est extrait
localement pour produire les versions TXT et DOCX.
"""
import sys
import textwrap
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src")]
import cv  # noqa: E402

DOSSIER = RACINE / "docs" / "demo" / "v7"


def pdf_texte(lignes: list[str]) -> bytes:
    """PDF 1.4 d'une page, police standard Helvetica (WinAnsi), table des références incluse."""
    flux = b"BT /F1 10 Tf 13 TL 50 800 Td\n" + b"".join(
        b"(" + l.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b") '\n"
        for l in lignes) + b"ET"
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 5 0 R "
              b"/Resources << /Font << /F1 4 0 R >> >> >>",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
              b"<< /Length " + str(len(flux)).encode() + b" >>\nstream\n" + flux + b"\nendstream"]
    corps, positions = b"%PDF-1.4\n", []
    for i, o in enumerate(objets, start=1):
        positions.append(len(corps))
        corps += str(i).encode() + b" 0 obj\n" + o + b"\nendobj\n"
    xref = len(corps)
    corps += b"xref\n0 " + str(len(objets) + 1).encode() + b"\n0000000000 65535 f \n"
    corps += b"".join(f"{p:010d} 00000 n \n".encode() for p in positions)
    return corps + b"trailer\n<< /Size " + str(len(objets) + 1).encode() + b" /Root 1 0 R >>\nstartxref\n" + \
        str(xref).encode() + b"\n%%EOF"


def docx(lignes: list[str]) -> bytes:
    from io import BytesIO
    corps = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(l)}</w:t></w:r></w:p>" for l in lignes)
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
           f'wordprocessingml/2006/main"><w:body>{corps}</w:body></w:document>')
    b = BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/'
                   'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
                   'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/'
                   'document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                   '</Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/'
                   'package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
                   '2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", doc)
    return b.getvalue()


def main():
    cv03 = cv.lire_texte((RACINE / "docs" / "demo" / "CV_fictif_assistant_comptable.pdf").read_bytes(), "pdf")
    (DOSSIER / "cv03_assistant_comptable.txt").write_text(cv03.strip() + "\n", encoding="utf-8")
    for txt in sorted(DOSSIER.glob("cv0*.txt")):
        lignes = [l2 for l in txt.read_text(encoding="utf-8").splitlines() for l2 in (textwrap.wrap(l, 95) or [""])]
        if not txt.stem.startswith("cv03"):
            txt.with_suffix(".pdf").write_bytes(pdf_texte(lignes))
        txt.with_suffix(".docx").write_bytes(docx(lignes))
        print("généré :", txt.stem)


if __name__ == "__main__":
    main()
