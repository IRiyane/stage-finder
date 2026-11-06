import re

from src import cles

from src.sources.ats import offre


def adzuna(s, requete, pages=2):
    resultats = []
    for page in range(1, pages + 1):
        r = s.get(f"https://api.adzuna.com/v1/api/jobs/fr/search/{page}", params={
            "app_id": cles.valeur("ADZUNA_APP_ID"), "app_key": cles.valeur("ADZUNA_APP_KEY"),
            "what": requete, "results_per_page": 50, "max_days_old": 90, "content-type": "application/json",
        }, timeout=30)
        r.raise_for_status()
        lot = r.json().get("results", [])
        for j in lot:
            lieu = j.get("location") or {}
            resultats.append(offre("adzuna", (j.get("company") or {}).get("display_name"), j.get("title"),
                                   j.get("redirect_url"), ", ".join(lieu.get("area") or [lieu.get("display_name", "")]),
                                   "France", j.get("created"), j.get("description"), j.get("contract_type")))
        if len(lot) < 50:
            break
    return resultats


JOOBLE_DOMAINE = "fr.jooble.org"


def domaine_jooble(domaine):
    return domaine if re.fullmatch(r"([a-z]{2}\.)?jooble\.org", str(domaine)) else JOOBLE_DOMAINE


def jooble(s, requete, pages=1, domaine=JOOBLE_DOMAINE):
    resultats = []
    for page in range(1, pages + 1):
        r = s.post(f"https://{domaine_jooble(domaine)}/api/{cles.valeur('JOOBLE_API_KEY')}",
                   json={"keywords": requete, "location": "France", "page": str(page)}, timeout=30)
        r.raise_for_status()
        lot = r.json().get("jobs", [])
        for j in lot:
            resultats.append(offre("jooble", j.get("company"), j.get("title"), j.get("link"), j.get("location"),
                                   None, j.get("updated"), j.get("snippet"), j.get("type")))
        if not lot:
            break
    return resultats


def serpapi(s, requete, pages=1):
    resultats, jeton = [], None
    for _ in range(pages):
        params = {"engine": "google_jobs", "q": requete, "location": "France", "hl": "fr", "gl": "fr",
                  "api_key": cles.valeur("SERPAPI_API_KEY")}
        if jeton:
            params["next_page_token"] = jeton
        r = s.get("https://serpapi.com/search.json", params=params, timeout=60)
        r.raise_for_status()
        donnees = r.json()
        for j in donnees.get("jobs_results", []):
            liens = j.get("apply_options") or []
            extensions = j.get("detected_extensions") or {}
            resultats.append(offre("google_jobs", j.get("company_name"), j.get("title"),
                                   liens[0]["link"] if liens else j.get("share_link"), j.get("location"), None,
                                   extensions.get("posted_at"), j.get("description"),
                                   extensions.get("schedule_type") or ""))
        jeton = (donnees.get("serpapi_pagination") or {}).get("next_page_token")
        if not jeton:
            break
    return resultats


AGREGATEURS = {
    "adzuna": (adzuna, ["ADZUNA_APP_ID", "ADZUNA_APP_KEY"]),
    "jooble": (jooble, ["JOOBLE_API_KEY"]),
    "google_jobs": (serpapi, ["SERPAPI_API_KEY"]),
}


def disponibles():
    valeurs = cles.toutes()
    return {nom: all(valeurs[cle] for cle in noms) for nom, (_, noms) in AGREGATEURS.items()}
