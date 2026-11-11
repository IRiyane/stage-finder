from datetime import date

import pytest
from fastapi.testclient import TestClient

from src import base, regles
from src.nettoyage import enrichir
from src.sources.ats import offre


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))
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
    fiche = client.get(f"/offres/{u1}").text
    assert date.today().isoformat() in fiche and 'name="date_relance"' not in fiche and 'name="notes"' not in fiche
    reponse = client.post(f"/offres/{u1}/suivi", data={"statut": "postulée", "date_candidature": "2026-11-05"},
                          follow_redirects=False)
    assert reponse.status_code == 303
    suivi = base.lire_suivi(u1)
    assert suivi["statut"] == "postulée" and suivi["date_candidature"] == "2026-11-05"
    assert "Suivi enregistré" in client.get(f"/offres/{u1}?enregistre=1").text
    assert [o["url"] for o in base.chercher_offres(statut="postulée")[1]] == ["u1"]
    assert base.chercher_offres(statut="suivie")[0] == 0
    client.post(f"/offres/{u1}/suivi", data={"statut": "suivie", "date_candidature": "2026-11-05"})
    assert base.lire_suivi(u1)["statut"] == "suivie" and base.lire_suivi(u1)["date_candidature"] is None
    client.post(f"/offres/{u1}/suivi", data={"statut": "entretien"})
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


def test_tableau_de_bord(client):
    client.post(f"/offres/{identifiant('u1')}/suivi", data={"statut": "postulée", "date_candidature": "2026-11-05"})
    client.post(f"/offres/{identifiant('u2')}/suivre")
    page = client.get("/candidatures").text
    assert "postulée : 1" in page and "suivie : 1" in page and "Relances" not in page


def test_competences_demandees(client):
    total, compteur = base.competences_demandees()
    assert total == 1 and compteur["Python"] == 1 and compteur["SQL"] == 1 and "Spark" not in compteur
    identifiant_profil = base.creer_profil({"competences": [], "criteres": {}})
    base.valider_profil(identifiant_profil, ["Python"], {})
    page = client.get("/competences").text
    assert "Python" in page and '<span class="oui">oui</span>' in page and '<span class="non">non</span>' in page


def test_bouton_suivre(client):
    u1 = identifiant("u1")
    assert "☆ Suivre" in client.get("/offres").text
    reponse = client.post(f"/offres/{u1}/suivre", data={"retour": "/offres?f=1&zone=France"}, follow_redirects=False)
    assert reponse.headers["location"] == f"/offres?f=1&zone=France#o-{u1}"
    assert base.lire_suivi(u1)["statut"] == "suivie"
    assert [o["url"] for o in base.chercher_offres(statut="suivie")[1]] == ["u1"]
    assert "★ Suivie" in client.get("/offres").text and "★ Suivie" in client.get(f"/offres/{u1}").text
    for retour in ["https://exemple.com", "//exemple.com", "/offres/../cv"]:
        reponse = client.post(f"/offres/{u1}/suivre", data={"retour": retour}, follow_redirects=False)
        assert reponse.headers["location"] == f"/offres/{u1}"
    assert base.lire_suivi(u1)["statut"] is None
    client.post(f"/offres/{u1}/suivi", data={"statut": "postulée", "date_candidature": "2026-11-05"})
    client.post(f"/offres/{u1}/suivre")
    assert base.lire_suivi(u1)["statut"] == "postulée"
    assert "Alpha" not in client.get("/offres").text
    assert "Alpha" in client.get("/offres?f=1&stage=1&data=1&statut=postulée").text
    client.post(f"/offres/{u1}/suivi", data={"statut": "suivie"})
    client.post(f"/offres/{u1}/suivre")
    assert base.lire_suivi(u1)["statut"] is None
    assert client.post("/offres/inconnue/suivre", follow_redirects=False).headers["location"] == "/offres"
    assert base.lire_suivi("inconnue") is None


def test_anciens_statuts_convertis(client):
    with base.connexion() as con:
        for numero, (statut, enregistree) in enumerate([("à postuler", 0), ("entretien", 0), ("abandonnée", 0),
                                                         (None, 1), (None, 0), ("abandonnée", 1), ("bizarre", 0)]):
            con.execute("insert into suivi (offre_id, statut, enregistree, modifie_le) values (?, ?, ?, 'x')",
                        (f"o{numero}", statut, enregistree))
    statuts = [base.lire_suivi(f"o{numero}")["statut"] for numero in range(7)]
    assert statuts == ["suivie", "postulée", None, "suivie", None, None, None]
    with base.connexion() as con:
        assert con.execute("select count(*) from suivi where enregistree = 1").fetchone()[0] == 0


def test_filtres_niveau_et_duree(client):
    base.enregistrer_offres([
        enrichir({"source": "lever", "entreprise": "Gamma", "titre": "Stage Data Engineer", "url": "u3",
                  "lieu": "Paris", "pays": "France", "description": "Stage de 6 mois. Python. Bac+4."}),
        enrichir({"source": "lever", "entreprise": "Delta", "titre": "Stage Data Analyst", "url": "u4",
                  "lieu": "Paris", "pays": "France", "description": "Stage de 4 mois. SQL. Bac+4."}),
    ])
    regles.reanalyser()
    page = client.get("/offres").text
    assert "Alpha" in page and "Beta" not in page and "Masquer les ESN" not in page
    assert "Toutes les sources" not in page
    assert "Beta" in client.get("/offres?f=1&stage=1&data=1&niveau=bac45").text
    six = client.get("/offres?f=1&stage=1&data=1&duree=6").text
    assert "Gamma" in six and "Delta" not in six and "Alpha" in six
    assert "Delta" in client.get("/offres?f=1&stage=1&data=1&duree=9").text
    assert client.get("/offres?duree=²").status_code == 200


def test_bouton_postulee(client):
    u1 = identifiant("u1")
    page = client.get("/offres").text
    assert f'formaction="/offres/{u1}/postuler"' in page
    reponse = client.post(f"/offres/{u1}/postuler", data={"retour": "/offres?f=1"}, follow_redirects=False)
    assert reponse.headers["location"] == "/offres?f=1"
    suivi = base.lire_suivi(u1)
    assert suivi["statut"] == "postulée" and suivi["date_candidature"] == date.today().isoformat()
    assert base.chercher_offres()[0] == 0
    assert "✓ Postulée" in client.get(f"/offres/{u1}").text
    client.post(f"/offres/{u1}/postuler")
    suivi = base.lire_suivi(u1)
    assert suivi["statut"] is None and suivi["date_candidature"] is None
    assert base.chercher_offres()[0] == 1
    client.post(f"/offres/{u1}/postuler")
    reponse = client.post(f"/offres/{u1}/postuler", data={"retour": "https://exemple.com"}, follow_redirects=False)
    assert reponse.headers["location"] == f"/offres/{u1}"
    assert client.post("/offres/inconnue/postuler", follow_redirects=False).headers["location"] == "/offres"
    assert base.lire_suivi("inconnue") is None


def test_bouton_masquer(client):
    u1 = identifiant("u1")
    assert f'formaction="/offres/{u1}/masquer"' in client.get("/offres").text
    reponse = client.post(f"/offres/{u1}/masquer", data={"retour": "/offres?f=1"}, follow_redirects=False)
    assert reponse.headers["location"] == "/offres?f=1"
    assert base.lire_suivi(u1)["statut"] == "masquée" and base.chercher_offres()[0] == 0
    assert "Alpha" in client.get("/offres?f=1&stage=1&data=1&statut=masquée").text
    assert "Aucune offre suivie" in client.get("/candidatures").text
    client.post(f"/offres/{identifiant('u2')}/masquer")
    assert "Beta" in client.get("/offres?f=1&stage=1&data=1&statut=masquée").text
    client.post(f"/offres/{u1}/masquer")
    assert base.lire_suivi(u1)["statut"] is None and base.chercher_offres()[0] == 1
    assert client.post("/offres/inconnue/masquer", follow_redirects=False).headers["location"] == "/offres"
    assert base.lire_suivi("inconnue") is None


def test_formulaire_suivi_propose_postulee(client):
    fiche = client.get(f"/offres/{identifiant('u1')}").text
    assert '<option value="postulée" selected>' in fiche and '<option value="suivie" >' in fiche


def test_pages_avec_un_ancien_detail_de_score(client):
    u1 = identifiant("u1")
    for detail in ['{"similarite": 40, "competences": 13, "titre": 25}', None, "", "{}"]:
        with base.connexion() as con:
            con.execute("update offres set score = 78, score_detail = ? where id = ?", (detail, u1))
        assert client.get("/offres").status_code == 200
        assert client.get(f"/offres/{u1}").status_code == 200
        assert client.get("/candidatures").status_code == 200


def test_filtre_par_entreprise(client):
    base.enregistrer_offres([enrichir({"source": "lever", "entreprise": "Gamma & Fils", "titre": "Stage Data Engineer",
                                       "url": "u5", "lieu": "Paris", "pays": "France", "description": "Python. Bac+4."})])
    regles.reanalyser()
    page = client.get("/offres?f=1&stage=1&data=1&zone=France&tri=titre").text
    assert 'href="/offres?f=1&amp;stage=1&amp;data=1&amp;zone=France&amp;tri=titre&amp;entreprise=Alpha"' in page
    assert "entreprise=Gamma%20%26%20Fils" in page
    filtree = client.get("/offres?f=1&stage=1&data=1&zone=France&tri=titre&entreprise=alpha").text
    assert "Stage Data Analyst" in filtree and "Gamma" not in filtree
    assert '<input type="hidden" name="entreprise" value="alpha">' in filtree
    assert 'href="/offres?f=1&amp;stage=1&amp;data=1&amp;zone=France&amp;tri=titre">' in filtree
    assert [o["url"] for o in base.chercher_offres(entreprise="Gamma & Fils")[1]] == ["u5"]
    assert client.get("/offres?entreprise=" + "x" * 500).status_code == 200
    with base.connexion() as con:
        con.execute("update offres set entreprise = 'Delta  ' where url = 'u5'")
    page = client.get("/offres").text
    assert 'href="/offres?entreprise=Delta%20%20"' in page
    assert "Stage Data Engineer" in client.get("/offres?entreprise=Delta%20%20").text
    assert offre("x", "  Epsilon ", "Stage", "u")["entreprise"] == "Epsilon"
    assert offre("x", "  ", "Stage", "u")["entreprise"] is None
