import pytest

from src import base, regles
from src.nettoyage import enrichir


def test_offres_ecartees():
    assert regles.analyser("Stage de fin d'études - Data Scientist (F/H)", "")["exclusion"] == "stage de fin d'études"
    assert regles.analyser("PFE - Machine Learning", "")["exclusion"] == "stage de fin d'études"
    assert regles.analyser("Data Analyst Intern", "Vous êtes étudiant(e) en M2.")["exclusion"] == "réservé aux M2"
    assert regles.analyser("Stage Data", "Stage réservé aux étudiants en Master 2.")["exclusion"] == "réservé aux M2"
    assert regles.analyser("Stage Data", "Master 2 uniquement.")["exclusion"] == "réservé aux M2"


def test_offres_non_ecartees():
    assert regles.analyser("Stage Data Analyst", "Étudiant(e) en M1 ou M2, bac+4/5.")["exclusion"] is None
    assert regles.analyser("Stage Data Analyst", "Formation bac+4 ou bac+5 en école d'ingénieur.")["exclusion"] is None
    cesure = regles.analyser("Stage de fin d'études ou de césure - Data", "")
    assert cesure["exclusion"] is None and cesure["niveau"] == "fin d'études ou césure"
    m1 = regles.analyser("Stage de fin d'études - Data", "Ouvert aux étudiants en M1.")
    assert m1["exclusion"] is None and m1["niveau"] == "fin d'études ou césure"
    assert regles.analyser("Stage Data", "Nous travaillons pour des clients en fin de mois.")["exclusion"] is None


def test_niveau():
    assert regles.analyser("Stage Data", "Vous préparez un bac+4 (M1) en école d'ingénieur.")["niveau"] is None
    assert regles.analyser("Stage Data", "Bac+5 en préparation.")["niveau"] == "bac+5 en préparation"
    assert regles.analyser("Stage Data", "En cours de master en statistique.")["niveau"] == "bac+5 en préparation"
    assert regles.analyser("Stage Data", "Python, SQL, curiosité.")["niveau"] == "niveau non précisé"
    assert regles.analyser("Stage Data", "Étudiant en école d'ingénieur.")["niveau"] is None
    assert regles.analyser("Stage Ingénieur IA", "Python, SQL.")["niveau"] == "niveau non précisé"


def test_duree():
    def duree(titre, description=""):
        a = regles.analyser(titre, description)
        return a["duree_min"], a["duree_max"]

    assert duree("Stage Data", "Stage de 6 mois à Paris.") == (6, 6)
    assert duree("Stage Data", "Durée : 4 à 6 mois.") == (4, 6)
    assert duree("6-month internship - Data Science") == (6, 6)
    assert duree("Stage Data", "Pour une période de 5 mois.") == (5, 5)
    assert duree("Stage Data", "Notre équipe a été créée il y a 6 mois.") == (None, None)
    assert duree("Stage Data", "Stage. Croissance de 30 % en 18 mois.") == (None, None)


def test_date_de_debut():
    def debut(titre, description=""):
        return regles.analyser(titre, description)["date_debut"]

    assert debut("Stage Data", "Début : avril 2027.") == "2027-04"
    assert debut("Stage Data", "Stage à partir du 13/04/2027, 5 mois.") == "2027-04"
    assert debut("Stage Data", "Dès sept. 2027") == "2027-09"
    assert debut("Data Science Intern", "Starting date: March 2027") == "2027-03"
    assert debut("Stage Data - Avril 2027") == "2027-04"
    assert debut("Stage Data", "Fondée en mars 2015, notre entreprise...") is None
    assert debut("Stage Data", "Offre publiée le 12 avril 2027.") is None
    assert debut("Stage Data", "Début immédiat. Créée en juin 2019.") is None


def test_avertissements():
    criteres = {"debut": "2027-04-13", "duree_min_mois": 4, "duree_max_mois": 5, "zone_preferee": "Île-de-France"}
    loin = {"niveau": None, "duree_min": 6, "duree_max": 6, "date_debut": "2027-09", "zone": "France"}
    assert regles.avertissements(loin, criteres) == ["durée : 6 mois", "début : septembre 2027", "hors Île-de-France"]
    proche = {"niveau": "niveau non précisé", "duree_min": 4, "duree_max": 6, "date_debut": "2027-05",
              "zone": "Île-de-France"}
    assert regles.avertissements(proche, criteres) == ["niveau non précisé"]
    assert regles.avertissements(loin, {}) == []
    assert regles.avertissements(loin, {"debut": "avril 2027"}) == []
    assert regles.mois_fr("2027-09") == "septembre 2027" and regles.mois_fr(None) == "non précisé"


@pytest.fixture
def base_temporaire(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "test.db"))


def test_offres_ecartees_masquees_par_defaut(base_temporaire):
    base.enregistrer_offres([
        enrichir({"source": "lever", "entreprise": "A", "titre": "Stage Data Analyst", "url": "u1", "lieu": "Paris",
                  "pays": "France", "description": "Bac+4, stage de 5 mois."}),
        enrichir({"source": "lever", "entreprise": "B", "titre": "Stage de fin d'études - Data Scientist",
                  "url": "u2", "lieu": "Paris", "pays": "France", "description": "Bac+5."}),
    ])
    assert regles.reanalyser() == 2
    total, liste = base.chercher_offres()
    assert total == 1 and liste[0]["entreprise"] == "A" and liste[0]["duree_min"] == 5
    total, liste = base.chercher_offres(ecartees=True)
    assert total == 2
    assert {o["exclusion"] for o in liste} == {None, "stage de fin d'études"}


def test_offre_data_par_sa_description(base_temporaire):
    textes = {
        "Research Intern": ("Deep learning and NLP with PyTorch.", 1),
        "Stage Data Analyst": ("Tableaux de bord.", 1),
        "Stage Ingénieur Vision": ("Computer vision et Python.", 0),
        "Stage Ingénieur Mesures Physiques": ("Analyse de données et statistiques en Python.", 0),
        "Stage Ressources humaines": ("Rejoins une société de machine learning et deep learning.", 0),
        "Stage Développeur backend": ("Python, SQL, Docker.", 0),
    }
    base.enregistrer_offres([
        enrichir({"source": "lever", "entreprise": f"E{i}", "titre": titre, "url": f"u{i}", "lieu": "Paris",
                  "pays": "France", "description": description + " Bac+4."})
        for i, (titre, (description, _)) in enumerate(textes.items())])
    regles.reanalyser()
    total, liste = base.chercher_offres(data=False)
    assert {o["titre"]: o["est_data"] for o in liste} == {t: attendu for t, (_, attendu) in textes.items()}
    assert sorted(o["titre"] for o in base.chercher_offres()[1]) == ["Research Intern", "Stage Data Analyst"]
    regles.reanalyser()
    assert base.chercher_offres()[0] == 2


def test_offre_revue_sans_description_reste_data(base_temporaire):
    def offre(description):
        return enrichir({"source": "workday", "entreprise": "Alpha", "titre": "Research Intern", "url": "u",
                         "lieu": "Paris", "pays": "France", "description": description})

    base.enregistrer_offres([offre("Deep learning and NLP with PyTorch.")])
    regles.reanalyser()
    assert base.chercher_offres()[0] == 1
    base.enregistrer_offres([offre("")])
    assert base.chercher_offres()[0] == 1
    regles.reanalyser()
    total, liste = base.chercher_offres()
    assert total == 1 and base.lire_offre(liste[0]["id"])["description"] == "Deep learning and NLP with PyTorch."
    base.enregistrer_offres([offre("Gestion de projet.")])
    regles.reanalyser()
    assert base.chercher_offres()[0] == 0
