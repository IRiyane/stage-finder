import pytest
import requests
import yaml

from src import base, cles, collecte
from src.collecte import masquer
from src.nettoyage import autre_metier, cle_doublon, date_iso, enrichir, est_data, type_contrat, zone
from src.sources import agregateurs, ats


class Reponse:
    def __init__(self, donnees=None, contenu=b"", statut=200):
        self.donnees, self.content, self.status_code = donnees, contenu, statut
        self.ok = statut < 400

    def json(self):
        return self.donnees

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class Session:
    def __init__(self, reponses):
        self.reponses = reponses
        self.headers = {"User-Agent": "test"}

    def _trouver(self, url, argument):
        for motif, reponse in self.reponses.items():
            if motif in url:
                return reponse(argument) if callable(reponse) else reponse
        return Reponse(statut=404)

    def get(self, url, **kwargs):
        return self._trouver(url, url)

    def post(self, url, json=None, **kwargs):
        return self._trouver(url, json)


def test_zone():
    assert zone("Paris, France") == "Île-de-France"
    assert zone("Courbevoie") == "Île-de-France"
    assert zone("92400 Courbevoie") == "Île-de-France"
    assert zone("Lyon") == "France"
    assert zone("Toulouse, Occitanie, France") == "France"
    assert zone("London, United Kingdom") == "étranger"
    assert zone("Berlin", "DE") == "étranger"
    assert zone("Remote") == "inconnue"
    assert zone("Remote", "FR") == "France"


def test_type_contrat_et_domaine():
    assert type_contrat("STAGE - Data Analyst F/H") == "stage"
    assert type_contrat("Data Scientist Intern") == "stage"
    assert type_contrat("Alternance - Data Engineer") == "alternance"
    assert type_contrat("Data Engineer", "Internship") == "stage"
    assert type_contrat("Data Engineer", "CDI") == "autre"
    assert est_data("Stage - Ingénieur IA générative")
    assert est_data("Machine Learning Engineer Intern")
    assert not est_data("Stage - Chargé de communication")
    assert not est_data("Stage comptabilité")


def test_dates_et_doublons():
    assert date_iso("2026-10-12T08:00:00Z") == "2026-10-12"
    assert date_iso(1760000000000) is not None
    assert date_iso("Tue, 03 Nov 2026 19:37:57 +0100") == "2026-11-03"
    assert date_iso("Posted 3 Days Ago") is not None
    assert cle_doublon("Thales SA", "STAGE - Data Analyst (F/H)") == cle_doublon("Thales", "Data Analyst H/F")


def test_detection_ats_par_url():
    assert ats.depuis_url("https://jobs.lever.co/mistral")["ats"] == "lever"
    assert ats.depuis_url("https://jobs.eu.lever.co/spendesk")["hote"] == "api.eu.lever.co"
    assert ats.depuis_url("https://job-boards.greenhouse.io/datadog")["slug"] == "datadog"
    assert ats.depuis_url("https://jobs.ashbyhq.com/alan/abc")["slug"] == "alan"
    assert ats.depuis_url("https://exemple.teamtailor.com/jobs")["slug"] == "exemple"
    workday = ats.depuis_url("https://thales.wd3.myworkdayjobs.com/fr-FR/Careers", "Thales")
    assert (workday["tenant"], workday["site"], workday["nom"]) == ("thales", "Careers", "Thales")
    assert ats.depuis_url("https://www.exemple.com/carrieres") is None


def test_facette_france_workday():
    facettes = [
        {"facetParameter": "jobFamilyGroup", "values": [{"descriptor": "Data", "id": "x"}]},
        {"facetParameter": "locationMainGroup", "values": [
            {"facetParameter": "locationCountry", "values": [{"descriptor": "France", "id": "FR1"}]},
            {"facetParameter": "locations", "values": [{"descriptor": "France", "id": "FR2"}]},
        ]},
    ]
    assert ats.facette_pays(facettes) == ("locationCountry", "FR1")


def test_lecteurs_greenhouse_lever_ashby():
    s = Session({
        "boards-api.greenhouse.io": Reponse({"jobs": [
            {"title": "Data Science Intern", "absolute_url": "https://g/1", "location": {"name": "Paris"},
             "updated_at": "2026-10-01T00:00:00Z", "content": "&lt;p&gt;Python&lt;/p&gt;"},
            {"title": "Sales", "absolute_url": "https://g/2", "location": {"name": "New York"}}]}),
        "api.lever.co": Reponse(statut=404),
        "api.eu.lever.co": Reponse([{"text": "Stage Data Analyst", "hostedUrl": "https://l/1", "country": "FR",
                                     "categories": {"location": "Paris", "commitment": "Stage"},
                                     "descriptionPlain": "SQL", "createdAt": 1760000000000}]),
        "api.ashbyhq.com": Reponse({"jobs": [{"title": "ML Intern", "jobUrl": "https://a/1", "location": "Lyon",
                                              "employmentType": "Intern", "descriptionPlain": "PyTorch",
                                              "address": {"postalAddress": {"addressCountry": "France"}}}]}),
    })
    gh = ats.en_france(ats.greenhouse(s, {"nom": "G", "slug": "g"}))
    assert [o["titre"] for o in gh] == ["Data Science Intern"]
    assert "Python" in enrichir(gh[0])["description"]
    lv = ats.lever(s, {"nom": "L", "slug": "l"})
    assert lv[0]["pays"] == "FR" and lv[0]["contrat_brut"] == "Stage"
    ab = ats.ashby(s, {"nom": "A", "slug": "a"})
    assert enrichir(ab[0])["type_contrat"] == "stage" and ab[0]["pays"] == "France"


def test_lecteur_workday_pagination():
    def jobs(corps):
        if corps["searchText"] == "":
            return Reponse({"total": 50, "facets": [{"facetParameter": "Location_Country",
                                                     "values": [{"descriptor": "France", "id": "FR"}]}]})
        if corps["searchText"] != "stage":
            return Reponse({"total": 0, "jobPostings": []})
        assert corps["appliedFacets"] == {"Location_Country": ["FR"]}
        debut = corps["offset"]
        postes = [{"title": f"Stage Data {i}", "externalPath": f"/job/Paris/{i}", "locationsText": "Paris"}
                  for i in range(debut, min(debut + 20, 45))]
        return Reponse({"total": 45 if debut == 0 else 0, "jobPostings": postes})

    s = Session({"/jobs": jobs, "/job/": Reponse({"jobPostingInfo": {"jobDescription": "<p>Python</p>"}})})
    offres = ats.workday(s, {"nom": "W", "hote": "w.wd3.myworkdayjobs.com", "tenant": "w", "site": "Careers"})
    assert len(offres) == 45
    assert offres[0]["url"] == "https://w.wd3.myworkdayjobs.com/Careers/job/Paris/0"
    assert "Python" in offres[0]["description"]


def test_cles_masquees_dans_les_erreurs(monkeypatch):
    monkeypatch.setenv("JOOBLE_API_KEY", "cle-jooble-fictive-123")
    monkeypatch.setenv("SERPAPI_API_KEY", "a+b/c=fictive")
    cles.toutes()
    refus = requests.Response()
    refus.status_code, refus.reason = 403, "Forbidden"
    refus.url = "https://jooble.org/api/cle-jooble-fictive-123"
    with pytest.raises(requests.HTTPError) as erreur:
        agregateurs.jooble(Session({"jooble.org": refus}), "data")
    assert "cle-jooble-fictive-123" in str(erreur.value)
    message = masquer(str(erreur.value))
    assert "cle-jooble" not in message and "***" in message
    url_serpapi = requests.Request("GET", "https://serpapi.com/search.json",
                                   params={"q": "data", "api_key": "a+b/c=fictive"}).prepare().url
    assert masquer(url_serpapi) == "https://serpapi.com/search.json?q=data&api_key=***"
    assert masquer("clé : a+b/c=fictive") == "clé : ***"


@pytest.fixture
def base_temporaire(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))


def test_collecte_terminee_meme_si_la_config_est_invalide(base_temporaire, monkeypatch):
    def config_invalide():
        raise yaml.YAMLError("sources.yaml illisible")

    monkeypatch.setattr(collecte, "reglages", config_invalide)
    monkeypatch.setitem(collecte.ETAT, "en_cours", True)
    collecte.collecter()
    assert collecte.ETAT["en_cours"] is False
    dernier = base.lancements(1)[0]
    assert dernier["statut"] == "échec"
    assert "sources.yaml illisible" in dernier["details"]["collecte"]["messages"][0]


def test_enregistrement_doublons_et_recherche(base_temporaire):
    offres = [
        enrichir({"source": "adzuna", "entreprise": "Thales", "titre": "Stage Data Analyst H/F", "url": "u1",
                  "lieu": "Paris", "pays": "France", "description": "court"}),
        enrichir({"source": "workday", "entreprise": "Thales", "titre": "STAGE - Data Analyst (F/H)", "url": "u2",
                  "lieu": "Vélizy", "pays": "France", "description": "description complète"}),
        enrichir({"source": "greenhouse", "entreprise": "X", "titre": "Stage Communication", "url": "u3",
                  "lieu": "Lyon", "pays": None}),
    ]
    assert base.enregistrer_offres(offres) == 2
    assert base.enregistrer_offres(offres[:1]) == 0
    base.marquer_doublons()
    total, liste = base.chercher_offres()
    assert total == 1 and liste[0]["source"] == "workday"
    total, _ = base.chercher_offres(data=False)
    assert total == 2
    total, _ = base.chercher_offres(texte="complète", data=False)
    assert total == 1
    total, _ = base.chercher_offres(zone="Île-de-France", data=False)
    assert total == 1


def test_jooble_domaine_du_pays_et_quota(monkeypatch):
    monkeypatch.setenv("JOOBLE_API_KEY", "cle-jooble-fictive-123")
    appels = []

    class SessionJooble:
        def post(self, url, json=None, **kwargs):
            appels.append((url, json))
            return Reponse({"totalCount": 0, "jobs": []})

    agregateurs.jooble(SessionJooble(), "stage data")
    agregateurs.jooble(SessionJooble(), "stage data", domaine="evil.example.com/x?")
    agregateurs.jooble(SessionJooble(), "stage data", domaine="uk.jooble.org")
    assert [u for u, _ in appels] == ["https://fr.jooble.org/api/cle-jooble-fictive-123"] * 2 + [
        "https://uk.jooble.org/api/cle-jooble-fictive-123"]
    assert appels[0][1] == {"keywords": "stage data", "location": "France", "page": "1"}

    monkeypatch.setattr(collecte, "entreprises", lambda: [])
    monkeypatch.setenv("SERPAPI_API_KEY", "cle-serpapi-fictive")
    config = collecte.reglages()
    liste = collecte.taches(config)
    nombres = {nom: sum(1 for t in liste if t[0] == nom) for nom in ("jooble", "google_jobs")}
    assert nombres == {"jooble": config["requetes_jooble"], "google_jobs": config["requetes_google_jobs"]}
    assert config["pages"]["jooble"] * config["requetes_jooble"] <= 4
    sans_limites = {"requetes": config["requetes"], "requetes_jooble": None}
    nombres = {nom: sum(1 for t in collecte.taches(sans_limites) if t[0] == nom) for nom in ("jooble", "google_jobs")}
    assert nombres == {"jooble": 4, "google_jobs": 4}


def test_jooble_sans_nouvelle_tentative(monkeypatch):
    essais = {}

    def session_notee(nombre=3):
        essais[len(essais)] = nombre
        return None

    monkeypatch.setattr(collecte, "session", session_notee)
    collecte.executer(("jooble", "stage data", lambda s: []))
    collecte.executer(("lever", "Alpha", lambda s: []))
    assert essais == {0: 0, 1: 3}


def test_cdi_ou_poste_senior_pas_pris_pour_un_stage():
    hors_stage = "Profil : au moins 5 ans (hors stage) en data engineering."
    assert type_contrat("Lead Data & AI Engineer (H/F) - CDI (IT)", "", hors_stage) == "autre"
    assert type_contrat("Data Engineer Senior", "", "Stage de fin d'études possible.") == "autre"
    assert type_contrat("Data Engineer", "CDD", "Ouvert aux stagiaires.") == "autre"
    assert type_contrat("Data Engineer", "", hors_stage) == "autre"
    assert type_contrat("Data Engineer", "", "Stage de 6 mois à Paris.") == "stage ?"
    assert type_contrat("Stage - Data Engineer confirmé") == "stage"
    assert type_contrat("Data Analyst Intern - Lead generation") == "stage"
    six_mois = "Stage de 6 mois."
    for titre in ["Assistant Product Manager Data (H/F)", "Assistant Chef de projet / Project Manager Data",
                  "Data Analyst - Lead Generation", "Junior Data Expert", "Junior Lead Data Analyst"]:
        assert type_contrat(titre, "", six_mois) == "stage ?", titre
    assert type_contrat("Data Engineer", "", "Profil : 3 ans d'expérience hors-stage.") == "autre"
    assert type_contrat("Consultant Data", "permanent", six_mois) == "autre"


def test_reclassement_des_offres_deja_en_base(base_temporaire):
    from src import regles
    base.enregistrer_offres([enrichir({"source": "jooble", "entreprise": "Mindquest", "titre": "Lead Data Engineer",
                                       "url": "u1", "lieu": "Lyon", "pays": "France",
                                       "description": "Stage de 6 mois."})])
    with base.connexion() as con:
        con.execute("update offres set type_contrat = 'stage ?'")
    regles.reanalyser()
    assert base.lire_offre(base.chercher_offres(stage=False)[1][0]["id"])["type_contrat"] == "autre"
    assert base.chercher_offres()[0] == 0


def test_est_data_ai_seul_mais_pas_j_ai():
    for titre in ["Stage AI Engineer", "Stage Applied AI", "Stage (AI)", "Stage Data/AI", "Stage de l'AI"]:
        assert est_data(titre), titre
    for titre in ["Stage, j'ai envie", "Stage J’ai envie", "Stage Communication, j'ai besoin d'aide"]:
        assert not est_data(titre), titre


def test_offres_a_detailler():
    titres = ["Stage Ingénieur Vision", "Stage Marketing", "Alternance Data Analyst", "CDI Data Engineer",
              "Stage Data Analyst", "Stage Data Marketing"]
    offres = [ats.offre("workday", "Alpha", titre, f"u{i}") for i, titre in enumerate(titres)]
    assert [o["titre"] for o in ats.a_detailler(offres)] == ["Stage Data Analyst", "Stage Data Marketing",
                                                             "Stage Ingénieur Vision"]


def test_autre_metier():
    for titre in ["Stage RH", "Recruiter Intern", "Stage Juriste", "Stage Paie", "Stage Achats", "Sales Intern",
                  "Office Manager Intern", "Stage Chargé de communication", "Stage Communication interne",
                  "Business Developer Intern", "Growth Intern", "Customer Success Intern", "People Intern",
                  "Chief of Staff Intern", "Stage Contrôle de gestion", "Public Affairs Intern", "Content Intern",
                  "Stage Rédacteur web", "Stage M&A", "Stage Audit interne", "Product Designer Intern",
                  "Stage Design graphique", "Finance Intern", "Stage Commercial", "Stage Vente", "Communications Intern",
                  "Stage Communications", "Stage Administration des ventes", "Social Media Intern", "Stage Trésorerie"]:
        assert autre_metier(titre), titre
    for titre in ["Stage Ingénieur Télécommunications", "Research Intern - Wireless Communications",
                  "Stage Systèmes de communication embarqués", "Stage Communication satellite",
                  "Stage Journalisation et anomalies", "Stage Aviation commerciale moteurs", "Stage Optimisation des ventes",
                  "Research Intern", "Software Engineer Intern", "Quantitative Finance Researcher", "Design Engineer Intern",
                  "Stage Modèles graphiques", "Stage Ingénieur Vision", "Stage Supply Chain", "Stage People Tracking vision",
                  "Content Recommendation Research Intern", "Stage Communication numérique - traitement du canal",
                  "Stage Communication par laser", "Stage Réseaux de communication", "Stage Prévision de ventes",
                  "Stage Commercial aircraft engines", "Stage Crystal Growth simulation", "Quantitative Finance Intern"]:
        assert not autre_metier(titre), titre


def test_un_detail_en_echec_ne_perd_pas_les_autres_offres():
    erreurs = {"B": requests.exceptions.RetryError("429"), "C": ValueError("JSON invalide"), "D": AttributeError("liste"),
               "E": TypeError("nombre")}

    def completer(o):
        if o["titre"] in erreurs:
            raise erreurs[o["titre"]]
        o["description"] = "lue"

    offres = [ats.offre("workday", "Alpha", titre, titre) for titre in "ABCDEF"]
    ats.detailler(offres, completer)
    assert [o["description"] for o in offres] == ["lue", "", "", "", "", "lue"]
    assert [bool(o.get("detail_rate")) for o in offres] == [False, True, True, True, True, False]


def test_serveur_de_descriptions_en_panne():
    appels = []

    def en_panne(o):
        appels.append(o["titre"])
        raise requests.exceptions.ConnectionError("panne")

    offres = [ats.offre("workday", "Alpha", f"T{i}", f"u{i}") for i in range(300)]
    ats.detailler(offres, en_panne)
    assert len(appels) < ats.MAX_ECHECS + 6 and all(o["detail_rate"] for o in offres)


def test_echecs_isoles_sans_arret():
    def un_sur_deux(o):
        if int(o["titre"]) % 2:
            raise requests.exceptions.Timeout("lent")
        o["description"] = "lue"

    offres = [ats.offre("workday", "Alpha", str(i), str(i)) for i in range(60)]
    ats.detailler(offres, un_sur_deux)
    assert sum(o["description"] == "lue" for o in offres) == 30
    nombreuses = [ats.offre("workday", "Alpha", str(i), str(i)) for i in range(400)]
    ats.detailler(nombreuses, un_sur_deux)
    assert sum(o["description"] == "lue" for o in nombreuses) < ats.MAX_ECHECS_TOTAL + 12


class SessionDetails:
    def __init__(self, details):
        self.details = details

    def get(self, url, **kwargs):
        if url.endswith("/postings"):
            return Reponse({"totalFound": 3, "content": [
                {"id": str(i), "name": "Stage Data Scientist", "company": {"name": "Alpha"},
                 "location": {"city": "Paris", "country": "fr"}} for i in range(3)]})
        return Reponse(self.details[url[-1]])


def test_descriptions_non_lues_comptees():
    texte = {"jobAd": {"sections": {"a": {"title": "Mission", "text": "Python"}}}}
    lues = ats.smartrecruiters(SessionDetails({"0": texte, "1": [], "2": texte}), {"nom": "Alpha", "slug": "alpha"})
    assert [bool(o.get("detail_rate")) for o in lues] == [False, True, False] and "Python" in lues[2]["description"]
    details = {}
    total, _ = collecte.executer_taches([("smartrecruiters", "Alpha", lambda s: lues)], {}, details)
    assert total == 3 and details["smartrecruiters"]["erreurs"] == 1
    assert details["smartrecruiters"]["messages"] == ["Alpha : 1 description(s) non lue(s)"]


def test_essais_pour_les_descriptions():
    regles = ats.session_details(requests.Session()).get_adapter("https://exemple.fr").max_retries
    assert (regles.total, regles.connect, regles.read) == (3, 1, 1)
    ordinaires = collecte.session().get_adapter("https://exemple.fr").max_retries
    assert (ordinaires.total, ordinaires.connect, ordinaires.read) == (3, None, None)
