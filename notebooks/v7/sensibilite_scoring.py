"""Analyse de sensibilité du score V7 : moteur V7.3 (audité, copie de sauvegarde) contre V7.3.1 (corrigé), sur des
cas contrôlés reprenant ceux de l'audit indépendant (métier exact, profil « Python »).

    py notebooks/v7/sensibilite_scoring.py   → docs/preuves_v7/sensibilite_scoring.csv

Aucun accès aux données : contexte synthétique, résultats exactement reproductibles.
"""
import csv
import importlib.util
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "src"), str(RACINE)]
from v7 import moteur as nouveau  # noqa: E402

SAUVEGARDE = RACINE / ".claude" / "sauvegardes" / "v7.3_avant_correctifs_2026-12-17" / "fichiers" / "src" / "v7" / "moteur.py"


def charger_ancien():
    spec = importlib.util.spec_from_file_location("v7.moteur_v73", SAUVEGARDE)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m              # requis par dataclasses pendant l'exécution du module
    spec.loader.exec_module(m)
    return m


# (nom, entrée d'index (code, origine, observées, couverture[, modalités]), fiche ROME, profil)
CAS = [
    ("A aucune information (ni description ni fiche)", (None, "absent", (), "intitule_seul"), {}, ("PY",)),
    ("B fiche ROME citant seulement SQL, sans description", ("M1811", "natif", (), "rome_sans_description"), {"M1811": {"SQL"}}, ("PY",)),
    ("C fiche ROME citant Python, sans description", ("M1811", "natif", (), "rome_sans_description"), {"M1811": {"PY"}}, ("PY",)),
    ("D description citant Python", ("M1811", "natif", ("PY",), "description_et_rome"), {}, ("PY",)),
    ("E description ne citant pas Python (cite SQL)", ("M1811", "natif", ("SQL",), "description_et_rome"), {}, ("PY",)),
    ("F intitulé seul avec une notion étrangère (SQL)", (None, "absent", ("SQL",), "intitule_seul"), {}, ("PY",)),
    ("G Python facultatif dans la description", ("M1811", "natif", ("PY",), "description_seule", {"PY": ("facultatif", "alias")}), {}, ("PY",)),
    ("H Python trouvé seulement par forme nominale", ("M1811", "natif", ("PY",), "description_seule", {"PY": ("mentionne", "nominale")}), {}, ("PY",)),
    ("I profil Python répété 4 fois, description citant Python", ("M1811", "natif", ("PY",), "description_et_rome"), {}, ("PY",) * 4),
    ("J profil Python + SQL, fiche SQL seulement", ("M1811", "natif", (), "rome_sans_description"), {"M1811": {"SQL"}}, ("PY", "SQL")),
]


def evaluer(m, entree, rome, comps):
    ctx = m.Contexte(offres={"x": entree if m is nouveau else entree[:4]}, types={"PY": "savoir", "SQL": "savoir"},
                     libelles={"PY": "Python", "SQL": "SQL"}, rome=rome, appellations={("data", "engineer"): {"M1811"}})
    p = m.ProfilV7(metier="data engineer", competences=comps)
    return m.evaluer(p, {"id_offre": "x", "titre": "Data engineer", "offre_active_au_fichier": True}, ctx, {"M1811"}, set())


def main():
    ancien = charger_ancien()
    lignes = []
    for nom, entree, rome, comps in CAS:
        a, n = evaluer(ancien, entree, rome, comps), evaluer(nouveau, entree, rome, comps)
        lignes.append({"cas": nom, "score_v73": a.score_ajuste, "competences_v73": a.details.get("competences"),
                       "couverture_v73": a.couverture, "score_v731": n.score_ajuste,
                       "competences_v731": n.details.get("competences"), "couverture_v731": n.couverture,
                       "non_verifiables_v731": ",".join(n.competences_non_verifiables),
                       "non_mentionnees_v731": ",".join(n.competences_non_mentionnees)})
        print(f"{nom:62} V7.3 {a.score_ajuste:6.1f}  V7.3.1 {n.score_ajuste:6.1f}")
    sortie = RACINE / "docs" / "preuves_v7" / "sensibilite_scoring.csv"
    with open(sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]), delimiter=";")
        w.writeheader()
        w.writerows(lignes)


if __name__ == "__main__":
    main()
