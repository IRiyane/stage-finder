import json
from datetime import date

import pytest

from src import base, candidatures, regles
from src.nettoyage import enrichir


@pytest.fixture
def dossier(tmp_path, monkeypatch):
    racine = tmp_path / "candidatures"
    monkeypatch.setenv("STAGE_FINDER_CANDIDATURES", str(racine))
    return racine


def offres(nombre):
    base.enregistrer_offres([
        enrichir({"source": "jooble", "entreprise": f"E{i}", "titre": "Stage Data Scientist", "url": f"u{i}", "lieu": "Paris",
                  "pays": "France", "description": "Python, machine learning. Bac+4."}) for i in range(nombre)])
    regles.reanalyser()
    return {o["url"]: o["id"] for o in base.chercher_offres()[1]}


def lire(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


def exportees():
    return {o["id"] for o in lire(candidatures.exporter()[0])["offres"]}


def trier(dossier, nom, identifiants):
    candidatures.ecrire_json(dossier / "tri" / nom, [{"id": i, "decision": "ecartee", "raison": "x"} for i in identifiants])


def test_exporter(dossier):
    ids = offres(5)
    base.basculer_masquee(ids["u0"])
    base.basculer_postulee(ids["u1"], "2026-11-30")
    base.basculer_suivie(ids["u4"])
    identifiant = base.creer_profil({"competences": [], "criteres": {}})
    base.valider_profil(identifiant, ["Python"], {"debut": "2027-04-13"})
    chemin, nombre, restantes, alertes = candidatures.exporter()
    contenu = lire(chemin)
    assert nombre == restantes == 3 and alertes == contenu["alertes"] == [] and chemin.name == f"{date.today().isoformat()}.json"
    assert contenu["offres"][0]["id"] == ids["u4"] and contenu["offres"][0]["suivie"]
    assert {o["id"] for o in contenu["offres"]} == {ids["u2"], ids["u3"], ids["u4"]}
    assert contenu["profil"] == {"competences": ["Python"], "criteres": {"debut": "2027-04-13"}}


def test_offres_deja_examinees(dossier):
    ids = offres(3)
    trier(dossier, "2026-11-26.json", [ids["u1"]])
    assert exportees() == {ids["u0"], ids["u2"]}
    base.enregistrer_offres([enrichir({"source": "lever", "entreprise": "E1", "titre": "Stage Data Scientist", "url": "v1",
                                       "lieu": "Paris", "pays": "France", "description": "Python, machine learning. Bac+4."})])
    base.marquer_doublons()
    regles.reanalyser()
    assert exportees() == {ids["u0"], ids["u2"]}


def test_maximum_et_second_export_du_jour(dossier, monkeypatch):
    ids = offres(5)
    monkeypatch.setattr(candidatures.regles, "lire_config", lambda nom, lire=regles.lire_config: lire(nom) | (
        {"max_offres": 2} if nom == "candidatures.yaml" else {}))
    chemin, nombre, restantes, _ = candidatures.exporter()
    assert (nombre, restantes) == (2, 5)
    trier(dossier, chemin.name, [o["id"] for o in lire(chemin)["offres"]])
    suivant, nombre, restantes, _ = candidatures.exporter()
    assert (nombre, restantes) == (2, 3) and suivant.name == f"{date.today().isoformat()}-2.json"
    assert not {o["id"] for o in lire(chemin)["offres"]} & {o["id"] for o in lire(suivant)["offres"]}
    assert len(ids) == 5


@pytest.mark.parametrize("contenu", ["", "[{", "{}", "null", "[\"texte\"]", "[{\"sans\": 1}]", "[{\"id\": [1]}]", "[null]"])
def test_fichier_de_tri_illisible_ignore(dossier, contenu, capsys):
    ids = offres(2)
    trier(dossier, "a.json", [ids["u0"]])
    (dossier / "tri" / "b.json").write_text(contenu, encoding="utf-8-sig")
    assert exportees() == {ids["u1"]}
    candidatures.main()
    sortie = capsys.readouterr().out
    assert "1 offres à examiner" in sortie and "aucun profil validé" in sortie
    assert "b.json" in sortie


def test_base_vide(dossier):
    chemin, nombre, restantes, _ = candidatures.exporter()
    assert nombre == restantes == 0 and lire(chemin)["offres"] == []
    assert lire(chemin)["alertes"] == ["aucun profil validé : choix sans compétences ni critères"]


def nouvelle(url, entreprise="E0"):
    base.enregistrer_offres([enrichir({"source": "lever", "entreprise": entreprise, "titre": "Stage Data Scientist", "url": url,
                                       "lieu": "Lyon", "pays": "France", "description": "Python. Bac+4."})])
    base.marquer_doublons()
    regles.reanalyser()


def sans_doublons():
    with base.connexion() as con:
        con.execute("update offres set doublon = 0")


def test_offre_republiee_longtemps_apres_revient(dossier):
    ids = offres(1)
    trier(dossier, "a.json", [ids["u0"], "offre-inconnue"])
    with base.connexion() as con:
        con.execute("update offres set derniere_vue = '2025-01-01T00:00:00'")
    nouvelle("v0")
    assert len(exportees()) == 1


def test_offres_sans_entreprise_independantes(dossier):
    nouvelle("w0", entreprise=None)
    premiere = exportees()
    trier(dossier, "a.json", premiere)
    nouvelle("w1", entreprise=None)
    sans_doublons()
    assert len(exportees()) == 1 and not exportees() & premiere


def test_offre_devenue_cdi_ne_cache_pas_un_stage(dossier):
    ids = offres(1)
    trier(dossier, "a.json", [ids["u0"]])
    with base.connexion() as con:
        con.execute("update offres set type_contrat = 'autre'")
    nouvelle("v0")
    assert len(exportees()) == 1


def test_un_element_illisible_ne_perd_pas_les_autres(dossier):
    ids = offres(2)
    candidatures.ecrire_json(dossier / "tri" / "a.json", [{"id": ids["u0"]}, None])
    _, nombre, _, alertes = candidatures.exporter()
    assert nombre == 1 and any("a.json" in a for a in alertes)
