"""Contrats de filtrage et navigation Streamlit sur un export de test."""
import pandas as pd
from streamlit.testing.v1 import AppTest

import config
from dashboard import requetes as r


def donnees():
    return pd.DataFrame([
        {"id_offre": f"csp:{i:03}", "titre": f"Formation [SQL] {i}", "source": "choisir_service_public",
         "metier": "Formation", "region": "Île-de-France", "contrat": "CDI" if i % 2 else "CDD",
         "date_publication": pd.Timestamp("2026-11-01"), "offre_active_au_fichier": False,
         "description": "SQL", "competences": ["SQL"], "salaire_moyen": 30_000 + i}
        for i in range(55)
    ] + [{"id_offre": "region:1", "titre": "Formation", "source": "region_idf", "competences": []}])


def test_filtres_litteraux_et_combines():
    filtre = r.filtre_mongo({"source": ["choisir_service_public"], "offre_active_au_fichier": [False, None],
                            "$where": ["ignore"]}, " [SQL] ")
    assert filtre == {"source": {"$in": ["choisir_service_public"]},
                      "offre_active_au_fichier": {"$in": [False]},
                      "titre": {"$regex": r"\[SQL\]", "$options": "i"}}
    assert len(r.filtrer_fichier(donnees(), filtre)) == 55
    assert len(r.filtrer_fichier(donnees(), r.filtre_mongo({"competences": ["SQL"]}, ""))) == 55
    assert r.filtrer_fichier(donnees(), r.filtre_mongo({}, ".*")).empty


def test_pages_et_couverture_sur_les_memes_offres():
    vue = donnees().sample(frac=1, random_state=1)
    pages = [r.page_fichier(vue, n) for n in (1, 2, 3)]
    assert [len(p) for p in pages] == [50, 6, 0]
    assert [offre["titre"] for p in pages for offre in p] == [
        f"Formation [SQL] {i}" for i in range(55)] + ["Formation"]
    stats = r.indicateurs_fichier(vue)
    assert stats["metiers"] == [{"n": 1}]
    assert stats["salaire_median"] == 30_027
    assert stats["competences"] == [{"_id": "SQL", "n": 55}]
    assert {s["_id"]: (s["metier"], s["total"]) for s in stats["sources"]} == {
        "choisir_service_public": (55, 55), "region_idf": (0, 1)}
    region = r.completude(stats["sources"]).set_index("Champ").loc["Région"]
    assert region["dont collectées"] == 0 and region["dont déduites"] == 55
    assert r.indicateurs_fichier(vue.iloc[:0])["sources"] == []


def test_interface_repli_pagination_reinitialisation_et_resultats_vides(tmp_path, monkeypatch):
    fichier = tmp_path / "offres.parquet"
    donnees().to_parquet(fichier, index=False)
    monkeypatch.setattr(config, "CLEAN_FILE", fichier)
    monkeypatch.setattr(config, "CLEAN_CSV", tmp_path / "offres.csv")
    monkeypatch.setattr(config, "MONGO_URI", "mongodb://127.0.0.1:1")
    app = AppTest.from_file(str(config.ROOT / "dashboard" / "app.py"), default_timeout=20).run()

    def bouton(label):
        return next(button for button in app.button if button.label == label)

    assert not app.exception
    assert any("MongoDB inaccessible" in w.value for w in app.warning)
    assert app.metric[0].value == "56"
    bouton("Suivante").click().run()
    assert any("Page 2 sur 2" in c.value for c in app.caption)
    assert bouton("Suivante").disabled
    app.multiselect(key="filtre_metier").set_value(["Formation"]).run()
    assert app.metric[0].value == "55"
    assert any("Page 1 sur 2" in c.value for c in app.caption)
    app.text_input(key="filtre_recherche_titre").set_value("aucun résultat attendu dans ce test").run()
    assert app.metric[0].value == "0"
    assert app.metric[1].value == "—"
    assert any("Aucune offre" in i.value for i in app.info)
    bouton("Réinitialiser les filtres").click().run()
    assert app.metric[0].value == "56"
    assert app.text_input(key="filtre_recherche_titre").value == ""
    assert not app.exception
