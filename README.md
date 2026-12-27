# Idle Rich

Quelles recettes de métier rapportent sur WoW Forever (PvP Europe, Alliance) ?

- `index.html` : l'appli. Les réglages de chaque joueur restent sur son téléphone.
- `en.html` et `en.json` : l'appli en anglais. `en.html` charge `index.html` et y remplace chaque texte français par son équivalent de `en.json`. Tout texte ajouté ou modifié dans `index.html` doit l'être aussi dans `en.json`, sinon il reste en français ; `python scripts/anglais.py` liste les oublis. Une note de version n'apparaît en anglais que si elle est traduite, avec l'espace avant la balise : `<b>Version 46. </b>`.
- `scripts/noms_en.py` : les noms anglais des objets, lus chez Blizzard.
- `scripts/releve.py` : le relevé des prix par l'API officielle de Blizzard, lancé chaque heure par GitHub Actions.
- `joueurs.json` et `scripts/persos.py` : les personnages suivis, avec leurs métiers et leurs recettes connues.
- `scripts/catalogue.py` : toutes les recettes de métier et leurs patrons, refait chaque semaine.
- `scripts/alertes.py` et `alertes.json` : alertes Discord, si le secret `DISCORD_WEBHOOK` existe.
- `scripts/previsions.py` : prévisions par heure et par jour, avec le calendrier des vacances scolaires à mettre à jour chaque année.
- Branche `donnees` : le dernier relevé (`prix.json`), réécrite à chaque passage.

Le script a besoin de deux secrets du dépôt : `BLIZZARD_CLIENT_ID` et `BLIZZARD_CLIENT_SECRET`. Ne jamais les écrire dans un fichier.

Les ventes par jour sont une estimation : annonces disparues entre deux relevés. Une annonce annulée compte comme une vente.

Projet de joueur, sans lien avec Blizzard Entertainment.
