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
| Page Offres | `web/templates/offres.html` + fonction `page_offres` |
| Couleurs, tailles, mise en page | `web/static/style.css` (variables en haut du fichier) |
| Lecture du CV (sections, dates, compétences) | `src/lecture_cv.py` |
| Liste des compétences reconnues | `config/referentiel_competences.yaml` |
| Base de données | `src/base.py` |

Pour ajouter une page : une fonction `@app.get("/ma-page")` dans `src/app.py`, un fichier `web/templates/ma-page.html` qui commence par `{% extends "base.html" %}`, et un lien dans le menu de `base.html`.

## Où sont tes données

Dans le dossier `data/` (jamais publié, exclu de Git) :

- `data/stage_finder.db` : la base SQLite (profils, puis offres) ;
- `data/cv/` : les CV déposés.

Pour repartir de zéro : supprimer le dossier `data/`.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

Ou dans VS Code : onglet Tests (icône de fiole).

## Étapes

- [x] Phase 0 : installation, serveur, lecture du CV, validation du profil
- [ ] Phase 1 : collecte des offres (ATS, API, alertes e-mail)
- [ ] Phase 2 : nettoyage, filtre, score, page Offres avec tri et filtres
- [ ] Phase 3 : suivi des candidatures, offres écartées, tableau de bord
- [ ] Phase 4 : nouvelles sources, vérification des offres encore ouvertes
- [ ] Phase 5 : CV adapté par offre, sans rien inventer
