# Podshelf v1.1.0 — téléchargement en masse

## ⬇️ Nouveau : téléchargement hors ligne en masse
- Sur la fiche d'un podcast : **case à cocher par épisode** et « **Tout sélectionner** ».
- Dès la première case cochée, une **barre flottante** propose « ⬇ Télécharger N épisode(s) hors ligne ».
- Le téléchargement tourne **côté serveur en tâche de fond** : naviguez, écoutez, changez de page, tout continue.
- **Progression en direct** : épisode en cours, compteur X/Y, échecs éventuels ; la liste se rafraîchit à la fin (badges 📁).
- Les épisodes déjà téléchargés sont ignorés : relancez sur la même sélection sans rien retélécharger.

## 🐛 Corrigé
- **405 à la connexion admin** après une navigation sans rechargement : le formulaire poste désormais explicitement vers `/admin/login`, et la barre d'adresse suit toujours l'URL réelle du contenu affiché.
- La **barre de téléchargement** apparaît désormais dès la première case cochée (le bouton était rendu visible dans une barre restée masquée).

## 📦 Installation
Identique à la v1.0.0 : `pip install -r requirements.txt && python app.py`, ou `docker compose up -d --build` (port 8431).

## 📜 Licence
MIT.
