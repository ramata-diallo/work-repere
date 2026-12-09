"""Tests de la source La Bonne Alternance : lecture en flux, classement, adaptation, ROME, complétude.

Toutes les valeurs sont des données synthétiques de test au format de l'export réel (aucun appel d'API).
"""
import json

import pandas as pd
import pytest

import config
import la_bonne_alternance as lba
from common import exports_disponibles, metiers_rome, read_raw, taux_de_completude
from conftest import load_step

nettoyage = load_step("02_nettoyage.py")
kpi_mod = load_step("04_kpi.py")
REFERENCE = "2026-11-26T02:01:16.000Z"


def objet(ident="a1", label="Direct Emploi", types=("Apprentissage",), titre="Alternant cuisinier (H/F)",
          entreprise="Entreprise Fictive", adresse="60610 Lacroix-Saint-Ouen", description="<p>Cuisine &amp; service</p>",
          creation="2026-11-02T10:00:00.000Z", expiration="2027-01-02T00:00:00.000Z", statut="Active",
          romes=("G1602",), url="https://exemple.fr/offre/1?utm_source=lba", diplome=None, remote=None):
    return {
        "identifier": {"id": ident, "partner_label": label, "partner_job_id": "P" + ident},
        "workplace": {"name": entreprise, "location": {"address": adresse}},
        "apply": {"url": url, "phone": None, "recipient_id": None},
        "contract": {"type": list(types), "remote": remote},
        "offer": {"title": titre, "rome_codes": list(romes), "description": description,
                  "target_diploma": diplome, "status": statut,
                  "publication": {"creation": creation, "expiration": expiration}},
    }


def recruteur(ident="r1"):
    o = objet(ident=ident, label="recruteurs_lba", types=(), expiration=None, romes=("G1602", "G1603"))
    return o


def ecrire(tmp_path, objets, nom="export.json", indent=2):
    chemin = tmp_path / nom
    chemin.write_text(json.dumps(objets, ensure_ascii=False, indent=indent), encoding="utf-8")
    return chemin


# --- Lecture en flux --------------------------------------------------------------------------------

def test_lecture_en_flux_identique_a_une_lecture_complete_meme_avec_de_petits_blocs(tmp_path):
    objets = [objet(ident=str(i), description="é" * (i * 37)) for i in range(30)]
    chemin = ecrire(tmp_path, objets)
    assert list(lba.objets_json(chemin, bloc=64)) == objets


@pytest.mark.parametrize("contenu", ['{"a": 1}', '[{"a": 1}, {"b": ', '[{"a": 1}] x'])
def test_lecture_refuse_un_json_invalide(tmp_path, contenu):
    chemin = tmp_path / "x.json"
    chemin.write_text(contenu, encoding="utf-8")
    with pytest.raises(ValueError):
        list(lba.objets_json(chemin, bloc=4))


# --- Classement offres / recruteurs / ambigus ---------------------------------------------------------

def test_classement_offre_recruteur_et_objets_ambigus_traces(tmp_path):
    sans_label = objet(ident="x1", label=None)
    recruteur_contradictoire = objet(ident="x2", label="recruteurs_lba")
    offre_sans_contrat = objet(ident="x3", types=())
    chemin = ecrire(tmp_path, [objet(), recruteur(), sans_label, recruteur_contradictoire, offre_sans_contrat])
    offres, ambigus, compteurs = lba.lire_export(chemin, REFERENCE)
    assert offres["id_source"].tolist() == ["a1"]
    assert (compteurs["offre"], compteurs["recruteur"], compteurs["ambigu"]) == (1, 1, 3)
    assert set(ambigus["id_source"]) == {"x1", "x2", "x3"}
    assert ambigus["motif"].notna().all()


# --- Adaptation des champs ----------------------------------------------------------------------------

def test_champs_collectes_deduits_et_contrat_detaille(tmp_path):
    chemin = ecrire(tmp_path, [objet(types=("Professionnalisation", "Apprentissage"),
                                     diplome={"european": "3", "label": "CAP, BEP (Infrabac)"}, remote="onsite")])
    offres, _, _ = lba.lire_export(chemin, REFERENCE)
    o = offres.iloc[0]
    assert (o["contrat"], o["contrat_detail"]) == ("Alternance", "Apprentissage + Professionnalisation")
    assert (o["sous_source"], o["id_partenaire"], o["statut_offre"]) == ("Direct Emploi", "Pa1", "Active")
    assert (o["code_postal"], o["ville"], o["departement"]) == ("60610", "Lacroix-Saint-Ouen", "60")
    assert (o["niveau_diplome"], o["teletravail"], o["code_rome"]) == ("CAP, BEP (Infrabac)", "onsite", "G1602")
    assert o["description"] == "Cuisine & service"


def test_entreprise_absente_reste_indisponible(tmp_path):
    offres, _, _ = lba.lire_export(ecrire(tmp_path, [objet(entreprise=None)]), REFERENCE)
    assert pd.isna(offres.loc[0, "entreprise"])


def test_entites_html_decodees_dans_titre_et_entreprise_sans_toucher_l_identifiant(tmp_path):
    objets = [objet(ident="e1", titre="Commis de cuisine &amp; plonge", entreprise="Dupont &amp; Fils"),
              objet(ident="e2", titre="Vendeur &lt;H/F&gt; &#233;quipe", entreprise="A &amp;amp; B"),
              objet(ident="e3", titre="Sans entité", entreprise="R&D")]
    offres, _, compteurs = lba.lire_export(ecrire(tmp_path, objets), REFERENCE)
    o = offres.set_index("id_source")
    assert o.loc["e1", "titre"] == "Commis de cuisine & plonge"
    assert o.loc["e1", "entreprise"] == "Dupont & Fils"
    assert o.loc["e2", "titre"] == "Vendeur <H/F> équipe"
    assert o.loc["e2", "entreprise"] == "A &amp; B"          # un seul décodage : le double encodage reste visible
    assert (o.loc["e3", "titre"], o.loc["e3", "entreprise"]) == ("Sans entité", "R&D")
    assert list(offres["id_source"]) == ["e1", "e2", "e3"]   # identifiants source inchangés
    assert compteurs["titres : entités HTML décodées"] == 2
    assert compteurs["entreprises : entités HTML décodées"] == 2


@pytest.mark.parametrize("adresse, attendu", [
    ("60610 Lacroix-Saint-Ouen", ("60610", "Lacroix-Saint-Ouen", "60")),
    ("235 rue Denis Papin 38090 Villefontaine", ("38090", "Villefontaine", "38")),
    ("97411 Saint-Paul", ("97411", "Saint-Paul", "974")),
    ("20000 Ajaccio", ("20000", "Ajaccio", None)),
    ("Paris", (None, None, None)),
    (None, (None, None, None)),
])
def test_adresse_code_postal_ville_departement(adresse, attendu):
    assert lba.lire_adresse(adresse)[:3] == attendu


def test_region_bmo_et_corse_deduite_seulement_si_2a_et_2b_menent_a_la_meme_region(tmp_path):
    chemin = ecrire(tmp_path, [objet(ident="a"), objet(ident="b", adresse="20000 Ajaccio"),
                               objet(ident="c", adresse="97500 Saint-Pierre")])
    bmo = pd.Series({"60": "Hauts-de-France", "2A": "Corse", "2B": "Corse"})
    offres, _, _ = lba.lire_export(chemin, REFERENCE, correspondance_bmo=bmo)
    assert offres["region"].tolist()[:2] == ["Hauts-de-France", "Corse"]
    assert pd.isna(offres.loc[1, "departement"]) and pd.isna(offres.loc[2, "region"])
    bmo_contradictoire = pd.Series({"60": "Hauts-de-France", "2A": "Corse", "2B": "Autre"})
    offres, _, _ = lba.lire_export(chemin, REFERENCE, correspondance_bmo=bmo_contradictoire)
    assert pd.isna(offres.loc[1, "region"])


@pytest.mark.parametrize("statut, creation, expiration, attendu", [
    ("Active", "2026-11-02T10:00:00Z", "2027-01-02T00:00:00Z", True),
    ("Active", "2026-11-02T10:00:00Z", "2026-11-20T00:00:00Z", False),     # expirée à la date du fichier
    ("Filled", "2026-11-02T10:00:00Z", "2027-01-02T00:00:00Z", False),
    ("Active", None, "2027-01-02T00:00:00Z", None),                         # création absente
    ("Active", "pas une date", "2027-01-02T00:00:00Z", None),               # illisible
    ("Active", "2027-02-01T00:00:00Z", "2027-01-02T00:00:00Z", None),       # incohérente
    (None, "2026-11-02T10:00:00Z", "2027-01-02T00:00:00Z", None),
])
def test_statut_a_la_date_du_fichier(statut, creation, expiration, attendu):
    reference = pd.Timestamp(REFERENCE)
    assert lba.statut_a_la_date(statut, creation, expiration, reference) is attendu


def test_coordonnees_masquees_et_comptees_sans_etre_reproduites(tmp_path):
    texte = "<p>Contact : jean.dupont@example.com ou 06 12 34 56 78.</p><p>Référence 2026-11.</p>"
    offres, _, compteurs = lba.lire_export(ecrire(tmp_path, [objet(description=texte)]), REFERENCE)
    description = offres.loc[0, "description"]
    assert "jean.dupont" not in description and "06 12 34 56 78" not in description
    assert lba.MASQUE_COURRIEL in description and lba.MASQUE_TELEPHONE in description
    assert "Référence 2026-11" in description                        # un nombre ordinaire n'est pas masqué
    assert offres.loc[0, "nb_coordonnees_masquees"] == 2
    assert compteurs["offres avec coordonnées masquées"] == 1


@pytest.mark.parametrize("url, conservee, motif, suivi", [
    ("https://exemple.fr/o/1?utm_source=x", True, None, True),
    ("https://exemple.fr/o/1?xtor=#at_medium=affiliate", True, None, True),
    ("https://exemple.fr/o/1", True, None, False),
    ("exemple.fr/o/1", False, "format de lien invalide", False),
    ("https://exemple.fr/o?mail=jean@example.com", False, "coordonnées personnelles dans le lien", False),
    ("https://exemple.fr/o?tel=0612345678", False, "coordonnées personnelles dans le lien", False),
    ("https://exemple.fr/offre/6a0612345678bc", True, None, False),        # identifiant technique, pas un numéro
    ("https://exemple.fr/o/1 2", False, "format de lien invalide", False),
    (None, False, "lien absent", False),
])
def test_controle_des_liens_sans_requete(url, conservee, motif, suivi):
    garde, raison, a_suivi = lba.controler_url(url)
    assert (garde is not None, raison, a_suivi) == (conservee, motif, suivi)


def test_annonces_similaires_conservees_et_qualifiees(tmp_path):
    objets = [
        objet(ident="1", description="Texte A"), objet(ident="2", description="Texte A"),            # identiques
        objet(ident="3", titre="Autre", description="X"), objet(ident="4", titre="Autre", description="Y"),
        objet(ident="5", titre="Mixte", label="Hellowork", description="Z"),
        objet(ident="6", titre="Mixte", description="Z"),                                            # 2 partenaires
        objet(ident="7", titre="Vide", description=None), objet(ident="8", titre="Vide", description="W"),
        objet(ident="9", titre="Sans entreprise", entreprise=None),
        objet(ident="10", titre="Sans entreprise", entreprise=None),                                 # pas de clé
    ]
    offres, _, _ = lba.lire_export(ecrire(tmp_path, objets), REFERENCE)
    assert len(offres) == 10                                       # aucune annonce supprimée
    par_id = offres.set_index("id_source")
    assert par_id.loc["1", "groupe_similaire"] == par_id.loc["2", "groupe_similaire"]
    assert par_id.loc["1", "similarite_description"] == "identiques"
    assert par_id.loc["3", "similarite_description"] == "différentes"
    assert par_id.loc["7", "similarite_description"] == "indisponibles"
    assert par_id.loc["5", "similarite_partenaires"] == "plusieurs partenaires"
    assert par_id.loc["1", "similarite_partenaires"] == "même sous-source"
    assert par_id.loc[["9", "10"], "groupe_similaire"].isna().all()


# --- Référentiel ROME ---------------------------------------------------------------------------------

def ecrire_rome(tmp_path, lignes_fiches, annonce=(1, 1, 2, 3)):
    definition = pd.DataFrame({0: ["Arborescence principale du ROME : ",
                                   f" Classification du ROME en {annonce[0]} grands domaines, {annonce[1]} domaines "
                                   f"professionnels, {annonce[2]} fiches ROME avec leurs {annonce[3]} appellations de métiers "]})
    arbo = pd.DataFrame([[" ", " ", " ", " ", "Code OGR"], ["G", " ", " ", "Hôtellerie", " "],
                         ["G", "16", " ", "Restauration", " "], *lignes_fiches])
    chemin = tmp_path / "rome.xlsx"
    with pd.ExcelWriter(chemin) as w:
        definition.to_excel(w, sheet_name="Définition", header=False, index=False)
        arbo.to_excel(w, sheet_name="Arbo Principale 19-10-2026", header=False, index=False)
    return chemin


FICHES = [["G", "16", "02", "Personnel de cuisine", "1"], ["G", "16", "02", "Cuisinier / Cuisinière", "2"],
          ["G", "16", "02", "Personnel de cuisine", "3"], ["G", "16", "03", "Personnel polyvalent", "4"],
          ["G", "16", "03", "Équipier / Équipière polyvalent", "5"]]


def test_referentiel_rome_premiere_ligne_de_chaque_code_et_effectifs_controles(tmp_path):
    fiches = metiers_rome(ecrire_rome(tmp_path, FICHES))
    assert fiches.to_dict() == {"G1602": "Personnel de cuisine", "G1603": "Personnel polyvalent"}


def test_referentiel_rome_refuse_si_effectifs_differents_de_la_definition(tmp_path):
    with pytest.raises(ValueError):
        metiers_rome(ecrire_rome(tmp_path, FICHES, annonce=(1, 1, 3, 2)))


def test_enrichissement_rome_exact_absent_ou_multiple(tmp_path):
    objets = [objet(ident="1"), objet(ident="2", romes=("Z9999",)), objet(ident="3", romes=("G1602", "G1603")),
              objet(ident="4", romes=())]
    referentiel = pd.Series({"G1602": "Personnel de cuisine"})
    offres, _, _ = lba.lire_export(ecrire(tmp_path, objets), REFERENCE, referentiel_rome=referentiel)
    assert offres["metier_rome"].tolist()[0] == "Personnel de cuisine"
    assert offres["metier_rome"].iloc[1:].isna().all()
    assert offres.loc[2, "code_rome"] == "G1602 ; G1603"


# --- Découverte du sous-dossier et intégrité ----------------------------------------------------------

def preparer_export(raw, date, objets, statut="terminé", alterer=False):
    dossier = raw / "la_bonne_alternance" / date
    dossier.mkdir(parents=True)
    fichier = ecrire(dossier, objets, nom="export_offres.json")
    from common import empreinte_sha256
    sha = empreinte_sha256(fichier)
    if alterer:
        fichier.write_text(fichier.read_text(encoding="utf-8") + " ", encoding="utf-8")
    (dossier / "manifeste_collecte.json").write_text(json.dumps(
        {"statut": statut, "fichier": "export_offres.json", "sha256": sha, "lastUpdate": REFERENCE}), encoding="utf-8")


def test_dernier_export_termine_choisi_et_autres_sources_inchangees(tmp_path):
    preparer_export(tmp_path, "2026-11-20", [objet(ident="ancien")])
    preparer_export(tmp_path, "2026-11-27", [objet(ident="recent")])
    preparer_export(tmp_path, "2026-11-28", [objet(ident="incomplet")], statut="arrêt : seuil")
    trouves = exports_disponibles(tmp_path)
    assert [(s, f.parent.name) for s, f, _ in trouves] == [("la_bonne_alternance", "2026-11-27")]


def test_export_altere_arrete_le_pipeline(tmp_path):
    preparer_export(tmp_path, "2026-11-27", [objet()], alterer=True)
    with pytest.raises(ValueError, match="empreinte"):
        exports_disponibles(tmp_path)


def test_read_raw_lit_les_fichiers_plats_et_l_export(tmp_path, monkeypatch):
    (tmp_path / "offres_sample.csv").write_text(
        (config.SAMPLE_DIR / "offres_sample.csv").read_text(encoding="utf-8"), encoding="utf-8")
    preparer_export(tmp_path, "2026-11-27", [objet(), recruteur()])
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "sortie")
    monkeypatch.setattr(config, "BMO_FILE", tmp_path / "absent.xlsx")
    monkeypatch.setattr(config, "ROME_FILE", tmp_path / "absent.xlsx")
    brut = read_raw()
    assert brut["source"].value_counts().to_dict() == {"offres_sample": 40, "la_bonne_alternance": 1}
    assert (tmp_path / "sortie" / "lecture_la_bonne_alternance.json").is_file()


# --- Nettoyage, complétude et KPI ---------------------------------------------------------------------

def offres_nettoyees(tmp_path, objets):
    offres, _, _ = lba.lire_export(ecrire(tmp_path, objets), REFERENCE,
                                   referentiel_rome=pd.Series({"G1602": "Personnel de cuisine"}))
    offres["source"] = "la_bonne_alternance"
    return nettoyage.nettoyer(offres)


def test_nettoyage_dates_iso_identifiant_et_competences_apres_masquage(tmp_path):
    df = offres_nettoyees(tmp_path, [objet(description="Autonomie, contact : a.b@example.com")])
    assert df.loc[0, "id_offre"] == "la_bonne_alternance:a1"
    assert df.loc[0, "date_fin_publication"] == pd.Timestamp("2027-01-02")
    assert df.loc[0, "date_publication"] == pd.Timestamp("2026-11-02 10:00:00")
    assert df.loc[0, "contrat"] == "Alternance"
    assert "Autonomie" in df.loc[0, "competences"]


def test_completude_sans_objet_exclu_du_denominateur_et_historique_inchange():
    df = pd.DataFrame({"source": ["choisir_service_public", "la_bonne_alternance", "la_bonne_alternance"],
                       "versant": ["Etat", None, None], "sous_source": [None, "Direct Emploi", None],
                       "titre": ["a", "b", "c"]})
    table = taux_de_completude(df).set_index("champ")
    assert table.loc["versant", ["nb_offres_applicables", "nb_offres_renseignees", "taux_pct"]].tolist() == [1, 1, 100.0]
    assert table.loc["sous_source", ["nb_offres_applicables", "nb_offres_indisponibles", "taux_pct"]].tolist() == [2, 1, 50.0]
    assert table.loc["titre", ["nb_offres_applicables", "taux_pct"]].tolist() == [3, 100.0]
    sans_lba = taux_de_completude(df.iloc[:1]).set_index("champ")
    assert (sans_lba["nb_offres_applicables"].drop("sous_source") == sans_lba["nb_offres_total"].drop("sous_source")).all()


def test_kpi_metier_source_et_metier_rome_jamais_melanges():
    df = pd.DataFrame({"source": ["choisir_service_public", "la_bonne_alternance"],
                       "metier": ["Cuisinière / Cuisinier", None], "metier_rome": [None, "Personnel de cuisine"]})
    kpi = kpi_mod.calculer_kpi(df)
    assert kpi["offres_par_metier"]["metier"].tolist() == ["Cuisinière / Cuisinier"]
    assert kpi["offres_par_metier_rome"]["metier_rome"].tolist() == ["Personnel de cuisine"]
    couverture = kpi["couverture_metier_rome_par_source"].set_index("source")["nb_offres_renseignees"].to_dict()
    assert couverture == {"choisir_service_public": 0, "la_bonne_alternance": 1}
