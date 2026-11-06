import requests
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from src import base, cles, collecte
from src.collecte import masquer
from src.sources import agregateurs

SECRET = "cle-serpapi-fictive-0123456789abcd"


def client():
    from src.app import app
    return TestClient(app)


def test_cle_chiffree_dans_la_base():
    assert cles.enregistrer("SERPAPI_API_KEY", f"  {SECRET}  ")
    assert cles.valeur("SERPAPI_API_KEY") == SECRET
    with base.connexion() as con:
        ligne = dict(con.execute("select * from cles").fetchone())
    assert SECRET not in str(ligne) and ligne["fin"] == "abcd"
    assert agregateurs.disponibles()["google_jobs"] and not agregateurs.disponibles()["adzuna"]
    assert masquer(f"erreur https://serpapi.com/?api_key={SECRET}") == "erreur https://serpapi.com/?api_key=***"


def test_valeurs_refusees():
    for nom, valeur in [("SERPAPI_API_KEY", ""), ("SERPAPI_API_KEY", "a b"), ("SERPAPI_API_KEY", "x" * 501),
                        ("SERPAPI_API_KEY", "clé"), ("INCONNUE", "abc")]:
        assert not cles.enregistrer(nom, valeur)
    assert cles.valeur("SERPAPI_API_KEY") is None and cles.valeur("INCONNUE") is None
    assert cles.enregistrer("JOOBLE_API_KEY", "court-123")
    assert [e["fin"] for e in cles.etats() if e["nom"] == "JOOBLE_API_KEY"] == [""]
    with cles.connexion() as con:
        con.execute("insert into cles values ('CAREERJET_API_KEY', 'x', '', 'x')")
        con.execute("insert into cles values ('AUTRE_CLE', 'x', '', 'x')")
    with cles.connexion() as con:
        assert sorted(l["nom"] for l in con.execute("select nom from cles")) == ["AUTRE_CLE", "JOOBLE_API_KEY"]


def test_page_collecte_ne_reaffiche_jamais_la_cle():
    c = client()
    assert "aucune" in c.get("/collecte").text
    reponse = c.post("/collecte/cles", data={"SERPAPI_API_KEY": SECRET, "JOOBLE_API_KEY": ""}, follow_redirects=False)
    assert reponse.status_code == 303 and reponse.headers["location"] == "/collecte?cles_enregistrees=1#cles"
    page = c.get("/collecte?cles_enregistrees=1").text
    assert SECRET not in page and "••••abcd" in page and "Clés mises à jour" in page
    assert cles.valeur("JOOBLE_API_KEY") is None
    assert "cles_enregistrees=2" in c.post("/collecte/cles", data={"JOOBLE_API_KEY": "a b"},
                                           follow_redirects=False).headers["location"]
    c.post("/collecte/cles", data={"supprimer": "SERPAPI_API_KEY", "JOOBLE_API_KEY": "ignoree-123"})
    assert cles.valeur("SERPAPI_API_KEY") is None and cles.valeur("JOOBLE_API_KEY") is None
    c.post("/collecte/cles", data={"supprimer": "INCONNUE"})
    assert c.get("/collecte").status_code == 200


def test_cle_maitresse_changee_ou_variable_du_serveur(monkeypatch):
    cles.enregistrer("JOOBLE_API_KEY", "cle-jooble-fictive-123")
    monkeypatch.setenv(cles.VARIABLE_MAITRESSE, Fernet.generate_key().decode())
    assert cles.valeur("JOOBLE_API_KEY") is None
    assert "illisible, à ressaisir" in client().get("/collecte").text
    monkeypatch.setenv("JOOBLE_API_KEY", "cle-du-serveur")
    assert cles.valeur("JOOBLE_API_KEY") == "cle-du-serveur"
    assert "fournie par le serveur" in client().get("/collecte").text


def test_cle_maitresse_dans_le_trousseau(monkeypatch):
    trousseau = {}
    monkeypatch.delenv(cles.VARIABLE_MAITRESSE)
    monkeypatch.setattr(cles, "MEMOIRE", {})
    monkeypatch.setattr(cles.keyring, "get_password", lambda service, compte: trousseau.get((service, compte)))
    monkeypatch.setattr(cles.keyring, "set_password",
                        lambda service, compte, valeur: trousseau.__setitem__((service, compte), valeur))
    premiere = cles.cle_maitresse()
    assert trousseau == {("stage-finder", "cle-maitresse"): premiere}
    monkeypatch.setattr(cles, "MEMOIRE", {})
    assert cles.cle_maitresse() == premiere
    assert cles.enregistrer("ADZUNA_APP_KEY", "cle-adzuna-fictive-456") and cles.valeur("ADZUNA_APP_KEY")


class SessionQuiSupprime:
    headers = {"User-Agent": "test"}

    def post(self, url, **kwargs):
        cles.supprimer("JOOBLE_API_KEY")
        refus = requests.Response()
        refus.status_code, refus.reason, refus.url = 429, "Too Many Requests", url
        return refus


def test_cle_supprimee_pendant_la_collecte_reste_masquee():
    cle = "cle-jooble-fictive-0001"
    cles.enregistrer("JOOBLE_API_KEY", cle)
    details = {}
    try:
        agregateurs.jooble(SessionQuiSupprime(), "data")
    except requests.HTTPError as erreur:
        collecte.noter_erreur(details, "jooble", "data", erreur)
    assert cles.valeur("JOOBLE_API_KEY") is None
    message = details["jooble"]["messages"][0]
    assert cle not in message and "***" in message
