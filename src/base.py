import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DATA = RACINE / "data"

SCHEMA = """
create table if not exists profils (
    id integer primary key autoincrement,
    cree_le text not null,
    modifie_le text not null,
    statut text not null,
    fichier_cv text,
    cv text not null,
    competences text not null default '[]',
    criteres text not null default '{}'
);
"""


def chemin_base():
    return Path(os.environ.get("STAGE_FINDER_BASE", DOSSIER_DATA / "stage_finder.db"))


def connexion():
    chemin = chemin_base()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def maintenant():
    return datetime.now().isoformat(timespec="seconds")


def en_dict(ligne):
    if ligne is None:
        return None
    profil = dict(ligne)
    for cle in ("cv", "competences", "criteres"):
        profil[cle] = json.loads(profil[cle])
    return profil


def creer_profil(cv, fichier_cv=None):
    with connexion() as con:
        curseur = con.execute(
            "insert into profils (cree_le, modifie_le, statut, fichier_cv, cv, competences, criteres) "
            "values (?, ?, 'brouillon', ?, ?, ?, ?)",
            (maintenant(), maintenant(), fichier_cv, json.dumps(cv, ensure_ascii=False),
             json.dumps([c["nom"] for c in cv["competences"] if c["cochee"]], ensure_ascii=False),
             json.dumps(cv["criteres"], ensure_ascii=False)),
        )
        return curseur.lastrowid


def lire_profil(identifiant):
    with connexion() as con:
        return en_dict(con.execute("select * from profils where id = ?", (identifiant,)).fetchone())


def profil_actuel():
    with connexion() as con:
        return en_dict(con.execute(
            "select * from profils where statut = 'valide' order by modifie_le desc, id desc limit 1"
        ).fetchone())


def valider_profil(identifiant, competences, criteres):
    with connexion() as con:
        con.execute(
            "update profils set statut = 'valide', modifie_le = ?, competences = ?, criteres = ? where id = ?",
            (maintenant(), json.dumps(competences, ensure_ascii=False),
             json.dumps(criteres, ensure_ascii=False), identifiant),
        )
