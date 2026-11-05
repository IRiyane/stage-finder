from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from src import base, regles
from src.nettoyage import enrichir


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))
    monkeypatch.setattr("src.app.load_dotenv", lambda *args, **kwargs: None)
    from src.app import app
    base.enregistrer_offres([
        enrichir({"source": "lever", "entreprise": "Alpha", "titre": "Stage Data Analyst", "url": "u1",
                  "lieu": "Paris", "pays": "France", "description": "Python, SQL. Bac+4."}),
        enrichir({"source": "lever", "entreprise": "Beta", "titre": "Stage de fin d'études - Data Scientist",
                  "url": "u2", "lieu": "Paris", "pays": "France", "description": "Python, Spark. Bac+5."}),
    ])
    regles.reanalyser()
    return TestClient(app)


def identifiant(url):
    return next(o["id"] for o in base.chercher_offres(ecartees=True)[1] if o["url"] == url)


def test_pages_vides(client):
    for chemin in ["/candidatures", "/competences"]:
        assert client.get(chemin).status_code == 200
    assert "Aucune offre suivie" in client.get("/candidatures").text


def test_suivi_d_une_offre(client):
    u1 = identifiant("u1")
    reponse = client.post(f"/offres/{u1}/suivi", data={
        "statut": "postulée", "date_candidature": "2026-11-05", "date_relance": "pas une date",
        "notes": "  <b>Envoyé</b> via le site  "}, follow_redirects=False)
    assert reponse.status_code == 303
    suivi = base.lire_suivi(u1)
    assert suivi["statut"] == "postulée" and suivi["date_candidature"] == "2026-11-05"
    assert suivi["date_relance"] is None and suivi["notes"] == "<b>Envoyé</b> via le site"
    fiche = client.get(f"/offres/{u1}?enregistre=1").text
    assert "Suivi enregistré" in fiche and "&lt;b&gt;Envoyé" in fiche
    assert [o["url"] for o in base.chercher_offres(statut="postulée")[1]] == ["u1"]
    assert base.chercher_offres(statut="entretien")[0] == 0
    client.post(f"/offres/{u1}/suivi", data={"statut": "inventé"})
    assert base.lire_suivi(u1)["statut"] is None
    assert client.post("/offres/inconnue/suivi", data={"statut": "postulée"}, follow_redirects=False).status_code == 303
    assert base.lire_suivi("inconnue") is None


def test_repecher_une_offre_ecartee(client):
    u2 = identifiant("u2")
    assert [o["url"] for o in base.chercher_offres()[1]] == ["u1"]
    client.post(f"/offres/{u2}/suivi", data={"statut": "", "repechee": "1"})
    assert sorted(o["url"] for o in base.chercher_offres()[1]) == ["u1", "u2"]
    assert "(repêchée)" in client.get("/offres").text
    client.post(f"/offres/{u2}/suivi", data={"statut": ""})
    assert [o["url"] for o in base.chercher_offres()[1]] == ["u1"]


def test_tableau_de_bord_et_relances(client):
    hier = (date.today() - timedelta(days=1)).isoformat()
    demain = (date.today() + timedelta(days=1)).isoformat()
    client.post(f"/offres/{identifiant('u1')}/suivi", data={"statut": "postulée", "date_relance": hier})
    client.post(f"/offres/{identifiant('u2')}/suivi", data={"statut": "relancée", "date_relance": demain})
    page = client.get("/candidatures").text
    assert "Relances à faire" in page
    assert page.count("badge relance") == 1
    assert "postulée : 1" in page and "relancée : 1" in page and "entretien : 0" in page


def test_competences_demandees(client):
    total, compteur = base.competences_demandees()
    assert total == 1 and compteur["Python"] == 1 and compteur["SQL"] == 1 and "Spark" not in compteur
    identifiant_profil = base.creer_profil({"competences": [], "criteres": {}})
    base.valider_profil(identifiant_profil, ["Python"], {})
    page = client.get("/competences").text
    assert "Python" in page and '<span class="oui">oui</span>' in page and '<span class="non">non</span>' in page
