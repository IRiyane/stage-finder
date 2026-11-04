import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

import pdfplumber
import yaml

RACINE = Path(__file__).resolve().parent.parent
REFERENTIEL = RACINE / "config" / "referentiel_competences.yaml"

MOIS = {
    "janvier": 1, "janv": 1, "jan": 1, "january": 1,
    "fevrier": 2, "fevr": 2, "fev": 2, "feb": 2, "february": 2,
    "mars": 3, "mar": 3, "march": 3,
    "avril": 4, "avr": 4, "apr": 4, "april": 4,
    "mai": 5, "may": 5,
    "juin": 6, "jun": 6, "june": 6,
    "juillet": 7, "juil": 7, "jul": 7, "july": 7,
    "aout": 8, "aug": 8, "august": 8,
    "septembre": 9, "sept": 9, "sep": 9, "september": 9,
    "octobre": 10, "oct": 10, "october": 10,
    "novembre": 11, "nov": 11, "november": 11,
    "decembre": 12, "dec": 12, "december": 12,
}
RE_MOIS = "|".join(sorted(MOIS, key=len, reverse=True))
RE_DATE = rf"(?:(?:{RE_MOIS})\.?\s+)?(?:19|20)\d{{2}}"
RE_EN_COURS = r"present|aujourd'hui|maintenant|en cours|now|current"
RE_PLAGE = rf"({RE_DATE})(?:\s*(?:-|–|—|à|a|to)\s*({RE_DATE}|{RE_EN_COURS}))?"

SECTIONS = [
    ("competences", ["competence", "skills", "savoir-faire"]),
    ("formation", ["formation", "education", "etudes", "diplome", "parcours academique"]),
    ("projets", ["projet", "projects", "realisations"]),
    ("experience", ["experience", "emploi", "stages", "work"]),
    ("langues", ["langue", "languages"]),
    ("interets", ["interet", "loisir", "hobbies", "interests"]),
]
DEPARTEMENTS_IDF = {"75", "77", "78", "91", "92", "93", "94", "95"}
PUCES = "•●▪◦‣-–*"


def normaliser(texte):
    texte = unicodedata.normalize("NFKD", texte.replace("’", "'"))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texte.lower()).strip()


def lire_lignes(chemin, ecart=12):
    lignes = []
    with pdfplumber.open(chemin) as pdf:
        for num, page in enumerate(pdf.pages):
            rangees = {}
            for mot in page.extract_words(extra_attrs=["fontname", "size"]):
                cle = next((t for t in rangees if abs(t - mot["top"]) < 3), mot["top"])
                rangees.setdefault(cle, []).append(mot)
            for top in sorted(rangees):
                mots = sorted(rangees[top], key=lambda m: m["x0"])
                segments = [[mots[0]]]
                for precedent, mot in zip(mots, mots[1:]):
                    if mot["x0"] - precedent["x1"] > ecart:
                        segments.append([])
                    segments[-1].append(mot)
                lignes.append({
                    "page": num,
                    "x0": round(mots[0]["x0"], 1),
                    "segments": [" ".join(m["text"] for m in s) for s in segments],
                    "gras": all("bold" in m["fontname"].lower() for m in mots),
                    "taille": round(max(m["size"] for m in mots), 1),
                })
    for ligne in lignes:
        ligne["texte"] = " ".join(ligne["segments"])
    return lignes


def type_section(ligne):
    texte = ligne["texte"]
    lettres = [c for c in texte if c.isalpha()]
    if not lettres or len(texte) > 60 or not all(c.isupper() for c in lettres):
        return None
    norm = normaliser(texte)
    for nom, mots in SECTIONS:
        if any(m in norm for m in mots):
            return nom
    return "autre"


def lire_date(texte):
    norm = normaliser(texte).replace(".", "")
    if re.fullmatch(RE_EN_COURS, norm):
        return "en cours"
    annee = re.search(r"(19|20)\d{2}", norm)
    if not annee:
        return None
    mois = re.match(rf"({RE_MOIS})\s", norm)
    return f"{annee.group()}-{MOIS[mois.group(1)]:02d}" if mois else annee.group()


def lire_plage(texte):
    norm = normaliser(texte).replace(".", "")
    trouve = re.fullmatch(RE_PLAGE, norm)
    if not trouve:
        return None
    debut = lire_date(trouve.group(1))
    fin = lire_date(trouve.group(2)) if trouve.group(2) else debut
    return {"texte": texte, "debut": debut, "fin": fin}


def couper_items(texte):
    items, courant, profondeur = [], "", 0
    for c in texte:
        profondeur += (c == "(") - (c == ")")
        if c in ",;" and profondeur == 0:
            items.append(courant)
            courant = ""
        else:
            courant += c
    items.append(courant)
    resultat = []
    for item in items:
        item = item.strip().rstrip(".").strip()
        if not item:
            continue
        precision = re.search(r"\(([^)]*)\)\s*$", item)
        resultat.append({
            "texte": item,
            "nom": item[: precision.start()].strip() if precision else item,
            "precision": precision.group(1).strip() if precision else None,
        })
    return resultat


def decouper(lignes):
    entete, sections, courante = [], [], None
    for ligne in lignes:
        nom = type_section(ligne)
        if nom:
            courante = {"type": nom, "titre": ligne["texte"], "lignes": []}
            sections.append(courante)
        elif courante:
            courante["lignes"].append(ligne)
        else:
            entete.append(ligne)
    return entete, sections


def regrouper_puces(lignes):
    blocs = []
    marge = min((l["x0"] for l in lignes), default=0)
    for ligne in lignes:
        texte = ligne["texte"]
        puce = texte[:1] in PUCES and texte[1:2] == " "
        if puce:
            blocs.append({"type": "puce", "texte": texte[2:].strip(), "lignes": [ligne]})
        elif blocs and blocs[-1]["type"] == "puce" and ligne["x0"] > marge + 4:
            blocs[-1]["texte"] += " " + texte
            blocs[-1]["lignes"].append(ligne)
        else:
            blocs.append({"type": "ligne", "texte": texte, "lignes": [ligne]})
    return blocs


def lire_entrees(lignes):
    entrees = []
    for bloc in regrouper_puces(lignes):
        if bloc["type"] == "puce":
            if not entrees:
                entrees.append({"titre": "", "sous_titre": None, "lieu": None, "dates": None, "puces": []})
            entrees[-1]["puces"].append(bloc["texte"])
            continue
        ligne = bloc["lignes"][0]
        gauche = ligne["segments"][0]
        droite = ligne["segments"][1:]
        nouvelle = not entrees or entrees[-1]["puces"] or ligne["gras"]
        if nouvelle:
            entrees.append({"titre": gauche, "sous_titre": None, "lieu": None, "dates": None, "puces": []})
        elif entrees[-1]["sous_titre"] is None:
            entrees[-1]["sous_titre"] = gauche
        else:
            entrees[-1]["sous_titre"] += " " + gauche
        if not droite and not nouvelle:
            continue
        for segment in droite:
            plage = lire_plage(segment)
            if plage and not entrees[-1]["dates"]:
                entrees[-1]["dates"] = plage
            elif not entrees[-1]["lieu"]:
                entrees[-1]["lieu"] = segment
    for entree in entrees:
        if not entree["dates"]:
            fin_titre = re.search(rf"\s({RE_PLAGE})$", normaliser(entree["titre"]).replace(".", ""))
            if fin_titre:
                entree["dates"] = lire_plage(fin_titre.group(1))
    return entrees


def lire_section_competences(lignes):
    resultat = {"competences": [], "langues": [], "interets": [], "soft_skills": []}
    for bloc in regrouper_puces(lignes):
        if ":" in bloc["texte"]:
            etiquette, contenu = bloc["texte"].split(":", 1)
        else:
            etiquette, contenu = "", bloc["texte"]
        norm = normaliser(etiquette)
        items = couper_items(contenu)
        if "langue" in norm or "language" in norm:
            resultat["langues"] += [{"langue": i["nom"], "niveau": i["precision"]} for i in items]
        elif "interet" in norm or "loisir" in norm or "hobb" in norm:
            resultat["interets"] += [i["texte"] for i in items]
        elif "soft" in norm or "qualite" in norm or "savoir-etre" in norm:
            resultat["soft_skills"] += [i["texte"] for i in items]
        else:
            for item in items:
                item["categorie"] = etiquette.strip() or None
            resultat["competences"] += items
    return resultat


def lire_entete(lignes):
    resultat = {"nom": None, "titre": None, "accroche": None, "email": None, "telephone": None,
                "linkedin": None, "github": None, "ville": None, "zone": None, "nationalite": None}
    if not lignes:
        return resultat
    plus_grande = max(lignes, key=lambda l: l["taille"])
    resultat["nom"] = plus_grande["texte"]
    for ligne in lignes:
        if ligne is plus_grande:
            continue
        texte = ligne["texte"]
        email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", texte)
        telephone = re.search(r"\+?\d[\d .]{7,}\d", texte)
        linkedin = re.search(r"linkedin\.com/in/[\w-]+", texte, re.I)
        github = re.search(r"github\.com/[\w-]+", texte, re.I)
        contact = email or telephone or linkedin or github or "|" in texte
        if contact:
            resultat["email"] = resultat["email"] or (email and email.group())
            resultat["telephone"] = resultat["telephone"] or (telephone and telephone.group().strip())
            resultat["linkedin"] = resultat["linkedin"] or (linkedin and linkedin.group())
            resultat["github"] = resultat["github"] or (github and github.group())
            for morceau in [m.strip() for m in texte.split("|")]:
                if normaliser(morceau).startswith("nationalite"):
                    resultat["nationalite"] = morceau.split(" ", 1)[1] if " " in morceau else None
                elif not re.search(r"@|\d{6,}|\.com|\+\d|\d{2} \d{2} \d{2}", morceau) and not resultat["ville"]:
                    resultat["ville"] = morceau
        elif len(texte.split()) >= 8 and not ligne["gras"]:
            resultat["accroche"] = texte if not resultat["accroche"] else resultat["accroche"] + " " + texte
        elif not resultat["titre"]:
            resultat["titre"] = texte
    if resultat["ville"]:
        departement = re.search(r"\((\d{2,3})\)|\b(\d{2})\d{3}\b", resultat["ville"])
        if departement:
            numero = departement.group(1) or departement.group(2)
            resultat["zone"] = "Île-de-France" if numero in DEPARTEMENTS_IDF else "France"
        elif "paris" in normaliser(resultat["ville"]):
            resultat["zone"] = "Île-de-France"
    return resultat


def lire_criteres(accroche):
    criteres = {"type_contrat": None, "duree_min_mois": None, "duree_max_mois": None, "debut": None}
    if not accroche:
        return criteres
    norm = normaliser(accroche)
    for contrat in ["alternance", "stage", "cdi", "cdd"]:
        if re.search(rf"\b{contrat}\b", norm):
            criteres["type_contrat"] = contrat
            break
    duree = re.search(r"(\d{1,2})\s*(?:a|-|–|ou)\s*(\d{1,2})\s*mois", norm) or re.search(r"(\d{1,2})\s*mois", norm)
    if duree:
        criteres["duree_min_mois"] = int(duree.group(1))
        criteres["duree_max_mois"] = int(duree.group(duree.lastindex))
    debut = re.search(
        rf"(?:a partir d(?:u|e|')|des|debut|starting|from)\s*(?:le\s+)?(\d{{1,2}})?\s*(?:er\s+)?({RE_MOIS})\.?\s+((?:19|20)\d{{2}})",
        norm,
    )
    if debut:
        jour = int(debut.group(1)) if debut.group(1) else 1
        criteres["debut"] = f"{debut.group(3)}-{MOIS[debut.group(2)]:02d}-{jour:02d}"
    return criteres


def deduire_niveau(formation, debut_stage):
    reference = date.fromisoformat(debut_stage) if debut_stage else date.today()
    annee_scolaire = reference.year - (1 if reference.month < 9 else 0)
    for entree in formation:
        texte = normaliser(" ".join(filter(None, [entree["titre"], entree["sous_titre"]])))
        dates = entree["dates"]
        if not dates or not dates["debut"] or not dates["fin"] or dates["fin"] == "en cours":
            continue
        debut, fin = int(dates["debut"][:4]), int(dates["fin"][:4])
        annee = annee_scolaire - debut + 1
        if annee < 1 or annee > fin - debut:
            continue
        if "ingenieur" in texte and fin - debut == 5:
            return {"niveau": f"bac+{annee}", "annee": annee, "deduit_de": entree["titre"]}
        if "master" in texte and fin - debut == 2:
            return {"niveau": f"bac+{3 + annee}", "annee": annee, "deduit_de": entree["titre"]}
        if ("licence" in texte or "bachelor" in texte) and fin - debut == 3:
            return {"niveau": f"bac+{annee}", "annee": annee, "deduit_de": entree["titre"]}
    return {"niveau": None, "annee": None, "deduit_de": None}


def charger_referentiel(chemin=REFERENTIEL):
    referentiel = []
    for categorie, competences in yaml.safe_load(Path(chemin).read_text(encoding="utf-8")).items():
        for nom, synonymes in competences.items():
            for synonyme in synonymes:
                exact = synonyme.startswith("=") or (synonyme.isalnum() and len(synonyme) <= 2)
                referentiel.append({"nom": nom, "categorie": categorie,
                                    "synonyme": normaliser(synonyme.lstrip("=")), "exact": exact})
    return referentiel


def chercher(synonyme, texte):
    return re.search(rf"(?<![a-z0-9+#]){re.escape(synonyme)}(?![a-z0-9+#])", texte)


def extrait(texte, debut, fin, marge=50):
    return texte[max(0, debut - marge): fin + marge].strip()


def detecter_competences(cv, referentiel):
    trouvees = {}

    def ajouter(nom, categorie, source, preuve, declaree):
        competence = trouvees.setdefault(nom.lower(), {"nom": nom, "categorie": categorie, "declaree": False,
                                                       "dans_referentiel": False, "sources": []})
        competence["declaree"] = competence["declaree"] or declaree
        if {"section": source, "preuve": preuve} not in competence["sources"]:
            competence["sources"].append({"section": source, "preuve": preuve})
        return competence

    def exact(norm):
        return next((r for r in referentiel if r["synonyme"] == norm), None)

    for item in cv["competences_declarees"]:
        norm = normaliser(item["nom"])
        morceaux = [m.strip() for m in re.split(r"\s+(?:et|and|/|&)\s+", norm)]
        suffixe = " ".join(morceaux[-1].split()[1:])
        morceaux = [m if exact(m) or not suffixe or m == morceaux[-1] else f"{m} {suffixe}" for m in morceaux]
        if exact(norm):
            correspondances = [exact(norm)]
        elif len(morceaux) > 1 and all(exact(m) for m in morceaux):
            correspondances = [exact(m) for m in morceaux]
        else:
            correspondances = []
        for r in correspondances:
            competence = ajouter(r["nom"], r["categorie"], "compétences", item["texte"], True)
            competence["dans_referentiel"] = True
        if not correspondances:
            ajouter(item["nom"], item["categorie"], "compétences", item["texte"], True)
        for r in referentiel:
            if not r["exact"] and r not in correspondances and chercher(r["synonyme"], normaliser(item["texte"])):
                competence = ajouter(r["nom"], r["categorie"], "compétences", item["texte"], True)
                competence["dans_referentiel"] = True

    for section in ["formation", "projets", "experience"]:
        for entree in cv[section]:
            for texte in [entree["titre"], entree["sous_titre"] or ""] + entree["puces"]:
                norm = normaliser(texte)
                for r in referentiel:
                    if r["exact"]:
                        continue
                    trouve = chercher(r["synonyme"], norm)
                    if trouve:
                        competence = ajouter(r["nom"], r["categorie"], f"{section} : {entree['titre']}",
                                             extrait(norm, trouve.start(), trouve.end()), False)
                        competence["dans_referentiel"] = True

    for competence in trouvees.values():
        competence["cochee"] = competence["declaree"]
    return sorted(trouvees.values(), key=lambda c: (not c["declaree"], c["categorie"] or "", c["nom"].lower()))


def lire_cv(chemin, referentiel=None):
    lignes = lire_lignes(chemin)
    entete, sections = decouper(lignes)
    cv = lire_entete(entete)
    cv.update({"formation": [], "projets": [], "experience": [], "competences_declarees": [],
               "langues": [], "interets": [], "soft_skills": [], "sections_inconnues": []})
    for section in sections:
        if section["type"] in ("formation", "projets", "experience"):
            cv[section["type"]] += lire_entrees(section["lignes"])
        elif section["type"] in ("competences", "langues", "interets"):
            contenu = lire_section_competences(section["lignes"])
            if section["type"] == "langues" and not contenu["langues"]:
                contenu["langues"] = [{"langue": i["nom"], "niveau": i["precision"]}
                                      for i in contenu.pop("competences")]
            if section["type"] == "interets" and not contenu["interets"]:
                contenu["interets"] = [i["texte"] for i in contenu.pop("competences")]
            cv["competences_declarees"] += contenu.get("competences", [])
            cv["langues"] += contenu["langues"]
            cv["interets"] += contenu["interets"]
            cv["soft_skills"] += contenu["soft_skills"]
        else:
            cv["sections_inconnues"].append({"titre": section["titre"],
                                              "texte": "\n".join(l["texte"] for l in section["lignes"])})
    cv["criteres"] = lire_criteres(cv["accroche"])
    cv["criteres"].update(deduire_niveau(cv["formation"], cv["criteres"]["debut"]))
    cv["criteres"]["zone_preferee"] = cv["zone"]
    cv["competences"] = detecter_competences(cv, referentiel or charger_referentiel())
    cv["a_verifier"] = [
        message for condition, message in [
            (not cv["accroche"], "Accroche introuvable : dates et durée à saisir."),
            (not cv["criteres"]["debut"], "Date de début du stage non trouvée."),
            (not cv["criteres"]["duree_max_mois"], "Durée du stage non trouvée."),
            (not cv["criteres"]["niveau"], "Niveau d'études non déduit : à préciser."),
            (bool(cv["criteres"]["niveau"]), "Niveau d'études déduit des dates de formation : à confirmer."),
            (not cv["competences_declarees"], "Section compétences introuvable."),
            (bool(cv["sections_inconnues"]), "Certaines sections n'ont pas été reconnues."),
        ] if condition
    ]
    return cv


if __name__ == "__main__":
    print(json.dumps(lire_cv(sys.argv[1]), ensure_ascii=False, indent=2))
