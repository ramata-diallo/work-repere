"""Tests de l'enrichissement ROME : référentiel complet, table figée, client ROMEO (sans réseau)."""
import json

import pandas as pd
import pytest

import enrichissement_rome as er
import rome_referentiel as rr
import romeo

SECRET_ID, SECRET_CLE, JETON = "identifiant-tres-secret-0123456789", "cle-tres-secrete-0123456789", "jeton-" + "x" * 40


# --- Faux client HTTP ---------------------------------------------------------------------------------------
class Reponse:
    def __init__(self, statut, contenu=None):
        self.status_code, self._contenu = statut, contenu
        self.text = json.dumps(contenu) if contenu is not None else ""

    def json(self):
        return self._contenu


class Session:
    def __init__(self, reponses):
        self.reponses, self.envois = list(reponses), []

    def post(self, url, **kw):
        self.envois.append((url, kw))
        r = self.reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def lignes(n):
    return [{"identifiant": str(i), "intitule": f"Métier {i}"} for i in range(n)]


def prediction(lot, code="M1805"):
    return [{"identifiant": l["identifiant"], "intitule": l["intitule"], "contexte": "",
             "metiersRome": [{"codeRome": code, "libelleRome": "x", "codeAppellation": "1", "libelleAppellation": "y",
                              "scorePrediction": 0.8}], "uuidInference": "u"} for l in lot]


@pytest.fixture(autouse=True)
def sans_attente(monkeypatch):
    monkeypatch.setattr(romeo.time, "sleep", lambda s: None)


def executer(tmp_path, entrees, reponses, budget=5):
    session = Session(reponses)
    bilan = romeo.executer(entrees, tmp_path, budget, session=session, identifiants=(SECRET_ID, SECRET_CLE))
    return bilan, session


# --- Client ROMEO ---------------------------------------------------------------------------------------------
def test_lots_de_20_au_plus_et_identifiants_uniques():
    assert [len(l) for l in romeo.construire_lots(lignes(41))] == [20, 20, 1]
    with pytest.raises(ValueError):
        romeo.construire_lots(lignes(3), taille=21)
    with pytest.raises(ValueError):
        romeo.construire_lots(lignes(2) + lignes(1))


def test_budget_insuffisant_rien_n_est_envoye(tmp_path):
    with pytest.raises(romeo.ArretRomeo):
        executer(tmp_path, lignes(41), [], budget=2)


def test_authentification_refusee_aucune_prediction(tmp_path):
    session = Session([Reponse(401, {"error": "invalid_client"})])
    with pytest.raises(romeo.ArretRomeo):
        romeo.executer(lignes(3), tmp_path, 5, session=session, identifiants=(SECRET_ID, SECRET_CLE))
    assert len(session.envois) == 1 and "predictionMetiers" not in session.envois[0][0]


def test_quota_429_arrete_et_compte_la_tentative(tmp_path):
    lots = romeo.construire_lots(lignes(25))
    bilan, session = executer(tmp_path, lignes(25), [Reponse(200, {"access_token": JETON}),
                                                     Reponse(200, prediction(lots[0])), Reponse(429, {})])
    assert bilan["appels_prediction"] == 2 and bilan["requetes_jeton"] == 1
    assert "429" in bilan["erreur"] and bilan["predictions_recues"] == 20


def test_erreur_serveur_une_seule_repetition_decomptee(tmp_path):
    lot = lignes(3)
    bilan, _ = executer(tmp_path, lot, [Reponse(200, {"access_token": JETON}), Reponse(503, {}),
                                        Reponse(200, prediction(lot))])
    assert bilan["erreur"] is None and bilan["appels_prediction"] == 2
    bilan, _ = executer(tmp_path / "b", lot, [Reponse(200, {"access_token": JETON}), Reponse(503, {}),
                                              Reponse(503, {})])
    assert bilan["erreur"] and bilan["appels_prediction"] == 2


def test_reponse_incoherente_arrete(tmp_path):
    lot = lignes(3)
    bilan, _ = executer(tmp_path, lot, [Reponse(200, {"access_token": JETON}), Reponse(200, prediction(lot[:2]))])
    assert "incohérente" in bilan["erreur"]
    with pytest.raises(romeo.ArretRomeo):
        romeo.controler_reponse(lot, prediction(lot, code="XX"))


def test_aucun_secret_dans_le_journal_ni_les_reponses(tmp_path):
    lot = lignes(3)
    executer(tmp_path, lot, [Reponse(200, {"access_token": JETON}), Reponse(500, {"echo": JETON}),
                             Reponse(200, prediction(lot))])
    contenu = "".join(p.read_text(encoding="utf-8") for p in tmp_path.iterdir())
    for secret in (SECRET_ID, SECRET_CLE, JETON):
        assert secret not in contenu


def test_seuls_intitule_identifiant_contexte_sont_envoyes():
    corps = romeo.corps_requete([{"identifiant": "1", "intitule": " Infirmier ", "contexte": "Fonction publique",
                                  "description": "texte intégral", "entreprise": "X"}])
    assert corps["appellations"] == [{"intitule": "Infirmier", "identifiant": "1", "contexte": "Fonction publique"}]


# --- Normalisation et correspondance exacte ---------------------------------------------------------------------
def test_formes_epicenes():
    assert er.formes("Chargée / Chargé de paie (H/F)") >= {"chargee de paie", "charge de paie"}


APPELLATIONS = pd.DataFrame({"code_ogr": ["1", "2", "3"], "libelle": ["Infirmier / Infirmière", "Agent / Agente",
                                                                         "Agent / Agente"],
                             "libelle_appellation_court": ["Infirmier / Infirmière", "Agent", "Agent"],
                             "code_rome": ["J1506", "K2204", "N1103"], "classification": "SYNONYME",
                             "peu_usite": "N"})


def test_correspondance_exacte_unique_ou_multiple():
    idx = er.index_appellations(APPELLATIONS)
    assert {c for c, _, _ in er.correspondance_exacte("Infirmière", idx)} == {"J1506"}
    assert {c for c, _, _ in er.correspondance_exacte("agent", idx)} == {"K2204", "N1103"}


# --- Table figée et application ---------------------------------------------------------------------------------
def table(**modifs):
    base = {c: pd.NA for c in er.COLONNES_TABLE}
    base.update(id_correspondance="CSP-0001", source="choisir_service_public", champ_source="metier",
                libelle_source="Infirmière / Infirmier", code_rome="J1506", libelle_fiche_rome="Soins infirmiers",
                methode="exacte_et_romeo", confiance="elevee", justification="appellation officielle identique",
                statut_validation="validee", version_rome="62")
    base.update(modifs)
    return pd.DataFrame([base]).astype("string")


OFFRES = pd.DataFrame({
    "id_offre": ["a", "b", "c", "d"],
    "source": ["choisir_service_public", "choisir_service_public", "la_bonne_alternance", "region_idf"],
    "metier": ["Infirmière / Infirmier", "Enseignante / Enseignant", pd.NA, pd.NA],
    "titre": ["t1", "t2", "Infirmière / Infirmier", "t4"],
    "code_rome": [pd.NA, pd.NA, "J1502", pd.NA],
    "metier_rome": [pd.NA, pd.NA, "Coordination de services", pd.NA]}).astype("string")
FICHES = pd.Series({"J1506": "Soins infirmiers généralistes", "J1502": "Coordination de services"})


def test_application_preserve_les_codes_natifs_et_les_colonnes():
    t = pd.concat([table(), table(id_correspondance="CSP-0002", libelle_source="Enseignante / Enseignant",
                                   code_rome=pd.NA, methode=pd.NA, confiance=pd.NA, justification=pd.NA,
                                   statut_validation="ambigue", motif="générique")])
    res, bilan = er.appliquer(OFFRES, t, FICHES)
    pd.testing.assert_frame_equal(res[OFFRES.columns], OFFRES)
    assert res["code_rome_enrichi"].tolist()[:1] == ["J1506"]
    assert res["code_rome_enrichi"].isna().tolist() == [False, True, True, True]
    assert res.loc[0, "metier_rome_enrichi"] == "Soins infirmiers généralistes"
    assert bilan["offres_enrichies"] == 1


def test_code_valide_absent_du_referentiel_refuse():
    with pytest.raises(ValueError):
        er.appliquer(OFFRES, table(code_rome="Z9999"), FICHES)


def test_table_controlee(tmp_path):
    chemin = tmp_path / "t.csv"
    table(justification=pd.NA).to_csv(chemin, index=False)
    with pytest.raises(ValueError):
        er.lire_table(chemin)
    table(statut_validation="ambigue").to_csv(chemin, index=False)
    with pytest.raises(ValueError):
        er.lire_table(chemin)
    table().to_csv(chemin, index=False)
    assert len(er.lire_table(chemin)) == 1


def test_libelle_source_absent_sans_erreur():
    """Données sans colonne `metier` (cas des données synthétiques) : aucune offre enrichie, aucune erreur."""
    res, bilan = er.appliquer(OFFRES.drop(columns="metier"), table(), FICHES)
    assert bilan["offres_enrichies"] == 0 and "metier" not in res


def test_sans_table_colonnes_vides():
    res, bilan = er.appliquer(OFFRES, None, None)
    assert res["code_rome_enrichi"].isna().all() and bilan["offres_enrichies"] == 0


# --- Échantillon du pilote ---------------------------------------------------------------------------------------
def test_echantillon_reproductible_diversifie_sans_donnee_personnelle():
    n = 60
    df = pd.DataFrame({
        "id_offre": [str(i) for i in range(n)], "source": "la_bonne_alternance",
        "titre": [f"Métier {i % 30}" if i != 5 else "Contact : 06 12 34 56 78" for i in range(n)],
        "code_rome": [f"{'KM'[i % 2]}{1000 + i % 25}" for i in range(n)],
        "metier_rome": "x", "entreprise": [f"E{i % 40}" for i in range(n)],
        "sous_source": [f"P{i % 5}" for i in range(n)]}).astype("string")
    e1, e2 = er.echantillon_pilote(df, n=12), er.echantillon_pilote(df, n=12)
    assert e1.equals(e2) and len(e1) == 12
    assert e1["titre"].is_unique and e1["code_rome"].is_unique and e1["entreprise"].is_unique
    assert e1["sous_source"].value_counts().max() <= 3
    assert not e1["titre"].str.contains("06 12").any()


# --- Référentiel complet --------------------------------------------------------------------------------------------
def test_apostrophes_doublees_comptees():
    s, n = rr.corriger_apostrophes(pd.Series(["l''analyse", "sans", pd.NA], dtype="string"))
    assert n == 1 and s.iloc[0] == "l'analyse"


def test_version_inattendue_refusee(tmp_path):
    (tmp_path / "version.txt").write_text("Numero de version : 61\n", encoding="utf-8")
    with pytest.raises(rr.ReferentielRomeInvalide):
        rr.charger(tmp_path)
