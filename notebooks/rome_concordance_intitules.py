"""Concordance lexicale entre les intitulés réels des offres et la fiche ROME de chaque libellé validé (lecture seule).

Pour chaque ligne validée de la table de correspondances, on compte la part des offres du libellé dont l'intitulé
(`titre`) contient au moins un terme discriminant de la fiche : libellé de la fiche et toutes ses appellations
officielles (ROME v62). Les termes génériques (agent, chargé, responsable, adjoint, technicien, service…) sont exclus ;
les mots sont comparés par leurs 5 premières lettres sans accents (animateur / animatrice → « anima »).

Ce taux est une AIDE à la décision, pas une preuve : un intitulé peut concorder sans employer le vocabulaire de la
fiche, et un mot commun peut concorder par hasard. Il sert à repérer les groupes d'offres hétérogènes avant de
propager un code à toutes les offres d'un libellé.

Usage : py -I notebooks/rome_concordance_intitules.py <offres_clean.parquet> <correspondances.csv> <sortie.csv>
"""
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "src")]
import config  # noqa: E402
import rome_referentiel  # noqa: E402

GENERIQUES = set("""agent agente charge chargee charges responsable responsables adjoint adjointe adjoints chef cheffe chefs
technicien technicienne techniciens assistant assistante assistants directeur directrice directeurs gestionnaire
conseiller conseillere mission missions service services poste postes public publique publics territorial territoriale
territoriaux cadre cadres principal principale superieur superieure niveau categorie collectivite collectivites
etablissement etablissements fonction fonctions travail metier metiers emploi activite activites general generale
operateur operatrice employe employee personnel referent referente coordinateur coordinatrice coordonnateur
coordonnatrice professionnel professionnelle specialise specialisee polyvalent polyvalente equipe expert experte
the and pour avec dans sans sur sous entre leur leurs mairie commune departement region centre""".split())
VIDES = set("de des du la le les en et ou au aux un une d l a h f".split())


def sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texte.lower()) if not unicodedata.combining(c))


def racines(texte: str) -> set:
    mots = re.findall(r"[a-z0-9]+", sans_accents(str(texte)))
    return {m[:5] for m in mots if len(m) >= 3 and m not in VIDES and m not in GENERIQUES}


def main(offres: Path, table: Path, sortie: Path) -> None:
    ref = rome_referentiel.charger(config.ROME_CSV_DIR)
    appellations = ref["appellations"]
    vocab = {}
    for code, fiche in ref["fiches"].iterrows():
        termes = racines(fiche["libelle_rome"])
        for lib in appellations.loc[appellations["code_rome"] == code, "libelle"]:
            termes |= racines(lib)
        vocab[code] = termes
    t = pd.read_csv(table, dtype=str, keep_default_na=False)
    t = t[t["statut_validation"] == "validee"]
    df = pd.read_parquet(offres, columns=["source", "metier", "titre"])
    lignes = []
    for r in t.itertuples():
        champ = "metier" if r.source == "choisir_service_public" else "titre"
        titres = df.loc[(df["source"] == r.source) & (df[champ] == r.libelle_source), "titre"].fillna("")
        concord = titres.map(lambda x: bool(racines(x) & vocab[r.code_rome]))
        lignes.append({"id_correspondance": r.id_correspondance, "libelle_source": r.libelle_source,
                       "code_rome": r.code_rome, "libelle_fiche_rome": r.libelle_fiche_rome, "nb_offres": len(titres),
                       "nb_concordants": int(concord.sum()),
                       "taux_concordance": round(float(concord.mean()) if len(titres) else 0.0, 4),
                       "exemples_non_concordants": " | ".join(titres[~concord].head(8).str.slice(0, 70))})
    res = pd.DataFrame(lignes).sort_values("taux_concordance")
    res.to_csv(sortie, index=False, encoding="utf-8-sig")
    print(f"{len(res)} libellés validés mesurés ; offres : {res.nb_offres.sum()}")
    for seuil in (0.5, 0.7, 0.8, 0.9):
        s = res[res.taux_concordance >= seuil]
        print(f"taux >= {seuil:.0%} : {len(s)} libellés, {s.nb_offres.sum()} offres")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
