import os
import re
import threading

import keyring
from cryptography.fernet import Fernet, InvalidToken

from src import base

SERVICE = "stage-finder"
COMPTE = "cle-maitresse"
VARIABLE_MAITRESSE = "STAGE_FINDER_CLE_MAITRESSE"
CHAMPS = {
    "ADZUNA_APP_ID": ("Adzuna : identifiant (app_id)", "https://developer.adzuna.com"),
    "ADZUNA_APP_KEY": ("Adzuna : clé (app_key)", "https://developer.adzuna.com"),
    "JOOBLE_API_KEY": ("Jooble : clé", "https://jooble.org/api/about"),
    "FRANCE_TRAVAIL_CLIENT_ID": ("France Travail : identifiant client", "https://francetravail.io"),
    "FRANCE_TRAVAIL_CLIENT_SECRET": ("France Travail : clé secrète", "https://francetravail.io"),
    "CAREERJET_API_KEY": ("Careerjet : clé de l'API v4", "https://www.careerjet.fr/partners"),
    "CAREERJET_USER_IP": ("Careerjet : ton adresse IP publique (facultatif)", None),
    "SERPAPI_API_KEY": ("SerpApi (Google Jobs) : clé", "https://serpapi.com"),
}
RE_VALEUR = re.compile(r"[\x21-\x7e]{1,500}")
MEMOIRE = {}
VUES = set()
VERROU = threading.Lock()


def cle_maitresse():
    valeur = os.environ.get(VARIABLE_MAITRESSE)
    if valeur:
        return valeur
    if "cle" not in MEMOIRE:
        valeur = keyring.get_password(SERVICE, COMPTE)
        if not valeur:
            valeur = Fernet.generate_key().decode()
            keyring.set_password(SERVICE, COMPTE, valeur)
        MEMOIRE["cle"] = valeur
    return MEMOIRE["cle"]


def connexion():
    con = base.connexion()
    con.execute("create table if not exists cles (nom text primary key, chiffre text not null, fin text not null, "
                "modifie_le text not null)")
    return con


def enregistrer(nom, valeur):
    valeur = valeur.strip()
    if nom not in CHAMPS or not RE_VALEUR.fullmatch(valeur):
        return False
    chiffre = Fernet(cle_maitresse()).encrypt(valeur.encode()).decode()
    with connexion() as con:
        con.execute("insert into cles (nom, chiffre, fin, modifie_le) values (?, ?, ?, ?) on conflict (nom) do update "
                    "set chiffre = excluded.chiffre, fin = excluded.fin, modifie_le = excluded.modifie_le",
                    (nom, chiffre, valeur[-4:] if len(valeur) >= 12 else "", base.maintenant()))
    return True


def supprimer(nom):
    with connexion() as con:
        con.execute("delete from cles where nom = ?", (nom,))


def dechiffrer(chiffre):
    try:
        return Fernet(cle_maitresse()).decrypt(chiffre.encode()).decode()
    except (InvalidToken, ValueError):
        return None


def retenir(valeur):
    if valeur:
        with VERROU:
            VUES.add(valeur)
    return valeur


def vues():
    with VERROU:
        return sorted(VUES, key=len, reverse=True)


def valeur(nom):
    if os.environ.get(nom):
        return retenir(os.environ[nom])
    with connexion() as con:
        ligne = con.execute("select chiffre from cles where nom = ?", (nom,)).fetchone()
    return retenir(dechiffrer(ligne["chiffre"])) if ligne else None


def toutes():
    with connexion() as con:
        chiffres = {l["nom"]: l["chiffre"] for l in con.execute("select nom, chiffre from cles")}
    return {nom: retenir(os.environ.get(nom) or (dechiffrer(chiffres[nom]) if nom in chiffres else None))
            for nom in CHAMPS}


def etats():
    with connexion() as con:
        lignes = {l["nom"]: dict(l) for l in con.execute("select * from cles")}
    liste = []
    for nom, (libelle, lien) in CHAMPS.items():
        ligne = lignes.get(nom)
        etat = {"nom": nom, "libelle": libelle, "lien": lien, "serveur": bool(os.environ.get(nom)),
                "enregistree": bool(ligne), "lisible": True, "fin": "", "modifie_le": ""}
        if ligne:
            etat.update(fin=ligne["fin"], modifie_le=ligne["modifie_le"], lisible=dechiffrer(ligne["chiffre"]) is not None)
        liste.append(etat)
    return liste
