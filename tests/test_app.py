import pytest
from fastapi.testclient import TestClient

from src import base


def cv_exemple():
    return {
        "nom": "Jeanne Exemple", "email": "jeanne@exemple.fr", "telephone": None, "ville": "Nanterre (92)",
        "accroche": "Je recherche un stage de 6 mois.", "formation": [], "projets": [], "experience": [],
        "langues": [], "a_verifier": [],
        "criteres": {"type_contrat": "stage", "debut": "2027-04-01", "duree_min_mois": 6, "duree_max_mois": 6,
                     "niveau": "bac+4", "zone_preferee": "Île-de-France", "deduit_de": None},
        "competences": [
            {"nom": "Python", "categorie": "Langages", "declaree": True, "cochee": True,
             "sources": [{"section": "compétences", "preuve": "Python"}]},
            {"nom": "OCR", "categorie": "IA & Data", "declaree": False, "cochee": False,
             "sources": [{"section": "projets : Projet OCR", "preuve": "ocr"}]},
        ],
    }


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))
    from src.app import app
    return TestClient(app)


def test_pages(client):
    for chemin in ["/", "/cv", "/offres"]:
        assert client.get(chemin).status_code == 200


def test_page_collecte_sans_innerhtml(client, monkeypatch):
    monkeypatch.setattr("src.app.load_dotenv", lambda *args, **kwargs: None)
    reponse = client.get("/collecte")
    assert reponse.status_code == 200
    assert "textContent" in reponse.text and "innerHTML" not in reponse.text


def test_fichier_non_pdf(client):
    reponse = client.post("/cv", files={"fichier": ("cv.txt", b"bonjour", "text/plain")})
    assert reponse.status_code == 400
    assert "pas un PDF" in reponse.text


def test_pdf_trop_volumineux(client):
    from src.app import TAILLE_MAX_CV
    contenu = b"%PDF-1.4\n" + b"0" * TAILLE_MAX_CV
    reponse = client.post("/cv", files={"fichier": ("cv.pdf", contenu, "application/pdf")})
    assert reponse.status_code == 400
    assert "trop volumineux" in reponse.text


def test_validation_du_profil(client):
    identifiant = base.creer_profil(cv_exemple(), "cv.pdf")
    page = client.get(f"/cv/{identifiant}")
    assert page.status_code == 200
    assert "OCR" in page.text
    reponse = client.post(f"/cv/{identifiant}", data={
        "competences": ["Python", "OCR"], "autres": "Pandas, Python", "type_contrat": "stage",
        "debut": "2027-04-13", "duree_min_mois": "4", "duree_max_mois": "5", "niveau": "bac+4",
        "zone_preferee": "Île-de-France", "toute_la_france": "1",
    }, follow_redirects=False)
    assert reponse.status_code == 303
    profil = base.profil_actuel()
    assert profil["competences"] == ["Python", "OCR", "Pandas"]
    assert profil["criteres"]["debut"] == "2027-04-13"
    assert profil["criteres"]["duree_max_mois"] == 5
    assert "Jeanne" in client.get("/").text
    client.post(f"/cv/{identifiant}", data={"debut": "avril 2027", "duree_min_mois": "²", "duree_max_mois": "٣"})
    criteres = base.profil_actuel()["criteres"]
    assert criteres["debut"] is None and criteres["duree_min_mois"] is None and criteres["duree_max_mois"] is None
    assert client.get("/offres").status_code == 200
