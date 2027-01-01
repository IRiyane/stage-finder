from src import base, collecte, recherche, regles
from src.nettoyage import enrichir


def offre(nom, texte):
    return enrichir({"source": "lever", "titre": "Stage Data Scientist", "entreprise": nom,
                     "description": texte, "url": nom, "lieu": "Paris", "pays": "France"})


def test_disponibilites():
    def etat(texte):
        o = regles.analyser("Stage Data", texte)
        return regles.compatibilite(dict(o, zone="France", type_contrat="stage"), {})
    assert etat("M1. Durée 4 à 6 mois. Début le 13 avril 2027.") == 0
    assert etat("Bac + 4. Durée 4–5 mois. Début le 05/05/2027.") == 0
    assert etat("M1. Durée 4 mois. Début le 06/05/2027.") == 2
    assert etat("M1. Durée 4 mois. Début le 2027-04-12.") == 2
    assert etat("M1. Durée 4 mois. Début en mai 2027.") == 1
    assert etat("M1. Durée 4 mois.") == 1
    assert etat("M1. Durée de 5 mois.") == 2
    assert etat("Bac+5 exigé.") == 2
    assert etat("Stage de 6 mois négociable.") == 1
    assert etat("Stage de 6 mois non négociable.") == 2
    assert etat("Stage de 6 mois maximum.") == 1
    assert etat("M1. Stage de 4 mois à partir de janvier 2027.") == 1
    assert etat("M1. Stage de 6 mois. Début flexible.") == 2
    assert etat("M1. Stage de 4 mois à partir de juin 2027.") == 2
    assert etat("") == 1


def test_ordre_avant_pagination():
    base.enregistrer_offres([offre("A", "Stage de 6 mois."), offre("B", "LLM."),
                             offre("C", "Bac+4. Stage de 4 mois. Début le 15 avril 2027.")])
    assert regles.reanalyser() == 3
    assert regles.reanalyser() == 0
    with base.connexion() as con:
        con.execute("update offres set score=100 where entreprise='A'")
    for page, nom in enumerate("CBA", 1):
        total, lignes = base.chercher_offres(tri="pertinence", par_page=1, page=page)
        assert total == 3 and lignes[0]["entreprise"] == nom


def test_titres_conseil_en_bas():
    conseil = dict(offre("A", "Bac+4. Stage de 4 mois. Début le 15 avril 2027."), titre="Stage Consultant·e Stratégie IA")
    base.enregistrer_offres([conseil, offre("B", "Stage de 6 mois.")])
    regles.reanalyser()
    assert [o["entreprise"] for o in base.chercher_offres(tri="pertinence")[1]] == ["B", "A"]


def test_fts_et_mise_a_jour():
    base.enregistrer_offres([offre("A", "Stagiaire spécialisé en IA générative."), offre("B", "Stagiaire commercial")])
    assert base.chercher_offres("IA")[0] == 1
    assert base.chercher_offres("generative")[0] == 1
    assert base.chercher_offres('"() *')[0] == 0
    with base.connexion() as con:
        con.execute("insert into vecteurs select id, 'ancienne', X'00' from offres where entreprise='A'")
    base.enregistrer_offres([offre("A", "Statistiques")])
    assert base.chercher_offres("IA")[0] == 0
    with base.connexion() as con:
        assert con.execute("select count(*) from vecteurs").fetchone()[0] == 0


def test_union_texte_semantique(monkeypatch):
    direct = offre("A", "Modèles génératifs")
    indirect = offre("B", "Assistant de documentation")
    base.enregistrer_offres([direct, indirect, offre("C", "Stage marketing")])
    monkeypatch.setattr(recherche, "similarites", lambda *args: ({}, {indirect["id"]: 2.5}, set()))
    assert {o["entreprise"] for o in base.chercher_offres("generatifs", tri="pertinence")[1]} == {"A", "B"}
    base.basculer_masquee(indirect["id"])
    assert base.chercher_offres("generatifs")[0] == 1


def test_recherche_precise_sans_le_mot_exact():
    base.enregistrer_offres([offre("A", "LLM et RAG"), offre("B", "IA"), offre("C", "AI project manager")])
    assert [o["entreprise"] for o in base.chercher_offres("IA générative")[1]] == ["A"]
    assert [o["entreprise"] for o in base.chercher_offres("chef de projet IA")[1]] == ["C"]


def test_rotation(monkeypatch):
    monkeypatch.setattr(collecte, "entreprises", lambda: [])
    monkeypatch.setattr(collecte.agregateurs, "disponibles", lambda: {"google_jobs": True})
    config = collecte.reglages()
    lots = [{t[1] for t in collecte.taches(config, n)} for n in range(1, 6)]
    assert all(len(lot) == 4 for lot in lots)
    assert set.union(*lots) == set(config["requetes"])
    assert not collecte.taches(dict(config, requetes_google_jobs=0))


def test_charabia_sans_voisins(monkeypatch):
    a = offre("A", "Assistant de documentation")
    base.enregistrer_offres([a])
    monkeypatch.setattr(recherche, "similarites", lambda *args: ({}, {a["id"]: 2.5}, set()))
    assert base.chercher_offres("azertyuiop")[0] == 0
    assert base.chercher_offres("stage azertyuiop")[0] == 0
    assert base.chercher_offres("documentation azertyuiop")[0] == 1


def test_colonne_ajoutee_apres_index(monkeypatch):
    base.connexion().close()
    monkeypatch.setitem(base.COLONNES_ANALYSE, "nouvelle_colonne", "text")
    with base.connexion() as con:
        assert "nouvelle_colonne" in {l[1] for l in con.execute("pragma table_info(offres)")}


def test_raisons_a_verifier():
    assert regles.a_verifier({"duree_min": 4, "date_debut": "2027-05", "ouvert_m1": 1}) == ["jour de début non précisé"]
    assert regles.a_verifier({}) == ["durée non précisée", "début non précisé", "Bac+4 non mentionné"]


def test_bac5_sans_ecarter_a_tort():
    def exclusion(t):
        return regles.analyser("Stage Data", t)["exclusion"]
    for garde in ("Bac+5 minimum en cours de préparation.", "Bac+5 requis, en cours d'obtention.",
                  "Niveau Bac+3 à Bac+5 minimum.", "Bac+4 ou Bac+5 requis.", "Bac+4/Bac+5 exigé.",
                  "Préparation d'un Bac+5 obligatoire.", "En cours de formation Bac+5 requis.",
                  "Actuellement en formation Bac+5 obligatoire.", "Vous préparez un diplôme Bac+5 obligatoire.",
                  "Préparant un Bac+5 exigé.", "Étudiant en cours de Bac+5 exigé."):
        assert exclusion(garde) is None, garde
    for ecarte in ("Bac+5 exigé.", "Bac+5 requis.", "M2 minimum."):
        assert exclusion(ecarte) == "réservé aux M2", ecarte


def test_fin_max_vide_sans_limite():
    o = dict(regles.analyser("Stage Data", "M1. Durée 4 mois. Début le 1er septembre 2027."),
             zone="France", type_contrat="stage")
    assert regles.compatibilite(o, {}) == 2
    assert regles.compatibilite(o, {"fin_max": None}) == 0


def test_raisons_dans_la_page():
    from fastapi.testclient import TestClient
    from src.app import app
    base.enregistrer_offres([offre("A", "Data science.")])
    regles.reanalyser()
    page = TestClient(app).get("/offres").text
    assert "À vérifier : durée non précisée, début non précisé, Bac+4 non mentionné" in page
    with base.connexion() as con:
        con.execute("update offres set score=73, score_detail='{}'")
    assert "73 / 100</span>" in TestClient(app).get("/offres").text
