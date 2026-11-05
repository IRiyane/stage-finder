import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from dotenv import load_dotenv

from src import base, collecte, regles, score
from src.lecture_cv import lire_cv
from src.sources import agregateurs

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_CV = base.DOSSIER_DATA / "cv"
TAILLE_MAX_CV = 10 * 1024 * 1024

app = FastAPI(title="Stage Finder")
app.mount("/static", StaticFiles(directory=RACINE / "web" / "static"), name="static")
pages = Jinja2Templates(directory=RACINE / "web" / "templates")

def date_fr(valeur):
    try:
        jour = datetime.fromisoformat(valeur)
    except (TypeError, ValueError):
        return valeur or "non précisé"
    return f"{jour.day} {regles.NOMS_MOIS[jour.month - 1]} {jour.year}"


pages.env.filters["date_fr"] = date_fr
pages.env.filters["mois_fr"] = regles.mois_fr


def completer(offres):
    profil = base.profil_actuel() or {}
    criteres = profil.get("criteres") or {}
    miennes = {c.lower() for c in profil.get("competences") or []}
    tolerance = regles.tolerance_debut()
    for o in offres:
        o["avertissements"] = regles.avertissements(o, criteres, tolerance)
        demandees = json.loads(o.get("competences") or "[]")
        o["competences_trouvees"] = [c for c in demandees if c.lower() in miennes]
        o["competences_manquantes"] = [c for c in demandees if c.lower() not in miennes]
        o["detail_score"] = json.loads(o.get("score_detail") or "{}")
    return offres


@app.get("/")
def accueil(request: Request):
    derniers = base.lancements(1)
    return pages.TemplateResponse(request, "accueil.html", {
        "profil": base.profil_actuel(), "stats": base.statistiques(), "dernier": derniers[0] if derniers else None,
    })


@app.get("/cv")
def page_cv(request: Request, enregistre: int = 0):
    return pages.TemplateResponse(request, "cv.html", {"profil": base.profil_actuel(), "enregistre": enregistre})


@app.post("/cv")
async def deposer_cv(request: Request, fichier: UploadFile = File(...)):
    contenu = await fichier.read(TAILLE_MAX_CV + 1)
    if len(contenu) > TAILLE_MAX_CV:
        return pages.TemplateResponse(
            request, "cv.html",
            {"profil": base.profil_actuel(), "erreur": "Fichier trop volumineux (10 Mo maximum)."}, status_code=400,
        )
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
        "debut": debut if re.fullmatch(r"\d{4}-\d{2}-\d{2}", debut) else None,
        "duree_min_mois": int(duree_min_mois) if duree_min_mois.isdigit() else None,
        "duree_max_mois": int(duree_max_mois) if duree_max_mois.isdigit() else None,
        "niveau": niveau or None,
        "zone_preferee": zone_preferee,
        "toute_la_france": bool(toute_la_france),
    }
    base.valider_profil(identifiant, choisies, criteres)
    score.recalculer()
    return RedirectResponse("/cv?enregistre=1", status_code=303)


@app.get("/collecte")
def page_collecte(request: Request):
    load_dotenv(RACINE / ".env", override=True)
    return pages.TemplateResponse(request, "collecte.html", {
        "etat": collecte.etat(), "lancements": base.lancements(), "cles": agregateurs.disponibles(),
        "nb_entreprises": len(collecte.entreprises()),
    })


@app.post("/collecte/lancer")
def lancer_collecte():
    collecte.lancer_en_arriere_plan()
    return RedirectResponse("/collecte", status_code=303)


@app.get("/api/collecte")
def api_collecte():
    return collecte.etat()


@app.get("/offres")
def page_offres(request: Request, q: str = "", source: str = "", zone: str = "", stage: str = "", data: str = "",
                nouvelles: str = "", tri: str = "", page: int = 1, f: str = "", ecartees: str = "",
                sans_esn: str = ""):
    tri = tri or ("pertinence" if base.profil_actuel() else "recent")
    filtres = {"q": q, "source": source, "zone": zone, "tri": tri,
               "stage": bool(stage) if f else True, "data": bool(data) if f else True, "nouvelles": bool(nouvelles),
               "ecartees": bool(ecartees), "sans_esn": bool(sans_esn)}
    total, offres = base.chercher_offres(q, source, zone, filtres["stage"], filtres["data"], filtres["nouvelles"],
                                         tri, max(page, 1), ecartees=filtres["ecartees"], sans_esn=filtres["sans_esn"])
    return pages.TemplateResponse(request, "offres.html", {
        "offres": completer(offres), "total": total, "filtres": filtres, "page": max(page, 1), "pages_total": max(1, -(-total // 50)),
        "stats": base.statistiques(), "base_url": "/offres?" + urlencode(
            [(k, v) for k, v in request.query_params.multi_items() if k != "page"]),
        "debut_dernier": base.debut_dernier_lancement(),
    })


@app.get("/offres/{identifiant}")
def page_offre(request: Request, identifiant: str):
    offre = base.lire_offre(identifiant)
    if not offre:
        return RedirectResponse("/offres", status_code=303)
    return pages.TemplateResponse(request, "offre.html", {"offre": completer([offre])[0]})
