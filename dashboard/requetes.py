"""Requêtes bornées du tableau de bord et calculs équivalents en mode fichier."""
import re
from statistics import median

import pandas as pd

from common import CHAMPS_COMPLETUDE, CHAMPS_DEDUITS, CHAMPS_NON_APPLICABLES

FILTRES = {
    "source": "Source",
    "region": "Région",
    "departement": "Département",
    "ville": "Ville",
    "contrat": "Type de contrat",
    "metier": "Métier (source)",
    "metier_rome": "Métier ROME",
    "metier_rome_enrichi": "Métier ROME déduit (libellé validé)",
    "competences": "Compétence",
    "versant": "Versant",
    "offre_active_au_fichier": "Statut à la date du fichier",
}
COLONNES_PAGE = [
    "titre", "metier", "metier_rome", "metier_rome_enrichi", "entreprise", "ville", "contrat", "salaire_min", "salaire_max",
    "date_publication", "competences", "source", "sous_source", "region", "departement", "versant",
    "offre_active_au_fichier", "url_offre",
]
TRI = [("date_publication", -1), ("id_offre", 1)]
TAILLE_PAGE = 50
DELAI_MS = 30_000


def filtre_mongo(choix, recherche):
    """Construit une requête à partir de dimensions déclarées et d'une recherche littérale."""
    filtre = {}
    for champ in FILTRES:
        typ = bool if champ == "offre_active_au_fichier" else str
        valeurs = [v for v in choix.get(champ, ()) if isinstance(v, typ) and v != ""]
        if valeurs:
            filtre[champ] = {"$in": valeurs}
    if recherche.strip():
        filtre["titre"] = {"$regex": re.escape(recherche.strip()[:120]), "$options": "i"}
    return filtre


def filtrer_fichier(df, filtre):
    masque = pd.Series(True, index=df.index)
    for champ, condition in filtre.items():
        valeurs = df.get(champ, pd.Series(pd.NA, index=df.index, dtype="object"))
        if champ == "competences":
            recherchees = set(condition["$in"])
            masque &= valeurs.map(lambda liste: isinstance(liste, list) and not recherchees.isdisjoint(liste))
        elif "$in" in condition:
            masque &= valeurs.isin(condition["$in"])
        else:
            masque &= valeurs.astype("string").str.contains(condition["$regex"], case=False, na=False)
    return df.loc[masque]


def present(champ):
    valeur = "$" + champ
    return {"$cond": [
        {"$eq": [{"$type": valeur}, "string"]},
        {"$ne": [{"$trim": {"input": valeur}}, ""]},
        {"$ne": [{"$ifNull": [valeur, None]}, None]},
    ]}


def options_mongo(col):
    facets = {champ: [
        {"$match": {"$expr": present(champ)}},
        {"$group": {"_id": "$" + champ}},
        {"$sort": {"_id": 1}},
    ] for champ in FILTRES}
    facets["competences"].insert(0, {"$unwind": "$competences"})
    projection = {champ: 1 for champ in FILTRES} | {"_id": 0}
    resultat = next(col.aggregate([{"$project": projection}, {"$facet": facets}], maxTimeMS=DELAI_MS))
    return {champ: [r["_id"] for r in lignes] for champ, lignes in resultat.items()}


def options_fichier(df):
    options = {}
    for champ in FILTRES:
        valeurs = df.get(champ, pd.Series(dtype="object"))
        if champ == "competences":
            valeurs = valeurs.explode()
        options[champ] = sorted(valeurs.dropna().loc[lambda s: s.astype(str).str.strip().ne("")].unique().tolist())
    return options


def groupes_mongo(champ, limite=None):
    etapes = [{"$match": {"$expr": present(champ)}},
              {"$group": {"_id": "$" + champ, "n": {"$sum": 1}}}]
    if limite:
        etapes += [{"$sort": {"n": -1, "_id": 1}}, {"$limit": limite}]
    else:
        etapes += [{"$sort": {"_id": 1}}]
    return etapes


def indicateurs_mongo(col, filtre):
    # metier_rome_enrichi : champ déduit, hors complétude (les indicateurs historiques restent inchangés)
    projection = dict.fromkeys([*CHAMPS_COMPLETUDE, "source", "mois", "competences", "metier_rome_enrichi"], 1) | {"_id": 0}
    for champ in ("titre", "description"):
        projection[champ] = {"$cond": [present(champ), True, None]}
    comptes = {"_id": "$source", "total": {"$sum": 1},
               "cdi": {"$sum": {"$cond": [{"$eq": ["$contrat", "CDI"]}, 1, 0]}}}
    comptes |= {champ: {"$sum": {"$cond": [present(champ), 1, 0]}} for champ in CHAMPS_COMPLETUDE}
    metiers = groupes_mongo("metier")
    facets = {
        "sources": [{"$group": comptes}, {"$sort": {"_id": 1}}],
        "metiers": metiers + [{"$count": "n"}],
        "top_metiers": groupes_mongo("metier", 10),
        "metiers_rome": groupes_mongo("metier_rome") + [{"$count": "n"}],
        "top_metiers_rome": groupes_mongo("metier_rome", 10),
        "metiers_rome_enrichis": groupes_mongo("metier_rome_enrichi") + [{"$count": "n"}],
        "top_metiers_rome_enrichis": groupes_mongo("metier_rome_enrichi", 10),
        "offres_rome_enrichi": [{"$match": {"metier_rome_enrichi": {"$nin": [None, ""]}}}, {"$count": "n"}],
        "villes": groupes_mongo("ville", 10),
        "mois": groupes_mongo("mois"),
        "competences": [{"$unwind": "$competences"}, *groupes_mongo("competences", 10)],
    }
    pipeline = [{"$match": filtre}] if filtre else []
    pipeline += [{"$project": projection}, {"$facet": facets}]
    resultat = next(col.aggregate(pipeline, maxTimeMS=DELAI_MS))
    salaries = sum(r["salaire_moyen"] for r in resultat["sources"])
    resultat["salaire_median"] = None
    if salaries:
        requete = filtre | {"salaire_moyen": {"$type": "number"}}
        centre = col.find(requete, {"_id": 0, "salaire_moyen": 1}, max_time_ms=DELAI_MS).sort(
            "salaire_moyen", 1).skip((salaries - 1) // 2).limit(2 - salaries % 2)
        valeurs = [r["salaire_moyen"] for r in centre]
        if len(valeurs) == 2 - salaries % 2:
            resultat["salaire_median"] = median(valeurs)
    return resultat


def groupes_fichier(valeurs, limite=None):
    effectifs = valeurs.dropna()
    effectifs = effectifs.loc[effectifs.astype(str).str.strip().ne("")].value_counts()
    if limite:
        effectifs = effectifs.sort_index().sort_values(ascending=False, kind="stable").head(limite)
    else:
        effectifs = effectifs.sort_index()
    return [{"_id": valeur, "n": int(n)} for valeur, n in effectifs.items()]


def indicateurs_fichier(vue):
    def colonne(champ):
        return vue.get(champ, pd.Series(dtype="object"))

    sources = []
    for source, lignes in vue.groupby(vue.get("source", pd.Series(None, index=vue.index)), dropna=False):
        comptes = {"_id": None if pd.isna(source) else source, "total": len(lignes)}
        comptes["cdi"] = int(lignes["contrat"].eq("CDI").sum()) if "contrat" in lignes else 0
        for champ in CHAMPS_COMPLETUDE:
            valeurs = lignes.get(champ, pd.Series(dtype="object")).astype("string").str.strip()
            comptes[champ] = int((valeurs.notna() & valeurs.ne("")).sum())
        sources.append(comptes)
    salaires = pd.to_numeric(colonne("salaire_moyen"), errors="coerce").dropna()
    return {
        "sources": sources,
        "metiers": [{"n": len(groupes_fichier(colonne("metier")))}],
        "top_metiers": groupes_fichier(colonne("metier"), 10),
        "metiers_rome": [{"n": len(groupes_fichier(colonne("metier_rome")))}],
        "top_metiers_rome": groupes_fichier(colonne("metier_rome"), 10),
        "metiers_rome_enrichis": [{"n": len(groupes_fichier(colonne("metier_rome_enrichi")))}],
        "top_metiers_rome_enrichis": groupes_fichier(colonne("metier_rome_enrichi"), 10),
        "offres_rome_enrichi": [{"n": int(colonne("metier_rome_enrichi").astype("string").str.strip().fillna("").ne("").sum())}],
        "villes": groupes_fichier(colonne("ville"), 10),
        "mois": groupes_fichier(colonne("mois")),
        "competences": groupes_fichier(colonne("competences").explode(), 10),
        "salaire_median": float(salaires.median()) if len(salaires) else None,
    }


def page_mongo(col, filtre, numero):
    projection = dict.fromkeys([*COLONNES_PAGE, "id_offre"], 1) | {"_id": 0}
    curseur = col.find(filtre, projection, max_time_ms=DELAI_MS)
    return list(curseur.sort(TRI).skip((numero - 1) * TAILLE_PAGE).limit(TAILLE_PAGE))


def page_fichier(vue, numero):
    champs = [(champ, sens == 1) for champ, sens in TRI if champ in vue]
    if champs:
        colonnes, croissant = zip(*champs)
        vue = vue.sort_values(list(colonnes), ascending=list(croissant), na_position="last")
    debut = (numero - 1) * TAILLE_PAGE
    return vue.iloc[debut:debut + TAILLE_PAGE].reindex(columns=COLONNES_PAGE).to_dict("records")


def completude(sources):
    """Complétude par champ : le dénominateur exclut les offres des sources où le champ est sans objet."""
    total = sum(r["total"] for r in sources)
    lignes = []
    for champ, libelle in CHAMPS_COMPLETUDE.items():
        sans_objet = [r for r in sources if champ in CHAMPS_NON_APPLICABLES.get(r["_id"], {})]
        applicables = total - sum(r["total"] for r in sans_objet)
        trouvees = sum(r[champ] for r in sources if r not in sans_objet)
        regles = [(r["_id"], CHAMPS_DEDUITS.get(r["_id"], {}).get(champ), r[champ]) for r in sources]
        deduites = sum(n for _, regle, n in regles if regle)
        details = " | ".join(f"{source} : {regle['regle']} ({regle['provenance']})"
                             for source, regle, n in regles if regle and n)
        lignes.append({"Champ": libelle, "Offres renseignées": trouvees, "dont collectées": trouvees - deduites,
                       "dont déduites": deduites, "Indisponibles": applicables - trouvees,
                       "Sans objet": total - applicables, "Offres concernées": applicables,
                       "Taux (%)": round(100 * trouvees / applicables, 1) if applicables else None,
                       "Règle de déduction": details,
                       "Sans objet pour": " | ".join(f"{r['_id']} : {CHAMPS_NON_APPLICABLES[r['_id']][champ]}"
                                                     for r in sans_objet)})
    return pd.DataFrame(lignes)
