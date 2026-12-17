"""Non-régression des correctifs V7.3.1 (anomalies de l'audit indépendant du 17/12) : modalités linguistiques,
quotités « ETP », formes nominales sur les intitulés, fiche ROME muette, confidentialité des CV."""
import pytest

from v7 import cv_v7, moteur
from v7.extraction import Extracteur
from v7.normalisation import formes

ALIAS = ["python", "sql", "excel", "java", "power bi", "etp", "tableau de bord", "responsables de service"]


@pytest.fixture
def ext():
    al = {tuple(formes(a)): a for a in ALIAS}
    return Extracteur(alias=al, nominaux=frozenset({tuple(formes("responsables de service"))}))


def mods(ext, texte):
    return {o.skill_id: o.modalite for o in ext.occurrences(texte)}


@pytest.mark.parametrize("texte, attendu", [
    ("Python obligatoire", {"python": "exige"}),
    ("Maîtrise de Python indispensable", {"python": "exige"}),
    ("Python apprécié", {"python": "souhaite"}),
    ("Python serait un plus", {"python": "facultatif"}),
    ("Python non requis", {"python": "non_exige"}),
    ("Aucune connaissance en Python nécessaire", {"python": "non_exige"}),
    ("Sans Python", {"python": "non_exige"}),
    ("sans SQL", {"sql": "non_exige"}),
    ("Excel facultatif", {"excel": "facultatif"}),
    ("SQL obligatoire, Python facultatif", {"sql": "exige", "python": "facultatif"}),
    ("Python obligatoire, mais aucune connaissance de SQL requise.", {"python": "exige", "sql": "non_exige"}),
    ("La maîtrise d'Excel est indispensable.\nPower BI serait un plus.", {"excel": "exige", "power bi": "facultatif"}),
    ("Une expérience en Java est appréciée sans être obligatoire.", {"java": "souhaite"}),
    ("Aucune expérience préalable en Python n'est nécessaire.", {"python": "non_exige"}),
    ("SQL et Python sont indispensables.", {"sql": "exige", "python": "exige"}),
    ("Compétences requises : Python, SQL", {"python": "exige", "sql": "exige"}),
    ("PYTHON NON REQUIS", {"python": "non_exige"}),
    ("pas sans Excel", {"excel": "mentionne"}),                     # double négation usuelle
    ("Statut non cadre avec Python", {"python": "mentionne"}),       # « non » ne porte que sur le mot suivant
])
def test_modalites(ext, texte, attendu):
    assert mods(ext, texte) == attendu


def test_non_exige_absent_des_competences(ext):
    assert set(ext.competences("Sans Python, SQL obligatoire")) == {"sql"}
    assert ext.competences("Python non requis") == {}


@pytest.mark.parametrize("texte", ["0,50 ETP INFIRMIER", "0.5 ETP", "0,8 ETP", "1 ETP", "2 ETP", "Poste à 50 % ETP"])
def test_quotite_etp_non_reconnue(ext, texte):
    assert "etp" not in mods(ext, texte)


@pytest.mark.parametrize("texte", ["Animation d'ateliers ETP", "Formation à l'ETP", "Programme ETP en diabétologie"])
def test_etp_soin_conserve(ext, texte):
    assert "etp" in mods(ext, texte)


def test_forme_nominale_ignoree_sur_intitule(ext):
    assert ext.competences("Responsable de service", nominaux=False) == {}
    assert "responsables de service" in ext.competences("Conseiller les responsables de service")


def test_regle_historique_recoit_le_contexte():
    import re
    e = Extracteur(alias={}, regles={"py": (re.compile(r"\bpython\b", re.I), "brut")})
    assert e.competences("Sans Python") == {}
    assert e.competences("Python apprécié")["py"].modalite == "souhaite"


# ── Score : fiche ROME muette, monotonie ──────────────────────────────────────────────────────────────────────

def _ctx(offres, rome):
    return moteur.Contexte(offres=offres, types={"PY": "savoir", "SQL": "savoir"}, libelles={"PY": "Python", "SQL": "SQL"},
                           rome=rome, appellations={("data", "engineer"): {"M1811"}})


def _doc(i):
    return {"id_offre": i, "titre": "Data engineer", "offre_active_au_fichier": True}


def _score(offres, rome, oid):
    p = moteur.ProfilV7(metier="data engineer", competences=("PY",))
    return moteur.evaluer(p, _doc(oid), _ctx(offres, rome), {"M1811"}, set())


def test_fiche_rome_muette_ne_penalise_pas():
    sans_info = _score({"a": ("M1811", "natif", (), "rome_sans_description")}, {}, "a")
    fiche_sql = _score({"b": ("M1811", "natif", (), "rome_sans_description")}, {"M1811": {"SQL"}}, "b")
    fiche_py = _score({"c": ("M1811", "natif", (), "rome_sans_description")}, {"M1811": {"PY"}}, "c")
    cite = _score({"d": ("M1811", "natif", ("PY",), "description_et_rome")}, {}, "d")
    assert sans_info.score_ajuste == fiche_sql.score_ajuste == 56.2     # audit : 50 avant correction
    assert fiche_sql.competences_non_verifiables == ["PY"]
    assert sans_info.score_ajuste < fiche_py.score_ajuste < cite.score_ajuste
    assert all(0 <= r.score_ajuste <= 100 for r in (sans_info, fiche_sql, fiche_py, cite))


def test_description_muette_compte_comme_non_mentionnee():
    r = _score({"e": ("M1811", "natif", ("SQL",), "description_et_rome")}, {}, "e")
    assert r.competences_non_mentionnees == ["PY"] and r.details["competences"] == 0.0


def test_observation_etrangere_sans_description_reste_non_verifiable():
    r = _score({"f": (None, "absent", ("SQL",), "intitule_seul")}, {}, "f")
    assert r.competences_non_verifiables == ["PY"] and r.details["competences"] is None


def test_facultative_et_nominale():
    offres = {"g": ("M1811", "natif", ("PY",), "description_seule", {"PY": ("facultatif", "alias")}),
              "h": ("M1811", "natif", ("PY",), "description_seule", {"PY": ("mentionne", "nominale")})}
    g, h = _score(offres, {}, "g"), _score(offres, {}, "h")
    assert g.modalites["PY"]["modalite"] == "facultatif" and g.details["competences"] == 100.0
    assert h.details["competences"] == 50.0                            # indice : crédit partiel
    assert "souhaitées ou facultatives" in moteur.explication(g, _ctx(offres, {}))


def test_competences_repetees_dedoublonnees():
    p = moteur.ProfilV7(metier="data engineer", competences=("PY", "PY", "PY", "PY"))
    assert p.competences == ("PY",)
    r = moteur.evaluer(p, _doc("d"), _ctx({"d": ("M1811", "natif", ("PY",), "description_et_rome")}, {}), {"M1811"}, set())
    assert r.score_ajuste <= 100 and r.details["competences"] <= 100


# ── Confidentialité du CV ──────────────────────────────────────────────────────────────────────────────────────

class _Ctx:
    def __init__(self, ext):
        self.extracteur, self.appellations = ext, {}
        self.libelles = {a: a.title() for a in ALIAS}
        self.referentiel_lignes = {}


MARQUEURS = ["Zorfaxfictif", "Quentrel", "zorfax.quentrel@example.org", "06 12 34 56 78", "12 rue des Essais"]


@pytest.mark.parametrize("texte", [
    "Zorfaxfictif Quentrel tableau de bord Python",
    "Zorfaxfictif Quentrel\nPython, SQL",
    "Python Zorfaxfictif Quentrel",
    "COMPÉTENCES\nExcel zorfax.quentrel@example.org\nSQL 06 12 34 56 78\n12 rue des Essais Power BI",
    "FORMATION\nMaster données, Zorfaxfictif Quentrel\nEXPÉRIENCES\nData engineer chez Quentrel, Python",
])
def test_cv_aucun_marqueur_personnel_dans_la_reponse(ext, texte):
    import json
    r = cv_v7.analyser(texte, _Ctx(ext), {})
    sortie = json.dumps(r, ensure_ascii=False).lower()
    assert r["competences"], "le CV de test doit produire au moins une compétence"
    for m in MARQUEURS:
        assert m.lower() not in sortie
    sans_espace = texte.replace(" ", "").lower()       # « Power BI » est réécrit « powerbi » par la normalisation
    assert all(c["preuve"].replace(" ", "").lower() in sans_espace and len(c["preuve"].split()) <= 5
               for c in r["competences"])


def test_api_etat_v7_sans_declencher_le_chargement(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    import api.main as m
    m._contexte_v7.clear()
    monkeypatch.setattr(m.config, "PROCESSED_DIR", tmp_path)
    with TestClient(m.app, raise_server_exceptions=False) as client:
        assert client.get("/api/v7/etat").json() == {"etat": "non_charge"}
        assert client.post("/api/matching/v7", json={"metier": "infirmier"}).status_code == 503
        e = client.get("/api/v7/etat").json()
        r = client.post("/api/matching", json={"metier": "infirmier"})   # V6 toujours disponible
    m._contexte_v7.clear()
    assert e["etat"] == "indisponible" and "absent" in e["detail"]
    assert r.status_code in (200, 503)          # 503 seulement si MongoDB est arrêté : jamais lié à la V7


@pytest.mark.parametrize("texte, attendu", [
    ("Python et autres outils : communication verbale et non verbale. Qualités requises : rigueur", {"python": "mentionne"}),
    ("Apprécient le Python Aucune expérience préalable n'est requise mais", {"python": "mentionne"}),  # pas « non exigé »
    ("- ne pas avoir le vertige - permis souhaité - Excel - être titulaire", {"excel": "mentionne"}),
    ("SQL et Python ne sont pas requis", {"sql": "non_exige", "python": "non_exige"}),
    ("Le Python n'est pas obligatoire mais un plus", {"python": "non_exige"}),
])
def test_portee_des_negations_sur_cas_reels(ext, texte, attendu):
    assert mods(ext, texte) == attendu


@pytest.mark.parametrize("texte", ["Pas d'objectifs commerciaux De l'Excel dans votre travail",
                                   "le quotidien, sans oublier Excel et la responsabilité",
                                   "évoluer pas à pas vers Excel"])
def test_negation_portant_sur_un_autre_nom(ext, texte):
    assert mods(ext, texte) == {"excel": "mentionne"}


def test_negation_ne_traverse_pas_une_parenthese(ext):
    assert mods(ext, "capacité à utiliser Excel (CACES non exigé)") == {"excel": "mentionne"}
