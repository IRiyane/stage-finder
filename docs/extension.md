# Stage Finder · Formulaires

## Démarrage

1. Lance Stage Finder avec `lancer.bat`. Si le serveur tournait déjà avant la mise à jour, redémarre-le.
2. Charge le dossier `extension` depuis `opera://extensions` ou `chrome://extensions` en mode développeur. Garde ce dossier à sa place. Après une modification du code, recharge l’extension dans ce même écran.
3. Sur [Mon CV](http://127.0.0.1:8000/cv), ouvre l’extension et clique sur **Importer mon profil**. L’import prend uniquement le profil validé de Stage Finder. Vérifie notamment l’ordre des noms, les noms d’écoles et d’entreprises, les intitulés et les périodes. Les informations issues du PDF peuvent être mal découpées.
4. Ajoute tes éventuelles réponses et clique sur **Valider et enregistrer**. Tu peux aussi tout saisir à la main dans **Mon profil** sans lancer le serveur.

## Sur une annonce

- Vérifie que l’assistance est autorisée. Ouvre toi-même la page de candidature et clique sur l’extension. Contrôle le domaine affiché.
- Les règles reconnaissent les libellés français et anglais, les attributs d’accessibilité et certains champs de saisie automatique. Les menus permettent de corriger les associations. Décoche les données à garder privées.
- **Remplir la sélection** écrit seulement les valeurs sélectionnées. Un site peut les enregistrer immédiatement. Un contrôle compare les valeurs relues après la saisie et signale les rejets détectés. Il ne garantit pas l’enregistrement sur le serveur du recruteur.
- Pour plusieurs emplois ou formations, ouvre une fiche avec le bouton proposé ou sur le site. Sélectionne l’expérience ou la formation correspondante dans l’extension. Contrôle les valeurs puis enregistre la fiche toi-même sur le site. Répète pour la suivante. Si le contexte est mal identifié, utilise **Section mal reconnue ?**.
- Après un changement de page ou l’apparition d’autres questions, rouvre l’extension ou clique sur **Réanalyser**. Aucun clic automatique sur « Suivant », « Enregistrer » ou « Postuler ».
- Les choix oui/non et les cases ordinaires nécessitent une réponse préenregistrée et une sélection explicite. Les consentements et questions sensibles détectés sont ignorés. Relis toujours les questions et laisse les déclarations personnelles au traitement manuel.
- Dans **Mon profil**, tu peux choisir un PDF de 6 Mo maximum. Il reste dans la mémoire de session du navigateur. Un bouton séparé permet de le joindre après confirmation si le champ CV est visible et reconnu. Les zones de dépôt personnalisées restent manuelles.

## Données et limites

Les réponses sont conservées localement dans le profil du navigateur, sans synchronisation de l’extension ni chiffrement supplémentaire. L’import reste en brouillon jusqu’à validation. Réimporter puis enregistrer remplace les données du CV de l’extension. Utilise **Effacer les données de l’extension** pour les oublier. Le CV original et le suivi dans SQLite ne sont pas modifiés.

L’extension demande les permissions `activeTab`, `scripting` et `storage`, ainsi que l’accès à la boucle locale pour le serveur. Elle agit à l’ouverture sur la page active. Elle ne s’injecte pas automatiquement pendant la navigation. Les pages LinkedIn et Indeed sont exclues. Aucune automatisation de CAPTCHA.

Si E5 est activé, jusqu’à 20 libellés inconnus par analyse sont envoyés au serveur local à l’adresse `127.0.0.1:8000`. Les suggestions restent décochées. Aucun service externe de génération de texte. Les champs invisibles, les cadres intégrés, certains composants personnalisés et les pages protégées peuvent nécessiter une saisie manuelle.

## Vérification locale

Les tests Python utilisent une base isolée. L’essai Chromium utilise Playwright uniquement comme outil de test, dans un profil temporaire, avec des données fictives et des pages interceptées localement. Le champ « Code postal » du test efface volontairement son contenu pour vérifier le signalement d’une erreur.

```powershell
.venv\Scripts\python.exe -m pytest -q
$env:PYTHONPATH="$(Resolve-Path .venv/verification);$(Resolve-Path .)"
$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path (Resolve-Path .venv/verification).Path 'browsers'
.venv\Scripts\python.exe tests/extension_chromium.py
```

Pour préparer un autre poste de test, installer d’abord Playwright avec `.venv\Scripts\python.exe -m pip install --target .venv/verification playwright`, puis avec les deux variables définies ci-dessus lancer `.venv\Scripts\python.exe -m playwright install chromium --no-shell`.
