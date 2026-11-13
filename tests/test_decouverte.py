from src import decouverte


def test_noms_a_sonder():
    candidats = ["Alpha", "Beta", "Gamma", "Alpha", "", "Délta"]
    existantes = [{"nom": "Alpha", "ats": "lever", "slug": "alpha"},
                  {"nom": "Beta", "ats": "workday", "tenant": "beta"},
                  {"nom": "Délta", "ats": "ashby", "slug": "delta", "manuel": True}]
    assert decouverte.noms_a_sonder(candidats, existantes) == ["Alpha", "Gamma"]
    assert decouverte.noms_a_sonder(candidats, existantes, nouveaux_seulement=True) == ["Gamma"]


def test_decouverte_nouveaux_garde_les_entreprises_connues(tmp_path, monkeypatch):
    candidats, entreprises = tmp_path / "candidats.yaml", tmp_path / "entreprises.yaml"
    candidats.write_text("noms:\n  - Alpha\n  - Gamma\n", encoding="utf-8")
    entreprises.write_text("entreprises:\n  - {nom: Alpha, ats: lever, slug: alpha, offres_france: 3}\n"
                           "  - {nom: Beta, ats: greenhouse, slug: beta, offres_france: 1}\n", encoding="utf-8")
    monkeypatch.setattr(decouverte, "CANDIDATS", candidats)
    monkeypatch.setattr(decouverte, "ENTREPRISES", entreprises)
    appels = []

    def sonder(nom, ats_nom, slug):
        appels.append((nom, ats_nom, slug))
        return {"nom": nom, "ats": ats_nom, "slug": slug, "offres_france": 2} if (nom, ats_nom) == ("Gamma", "lever") else None

    monkeypatch.setattr(decouverte, "sonder", sonder)
    decouverte.main(["--nouveaux"])
    assert {a[0] for a in appels} == {"Gamma"}
    noms = [e["nom"] for e in decouverte.charger_entreprises()]
    assert noms == ["Alpha", "Beta", "Gamma"]
    decouverte.main([])
    assert {a[0] for a in appels} == {"Gamma", "Alpha"}
    assert [e["nom"] for e in decouverte.charger_entreprises()] == ["Gamma"]
