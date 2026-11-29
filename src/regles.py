import json
import re
import unicodedata
from pathlib import Path

import yaml

from src import base
from src.lecture_cv import MOIS, RE_MOIS, charger_referentiel
from src.nettoyage import autre_metier, est_data, type_contrat

RACINE = Path(__file__).resolve().parent.parent

NOMS_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre"]
RE_JETON = re.compile(r"[a-z0-9+#]+")
RE_DATE = re.compile(
    rf"\b(?:\d{{1,2}}(?:er)? )?({RE_MOIS}) (20\d\d)\b"
    r"|\b\d{1,2}/(\d{1,2})/(20\d\d)\b|\b(\d{1,2})/(20\d\d)\b|\b(20\d\d)-(\d{2})\b"
)
RE_MOT_DEBUT = re.compile(
    r"\bdebut\b|\bdes (?:le )?(?=\d|[a-z]+\.? 20\d\d)|\ba (?:partir|compter) d[eu]\b|\bstart(?:ing| date)?\b"
    r"|\bcommencant\b|\bdemarrage\b|\bprise de poste\b"
)
RE_DUREE = re.compile(
    r"\b(?:duree|duration|stage|internship|periode|pendant|pour)\b[^.\n]{0,40}?"
    r"\b(\d{1,2})\s*(?:(?:a|-|ou|to)\s*(\d{1,2})\s*)?(?:mois|months?)\b"
    r"|\b(\d{1,2})(?:\s*(?:a|-|to)\s*(\d{1,2}))?[\s-]*(?:mois|months?)\s+(?:de\s+)?(?:stage|internship)\b"
)
RE_M2 = re.compile(
    r"etudiant(?:\(e\)|e)?s? en (?:m2|master 2|master ii|derniere annee|2(?:e|eme|nde) annee de master)"
    r"|\b(?:m2|master 2) (?:uniquement|exclusivement|obligatoire)"
    r"|(?:uniquement|exclusivement|reserve(?:e|s|es)?) (?:aux|a des|pour des|pour les) (?:etudiants? (?:en |de )?)?"
    r"(?:m2|master 2)\b|final[- ]year (?:master'?s? )?students?|last year of (?:a |your )?master"
)
RE_OUVERT_M1 = re.compile(
    r"\bm1\b|\bmaster 1\b|bac ?\+ ?4|\b4 ?(?:e|eme|ieme) annee|premiere annee de master|cesure|gap year"
)
RE_FIN_ETUDES = re.compile(
    r"fin d.etudes|\bpfe\b|end[- ]of[- ]studies|final[- ]year intern|graduation intern|fin de cursus"
)
RE_BAC5_PREP = re.compile(
    r"bac ?\+ ?5 en (?:cours|preparation)"
    r"|(?:en cours de|preparant un|preparez un|prepares un) (?:bac ?\+ ?5|master|diplome d.ingenieur)"
)
RE_NIVEAU_CITE = re.compile(
    r"bac ?\+ ?\d|\bmaster|\bm[12]\b|ecole d.ingenieur|diplome d.ingenieur|cursus ingenieur|engineering school"
    r"|fin d.etudes|cesure|\d ?(?:e|eme|ere|ieme) annee|final[- ]year|\bdegree\b|\bdiplome|graduate"
    r"|\bmsc\b|bachelor|licence|ecole de commerce|business school|universite|university"
)


def mois_iso(correspondance):
    g = correspondance.groups()
    if g[0]:
        annee, mois = int(g[1]), MOIS[g[0]]
    elif g[2]:
        annee, mois = int(g[3]), int(g[2])
    elif g[4]:
        annee, mois = int(g[5]), int(g[4])
    else:
        annee, mois = int(g[6]), int(g[7])
    return f"{annee}-{mois:02d}" if 1 <= mois <= 12 else None


def date_debut(titre, texte):
    trouvee = RE_DATE.search(titre)
    if trouvee:
        return mois_iso(trouvee)
    for mot in RE_MOT_DEBUT.finditer(texte):
        suite = sans_points_de_mois(texte[mot.end():mot.end() + 60])
        fenetre = re.match(r"[^.\n]{0,50}", suite).group(0)
        trouvee = RE_DATE.search(fenetre)
        if trouvee:
            return mois_iso(trouvee)
    return None


def duree(texte):
    for d in RE_DUREE.finditer(texte):
        mini = int(d.group(1) or d.group(3))
        maxi = int(d.group(2) or d.group(4) or mini)
        if 1 <= mini <= maxi <= 12:
            return mini, maxi
    return None, None


def niveau(texte):
    m2, fin_etudes = RE_M2.search(texte), RE_FIN_ETUDES.search(texte)
    ouvert = (m2 or fin_etudes) and RE_OUVERT_M1.search(texte)
    if m2 and not ouvert:
        return "réservé aux M2", None
    if fin_etudes:
        if ouvert:
            return None, "fin d'études ou césure"
        return "stage de fin d'études", None
    if RE_BAC5_PREP.search(texte):
        return None, "bac+5 en préparation"
    if not RE_NIVEAU_CITE.search(texte):
        return None, "niveau non précisé"
    return None, None


def sans_points_de_mois(texte):
    return re.sub(rf"\b({RE_MOIS})\.", r"\1", texte)


def en_ascii(texte):
    texte = unicodedata.normalize("NFKD", texte.replace("’", "'")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[ \t\r\f\v]+", " ", texte.lower()).strip()


def analyser(titre, description, index=None):
    titre = sans_points_de_mois(en_ascii(titre or ""))
    texte = titre + "\n" + en_ascii((description or "").replace("\n", " . "))
    exclusion, avertissement = niveau(texte)
    mini, maxi = duree(texte)
    return {"exclusion": exclusion, "niveau": avertissement, "duree_min": mini, "duree_max": maxi,
            "date_debut": date_debut(titre, texte), "competences": competences_demandees(texte, index or {})}


def mois_fr(valeur):
    try:
        annee, mois = str(valeur).split("-")[:2]
        return f"{NOMS_MOIS[int(mois) - 1]} {annee}"
    except (ValueError, IndexError):
        return valeur or "non précisé"


def lire_config(nom):
    chemin = RACINE / "config" / nom
    return (yaml.safe_load(chemin.read_text(encoding="utf-8")) if chemin.exists() else None) or {}


def tolerance_debut():
    return lire_config("tri.yaml").get("tolerance_debut_mois", 1)


def index_competences():
    index = {}
    for r in charger_referentiel():
        if not r["exact"]:
            index.setdefault(tuple(RE_JETON.findall(r["synonyme"])), r["nom"])
    return index


def competences_demandees(texte, index):
    suites = {}
    for cle, nom in index.items():
        suites.setdefault(cle[0], []).append((cle, nom))
    jetons = RE_JETON.findall(texte)
    trouvees = set()
    for i, jeton in enumerate(jetons):
        for cle, nom in suites.get(jeton, ()):
            if tuple(jetons[i:i + len(cle)]) == cle:
                trouvees.add(nom)
    return sorted(trouvees)


def noms_esn():
    return [" ".join(RE_JETON.findall(en_ascii(nom))) for nom in lire_config("esn.yaml").get("esn") or []]


def est_esn(entreprise, esn):
    nom = f" {' '.join(RE_JETON.findall(en_ascii(entreprise or '')))} "
    return any(f" {e} " in nom for e in esn)


def ecart_mois(a, b):
    return abs((int(a[:4]) - int(b[:4])) * 12 + int(a[5:7]) - int(b[5:7]))


def avertissements(offre, criteres, tolerance=1):
    liste = [offre["niveau"]] if offre.get("niveau") else []
    mini, maxi = criteres.get("duree_min_mois"), criteres.get("duree_max_mois")
    if offre.get("duree_min") and (mini and offre["duree_max"] < mini or maxi and offre["duree_min"] > maxi):
        if offre["duree_min"] == offre["duree_max"]:
            liste.append(f"durée : {offre['duree_min']} mois")
        else:
            liste.append(f"durée : {offre['duree_min']} à {offre['duree_max']} mois")
    if re.match(r"\d{4}-\d{2}", str(criteres.get("debut"))) and offre.get("date_debut") and \
            ecart_mois(offre["date_debut"], criteres["debut"]) > tolerance:
        liste.append(f"début : {mois_fr(offre['date_debut'])}")
    if criteres.get("zone_preferee") == "Île-de-France" and offre.get("zone") != "Île-de-France":
        liste.append("hors Île-de-France")
    return liste


def coeurs():
    config = lire_config("tri.yaml")
    return [{c.lower() for c in config.get(nom) or []} for nom in ("coeur_ia", "coeur_data")]


def data_par_description(titre, competences, ia, data, minimum=2):
    if autre_metier(titre or ""):
        return False
    citees = {c.lower() for c in competences}
    return bool(citees & ia) and len(citees & (ia | data)) >= minimum


def reclasser_contrats():
    with base.connexion() as con:
        lignes = con.execute("select id, titre, contrat_brut, description, type_contrat from offres "
                             "where type_contrat like 'stage%'").fetchall()
        changements = []
        for l in lignes:
            nouveau = type_contrat(l["titre"], l["contrat_brut"] or "", l["description"] or "")
            if nouveau != l["type_contrat"]:
                changements.append((nouveau, l["id"]))
        con.executemany("update offres set type_contrat = ? where id = ?", changements)
    if changements:
        base.marquer_doublons()
    return len(changements)


def reanalyser():
    reclasser_contrats()
    index, esn = index_competences(), noms_esn()
    ia, data = coeurs()
    minimum = lire_config("tri.yaml").get("data_par_description_min") or 2
    analyses = []
    for o in base.textes_offres():
        analyse = analyser(o["titre"], o["description"], index)
        analyse.update(id=o["id"], esn=int(est_esn(o["entreprise"], esn)),
                       est_data=int(est_data(o["titre"]) or data_par_description(o["titre"], analyse["competences"], ia, data,
                                                                              minimum)),
                       competences=json.dumps(analyse["competences"], ensure_ascii=False))
        analyses.append(analyse)
    base.enregistrer_analyses(analyses)
    return len(analyses)


if __name__ == "__main__":
    from src import score
    print(f"{reanalyser()} offres analysées, {score.recalculer()} scores calculés.")
