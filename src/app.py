import re
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src import base
from src.lecture_cv import lire_cv

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_CV = base.DOSSIER_DATA / "cv"

app = FastAPI(title="Stage Finder")
app.mount("/static", StaticFiles(directory=RACINE / "web" / "static"), name="static")
pages = Jinja2Templates(directory=RACINE / "web" / "templates")

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def date_fr(valeur):
    try:
        jour = datetime.fromisoformat(valeur)
    except (TypeError, ValueError):
        return valeur or "non précisé"
    return f"{jour.day} {MOIS[jour.month - 1]} {jour.year}"


pages.env.filters["date_fr"] = date_fr


@app.get("/")
def accueil(request: Request):
    return pages.TemplateResponse(request, "accueil.html", {"profil": base.profil_actuel()})


@app.get("/cv")
def page_cv(request: Request, enregistre: int = 0):
    return pages.TemplateResponse(request, "cv.html", {"profil": base.profil_actuel(), "enregistre": enregistre})


@app.post("/cv")
async def deposer_cv(request: Request, fichier: UploadFile = File(...)):
    contenu = await fichier.read()
    if not contenu.startswith(b"%PDF"):
        return pages.TemplateResponse(
            request, "cv.html",
            {"profil": base.profil_actuel(), "erreur": "Ce fichier n'est pas un PDF."}, status_code=400,
        )
    DOSSIER_CV.mkdir(parents=True, exist_ok=True)
    nom = re.sub(r"[^\w.-]", "_", Path(fichier.filename or "cv.pdf").name)
    chemin = DOSSIER_CV / f"{datetime.now():%Y%m%d-%H%M%S}_{nom}"
    chemin.write_bytes(contenu)
    try:
        cv = lire_cv(chemin)
    except Exception as erreur:
        return pages.TemplateResponse(
            request, "cv.html",
            {"profil": base.profil_actuel(), "erreur": f"Impossible de lire ce PDF ({erreur})."}, status_code=400,
        )
    return RedirectResponse(f"/cv/{base.creer_profil(cv, chemin.name)}", status_code=303)


@app.get("/cv/{identifiant}")
def page_validation(request: Request, identifiant: int):
    profil = base.lire_profil(identifiant)
    if not profil:
        return RedirectResponse("/cv", status_code=303)
    return pages.TemplateResponse(request, "validation.html", {"profil": profil})


@app.post("/cv/{identifiant}")
def valider(
    identifiant: int,
    competences: list[str] = Form(default=[]),
    autres: str = Form(default=""),
    type_contrat: str = Form(default="stage"),
    debut: str = Form(default=""),
    duree_min_mois: str = Form(default=""),
    duree_max_mois: str = Form(default=""),
    niveau: str = Form(default=""),
    zone_preferee: str = Form(default="Île-de-France"),
    toute_la_france: str = Form(default=""),
):
    if not base.lire_profil(identifiant):
        return RedirectResponse("/cv", status_code=303)
    ajoutees = [c.strip() for c in autres.split(",") if c.strip()]
    choisies = list(dict.fromkeys(competences + ajoutees))
    criteres = {
        "type_contrat": type_contrat,
        "debut": debut or None,
        "duree_min_mois": int(duree_min_mois) if duree_min_mois.isdigit() else None,
        "duree_max_mois": int(duree_max_mois) if duree_max_mois.isdigit() else None,
        "niveau": niveau or None,
        "zone_preferee": zone_preferee,
        "toute_la_france": bool(toute_la_france),
    }
    base.valider_profil(identifiant, choisies, criteres)
    return RedirectResponse("/cv?enregistre=1", status_code=303)


@app.get("/offres")
def page_offres(request: Request):
    return pages.TemplateResponse(request, "offres.html", {"profil": base.profil_actuel()})
