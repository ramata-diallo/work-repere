"""WORKREPÈRE — interface de recherche et d'exploration des offres (Streamlit).

Les offres sont lues dans MongoDB (base de la plateforme). Si MongoDB est
inaccessible, l'application lit le fichier d'offres propres et l'indique à l'écran.

Lancement (après la pipeline) :
    streamlit run dashboard/app.py
Démo sur l'échantillon :
    python run_pipeline.py --sample --skip-load
    WR_PROCESSED_DIR=data/processed/sample streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from common import load_offres, taux_de_completude  # noqa: E402
from competences import competences_offre, extraire_competences  # noqa: E402

st.set_page_config(page_title="WORKREPÈRE", page_icon="🧭", layout="wide")


@st.cache_data
def charger() -> tuple[pd.DataFrame, str]:
    df, origine = load_offres()            # MongoDB d'abord, fichier en secours
    if "description" in df:
        df["competences"] = df["description"].map(competences_offre)
    return df, origine


try:
    df, origine = charger()
except FileNotFoundError:
    st.error("Aucune donnée trouvée (ni MongoDB, ni fichier). Lance d'abord : python run_pipeline.py")
    st.stop()

# --- En-tête ---------------------------------------------------------------
st.title("WORKREPÈRE")
st.caption("Le marché de l'emploi, lisible en un coup d'œil : métiers, compétences, salaires et territoires qui recrutent.")

# Bandeaux d'information sur l'origine des données
if "source" in df and df["source"].astype(str).str.startswith("offres_sample").all():
    st.info("Mode démonstration — les données présentées sont synthétiques et ne représentent pas le marché réel de l'emploi.")
if origine == "fichier (MongoDB vide)":
    st.warning("La base MongoDB est vide : les offres sont lues depuis le fichier d'offres propres. "
               "Lance le pipeline sans --skip-load pour remplir la base.")
elif origine == "fichier (MongoDB inaccessible)":
    st.warning("MongoDB est inaccessible : les offres sont lues depuis le fichier d'offres propres.")
st.caption(f"Source des données : {origine}")

# --- Filtres -----------------------------------------------------------------
with st.sidebar:
    st.header("Filtres")
    recherche = st.text_input("Rechercher un métier ou une compétence")
    def choix(col, label):
        return st.multiselect(label, sorted(df[col].dropna().unique())) if col in df else []
    metiers = choix("titre", "Métier")
    villes = choix("ville", "Ville")
    contrats = choix("contrat", "Type de contrat")

vue = df.copy()
if metiers: vue = vue[vue["titre"].isin(metiers)]
if villes: vue = vue[vue["ville"].isin(villes)]
if contrats: vue = vue[vue["contrat"].isin(contrats)]
if recherche:
    q = recherche.lower()
    masque = vue["titre"].str.lower().str.contains(q, na=False)
    if "description" in vue:
        masque |= vue["description"].str.lower().str.contains(q, na=False)
    vue = vue[masque]

# --- Indicateurs ---------------------------------------------------------------
# Chaque indicateur affiche son dénominateur : un chiffre calculé sur 5 offres sur 144
# ne se lit pas comme un chiffre calculé sur 144 offres.
total = len(vue)


def renseignees(col):
    """Masque des offres où le champ est renseigné (aucune si la colonne manque)."""
    if col not in vue:
        return pd.Series(False, index=vue.index)
    valeurs = vue[col].astype("string").str.strip()
    return valeurs.notna() & (valeurs != "")


def base_de_calcul(n, quoi="offres"):
    return f"calculé sur {n} {quoi} sur {total}" + (f" ({n / total:.0%})" if total else "")


c1, c2, c3, c4 = st.columns(4)
c1.metric("Offres", f"{total:,}".replace(",", " "))
c2.metric("Métiers distincts", vue["titre"].nunique() if "titre" in vue else "—")

avec_salaire = renseignees("salaire_moyen")
salaires = pd.to_numeric(vue.loc[avec_salaire, "salaire_moyen"], errors="coerce") if avec_salaire.any() else pd.Series(dtype=float)
c3.metric("Salaire médian annuel", f"{salaires.median():,.0f} €".replace(",", " ") if len(salaires) else "—")
c3.caption(base_de_calcul(int(avec_salaire.sum()), "offres avec salaire"))

contrat_connu = renseignees("contrat")
if contrat_connu.any():
    c4.metric("Part de CDI", f"{(vue.loc[contrat_connu, 'contrat'] == 'CDI').mean():.0%}")
else:
    c4.metric("Part de CDI", "—")
c4.caption(base_de_calcul(int(contrat_connu.sum()), "offres au contrat connu"))

# --- Graphiques -----------------------------------------------------------------
g1, g2 = st.columns(2)
with g1:
    st.subheader("Métiers qui recrutent le plus")
    if "titre" in vue:
        st.bar_chart(vue["titre"].value_counts().head(10), horizontal=True)
        st.caption("Nombre d'offres — " + base_de_calcul(int(renseignees("titre").sum())))
with g2:
    st.subheader("Compétences les plus demandées")
    if "description" in vue and len(vue):
        comp = extraire_competences(vue["description"]).head(10).set_index("competence")["part_pct"]
        st.bar_chart(comp, horizontal=True)
        st.caption("% des offres qui citent la compétence — "
                   + base_de_calcul(int(renseignees("description").sum()), "offres avec description"))

g3, g4 = st.columns(2)
with g3:
    st.subheader("Villes")
    if "ville" in vue:
        st.bar_chart(vue["ville"].value_counts().head(10), horizontal=True)
        st.caption("Nombre d'offres — " + base_de_calcul(int(renseignees("ville").sum()), "offres à la ville connue"))
with g4:
    st.subheader("Évolution mensuelle des offres")
    if "mois" in vue:
        st.line_chart(vue["mois"].value_counts().sort_index())
        st.caption("Nombre d'offres par mois de publication — "
                   + base_de_calcul(int(renseignees("mois").sum()), "offres datées"))

# --- Complétude des données ---------------------------------------------------
with st.expander("Complétude des données : sur combien d'offres chaque indicateur est-il calculé ?",
                 expanded=True):
    completude = taux_de_completude(vue)
    st.dataframe(completude[["libelle", "nb_offres_renseignees", "nb_offres_collectees", "nb_offres_deduites",
                             "nb_offres_total", "taux_pct", "taux_collecte_pct", "origine"]]
                 .rename(columns={"libelle": "Champ", "nb_offres_renseignees": "Offres renseignées",
                                  "nb_offres_collectees": "dont collectées", "nb_offres_deduites": "dont déduites",
                                  "nb_offres_total": "Offres au total", "taux_pct": "Taux (%)",
                                  "taux_collecte_pct": "Taux collecté (%)", "origine": "Origine"}),
                 width="stretch", hide_index=True)
    st.caption("Un indicateur calculé sur un champ peu rempli est fragile : à interpréter avec prudence. "
               "« Taux collecté » ne compte que les valeurs présentes dans la source.")
    for _, ligne in completude[completude["nb_offres_deduites"] > 0].iterrows():
        st.caption(f"Valeur déduite — {ligne['libelle']} : {ligne['regle_deduction']}.")

# --- Liste des offres ---------------------------------------------------------
st.subheader("Offres")
colonnes = [c for c in ["titre", "entreprise", "ville", "contrat", "salaire_min", "salaire_max", "date_publication", "competences"] if c in vue]
# Mise en forme pour l'affichage uniquement : les données utilisées dans les calculs ne changent pas
tableau = vue[colonnes].copy()
if "date_publication" in tableau:
    tableau["date_publication"] = pd.to_datetime(tableau["date_publication"], errors="coerce").dt.strftime("%d/%m/%Y").fillna("—")
for col in ["salaire_min", "salaire_max"]:
    if col in tableau:
        tableau[col] = pd.to_numeric(tableau[col], errors="coerce").map(
            lambda x: "—" if pd.isna(x) else f"{x:,.0f} €".replace(",", " "))
st.dataframe(tableau, width="stretch", hide_index=True)
