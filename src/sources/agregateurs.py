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


def jooble(s, requete, pages=2):
    resultats = []
    for page in range(1, pages + 1):
        r = s.post(f"https://jooble.org/api/{cles.valeur('JOOBLE_API_KEY')}",
                   json={"keywords": requete, "location": "France", "page": str(page)}, timeout=30)
        r.raise_for_status()
        lot = r.json().get("jobs", [])
        for j in lot:
            resultats.append(offre("jooble", j.get("company"), j.get("title"), j.get("link"), j.get("location"),
                                   None, j.get("updated"), j.get("snippet"), j.get("type")))
        if not lot:
            break
    return resultats


def jeton_france_travail(s):
    r = s.post("https://entreprise.francetravail.fr/connexion/oauth2/access_token", params={"realm": "/partenaire"},
               data={"grant_type": "client_credentials", "client_id": cles.valeur("FRANCE_TRAVAIL_CLIENT_ID"),
                     "client_secret": cles.valeur("FRANCE_TRAVAIL_CLIENT_SECRET"),
                     "scope": "api_offresdemploiv2 o2dsoffre"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def france_travail(s, requete, pages=2):
    entetes = {"Authorization": f"Bearer {jeton_france_travail(s)}"}
    resultats = []
    for page in range(pages):
        r = s.get("https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search", headers=entetes,
                  params={"motsCles": requete, "range": f"{page * 150}-{page * 150 + 149}"}, timeout=30)
        if r.status_code == 204:
            break
        r.raise_for_status()
        lot = r.json().get("resultats", [])
        for j in lot:
            url = (j.get("origineOffre") or {}).get("urlOrigine") or \
                f"https://candidat.francetravail.fr/offres/recherche/detail/{j.get('id')}"
            resultats.append(offre("france_travail", (j.get("entreprise") or {}).get("nom"), j.get("intitule"), url,
                                   (j.get("lieuTravail") or {}).get("libelle"), "France", j.get("dateCreation"),
                                   j.get("description"), f"{j.get('typeContratLibelle', '')} {j.get('natureContrat', '')}"))
        if len(lot) < 150:
            break
    return resultats


def ip_publique(s):
    if cles.valeur("CAREERJET_USER_IP"):
        return cles.valeur("CAREERJET_USER_IP")
    try:
        return s.get("https://api.ipify.org", timeout=10).text.strip()
    except Exception:
        return "127.0.0.1"


def careerjet(s, requete, pages=2):
    ip = ip_publique(s)
    resultats = []
    for page in range(1, pages + 1):
        r = s.get("https://search.api.careerjet.net/v4/query", auth=(cles.valeur("CAREERJET_API_KEY"), ""), params={
            "locale_code": "fr_FR", "keywords": requete, "location": "France", "page": page, "page_size": 50,
            "user_ip": ip, "user_agent": s.headers["User-Agent"],
        }, timeout=30)
        r.raise_for_status()
        lot = r.json().get("jobs", [])
        for j in lot:
            resultats.append(offre("careerjet", j.get("company"), j.get("title"), j.get("url"),
                                   j.get("locations") or j.get("location"), None, j.get("date"),
                                   j.get("description"), j.get("contract_type") or ""))
        if len(lot) < 50:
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
    "france_travail": (france_travail, ["FRANCE_TRAVAIL_CLIENT_ID", "FRANCE_TRAVAIL_CLIENT_SECRET"]),
    "careerjet": (careerjet, ["CAREERJET_API_KEY"]),
    "google_jobs": (serpapi, ["SERPAPI_API_KEY"]),
}


def disponibles():
    valeurs = cles.toutes()
    return {nom: all(valeurs[cle] for cle in noms) for nom, (_, noms) in AGREGATEURS.items()}
