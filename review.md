# Règles de relecture — Stage Finder

Ce fichier est la liste de contrôle à passer **après chaque modification du code**.
L'agent relecteur vérifie chaque règle sur les fichiers modifiés (et sur tout le projet pour les règles marquées « global »),
lance les tests, puis rend le rapport décrit à la fin.

Niveaux :
- **BLOQUANT** : la modification ne doit pas être gardée tant que la règle n'est pas respectée.
- **IMPORTANT** : à corriger avant la prochaine livraison.
- **CONSEIL** : amélioration souhaitable.

---

## 1. Règles fondamentales du projet

- **R1.1 — BLOQUANT — Sources légales uniquement.** Aucune collecte directe sur LinkedIn, Indeed, Glassdoor,
  Welcome to the Jungle (y compris son index Algolia : CGU sections 4 et 7.1), HelloWork, APEC, L'Etudiant, JobTeaser.
  Pas de scrapers tiers (Apify, JobSpy pour ces sites, Bright Data…). Seules sources autorisées :
  les endpoints publics des ATS (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Teamtailor, Breezy, Workday…),
  les API officielles avec clé (Adzuna, Jooble, SerpApi), et la lecture des e-mails d'alerte
  de la boîte dédiée. Toute nouvelle source doit indiquer en une ligne pourquoi elle est autorisée.
- **R1.2 — BLOQUANT — Aucune candidature automatique.** Aucun code ne remplit ni n'envoie de formulaire de candidature,
  n'écrit à un recruteur, ne clique « postuler ». Le site prépare, l'utilisateur décide et envoie.
- **R1.3 — BLOQUANT — Pas d'appel à un LLM.** Aucun appel à une API de modèle de langage (OpenAI, Anthropic, Mistral, Gemini…).
  Les modèles d'embeddings exécutés en local (ex. `multilingual-e5-small`) sont autorisés.
- **R1.4 — BLOQUANT — Ne jamais inventer.** Tout ce qui concerne le profil et les CV vient uniquement du CV lu ou de ce que
  l'utilisateur a validé :
  - une compétence seulement « détectée » (projets, formation) n'est jamais cochée ni utilisée sans validation ;
  - le référentiel de compétences est un vocabulaire de détection, jamais une preuve ;
  - un CV généré ne contient aucune compétence, aucun outil, aucun chiffre absent du profil validé
    (contrôle automatique dans le code, pas seulement une consigne) ;
  - ne jamais écrire que les pièces Covirep ont été utilisées en production ;
  - sans validation explicite, ne jamais ajouter : Power BI, Tableau, Java, JavaScript, Docker, cloud (GCP, AWS, Azure),
    Dataiku, SonarQube, réseaux 4G/5G, BiLSTM, SST-2, RAG, MLOps, arabe, espagnol, « FFT » (écrire « transformée de Fourier »),
    « comparaison de LLM ».
- **R1.5 — BLOQUANT — Données privées (global).** `data/`, `candidatures/` et `.env` ne sont jamais versionnés, zippés, envoyés ni affichés.
  Seule exception : Claude Code peut lire le CV, le profil, les offres et le suivi pour choisir des offres (voir
  CLAUDE.md) ; jamais `.env` ni la table `cles`. Le code du site, les tests et le relecteur restent soumis à la règle entière.
  Aucune donnée personnelle réelle dans le code, les tests ou les exemples (utiliser des personnes fictives, ex. « Jeanne Exemple »).
  Aucun e-mail, téléphone ou mot de passe écrit en dur.
- **R1.6 — IMPORTANT — Périmètre de recherche.** France uniquement. Stages majoritairement data / IA.
  Quand les règles de filtre existent, elles respectent la répartition suivante :
  - **exclusion** : pas un stage (alternance, CDI…), hors France, hors domaine data/IA, stage de fin d'études strict,
    réservé aux M2 ;
  - **simple avertissement** (l'offre reste visible) : hors Île-de-France, date de début hors plage, durée de 6 mois,
    « bac+5 en préparation », niveau non précisé, « fin d'études ou césure ».

## 2. Sécurité

- **R2.1 — BLOQUANT — Secrets.** Les clés d'API sont lues uniquement via `cles.valeur()` (`src/cles.py`) : variable
  d'environnement du serveur si elle existe, sinon valeur chiffrée (Fernet) de la table `cles`. La clé maîtresse vient de
  la variable `STAGE_FINDER_CLE_MAITRESSE` ou du trousseau du système (Gestionnaire d'identification Windows), jamais d'un
  fichier du projet. Aucune clé en clair dans un fichier, la base, un message d'erreur, un journal (`print`), la table
  `lancements`, une page HTML (une clé enregistrée n'est jamais réaffichée, seulement ses 4 derniers caractères si elle en
  a au moins 12) ou une URL affichée. Les tests n'utilisent jamais le trousseau réel (`tests/conftest.py`). Attention : `raise_for_status()` de requests met l'URL
  complète dans le message d'erreur ; une clé passée en paramètre ou dans le chemin de l'URL doit être masquée avant
  d'enregistrer ou d'afficher l'erreur.
- **R2.2 — BLOQUANT — Écoute locale.** Le serveur écoute uniquement sur `127.0.0.1` (`lancer.bat`, `launch.json`, README).
- **R2.3 — BLOQUANT — SQL.** Requêtes paramétrées uniquement (`?`). Aucune valeur venant de l'utilisateur ou d'une source
  n'est insérée dans le SQL par f-string. Les tris et colonnes passent par une liste blanche (`TRIS`, `COLONNES`).
- **R2.4 — BLOQUANT — HTML.** L'échappement automatique de Jinja reste actif. Jamais de filtre `|safe` ni de `Markup`
  sur un contenu externe (titre, description, entreprise, lieu d'une offre ; contenu du CV).
- **R2.5 — IMPORTANT — Dépôt de fichiers.** Seuls les PDF sont acceptés (vérification de la signature `%PDF`, pas seulement
  de l'extension), le nom de fichier est nettoyé, la taille est limitée (10 Mo maximum).
- **R2.6 — IMPORTANT — Liens externes.** Tous les liens vers une offre utilisent `target="_blank" rel="noopener"`.
- **R2.7 — BLOQUANT — Code dangereux.** Pas de `eval`, `exec`, `pickle` sur des données externes, `subprocess` avec
  `shell=True`, ni de téléchargement-exécution.

## 3. Respect des sources (collecte)

- **R3.1 — BLOQUANT — User-Agent ASCII.** Le User-Agent ne contient que des caractères ASCII (Ashby renvoie 403 sinon)
  et n'inclut aucune donnée personnelle (pas d'e-mail).
- **R3.2 — BLOQUANT — Délais.** Chaque requête HTTP a un `timeout`. Les nouvelles tentatives sont limitées (3 maximum)
  et n'attendent pas indéfiniment (`respect_retry_after_header=False`).
- **R3.3 — IMPORTANT — Charge raisonnable.** Le parallélisme ne dépasse pas `paralleles` (config/sources.yaml) ;
  les paginations ont une limite (2 000 offres par source et par recherche) ; les appels de détail sont plafonnés
  (`MAX_DETAILS`).
- **R3.4 — BLOQUANT — Quotas payants.** Les appels SerpApi restent bornés par `requetes_google_jobs` et `pages.google_jobs`.
  Aucun test n'appelle une API réelle.
- **R3.5 — BLOQUANT — Isolation des pannes.** L'échec d'une source (erreur réseau, 4xx, 5xx, JSON invalide) n'arrête
  jamais la collecte : l'erreur est comptée et enregistrée dans les détails du lancement, les autres sources continuent,
  le lancement se termine toujours avec un statut.
- **R3.6 — IMPORTANT — Source sans clé.** Un agrégateur sans clé enregistrée est ignoré sans erreur.

## 4. Qualité des données

- **R4.1 — BLOQUANT — Identifiants stables.** L'identifiant d'une offre est calculé avec `hashlib` (jamais `hash()`,
  qui change à chaque lancement de Python).
- **R4.2 — BLOQUANT — Historique.** `premiere_vue` n'est jamais écrasée lors d'une mise à jour ; seule `derniere_vue` change.
  Les doublons sont masqués (`doublon = 1`), jamais supprimés.
- **R4.3 — IMPORTANT — Champs minimaux.** Toute offre enregistrée a un titre non vide, une source, une URL et une zone.
  Les offres « étranger » ne sont pas enregistrées ; pour les ATS, les offres de zone « inconnue » non plus.
- **R4.4 — IMPORTANT — Priorité des doublons.** Site carrière de l'employeur (ATS) > Google Jobs > Adzuna
  > Jooble ; à priorité égale, la description la plus longue.
- **R4.5 — BLOQUANT — Règles de classement testées.** Toute modification des listes ou expressions de `nettoyage.py`
  (stage, alternance, data/IA, zones, villes) s'accompagne de cas de test positifs **et** négatifs dans
  `tests/test_collecte.py`. Exemples de pièges connus : « bi-28V » n'est pas de la BI ; « Stage - Chargé de communication »
  n'est pas data ; « interne » n'est pas « intern ».
- **R4.6 — IMPORTANT — Date de début.** Une date n'est retenue comme date de début que si un mot de début est proche
  (« début », « dès », « à partir de », « starting »…) ou si elle est dans le titre ; sinon on attrape des dates de citations
  ou d'historique de l'entreprise.
- **R4.7 — IMPORTANT — Descriptions.** HTML retiré, entités décodées, longueur limitée (30 000 caractères).

## 5. Pièges déjà rencontrés (ne pas les réintroduire)

- **R5.1 — BLOQUANT** — Aucun fichier du projet ne porte le nom d'un module standard de Python
  (`http.py`, `email.py`, `json.py`, `html.py`, `csv.py`, `queue.py`, `types.py`…).
- **R5.2 — BLOQUANT** — Workday : filtrer la France avec la facette pays (`facette_pays`), pas par ville.
- **R5.3 — BLOQUANT** — Workday : le total n'est renvoyé que sur la première page ; le conserver pour paginer.
- **R5.4 — IMPORTANT** — Lever : tester aussi l'instance européenne `api.eu.lever.co`.
- **R5.6 — IMPORTANT** — Workable renvoie souvent 429 : ne jamais bloquer la collecte en attendant (voir R3.2).
- **R5.7 — IMPORTANT** — Jooble : appel `POST https://<domaine du pays>/api/<clé>` (clé liée au pays : `fr.jooble.org`
  pour la France, jamais `jooble.org` qui ne donne que les États-Unis) ; domaine limité à `([a-z]{2}.)?jooble.org`
  pour ne jamais envoyer la clé ailleurs ; quota gratuit de 500 requêtes à vie : rester à quelques requêtes par collecte (4 par défaut) et ne jamais refaire de tentative.

## 6. Lecture du CV

- **R6.1 — BLOQUANT** — Seules les compétences écrites dans la section Compétences du CV sont cochées par défaut.
- **R6.2 — IMPORTANT** — Chaque compétence garde sa preuve (section et phrase du CV où elle a été trouvée).
- **R6.3 — IMPORTANT** — Le niveau d'études déduit des dates est toujours affiché « à confirmer ».
- **R6.4 — IMPORTANT** — Les sigles ambigus (« R », « C », « Go », « SAS », « Tableau »…) ne sont reconnus que dans la section
  Compétences, jamais dans le texte libre.
- **R6.5 — IMPORTANT** — Les éléments composés sont séparés correctement : « Git / GitHub » → Git + GitHub ;
  « préparation et nettoyage de données » → Préparation de données + Nettoyage de données.
- **R6.6 — IMPORTANT** — Toute modification de `lecture_cv.py` garde les 9 tests verts et ajoute un test pour le cas traité.

## 7. Style du code

- **R7.1 — IMPORTANT** — Python simple : fonctions et dictionnaires, pas de classe ni d'abstraction inutile,
  pas de couche « au cas où ».
- **R7.2 — CONSEIL** — Pas de commentaire superflu (le nom des fonctions et le README suffisent).
- **R7.3 — IMPORTANT** — Noms en français, cohérents avec l'existant (`offre`, `entreprise`, `collecte`…).
- **R7.4 — IMPORTANT** — Pas de code mort, pas de `print` de débogage oublié (sauf la progression de `python -m src.collecte`).
- **R7.5 — IMPORTANT** — Toute nouvelle bibliothèque est ajoutée à `requirements.txt` et justifiée en une phrase.
  Préférer la bibliothèque standard.
- **R7.6 — IMPORTANT** — Réglages modifiables (recherches, pages, sources, entreprises) dans `config/*.yaml`, pas en dur
  dans le code.
- **R7.7 — CONSEIL** — Une fonction fait une chose ; au-delà d'environ 50 lignes, la découper.

## 8. Site (pages et interface)

- **R8.1 — BLOQUANT** — Chaque page répond (code 200) dans tous les états : base vide, aucun profil, profil validé,
  offres présentes. Pages : `/`, `/cv`, `/cv/{id}`, `/offres`, `/offres/{id}`, `/candidatures`, `/competences`, `/collecte`,
  `/api/collecte`.
- **R8.2 — IMPORTANT** — Tous les textes de l'interface sont en français naturel, sans anglicismes inutiles.
- **R8.3 — IMPORTANT** — Les filtres de la page Offres sont dans l'URL ; la pagination conserve les filtres.
- **R8.4 — IMPORTANT** — Les formulaires fonctionnent sans JavaScript (le JS sert seulement à la barre de progression).
- **R8.5 — IMPORTANT** — Chaque page hérite de `base.html` ; le style est dans `web/static/style.css`
  (pas de `style=""` sauf valeur dynamique comme la largeur de la barre).
- **R8.6 — IMPORTANT** — Le menu de `base.html` contient toutes les pages principales.
- **R8.7 — CONSEIL** — Chaque champ de formulaire a un libellé visible.
- **R8.8 — IMPORTANT** — Avec 5 000 offres en base, la page Offres s'affiche en moins de 2 secondes (pagination par 50,
  index SQLite utilisés).

## 9. Windows et installation

- **R9.1 — BLOQUANT** — Les fichiers `.bat` et `.ps1` sont en fins de ligne CRLF et ne contiennent que de l'ASCII
  (pas d'accents dans les `echo`).
- **R9.2 — BLOQUANT** — Chemins construits avec `pathlib` à partir de `RACINE` ; aucun chemin absolu en dur
  (`C:\…`, `/home/…`).
- **R9.3 — BLOQUANT** — Tout fichier texte est lu et écrit avec `encoding="utf-8"`.
- **R9.4 — IMPORTANT** — Aucun travail lourd au moment de l'import d'un module (le rechargement automatique doit rester rapide).
- **R9.5 — IMPORTANT** — Le projet s'installe sur une machine neuve avec seulement `installer.bat`.

## 10. Tests

- **R10.1 — BLOQUANT** — `python -m pytest -q` passe à 100 %.
- **R10.2 — BLOQUANT** — Les tests n'utilisent jamais le réseau (sessions simulées) ni de vraie donnée personnelle.
- **R10.3 — IMPORTANT** — Toute correction de bug ajoute un test qui échouait avant la correction.
- **R10.4 — IMPORTANT** — Toute nouvelle source a un test avec une réponse au format réel de l'API.
- **R10.5 — IMPORTANT** — Les tests utilisent une base temporaire (`STAGE_FINDER_BASE`), jamais `data/stage_finder.db`.

## 11. Documentation et livraison

- **R11.1 — IMPORTANT** — Le tableau « Modifier le site » du README est à jour quand une page ou un fichier est ajouté.
- **R11.2 — IMPORTANT** — `CHAMPS` dans `src/cles.py` est à jour quand une clé est ajoutée (avec le lien pour l'obtenir).
- **R11.3 — IMPORTANT** — La liste des étapes du README reflète l'avancement réel.
- **R11.4 — BLOQUANT** — Un zip livré exclut `data/`, `candidatures/`, `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/` ;
  `.gitignore` contient ces mêmes entrées.

---

## Procédure de l'agent relecteur

1. Lister les fichiers modifiés depuis la dernière relecture (`git diff --name-only` si Git est utilisé).
2. Pour chaque règle concernée par ces fichiers (et chaque règle « global »), vérifier dans le code.
3. Lancer `python -m pytest -q`.
4. Si une page ou un gabarit a changé, démarrer le site et vérifier R8.1 sur chaque page.
5. Rendre le rapport ci-dessous, sans modifier le code tant que l'utilisateur n'a pas validé les corrections.

## Format du rapport

```
RELECTURE — <date> — fichiers : <liste>
Tests : <n> passés / <n> échoués

BLOQUANT
- R2.1 ❌ src/sources/agregateurs.py:12 — la clé Jooble est dans l'URL et peut apparaître dans l'erreur. Correction : …

IMPORTANT
- R2.5 ❌ src/app.py:48 — pas de limite de taille sur le PDF déposé. Correction : …

CONSEIL
- …

Règles vérifiées sans problème : R1.1, R1.2, …
Verdict : À CORRIGER (n bloquants) | OK
```
