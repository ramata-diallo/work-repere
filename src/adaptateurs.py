"""Adaptateurs par source : préparer les colonnes d'une source avant le renommage standard.

Un adaptateur sert quand renommer une colonne ne suffit pas : combiner deux colonnes,
fixer une valeur commune à toutes les offres, assembler un texte, choisir parmi
plusieurs colonnes possibles. Il reçoit le tableau brut d'UNE source et renvoie
un tableau dont les colonnes portent déjà les noms standard (titre, ville, etc.).

Une source sans adaptateur passe directement au renommage par config.COLUMN_MAP.
Pour ajouter une source : écrire sa fonction, puis l'inscrire dans ADAPTATEURS
sous le nom de source tiré du fichier (« <source>__<date>.<ext> »).
"""
import pandas as pd


def _colonne(df: pd.DataFrame, nom: str) -> pd.Series:
    """Texte d'une colonne, sans espaces autour ; case vide ou colonne absente = valeur manquante."""
    if nom not in df:
        return pd.Series(pd.NA, index=df.index, dtype="string")
    s = df[nom].astype("string").str.strip()
    return s.mask(s == "")


def _premiere_remplie(*colonnes: pd.Series) -> pd.Series:
    """Pour chaque ligne, la première valeur non vide parmi plusieurs colonnes."""
    resultat = colonnes[0]
    for suivante in colonnes[1:]:
        resultat = resultat.fillna(suivante)
    return resultat


def region_idf(df: pd.DataFrame, date_extraction=None) -> pd.DataFrame:
    """Offres d'emploi de la Région Île-de-France (source à confirmer, CSV « ; »).

    - ville : la commune du lycée pour un poste en lycée, sinon le lieu de travail du siège ;
    - code postal : celui du lycée, sinon celui lu dans l'adresse du lieu de travail ;
    - région : la même pour toutes les offres, puisque l'employeur est la Région ;
    - description : missions puis profil, dans leur version texte (sans HTML).
    """
    code_postal_adresse = _colonne(df, "Adresse lieu de travail").str.extract(r"\b(\d{5})\b")[0]
    missions = _colonne(df, "Vos Missions (format texte)")
    profil = _colonne(df, "Votre Profil (format texte)")

    sortie = pd.DataFrame(index=df.index)
    sortie["id_source"] = _colonne(df, "ref")
    sortie["titre"] = _colonne(df, "Titre du poste")
    sortie["entreprise"] = _colonne(df, "Nom de la collectivité")
    sortie["ville"] = _premiere_remplie(_colonne(df, "Commune du lycée"), _colonne(df, "Lieu de Travail"))
    sortie["code_postal"] = _premiere_remplie(_colonne(df, "Code postal du lycée"), code_postal_adresse)
    sortie["departement"] = _colonne(df, "Localisation")
    sortie["region"] = "Île-de-France"
    sortie["contrat"] = _colonne(df, "Type de contrat")
    sortie["date_publication"] = _colonne(df, "Date de mise en ligne")
    sortie["description"] = missions.str.cat(profil, sep="\n\n", na_rep="").str.strip()
    sortie["categorie"] = _colonne(df, "Catégorie")
    return sortie


def choisir_service_public(df: pd.DataFrame, date_extraction=None) -> pd.DataFrame:
    """Offres de la fonction publique publiées sur Choisir le Service Public (DGAFP, CSV « ; »).

    - entreprise : « Organisme de rattachement » (renseigné pour toutes les offres) ; la colonne
      « Employeur » n'est pas retenue : elle contient souvent un texte de présentation sur plusieurs lignes ;
    - ville : « Lieu d'affectation (sans géolocalisation) » ;
    - code postal : lu dans « Lieu d'affectation » (« … : 23320 Saint-Vaury »), sinon dans la colonne précédente ;
    - département : le code entre parenthèses de « Localisation du poste » (« Creuse (23) », « Cher (18 ) ») ;
    - date de publication : « Date de première publication » (complète, aucune date future) ; la
      « Date de vacance de l'emploi » n'est pas retenue (date de prise de poste, valeurs jusqu'en 2206) ;
    - offre_active_au_fichier (valeur DÉDUITE) : la date d'extraction appartient à l'intervalle
      inclusif entre le plus tardif des débuts disponibles et la fin par défaut.
    La région est déduite après adaptation, à partir du référentiel BMO.
    """
    lieu = _colonne(df, "Lieu d'affectation")
    lieu_simple = _colonne(df, "Lieu d'affectation (sans géolocalisation)")

    sortie = pd.DataFrame(index=df.index)
    sortie["id_source"] = _colonne(df, "Référence")
    sortie["titre"] = _colonne(df, "Intitulé du poste")
    sortie["metier"] = _colonne(df, "Métier")
    sortie["entreprise"] = _colonne(df, "Organisme de rattachement")
    sortie["ville"] = lieu_simple
    sortie["code_postal"] = _premiere_remplie(lieu.str.extract(r"\b(\d{5})\b")[0],
                                              lieu_simple.str.extract(r"\b(\d{5})\b")[0])
    sortie["departement"] = (_colonne(df, "Localisation du poste")
                             .str.extract(r"\(([0-9A-Za-z]{2,3})\s*\)\s*$")[0].str.upper())
    sortie["contrat"] = _colonne(df, "Nature de contrat")
    sortie["statut_emploi"] = _colonne(df, "Nature de l'emploi")
    sortie["versant"] = _colonne(df, "Versant")
    sortie["categorie"] = _colonne(df, "Catégorie")
    sortie["teletravail"] = _colonne(df, "Télétravail")
    sortie["date_publication"] = _colonne(df, "Date de première publication")
    sortie["date_debut_publication_defaut"] = _colonne(df, "Date de début de publication par défaut")
    sortie["date_fin_publication"] = _colonne(df, "Date de fin de publication par défaut")
    sortie["description"] = _colonne(df, "Compétences attendues")
    debut = lire_date_csp(sortie["date_publication"])
    debut_defaut_brut = sortie["date_debut_publication_defaut"]
    debut_defaut = lire_date_csp(debut_defaut_brut)
    fin_brute = sortie["date_fin_publication"]
    fin = lire_date_csp(fin_brute)
    incoherente = fin.lt(debut) | fin.lt(debut_defaut)
    sortie["qualite_date_fin_publication"] = (pd.Series("lisible", index=df.index, dtype="string")
                                             .mask(fin.isna(), "illisible")
                                             .mask(fin_brute.isna(), "absente")
                                             .mask(incoherente, "incohérente"))
    extraction = pd.Timestamp(date_extraction) if date_extraction is not None else pd.NaT
    debut_defaut_valide = debut_defaut_brut.isna() | debut_defaut.notna()
    intervalle_valide = debut.notna() & debut_defaut_valide & fin.notna() & ~incoherente & pd.notna(extraction)
    commencee = debut.le(extraction) & (debut_defaut_brut.isna() | debut_defaut.le(extraction))
    sortie["offre_active_au_fichier"] = (commencee & fin.ge(extraction)).astype("boolean").where(intervalle_valide)
    return sortie


def lire_date_csp(texte: pd.Series) -> pd.Series:
    """Lit les dates françaises et ISO sans interpréter un jour invalide comme un mois."""
    francais = pd.to_datetime(texte, format="%d/%m/%Y", errors="coerce")
    iso = pd.to_datetime(texte.where(francais.isna()), format="%Y-%m-%d", errors="coerce")
    return francais.fillna(iso)


# nom de la source (tiré du nom de fichier) -> fonction d'adaptation
ADAPTATEURS = {
    "region_idf": region_idf,
    "choisir_service_public": choisir_service_public,
}

# Sources volumineuses lues par morceaux (pandas, moteur C) plutôt qu'en une fois :
# chaque morceau est adapté (seules les colonnes utiles sont gardées) avant l'assemblage.
# Mesure du 26/11 sur 145 Mo : pic de mémoire de lecture 168 Mo par morceaux, contre 981 Mo en une fois.
LECTURE_PAR_MORCEAUX = {
    "choisir_service_public": {"sep": ";", "lignes_par_morceau": 50_000},
}

# Champs dont la valeur est DÉDUITE par un adaptateur, et non lue dans le fichier source.
# Ils sont comptés à part dans la complétude, pour qu'un taux de 100 % obtenu par déduction
# ne soit pas confondu avec un champ réellement renseigné par la source.
# source -> {champ: {"provenance": ..., "regle": ...}}
CHAMPS_DEDUITS = {
    "region_idf": {
        "code_rome_enrichi": {
            "provenance": "referentiels/correspondances_rome.csv (table figée) et ROME 4.0 version 62 (France Travail)",
            "regle": "code de fiche ROME attribué au libellé titre (champ titre ; la source n'a pas de champ métier) de la source lorsque la correspondance est au statut "
                     "« validee » (méthode et confiance dans methode_rome_enrichi, confiance_rome_enrichi) ; vide si "
                     "libellé générique, ambigu, rejeté ou non résolu. Le code natif code_rome n'est jamais modifié",
        },
        "metier_rome_enrichi": {
            "provenance": "261014-rome_arboprincipale-octobre-2026.xlsx (arborescence principale du ROME)",
            "regle": "libellé officiel de la fiche dont le code est code_rome_enrichi ; vide sinon",
        },
        "region": {
            "provenance": "adaptateur region_idf (src/adaptateurs.py)",
            "regle": "valeur fixe « Île-de-France » attribuée à toutes les offres de la source : "
                     "le fichier ne contient aucune colonne région, et toutes ses offres ont pour employeur "
                     "la Région Île-de-France (colonne « Nom de la collectivité », une seule valeur)",
        },
    },
    "choisir_service_public": {
        "code_rome_enrichi": {
            "provenance": "referentiels/correspondances_rome.csv (table figée) et ROME 4.0 version 62 (France Travail)",
            "regle": "code de fiche ROME attribué au libellé métier (champ metier) de la source lorsque la correspondance est au statut "
                     "« validee » (méthode et confiance dans methode_rome_enrichi, confiance_rome_enrichi) ; vide si "
                     "libellé générique, ambigu, rejeté ou non résolu. Le code natif code_rome n'est jamais modifié",
        },
        "metier_rome_enrichi": {
            "provenance": "261014-rome_arboprincipale-octobre-2026.xlsx (arborescence principale du ROME)",
            "regle": "libellé officiel de la fiche dont le code est code_rome_enrichi ; vide sinon",
        },
        "region": {
            "provenance": "Base-open-data-BMO-2026.xlsx, feuille BMO_2026_open_data (France Travail)",
            "regle": "correspondance unique Dept → NOM_REG sur le code extrait de Localisation du poste ; "
                     "vide si le référentiel, le code ou la correspondance est indisponible",
        },
        "offre_active_au_fichier": {
            "provenance": "adaptateur choisir_service_public (src/adaptateurs.py)",
            "regle": "vrai si la date d'extraction est comprise entre le plus tardif de la première publication "
                     "et du début par défaut (si présent), et la fin par défaut, bornes incluses ; vide si "
                     "première publication ou fin manquante, date illisible ou bornes incohérentes",
        },
    },
    "la_bonne_alternance": {
        "contrat": {
            "provenance": "lecteur la_bonne_alternance (src/la_bonne_alternance.py)",
            "regle": "« Alternance » pour toute offre dont contract.type contient Apprentissage et/ou "
                     "Professionnalisation ; le détail collecté est conservé dans contrat_detail",
        },
        "offre_active_au_fichier": {
            "provenance": "lecteur la_bonne_alternance, date de référence lastUpdate du manifeste de collecte",
            "regle": "vrai si le statut collecté est « Active » et si lastUpdate est compris entre la création et "
                     "l'expiration (bornes incluses) ; faux si le statut n'est pas « Active » ; vide si statut ou "
                     "date manquant, illisible ou incohérent. Statut à la date du fichier, pas en temps réel",
        },
        "region": {
            "provenance": "Base-open-data-BMO-2026.xlsx, feuille BMO_2026_open_data (France Travail)",
            "regle": "correspondance Dept → NOM_REG sur le département extrait du code postal ; pour un code postal "
                     "20xxx (département 2A/2B indéterminé), région déduite seulement si 2A et 2B mènent à la même "
                     "région du référentiel ; vide sinon",
        },
        "metier_rome": {
            "provenance": "261014-rome_arboprincipale-octobre-2026.xlsx (arborescence principale du ROME, France Travail)",
            "regle": "libellé de la fiche ROME dont le code est exactement le code collecté (offer.rome_codes, un seul "
                     "code) ; vide si code absent, multiple ou inconnu du référentiel",
        },
    },
}

# Champs SANS OBJET pour une source (et non « indisponibles ») : exclus du dénominateur de la complétude.
# source -> {champ: raison}
CHAMPS_NON_APPLICABLES = {
    "choisir_service_public": {"sous_source": "source sans partenaire de diffusion"},
    "region_idf": {"sous_source": "source sans partenaire de diffusion"},
    "la_bonne_alternance": {
        "statut_emploi": "notion de la fonction publique (titulaire, contractuel)",
        "versant": "notion de la fonction publique",
        "categorie": "notion de la fonction publique (A, B, C)",
    },
}


def adapter(df: pd.DataFrame, source: str, date_extraction=None) -> pd.DataFrame:
    """Applique l'adaptateur de la source s'il existe ; sinon renvoie le tableau tel quel.

    date_extraction : date du fichier (tirée de son nom), pour les champs qui en dépendent.
    """
    fonction = ADAPTATEURS.get(source)
    return fonction(df, date_extraction=date_extraction) if fonction else df
