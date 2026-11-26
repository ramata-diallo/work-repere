"""Tests des signalements (encodage, dates), de la complétude collectée / déduite
et du rapport d'exploration séparé entre démonstration et données réelles."""
import pandas as pd

import config
from common import diagnostic_encodage, lire_une_source, read_raw, taux_de_completude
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


def test_indicateur_de_doublons_aligne_sur_les_regles_du_nettoyage(tmp_path, monkeypatch):
    """Le rapport affiche exactement ce que supprimer_doublons retire, règle par règle."""
    rapport = _explorer(monkeypatch, config.SAMPLE_DIR, tmp_path)
    _, supprimees = nettoyage.nettoyer(read_raw(), avec_rapport=True)
    compte = supprimees["regle_doublon"].value_counts()
    assert f"règle 1, même identifiant : {compte.get('meme_identifiant', 0)}" in rapport
    assert f"règle 2, même offre sur une autre source : {compte.get('meme_offre_autre_source', 0)}" in rapport
    assert "titre + entreprise + ville" not in rapport                  # l'ancien indicateur a disparu
