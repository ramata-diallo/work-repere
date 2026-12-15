"""Règles métier du modèle Power BI et contrôle de concordance (anomalies de l'audit du 08/12/2026).

Nature des contrôles : tests Python sur le TEXTE du modèle (TMDL, PBIR) et sur le script de concordance, avec des
données synthétiques de test. Ils n'exécutent pas le DAX : seule l'actualisation dans Power BI, puis l'export de la
table Controle comparé au Parquet et à MongoDB, mesure les valeurs réelles.

Chaque test ciblé échoue sur la version précédente (sauvegarde `projet_apres_ouverture_ramata_2026-12-08`), voir
`test_les_controles_detectent_l_ancienne_version`.
"""
import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "powerbi"))
from verifier_references import champs_pbir, expressions_calculees, lire_modele  # noqa: E402

PROJET = RACINE / "powerbi" / "projet"
ANCIEN = RACINE / "powerbi" / "sauvegardes" / "projet_apres_ouverture_ramata_2026-12-08"
COLONNE_STATUT = "Offres[offre_active_au_fichier]"


def charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


concordance = charger("controle_concordance_powerbi", RACINE / "notebooks" / "controle_concordance_powerbi.py")


def mesures(projet=PROJET):
    modele, _ = lire_modele(projet / "WORKREPERE.SemanticModel" / "definition")
    return modele["Offres"]["mesures"]


def source_controle(projet=PROJET):
    return dict(expressions_calculees(projet / "WORKREPERE.SemanticModel" / "definition"))["Controle.tmdl"]


# ── Sémantique DAX des comparaisons booléennes (TRUE / FALSE / BLANK) ─────────────────────────────────────────
def predicat_statut(expression):
    """Prédicat appliqué à la colonne de statut, évalué avec la sémantique DAX pour TRUE, FALSE et BLANK (None).
    `=` convertit BLANK en FALSE (BLANK = FALSE () est vrai) ; `==` est strict."""
    m = re.search(re.escape(COLONNE_STATUT) + r"\s*(==|=)\s*(TRUE|FALSE)\s*\(\s*\)", expression)
    if m:
        strict, cible = m.group(1) == "==", m.group(2) == "TRUE"
        return lambda v: (v is not None and v == cible) if strict else ((False if v is None else v) == cible)
    if re.search(r"NOT\s+ISBLANK\s*\(\s*" + re.escape(COLONNE_STATUT), expression):
        return lambda v: v is not None
    if re.search(r"ISBLANK\s*\(\s*" + re.escape(COLONNE_STATUT), expression):
        return lambda v: v is None
    raise AssertionError(f"prédicat de statut non reconnu : {expression}")


def categories_de_statut(m):
    hors = next(n for n in m if n.startswith("Offres ") and ("hors période" in n or "expirées" in n))
    return {"actives": m["Offres actives à la date de référence"], "hors": m[hors], "inconnues": m["Offres au statut inconnu"]}


def verifier_partition(m):
    """Chaque valeur possible du statut (TRUE, FALSE, BLANK) appartient à exactement une catégorie."""
    predicats = {k: predicat_statut(e) for k, e in categories_de_statut(m).items()}
    return {v: [k for k, p in predicats.items() if p(v)] for v in (True, False, None)}


def test_statuts_partition_exclusive_et_complete_selon_la_semantique_dax():
    assert verifier_partition(mesures()) == {True: ["actives"], False: ["hors"], None: ["inconnues"]}


def test_pas_de_comparaison_non_stricte_avec_false():
    """BLANK = FALSE () est vrai en DAX : toute comparaison à FALSE () doit être stricte (==)."""
    fautives = [n for n, e in mesures().items() if re.search(r"(?<![=!<>])=\s*FALSE\s*\(", e)]
    fautives += ["Controle"] if re.search(r"(?<![=!<>])=\s*FALSE\s*\(", source_controle()) else []
    assert fautives == []


def test_filtres_de_statut_conservent_les_selections():
    """KEEPFILTERS : sous le segment « Statut indisponible », la carte des actives reste vide au lieu de 45 413."""
    for nom, expression in categories_de_statut(mesures()).items():
        assert re.search(r"KEEPFILTERS\s*\(\s*FILTER\s*\(\s*ALL\s*\(\s*" + re.escape(COLONNE_STATUT), expression), nom


def test_terminologie_hors_periode():
    m = mesures()
    assert "Offres hors période à la date de référence" in m and not any("expirée" in n for n in m)
    textes = " ".join(v for f in (PROJET / "WORKREPERE.Report").rglob("visual.json")
                      for *_, v in champs_pbir(__import__("json").loads(f.read_text(encoding="utf-8"))))
    assert "xpirée" not in textes


# ── Numérateur et dénominateur des parts ──────────────────────────────────────────────────────────────────────
def parts(m):
    resultat = {}
    for nom, e in m.items():
        g = re.fullmatch(r"DIVIDE \( \[([^\]]+)\], CALCULATE \( \[([^\]]+)\], REMOVEFILTERS \( .* \) \) \)", e.strip())
        if nom.startswith("Part ") and g:
            resultat[nom] = (g.group(1), g.group(2))
    return resultat


def test_parts_numerateur_et_denominateur_sur_le_meme_perimetre():
    p = parts(mesures())
    assert {"Part de la région", "Part du contrat", "Part du métier ROME"} <= set(p)
    # Seule exception, de même périmètre : une offre citant une compétence a forcément une compétence détectée.
    meme_perimetre = {("Offres citant la compétence", "Offres avec compétence détectée")}
    fautives = {nom: (num, den) for nom, (num, den) in p.items() if num != den and (num, den) not in meme_perimetre}
    assert fautives == {}


def test_mesures_connues_excluent_les_vides_et_conservent_les_filtres():
    m = mesures()
    for nom, colonne in (("Offres à la région connue", "region"), ("Offres au contrat connu", "contrat"),
                         ("Offres au métier ROME connu", "code_rome"), ("Offres au statut connu", "offre_active_au_fichier")):
        assert re.search(rf"KEEPFILTERS \( FILTER \( ALL \( Offres\[{colonne}\] \), NOT ISBLANK \( Offres\[{colonne}\] \) \) \)",
                         m[nom]), nom


# ── Couverture de la table Controle ───────────────────────────────────────────────────────────────────────────
def mesures_des_visuels(projet=PROJET):
    import json
    noms = set()
    for f in (projet / "WORKREPERE.Report").rglob("visual.json"):
        noms |= {v for sorte, genre, _, v in champs_pbir(json.loads(f.read_text(encoding="utf-8")))
                 if sorte == "champ" and genre == "Measure"}
    return noms


def test_toutes_les_mesures_des_visuels_sont_controlees():
    source = source_controle()
    absentes = sorted(n for n in mesures_des_visuels() if f"[{n}]" not in source)
    assert absentes == []


def indicateurs_controle(projet=PROJET):
    return set(re.findall(r'"indicateur", "([a-z_]+)"', source_controle(projet)))


def donnees_synthetiques():
    """Données synthétiques de test couvrant les cas de l'audit : statut vide (Région IDF), offre hors période,
    région inconnue, ville en chaîne vide, date absente, date postérieure, mois incomplet."""
    lignes = [
        # source, statut, région, ville, qualité de la date, période incomplète, mois, compétences
        ("choisir_service_public", True, "Bretagne", "Rennes", "renseignée", False, "2026-10", ["SQL"]),
        ("choisir_service_public", False, "Bretagne", "", "renseignée", False, "2026-09", []),
        ("choisir_service_public", False, None, "Brest", "renseignée", True, "2026-11", ["SQL", "Python"]),
        ("choisir_service_public", None, None, None, "renseignée", False, "2026-10", []),
        ("la_bonne_alternance", True, "Île-de-France", "Paris", "absente", None, None, ["Excel"]),
        ("region_idf", None, "Île-de-France", "Paris", "postérieure à la collecte", True, "2026-12", []),
        ("region_idf", None, "Île-de-France", None, "renseignée", True, "2026-11", []),
    ]
    df = pd.DataFrame(lignes, columns=["source", "offre_active_au_fichier", "region", "ville", "qualite_date_publication",
                                       "periode_incomplete", "mois", "competences"])
    df["offre_active_au_fichier"] = df["offre_active_au_fichier"].astype("boolean")
    df["periode_incomplete"] = df["periode_incomplete"].astype("boolean")
    for c in ("region", "ville", "qualite_date_publication", "mois"):
        df[c] = df[c].astype("string")
    df["contrat"] = pd.array(["CDI", None, None, None, "Alternance", None, None], dtype="string")
    df["metier"] = pd.array(["Agent", "Agent", None, "Agent", None, None, None], dtype="string")
    df["code_rome"] = pd.array([None, None, None, None, "M1607", None, None], dtype="string")
    df["metier_rome"] = pd.array([None, None, None, None, "Secrétaire", None, None], dtype="string")
    df["entreprise"] = pd.array(["Mairie", "Mairie", "Région", None, "SARL", "Région", "Région"], dtype="string")
    df["groupe_similaire"] = pd.array([None] * 7, dtype="string")
    # Enrichissement ROME : code déduit pour deux offres CSP et une offre IDF, jamais pour l'offre au code natif
    df["code_rome_enrichi"] = pd.array(["K1206", "K1206", None, None, None, "M1607", None], dtype="string")
    df["metier_rome_enrichi"] = pd.array(["Animateur", "Animateur", None, None, None, "Secrétaire", None], dtype="string")
    df["methode_rome_enrichi"] = pd.array(["exacte", "exacte", None, None, None, "romeo_verifiee", None], dtype="string")
    df["confiance_rome_enrichi"] = pd.array(["elevee", "elevee", None, None, None, "moyenne", None], dtype="string")
    return df


def test_controle_et_concordance_produisent_les_memes_familles():
    """Un export Power BI complet doit fournir toutes les familles calculées par la référence Python."""
    python = {k for k, _ in concordance.depuis_parquet(donnees_synthetiques())}
    assert python <= indicateurs_controle(), sorted(python - indicateurs_controle())


def test_seules_les_gardes_d_ecart_sont_absentes_de_la_reference():
    """51 indicateurs déclarés (40 + 11 pour l'enrichissement ROME) ; la référence Python en produit 49 : les 2 gardes d'écart de partition
    (par région, par mois) n'ont aucune ligne quand la partition est juste. Toute autre différence serait une anomalie."""
    python = {k for k, _ in concordance.depuis_parquet(donnees_synthetiques())}
    assert indicateurs_controle() - python == {"ecart_partition_par_region", "ecart_partition_par_mois"}
    assert len(indicateurs_controle()) == 51


def test_invariants_de_la_reference_sur_donnees_synthetiques():
    v = concordance.depuis_parquet(donnees_synthetiques())
    assert v[("offres_actives", "total")] + v[("offres_hors_periode", "total")] + v[("offres_statut_inconnu", "total")] \
        == v[("offres", "total")] == 7
    assert v[("ecart_partition_statut", "total")] == 0
    assert v[("offres_statut_inconnu", "total")] == 3                         # statut vide jamais « hors période »
    assert v[("offres_par_source_et_statut", "region_idf|inconnues")] == 2
    assert not any(k[0] == "offres_par_source_et_statut" and k[1].startswith("region_idf|") and not k[1].endswith("inconnues")
                   for k in v)
    segments = {d for i, d in v if i == "statut_sous_segment"}
    assert segments == {"Active à la date de référence|actives", "Hors période à la date de référence|hors_periode",
                        "Statut indisponible|inconnues"}                       # aucune valeur hors diagonale
    assert v[("offres_region_inconnue", "total")] == 2 and v[("offres_par_region_affichage", "Non renseignée")] == 2
    assert v[("parts_regionales_somme_ppm", "total")] == 1_000_000
    assert v[("taux_ville_ppm", "total")] == concordance.ppm(4, 7)            # chaîne vide non comptée
    assert v[("offres_mois_complets", "total")] == 3                          # date absente et mois incomplets exclus
    assert v[("offres_date_absente", "total")] == 1 and v[("offres_datees_apres_collecte", "total")] == 1


def test_couverture_rome_sans_double_compte():
    v = concordance.depuis_parquet(donnees_synthetiques())
    assert v[("offres_rome_natif", "total")] == 1 and v[("offres_rome_enrichi", "total")] == 3
    assert v[("offres_rome_global", "total")] == 4 and v[("offres_double_code_rome", "total")] == 0
    assert v[("couverture_rome_globale_ppm", "total")] == concordance.ppm(4, 7)
    assert v[("offres_rome_global_par_source", "la_bonne_alternance")] == 1
    assert ("offres_rome_enrichi_par_source", "la_bonne_alternance") not in v


def test_double_code_rome_detecte():
    """Une offre au code natif qui recevrait aussi un code déduit : comptée une seule fois et signalée."""
    df = donnees_synthetiques()
    df.loc[4, "code_rome_enrichi"] = "M1607"
    v = concordance.depuis_parquet(df)
    assert v[("offres_double_code_rome", "total")] == 1 and v[("offres_rome_global", "total")] == 4


def test_ppm_arrondi_comme_dax():
    assert concordance.ppm(1, 3) == 333_333 and concordance.ppm(2, 3) == 666_667 and concordance.ppm(1, 2_000_000) == 1


# ── Le dispositif aurait détecté l'ancienne version ───────────────────────────────────────────────────────────
def export_ancienne_semantique(reference, df):
    """Valeurs qu'aurait exportées la nouvelle table Controle avec les ANCIENNES formules (déduites de leur
    sémantique DAX) : BLANK compté hors période, numérateur des parts sur toutes les offres."""
    v = dict(reference)
    inconnues = v[("offres_statut_inconnu", "total")]
    v[("offres_hors_periode", "total")] += inconnues
    v[("ecart_partition_statut", "total")] = inconnues
    v[("statut_sous_segment", "Statut indisponible|hors_periode")] = inconnues
    connues = int(df["region"].notna().sum())
    v[("parts_regionales_somme_ppm", "total")] = concordance.ppm(len(df), connues)
    return v


def test_la_concordance_detecte_l_ancienne_semantique():
    df = donnees_synthetiques()
    ref = concordance.depuis_parquet(df)
    r = concordance.comparer({"parquet": ref, "mongodb": dict(ref), "power_bi": export_ancienne_semantique(ref, df)})
    assert not r["valide"]
    ecarts = {k for k in r["ecarts"].index}
    assert {("offres_hors_periode", "total"), ("ecart_partition_statut", "total"),
            ("parts_regionales_somme_ppm", "total")} <= ecarts
    assert r["inattendus"]["power_bi"] == [("statut_sous_segment", "Statut indisponible|hors_periode")]


def test_ancienne_table_controle_incomplete_refusee():
    """L'ancienne table (14 familles) n'aurait pas fourni les indicateurs de statut : export refusé."""
    if not ANCIEN.exists():
        pytest.skip("sauvegarde de l'ancienne version absente")
    df = donnees_synthetiques()
    ref = concordance.depuis_parquet(df)
    anciennes = indicateurs_controle(ANCIEN)
    export = {k: n for k, n in ref.items() if k[0] in anciennes}
    r = concordance.comparer({"parquet": ref, "mongodb": dict(ref), "power_bi": export})
    assert not r["valide"] and ("offres_hors_periode", "total") in r["manquants"]["power_bi"]


def test_les_controles_detectent_l_ancienne_version():
    if not ANCIEN.exists():
        pytest.skip("sauvegarde de l'ancienne version absente")
    ancien = mesures(ANCIEN)
    assert verifier_partition(ancien)[None] == ["hors", "inconnues"]           # double comptage des 17 439
    assert any(num != den for num, den in parts(ancien).values())               # 101,36 % sur Territoires
    assert sorted(n for n in mesures_des_visuels(ANCIEN) if f"[{n}]" not in source_controle(ANCIEN))


# ── Lecture de l'export Power BI ──────────────────────────────────────────────────────────────────────────────
def test_export_valeur_vide_signalee_comme_blank(tmp_path):
    f = tmp_path / "controle.csv"
    f.write_text("indicateur;dimension;valeur\noffres_datees_apres_collecte;total;\n", encoding="utf-8")
    with pytest.raises(concordance.ExportInvalide, match="BLANK"):
        concordance.depuis_power_bi(f)


def test_export_ecart_negatif_lu(tmp_path):
    f = tmp_path / "controle.csv"
    f.write_text("indicateur;dimension;valeur\necart_partition_statut;total;-3\n", encoding="utf-8")
    assert concordance.depuis_power_bi(f) == {("ecart_partition_statut", "total"): -3}
