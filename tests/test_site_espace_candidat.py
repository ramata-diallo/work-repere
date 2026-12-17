"""Contrôles statiques de l'espace candidat de démonstration du site (sans navigateur ni API).

Ils vérifient les règles du parcours candidat : rubriques candidates fonctionnelles (plus de « Bientôt »),
stockage local réservé au module de démonstration, mention de disponibilité près du bouton de candidature,
candidatures présentées comme simulées, sélecteur de secteur en liste déroulante.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site" / "static" / "js"


def lire(relatif: str) -> str:
    return (SITE / relatif).read_text(encoding="utf-8")


def test_menu_candidat_sans_rubrique_bientot():
    layout = lire("layout.js")
    menu = layout.split("const MENU_CANDIDAT = [", 1)[1].split("];", 1)[0]
    assert '"bientot"' not in menu
    for route in ("#/candidat/favoris", "#/candidat/candidatures", "#/candidat/profil", "#/candidat/cv", "#/candidat/aide"):
        assert f'"{route}"' in menu


def test_routes_de_l_espace_candidat():
    app = lire("app.js")
    assert "profil|cv|favoris|candidatures|aide" in app
    assert (SITE / "pages" / "espace.js").is_file()


def test_stockage_local_reserve_au_module_de_demonstration():
    acces = re.compile(r"(localStorage|sessionStorage|indexedDB)\.")
    utilisateurs = sorted(p.relative_to(SITE).as_posix() for p in SITE.rglob("*.js") if acces.search(p.read_text(encoding="utf-8")))
    assert utilisateurs == ["demo.js"]


def test_profils_fictifs_lies_aux_quatre_cv():
    demo = lire("demo.js")
    codes = re.findall(r"^  (cv0\d): \{", demo, flags=re.M)
    assert codes == ["cv01", "cv02", "cv03", "cv04"]
    assert "@" not in demo.split("PROFILS_FICTIFS", 1)[1].split("};", 1)[0]   # aucune coordonnée recopiée


def test_mention_de_disponibilite_pres_du_bouton_de_candidature():
    phrase = "La disponibilité de cette annonce est à confirmer sur le site du recruteur."
    assert phrase in lire("libelles.js")
    offre = lire("pages/offre.js")
    assert "MENTION_DISPONIBILITE" in offre
    assert offre.index("lienOriginal(o, { principal: true })") < offre.index("MENTION_DISPONIBILITE}")


def test_candidatures_presentees_comme_simulees():
    espace = lire("pages/espace.js")
    assert "Candidatures simulées" in espace
    assert "Aucune candidature n'est transmise" in espace
    statuts = lire("demo.js").split("STATUTS_CANDIDATURE = {", 1)[1].split("};", 1)[0]
    for code in ("envoyee", "attente", "entretien", "refusee", "acceptee"):
        assert f"{code}:" in statuts


def test_secteur_en_liste_deroulante_dans_le_matching():
    matching = lire("pages/matching.js")
    assert '<select id="m-v7-secteurs"' in matching
    assert 'role="group" aria-label="Secteur affiché"' not in matching
