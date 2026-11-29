import hashlib
import html
import re
from datetime import date, datetime, timedelta, timezone

from src.lecture_cv import normaliser

IDF = [
    "paris", "ile-de-france", "ile de france", "idf", "la defense", "courbevoie", "puteaux", "nanterre",
    "boulogne", "issy", "levallois", "neuilly", "clichy", "saint-denis", "st-denis", "saint denis",
    "montrouge", "malakoff", "chatillon", "meudon", "velizy", "massy", "palaiseau", "saclay", "orsay",
    "gif-sur-yvette", "guyancourt", "saint-quentin-en-yvelines", "versailles", "rueil", "suresnes",
    "saint-cloud", "sevres", "vanves", "ivry", "vitry", "villejuif", "creteil", "vincennes", "montreuil",
    "pantin", "aubervilliers", "saint-ouen", "gennevilliers", "colombes", "asnieres", "argenteuil", "cergy",
    "pontoise", "evry", "corbeil", "noisy", "marne-la-vallee", "champs-sur-marne", "roissy", "rungis", "orly",
    "elancourt", "trappes", "plaisir", "les ulis", "courtaboeuf", "bagneux", "fontenay", "charenton",
    "la garenne", "poissy", "saint-germain-en-laye", "chatou", "nogent", "bobigny", "antony", "sceaux",
    "clamart", "chaville", "viroflay", "velizy-villacoublay", "magny-les-hameaux", "les mureaux", "guyancourt",
    "hauts-de-seine", "yvelines", "essonne", "val-de-marne", "seine-saint-denis", "val-d'oise", "seine-et-marne",
]
VILLES_FRANCE = [
    "france", "lyon", "marseille", "toulouse", "bordeaux", "lille", "nantes", "rennes", "grenoble", "nice",
    "sophia", "antibes", "valbonne", "montpellier", "strasbourg", "aix-en-provence", "aix en provence", "brest",
    "toulon", "le mans", "tours", "rouen", "caen", "dijon", "clermont", "pau", "metz", "nancy", "orleans",
    "angers", "reims", "valence", "annecy", "limoges", "poitiers", "besancon", "mulhouse", "perpignan",
    "la rochelle", "le havre", "saint-etienne", "amiens", "lorient", "vannes", "cannes", "avignon", "nimes",
    "bayonne", "biarritz", "chambery", "belfort", "compiegne", "cherbourg", "saint-nazaire", "lannion",
    "villeurbanne", "blagnac", "colomiers", "merignac", "pessac", "labege", "cesson-sevigne", "marignane",
    "istres", "la ciotat", "sophia-antipolis", "elancourt",
]
ETRANGER = [
    "united kingdom", "royaume-uni", "london", "londres", "germany", "allemagne", "berlin", "munich",
    "munchen", "hamburg", "frankfurt", "spain", "espagne", "madrid", "barcelona", "barcelone", "italy",
    "italie", "milan", "rome", "netherlands", "pays-bas", "amsterdam", "belgium", "belgique", "brussels",
    "bruxelles", "switzerland", "suisse", "zurich", "geneva", "geneve", "lausanne", "luxembourg", "portugal",
    "lisbon", "lisbonne", "porto", "ireland", "irlande", "dublin", "usa", "united states", "etats-unis",
    "new york", "san francisco", "boston", "canada", "montreal", "toronto", "india", "inde", "bangalore",
    "bengaluru", "singapore", "singapour", "poland", "pologne", "warsaw", "varsovie", "sweden", "suede",
    "stockholm", "denmark", "copenhagen", "norway", "oslo", "finland", "helsinki", "austria", "vienna",
    "vienne, autriche", "czech", "prague", "romania", "bucharest", "morocco", "maroc", "casablanca", "tunisia",
    "tunis", "japan", "tokyo", "china", "shanghai", "beijing", "hong kong", "australia", "sydney", "brazil",
    "mexico", "dubai", "israel", "tel aviv", "estonia", "tallinn", "greece", "athens", "hungary", "budapest",
]
PAYS_FRANCE = {"fr", "fra", "france"}

RE_STAGE = re.compile(r"\bstages?\b|stagiaire|\binterns?\b|internship|\btrainee\b|praktikum|\bpfe\b|fin d.etudes")
RE_ALTERNANCE = re.compile(r"alternan|apprenti|apprentissage|work.study|contrat pro")
RE_PAS_STAGE = re.compile(r"\b(cdi|cdd|freelance|free lance|interim|independant|permanent|senior|lead(?! generation)|"
                          r"confirmee?|head of|principal|directeur|directrice|director)\b")
RE_DEBUTANT = re.compile(r"\b(assistant|assistante|junior)\b")
RE_AUTRE_METIER = re.compile(
    r"ressources humaines|human resources|\brh\b|\bhr\b|recrut|recruit|talent acquisition|\bpeople\b(?! (?:track|detect|count|re-?id))|"
    r"marketing|(?<!crystal )\bgrowth\b|"
    r"(?<!systeme de )(?<!systemes de )(?<!protocole de )(?<!protocoles de )"
    r"(?<!reseau de )(?<!reseaux de )"
    r"\bcommunication\b(?! (?:embarqu|numerique|sans fil|satellit|optique|quantique|radio|par laser))|"
    r"^stages? communications\b|communications (?:intern|manager)\b|social media|"
    r"journaliste|journalisme|redacteur|redactrice|redaction|\bcontent\b(?! (?:recommend|based|moderation|understanding))|evenementiel|community manager|"
    r"juridique|juriste|\blegal\b|fiscal|comptab|accounting|\bpaie\b|controle de gestion|controleur de gestion|"
    r"controleuse de gestion|audit interne|\bm&a\b|(?<!quantitative )\bfinance intern\b|tresorerie|public affairs|affaires publiques|"
    r"\bachats?\b|acheteu|(?<!aviation )\bcommercial(?:e|es|aux)?\b(?! aircraft)|\bsales\b|vendeu|"
    r"(?<!optimisation des )(?<!optimisation de )(?<!prevision des )(?<!prevision de )(?<!previsions des )(?<!previsions de )"
    r"\bventes?\b|"
    r"business develop|customer success|assistante? de direction|office manager|chief of staff|"
    r"product design|design graphique|graphiste"
)
RE_HORS_STAGE = re.compile(r"hors[- ]stages?")
RE_DATA = re.compile(
    r"\bdata\b|donnees|machine learning|\bml\b|deep learning|\bia\b|(?<!j')\bai\b|intelligence artificielle|"
    r"artificial intelligence|\bllms?\b|\bnlp\b|genai|\bgen ai\b|generati|computer vision|vision par ordinateur|"
    r"mlops|scien(ce|tist)|analytics|statisti|big data|business intelligence|(?<![-\w])bi(?![-\w])|algorithm|"
    r"recherche operationnelle|operations research|reinforcement|neural|neurones|traitement du signal|"
    r"signal processing|\brag\b|agents? ia|\bai agents?\b|data-driven|datascien|dataviz|power bi|tableau"
)


def texte_brut(valeur):
    if not valeur:
        return ""
    valeur = html.unescape(str(valeur))
    valeur = re.sub(r"<(br|/p|/li|/h\d|/div)[^>]*>", "\n", valeur, flags=re.I)
    valeur = re.sub(r"<[^>]+>", " ", valeur)
    valeur = html.unescape(valeur)
    valeur = re.sub(r"[ \t\xa0]+", " ", valeur)
    return re.sub(r"\n\s*\n+", "\n", valeur).strip()


def contient(texte, mots):
    return any(re.search(rf"(?<![a-z]){re.escape(m)}(?![a-z])", texte) for m in mots)


def zone(lieu, pays=None):
    texte = normaliser(lieu or "")
    pays = normaliser(pays or "")
    en_france = pays in PAYS_FRANCE
    if pays and not en_france and not contient(texte, IDF + VILLES_FRANCE):
        return "étranger"
    if contient(texte, IDF) or re.search(r"\b(75|77|78|91|92|93|94|95)\d{3}\b|\((75|77|78|91|92|93|94|95)\)", texte):
        return "Île-de-France"
    if en_france or contient(texte, VILLES_FRANCE) or re.search(r"\b\d{5}\b", texte) and not contient(texte, ETRANGER):
        return "France"
    if contient(texte, ETRANGER):
        return "étranger"
    return "inconnue"


def type_contrat(titre, contrat_brut="", description=""):
    tete = normaliser(f"{titre} {contrat_brut}")
    if RE_ALTERNANCE.search(tete):
        return "alternance"
    if RE_STAGE.search(tete):
        return "stage"
    if RE_PAS_STAGE.search(tete) and not RE_DEBUTANT.search(tete):
        return "autre"
    debut = RE_HORS_STAGE.sub("", normaliser(description[:600]))
    if RE_STAGE.search(debut) and not RE_ALTERNANCE.search(debut):
        return "stage ?"
    return "autre"


def est_data(titre):
    return bool(RE_DATA.search(normaliser(titre)))


def autre_metier(titre):
    return bool(RE_AUTRE_METIER.search(normaliser(titre)))


def date_iso(valeur):
    if valeur in (None, ""):
        return None
    if isinstance(valeur, (int, float)):
        secondes = valeur / 1000 if valeur > 10**11 else valeur
        return datetime.fromtimestamp(secondes, tz=timezone.utc).date().isoformat()
    texte = str(valeur).strip()
    relatif = re.search(r"(\d+)\+?\s*(day|jour)", texte, re.I)
    if relatif:
        return (date.today() - timedelta(days=int(relatif.group(1)))).isoformat()
    if re.search(r"today|aujourd|just now|hour|heure", texte, re.I):
        return date.today().isoformat()
    if re.search(r"yesterday|hier", texte, re.I):
        return (date.today() - timedelta(days=1)).isoformat()
    iso = re.match(r"(\d{4}-\d{2}-\d{2})", texte)
    if iso:
        return iso.group(1)
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(texte).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return None


def cle_doublon(entreprise, titre):
    entreprise = re.sub(r"\b(sas|sa|sarl|group|groupe|france|inc|ltd|gmbh|se)\b", "", normaliser(entreprise or ""))
    titre = re.sub(r"\(?\b[hf]\s*/\s*[hfx]\b\)?|\(?\b[mfwd]\s*/\s*[mfwd](\s*/\s*[mfwdx])?\b\)?", "", normaliser(titre or ""))
    titre = re.sub(r"\b(stage|stagiaire|internship|intern)\b", "", titre)
    return re.sub(r"[^a-z0-9]+", "", entreprise) + "|" + re.sub(r"[^a-z0-9]+", "", titre)


def identifiant(source, url, titre, entreprise):
    base = f"{source}|{url or ''}|{titre}|{entreprise}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:20]


def enrichir(offre):
    offre["description"] = texte_brut(offre.get("description"))[:30000]
    offre["zone"] = zone(offre.get("lieu"), offre.get("pays"))
    offre["type_contrat"] = type_contrat(offre["titre"], offre.get("contrat_brut") or "", offre["description"])
    offre["est_data"] = est_data(offre["titre"])
    offre["date_publication"] = date_iso(offre.get("date_publication"))
    offre["cle"] = cle_doublon(offre.get("entreprise"), offre["titre"])
    offre["id"] = identifiant(offre["source"], offre.get("url"), offre["titre"], offre.get("entreprise"))
    return offre
