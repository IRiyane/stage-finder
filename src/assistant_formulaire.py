"""Pont local facultatif de l'extension. Aucun appel à un service distant."""
import re
from functools import lru_cache

from fastapi import HTTPException, Request

from src import modele, regles

# Seuls les libellés non reconnus sont comparés, jamais les réponses de l'utilisateur.
CHAMPS = {
    "first": "Prénom, given name",
    "last": "Nom de famille, surname",
    "full": "Nom et prénom, full legal name",
    "email": "Adresse de messagerie, email address",
    "phone": "Numéro de téléphone portable, contact number",
    "city": "Ville de résidence, city of residence",
    "country": "Pays de résidence, country of residence",
    "zip": "Code postal, ZIP code",
    "linkedin": "Lien vers le profil LinkedIn",
    "github": "Lien vers le compte GitHub",
    "available": "Date de disponibilité pour commencer le stage, earliest start date",
    "duration": "Durée souhaitée du stage en mois, internship duration",
    "company": "Nom de l'employeur ou de la société, employer name",
    "role": "Fonction occupée ou intitulé du poste, job title",
    "school": "Établissement d'enseignement, university or school",
    "degree": "Diplôme préparé, degree",
    "field": "Domaine de spécialisation, field of study",
    "location": "Localisation de l'établissement ou de l'entreprise, location",
    "start": "Début de la période, from date",
    "end": "Fin de la période, to date",
    "description": "Description des missions exercées, responsibilities",
}


@lru_cache(maxsize=1)
def references():
    return modele.encoder(["query: " + s for s in CHAMPS.values()])


def suggerer(libelles):
    if not modele.disponible():
        raise HTTPException(503, "E5 indisponible")
    ref = references()
    scores = modele.encoder(["query: " + s for s in libelles]) @ ref.T
    resultat = []
    for ligne in scores:
        second, premier = ligne.argsort()[-2:]
        clair = ligne[premier] >= 0.80 and ligne[premier] - ligne[second] >= 0.012
        resultat.append(list(CHAMPS)[premier] if clair else None)
    return resultat


def suggestions(request: Request, libelles: list[str]):
    origine = request.headers.get("origin", "")
    if (not re.fullmatch(r"chrome-extension://[a-p]{32}", origine)
            or request.headers.get("x-stage-finder") != "libelles"
            or request.headers.get("host") != "127.0.0.1:8000"):
        raise HTTPException(403)
    if not 1 <= len(libelles) <= 20 or any(not 1 <= len(s) <= 110 for s in libelles):
        raise HTTPException(422)
    return suggerer(libelles)


def entree(o, formation):
    titre = o.get("titre") or ""
    gauche, droite = (re.split(r"\s+[–—-]\s+", titre, maxsplit=1) + [""])[:2]
    dates = o.get("dates") or {}
    resultat = {"location": o.get("lieu"), "start": dates.get("debut"), "end": dates.get("fin"),
                "description": "\n".join(o.get("puces") or [])}
    if formation:
        resultat.update(school=gauche, degree=droite or o.get("sous_titre"))
    else:
        resultat.update(company=gauche if droite else o.get("sous_titre"), role=droite or gauche)
    return resultat


def brouillon(profil):
    """Données à relire dans l'extension avant la première utilisation."""
    cv = profil["cv"]
    criteres = profil.get("criteres") or {}
    prenom, _, nom = (cv.get("nom") or "").strip().partition(" ")

    def lien(champ):
        s = cv.get(champ) or ""
        return "https://" + s if s and "://" not in s else s

    return {
        "personal": {"first": prenom, "last": nom, "email": cv.get("email"), "phone": cv.get("telephone"),
                     "city": cv.get("ville"), "linkedin": lien("linkedin"), "github": lien("github"),
                     "available": criteres.get("debut"), "until": criteres.get("fin_max", regles.disponibilite()["fin_max"]),
                     "skills": ", ".join(profil.get("competences") or [])},
        "work": [entree(o, False) for o in cv.get("experience") or []],
        "study": [entree(o, True) for o in cv.get("formation") or []],
    }
