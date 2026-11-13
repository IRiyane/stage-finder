import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

from src.lecture_cv import normaliser
from src.reseau import session
from src.sources import ats

RACINE = Path(__file__).resolve().parent.parent
CANDIDATS = RACINE / "config" / "candidats.yaml"
ENTREPRISES = RACINE / "config" / "entreprises.yaml"
ORDRE = ["greenhouse", "lever", "ashby", "smartrecruiters", "recruitee", "teamtailor", "breezy"]

ENTETE = """# Entreprises suivies par la collecte.
# Ajouter une entreprise : coller l'URL de sa page carrière, l'ATS est détecté tout seul.
#   - nom: Exemple
#     url: https://jobs.lever.co/exemple
# ATS reconnus dans les URL : greenhouse.io, jobs.lever.co, jobs.ashbyhq.com, smartrecruiters.com,
# apply.workable.com, *.recruitee.com, *.teamtailor.com, *.breezy.hr, *.myworkdayjobs.com
# Les entrées avec « manuel: true », une « url » ou l'ATS workday ne sont jamais effacées par la découverte.
"""


def variantes(nom):
    base = normaliser(nom).replace("&", "and")
    colle = re.sub(r"[^a-z0-9]", "", base)
    tirets = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return list(dict.fromkeys([colle, tirets]))


def compter(s, entreprise):
    try:
        offres = ats.lire(s, dict(entreprise, leger=True))
    except Exception:
        return None
    return len(ats.en_france(offres))


def sonder(nom, ats_nom, slug):
    s = session(essais=1)
    n = compter(s, {"nom": nom, "ats": ats_nom, "slug": slug})
    return {"nom": nom, "ats": ats_nom, "slug": slug, "offres_france": n} if n else None


def charger_entreprises():
    if not ENTREPRISES.exists():
        return []
    return (yaml.safe_load(ENTREPRISES.read_text(encoding="utf-8")) or {}).get("entreprises") or []


def ecrire_entreprises(entreprises):
    entreprises = sorted(entreprises, key=lambda e: normaliser(e["nom"]))
    lignes = [ENTETE, "entreprises:"]
    for e in entreprises:
        lignes.append("  - " + yaml.safe_dump(e, allow_unicode=True, default_flow_style=True, sort_keys=False).strip())
    ENTREPRISES.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def gardee(e):
    return e.get("manuel") or e.get("url") or e.get("ats") == "workday"


def noms_a_sonder(candidats, existantes, nouveaux_seulement=False):
    deja = {normaliser(e["nom"]) for e in existantes if nouveaux_seulement or gardee(e)}
    return [c for c in dict.fromkeys(c for c in candidats if c) if normaliser(c) not in deja]


def main(arguments=None):
    nouveaux_seulement = "--nouveaux" in (sys.argv[1:] if arguments is None else arguments)
    candidats = yaml.safe_load(CANDIDATS.read_text(encoding="utf-8"))["noms"]
    existantes = charger_entreprises()
    a_sonder = noms_a_sonder(candidats, existantes, nouveaux_seulement)
    print(f"{len(a_sonder)} noms à tester" + (" (nouveaux seulement)" if nouveaux_seulement else ""), flush=True)
    essais = [(nom, ats_nom, slug) for nom in a_sonder for ats_nom in ORDRE for slug in variantes(nom)]
    meilleures = {}
    with ThreadPoolExecutor(max_workers=12) as groupe:
        futurs = [groupe.submit(sonder, *essai) for essai in essais]
        for i, futur in enumerate(as_completed(futurs), 1):
            resultat = futur.result()
            if resultat:
                actuel = meilleures.get(resultat["nom"])
                if not actuel or resultat["offres_france"] > actuel["offres_france"]:
                    meilleures[resultat["nom"]] = resultat
                print(f"[{i}/{len(essais)}] {resultat['nom']} -> {resultat['ats']}/{resultat['slug']} "
                      f"({resultat['offres_france']} en France)", flush=True)
    trouvees = list(meilleures.values())
    finales = [e for e in existantes if nouveaux_seulement or gardee(e)] + trouvees
    ecrire_entreprises(finales)
    print(f"{len(trouvees)} entreprises trouvées, {len(finales)} au total dans {ENTREPRISES.name}")


if __name__ == "__main__":
    sys.exit(main())
