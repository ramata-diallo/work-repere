"""Étape 2 : nettoyer et normaliser les offres.

- normalise titres, villes, contrats
- extrait un salaire annuel min/max depuis les colonnes ou le texte
- convertit les dates
- donne à chaque offre un identifiant stable (id_offre)
- supprime les doublons en deux règles, et garde la trace des offres supprimées
Sorties : data/processed/offres_clean.parquet + .csv (pour Power BI)
          data/processed/doublons_supprimes.csv (offres retirées et règle appliquée)
"""
import hashlib
import re
import unicodedata

import numpy as np
import pandas as pd

from common import config, read_raw, save_clean
from adaptateurs import lire_date_csp
from competences import competences_offre
from enrichissement_rome import enrichir_offres, ecrire_enrichissement_rome

FRAGMENTS_CSP = "fragment_csp_identique"
LIBELLE_FRAGMENTS = "lignes d'offres fragmentées, identiques sur les champs retenus, retirées et tracées"


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def clean_text(s: pd.Series) -> pd.Series:
    return (s.astype("string").str.strip()
            .str.replace(r"\s+", " ", regex=True)
            .replace({"": pd.NA, "nan": pd.NA, "None": pd.NA}))


def clean_titre(s: pd.Series) -> pd.Series:
    s = clean_text(s)
    s = s.str.replace(r"\s*\(?[HhFf]\s*/\s*[HhFf]\)?\s*", " ", regex=True)  # enlève (H/F), F/H
    s = s.str.strip()
    return s.str[:1].str.upper() + s.str[1:]                                    # garde les sigles (RH, BI)


def clean_ville(s: pd.Series) -> pd.Series:
    s = clean_text(s)
    s = s.str.replace(r"\s+\d{1,2}\s*(?:er|e|eme|ème)\b", "", regex=True, case=False)  # Paris 15ème -> Paris
    s = s.str.replace(r"\s+cedex\b.*$", "", regex=True, case=False)        # mention postale, pas le nom
    s = s.str.replace(r"\s*[-(]?\s*\d{2,5}\s*\)?", "", regex=True)          # enlève codes postaux / départements
    s = s.str.replace("-", " ", regex=False).str.replace(r"\s+", " ", regex=True)  # Saint-Ouen = Saint Ouen
    return s.str.strip().str.title()


def clean_contrat(s: pd.Series) -> pd.Series:
    def map_one(v):
        if pd.isna(v):
            return pd.NA
        key = strip_accents(str(v).lower())
        for pattern, label in config.CONTRAT_MAP.items():
            if strip_accents(pattern) in key:
                return label
        return "Autre"
    return s.map(map_one)


def clean_categorie(s: pd.Series) -> pd.Series:
    """Conserve les seules catégories reconnues, en distinguant A et A+."""
    return clean_text(s).str.upper().str.extract(
        r"^(?:CATÉGORIE\s+)?(A\+|[ABC])(?:\s+\([^()]+\))?$"
    )[0]


def clean_date(s: pd.Series) -> pd.Series:
    """Dates au format ISO (2026-11-02) ou français (02/11/2026), sans fuseau horaire.

    Le format ISO est lu en premier, car il n'est jamais ambigu. Lire une date ISO
    avec dayfirst=True inverserait le jour et le mois (2026-11-02 deviendrait le 11 février).
    Le format français n'est essayé que pour les dates restantes.
    """
    s = s.astype("string").str.strip()
    iso = pd.to_datetime(s, errors="coerce", format="ISO8601", utc=True).dt.tz_localize(None)
    francais = pd.to_datetime(s.where(iso.isna()), errors="coerce", dayfirst=True)
    return iso.fillna(francais)


SALARY_RE = re.compile(r"(\d[\d\s.,]*)\s*(k)?", re.I)


def parse_salaire_texte(text):
    """'35 000 - 45 000 € par an' -> (35000, 45000). Mensuel x12, horaire x1607."""
    if pd.isna(text):
        return (np.nan, np.nan)
    t = str(text).lower()
    nums = []
    for num, k in SALARY_RE.findall(t):
        n = num.replace(" ", "").replace("\u202f", "").replace(",", ".")
        try:
            val = float(n.rstrip("."))
        except ValueError:
            continue
        nums.append(val * 1000 if k else val)
    if not nums:
        return (np.nan, np.nan)
    gros = [n for n in nums if n >= 1000]       # ignore « 35 heures », « 5 jours »… s'il y a un vrai montant
    if gros:
        nums = gros
    if re.search(r"par mois|/\s*mois|mensuel", t):
        factor = 12
    elif re.search(r"par heure|/\s*h\b|de l'heure|horaire", t):
        factor = 1607
    else:
        factor = 1
    lo, hi = min(nums) * factor, max(nums) * factor
    return (lo, hi)


def clean_salaires(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["salaire_min", "salaire_max"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = np.nan
    if "salaire_texte" in df.columns:
        parsed = df["salaire_texte"].map(parse_salaire_texte)
        df["salaire_min"] = df["salaire_min"].fillna(parsed.str[0])
        df["salaire_max"] = df["salaire_max"].fillna(parsed.str[1])
    # valeurs aberrantes : hors 10 k – 300 k € annuels
    for col in ["salaire_min", "salaire_max"]:
        df.loc[(df[col] < 10_000) | (df[col] > 300_000), col] = np.nan
    df["salaire_moyen"] = df[["salaire_min", "salaire_max"]].mean(axis=1)
    return df


def _texte_normalise(s: pd.Series) -> pd.Series:
    """Texte en minuscules, sans accents ni espaces superflus (pour comparer deux offres)."""
    return s.astype("string").fillna("").str.strip().str.lower().map(strip_accents)


def _date_normalisee(df: pd.DataFrame) -> pd.Series:
    """Date de publication au format AAAA-MM-JJ, ou vide si inconnue."""
    if "date_publication" not in df:
        return pd.Series("", index=df.index)
    return df["date_publication"].dt.strftime("%Y-%m-%d").fillna("")


def ajouter_identifiant_stable(df: pd.DataFrame) -> pd.DataFrame:
    """Crée id_offre, identique d'un lancement à l'autre quel que soit l'ordre des lignes.

    - si le site d'origine fournit un identifiant : « source:identifiant » (ex. france_travail:206CYPD) ;
    - sinon : « h: » + empreinte (hash) de source + titre + entreprise + ville + date.
    Une empreinte est un code calculé à partir du contenu : même contenu = même code.
    """
    source = df["source"].astype("string").fillna("inconnue")
    morceaux = [source]
    for col in ["titre", "entreprise", "ville"]:
        morceaux.append(_texte_normalise(df[col]) if col in df else pd.Series("", index=df.index))
    morceaux.append(_date_normalisee(df))
    texte = morceaux[0].str.cat(morceaux[1:], sep="|")
    empreinte = "h:" + texte.map(lambda t: hashlib.sha1(t.encode("utf-8")).hexdigest()[:16])

    if "id_source" in df:
        id_source = df["id_source"].astype("string").str.strip()
        a_un_id = id_source.notna() & (id_source != "")
        df["id_offre"] = empreinte.where(~a_un_id, source + ":" + id_source)
    else:
        df["id_offre"] = empreinte
    return df


def _colonne_normalisee(df: pd.DataFrame, col: str) -> pd.Series:
    """Texte normalisé d'une colonne, ou texte vide si la colonne n'existe pas."""
    return _texte_normalise(df[col]) if col in df else pd.Series("", index=df.index)


def _description_normalisee(df: pd.DataFrame) -> pd.Series:
    """Description sans casse, accents ni ponctuation : deux mises en forme d'un même texte deviennent égales."""
    return (_colonne_normalisee(df, "description")
            .str.replace(r"[^a-z0-9]+", " ", regex=True).str.strip())


def descriptions_compatibles(desc_a: str, desc_b: str) -> bool:
    """Vrai si les deux descriptions sont absentes, ou identiques une fois normalisées.

    Une seule description absente, ou deux descriptions différentes : c'est un doute,
    et dans le doute on garde les deux offres.
    """
    return desc_a == desc_b


def supprimer_doublons(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Supprime les doublons en deux règles et renvoie (offres gardées, offres supprimées).

    Règle 1 « meme_identifiant » : la même offre collectée deux fois (même id_offre).

    Règle 2 « meme_offre_autre_source » : la même offre publiée sur deux sources DIFFÉRENTES.
    Une offre n'est supprimée que si TOUTES ces conditions sont réunies :
      - elle vient d'une autre source que l'offre conservée ;
      - titre, entreprise, ville et date de publication sont identiques (normalisés)
        et tous les quatre renseignés ;
      - les descriptions sont compatibles (voir descriptions_compatibles).
    Dans une même source, deux identifiants différents désignent deux offres différentes :
    elles sont toujours conservées. En cas de doute, les deux offres sont conservées.

    Chaque offre supprimée est renvoyée avec la règle appliquée (regle_doublon)
    et l'identifiant de l'offre conservée à sa place (doublon_de).
    """
    supprimees = []

    # Les fragments CSP sont comparés sur les champs retenus avant les transformations.
    regle1 = df["id_offre"].duplicated()
    supprimees.append(df[regle1].assign(regle_doublon="meme_identifiant", doublon_de=df.loc[regle1, "id_offre"]))
    df = df[~regle1]

    # Règle 2 : même offre sur une autre source
    titre, entreprise, ville = (_colonne_normalisee(df, c) for c in ["titre", "entreprise", "ville"])
    date = _date_normalisee(df)
    complete = (titre != "") & (entreprise != "") & (ville != "") & (date != "")
    cle = titre + "|" + entreprise + "|" + ville + "|" + date
    description = _description_normalisee(df)

    doublon_de = {}                                    # index de l'offre supprimée -> id_offre conservée
    for _, groupe in df[complete].groupby(cle[complete], sort=False):
        if len(groupe) < 2:
            continue
        conservees = []
        for i in groupe.index:
            jumelle = next((k for k in conservees
                            if df.at[k, "source"] != df.at[i, "source"]
                            and descriptions_compatibles(description[k], description[i])), None)
            if jumelle is None:
                conservees.append(i)
            else:
                doublon_de[i] = df.at[jumelle, "id_offre"]

    regle2 = df.index.isin(list(doublon_de))
    supprimees.append(df[regle2].assign(regle_doublon="meme_offre_autre_source",
                                        doublon_de=pd.Series(doublon_de, dtype="object")))
    df = df[~regle2]

    return df.reset_index(drop=True), pd.concat(supprimees, ignore_index=True)


def diagnostic_dates(brut: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    """Sépare deux cas de dates vides, sur les offres brutes (avant nettoyage) :

    - absentes : la case était déjà vide dans la source (information manquante) ;
    - illisibles : une valeur était écrite, mais clean_date n'a pas su la lire et l'a rendue vide.
      C'est le cas dangereux, car errors="coerce" ne prévient pas.
    Retourne (masque des dates absentes, offres aux dates illisibles avec leur valeur d'origine).
    """
    if "date_publication" not in brut:
        return pd.Series(False, index=brut.index), brut.iloc[0:0]
    texte = brut["date_publication"].astype("string").str.strip()
    absente = texte.isna() | (texte == "")
    illisible = ~absente & convertir_dates_publication(brut).isna()
    colonnes = [c for c in ["source", "id_source", "titre", "date_publication"] if c in brut]
    return absente, brut.loc[illisible, colonnes]


def convertir_dates_publication(df: pd.DataFrame) -> pd.Series:
    dates = df["date_publication"]
    if "source" not in df:
        return clean_date(dates)
    csp = df["source"].eq("choisir_service_public")
    return clean_date(dates.where(~csp)).fillna(lire_date_csp(dates.where(csp)))


def convertir_dates_fin(df: pd.DataFrame) -> pd.Series:
    """Fins de publication : formats CSP (JJ/MM/AAAA, AAAA-MM-JJ) pour CSP, ISO 8601 (avec heure) ailleurs."""
    dates = df["date_fin_publication"]
    if "source" not in df:
        return lire_date_csp(dates)
    csp = df["source"].eq("choisir_service_public")
    return lire_date_csp(dates.where(csp)).fillna(clean_date(dates.where(~csp)))


def offres_datees_dans_le_futur(df: pd.DataFrame, aujourdhui=None) -> pd.DataFrame:
    """Offres dont la date de publication est postérieure à aujourd'hui.

    Elles sont signalées, pas corrigées : la date vient de la source, et rien ne dit
    quelle serait la bonne valeur.
    """
    if "date_publication" not in df:
        return df.iloc[0:0]
    aujourdhui = pd.Timestamp(aujourdhui) if aujourdhui is not None else pd.Timestamp.today().normalize()
    return df[df["date_publication"] > aujourdhui]


def qualifier_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Situe chaque date de publication par rapport à la date de collecte de son fichier, sans la modifier.

    - date_reference_collecte : date écrite dans le nom du fichier source (« <source>__AAAA-MM-JJ » ou
      dossier daté de l'export) ; vide si le nom n'en contient pas (valeur déduite) ;
    - qualite_date_publication : « absente », « postérieure à la collecte » (jour de publication après le
      jour de collecte : incohérence de la source, signalée et conservée), « renseignée », ou
      « renseignée, collecte non datée » ;
    - periode_incomplete : le mois de publication est celui de la collecte ou un mois postérieur ; ses
      effectifs ne sont donc pas complets. Vide si la date ou la collecte manque.
    """
    df = df.copy()
    fichier = df["source_fichier"] if "source_fichier" in df else pd.Series(pd.NA, index=df.index, dtype="string")
    reference = pd.to_datetime(fichier.astype("string").str.extract(r"(\d{4}-\d{2}-\d{2})")[0], errors="coerce")
    date = df["date_publication"].dt.normalize()
    df["date_reference_collecte"] = reference
    qualite = pd.Series("renseignée", index=df.index, dtype="string")
    qualite[date.notna() & reference.isna()] = "renseignée, collecte non datée"
    qualite[date.notna() & reference.notna() & (date > reference)] = "postérieure à la collecte"
    qualite[date.isna()] = "absente"
    df["qualite_date_publication"] = qualite
    connu = date.notna() & reference.notna()
    incomplete = pd.Series(pd.NA, index=df.index, dtype="boolean")
    incomplete[connu] = (date[connu].dt.to_period("M") >= reference[connu].dt.to_period("M")).astype(bool)
    df["periode_incomplete"] = incomplete
    return df


def nettoyer(df: pd.DataFrame, avec_rapport: bool = False):
    """Applique toutes les règles de nettoyage à des offres aux colonnes standardisées.

    Retourne les offres propres, et aussi les offres supprimées si avec_rapport=True.
    """
    df = df.copy()
    if "source" not in df:
        df["source"] = "inconnue"
    df, fragments = retirer_fragments_csp(df)
    if "titre" in df: df["titre"] = clean_titre(df["titre"])
    if "entreprise" in df: df["entreprise"] = clean_text(df["entreprise"])
    if "ville" in df: df["ville"] = clean_ville(df["ville"])
    if "contrat" in df: df["contrat"] = clean_contrat(df["contrat"])
    if "description" in df: df["description"] = clean_text(df["description"])
    if "metier" in df: df["metier"] = clean_text(df["metier"])
    if "categorie" in df:
        df["categorie_source"] = df["categorie"]
        df["categorie"] = clean_categorie(df["categorie"])
    if "date_publication" in df:
        df["date_publication"] = convertir_dates_publication(df)
        df["mois"] = df["date_publication"].dt.to_period("M").astype("string")
        df = qualifier_dates(df)
    if "date_fin_publication" in df:
        df["date_fin_publication"] = convertir_dates_fin(df)
    if "date_debut_publication_defaut" in df:
        df["date_debut_publication_defaut"] = lire_date_csp(df["date_debut_publication_defaut"])
    df = clean_salaires(df)

    df = df.dropna(subset=["titre"]).reset_index(drop=True)   # une offre sans titre est inutilisable
    df = ajouter_identifiant_stable(df)
    df, supprimees = supprimer_doublons(df)
    if "description" in df:
        df["competences"] = df["description"].map(competences_offre)
    df.insert(0, "id_offre", df.pop("id_offre"))               # identifiant en première colonne
    if len(fragments) and len(supprimees):
        supprimees = pd.concat([supprimees, fragments], ignore_index=True)
    elif len(fragments):
        supprimees = fragments.reset_index(drop=True)
    return (df, supprimees) if avec_rapport else df


def retirer_fragments_csp(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Retire les répétitions strictes et arrête le traitement si une référence diverge."""
    if "id_source" not in df:
        return df, df.iloc[:0]
    candidats = df.loc[df["source"].eq("choisir_service_public") & df["id_source"].notna()]
    repetes = candidats.loc[candidats["id_source"].duplicated(keep=False)]
    if repetes.empty:
        return df, repetes
    fragments = repetes.duplicated()
    conflits = repetes.loc[~fragments, "id_source"].duplicated().sum()
    if conflits:
        raise ValueError(f"CSP : {conflits} variante(s) divergent sur les champs retenus pour la même référence.")
    traces = repetes.loc[fragments].copy()
    traces["id_offre"] = "choisir_service_public:" + traces["id_source"]
    traces["doublon_de"] = traces["id_offre"]
    traces["regle_doublon"] = FRAGMENTS_CSP
    return df.drop(index=traces.index), traces


def rapport_nettoyage(brut: pd.DataFrame, df: pd.DataFrame, supprimees: pd.DataFrame,
                      absentes: pd.Series, illisibles: pd.DataFrame, futures: pd.DataFrame) -> str:
    """Rapport de ce que le nettoyage a fait, écrit à partir de SON exécution (pas de recalcul).

    Les compteurs de doublons sont ceux de supprimer_doublons lors de ce même passage :
    ils sont donc toujours alignés sur les règles réellement appliquées.
    """
    par_regle = supprimees["regle_doublon"].value_counts() if len(supprimees) else pd.Series(dtype=int)
    sans_titre = len(brut) - len(df) - len(supprimees)
    lignes = [
        "# Rapport de nettoyage\n",
        f"- Sources : {', '.join(sorted(brut['source'].astype(str).unique())) if 'source' in brut else '?'}",
        f"- Lignes brutes : {len(brut):,}",
        f"- Offres propres : {len(df):,}",
        f"- Lignes retirées faute de titre : {sans_titre:,}",
        f"- {LIBELLE_FRAGMENTS} (CSP, détail dans `doublons_supprimes.csv`) : "
        f"{int(par_regle.get(FRAGMENTS_CSP, 0)):,}",
        "- Doublons supprimés (règles de `supprimer_doublons`, détail dans `doublons_supprimes.csv`) :",
        f"  - règle 1, même identifiant : {int(par_regle.get('meme_identifiant', 0)):,}",
        f"  - règle 2, même offre sur une autre source : {int(par_regle.get('meme_offre_autre_source', 0)):,}",
        f"- Dates absentes dès la source : {int(absentes.sum()):,}",
        f"- Dates écrites mais illisibles (devenues vides à la conversion) : {len(illisibles):,}",
        f"- Offres datées dans le futur (conservées) : {len(futures):,}",
    ]
    if "qualite_date_publication" in df:
        qualite = df["qualite_date_publication"].value_counts()
        lignes += [f"- Date de publication {k} : {int(v):,}" for k, v in sorted(qualite.items())]
        lignes.append(f"- Offres d'un mois incomplet (mois de la collecte ou postérieur) : "
                      f"{int(df['periode_incomplete'].fillna(False).sum()):,}")
    lignes += [
        f"- Salaire renseigné : {df['salaire_moyen'].notna().mean():.0%} des offres" if len(df) else "- Salaire renseigné : —",
    ]
    if "qualite_date_fin_publication" in brut:
        csp = brut.loc[brut["source"].eq("choisir_service_public")]
        qualite = csp["qualite_date_fin_publication"].value_counts()
        lignes.extend(f"- Dates de fin CSP {etat}s (lignes source) : {qualite.get(etat, 0):,}"
                      for etat in ("absente", "illisible", "incohérente"))
        sans_code = csp["departement"].isna()
        hors_bmo = csp["region"].isna() & ~sans_code
        codes = ", ".join(sorted(csp.loc[hors_bmo, "departement"].unique()))
        lignes.extend([
            f"- Codes département CSP extraits (lignes source) : {(~sans_code).sum():,} / {len(csp):,}",
            f"- Codes postaux CSP extraits (lignes source) : {csp['code_postal'].notna().sum():,} / {len(csp):,}",
            f"- Régions CSP déduites (lignes source) : {csp['region'].notna().sum():,} / {len(csp):,}",
            f"- Lignes CSP sans code département extrait : {sans_code.sum():,}",
            f"- Lignes CSP avec code sans correspondance BMO : {hors_bmo.sum():,} ({codes or 'aucun code'})",
        ])
    if "source" in brut and brut["source"].eq("la_bonne_alternance").any():
        lignes.extend(rapport_la_bonne_alternance(brut.loc[brut["source"].eq("la_bonne_alternance")],
                                                  df.loc[df["source"].eq("la_bonne_alternance")]))
    return "\n".join(lignes) + "\n"


def rapport_la_bonne_alternance(brut: pd.DataFrame, propres: pd.DataFrame) -> list[str]:
    """Compteurs propres à La Bonne Alternance, calculés sur les offres lues (avant) et conservées (après)."""
    lecture = config.PROCESSED_DIR / "lecture_la_bonne_alternance.json"
    compteurs = {}
    if lecture.is_file():
        import json
        compteurs = json.loads(lecture.read_text(encoding="utf-8")).get("compteurs", {})
    groupes = brut.dropna(subset=["groupe_similaire"])
    par_nature = groupes.groupby("similarite_description")["groupe_similaire"].nunique()
    par_partenaires = groupes.groupby("similarite_partenaires")["groupe_similaire"].nunique()
    code_unique = brut["code_rome"].notna() & ~brut["code_rome"].fillna("").str.contains(";")
    lignes = [
        "\n## La Bonne Alternance\n",
        f"- Objets lus dans l'export : {compteurs.get('objets_lus', 0):,}",
        f"- Recruteurs potentiels (conservés dans le fichier brut, non chargés) : {compteurs.get('recruteur', 0):,}",
        f"- Objets ambigus écartés et tracés (`lba_objets_ambigus.csv`) : {compteurs.get('ambigu', 0):,}",
        f"- Offres lues : {len(brut):,} ; offres conservées après nettoyage : {len(propres):,}",
        f"- Statut collecté : " + ", ".join(f"{k} {v:,}" for k, v in brut["statut_offre"].value_counts(dropna=False).items()),
        f"- Statut à la date du fichier (déduit) : vrai {int(brut['offre_active_au_fichier'].eq(True).sum()):,}, "
        f"faux {int(brut['offre_active_au_fichier'].eq(False).sum()):,}, "
        f"indisponible {int(brut['offre_active_au_fichier'].isna().sum()):,}",
        f"- Annonces similaires conservées : {len(groupes):,} annonces dans {groupes['groupe_similaire'].nunique():,} groupes "
        f"(descriptions : " + ", ".join(f"{k} {v:,}" for k, v in par_nature.items()) + " ; "
        + ", ".join(f"{k} {v:,}" for k, v in par_partenaires.items()) + ")",
        f"- Offres avec coordonnées masquées dans la description : {compteurs.get('offres avec coordonnées masquées', 0):,} "
        f"({compteurs.get('courriels masqués', 0):,} courriel(s), {compteurs.get('téléphones masqués', 0):,} téléphone(s))",
        f"- Code ROME unique : {int(code_unique.sum()):,} ; métier ROME trouvé (correspondance exacte) : "
        f"{int(brut['metier_rome'].notna().sum()):,} ; code inconnu du référentiel : "
        f"{int((code_unique & brut['metier_rome'].isna()).sum()):,} ; codes multiples (non enrichis) : "
        f"{int(brut['code_rome'].fillna('').str.contains(';').sum()):,}",
        f"- Départements extraits : {int(brut['departement'].notna().sum()):,} ; régions déduites : "
        f"{int(brut['region'].notna().sum()):,}",
        f"- Liens conservés : {int(brut['url_offre'].notna().sum()):,} ; avec paramètres de suivi : "
        f"{compteurs.get('liens avec paramètres de suivi', 0):,}",
    ]
    lignes += [f"- {cle} : {valeur:,}" for cle, valeur in sorted(compteurs.items())
               if cle.startswith(("geo : ", "lien écarté : ", "titres : ", "entreprises : "))]
    return lignes


def main():
    print("Lecture des sources…")
    brut = read_raw()
    df, supprimees = nettoyer(brut, avec_rapport=True)
    df, bilan_rome, referentiel_rome = enrichir_offres(df)      # colonnes séparées ; codes natifs inchangés
    save_clean(df)
    ecrire_enrichissement_rome(bilan_rome, referentiel_rome)
    supprimees.to_csv(config.PROCESSED_DIR / "doublons_supprimes.csv", index=False, encoding="utf-8-sig")
    print(f"{len(brut):,} lignes brutes -> {len(df):,} offres propres")
    if len(supprimees):
        print("Lignes retirées par règle :")
        print(supprimees["regle_doublon"].value_counts().to_string())
    print(f"Salaire renseigné : {df['salaire_moyen'].notna().mean():.0%} des offres")
    absentes, illisibles = diagnostic_dates(brut)
    futures = offres_datees_dans_le_futur(df)
    rapport = config.PROCESSED_DIR / "rapport_nettoyage.md"
    rapport.write_text(rapport_nettoyage(brut, df, supprimees, absentes, illisibles, futures), encoding="utf-8")
    print(f"Rapport écrit : {rapport}")
    if absentes.any():
        print(f"Information : {int(absentes.sum())} ligne(s) brute(s) sans date dans la source.")
    if len(illisibles):
        exemples = ", ".join(f"« {v} »" for v in illisibles["date_publication"].astype(str).head(5))
        print(f"Attention : {len(illisibles)} date(s) écrite(s) dans la source mais illisible(s), "
              f"devenue(s) vide(s) à la conversion (gardée(s) sans date) : {exemples}")
    if len(futures):
        print(f"Attention : {len(futures)} offre(s) datée(s) dans le futur, gardée(s) telle(s) quelle(s) : "
              f"{', '.join(futures['id_offre'].head(5))}")


if __name__ == "__main__":
    main()
