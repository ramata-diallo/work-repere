"""Moteur de matching : cas limites, sur des offres et profils synthétiques de test (aucune base de données)."""
from datetime import datetime

import pytest

import matching as m
from matching import Profil, ProfilInvalide


def offre(i="o1", titre="Développeur Python", competences=("Python", "SQL"), departement="75", region="Île-de-France",
          contrat="CDI", actif=True, date=datetime(2026, 11, 1), **autres):
    return {"id_offre": i, "titre": titre, "competences": list(competences), "departement": departement, "region": region,
            "contrat": contrat, "offre_active_au_fichier": actif, "date_publication": date, **autres}


PROFIL = Profil(metier="développeur python", competences=("Python", "SQL"), departement="75", region="Île-de-France",
                contrat="CDI")


def test_correspondance_parfaite():
    r = m.evaluer(PROFIL, offre())
    assert (r.compatibilite, r.couverture, r.score_ajuste) == (100.0, 100.0, 100.0)
    assert r.competences_communes == ["Python", "SQL"] and r.competences_manquantes == []


def test_incompatibilite_totale():
    r = m.evaluer(PROFIL, offre(titre="Infirmier", competences=("Anglais",), departement="13",
                                region="Provence-Alpes-Côte d'Azur", contrat="CDD"))
    assert r.compatibilite == 0.0 and r.couverture == 100.0
    assert r.competences_manquantes == ["Anglais"]


def test_calcul_detaille_verifiable_a_la_main():
    # métier 1/2 mot, compétences 1/2, même région autre département (0,6), contrat identique
    r = m.evaluer(PROFIL, offre(titre="Développeur Java", competences=("Python", "Git"), departement="92"))
    attendu = (0.35 * 0.5 + 0.35 * 0.5 + 0.20 * 0.6 + 0.10 * 1) / 1.0
    assert r.details == {"metier": 50.0, "competences": 50.0, "localisation": 60.0, "contrat": 100.0}
    assert r.compatibilite == round(100 * attendu, 1) == 57.0


def test_profil_incomplet_ne_compte_que_ses_criteres():
    r = m.evaluer(Profil(competences=("Python",)), offre(competences=("Python", "SQL")))
    assert r.details == {"competences": 50.0} and r.couverture == 100.0


def test_offre_incomplete_ni_penalite_ni_bonus_mais_couverture_reduite():
    complete = m.evaluer(PROFIL, offre(contrat="CDD"))
    sans_contrat = m.evaluer(PROFIL, offre(contrat=None))
    assert sans_contrat.criteres_non_evaluables == ["contrat"]
    assert sans_contrat.compatibilite == 100.0 and sans_contrat.couverture == 90.0
    assert complete.compatibilite == 90.0      # contrat différent : pénalité réelle
    assert sans_contrat.score_ajuste == round(100 * 1.0 * (0.5 + 0.5 * 0.9), 1)


def test_offre_sans_competence_et_sans_localisation():
    r = m.evaluer(PROFIL, offre(competences=(), departement=None, region=None))
    assert set(r.criteres_non_evaluables) == {"competences", "localisation"}
    assert r.couverture == 45.0 and r.competences_communes == []


def test_offre_expiree_jamais_recommandee_et_statut_inconnu_signale():
    assert m.evaluer(PROFIL, offre(actif=False)) is None
    inconnu = m.evaluer(PROFIL, offre(actif=None))
    assert inconnu.statut == "statut inconnu"
    assert m.evaluer(Profil(metier="python", actives_seulement=True), offre(actif=None)) is None


def test_aucun_resultat():
    assert m.classer(PROFIL, [offre(actif=False), offre("o2", actif=False)]) == []
    assert m.classer(PROFIL, []) == []


def test_offre_sans_aucun_critere_evaluable_non_recommandee():
    profil = Profil(competences=("Python",))
    assert m.classer(profil, [offre(competences=())]) == []


def test_egalites_departagees_de_facon_deterministe():
    offres = [offre("b", date=datetime(2026, 10, 1)), offre("c", date=datetime(2026, 11, 2)), offre("a", date=datetime(2026, 10, 1))]
    ordre = [r.id_offre for r in m.classer(PROFIL, offres)]
    assert ordre == ["c", "a", "b"]                         # plus récente, puis identifiant
    assert [r.id_offre for r in m.classer(PROFIL, list(reversed(offres)))] == ordre   # stable quel que soit l'ordre d'entrée


def test_score_eleve_sur_peu_de_criteres_ne_domine_pas_toujours():
    peu = offre("peu", competences=(), departement=None, region=None, contrat=None)       # métier seul : 100 % sur 35 %
    documentee = offre("doc", titre="Développeur Python", competences=("Python", "Docker"))   # 82,5 % sur 100 %
    ordre = [r.id_offre for r in m.classer(PROFIL, [peu, documentee])]
    assert ordre == ["doc", "peu"]


def test_competences_dupliquees_et_inconnues():
    assert Profil(competences=("Python", "Python", "SQL")).competences == ("Python", "SQL")
    with pytest.raises(ProfilInvalide):
        Profil(competences=("Licorne",))


@pytest.mark.parametrize("kwargs", [
    {},                                                    # aucun critère
    {"metier": "de la"},                                   # seulement des mots vides
    {"metier": "x", "contrat_obligatoire": True},          # contrat obligatoire sans contrat
    {"metier": "x", "region_obligatoire": True},           # région obligatoire sans région
    {"metier": "x", "contrat": "Indépendant"},             # valeur hors liste
])
def test_profils_vides_ou_contradictoires_refuses(kwargs):
    with pytest.raises(ProfilInvalide):
        Profil(**kwargs)


def test_filtres_eliminatoires_seulement_si_demandes():
    preference = m.evaluer(Profil(metier="python", contrat="CDI"), offre(contrat="CDD"))
    assert preference is not None and preference.details["contrat"] == 0.0
    assert m.evaluer(Profil(metier="python", contrat="CDI", contrat_obligatoire=True), offre(contrat="CDD")) is None
    assert m.evaluer(Profil(metier="python", region="Bretagne", region_obligatoire=True), offre()) is None


def test_competences_observees_seules_comparees_pas_le_referentiel_rome():
    # l'offre a un code ROME mais aucune compétence détectée : rien n'est déduit du référentiel
    r = m.evaluer(Profil(competences=("Python",)), offre(competences=(), code_rome="M1805"))
    assert r is not None and r.criteres_non_evaluables == ["competences"]
    assert m.classer(Profil(competences=("Python",)), [offre(competences=(), code_rome="M1805")]) == []


def test_metier_insensible_aux_accents_et_a_la_casse():
    r = m.evaluer(Profil(metier="Developpeur"), offre(titre="DÉVELOPPEUR (H/F)"))
    assert r.details["metier"] == 100.0


def test_preselection_echappe_le_texte_et_n_accepte_aucun_operateur():
    f = m.filtre_preselection(Profil(metier="c++ $where .*"))
    motifs = [c["titre"]["$regex"] for c in f["$or"] if "titre" in c]
    assert motifs == ["(?:^|[^a-z0-9à-öø-ÿ])wh[eéèêë]r[eéèêë]"]       # lettres seules (symboles et « $ » retirés), accents tolérés                    # seuls des mots [a-z0-9] sont cherchés ; symboles et « $ » retirés
    assert f["offre_active_au_fichier"] == {"$ne": False}
    assert set(f) <= {"offre_active_au_fichier", "$or", "contrat", "region"}


def test_explication_lisible():
    texte = m.explication(m.evaluer(PROFIL, offre(contrat=None)))
    assert "Compatibilité 100/100" in texte and "contrat" in texte and "Statut : active" in texte


def test_motif_de_preselection_insensible_aux_accents():
    import re as _re
    motif = m.motif_sans_accent("developpeur")
    assert _re.search(motif, "Développeur Python", _re.I) and _re.search(motif, "DEVELOPPEUR", _re.I)
