# Stage Finder

Site web local pour chercher un stage data / IA en France : vous déposez votre CV, vous validez votre profil, le site
collecte les offres et les classe selon ce profil.

- Collecte via les API de 9 logiciels de recrutement (ATS) et 3 agrégateurs, sans scraping de LinkedIn, Indeed ni
  Welcome to the Jungle.
- Lecture du CV en PDF et recherche hybride (texte SQLite FTS5 + embeddings multilingual-E5-small) exécutées sur votre PC.
- Suivi des candidatures. Le site n'envoie jamais de candidature.
- Aucun appel à un LLM dans le site.

Technologies : Python, FastAPI, Jinja, SQLite, ONNX Runtime, pytest.

## Installation

Il faut Windows et Python 3.11 ou plus récent ([python.org](https://www.python.org/downloads/), en cochant
**Add python.exe to PATH**).

```powershell
git clone https://github.com/IRiyane/stage-finder.git
```

Puis, dans le dossier `stage-finder`, double-cliquer sur `installer.bat`.

L'installation télécharge les deux fichiers de
[multilingual-E5-small quantifié](https://huggingface.co/Xenova/multilingual-e5-small) dans `.venv/e5` (environ 135 Mo)
et vérifie leur empreinte. Pour relancer ce seul téléchargement : `.venv\Scripts\python -m src.modele`.
La recherche par texte fonctionne aussi sans le modèle.

Trois dépendances servent à E5 : `onnxruntime` exécute le modèle, `tokenizers` découpe le texte et `numpy` compare les
vecteurs.

## Lancer le site

Au choix :

- double-cliquer sur `lancer.bat` : le navigateur s'ouvre sur http://127.0.0.1:8000 ;
- dans VS Code : ouvrir le dossier, puis **F5** (configuration « Lancer le site ») ;
- dans un terminal : `.venv\Scripts\python -m uvicorn src.app:app --reload --host 127.0.0.1 --port 8000`.

Le site n'est visible que sur votre PC. Il n'a pas de connexion par mot de passe : ne l'exposez pas sur un réseau.
Pour l'arrêter : Ctrl+C dans le terminal.

## Premiers pas

1. **Mon CV** : déposer le CV en PDF, puis vérifier et valider le profil. Les CV sur deux colonnes sont mal lus.
2. **Collecte** : lancer la collecte (quelques minutes).
3. **Offres** : filtrer, ouvrir une fiche, suivre ou masquer des offres.

Les dates de disponibilité et l'objectif de recherche par défaut sont ceux de l'auteur : adaptez les rubriques
`disponibilite` et `classement` de `config/tri.yaml`.

## Extension de préremplissage

Dans Opera (`opera://extensions`) ou Chrome (`chrome://extensions`), activez le mode développeur, choisissez
« Charger l’extension non empaquetée » et sélectionnez le dossier [extension](extension). Ouvrez ensuite
[Mon CV](http://127.0.0.1:8000/cv), cliquez sur l’icône de l’extension puis « Importer mon profil ».
L'envoi d'un formulaire reste manuel. Voir le [guide](docs/extension.md).

## Collecter les offres

Page **Collecte**, bouton **Lancer la collecte**, ou en ligne de commande : `.venv\Scripts\python -m src.collecte`.

Sources :

- **ATS des entreprises** (`config/entreprises.yaml`) : Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee,
  Teamtailor, Breezy et Workday. Sans clé, toujours actifs.
- **Agrégateurs** : Adzuna, Jooble et Google Jobs (via SerpApi). Chacun s'active dès que sa clé est enregistrée dans la
  page **Collecte**, partie « Clés d'API » (lien pour créer la clé à côté du champ).

Réglages (`config/sources.yaml`) : recherches envoyées aux agrégateurs, nombre de pages, sources à désactiver.

Quotas des clés gratuites :

- **SerpApi (Google Jobs)** : 250 recherches par mois ; une collecte en utilise 4 (`requetes_google_jobs`).
- **Jooble** : 500 requêtes **au total** pour la vie de la clé ; une collecte en utilise 4 (`requetes_jooble` ×
  `pages.jooble`), sans nouvel essai après une erreur. Une clé est liée au pays où elle a été créée : une clé demandée
  sur fr.jooble.org s'utilise avec `jooble_domaine: fr.jooble.org`.

### Ajouter une entreprise

Dans `config/entreprises.yaml`, ajouter deux lignes avec l'URL de sa page carrière :

```yaml
  - nom: Exemple
    url: https://jobs.lever.co/exemple
```

L'ATS est reconnu tout seul si l'URL est sur greenhouse.io, lever.co, ashbyhq.com, smartrecruiters.com, workable.com,
recruitee.com, teamtailor.com, breezy.hr ou myworkdayjobs.com.

### Découvrir de nouvelles entreprises

Ajouter des noms dans `config/candidats.yaml`, puis `.venv\Scripts\python -m src.decouverte --nouveaux` : seuls les
noms absents de `config/entreprises.yaml` sont testés, et ceux qui ont au moins une offre en France sont gardés.
Sans `--nouveaux`, toute la liste est retestée.

## Classement des offres

La page Offres réunit les résultats texte et les proches voisins E5. Le classement par pertinence tient compte des
disponibilités, du niveau, des mots-clés, du domaine, des compétences validées et des titres de projets. Sa qualité
n'a pas été mesurée. Les offres incomplètes restent sous « À vérifier », les incompatibilités de calendrier passent en
bas, et les stages de fin d'études ou réservés aux M2 sont masqués avec le filtre Bac+4.

Les vecteurs des offres se calculent en arrière-plan au démarrage puis après la collecte. La première fois peut durer
plusieurs minutes.

Sur écran large, le titre ouvre un aperçu à droite : J et K changent d'offre, S bascule le suivi, O ouvre la source et
Entrée ouvre la fiche.

### Score sur 100

Le score de mots-clés, une des parties du classement, additionne trois notes :

- **contenu IA / data (45)** : les compétences d'IA et de data que l'offre cite ;
- **compétences du profil (30)** : celles du profil validé que l'offre demande ;
- **titre (25)** : titre clairement IA / data, un peu, ou pas du tout.

Listes, seuils et poids sont dans `config/tri.yaml`. Une offre dont la source ne donne qu'un extrait est signalée
« description courte » : son score est souvent plus bas. Après une modification des règles ou des réglages :
`.venv\Scripts\python -m src.regles`.

Une offre d'ATS marquée « peut-être fermée » n'a pas été revue à la dernière collecte alors que d'autres offres de la
même entreprise l'ont été.

## Données et clés

- `data/` contient la base SQLite et les CV déposés ; il est exclu de Git.
  Si le projet est dans un dossier synchronisé (OneDrive…), il est copié avec lui.
- Les clés d'API sont **chiffrées** (Fernet) dans la base et jamais réaffichées en entier. La clé maîtresse est rangée
  dans le Gestionnaire d'identification Windows (entrée `stage-finder`). Un programme lancé avec votre compte Windows
  peut la demander, comme le site.
- Les variables d'environnement `STAGE_FINDER_CLE_MAITRESSE` et celles des clés d'API remplacent les valeurs locales.
- Pour repartir de zéro : supprimer le dossier `data/`.

## Modifier le site

Le serveur est lancé avec `--reload` : il redémarre quand un fichier de `src/` est enregistré ; pour une page ou le
style, rafraîchir le navigateur (Ctrl+F5 si le style ne change pas).

| Ce que vous voyez | Où le modifier |
|---|---|
| Menu, en-tête, structure commune | `web/templates/base.html` |
| Page d'accueil | `web/templates/accueil.html` + fonction `accueil` dans `src/app.py` |
| Page Mon CV | `web/templates/cv.html` + fonctions `page_cv` et `deposer_cv` |
| Page de validation du profil | `web/templates/validation.html` + fonctions `page_validation` et `valider` |
| Page Offres (liste, filtres, tri, clic sur une entreprise) | `web/templates/offres.html` + fonction `page_offres` ; requête SQL : `chercher_offres` dans `src/base.py` |
| Fiche d'une offre | `web/templates/offre.html` + fonction `page_offre` |
| Suivi d'une offre (suivie / postulée, date de candidature, repêchage) | formulaire « Mon suivi » dans `web/templates/offre.html` + fonction `suivre_offre` ; boutons Suivre / Postulée / Masquer : `web/templates/bouton_suivre.html` + fonctions `basculer_suivi`, `postuler` et `masquer` ; liste des statuts : `STATUTS` dans `src/base.py` |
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
| Déroulement de la collecte | `src/collecte.py` |
| Clés d'API (saisie, chiffrement) | partie « Clés d'API » de `web/templates/collecte.html` + fonction `enregistrer_cles` ; liste des clés et chiffrement : `src/cles.py` |
| Couleurs (mode sombre), tailles, mise en page | `web/static/style.css` (variables de couleur en haut du fichier) |
| Lecture du CV (sections, dates, compétences) | `src/lecture_cv.py` |
| Liste des compétences reconnues | `config/referentiel_competences.yaml` |
| Base de données | `src/base.py` |
| Recherche et classement | `src/recherche.py` ; objectif, seuils, poids et titres mis en bas de liste (conseil) : `classement` dans `config/tri.yaml` |
| Modèle E5 (téléchargement, encodage) | `src/modele.py` |
| Aperçu à droite et raccourcis clavier | `web/static/offres.js` |
| Extension de préremplissage | `extension/` ; profil importé et suggestions : `src/assistant_formulaire.py` |

Pour ajouter une page : une fonction `@app.get("/ma-page")` dans `src/app.py`, un fichier `web/templates/ma-page.html`
qui commence par `{% extends "base.html" %}`, et un lien dans le menu de `base.html`.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

Les tests n'utilisent pas le réseau. Les règles de relecture du code sont dans `review.md`.

## État d'avancement

- [x] Phase 0 : installation, serveur, lecture du CV, validation du profil
- [x] Phase 1 : collecte des offres (ATS, agrégateurs), page Offres avec recherche, filtres et tri
- [x] Phase 1 bis : lecture des alertes e-mail, abandonnée
- [x] Phase 2 : offres écartées et avertissements (bac+4, dates, durée), score sur le profil, compétences manquantes,
  ESN, offres peut-être fermées
- [x] Phase 3 : suivi des candidatures, repêchage d'une offre écartée, tableau de bord, compétences les plus demandées
- [x] Recherche hybride locale (texte et E5) et classement par disponibilités, pas encore évalués sur les offres réelles
- [ ] Phase 4 : nouvelles sources, vérification des offres encore ouvertes
- [x] Phase 5 : CV adapté par offre, abandonnée
