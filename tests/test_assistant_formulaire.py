from fastapi.testclient import TestClient
from src import assistant_formulaire as assistant
from src import base
from src.app import app

ORIGINE = "chrome-extension://" + "d" * 32


def test_import_seulement_profil_valide():
    cv = {"nom": "Jeanne Exemple Test", "email": "jeanne@example.test", "competences": [], "criteres": {},
          "experience": [{"titre": "Atelier – Assistante", "dates": {"debut": "2025-08","fin": "2025-08"},
                          "puces": ["<script>test</script>"]}]}
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    identifiant = base.creer_profil(cv)
    assert "profil-extension" not in client.get("/cv").text
    base.valider_profil(identifiant, ["Python"], {"debut": "2027-04-13"})
    draft = assistant.brouillon(base.profil_actuel())
    assert draft["personal"]["last"] == "Exemple Test"
    assert draft["work"][0]["company"] == "Atelier"
    assert draft["work"][0]["role"] == "Assistante"
    assert draft["work"][0]["end"] == "2025-08"
    r = client.get("/cv")
    assert r.headers["cache-control"] == "no-store"
    assert "profil-extension" in r.text and "<script>test" not in r.text
    assert "profil-extension" not in TestClient(app).get("/cv").text


def test_service_local(monkeypatch):
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    api = "/api/extension/libelles"
    headers = {"Origin": ORIGINE, "X-Stage-Finder": "libelles"}
    monkeypatch.setattr(assistant, "suggerer", lambda libelles: ["city"] * len(libelles))
    assert client.post(api, json=["ville"]).status_code == 403
    assert client.post(api, headers=dict(headers, Origin="https://example.org"), json=["ville"]).status_code == 403
    assert client.post(api, headers=headers, json=["ville"]*21).status_code == 422
    assert client.post(api, headers=headers, json=["ville"]).json() == ["city"]
