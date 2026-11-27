"""Tests du script de collecte LBA SANS réseau : requests est remplacé par de fausses réponses."""
import hashlib
import json

import pytest

import collecte_la_bonne_alternance as collecte

CONTENU = json.dumps([{"identifier": {"id": "1"}}]).encode()
URL_SIGNEE = ("https://stockage.exemple/bucket/export.json?X-Amz-Expires=120&X-Amz-Date=20261127T000000Z"
              "&X-Amz-Signature=SIGNATURE-SECRETE")


class Reponse:
    def __init__(self, statut, corps=None, entetes=None, contenu=b""):
        self.status_code, self._corps, self.headers, self.text = statut, corps, entetes or {}, ""
        self.raw = self
        self._contenu = contenu

    def json(self):
        return self._corps

    def stream(self, taille, decode_content=False):
        yield self._contenu


@pytest.fixture
def cle(monkeypatch):
    monkeypatch.setenv("LBA_API_KEY", "cle-factice-de-test")


def faux_get(reponses):
    appels = []

    def get(url, **options):
        appels.append(url)
        return reponses[len(appels) - 1]
    return get, appels


def test_collecte_reussie_manifeste_sans_signature_ni_cle(tmp_path, monkeypatch, cle):
    get, appels = faux_get([
        Reponse(200, {"url": URL_SIGNEE, "lastUpdate": "2026-11-26T02:01:16.000Z"}, {"x-ratelimit-remaining": "1"}),
        Reponse(200, entetes={"Content-Length": str(len(CONTENU))}, contenu=CONTENU),
    ])
    monkeypatch.setattr(collecte.requests, "get", get)
    m = collecte.collecter(tmp_path / "2026-11-27", "production")
    assert m["statut"] == "terminé" and m["appels_api"] == 1 and len(appels) == 2
    assert m["sha256"] == hashlib.sha256(CONTENU).hexdigest()
    assert (tmp_path / "2026-11-27" / "export_offres.json").read_bytes() == CONTENU
    manifeste = (tmp_path / "2026-11-27" / "manifeste_collecte.json").read_text(encoding="utf-8")
    assert "SIGNATURE-SECRETE" not in manifeste and "cle-factice" not in manifeste


@pytest.mark.parametrize("statut", [419, 429, 500])
def test_arret_sans_nouvel_essai_si_quota_ou_erreur(tmp_path, monkeypatch, cle, statut):
    get, appels = faux_get([Reponse(statut, entetes={"retry-after": "60"})])
    monkeypatch.setattr(collecte.requests, "get", get)
    with pytest.raises(SystemExit):
        collecte.collecter(tmp_path / "d", "production")
    assert len(appels) == 1
    m = json.loads((tmp_path / "d" / "manifeste_collecte.json").read_text(encoding="utf-8"))
    assert m["statut"].startswith(f"arrêt : HTTP {statut}") and m["appels_api"] == 1


def test_taille_incoherente_conserve_le_part_sans_le_renommer(tmp_path, monkeypatch, cle):
    get, _ = faux_get([
        Reponse(200, {"url": URL_SIGNEE, "lastUpdate": "x"}),
        Reponse(200, entetes={"Content-Length": "999"}, contenu=CONTENU),
    ])
    monkeypatch.setattr(collecte.requests, "get", get)
    with pytest.raises(SystemExit):
        collecte.collecter(tmp_path / "d", "production")
    assert (tmp_path / "d" / "export_offres.json.part").is_file()
    assert not (tmp_path / "d" / "export_offres.json").exists()


def test_dossier_non_vide_jamais_ecrase(tmp_path, cle):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "existant.json").write_text("[]")
    with pytest.raises(SystemExit):
        collecte.collecter(tmp_path / "d", "production")


def test_espace_insuffisant_aucun_appel(tmp_path, monkeypatch, cle):
    monkeypatch.setattr(collecte.config, "ESPACE_LIBRE_MIN", 10 ** 18)
    get, appels = faux_get([])
    monkeypatch.setattr(collecte.requests, "get", get)
    with pytest.raises(SystemExit):
        collecte.collecter(tmp_path / "d", "production")
    assert appels == []
