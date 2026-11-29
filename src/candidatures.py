import json
import os
import sys
from datetime import date
from pathlib import Path

from src import base, regles

RACINE = Path(__file__).resolve().parent.parent


def dossier():
    return Path(os.environ.get("STAGE_FINDER_CANDIDATURES", RACINE / "candidatures"))


def ecrire_json(chemin, contenu):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")


def deja_examinees():
    ids, illisibles = set(), []
    for chemin in sorted((dossier() / "tri").glob("*.json")):
        try:
            contenu = json.loads(chemin.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            contenu = None
        elements = contenu if isinstance(contenu, list) else [None]
        lus = [o["id"] for o in elements if isinstance(o, dict) and isinstance(o.get("id"), str)]
        ids.update(lus)
        if len(lus) < len(elements):
            illisibles.append(chemin.name)
    return ids, illisibles


def chemin_export():
    jour, numero = date.today().isoformat(), 1
    while (dossier() / "tri" / f"{nom_export(jour, numero)}.json").exists():
        numero += 1
    return dossier() / "a_examiner" / f"{nom_export(jour, numero)}.json"


def nom_export(jour, numero):
    return jour if numero == 1 else f"{jour}-{numero}"


def exporter():
    config = regles.lire_config("candidatures.yaml")
    ids, illisibles = deja_examinees()
    groupes = base.groupes_recents(ids)
    profil = base.profil_actuel() or {}
    criteres = profil.get("criteres") or {}
    offres, restantes = [], 0
    liste = base.chercher_offres(tri="pertinence", par_page=100000)[1]
    liste.sort(key=lambda o: o["statut"] != "suivie")
    for resume in liste:
        if resume["id"] in ids or base.groupe(resume) in groupes:
            continue
        restantes += 1
        if len(offres) >= config["max_offres"]:
            continue
        o = base.lire_offre(resume["id"])
        offres.append({
            "id": o["id"], "titre": o["titre"], "entreprise": o["entreprise"], "lieu": o["lieu"], "zone": o["zone"],
            "url": o["url"], "source": o["source"], "date_publication": o["date_publication"],
            "date_debut": o["date_debut"], "duree_min": o["duree_min"], "duree_max": o["duree_max"],
            "contrat": o["type_contrat"], "suivie": resume["statut"] == "suivie", "score": o["score"],
            "peut_etre_fermee": bool(o["peut_etre_fermee"]),
            "avertissements": regles.avertissements(o, criteres, regles.tolerance_debut()),
            "competences_demandees": json.loads(o["competences"] or "[]"),
            "description": (o["description"] or "")[:config["description_max"]],
        })
    chemin = chemin_export()
    alertes = [f"fichier de tri illisible, ignoré : {nom}" for nom in illisibles]
    if not profil:
        alertes.append("aucun profil validé : choix sans compétences ni critères")
    ecrire_json(chemin, {"alertes": alertes, "profil": {"competences": profil.get("competences") or [], "criteres": criteres},
                         "offres": offres})
    return chemin, len(offres), restantes, alertes


def main():
    chemin, exportees, restantes, alertes = exporter()
    print(f"{exportees} offres à examiner sur {restantes} non examinées : {chemin.name}")
    for alerte in alertes:
        print(alerte)


if __name__ == "__main__":
    sys.exit(main())
