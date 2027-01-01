"""Recherche hybride locale. Les filtres de suivi restent appliqués en SQL."""
import logging
import re
import threading

from src import base, modele, regles

VERSION = modele.REVISION + "-missions1"
BRUIT = {"de", "en", "et", "les", "des", "du", "le", "la", "un", "une", "d", "l", "stage", "stagiaire"}
VERROU = threading.Lock()


def reglages():
    return regles.lire_config("tri.yaml")["classement"]


etat = "Texte"


def passage(titre, description):
    texte = " ".join((description or "").split())
    section = re.search(r"\b(?:vos missions|tes missions|votre mission|le poste|missions principales|"
                        r"your role|what you.ll do|responsibilities|your missions)\b", texte, re.I)
    if section:
        texte = texte[section.start():] + " " + texte[:section.start()]
    return "passage: " + titre + ". " + texte[:3000]


def indexer():
    global etat
    if not modele.disponible():
        return
    with VERROU:
        etat = "Indexation locale"
        try:
            with base.connexion() as con:
                lignes = con.execute(
                    "select id,titre,description from offres left join vecteurs on offre_id_e5=id "
                    "where type_contrat like 'stage%' and doublon=0 and (version is null or version!=?) "
                    "order by exclusion is null desc, est_data desc, derniere_vue desc", (VERSION,)).fetchall()
            for i in range(0, len(lignes), 8):
                lot = lignes[i:i+8]
                vecteurs = modele.encoder([passage(o["titre"], o["description"]) for o in lot])
                with base.connexion() as con:
                    con.executemany(
                        "insert or replace into vecteurs select id,?,? from offres "
                        "where id=? and titre=? and description is ?",
                        [(VERSION, v.tobytes(), o["id"], o["titre"], o["description"]) for o, v in zip(lot, vecteurs)])
                etat = f"Indexation locale {i + len(lot)}/{len(lignes)}"
            etat = "Texte + E5"
        except Exception:
            etat = "Texte · E5 indisponible"
            logging.exception("Indexation E5 interrompue")


def similarites(con, profil, texte):
    if not modele.disponible():
        return {}, {}, set()
    lignes = con.execute("select offre_id_e5,vecteur from vecteurs join offres on id=offre_id_e5 "
                         "where version=? and doublon=0 and type_contrat like 'stage%'", (VERSION,)).fetchall()
    if not lignes:
        return {}, {}, set()
    import numpy as np
    ids = [o[0] for o in lignes]
    matrice = np.frombuffer(b"".join(o[1] for o in lignes), dtype=np.float32).reshape(len(ids), 384)
    projets = [p.get("titre", "") for p in profil.get("cv", {}).get("projets", [])]
    config = reglages()
    cible = (config["objectif"] + ". " + ", ".join(profil.get("competences", []))[:500]
             + ". " + ". ".join(filter(None, projets))[:350])
    def calcul(question):
        scores = matrice @ modele.requete(question)
        # Les cosinus E5 sont concentrés. Utiliser l'écart au corpus, pas un seuil absolu.
        return (scores - scores.mean()) / max(float(scores.std()), 0.01)
    sujet = calcul(config["objectif"])
    domaine = (1 - config["part_profil"]) * sujet + config["part_profil"] * calcul(cible)
    rappels = {ids[i] for i in sujet.argsort()[-config["rappels_max"]:] if sujet[i] >= config["seuil_rappel"]}
    voisins = {}
    if texte and re.search(r"\w", texte):
        scores = calcul(texte)
        voisins = {ids[i]: float(scores[i]) for i in scores.argsort()[-config["voisins_max"]:]
                   if scores[i] >= config["seuil_voisin"]}
    return dict(zip(ids, domaine.tolist())), voisins, rappels


def lexical(con, texte):
    mots = list(dict.fromkeys(re.findall(r"\w+", texte.lower())))[:20]
    mots = [m for m in mots if m not in BRUIT] or mots
    if not mots:
        return {}
    # Expressions échappées, même pour les opérateurs FTS saisis par l'utilisateur.
    termes = [f'"{m}"' for m in mots]
    requete = ("select offres.id from recherche join offres on offres.rowid=recherche.rowid "
               "where recherche match ? order by bm25(recherche, 6, 4, 1)")
    exacts = con.execute(requete, (" AND ".join(termes),))
    rangs = {o[0]: 1 + 1 / (1 + i / 15) for i, o in enumerate(exacts)}
    # Une annonce citant uniquement « IA » ne suffit pas pour « chef de projet IA ».
    precis = [f'"{m}"' for m in mots if m not in {"ia", "ai", "data", "projet", "chef", "project", "manager"}]
    if {"chef", "projet"} <= set(mots) or {"project", "manager"} <= set(mots):
        precis.extend(['"chef de projet"', '"gestion de projet"', '"pilotage de projet"', '"project manager"',
                       '"project management"', '"product owner"'])
    if any(regles.en_ascii(m) in ("generative", "generatif", "genai") for m in mots):
        precis.extend(['"genai"', '"generative ai"', '"llm"', '"llms"', '"rag"', '"large language models"'])
    if precis and (len(termes) > 1 or precis != termes):
        partiels = con.execute(requete + " limit 100", (" OR ".join(precis),))
        for i, o in enumerate(partiels):
            rangs.setdefault(o[0], 0.65 / (1 + i / 30))
    return rangs


def connu(con, texte):
    """Vrai si au moins un mot cherché existe dans les offres : E5 trouve des voisins même à du charabia."""
    mots = [m for m in re.findall(r"\w+", texte.lower())[:20] if m not in BRUIT]
    return bool(mots) and con.execute("select 1 from recherche where recherche match ? limit 1",
                                      (" OR ".join(f'"{m}"' for m in mots),)).fetchone() is not None


def preparer(con, profil, texte, data, conditions, tri, ordre):
    texte = texte.strip()[:300]
    lex = lexical(con, texte) if texte else {}
    try:
        domaine, voisins, rappels = similarites(con, profil, texte)
    except Exception:
        logging.exception("E5 indisponible, recherche textuelle")
        domaine, voisins, rappels = {}, {}, set()
    if texte and not connu(con, texte):
        voisins = {}
    if data:
        if re.search(r"\b(?:ia|ai|llms?|genai|rag|nlp|machine learning|deep learning|data science)\b", texte, re.I):
            rappels.update(voisins)
            # « IA » seul apparaît aussi dans les présentations générales d'entreprises.
            if texte.casefold() not in ("ia", "ai"):
                rappels.update(i for i, note in lex.items() if note >= 1)
        con.create_function("rappel", 2, lambda i, titre: i in rappels and not regles.autre_metier(titre))
        conditions.append("(est_data = 1 or rappel(id,titre))" if rappels else "est_data = 1")
    if texte:
        con.create_function("trouve", 1, lambda i: i in lex or i in voisins)
        conditions.append("trouve(id)")
    if tri != "pertinence":
        return ordre

    criteres = profil.get("criteres", {})
    colonnes = "exclusion, zone, duree_min, duree_max, date_debut, jour_debut, souple, ouvert_m1, type_contrat"
    noms = colonnes.split(", ")
    defaut = regles.disponibilite()
    config = reglages()
    poids = config["poids"]
    en_bas = set(config["titres_en_bas"])
    def rang(identifiant, titre, score, *valeurs):
        o = dict(zip(noms, valeurs))
        compat = regles.compatibilite(o, criteres, defaut)
        bonus = poids["zone"] * (o["zone"] == criteres.get("zone_preferee", "Île-de-France"))
        mini = criteres.get("duree_min_mois") or defaut["duree_min_mois"]
        bonus += poids["bac4"] * bool(o["ouvert_m1"]) + poids["duree"] * bool(o["duree_min"] and o["duree_min"] <= mini <= o["duree_max"])
        sem = max(-2, min(3, domaine.get(identifiant, 0)))
        recherche = poids["mots_cherches"] * lex.get(identifiant, 0) + poids["voisins"] * min(3, voisins.get(identifiant, 0))
        score = (score or 0) * (poids["score_avec_recherche"] if texte else 1)
        recul = poids["titre_en_bas"] * bool(en_bas & set(re.findall(r"\w+", regles.en_ascii(titre or ""))))
        return score + poids["domaine"] * sem + bonus + recherche - poids["incompatible"] * compat - recul

    con.create_function("priorite", 12, rang)
    return f"priorite(id, titre, score, {colonnes}) desc, " + base.TRIS["recent"]
