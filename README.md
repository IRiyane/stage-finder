# Stage Finder

Site local pour trouver un stage data / IA : tu déposes ton CV, tu valides ton profil, le site collecte et classe les offres.
Tout tourne sur ton PC. Rien n'est publié, aucune candidature n'est envoyée.

## Installer (une seule fois)

1. Installer Python 3.11 ou plus récent depuis python.org, en cochant **Add python.exe to PATH**.
2. Double-cliquer sur `installer.bat`.

## Lancer le site

Au choix :

- double-cliquer sur `lancer.bat` : le navigateur s'ouvre sur http://127.0.0.1:8000 ;
- dans VS Code : ouvrir le dossier, puis **F5** (configuration « Lancer le site ») ;
- dans un terminal : `.venv\Scripts\python -m uvicorn src.app:app --reload`.

Le site n'est visible que sur ton PC. Pour l'arrêter : Ctrl+C dans le terminal.

## Modifier le site

Le serveur est lancé avec `--reload` :

- tu modifies un fichier **Python** (`src/`) et tu enregistres : le serveur redémarre tout seul, tu rafraîchis la page ;
- tu modifies une page **HTML** (`web/templates/`) ou le **style** (`web/static/style.css`) : tu rafraîchis simplement la page (Ctrl+F5 si le style ne change pas).

| Ce que tu vois | Où le modifier |
|---|---|
| Menu, en-tête, structure commune | `web/templates/base.html` |
| Page d'accueil | `web/templates/accueil.html` + fonction `accueil` dans `src/app.py` |
| Page Mon CV | `web/templates/cv.html` + fonctions `page_cv` et `deposer_cv` |
| Page de validation du profil | `web/templates/validation.html` + fonctions `page_validation` et `valider` |
| Page Offres (liste, filtres, tri, clic sur une entreprise) | `web/templates/offres.html` + fonction `page_offres` ; requête SQL : `chercher_offres` dans `src/base.py` |
| Fiche d'une offre | `web/templates/offre.html` + fonction `page_offre` |
| Suivi d'une offre (suivie / postulée, date de candidature, repêchage) | formulaire « Mon suivi » dans `web/templates/offre.html` + fonction `suivre_offre` ; boutons Suivre / Postulée / Masquer : `web/templates/bouton_suivre.html` + fonctions `basculer_suivi`, `postuler` et `masquer` ; liste des statuts : `STATUTS` dans `src/base.py` |
| Bouton « Suivre » (liste et fiche) | `web/templates/bouton_suivre.html` + fonction `basculer_suivi` |
| Filtres Niveau (Bac+4 / Bac+4-5) et Durée (4, 5, 6 mois) | `web/templates/offres.html` + `page_offres` ; durées proposées : `DUREES` dans `src/base.py` |
| Page Candidatures (tableau de bord) | `web/templates/candidatures.html` + fonction `page_candidatures` |
| Page Compétences demandées | `web/templates/competences.html` + fonction `page_competences` ; comptage : `competences_demandees` dans `src/base.py` |
| Page Collecte | `web/templates/collecte.html` + fonctions `page_collecte`, `lancer_collecte` |
| Lecture de chaque source | `src/sources/ats.py` (ATS), `src/sources/agregateurs.py` (API à clé) |
| Détection stage / data-IA / zone | `src/nettoyage.py` (listes de mots et de villes en haut du fichier) |
| Offre data / IA reconnue par sa description | `data_par_description` dans `src/regles.py` (compétences `coeur_ia` et `coeur_data` de `config/tri.yaml`) ; métiers exclus : `RE_AUTRE_METIER` dans `src/nettoyage.py` |
| Offres écartées (fin d'études, M2) et avertissements (niveau, durée, début, zone) | `src/regles.py` (expressions en haut du fichier) ; tolérance sur la date de début : `config/tri.yaml` |
| Score sur 100 et compétences demandées / manquantes | `src/score.py` ; répartition des points : `config/tri.yaml` |
| Liste des ESN (étiquette « ESN ») | `config/esn.yaml` |
| Jours et heure de la collecte automatique | `planifier_collecte.ps1` (puis relancer `planifier_collecte.bat`) ; ce qui est lancé : `collecte_auto.bat` |
| Choix des offres par Claude (export, consignes) | `src/candidatures.py`, `config/candidatures.yaml`, `.claude/commands/trier.md` |
| Déroulement de la collecte | `src/collecte.py` |
| Clés d'API (saisie, chiffrement) | partie « Clés d'API » de `web/templates/collecte.html` + fonction `enregistrer_cles` ; liste des clés et chiffrement : `src/cles.py` |
| Couleurs (mode sombre), tailles, mise en page | `web/static/style.css` (variables de couleur en haut du fichier) |
| Lecture du CV (sections, dates, compétences) | `src/lecture_cv.py` |
| Liste des compétences reconnues | `config/referentiel_competences.yaml` |
| Base de données | `src/base.py` |

Pour ajouter une page : une fonction `@app.get("/ma-page")` dans `src/app.py`, un fichier `web/templates/ma-page.html` qui commence par `{% extends "base.html" %}`, et un lien dans le menu de `base.html`.

## Collecter les offres

Page **Collecte** du site, bouton **Lancer la collecte** : la barre de progression avance source par source.
Une collecte complète prend quelques minutes (Thales et Airbus sont les plus longs).
En ligne de commande : `.venv\Scripts\python -m src.collecte`.

À la fin de chaque collecte, toutes les offres de stage sont relues par `src/regles.py` (offres écartées, durée,
date de début, compétences demandées, ESN), puis le score de chacune est recalculé sur ton profil validé
(`src/score.py`). Le score est aussi recalculé quand tu valides ton profil.
Après une modification des règles ou des réglages, pour tout recalculer sans recollecter :
`.venv\Scripts\python -m src.regles`.

### Comment le score est calculé

Le score sur 100 additionne trois notes, détaillées au survol du score et sur la fiche de l'offre :

- **contenu IA / data (45)** : les compétences d'IA (machine learning, deep learning, NLP, LLM, PyTorch…) et de data
  (statistiques, Spark, ETL…) que l'offre cite. Une offre de physique ou de finance qui ne cite que Python a 0 ici ;
- **tes compétences (30)** : celles de ton profil validé que l'offre demande ;
- **titre (25)** : titre clairement IA / data (« Data Scientist », « Machine Learning »…), un peu, ou pas du tout.

Les listes de compétences qui comptent, les seuils et la répartition des points sont dans `config/tri.yaml`.
Une offre dont la source ne donne qu'un extrait est signalée « description courte » : elle cite peu de compétences,
donc son score est souvent plus bas que celui de l'offre complète.

Une offre d'ATS marquée « peut-être fermée » n'a pas été revue lors de la dernière collecte alors que d'autres offres
de la même entreprise l'ont été.

Sources utilisées, toutes légales (aucun scraping de LinkedIn, Indeed ni Welcome to the Jungle) :

- **les ATS des entreprises** (`config/entreprises.yaml`) : Greenhouse, Lever, Ashby, SmartRecruiters, Workable,
  Recruitee, Teamtailor, Breezy et Workday. Sans clé, toujours actifs.
- **les agrégateurs** : Adzuna, Jooble et Google Jobs (via SerpApi). Careerjet (API réservée aux États-Unis) et
  France Travail (accès devenu restreint) ont été retirés.
  Chacun s'active dès que sa clé est enregistrée dans la page **Collecte**, partie « Clés d'API » (lien pour créer
  chaque clé à côté du champ).

### Où sont tes clés

- Chaque clé est **chiffrée** (Fernet, bibliothèque `cryptography`) puis enregistrée dans la base (`data/`, table `cles`).
  Sans la clé maîtresse, ce n'est qu'une suite de caractères illisible.
- La **clé maîtresse** est créée au premier enregistrement et rangée dans le **Gestionnaire d'identification Windows**
  (Panneau de configuration → Gestionnaire d'identification → Informations d'identification Windows → `stage-finder`),
  protégée par ton compte Windows. Elle n'est ni dans le projet, ni dans OneDrive, ni dans Git.
- Une clé enregistrée n'est **jamais réaffichée** : la page montre seulement « enregistrée ••••1234 ».
- Si la clé maîtresse est supprimée, les clés deviennent « illisibles, à ressaisir ».
- Limite : un programme lancé avec ton compte Windows peut demander la clé maîtresse, comme le site le fait.
- Sur un serveur en ligne : définir la variable `STAGE_FINDER_CLE_MAITRESSE` dans les secrets de l'hébergeur (et,
  au choix, chaque clé d'API directement en variable d'environnement : la page affiche alors « fournie par le serveur »).
- L'ancien fichier `.env` n'est plus lu : ressaisis tes clés dans la page Collecte, puis supprime `.env`.

Réglages (`config/sources.yaml`) : les recherches envoyées aux agrégateurs, le nombre de pages, les sources à désactiver.

Quotas des clés gratuites, à surveiller :

- **SerpApi (Google Jobs)** : 250 recherches par mois ; une collecte en utilise 4 (`requetes_google_jobs`).
- **Jooble** : 500 requêtes **au total**, pour toute la vie de la clé ; une collecte en utilise 4 (`requetes_jooble`
  × `pages.jooble`), sans jamais réessayer après une erreur. Une clé Jooble est liée au pays où elle a été créée : une clé demandée sur fr.jooble.org
  s'utilise avec `jooble_domaine: fr.jooble.org` (une clé de jooble.org ne donne que les offres des États-Unis).

### Ajouter une entreprise

Dans `config/entreprises.yaml`, ajouter deux lignes avec l'URL de sa page carrière :

```yaml
  - nom: Exemple
    url: https://jobs.lever.co/exemple
```

L'ATS est reconnu tout seul si l'URL est sur greenhouse.io, lever.co, ashbyhq.com, smartrecruiters.com,
workable.com, recruitee.com, teamtailor.com, breezy.hr ou myworkdayjobs.com.

### Découvrir de nouvelles entreprises

Ajouter des noms dans `config/candidats.yaml`, puis `.venv\Scripts\python -m src.decouverte`.
Avec `--nouveaux`, seuls les noms qui ne sont pas encore dans `config/entreprises.yaml` sont testés (bien plus rapide,
et rien n'est effacé) : `.venv\Scripts\python -m src.decouverte --nouveaux`.
Le script teste chaque nom sur les ATS et garde ceux qui ont au moins une offre en France.

## Choisir les offres avec Claude Code

Le site trouve les offres ; Claude Code les lit toutes et en garde une vingtaine au maximum, avec la raison de chaque choix.
**Personne ne postule à ta place**, et aucun CV n'est écrit.

1. Une fois : double-cliquer sur `planifier_collecte.bat`. Windows lance alors `collecte_auto.bat` le lundi et le jeudi à 21 h
   (ou dès que possible si le PC était éteint). Au-delà de 50 minutes, la collecte est arrêtée et Claude reçoit les offres
   connues avant elle. Journal : `candidatures/collecte_auto.log`.
2. `/trier` dans Claude Code lit le dernier fichier de `candidatures/a_examiner/` (100 offres au plus, les suivantes attendent
   le passage d'après) et écrit son classement dans `candidatures/tri/`, offres écartées comprises.

Une offre examinée ne revient pas, même trouvée par une autre source ; republiée plus d'un mois après, elle revient. Les offres masquées ou postulées ne sont jamais données.
Ce que Claude lit (offres, compétences validées, critères) est envoyé à Anthropic ; ni ton CV ni tes coordonnées n'y sont.
Réglages : `config/candidatures.yaml`. Consignes données à Claude : `.claude/commands/trier.md`.

## Où sont tes données

Dans le dossier `data/` (jamais publié, exclu de Git) :

- `data/stage_finder.db` : la base SQLite (profils, puis offres) ;
- `data/cv/` : les CV déposés.

Le dossier `candidatures/` (offres données à Claude et ses choix) est lui aussi exclu de Git. OneDrive le copie si le projet y est.

Pour repartir de zéro : supprimer le dossier `data/`.

## Relecture automatique (Claude Code)

- `review.md` : toutes les règles que le code doit respecter.
- `CLAUDE.md` : consignes lues automatiquement par Claude Code, dont l'obligation de faire relire chaque modification.
- `.claude/agents/relecteur.md` : l'agent qui applique `review.md` et rend un rapport, sans rien modifier.
- `.claude/settings.json` : interdit aux outils de fichiers de Claude Code de lire ou modifier `.env` et `data/`.
- `/relecture` dans Claude Code : lancer la relecture à la main (`.claude/commands/relecture.md`).

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

Ou dans VS Code : onglet Tests (icône de fiole).

## Étapes

- [x] Phase 0 : installation, serveur, lecture du CV, validation du profil
- [x] Phase 1 : collecte des offres (ATS, agrégateurs), page Offres avec recherche, filtres et tri
- [x] Phase 1 bis : lecture des alertes e-mail, abandonnée (décision du 11 nov.)
- [x] Phase 2 : offres écartées et avertissements (bac+4, dates, durée), score sur ton profil, compétences manquantes,
  ESN, offres peut-être fermées
- [x] Phase 3 : suivi des candidatures, repêchage d'une offre écartée, tableau de bord (suivie / postulée),
  compétences les plus demandées comparées aux miennes
- [ ] Phase 4 : nouvelles sources, vérification des offres encore ouvertes
- [x] Phase 5 : CV adapté par offre, abandonnée (décision du 29 nov.)
