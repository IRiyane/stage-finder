import pytest

from src import base
from src.nettoyage import enrichir


def offre(source, url, description="Stage data. Python, SQL. Bac+4."):
    return enrichir({"source": source, "entreprise": "Alpha", "titre": "Stage Data Scientist", "url": url,
                     "lieu": "Paris", "pays": "France", "description": description})


def collecte(offres, recul="-1 hours"):
    lancement = base.debuter_lancement()
    with base.connexion() as con:
        con.execute("update offres set premiere_vue = '2000-01-01T00:00:00', "
                    "derniere_vue = strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', ?)", (recul,))
        con.execute("update lancements set debut = '2001-01-01T00:00:00' where id = ?", (lancement,))
    nouvelles = base.enregistrer_offres(offres)
    base.marquer_doublons()
    base.terminer_lancement(lancement, "terminé", len(offres), nouvelles, {})
    return nouvelles


def urls(**filtres):
    return [o["url"] for o in base.chercher_offres(**filtres)[1]]


def identifiant(url):
    with base.connexion() as con:
        return con.execute("select id from offres where url = ?", (url,)).fetchone()[0]


@pytest.mark.parametrize("statut, action", [("masquée", base.basculer_masquee), ("suivie", base.basculer_suivie),
                                            ("postulée", lambda i: base.basculer_postulee(i, "2026-11-06"))])
def test_meme_offre_recollectee(statut, action):
    collecte([offre("jooble", "u-jooble")])
    action(identifiant("u-jooble"))
    assert collecte([offre("jooble", "u-jooble")]) == 0
    assert urls(statut=statut) == ["u-jooble"]
    assert urls(nouvelles=True) == []
    assert urls() == ([] if statut != "suivie" else ["u-jooble"])


@pytest.mark.parametrize("statut, action", [("masquée", base.basculer_masquee), ("suivie", base.basculer_suivie),
                                            ("postulée", lambda i: base.basculer_postulee(i, "2026-11-06"))])
def test_meme_offre_revue_par_une_autre_source(statut, action):
    collecte([offre("jooble", "u-jooble")])
    action(identifiant("u-jooble"))
    assert collecte([offre("greenhouse", "u-ats", "Description bien plus longue. " * 20)]) == 0
    assert urls(statut=statut) == ["u-jooble"]
    assert urls(nouvelles=True) == []
    assert urls() == ([] if statut != "suivie" else ["u-jooble"])
    assert [c["url"] for c in base.candidatures()] == ([] if statut == "masquée" else ["u-jooble"])


def test_offre_deja_vue_ailleurs_pas_nouvelle():
    collecte([offre("jooble", "u-jooble")])
    assert collecte([offre("greenhouse", "u-ats")]) == 0
    assert urls() == ["u-ats"] and urls(nouvelles=True) == []
    assert collecte([enrichir({"source": "lever", "entreprise": "Beta", "titre": "Stage Data Analyst", "url": "u-neuve",
                               "lieu": "Paris", "pays": "France", "description": "Python. Bac+4."})]) == 1
    assert urls(nouvelles=True) == ["u-neuve"]


def test_deux_versions_suivies_une_seule_affichee():
    collecte([offre("jooble", "u-jooble"), offre("adzuna", "u-adzuna")])
    with base.connexion() as con:
        con.execute("update offres set doublon = 0")
    base.basculer_suivie(identifiant("u-jooble"))
    base.basculer_postulee(identifiant("u-adzuna"), "2026-11-06")
    collecte([offre("jooble", "u-jooble"), offre("adzuna", "u-adzuna")])
    assert urls(statut="postulée") == ["u-adzuna"] and urls(statut="suivie") == [] and urls() == []
    assert [c["url"] for c in base.candidatures()] == ["u-adzuna"]


def test_clic_sur_une_version_devenue_doublon():
    collecte([offre("jooble", "u-jooble")])
    collecte([offre("greenhouse", "u-ats")])
    assert urls() == ["u-ats"]
    base.basculer_suivie(identifiant("u-jooble"))
    assert urls(statut="suivie") == ["u-jooble"] and urls() == ["u-jooble"]
    assert [c["url"] for c in base.candidatures()] == ["u-jooble"]
    base.basculer_suivie(identifiant("u-jooble"))
    base.basculer_masquee(identifiant("u-ats"))
    assert urls(statut="masquée") == ["u-ats"] and urls() == []


def test_url_changee_sur_la_meme_source():
    collecte([offre("lever", "u-2025")])
    collecte([offre("lever", "u-2026")], recul="-10 days")
    assert urls() == ["u-2026"] and urls(nouvelles=True) == []


def test_offre_suivie_dont_l_url_change_reste_visible_et_ouverte():
    collecte([offre("lever", "u-2025")])
    base.basculer_suivie(identifiant("u-2025"))
    collecte([offre("lever", "u-2026")], recul="-40 days")
    with base.connexion() as con:
        con.execute("update lancements set debut = "
                    "strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-10 minutes')")
    liste = base.chercher_offres(statut="suivie")[1]
    assert [o["url"] for o in liste] == ["u-2025"] and not liste[0]["peut_etre_fermee"]


def test_offre_republiee_longtemps_apres_est_nouvelle():
    collecte([offre("lever", "u-2025")])
    assert collecte([offre("lever", "u-2026")], recul="-60 days") == 1
    assert urls(nouvelles=True) == ["u-2026"]


def test_cdi_et_stage_de_meme_titre_ne_se_confondent_pas():
    collecte([enrichir({"source": "lever", "entreprise": "Alpha", "titre": "Data Scientist", "url": "u-cdi",
                        "lieu": "Paris", "pays": "France", "contrat_brut": "CDI", "description": "CDI. Python."})])
    assert collecte([offre("lever", "u-stage")]) == 1
    assert urls() == ["u-stage"] and urls(nouvelles=True) == ["u-stage"]


def test_meme_collecte_meme_source_garde_la_description_la_plus_longue():
    collecte([offre("jooble", "u-longue", "Description complète. " * 20)])
    with base.connexion() as con:
        con.execute("update offres set derniere_vue = strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', '-1 minutes')")
    base.enregistrer_offres([offre("jooble", "u-courte", "court")])
    base.marquer_doublons()
    assert urls() == ["u-longue"]


def test_cdi_et_stage_dans_la_meme_collecte():
    collecte([enrichir({"source": "greenhouse", "entreprise": "Alpha", "titre": "Data Scientist", "url": "u-cdi",
                        "lieu": "Paris", "pays": "France", "contrat_brut": "CDI", "description": "CDI. Python."}),
              offre("jooble", "u-stage")])
    assert urls() == ["u-stage"]


def test_stage_ancien_et_cdi_recent_ne_partagent_pas_la_fenetre():
    collecte([offre("lever", "u-stage")])
    collecte([enrichir({"source": "lever", "entreprise": "Alpha", "titre": "Data Scientist", "url": "u-cdi",
                        "lieu": "Paris", "pays": "France", "contrat_brut": "CDI", "description": "CDI. Python."})],
             recul="-40 days")
    assert urls() == []


def test_offre_masquee_republiee_longtemps_apres_reste_masquee():
    collecte([offre("lever", "u-2025")])
    base.basculer_masquee(identifiant("u-2025"))
    assert collecte([offre("lever", "u-2026")], recul="-60 days") == 0
    assert urls() == [] and urls(nouvelles=True) == []


def test_pas_de_doublon_pendant_la_collecte():
    collecte([offre("jooble", "u-jooble")])
    base.basculer_suivie(identifiant("u-jooble"))
    base.enregistrer_offres([offre("greenhouse", "u-ats")])
    assert urls(statut="suivie") == ["u-jooble"] and urls() == ["u-jooble"]
