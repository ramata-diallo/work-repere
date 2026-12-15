"""WORKREPÈRE — consultation et analyse des offres avec pagination."""
import math
import sys
from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, PyMongoError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "dashboard"))

from common import config, load_clean  # noqa: E402
from competences import competences_offre  # noqa: E402
from requetes import (  # noqa: E402
    COLONNES_PAGE, FILTRES, TAILLE_PAGE, completude, filtre_mongo, filtrer_fichier,
    indicateurs_fichier, indicateurs_mongo, options_fichier, options_mongo, page_fichier, page_mongo,
)

st.set_page_config(page_title="WORKREPÈRE", page_icon="🧭", layout="wide")


@st.cache_resource
def connexion(uri, base, collection):
    client = MongoClient(uri, serverSelectionTimeoutMS=2000, socketTimeoutMS=35_000)
    return client[base][collection]


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def choix_mongo(cle, _col):
    return options_mongo(_col)


@st.cache_data(ttl=60, max_entries=64, show_spinner=False)
def synthese_mongo(cle, filtre, _col):
    return indicateurs_mongo(_col, filtre)


@st.cache_data(ttl=60, max_entries=96, show_spinner=False)
def charger_page_mongo(cle, filtre, numero, _col):
    return page_mongo(_col, filtre, numero)


@st.cache_data(ttl=60, max_entries=3, show_spinner=False)
def charger_fichier(cle):
    df = load_clean()
    if "description" in df and "competences" not in df:
        # Compatibilité avec les fichiers locaux exportés avant la persistance des compétences.
        df["competences"] = df["description"].map(competences_offre)
    return df, options_fichier(df)


def signature_fichier():
    paths = (config.CLEAN_FILE, config.CLEAN_CSV)
    return tuple((str(path), path.stat().st_mtime_ns) for path in paths if path.is_file())


def actualiser():
    st.session_state["revision_manuelle"] = uuid4().hex
    st.session_state["page_offres"] = 1


def reinitialiser():
    for champ in (*FILTRES, "recherche_titre"):
        st.session_state.pop("filtre_" + champ, None)
    st.session_state["page_offres"] = 1


def changer_page(numero):
    st.session_state["page_offres"] = numero


def libelle_statut(valeur):
    if pd.isna(valeur):
        return "Indisponible"
    return "Couvre la date du fichier" if valeur else "Hors intervalle à la date du fichier"


def erreur_requete():
    st.error("MongoDB n’a pas terminé la requête. Actualise les données, puis réessaie.")
    st.stop()


st.title("WORKREPÈRE")
st.caption("Offres d’emploi, métiers, compétences, salaires et territoires.")
with st.sidebar:
    st.header("Filtres")
    st.button("Actualiser les données", on_click=actualiser)
    st.button("Réinitialiser les filtres", on_click=reinitialiser)

revision = st.session_state.get("revision_manuelle")
origine = "MongoDB"
try:
    collection = connexion(config.MONGO_URI, config.MONGO_DB, config.MONGO_COLLECTION)
    publication = collection.database["versions_offres"].find_one({"_id": collection.name}, {"version": 1})
    cle_mongo = (collection.full_name, publication.get("version") if publication else None, revision)
    options = choix_mongo(cle_mongo, collection)
    if not any(options.values()) and collection.find_one({}, {"_id": 1}) is None:
        origine = "fichier (MongoDB vide)"
except ConnectionFailure:
    origine = "fichier (MongoDB inaccessible)"
except PyMongoError:
    erreur_requete()

if origine != "MongoDB":
    st.warning(f"Source des données : {origine}. Lecture de l’export local.")
    try:
        cle_fichier = (signature_fichier(), revision)
        df, options = charger_fichier(cle_fichier)
    except (OSError, ValueError):
        st.error("Aucun export d’offres lisible. Génère les données avec le pipeline WORKREPÈRE.")
        st.stop()
else:
    st.caption("Source des données : MongoDB")

sources_disponibles = options["source"]
if sources_disponibles and all(s.startswith(("offres_sample", "site_partenaire_demo")) for s in sources_disponibles):
    st.info("Mode démonstration — données synthétiques.")

with st.sidebar:
    recherche = st.text_input("Rechercher dans les intitulés", max_chars=120, key="filtre_recherche_titre")
    choix = {}
    for champ, libelle in FILTRES.items():
        valeurs = options.get(champ, [])
        cle = "filtre_" + champ
        if cle in st.session_state:
            nettoye = [v for v in st.session_state[cle] if v in valeurs]
            if nettoye != st.session_state[cle]:
                st.session_state[cle] = nettoye
        choix[champ] = st.multiselect(
            libelle, valeurs, key=cle, disabled=not valeurs,
            format_func=libelle_statut if champ == "offre_active_au_fichier" else str,
        )

filtre = filtre_mongo(choix, recherche)
version = cle_mongo if origine == "MongoDB" else (origine, cle_fichier)
perimetre = (version, filtre)
if st.session_state.get("perimetre_offres") != perimetre:
    st.session_state["page_offres"] = 1
    st.session_state["perimetre_offres"] = perimetre

try:
    if origine == "MongoDB":
        stats = synthese_mongo(cle_mongo, filtre, collection)
    else:
        vue = filtrer_fichier(df, filtre)
        stats = indicateurs_fichier(vue)
except PyMongoError:
    erreur_requete()

sources = stats["sources"]


def renseignes(champ):
    return sum(r[champ] for r in sources)


def base_de_calcul(n, libelle="offres"):
    return f"{n:,} {libelle} sur {total:,}".replace(",", " ") + (f" ({n / total:.1%})" if total else "")


total = renseignes("total")
contrats = renseignes("contrat")
salaires = renseignes("salaire_moyen")
metiers_renseignes = renseignes("metier")
a, b, c, d = st.columns(4)
a.metric("Offres", f"{total:,}".replace(",", " "))
b.metric("Métiers distincts (source)", stats["metiers"][0]["n"] if metiers_renseignes else "—")
b.caption(base_de_calcul(metiers_renseignes, "offres avec métier fourni par la source"))
salaire = stats["salaire_median"]
c.metric("Salaire médian annuel", f"{salaire:,.0f} €".replace(",", " ") if salaire is not None else "—")
c.caption(base_de_calcul(salaires, "offres avec salaire"))
d.metric("Part de CDI", f"{renseignes('cdi') / contrats:.0%}" if contrats else "—")
d.caption(base_de_calcul(contrats, "offres au contrat connu"))


def serie_graphique(lignes, denominateur=None):
    serie = pd.Series({r["_id"]: r["n"] for r in lignes}, dtype="float64")
    return serie * 100 / denominateur if denominateur else serie


g1, g2 = st.columns(2)
with g1:
    st.subheader("Offres par métier (source)")
    if stats["top_metiers"]:
        st.bar_chart(serie_graphique(stats["top_metiers"]), horizontal=True)
        st.caption(base_de_calcul(metiers_renseignes, "offres avec métier fourni par la source"))
with g2:
    st.subheader("Compétences les plus demandées")
    if stats["competences"] and renseignes("description"):
        st.bar_chart(serie_graphique(stats["competences"], renseignes("description")), horizontal=True)
        st.caption("% des offres avec description · " + base_de_calcul(renseignes("description")))

metiers_rome = renseignes("metier_rome")
if stats.get("top_metiers_rome"):
    st.subheader("Offres par métier ROME (référentiel)")
    st.bar_chart(serie_graphique(stats["top_metiers_rome"]), horizontal=True)
    st.caption(f"{stats['metiers_rome'][0]['n'] if stats['metiers_rome'] else 0} métiers ROME distincts · "
               + base_de_calcul(metiers_rome, "offres avec métier ROME")
               + " · nomenclature ROME, distincte des métiers fournis par les sources")

if stats.get("top_metiers_rome_enrichis"):
    st.subheader("Offres par métier ROME déduit")
    st.bar_chart(serie_graphique(stats["top_metiers_rome_enrichis"]), horizontal=True)
    st.caption(f"{stats['metiers_rome_enrichis'][0]['n'] if stats['metiers_rome_enrichis'] else 0} métiers ROME distincts · "
               + base_de_calcul(stats["offres_rome_enrichi"][0]["n"] if stats.get("offres_rome_enrichi") else 0,
                                "offres avec métier ROME déduit")
               + " · déduit du métier fourni par la source grâce à une table de correspondance validée ;"
               + " jamais appliqué à une offre qui a déjà un code ROME natif")

g3, g4 = st.columns(2)
with g3:
    st.subheader("Villes")
    if stats["villes"]:
        st.bar_chart(serie_graphique(stats["villes"]), horizontal=True)
        st.caption(base_de_calcul(renseignes("ville"), "offres à la ville connue"))
with g4:
    st.subheader("Évolution mensuelle des offres")
    if stats["mois"]:
        st.line_chart(serie_graphique(stats["mois"]))
        st.caption(base_de_calcul(sum(row["n"] for row in stats["mois"]), "offres avec mois de publication"))

with st.expander("Complétude des données", expanded=True):
    st.dataframe(completude(sources), width="stretch", hide_index=True)
    if sources:
        st.caption("Couverture du métier par source · " + " · ".join(
            f"{r['_id'] or 'Source indisponible'} : {r['metier']:,} / {r['total']:,}".replace(",", " ")
            for r in sources
        ))

st.subheader("Offres")
if not total:
    st.info("Aucune offre ne correspond aux filtres.")
    st.stop()

derniere = math.ceil(total / TAILLE_PAGE)
page = min(st.session_state.get("page_offres", 1), derniere)
st.session_state["page_offres"] = page
p1, p2, p3, p4 = st.columns(4)
p1.button("Première", disabled=page <= 1, on_click=changer_page, args=(1,))
p2.button("Précédente", disabled=page <= 1, on_click=changer_page, args=(page - 1,))
p3.button("Suivante", disabled=page >= derniere, on_click=changer_page, args=(page + 1,))
p4.button("Dernière", disabled=page >= derniere, on_click=changer_page, args=(derniere,))
st.caption(f"Page {page} sur {derniere}")

try:
    documents = (charger_page_mongo(cle_mongo, filtre, page, collection)
                 if origine == "MongoDB" else page_fichier(vue, page))
except PyMongoError:
    erreur_requete()

if not documents:
    st.warning("Cette page est devenue vide. Actualise les données pour reprendre à la première page.")
    st.stop()
tableau = pd.DataFrame(documents).reindex(columns=COLONNES_PAGE)
tableau["date_publication"] = pd.to_datetime(tableau["date_publication"], errors="coerce").dt.strftime("%d/%m/%Y")
for col in ("salaire_min", "salaire_max"):
    tableau[col] = pd.to_numeric(tableau[col], errors="coerce").map(
        lambda x: None if pd.isna(x) else f"{x:,.0f} €".replace(",", " "))
if tableau["offre_active_au_fichier"].notna().any():
    tableau["offre_active_au_fichier"] = tableau["offre_active_au_fichier"].map(libelle_statut)
tableau = tableau.dropna(axis=1, how="all").rename(columns={"offre_active_au_fichier": "Statut à la date du fichier"})
st.dataframe(tableau, width="stretch", hide_index=True, column_config={
    "url_offre": st.column_config.LinkColumn("Annonce d'origine", display_text="Voir l'annonce"),
    "metier": "Métier (source)", "metier_rome": "Métier ROME",
    "metier_rome_enrichi": "Métier ROME déduit", "sous_source": "Partenaire",
})
