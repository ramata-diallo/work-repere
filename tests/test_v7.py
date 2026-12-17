"""Matching V7 : normalisation, extraction, référentiel, index, moteur, API. Données synthétiques ; aucune base réelle."""
import csv
import json

import pandas as pd
import pytest

from v7 import extraction, index as idx, moteur, referentiel as R
from v7.normalisation import cle, jetons

# ── Normalisation ──────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("a,b", [("Gestion de la paie", "gestion paie"), ("Infirmières", "infirmier"),
                                 ("Prélèvements sanguins", "prelevement sanguin"), ("Tableaux de bord", "tableau bord")])
def test_formes_communes(a, b):
    assert cle(a) == cle(b)


@pytest.mark.parametrize("texte,attendu", [("C++ et C#", "cplusplus csharp"), (".NET Core", "dotnet core"),
                                            ("Node.js", "nodejs"), ("Power BI", "powerbi"), ("e-mailing", "emailing")])
def test_termes_techniques_ponctuation(texte, attendu):
    assert cle(texte) == attendu


def test_prefixe_incomplet_non_rapproche():
    assert cle("compt") != cle("comptable") and cle("direction") != cle("directeur")


def test_capitales_et_texte_tout_en_capitales():
    assert [j.capitales for j in jetons("Permis CE exigé")] == [False, True, False]
    assert not any(j.capitales for j in jetons("ASSISTANT DE DIRECTION CE"))   # casse non informative

# ── Extraction ─────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def ex():
    alias = {("gestion", "paie"): "A", ("paie",): "B", ("ce",): "C", ("python",): "D", ("excel",): "E"}
    return extraction.Extracteur(alias=alias)


def test_plus_longue_correspondance_sans_chevauchement(ex):
    assert [o.skill_id for o in ex.occurrences("Gestion de la paie et paie")] == ["A", "B"]


def test_acronyme_ambigu_exige_capitales(ex):
    assert "C" not in ex.competences("ce poste demande") and "C" in ex.competences("Permis CE requis")


def test_negation_facultatif_formation(ex):
    assert "D" not in ex.competences("Aucun Python requis")
    assert ex.competences("Excel : un atout")["E"].facultatif
    assert ex.competences("Formation Python")["D"].formation
    assert ex.competences("Python est un plus")["D"].facultatif


def test_preuve_textuelle(ex):
    assert "Python" in ex.competences("Maîtrise de Python et SQL")["D"].preuve

# ── Référentiel et index (référentiel ROME miniature) ────────────────────────────────────────────────────────


def _ecrire(dossier, nom, lignes):
    with open(dossier / f"unix_{nom}_v462_utf8.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)


@pytest.fixture
def rome(tmp_path):
    d = tmp_path / "rome"
    d.mkdir()
    _ecrire(d, "referentiel_savoir", [
        {"code_ogr_savoir": "1", "libelle_savoir": "Soins infirmiers", "categorie_savoir": "Techniques professionnelles", "sous_categorie_savoir": ""},
        {"code_ogr_savoir": "2", "libelle_savoir": "Hygiène hospitalière", "categorie_savoir": "Normes et procédés", "sous_categorie_savoir": ""},
        {"code_ogr_savoir": "3", "libelle_savoir": "Sacs", "categorie_savoir": "Produits, outils et matières", "sous_categorie_savoir": "Mode"},
        {"code_ogr_savoir": "4", "libelle_savoir": "Comptable", "categorie_savoir": "Certifications et habilitations", "sous_categorie_savoir": "Certifications"},
        {"code_ogr_savoir": "5", "libelle_savoir": "Accueillir et accompagner les élèves dans le centre de documentation et d'information (CDI)", "categorie_savoir": "Domaines d'expertise", "sous_categorie_savoir": ""},
        {"code_ogr_savoir": "6", "libelle_savoir": "PostgreSQL", "categorie_savoir": "Domaines d'expertise", "sous_categorie_savoir": "Logiciels, progiciels"}])
    _ecrire(d, "referentiel_competence", [
        {"code_ogr": "10", "nature": "Compétence", "libelle_competence": "Réaliser des prélèvements sanguins", "cat_comp": "Savoir-faire", "sous_cat_comp": "Technique"},
        {"code_ogr": "11", "nature": "Compétence", "libelle_competence": "Esprit d'équipe", "cat_comp": "Savoir-être professionnel", "sous_cat_comp": ""},
        {"code_ogr": "13", "nature": "Compétence", "libelle_competence": "Organiser le travail des équipes", "cat_comp": "Savoir-faire", "sous_cat_comp": ""},
        {"code_ogr": "12", "nature": "Macro-compétence", "libelle_competence": "Soigner", "cat_comp": "Savoir-faire", "sous_cat_comp": ""}])
    _ecrire(d, "liens_rome_referentiels", [{"code_rome": "J1506", "code_compo_bloc": "5", "code_rubrique": "3", "code_ogr": "1"},
                                           {"code_rome": "J1506", "code_compo_bloc": "5", "code_rubrique": "1", "code_ogr": "10"},
                                           {"code_rome": "J1506", "code_compo_bloc": "5", "code_rubrique": "3", "code_ogr": "2"}])
    _ecrire(d, "coherence_item", [{"code_rome": "J1506", "code_ogr": "1", "coeur_metier": "Principale"}])
    _ecrire(d, "referentiel_appellation", [{"code_ogr": "100", "libelle_appellation_long": "Infirmier / Infirmière",
                                            "libelle_appellation_court": "Infirmier / Infirmière", "code_rome": "J1506"},
                                           {"code_ogr": "101", "libelle_appellation_long": "Comptable",
                                            "libelle_appellation_court": "Comptable", "code_rome": "M1203"}])
    _ecrire(d, "referentiel_code_rome", [{"code_rome": "J1506", "libelle_rome": "Soins infirmiers généralistes"},
                                         {"code_rome": "M1203", "libelle_rome": "Comptabilité"}])
    return d


CONFIG = {"max_jetons_alias": 5, "sous_categories_mot_unique": ["Logiciels, progiciels"], "alias_exclus": {},
          "seuil_generique": 0.9}


def test_referentiel_regles(rome):
    comp, liens, stats = R.construire(rome, CONFIG)
    par_id = {c["skill_id"]: c for c in comp}
    assert par_id["ROME-S-6"]["aliases"] == ["postgresql"]                 # mot unique d'une sous-catégorie logiciel
    assert par_id["ROME-S-3"]["aliases"] == []                             # « Sacs » : mot unique trop général
    assert par_id["ROME-S-4"]["aliases"] == []                             # nom de métier, pas une compétence
    assert "cdi" not in par_id["ROME-S-5"]["aliases"]                      # sigle court d'un libellé long
    assert par_id["ROME-C-10"]["aliases"] == ["realiser prelevement sanguin"]   # forme nominale = notion historique : écartée
    assert "ROME-C-11" not in par_id and "477056" not in str(par_id)       # « Esprit d'équipe » fusionné …
    assert "11" in par_id["WR-travail-en-equipe"]["source_identifier"]     # … dans « Travail en équipe »
    assert "ROME-C-12" not in par_id                                       # macro-compétence non retenue
    assert par_id["ROME-C-13"]["aliases"] == ["organiser travail equipe"]   # sans la forme nominale « travail équipe »
    assert {l["skill_id"] for l in liens} == {"WR-soins-infirmiers", "ROME-C-10", "ROME-S-2"}   # ROME-S-1 fusionné
    assert len({c["skill_id"] for c in comp}) == len(comp)


def _offres(tmp_path):
    p = tmp_path / "offres.parquet"
    pd.DataFrame([
        {"id_offre": "b", "source": "s", "titre": "Infirmier", "metier": None, "description": "Soins infirmiers et prise de sang. Python",
         "code_rome": "J1506", "code_rome_enrichi": None, "methode_rome_enrichi": None, "competences": ["Python"]},
        {"id_offre": "a", "source": "s", "titre": "Agent", "metier": None, "description": None, "code_rome": None,
         "code_rome_enrichi": "J1506", "methode_rome_enrichi": "exacte", "competences": []},
        {"id_offre": "c", "source": "s", "titre": "Vendeur", "metier": None, "description": "", "code_rome": None,
         "code_rome_enrichi": None, "methode_rome_enrichi": None, "competences": []}]).to_parquet(p)
    return p


def test_index_complet_controle_et_reproductible(rome, tmp_path):
    conf = tmp_path / "config.json"
    conf.write_text(json.dumps(CONFIG), encoding="utf-8")
    offres = _offres(tmp_path)
    m1 = idx.construire(offres, rome, conf, tmp_path / "s1", journal=lambda *_: None)
    m2 = idx.construire(offres, rome, conf, tmp_path / "s2", journal=lambda *_: None)
    assert m1["sorties"]["index"]["sha256"] == m2["sorties"]["index"]["sha256"]
    assert m1["sorties"]["referentiel"]["contenu_sha256"] == m2["sorties"]["referentiel"]["contenu_sha256"]
    i = pd.read_parquet(tmp_path / "s1" / "offres_index_v7.parquet").set_index("offer_id")
    assert list(i.index) == ["a", "b", "c"]                                # toutes les offres, ordre stable
    assert i.at["b", "information_coverage"] == "description_et_rome" and i.at["b", "rome_origin"] == "natif"
    assert i.at["a", "information_coverage"] == "rome_sans_description" and i.at["a", "rome_origin"] == "deduit"
    assert i.at["c", "information_coverage"] == "intitule_seul" and len(i.at["c", "observed_skill_ids"]) == 0
    assert {"WR-soins-infirmiers", "WR-python", "WR-prelevements-sanguins"} <= set(i.at["b", "observed_skill_ids"])
    assert m1["statistiques"]["offres_enrichies"] == 1
    assert m1["statistiques"]["ecarts_historique_v6"] == {}


def test_index_absent_ou_obsolete(rome, tmp_path):
    with pytest.raises(idx.IndexInvalide):
        idx.charger(tmp_path / "rien")
    conf = tmp_path / "config.json"
    conf.write_text(json.dumps(CONFIG), encoding="utf-8")
    idx.construire(_offres(tmp_path), rome, conf, tmp_path / "s", journal=lambda *_: None)
    with pytest.raises(idx.IndexInvalide, match="obsolète"):
        idx.charger(tmp_path / "s", versions_attendues=("index-v0", "referentiel-v0"))


def test_identifiants_dupliques_refuses(rome, tmp_path):
    p = tmp_path / "doublons.parquet"
    df = pd.read_parquet(_offres(tmp_path))
    pd.concat([df, df.head(1)]).to_parquet(p)
    conf = tmp_path / "config.json"
    conf.write_text(json.dumps(CONFIG), encoding="utf-8")
    with pytest.raises(idx.IndexInvalide, match="double"):
        idx.construire(p, rome, conf, tmp_path / "s", journal=lambda *_: None)

# ── Moteur ─────────────────────────────────────────────────────────────────────────────────────────────────────


def ctx_test():
    return moteur.Contexte(
        offres={"o1": ("J1506", "natif", ("S1", "SE"), "description_et_rome"),
                "o2": ("J1506", "deduit", (), "rome_sans_description"),
                "o3": (None, "absent", (), "intitule_seul"),
                "o4": ("M1203", "natif", ("S9",), "description_et_rome")},
        types={"S1": "savoir", "S2": "savoir", "SE": "savoir_etre", "S9": "savoir", "WR-autonomie": "savoir_etre"},
        libelles={"S1": "Soins infirmiers", "S2": "Hygiène hospitalière", "SE": "Écoute", "S9": "Paie"},
        rome={"J1506": {"S1", "S2"}}, appellations={("infirmier",): {"J1506"}})


def doc(i, titre="Infirmier", **k):
    return {"id_offre": i, "titre": titre, "offre_active_au_fichier": True, "contrat": "CDI", "region": "Bretagne",
            "departement": "35", **k}


def test_moteur_niveaux_de_preuve_et_non_verifiable():
    c = ctx_test()
    p = moteur.ProfilV7(metier="infirmière", competences=("S1", "S2"))
    r = {x.id_offre: x for x in moteur.classer(p, [doc("o1"), doc("o2", titre="Agent hospitalier"), doc("o3")], c, top=5)}
    assert r["o1"].competences_observees_communes == ["S1"] and r["o1"].competences_referentielles_communes == ["S2"]
    assert r["o1"].details["competences"] == 75.0 and r["o1"].niveau_preuve == "observée"
    assert r["o2"].metier_via == "fiche ROME J1506 (déduite, code exact)" and r["o2"].details["metier"] == 90.0
    assert r["o2"].details["competences"] == 50.0 and r["o2"].niveau_preuve == "référentielle"
    assert r["o3"].details["competences"] is None and r["o3"].competences_non_verifiables == ["S1", "S2"]
    assert r["o3"].score_ajuste < 100                                       # offre pauvre : pas de score maximal
    # Inconnu (neutre 0,5) derrière une confirmation partielle, devant une absence de correspondance.
    assert r["o1"].score_ajuste > r["o3"].score_ajuste
    assert r["o3"].score_ajuste == round(100 * (0.35 * 1 + 0.35 * 0.5) / 0.7 * 0.75, 1)


def test_moteur_score_coherent_avec_details():
    c = ctx_test()
    p = moteur.ProfilV7(metier="infirmier", competences=("S1",), region="Bretagne", contrat="CDD")
    r = moteur.classer(p, [doc("o1")], c)[0]
    attendu = sum(moteur.POIDS[k] * v for k, v in r.details.items()) / sum(moteur.POIDS[k] for k in r.details)
    assert r.compatibilite == round(attendu, 1)
    assert "Soins infirmiers" in moteur.explication(r, c) and "fiche ROME" not in moteur.explication(r, c).split("Métier")[0]


def test_moteur_obligatoires_et_transversales_seules():
    c = ctx_test()
    p = moteur.ProfilV7(metier="infirmier", contrat="CDD", contrat_obligatoire=True)
    assert moteur.classer(p, [doc("o1")], c) == []
    assert moteur.classer(moteur.ProfilV7(competences=("SE",)), [doc("o1")], c) == []


def test_moteur_departage_deterministe():
    c = ctx_test()
    p = moteur.ProfilV7(metier="infirmier")
    a = [x.id_offre for x in moteur.classer(p, [doc("o3"), doc("o1"), doc("o2")], c)]
    b = [x.id_offre for x in moteur.classer(p, [doc("o2"), doc("o1"), doc("o3")], c)]
    assert a == b


def test_profil_v7_invalide():
    with pytest.raises(Exception, match="inconnues"):
        moteur.ProfilV7(competences=("X",)).valider({"S1": "savoir"})
    with pytest.raises(Exception, match="département"):
        moteur.ProfilV7(departement="75", region="Bretagne").valider({})


def test_codes_metier_exact_et_proche():
    app = {("infirmier",): {"J1506"}, ("infirmier", "bloc", "operatoire"): {"J1503"}, ("aide", "soignant"): {"J1501"}}
    assert moteur.codes_metier("Infirmière", app) == ({"J1506"}, set())
    assert moteur.codes_metier("bloc", app) == (set(), {"J1503"})

# ── API ────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_api_v7_indisponible_sans_index(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    import api.main as m
    m._contexte_v7.clear()
    monkeypatch.setattr(m.config, "PROCESSED_DIR", tmp_path)
    with TestClient(m.app, raise_server_exceptions=False) as client:
        r = client.post("/api/matching/v7", json={"metier": "infirmier"})
    m._contexte_v7.clear()
    assert r.status_code == 503 and "construire_index_v7" in r.json()["detail"]


def test_reconstruction_apres_changement_de_version(rome, tmp_path, monkeypatch):
    conf = tmp_path / "config.json"
    conf.write_text(json.dumps(CONFIG), encoding="utf-8")
    idx.construire(_offres(tmp_path), rome, conf, tmp_path / "s", journal=lambda *_: None)
    monkeypatch.setattr(idx, "VERSION_PIPELINE", "index-v9")   # nouvelle version : l'ancien manifeste ne bloque pas
    assert idx.construire(_offres(tmp_path), rome, conf, tmp_path / "s", journal=lambda *_: None)["pipeline_version"] == "index-v9"


def test_cv_v7_preuve_sans_nom_ni_coordonnees():
    from v7 import cv_v7
    c = ctx_test()
    c.extracteur = extraction.Extracteur(alias={("soin", "infirmier"): "S1"})
    c.referentiel_lignes = {"S1": {"skill_type": "savoir", "category": "Santé"}}
    texte = "Sophie Exemple\nsophie@example.org - 06 12 34 56 78\nInfirmière diplômée, soins infirmiers\nCOMPÉTENCES\nSoins infirmiers"
    a = cv_v7.analyser(texte, c)
    brut = json.dumps(a, ensure_ascii=False)
    assert [x["skill_id"] for x in a["competences"]] == ["S1"]
    assert "Sophie" not in brut and "example.org" not in brut and "06 12" not in brut
    assert a["metiers_proposes"][0]["code_rome"] == "J1506"
