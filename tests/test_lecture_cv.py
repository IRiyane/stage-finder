from src.lecture_cv import (
    charger_referentiel, couper_items, deduire_niveau, detecter_competences,
    lire_criteres, lire_entete, lire_entrees, lire_plage, type_section,
)


def ligne(texte, x0=38.0, gras=False, taille=9.5, droite=None):
    segments = [texte] + ([droite] if droite else [])
    return {"page": 0, "x0": x0, "segments": segments, "texte": " ".join(segments), "gras": gras, "taille": taille}


def test_plages_de_dates():
    assert lire_plage("Sept. 2023 – Juin 2028")["debut"] == "2023-09"
    assert lire_plage("Sept. 2023 – Juin 2028")["fin"] == "2028-06"
    assert lire_plage("Août 2025") == {"texte": "Août 2025", "debut": "2025-08", "fin": "2025-08"}
    assert lire_plage("Mars 2026 - aujourd'hui")["fin"] == "en cours"
    assert lire_plage("Courbevoie, France") is None


def test_sections():
    assert type_section(ligne("FORMATION", gras=True)) == "formation"
    assert type_section(ligne("COMPÉTENCES, LANGUES ET INTÉRÊTS")) == "competences"
    assert type_section(ligne("EXPÉRIENCE PROFESSIONNELLE")) == "experience"
    assert type_section(ligne("Diplôme d'ingénieur")) is None


def test_items_avec_parentheses():
    items = couper_items(" Python (avancé), SQL, machine learning (classification, validation croisée).")
    assert [i["nom"] for i in items] == ["Python", "SQL", "machine learning"]
    assert items[2]["precision"] == "classification, validation croisée"


def test_criteres_accroche():
    criteres = lire_criteres("Étudiant ingénieur, je recherche un stage de 4 à 5 mois à partir du 13 avril 2027.")
    assert criteres == {"type_contrat": "stage", "duree_min_mois": 4, "duree_max_mois": 5, "debut": "2027-04-13"}
    assert lire_criteres("Stage de 6 mois dès mars 2027")["debut"] == "2027-03-01"
    assert lire_criteres("Stage de 6 mois dès mars 2027")["duree_min_mois"] == 6


def test_entrees_et_puces():
    lignes = [
        ligne("ESILV", gras=True, droite="Courbevoie, France"),
        ligne("Diplôme d'ingénieur", droite="Sept. 2023 – Juin 2028"),
        ligne("• Cours : machine learning, réseaux de neurones,", x0=43.1),
        ligne("probabilités avancées.", x0=53.1),
        ligne("Hanyang University", gras=True, droite="Séoul"),
        ligne("• Cours : NLP.", x0=43.1),
    ]
    entrees = lire_entrees(lignes)
    assert len(entrees) == 2
    assert entrees[0]["lieu"] == "Courbevoie, France"
    assert entrees[0]["sous_titre"] == "Diplôme d'ingénieur"
    assert entrees[0]["dates"]["fin"] == "2028-06"
    assert entrees[0]["puces"] == ["Cours : machine learning, réseaux de neurones, probabilités avancées."]


def test_niveau_deduit():
    formation = [{"titre": "ESILV", "sous_titre": "Diplôme d'ingénieur",
                  "dates": {"debut": "2023-09", "fin": "2028-06"}}]
    assert deduire_niveau(formation, "2027-04-13")["niveau"] == "bac+4"
    assert deduire_niveau(formation, "2027-10-01")["niveau"] == "bac+5"


def test_entete():
    entete = lire_entete([
        ligne("Jeanne Exemple", gras=True, taille=16),
        ligne("Nanterre (92), France | +33 6 00 00 00 00 | jeanne@exemple.fr"),
        ligne("Stage Data Science", gras=True, taille=13),
        ligne("Étudiante en data, je recherche un stage de 6 mois à partir d'avril 2027."),
    ])
    assert entete["nom"] == "Jeanne Exemple"
    assert entete["email"] == "jeanne@exemple.fr"
    assert entete["zone"] == "Île-de-France"
    assert entete["titre"] == "Stage Data Science"
    assert lire_criteres(entete["accroche"])["debut"] == "2027-04-01"


def test_competences_sans_invention():
    cv = {
        "competences_declarees": couper_items("Python (avancé), Git / GitHub, statistiques et probabilités, escalade sportive"),
        "formation": [],
        "projets": [{"titre": "Projet OCR", "sous_titre": None, "puces": ["Prototype avec OCR et SQLite."]}],
        "experience": [],
    }
    for item in cv["competences_declarees"]:
        item["categorie"] = "Outils"
    competences = {c["nom"]: c for c in detecter_competences(cv, charger_referentiel())}
    assert competences["Python"]["cochee"]
    assert competences["Git"]["cochee"] and competences["GitHub"]["cochee"]
    assert "Git / GitHub" not in competences
    assert competences["Statistiques"]["cochee"] and competences["Probabilités"]["cochee"]
    assert competences["escalade sportive"]["dans_referentiel"] is False
    assert competences["OCR"]["cochee"] is False
    assert competences["SQLite"]["cochee"] is False
    assert "R" not in competences and "C" not in competences


def test_competences_factorisees():
    cv = {"competences_declarees": couper_items("préparation et nettoyage de données, intégration et transformation de données"),
          "formation": [], "projets": [], "experience": []}
    noms = {c["nom"] for c in detecter_competences(cv, charger_referentiel())}
    assert noms == {"Préparation de données", "Nettoyage de données", "Intégration de données", "Transformation de données"}
