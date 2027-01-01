import json
import re
import threading
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src import base, cles, collecte, recherche, regles, score
from src.lecture_cv import lire_cv
from src import assistant_formulaire
from src.sources import agregateurs

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_CV = base.DOSSIER_DATA / "cv"
TAILLE_MAX_CV = 10 * 1024 * 1024

def actualiser():
    if regles.reanalyser():
        score.recalculer()
    recherche.indexer()


@asynccontextmanager
async def demarrage(app):
    base.connexion().close()
    threading.Thread(target=actualiser, daemon=True).start()
    yield


app = FastAPI(title="Stage Finder", lifespan=demarrage)
app.post("/api/extension/libelles")(assistant_formulaire.suggestions)
app.mount("/static", StaticFiles(directory=RACINE / "web" / "static"), name="static")
pages = Jinja2Templates(directory=RACINE / "web" / "templates")

def date_fr(valeur):
    try:
        jour = datetime.fromisoformat(valeur)
    except (TypeError, ValueError):
        return valeur or "non précisé"
    return f"{jour.day} {regles.NOMS_MOIS[jour.month - 1]} {jour.year}"


def date_valide(valeur):
    try:
        return date.fromisoformat(valeur).isoformat() if len(valeur) == 10 else None
    except ValueError:
        return None


pages.env.filters["date_fr"] = date_fr
pages.env.globals["disponibilite"] = regles.disponibilite
pages.env.filters["mois_fr"] = regles.mois_fr


def completer(offres):
    profil = base.profil_actuel() or {}
    criteres = profil.get("criteres") or {}
    miennes = {c.lower() for c in profil.get("competences") or []}
    tolerance = regles.tolerance_debut()
    defaut = regles.disponibilite()
    for o in offres:
        o["compat"] = regles.compatibilite(o, criteres, defaut)
        o["a_verifier"] = regles.a_verifier(o) if o["compat"] == 1 else []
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
    profil = base.profil_actuel()
    return pages.TemplateResponse(request, "cv.html", {
        "profil": profil, "enregistre": enregistre,
        "brouillon": assistant_formulaire.brouillon(profil) if (
            profil and request.headers.get("host") == "127.0.0.1:8000") else None,
    }, headers={"Cache-Control": "no-store"})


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
    fin_max: str = Form(default=""),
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
        "debut": date_valide(debut),
        "fin_max": date_valide(fin_max),
        "duree_min_mois": int(duree_min_mois) if re.fullmatch(r"[0-9]{1,2}", duree_min_mois) else None,
        "duree_max_mois": int(duree_max_mois) if re.fullmatch(r"[0-9]{1,2}", duree_max_mois) else None,
        "niveau": niveau or None,
        "zone_preferee": zone_preferee,
        "toute_la_france": bool(toute_la_france),
    }
    base.valider_profil(identifiant, choisies, criteres)
    score.recalculer()
    return RedirectResponse("/cv?enregistre=1", status_code=303)


@app.get("/collecte")
def page_collecte(request: Request, cles_enregistrees: int = 0):
    return pages.TemplateResponse(request, "collecte.html", {
        "etat": collecte.etat(), "lancements": base.lancements(), "cles": agregateurs.disponibles(),
        "nb_entreprises": len(collecte.entreprises()), "champs": cles.etats(),
        "cles_enregistrees": cles_enregistrees,
    })


@app.post("/collecte/cles")
async def enregistrer_cles(request: Request):
    formulaire = await request.form()
    if formulaire.get("supprimer") in cles.CHAMPS:
        cles.supprimer(formulaire["supprimer"])
        return RedirectResponse("/collecte?cles_enregistrees=1#cles", status_code=303)
    refusees = [nom for nom in cles.CHAMPS
                if str(formulaire.get(nom, "")).strip() and not cles.enregistrer(nom, str(formulaire[nom]))]
    return RedirectResponse(f"/collecte?cles_enregistrees={2 if refusees else 1}#cles", status_code=303)


@app.post("/collecte/lancer")
def lancer_collecte():
    collecte.lancer_en_arriere_plan()
    return RedirectResponse("/collecte", status_code=303)


@app.get("/api/collecte")
def api_collecte():
    return collecte.etat()


@app.get("/offres")
def page_offres(request: Request, q: str = "", zone: str = "", stage: str = "", data: str = "",
                nouvelles: str = "", tri: str = "", page: int = 1, f: str = "", niveau: str = "",
                duree: str = "", statut: str = "", entreprise: str = ""):
    tri = tri or ("pertinence" if q.strip() or base.profil_actuel() else "recent")
    entreprise = entreprise.strip()
    filtres = {"q": q, "zone": zone, "tri": tri,
               "stage": bool(stage) if f else True, "data": bool(data) if f else True, "nouvelles": bool(nouvelles),
               "niveau": "bac45" if niveau == "bac45" else "bac4",
               "duree": {str(d): d for d in base.DUREES}.get(duree), "statut": statut, "entreprise": entreprise}
    total, offres = base.chercher_offres(q, zone, filtres["stage"], filtres["data"], filtres["nouvelles"],
                                         tri, max(page, 1), ecartees=filtres["niveau"] == "bac45",
                                         statut=statut, duree=filtres["duree"], entreprise=entreprise)
    autres = [(k, v) for k, v in request.query_params.multi_items() if k not in ("page", "entreprise")]
    return pages.TemplateResponse(request, "offres.html", {
        "moteur": recherche.etat, "offres": completer(offres), "total": total, "filtres": filtres,
        "page": max(page, 1), "pages_total": max(1, -(-total // 50)),
        "stats": base.statistiques() if not offres else {}, "statuts": base.STATUTS, "durees": base.DUREES,
        "retour": request.url.path + ("?" + request.url.query if request.url.query else ""), "base_url": "/offres?" + urlencode(
            [(k, v) for k, v in request.query_params.multi_items() if k != "page"]),
        "debut_dernier": base.debut_dernier_lancement(), "sans_entreprise": "/offres?" + urlencode(autres),
        "lien_entreprise": "/offres?" + (urlencode(autres) + "&" if autres else "") + "entreprise=",
    })


@app.get("/api/apercu/{identifiant}")
def apercu(identifiant: str):
    o = base.lire_offre(identifiant)
    return {"description": o["description"] if o else None}


@app.get("/offres/{identifiant}")
def page_offre(request: Request, identifiant: str, enregistre: int = 0):
    offre = base.lire_offre(identifiant)
    if not offre:
        return RedirectResponse("/offres", status_code=303)
    return pages.TemplateResponse(request, "offre.html", {
        "offre": completer([offre])[0], "suivi": base.lire_suivi(identifiant) or {}, "statuts": base.STATUTS,
        "enregistre": enregistre, "aujourdhui": date.today().isoformat(),
    })


@app.post("/offres/{identifiant}/suivi")
def suivre_offre(identifiant: str, statut: str = Form(default=""), date_candidature: str = Form(default=""),
                 repechee: str = Form(default="")):
    if not base.lire_offre(identifiant):
        return RedirectResponse("/offres", status_code=303)
    statut = statut if statut in base.STATUTS else None
    candidature = date_valide(date_candidature) if statut == "postulée" else None
    base.enregistrer_suivi(identifiant, statut, candidature, bool(repechee))
    return RedirectResponse(f"/offres/{identifiant}?enregistre=1", status_code=303)


def retour_valide(retour, identifiant):
    return retour if re.fullmatch(r"/offres(\?[\w%&=+.,~-]*)?", retour) else f"/offres/{identifiant}"


@app.post("/offres/{identifiant}/suivre")
def basculer_suivi(identifiant: str, retour: str = Form(default="")):
    if not base.lire_offre(identifiant):
        return RedirectResponse("/offres", status_code=303)
    base.basculer_suivie(identifiant)
    retour = retour_valide(retour, identifiant)
    ancre = "" if retour.startswith(f"/offres/{identifiant}") else f"#o-{identifiant}"
    return RedirectResponse(retour + ancre, status_code=303)


@app.post("/offres/{identifiant}/postuler")
def postuler(identifiant: str, retour: str = Form(default="")):
    if not base.lire_offre(identifiant):
        return RedirectResponse("/offres", status_code=303)
    base.basculer_postulee(identifiant, date.today().isoformat())
    retour = retour_valide(retour, identifiant)
    return RedirectResponse(retour, status_code=303)


@app.post("/offres/{identifiant}/masquer")
def masquer(identifiant: str, retour: str = Form(default="")):
    if not base.lire_offre(identifiant):
        return RedirectResponse("/offres", status_code=303)
    base.basculer_masquee(identifiant)
    return RedirectResponse(retour_valide(retour, identifiant), status_code=303)


@app.get("/candidatures")
def page_candidatures(request: Request):
    liste = base.candidatures()
    groupes = {s: [c for c in liste if c["statut"] == s] for s in ["suivie", "postulée"]}
    return pages.TemplateResponse(request, "candidatures.html", {
        "groupes": groupes, "total": len(liste),
    })


@app.get("/competences")
def page_competences(request: Request):
    nb_offres, compteur = base.competences_demandees()
    miennes = {c.lower() for c in (base.profil_actuel() or {}).get("competences") or []}
    lignes = [{"nom": nom, "offres": n, "part": round(100 * n / nb_offres), "mienne": nom.lower() in miennes}
              for nom, n in compteur.most_common(40)]
    return pages.TemplateResponse(request, "competences.html", {
        "lignes": lignes, "nb_offres": nb_offres, "profil": bool(miennes),
    })
