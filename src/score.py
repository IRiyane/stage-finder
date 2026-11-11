import json
import re

from src import base, regles
from src.nettoyage import est_data

POIDS = {"domaine": 45, "competences": 30, "titre": 25}
RE_TITRE_FORT = re.compile(
    r"machine learning|\bml\b|deep learning|\bia\b|(?<!j')\bai\b|intelligence artificielle|artificial intelligence"
    r"|\bllms?\b|\bnlp\b|computer vision|vision par ordinateur|mlops|genai|generative|datascien"
    r"|\bdata[ -](scientist|science|engineer|engineering|analyst|analytics)\b"
    r"|\b(ingenieure?|analyste|scientifique|architecte) (de |des |en )?(data|donnees)\b"
    r"|science des donnees|apprentissage (automatique|profond|par renforcement)|traitement (automatique )?du langage"
)


def reglages():
    config = regles.lire_config("tri.yaml")
    return {"poids": POIDS | (config.get("poids") or {}),
            "plein": config.get("domaine_plein") or 4,
            "minimum": config.get("competences_min") or 5,
            "courte": config.get("description_courte") or 600,
            "ia": {c.lower() for c in config.get("coeur_ia") or []},
            "data": {c.lower() for c in config.get("coeur_data") or []}}


def note_titre(titre):
    if RE_TITRE_FORT.search(regles.en_ascii(titre or "")):
        return 1
    return 0.5 if est_data(titre or "") else 0


def calculer(offres, profil, r):
    miennes = {c.lower() for c in profil["competences"]}
    resultats = []
    for o in offres:
        demandees = [c.lower() for c in json.loads(o["competences"] or "[]")]
        courte = len(o["description"] or "") < r["courte"]
        plein, minimum = r["plein"], r["minimum"]
        points = sum(c in r["ia"] for c in demandees) + 0.5 * sum(c in r["data"] for c in demandees)
        trouvees = sum(c in miennes for c in demandees)
        utilisees = min(1, trouvees / minimum)
        couvertes = trouvees / max(len(demandees), minimum)
        parts = {
            "domaine": round(r["poids"]["domaine"] * min(1, points / plein)),
            "competences": round(r["poids"]["competences"] * (utilisees + couvertes) / 2),
            "titre": round(r["poids"]["titre"] * note_titre(o["titre"])),
        }
        resultats.append({"id": o["id"], "score": sum(parts.values()),
                          "score_detail": json.dumps(parts | {"courte": int(courte)}, ensure_ascii=False)})
    return resultats


def recalculer():
    offres = base.textes_offres()
    profil = base.profil_actuel()
    if profil:
        resultats = calculer(offres, profil, reglages())
    else:
        resultats = [{"id": o["id"], "score": None, "score_detail": None} for o in offres]
    base.enregistrer_scores(resultats)
    return len(resultats) if profil else 0
