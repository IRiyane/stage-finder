import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path
from urllib.parse import quote, quote_plus

import yaml

from src import base, cles, recherche, regles, score
from src.nettoyage import enrichir
from src.reseau import session
from src.sources import agregateurs, ats

RACINE = Path(__file__).resolve().parent.parent
VERROU = threading.Lock()
LIMITES = {"google_jobs": 4, "jooble": 4}
SANS_NOUVEL_ESSAI = {"jooble"}
ETAT = {"en_cours": False, "taches": 0, "faites": 0, "offres": 0, "debut": None, "fin": None,
        "courant": "", "erreurs": [], "lancement": None}


def masquer(texte):
    for valeur in cles.vues():
        for forme in {valeur, quote(valeur, safe=""), quote_plus(valeur)}:
            texte = texte.replace(forme, "***")
    return texte


def reglages():
    return yaml.safe_load((RACINE / "config" / "sources.yaml").read_text(encoding="utf-8"))


def entreprises():
    chemin = RACINE / "config" / "entreprises.yaml"
    if not chemin.exists():
        return []
    return (yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}).get("entreprises") or []


def taches(config, numero=1):
    exclues = set(config.get("sources_desactivees") or [])
    liste = []
    for e in entreprises():
        source = e.get("ats")
        if not source and e.get("url"):
            source = (ats.depuis_url(e["url"]) or {}).get("ats")
        if source and source not in exclues:
            liste.append((source, e["nom"], lambda s, e=e: ats.en_france(ats.lire(s, e))))
    for nom, actif in agregateurs.disponibles().items():
        if not actif or nom in exclues:
            continue
        fonction = agregateurs.AGREGATEURS[nom][0]
        pages = (config.get("pages") or {}).get(nom, 1)
        requetes = config.get("requetes") or []
        limite = config.get(f"requetes_{nom}")
        if limite is None:
            limite = LIMITES.get(nom, len(requetes))
        if not requetes or limite <= 0:
            continue
        depart = ((numero - 1 + int(nom == "jooble")) * limite) % len(requetes)
        requetes = (requetes[depart:] + requetes[:depart])[:limite]
        if nom == "jooble":
            fonction = partial(fonction, domaine=config.get("jooble_domaine", agregateurs.JOOBLE_DOMAINE))
        for requete in requetes:
            liste.append((nom, requete, lambda s, f=fonction, q=requete, p=pages: f(s, q, p)))
    return liste


def executer(tache):
    source, libelle, fonction = tache
    s = session(0 if source in SANS_NOUVEL_ESSAI else 3)
    debut = time.time()
    offres = [enrichir(o) for o in fonction(s) if o.get("titre")]
    offres = [o for o in offres if o["zone"] != "étranger"]
    return source, libelle, offres, time.time() - debut


def bilan_source(details, source):
    return details.setdefault(source, {"offres": 0, "stages": 0, "erreurs": 0, "messages": []})


def noter_erreur(details, source, libelle, erreur):
    noter_message(details, source, f"{libelle} : {type(erreur).__name__} {masquer(str(erreur))[:160]}")


def noter_message(details, source, message):
    bilan = bilan_source(details, source)
    bilan["erreurs"] += 1
    bilan["messages"].append(message)
    with VERROU:
        ETAT["erreurs"].append(f"{source} – {message}")


def executer_taches(liste, config, details):
    total, nouvelles = 0, 0
    with ThreadPoolExecutor(max_workers=config.get("paralleles", 8)) as groupe:
        futurs = {groupe.submit(executer, t): t for t in liste}
        for futur in as_completed(futurs):
            source, libelle, _ = futurs[futur]
            bilan = bilan_source(details, source)
            try:
                _, _, offres, duree = futur.result()
                nouvelles += base.enregistrer_offres(offres)
                total += len(offres)
                bilan["offres"] += len(offres)
                bilan["stages"] += sum(o["type_contrat"].startswith("stage") for o in offres)
                non_lues = sum(bool(o.get("detail_rate")) for o in offres)
                if non_lues:
                    noter_message(details, source, f"{libelle} : {non_lues} description(s) non lue(s)")
            except Exception as erreur:
                noter_erreur(details, source, libelle, erreur)
            with VERROU:
                ETAT["faites"] += 1
                ETAT["offres"] = total
                ETAT["courant"] = f"{source} – {libelle}"
                print(f"[{ETAT['faites']}/{ETAT['taches']}] {source} – {libelle} : "
                      f"{bilan['offres']} offres cumulées, {bilan['erreurs']} erreur(s)", flush=True)
    return total, nouvelles


def collecter():
    identifiant, details, total, nouvelles, statut = None, {}, 0, 0, "échec"
    try:
        identifiant = base.debuter_lancement()
        with VERROU:
            ETAT.update({"en_cours": True, "taches": 0, "faites": 0, "offres": 0, "debut": base.maintenant(),
                         "fin": None, "courant": "", "erreurs": [], "lancement": identifiant})
        cles.toutes()
        config = reglages()
        liste = taches(config, identifiant)
        with VERROU:
            ETAT["taches"] = len(liste)
        total, nouvelles = executer_taches(liste, config, details)
        base.marquer_doublons()
        regles.reanalyser()
        score.recalculer()
        recherche.indexer()
        statut = "terminé" if total else "échec"
    except Exception as erreur:
        noter_erreur(details, "collecte", "lancement", erreur)
    finally:
        try:
            if identifiant:
                base.terminer_lancement(identifiant, statut, total, nouvelles, details)
        finally:
            with VERROU:
                ETAT.update({"en_cours": False, "fin": base.maintenant(), "courant": ""})
    return {"total": total, "nouvelles": nouvelles, "details": details}


def lancer_en_arriere_plan():
    with VERROU:
        if ETAT["en_cours"]:
            return False
        ETAT["en_cours"] = True
    threading.Thread(target=collecter, daemon=True).start()
    return True


def etat():
    with VERROU:
        return dict(ETAT, erreurs=list(ETAT["erreurs"][-20:]))


if __name__ == "__main__":
    resultat = collecter()
    for source, bilan in sorted(resultat["details"].items()):
        print(f"{source:16} {bilan['offres']:5} offres  {bilan['stages']:5} stages  {bilan['erreurs']} erreurs")
    print(f"Total : {resultat['total']} offres, {resultat['nouvelles']} nouvelles")
    sys.exit(0)
