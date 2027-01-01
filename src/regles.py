import json
import calendar
import hashlib
from datetime import date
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
    r"\bdebut\b|\bdes (?:le )?(?=\d|[a-z]+\.? 20\d\d)|\ba (?:partir|compter) (?:d[eu]\b|d')|\bstart(?:ing| date)?\b"
    r"|\bcommencant\b|\bdemarrage\b|\bprise de poste\b"
)
RE_DUREE = re.compile(
    r"\b(?:duree|duration|stage|internship|periode|pendant|pour)\b[^.\n]{0,40}?"
    r"\b(\d{1,2})\s*(?:(?:a|-|ou|to|/)\s*(\d{1,2})\s*)?(?:mois|months?)\b"
    r"|\b(\d{1,2})(?:\s*(?:a|-|to)\s*(\d{1,2}))?[\s-]*(?:mois|months?)\s+(?:de\s+)?(?:stage|internship)\b"
)
RE_M2 = re.compile(
    r"etudiant(?:\(e\)|e)?s? en (?:m2|master 2|master ii|derniere annee|2(?:e|eme|nde) annee de master)\b"
    r"|\b(?:master ii|m2|master 2) (?:exige[e]?|requis[e]?|minimum|obligatoire|uniquement)\b"
    # « Bac+5 » seul : pas dans une fourchette (bac+3 à bac+5) ni un diplôme en préparation.
    r"|(?<!a )(?<!ou )(?<!- )(?<!/)(?<!/ )\bbac ?\+ ?5 (?:exige[e]?|requis[e]?|obligatoire|uniquement)\b"
    r"(?![^.\n]{0,30}\ben (?:cours|preparation))"
    r"|\b(?:m2|master 2) (?:uniquement|exclusivement|obligatoire)"
    r"|(?:uniquement|exclusivement|reserve(?:e|s|es)?) (?:aux|a des|pour des|pour les) (?:etudiants? (?:en |de )?)?"
    r"(?:m2|master 2)\b|final[- ]year (?:master'?s? )?students?|last year of (?:a |your )?master"
)
RE_OUVERT_M1 = re.compile(
    r"\bm1\b|\bmaster 1\b|bac ?\+ ?4|\b4 ?(?:e|eme|ieme) annee|premiere annee de master|cesure|gap year"
)
RE_FIN_ETUDES = re.compile(
    r"fin d.etudes?\b|\bpfe\b|end[- ]of[- ]studies|final[- ]year intern|graduation intern|fin de cursus"
)
RE_BAC5_PREP = re.compile(
    r"bac ?\+ ?5 en (?:cours|preparation)"
    r"|(?:preparation d'un|en (?:cours de )?formation|preparez un diplome|preparant un|en cours de)"
    r" (?:de )?bac ?\+ ?5"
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


def debut_trouve(titre, texte):
    trouvee = RE_DATE.search(titre)
    if trouvee:
        return trouvee
    for mot in RE_MOT_DEBUT.finditer(texte):
        suite = sans_points_de_mois(texte[mot.end():mot.end() + 60])
        fenetre = re.match(r"[^.\n]{0,50}", suite).group(0)
        trouvee = RE_DATE.search(fenetre)
        if trouvee:
            return trouvee
    return None


def duree(texte):
    for d in RE_DUREE.finditer(texte):
        mini = int(d.group(1) or d.group(3))
        maxi = int(d.group(2) or d.group(4) or mini)
        if not (d.group(2) or d.group(4)):
            if re.search(r"(?:minimum|au moins|at least)\s*(?:de )?\d+\s*(?:mois|months?)", d.group()) or re.match(
                    r"\s*(?:minimum|min\b|au moins)", texte[d.end():]):
                maxi = 12
            if re.search(r"(?:maximum|jusqu.a|up to)\s*(?:de )?\d+\s*(?:mois|months?)", d.group()) or re.match(
                    r"\s*(?:maximum|max\b|au plus)", texte[d.end():]):
                mini = 1
        if 1 <= mini <= maxi <= 12:
            return mini, maxi
    return None, None


def niveau(texte):
    en_preparation = RE_BAC5_PREP.search(texte)
    m2 = next((m for m in RE_M2.finditer(texte) if not (en_preparation and m.group().startswith("bac"))), None)
    fin_etudes = RE_FIN_ETUDES.search(texte)
    ouvert = (m2 or fin_etudes) and RE_OUVERT_M1.search(texte)
    if m2 and not ouvert:
        return "réservé aux M2", None
    if fin_etudes:
        if ouvert:
            return None, "fin d'études ou césure"
        return "stage de fin d'études", None
    if en_preparation:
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
    titre = sans_points_de_mois(en_ascii((titre or "").replace("–", "-").replace("—", "-")))
    description = (description or "").replace("–", "-").replace("—", "-")
    texte = titre + "\n" + en_ascii(description.replace("\n", " . "))
    exclusion, avertissement = niveau(texte)
    mini, maxi = duree(texte)
    debut = debut_trouve(titre, texte)
    mois = mois_iso(debut) if debut else None
    jour = None
    if mois:
        precis = re.match(r"(\d{1,2})(?:er)?(?: |/\d{1,2}/)", debut.group())
        iso = re.search(r"20\d\d-\d\d-(\d\d)", debut.string[debut.start():debut.end()+3])
        if precis or iso:
            jour = int((precis or iso).group(1))
            if not 1 <= jour <= calendar.monthrange(int(mois[:4]), int(mois[5:]))[1]:
                jour = None
    flexible = r"[^.;\n]{0,28}(?<!non )(?<!pas )\b(?:negociable|flexible|adaptable|modulable|ajustable)"
    souple = bool(re.search(r"(?:duree|mois|duration|months?)" + flexible, texte))
    debut_souple = bool(re.search(r"(?:debut|start date)" + flexible, texte))
    au_plus_tot = bool(mois and re.search(
        r"(?:a partir d[eu']|a compter d[eu']|starting from)\s*" + re.escape(debut.group()), texte))
    return {"exclusion": exclusion, "niveau": avertissement, "duree_min": mini, "duree_max": maxi,
            "jour_debut": jour, "souple": int(souple) + 2 * int(debut_souple) + 4 * int(au_plus_tot),
            "ouvert_m1": int(bool(RE_OUVERT_M1.search(texte))),
            "date_debut": mois, "competences": competences_demandees(texte, index or {})}


def ajouter_mois(debut, mois):
    annee, m = divmod(debut.month - 1 + mois, 12)
    annee += debut.year
    return date(annee, m + 1, min(debut.day, calendar.monthrange(annee, m + 1)[1]))


def disponibilite():
    return lire_config("tri.yaml")["disponibilite"]


def compatibilite(o, criteres, defaut=None):
    """0 compatible, 1 à vérifier, 2 incompatible. Une date au mois reste un intervalle."""
    if o.get("exclusion") or o.get("zone") == "étranger":
        return 2
    defaut = defaut or disponibilite()
    mini = criteres.get("duree_min_mois") or defaut["duree_min_mois"]
    maxi = criteres.get("duree_max_mois") or defaut["duree_max_mois"]
    duree = max(mini, o.get("duree_min") or mini)
    souple = o.get("souple") or 0
    incertain = 1 if souple & 1 else 2
    if duree > min(maxi, o.get("duree_max") or maxi):
        return incertain
    try:
        disponible = date.fromisoformat(criteres.get("debut") or defaut["debut"])
        fin = date.fromisoformat(criteres.get("fin_max", defaut["fin_max"]) or "9999-12-31")
        mois = o.get("date_debut")
        premier = date.fromisoformat(mois + "-01") if mois else disponible
        dernier = premier.replace(day=calendar.monthrange(premier.year, premier.month)[1])
        if o.get("jour_debut"):
            premier = dernier = premier.replace(day=o["jour_debut"])
        if ajouter_mois(disponible, duree) > fin:
            return incertain
        if dernier < disponible and souple & 4:
            return 1
        if dernier < disponible or ajouter_mois(max(disponible, premier), duree) > fin:
            return 1 if souple & 2 else 2
        if not mois or premier < disponible or ajouter_mois(dernier, duree) > fin:
            return 1
    except (ValueError, OverflowError):
        return 1
    return 0 if (o.get("ouvert_m1") and o.get("duree_min") and o.get("type_contrat") == "stage"
                 and o.get("zone") in ("France", "Île-de-France")) else 1


def a_verifier(o):
    """Ce qui manque à une offre classée « À vérifier »."""
    liste = []
    if not o.get("duree_min"):
        liste.append("durée non précisée")
    if not o.get("date_debut"):
        liste.append("début non précisé")
    elif not o.get("jour_debut"):
        liste.append("jour de début non précisé")
    if not o.get("ouvert_m1"):
        liste.append("Bac+4 non mentionné")
    return liste or ["dates à confirmer"]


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
    version = hashlib.sha256()
    for fichier in [Path(__file__), *[RACINE / "config" / f for f in
                                   ("tri.yaml", "referentiel_competences.yaml", "esn.yaml")]]:
        version.update(fichier.read_bytes())
    for o in base.textes_offres():
        empreinte = version.copy()
        empreinte.update(json.dumps([o["titre"], o["entreprise"], o["description"]], ensure_ascii=False).encode())
        if o["empreinte"] == empreinte.hexdigest():
            continue
        analyse = analyser(o["titre"], o["description"], index)
        analyse.update(id=o["id"], empreinte=empreinte.hexdigest(), esn=int(est_esn(o["entreprise"], esn)),
                       est_data=int(est_data(o["titre"]) or data_par_description(o["titre"], analyse["competences"], ia, data,
                                                                              minimum)),
                       competences=json.dumps(analyse["competences"], ensure_ascii=False))
        analyses.append(analyse)
    base.enregistrer_analyses(analyses)
    return len(analyses)


if __name__ == "__main__":
    from src import score
    print(f"{reanalyser()} offres analysées, {score.recalculer()} scores calculés.")
