"""Tests des signalements (encodage, dates), de la complétude collectée / déduite
et du rapport d'exploration séparé entre démonstration et données réelles."""
import pandas as pd

import config
from common import diagnostic_encodage, lire_une_source, taux_de_completude
from conftest import load_step

nettoyage = load_step("02_nettoyage.py")


# --- Encodage ------------------------------------------------------------------

def test_octet_illisible_compte_et_distingue_d_un_caractere_deja_present(tmp_path):
    """Ligne 2 : « é » écrit en Latin-1 (1 octet illisible en UTF-8) = vraie corruption à la lecture.
    Ligne 3 : « é » correct et un « � » déjà écrit dans le fichier source = pas une corruption de lecture."""
    fichier = tmp_path / "siteA__2026-11-25.csv"
    fichier.write_bytes(b"titre;ville\nCaf\xe9 cuisine;Paris\nTh\xc3\xa9 vert;L\xef\xbf\xbdon\n")
    diag = diagnostic_encodage(fichier)
    assert diag["remplacements"] == 1
    assert diag["lignes"] == [2]
    assert diag["deja_dans_la_source"] == 1


def test_fichier_utf8_avec_accents_aucun_signalement(tmp_path):
    """Des accents corrects ne sont jamais comptés, même si un terminal les affiche mal."""
    fichier = tmp_path / "siteA__2026-11-25.csv"
    fichier.write_text("titre;ville\nChef ou Cheffe cuisine;Créteil\n", encoding="utf-8-sig")
    assert diagnostic_encodage(fichier) == {"remplacements": 0, "lignes": [], "deja_dans_la_source": 0}


def test_lecture_signale_l_octet_illisible_dans_le_terminal(tmp_path, capsys):
    fichier = tmp_path / "siteA__2026-11-25.csv"
    fichier.write_bytes(b"titre;ville\nCaf\xe9 cuisine;Paris\n")
    df = lire_une_source(fichier)
    sortie = capsys.readouterr().out
    assert "1 octet(s) illisible(s)" in sortie and "lignes du fichier : 2" in sortie
    assert "�" in df["titre"].iloc[0]                 # signalé, pas corrigé


# --- Dates -----------------------------------------------------------------------

def test_dates_absentes_et_dates_illisibles_distinguees():
    brut = pd.DataFrame({"source": ["s"] * 5, "titre": ["A"] * 5,
                         "date_publication": ["2026-11-02", "", None, "32/13/2026", "pas une date"]})
    absentes, illisibles = nettoyage.diagnostic_dates(brut)
    assert absentes.tolist() == [False, True, True, False, False]
    assert illisibles["date_publication"].tolist() == ["32/13/2026", "pas une date"]


def test_date_illisible_signalee_dans_le_terminal(tmp_path, monkeypatch, capsys):
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "siteA__2026-11-25.csv").write_text(
        "title;date\nData analyst;2026-11-02\nDéveloppeur;bientôt\nComptable;\n", encoding="utf-8")
    for nom, valeur in {"RAW_DIR": tmp_path / "raw", "PROCESSED_DIR": tmp_path,
                        "CLEAN_FILE": tmp_path / "offres_clean.parquet",
                        "CLEAN_CSV": tmp_path / "offres_clean.csv"}.items():
        monkeypatch.setattr(config, nom, valeur)
    nettoyage.main()
    sortie = capsys.readouterr().out
    assert "1 ligne(s) brute(s) sans date" in sortie
    assert "1 date(s) écrite(s) dans la source mais illisible(s)" in sortie and "« bientôt »" in sortie


# --- Complétude : collectée ou déduite --------------------------------------------

def test_completude_distingue_valeurs_collectees_et_deduites():
    df = pd.DataFrame({"source": ["region_idf", "region_idf", "siteA", "siteA"],
                       "titre": ["A", "B", "C", "D"],
                       "region": ["Île-de-France", "Île-de-France", "Bretagne", None]})
    region = taux_de_completude(df).set_index("champ").loc["region"]
    assert region["nb_offres_renseignees"] == 3
    assert region["nb_offres_deduites"] == 2 and region["nb_offres_collectees"] == 1
    assert region["taux_pct"] == 75.0 and region["taux_collecte_pct"] == 25.0
    assert region["origine"] == "collectée et déduite"
    assert "region_idf" in region["regle_deduction"] and "Île-de-France" in region["regle_deduction"]


def test_completude_champ_collecte_sans_regle():
    df = pd.DataFrame({"source": ["siteA"], "titre": ["A"]})
    titre = taux_de_completude(df).set_index("champ").loc["titre"]
    assert titre["origine"] == "collectée" and titre["nb_offres_deduites"] == 0 and titre["regle_deduction"] == ""


# --- Rapport d'exploration ----------------------------------------------------------

def _explorer(monkeypatch, raw_dir, processed_dir):
    monkeypatch.setattr(config, "RAW_DIR", raw_dir)
    monkeypatch.setattr(config, "PROCESSED_DIR", processed_dir)
    load_step("01_exploration.py").main()
    return (processed_dir / "exploration.md").read_text(encoding="utf-8")


def test_rapport_ecrit_dans_le_dossier_des_donnees_traitees(tmp_path, monkeypatch):
    """La démonstration et les données réelles ont chacune leur rapport : ils ne s'écrasent plus."""
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "siteA__2026-11-25.csv").write_text("title;city\nComptable;Lyon\n", encoding="utf-8")
    rapport_demo = _explorer(monkeypatch, config.SAMPLE_DIR, tmp_path / "sample")
    rapport_reel = _explorer(monkeypatch, tmp_path / "raw", tmp_path / "reel")
    assert (tmp_path / "sample" / "exploration.md").exists() and (tmp_path / "reel" / "exploration.md").exists()
    assert rapport_demo != rapport_reel
    assert "offres_sample" in (tmp_path / "sample" / "exploration.md").read_text(encoding="utf-8")


def _dossiers(monkeypatch, raw_dir, processed_dir):
    for nom, valeur in {"RAW_DIR": raw_dir, "PROCESSED_DIR": processed_dir,
                        "CLEAN_FILE": processed_dir / "offres_clean.parquet",
                        "CLEAN_CSV": processed_dir / "offres_clean.csv"}.items():
        monkeypatch.setattr(config, nom, valeur)


def test_indicateur_de_doublons_aligne_sur_les_regles_du_nettoyage(tmp_path, monkeypatch):
    """Le rapport de nettoyage affiche exactement ce que supprimer_doublons a retiré, règle par règle."""
    _dossiers(monkeypatch, config.SAMPLE_DIR, tmp_path)
    nettoyage.main()
    rapport = (tmp_path / "rapport_nettoyage.md").read_text(encoding="utf-8")
    supprimees = pd.read_csv(tmp_path / "doublons_supprimes.csv", dtype=str)
    compte = supprimees["regle_doublon"].value_counts()
    assert f"règle 1, même identifiant : {compte.get('meme_identifiant', 0)}" in rapport
    assert f"règle 2, même offre sur une autre source : {compte.get('meme_offre_autre_source', 0)}" in rapport
    assert "titre + entreprise + ville" not in rapport                  # l'ancien indicateur a disparu


def test_exploration_n_execute_pas_le_nettoyage(tmp_path, monkeypatch):
    """Le nettoyage ne tourne qu'une fois par lancement : l'exploration ne l'appelle jamais."""
    module = load_step("01_exploration.py")

    def interdit(*args, **kwargs):
        raise AssertionError("l'exploration a appelé nettoyer()")

    monkeypatch.setattr(module.nettoyage, "nettoyer", interdit)
    monkeypatch.setattr(module.nettoyage, "supprimer_doublons", interdit)
    _dossiers(monkeypatch, config.SAMPLE_DIR, tmp_path)
    module.main()
    rapport = (tmp_path / "exploration.md").read_text(encoding="utf-8")
    assert "rapport_nettoyage.md" in rapport


def test_csv_lu_une_seule_fois_sur_le_disque(tmp_path, monkeypatch):
    """Le diagnostic d'encodage et pandas partagent la même lecture : pandas reçoit les octets
    déjà en mémoire (io.BytesIO), jamais le chemin du fichier, qu'il relirait sur le disque."""
    import io
    from pathlib import Path

    import common
    fichier = tmp_path / "siteA__2026-11-26.csv"
    fichier.write_text("title;city\nComptable;Lyon\n", encoding="utf-8")
    lectures_octets, sources_pandas = [], []
    lire_octets, lire_csv = Path.read_bytes, common.lire_csv

    def compter_octets(self):
        lectures_octets.append(self.name)
        return lire_octets(self)

    def espionner_pandas(source):
        sources_pandas.append(type(source))
        return lire_csv(source)

    monkeypatch.setattr(Path, "read_bytes", compter_octets)
    monkeypatch.setattr(common, "lire_csv", espionner_pandas)
    df = lire_une_source(fichier)
    assert lectures_octets == ["siteA__2026-11-26.csv"]               # une seule lecture du disque
    assert sources_pandas == [io.BytesIO]                              # pandas lit la mémoire, pas le disque
    assert df["titre"].tolist() == ["Comptable"]


def test_dates_qualifiees_par_rapport_a_la_collecte_sans_modifier_la_date():
    df = pd.DataFrame({
        "source": ["csp", "csp", "csp", "idf", "x"],
        "source_fichier": ["csp__2026-11-22.csv"] * 3 + ["idf__2026-11-24.csv", None],
        "date_publication": pd.to_datetime(["2026-10-31", "2026-11-21 23:59", None, "2026-12-11", "2026-01-01"], format="mixed"),
    })
    df["mois"] = df["date_publication"].dt.to_period("M").astype("string")
    q = nettoyage.qualifier_dates(df)
    assert list(q["date_reference_collecte"].astype("string").fillna("—")) == \
        ["2026-11-22", "2026-11-22", "2026-11-22", "2026-11-24", "—"]
    assert list(q["qualite_date_publication"]) == [
        "renseignée", "renseignée", "absente", "postérieure à la collecte", "renseignée, collecte non datée"]
    assert list(q["periode_incomplete"].astype("string").fillna("—")) == ["False", "True", "—", "True", "—"]
    assert q["date_publication"].equals(df["date_publication"])        # la date de la source est conservée
