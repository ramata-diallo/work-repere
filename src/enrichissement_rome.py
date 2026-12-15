"""Enrichissement ROME des offres sans code natif, à partir d'une table de correspondance FIGÉE.

Principes (docs/regles_nettoyage.md, « Enrichissement ROME ») :
- le code ROME natif (`code_rome`, `metier_rome`, collectés ou obtenus par correspondance officielle du code)
  n'est jamais modifié ; une offre qui a déjà un code natif ne reçoit aucune valeur enrichie ;
- la correspondance est établie une fois par libellé métier de la source (CSP : `metier` ; Région IDF : `titre`),
  pas offre par offre, puis enregistrée dans une table versionnée ; le pipeline n'appelle aucune API ;
- seules les lignes au statut « validee » sont appliquées ; un libellé ambigu, générique ou non résolu reste
  sans code (`code_rome_enrichi` vide) ;
- les champs enrichis sont des valeurs DÉDUITES (common.CHAMPS_DEDUITS) et gardent leur méthode et leur
  niveau de confiance.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

COLONNES_ENRICHIES = ("code_rome_enrichi", "metier_rome_enrichi", "appellation_rome_enrichie",
                      "code_ogr_appellation_enrichie", "methode_rome_enrichi", "confiance_rome_enrichi",
                      "id_correspondance_rome")
# Champ de l'offre comparé à la table, par source
CHAMP_LIBELLE = {"choisir_service_public": "metier", "region_idf": "titre"}
COLONNES_TABLE = ("id_correspondance", "source", "champ_source", "libelle_source", "libelle_normalise",
                  "nb_offres", "contexte_utilise", "code_rome", "libelle_fiche_rome", "code_ogr_appellation",
                  "libelle_appellation", "methode", "correspondance_exacte", "romeo_propositions",
                  "romeo_score_1", "confiance", "justification", "statut_validation", "motif",
                  "version_rome", "date_decision")
STATUTS = ("validee", "ambigue", "rejetee", "non_resolue")
METHODES = ("exacte", "exacte_et_romeo", "romeo_verifiee", "verification_manuelle")
CONFIANCES = ("elevee", "moyenne")


def normaliser(texte) -> str:
    """Minuscules, sans accents ni ponctuation, sans mention « H/F »."""
    s = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\((h|f)\s*/\s*(h|f)\)|\b(h|f)\s*/\s*(h|f)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def formes(libelle) -> set[str]:
    """Formes normalisées d'un libellé épicène : « Chargée / Chargé de paie » donne
    « chargee de paie », « charge de paie » et la forme complète."""
    libelle = str(libelle)
    res = {normaliser(libelle)}
    if " / " in libelle:
        gauche, droite = libelle.split(" / ", 1)
        k = len(gauche.split())
        reste = " ".join(droite.split()[k:])
        res |= {normaliser(gauche + " " + reste), normaliser(droite)}
    return {x for x in res if x}


def index_appellations(appellations: pd.DataFrame) -> dict[str, set[tuple[str, str, str]]]:
    """Forme normalisée -> ensemble de (code_rome, code_ogr, libellé de l'appellation), libellés longs et courts."""
    index = defaultdict(set)
    for ogr, long_, court, code in appellations[["code_ogr", "libelle", "libelle_appellation_court",
                                                 "code_rome"]].itertuples(index=False):
        for lib in {long_, court} - {None, pd.NA}:
            if isinstance(lib, str):
                for f in formes(lib):
                    index[f].add((code, ogr, long_))
    return dict(index)


def correspondance_exacte(libelle, index) -> list[tuple[str, str, str]]:
    """Appellations dont une forme normalisée est identique à celle du libellé (triées)."""
    trouve = set()
    for f in formes(libelle):
        trouve |= index.get(f, set())
    return sorted(trouve)


def libelles_distincts(df: pd.DataFrame) -> pd.DataFrame:
    """Libellés à traiter (sources sans code natif), avec leur nombre d'offres sans code ROME natif."""
    lignes = []
    for source, champ in CHAMP_LIBELLE.items():
        sel = df[(df["source"] == source) & (df["code_rome"].isna() if "code_rome" in df else True)]
        lib = sel[champ].astype("string").str.strip()
        lib = lib[lib.notna() & lib.ne("")]
        for valeur, n in lib.value_counts().items():
            lignes.append({"source": source, "champ_source": champ, "libelle_source": valeur, "nb_offres": int(n)})
    return pd.DataFrame(lignes)


def lire_table(chemin: Path) -> pd.DataFrame:
    """Lit et contrôle la table de correspondance figée."""
    table = pd.read_csv(chemin, dtype="string", keep_default_na=False).replace("", pd.NA)
    manquantes = [c for c in COLONNES_TABLE if c not in table]
    if manquantes:
        raise ValueError(f"Table ROME : colonnes manquantes {manquantes}.")
    if table["id_correspondance"].duplicated().any() or table[["source", "libelle_source"]].duplicated().any():
        raise ValueError("Table ROME : identifiant ou couple (source, libellé) en double.")
    if not table["statut_validation"].isin(STATUTS).all():
        raise ValueError("Table ROME : statut de validation inconnu.")
    validees = table[table["statut_validation"] == "validee"]
    if (validees["code_rome"].isna().any() or not validees["code_rome"].str.fullmatch(r"[A-N]\d{4}").all()
            or not validees["methode"].isin(METHODES).all() or not validees["confiance"].isin(CONFIANCES).all()
            or validees["justification"].isna().any()):
        raise ValueError("Table ROME : ligne validée sans code conforme, méthode, confiance ou justification.")
    if table.loc[table["statut_validation"] != "validee", "code_rome"].notna().any():
        raise ValueError("Table ROME : un code ne peut être appliqué que par une ligne validée.")
    return table


def appliquer(df: pd.DataFrame, table: pd.DataFrame | None, fiches: pd.Series | None) -> tuple[pd.DataFrame, dict]:
    """Ajoute les colonnes enrichies sans modifier aucune colonne existante.

    `fiches` : code de fiche -> libellé (référentiel vérifié) ; un code validé absent du référentiel est refusé.
    Renvoie le DataFrame et un bilan chiffré.
    """
    df = df.copy()
    for col in COLONNES_ENRICHIES:
        df[col] = pd.Series(pd.NA, index=df.index, dtype="string")
    # Code natif : lu s'il existe, jamais créé ni modifié (une source sans code natif n'a pas la colonne)
    natif = df["code_rome"] if "code_rome" in df else pd.Series(pd.NA, index=df.index, dtype="string")
    bilan = {"offres_enrichies": 0, "offres_avec_code_natif_non_modifiees": int(natif.notna().sum())}
    if table is None or fiches is None:
        bilan["motif"] = "table de correspondance ou référentiel indisponible : colonnes enrichies laissées vides"
        return df, bilan
    validees = table[table["statut_validation"] == "validee"]
    inconnus = sorted(set(validees["code_rome"]) - set(fiches.index))
    if inconnus:
        raise ValueError(f"Table ROME : codes validés absents du référentiel ({', '.join(inconnus[:5])}).")
    par_cle = validees.set_index(["source", "libelle_source"])
    for source, champ in CHAMP_LIBELLE.items():
        if champ not in df:                 # libellé absent (ex. données synthétiques) : rien à apparier
            continue
        cible = (df["source"] == source) & natif.isna()
        cle = df.loc[cible, champ].astype("string").str.strip()
        regles = par_cle.xs(source, level="source", drop_level=True) if source in par_cle.index.get_level_values(0) \
            else par_cle.iloc[0:0].droplevel(0)
        trouve = cle.map(lambda v: v if pd.notna(v) and v in regles.index else pd.NA).dropna()
        if trouve.empty:
            continue
        r = regles.loc[trouve.values]
        idx = trouve.index
        df.loc[idx, "code_rome_enrichi"] = r["code_rome"].values
        df.loc[idx, "metier_rome_enrichi"] = r["code_rome"].map(fiches).values
        df.loc[idx, "appellation_rome_enrichie"] = r["libelle_appellation"].values
        df.loc[idx, "code_ogr_appellation_enrichie"] = r["code_ogr_appellation"].values
        df.loc[idx, "methode_rome_enrichi"] = r["methode"].values
        df.loc[idx, "confiance_rome_enrichi"] = r["confiance"].values
        df.loc[idx, "id_correspondance_rome"] = r["id_correspondance"].values
    bilan["offres_enrichies"] = int(df["code_rome_enrichi"].notna().sum())
    bilan["par_methode"] = df["methode_rome_enrichi"].value_counts().to_dict()
    bilan["par_source"] = df.loc[df["code_rome_enrichi"].notna(), "source"].value_counts().to_dict()
    if (natif.notna() & df["code_rome_enrichi"].notna()).any():
        raise AssertionError("Enrichissement ROME : une offre à code natif a reçu un code enrichi.")
    return df, bilan


def echantillon_pilote(df: pd.DataFrame, n: int = 200, graine: int = 20261209) -> pd.DataFrame:
    """Échantillon reproductible et diversifié d'offres La Bonne Alternance à code ROME natif unique.

    Règles : un titre normalisé, un code ROME et un employeur au plus une fois ; un partenaire au plus
    pour 25 % de l'échantillon ; répartition par grand domaine (lettre du code) proportionnelle à celle des
    offres, au moins une offre par domaine présent ; titres contenant une adresse électronique, une URL ou un
    numéro de téléphone exclus (aucune donnée personnelle transmise).
    """
    lba = df[(df["source"] == "la_bonne_alternance") & df["code_rome"].notna()
             & ~df["code_rome"].fillna("").str.contains(";")].copy()
    lba["titre_normalise"] = lba["titre"].map(normaliser)
    personnel = lba["titre"].fillna("").str.contains(r"@|https?://|www\.|(?:\d[ .-]?){9,}", regex=True)
    lba = lba[~personnel & lba["titre_normalise"].ne("")]
    lba = lba.sample(frac=1, random_state=graine)
    lba["domaine"] = lba["code_rome"].str[0]
    parts = lba["domaine"].value_counts(normalize=True)
    quotas = (parts * n).round().clip(lower=1).astype(int)
    while quotas.sum() > n:
        quotas[quotas.idxmax()] -= 1
    while quotas.sum() < n:
        quotas[quotas.idxmax()] += 1
    max_partenaire = int(n * 0.25)
    titres, codes, employeurs, partenaires, retenus = set(), set(), set(), defaultdict(int), []
    compte = defaultdict(int)
    # Deux passes : la première respecte les quotas par domaine ; la seconde complète (un domaine peut manquer
    # de codes distincts pour atteindre son quota) en conservant toutes les règles d'unicité.
    for avec_quota in (True, False):
        for i, o in lba.iterrows():
            if len(retenus) == n:
                break
            emp = normaliser(o["entreprise"]) if pd.notna(o["entreprise"]) else f"inconnu-{i}"
            part = o["sous_source"] if pd.notna(o["sous_source"]) else "inconnu"
            if ((avec_quota and compte[o["domaine"]] >= quotas[o["domaine"]]) or i in retenus
                    or o["titre_normalise"] in titres or o["code_rome"] in codes or emp in employeurs
                    or partenaires[part] >= max_partenaire):
                continue
            retenus.append(i)
            compte[o["domaine"]] += 1
            titres.add(o["titre_normalise"]); codes.add(o["code_rome"]); employeurs.add(emp); partenaires[part] += 1
    return lba.loc[retenus, ["id_offre", "titre", "code_rome", "metier_rome", "entreprise", "sous_source",
                             "domaine"]].reset_index(drop=True)


def enrichir_offres(df: pd.DataFrame) -> tuple[pd.DataFrame, dict, dict | None]:
    """Étape du pipeline : applique la table figée (si présente) et charge le référentiel complet (si présent).

    Aucun appel d'API. Sans table, sans arborescence ou sans référentiel complet, les colonnes enrichies restent
    vides et le bilan l'indique : le reste du pipeline est inchangé.
    """
    import config
    import rome_referentiel
    from common import metiers_rome
    fiches_arbo = metiers_rome(config.ROME_FILE) if config.ROME_FILE.is_file() else None
    table = lire_table(config.ROME_CORRESPONDANCES) if config.ROME_CORRESPONDANCES.is_file() else None
    referentiel = None
    if fiches_arbo is not None and config.ROME_CSV_DIR.is_dir():
        referentiel = rome_referentiel.charger(config.ROME_CSV_DIR, fiches_arbo)
        if table is not None:
            versions = set(table.loc[table["statut_validation"] == "validee", "version_rome"].dropna())
            if versions - {referentiel["version"]}:
                raise ValueError(f"Table ROME : version(s) {sorted(versions)} différente(s) du référentiel "
                                 f"{referentiel['version']}.")
    df, bilan = appliquer(df, table, fiches_arbo)
    bilan["table"] = config.ROME_CORRESPONDANCES.name if table is not None else None
    bilan["referentiel_complet"] = referentiel["version"] if referentiel else None
    if referentiel:
        bilan["anomalies_referentiel"] = referentiel["anomalies"]
    return df, bilan, referentiel


def ecrire_enrichissement_rome(bilan: dict, referentiel: dict | None) -> None:
    """Écrit la table des fiches ROME (Parquet, une ligne par fiche) et le bilan de l'enrichissement."""
    import json
    import config
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    if referentiel is not None:
        from rome_referentiel import table_fiches
        table_fiches(referentiel).to_parquet(config.FICHES_ROME_FILE, index=False)
        print(f"  écrit : {config.FICHES_ROME_FILE.name} ({len(referentiel['fiches'])} fiches, "
              f"version {referentiel['version']})")
    (config.PROCESSED_DIR / "enrichissement_rome.json").write_text(
        json.dumps(bilan, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"  Enrichissement ROME : {bilan['offres_enrichies']:,} offres enrichies ; "
          f"{bilan['offres_avec_code_natif_non_modifiees']:,} codes natifs inchangés")
