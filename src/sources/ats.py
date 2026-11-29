import re
import threading
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

from src.nettoyage import autre_metier, est_data, texte_brut, type_contrat, zone
from src.reseau import session

TERMES_WORKDAY = ["stage", "stagiaire", "internship"]
MAX_DETAILS = 400
MAX_ECHECS = 10
MAX_ECHECS_TOTAL = 40
DELAI_DETAIL = 10


def session_details(s):
    return session(coupures=1) if isinstance(s, requests.Session) else s


def detailler(offres, fonction):
    verrou, etat = threading.Lock(), {"suite": 0, "total": 0, "arret": False}

    def essayer(o):
        if etat["arret"]:
            o["detail_rate"] = True
            return
        try:
            fonction(o)
        except (requests.RequestException, ValueError, AttributeError, TypeError):
            o["detail_rate"] = True
        with verrou:
            rate = bool(o.get("detail_rate"))
            etat["suite"], etat["total"] = etat["suite"] + 1 if rate else 0, etat["total"] + rate
            etat["arret"] = etat["arret"] or etat["suite"] >= MAX_ECHECS or etat["total"] >= MAX_ECHECS_TOTAL

    with ThreadPoolExecutor(max_workers=6) as groupe:
        list(groupe.map(essayer, offres[:MAX_DETAILS]))


def a_detailler(offres):
    stages = [o for o in offres if type_contrat(o["titre"], o["contrat_brut"]) not in ("autre", "alternance")]
    data = [o for o in stages if est_data(o["titre"])]
    return data + [o for o in stages if not est_data(o["titre"]) and not autre_metier(o["titre"])]


def offre(source, entreprise, titre, url, lieu="", pays=None, date=None, description="", contrat=""):
    return {"source": source, "entreprise": (entreprise or "").strip() or None, "titre": (titre or "").strip(), "url": url, "lieu": lieu or "",
            "pays": pays, "date_publication": date, "description": description or "", "contrat_brut": contrat or ""}


def greenhouse(s, e):
    r = s.get(f"https://boards-api.greenhouse.io/v1/boards/{e['slug']}/jobs",
              params={} if e.get("leger") else {"content": "true"}, timeout=30)
    r.raise_for_status()
    return [offre("greenhouse", e["nom"], j.get("title"), j.get("absolute_url"),
                  (j.get("location") or {}).get("name"), None, j.get("updated_at"), j.get("content"))
            for j in r.json().get("jobs", [])]


def lever(s, e):
    for hote in ([e["hote"]] if e.get("hote") else ["api.lever.co", "api.eu.lever.co"]):
        r = s.get(f"https://{hote}/v0/postings/{e['slug']}", params={"mode": "json"}, timeout=30)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        resultats = []
        for j in r.json():
            cat = j.get("categories") or {}
            listes = " ".join(f"{l.get('text', '')}\n{l.get('content', '')}" for l in j.get("lists") or [])
            resultats.append(offre("lever", e["nom"], j.get("text"), j.get("hostedUrl"),
                                   ", ".join(cat.get("allLocations") or [cat.get("location") or ""]),
                                   j.get("country"), j.get("createdAt"),
                                   f"{j.get('descriptionPlain', '')}\n{listes}\n{j.get('additionalPlain', '')}",
                                   cat.get("commitment")))
        return resultats
    raise LookupError("board Lever introuvable")


def ashby(s, e):
    r = s.get(f"https://api.ashbyhq.com/posting-api/job-board/{e['slug']}", timeout=30)
    r.raise_for_status()
    resultats = []
    for j in r.json().get("jobs", []):
        if j.get("isListed") is False:
            continue
        adresse = ((j.get("address") or {}).get("postalAddress") or {})
        lieux = [j.get("location") or ""] + [l.get("location", "") for l in j.get("secondaryLocations") or []]
        resultats.append(offre("ashby", e["nom"], j.get("title"), j.get("jobUrl"), ", ".join(filter(None, lieux)),
                               adresse.get("addressCountry"), j.get("publishedAt"), j.get("descriptionPlain"),
                               j.get("employmentType")))
    return resultats


def smartrecruiters(s, e):
    resultats, debut = [], 0
    while True:
        r = s.get(f"https://api.smartrecruiters.com/v1/companies/{e['slug']}/postings",
                  params={"country": "fr", "limit": 100, "offset": debut}, timeout=30)
        r.raise_for_status()
        donnees = r.json()
        for j in donnees.get("content", []):
            lieu = j.get("location") or {}
            resultats.append(offre("smartrecruiters", (j.get("company") or {}).get("name") or e["nom"], j.get("name"),
                                   f"https://jobs.smartrecruiters.com/{e['slug']}/{j.get('id')}",
                                   lieu.get("fullLocation") or lieu.get("city"), lieu.get("country"),
                                   j.get("releasedDate"), "", (j.get("typeOfEmployment") or {}).get("label")))
            resultats[-1]["_detail"] = f"https://api.smartrecruiters.com/v1/companies/{e['slug']}/postings/{j.get('id')}"
        debut += 100
        if debut >= donnees.get("totalFound", 0) or debut >= 2000:
            break
    s_details = session_details(s)

    def completer(o):
        r = s_details.get(o["_detail"], timeout=DELAI_DETAIL)
        r.raise_for_status()
        sections = ((r.json().get("jobAd") or {}).get("sections") or {}).values()
        o["description"] = "\n".join(f"{x.get('title', '')}\n{x.get('text', '')}" for x in sections if isinstance(x, dict))

    if not e.get("leger"):
        detailler(a_detailler(resultats), completer)
    for o in resultats:
        o.pop("_detail", None)
    return resultats


def workable(s, e):
    r = s.get(f"https://apply.workable.com/api/v1/widget/accounts/{e['slug']}", params={"details": "true"}, timeout=30)
    r.raise_for_status()
    resultats = []
    for j in r.json().get("jobs", []):
        lieux = j.get("locations") or [{"city": j.get("city"), "country": j.get("country")}]
        pays = next((l.get("countryCode") or l.get("country") for l in lieux if l.get("countryCode") or l.get("country")), None)
        resultats.append(offre("workable", e["nom"], j.get("title"), j.get("url") or j.get("shortlink"),
                               ", ".join(filter(None, [l.get("city") for l in lieux] + [j.get("country")])), pays,
                               j.get("published_on") or j.get("created_at"), j.get("description"),
                               j.get("employment_type")))
    return resultats


def recruitee(s, e):
    r = s.get(f"https://{e['slug']}.recruitee.com/api/offers/", timeout=30)
    r.raise_for_status()
    return [offre("recruitee", e["nom"], j.get("title"), j.get("careers_url"),
                  ", ".join(filter(None, [j.get("city"), j.get("location")])), j.get("country_code"),
                  j.get("published_at"), f"{j.get('description', '')}\n{j.get('requirements', '')}",
                  j.get("employment_type_code"))
            for j in r.json().get("offers", [])]


def teamtailor(s, e):
    r = s.get(f"https://{e['slug']}.teamtailor.com/jobs.rss", timeout=30)
    r.raise_for_status()
    tt = "{https://teamtailor.com/locations}"
    resultats = []
    for item in ET.fromstring(r.content).iter("item"):
        villes = [l.findtext(f"{tt}city") or l.findtext(f"{tt}name") or "" for l in item.iter(f"{tt}location")]
        pays = next((l.findtext(f"{tt}country") for l in item.iter(f"{tt}location") if l.findtext(f"{tt}country")), None)
        resultats.append(offre("teamtailor", e["nom"], item.findtext("title"), item.findtext("link"),
                               ", ".join(filter(None, villes)), pays, item.findtext("pubDate"),
                               item.findtext("description")))
    return resultats


def breezy(s, e):
    r = s.get(f"https://{e['slug']}.breezy.hr/json", timeout=30)
    r.raise_for_status()
    resultats = []
    for j in r.json():
        lieu = j.get("location") or {}
        pays = (lieu.get("country") or {}).get("id")
        resultats.append(offre("breezy", (j.get("company") or {}).get("name") or e["nom"], j.get("name"), j.get("url"),
                               lieu.get("name") or lieu.get("city"), pays if pays and pays != "worldwide" else None,
                               j.get("published_date"), "", (j.get("type") or {}).get("name")))
    return resultats


def facette_pays(facettes, nom="France"):
    trouves = []

    def parcourir(liste):
        for f in liste or []:
            valeurs = f.get("values") or []
            if valeurs and "facetParameter" in valeurs[0]:
                parcourir(valeurs)
                continue
            for v in valeurs:
                if (v.get("descriptor") or "").strip() == nom:
                    pays = "country" in f"{f.get('facetParameter', '')} {f.get('descriptor', '')}".lower()
                    trouves.append((0 if pays else 1, f.get("facetParameter"), v.get("id")))

    parcourir(facettes)
    return min(trouves)[1:] if trouves else None


def workday(s, e):
    hote, tenant, site = e["hote"], e["tenant"], e["site"]
    url = f"https://{hote}/wday/cxs/{tenant}/{site}/jobs"
    r = s.post(url, json={"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""}, timeout=30)
    r.raise_for_status()
    france = facette_pays(r.json().get("facets"))
    filtres = {france[0]: [france[1]]} if france else {}
    vues = {}
    for terme in TERMES_WORKDAY:
        debut, total = 0, None
        while debut < 2000:
            r = s.post(url, json={"appliedFacets": filtres, "limit": 20, "offset": debut, "searchText": terme}, timeout=30)
            r.raise_for_status()
            donnees = r.json()
            total = donnees.get("total") if total is None else total
            postes = donnees.get("jobPostings", [])
            for j in postes:
                vues.setdefault(j.get("externalPath"), j)
            debut += 20
            if not postes or debut >= (total or 0):
                break
    resultats = []
    for chemin, j in vues.items():
        if not chemin:
            continue
        resultats.append(offre("workday", e["nom"], j.get("title"), f"https://{hote}/{site}{chemin}",
                               j.get("locationsText"), "France" if france else None, j.get("postedOn")))
        resultats[-1]["_detail"] = f"https://{hote}/wday/cxs/{tenant}/{site}{chemin}"
    s_details = session_details(s)

    def completer(o):
        r = s_details.get(o["_detail"], timeout=DELAI_DETAIL)
        r.raise_for_status()
        info = r.json().get("jobPostingInfo") or {}
        lieu = ", ".join(filter(None, [info.get("location")] + (info.get("additionalLocations") or [])))
        o.update(description=info.get("jobDescription") or "", lieu=lieu or o["lieu"],
                 date_publication=info.get("startDate") or o["date_publication"])

    detailler(a_detailler(resultats), completer)
    for o in resultats:
        o.pop("_detail", None)
    return resultats


LECTEURS = {
    "greenhouse": greenhouse, "lever": lever, "ashby": ashby, "smartrecruiters": smartrecruiters,
    "workable": workable, "recruitee": recruitee, "teamtailor": teamtailor, "breezy": breezy, "workday": workday,
}


def depuis_url(url, nom=None):
    u = urlparse(url if "://" in url else f"https://{url}")
    hote, morceaux = u.netloc.lower(), [m for m in u.path.split("/") if m]
    detecte = detecter(u, hote, morceaux)
    if detecte:
        detecte["nom"] = nom or detecte.get("slug") or detecte.get("tenant")
    return detecte


def detecter(u, hote, morceaux):
    nom = None
    if "greenhouse.io" in hote and morceaux:
        return {"nom": nom, "ats": "greenhouse", "slug": morceaux[-1] if "embed" not in hote else u.query.split("for=")[-1]}
    if hote in ("jobs.lever.co", "jobs.eu.lever.co") and morceaux:
        return {"nom": nom, "ats": "lever", "slug": morceaux[0], "hote": "api.eu.lever.co" if ".eu." in hote else "api.lever.co"}
    if hote == "jobs.ashbyhq.com" and morceaux:
        return {"nom": nom, "ats": "ashby", "slug": morceaux[0]}
    if "smartrecruiters.com" in hote and morceaux:
        return {"nom": nom, "ats": "smartrecruiters", "slug": morceaux[0]}
    if hote == "apply.workable.com" and morceaux:
        return {"nom": nom, "ats": "workable", "slug": morceaux[0]}
    for ats, suffixe in (("recruitee", ".recruitee.com"), ("teamtailor", ".teamtailor.com"), ("breezy", ".breezy.hr")):
        if hote.endswith(suffixe):
            return {"nom": nom, "ats": ats, "slug": hote[: -len(suffixe)]}
    if hote.endswith(".myworkdayjobs.com"):
        sans_langue = [m for m in morceaux if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", m)]
        if sans_langue:
            return {"nom": nom, "ats": "workday", "hote": hote, "tenant": hote.split(".")[0], "site": sans_langue[0]}
    return None


def lire(s, entreprise):
    entreprise = dict(entreprise)
    if entreprise.get("url") and not entreprise.get("ats"):
        detecte = depuis_url(entreprise["url"], entreprise.get("nom"))
        if not detecte:
            raise ValueError(f"ATS non reconnu pour {entreprise['url']}")
        entreprise.update(detecte)
    return LECTEURS[entreprise["ats"]](s, entreprise)


def en_france(offres):
    return [o for o in offres if zone(o["lieu"], o["pays"]) in ("Île-de-France", "France")]
