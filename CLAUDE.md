# Stage Finder — consignes pour Claude Code

Site local (FastAPI + SQLite + gabarits Jinja) qui lit le CV de Riyane, collecte des offres de stage data / IA en France
et les affiche avec filtres et tri. Tout tourne sur son PC Windows ; il modifie le code lui-même dans VS Code.
`docs/guide.md` décrit l'installation et indique quel fichier modifier pour chaque page.
L'état du projet, les décisions prises, les problèmes connus et les prochaines étapes sont dans `docs/passation.md` :
le lire en début de session et le mettre à jour à la fin de chaque étape.

## Règles absolues (détail complet dans review.md)

- Sources légales uniquement : ATS publics, API officielles avec clé, e-mails d'alerte de la boîte dédiée.
  Jamais de scraping de LinkedIn, Indeed, Welcome to the Jungle (ni son index Algolia), HelloWork, APEC, L'Etudiant.
- Aucune candidature automatique.
- Aucun appel à un LLM dans le code du site.
- Ne jamais inventer de compétence, d'outil ou de chiffre dans un profil ou un CV.
- `data/` et `.env` sont privés : jamais versionnés, jamais publiés, jamais envoyés à un autre service.
- Répondre en français, de façon courte et directe.

## Commandes

- Lancer le site : `.venv\Scripts\python -m uvicorn src.app:app --reload --host 127.0.0.1 --port 8000` (ou F5, ou `lancer.bat`)
- Tests : `.venv\Scripts\python -m pytest -q`
- Collecte en ligne de commande : `.venv\Scripts\python -m src.collecte`
- Découverte d'entreprises : `.venv\Scripts\python -m src.decouverte`

## Style

Python simple : fonctions et dictionnaires, noms en français, pas de commentaire superflu, pas d'abstraction inutile.
Réglages dans `config/*.yaml`. Style des pages dans `web/static/style.css`.

## Relecture obligatoire

Après **toute** modification de code, de gabarit, de configuration ou de dépendance, et avant de dire que la tâche est
terminée : lancer le sous-agent **relecteur** (`.claude/agents/relecteur.md`), qui applique `review.md`.
Présenter son rapport à l'utilisateur. S'il y a un point BLOQUANT, le corriger (avec l'accord de l'utilisateur) puis relancer
la relecture jusqu'au verdict OK.
