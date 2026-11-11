import json

import pytest

from src import base, regles, score
from src.nettoyage import enrichir


def test_competences_demandees():
    index = regles.index_competences()
    texte = regles.en_ascii("Stage Data : Python, SQL et machine learning. Le langage R est un plus.")
    trouvees = regles.competences_demandees(texte, index)
    assert {"Python", "SQL", "Machine learning"} <= set(trouvees)
    assert "R" not in trouvees
    assert regles.competences_demandees(regles.en_ascii("Stage chargé de communication interne"), index) == []


def test_esn():
    esn = regles.noms_esn()
    assert regles.est_esn("Capgemini Engineering", esn)
    assert regles.est_esn("Sopra Steria Group", esn)
    assert regles.est_esn("Business & Decision", esn)
    assert not regles.est_esn("Thales", esn)
    assert not regles.est_esn("Siixe", esn)
    assert not regles.est_esn(None, esn)


def profil_exemple():
    return {"competences": ["Python", "SQL", "Machine learning", "Deep learning", "PyTorch", "Traitement du signal"]}


def offre_notee(identifiant, titre, description):
    analyse = regles.analyser(titre, description, regles.index_competences())
    return {"id": identifiant, "titre": titre, "description": description + " ." * 300,
            "competences": json.dumps(analyse["competences"], ensure_ascii=False)}


def test_calcul_du_score():
    offres = [
        offre_notee("ia", "Stage Data Scientist", "Machine learning et deep learning avec PyTorch, NLP, LLM, RAG. "
                                                  "Python, SQL, Docker, Spark."),
        offre_notee("physique", "Stage Ingénieur Physique - Analyse de données capteurs",
                    "Mesures en laboratoire, instrumentation. Traitement du signal, simulation numérique. Python."),
        offre_notee("finance", "Stage Analyste Quantitatif - Finance de marché",
                    "Pricing d'options, risques de marché, produits structurés. Python."),
        offre_notee("communication", "Stage Communication", "Rédaction, réseaux sociaux."),
    ]
    notes = {r["id"]: r for r in score.calculer(offres, profil_exemple(), score.reglages())}
    detail = {nom: json.loads(r["score_detail"]) for nom, r in notes.items()}
    assert notes["ia"]["score"] > 80 > 50 > notes["physique"]["score"] > notes["finance"]["score"]
    assert detail["ia"] == {"domaine": 45, "competences": 22, "titre": 25, "courte": 0}
    assert detail["finance"] == {"domaine": 0, "competences": 6, "titre": 0, "courte": 0}
    assert detail["communication"] == {"domaine": 0, "competences": 0, "titre": 0, "courte": 0}


def test_description_courte_et_titre():
    courte = {"id": "c", "titre": "Stage NLP", "description": "NLP, PyTorch.",
              "competences": json.dumps(["NLP", "PyTorch"])}
    longue = courte | {"id": "l", "description": "NLP, PyTorch." + " ." * 300}
    notes = {r["id"]: json.loads(r["score_detail"]) for r in score.calculer([courte, longue], profil_exemple(),
                                                                            score.reglages())}
    assert notes["c"]["courte"] == 1 and notes["l"]["courte"] == 0
    assert notes["c"]["domaine"] == notes["l"]["domaine"] == 22
    assert [score.note_titre(t) for t in ["Stage Machine Learning", "Stage Data Analyst", "Stage Data Quality",
                                          "Stage Finance", "Stage Communication, j'ai besoin d'aide"]] == [1, 1, 0.5, 0, 0]


def test_titres_en_francais_et_en_anglais():
    titres = ["Stage Ingénieur Data", "Stage Ingénieure en science des données", "Stage Analyste de données",
              "Stage Science des données", "Stage Apprentissage automatique", "Stage Traitement du langage naturel",
              "Stage Data-Scientist", "Stage Data Engineer", "Stage Ingénieur de l'IA", "Stage Scientifique des données"]
    assert [score.note_titre(t) for t in titres] == [1] * len(titres)


def test_calculer_cas_limites():
    offres = [{"id": "a", "titre": None, "description": None, "competences": None},
              {"id": "b", "titre": "Stage", "description": "", "competences": ""},
              {"id": "c", "titre": "Stage NLP", "description": "x", "competences": "[]"}]
    notes = score.calculer(offres, {"competences": []}, score.reglages())
    assert [n["score"] for n in notes] == [0, 0, 25]
    assert score.calculer([], profil_exemple(), score.reglages()) == []


def test_listes_du_domaine_dans_le_referentiel():
    noms = {r["nom"].lower() for r in regles.charger_referentiel()}
    r = score.reglages()
    assert r["ia"] and r["data"] and not (r["ia"] | r["data"]) - noms and not r["ia"] & r["data"]
    assert sum(r["poids"].values()) == 100


@pytest.fixture
def base_temporaire(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))


def offre(entreprise, titre, url, description=""):
    return enrichir({"source": "lever", "entreprise": entreprise, "titre": titre, "url": url, "lieu": "Paris",
                     "pays": "France", "description": description})


def test_scores_esn_et_offres_fermees(base_temporaire):
    base.enregistrer_offres([
        offre("Alpha", "Stage Data Scientist", "u1", "Python, SQL, machine learning. Bac+4."),
        offre("Alpha", "Stage Data Analyst", "u2", "Python. Bac+4."),
        offre("Capgemini Engineering", "Stage Data Engineer", "u3", "Spark. Bac+4."),
    ])
    regles.reanalyser()
    assert score.recalculer() == 0
    assert base.chercher_offres()[1][0]["score"] is None

    identifiant = base.creer_profil({"competences": [], "criteres": {}, "accroche": "Data science",
                                     "projets": [], "experience": [], "formation": []})
    base.valider_profil(identifiant, ["Python", "SQL", "Machine learning"], {})
    assert score.recalculer() == 3
    total, liste = base.chercher_offres(tri="pertinence")
    assert liste[0]["url"] == "u1" and liste[0]["score"] >= liste[1]["score"] >= liste[2]["score"]
    assert [o["esn"] for o in sorted(liste, key=lambda o: o["url"])] == [0, 0, 1]

    lancement = base.debuter_lancement()
    base.terminer_lancement(lancement, "terminé", 1, 0, {})
    vue = "strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', ?)"
    with base.connexion() as con:
        con.execute(f"update offres set derniere_vue = {vue} where url = 'u1'", ("+1 day",))
        con.execute(f"update offres set derniere_vue = {vue} where url in ('u2', 'u3')", ("-2 days",))
    liste = base.chercher_offres()[1]
    assert {o["url"]: o["peut_etre_fermee"] for o in liste} == {"u1": 0, "u2": 1, "u3": 0}
    u2 = next(o["id"] for o in liste if o["url"] == "u2")
    assert base.lire_offre(u2)["peut_etre_fermee"] == 1
