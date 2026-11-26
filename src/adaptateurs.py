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


def region_idf(df: pd.DataFrame) -> pd.DataFrame:
    """Offres d'emploi de la Région Île-de-France (data.iledefrance.fr, CSV « ; »).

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
    sortie["categorie_fonction_publique"] = _colonne(df, "Catégorie")
    return sortie


# nom de la source (tiré du nom de fichier) -> fonction d'adaptation
ADAPTATEURS = {
    "region_idf": region_idf,
}

# Champs dont la valeur est DÉDUITE par un adaptateur, et non lue dans le fichier source.
# Ils sont comptés à part dans la complétude, pour qu'un taux de 100 % obtenu par déduction
# ne soit pas confondu avec un champ réellement renseigné par la source.
# source -> {champ: {"provenance": ..., "regle": ...}}
CHAMPS_DEDUITS = {
    "region_idf": {
        "region": {
            "provenance": "adaptateur region_idf (src/adaptateurs.py)",
            "regle": "valeur fixe « Île-de-France » attribuée à toutes les offres de la source : "
                     "le fichier ne contient aucune colonne région, et toutes ses offres ont pour employeur "
                     "la Région Île-de-France (colonne « Nom de la collectivité », une seule valeur)",
        },
    },
}


def adapter(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """Applique l'adaptateur de la source s'il existe ; sinon renvoie le tableau tel quel."""
    fonction = ADAPTATEURS.get(source)
    return fonction(df) if fonction else df
