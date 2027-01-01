import json
import os
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DATA = RACINE / "data"

SCHEMA = """
create table if not exists vecteurs (
    offre_id_e5 text primary key,
    version text not null,
    vecteur blob not null
);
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
create table if not exists offres (
    id text primary key,
    source text not null,
    entreprise text,
    titre text not null,
    lieu text,
    pays text,
    zone text,
    url text,
    date_publication text,
    description text,
    contrat_brut text,
    type_contrat text,
    est_data integer,
    cle text,
    doublon integer not null default 0,
    premiere_vue text not null,
    derniere_vue text not null
);
create index if not exists offres_cle on offres (cle);
create index if not exists offres_vue on offres (derniere_vue);
create index if not exists offres_entreprise_vue on offres (source, entreprise, derniere_vue);
create table if not exists suivi (
    offre_id text primary key,
    statut text,
    date_candidature text,
    date_relance text,
    notes text not null default '',
    repechee integer not null default 0,
    enregistree integer not null default 0,
    modifie_le text not null
);
create table if not exists lancements (
    id integer primary key autoincrement,
    debut text not null,
    fin text,
    statut text not null,
    total integer default 0,
    nouvelles integer default 0,
    details text not null default '{}'
);
"""

PRIORITE = {"greenhouse": 0, "lever": 0, "ashby": 0, "smartrecruiters": 0, "workable": 0, "recruitee": 0,
            "teamtailor": 0, "breezy": 0, "workday": 0, "google_jobs": 1, "adzuna": 2, "jooble": 3}
COLONNES = ["id", "source", "entreprise", "titre", "lieu", "pays", "zone", "url", "date_publication",
            "description", "contrat_brut", "type_contrat", "est_data", "cle"]
MISE_A_JOUR = {"description": "coalesce(nullif(?, ''), description)", "est_data": "max(coalesce(est_data, 0), ?)"}
COLONNES_ANALYSE = {"exclusion": "text", "niveau": "text", "duree_min": "integer", "duree_max": "integer",
                    "jour_debut": "integer", "ouvert_m1": "integer", "souple": "integer", "empreinte": "text",
                    "date_debut": "text", "competences": "text", "esn": "integer"}
COLONNES_SCORE = {"score": "integer", "score_detail": "text"}
DUREES = [4, 5, 6]
STATUTS = ["suivie", "postulée", "masquée"]
RANG_SUIVI = {"postulée": 0, "suivie": 1, "masquée": 2}
MEME_GROUPE = ("o2.cle = offres.cle and (o2.type_contrat like 'stage%') = (offres.type_contrat like 'stage%')")
VUE_SOURCE = f"(select max(o2.derniere_vue) from offres o2 where {MEME_GROUPE} and o2.source = offres.source)"
SELECT_GROUPE = ("select offres.id, source, cle, type_contrat, derniere_vue, "
                 "length(coalesce(description, '')) as taille, "
                 "suivi.statut, suivi.repechee from offres left join suivi on suivi.offre_id = offres.id")
ANCIENS_STATUTS = {"à postuler": "suivie", "relancée": "postulée", "entretien": "postulée",
                   "refusée": "postulée", "acceptée": "postulée", "abandonnée": None}
ATS = [source for source, rang in PRIORITE.items() if rang == 0]
PEUT_ETRE_FERMEE = (
    f"(source in ({', '.join('?' * len(ATS))}) and {VUE_SOURCE} < ? and exists (select 1 from offres autre "
    "where autre.source = offres.source and autre.entreprise is offres.entreprise and autre.derniere_vue >= ?)) "
    "as peut_etre_fermee"
)


def valeurs_fermee():
    debut = debut_dernier_lancement() or ""
    return ATS + [debut, debut]


def chemin_base():
    return Path(os.environ.get("STAGE_FINDER_BASE", DOSSIER_DATA / "stage_finder.db"))


def connexion():
    chemin = chemin_base()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin, timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    existantes = {ligne[1] for ligne in con.execute("pragma table_info(offres)")}
    for nom, type_sql in (COLONNES_ANALYSE | COLONNES_SCORE).items():
        if nom not in existantes:
            con.execute(f"alter table offres add column {nom} {type_sql}")
    if "enregistree" not in {ligne[1] for ligne in con.execute("pragma table_info(suivi)")}:
        con.execute("alter table suivi add column enregistree integer not null default 0")
    migrer_statuts(con)
    if con.execute("pragma user_version").fetchone()[0] < 2:
        creer_index_texte(con)
    return con


def creer_index_texte(con):
    con.executescript("""
        begin immediate;
        create virtual table if not exists recherche using fts5(
            titre, entreprise, description, content='offres', tokenize='unicode61 remove_diacritics 2');
        insert into recherche(recherche) values('rebuild');
        create trigger if not exists recherche_ajout after insert on offres begin
            insert into recherche(rowid,titre,entreprise,description)
            values(new.rowid,new.titre,new.entreprise,new.description);
        end;
        create trigger if not exists recherche_retrait after delete on offres begin
            insert into recherche(recherche,rowid,titre,entreprise,description)
            values('delete',old.rowid,old.titre,old.entreprise,old.description);
            delete from vecteurs where offre_id_e5=old.id;
        end;
        create trigger if not exists recherche_changement after update of titre,entreprise,description on offres
        when old.titre is not new.titre or old.entreprise is not new.entreprise or old.description is not new.description
        begin
            insert into recherche(recherche,rowid,titre,entreprise,description)
            values('delete',old.rowid,old.titre,old.entreprise,old.description);
            insert into recherche(rowid,titre,entreprise,description)
            values(new.rowid,new.titre,new.entreprise,new.description);
            delete from vecteurs where offre_id_e5=old.id;
        end;
        pragma user_version=2;
        commit;
    """)


def migrer_statuts(con):
    connus = ", ".join("?" * len(STATUTS))
    if con.execute(f"select 1 from suivi where statut not in ({connus}) or (statut is null and enregistree = 1) "
                   "limit 1", STATUTS).fetchone():
        with con:
            for ancien, nouveau in ANCIENS_STATUTS.items():
                con.execute("update suivi set statut = ?, enregistree = 0 where statut = ?", (nouveau, ancien))
            con.execute(f"update suivi set statut = null where statut not in ({connus})", STATUTS)
            con.execute("update suivi set statut = 'suivie', enregistree = 0 where statut is null and enregistree = 1")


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


def enregistrer_offres(offres):
    instant = maintenant()
    nouvelles = 0
    with connexion() as con:
        for o in offres:
            valeurs = [o.get(c) for c in COLONNES]
            existe = con.execute("select 1 from offres where id = ?", (o["id"],)).fetchone()
            if existe:
                con.execute(f"update offres set {', '.join(f'{c} = ' + MISE_A_JOUR.get(c, '?') for c in COLONNES[1:])}, derniere_vue = ? "
                            "where id = ?", valeurs[1:] + [instant, o["id"]])
            else:
                deja_vue = con.execute(
                    "select min(premiere_vue) from offres where cle = ? and (type_contrat like 'stage%') = ? and "
                    "(derniere_vue >= datetime('now', 'localtime', '-30 days') or id in "
                    "(select offre_id from suivi where statut is not null))",
                    (o.get("cle"), (o.get("type_contrat") or "").startswith("stage"))).fetchone()[0]
                nouvelles += not deja_vue
                con.execute(f"insert into offres ({', '.join(COLONNES)}, premiere_vue, derniere_vue) "
                            f"values ({', '.join('?' * len(COLONNES))}, ?, ?)",
                            valeurs + [deja_vue or instant, instant])
                if deja_vue:
                    regrouper_offre(con, o["id"])
    return nouvelles


def regrouper(con, lignes):
    groupes = {}
    for l in lignes:
        groupes.setdefault(groupe(l), []).append(l)
    for membres in groupes.values():
        membres.sort(key=lambda l: l["taille"], reverse=True)
        membres.sort(key=lambda l: l["derniere_vue"][:10], reverse=True)
        membres.sort(key=lambda l: (RANG_SUIVI.get(l["statut"], 3 if l["repechee"] else 4),
                                    PRIORITE.get(l["source"], 9)))
        con.executemany("update offres set doublon = ? where id = ?",
                        [(int(rang > 0), m["id"]) for rang, m in enumerate(membres)])


def marquer_doublons():
    with connexion() as con:
        regrouper(con, con.execute(SELECT_GROUPE).fetchall())


def regrouper_offre(con, offre_id):
    regrouper(con, con.execute(SELECT_GROUPE + " where cle = (select cle from offres where id = ?)",
                               (offre_id,)).fetchall())


def textes_offres():
    with connexion() as con:
        return [dict(l) for l in con.execute(
            "select id, titre, entreprise, description, competences, empreinte from offres where type_contrat like 'stage%'")]


def enregistrer_analyses(analyses):
    noms = list(COLONNES_ANALYSE) + ["est_data"]
    with connexion() as con:
        con.executemany(f"update offres set {', '.join(f'{n} = ?' for n in noms)} where id = ?",
                        [[a[n] for n in noms] + [a["id"]] for a in analyses])


def enregistrer_scores(scores):
    with connexion() as con:
        con.executemany("update offres set score = ?, score_detail = ? where id = ?",
                        [(s["score"], s["score_detail"], s["id"]) for s in scores])


def debuter_lancement():
    with connexion() as con:
        return con.execute("insert into lancements (debut, statut) values (?, 'en cours')", (maintenant(),)).lastrowid


def terminer_lancement(identifiant, statut, total, nouvelles, details):
    with connexion() as con:
        con.execute("update lancements set fin = ?, statut = ?, total = ?, nouvelles = ?, details = ? where id = ?",
                    (maintenant(), statut, total, nouvelles, json.dumps(details, ensure_ascii=False), identifiant))


def lancements(limite=10):
    with connexion() as con:
        lignes = con.execute("select * from lancements order by id desc limit ?", (limite,)).fetchall()
    resultat = []
    for l in lignes:
        d = dict(l)
        d["details"] = json.loads(d["details"])
        resultat.append(d)
    return resultat


TRIS = {
    "recent": "coalesce(date_publication, substr(premiere_vue, 1, 10)) desc, premiere_vue desc",
    "nouveau": "premiere_vue desc",
    "entreprise": "lower(entreprise), lower(titre)",
    "titre": "lower(titre)",
}


def chercher_offres(texte="", zone="", stage=True, data=True, nouvelles=False, tri="recent",
                    page=1, par_page=50, jours=30, ecartees=False, statut="", duree=None, entreprise=""):
    conditions, valeurs = ["doublon = 0"], []
    if not ecartees and statut not in STATUTS:
        conditions.append("(exclusion is null or coalesce(suivi.repechee, 0) = 1)")
    if statut in STATUTS:
        conditions.append("suivi.statut = ?")
        valeurs.append(statut)
    else:
        conditions.append("coalesce(suivi.statut, '') not in ('postulée', 'masquée')")
    if entreprise:
        conditions.append("lower(trim(entreprise)) = lower(?)")
        valeurs.append(entreprise)
    if duree in DUREES:
        conditions.append("(duree_min is null or (duree_min <= ? and duree_max >= ?))")
        valeurs += [duree, duree]
    if stage:
        conditions.append("type_contrat like 'stage%'")
    if zone == "Île-de-France":
        conditions.append("zone = 'Île-de-France'")
    elif zone == "France":
        conditions.append("zone in ('Île-de-France', 'France')")
    if nouvelles:
        conditions.append("premiere_vue >= (select coalesce(max(debut), '') from lancements where statut != 'en cours')")
    from src import recherche
    profil = (profil_actuel() or {}) if texte.strip() or tri == "pertinence" else {}
    with connexion() as con:
        ordre = TRIS.get(tri, TRIS["recent"])
        if texte.strip() or tri == "pertinence" or (data and con.execute("select 1 from vecteurs limit 1").fetchone()):
            ordre = recherche.preparer(con, profil, texte, data, conditions, tri, ordre)
        elif data:
            conditions.append("est_data = 1")
        conditions.append(f"(derniere_vue >= ? or exists (select 1 from offres o2 where {MEME_GROUPE} "
                          "and o2.derniere_vue >= ?))")
        seuil = con.execute("select strftime('%Y-%m-%dT%H:%M:%S','now','localtime',?)", (f"-{jours} days",)).fetchone()[0]
        valeurs += [seuil, seuil]
        ou = " and ".join(conditions)
        jointure = "offres left join suivi on suivi.offre_id = offres.id"
        total = con.execute(f"select count(*) from {jointure} where {ou}", valeurs).fetchone()[0]
        lignes = con.execute(
            f"select id, cle, source, entreprise, titre, lieu, zone, url, date_publication, type_contrat, est_data, "
            f"premiere_vue, {', '.join(COLONNES_ANALYSE | COLONNES_SCORE)}, suivi.statut, suivi.repechee, "
            f"{PEUT_ETRE_FERMEE} from {jointure} where {ou} order by {ordre}, offres.id limit ? offset ?",
            valeurs_fermee() + valeurs + [par_page, (page - 1) * par_page]).fetchall()
    return total, [dict(l) for l in lignes]


def groupe(offre):
    return offre["cle"], (offre["type_contrat"] or "").startswith("stage")


def debut_dernier_lancement():
    with connexion() as con:
        ligne = con.execute("select max(debut) from lancements where statut != 'en cours'").fetchone()
    return ligne[0] if ligne else None


def lire_offre(identifiant):
    with connexion() as con:
        ligne = con.execute(f"select *, {PEUT_ETRE_FERMEE} from offres where id = ?",
                            valeurs_fermee() + [identifiant]).fetchone()
    return dict(ligne) if ligne else None


def lire_suivi(offre_id):
    with connexion() as con:
        ligne = con.execute("select * from suivi where offre_id = ?", (offre_id,)).fetchone()
    return dict(ligne) if ligne else None


def enregistrer_suivi(offre_id, statut, date_candidature, repechee):
    with connexion() as con:
        con.execute(
            "insert into suivi (offre_id, statut, date_candidature, repechee, modifie_le) values (?, ?, ?, ?, ?) "
            "on conflict (offre_id) do update set statut = excluded.statut, "
            "date_candidature = excluded.date_candidature, repechee = excluded.repechee, "
            "modifie_le = excluded.modifie_le",
            (offre_id, statut, date_candidature, int(repechee), maintenant()))
        regrouper_offre(con, offre_id)


def basculer_suivie(offre_id):
    with connexion() as con:
        con.execute(
            "insert into suivi (offre_id, statut, modifie_le) values (?, 'suivie', ?) on conflict (offre_id) "
            "do update set statut = case when statut is null then 'suivie' when statut = 'suivie' then null "
            "else statut end, modifie_le = excluded.modifie_le",
            (offre_id, maintenant()))
        regrouper_offre(con, offre_id)


def basculer_postulee(offre_id, jour):
    with connexion() as con:
        con.execute(
            "insert into suivi (offre_id, statut, date_candidature, modifie_le) values (?, 'postulée', ?, ?) "
            "on conflict (offre_id) do update set "
            "statut = case when statut = 'postulée' then null else 'postulée' end, "
            "date_candidature = case when statut = 'postulée' then null "
            "else coalesce(date_candidature, excluded.date_candidature) end, modifie_le = excluded.modifie_le",
            (offre_id, jour, maintenant()))
        regrouper_offre(con, offre_id)


def basculer_masquee(offre_id):
    with connexion() as con:
        con.execute(
            "insert into suivi (offre_id, statut, modifie_le) values (?, 'masquée', ?) on conflict (offre_id) "
            "do update set statut = case when statut = 'masquée' then null else 'masquée' end, "
            "date_candidature = null, modifie_le = excluded.modifie_le",
            (offre_id, maintenant()))
        regrouper_offre(con, offre_id)


def candidatures():
    with connexion() as con:
        return [dict(l) for l in con.execute(
            "select suivi.*, offres.titre, offres.entreprise, offres.url, offres.zone, offres.score "
            "from suivi join offres on offres.id = suivi.offre_id where suivi.statut in ('suivie', 'postulée') "
            "and offres.doublon = 0 "
            "order by suivi.modifie_le desc")]


def competences_demandees(jours=30):
    with connexion() as con:
        lignes = con.execute(
            "select competences from offres where doublon = 0 and type_contrat like 'stage%' and est_data = 1 "
            "and exclusion is null and competences is not null and derniere_vue >= datetime('now', 'localtime', ?)",
            (f"-{jours} days",)).fetchall()
    return len(lignes), Counter(c for l in lignes for c in json.loads(l[0]))


def statistiques():
    with connexion() as con:
        total = con.execute("select count(*) from offres where doublon = 0").fetchone()[0]
        stages = con.execute("select count(*) from offres where doublon = 0 and type_contrat like 'stage%'").fetchone()[0]
        stages_data = con.execute("select count(*) from offres where doublon = 0 and type_contrat like 'stage%' "
                                  "and est_data = 1").fetchone()[0]
    return {"total": total, "stages": stages, "stages_data": stages_data}


def valider_profil(identifiant, competences, criteres):
    with connexion() as con:
        con.execute(
            "update profils set statut = 'valide', modifie_le = ?, competences = ?, criteres = ? where id = ?",
            (maintenant(), json.dumps(competences, ensure_ascii=False),
             json.dumps(criteres, ensure_ascii=False), identifiant),
        )
