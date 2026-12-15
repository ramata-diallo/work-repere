"""Non-régression du projet Power BI : noms d'objets TMDL (apostrophes doublées), générateur du bloc 3,
références DAX et PBIR, et — si Power BI Desktop est installé — parseur TMDL de Microsoft.

Anomalie d'origine (08/12/2026) : `measure 'Taux d'offres actives'` refusée par Power BI à l'ouverture
(TMDL Format Error, InvalidLineType, ./tables/Offres ligne 50).
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "powerbi"))
from tmdl_noms import controler_document, lire_nom, nom_tmdl  # noqa: E402
from verifier_references import verifier  # noqa: E402

PROJET = RACINE / "powerbi" / "projet"
DEFINITION = PROJET / "WORKREPERE.SemanticModel" / "definition"


def charger_generateur():
    spec = importlib.util.spec_from_file_location("bloc3_tmdl", RACINE / "notebooks" / "bloc3_tmdl.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # aucune lecture ni écriture : tout est dans main()
    return module


@pytest.mark.parametrize("nom, attendu", [
    ("Offres", "Offres"),
    ("date_reference_collecte", "date_reference_collecte"),
    ("Offres (nombre)", "'Offres (nombre)'"),
    ("Taux d'offres actives", "'Taux d''offres actives'"),
    ("Taux de remplissage de l'employeur", "'Taux de remplissage de l''employeur'"),
    ("l'a'b", "'l''a''b'"),
    ("Date", "Date"),
])
def test_nom_tmdl_echappe_les_apostrophes(nom, attendu):
    assert nom_tmdl(nom) == attendu
    assert lire_nom(attendu + " = 1")[0] == nom                  # aller-retour exact


@pytest.mark.parametrize("nom", ["", " Offres", "a\nb"])
def test_nom_tmdl_refuse_les_noms_invalides(nom):
    with pytest.raises(ValueError):
        nom_tmdl(nom)


def test_ligne_d_origine_refusee():
    _, erreurs = controler_document("table Offres\n\tmeasure 'Taux d'offres actives' = DIVIDE ( 1, 2 )\n")
    assert erreurs and erreurs[0][0] == 2


def test_nom_special_sans_apostrophes_refuse():
    _, erreurs = controler_document("table Offres\n\tmeasure Offres (nombre) = 1\n")
    assert erreurs


def charger_generateur_rome():
    spec = importlib.util.spec_from_file_location("rome_powerbi", RACINE / "notebooks" / "rome_powerbi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # aucune lecture ni écriture : tout est dans main()
    return module


def test_generateur_rome_ecrit_des_noms_valides_pour_ses_5_mesures():
    gen = charger_generateur_rome()
    assert len(gen.MESURES) == 5
    for nom, expr, fmt, desc in gen.MESURES:
        declarations, erreurs = controler_document("table Offres\n" + gen.declaration_mesure(nom, expr, fmt, desc))
        assert not erreurs, (nom, erreurs)
        assert declarations[-1][1:] == ("measure", nom)


def test_generateur_ecrit_des_noms_valides_pour_les_35_mesures():
    gen = charger_generateur()
    assert len(gen.MESURES) == 35
    for dossier, nom, expr, fmt, desc in gen.MESURES:
        bloc = gen.declaration_mesure(dossier, nom, expr, fmt, desc, "tag")
        declarations, erreurs = controler_document("table Offres\n" + bloc)
        assert not erreurs, (nom, erreurs)
        assert declarations[-1][1:] == ("measure", nom)


def test_projet_sans_nom_tmdl_mal_ecrit():
    fichiers = sorted(DEFINITION.rglob("*.tmdl"))
    assert fichiers
    for fichier in fichiers:
        _, erreurs = controler_document(fichier.read_text(encoding="utf-8"))
        assert not erreurs, (fichier.name, erreurs)


def test_mesures_du_projet_identiques_au_generateur():
    """Noms ET formules : une formule modifiée dans le projet sans le générateur (ou l'inverse) est détectée."""
    from verifier_references import expressions_calculees, lire_modele
    modele, _ = lire_modele(DEFINITION)
    projet = {nom: expr.strip() for nom, expr in modele["Offres"]["mesures"].items()}
    gen, rome = charger_generateur(), charger_generateur_rome()
    assert projet == {m[1]: m[2] for m in gen.MESURES} | {m[0]: m[1] for m in rome.MESURES}   # bloc 3 + ROME
    controle = dict(expressions_calculees(DEFINITION))["Controle.tmdl"]
    base = gen.source.rstrip()
    assert base.endswith(")")
    attendu = base[:-1].rstrip() + ",\n" + ",\n".join(rome.CONTROLE) + "\n)"   # lignes ROME ajoutées en fin d'UNION
    assert controle.split() == attendu.split()              # table Controle identique aux générateurs


def test_references_dax_et_pbir_resolues():
    bilan, anomalies = verifier(PROJET)
    assert anomalies == []
    assert bilan["mesures"] == 40 and bilan["champs_pbir"] > 0 and bilan["litteraux_pbir"] > 0


@pytest.fixture
def copie_projet(tmp_path):
    cible = tmp_path / "projet"
    shutil.copytree(PROJET, cible, ignore=shutil.ignore_patterns(".pbi"))
    return cible


def _premier_visuel_avec_mesure(projet):
    for fichier in sorted((projet / "WORKREPERE.Report").rglob("visual.json")):
        if '"Measure"' in fichier.read_text(encoding="utf-8"):
            return fichier
    raise AssertionError("aucun visuel avec mesure")


def test_reference_pbir_inconnue_detectee(copie_projet):
    fichier = _premier_visuel_avec_mesure(copie_projet)
    texte = fichier.read_text(encoding="utf-8")
    debut = texte.index('"Property": "', texte.index('"Measure"')) + len('"Property": "')
    fichier.write_text(texte[:debut] + "Mesure disparue" + texte[texte.index('"', debut):], encoding="utf-8")
    _, anomalies = verifier(copie_projet)
    assert any("mesure inconnue" in a and "Mesure disparue" in a for a in anomalies)


def test_reference_dax_inconnue_detectee(copie_projet):
    p = copie_projet / "WORKREPERE.SemanticModel" / "definition" / "tables" / "Offres.tmdl"
    t = p.read_bytes().decode("utf-8")
    p.write_bytes(t.replace("[Offres au statut connu] )", "[Offres au statut connnu] )", 1).encode("utf-8"))
    _, anomalies = verifier(copie_projet)
    assert any("[Offres au statut connnu]" in a for a in anomalies)


def test_litteral_pbir_mal_echappe_detecte(copie_projet):
    for fichier in sorted((copie_projet / "WORKREPERE.Report").rglob("visual.json")):
        donnees = json.loads(fichier.read_text(encoding="utf-8"))
        texte = json.dumps(donnees, ensure_ascii=False)
        if '"Literal": {"Value": "\'' in texte:
            debut = texte.index('"Literal": {"Value": "\'') + len('"Literal": {"Value": "\'')
            fichier.write_text(texte[:debut] + "Taux d'offres " + texte[debut:], encoding="utf-8")
            break
    _, anomalies = verifier(copie_projet)
    assert any("littéral texte mal échappé" in a for a in anomalies)


def test_parseur_tmdl_microsoft():
    """Parseur officiel (Microsoft.PowerBI.Tabular.dll) : ignoré si Power BI Desktop n'est pas installé."""
    if sys.platform != "win32":
        pytest.skip("Windows uniquement")
    script = RACINE / "powerbi" / "valider_tmdl.ps1"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                       capture_output=True, timeout=120)
    if r.returncode == 2:
        pytest.skip("Power BI Desktop (parseur TMDL) non installé")
    sortie = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0, sortie
    assert "40 mesures" in sortie
