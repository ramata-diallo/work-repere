"""Mise en page Power BI : script idempotent, grille sans chevauchement ni débordement, alias de filtre résolus."""
import importlib.util
import json
from pathlib import Path

from powerbi.verifier_references import champs_pbir

RACINE = Path(__file__).resolve().parents[1]
PAGES = RACINE / "powerbi" / "projet" / "WORKREPERE.Report" / "definition" / "pages"


def _module():
    spec = importlib.util.spec_from_file_location("mise_en_page", RACINE / "powerbi" / "mise_en_page.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_mise_en_page_appliquee_et_idempotente():
    assert _module().appliquer(verifier=True) == []


def test_aucun_chevauchement_ni_debordement():
    for page in PAGES.glob("*/page.json"):
        p = json.loads(page.read_text(encoding="utf-8"))
        boites = [json.loads(f.read_text(encoding="utf-8"))["position"]
                  for f in (page.parent / "visuals").glob("*/visual.json")]
        for i, a in enumerate(boites):
            assert a["x"] >= 0 and a["y"] >= 0
            assert a["x"] + a["width"] <= p["width"] and a["y"] + a["height"] <= p["height"]
            for b in boites[i + 1:]:
                ix = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
                iy = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"])
                assert ix <= 0 or iy <= 0, (page.parent.name, a, b)


def test_alias_de_filtre_resolu_et_alias_inconnu_detecte():
    filtre = _module().filtre_non_vide("Offres", "metier_rome_enrichi")
    entites = {e for k, _, e, _ in champs_pbir(filtre) if k == "champ"}
    assert entites == {"Offres"}
    filtre["filter"]["From"][0]["Name"] = "x"
    assert None in {e for k, _, e, _ in champs_pbir(filtre) if k == "champ"}
