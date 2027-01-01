# Stage Finder

Site web local pour chercher un stage data / IA en France : on dépose son CV, on valide son profil, le site collecte
les offres, les classe selon ce profil et permet de suivre ses candidatures. Aucune candidature n'est envoyée.

- Offres issues des API de 9 logiciels de recrutement et de 3 agrégateurs, sans scraping.
- Recherche texte et sémantique (embeddings E5) exécutée sur le PC, sans LLM.
- Python, FastAPI, SQLite, Jinja, ONNX Runtime, pytest.

## Lancer

Sous Windows avec Python 3.11 ou plus récent : double-cliquer sur `installer.bat`, puis sur `lancer.bat`.

Le détail (sources, réglages, fichiers à modifier, tests) est dans le [guide](docs/guide.md).
