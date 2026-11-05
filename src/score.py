import json
import math
import re
from collections import Counter

from src import base, regles
from src.nettoyage import est_data

POIDS = {"similarite": 40, "competences": 35, "titre": 25}
MOTS_VIDES = set("""
le la les un une des du de d l et ou en au aux a ce ces cet cette son sa ses leur leurs nous vous ils elles on qui que
quoi dont par pour sur sous dans avec sans plus moins tres est sont etre avoir ete fait faire votre vos notre nos
mon ma mes ton ta tes se ne pas y il elle je tu lui eux comme mais donc car si tout tous toute toutes autre autres
the and or of to in on at for with by from as is are be was were this that these those an it its our your their you we
they will can not all any more such into about other has have had which who whom what when where how
""".split())
RE_TITRE_FORT = re.compile(
    r"\bdata\b|datascien|machine learning|\bml\b|deep learning|\bia\b|\bai\b|intelligence artificielle"
    r"|artificial intelligence|\bllms?\b|\bnlp\b|computer vision|vision par ordinateur|mlops|genai|generative"
)


def mots(texte):
    return [m for m in regles.RE_JETON.findall(regles.en_ascii(texte or "")) if len(m) > 1 and m not in MOTS_VIDES]


def texte_profil(profil):
    cv = profil["cv"]
    morceaux = list(profil["competences"]) + [cv.get("accroche") or ""]
    for section in ("projets", "experience", "formation"):
        for entree in cv.get(section) or []:
            morceaux += [entree.get("titre") or "", entree.get("sous_titre") or ""] + list(entree.get("puces") or [])
    return " ".join(morceaux)


def vecteur(compte, idf):
    poids = {m: (1 + math.log(n)) * idf.get(m, 0) for m, n in compte.items()}
    norme = math.sqrt(sum(p * p for p in poids.values())) or 1
    return {m: p / norme for m, p in poids.items()}


def note_titre(titre):
    if RE_TITRE_FORT.search(regles.en_ascii(titre or "")):
        return 1
    return 0.5 if est_data(titre or "") else 0


def calculer(offres, profil, poids):
    comptes = [Counter(mots(f"{o['titre']} {o['description']}")) for o in offres]
    frequences = Counter(m for c in comptes for m in c)
    idf = {m: math.log((len(offres) + 1) / (n + 1)) for m, n in frequences.items()}
    reference = vecteur(Counter(mots(texte_profil(profil))), idf)
    similarites = [sum(p * reference.get(m, 0) for m, p in vecteur(c, idf).items()) for c in comptes]
    meilleure = max(similarites, default=0) or 1
    miennes = {c.lower() for c in profil["competences"]}
    resultats = []
    for o, similarite in zip(offres, similarites):
        demandees = json.loads(o["competences"] or "[]")
        trouvees = [c for c in demandees if c.lower() in miennes]
        parts = {
            "similarite": round(poids["similarite"] * similarite / meilleure),
            "competences": round(poids["competences"] * len(trouvees) / len(demandees)) if demandees else 0,
            "titre": round(poids["titre"] * note_titre(o["titre"])),
        }
        resultats.append({"id": o["id"], "score": sum(parts.values()),
                          "score_detail": json.dumps(parts, ensure_ascii=False)})
    return resultats


def recalculer():
    offres = base.textes_offres()
    profil = base.profil_actuel()
    if profil:
        resultats = calculer(offres, profil, POIDS | (regles.lire_config("tri.yaml").get("poids") or {}))
    else:
        resultats = [{"id": o["id"], "score": None, "score_detail": None} for o in offres]
    base.enregistrer_scores(resultats)
    return len(resultats) if profil else 0
