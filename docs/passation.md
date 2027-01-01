# Passation — Stage Finder V2 (état au 11 novembre 2026)

## Mise à jour du 1er janvier 2027

README réécrit pour un dépôt public. `main` poussé sur GitHub. L'adresse de la
boîte d'alertes a été retirée de l'historique de `main` (la note du 5 nov. ci-dessous est périmée). `docs/stage_finder_pour_cv.md` (notes personnelles) reste hors du dépôt. Ne jamais pousser avec `--mirror` : la
sauvegarde locale `refs/original/` garde l'ancien historique.

Le même jour, Riyane ne garde que le site : tri des offres par Claude (`/trier`, `src/candidatures.py`), collecte
automatique et tâche Windows « Stage Finder - collecte » supprimés. Les notes des 29 et 30 nov. sont de l'historique.
Le dossier local `candidatures/` reste sur le PC, toujours exclu de Git.

## Extension de préremplissage

Extension Manifest V3 indépendante dans `extension/`. Guide dans `docs/extension.md`.
Stage Finder propose l’import du profil validé sur la page locale /cv et les suggestions locales facultatives
via `src/assistant_formulaire.py`. Aucun LLM génératif. Les essais utilisent des données fictives.
Le remplissage et l’ajout de fiches nécessitent une action explicite. L’envoi reste entièrement manuel.

## Mise à jour du 28 décembre 2026

Offres de conseil signalées par Riyane : le classement « Pertinence » les met en bas de liste (`titres_en_bas` et
poids `titre_en_bas` dans `config/tri.yaml`, elles restent visibles). « gestion de projet » retiré de `objectif`.
Effet non vérifié sur les vraies offres. Autres tris inchangés ; l'export pour `/trier` utilise le tri
Pertinence, les offres de conseil peuvent donc en sortir. 123 tests. Badge de score remis dans la liste à la
demande de Riyane (score des mots-clés seul : l'ordre Pertinence tient compte d'autres choses).

## Mise à jour du 25 décembre 2026

Le site combine désormais FTS5 et multilingual-E5-small ONNX local (`src/recherche.py`, `src/modele.py`).
La première indexation démarre avec le serveur. Les requêtes des agrégateurs tournent entre les collectes.
Une seule liste regroupe les offres compatibles, incertaines puis incompatibles. Le profil inclut une fin maximale.
Priorité à la pertinence et au volume utile. Garder les annonces incomplètes. L’extension et la personnalisation
du CV seront étudiées séparément. Aucun apprentissage des préférences ni envoi automatique.

Corrections après analyse par Claude Code (25 déc.) : schéma SQLite complété à chaque connexion (seul l'index texte
dépend de `user_version`), raisons « À vérifier », avertissements et compétences manquantes réaffichés dans la liste,
pas de voisins E5 quand aucun mot cherché n'existe dans les offres, dates et durées par défaut dans
`config/tri.yaml` (`disponibilite`), champ « Fin au plus tard » vidé = sans limite.
Non fait : classement non évalué sur les offres réelles, poids en dur dans `src/recherche.py`, site non essayé.

Relecture du 25 déc. : OK, 0 bloquant, 117 tests. Importants à corriger : R1.6 (`RE_M2` écarte à tort « Bac+5 minimum
en cours de préparation » ou « Bac+3 à Bac+5 minimum »), R7.4 (`TRIS["pertinence"]` mort), R7.5 (dépendances non
justifiées), R7.6 (objectif et poids en dur), R10.3 (tests manquants : `fin_max` vide, raisons dans la page),
R11.1 et R11.3 (README).

Les 7 points sont corrigés (25 déc.) : filtre « Bac+5 » resserré, réglages du classement dans `config/tri.yaml`
(`classement`), `TRIS["pertinence"]` retiré, 3 tests ajoutés (120), README complété. La mention « poids en dur »
ci-dessus n'est plus vraie.
Dernière relecture : OK (0 bloquant, 0 important). Conseil non retenu : toute mention de préparation neutralise
« Bac+5 exigé » dans la même offre. Reste à faire : essayer le site, juger le classement sur les vraies offres, committer.

À lire avec `CLAUDE.md` (consignes), `review.md` (règles de relecture) et `README.md` (installation, carte des fichiers).

## Objectif

Site local pour la recherche de stage de 4e année de Riyane (ESILV, Data & IA) :
déposer son CV → valider son profil → collecter les offres → les voir triées et filtrées → suivre ses candidatures →
(choix des offres par Claude : abandonné le 1er janv. 2027).
Critères : stage de 4 à 5 mois à partir du 13 avril 2027, en France (Île-de-France préférée), offres compatibles bac+4,
domaine majoritairement data / IA.

## Décisions prises

- 2 nov. : l'ancienne V1 (scripts + export Excel) est abandonnée ; tout est réécrit de zéro.
- Site en Python (FastAPI + Jinja + SQLite), lancé en local sous Windows, modifié par Riyane dans VS Code.
  Pour lui seul ; une mise en ligne est possible plus tard (structure prévue, rien de fait).
- Aucun LLM dans le site (lecture du CV par règles, score sans LLM). Embeddings locaux autorisés plus tard.
- Sources : uniquement légales (voir review.md R1.1). Welcome to the Jungle interdit en collecte directe
  (CGU sections 4 et 7.1) → ses offres ne sont pas collectées (les alertes e-mail, prévues d'abord, sont abandonnées depuis le 11 nov.).
- Alertes e-mail (ABANDONNÉES le 11 nov., notes historiques) : une boîte Gmail dédiée a été créée pour recevoir les alertes (pas la boîte perso).
  L'adresse et le mot de passe d'application seront chiffrés comme les clés d'API (à ajouter dans `CHAMPS` de `src/cles.py` : `ALERTES_IMAP_*`), jamais dans le code.
  Lecture en IMAP standard. Proton Mail écarté (IMAP réservé aux comptes payants via Bridge).
- LinkedIn : ne pas créer de second compte (CGU : un seul compte, au vrai nom). Les alertes de son vrai compte
  seront transférées vers la boîte dédiée par un filtre Gmail.
- JobsPipe : non retenu pour l'instant (agrège LinkedIn/Indeed collectés par eux : zone grise).
- Livraison jusqu'ici par zip ; Git possible ensuite.

## Ce qui est fait

**Phase 0 — base du site**
- `installer.bat`, `lancer.bat`, configuration VS Code (F5), rechargement automatique.
- Pages Accueil, Mon CV (dépôt PDF), validation du profil (critères + compétences à cocher), profil enregistré en base.
- `src/lecture_cv.py` : lecture sans LLM par la mise en page (titres en majuscules, entrées en gras, dates à droite).
  Testé sur les deux CV réels de Riyane : tout est extrait. Limite connue : CV en deux colonnes mal lus.

**Phase 1 — collecte**
- `src/sources/ats.py` : Greenhouse, Lever (+ instance EU), Ashby, SmartRecruiters, Workable, Recruitee, Teamtailor,
  Breezy, Workday (facette pays France, pagination corrigée, détails parallélisés). Détection de l'ATS depuis une URL.
- `src/sources/agregateurs.py` : Adzuna, Jooble, SerpApi Google Jobs (France Travail et Careerjet retirés le 6 nov.).
  Écrits d'après la documentation, **jamais testés avec de vraies clés**.
- `config/entreprises.yaml` : 119 entreprises vérifiées, dont 17 tenants Workday (Thales, Airbus, Renault, Sanofi,
  Air Liquide, Michelin…). `src/decouverte.py` sonde les noms de `config/candidats.yaml`.
- `src/collecte.py` : collecte en arrière-plan, progression, journal par source, dédoublonnage.
- Pages Collecte (bouton, barre de progression, historique) et Offres (recherche, filtres zone / source / stage /
  data-IA / nouvelles, tri, pagination, fiche avec description).
- Collecte réelle du 4 nov. sans aucune clé : 4 946 offres en France, 2 207 stages, 465 stages data/IA, en ~4 min.
  380 des 465 stages data/IA viennent de Workday.
- 20 tests (`tests/`), tous verts, sans réseau.

**5 nov. — sécurité (R2.1, R2.5)**
- `masquer()` dans `src/collecte.py` remplace par `***` la valeur de chaque clé d'agrégateur,
  sous forme brute et encodée, dans les messages d'erreur, avant la coupe à 160 caractères.
- `deposer_cv` refuse un fichier de plus de 10 Mo (`TAILLE_MAX_CV`, message « Fichier trop volumineux »).
  Le corps est quand même reçu par Starlette avant la vérification (suffisant en local).
- 2 tests ajoutés (22 au total, verts). Les tests se lancent aussi dans un venv temporaire hors projet
  (le terminal de Claude Code est Git Bash sous Windows ; ne pas toucher au `.venv`).
- Relecture complète du projet faite le 5 nov. : voir « Problèmes connus » pour ce qui reste.

**5 nov. — bloquants restants (R2.4, R3.5, R1.5)**
- Page Collecte : les erreurs de progression sont insérées avec `textContent` (plus d'`innerHTML`).
- `collecter()` en `try/except/finally` : quelle que soit l'erreur (YAML, entreprise sans `nom`, SQLite), le lancement
  est terminé (« échec » + message dans la source `collecte`) et `ETAT["en_cours"]` repasse à False.
  Boucle sortie dans `executer_taches()`, erreurs notées par `noter_erreur()`.
- README : adresse de la boîte dédiée retirée. Elle reste dans l'historique Git déjà poussé sur GitHub
  (réécriture de l'historique non faite, à décider).
- 2 tests ajoutés (24 au total). Plus aucun bloquant connu.

**5 nov. — phase 2a : offres écartées et avertissements (R1.6, R4.6)**
- `src/regles.py` : `analyser()` lit titre + description de chaque offre de stage et en tire `exclusion`
  (« stage de fin d'études » strict, « réservé aux M2 »), `niveau` (avertissement : « fin d'études ou césure »,
  « bac+5 en préparation », « niveau non précisé »), `duree_min`/`duree_max` (mention explicite) et `date_debut`
  (AAAA-MM, seulement près d'un mot de début ou dans le titre).
- Décisions validées : « étudiant(e) en M2 / dernière année » sans mention M1, bac+4 ou césure → écartée ;
  la durée est signalée quand elle ne recoupe pas la plage du profil (« 4 à 6 mois » non signalé, « 6 mois » oui) ;
  « pas un stage » et « hors data/IA » restent gérés par les filtres « Stages seulement » / « Data / IA seulement ».
- `avertissements()` (calculé à l'affichage, selon le profil validé) : durée hors plage, début à plus de
  `tolerance_debut_mois` (config/tri.yaml, 1 mois), hors Île-de-France. Sans profil : seulement l'avertissement de niveau.
- Base : colonnes `exclusion`, `niveau`, `duree_min`, `duree_max`, `date_debut` ajoutées par migration automatique.
  `regles.reanalyser()` relit toutes les offres de stage à la fin de chaque collecte (~8 s pour 5 000 offres) ;
  à la main : `python -m src.regles`. Tant que ce n'est pas fait, les anciennes offres n'ont aucune analyse.
- Page Offres : écartées masquées par défaut, case « Voir aussi les écartées », étiquettes d'avertissement ;
  fiche : durée et début trouvés.
- `valider()` ne garde la date de début du profil que si elle est au format AAAA-MM-JJ (sinon erreur 500 évitée).
- Normalisation rapide `en_ascii()` dans regles.py (équivalente à `normaliser` sur les lettres accentuées) :
  `normaliser` prenait 60 % du temps.
- Expressions écrites à partir de phrases inventées (data/ non ouvert) : à ajuster sur des passages réels
  que Riyane colle.
- 31 tests (7 dans `tests/test_regles.py`).

**5 nov. — phase 2b, 2c, 2d : score, compétences manquantes, ESN, offres peut-être fermées**
- Riyane veut qu'une phase validée soit faite en entier, avec une seule relecture et un seul rapport à la fin.
- `src/score.py` : score sur 100 = similarité TF-IDF (Python pur, sans dépendance) entre le texte de l'offre et celui
  du CV (compétences validées, accroche, titres et puces des projets, expériences et formations), rapportée à l'offre
  la plus proche, 40 ; part des compétences demandées par l'offre présentes dans le profil **validé**, 35 ; titre
  fortement data/IA (1) ou faiblement (0,5), 25. Poids dans `config/tri.yaml`. Détail stocké dans `score_detail`.
  Recalculé à la fin de chaque collecte et à la validation du profil (quelques secondes, en direct) ; sans profil validé,
  pas de score. Tri « Pertinence » par défaut quand un profil est validé.
- Compétences demandées : `regles.competences_demandees()` cherche les synonymes du référentiel dans l'offre, sans les
  sigles ambigus (R6.4) ; stockées dans la colonne `competences`. La fiche affiche celles que le profil a et celles
  qui manquent (information seulement, le profil n'est jamais modifié).
- ESN : `config/esn.yaml` (32 noms) ; colonne `esn` ; étiquette « ESN » (case « Masquer les ESN » retirée ensuite).
- « Peut-être fermée » : offre d'ATS non revue à la dernière collecte alors qu'une autre offre de la même entreprise
  (même source) l'a été ; calculé à l'affichage (index `offres_entreprise_vue`).
- `python -m src.regles` relit les offres puis recalcule les scores.
- Temps mesurés sur 5 000 offres fictives : relecture ~2 à 4 ms par offre, scores ~11 s, page Offres < 1 s, y compris les pages lointaines (index sur source, entreprise, derniere_vue).
- 35 tests (4 dans `tests/test_score.py`).

**5 nov. — phase 3 : suivi des candidatures**
- Table `suivi` (une ligne par offre suivie) : `statut` (liste `base.STATUTS` : à postuler, postulée, relancée,
  entretien, refusée, acceptée, abandonnée), `date_candidature`, `date_relance`, `notes` (5 000 caractères maximum),
  `repechee`. Séparée de `offres`, donc jamais écrasée par une collecte ou une relecture des règles.
- Fiche d'une offre : formulaire « Mon suivi » (POST `/offres/{id}/suivi`, sans JavaScript) ; statut hors liste et
  dates mal formées ignorés. Case « Repêcher » sur une offre écartée : elle réapparaît dans la liste avec la mention
  « (repêchée) ». Rappel affiché : le site ne postule jamais (R1.2).
- Page Offres : étiquette du statut, filtre « Suivi » (toutes, suivies seulement, ou un statut).
- Page `/candidatures` : nombre d'offres par statut (liens vers la liste filtrée), relances à faire (statut postulée
  ou relancée et date de relance passée), une table par statut avec score, date et début des notes.
- Page `/competences` : les 40 compétences du référentiel les plus citées dans les stages data/IA vus ces 30 jours
  (hors écartés), avec la part d'offres et « dans mon profil : oui / non ». Rien n'est ajouté au profil.
- Menu : Candidatures et Compétences demandées. review.md R8.1 : les deux pages ajoutées à la liste.
- 40 tests (5 dans `tests/test_suivi.py`).

**5 nov. — retouches demandées par Riyane (enregistrer, mode sombre, filtres)**
- Bouton « ☆ Enregistrer / ★ Enregistrée » à côté de chaque offre de la liste et sur la fiche : un clic coche, un
  second décoche (POST `/offres/{id}/enregistrer`, colonne `suivi.enregistree`, ajoutée par migration). Indépendant
  du statut et des notes. Retour à la même page de liste (paramètre `retour` limité à `/offres?…`, sinon la fiche).
  Option « Enregistrées seulement » dans le filtre Suivi.
- Mode sombre par défaut : couleurs en variables en haut de `style.css`, plus aucune couleur claire en dur.
- Case « Masquer les ESN » retirée (l'étiquette ESN reste). Case « Voir aussi les écartées » remplacée par le
  filtre Niveau : Bac+4 (par défaut, masque fin d'études et réservé M2) ou Bac+4 / Bac+5 (les montre).
- Filtre Durée : 4, 5 ou 6 mois (`base.DUREES`) ; garde les offres dont la durée indiquée couvre ce nombre de mois,
  **et celles qui ne précisent pas leur durée** (sinon la plupart disparaîtraient). La durée s'affiche dans la liste.
- 42 tests.

**5 nov. — suivi simplifié (demande de Riyane)**
- Deux statuts seulement : `suivie` et `postulée` (`base.STATUTS`). « Enregistrer » et « Suivi » faisaient double
  emploi : le bouton s'appelle maintenant « ☆ Suivre / ★ Suivie » (POST `/offres/{id}/suivre`, bascule entre
  aucun statut et `suivie`) ; une offre postulée affiche « ✓ Postulée », non cliquable (on change depuis la fiche).
- Migration automatique des anciennes lignes : à postuler → suivie ; relancée, entretien, refusée, acceptée →
  postulée ; abandonnée → aucun statut ; enregistrée sans statut → suivie. Les colonnes `date_relance`, `notes` et
  `enregistree` restent en base mais ne sont plus utilisées.
- Fiche : formulaire réduit au statut, à la date de candidature (préremplie avec la date du jour, gardée seulement
  si le statut est « postulée ») et au repêchage. Date de relance et notes retirées, ainsi que la section
  « Relances à faire » de /candidatures.
- Page Offres : filtre Source retiré ; filtre Suivi : toutes, offres suivies, offres postulées.
- 43 tests.

**6 nov. — bouton Postulée (demande de Riyane)**
- À côté de « Suivre », bouton « ✓ Postulée » (POST `/offres/{id}/postuler`, `base.basculer_postulee`) : statut
  `postulée`, date de candidature = aujourd'hui si aucune n'était notée. Repêchage conservé.
  Un second clic sur « ✓ Postulée » (vert) annule : plus de statut, date de candidature effacée (`base.basculer_postulee`).
- Les offres postulées n'apparaissent plus dans « Toutes les offres » ; seulement avec le filtre « Offres postulées »
  (et sur /candidatures).
- Fiche : la liste Statut du formulaire « Mon suivi » propose « postulée » par défaut, même pour une offre suivie
  (il suffit de cliquer sur Enregistrer).
- Vérification du paramètre `retour` mise dans `retour_valide()` (app.py), partagée par Suivre et Postulée.
- Bouton « ✕ Masquer » : troisième statut `masquée` (`base.basculer_masquee`, POST `/offres/{id}/masquer`).
  L'offre sort de « Toutes les offres », reste visible avec le filtre « Offres masquées » ; un clic sur
  « ✕ Masquée » la remet. Les offres masquées ne sont pas comptées sur /candidatures.
  Avec un filtre de statut (suivies, postulées, masquées), les offres écartées sont aussi montrées, quel que soit le Niveau.
- 46 tests.

**6 nov. — clés d'API chiffrées, saisies dans la page Collecte (local, prêt pour la mise en ligne)**
- `src/cles.py` : liste des clés (`CHAMPS`, avec libellé et lien), chiffrement Fernet (`cryptography`), table `cles`
  (nom, valeur chiffrée, 4 derniers caractères si la clé en a au moins 12, date). `cles.valeur(nom)` : variable
  d'environnement si elle existe (serveur en ligne), sinon valeur déchiffrée.
- Clé maîtresse : variable `STAGE_FINDER_CLE_MAITRESSE` si elle existe (en ligne : secret de l'hébergeur), sinon
  trousseau du système via `keyring` (Windows : Gestionnaire d'identification, service `stage-finder`, compte
  `cle-maitresse`), créée au premier besoin. Testé sur le PC de Riyane (WinVaultKeyring) avec une entrée d'essai supprimée.
- Page Collecte, partie « Clés d'API » : un champ mot de passe par clé, jamais réaffiché ; état « enregistrée ••••1234 »,
  « illisible, à ressaisir » (clé maîtresse changée), « fournie par le serveur » ; bouton Supprimer dans un formulaire
  séparé (sinon Entrée dans un champ déclencherait le premier « Supprimer »). POST `/collecte/cles`.
- `.env` n'est plus lu : `python-dotenv` retiré, `.env.example` supprimé ; review.md R2.1, R3.6 et R11.2 réécrites.
- `tests/conftest.py` : chaque test a sa base temporaire et une clé maîtresse jetable ; le trousseau réel est interdit.
- `.claude/settings.json` : refus Read/Edit de `.env` et `data/` pour les outils de fichiers de Claude Code. Le mode
  sandbox de Claude Code (blocage par le système) a été essayé : sans effet dans la session en cours (commandes toujours
  sous le compte de Riyane), donc retiré faute de pouvoir le vérifier. À tester dans une nouvelle session.
- Limite connue : tout programme lancé avec le compte Windows de Riyane peut demander la clé maîtresse au trousseau.
- Masquage des erreurs : `cles.retenir()` garde en mémoire chaque clé lue (`cles.VUES`) et `collecte.masquer()` masque
  toutes celles-là, sans relire la base. Ainsi une clé supprimée ou remplacée pendant une collecte reste masquée
  (point BLOQUANT de la relecture, testé). `cles.toutes()` lit toutes les clés en une seule connexion (début de collecte,
  `disponibles()`).
- Conseils non retenus : clé maîtresse mal formée sur un serveur → erreur 500 à l'enregistrement d'une clé ; pas de
  verrou autour de la création de la clé maîtresse ; le message « valeur refusée » ne dit pas laquelle ;
  `/collecte?cles_enregistrees=abc` → 422 ; route POST `async` avec appels bloquants.
  Seconde relecture (OK) : l'IP publique détectée automatiquement pour Careerjet n'est pas masquée dans les erreurs
  (déjà le cas avec `.env` ; correction : `cles.retenir()` sur le retour d'ipify) ; `cles.toutes()` appelé deux fois
  au début d'une collecte ; une valeur d'un seul caractère serait masquée partout dans les messages.
- Pour la mise en ligne (pas faite) : connexion par mot de passe, HTTPS, protection CSRF de tous les POST (dont
  `/collecte/cles`), révision de R2.2 (écoute locale), clé maîtresse en secret de l'hébergeur.
- 52 tests (6 dans `tests/test_cles.py`).

**6 nov. — Careerjet et France Travail retirés (demande de Riyane)**
- Careerjet : API réservée aux États-Unis. France Travail : accès à l'API devenu restreint. Code, clés (`CHAMPS`),
  réglages (`config/sources.yaml`), priorités (`base.PRIORITE`), README et review.md (R1.1, R4.4 ; R5.5 supprimée)
  mis à jour. Agrégateurs restants : Adzuna, Jooble, Google Jobs (SerpApi).
- Les clés enregistrées de ces sources (`cles.RETIREES`) sont effacées de la table `cles` à la connexion suivante ;
  la suppression ne s'exécute que s'il en reste (sinon chaque lecture de clé prendrait le verrou d'écriture : point
  IMPORTANT de la relecture). Les autres clés ne sont jamais purgées automatiquement. Les offres déjà collectées de ces sources restent en base et sortent de la liste après
  30 jours sans être revues ; d'ici là, en doublon, elles passent derrière les autres sources (priorité par défaut 9).
  Le conseil sur l'IP publique de Careerjet devient sans objet.
- Conseil non retenu : les marqueurs `(?, ?, ?, ?)` de la purge sont écrits pour 4 noms ; ajouter un nom à
  `RETIREES` impose de les adapter (sinon erreur à chaque connexion).

**6 nov. — suivi et doublons entre collectes (vérification demandée par Riyane)**
- Même offre recollectée sur la même source : même `id` (source, URL, titre, entreprise), donc ligne mise à jour,
  `premiere_vue` et suivi conservés. C'était déjà correct ; désormais testé pour suivie, postulée et masquée.
- Défaut corrigé : la même offre revue par une autre source (ou avec une autre URL) recevait un nouvel `id`. Le
  dédoublonnage pouvait alors garder la nouvelle version (ATS prioritaire, description plus longue) : l'offre
  masquée ou postulée réapparaissait dans la liste, marquée NOUVEAU, et son statut restait sur la version cachée.
  - `marquer_doublons()` garde en priorité la version suivie : postulée, puis suivie, puis masquée, puis repêchée,
    puis l'ordre habituel (`RANG_SUIVI`, puis `PRIORITE`, puis jour de dernière vue, puis longueur de description).
  - `enregistrer_offres()` : une nouvelle ligne dont la `cle` (entreprise + titre) existe déjà reprend la
    `premiere_vue` la plus ancienne et ne compte pas comme nouvelle (filtre « Nouvelles », badge NOUVEAU, compteur
    du lancement). Deux sources qui apportent la même offre dans une même collecte comptent pour une nouvelle.
  - `candidatures()` ne montre que les versions non doublons (pas deux lignes pour la même offre).
- Corrections après relecture (3 points IMPORTANTS) :
  - chaque clic (Suivre, Postuler, Masquer, formulaire de suivi) recalcule tout de suite le groupe de l'offre
    (`regrouper_offre`) : un clic sur une version devenue doublon depuis l'affichage de la liste n'est plus perdu ;
  - groupe = même `cle` et même type (stage ou non) : un CDI et un stage de même titre ne se confondent plus ;
  - à suivi et source égaux, la version vue le plus récemment (au jour près) est gardée, puis la description la plus
    longue : dans une même collecte, R4.4 s'applique ;
  - une version d'une offre déjà vue est rattachée à son groupe dès son insertion (`regrouper_offre`) : pas de
    double affichage pendant une collecte ;
  - la fenêtre de 30 jours de la page Offres et le badge « peut-être fermée » regardent la dernière vue du groupe
    (`VUE_GROUPE`, et pour le badge `VUE_SOURCE` : même groupe et même source) : une offre suivie dont l'URL a changé
    reste visible et n'est pas marquée fermée ;
  - « déjà vue » ne compte que les versions vues ces 30 jours ou suivies : une offre republiée longtemps après
    redevient nouvelle.
- Conseils non retenus : si deux versions d'une même offre ont chacune un suivi, celui de la version cachée reste en
  base ; une version ATS plus vue depuis plus de 30 jours reste préférée à une version d'agrégateur encore vue
  (lien mort et badge « peut-être fermée ») ; `competences_demandees()` garde la fenêtre de 30 jours par ligne.
  Dernière relecture (OK) : `test_meme_collecte_meme_source_garde_la_description_la_plus_longue` peut échouer
  s'il tourne entre 00:00 et 00:01 (fixer la vue à `date('now','localtime') || 'T00:00:00'`) ; une collecte à cheval
  sur minuit peut garder la description la plus courte ; R4.4 de review.md ne mentionne ni le suivi ni le jour ;
  `regrouper_offre` à chaque insertion est quadratique sur un très gros groupe (1 000 offres de même clé : 7 s) ;
  comparaison `derniere_vue` (« T ») avec `datetime(...)` (espace) : quelques heures d'écart le jour limite.
- `tests/test_doublons_suivi.py` (18 tests). 70 tests.

**7 nov. — vérification des appels Jooble et SerpApi (erreurs 403 sur Jooble)**
- Documentation officielle lue (help.jooble.org, article « REST API Documentation » et « How to connect », modifiés le
  16 août 2026) : chaque domaine Jooble (pays) a sa propre clé ; une clé de jooble.org ne donne que les offres des
  États-Unis ; 403 = clé invalide ou absente ; quota gratuit de 500 requêtes au total pour la vie de la clé. Un ticket
  GitHub (Earlgrey99/EECS-449-group-16, issue 3) demande justement un domaine configurable pour les clés régionales.
- La clé de Riyane a été demandée sur fr.jooble.org (formulaire en français) alors que le site appelait jooble.org :
  cause probable des 403. `fr.jooble.org/api/` existe (testé avec une fausse clé : 403, pas 404). Le bon domaine
  n'a pas pu être confirmé avec la vraie clé (non lue) : à vérifier par Riyane avec une collecte.
- Corrections : domaine Jooble dans `config/sources.yaml` (`jooble_domaine: fr.jooble.org`), limité par expression
  régulière aux domaines jooble.org ; `requetes_jooble: 4` et 1 page (4 requêtes par collecte, ~125 collectes) ;
  `taches()` lit `requetes_<source>` pour chaque agrégateur. review.md : R5.7.
- SerpApi (serpapi.com/google-jobs-api) : nos paramètres sont conformes (`engine=google_jobs`, `q`, `gl`, `hl`,
  `next_page_token` ; `start` abandonné par Google, non utilisé). `posted_at` relatif (« il y a 4 jours ») est lu
  par `date_iso` ; « semaine » et « mois » ne le sont pas (date vide).
- Après relecture (2 points IMPORTANTS) : Jooble sans nouvelle tentative (`session(0)` via `SANS_NOUVEL_ESSAI` dans
  `collecte.executer`), sinon une erreur 429/5xx pouvait coûter jusqu'à 4 requêtes du quota à vie ; plafond par défaut
  de 4 recherches pour Google Jobs et Jooble (`LIMITES`) si le réglage manque dans le yaml. R5.7 placée après R5.6.
- Conseils non retenus : pas de test d'une `RetryError` masquée (vérifié à la main) ; `location: "France"` pour
  SerpApi (la doc conseille une ville) ; domaine Jooble refusé remplacé sans message ; si le 403 persiste avec
  fr.jooble.org, essayer `jooble_domaine: jooble.org`.
- Dernière relecture (OK, vérifiée avec un serveur local en 429 : 1 requête par page) : `requetes_jooble: 0` est
  traité comme absent (4 recherches) ; le lien « obtenir la clé » de Jooble dans `src/cles.py` pointe vers
  jooble.org/api/about (clé États-Unis) au lieu de fr.jooble.org/api/about.
- 72 tests.

**7 nov. — filtre par entreprise (demande de Riyane)**
- Page Offres : le nom de l'entreprise est un lien vers la même liste filtrée sur cette entreprise
  (`entreprise=` dans l'URL, comparaison sans tenir compte des majuscules ASCII). Tous les autres filtres et le tri
  sont conservés ; le filtre reste actif quand on change les autres (champ caché du formulaire) ; bandeau
  « Entreprise : … ✕ Toutes les entreprises » pour l'enlever.
- Après relecture (1 point IMPORTANT) : comparaison sur `lower(trim(entreprise))` (un nom avec un espace final
  donnait une liste vide) et noms d'entreprise nettoyés à la collecte dans `ats.offre()`. Conséquence : une offre
  dont le nom avait un espace change d'`id` à la collecte suivante ; le dédoublonnage par `cle` garde son suivi.
  Lien construit côté Python (`lien_entreprise`, plus de `/offres?&`), lien souligné en pointillés.

**7 nov. — CDI pris pour un stage (signalé par Riyane : « Lead Data & AI Engineer (H/F) - CDI », Jooble)**
- Cause : `type_contrat()` ne regardait pas le titre pour exclure ; la description contenait « 5 ans (hors stage) »,
  d'où « stage à confirmer ».
- Correction (`src/nettoyage.py`) : si le titre ou le contrat ne parle pas de stage mais contient CDI, CDD, freelance,
  intérim, indépendant, permanent, senior, lead (sauf « lead generation »), confirmé(e), head of, principal,
  directeur/directrice ou director, et pas « assistant(e) » ni « junior » → « autre ». « hors stage(s) » (avec
  espace ou tiret) est retiré de la description avant la recherche de « stage ». « manager » et « expert » ont été
  retirés après relecture : ils faisaient perdre des stages (« Assistant Product Manager Data », « Junior Data Expert »).
- Conseils non retenus : « stages exclus », « en dehors des stages », « premier stage » restent des indices de stage ;
  `trim()` SQLite n'enlève que les espaces (un nom finissant par une tabulation ou une espace insécable ne serait pas
  retrouvé par le filtre entreprise) ; une offre suivie puis reclassée « autre » reste dans Candidatures mais sort de
  « Offres suivies » tant que « Stages seulement » est coché ; pas de test pour le changement d'`id` d'une offre suivie
  dont le nom d'entreprise avait un espace (vérifié à la main : suivi conservé).
- Dernière relecture (OK, 33 titres de stage réalistes testés, aucun perdu). Conseils non retenus : « Lead-generation »
  ou « Lead Gen » avec tiret ou abréviation passent en « autre » (`lead(?![ -]gen)`) ; « assistant »/« junior »
  annulent aussi CDI/CDD explicites (séparer mots de contrat et mots d'ancienneté) ; CDI encore « stage à
  confirmer » : Sr., Staff, Chief, VP, expérimenté, « durée indéterminée », Team Leader, Data Manager ;
  `reclasser_contrats()` ne fait que retirer des stages (une offre mal classée « autre » ne revient qu'à la collecte
  suivante où sa source la renvoie).
- `regles.reclasser_contrats()` (appelée par `reanalyser()`, donc à chaque collecte et par `python -m src.regles`)
  recalcule le type des offres « stage » et « stage ? » déjà en base, puis relance le dédoublonnage s'il y a eu
  un changement.
- 75 tests.

### Entreprises ajoutées après comparaison avec un autre site (11 novembre 2026)

- 9 entreprises ajoutées dans `config/entreprises.yaml`, toutes en `manuel: true` et lues par des ATS déjà gérés :
  Mistral AI (Ashby, slug `mistral.ai` trouvé sur mistral.ai/careers, 147 offres en France), Safran.AI (Lever),
  HelloFresh, Deliveroo, Point72 (Greenhouse), Huawei (Teamtailor `huaweidusseldorf-1719303222`), AMI Labs (Ashby),
  Palantir (Lever), AstraZeneca (Workday).
- Pas ajoutées : Jane Street et IMC (aucune offre en France) ; HelloWork, Welcome to the Jungle et l'API interne
  d'eFinancialCareers (interdits ou non officiels) ; Kyutai (Homerun) et Wandercraft (Welcome Kit), ATS non gérés.
- Restent à étudier, chacun avec un lecteur sur mesure après lecture de son robots.txt : Dassault Systèmes, CEA,
  MBDA, Capgemini, Société Générale, Orange, L'Oréal, AXA, CA-CIB, Amazon, Inria, Criteo, Qualcomm, SAP, Google, Apple.

**11 nov. — score refait (Riyane : « aléatoire », des offres de physique ou de finance bien notées)**
- Défaut reproduit sur des offres fictives avec l'ancien calcul : une offre de physique à 78, deux offres IA à 59 et
  56, une offre de finance de marché à 46. Trois causes : la similarité TF-IDF comparait tout le texte de l'offre à
  tout le CV (mots communs sans rapport avec l'IA : mesures, simulation, modélisation…) et était relative à la
  meilleure offre ; la note de compétences était un ratio (une offre qui ne cite que Python avait 35/35, une offre IA
  qui en cite 12 était pénalisée) ; le mot « data » seul dans un titre donnait la note maximale.
- Nouveau calcul (`src/score.py`, plus de TF-IDF) : `domaine` 45 (compétences de `coeur_ia`, 1 point, et de
  `coeur_data`, 0,5 point, citées par l'offre ; plein à `domaine_plein` = 4 points), `competences` 30 (moitié nombre
  de compétences du profil demandées, plein à `competences_min` = 5 ; moitié part des compétences demandées que le
  profil a), `titre` 25 (fort : termes IA ou « data scientist / engineer / analyst… » ; faible : autre titre data).
  Mêmes offres fictives : IA 92 et 91, physique 49, finance 37 et 12.
- Description de moins de `description_courte` (600) caractères : `courte: 1` dans `score_detail`, mention au survol
  et sur la fiche (signalement seulement : diviser les seuils donnait 100/100 à un extrait de trois mots-clés).
- Tout se règle dans `config/tri.yaml` (listes, seuils, poids) ; un test vérifie que les noms des listes existent
  dans le référentiel. README : section « Comment le score est calculé ».
- Après relecture (3 points IMPORTANTS corrigés) : seuils plus divisés par deux pour les descriptions courtes ;
  titres français reconnus (ingénieur / analyste / scientifique des données, apprentissage automatique, traitement du
  langage, « Data-Scientist ») ; `j'ai` ne compte plus comme « AI » ; tests des anciens `score_detail` et des cas
  limites (compétences NULL, description NULL, profil sans compétence).
- Conseils non retenus : le titre pèse tout ou rien (robotique perception ou quant ML avec 2 compétences IA : 34,
  sous un Data Analyst Excel / Power BI : 47 ; piste : baisser `titre` à 15-20 au profit de `domaine`) ;
  `nettoyage.RE_DATA` donne 12 points de titre à « sciences de la vie » ou « tableau de bord RH » ; valeurs invalides
  dans `tri.yaml` (liste au lieu d'un nombre, poids dont la somme n'est pas 100) non vérifiées au chargement ;
  anciens `score_detail` : détail « ? » jusqu'au premier recalcul (`python -m src.regles`).
- `est_data` : tests des cas « AI » seul et « j'ai » ajoutés dans `tests/test_collecte.py` (relecture).
- 81 tests.

**11 nov. — liste d'entreprises agrandie (phase 4, premier point)**
- `config/candidats.yaml` : 268 noms ajoutés (CAC 40 / SBF 120, défense et spatial, énergie, banque et assurance,
  conseil et ESN, data / IA / deeptech, industrie et santé, médias et luxe, start-ups). Noms trop génériques écartés
  (risque d'homonyme sur les ATS : « Open », « Bridge », « Visa », « Arm »…).
- `python -m src.decouverte --nouveaux` : teste seulement les noms absents de `config/entreprises.yaml` et ne supprime
  rien (`noms_a_sonder`). Sans l'option, comportement inchangé (tout est retesté, seules les entrées `manuel`, `url`
  ou workday sont gardées). 2 tests dans `tests/test_decouverte.py`.
- Résultat de la première exécution : 517 noms testés (dont ~250 jamais trouvés lors d'un passage précédent), **31
  entreprises trouvées** (Eurofins 513 offres en France, Talan 291, Mazars 211, Kiabi 134, Boulanger 131, Grant
  Thornton 56, Ippon 56, Sfeir 45, Exotrail 34, Loft Orbital 26, Converteo 24, Nexity 24, Alma 18…), 119 → 159
  entreprises au total (31 trouvées + 9 entrées `manuel` ajoutées avant par une autre source, conservées).
- La plupart des grands groupes n'utilisent aucun des 9 ATS lus (ni Workday avec un tenant connu) : ils restent
  invisibles. Prochaine mesure : combien de noms de la liste n'ont aucun ATS lu, avant de décider d'écrire des lecteurs
  (SuccessFactors, iCIMs, BambooHR, Personio, Rippling). Les tenants Workday se saisissent à la main (hôte, tenant, site).
- Pas de vérification des homonymes sur les 31 trouvées (compte d'offres en France plausible pour chacune ; à regarder
  à la main : Continental, Alma, Axelera, Aubay, Seloger, Darty). L'entrée manuelle « Huawei » (teamtailor,
  `huaweidusseldorf-1719303222`) a un slug qui évoque Düsseldorf : vérifier que ses 6 offres sont bien en France.
- Conseils non retenus : `noms_a_sonder` ne retire que les doublons exacts (11 dans `candidats.yaml`, plus des variantes
  de graphie : ManoMano / Mano Mano, Lemonway / Lemon Way) ; sans `--nouveaux`, une panne réseau totale effacerait les
  entrées non manuelles (prévenir si 0 entreprise trouvée) ; `candidats.yaml` contient toujours Welcome to the Jungle,
  JobTeaser, Hellowork, Indeed et Glassdoor (seule leur page carrière d'employeur peut être trouvée, jamais leur plateforme).
- 83 tests.

**29 nov. — offre data / IA reconnue aussi par sa description (point 1 du récapitulatif, validé par Riyane)**
- Avant : `est_data` ne lisait que le titre (« Research Intern » caché même avec deep learning et NLP).
- `regles.data_par_description()` : data si la description (et le titre) cite au moins deux compétences de `coeur_ia` ou
  `coeur_data` (`config/tri.yaml`), dont au moins une d'IA. Sans la condition « dont une d'IA », un stage de physique
  citant « analyse de données » et « statistiques » passait. Jamais pour un titre d'un autre métier
  (`nettoyage.RE_AUTRE_METIER` : RH, marketing, juridique, vente…), sinon la présentation d'une entreprise d'IA
  suffirait. Le titre seul reste suffisant, et la note de titre du score ne change pas.
- Calculé dans `reanalyser()` (donc à chaque collecte et par `python -m src.regles`), colonne `est_data`. Minimum réglable
  (`data_par_description_min` dans `tri.yaml`).
- SmartRecruiters et Workday : la description de tous les stages est lue (`ats.a_detailler`), titres data d'abord, au plus
  400 par entreprise, alternances et autres métiers exclus. Avant : titres data seulement. La collecte fait plus de requêtes.
- Refusés par Riyane : HPC (point 2), point 7. Réponse attendue : processus automatique (collecte, choix d'une vingtaine
  d'offres par Claude, un CV par offre stocké en local, pas d'Excel).
- Après relecture (5 points IMPORTANTS corrigés) : `RE_AUTRE_METIER` n'attrape plus « télécommunications »,
  « journalisation », « aviation commerciale », « optimisation des ventes », et couvre growth, people, customer success,
  contrôle de gestion, M&A… ; un détail en échec ne fait plus perdre toute l'entreprise (`ats.detailler`, l'offre reste
  sans description) ; une offre revue sans description garde l'ancienne, et reste data jusqu'à l'analyse
  (`base.MISE_A_JOUR`).
- Conseils non retenus : « transformers haute tension » ou « tests de non-régression » comptent comme compétences ;
  OpenCV, « traitement d'images », « réseaux neuronaux », « intelligence artificielle » ne comptent pas ; les alternances
  SmartRecruiters / Workday ne sont plus détaillées ; `est_data` d'une offre reclassée « autre » n'est pas recalculé.
- 88 tests.

**29 nov. — lecture de `data/` autorisée pour préparer les candidatures (décision de Riyane)**
- CLAUDE.md et review.md R1.5 : Claude Code peut lire le CV, le profil, les offres et le suivi ; jamais `.env`, jamais la
  table `cles`, aucune modification directe. Relecteur et tests : inchangés.
- Le blocage de `.claude/settings.json` (`Read(./data/**)`) ne peut être retiré que par Riyane : Claude ne modifie pas ses
  propres sécurités. Le README (section Relecture automatique) sera à ajuster à ce moment-là.

**29 nov. — choix des offres par Claude (Riyane : lundi et jeudi 21 h, une vingtaine d'offres, pas d'Excel, pas de CV)**
- `collecte_auto.bat` : export, collecte, export, sans IA (le premier export sert si la collecte est arrêtée au bout de 50 min).
  `planifier_collecte.bat` (à lancer par Riyane, appelle `planifier_collecte.ps1`) crée la tâche Windows
  (21 h), construite sans être enregistrée (`STAGE_FINDER_ESSAI`). Tâche de Claude prévue vers 22 h 15. Rappel voulu par Riyane
  sur son téléphone par l'application Claude (pas de notification Windows : elles sont désactivées chez Riyane).
- `python -m src.candidatures` : écrit `candidatures/a_examiner/AAAA-MM-JJ.json` (compétences validées, critères, et 100 offres au
  plus : stage data non masquées, non postulées, pas encore examinées ; suivies d'abord, puis score). « Examinée » = `id` dans
  `candidatures/tri/*.json`, ou même groupe (entreprise + titre + stage ou non) qu'une offre examinée encore vue ces 30 jours,
  entreprise connue (`base.groupes_recents`). Élément de tri illisible : ignoré, signalé dans `alertes` et le journal.
- `.claude/commands/trier.md` : lit tout, garde 20 offres au plus, écrit le classement et les écartées avec raison. Ne lit ni
  `data/` ni `.env` (le blocage de `.claude/settings.json` peut rester), n'exécute pas `.venv`.
- **Génération des CV abandonnée par Riyane** (rien à adapter à part le titre) : code, modèle et tests retirés. La relecture avait
  trouvé 5 bloquants (contrôle anti-invention contournable) ; si l'idée revient, n'autoriser que des lignes validées mot pour mot.
- Vidéo étudiée : dépôt ai-job-search (MIT). Pas repris : envoi automatique (R1.2). « Jobshift » introuvable.
- 30 nov. : premier essai réel de `collecte_auto.bat` (à la main, 19 h 19 à 19 h 21) : 6 574 offres, 129 nouvelles, 3 erreurs (Recruitee Qare,
  Workday Renault et Valeo), 100 offres exportées sur 724 non examinées, aucune alerte. Le journal ne contient pas le détail des erreurs (page Collecte).
- 30 nov. : premier `/trier` réel : 100 offres lues, 20 retenues (`candidatures/tri/2026-11-30.md`), ouverture vérifiée pour 9 des 20 (Workday bloque en 429 si on va trop vite).
  Demande de Riyane : enchaîner le tri après chaque collecte, sans question intermédiaire.
- Pas fait : tâche Windows (`planifier_collecte.bat`), tâche programmée de Claude.
- Point 1, entreprise en panne (bloquant R3.5 corrigé avec l'accord de Riyane) : `ats.detailler` abandonne les descriptions
  d'une entreprise après 10 échecs d'affilée ou 40 en tout (`MAX_ECHECS`, `MAX_ECHECS_TOTAL`), délai de 10 s, 3 essais sur 429 / 5xx avec
  attente mais un seul sur coupure ou délai (`session_details`) ; réponses 4xx, 5xx ou mal formées comprises ; nombre affiché dans la collecte
  (« Accor : 12 description(s) non lue(s) ») et compté comme une erreur. Mesuré avec 400 offres : serveur muet 60 s (au lieu de
  plus de 2 h), serveur en 429 permanent environ 30 s, serveur qui limite le débit : tout est lu (voir relecture). `RE_AUTRE_METIER` : cas relevés par la relecture corrigés.
- Remote Control activé par défaut pour les nouvelles sessions (demande de Riyane, pour les notifications sur téléphone).
- Relecture OK. Conseils non retenus : une offre examinée puis cachée derrière une autre source peut revenir une fois après
  30 jours ; `groupes_recents` suppose `cle` non nulle (toujours remplie par `enrichir`).
- 108 tests.

## Problèmes connus

1. **Cas limites acceptés (R3.5)** : si `terminer_lancement` échoue lui-même, la ligne reste « en cours » en base
   (le bouton est quand même débloqué) ; si `debuter_lancement` échoue, rien n'est écrit en base.
2. **Importants restants** : R3.3 (48 requêtes de détail simultanées possibles, 12 en dur dans la découverte),
   R4.3 (offre sans URL enregistrée), R1.6 (`scien(ce|tist)` classe « science des matériaux » en data),
   R10.4 (10 lecteurs sans test au format réel), R8.2 (« Soft skills », « clé OK »), R7.4 (code mort dans `ats.py`).
   Conseils : voir le rapport de relecture (URL `javascript:`, libellés, réglages en dur, README incomplet…).
   R2.1, conseils restants : ajouter la forme `requote_uri` dans `masquer` (cas théorique) ; les anciens lancements
   enregistrés avant la correction ne sont pas masqués (aucune clé réelle utilisée jusqu'ici).
3. Workable renvoie 429 depuis certains réseaux (Hugging Face) ; l'erreur est signalée sans bloquer la collecte.
4. (Careerjet retiré le 6 nov. : point sans objet.)
5. (France Travail retiré le 6 nov. : point sans objet.)
6. La découverte peut rater des entreprises sur un réseau instable : la relancer. Les slugs trouvés par nom
   (Teamtailor, Recruitee) peuvent tomber sur un homonyme : vérifier en cas de doute.
7. Les sites carrière SuccessFactors (Bouygues Telecom…), Taleo, iCIMS ne sont pas couverts.
8. Le projet est dans un dossier OneDrive : risque de verrouillage de la base SQLite pendant une synchronisation.
   Conseillé : déplacer le dossier hors de OneDrive.
9. Phase 2a, conseils de relecture non retenus pour l'instant (à reprendre si besoin) :
   - « Au début de notre aventure, en mars 2015 » donne une date de début 2015-03 (ignorer les années passées) ;
   - « dernière année de licence » est écarté comme M2 (limiter à master / école d'ingénieur) ;
   - « pas de stage de césure » fait passer un fin d'études strict en simple avertissement (formes négatives).
   Phase 2b-2d, conseils non retenus :
   - README, tableau « Modifier le site » : ajouter les renvois vers `regles.competences_demandees`,
     `config/referentiel_competences.yaml` et `base.PEUT_ETRE_FERMEE` ;
   - `config/esn.yaml` : « Davidson » et « Neurones » peuvent toucher d'autres sociétés (préciser les noms) ;
   - `valider()` : si `score.recalculer()` échoue (verrou SQLite pendant une collecte), le profil est enregistré
     mais la page renvoie une erreur 500 (entourer d'un `try/except`).
   Phase 3, conseils non retenus :
   - filtre « Suivi » de la page Offres sans libellé visible (comme la liste de tri existante) ;
   - `date_valide()` accepte « 2026-99-99 » et des chiffres non ASCII (ajouter `re.ASCII` et `date.fromisoformat`) ;
   - /candidatures compte toutes les offres suivies, mais le lien vers /offres ne montre que celles vues depuis
     30 jours et non doublons : une vieille candidature n'y apparaît pas.
   Retouches (enregistrer, mode sombre, filtres), conseils non retenus :
   - aucun POST (enregistrer, suivi, lancer la collecte) ne vérifie l'origine : un autre site ouvert pendant que le
     serveur tourne pourrait envoyer un formulaire à 127.0.0.1:8000 (refuser si `Sec-Fetch-Site: cross-site`) ;
   - `.enregistrer.actif` garde deux couleurs en dur (jaune) au lieu de variables ;
   - filtres Niveau et Durée sans libellé visible.
   Suivi simplifié, conseils non retenus : règle CSS `textarea` devenue inutile ; classe `.enregistrer` du bouton
   « Suivre » pas renommée ; une ancienne ligne « postulée » garde `enregistree = 1` (colonne plus lue, sans effet).
10. Score (refait le 11 nov., voir plus haut) : il ne lit que les compétences du référentiel citées par l'offre et
    son titre. Une offre IA rédigée sans aucun terme du référentiel est sous-notée ; une source qui ne donne qu'un
    extrait (Jooble, Adzuna) est signalée « description courte » (elle cite peu de compétences : score plus bas).
    Les scores déjà en base ne changent qu'au recalcul (collecte, validation du profil ou `python -m src.regles`).

## Prochaines étapes (ordre proposé, à valider avec Riyane avant chaque étape)

1. Corriger les points importants de la relecture (R3.3, R4.3, R1.6, R10.4, R8.2, R7.4).
2. Tester chaque agrégateur dès que les clés sont enregistrées dans la page Collecte ; ajuster les lecteurs sur les vraies réponses.
3. **Phase 1 bis — alertes e-mail** : ABANDONNÉE par Riyane (11 nov.). De même, La Bonne Alternance et l'alternance
   en général : pas voulues (recherche de stage seulement).
4. **Phase 2 — tri selon le profil** : faite (2a à 2d). Ajuster les règles sur des offres réelles.
5. **Phase 3** : faite (suivi, repêchage, tableau de bord, compétences demandées).
6. **Phase 4** : d'abord agrandir la liste d'entreprises (validé par Riyane le 11 nov. : CAC 40, SBF 120, French Tech,
   conseil, banques, énergie, défense, via `python -m src.decouverte`), puis mesurer combien d'entreprises ont un ATS
   non lu. Nouveaux lecteurs d'ATS (SuccessFactors, iCIMs, BambooHR, Personio, Rippling) seulement si cette mesure le
   justifie. Ensuite : autres tenants Workday, distance depuis Courbevoie (API Adresse de data.gouv), carte des offres.
7. **Phase 5** (CV adapté par offre) : ABANDONNÉE par Riyane (29 nov.).

## Idées reprises d'autres projets (idées seulement, aucun code copié)

- jobz (sans licence) : classement ESN / client final, priorité des sources au dédoublonnage, garde-fou de volume,
  découverte d'entreprises, page d'analyse des technos demandées.
- job-ops, ApplyPack (MIT) : suivi des réponses dans la boîte mail, vérification « offre encore ouverte »,
  suivi d'une entreprise à partir de l'URL de sa page carrière, score calculé par le code.
- Resume-Matcher (Apache-2.0) : contrôle ATS du CV généré.
